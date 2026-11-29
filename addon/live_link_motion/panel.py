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
