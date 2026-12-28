#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""算术 · 完成这个等式 (solve_equation)。"""
from ...base import *
from ...helpers import *
from ...registry import register


@register("完成这个等式", "complete the equation", "complete the expression", topic="算术")
def solve_equation(els, h=None):
    # 完成这个等式: target number + tiles (numbers & operators)
    tg = [e for e in els if e["type"] == "StaticText" and 150 < e["cy"] < 360 and e["h"] >= 40 and re.fullmatch(r"\d+", ev(e))]
    if not tg:
        return None
    target = int(ev(tg[0]))
    seen = {}
    for e in els:
        if e["type"] == "Button" and 60 <= e["w"] <= 90 and 60 <= e["h"] <= 90:
            key = (round(e["cx"] / 8), round(e["cy"] / 8), ev(e).replace("\u2212", "-").replace("\u2013", "-"))
            seen.setdefault(key, e)
    tiles = list(seen.values())
    norm = lambda t: ev(t).replace("\u2212", "-").replace("\u2013", "-")
    ops = [t for t in tiles if norm(t) in "+-×÷"]
    nums = [t for t in tiles if re.fullmatch(r"\d+", ev(t))]
    print("  target", target, "nums", [ev(t) for t in nums], "ops", [ev(t) for t in ops])
    import itertools
    from fractions import Fraction
    def ev_frac(x):
        y = x.replace("×", "*").replace("÷", "/")
        y = re.sub(r"\d+", lambda m: "Fraction(%s)" % m.group(0), y)
        try:
            return eval(y, {"Fraction": Fraction})
        except Exception:
            return None
    # 这个题型下方有 5 个虚线槽：要正好用 5 个方块（3 个数 + 2 个运算符）。
    # 先试 k=3（5 格），没有再退到 k=2 / k=4。
    maxk = min(len(nums), 4)
    for k in [3, 2, 4]:
        if k > maxk:
            continue
        if len(ops) < k - 1:
            continue
        for idxs in itertools.permutations(range(len(nums)), k):
            for opidx in itertools.permutations(range(len(ops)), k - 1):
                parts = []
                for i in range(k):
                    parts.append(str(int(ev(nums[idxs[i]]))))
                    if i < k - 1:
                        parts.append(norm(ops[opidx[i]]))
                expr = "".join(parts)
                if ev_frac(expr) == target:
                    print("  build", expr, "=", target)
                    for i in range(k):
                        tap(nums[idxs[i]]["cx"], nums[idxs[i]]["cy"])
                        time.sleep(0.2)
                        if i < k - 1:
                            tap(ops[opidx[i]]["cx"], ops[opidx[i]]["cy"])
                            time.sleep(0.2)
                    return True
    return None
