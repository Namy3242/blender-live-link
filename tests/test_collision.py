"""collision.py の単体テスト（bpy 不要）。

実行: python3 tests/test_collision.py
"""

import math
import os
import sys

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "addon", "live_link_motion"),
)

import collision  # noqa: E402

FAILED = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILED.append(name)


def close(a, b, eps=1e-9):
    return abs(a - b) <= eps


# --- segment-segment distance ---
d = collision.segment_segment_distance(
    (0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0)
)
check("parallel segments distance 1", close(d, 1.0))

d = collision.segment_segment_distance(
    (0, 0, 0), (2, 0, 0), (1, -1, 0), (1, 1, 0)
)
check("crossing segments distance 0", close(d, 0.0))

d = collision.segment_segment_distance(
    (0, 0, 0), (1, 0, 0), (0.5, 1, 1), (0.5, 1, 2)
)
check("skew segments distance sqrt(2)", close(d, math.sqrt(2.0)))

d = collision.segment_segment_distance(
    (0, 0, 0), (1, 0, 0), (3, 0, 0), (4, 0, 0)
)
check("collinear separated distance 2", close(d, 2.0))

d = collision.segment_segment_distance(
    (0, 0, 0), (0, 0, 0), (0, 3, 0), (0, 4, 0)
)
check("degenerate point-segment distance 3", close(d, 3.0))

d = collision.segment_segment_distance(
    (1, 1, 1), (1, 1, 1), (1, 1, 4), (1, 1, 4)
)
check("two points distance 3", close(d, 3.0))

# --- point-segment distance ---
d = collision.point_segment_distance((0, 1, 0), (0, 0, 0), (2, 0, 0))
check("point-segment perpendicular 1", close(d, 1.0))

d = collision.point_segment_distance((5, 0, 0), (0, 0, 0), (2, 0, 0))
check("point-segment beyond end 3", close(d, 3.0))

# --- check_collisions: self collision ---
cap_a = {
    "name": "J1", "owner": "Arm", "parent": None,
    "a": (0, 0, 0), "b": (0, 0, 0.5), "r": 0.06,
}
cap_b = {
    "name": "J2", "owner": "Arm", "parent": "J1",
    "a": (0, 0, 0.5), "b": (0, 0, 1.0), "r": 0.06,
}
cap_c = {
    "name": "J3", "owner": "Arm", "parent": "J2",
    "a": (0, 0, 1.0), "b": (0.05, 0, 1.0), "r": 0.06,
}
hits = collision.check_collisions([cap_a, cap_b, cap_c], [], 0.05)
check("adjacent parent-child pairs skipped", hits == [])

# J3 folded back onto J1: segment near J1's segment
cap_c_fold = dict(cap_c)
cap_c_fold["a"] = (0.05, 0, 0.25)
cap_c_fold["b"] = (0.05, 0, 0.45)
hits = collision.check_collisions([cap_a, cap_b, cap_c_fold], [], 0.05)
check(
    "folded arm self-collision detected",
    len(hits) == 1
    and hits[0]["level"] == "collision"
    and hits[0]["a"].endswith("J1")
    and hits[0]["b"].endswith("J3"),
)

# warning band: clearance between 0 and warn_margin
cap_far = dict(cap_c)
cap_far["a"] = (0.16, 0, 0.1)
cap_far["b"] = (0.16, 0, 0.4)
hits = collision.check_collisions([cap_a, cap_far], [], 0.05)
check(
    "warning when clearance in margin",
    len(hits) == 1 and hits[0]["level"] == "warning",
)

hits = collision.check_collisions([cap_a, cap_far], [], 0.01)
check("no hit when margin smaller than clearance", hits == [])

# --- check_collisions: obstacle sphere ---
obs = {"name": "Cube", "center": (0.1, 0, 0.25), "r": 0.05}
hits = collision.check_collisions([cap_a], [obs], 0.05)
check(
    "obstacle collision detected",
    len(hits) == 1
    and hits[0]["b"] == "Cube"
    and hits[0]["level"] == "collision",
)

obs_far = {"name": "Cube", "center": (1.0, 0, 0.25), "r": 0.05}
hits = collision.check_collisions([cap_a], [obs_far], 0.05)
check("far obstacle no hit", hits == [])

# --- different owners are checked even if 'parent' name matches ---
cap_other = {
    "name": "J2", "owner": "Arm2", "parent": "J1",
    "a": (0.02, 0, 0.1), "b": (0.02, 0, 0.4), "r": 0.06,
}
hits = collision.check_collisions([cap_a, cap_other], [], 0.05)
check("cross-armature pair is checked", len(hits) == 1)

# --- summarize ---
s = collision.summarize([])
check("summarize empty ok", s["level"] == "ok" and s["count"] == 0)
s = collision.summarize(
    [{"a": "x", "b": "y", "clearance": -0.01, "level": "collision"}]
)
check("summarize collision", s["level"] == "collision" and s["count"] == 1)

print()
if FAILED:
    print(f"{len(FAILED)} FAILED")
    sys.exit(1)
print("ALL PASSED")
