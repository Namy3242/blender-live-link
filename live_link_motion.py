bl_info = {
    "name": "Live Link Motion",
    "author": "Muse (prototype)",
    "version": (0, 1, 0),
    "blender": (4, 0, 0),
    "location": "View3D > Sidebar > Live Link",
    "description": "外部データ（UDP/JSON）やデモ信号でオブジェクトをリアルタイムに動かす",
    "category": "Animation",
}

import json
import math
import socket
import threading
import time

import bpy
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)
from bpy.types import Operator, Panel, PropertyGroup

# ---------------------------------------------------------------------------
# Runtime state (module level, NOT stored in RNA so the receiver thread can
# touch it safely). bpy calls happen only in the timer callback (main thread).
# ---------------------------------------------------------------------------
_runtime = {
    "running": False,
    "thread": None,
    "sock": None,
    "stop_event": None,
    "latest": None,          # {"pos": (x, y, z), "rot_deg": (x, y, z) or None}
    "lock": threading.Lock(),
    "start_time": 0.0,
    "packet_count": 0,
    "last_error": "",
}


def _set_latest(pos, rot_deg):
    with _runtime["lock"]:
        _runtime["latest"] = {"pos": pos, "rot_deg": rot_deg}
        _runtime["packet_count"] += 1


def _get_latest():
    with _runtime["lock"]:
        return _runtime["latest"]


# ---------------------------------------------------------------------------
# UDP receiver thread: parses JSON packets like
#   {"pos": [x, y, z]}
#   {"pos": [x, y, z], "rot_deg": [rx, ry, rz]}
# Latest packet wins; nothing here touches bpy.
# ---------------------------------------------------------------------------
def _udp_thread(port, stop_event):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind(("0.0.0.0", port))
    except OSError as exc:
        _runtime["last_error"] = f"UDP bind failed: {exc}"
        return
    sock.settimeout(0.25)
    _runtime["sock"] = sock
    while not stop_event.is_set():
        try:
            data, _addr = sock.recvfrom(65535)
        except socket.timeout:
            continue
        except OSError:
            break
        try:
            msg = json.loads(data.decode("utf-8"))
            pos_raw = msg.get("pos")
            if not (isinstance(pos_raw, (list, tuple)) and len(pos_raw) == 3):
                continue
            pos = tuple(float(v) for v in pos_raw)
            rot = None
            rot_raw = msg.get("rot_deg")
            if isinstance(rot_raw, (list, tuple)) and len(rot_raw) == 3:
                rot = tuple(float(v) for v in rot_raw)
            _set_latest(pos, rot)
        except (ValueError, UnicodeDecodeError):
            continue
    try:
        sock.close()
    except OSError:
        pass
    _runtime["sock"] = None


# ---------------------------------------------------------------------------
# Demo signal: a Lissajous-style path plus a gentle rotation.
# ---------------------------------------------------------------------------
def _demo_signal(t):
    pos = (
        1.6 * math.sin(t * 0.9),
        1.6 * math.sin(t * 0.6 + 1.3),
        0.6 + 0.5 * math.sin(t * 1.7),
    )
    rot_deg = (
        25.0 * math.sin(t * 0.8),
        25.0 * math.sin(t * 0.5 + 0.7),
        40.0 * math.sin(t * 0.3),
    )
    return pos, rot_deg


# ---------------------------------------------------------------------------
# Timer callback (main thread): pull the newest sample and apply it.
# Returning a float reschedules; returning None stops the timer.
# ---------------------------------------------------------------------------
def _tick():
    if not _runtime["running"]:
        return None
    settings = getattr(bpy.context.scene, "live_link", None)
    if settings is None:
        return None

    if settings.mode == "DEMO":
        sample = _demo_signal(time.monotonic() - _runtime["start_time"])
        _set_latest(sample[0], sample[1])
    sample = _get_latest()

    target = settings.target
    if target is not None and sample is not None:
        pos, rot_deg = sample["pos"], sample["rot_deg"]
        scale = settings.scale
        goal = (pos[0] * scale, pos[1] * scale, pos[2] * scale)
        keep = max(0.0, min(0.95, settings.smoothing))
        cur = target.location
        target.location = (
            cur[0] + (goal[0] - cur[0]) * (1.0 - keep),
            cur[1] + (goal[1] - cur[1]) * (1.0 - keep),
            cur[2] + (goal[2] - cur[2]) * (1.0 - keep),
        )
        if rot_deg is not None and settings.apply_rotation:
            target.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    return 1.0 / max(1, settings.rate_hz)


def _start(settings):
    if _runtime["running"]:
        return
    _runtime["last_error"] = ""
    _runtime["packet_count"] = 0
    _runtime["latest"] = None
    _runtime["start_time"] = time.monotonic()
    if settings.mode == "UDP":
        stop_event = threading.Event()
        thread = threading.Thread(
            target=_udp_thread,
            args=(settings.udp_port, stop_event),
            daemon=True,
        )
        _runtime["stop_event"] = stop_event
        _runtime["thread"] = thread
        thread.start()
    _runtime["running"] = True
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, first_interval=0.0)


def _stop():
    _runtime["running"] = False
    if _runtime["stop_event"] is not None:
        _runtime["stop_event"].set()
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
class LiveLinkSettings(PropertyGroup):
    target: PointerProperty(
        name="Target",
        description="動かすオブジェクト",
        type=bpy.types.Object,
    )
    mode: EnumProperty(
        name="Source",
        items=[
            ("DEMO", "Demo", "内蔵デモ信号で動かす"),
            ("UDP", "UDP / JSON", "UDPでJSONパケットを受信する"),
        ],
        default="DEMO",
    )
    udp_port: IntProperty(
        name="UDP Port",
        default=8765,
        min=1024,
        max=65535,
    )
    scale: FloatProperty(
        name="Scale",
        description="受信座標にかける倍率",
        default=1.0,
        min=0.001,
        max=1000.0,
    )
    smoothing: FloatProperty(
        name="Smoothing",
        description="0=そのまま, 大きいほど滑らか（最大0.95）",
        default=0.5,
        min=0.0,
        max=0.95,
    )
    rate_hz: IntProperty(
        name="Update Rate (Hz)",
        default=60,
        min=1,
        max=120,
    )
    apply_rotation: BoolProperty(
        name="Apply Rotation",
        description="rot_deg が届いたら回転も反映する",
        default=True,
    )


# ---------------------------------------------------------------------------
# Operators
# ---------------------------------------------------------------------------
class LIVELINK_OT_start(Operator):
    bl_idname = "live_link.start"
    bl_label = "Start"
    bl_description = "受信（またはデモ）を開始する"

    def execute(self, context):
        settings = context.scene.live_link
        if settings.target is None:
            self.report({"ERROR"}, "Target オブジェクトを選んでください")
            return {"CANCELLED"}
        _start(settings)
        if _runtime["last_error"]:
            self.report({"ERROR"}, _runtime["last_error"])
            _stop()
            return {"CANCELLED"}
        return {"FINISHED"}


class LIVELINK_OT_stop(Operator):
    bl_idname = "live_link.stop"
    bl_label = "Stop"
    bl_description = "停止する"

    def execute(self, context):
        _stop()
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


# ---------------------------------------------------------------------------
# Panel
# ---------------------------------------------------------------------------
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
        layout.operator("live_link.create_target", icon="EMPTY_ARROWS")
        layout.prop(settings, "mode")
        if settings.mode == "UDP":
            layout.prop(settings, "udp_port")
        layout.prop(settings, "scale")
        layout.prop(settings, "smoothing")
        layout.prop(settings, "rate_hz")
        layout.prop(settings, "apply_rotation")

        row = layout.row(align=True)
        if _runtime["running"]:
            row.operator("live_link.stop", icon="SNAP_FACE")  # stop
            layout.label(
                text=f"RUNNING  packets: {_runtime['packet_count']}",
                icon="REC",
            )
        else:
            row.operator("live_link.start", icon="PLAY")
            layout.label(text="STOPPED", icon="PAUSE")
        if _runtime["last_error"]:
            layout.label(text=_runtime["last_error"], icon="ERROR")


classes = (
    LiveLinkSettings,
    LIVELINK_OT_start,
    LIVELINK_OT_stop,
    LIVELINK_OT_create_target,
    LIVELINK_PT_panel,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.live_link = PointerProperty(type=LiveLinkSettings)


def unregister():
    _stop()
    if hasattr(bpy.types.Scene, "live_link"):
        del bpy.types.Scene.live_link
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
