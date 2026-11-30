from bpy.types import Panel

from . import state


class LIVELINK_PT_panel(Panel):
    bl_label = "Live Link Motion"
    bl_idname = "LIVELINK_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Live Link"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.live_link

        layout.prop(settings, "target")
        row = layout.row(align=True)
        row.operator("live_link.create_target", icon="EMPTY_ARROWS")
        row.operator("live_link.create_robot_rig", icon="ARMATURE_DATA")
        row = layout.row(align=True)
        row.operator("live_link.create_character_rig", icon="ARMATURE_DATA")
        layout.prop(settings, "robot_axes")
        row = layout.row(align=True)
        row.operator("live_link.import_urdf", icon="IMPORT")
        row.operator("live_link.add_ik", icon="CONSTRAINT")

        box = layout.box()
        box.label(text="Additional Targets", icon="LINKED")
        for i, item in enumerate(settings.targets):
            row = box.row(align=True)
            row.prop(item, "obj", text="")
            op = row.operator("live_link.remove_target", text="", icon="X")
            op.index = i
        box.operator("live_link.add_target", icon="ADD")

        layout.prop(settings, "mode")
        if settings.mode == "UDP":
            layout.prop(settings, "udp_port")
        layout.prop(settings, "scale")
        layout.prop(settings, "smoothing")
        layout.prop(settings, "rate_hz")
        layout.prop(settings, "apply_rotation")

        box = layout.box()
        box.label(text="Drivers", icon="DRIVER")
        box.prop(settings, "enable_objects")
        box.prop(settings, "enable_bones")
        if settings.enable_bones:
            box.prop(settings, "joint_axis")

        box = layout.box()
        box.label(text="Collision Check")
        box.prop(settings, "enable_collision")
        if settings.enable_collision:
            box.prop(settings, "link_radius")
            box.prop(settings, "warn_distance")
            box.prop(settings, "stop_on_collision")
        box.label(text="Obstacles", icon="MESH_CUBE")
        for i, item in enumerate(settings.obstacles):
            row = box.row(align=True)
            row.prop(item, "obj", text="")
            op = row.operator("live_link.remove_obstacle", text="", icon="X")
            op.index = i
        box.operator("live_link.add_obstacle", icon="ADD")
        box.operator("live_link.check_collision", icon="VIEWZOOM")
        result = state.runtime["collision"]
        if result is not None:
            if result["capsules"] == 0:
                box.label(text="対象ボーンなし", icon="INFO")
            elif result["level"] == "ok":
                box.label(text="干渉・接近なし", icon="CHECKMARK")
            else:
                worst = result["worst"]
                label = "干渉" if result["level"] == "collision" else "接近"
                box.label(
                    text=(
                        f"{label}: {worst['a']} x {worst['b']}"
                        f" ({worst['clearance']:.3f} m)"
                    ),
                    icon="ERROR",
                )
                if result["count"] > 1:
                    box.label(text=f"他 {result['count'] - 1} 件", icon="INFO")

        row = layout.row(align=True)
        if state.runtime["running"]:
            row.operator("live_link.stop", icon="SNAP_FACE")
            layout.label(
                text=f"RUNNING  packets: {state.runtime['packet_count']}",
                icon="REC",
            )
        else:
            row.operator("live_link.start", icon="PLAY")
            layout.label(text="STOPPED", icon="PAUSE")
        layout.operator("live_link.reset_pose", icon="LOOP_BACK")
        if state.runtime["last_error"]:
            layout.label(text=state.runtime["last_error"], icon="ERROR")
