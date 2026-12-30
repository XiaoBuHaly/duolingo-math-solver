#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""算术 · 输入正确答案（数字键盘） (solve_input_answer / solve_keypad)。"""
import re

from ...base import *
from ...helpers import *
from ...registry import register

from .vertical import solve_vertical

@register("输入正确答案", "enter the answer", "type the answer", "write the answer", "输入答案", topic="算术")
def solve_input_answer(els, h=None):
    """输入正确答案：≥2 个 TextField 时先试竖式填空（solve_vertical），否则点数字键盘。"""
    if len([e for e in els if e["type"] == "TextField"]) >= 2:
        v = solve_vertical(els)
        if v is not None:
            return v
    return solve_keypad(els)

def solve_keypad(els, h=None):
    s = parse_expr(els)
    val = expr_value(s)
    print("  expr:", repr(s), "=>", val)
    if val is None:
        # blank equation (e.g. [ ] + 4 = 6): type the missing value
        pat = blank_pattern(els)
        print("  blank pattern:", repr(pat))
        val = solve_blank(pat)
        print("  blank value:", val)
        if val is None:
            return None
    tfs = [e for e in els if e["type"] == "TextField"]
    if tfs:
        # 统一走 fill_fields：首格自动聚焦（不点）、清空重填、读屏校验、键盘回退
        return fill_fields(els, tfs[:1], [val])
    if USE_TYPE and type_text(val) is not None:
        return True
    digits = [e for e in els if e["type"] == "Button" and re.fullmatch(r"[0-9]", ev(e)) and e["cy"] > 560]
    keymap = {ev(e): e for e in digits}
    for ch in str(val):
        if ch not in keymap:
            print("  missing key", ch)
            return False
        e = keymap[ch]
        tap(e["cx"], e["cy"])
    return True
