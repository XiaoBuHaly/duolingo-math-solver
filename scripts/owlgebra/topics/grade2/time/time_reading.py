#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""算术 · 认识时间（钟表）。「认识时间」是年级视图里的单元，不是学习主题，handler 归在算术下。"""
import re
import time

from ....base import *
from ....helpers import *


def parse_time_text(s):
    """'6:00' → 360（分钟数）；失败 None。"""
    m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", s or "")
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2))
    if mi >= 60 or h > 24:
        return None
    return (h % 12) * 60 + mi


def parse_clock_label(s):
    """'图为一块钟表，时针指向 8，分针指向 12' → 480（分钟数）；失败 None。"""
    mh = re.search(r"时针指向\s*(\d+)", s or "")
    mm = re.search(r"分针指向\s*(\d+)", s or "")
    if not mh or not mm:
        return None
    h = int(mh.group(1)) % 12
    mi = (int(mm.group(1)) % 12) * 5   # 分针指向 12 → 0 分，指向 1 → 5 分 …
    return h * 60 + mi


def solve_clock_pattern(opts, pairs):
    """「按规律找答案」的钟面变体：左列是时间文字，右列是钟面（a11y 读不到）。

    选项是两张钟面，可用 label 里的「时针指向 X，分针指向 Y」解析出时间。
    规律按「左列文字 = 右侧钟面」的对应关系取最后一行左侧的时间。
    """
    qleft = None
    for l, r in pairs:
        if "?" in (l + r) or "\uff1f" in (l + r):
            qleft = l
    if qleft is None:
        return None
    qv = parse_time_text(qleft)
    if qv is None:
        m = re.search(r"(\d+)\s*小时", qleft)
        if m:
            qv = (int(m.group(1)) % 12) * 60
    if qv is None:
        m = re.search(r"(\d+)\s*分钟", qleft)
        if m and int(m.group(1)) < 60:
            qv = int(m.group(1))          # 与 parse_clock_label 的 12:xx 等值（分钟数）
    parsed = [(b, t, parse_clock_label(t)) for b, t in opts]
    if qv is not None:
        for b, t, v in parsed:
            if v == qv:
                tap(b["cx"], b["cy"])
                return True
    # 兜底：左列时间等差数列的下一项
    lv = [parse_time_text(l) for l, _ in pairs]
    lv = [v for v in lv if v is not None]
    if len(lv) >= 2:
        nxt = lv[-1] + (lv[-1] - lv[-2])
        for b, t, v in parsed:
            if v == nxt:
                tap(b["cx"], b["cy"])
                return True
    return None


# ---------------- 「标出以下时间」：拖指针到目标时间 ----------------
import base64
import math
import os
import tempfile

import numpy as np
from PIL import Image

from ....registry import register

_CN = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
       "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def cn2int(s):
    """中文数字（≤99）→ int：'十'=10, '十五'=15, '二十'=20, '四十五'=45, '零五'=5。"""
    s = (s or "").strip()
    if not s:
        return None
    if s.isdigit():
        return int(s)
    if s[0] in ("零", "〇") and len(s) == 2 and s[1] in _CN:
        return _CN[s[1]]
    if "十" in s:
        a, b = s.split("十", 1)
        tens = _CN.get(a, None) if a else 1
        ones = _CN.get(b, 0) if b else 0
        if tens is None:
            return None
        return tens * 10 + ones
    if len(s) == 1 and s in _CN:
        return _CN[s]
    return None


def parse_cn_time(s):
    """'十点一刻' → (10, 15)；'三点半' → (3, 30)；'八点零五分' → (8, 5)；'差一刻两点' → (1, 45)。"""
    s = (s or "").strip().replace("时", "点").replace("：", ":")
    # 「差一刻两点」= 两点差一刻 = 1:45；「差五分三点」= 2:55
    m = re.match(r"^差(.*?)([零〇一二两三四五六七八九十\d]+点.*)$", s)
    if m:
        delta_s, rest = m.group(1), m.group(2)
        base = parse_cn_time(rest)
        if base:
            if "刻" in delta_s:
                k = cn2int(delta_s.replace("刻", "")) or 1
                delta = k * 15
            else:
                delta = cn2int(delta_s.replace("分", "")) or 0
            total = (base[0] * 60 + base[1] - delta) % 720
            return (total // 60 or 12, total % 60)
    m = re.match(r"^\s*(\d{1,2}):(\d{2})\s*$", s)
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.match(r"^(.*?)点(.*)$", s)
    if not m:
        return None
    hh = cn2int(m.group(1))
    rest = m.group(2).strip()
    if hh is None:
        return None
    if rest in ("", "整", "钟"):
        mm = 0
    elif rest == "半":
        mm = 30
    elif "刻" in rest:
        n = rest.replace("刻", "")
        k = cn2int(n) if n else 1
        if k is None:
            return None
        mm = k * 15
    elif rest.endswith("分"):
        mm = cn2int(rest[:-1])
    elif rest.endswith("分") is False and cn2int(rest) is not None:
        mm = cn2int(rest)
    else:
        return None
    if mm is None:
        return None
    return hh % 12, mm


def _shot_clock():
    d = call("screenshot", {"scale": 1})
    r = d.get("result", {})
    data = r.get("data") or r.get("image")
    p = os.path.join(tempfile.gettempdir(), "owlgebra_clock_%d.jpg" % os.getpid())
    open(p, "wb").write(base64.b64decode(data))
    return p


def _clock_state(path):
    """读钟面 → (cx, cy, hour_deg, minute_deg)；读不出 None。"""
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


def _near(a, b, tol=8):
    return abs((a - b + 180) % 360 - 180) <= tol


@register("标出以下时间", "set the time", topic="算术", priority=10)
def solve_set_clock(els, h=None):
    """读「十点一刻」→ 把钟面上的分针/时针拖到对应角度 → 返回 True（one_step 会点检查）。"""
    texts = [ev(e) for e in els if e["type"] == "StaticText" and 190 < e["cy"] < 300 and ev(e)]
    if not texts:
        # 变体：钟面 + 下方「时间数线」(6:00 7 8 9 10 11) → 把滑块拖到钟面所示时间
        return _set_clock_on_timeline(els)
    joined = "".join(texts).replace("＋", "+").replace("－", "-")
    m = re.search(r"(\d{1,2}):(\d{2})\s*([+\-])\s*(\d+)\s*(分|小时)", joined)
    if m:
        base = int(m.group(1)) * 60 + int(m.group(2))
        amt = int(m.group(4)) * (60 if m.group(5) == "小时" else 1)
        total = (base + amt) % 720 if m.group(3) == "+" else (base - amt) % 720
        tgt = (total // 60, total % 60)
        print("  clock expression:", joined, "->", "%d:%02d" % tgt)
    else:
        tgt = parse_cn_time(texts[0])
    if not tgt:
        print("  clock: cannot parse time", texts)
        return None
    hh, mm = tgt
    print("  clock target:", texts[0], "->", hh, mm)
    st = _clock_state_tips(_shot_clock())
    if not st:
        return None
    cx, cy, hdeg, mdeg, htip, mtip = st
    print("  clock state: center %.0f,%.0f hour %.0f min %.0f" % (cx, cy, hdeg, mdeg))
    tgt_m = (mm * 6) % 360
    tgt_h = ((hh % 12) * 30 + mm * 0.5) % 360          # 时针含分钟偏移（3:29 → 104.5°）

    def _settle(which):
        nonlocal cx, cy, hdeg, mdeg, htip, mtip
        tgt = tgt_m if which == "m" else tgt_h
        cur = mdeg if which == "m" else hdeg
        for attempt in range(4):
            if _near(cur, tgt, tol=4):
                return True
            tip = mtip if which == "m" else htip
            if tip is None:
                print("  no tip for", which); break
            print("  [%s] try#%d tip r=%.0f at (%d,%d) cur=%.0f tgt=%.0f" % (which, attempt, tip[0], tip[1], tip[2], cur, tgt))
            if attempt >= 1 and abs((tgt - cur + 180) % 360 - 180) < 20:
                # 小角度：从指尖甩过 30° 再回拨
                _drag_hand_tip(cx, cy, tip, cur, tgt + 30)
                got = _clock_state_tips(_shot_clock())
                if got:
                    cx, cy, hdeg, mdeg, htip, mtip = got
                    cur = mdeg if which == "m" else hdeg
            _drag_hand_tip(cx, cy, (mtip if which == "m" else htip) or tip, cur, tgt)
            got = _clock_state_tips(_shot_clock())
            if got:
                cx, cy, hdeg, mdeg, htip, mtip = got
                cur = mdeg if which == "m" else hdeg
                print("  after %s drag: hour %.0f min %.0f" % ("minute" if which == "m" else "hour", hdeg, mdeg))
        ok = _near(cur, tgt, tol=6)
        if not ok:
            print("  [%s] not settled: cur %.0f tgt %.0f" % (which, cur, tgt))
        return ok
    ok_m = _settle("m")
    ok_h = _settle("h")
    if not (ok_m and ok_h):
        print("  clock: hands did not reach target; refusing to submit")
        return False
    return True


# ---------------- 「过了多少小时？」：两个钟（开始/结束）读数求差 ----------------
def _blue_comps(a, y0, y1):
    from collections import deque
    m = (a[:, :, 2] > 150) & (a[:, :, 2] - a[:, :, 0] > 60)
    mm = np.zeros_like(m)
    mm[y0:y1] = m[y0:y1]
    H, W = mm.shape
    vis = np.zeros_like(mm, bool)
    comps = []
    for yy in range(y0, y1):
        for xx in range(W):
            if mm[yy, xx] and not vis[yy, xx]:
                q = deque([(yy, xx)]); vis[yy, xx] = True; pts = []
                while q:
                    py, px = q.popleft(); pts.append((py, px))
                    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        ny, nx = py + dy, px + dx
                        if 0 <= ny < H and 0 <= nx < W and mm[ny, nx] and not vis[ny, nx]:
                            vis[ny, nx] = True; q.append((ny, nx))
                if len(pts) < 80:
                    continue
                xs = [p[1] for p in pts]; ys = [p[0] for p in pts]
                w = max(xs) - min(xs) + 1; h = max(ys) - min(ys) + 1
                comps.append(dict(n=len(pts), cx=sum(xs) / len(xs), cy=sum(ys) / len(ys),
                                  fill=len(pts) / (w * h), pts=[(p[1], p[0]) for p in pts]))
    return comps


def read_two_clocks(path):
    """从截图读两个钟（开始/结束）→ [(cx, cy, hour_angle, minute_angle), …]（按 x 排序）。"""
    a = np.asarray(Image.open(path).convert("RGB")).astype(int)
    cl = _clocks_from_comps(a, 180, 470)
    if len(cl) != 2:
        return None
    cl.sort(key=lambda t: t[0])
    return cl


def _angdiff(a, b):
    return abs((a - b + 180) % 360 - 180)


def hour_minutes(hdeg, mdeg):
    """整点题的稳健读法：若一根针指向 12（±10°）→ 另一根就是时针（整点）。

    是整点 → 返回 hour*60；否则退回 clock_to_minutes。
    """
    dh = _angdiff(hdeg, 0.0); dm = _angdiff(mdeg, 0.0)
    if dm <= 10 and dh > 10:
        return (round(hdeg / 30.0) % 12) * 60
    if dh <= 10 and dm > 10:
        return (round(mdeg / 30.0) % 12) * 60
    if dh <= 10 and dm <= 10:
        return 0
    return clock_to_minutes(hdeg, mdeg)

def minute_value(hdeg, mdeg):
    """「这是多少分钟？」：分钟数 0–59。一根针指着 12 时，另一根就是分针（避免针长判反）。"""
    dh = _angdiff(hdeg, 0.0); dm = _angdiff(mdeg, 0.0)
    if dh <= 10 and dm > 10:
        return round(mdeg / 6.0) % 60
    if dm <= 10 and dh > 10:
        return round(hdeg / 6.0) % 60
    return round(mdeg / 6.0) % 60



def clock_to_minutes(hour_deg, minute_deg):
    minute = round(minute_deg / 6.0) % 60
    hour = round(hour_deg / 30.0 - minute / 60.0) % 12
    return hour * 60 + minute


def _answers(els, val):
    """在当前聚焦 TextField 里输入 val（先 tap 聚焦）。"""
    tfs = [e for e in els if e["type"] == "TextField"]
    if not tfs:
        return False
    tap(tfs[0]["cx"], tfs[0]["cy"])
    time.sleep(0.2)
    if type_text(str(val)) is None:
        return False
    return True


@register("过了多少", "how much time", "how many hours", "how many minutes", topic="算术", priority=10)
def solve_elapsed(els, h=None):
    hh = h or ""
    print("  elapsed:", hh)
    st = read_two_clocks(_shot_clock())
    if not st:
        print("  elapsed: cannot read two clocks")
        return None
    m0 = clock_to_minutes(st[0][2], st[0][3])
    m1 = clock_to_minutes(st[1][2], st[1][3])
    d = (m1 - m0) % (12 * 60)
    print("  clocks: %d -> %s, %d -> %s  diff=%d min" %
          (m0, "%02d:%02d" % (m0 // 60, m0 % 60), m1, "%02d:%02d" % (m1 // 60, m1 % 60), d))
    if "小时" in hh:
        val = d / 60.0
        if abs(val - round(val)) < 1e-6:
            val = int(round(val))
        else:
            val = ("%g" % round(val, 2))
    else:
        val = d if "分钟" in hh else (d // 60 if d % 60 == 0 else d)
    print("  elapsed answer:", val)
    return _answers(els, val)


# ---------------- 「选择匹配的选项」：屏幕上一个大钟 → 选对应时间的选项卡 ----------------
def _disks(comps):
    """钟心圆盘：填充率高（≈圆）、近方形、够大（排除数字/指针）。"""
    out = []
    for c in comps:
        xs = [p[0] for p in c["pts"]]; ys = [p[1] for p in c["pts"]]
        w = max(xs) - min(xs) + 1; h = max(ys) - min(ys) + 1
        if c["n"] >= 200 and c["fill"] >= 0.62 and 0.75 <= w / h <= 1.33:
            out.append(c)
    return out


def _hands_for_disk(comps, d):
    """一个钟盘的两根指针角度 → (hour_deg, minute_deg)；读不出返回 None。

    取半径 12..100 的大块（n≥150，小数字块不算）蓝像素，按角度 2-means 聚成两簇；
    短的是时针、长的是分针；角度取簇内圆形均值。
    """
    cx, cy = d["cx"], d["cy"]
    # 指针候选：钟心附近（<60px）最大的 2 个连通块（数字小块会被刷掉）
    cands = []
    for c in comps:
        if c is d:
            continue
        if c["n"] < 60:
            continue
        near = min(math.hypot(p[0] - cx, p[1] - cy) for p in c["pts"])
        if near <= 90:
            cands.append((c["n"], c))
    cands.sort(key=lambda t: -t[0])
    pts = []
    for _, c in cands[:2]:
        for p in c["pts"]:
            r = math.hypot(p[0] - cx, p[1] - cy)
            if 12 <= r <= 100:
                pts.append((p[0], p[1], r))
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

    返回 (cx, cy, hdeg, mdeg, htip, mtip)；tip = (x, y, r)。读不出返回 None。
    指尖直接来自聚类（每个簇里 r 最大的那个像素），不靠「角度 ± 窗口」去找，避免抓到旁边那根针。
    """
    a = np.asarray(Image.open(path).convert("RGB")).astype(int)
    comps = _blue_comps(a, 150, 700)
    disks = _disks(comps)
    if not disks:
        return None
    d = max(disks, key=lambda c: c["n"])
    cx, cy = d["cx"], d["cy"]
    cands = []
    for c in comps:
        if c is d or c["n"] < 60:
            continue
        near = min(math.hypot(p[0] - cx, p[1] - cy) for p in c["pts"])
        if near <= 90:
            cands.append((c["n"], c))
    cands.sort(key=lambda t: -t[0])
    pts = []
    for _, c in cands[:2]:
        for p in c["pts"]:
            r = math.hypot(p[0] - cx, p[1] - cy)
            if 12 <= r <= 100:
                pts.append((p[0], p[1], r))
    if len(pts) < 40:
        return None
    rmax = max(p[2] for p in pts)
    near = [q for q in pts if q[2] >= 0.6 * rmax]
    items = [(math.degrees(math.atan2(q[0] - cx, -(q[1] - cy))) % 360, q) for q in near]

    def cmean(g):
        sx = sum(math.sin(math.radians(t)) for t, _ in g)
        sy = sum(math.cos(math.radians(t)) for t, _ in g)
        return math.degrees(math.atan2(sx, sy)) % 360

    c = [min(i[0] for i in items), max(i[0] for i in items)]
    g = None
    for _ in range(8):
        g = [[], []]
        for t, q in items:
            k = 0 if abs((t - c[0] + 180) % 360 - 180) <= abs((t - c[1] + 180) % 360 - 180) else 1
            g[k].append((t, q))
        if not g[0] or not g[1]:
            return None
        c = [cmean(g[0]), cmean(g[1])]
    res = []
    for k in (0, 1):
        tip = max(g[k], key=lambda tq: tq[1][2])[1]
        res.append((tip[2], cmean(g[k]), (tip[2], tip[0], tip[1])))   # tip = (r, x, y)
    res.sort(key=lambda t: t[0])    # 短=时针, 长=分针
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


def fmt_time(minutes):
    hh = minutes // 60; mm = minutes % 60
    if hh == 0:
        hh = 12
    return "%d:%02d" % (hh, mm)


@register("选择匹配的选项", "select the matching", "choose the matching", topic="算术", priority=10)
def solve_clock_matching(els, h=None):
    opts = parse_options(els)
    if not opts:
        return None
    # 变体 B：上面是时间文字（9:15），选项是钟面（a11y: 「时针指向 X，分针指向 Y」）
    if any("时针" in t for _, t in opts):
        tgt = None
        for e in els:
            if e["type"] == "StaticText" and e["cy"] < 420:
                v = parse_time_text(ev(e))
                if v is not None:
                    tgt = v
        if tgt is None:
            return None
        print("  clock matching (text→clocks): target", fmt_time(tgt))
        for b, t in opts:
            v = parse_clock_label(t)
            if v == tgt:
                tap(b["cx"], b["cy"])
                return True
        print("  no clock option matches", fmt_time(tgt), [parse_clock_label(t) for _, t in opts])
        return None
    if not any(":" in t for _, t in opts):
        return None
    a = np.asarray(Image.open(_shot_clock()).convert("RGB")).astype(int)
    clocks = _clocks_from_comps(a, 150, 500)
    if len(clocks) != 1:
        print("  clock matching: found", len(clocks), "clocks")
        return None
    cx, cy, hdeg, mdeg = clocks[0]
    mins = clock_to_minutes(hdeg, mdeg)
    want = fmt_time(mins)
    print("  clock matching: read %s (hour %.0f min %.0f)" % (want, hdeg, mdeg))
    for b, t in opts:
        t2 = t.strip().replace("：", ":")
        if t2 == want or t2.lstrip("0") == want:
            tap(b["cx"], b["cy"])
            return True
    print("  no option matches", want, [t for _, t in opts])
    return None


def _set_clock_on_timeline(els, mode="auto"):
    """钟面 + 时间数线变体：读钟面时间 → 在数线上把滑块拖到该时间。

    mode: "minutes" = 「这是多少分钟？」（读分钟数 0–60）；否则按小时/时刻读。
    """
    labels = [e for e in els if e["type"] == "StaticText" and 500 < e["cy"] < 620 and re.fullmatch(r"\d{1,2}(:\d{2})?", ev(e))]
    labels.sort(key=lambda e: e["x"])
    if len(labels) < 2:
        return None
    txts = [ev(e) for e in labels]
    has_colon = any(":" in t for t in txts)
    plain_max = max(int(t) for t in txts if ":" not in t) if any(":" not in t for t in txts) else 0
    vals = []
    for t in txts:
        if ":" in t:
            hh, mm = t.split(":")
            vals.append(int(hh) % 12 * 60 + int(mm))
        elif has_colon or plain_max <= 12:
            vals.append(int(t) * 60)       # 和 '5:00' 同一行的 6,7,8… 也是小时刻度
        else:
            vals.append(int(t))            # 分钟刻度
    xs = [e["cx"] for e in labels]
    a = np.asarray(Image.open(_shot_clock()).convert("RGB")).astype(int)
    clocks = _clocks_from_comps(a, 150, 520)
    if len(clocks) != 1:
        print("  timeline: clocks found", len(clocks))
        return None
    cx, cy, hdeg, mdeg = clocks[0]
    tgt = minute_value(hdeg, mdeg) if mode == "minutes" else hour_minutes(hdeg, mdeg)
    print("  timeline: clock %s (mode %s); ticks %s" % (fmt_time(clock_to_minutes(hdeg, mdeg)), mode, list(zip(vals, xs))))
    # 找滑块：下部最大的蓝色块
    comps = _blue_comps(a, 600, 760)
    if not comps:
        return None
    handle = max(comps, key=lambda c: c["n"])
    hx, hy = handle["cx"], handle["cy"]
    # 目标 x：刻度线性插值
    tx = None
    for i in range(len(vals) - 1):
        if vals[i] <= tgt <= vals[i + 1]:
            f = (tgt - vals[i]) / (vals[i + 1] - vals[i])
            tx = xs[i] + (xs[i + 1] - xs[i]) * f
            break
    if tx is None:
        print("  timeline: target out of range")
        return None
    pts = []
    for i in range(6):
        pts.append({"x": int(round(hx + (tx - hx) * i / 5)), "y": int(hy)})
    print("  timeline: drag handle %.0f -> %.0f (y %.0f)" % (hx, tx, hy))
    call("drag", {"points": pts, "duration": 0.8, "settle": False})
    time.sleep(0.3)
    return True


@register("这是几点", "what time is it", "what time", topic="算术", priority=10)
def solve_what_time(els, h=None):
    """钟面图 + 输入框 + 带「:」的数字键盘 → 读钟 → 输入 H:MM。"""
    a = np.asarray(Image.open(_shot_clock()).convert("RGB")).astype(int)
    clocks = _clocks_from_comps(a, 150, 470)
    if len(clocks) != 1:
        print("  what-time: clocks", len(clocks))
        return None
    cx, cy, hdeg, mdeg = clocks[0]
    mins = clock_to_minutes(hdeg, mdeg)
    want = fmt_time(mins)
    print("  what-time: read", want, "(hour %.0f min %.0f)" % (hdeg, mdeg))
    tfs = [e for e in els if e["type"] == "TextField"]
    if not tfs:
        return None
    tap(tfs[0]["cx"], tfs[0]["cy"])
    time.sleep(0.2)
    r = type_text(want)
    if r is None:
        # 回退：逐键输入（含 : 键）
        km = {ev(e): e for e in els if e["type"] == "Button" and ev(e) in list("0123456789:") and e["cy"] > 600}
        for ch in want:
            k = km.get(ch)
            if not k:
                print("  what-time: no key", ch); return False
            tap(k["cx"], k["cy"])
    return True


@register("这是多少小时", "how many hours is", topic="算术", priority=10)
def solve_hour_on_timeline(els, h=None):
    """钟面 + 0–12 小时数线：把滑块拖到钟面所示的整点。"""
    return _set_clock_on_timeline(els)


@register("这是多少分钟", "how many minutes is", topic="算术", priority=10)
def solve_minute_on_timeline(els, h=None):
    """钟面 + 0–60 分钟数线：把滑块拖到钟面所示的分钟。"""
    return _set_clock_on_timeline(els, mode="minutes")


@register("看看下图是多少小时", "看看下图是多少分钟", "多少小时，并填入", topic="算术", priority=10)
def solve_hours_from_pic(els, h=None):
    """钟面图 + 输入框：「看看下图是多少小时」→ 读钟 → 填小时数（12 点填 12）。"""
    a = np.asarray(Image.open(_shot_clock()).convert("RGB")).astype(int)
    cl = _clocks_from_comps(a, 150, 470)
    if len(cl) != 1:
        print("  hours-from-pic: clocks", len(cl))
        return None
    cx, cy, hdeg, mdeg = cl[0]
    if "分钟" in (h or ""):
        mm = minute_value(hdeg, mdeg)
        print("  hours-from-pic: clock minute", mm, "(hour %.0f min %.0f)" % (hdeg, mdeg))
        return _answers(els, str(mm))
    mins = hour_minutes(hdeg, mdeg)
    print("  hours-from-pic: clock", fmt_time(mins), "(hour %.0f min %.0f)" % (hdeg, mdeg))
    hh = mins // 60
    if mins % 60 != 0:
        val = "%g" % round(mins / 60.0, 2)
    else:
        val = str(12 if hh == 0 else hh)
    return _answers(els, val)
