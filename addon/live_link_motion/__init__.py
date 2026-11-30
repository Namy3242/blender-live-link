bl_info = {
    "name": "Live Link Motion",
    "author": "Muse (prototype)",
    "version": (0, 8, 0),
    "blender": (4, 0, 0),
    "location": "View3D > Sidebar > Live Link",
    "description": "外部データ（UDP/JSON）やデモ信号でオブジェクト／ボーンをリアルタイムに動かす",
    "category": "Animation",
}

import bpy
from bpy.props import PointerProperty

from . import operators, panel, settings

_classes = (
    settings.LiveLinkTargetItem,
    settings.LiveLinkSettings,
    operators.LIVELINK_OT_start,
    operators.LIVELINK_OT_stop,
    operators.LIVELINK_OT_reset_pose,
    operators.LIVELINK_OT_create_target,
    operators.LIVELINK_OT_create_robot_rig,
    operators.LIVELINK_OT_create_character_rig,
    operators.LIVELINK_OT_add_target,
    operators.LIVELINK_OT_remove_target,
    operators.LIVELINK_OT_import_urdf,
    operators.LIVELINK_OT_add_ik,
    operators.LIVELINK_OT_check_collision,
    operators.LIVELINK_OT_add_obstacle,
    operators.LIVELINK_OT_remove_obstacle,
    panel.LIVELINK_PT_panel,
)


def register():
    for cls in _classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.live_link = PointerProperty(type=settings.LiveLinkSettings)


def unregister():
    operators.stop()
    if hasattr(bpy.types.Scene, "live_link"):
        del bpy.types.Scene.live_link
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
