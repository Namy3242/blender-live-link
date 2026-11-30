"""干渉チェックのコア計算（bpy 非依存・純粋なタプル演算）。

考え方:
- 各リンク（ボーン）を、ボーンの head→tail を軸とする「カプセル」
  （線分＋半径）で近似する。
- 障害物オブジェクトは外接球（中心＋半径）で近似する。
- 干渉判定は「表面同士のクリアランス」で見る:
    clearance > warn_margin            -> 問題なし
    0 < clearance <= warn_margin       -> warning（接近）
    clearance <= 0                     -> collision（干渉）
- 同じアーマチュア内の親子ボーン同士は常に接しているので判定から外す。
"""

import math

_EPS = 1e-12


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _len(a):
    return math.sqrt(_dot(a, a))


def _clamp01(x):
    return 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)


def point_segment_distance(p, a, b):
    """点 p と線分 a-b の最短距離。"""
    ab = _sub(b, a)
    denom = _dot(ab, ab)
    if denom <= _EPS:
        return _len(_sub(p, a))
    t = _clamp01(_dot(_sub(p, a), ab) / denom)
    closest = _add(a, _mul(ab, t))
    return _len(_sub(p, closest))


def segment_segment_distance(p1, q1, p2, q2):
    """線分 p1-q1 と線分 p2-q2 の最短距離（Ericson の最近接点法）。"""
    d1 = _sub(q1, p1)
    d2 = _sub(q2, p2)
    r = _sub(p1, p2)
    a = _dot(d1, d1)
    e = _dot(d2, d2)
    f = _dot(d2, r)
    if a <= _EPS and e <= _EPS:
        return _len(r)
    if a <= _EPS:
        t = _clamp01(f / e)
        c2 = _add(p2, _mul(d2, t))
        return _len(_sub(p1, c2))
    c = _dot(d1, r)
    if e <= _EPS:
        s = _clamp01(-c / a)
        c1 = _add(p1, _mul(d1, s))
        return _len(_sub(c1, p2))
    b = _dot(d1, d2)
    denom = a * e - b * b
    s = _clamp01((b * f - c * e) / denom) if denom > _EPS else 0.0
    t = (b * s + f) / e
    if t < 0.0:
        t = 0.0
        s = _clamp01(-c / a)
    elif t > 1.0:
        t = 1.0
        s = _clamp01((b - c) / a)
    c1 = _add(p1, _mul(d1, s))
    c2 = _add(p2, _mul(d2, t))
    return _len(_sub(c1, c2))


def _level(clearance, warn_margin):
    if clearance <= 0.0:
        return "collision"
    if clearance <= warn_margin:
        return "warning"
    return None


def check_collisions(capsules, obstacles, warn_margin):
    """干渉・接近リストをクリアランス昇順で返す。

    capsules : [{"name", "owner", "parent", "a", "b", "r"}]
        name はボーン名、owner はアーマチュア名、parent は親ボーン名（無ければ None）
    obstacles: [{"name", "center", "r"}]
    戻り値: [{"a", "b", "clearance", "level"}]（level は "collision" / "warning"）
    """
    hits = []

    for i in range(len(capsules)):
        ci = capsules[i]
        for j in range(i + 1, len(capsules)):
            cj = capsules[j]
            if ci["owner"] == cj["owner"] and (
                ci.get("parent") == cj["name"] or cj.get("parent") == ci["name"]
            ):
                continue  # 親子ボーンは常時接続しているので対象外
            d = segment_segment_distance(ci["a"], ci["b"], cj["a"], cj["b"])
            clearance = d - ci["r"] - cj["r"]
            level = _level(clearance, warn_margin)
            if level is not None:
                hits.append(
                    {
                        "a": f"{ci['owner']}:{ci['name']}",
                        "b": f"{cj['owner']}:{cj['name']}",
                        "clearance": clearance,
                        "level": level,
                    }
                )

    for cap in capsules:
        for obs in obstacles:
            d = point_segment_distance(obs["center"], cap["a"], cap["b"])
            clearance = d - cap["r"] - obs["r"]
            level = _level(clearance, warn_margin)
            if level is not None:
                hits.append(
                    {
                        "a": f"{cap['owner']}:{cap['name']}",
                        "b": obs["name"],
                        "clearance": clearance,
                        "level": level,
                    }
                )

    hits.sort(key=lambda h: h["clearance"])
    return hits


def summarize(hits):
    """ヒットリストから全体の状態を要約する。"""
    if not hits:
        return {"level": "ok", "count": 0, "worst": None}
    worst = hits[0]
    level = "collision" if worst["level"] == "collision" else "warning"
    return {"level": level, "count": len(hits), "worst": worst}
