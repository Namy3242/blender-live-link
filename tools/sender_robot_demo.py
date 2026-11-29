#!/usr/bin/env python3
"""Live Link Motion 用：関節角（joints_deg）の送信テスト（Blender の外で実行）。

使い方:
    python3 sender_robot_demo.py [host] [port] [axes]

J1〜J{axes} の関節角（度）をサイン波で 30Hz 送信します（axes の既定は 6）。
Blender 側では、ボーン名が J1〜J{axes} のアーマチュアを用意してください
（Live Link パネルの「Create Robot Rig」で自動生成できます。
パネルの Robot Axes を axes と同じ値にしてください）。
Joint Axis の既定は Z です。リグの作りに合わせてパネルで変更してください。
"""
import json
import math
import socket
import sys
import time

host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
port = int(sys.argv[2]) if len(sys.argv) > 2 else 8765
axes = int(sys.argv[3]) if len(sys.argv) > 3 else 6

# (振幅[deg], オフセット[deg], 速さ, 位相)。7軸目以降は循環。
PATTERNS = (
    (50.0, 0.0, 0.4, 0.0),
    (25.0, -30.0, 0.55, 1.0),
    (30.0, 40.0, 0.7, 2.0),
    (60.0, 0.0, 0.9, 0.5),
    (35.0, 0.0, 1.1, 1.5),
    (90.0, 0.0, 0.3, 0.0),
)

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
print(f"Sending joints J1-J{axes} to {host}:{port} (Ctrl+C to stop)")
t0 = time.monotonic()
try:
    while True:
        t = time.monotonic() - t0
        joints = {}
        for i in range(axes):
            amp, offset, speed, phase = PATTERNS[i % len(PATTERNS)]
            joints[f"J{i + 1}"] = offset + amp * math.sin(t * speed + phase)
        msg = {"joints_deg": joints}
        sock.sendto(json.dumps(msg).encode("utf-8"), (host, port))
        time.sleep(1.0 / 30.0)
except KeyboardInterrupt:
    print("stopped")
