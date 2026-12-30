#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""算术 · 填入对应的 N 的倍数 (solve_fillseq)。"""
import re

from ...base import *
from ...helpers import *
from ...registry import register


def _sequence_values(atoms, step_hint=None):
    """按整行位置补全等差数列。atoms = [("g", 已知数) | ("f", None), …]（从左到右）。

    支持空格在已知数之间或开头；至少有一个已知数，或标题给了公差。无法唯一确定返回 None。
    """
    known = [(i, v) for i, (kind, v) in enumerate(atoms) if kind == "g"]
    step = step_hint
    if len(known) >= 2:
        (i0, v0), (i1, v1) = known[0], known[1]
        gap = i1 - i0
        diff = v1 - v0
        if gap <= 0 or diff % gap:
            return None
        step = diff // gap
    if step is None or step == 0:
        return None
    if known:
        anchor_i, anchor_v = known[0]
        for i, v in known[1:]:
            if anchor_v + step * (i - anchor_i) != v:
                return None
    vals = []
    for i, (kind, _v) in enumerate(atoms):
        if kind != "f":
            continue
        if known:
            val = anchor_v + step * (i - anchor_i)
        else:
            # 没有已知数时，把首个空格视作第 1 项（如「3 的倍数」→ 3, 6, 9）
            val = step * (i + 1)
        if val < 0:
            return None
        vals.append(val)
    return vals


@register("填入", "fill in", topic="算术")
def solve_fillseq(els, h=None):
    # e.g. 填入对应的 3 的倍数：一行里已知数字 + TextField（空格可在任意位置）
    m = re.search(r"(\d+)\s*的倍数", h or "") or re.search(r"multiples? of\s*(\d+)", h or "", re.I)
    step = int(m.group(1)) if m else None
    fields = sorted([e for e in els if e["type"] == "TextField"], key=lambda e: e["x"])
    if not fields:
        return None
    fy = fields[0]["cy"]
    row = []
    for e in els:
        if abs(e["cy"] - fy) > 60:
            continue
        if e["type"] == "TextField":
            row.append((e["x"], "f", None, e))
        elif e["type"] == "StaticText" and re.fullmatch(r"\d+", ev(e)):
            row.append((e["x"], "g", int(ev(e)), None))
    row.sort(key=lambda t: t[0])
    atoms = [(kind, val) for _x, kind, val, _e in row]
    vals = _sequence_values(atoms, step)
    print("  step:", step, "given:", [v for k, v in atoms if k == "g"], "fill values:", vals)
    if vals is None:
        return None
    ordered_fields = [e for _x, kind, _v, e in row if kind == "f"]
    if not fill_fields(els, ordered_fields, vals):
        return False
    return True
