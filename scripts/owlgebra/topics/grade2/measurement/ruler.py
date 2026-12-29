#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用直尺测量 · 尺子图「按规律找答案」(solve_pattern_ruler)。

版式（App）：3 行 × (左=尺子图 | 右=长度文字)，最后一行右边是「？」，下面两张选项卡。
无障碍树里尺子的长度直接有：Other「长为 1 厘米的尺子」/「长为 1.5 厘米的尺子」/「长为 2 厘米的尺子」。
所以不用读截图：找到「？」所在行的尺子长度 → 在选项里找同值的那个（"2 厘米" / "2 又 1 分之 2 厘米"）。
"""
import re

from ....base import *
from ....helpers import *


def _norm(t):
    return re.sub(r"\s+", "", clean(t))


_RE_RULER_LEN = re.compile(r"长为([0-9.]+)厘米的尺子")


def ruler_rows(els):
    """[{'len': 1.5, 'cy': 250, 'cx': 100}] —— 按 cy 排序。"""
    out = []
    for e in els:
        m = _RE_RULER_LEN.search(_norm(ev(e)))
        if m:
            try:
                out.append({"len": float(m.group(1)), "cy": e["cy"], "cx": e["cx"]})
            except ValueError:
                pass
    out.sort(key=lambda r: r["cy"])
    return out


def looks_like(els):
    return len(ruler_rows(els)) >= 2


def len_value(t):
    """把选项文字转成长度数值：「2 厘米」→ 2.0；「2 又 1 分之 2 厘米」→ 2.5；「4 分之 3 厘米」→ 0.75。"""
    s = _norm(t)
    m = re.match(r"^(\d+)又(\d+)分之(\d+)厘米$", s)
    if m:                       # 2 又 1 分之 2 = 2 + 1/2（按 App 的显示 2 ½）
        return int(m.group(1)) + int(m.group(2)) / float(m.group(3))
    m = re.match(r"^(\d+)分之(\d+)厘米$", s)
    if m:                       # 4 分之 3 = 3/4
        return int(m.group(2)) / float(m.group(1))
    m = re.match(r"^([0-9.]+)厘米$", s)
    if m:
        return float(m.group(1))
    return None


def solve_pattern_ruler(els, h=None):
    rows = ruler_rows(els)
    print("  ruler rows:", rows)
    # “？”所在行（StaticText 或 Other 的 label 恰为 ？）
    q = [e for e in els if ev(e).strip(" \u200e\u200f") in ("？", "?")]
    if not q:
        return None
    qy = q[0]["cy"]
    row = min(rows, key=lambda r: abs(r["cy"] - qy))
    if abs(row["cy"] - qy) > 70:
        print("  ruler: ? row not matched to a ruler", qy, rows)
        return None
    ans = row["len"]
    print("  ruler: ? row ruler len =", ans)
    opts = parse_options(els)
    for b, t in opts:
        v = len_value(t)
        print("   opt", t, "->", v)
        if v is not None and abs(v - ans) < 1e-6:
            tap(b["cx"], b["cy"])
            return True
    print("  ruler: no option for", ans)
    return False
