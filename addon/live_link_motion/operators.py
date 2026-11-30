import threading
import time

import bpy
from bpy.props import IntProperty, StringProperty
from bpy.types import Operator
from bpy_extras.io_utils import ImportHelper

from . import drivers, importer, monitor, receivers, rigs, signals, state, urdf


def _tick():
    if not state.runtime["running"]:
        return None
    settings = getattr(bpy.context.scene, "live_link", None)
    if settings is None:
        return None
    if settings.mode == "DEMO":
        state.set_latest(
            signals.demo_signal(
                time.monotonic() - state.runtime["start_time"], settings.robot_axes
            )
        )
    drivers.apply_sample(state.get_latest(), settings)
    if settings.enable_collision:
        result = monitor.run_check(settings)
        if settings.stop_on_collision and result["level"] == "collision":
            worst = result["worst"]
            stop(clear=False)
            state.runtime["last_error"] = (
                f"干渉を検出して停止しました: {worst['a']} x {worst['b']}"
            )
            return None
    return 1.0 / max(1, settings.rate_hz)


def start(settings):
    if state.runtime["running"]:
        return
    monitor.clear_highlights()
    state.reset()
    state.runtime["start_time"] = time.monotonic()
    if settings.mode == "UDP":
        stop_event = threading.Event()
        thread = threading.Thread(
            target=receivers.udp_thread,
            args=(settings.udp_port, stop_event),
            daemon=True,
        )
        state.runtime["stop_event"] = stop_event
        state.runtime["thread"] = thread
        thread.start()
    state.runtime["running"] = True
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, first_interval=0.0)


def stop(clear=True):
    state.runtime["running"] = False
    if state.runtime["stop_event"] is not None:
        state.runtime["stop_event"].set()
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    if clear:
        monitor.clear_highlights()


class LIVELINK_OT_start(Operator):
    bl_idname = "live_link.start"
    bl_label = "Start"
    bl_description = "受信（またはデモ）を開始する"

    def execute(self, context):
        settings = context.scene.live_link
        if settings.mode == "DEMO" and not drivers.collect_targets(settings):
            self.report({"ERROR"}, "Target オブジェクトを選んでください")
            return {"CANCELLED"}
        start(settings)
        if state.runtime["last_error"]:
            self.report({"ERROR"}, state.runtime["last_error"])
            stop()
            return {"CANCELLED"}
        return {"FINISHED"}


class LIVELINK_OT_stop(Operator):
    bl_idname = "live_link.stop"
    bl_label = "Stop"
    bl_description = "停止する"

    def execute(self, context):
        stop()
        return {"FINISHED"}


class LIVELINK_OT_reset_pose(Operator):
    bl_idname = "live_link.reset_pose"
    bl_label = "Reset Pose"
    bl_description = "動作開始前に保持した位置・回転に戻す"

    def execute(self, context):
        if state.runtime["running"]:
            stop()
        count = drivers.restore_snapshot()
        if count == 0:
            self.report({"INFO"}, "保持された姿勢がありません")
        else:
            self.report({"INFO"}, f"{count} 件を開始前の姿勢に戻しました")
        return {"FINISHED"}


class LIVELINK_OT_create_target(Operator):
    bl_idname = "live_link.create_target"
    bl_label = "Create Target Empty"
    bl_description = "目印用の Empty を作って Target に設定する"

    def execute(self, context):
        obj = bpy.data.objects.new("LiveLinkTarget", None)
        obj.empty_display_type = "ARROWS"
        obj.empty_display_size = 0.4
        context.collection.objects.link(obj)
        context.scene.live_link.target = obj
        return {"FINISHED"}


class LIVELINK_OT_create_robot_rig(Operator):
    bl_idname = "live_link.create_robot_rig"
    bl_label = "Create Robot Rig"
    bl_description = "関節テスト用に J1〜JN のボーンを持つ簡易アーマチュアを作る（N は Robot Axes）"

    def execute(self, context):
        count = context.scene.live_link.robot_axes
        arm_data = bpy.data.armatures.new("RobotRig")
        arm_obj = bpy.data.objects.new("RobotRig", arm_data)
        context.collection.objects.link(arm_obj)
        context.view_layer.objects.active = arm_obj

        bpy.ops.object.mode_set(mode="EDIT")
        parent = None
        z = 0.0
        for i in range(1, count + 1):
            bone = arm_data.edit_bones.new(f"J{i}")
            bone.head = (0.0, 0.0, z)
            bone.tail = (0.0, 0.0, z + 0.5)
            if parent is not None:
                bone.parent = parent
                bone.use_connect = True
            parent = bone
            z += 0.5
        bpy.ops.object.mode_set(mode="OBJECT")

        context.scene.live_link.target = arm_obj
        return {"FINISHED"}


class LIVELINK_OT_add_target(Operator):
    bl_idname = "live_link.add_target"
    bl_label = "Add Target"
    bl_description = "Additional Targets に行を追加する（選択中オブジェクトがあればそれを設定）"

    def execute(self, context):
        settings = context.scene.live_link
        item = settings.targets.add()
        active = context.view_layer.objects.active
        if active is not None and all(
            t is not active for t in drivers.collect_targets(settings)
        ):
            item.obj = active
        return {"FINISHED"}


class LIVELINK_OT_remove_target(Operator):
    bl_idname = "live_link.remove_target"
    bl_label = "Remove Target"
    bl_description = "この行を Additional Targets から外す"

    index: IntProperty()

    def execute(self, context):
        settings = context.scene.live_link
        if 0 <= self.index < len(settings.targets):
            settings.targets.remove(self.index)
        return {"FINISHED"}


class LIVELINK_OT_create_character_rig(Operator):
    bl_idname = "live_link.create_character_rig"
    bl_label = "Create Character Rig"
    bl_description = "動作テスト用にヒューマノイド19ボーンの簡易アーマチュアを作る"

    def execute(self, context):
        arm_data = bpy.data.armatures.new("CharacterRig")
        arm_obj = bpy.data.objects.new("CharacterRig", arm_data)
        context.collection.objects.link(arm_obj)
        context.view_layer.objects.active = arm_obj

        bpy.ops.object.mode_set(mode="EDIT")
        created = {}
        for name, head, tail, parent_name, use_connect in rigs.CHARACTER_BONES:
            bone = arm_data.edit_bones.new(name)
            bone.head = head
            bone.tail = tail
            if parent_name is not None:
                bone.parent = created[parent_name]
                bone.use_connect = use_connect
            created[name] = bone
        bpy.ops.object.mode_set(mode="OBJECT")

        context.scene.live_link.target = arm_obj
        return {"FINISHED"}


class LIVELINK_OT_import_urdf(Operator, ImportHelper):
    bl_idname = "live_link.import_urdf"
    bl_label = "Import URDF"
    bl_description = "URDF からロボットのアーマチュアと形状を自動構築する"

    filename_ext = ".urdf"
    filter_glob: StringProperty(default="*.urdf", options={"HIDDEN"})

    def execute(self, context):
        try:
            with open(self.filepath, encoding="utf-8") as fh:
                model = urdf.parse_urdf(fh.read())
        except (OSError, ValueError) as exc:
            self.report({"ERROR"}, f"URDF の読み込みに失敗しました: {exc}")
            return {"CANCELLED"}
        arm_obj, warnings = importer.build_robot(context, model, self.filepath)
        for warning in warnings:
            self.report({"WARNING"}, warning)
        self.report(
            {"INFO"},
            f"URDF を読み込みました: {arm_obj.name}（関節 {len(model['joints'])} 個）",
        )
        return {"FINISHED"}


class LIVELINK_OT_add_ik(Operator):
    bl_idname = "live_link.add_ik"
    bl_label = "Add IK Controller"
    bl_description = "Target アーマチュアの最長チェーン末端に IK と IKTarget を追加する"

    def execute(self, context):
        settings = context.scene.live_link
        arm = settings.target
        if arm is None or arm.type != "ARMATURE":
            active = context.view_layer.objects.active
            arm = (
                active
                if (active is not None and active.type == "ARMATURE")
                else None
            )
        try:
            ik_obj, tip_name, count = importer.add_ik_controller(context, arm)
        except ValueError as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        if all(item.obj is not ik_obj for item in settings.targets):
            item = settings.targets.add()
            item.obj = ik_obj
        self.report(
            {"INFO"},
            f"IK を追加しました: 末端 {tip_name}（チェーン {count} 本）、"
            "IKTarget を Additional Targets に登録",
        )
        return {"FINISHED"}


class LIVELINK_OT_check_collision(Operator):
    bl_idname = "live_link.check_collision"
    bl_label = "Check Now"
    bl_description = "現在の姿勢で干渉チェックを1回だけ行う"

    def execute(self, context):
        settings = context.scene.live_link
        result = monitor.run_check(settings)
        if result["capsules"] == 0:
            self.report({"WARNING"}, "チェック対象のボーンがありません")
            return {"CANCELLED"}
        worst = result["worst"]
        if result["level"] == "collision":
            self.report(
                {"ERROR"},
                f"干渉: {worst['a']} x {worst['b']}"
                f"（{worst['clearance']:.3f} m、他 {result['count'] - 1} 件）",
            )
        elif result["level"] == "warning":
            self.report(
                {"WARNING"},
                f"接近: {worst['a']} x {worst['b']}"
                f"（{worst['clearance']:.3f} m、他 {result['count'] - 1} 件）",
            )
        else:
            self.report({"INFO"}, "干渉・接近はありません")
        return {"FINISHED"}


class LIVELINK_OT_add_obstacle(Operator):
    bl_idname = "live_link.add_obstacle"
    bl_label = "Add Obstacle"
    bl_description = "Obstacles に行を追加する（選択中オブジェクトがあればそれを設定）"

    def execute(self, context):
        settings = context.scene.live_link
        item = settings.obstacles.add()
        active = context.view_layer.objects.active
        if active is not None and all(
            o is not active for o in drivers.collect_targets(settings)
        ):
            item.obj = active
        return {"FINISHED"}


class LIVELINK_OT_remove_obstacle(Operator):
    bl_idname = "live_link.remove_obstacle"
    bl_label = "Remove Obstacle"
    bl_description = "この行を Obstacles から外す"

    index: IntProperty()

    def execute(self, context):
        settings = context.scene.live_link
        if 0 <= self.index < len(settings.obstacles):
            settings.obstacles.remove(self.index)
        return {"FINISHED"}
