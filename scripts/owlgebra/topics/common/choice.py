#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""算术 · 选择正确答案 (solve_choice)。"""
import re

from ...base import *
from ...helpers import *
from ...registry import register


def _options(els):
    """Answer buttons below the question: [(button, text)]."""
    direct = [e for e in els if e["type"] == "Button" and 400 < e["cy"] < 760 and ev(e)]
    if direct:
        return [(e, ev(e)) for e in direct]
    out = []
    for b in [e for e in els if e["type"] == "Button" and 400 < e["cy"] < 760 and e["h"] >= 40]:
        t = button_text(b, els)
        if t:
            out.append((b, t))
    return out


@register("选择正确答案", "select the answer", "choose the answer", "choose the correct", topic="算术")
def solve_choice(els, h=None):
    s = parse_expr(els)
    val = expr_value(s)
    print("  expr:", repr(s), "=>", val)
    if val is None:
        s2 = parse_expr_rows(els)
        v2 = expr_value(s2)
        if v2 is not None:
            print("  rows expr:", repr(s2), "=>", v2)
            val = v2
    if val is None:
        # maybe an expression with a blank (TextField) in the middle: e.g. 3 + [ ] = 7
        tfs = [e for e in els if e["type"] == "TextField" and e["cy"] < 400]
        if tfs:
            pat = blank_pattern(els)
            print("  blank pattern:", repr(pat))
            opts = _options(els)
            print("  opts:", [t for _, t in opts])
            for b, cand in opts:
                s2 = pat.replace("{x}", cand.replace(" ", ""))
                if "=" in s2:
                    lhs, rhs = s2.split("=", 1)
                    if expr_value(lhs) is not None and expr_value(lhs) == expr_value(rhs):
                        print("  chose blank option", cand)
                        tap(b["cx"], b["cy"])
                        return True
        return None
    opts = _options(els)
    print("  opts:", [t for _, t in opts])
    # option label is the number text
    for b, t in opts:
        if t == str(val):
            print("  chose option", t)
            tap(b["cx"], b["cy"])
            return True
    # maybe duplicate combined tokens; try contains
    for b, t in opts:
        if re.search(r"(?<!\d)%s(?!\d)" % re.escape(str(val)), t):
            print("  chose option(contains)", t)
            tap(b["cx"], b["cy"])
            return True
    # options may be expressions: evaluate them too
    for b, t in opts:
        v = expr_value(t)
        if v == val:
            print("  chose option(expr)", t, "=", v)
            tap(b["cx"], b["cy"])
            return True
    print("  no option for", val, "opts:", [t for _, t in opts])
    return False
