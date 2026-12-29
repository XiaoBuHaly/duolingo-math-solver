#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""算术 · 三题连答 (solve_multi)。"""
from ...base import *
from ...helpers import *
from ...registry import register


@register("题连答", "连答", "in a row", topic="算术")
def solve_multi(els, h=None):
    # 三题连答 / 多题连答: multiple expressions each followed by a TextField
    fields = sorted([e for e in els if e["type"] == "TextField"], key=lambda e: e["y"])
    if not fields:
        return None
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
    if not fill_fields(els, fields, vals):
        return False
    return True
