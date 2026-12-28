#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""owlgebra.base — iCTRL 原语 + 读屏 + 找元素（不含任何题型逻辑）。"""
import os, json, re, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from duo import call, page_source, parse, summary


FAST = True

# 多邻国进入填空题时会自动把光标放在第一个空格里 → 第一个 field 不用点
AUTO_FOCUS_FIRST = True
AUTO_FOCUS_VERIFY = True   # 打完读一次屏确认首格真的进了数字；想省这 0.25s 可设 False

# 输入数字：用 type（一次打整串，≈0.45 s，和一次 tap 一样快）代替逐位 tap 数字键盘
USE_TYPE = True

# 点「继续」后下一题入场动画还没落定，太快操作（点选项/拖滑块/type）偶尔会丢 → 等一下再做下一步
SETTLE_AFTER_CONTINUE = 0.35

def type_text(text):
    """把整串数字一次打进当前聚焦的输入框（fast + settle:false）。返回 result dict 或 None。"""
    d = call("type", {"text": str(text), "fast": True, "settle": False})
    r = d.get("result", d)
    if isinstance(r, dict) and str(r.get("message", "")).startswith(("Fast typed", "Typed", "Cleared")):
        print("  [type]", text)
        return r
    return None

def _field_value_ok(els_after, field, want):
    cand = [e for e in els_after if e["type"] == "TextField"
            and abs(e["cx"] - field["cx"]) < 12 and abs(e["cy"] - field["cy"]) < 12]
    if not cand:
        return None
    v = (cand[0].get("value") or "").strip()
    return v == str(want).strip()

def tap(x, y, quiet=True):
    params = {"x": int(x), "y": int(y)}
    if FAST:
        params["settle"] = False
    d = call("tap", params)
    r = d.get("result", d)
    return r

def drag(points, duration=1.2):
    params = {"points": points, "duration": duration}
    if FAST:
        params["settle"] = False
    d = call("drag", params)
    return d.get("result", d)

LAST_BUNDLE = {"b": None}

LAST_BUNDLE = {"b": None}

def read():
    r = page_source(True, 260)
    src = r.get("source", "")
    LAST_BUNDLE["b"] = r.get("bundle_id")
    return parse(src), src

def clean(s):
    return s.replace("\u200e", "").replace("\u200f", "").replace("\u00a0", " ").strip()

def ev(e):
    return clean(e["label"])

def is_btn(e):
    return e["type"] == "Button"

def uniq_btns(btns):
    """新版无障碍树里每个选项卡会出现两个同框 Button（一个有 label、一个空 label 带子 StaticText）
    → 按中心点去重，保留有 label 的那个。"""
    seen = {}
    for b in btns:
        k = (round(b["cx"] / 6), round(b["cy"] / 6))
        if k not in seen or (ev(b) and not ev(seen[k])):
            seen[k] = b
    return list(seen.values())

def find_check(els):
    for e in els:
        if e["id"] == "challenge_check_button":
            return e
    return None

def find_continue(els):
    for e in els:
        if e["id"] == "grading_banner_continue":
            return e
    for e in els:
        if e["type"] == "Button" and ("继续" in ev(e) or "我成功了" in ev(e)) and e["cy"] > 700:
            return e
    return None

def heading(els):
    # title StaticText around y 110-160
    for e in els:
        if e["type"] == "StaticText" and 110 <= e["y"] <= 160 and e["h"] >= 20:
            return ev(e)
    return ""

def tokens_above(els, ymax):
    return sorted([e for e in els if e["type"] == "StaticText" and e["y"] < ymax and ev(e)], key=lambda e: (e["x"]))

def _sig(els, src):
    hs = heading(els)
    texts = tuple(ev(e) for e in els if e["type"] == "StaticText" and ev(e) and e["y"] < 420)
    return (hs, texts)

def _recognizable(els):
    if find_check(els) or find_continue(els):
        return True
    if heading(els):
        return True
    for e in els:
        if e["id"] in ("path_lesson_start_button", "tiered_chest", "path_active_lesson",
                       "session_complete_continue", "tab_skill_tree"):
            return True
        if e["type"] == "Button" and ev(e) and e["cy"] > 600 and e["w"] > 200:
            return True
    return False
