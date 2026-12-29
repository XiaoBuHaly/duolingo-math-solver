#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""算术 · 选择所有匹配的选项 (solve_selectall)。"""
import re

from ...base import *
from ...helpers import *
from ...registry import register


@register("选择所有", "select all", topic="算术")
def solve_selectall(els, h=None):
    # target big number at top
    tgt_els = [e for e in els if e["type"] == "StaticText" and 170 < e["cy"] < 320 and re.fullmatch(r"\d+", ev(e))]
    print("  target candidates:", [ev(t) for t in tgt_els])
    if not tgt_els:
        return None
    target = expr_value(ev(tgt_els[0]))
    btns = [e for e in els if e["type"] == "Button" and e["h"] >= 100 and e["w"] >= 100 and e["cy"] < 760]
    btns = uniq_btns(btns)
    picks = []
    for b in btns:
        txt = button_text(b, els)
        v = expr_value(txt)
        print("  opt", txt, v)
        if v == target:
            picks.append((b, txt))
    if not picks:
        return None
    for b, txt in picks:
        print("  select", txt)
        tap(b["cx"], b["cy"])
    return True
