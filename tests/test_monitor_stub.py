"""monitor.py の統合テスト（bpy / mathutils スタブ）。

実行: python3 tests/test_monitor_stub.py
"""

import os
import sys
import types

ADDON_DIR = os.path.join(os.path.dirname(__file__), "..", "addon")
sys.path.insert(0, ADDON_DIR)


# --- mathutils スタブ -------------------------------------------------------
class Vec(tuple):
    def __new__(cls, xyz=(0.0, 0.0, 0.0)):
        return super().__new__(cls, xyz)

    def __add__(self, other):
        return Vec(tuple(a + b for a, b in zip(self, other)))

    def __sub__(self, other):
        return Vec(tuple(a - b for a, b in zip(self, other)))

    def __truediv__(self, s):
        return Vec(tuple(a / s for a in self))

    @property
    def length(self):
        return sum(a * a for a in self) ** 0.5


class IdentityMatrix:
    def __matmul__(self, vec):
        return Vec(vec)

    @property
    def translation(self):
        return Vec((0.0, 0.0, 0.0))


mathutils = types.ModuleType("mathutils")
mathutils.Vector = Vec
mathutils.Quaternion = object
sys.modules["mathutils"] = mathutils


# --- bpy スタブ -------------------------------------------------------------
class FakeColor:
    def __init__(self):
        self.palette = "DEFAULT"


class FakePoseBone:
    def __init__(self, name, head, tail, parent=None):
        self.name = name
        self.head = Vec(head)
        self.tail = Vec(tail)
        self.parent = parent
        self.color = FakeColor()


class FakeBoneCollection:
    """Blender の bpy_prop_collection 風: イテレーションではボーン本体が返る。"""

    def __init__(self, bones):
        self._bones = {b.name: b for b in bones}

    def __iter__(self):
        return iter(self._bones.values())

    def __contains__(self, name):
        return name in self._bones

    def get(self, name, default=None):
        return self._bones.get(name, default)


class FakePose:
    def __init__(self, bones):
        self.bones = FakeBoneCollection(bones)


class FakeObject:
    def __init__(self, name, type="ARMATURE", bones=None, bound_box=None):
        self.name = name
        self.type = type
        self.matrix_world = IdentityMatrix()
        if bones is not None:
            self.pose = FakePose(bones)
        self.bound_box = bound_box


class FakeObjects(dict):
    def get(self, name, default=None):
        return super().get(name, default)


class FakeViewLayer:
    def update(self):
        pass


bpy = types.ModuleType("bpy")
bpy.data = types.SimpleNamespace(objects=FakeObjects())
bpy.context = types.SimpleNamespace(
    view_layer=FakeViewLayer(), window_manager=None
)
sys.modules["bpy"] = bpy

# パッケージの __init__.py（登録処理）を実行せずにサブモジュールだけ読み込む
_pkg = types.ModuleType("live_link_motion")
_pkg.__path__ = [os.path.join(ADDON_DIR, "live_link_motion")]
sys.modules["live_link_motion"] = _pkg

import live_link_motion.monitor as monitor  # noqa: E402
import live_link_motion.state as state  # noqa: E402
FAILED = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILED.append(name)


# J1 (base) と J3 が折り返して干渉する姿勢
j1 = FakePoseBone("J1", (0, 0, 0), (0, 0, 0.5))
j2 = FakePoseBone("J2", (0, 0, 0.5), (0, 0, 1.0), parent=j1)
j3 = FakePoseBone("J3", (0.03, 0, 0.2), (0.03, 0, 0.4), parent=j2)
arm = FakeObject("Arm", bones=[j1, j2, j3])
bpy.data.objects["Arm"] = arm


class Item:
    def __init__(self, obj):
        self.obj = obj


settings = types.SimpleNamespace(
    target=arm,
    targets=[],
    obstacles=[],
    link_radius=0.06,
    warn_distance=0.05,
)

result = monitor.run_check(settings)
check("folded pose -> collision", result["level"] == "collision")
check("3 capsules collected", result["capsules"] == 3)
check("J1 highlighted THEME01", j1.color.palette == "THEME01")
check("J3 highlighted THEME01", j3.color.palette == "THEME01")
check("J2 not highlighted", j2.color.palette == "DEFAULT")

# 姿勢を直して再チェックするとハイライトが戻る
j3.head = Vec((0, 0, 1.0))
j3.tail = Vec((0.3, 0, 1.0))
result = monitor.run_check(settings)
check("straight pose -> ok", result["level"] == "ok")
check("highlight restored", j1.color.palette == "DEFAULT"
      and j3.color.palette == "DEFAULT")

# 障害物（外接球）との干渉
cube = FakeObject(
    "Cube",
    type="MESH",
    bound_box=[(x, y, z) for x in (-0.1, 0.1) for y in (-0.1, 0.1)
               for z in (0.15, 0.35)],
)
bpy.data.objects["Cube"] = cube
settings.obstacles = [Item(cube)]
result = monitor.run_check(settings)
check("obstacle collision", result["level"] == "collision"
      and result["worst"]["b"] == "Cube")

monitor.clear_highlights()
check("clear_highlights restores", j1.color.palette == "DEFAULT")
check("clear_highlights clears result", state.runtime["collision"] is None)

print()
if FAILED:
    print(f"{len(FAILED)} FAILED")
    sys.exit(1)
print("ALL PASSED")
