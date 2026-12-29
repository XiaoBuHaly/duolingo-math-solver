#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""算术 · 填入对应的 N 的倍数 (solve_fillseq)。"""
import re

from ...base import *
from ...helpers import *
from ...registry import register


@register("填入", "fill in", topic="算术")
def solve_fillseq(els, h=None):
    # e.g. 填入对应的 3 的倍数 : row of numbers + TextFields to fill
    m = re.search(r"(\d+)\s*的倍数", h) or re.search(r"multiples? of\s*(\d+)", h, re.I)
    step = int(m.group(1)) if m else None
    fields = sorted([e for e in els if e["type"] == "TextField"], key=lambda e: e["x"])
    if not fields:
        return None
    fy = fields[0]["cy"]
    nums = sorted([e for e in els if e["type"] == "StaticText" and re.fullmatch(r"\d+", ev(e)) and abs(e["cy"] - fy) < 60], key=lambda e: e["x"])
    print("  step:", step, "fields:", len(fields), "given:", [ev(n) for n in nums])
    given = [int(ev(n)) for n in nums]
    if len(given) >= 2:
        step = given[-1] - given[-2]
    elif step is None:
        return None
    # determine possible values considering order: fill with continuation from last given
    vals = []
    cur = given[-1] if given else 0
    for _ in fields:
        cur += step
        vals.append(cur)
    if min(vals) < 0:
        # maybe the sequence wraps? clamp attempt: skip
        pass
    print("  fill values:", vals)
    if not fill_fields(els, fields, vals):
        return False
    return True
