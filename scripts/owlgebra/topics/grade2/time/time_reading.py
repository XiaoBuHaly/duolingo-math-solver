#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""算术 · 认识时间（钟表）handler。文本解析在 clock_text.py，截图读钟/拖针在 clock_vision.py。

「认识时间」是年级视图里的单元，不是学习主题，handler 归在算术下（priority=10 压过通用关键词）。
"""
import re
import time

try:
    import numpy as np
    from PIL import Image
except ImportError:          # 纯文本解析/路由的离线测试不需要图像依赖
    np = None
    Image = None

from ....base import *
from ....helpers import *
from ....registry import register
from .clock_text import *
from .clock_text import _angdiff, _near
from .clock_vision import *
from .clock_vision import _hand_tip, _pt, _shot_clock, _clock_state_tips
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

    def _settle(which, max_attempts=6):
        """把某根指针调到目标角度附近；返回最后一次读到的角度（非收敛判定，交给外层复核）。

        区分两种失败：
        - 拖了但指针没动（cur 几乎没变）→ 起得太短/太轻，用「先甩过 30° 再回拨」放大行程；
        - 指针动了只是差几度 → 直接朝目标小步修正，不甩过头（甩过头反而更容易被带偏）。
        """
        nonlocal cx, cy, hdeg, mdeg, htip, mtip
        tgt = tgt_m if which == "m" else tgt_h
        cur = mdeg if which == "m" else hdeg
        tol = 3.0 if which == "m" else 5.0
        for attempt in range(max_attempts):
            if _near(cur, tgt, tol=tol):
                return cur
            tip = mtip if which == "m" else htip
            if tip is None:
                print("  no tip for", which); return cur
            print("  [%s] try#%d tip r=%.0f cur=%.0f tgt=%.0f" % (which, attempt, tip[0], cur, tgt))
            prev_cur = cur
            _drag_hand_tip(cx, cy, tip, cur, tgt)
            got = _clock_state_tips(_shot_clock())
            if got:
                cx, cy, hdeg, mdeg, htip, mtip = got
                cur = mdeg if which == "m" else hdeg
                print("  after %s drag: hour %.0f min %.0f" % ("minute" if which == "m" else "hour", hdeg, mdeg))
            if abs((cur - prev_cur + 180) % 360 - 180) < 2 and not _near(cur, tgt, tol=tol):
                # 指针没跟着动：先甩过 30° 再回拨目标
                _drag_hand_tip(cx, cy, mtip if which == "m" else htip, cur, tgt + 30)
                got = _clock_state_tips(_shot_clock())
                if got:
                    cx, cy, hdeg, mdeg, htip, mtip = got
                    cur = mdeg if which == "m" else hdeg
        return cur

    # 时针随分针联动（像真钟）：先调分（会把时针带偏），再调时针，最后重新读屏核对两根针。
    # 判据：分针四舍五入正好 mm、时针接近目标角，且按两根针读出的时间等于目标时间。
    # 达不到就不返回 True（外层返回 False，不会点「检查」提交错题）。
    want_min = (hh % 12) * 60 + mm

    def _both_ok():
        return (_near(mdeg, tgt_m, 3) and _near(hdeg, tgt_h, 6)
                and clock_to_minutes(hdeg, mdeg) == want_min)

    for rnd in range(3):
        _settle("m")
        _settle("h")
        got = _clock_state_tips(_shot_clock())
        if got:
            cx, cy, hdeg, mdeg, htip, mtip = got
        print("  clock settle round %d: hour %.0f (tgt %.1f) min %.0f (tgt %d) read=%s"
              % (rnd, hdeg, tgt_h, mdeg, tgt_m, fmt_time(clock_to_minutes(hdeg, mdeg))))
        if _both_ok():
            return True
        # 下一轮换顺序「先时后分」试试：适用于先动时针不太推时针的场景
        if rnd == 0 and _near(hdeg, tgt_h, 6) and not _near(mdeg, tgt_m, 3):
            _settle("m")
            got = _clock_state_tips(_shot_clock())
            if got:
                cx, cy, hdeg, mdeg, htip, mtip = got
            if _both_ok():
                return True
    print("  clock: hands did not reach target; refusing to submit (hour %.0f tgt %.0f, min %.0f tgt %d)" % (hdeg, tgt_h, mdeg, tgt_m))
    return False


def _answers(els, val):
    """单框输入：统一走 base.fill_fields（首格自动聚焦不点、读屏校验、键盘兜底）。"""
    tfs = [e for e in els if e["type"] == "TextField"]
    if not tfs:
        return False
    return fill_fields(els, tfs[:1], [val])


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
    val = elapsed_answer(d, hh)
    print("  elapsed answer:", val)
    return _answers(els, val)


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
    # 统一走 fill_fields：首格自动聚焦、':' 键键盘回退、读屏校验都在里面
    return fill_fields(els, tfs[:1], [want])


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

