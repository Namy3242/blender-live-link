"""URDF からアーマチュア＋形状を自動構築する（bpy 依存）。

- 関節ごとにボーンを作り（名前＝URDF の関節名）、親子関係も再現する
- 各ボーンには関節メタデータ（ll_joint_type / ll_axis / ll_limit_*）を付け、
  drivers が joints_deg を関節軸まわりの回転（直動は移動）として解釈する
- リンクの visual はプリミティブ／メッシュで作り、親関節のボーンへ親子付けする
"""

import os

import bpy
from mathutils import Matrix, Vector

from . import urdf


def _matrix4(r, p):
    return Matrix(
        (
            (r[0][0], r[0][1], r[0][2], p[0]),
            (r[1][0], r[1][1], r[1][2], p[1]),
            (r[2][0], r[2][1], r[2][2], p[2]),
            (0.0, 0.0, 0.0, 1.0),
        )
    )


def _dist(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def _bone_tail(model, frames, jframes, joint):
    """ボーンの終端位置を決める：子リンク側の次関節→visual原点→関節フレームのZ方向。"""
    head = jframes[joint["name"]][1]
    for other in model["joints"]:
        if other["parent"] == joint["child"]:
            tail = jframes[other["name"]][1]
            if _dist(head, tail) > 1e-6:
                return tail
    link = model["links"].get(joint["child"], {"visuals": []})
    frame = frames[joint["child"]]
    for visual in link["visuals"]:
        _, vp = urdf.compose(frame, visual["xyz"], visual["rpy"])
        if _dist(head, vp) > 1e-6:
            return vp
    rj = jframes[joint["name"]][0]
    z_dir = (rj[0][2], rj[1][2], rj[2][2])
    return (
        head[0] + z_dir[0] * 0.25,
        head[1] + z_dir[1] * 0.25,
        head[2] + z_dir[2] * 0.25,
    )


def _resolve_mesh_path(filename, base_dir):
    if not filename:
        return None
    if filename.startswith("package://"):
        rest = filename[len("package://"):]
        parts = rest.split("/", 1)
        rel = parts[1] if len(parts) == 2 else parts[0]
        return os.path.normpath(os.path.join(os.path.dirname(base_dir), rel))
    if os.path.isabs(filename):
        return filename
    return os.path.normpath(os.path.join(base_dir, filename))


def _import_mesh(context, filepath, warnings):
    before = set(bpy.data.objects)
    ext = os.path.splitext(filepath)[1].lower()
    try:
        if ext == ".stl":
            try:
                bpy.ops.wm.stl_import(filepath=filepath)
            except (AttributeError, RuntimeError):
                bpy.ops.import_mesh.stl(filepath=filepath)
        elif ext == ".obj":
            bpy.ops.wm.obj_import(filepath=filepath)
        elif ext == ".dae":
            bpy.ops.wm.collada_import(filepath=filepath)
        elif ext in (".glb", ".gltf"):
            bpy.ops.import_scene.gltf(filepath=filepath)
        else:
            warnings.append(f"未対応のメッシュ形式です: {filepath}")
            return None
    except Exception as exc:  # インポート失敗時はプレースホルダで続行
        warnings.append(f"メッシュの読み込みに失敗: {filepath} ({exc})")
        return None
    new_meshes = [
        obj for obj in bpy.data.objects if obj not in before and obj.type == "MESH"
    ]
    return new_meshes[0] if new_meshes else None


def _create_visual(context, visual, base_dir, name, warnings):
    kind = visual["kind"]
    obj = None
    if kind == "box":
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        obj = context.view_layer.objects.active
    elif kind == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(radius=1.0, depth=1.0)
        obj = context.view_layer.objects.active
    elif kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0)
        obj = context.view_layer.objects.active
    elif kind == "mesh":
        path = _resolve_mesh_path(visual["filename"], base_dir)
        if path and os.path.exists(path):
            obj = _import_mesh(context, path, warnings)
        else:
            warnings.append(f"メッシュが見つかりません: {visual['filename']}")
        if obj is None:
            bpy.ops.mesh.primitive_cube_add(size=0.1)
            obj = context.view_layer.objects.active
    if obj is not None:
        obj.name = name
    return obj


def _scale_matrix(visual):
    if visual["kind"] == "box":
        s = visual["size"]
    elif visual["kind"] == "cylinder":
        s = (visual["radius"], visual["radius"], visual["length"])
    elif visual["kind"] == "sphere":
        s = (visual["radius"],) * 3
    else:
        s = visual["scale"]
    return Matrix.Diagonal((s[0], s[1], s[2], 1.0))


def _ordered_joints(model):
    """ルート側から順に（BFS）関節を並べる。"""
    children = {}
    for joint in model["joints"]:
        children.setdefault(joint["parent"], []).append(joint)
    ordered = []
    queue = [model["root"]]
    while queue:
        link = queue.pop(0)
        for joint in children.get(link, []):
            ordered.append(joint)
            queue.append(joint["child"])
    return ordered


def build_robot(context, model, urdf_path):
    """モデルからアーマチュアと形状を作り、Target に設定する。(arm_obj, warnings)"""
    warnings = []
    frames = urdf.link_frames(model)
    jframes = urdf.joint_frames(model)
    name = model["name"] or "URDFRobot"
    ordered = _ordered_joints(model)
    parent_joint_of_link = {j["child"]: j for j in model["joints"]}

    arm_data = bpy.data.armatures.new(name)
    arm_obj = bpy.data.objects.new(name, arm_data)
    context.collection.objects.link(arm_obj)
    context.view_layer.objects.active = arm_obj

    bpy.ops.object.mode_set(mode="EDIT")
    created = {}
    for joint in ordered:
        bone = arm_data.edit_bones.new(joint["name"])
        bone.head = jframes[joint["name"]][1]
        bone.tail = _bone_tail(model, frames, jframes, joint)
        parent_joint = parent_joint_of_link.get(joint["parent"])
        if parent_joint is not None:
            bone.parent = created[parent_joint["name"]]
            bone.use_connect = False
        created[joint["name"]] = bone
    bpy.ops.object.mode_set(mode="OBJECT")

    # 関節メタデータ：軸はボーンのレストフレーム基準へ変換して保存する
    for joint in ordered:
        pbone = arm_obj.pose.bones.get(joint["name"])
        if pbone is None:
            continue
        pbone["ll_joint_type"] = joint["type"]
        if joint["type"] in ("revolute", "continuous", "prismatic"):
            rest_inv = arm_data.bones[joint["name"]].matrix_local.to_3x3().inverted()
            axis_local = rest_inv @ Vector(jframes[joint["name"]][2])
            if axis_local.length > 0.0:
                axis_local.normalize()
            pbone["ll_axis"] = list(axis_local)
            if joint["limit_lower"] is not None:
                pbone["ll_limit_lower"] = joint["limit_lower"]
            if joint["limit_upper"] is not None:
                pbone["ll_limit_upper"] = joint["limit_upper"]

    # visual を各リンクの親関節ボーンへ親子付け（ルートリンク分は直下）
    base_dir = os.path.dirname(os.path.abspath(urdf_path))
    for joint in ordered:
        link_name = joint["child"]
        link = model["links"].get(link_name, {"visuals": []})
        bone = arm_data.bones[joint["name"]]
        for i, visual in enumerate(link["visuals"]):
            obj = _create_visual(
                context, visual, base_dir, f"{link_name}_{i}", warnings
            )
            if obj is None:
                continue
            vr, vp = urdf.compose(frames[link_name], visual["xyz"], visual["rpy"])
            obj.parent = arm_obj
            obj.parent_type = "BONE"
            obj.parent_bone = joint["name"]
            obj.matrix_parent_inverse = bone.matrix_local.inverted()
            obj.matrix_basis = _matrix4(vr, vp) @ _scale_matrix(visual)
    root_link = model["links"].get(model["root"], {"visuals": []})
    for i, visual in enumerate(root_link["visuals"]):
        obj = _create_visual(
            context, visual, base_dir, f"{model['root']}_{i}", warnings
        )
        if obj is None:
            continue
        vr, vp = urdf.compose(frames[model["root"]], visual["xyz"], visual["rpy"])
        obj.matrix_basis = _matrix4(vr, vp) @ _scale_matrix(visual)

    context.scene.live_link.target = arm_obj
    return arm_obj, warnings


def add_ik_controller(context, arm_obj):
    """最長チェーンの末端ボーンに IK を付け、IKTarget Empty を作る。

    (ik_obj, tip_bone_name, chain_count) を返す。失敗時は ValueError。
    """
    if arm_obj is None or arm_obj.type != "ARMATURE":
        raise ValueError("Target にアーマチュアを選んでください")

    def chain_len(bone):
        count = 0
        while bone is not None:
            count += 1
            bone = bone.parent
        return count

    bones = list(arm_obj.data.bones)
    tips = [b for b in bones if not b.children] or bones
    tip = max(tips, key=chain_len)
    count = chain_len(tip)

    ik_obj = bpy.data.objects.new("IKTarget", None)
    ik_obj.empty_display_type = "SPHERE"
    ik_obj.empty_display_size = 0.15
    context.collection.objects.link(ik_obj)
    ik_obj.location = arm_obj.matrix_world @ tip.head_local

    pbone = arm_obj.pose.bones[tip.name]
    constraint = pbone.constraints.new(type="IK")
    constraint.target = ik_obj
    constraint.chain_count = count
    return ik_obj, tip.name, count
