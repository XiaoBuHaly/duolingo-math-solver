#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""算术 · 在空格中输入正确答案（竖式） (solve_vertical)。"""
import re

from ...base import *
from ...helpers import *


def solve_vertical(els, h=None):
    """Vertical column arithmetic with blanks, e.g. [ ]0 + [ ] = 10, 4[ ]+[ ]0+11=71."""
    fields = sorted([e for e in els if e["type"] == "TextField" and e["cy"] < 540], key=lambda e: (e["cy"], e["x"]))
    if not fields:
        return None
    fidx = {id(f): i for i, f in enumerate(fields)}
    items = []
    for e in els:
        if e["type"] == "StaticText" and ev(e) and 120 < e["cy"] < 540 and e["h"] < 80:
            items.append((e["cy"], e["x"], ev(e)))
        elif e["type"] == "TextField" and e["cy"] < 540:
            items.append((e["cy"], e["x"], "{b%d}" % fidx[id(e)]))
    items.sort()
    rows = []
    for it in items:
        if rows and abs(it[0] - rows[-1][0][0]) < 60:
            rows[-1].append(it)
        else:
            rows.append([it])
    rowstr = ["".join(t[2] for t in sorted(r, key=lambda t: t[1])) for r in rows]
    print("  vertical rows:", rowstr)

    def is_num_row(rs):
        t = rs
        if t and t[0] in "+-\u2212":
            t = t[1:]
        t = re.sub(r"\{b\d+\}", "", t)
        return t.isdigit() and t != ""

    nrows = [rs for rs in rowstr if is_num_row(rs)]
    if len(nrows) < 2:
        return None
    addends, result = nrows[:-1], nrows[-1]

    # 竖式里运算符只标一次（某行开头的 '−' 或 '+'），整列都按它算：
    #   4□ + □0 + 11 = 71   或   4□ − □0 − 0 = 2
    has_minus = any(rs.startswith(("\u2212", "-")) for rs in nrows[1:])
    op = "sub" if has_minus else "add"

    def val(rs, digs, keep_sign=False):
        neg = keep_sign and rs.startswith(("\u2212", "-"))
        t = rs[1:] if neg else rs
        if t.startswith(("\u2212", "-", "+")):
            t = t[1:]
        for i, d in enumerate(digs):
            t = t.replace("{b%d}" % i, str(d))
        if not t.isdigit():
            return None
        n = int(t)
        return -n if neg else n

    import itertools
    for digs in itertools.product(range(10), repeat=len(fields)):
        vs = [val(a, digs) for a in addends]
        vr = val(result, digs, keep_sign=True)
        if None in vs or vr is None:
            continue
        acc = vs[0]
        for v in vs[1:]:
            acc = acc - v if op == "sub" else acc + v
        if acc == vr:
            print("  vertical solution:", digs)
            if not fill_fields(els, fields, list(digs)):
                return False
            return True
    return None
