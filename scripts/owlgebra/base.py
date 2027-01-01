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
    "fill_fields", "call", "page_source", "parse", "summary", "TapMissed",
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


def _norm_val(s):
    """输入框文字归一：全角负号/连字符、全角冒号、空格差异不算不一致（屏幕键盘的 − 是 U+2212）。"""
    return (str(s or "").strip()
            .replace("\u2212", "-").replace("\u2013", "-").replace("\uff0d", "-")
            .replace("\uff1a", ":").replace(" ", ""))


def _field_value_ok(els_after, field, want):
    cand = [e for e in els_after if e["type"] == "TextField"
            and abs(e["cx"] - field["cx"]) < 12 and abs(e["cy"] - field["cy"]) < 12]
    if not cand:
        return None
    v = _norm_val(cand[0].get("value"))
    return v == _norm_val(want)


_KEY_ALT = {":": [":", "："], "-": ["-", "\u2212", "\uff0d"], ".": [".", "\uff0e"]}


def _keypad_map(els, min_cy=500):
    """数字键盘按钮：0-9 以及小数点/冒号/负号（「这是几点」有 : 键，小數题有 . 键）。"""
    km = {}
    for e in els:
        if e["type"] != "Button" or e["cy"] <= min_cy:
            continue
        t = ev(e)
        if re.fullmatch(r"[0-9]", t) or t in (":", "\uff1a", "-", "\u2212", "\uff0d", ".", "\uff0e"):
            km[t] = e
    return km


def _key_for(ch, km):
    for k in _KEY_ALT.get(ch, [ch]):
        if k in km:
            return km[k]
    return None


def _put_value(sv, cur, use_type, km, force_clear=False):
    """往已聚焦的输入框写 sv；cur 为框内已有文本。force_clear=True 时强制先清空。返回是否成功。"""
    if use_type:
        if type_text(sv, clear=(bool(cur) or force_clear)) is not None:
            return True
    if cur:
        # 清不掉就不硬填，避免 append 成 "123"
        print("  field already has %r, cannot clear" % cur)
        return False
    for ch in sv:
        k = _key_for(ch, km)
        if k is None:
            print("  missing digit", ch)
            return False
        tap(k["cx"], k["cy"])
    return True


def _cur_value_after(els_after, field):
    cand = [e for e in els_after if e["type"] == "TextField"
            and abs(e["cx"] - field["cx"]) < 12 and abs(e["cy"] - field["cy"]) < 12]
    return (cand[0].get("value") or "") if cand else None


def fill_fields(els, fields, vals, use_type=None, auto_focus=None, verify=None, keymap=None):
    """统一的「往 TextField 输入」方法（所有题型的填空都走这里，别在各 handler 里手写 tap/type）。

    - 多邻国自动把光标放在第一个输入框：首个空格默认不再点它（auto_focus=True），
      依赖自动聚焦时打完读屏确认，没进去再点它重填（AUTO_FOCUS_VERIFY）。
    - 其余格子一律先点聚焦；已有正确值跳过；已有错值先 clear 再填，绝不 append。
    - 默认可用 type 一次打整串（约 0.45s），失败回退屏幕键盘；特殊场景可传：
        use_type=False     只允许点屏幕键盘（如数学填字「检查」不认 type 填的格子）
        auto_focus=False   每格都先点（如填字里逐格跳转）
        verify=False       不读屏校验（如填字格子的 value 不反映已输入内容）
        keymap=...         自定义键盘按钮表
    返回 True/False。
    """
    if not fields:
        return False
    use_type = USE_TYPE if use_type is None else use_type
    auto_focus = AUTO_FOCUS_FIRST if auto_focus is None else auto_focus
    verify = AUTO_FOCUS_VERIFY if verify is None else verify
    km = keymap if keymap is not None else _keypad_map(els)
    fields = list(fields)
    vals = list(vals)
    if len(fields) != len(vals):
        print("  fields/vals length mismatch:", len(fields), len(vals))
        return False
    jobs = []          # 实际动过的格子 (field, sv, used_auto)
    for i, (f, v) in enumerate(zip(fields, vals)):
        sv = str(v)
        cur = (f.get("value") or "").strip()
        if _norm_val(cur) == _norm_val(sv):
            continue
        auto = bool(auto_focus and i == 0 and cur == "")
        if not auto:
            tap(f["cx"], f["cy"])
        if not _put_value(sv, cur, use_type, km):
            return False
        jobs.append((f, sv, auto))
    if verify and jobs:
        # 一次读屏核对全部写过的格子；缺失/不一致的只重试一次，且重试后必须再读到正确值。
        els2, _ = read()
        if any(_field_value_ok(els2, f, sv) is None for f, sv, _auto in jobs):
            els2, _ = read()          # 过渡帧可能暂时读不到输入框，再给一次机会
        retry = []
        for f, sv, _auto in jobs:
            ok = _field_value_ok(els2, f, sv)
            if ok is True:
                continue
            if ok is None:
                print("  field not found in readback; refusing to submit unverified input")
                return False
            print("  field value mismatch, tap & retype:", sv)
            retry.append((f, sv))
        if retry:
            for f, sv in retry:
                tap(f["cx"], f["cy"])
                cur_after = _cur_value_after(els2, f)
                if cur_after is None:
                    return False
                if not _put_value(sv, cur_after, use_type, km, force_clear=bool(cur_after)):
                    return False
            els3, _ = read()
            for f, sv in retry:
                if _field_value_ok(els3, f, sv) is not True:
                    print("  field still incorrect after retry:", sv)
                    return False
    return True


class TapMissed(RuntimeError):
    """strict 模式下 tap 回报未命中（hit=False / hit_warning）。"""


def tap(x, y, quiet=True, strict=False):
    """点一下。返回 result dict。

    iCTRL 的 tap 结果里有 hit / hit_warning 字段：没点到元素时以前被静默丢弃。
    现在：命中失败会打一行 [tap miss?] 日志；strict=True 时直接抛 TapMissed。
    """
    params = {"x": int(x), "y": int(y)}
    if FAST:
        params["settle"] = False
    d = call("tap", params)
    r = d.get("result", d)
    if isinstance(r, dict) and (r.get("hit") is False or r.get("hit_warning")):
        print("  [tap miss?] (%d,%d) hit=%r hit_warning=%r" % (int(x), int(y), r.get("hit"), r.get("hit_warning")))
        if strict:
            raise TapMissed((x, y, r.get("hit"), r.get("hit_warning")))
    return r


def drag(points, duration=1.2, strict=False):
    """拖拽。和 tap 一样检查结果的 hit / hit_warning（失败时打 [drag miss?] 日志，strict 抛 TapMissed）。"""
    params = {"points": points, "duration": duration}
    if FAST:
        params["settle"] = False
    d = call("drag", params)
    r = d.get("result", d)
    if isinstance(r, dict) and (r.get("hit") is False or r.get("hit_warning")):
        print("  [drag miss?] %s hit=%r hit_warning=%r" % (str(points[:1])[:60], r.get("hit"), r.get("hit_warning")))
        if strict:
            raise TapMissed((points, r.get("hit"), r.get("hit_warning")))
    return r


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
        # 只有一个小「关闭」按钮的弹窗（如 SUPER 付费墙刚弹出、内容未加载）也算可识别，
        # 避免 drive_step 开头的 wait-for-recognizable 每轮空转 6 秒。
        if e["type"] == "Button" and ev(e) in ("关闭", "close"):
            return True
    return False
