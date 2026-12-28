#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""owlgebra.helpers — 表达式 / 挖空 / 选项 的解析小工具。"""
import re
from .base import *


def expr_value(expr):
    """Evaluate simple arithmetic expression string, returns int/float or None."""
    s = expr.replace(" ", "").replace("−", "-").replace("–", "-").replace("?", "")
    s = s.rstrip("=")
    if not s:
        return None
    s = s.replace("×", "*").replace("÷", "/")
    try:
        # only allow digits and + - * /
        if not re.fullmatch(r"\d+([+\-*/]\d+)*", s):
            return None
        v = eval(s)
        if isinstance(v, float) and v.is_integer():
            return int(v)
        return v
    except Exception:
        return None

def parse_expr(els):
    """Expression above the answer area: tokens with y<400, sorted by x."""
    toks = [e for e in els if e["type"] in ("StaticText",) and e["y"] < 400 and ev(e) and 40 < e["cy"] < 400]
    # exclude heading
    toks = [e for e in toks if not (e["h"] >= 20 and e["y"] < 160)]
    toks.sort(key=lambda e: e["x"])
    s = "".join(ev(e) for e in toks)
    return s

def parse_expr_rows(els):
    toks = [e for e in els if e["type"] == "StaticText" and 40 < e["cy"] < 400 and ev(e) and not (e["cy"] < 160 and e["h"] >= 20)]
    rows = []
    for t in sorted(toks, key=lambda t: (t["cy"], t["x"])):
        if rows and abs(t["cy"] - rows[-1][0]) < 30:
            rows[-1][1].append(t)
        else:
            rows.append((t["cy"], [t]))
    parts = []
    for r in rows:
        rs = "".join(ev(t) for t in sorted(r[1], key=lambda t: t["x"]))
        parts.append(rs)
    # 竖式里运算符只标一次（某行行首的 − / +）→ 整列同号：
    #   "66 / 20 / −0" → 66−20−0 ；"20 / 10 / +9" → 20+10+9
    has_minus = any(p.startswith(("\u2212", "-")) for p in parts)
    sep = "\u2212" if has_minus else "+"
    out = []
    for i2, rs in enumerate(parts):
        if i2 > 0 and rs and rs[0] not in "+-\u2212\u00d7\u00f7=":
            out.append(sep)
        out.append(rs)
    return "".join(out)

def blank_pattern(els):
    toks = []
    for e in els:
        if e["type"] == "StaticText" and 40 < e["cy"] < 400 and ev(e) and not (e["cy"] < 160 and e["h"] >= 20):
            toks.append((e["x"], ev(e)))
        elif e["type"] == "TextField" and e["cy"] < 400:
            toks.append((e["x"], "{x}"))
    toks.sort()
    return "".join(t[1] for t in toks)

def solve_blank(pat, maxv=1000):
    for x in range(0, maxv + 1):
        s2 = pat.replace("{x}", str(x))
        if "=" in s2:
            lhs, rhs = s2.split("=", 1)
            l = expr_value(lhs); r = expr_value(rhs)
            if l is not None and r is not None and l == r:
                return x
    return None

def parse_options(els, ymin=430):
    """Big answer buttons below ymin, with their inner text tokens joined."""
    btns = [e for e in els if e["type"] == "Button" and e["cy"] > ymin and e["h"] >= 60 and e["w"] >= 80 and e["id"] != "challenge_check_button"]
    btns = uniq_btns(btns)
    out = []
    toks = [e for e in els if e["type"] == "StaticText"]
    for b in btns:
        if ev(b):
            out.append((b, ev(b)))
            continue
        inside = [t for t in toks if b["x"] - 2 <= t["cx"] <= b["x"] + b["w"] + 2 and b["y"] - 2 <= t["cy"] <= b["y"] + b["h"] + 2]
        inside.sort(key=lambda t: t["x"])
        txt = "".join(ev(t) for t in inside)
        if txt:
            out.append((b, txt))
    return out
