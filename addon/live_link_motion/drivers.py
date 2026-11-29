"""サンプルを Blender のオブジェクト／ボーンへ反映する（メインスレッド専用）。

ドライバの考え方:
- Object driver : Target + Additional Targets（複数可）+ "objects" の名前指定
- Bone driver   : ターゲット群のアーマチュア全て（産ロボの関節・キャラのリグ）
- Per-target    : "targets" の名前指定で、対象ごとに別の値（同報より優先）
"""

import math

import bpy
from mathutils import Quaternion, Vector

from . import state

_AXIS_INDEX = {"X": 0, "Y": 1, "Z": 2}
_EULER_MODES = {"XYZ", "XZY", "YXZ", "YZX", "ZXY", "ZYX"}


# ---------------------------------------------------------------------------
# スナップショット（動作前の姿勢保持とリセット）
# 初めて触るオブジェクト／ボーンは、変更する直前に現在値を記録する。
# ---------------------------------------------------------------------------
def _capture_object(obj):
    snap = state.runtime["snapshot_objects"]
    if obj.name not in snap:
        snap[obj.name] = (
            tuple(obj.location),
            tuple(obj.rotation_euler),
            obj.rotation_mode,
        )


def _capture_bone(armature, pbone):
    snap = state.runtime["snapshot_bones"]
    key = (armature.name, pbone.name)
    if key not in snap:
        snap[key] = (
            tuple(pbone.rotation_euler),
            pbone.rotation_mode,
            tuple(pbone.rotation_quaternion),
            tuple(pbone.location),
        )


def restore_snapshot():
    """記録済みの全オブジェクト／ボーンを開始前の姿勢に戻す。戻した件数を返す。"""
    count = 0
    for name, (loc, rot, mode) in state.runtime["snapshot_objects"].items():
        obj = bpy.data.objects.get(name)
        if obj is None:
            continue
        obj.rotation_mode = mode
        obj.location = loc
        obj.rotation_euler = rot
        count += 1
    for (arm_name, bone_name), (rot, mode, quat, loc) in state.runtime[
        "snapshot_bones"
    ].items():
        arm = bpy.data.objects.get(arm_name)
        if arm is None or arm.type != "ARMATURE":
            continue
        pbone = arm.pose.bones.get(bone_name)
        if pbone is None:
            continue
        pbone.rotation_mode = mode
        pbone.rotation_euler = rot
        pbone.rotation_quaternion = quat
        pbone.location = loc
        count += 1
    state.runtime["snapshot_objects"] = {}
    state.runtime["snapshot_bones"] = {}
    state.runtime["smooth_pos"] = {}
    state.runtime["smooth_joint"] = {}
    return count


def _smooth_vec(key, goal, keep):
    cache = state.runtime["smooth_pos"]
    cur = cache.get(key)
    if cur is None:
        cache[key] = goal
        return goal
    new = tuple(c + (g - c) * (1.0 - keep) for c, g in zip(cur, goal))
    cache[key] = new
    return new


def _smooth_scalar(key, goal, keep):
    cache = state.runtime["smooth_joint"]
    cur = cache.get(key)
    if cur is None:
        cache[key] = goal
        return goal
    new = cur + (goal - cur) * (1.0 - keep)
    cache[key] = new
    return new


def _apply_object(obj, spec, settings, key_prefix):
    _capture_object(obj)
    keep = max(0.0, min(0.95, settings.smoothing))
    if "pos" in spec:
        p = spec["pos"]
        goal = (p[0] * settings.scale, p[1] * settings.scale, p[2] * settings.scale)
        obj.location = _smooth_vec(key_prefix + obj.name, goal, keep)
    if "rot_deg" in spec and settings.apply_rotation:
        obj.rotation_euler = tuple(math.radians(a) for a in spec["rot_deg"])


def _apply_joint(armature, bone_name, axis, deg, settings):
    pbone = armature.pose.bones.get(bone_name)
    if pbone is None:
        return
    # URDF 由来の関節メタデータ（ll_joint_type / ll_axis）があればそれに従う
    joint_type = pbone["ll_joint_type"] if "ll_joint_type" in pbone else None
    if joint_type == "fixed":
        return
    _capture_bone(armature, pbone)
    keep = max(0.0, min(0.95, settings.smoothing))
    if joint_type in ("revolute", "continuous", "prismatic") and "ll_axis" in pbone:
        value = _smooth_scalar(f"{armature.name}:{bone_name}:ll", deg, keep)
        axis_vec = Vector(tuple(float(v) for v in pbone["ll_axis"]))
        if axis_vec.length > 0.0:
            axis_vec.normalize()
            if joint_type == "prismatic":
                # 直動関節: 値はメートルとして軸方向へ移動
                pbone.location = axis_vec * value
            else:
                # 回転関節: 関節軸まわりに値（度）だけ回転
                pbone.rotation_mode = "QUATERNION"
                pbone.rotation_quaternion = Quaternion(axis_vec, math.radians(value))
        return
    if pbone.rotation_mode not in _EULER_MODES:
        pbone.rotation_mode = "XYZ"
    value = _smooth_scalar(f"{armature.name}:{bone_name}:{axis}", deg, keep)
    euler = list(pbone.rotation_euler)
    euler[_AXIS_INDEX[axis]] = math.radians(value)
    pbone.rotation_euler = euler


def collect_targets(settings):
    """Target（主）＋ Additional Targets を、名前で重複を除き順序を保って返す。"""
    out = []
    seen = set()
    candidates = [settings.target]
    candidates += [item.obj for item in getattr(settings, "targets", [])]
    for obj in candidates:
        if obj is not None and obj.name not in seen:
            seen.add(obj.name)
            out.append(obj)
    return out


def _apply_bones(armature, sample, settings):
    """joints_deg / bones を1体のアーマチュアへ反映する。"""
    if "joints_deg" in sample:
        for name, deg in sample["joints_deg"].items():
            _apply_joint(armature, name, settings.joint_axis, deg, settings)
    if "bones" in sample:
        for name, spec in sample["bones"].items():
            if "rot_deg" in spec:
                pbone = armature.pose.bones.get(name)
                if pbone is not None:
                    _capture_bone(armature, pbone)
                    if pbone.rotation_mode not in _EULER_MODES:
                        pbone.rotation_mode = "XYZ"
                    pbone.rotation_euler = tuple(
                        math.radians(a) for a in spec["rot_deg"]
                    )
            else:
                _apply_joint(armature, name, spec["axis"], spec["deg"], settings)


def apply_sample(sample, settings):
    if sample is None:
        return

    targets = collect_targets(settings)

    # --- 全ターゲットへ（pos / rot_deg） ---
    if "pos" in sample or "rot_deg" in sample:
        spec = {}
        if "pos" in sample:
            spec["pos"] = sample["pos"]
        if "rot_deg" in sample:
            spec["rot_deg"] = sample["rot_deg"]
        for obj in targets:
            _apply_object(obj, spec, settings, "target:")

    # --- 名前指定オブジェクト（工作機械の軸・複数体） ---
    if settings.enable_objects and "objects" in sample:
        for name, spec in sample["objects"].items():
            obj = bpy.data.objects.get(name)
            if obj is not None:
                _apply_object(obj, spec, settings, "obj:")

    # --- ボーン（産ロボの関節 / キャラのリグ）: ターゲット群のアーマチュア全てへ ---
    armatures = [obj for obj in targets if obj.type == "ARMATURE"]
    if not armatures and (
        settings.enable_bones or "joints_deg" in sample or "bones" in sample
    ):
        found = _first_armature_with_bones(sample)
        if found is not None:
            armatures = [found]
    for armature in armatures:
        _apply_bones(armature, sample, settings)

    # --- ターゲット別指定（名前で宛先指定。同報の後に適用するので個別指定が優先） ---
    if "targets" in sample:
        for name, sub in sample["targets"].items():
            obj = bpy.data.objects.get(name)
            if obj is None:
                continue
            if "pos" in sub or "rot_deg" in sub:
                spec = {}
                if "pos" in sub:
                    spec["pos"] = sub["pos"]
                if "rot_deg" in sub:
                    spec["rot_deg"] = sub["rot_deg"]
                _apply_object(obj, spec, settings, "target:")
            if obj.type == "ARMATURE":
                _apply_bones(obj, sub, settings)


def _first_armature_with_bones(sample):
    """Target 未指定時、サンプルのボーン名を持つアーマチュアを探す。"""
    names = set()
    if "joints_deg" in sample:
        names.update(sample["joints_deg"].keys())
    if "bones" in sample:
        names.update(sample["bones"].keys())
    if not names:
        return None
    for obj in bpy.data.objects:
        if obj.type == "ARMATURE" and any(n in obj.pose.bones for n in names):
            return obj
    return None
