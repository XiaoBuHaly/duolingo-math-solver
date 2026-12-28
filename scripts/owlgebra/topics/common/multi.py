#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""算术 · 三题连答 (solve_multi)。"""
from ...base import *
from ...base import _field_value_ok
from ...helpers import *
from ...registry import register


@register("题连答", "连答", "in a row", topic="算术")
def solve_multi(els, h=None):
    # 三题连答 / 多题连答: multiple expressions each followed by a TextField
    fields = sorted([e for e in els if e["type"] == "TextField"], key=lambda e: e["y"])
    if not fields:
        return None
    keymap = {}
    for e in els:
        if e["type"] == "Button" and re.fullmatch(r"[0-9]", ev(e)) and e["cy"] > 500:
            keymap[ev(e)] = e
    vals = []
    for f in fields:
        toks = [e for e in els if e["type"] == "StaticText" and abs(e["cy"] - f["cy"]) < 40 and e["x"] < f["x"] and ev(e)]
        toks.sort(key=lambda e: e["x"])
        s = "".join(ev(t) for t in toks)
        val = expr_value(s)
        print("  row", repr(s), "=>", val)
        if val is None:
            return None
        vals.append(val)
    for i, (f, val) in enumerate(zip(fields, vals)):
        if not (AUTO_FOCUS_FIRST and i == 0):
            tap(f["cx"], f["cy"])
        if not (USE_TYPE and type_text(val) is not None):
            for ch in str(val):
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
