"""内蔵デモ信号。外部機器なしで全ドライバの動きを確認できる。"""

import math


def joint_names(count):
    """J1〜JN のボーン名タプルを返す。"""
    return tuple(f"J{i}" for i in range(1, count + 1))


JOINT_NAMES = joint_names(6)

# 関節ごとの基本パターン (振幅[deg], オフセット[deg], 速さ, 位相)。
# 7軸目以降はこのパターンを循環して使う。
_JOINT_PATTERNS = (
    (50.0, 0.0, 0.4, 0.0),
    (25.0, -30.0, 0.55, 1.0),
    (30.0, 40.0, 0.7, 2.0),
    (60.0, 0.0, 0.9, 0.5),
    (35.0, 0.0, 1.1, 1.5),
    (90.0, 0.0, 0.3, 0.0),
)


def character_demo_bones(t):
    """ヒューマノイド用デモ：歩行風の腕・脚スイング＋頭と背骨の小さな動き。

    キーは rigs.CHARACTER_BONES のボーン名と一致させる。
    対象アーマチュアに同名ボーンがなければドライバ側で無視される。
    """
    w = t * 2.2
    swing = math.sin(w)
    return {
        "Thigh.L": {"axis": "X", "deg": 24.0 * swing},
        "Thigh.R": {"axis": "X", "deg": -24.0 * swing},
        "Shin.L": {"axis": "X", "deg": 14.0 + 14.0 * math.sin(w - 0.7)},
        "Shin.R": {"axis": "X", "deg": 14.0 + 14.0 * math.sin(w + math.pi - 0.7)},
        "UpperArm.L": {"axis": "X", "deg": -18.0 * swing},
        "UpperArm.R": {"axis": "X", "deg": 18.0 * swing},
        "ForeArm.L": {"axis": "X", "deg": -12.0 - 6.0 * swing},
        "ForeArm.R": {"axis": "X", "deg": -12.0 + 6.0 * swing},
        "Head": {"axis": "X", "deg": 4.0 * math.sin(t * 1.1)},
        "Spine": {"axis": "X", "deg": 3.0 * math.sin(w * 0.5)},
    }


def demo_signal(t, joint_count=6):
    """時刻 t（秒）から protocol 形式のサンプル dict を作る。

    joints_deg は J1〜J{joint_count} を生成する（軸数はパネルの Robot Axes）。
    bones はヒューマノイド用デモ（歩行風モーション）。
    """
    joints = {}
    for i in range(joint_count):
        amp, offset, speed, phase = _JOINT_PATTERNS[i % len(_JOINT_PATTERNS)]
        joints[f"J{i + 1}"] = offset + amp * math.sin(t * speed + phase)
    sample = {
        "pos": (
            1.6 * math.sin(t * 0.9),
            1.6 * math.sin(t * 0.6 + 1.3),
            0.6 + 0.5 * math.sin(t * 1.7),
        ),
        "rot_deg": (
            25.0 * math.sin(t * 0.8),
            25.0 * math.sin(t * 0.5 + 0.7),
            40.0 * math.sin(t * 0.3),
        ),
        "joints_deg": joints,
        "bones": character_demo_bones(t),
    }
    return sample
