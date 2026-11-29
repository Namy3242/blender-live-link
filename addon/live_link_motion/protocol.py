"""Live Link Motion の受信パケット解析（bpy 非依存・単体テスト可能）。

パケット形式（JSON, UDP）:
{
  "pos": [x, y, z],                          // Target オブジェクトの位置
  "rot_deg": [rx, ry, rz],                   // Target のオイラー角（度, XYZ）
  "objects": {                               // 名前指定で複数オブジェクト（工作機械の軸など）
    "axis_X": {"pos": [x, y, z], "rot_deg": [rx, ry, rz]}
  },
  "joints_deg": {"J1": 30.0, "J2": -15.0},   // 関節角（度）。ボーン名と一致させる
  "bones": {                                 // ボーン個別指定（軸指定 or オイラー）
    "upper_arm": {"axis": "Z", "deg": 45.0},
    "hand": [rx, ry, rz]
  },
  "targets": {                               // ターゲット別指定（キー＝オブジェクト名）
    "RobotA": {"joints_deg": {"J1": 30.0}},  // 中身は pos/rot_deg/joints_deg/bones
    "RobotB": {"joints_deg": {"J1": -10.0}}
  }
}

parse_packet は正規化した dict を返す。解釈できない場合は None。
"""

import json

_AXES = ("X", "Y", "Z")


def _vec3(value):
    if isinstance(value, (list, tuple)) and len(value) == 3:
        try:
            return (float(value[0]), float(value[1]), float(value[2]))
        except (TypeError, ValueError):
            return None
    return None


def _float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_channels(msg):
    """pos / rot_deg / joints_deg / bones を正規化する（targets の中身にも使う）。"""
    out = {}

    pos = _vec3(msg.get("pos"))
    if pos is not None:
        out["pos"] = pos
    rot = _vec3(msg.get("rot_deg"))
    if rot is not None:
        out["rot_deg"] = rot

    joints = msg.get("joints_deg")
    if isinstance(joints, dict):
        parsed_joints = {}
        for name, deg in joints.items():
            d = _float(deg)
            if d is not None:
                parsed_joints[str(name)] = d
        if parsed_joints:
            out["joints_deg"] = parsed_joints

    bones = msg.get("bones")
    if isinstance(bones, dict):
        parsed_bones = {}
        for name, spec in bones.items():
            if isinstance(spec, dict):
                axis = str(spec.get("axis", "Z")).upper()
                d = _float(spec.get("deg"))
                if axis in _AXES and d is not None:
                    parsed_bones[str(name)] = {"axis": axis, "deg": d}
            else:
                r = _vec3(spec)
                if r is not None:
                    parsed_bones[str(name)] = {"rot_deg": r}
        if parsed_bones:
            out["bones"] = parsed_bones

    return out


def parse_packet(data):
    """bytes/str の JSON を受け取り、正規化済み dict か None を返す。"""
    if isinstance(data, (bytes, bytearray)):
        try:
            data = data.decode("utf-8")
        except UnicodeDecodeError:
            return None
    try:
        msg = json.loads(data)
    except (ValueError, TypeError):
        return None
    if not isinstance(msg, dict):
        return None

    out = _parse_channels(msg)

    objects = msg.get("objects")
    if isinstance(objects, dict):
        parsed_objects = {}
        for name, spec in objects.items():
            if not isinstance(spec, dict):
                continue
            entry = {}
            p = _vec3(spec.get("pos"))
            if p is not None:
                entry["pos"] = p
            r = _vec3(spec.get("rot_deg"))
            if r is not None:
                entry["rot_deg"] = r
            if entry:
                parsed_objects[str(name)] = entry
        if parsed_objects:
            out["objects"] = parsed_objects

    targets = msg.get("targets")
    if isinstance(targets, dict):
        parsed_targets = {}
        for name, sub in targets.items():
            if not isinstance(sub, dict):
                continue
            entry = _parse_channels(sub)
            if entry:
                parsed_targets[str(name)] = entry
        if parsed_targets:
            out["targets"] = parsed_targets

    return out if out else None
