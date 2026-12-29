#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""算术 · 在数线上标出答案 / 尽可能准确 (solve_numberline)。"""
import re

from ...base import *
from ...helpers import *
from ...registry import register


@register("数线", "尽可能", "准确", "number line", "accurate", "on the line", "as close as", topic="算术")
def solve_numberline(els, h=None):
    s = parse_expr(els)
    val = expr_value(s)
    print("  expr:", repr(s), "=>", val)
    if val is None:
        pat = blank_pattern(els)
        print("  blank pattern:", repr(pat))
        val = solve_blank(pat)
        print("  blank value:", val)
        if val is None:
            return None
    ticks = [e for e in els if e["type"] == "StaticText" and 400 < e["cy"] < 600 and re.fullmatch(r"-?\d+", ev(e))]
    ticks = sorted(ticks, key=lambda t: t["cx"])
    print("  ticks:", [(ev(t), t["cx"], t["cy"]) for t in ticks])
    if len(ticks) < 2:
        return None
    tvals = [int(ev(t)) for t in ticks]
    xs = [t["cx"] for t in ticks]
    # linear interpolation / extrapolation between (or beyond) ticks
    if val in tvals:
        end = xs[tvals.index(val)]
    else:
        # find bracket
        lo = None
        for i in range(len(tvals) - 1):
            if tvals[i] < val < tvals[i + 1]:
                lo = i
                break
        if lo is not None:
            frac = (val - tvals[lo]) / (tvals[lo + 1] - tvals[lo])
            end = xs[lo] + (xs[lo + 1] - xs[lo]) * frac
        else:
            # extrapolate using last two
            lo = len(tvals) - 2
            frac = (val - tvals[lo]) / (tvals[lo + 1] - tvals[lo])
            end = xs[lo] + (xs[lo + 1] - xs[lo]) * frac
    y = ticks[0]["cy"] + 88
    start = xs[0]
    pts = []
    n = 8
    for i in range(n + 1):
        pts.append({"x": int(round(start + (end - start) * i / n)), "y": int(y)})
    print("  drag", start, "->", round(end), "y", y)
    drag(pts, 1.4)
    return True
