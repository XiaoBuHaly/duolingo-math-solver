#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""owlgebra.state — 状态机：one_step（答一题）/ drive_step（推进一步）/ drive / run。"""
import base64
import os
import shutil
import time

from .base import *
from .base import _sig, _recognizable
from . import registry
from duo import call, summary

# 答错页的文案标记（中 + 英）
_WRONG_CN = ("不正确", "你的答案", "正确答案")
_WRONG_EN = ("incorrect", "correct answer:", "your answer", "not quite", "that's not right")

# 通用弹窗按钮规则绝不自动点的词（消费/付费/跳级等不可逆或高代价操作）
POPUP_DENY = ("跳级", "宝石", "购买", "订阅", "支付", "充值", "花费", "能量", "升级", "立即购买", "免费试用", "订购", "SUPER")


def _looks_wrong(t):
    tl = t.lower()
    # 题干里常见的 "choose/select the correct answer" 是中性文案，不是答错
    if "correct answer" in tl and ("choose" in tl or "select" in tl):
        return False
    return any(k in t for k in _WRONG_CN) or any(k in tl for k in _WRONG_EN)


def dump_error(tag, els, src, extra=""):
    """把一次失败（答错 / unknown）的现场存下来，方便事后 debug：
    scripts/debug_errors/<时间>_<tag>/ 里放截图 jpg + 无障碍树 txt + info.txt；同目录 log.txt 追加一行。
    """
    try:
        root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "debug_errors")
        os.makedirs(root, exist_ok=True)
        ts = time.strftime("%m%d_%H%M%S")
        d = os.path.join(root, "%s_%s" % (ts, tag))
        os.makedirs(d, exist_ok=True)
        shot = call("screenshot", {"scale": 1})
        r = shot.get("result", {}) if isinstance(shot, dict) else {}
        data = r.get("data") or r.get("image")
        if data:
            open(os.path.join(d, "screen.jpg"), "wb").write(base64.b64decode(data))
        open(os.path.join(d, "tree.txt"), "w").write(src or "")
        texts = [ev(e) for e in els if e["type"] == "StaticText" and ev(e)]
        info = "tag=%s\nheading=%s\ntexts=%s\nextra=%s\n" % (tag, heading(els), " | ".join(texts[:30]), extra)
        open(os.path.join(d, "info.txt"), "w").write(info)
        with open(os.path.join(root, "log.txt"), "a") as f:
            f.write("%s\t%s\t%s\t%s\n" % (ts, tag, heading(els), extra.replace("\n", " ")))
        # 只保留最新的 200 份现场（截图含用户屏幕内容，也不让目录无限增长）
        try:
            dirs = sorted(x for x in os.listdir(root) if os.path.isdir(os.path.join(root, x)))
            for old in dirs[:-200]:
                shutil.rmtree(os.path.join(root, old), ignore_errors=True)
        except Exception:
            pass
        print("  [dump]", d)
    except Exception as ex:
        print("  [dump failed]", repr(ex))


def one_step(els=None, src=None):
    """Fast path: read state -> solve -> tap check -> poll for grade/next."""
    if els is None:
        els, src = read()
    cont = find_continue(els)
    if cont is not None:
        print("TAP continue", cont["cx"], cont["cy"])
        tap(cont["cx"], cont["cy"])
        time.sleep(SETTLE_AFTER_CONTINUE)
        return "graded"
    chk = find_check(els)
    if chk is None:
        print("NO check button. Screen:")
        print(summary(src or ""))
        return "unknown"
    if ev(chk) == "继续":
        tap(chk["cx"], chk["cy"])
        time.sleep(SETTLE_AFTER_CONTINUE)
        return "graded"
    sig0 = _sig(els, src)
    r = registry.solve_current(els, src)
    if r is None:
        print("UNKNOWN QUESTION:")
        print(summary(src or ""))
        dump_error("unknown", els, src)
        return "unknown"
    if r is False:
        return "failed"
    print("TAP check")
    tap(chk["cx"], chk["cy"])
    # poll for graded banner or next question
    t0 = time.time()
    while time.time() - t0 < 5.0:
        els3, src3 = read()
        cont3 = find_continue(els3)
        if cont3 is not None:
            txts3 = [ev(e) for e in els3 if e["type"] == "StaticText" and ev(e)]
            print("graded; tapping continue:", txts3[:6])
            wrong = any(_looks_wrong(t) for t in txts3)
            if wrong:
                print("  !! wrong answer:", [t for t in txts3 if _looks_wrong(t)][:3])
                dump_error("wrong", els3, src3, " | ".join(txts3[:8]))
            tap(cont3["cx"], cont3["cy"])
            time.sleep(SETTLE_AFTER_CONTINUE)
            return "wrong" if wrong else "graded"
        chk3 = find_check(els3)
        if chk3 is not None and _sig(els3, src3) != sig0:
            print("went straight to next question")
            return "next"
        if any(e["type"] == "Button" and ("领取经验" in ev(e) or e["id"] == "session_complete_continue") for e in els3):
            return "next"
        time.sleep(0.05)
    print("poll after check timed out; screen:")
    print(summary(src3))
    dump_error("timeout", els3, src3)
    return "unknown"

def run(steps):
    for i in range(steps):
        print("=== step", i)
        st = one_step()
        print(" ->", st)
        if st in ("unknown", "failed"):
            break

def drive_step():
    t0 = time.time()
    while True:
        els, src = read()
        b = LAST_BUNDLE.get("b")
        if b and b != "com.duolingo.DuolingoMobile":
            print("  foreground is", b, "- relaunching Duolingo")
            call("launch_app", {"bundle_id": "com.duolingo.DuolingoMobile"})
            return "relaunch"
        if _recognizable(els) or time.time() - t0 > 6:
            break
        time.sleep(0.05)
    ids = {e["id"] for e in els}
    labels = [ev(e) for e in els]
    # interstitial prompts with a CTA button (e.g. 错题回顾 "小布HALY冲鸭！")
    if not heading(els):
        for e in els:
            if e["type"] == "Button" and ("冲鸭" in ev(e) or "开始" == ev(e)):
                print("  interstitial tap:", ev(e)); tap(e["cx"], e["cy"]); return "go"
    # grading continue
    cont = find_continue(els)
    if cont is not None:
        tap(cont["cx"], cont["cy"]); time.sleep(SETTLE_AFTER_CONTINUE); return "continue"
    # question screen
    chk = find_check(els)
    if chk is not None and ev(chk) != "继续":
        return one_step(els, src)
    if chk is not None and ev(chk) == "继续":
        tap(chk["cx"], chk["cy"]); time.sleep(SETTLE_AFTER_CONTINUE); return "continue(generic)"
    # 数学填字（小游戏 / 路径上的「游戏：数学填字」节点）：没有 challenge_check_button，检查是左下角普通按钮
    if chk is None and "在空格中输入正确答案" in heading(els):
        from .games import mathcross
        if mathcross.play(els):
            return "mathcross"
    # 连线凑数大作战（路径节点）：标题「连线…数字」+ 自绘棋盘「？？？」
    if chk is None and "连线" in heading(els) and any(ev(e) == "？？？" for e in els):
        from .games import connect
        print("  connect: auto-play")
        connect.main(88)
        return "connect"
    # lesson complete (claim xp)
    for e in els:
        if e["type"] == "Button" and ("领取经验" in ev(e) or e["id"] == "session_complete_continue"):
            tap(e["cx"], e["cy"]); return "claim_xp"
    # path: start lesson
    for e in els:
        if e["id"] == "path_lesson_start_button":
            print("  path start:", ev(e)); tap(e["cx"], e["cy"]); return "start_lesson"
    for e in els:
        if e["id"] == "path_active_lesson":
            print("  active lesson cell"); tap(e["cx"], e["cy"]); return "start_active"
    # popup buttons: prefer bottom primary buttons, but never auto-tap paid/irreversible ones
    cand = [e for e in els if e["type"] == "Button" and e["w"] > 200 and e["cy"] > 600 and ev(e)
            and not any(k in ev(e) for k in POPUP_DENY)]
    if cand:
        e = max(cand, key=lambda x: x["cy"])
        print("  popup tap:", ev(e), e["cx"], e["cy"])
        tap(e["cx"], e["cy"]); return "popup:" + ev(e)
    denied = [ev(e) for e in els if e["type"] == "Button" and e["w"] > 200 and e["cy"] > 600 and ev(e)
              and any(k in ev(e) for k in POPUP_DENY)]
    if denied:
        print("  popup only has denied buttons; refusing to tap:", denied)
        print(summary(src))
        return "unknown"
    # chest: only when nothing else is tappable
    for e in els:
        if e["id"] == "tiered_chest":
            tap(196, 426); return "chest"
    for e in els:
        if e["type"] == "Button" and "打开宝箱" in ev(e):
            tap(e["cx"], e["cy"]); return "open_chest_node"
    print("NO HANDLER. Screen:")
    print(summary(src))
    return "unknown"

def drive(n):
    for i in range(n):
        print("=== drive", i)
        try:
            st = drive_step()
        except Exception as ex:
            print("EXC", repr(ex)); break
        print(" ->", st)
        if st == "unknown":
            break
