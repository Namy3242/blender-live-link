"""実行時状態（モジュールレベル）。

受信スレッドから触るため、RNA ではなく通常の dict に置く。
bpy へのアクセスはメインスレッド（タイマーコールバック）だけが行う。
"""

import threading

runtime = {
    "running": False,
    "thread": None,
    "sock": None,
    "stop_event": None,
    "latest": None,        # protocol.parse_packet の戻り値
    "lock": threading.Lock(),
    "start_time": 0.0,
    "packet_count": 0,
    "last_error": "",
    # 平滑化の現在値キャッシュ（キー: オブジェクト名 / ボーン名）
    "smooth_pos": {},
    "smooth_joint": {},
    # 動作開始前の姿勢スナップショット（リセット用）
    # objects: name -> (location, rotation_euler, rotation_mode)
    # bones:   (armature_name, bone_name) -> (rotation_euler, rotation_mode, rotation_quaternion, location)
    "snapshot_objects": {},
    "snapshot_bones": {},
    # 干渉チェックの最新結果（monitor.run_check が書く。None は未実施）
    "collision": None,
    # ハイライト中のボーン: (armature_name, bone_name) -> 元のパレット名
    "colored_bones": {},
}


def set_latest(sample):
    with runtime["lock"]:
        runtime["latest"] = sample
        runtime["packet_count"] += 1


def get_latest():
    with runtime["lock"]:
        return runtime["latest"]


def reset():
    with runtime["lock"]:
        runtime["latest"] = None
        runtime["packet_count"] = 0
    runtime["last_error"] = ""
    runtime["smooth_pos"] = {}
    runtime["smooth_joint"] = {}
    runtime["snapshot_objects"] = {}
    runtime["snapshot_bones"] = {}
