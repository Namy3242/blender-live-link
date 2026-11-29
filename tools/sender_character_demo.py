#!/usr/bin/env python3
"""Live Link Motion 用：キャラクターのボーン（bones）の送信テスト（Blender の外で実行）。

使い方:
    python3 sender_character_demo.py [host] [port]

ヒューマノイドリグ向けに、歩行風の腕・脚スイングを `bones` パケットで
30Hz 送信します。Blender 側では、Live Link パネルの「Create Character Rig」で
作ったリグ（Hips / Spine / Chest / Neck / Head / UpperArm.L など19ボーン）を
Target にするか、同名ボーンを持つアーマチュアを用意してください。
"""
import json
import math
import socket
import sys
import time

host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
port = int(sys.argv[2]) if len(sys.argv) > 2 else 8765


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
print(f"Sending character bones to {host}:{port} (Ctrl+C to stop)")
t0 = time.monotonic()
try:
    while True:
        t = time.monotonic() - t0
        msg = {"bones": character_bones(t)}
        sock.sendto(json.dumps(msg).encode("utf-8"), (host, port))
        time.sleep(1.0 / 30.0)
except KeyboardInterrupt:
    print("stopped")
