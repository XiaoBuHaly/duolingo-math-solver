#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""算术 · 填入对应的 N 的倍数 (solve_fillseq)。"""
from ...base import *
from ...base import _field_value_ok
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
    keymap = {}
    for e in els:
        if e["type"] == "Button" and re.fullmatch(r"[0-9]", ev(e)) and e["cy"] > 500:
            keymap[ev(e)] = e
    for i, (f, v) in enumerate(zip(fields, vals)):
        if not (AUTO_FOCUS_FIRST and i == 0):
            tap(f["cx"], f["cy"])
        if not (USE_TYPE and type_text(v) is not None):
            for ch in str(v):
                if ch not in keymap:
                    print("  missing digit", ch); return False
                tap(keymap[ch]["cx"], keymap[ch]["cy"])
    if AUTO_FOCUS_FIRST and AUTO_FOCUS_VERIFY:
        els2, _ = read()
        if _field_value_ok(els2, fields[0], vals[0]) is False:
            print("  first field did not auto-focus → tap & retype")
            tap(fields[0]["cx"], fields[0]["cy"])
            if not (USE_TYPE and type_text(vals[0]) is not None):
                for ch in str(vals[0]):
                    tap(keymap[ch]["cx"], keymap[ch]["cy"])
    return True
