#!/usr/bin/env python3
"""Live Link Motion 用：関節角（joints_deg）の送信テスト（Blender の外で実行）。

使い方:
    python3 sender_robot_demo.py [host] [port]

J1〜J6 の関節角（度）をサイン波で 30Hz 送信します。
Blender 側では、ボーン名が J1〜J6 のアーマチュアを用意してください
（Live Link パネルの「Create Robot Rig (J1-J6)」で自動生成できます）。
Joint Axis の既定は Z です。リグの作りに合わせてパネルで変更してください。
"""
import json
import math
import socket
import sys
import time

host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
port = int(sys.argv[2]) if len(sys.argv) > 2 else 8765

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
print(f"Sending joints to {host}:{port} (Ctrl+C to stop)")
t0 = time.monotonic()
try:
    while True:
        t = time.monotonic() - t0
        msg = {
            "joints_deg": {
                "J1": 50.0 * math.sin(t * 0.4),
                "J2": -30.0 + 25.0 * math.sin(t * 0.55 + 1.0),
                "J3": 40.0 + 30.0 * math.sin(t * 0.7 + 2.0),
                "J4": 60.0 * math.sin(t * 0.9 + 0.5),
                "J5": 35.0 * math.sin(t * 1.1 + 1.5),
                "J6": 90.0 * math.sin(t * 0.3),
            }
        }
        sock.sendto(json.dumps(msg).encode("utf-8"), (host, port))
        time.sleep(1.0 / 30.0)
except KeyboardInterrupt:
    print("stopped")
