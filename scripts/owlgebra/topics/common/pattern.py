#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""算术 · 按规律找答案 (solve_pattern)。"""
from ...base import *
from ...helpers import *
from ...registry import register


@register("规律", "pattern", topic="算术")
def solve_pattern(els, h=None):
    # 尺子图变体（用直尺测量单元）：左列是「长为 X 厘米的尺子」→ 用 a11y 的尺子长度直接解
    from ..grade2.measurement import ruler as _ruler
    if _ruler.looks_like(els):
        return _ruler.solve_pattern_ruler(els, h)
    # grid tokens: y between 180 and 480 (above options)
    grid = [e for e in els if e["type"] == "StaticText" and 170 < e["cy"] < 540 and ev(e)]
    grid.sort(key=lambda e: (round(e["cy"] / 40), e["x"]))
    rows = []
    for e in grid:
        if rows and abs(e["cy"] - rows[-1][0]["cy"]) < 30:
            rows[-1].append(e)
        else:
            rows.append([e])
    rowtxt = ["".join(ev(x) for x in r) for r in rows]
    print("  grid rows:", rowtxt)
    opts = parse_options(els)
    print("  options:", [t for _, t in opts])
    # 钟面变体：选项是「图为一块钟表，时针指向 X，分针指向 Y」→ 走 clock 解析
    if any("时针" in t for _, t in opts):
        from ..grade2.time.time_reading import solve_clock_pattern
        pairs = []
        for r in rows:
            left = "".join(ev(x) for x in r if x["cx"] < 196)
            right = "".join(ev(x) for x in r if x["cx"] >= 196)
            pairs.append((left, right))
        print("  clock pairs:", pairs)
        return solve_clock_pattern(opts, pairs)
    # find which row has ?
    qrow = None
    for i, r in enumerate(rowtxt):
        if "?" in r or "？" in r:
            qrow = i
    # collect known rows values: split each row into left part and right part by '=?'? In this UI, pairs are like "3" & "2+1" — combined string "32+1"
    # Use cell geometry: split tokens into left/right columns by x < 196
    pairs = []
    for r in rows:
        left = "".join(ev(x) for x in r if x["cx"] < 196)
        right = "".join(ev(x) for x in r if x["cx"] >= 196)
        pairs.append((left, right))
    print("  pairs:", pairs)
    # Strategy: compute candidate answers numerically
    cands = []
    known = [(l, r) for (l, r) in pairs if ("?" not in (l + r) and "\uff1f" not in (l + r))]
    lvals = [expr_value(l) for l, r in known]
    rvals = [expr_value(r.replace("?", "")) for l, r in known]
    # Determine the sequence; if left is numeric list and right values numeric:
    # 1) differences constant
    try:
        if all(v is not None for v in lvals) and all(v is not None for v in rvals) and len(known) >= 2:
            dl = [lvals[i+1] - lvals[i] for i in range(len(lvals)-1)]
            dr = [rvals[i+1] - rvals[i] for i in range(len(rvals)-1)]
            if dl == dr and len(set(dl)) == 1:
                cands.append(rvals[-1] + dl[0])
    except Exception as ex:
        print("  pattern seq err", ex)
    print("  numeric candidates:", cands)
    choice = None
    choice_t = None
    for val in cands:
        for b, t in opts:
            if expr_value(t) == val:
                choice = b
                choice_t = t
                break
        if choice:
            break
    if choice is None:
        # fallback: if only one option value equals a natural continuation...
        print("  no confident choice")
        return None
    print("  chose option", choice_t)
    tap(choice["cx"], choice["cy"])
    return True
