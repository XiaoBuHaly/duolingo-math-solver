#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""owlgebra.base — iCTRL 原语 + 读屏 + 找元素（不含任何题型逻辑）。"""
import os, json, re, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from duo import call, page_source, parse, summary

__all__ = [
    "FAST", "AUTO_FOCUS_FIRST", "AUTO_FOCUS_VERIFY", "USE_TYPE", "SETTLE_AFTER_CONTINUE",
    "LAST_BUNDLE", "type_text", "tap", "drag", "read", "clean", "ev", "is_btn",
    "uniq_btns", "find_check", "find_continue", "heading", "tokens_above",
    "fill_fields", "call", "page_source", "parse", "summary",
]

FAST = True

# 多邻国进入填空题时会自动把光标放在第一个空格里 → 第一个 field 不用点
AUTO_FOCUS_FIRST = True
AUTO_FOCUS_VERIFY = True   # 打完读一次屏确认首格真的进了数字；想省这 0.25s 可设 False

# 输入数字：用 type（一次打整串，≈0.45 s，和一次 tap 一样快）代替逐位 tap 数字键盘
USE_TYPE = True

# 点「继续」后下一题入场动画还没落定，太快操作（点选项/拖滑块/type）偶尔会丢 → 等一下再做下一步
SETTLE_AFTER_CONTINUE = 0.35

LAST_BUNDLE = {"b": None}


def type_text(text, clear=False):
    """把整串数字一次打进当前聚焦的输入框（fast + settle:false）。返回 result dict 或 None。
    clear=True 时先发退格清空已有内容（只在纠正/重试时用，正常输入别加，慢 1.1 s）。"""
    params = {"text": str(text), "fast": True, "settle": False}
    if clear:
        params["clear"] = True
    d = call("type", params)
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


def fill_fields(els, fields, vals):
    """依次把 vals 填进 fields（TextField 列表）。

    已有正确值的格子跳过；已有错误值的先清空再填（type clear=True），不会 append 成 "123"。
    第一个空格默认靠自动聚焦；打完读屏确认首格，没进去再点它重填。
    成功返回 True，缺按键/无法清空返回 False。
    """
    if not fields:
        return False
    keymap = {}
    for e in els:
        if e["type"] == "Button" and re.fullmatch(r"[0-9]", ev(e)) and e["cy"] > 500:
            keymap[ev(e)] = e
    verify_first = False
    for i, (f, v) in enumerate(zip(fields, vals)):
        sv = str(v)
        cur = (f.get("value") or "").strip()
        if cur == sv:
            continue
        auto = bool(AUTO_FOCUS_FIRST and i == 0 and cur == "")
        if not auto:
            tap(f["cx"], f["cy"])
        if cur:
            if USE_TYPE and type_text(sv, clear=True) is not None:
                continue
            print("  field already has %r, cannot clear without type" % cur)
            return False
        if USE_TYPE and type_text(sv) is not None:
            if auto:
                verify_first = True
            continue
        for ch in sv:
            k = keymap.get(ch)
            if k is None:
                print("  missing digit", ch)
                return False
            tap(k["cx"], k["cy"])
        if auto:
            verify_first = True
    if verify_first and AUTO_FOCUS_VERIFY:
        els2, _ = read()
        if _field_value_ok(els2, fields[0], vals[0]) is False:
            print("  first field did not auto-focus → tap & retype")
            tap(fields[0]["cx"], fields[0]["cy"])
            if not (USE_TYPE and type_text(vals[0], clear=True) is not None):
                for ch in str(vals[0]):
                    k = keymap.get(ch)
                    if k:
                        tap(k["cx"], k["cy"])
    return True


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
    # title StaticText around y 110-160; 多个候选时取最靠上且最高的，避免依赖树序
    cands = [e for e in els if e["type"] == "StaticText" and 110 <= e["y"] <= 160 and e["h"] >= 20 and ev(e)]
    if not cands:
        return ""
    cands.sort(key=lambda e: (e["y"], -e["h"]))
    return ev(cands[0])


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
