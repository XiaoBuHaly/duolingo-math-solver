#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""数学填字（「数学小游戏」之一）。

棋盘是 TextField 网格：横/竖连续格读成算式（如 9-{277,219}=5），
反复找「只剩 1 个未知数」的等式 → 枚举 0–99 让左右相等（Fraction 处理 ×÷）→
逐格输入 → 点「检查」(72,797)。

用法：python3 -m owlgebra.games.mathcross   （只解析 + 求解并打印）
"""
import os, sys, time, re
from fractions import Fraction

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # → scripts/ (duo.py)
from owlgebra import read, ev, tap, type_text, USE_TYPE

def norm(s):
    return s.replace("\u2212", "-").replace("\u2013", "-")

def calc(expr):
    """Evaluate a simple arithmetic string (with × ÷ −)."""
    s = norm(expr).replace("×", "*").replace("÷", "/")
    s2 = re.sub(r"\d+", lambda m: "Fraction(%s)" % m.group(0), s)
    try:
        return eval(s2, {"Fraction": Fraction})
    except Exception:
        return None

def parse_board(els):
    fields = [e for e in els if e["type"] == "TextField"]
    if not fields:
        return None
    grid = {(round(f["cx"]), round(f["cy"])): f for f in fields}
    return fields, grid

def _step(vals):
    if len(vals) < 2:
        return 40
    return min(vals[i + 1] - vals[i] for i in range(len(vals) - 1))

def find_runs(fields):
    xs = sorted(set(round(f["cx"]) for f in fields))
    ys = sorted(set(round(f["cy"]) for f in fields))
    sx = _step(xs); sy = _step(ys)
    keys = [(round(f["cx"]), round(f["cy"])) for f in fields]
    runs = []
    for y in ys:
        row = sorted([k for k in keys if abs(k[1] - y) <= 2])
        cur = []
        for k in row:
            if cur and k[0] - cur[-1][0] > sx * 1.4:
                if len(cur) >= 3: runs.append(("H", cur))
                cur = []
            cur.append(k)
        if len(cur) >= 3: runs.append(("H", cur))
    for x in xs:
        col = sorted([k for k in keys if abs(k[0] - x) <= 2], key=lambda k: k[1])
        cur = []
        for k in col:
            if cur and k[1] - cur[-1][1] > sy * 1.4:
                if len(cur) >= 3: runs.append(("V", cur))
                cur = []
            cur.append(k)
        if len(cur) >= 3: runs.append(("V", cur))
    return runs

def pattern_of(run, grid):
    out = []
    for k in run:
        v = grid[k].get("value", "") or ""
        out.append(norm(v) if v != "" else "{%d,%d}" % k)
    return "".join(out)

def render(pat, assign):
    for k, v in assign.items():
        pat = pat.replace("{%d,%d}" % k, v)
    return pat

def solve(runs, grid):
    pats = [(typ, run, pattern_of(run, grid)) for typ, run in runs]
    assign = {}
    changed = True
    while changed:
        changed = False
        for typ, run, pat0 in pats:
            pat = render(pat0, assign)
            opens = re.findall(r"\{\d+,\d+\}", pat)
            if len(opens) != 1:
                continue
            key = tuple(int(x) for x in opens[0][1:-1].split(","))
            if key in assign:
                continue
            for cand in range(0, 1000):
                s = pat.replace(opens[0], str(cand))
                if "=" not in s:
                    continue
                lhs, rhs = s.split("=", 1)
                l = calc(lhs); r = calc(rhs)
                if l is not None and r is not None and l == r:
                    assign[key] = str(cand)
                    changed = True
                    break
    unknown = set()
    for typ, run in runs:
        for k in run:
            if (grid[k].get("value", "") or "") == "":
                unknown.add(k)
    return assign, unknown

def keypad(els):
    km = {}
    for e in els:
        if e["type"] == "Button" and re.fullmatch(r"[0-9]", ev(e)) and e["cy"] > 600:
            km[ev(e)] = e
    return km

def fill(assign, grid, els):
    km = keypad(els)
    if not km:
        print("no keypad found"); return False
    for k in sorted(assign):
        f = grid[k]
        tap(f["cx"], f["cy"])
        # 这题的「检查」不认 type 填出来的格子（会当没填），必须用屏幕键盘点：别用 type_text
        for ch in assign[k]:
            if ch not in km:
                print("missing key", ch); return False
            tap(km[ch]["cx"], km[ch]["cy"])
    return True

def play(els=None, verbose=True):
    """解当前「数学填字」盘：解析 → 求解 → 逐格填入 → 点「检查」。

    返回 True=已提交；None=认不出/没解出来；False=填不进去。
    """
    if els is None:
        els, _ = read()
    b = parse_board(els)
    if not b:
        return None
    fields, grid = b
    runs = find_runs(fields)
    assign, unknown = solve(runs, grid)
    missing = sorted(unknown - set(assign))
    if verbose:
        print("  mathcross: blanks", len(unknown), "solved", len(assign), "missing", missing)
    if missing:
        return None
    if not fill(assign, grid, els):
        return False
    chk = [e for e in els if e["type"] == "Button" and ev(e) == "检查"]
    if chk:
        tap(chk[0]["cx"], chk[0]["cy"])
        return True
    return False

if __name__ == "__main__":
    els, src = read()
    b = parse_board(els)
    if not b:
        print("no TextFields; texts:", [ev(e) for e in els if e["type"] == "StaticText"][:6])
        sys.exit(0)
    fields, grid = b
    runs = find_runs(fields)
    print("fields:", len(fields))
    for typ, run in runs:
        print(" ", typ, pattern_of(run, grid))
    assign, unknown = solve(runs, grid)
    print("blanks:", len(unknown), "solved:", len(assign), "unsolved:", sorted(unknown - set(assign)))
    for k in sorted(unknown):
        print("   ", k, "->", assign.get(k, "?"))
