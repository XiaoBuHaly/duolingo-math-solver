#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""owlgebra.state — 状态机：one_step（答一题）/ drive_step（推进一步）/ drive / run。"""
import time

from .base import *
from .base import _sig, _recognizable
from . import registry
from duo import call, summary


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
            print("graded; tapping continue:", [ev(e) for e in els3 if e["type"] == "StaticText" and ev(e)][:6])
            tap(cont3["cx"], cont3["cy"])
            time.sleep(SETTLE_AFTER_CONTINUE)
            return "graded"
        chk3 = find_check(els3)
        if chk3 is not None and _sig(els3, src3) != sig0:
            print("went straight to next question")
            return "next"
        if any(e["type"] == "Button" and ("领取经验" in ev(e) or e["id"] == "session_complete_continue") for e in els3):
            return "next"
        time.sleep(0.05)
    print("poll after check timed out; screen:")
    print(summary(src3))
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
    if chk is None and heading(els) == "在空格中输入正确答案":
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
    # popup buttons: prefer bottom primary buttons
    cand = [e for e in els if e["type"] == "Button" and e["w"] > 200 and e["cy"] > 600 and ev(e) and "跳级" not in ev(e)]
    if cand:
        e = max(cand, key=lambda x: x["cy"])
        print("  popup tap:", ev(e), e["cx"], e["cy"])
        tap(e["cx"], e["cy"]); return "popup:" + ev(e)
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
