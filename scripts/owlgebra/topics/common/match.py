#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""算术 · 选择配对 (solve_match)。"""
from ...base import *
from ...helpers import *
from ...registry import register


@register("选择配对", "select the pair", "match the", lambda s: ("pairs" in s and "select" in s), topic="算术")
def solve_match(els, h=None):
    # 选择配对: grid of big buttons left/right columns
    btns = [e for e in els if e["type"] == "Button" and e["h"] >= 100 and e["w"] >= 100 and e["cy"] < 760]
    btns = uniq_btns(btns)
    lefts = [b for b in btns if b["cx"] < 196]
    rights = [b for b in btns if b["cx"] >= 196]
    sts = [t for t in els if t["type"] == "StaticText" and ev(t)]

    def btext(b):
        if ev(b):
            return ev(b)
        inside = [t for t in sts if b["x"] - 2 <= t["cx"] <= b["x"] + b["w"] + 2
                  and b["y"] - 2 <= t["cy"] <= b["y"] + b["h"] + 2]
        inside.sort(key=lambda t: t["x"])
        return "".join(ev(t) for t in inside)

    ltxt = [btext(b) for b in lefts]
    rtxt = [btext(b) for b in rights]
    print("  lefts:", ltxt, "rights:", rtxt)
    # 数值：算术表达式，或 钟面标签（「时针指向 X，分针指向 Y」）/ 时间文本（「H:MM」）
    from ..grade2.time.time_reading import parse_time_text, parse_clock_label

    def numval(t):
        v = expr_value(t)
        if v is not None:
            return v
        v = parse_time_text(t)
        if v is not None:
            return ("t", v)
        v = parse_clock_label(t)
        if v is not None:
            return ("t", v)
        m = re.match(r"^(\d+)\s*小时$", t.strip())
        if m:
            return ("t", (int(m.group(1)) % 12) * 60)
        m = re.match(r"^(\d+)\s*分钟$", t.strip())
        if m and int(m.group(1)) < 60:
            return ("t", int(m.group(1)))
        # 分数小时：「4 分之 3 小时」= 3/4 小时 = 45 分钟
        m = re.search(r"(\d+)\s*分之\s*(\d+)\s*小时", t)
        if m:
            return ("t", int(m.group(2)) * 60.0 / int(m.group(1)))
        return None

    used = set()
    pairs = []
    for l, lt in zip(lefts, ltxt):
        lv = numval(lt)
        if lv is None:
            continue
        for r, rt in zip(rights, rtxt):
            if id(r) in used:
                continue
            rv = numval(rt)
            if rv is not None and rv == lv:
                pairs.append((l, r, lt, rt))
                used.add(id(r))
                break
    if len(pairs) != len(lefts):
        print("  could not pair all:", len(pairs), "of", len(lefts))
        return None
    for l, r, lt, rt in pairs:
        print("  pair", lt, "<->", rt)
        tap(l["cx"], l["cy"])
        tap(r["cx"], r["cy"])
    return True
