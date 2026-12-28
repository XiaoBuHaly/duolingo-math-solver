#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""算术 · 选择正确答案 (solve_choice)。"""
from ...base import *
from ...helpers import *
from ...registry import register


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
            toks = []
            for e in els:
                if e["type"] == "StaticText" and 40 < e["cy"] < 400 and ev(e) and not (e["cy"] < 160 and e["h"] >= 20):
                    toks.append((e["x"], ev(e)))
                elif e["type"] == "TextField" and e["cy"] < 400:
                    toks.append((e["x"], "{x}"))
            toks.sort()
            pat = "".join(t[1] for t in toks)
            print("  blank pattern:", repr(pat))
            opts = [e for e in els if e["type"] == "Button" and 400 < e["cy"] < 760 and ev(e)]
            if not opts:
                st = [t for t in els if t["type"] == "StaticText" and ev(t)]
                for b in [e for e in els if e["type"] == "Button" and 400 < e["cy"] < 760 and e["h"] >= 40]:
                    inside = [t for t in st if b["x"] - 2 <= t["cx"] <= b["x"] + b["w"] + 2 and b["y"] - 2 <= t["cy"] <= b["y"] + b["h"] + 2]
                    inside.sort(key=lambda t: t["x"])
                    txt = "".join(ev(t) for t in inside)
                    if txt:
                        bb = dict(b); bb["label"] = txt; opts.append(bb)
            print("  opts:", [ev(e) for e in opts])
            for e in opts:
                cand = ev(e)
                s2 = pat.replace("{x}", cand.replace(" ", ""))
                if "=" in s2:
                    lhs, rhs = s2.split("=", 1)
                    if expr_value(lhs) is not None and expr_value(lhs) == expr_value(rhs):
                        print("  chose blank option", cand)
                        tap(e["cx"], e["cy"])
                        return True
        return None
    opts = [e for e in els if e["type"] == "Button" and 400 < e["cy"] < 760 and ev(e)]
    if not opts:
        # options are buttons whose text sits in child StaticTexts
        st = [t for t in els if t["type"] == "StaticText" and ev(t)]
        for b in [e for e in els if e["type"] == "Button" and 400 < e["cy"] < 760 and e["h"] >= 40]:
            inside = [t for t in st if b["x"] - 2 <= t["cx"] <= b["x"] + b["w"] + 2 and b["y"] - 2 <= t["cy"] <= b["y"] + b["h"] + 2]
            inside.sort(key=lambda t: t["x"])
            txt = "".join(ev(t) for t in inside)
            if txt:
                b = dict(b); b["label"] = txt
                opts.append(b)
    print("  opts:", [ev(e) for e in opts])
    # option label is the number text
    for e in opts:
        if ev(e) == str(val):
            print("  chose option", ev(e))
            tap(e["cx"], e["cy"])
            return True
    # maybe duplicate combined tokens; try contains
    for e in opts:
        if re.search(r"(?<!\d)%d(?!\d)" % val, ev(e)):
            print("  chose option(contains)", ev(e))
            tap(e["cx"], e["cy"])
            return True
    # options may be expressions: evaluate them too
    for e in opts:
        v = expr_value(ev(e))
        if v == val:
            print("  chose option(expr)", ev(e), "=", v)
            tap(e["cx"], e["cy"])
            return True
    print("  no option for", val, "opts:", [ev(e) for e in opts])
    return False
