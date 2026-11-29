"""テストリグのボーン定義（bpy 非依存・単体テスト可能）。

CHARACTER_BONES: ヒューマノイド・テストリグ（全19ボーン、身長約1.74m、+Y が正面）。
各行は (ボーン名, head, tail, 親ボーン名, 親と接続するか)。
親は必ず子より前に定義すること。
ボーン名は `bones` プロトコルのキーと一致させる。
"""

CHARACTER_BONES = (
    ("Hips", (0.0, 0.0, 0.95), (0.0, 0.0, 1.06), None, False),
    ("Spine", (0.0, 0.0, 1.06), (0.0, 0.0, 1.26), "Hips", True),
    ("Chest", (0.0, 0.0, 1.26), (0.0, 0.0, 1.46), "Spine", True),
    ("Neck", (0.0, 0.0, 1.46), (0.0, 0.0, 1.54), "Chest", True),
    ("Head", (0.0, 0.0, 1.54), (0.0, 0.0, 1.74), "Neck", True),
    ("Shoulder.L", (0.0, 0.0, 1.44), (0.18, 0.0, 1.44), "Chest", False),
    ("UpperArm.L", (0.18, 0.0, 1.44), (0.48, 0.0, 1.44), "Shoulder.L", True),
    ("ForeArm.L", (0.48, 0.0, 1.44), (0.74, 0.0, 1.44), "UpperArm.L", True),
    ("Hand.L", (0.74, 0.0, 1.44), (0.86, 0.0, 1.44), "ForeArm.L", True),
    ("Shoulder.R", (0.0, 0.0, 1.44), (-0.18, 0.0, 1.44), "Chest", False),
    ("UpperArm.R", (-0.18, 0.0, 1.44), (-0.48, 0.0, 1.44), "Shoulder.R", True),
    ("ForeArm.R", (-0.48, 0.0, 1.44), (-0.74, 0.0, 1.44), "UpperArm.R", True),
    ("Hand.R", (-0.74, 0.0, 1.44), (-0.86, 0.0, 1.44), "ForeArm.R", True),
    ("Thigh.L", (0.10, 0.0, 0.95), (0.10, 0.0, 0.50), "Hips", False),
    ("Shin.L", (0.10, 0.0, 0.50), (0.10, 0.0, 0.09), "Thigh.L", True),
    ("Foot.L", (0.10, 0.0, 0.09), (0.10, 0.17, 0.03), "Shin.L", True),
    ("Thigh.R", (-0.10, 0.0, 0.95), (-0.10, 0.0, 0.50), "Hips", False),
    ("Shin.R", (-0.10, 0.0, 0.50), (-0.10, 0.0, 0.09), "Thigh.R", True),
    ("Foot.R", (-0.10, 0.0, 0.09), (-0.10, 0.17, 0.03), "Shin.R", True),
)


def character_bone_names():
    return tuple(b[0] for b in CHARACTER_BONES)
