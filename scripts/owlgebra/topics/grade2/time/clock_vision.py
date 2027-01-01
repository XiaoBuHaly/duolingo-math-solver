#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""认识时间 · 截图读钟与拖针（需要 numpy + Pillow；缺依赖时 _require_imaging 抛错）。

_blue_comps（屏幕蓝色连通域，run-length + 并查集）→ _disks（钟心圆盘）→ _hub_hand_pts（紧贴钟心的指针像素）
→ _hands_for_disk / _clock_state_tips（两根指针角度）→ _clocks_from_comps / read_two_clocks。
拖针：_drag_hand_tip（从指针 0.6r 处起手，沿弧线拖到目标角）。
"""
import base64
import math
import os
import tempfile
import time

from ....base import call

try:
    import numpy as np
    from PIL import Image
except ImportError:          # 纯文本解析/路由的离线测试不需要图像依赖
    np = None
    Image = None

__all__ = ["_require_imaging", "_shot_clock", "_clock_state", "_pt", "_drag_hand", "_hand_tip",
           "_drag_hand_tip", "_blue_comps", "read_two_clocks", "_disks", "_hub_hand_pts",
           "_hands_for_disk", "_clock_state_tips", "_clocks_from_comps"]

def _require_imaging():
    if np is None or Image is None:
        raise RuntimeError("numpy and Pillow are required for clock image recognition")


def _shot_clock():
    _require_imaging()
    d = call("screenshot", {"scale": 1})
    r = d.get("result", {})
    data = r.get("data") or r.get("image")
    p = os.path.join(tempfile.gettempdir(), "owlgebra_clock_%d.jpg" % os.getpid())
    open(p, "wb").write(base64.b64decode(data))
    return p


def _clock_state(path):
    """读钟面 → (cx, cy, hour_deg, minute_deg)；读不出 None。"""
    _require_imaging()
    a = np.asarray(Image.open(path).convert("RGB")).astype(int)
    comps = _blue_comps(a, 150, 700)
    disks = _disks(comps)
    if not disks:
        return None
    d = max(disks, key=lambda c: c["n"])
    hm = _hands_for_disk(comps, d)
    if hm is None:
        return None
    return d["cx"], d["cy"], hm[0], hm[1]


def _pt(cx, cy, r, deg):
    t = math.radians(deg)
    return int(round(cx + r * math.sin(t))), int(round(cy - r * math.cos(t)))


def _drag_hand(cx, cy, r, from_deg, to_deg, n=10, duration=0.9):
    d = (to_deg - from_deg + 180) % 360 - 180
    pts = []
    for i in range(n + 1):
        x, y = _pt(cx, cy, r, from_deg + d * i / n)
        pts.append({"x": x, "y": y})
    call("drag", {"points": pts, "duration": duration, "settle": False})
    time.sleep(0.35)


def _hand_tip(shot_path, cx, cy, deg, tol=8):
    """在钟面截图里找该角度（±tol°）方向上最远的蓝色像素 → (r, x, y) 或 None。用指尖抓更准。"""
    _require_imaging()
    a = np.asarray(Image.open(shot_path).convert("RGB")).astype(int)
    m = (a[:, :, 2] > 150) & (a[:, :, 2] - a[:, :, 0] > 60)
    H, W = m.shape
    best = None
    y0, y1 = max(0, int(cy - 100)), min(H, int(cy + 100))
    x0, x1 = max(0, int(cx - 100)), min(W, int(cx + 100))
    sub = np.argwhere(m[y0:y1, x0:x1])
    for dy, dx in sub:
        y = y0 + dy; x = x0 + dx
        r = math.hypot(x - cx, y - cy)
        if r < 12 or r > 100:
            continue
        ang = math.degrees(math.atan2(x - cx, -(y - cy))) % 360
        if abs((ang - deg + 180) % 360 - 180) <= tol:
            if best is None or r > best[0]:
                best = (r, int(x), int(y))
    return best


def _drag_hand_tip(cx, cy, tip, from_deg, to_deg, n=12, duration=0.9):
    """从指针上起手（起点 = 聚类角度 from_deg 上、0.6×tip 半径处），沿弧线拖到 to_deg。

    起点别贴着箭头边（会没反应），也别太靠中心（两针靠近时可能碰到另一根）。
    """
    r = min(max(tip[0] - 4, 18), 75)
    d = (to_deg - from_deg + 180) % 360 - 180
    grab_r = min(max(tip[0] * 0.6, 20), 60)
    x0, y0 = _pt(cx, cy, grab_r, from_deg)
    pts = [{"x": x0, "y": y0}]
    for i in range(1, n + 1):
        x, y = _pt(cx, cy, r, from_deg + d * i / n)
        pts.append({"x": x, "y": y})
    call("drag", {"points": pts, "duration": duration, "settle": False})
    time.sleep(0.35)


def _blue_comps(a, y0, y1):
    """屏幕蓝色连通域（4 邻接）列表：[{n, cx, cy, fill, pts=[(x,y),…]}]（n<80 的丢弃）。

    实现：numpy 按行求连续 run，相邻行的 run 有重叠就并查集合并，最后按 run 汇总像素。
    与老版逐像素 BFS 同 mask / 同 4 邻接 / 同 n<80 过滤、结果一致，但省掉 Python 逐像素循环。
    """
    _require_imaging()
    m = (a[:, :, 2] > 150) & (a[:, :, 2] - a[:, :, 0] > 60)
    H, W = m.shape
    mm = np.zeros_like(m)
    y0 = max(0, int(y0)); y1 = min(H, int(y1))
    mm[y0:y1] = m[y0:y1]
    rows = np.flatnonzero(mm.any(axis=1))
    runs = []            # [(y, x0, x1)] x1 exclusive
    row_runs = {}        # y -> [run_idx, …]
    for y in rows:
        row = mm[y].astype(np.int8)
        d = np.diff(np.concatenate(([0], row, [0])))
        idxs = []
        for s, e in zip(np.flatnonzero(d == 1).tolist(), np.flatnonzero(d == -1).tolist()):
            idxs.append(len(runs))
            runs.append((int(y), s, e))
        row_runs[int(y)] = idxs
    parent = list(range(len(runs)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for y, idxs in row_runs.items():
        nxt = row_runs.get(y + 1)
        if not nxt:
            continue
        i = j = 0
        while i < len(idxs) and j < len(nxt):
            a0, a1 = runs[idxs[i]][1], runs[idxs[i]][2]
            b0, b1 = runs[nxt[j]][1], runs[nxt[j]][2]
            if a0 < b1 and b0 < a1:
                ra, rb = find(idxs[i]), find(nxt[j])
                if ra != rb:
                    parent[ra] = rb
            if a1 <= b1:
                i += 1
            else:
                j += 1
    groups = {}
    for i, (y, s, e) in enumerate(runs):
        r = find(i)
        g = groups.get(r)
        if g is None:
            g = groups[r] = [0, 0.0, 0.0, W, -1, H, -1, []]   # n, sx, sy, minx, maxx, miny, maxy, pts
        ln = e - s
        g[0] += ln
        g[1] += (s + e - 1) * ln / 2.0
        g[2] += y * ln
        if s < g[3]: g[3] = s
        if e - 1 > g[4]: g[4] = e - 1
        if y < g[5]: g[5] = y
        if y > g[6]: g[6] = y
        g[7].extend((x, y) for x in range(s, e))
    comps = []
    for g in groups.values():
        n = g[0]
        if n < 80:
            continue
        w = g[4] - g[3] + 1
        h = g[6] - g[5] + 1
        comps.append(dict(n=n, cx=g[1] / n, cy=g[2] / n, fill=n / (w * h), pts=g[7]))
    return comps


def read_two_clocks(path):
    """从截图读两个钟（开始/结束）→ [(cx, cy, hour_angle, minute_angle), …]（按 x 排序）。"""
    a = np.asarray(Image.open(path).convert("RGB")).astype(int)
    cl = _clocks_from_comps(a, 180, 470)
    if len(cl) != 2:
        return None
    cl.sort(key=lambda t: t[0])
    return cl


def _disks(comps):
    """钟心圆盘：填充率高（≈圆）、近方形、够大（排除数字/指针）。"""
    out = []
    for c in comps:
        xs = [p[0] for p in c["pts"]]; ys = [p[1] for p in c["pts"]]
        w = max(xs) - min(xs) + 1; h = max(ys) - min(ys) + 1
        if c["n"] >= 200 and c["fill"] >= 0.62 and 0.75 <= w / h <= 1.33:
            out.append(c)
    return out


def _hub_hand_pts(comps, d):
    """只取从中心向外延伸的指针蓝块作为指针像素：(x, y, r)。

    区分指针与被高亮数字（如蓝色「11」「12」）靠的是连通块形状而不是绝对距离：
    指针从钟心附近向外伸长（最近像素/最远像素 = near/rmax ≈ 0.22–0.31），
    数字是浮在数字圈上的一小团（near/rmax ≈ 0.78–0.88）。
    旧实现取「90px 内最大的 2 块」，会把高亮数字当指针（11:00 曾被读成时针 355° 分针 6°）。
    两根针连成一整块时，用这一块里的全部像素做角度聚类即可。
    """
    cx, cy = d["cx"], d["cy"]
    pts = []
    for c in comps:
        if c is d or c["n"] < 40:
            continue
        rs = [math.hypot(p[0] - cx, p[1] - cy) for p in c["pts"]]
        near, rmax_c = min(rs), max(rs)
        if rmax_c < 25 or near > 45 or near > 0.45 * rmax_c:
            continue
        for p in c["pts"]:
            r = math.hypot(p[0] - cx, p[1] - cy)
            if 12 <= r <= 100:
                pts.append((p[0], p[1], r))
    return pts


def _hands_for_disk(comps, d):
    """一个钟盘的两根指针角度 → (hour_deg, minute_deg)；读不出返回 None。

    取紧贴钟心的蓝像素（见 _hub_hand_pts）按角度 2-means 聚成两簇；短的是时针、长的是分针。
    """
    cx, cy = d["cx"], d["cy"]
    pts = _hub_hand_pts(comps, d)
    if len(pts) < 40:
        return None
    rmax = max(p[2] for p in pts)
    near = [p for p in pts if p[2] >= 0.6 * rmax]
    angs = [(math.degrees(math.atan2(p[0] - cx, -(p[1] - cy))) % 360, p[2]) for p in near]

    def cmean(grp):
        sx = sum(math.sin(math.radians(t)) for t, _ in grp)
        sy = sum(math.cos(math.radians(t)) for t, _ in grp)
        return math.degrees(math.atan2(sx, sy)) % 360

    c = [min(angs, key=lambda t: t[0])[0], max(angs, key=lambda t: t[0])[0]]
    g = None
    for _ in range(8):
        g = [[], []]
        for t, r_ in angs:
            k = 0 if abs((t - c[0] + 180) % 360 - 180) <= abs((t - c[1] + 180) % 360 - 180) else 1
            g[k].append((t, r_))
        if not g[0] or not g[1]:
            return None
        c = [cmean(g[0]), cmean(g[1])]
    hands = sorted((max(r_ for _, r_ in g[k]), cmean(g[k])) for k in (0, 1))
    return hands[0][1], hands[1][1]


def _clock_state_tips(path):
    """和 _clock_state 一样读钟，但同时给出两根指针的指尖像素。

    返回 (cx, cy, hdeg, mdeg, htip, mtip)；tip = (r, x, y)。读不出返回 None。
    指尖直接来自聚类（每个簇里 r 最大的那个像素），不靠「角度 ± 窗口」去找，避免抓到旁边那根针。
    聚类用 numpy 向量化（原纯 Python 循环每次 ~2 万次 radians/abs，0.145s → 数十毫秒）。
    """
    a = np.asarray(Image.open(path).convert("RGB")).astype(int)
    comps = _blue_comps(a, 150, 700)
    disks = _disks(comps)
    if not disks:
        return None
    d = max(disks, key=lambda c: c["n"])
    cx, cy = d["cx"], d["cy"]
    pts = _hub_hand_pts(comps, d)
    if len(pts) < 40:
        return None
    rmax = max(p[2] for p in pts)
    near = [q for q in pts if q[2] >= 0.6 * rmax]
    arr = np.asarray(near, dtype=float)          # (N, 3): x, y, r
    xs, ys, rs = arr[:, 0], arr[:, 1], arr[:, 2]
    ang = np.degrees(np.arctan2(xs - cx, -(ys - cy))) % 360.0

    def cmean_np(mask):
        t = np.radians(ang[mask])
        return math.degrees(math.atan2(float(np.sin(t).sum()), float(np.cos(t).sum()))) % 360.0

    c = [float(ang.min()), float(ang.max())]
    m0 = None
    for _ in range(8):
        d0 = np.abs((ang - c[0] + 180.0) % 360.0 - 180.0)
        d1 = np.abs((ang - c[1] + 180.0) % 360.0 - 180.0)
        m0 = d0 <= d1
        if not m0.any() or m0.all():
            return None
        c = [cmean_np(m0), cmean_np(~m0)]
    res = []
    for mask in (m0, ~m0):
        i = int(np.argmax(rs[mask]))             # 簇内 r 最大的像素 = 指尖
        tip = (float(rs[mask][i]), float(xs[mask][i]), float(ys[mask][i]))   # (r, x, y)
        res.append((tip[0], cmean_np(mask), tip))
    res.sort(key=lambda t: t[0])                 # 短=时针, 长=分针
    hdeg, mdeg = res[0][1], res[1][1]
    return cx, cy, hdeg, mdeg, res[0][2], res[1][2]


def _clocks_from_comps(a, y0, y1):
    comps = _blue_comps(a, y0, y1)
    disks = _disks(comps)
    if not disks:
        return []
    disks.sort(key=lambda c: c["cx"])
    out = []
    for d in disks:
        hm = _hands_for_disk(comps, d)
        if hm is None:
            continue
        out.append((d["cx"], d["cy"], hm[0], hm[1]))
    return out

