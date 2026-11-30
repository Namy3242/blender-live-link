"""干渉チェックの Blender 連携（メインスレッド専用）。

collision.py の純粋計算へ、対象アーマチュアのボーンをカプセルとして、
Obstacles に登録されたオブジェクトを外接球として渡す。
結果は state.runtime["collision"] に置き、パネルが表示する。
ヒットしたボーンはボーンカラーでハイライトする
（collision = THEME01、warning = THEME02。実際の色味はテーマ依存）。
"""

import bpy
from mathutils import Vector

from . import collision, drivers, state


def _bone_world_segment(arm, pbone):
    mw = arm.matrix_world
    return tuple(mw @ pbone.head), tuple(mw @ pbone.tail)


def collect_capsules(settings):
    capsules = []
    for arm in drivers.collect_targets(settings):
        if arm.type != "ARMATURE":
            continue
        for pbone in arm.pose.bones:
            a, b = _bone_world_segment(arm, pbone)
            capsules.append(
                {
                    "name": pbone.name,
                    "owner": arm.name,
                    "parent": pbone.parent.name if pbone.parent else None,
                    "a": a,
                    "b": b,
                    "r": settings.link_radius,
                }
            )
    return capsules


def _bounding_sphere(obj, fallback_radius):
    mw = obj.matrix_world
    bound_box = getattr(obj, "bound_box", None)
    if bound_box is not None and len(bound_box) == 8:
        corners = [mw @ Vector(corner) for corner in bound_box]
        center = sum(corners, Vector()) / 8.0
        radius = max((corner - center).length for corner in corners)
        return {"name": obj.name, "center": tuple(center), "r": radius}
    return {"name": obj.name, "center": tuple(mw.translation), "r": fallback_radius}


def collect_obstacles(settings):
    target_names = {obj.name for obj in drivers.collect_targets(settings)}
    obstacles = []
    for item in getattr(settings, "obstacles", []):
        obj = item.obj
        if obj is None or obj.name in target_names:
            continue
        obstacles.append(_bounding_sphere(obj, settings.link_radius))
    return obstacles


def _resolve_bone(key):
    """ "アーマチュア名:ボーン名" から (armature, pbone) を引く。引けなければ None。"""
    owner, sep, bone_name = key.partition(":")
    if not sep:
        return None
    arm = bpy.data.objects.get(owner)
    if arm is None or arm.type != "ARMATURE":
        return None
    pbone = arm.pose.bones.get(bone_name)
    if pbone is None:
        return None
    return arm, pbone


def _apply_highlights(hits):
    """ヒットしたボーンへカラーを付け、ヒットから外れたボーンは元の色へ戻す。"""
    wanted = {}
    for hit in hits:
        for key in (hit["a"], hit["b"]):
            resolved = _resolve_bone(key)
            if resolved is None:
                continue
            arm, pbone = resolved
            ident = (arm.name, pbone.name)
            # collision を warning より優先する
            if wanted.get(ident) != "collision":
                wanted[ident] = hit["level"]

    colored = state.runtime["colored_bones"]
    for ident in list(colored):
        if ident not in wanted:
            arm = bpy.data.objects.get(ident[0])
            pbone = arm.pose.bones.get(ident[1]) if arm is not None else None
            if pbone is not None:
                pbone.color.palette = colored[ident]
            del colored[ident]

    for ident, level in wanted.items():
        arm = bpy.data.objects.get(ident[0])
        pbone = arm.pose.bones.get(ident[1]) if arm is not None else None
        if pbone is None:
            continue
        if ident not in colored:
            colored[ident] = pbone.color.palette
        pbone.color.palette = "THEME01" if level == "collision" else "THEME02"


def clear_highlights():
    """全ボーンのハイライトを元に戻し、結果表示も消す。"""
    colored = state.runtime["colored_bones"]
    for (arm_name, bone_name), palette in list(colored.items()):
        arm = bpy.data.objects.get(arm_name)
        pbone = arm.pose.bones.get(bone_name) if arm is not None else None
        if pbone is not None:
            pbone.color.palette = palette
    state.runtime["colored_bones"] = {}
    state.runtime["collision"] = None


def _tag_redraw():
    wm = bpy.context.window_manager
    if wm is None:
        return
    for window in wm.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


def run_check(settings):
    """現在の姿勢で干渉チェックを1回行い、結果 dict を返す。"""
    bpy.context.view_layer.update()
    capsules = collect_capsules(settings)
    obstacles = collect_obstacles(settings)
    hits = collision.check_collisions(capsules, obstacles, settings.warn_distance)
    summary = collision.summarize(hits)
    result = {
        "level": summary["level"],
        "count": summary["count"],
        "worst": summary["worst"],
        "capsules": len(capsules),
    }
    state.runtime["collision"] = result
    _apply_highlights(hits)
    _tag_redraw()
    return result
