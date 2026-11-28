"""UDP 受信スレッド。bpy には一切触らない。"""

import socket

from . import protocol, state


def udp_thread(port, stop_event):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind(("0.0.0.0", port))
    except OSError as exc:
        state.runtime["last_error"] = f"UDP bind failed: {exc}"
        return
    sock.settimeout(0.25)
    state.runtime["sock"] = sock
    while not stop_event.is_set():
        try:
            data, _addr = sock.recvfrom(65535)
        except socket.timeout:
            continue
        except OSError:
            break
        sample = protocol.parse_packet(data)
        if sample is not None:
            state.set_latest(sample)
    try:
        sock.close()
    except OSError:
        pass
    state.runtime["sock"] = None
