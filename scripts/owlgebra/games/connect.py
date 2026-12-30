#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""连线凑数大作战（「数学小游戏」之一）。

规则：从起点按住，连相邻格到终点——路径上所有数字（含两端）按题面运算：
  「相加」= 路径和 == 目标数；「相减」= 从起点开始依次相减 == 目标数。
棋盘是自绘的（无障碍树里没有数字）→ 截图 → 28×36 ASCII 位图模板匹配（digits_tpl.py）→
4 邻格 DFS 找合法路径 → 沿格子中心 drag。得 ≥3 条才算通过。

用法：python3 -m owlgebra.games.connect [秒数]
"""
import os, sys, time, base64, re, tempfile
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # → scripts/ (duo.py)
from duo import call, page_source, parse

XS = [78, 157, 236, 314]
YS = [428, 509, 591, 673]
BASE = os.path.dirname(os.path.abspath(__file__))

def load_templates():
    """数字模板：digits_tpl.py 里的 ASCII 位图（36 行 × 28 列，'#'=笔画，'.'=底）。"""
    from .digits_tpl import TEMPLATES
    tpl = []
    for ds, arts in TEMPLATES.items():
        for art in arts:
            rows = art.strip("\n").split("\n")
            m = np.array([[1.0 if ch == "#" else 0.0 for ch in row] for row in rows], dtype=float)
            assert m.shape == (36, 28), m.shape
            tpl.append((int(ds), m))
    return tpl

TPL = load_templates()

def _shifted(m, t):
    best = 1.0
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            tt = np.roll(np.roll(t, dy, axis=0), dx, axis=1)
            v = float(np.mean(np.abs(m - tt)))
            if v < best: best = v
    return best

def classify(path):
    im = Image.open(path).convert("L")
    grid = [[None] * 4 for _ in range(4)]
    for r, cy in enumerate(YS):
        for c, cx in enumerate(XS):
            cell = im.crop((cx - 14, cy - 18, cx + 14, cy + 18))
            m = (np.asarray(cell).astype(float) > 110).astype(float)
            per = {}
            for d, t in TPL:
                v = float(np.mean(np.abs(m - t)))
                if d not in per or v < per[d]:
                    per[d] = v
            order = sorted(per.items(), key=lambda kv: kv[1])
            d0, v0 = order[0]
            # near-tie (e.g. 6 vs 8) -> re-check the top candidates with ±1px tolerance
            if len(order) > 1 and order[1][1] - v0 < 0.012:
                cand = order[:3]
                best = None
                for d, _ in cand:
                    for td, t in TPL:
                        if td != d: continue
                        v = _shifted(m, t)
                        if best is None or v < best[1]:
                            best = (d, v)
                grid[r][c] = best
            else:
                grid[r][c] = (d0, v0)
    return grid

def shot(path=None):
    if path is None:
        path = os.path.join(tempfile.gettempdir(), "owlgebra_connect_%d.jpg" % os.getpid())
    d = call("screenshot", {"scale": 1}, timeout=30)
    r = d.get("result", {})
    data = r.get("data") or r.get("image")
    open(path, "wb").write(base64.b64decode(data))
    return path

def state():
    r = page_source(True, 140)
    els = parse(r.get("source", ""))
    target = None; timer = None; score = None; op = "add"
    for e in els:
        t = e["label"].replace("\u200e", "")
        m = re.search(r"(?:结果为|等于)\s*(\d+)", t)
        if m and ("连线" in t or "相加" in t or "相减" in t):
            target = int(m.group(1))
            op = "sub" if "相减" in t else "add"
        if e["type"] == "StaticText" and re.fullmatch(r"\d+:\d+", t.strip()):
            mm, ss = t.strip().split(":"); timer = int(mm) * 60 + int(ss)
        if e["type"] == "StaticText" and re.fullmatch(r"\d+", t.strip()) and e["cy"] < 120 and e["cx"] < 200:
            score = int(t.strip())
    return target, timer, score, op

def dfs_paths(digits, target, allow_diag=False, op="add"):
    nbrs = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    if allow_diag:
        nbrs += [(-1, -1), (-1, 1), (1, -1), (1, 1)]
    results = []
    for r in range(4):
        for c in range(4):
            d0 = digits[r][c]
            if d0 is None: continue
            stack = [(r, c, d0, [(r, c)])]
            while stack:
                r, c, s, path = stack.pop()
                if len(path) >= 2 and s == target:
                    results.append(list(path))
                    continue
                if op == "add":
                    if s >= target:
                        continue
                else:
                    if s <= target:
                        continue
                for dr, dc in nbrs:
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < 4 and 0 <= nc < 4 and (nr, nc) not in path:
                        nd = digits[nr][nc]
                        if nd is None: continue
                        ns = s + nd if op == "add" else s - nd
                        if (ns <= target if op == "add" else ns >= target):
                            stack.append((nr, nc, ns, path + [(nr, nc)]))
    # dedupe (ignore direction)
    seen = set(); out = []
    for p in results:
        key = tuple(sorted(p))
        if key in seen: continue
        seen.add(key); out.append(p)
    out.sort(key=len)
    return out

def drag_path(path):
    pts = []
    for i, (r, c) in enumerate(path):
        x, y = XS[c], YS[r]
        if i == 0:
            pts.append({"x": x, "y": y})
        else:
            pr, pc = path[i - 1]
            px, py = XS[pc], YS[pr]
            pts.append({"x": int(round((px + x) / 2)), "y": int(round((py + y) / 2))})
            pts.append({"x": x, "y": y})
    dur = max(0.25, min(1.5, 0.12 * len(pts) + 0.15))
    call("drag", {"points": pts, "duration": dur}, timeout=30)
    return pts

def main(max_secs=95, allow_diag=False):
    t0 = time.time()
    bad = set()          # path signatures that did not score (misclassification guard)
    def sig(p): return tuple(sorted(p))
    while time.time() - t0 < max_secs:
        st = state()
        if st is None or st[0] is None:
            print("game over / no target"); break
        target, timer, score, op = st
        if timer is not None and timer <= 1:
            print("time up"); break
        p = shot()
        g = classify(p)
        digits = [[(g[r][c][0] if g[r][c][1] < 0.055 else None) for c in range(4)] for r in range(4)]
        print("t", timer, "score", score, "target", target, "grid", [str(digits[r][c]) for r in range(4) for c in range(4)], flush=True)
        paths = dfs_paths(digits, target, allow_diag, op)
        if not paths and not allow_diag:
            paths = dfs_paths(digits, target, True, op)
        if not paths:
            print("  no path found"); time.sleep(0.35); continue
        paths = [p for p in paths if sig(p) not in bad]
        if not paths:
            print("  all candidate paths blacklisted; clear & retry"); bad.clear(); time.sleep(0.4); continue
        path = paths[0]
        print("  drag path", path, flush=True)
        drag_path(path)
        time.sleep(0.3)
        _st2 = state()
        sc2 = _st2[2] if _st2 else None
        print("   -> score now", sc2, flush=True)
        if sc2 is not None and score is not None and sc2 <= score:
            bad.add(sig(path))
            print("   -> no score change; blacklist", sig(path), flush=True)
        elif sc2 is not None and score is not None and sc2 > score:
            bad.clear()
        else:
            # 分数读不到时无法确认路径是否生效；先拉黑，避免反复拖同一条路径直到超时
            bad.add(sig(path))
            print("   -> score unavailable; blacklist", sig(path), flush=True)

if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "95"
    main(int(a))
