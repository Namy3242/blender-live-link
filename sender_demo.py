#!/usr/bin/env python3
"""Live Link Motion 用の送信テストスクリプト（Blender の外で実行）。

使い方:
    python3 sender_demo.py [host] [port]

円軌道＋上下動の位置と、ゆるい回転を 30Hz で UDP/JSON 送信します。
Ctrl+C で停止。
"""
import json
import math
import socket
import sys
import time

host = sys.argv[1] if len(sys.argv) > 1 else "127.0.0.1"
port = int(sys.argv[2]) if len(sys.argv) > 2 else 8765

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
print(f"Sending to {host}:{port} (Ctrl+C to stop)")
t0 = time.monotonic()
try:
    while True:
        t = time.monotonic() - t0
        msg = {
            "pos": [
                1.6 * math.sin(t * 0.9),
                1.6 * math.cos(t * 0.9),
                0.6 + 0.5 * math.sin(t * 1.7),
            ],
            "rot_deg": [
                25.0 * math.sin(t * 0.8),
                0.0,
                40.0 * math.sin(t * 0.3),
            ],
        }
        sock.sendto(json.dumps(msg).encode("utf-8"), (host, port))
        time.sleep(1.0 / 30.0)
except KeyboardInterrupt:
    print("stopped")
