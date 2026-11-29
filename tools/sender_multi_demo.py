#!/usr/bin/env python3
"""Live Link Motion 用：ターゲット別送信（targets）の送信テスト（Blender の外で実行）。

使い方:
    python3 sender_multi_demo.py [host] [port]

Live Link パネルで「Create Robot Rig」と「Create Character Rig」を作っておくと、
1パケットの `targets` で "RobotRig" には関節角、"CharacterRig" にはボーン
（歩行風モーション）を別々に送ります（30Hz）。
オブジェクト名を変更している場合は、このファイル内の名前を合わせてください。
`targets` はパネルのターゲット登録がなくても、名前が一致すれば届きます。
"""
import json
import math
import socket
import sys
import time

host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
port = int(sys.argv[2]) if len(sys.argv) > 2 else 8765

# ロボット関節の基本パターン (振幅[deg], オフセット[deg], 速さ, 位相)
PATTERNS = (
    (50.0, 0.0, 0.4, 0.0),
    (25.0, -30.0, 0.55, 1.0),
    (30.0, 40.0, 0.7, 2.0),
    (60.0, 0.0, 0.9, 0.5),
    (35.0, 0.0, 1.1, 1.5),
    (90.0, 0.0, 0.3, 0.0),
)


def robot_joints(t, axes=6):
    joints = {}
    for i in range(axes):
        amp, offset, speed, phase = PATTERNS[i % len(PATTERNS)]
        joints[f"J{i + 1}"] = offset + amp * math.sin(t * speed + phase)
    return joints


def character_bones(t):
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


sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
print(f"Sending per-target packets to {host}:{port} (Ctrl+C to stop)")
t0 = time.monotonic()
try:
    while True:
        t = time.monotonic() - t0
        msg = {
            "targets": {
                "RobotRig": {"joints_deg": robot_joints(t)},
                "CharacterRig": {"bones": character_bones(t)},
            }
        }
        sock.sendto(json.dumps(msg).encode("utf-8"), (host, port))
        time.sleep(1.0 / 30.0)
except KeyboardInterrupt:
    print("stopped")
