#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""owlgebra.helpers — 表达式 / 挖空 / 选项 的解析小工具。"""
import ast, re
from fractions import Fraction
from .base import *

__all__ = ["expr_value", "frac_value", "parse_expr", "parse_expr_rows", "blank_pattern",
           "solve_blank", "parse_options", "button_text"]


def frac_value(expr):
    """安全算术求值：整数/小数常量、+ − × ÷、括号、一元正负号 → Fraction，否则 None。

    用 ast 白名单节点求值，不走 eval；不做变量/属性/函数调用。"""
    if not isinstance(expr, str):
        return None
    s = expr.replace(" ", "").replace("−", "-").replace("–", "-")
    s = s.replace("×", "*").replace("÷", "/").replace("?", "").rstrip("=")
    if not s or not re.fullmatch(r"[0-9+\-*/().]+", s):
        return None
    try:
        tree = ast.parse(s, mode="eval")
    except SyntaxError:
        return None

    def _eval(n):
        if isinstance(n, ast.Expression):
            return _eval(n.body)
        if isinstance(n, ast.Constant):
            if isinstance(n.value, bool) or not isinstance(n.value, (int, float)):
                raise ValueError("unsupported constant")
            return Fraction(str(n.value))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.UAdd, ast.USub)):
            v = _eval(n.operand)
            return v if isinstance(n.op, ast.UAdd) else -v
        if isinstance(n, ast.BinOp):
            a, b = _eval(n.left), _eval(n.right)
            if isinstance(n.op, ast.Add):
                return a + b
            if isinstance(n.op, ast.Sub):
                return a - b
            if isinstance(n.op, ast.Mult):
                return a * b
            if isinstance(n.op, ast.Div):
                return a / b
        raise ValueError("unsupported expression")

    try:
        return _eval(tree)
    except Exception:
        return None


def expr_value(expr):
    """Evaluate simple arithmetic expression string, returns int/float or None."""
    v = frac_value(expr)
    if v is None:
        return None
    if v.denominator == 1:
        return int(v)
    return float(v)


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


def button_text(b, els):
    """Button 的文本：优先自己的 label，否则拼框内的子 StaticText（按 x 从左到右）。"""
    if ev(b):
        return ev(b)
    toks = [t for t in els if t["type"] == "StaticText"
            and b["x"] - 2 <= t["cx"] <= b["x"] + b["w"] + 2
            and b["y"] - 2 <= t["cy"] <= b["y"] + b["h"] + 2]
    toks.sort(key=lambda t: t["x"])
    return "".join(ev(t) for t in toks)


def parse_options(els, ymin=430):
    """Big answer buttons below ymin, with their inner text tokens joined."""
    btns = [e for e in els if e["type"] == "Button" and e["cy"] > ymin and e["h"] >= 60 and e["w"] >= 80 and e["id"] != "challenge_check_button"]
    btns = uniq_btns(btns)
    out = []
    for b in btns:
        txt = button_text(b, els)
        if txt:
            out.append((b, txt))
    return out
