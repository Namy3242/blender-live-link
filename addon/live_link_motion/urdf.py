"""URDF の解析と座標変換（bpy 非依存・単体テスト可能）。

parse_urdf(xml_text) -> モデル dict:
{
  "name": str,
  "links": {link名: {"visuals": [visual, ...]}},
  "joints": [joint, ...],          # 定義順
  "root": root の link 名,
}
visual = {"kind": "box"/"cylinder"/"sphere"/"mesh",
          "size": (x, y, z) | None, "radius": float | None,
          "length": float | None, "filename": str | None,
          "scale": (x, y, z), "xyz": (...), "rpy": (...)}
joint  = {"name", "type", "parent", "child",
          "xyz", "rpy", "axis", "limit_lower", "limit_upper"}

座標系は URDF 標準（Z-up、右手系）。回転行列は 3x3 の tuple-of-tuples、
RPY は固定軸ロール・ピッチ・ヨー（R = Rz(yaw) @ Ry(pitch) @ Rx(roll)）。
"""

import math
import xml.etree.ElementTree as ET

IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
ZERO = (0.0, 0.0, 0.0)


def _floats(text, count, default):
    if text is None:
        return default
    try:
        values = tuple(float(v) for v in text.split())
    except ValueError:
        return default
    if len(values) != count:
        return default
    return values


def _origin(elem):
    """<origin xyz rpy> を (xyz, rpy) で返す。なければ原点。"""
    if elem is None:
        return ZERO, ZERO
    return (
        _floats(elem.get("xyz"), 3, ZERO),
        _floats(elem.get("rpy"), 3, ZERO),
    )


# ---------------------------------------------------------------------------
# 行列ユーティリティ
# ---------------------------------------------------------------------------
def rpy_to_matrix(rpy):
    roll, pitch, yaw = rpy
    cr, sr = math.cos(roll), math.sin(roll)
    cp, sp = math.cos(pitch), math.sin(pitch)
    cy, sy = math.cos(yaw), math.sin(yaw)
    # Rz(yaw) @ Ry(pitch) @ Rx(roll)
    return (
        (cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr),
        (sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr),
        (-sp, cp * sr, cp * cr),
    )


def mat_mul(a, b):
    return tuple(
        tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3))
        for i in range(3)
    )


def mat_vec(a, v):
    return tuple(sum(a[i][k] * v[k] for k in range(3)) for i in range(3))


def vec_add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def compose(parent, xyz, rpy):
    """親フレーム (R, p) に origin (xyz, rpy) を合成した (R, p) を返す。"""
    parent_r, parent_p = parent
    r = mat_mul(parent_r, rpy_to_matrix(rpy))
    p = vec_add(parent_p, mat_vec(parent_r, xyz))
    return r, p


# ---------------------------------------------------------------------------
# パース
# ---------------------------------------------------------------------------
def _parse_visual(visual_elem):
    geometry = visual_elem.find("geometry")
    if geometry is None:
        return None
    xyz, rpy = _origin(visual_elem.find("origin"))
    visual = {
        "kind": None,
        "size": None,
        "radius": None,
        "length": None,
        "filename": None,
        "scale": (1.0, 1.0, 1.0),
        "xyz": xyz,
        "rpy": rpy,
    }
    box = geometry.find("box")
    cylinder = geometry.find("cylinder")
    sphere = geometry.find("sphere")
    mesh = geometry.find("mesh")
    if box is not None:
        visual["kind"] = "box"
        visual["size"] = _floats(box.get("size"), 3, (0.1, 0.1, 0.1))
    elif cylinder is not None:
        visual["kind"] = "cylinder"
        try:
            visual["radius"] = float(cylinder.get("radius", 0.05))
            visual["length"] = float(cylinder.get("length", 0.1))
        except ValueError:
            visual["radius"], visual["length"] = 0.05, 0.1
    elif sphere is not None:
        visual["kind"] = "sphere"
        try:
            visual["radius"] = float(sphere.get("radius", 0.05))
        except ValueError:
            visual["radius"] = 0.05
    elif mesh is not None:
        visual["kind"] = "mesh"
        visual["filename"] = mesh.get("filename", "")
        visual["scale"] = _floats(mesh.get("scale"), 3, (1.0, 1.0, 1.0))
    else:
        return None
    return visual


def parse_urdf(xml_text):
    """URDF の XML 文字列をモデル dict に変換する。不正な場合は ValueError。"""
    root_elem = ET.fromstring(xml_text)
    if root_elem.tag != "robot":
        raise ValueError("URDF ではありません（<robot> が見つかりません）")

    links = {}
    for link_elem in root_elem.findall("link"):
        name = link_elem.get("name")
        if not name:
            continue
        visuals = []
        for visual_elem in link_elem.findall("visual"):
            visual = _parse_visual(visual_elem)
            if visual is not None:
                visuals.append(visual)
        links[name] = {"visuals": visuals}

    joints = []
    child_links = set()
    for joint_elem in root_elem.findall("joint"):
        parent_elem = joint_elem.find("parent")
        child_elem = joint_elem.find("child")
        if parent_elem is None or child_elem is None:
            continue
        xyz, rpy = _origin(joint_elem.find("origin"))
        axis_elem = joint_elem.find("axis")
        axis = (
            _floats(axis_elem.get("xyz"), 3, (1.0, 0.0, 0.0))
            if axis_elem is not None
            else (1.0, 0.0, 0.0)
        )
        limit_elem = joint_elem.find("limit")
        lower = upper = None
        if limit_elem is not None:
            try:
                lower = float(limit_elem.get("lower"))
            except (TypeError, ValueError):
                lower = None
            try:
                upper = float(limit_elem.get("upper"))
            except (TypeError, ValueError):
                upper = None
        joint = {
            "name": joint_elem.get("name", ""),
            "type": joint_elem.get("type", "fixed"),
            "parent": parent_elem.get("link", ""),
            "child": child_elem.get("link", ""),
            "xyz": xyz,
            "rpy": rpy,
            "axis": axis,
            "limit_lower": lower,
            "limit_upper": upper,
        }
        joints.append(joint)
        child_links.add(joint["child"])

    roots = [name for name in links if name not in child_links]
    if not roots:
        raise ValueError("ルートリンクが見つかりません（循環した関節ツリー？）")
    return {
        "name": root_elem.get("name", "URDFRobot"),
        "links": links,
        "joints": joints,
        "root": roots[0],
    }


# ---------------------------------------------------------------------------
# フレーム計算
# ---------------------------------------------------------------------------
def link_frames(model):
    """全リンクのワールドフレーム {link名: (R, p)} を返す。

    URDF では、子リンクのフレーム＝その親関節のフレーム。
    """
    frames = {model["root"]: (IDENTITY, ZERO)}
    children = {}
    for joint in model["joints"]:
        children.setdefault(joint["parent"], []).append(joint)
    queue = [model["root"]]
    while queue:
        link = queue.pop(0)
        for joint in children.get(link, []):
            frames[joint["child"]] = compose(
                frames[link], joint["xyz"], joint["rpy"]
            )
            queue.append(joint["child"])
    return frames


def joint_frames(model):
    """全関節の {関節名: (R, p, axis_world)} を返す。"""
    frames = link_frames(model)
    out = {}
    for joint in model["joints"]:
        frame = compose(frames[joint["parent"]], joint["xyz"], joint["rpy"])
        r, p = frame
        out[joint["name"]] = (r, p, mat_vec(r, joint["axis"]))
    return out
