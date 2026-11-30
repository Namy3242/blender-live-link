import bpy
from bpy.props import (
    BoolProperty,
    CollectionProperty,
    EnumProperty,
    FloatProperty,
    IntProperty,
    PointerProperty,
)
from bpy.types import PropertyGroup


class LiveLinkTargetItem(PropertyGroup):
    obj: PointerProperty(
        name="Object",
        description="追加で動かすオブジェクト（Target と同じ信号が届く）",
        type=bpy.types.Object,
    )


class LiveLinkSettings(PropertyGroup):
    target: PointerProperty(
        name="Target",
        description="動かすオブジェクト（アーマチュアを選ぶとボーン駆動も有効）",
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
    enable_objects: BoolProperty(
        name="Named Objects",
        description='"objects" の名前指定オブジェクト駆動を有効にする',
        default=True,
    )
    enable_bones: BoolProperty(
        name="Bones (Armature)",
        description='"joints_deg" / "bones" のボーン駆動を有効にする',
        default=True,
    )
    joint_axis: EnumProperty(
        name="Joint Axis",
        description="joints_deg の回転軸（ボーンのローカル軸）",
        items=[
            ("X", "X", ""),
            ("Y", "Y", ""),
            ("Z", "Z", ""),
        ],
        default="Z",
    )
    robot_axes: IntProperty(
        name="Robot Axes",
        description="ロボットの軸数。Create Robot Rig が作るボーン数（J1〜JN）とデモ信号の関節数を決める",
        default=6,
        min=1,
        max=16,
    )
    targets: CollectionProperty(
        name="Additional Targets",
        description="Target に加えて同じ信号で動かすオブジェクトのリスト",
        type=LiveLinkTargetItem,
    )
    enable_collision: BoolProperty(
        name="Collision Check",
        description="毎ティック、対象ボーン同士と障害物との干渉・接近をチェックする",
        default=False,
    )
    link_radius: FloatProperty(
        name="Link Radius (m)",
        description="ボーンをカプセルとして近似するときの半径",
        default=0.06,
        min=0.001,
        max=1.0,
    )
    warn_distance: FloatProperty(
        name="Warning Distance (m)",
        description="表面同士の距離がこの値以下になったら接近（warning）とする",
        default=0.05,
        min=0.0,
        max=2.0,
    )
    stop_on_collision: BoolProperty(
        name="Stop on Collision",
        description="干渉（collision）を検出したら自動で停止する",
        default=False,
    )
    obstacles: CollectionProperty(
        name="Obstacles",
        description="干渉チェックの対象にする障害物オブジェクト（外接球で近似）",
        type=LiveLinkTargetItem,
    )
