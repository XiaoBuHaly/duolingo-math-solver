#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""数学填字（「数学小游戏」之一）。

棋盘是 TextField 网格：横/竖连续格读成算式（如 9-{277,219}=5），
反复找「只剩 1 个未知数」的等式 → 枚举 0–99 让左右相等（Fraction 处理 ×÷）→
逐格输入 → 点「检查」(72,797)。

用法：python3 -m owlgebra.games.mathcross   （只解析 + 求解并打印）
"""
import os, sys, time, re

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # → scripts/ (duo.py)
from owlgebra import read, ev, tap, fill_fields
from owlgebra.helpers import frac_value

def norm(s):
    return s.replace("\u2212", "-").replace("\u2013", "-")

def calc(expr):
    """Evaluate a simple arithmetic string (with × ÷ −) via the safe AST evaluator."""
    return frac_value(norm(expr))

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

def _placeholders(pat, assign):
    return re.findall(r"\{\d+,\d+\}", render(pat, assign))


def _equation_ok(pat, assign):
    """True/False for a fully assigned equation, None if it still has blanks / no '='.

    支持「a=b=c」这种多等号链式（一段段全部相等才算对；以前只按第一个 = 切，恒判 False）。
    """
    s = render(pat, assign)
    if re.search(r"\{\d+,\d+\}", s) or "=" not in s:
        return None
    parts = s.split("=")
    vals = [calc(p) for p in parts]
    if any(v is None for v in vals):
        return False
    return all(v == vals[0] for v in vals[1:])


def solve(runs, grid):
    """求一组自洽的填空。用带回溯的约束求解：一个等式只差一个未知数时枚举候选，
    但每次赋值后都会校验所有已填满的等式，冲突则回退尝试下一个候选（避免第一个局部解
    与别的等式冲突时仍被采用）。"""
    pats = [pattern_of(run, grid) for _typ, run in runs]
    assign = {}

    def search(cur):
        # 已填满的等式必须全部成立
        for pat in pats:
            ok = _equation_ok(pat, cur)
            if ok is False:
                return None
        # 找一个「只剩 1 个未知数」的等式，逐个候选尝试；每次递归都会校验所有已填满等式
        for pat in pats:
            if "=" not in pat:
                continue
            opens = _placeholders(pat, cur)
            if len(opens) != 1:
                continue
            key = tuple(int(x) for x in opens[0][1:-1].split(","))
            for cand in range(0, 1000):
                nxt = dict(cur)
                nxt[key] = str(cand)
                if _equation_ok(pat, nxt) is not True:
                    continue
                res = search(nxt)
                if res is not None:
                    return res
            return None
        # 没有单未知等式可取；只有所有出现的占位都已有值时才算解出
        for pat in pats:
            if _placeholders(pat, cur):
                return None
        return cur

    solved = search(assign)
    assign = solved or {}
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
    """逐格输入：统一走 fill_fields 的特殊模式。

    这题极特殊：「检查」不认 type 填出来的格子，必须用屏幕键盘逐键点，且每格都要点一下聚焦
    （所以 use_type=False, auto_focus=False, verify=False）。
    """
    km = keypad(els)
    if not km:
        print("no keypad found"); return False
    ks = sorted(assign)
    fields = [grid[k] for k in ks]
    vals = [assign[k] for k in ks]
    return fill_fields(els, fields, vals, use_type=False, auto_focus=False, verify=False, keymap=km)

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
