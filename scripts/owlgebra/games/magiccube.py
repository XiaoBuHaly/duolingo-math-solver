#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""魔术方块（「数学小游戏」之一）。

标题「把数字拖入框中，让每行、每列及对角线相加都等于 N」给出 N。
3×3：已给数字是 Button，空格不在树里（格心 XS=[116,196,276]、YS=[280,360,440]）；
下方数字池 6 个 Button。池里的数全排列填空（≤720 种）→ 校验 3 行 + 3 列 + 两条对角线 == N →
drag（数字池中心 → 格心）→ 检查 →「好棒！」→「冲啊/继续」。

用法：python3 -m owlgebra.games.magiccube
"""
import os, sys, time, re, itertools

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # → scripts/ (duo.py)
from duo import call
from owlgebra import read, ev, find_check

XS = [116, 196, 276]
YS = [280, 360, 440]

def parse(els):
    h = ""
    for e in els:
        if e["type"] == "StaticText" and e["h"] >= 40 and "等于" in ev(e):
            h = ev(e)
    if not h:
        return None
    m = re.search(r"等于\s*(\d+)", h)
    if not m:
        return None
    N = int(m.group(1))
    btns = [e for e in els if e["type"] == "Button" and re.fullmatch(r"\d+", ev(e)) and e["w"] >= 70 and e["h"] >= 70]
    mat = [[None] * 3 for _ in range(3)]
    for b in btns:
        if b["cy"] >= 500:
            continue
        r = min(range(3), key=lambda i: abs(YS[i] - b["cy"]))
        c = min(range(3), key=lambda i: abs(XS[i] - b["cx"]))
        # 只接受真正落在 3×3 格心附近的数字，避免把页面上的其它数字按钮当成已知格
        if abs(YS[r] - b["cy"]) <= 45 and abs(XS[c] - b["cx"]) <= 45 and mat[r][c] is None:
            mat[r][c] = int(ev(b))
    bank = [(int(ev(b)), b["cx"], b["cy"]) for b in btns if b["cy"] >= 500]
    return N, mat, bank

def solve(N, mat, bank):
    blanks = [(r, c) for r in range(3) for c in range(3) if mat[r][c] is None]
    nums = [v for v, _, _ in bank]
    if len(blanks) != len(nums):
        return None
    def ok(mm):
        for r in range(3):
            if sum(mm[r]) != N: return False
        for c in range(3):
            if sum(mm[r][c] for r in range(3)) != N: return False
        if sum(mm[i][i] for i in range(3)) != N: return False
        if sum(mm[i][2 - i] for i in range(3)) != N: return False
        return True
    for perm in itertools.permutations(nums):
        mm = [row[:] for row in mat]
        for (r, c), v in zip(blanks, perm):
            mm[r][c] = v
        if ok(mm):
            return [(r, c, v) for (r, c), v in zip(blanks, perm)], mm
    return None

def drag_to(value, tx, ty):
    """Find the bank button showing `value` (fresh read) and drag it to (tx, ty)."""
    els, src = read()
    cand = [e for e in els if e["type"] == "Button" and ev(e) == str(value) and e["cy"] > 500 and e["w"] >= 70]
    if not cand:
        # already placed?
        print("  bank has no", value); return False
    b = cand[0]
    pts = [{"x": b["cx"], "y": b["cy"]},
           {"x": (b["cx"] + tx) // 2, "y": (b["cy"] + ty) // 2},
           {"x": tx, "y": ty}]
    call("drag", {"points": pts, "duration": 0.5, "settle": False})
    time.sleep(0.2)
    return True

def play(verbose=True):
    els, src = read()
    p = parse(els)
    if not p:
        print("not a magic square screen"); return None
    N, mat, bank = p
    if verbose:
        print("N =", N, "mat =", mat, "bank =", [v for v, _, _ in bank])
    res = solve(N, mat, bank)
    if not res:
        print("no solution found"); return None
    moves, mm = res
    if verbose:
        print("solution:", mm)
    for (r, c, v) in moves:
        if not drag_to(v, XS[c], YS[r]):
            print("  drag failed; refusing to submit incomplete board")
            return None
        if verbose: print("  drag", v, "->", (r, c), flush=True)
    time.sleep(0.3)
    els2, src2 = read()
    chk = find_check(els2)
    if chk is not None:
        call("tap", {"x": chk["cx"], "y": chk["cy"], "settle": False})
        if verbose: print("  tap check")
    return mm

if __name__ == "__main__":
    play()
