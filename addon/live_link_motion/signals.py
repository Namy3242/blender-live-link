"""内蔵デモ信号。外部機器なしで全ドライバの動きを確認できる。"""

import math

JOINT_NAMES = ("J1", "J2", "J3", "J4", "J5", "J6")


def demo_signal(t):
    """時刻 t（秒）から protocol 形式のサンプル dict を作る。"""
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
        "joints_deg": {
            "J1": 50.0 * math.sin(t * 0.4),
            "J2": -30.0 + 25.0 * math.sin(t * 0.55 + 1.0),
            "J3": 40.0 + 30.0 * math.sin(t * 0.7 + 2.0),
            "J4": 60.0 * math.sin(t * 0.9 + 0.5),
            "J5": 35.0 * math.sin(t * 1.1 + 1.5),
            "J6": 90.0 * math.sin(t * 0.3),
        },
    }
    return sample
