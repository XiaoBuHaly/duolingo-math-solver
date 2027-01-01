#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""owlgebra.state — 状态机：one_step（答一题）/ drive_step（推进一步）/ drive / run。"""
import base64
import os
import re
import shutil
import time

from .base import *
from .base import _sig, _recognizable
from . import registry
from duo import call, summary

# 答错页的文案标记（中 + 英）
# 注意：中文别用裸的「正确答案」——题干标题「选择正确答案 / 输入正确答案 / 在空格中输入正确答案」
# 会含这三个字，而批改页仍带着标题文本（历史 dump 可证），会被误判成答错。要求判定性措辞。
_WRONG_CN = ("不正确", "你的答案", "正确答案：", "正确答案:", "正确答案是", "正确答案为")
_WRONG_EN = ("incorrect", "correct answer:", "your answer", "not quite", "that's not right")

# 通用弹窗按钮规则绝不自动点的词（消费/付费/跳级等不可逆或高代价操作）
POPUP_DENY = ("跳级", "宝石", "购买", "订阅", "支付", "充值", "花费", "能量", "升级", "立即购买", "免费试用",
              "订购", "立省", "开通", "续费", "super",
              "邀请", "提醒一下", "分享",
              "subscribe", "purchase", "buy", "trial", "unlock", "renew", "upgrade", "invite", "share", "remind")
# 底部大按钮「默认不点」：只有文案命中这些明确安全的词才会去点（白名单，防英文付费页等新文案）
POPUP_ALLOW = ("继续", "关闭", "稍后", "下次再说", "以后再说", "暂不", "取消", "放弃", "领取", "知道了", "好的",
               "别提醒了", "打开宝箱", "我可以", "continue", "close", "later", "not now", "got it", "okay", "ok", "claim",
               "dismiss", "skip", "no thanks")
# 弹窗关闭/放弃类按钮（「放弃我的折扣」「关闭」等）——优先于普通弹窗按钮，避免点到付费 CTA
POPUP_CLOSE = ("关闭", "close", "放弃", "以后再说", "暂不", "取消")
_LAST_DUMP = {"key": None, "t": 0}


def _is_denied(text):
    """付费/不可逆按钮匹配不区分大小写（如 SUPER / Super）。"""
    tl = (text or "").lower()
    return any(k.lower() in tl for k in POPUP_DENY)


def _is_allowed(text):
    """底部大按钮是否属于「明确安全可点」的白名单（英文词按单词边界匹配，防 ok 命中 look/book）。"""
    tl = (text or "").lower()
    for k in POPUP_ALLOW:
        kl = k.lower()
        if kl.isascii():
            if re.search(r"(?<![a-z])" + re.escape(kl) + r"(?![a-z])", tl):
                return True
        elif kl in tl:
            return True
    return False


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
        sig = (_sig(els, src) or "")[:400]
        key = (tag, heading(els), sig)
        now = time.time()
        if _LAST_DUMP["key"] == key and now - _LAST_DUMP["t"] < 120:
            print("  [dump skipped: identical screen within 120s]")
            return
        _LAST_DUMP["key"] = key
        _LAST_DUMP["t"] = now
    except Exception:
        pass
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


def _looks_like_mathcross_grid(els):
    """数学填字棋盘指纹：≥8 个 TextField 且横向/纵向各 ≥3 行/列（区别于竖式题的少量空格）。"""
    fs = [e for e in els if e["type"] == "TextField"]
    if len(fs) < 8:
        return False
    xs = {round(f["cx"] / 15.0) for f in fs}
    ys = {round(f["cy"] / 15.0) for f in fs}
    return len(xs) >= 3 and len(ys) >= 3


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
        dump_error("failed", els, src)
        return "failed"
    if any(e["type"] == "TextField" for e in els):
        # 填空类 handler 会聚焦/打字，键盘/布局可能变化：点「检查」前重读一次拿最新坐标
        els_chk, _ = read()
        chk_new = find_check(els_chk)
        if chk_new is not None:
            chk = chk_new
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
            h3 = heading(els3)
            wrong_txts = [t for t in txts3 if t != h3 and _looks_wrong(t)]
            wrong = bool(wrong_txts)
            if wrong:
                print("  !! wrong answer:", wrong_txts[:3])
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
            if e["type"] == "Button" and ("冲鸭" in ev(e) or "开始" == ev(e)) and not _is_denied(ev(e)):
                print("  interstitial tap:", ev(e)); tap(e["cx"], e["cy"]); return "go"
    # grading continue
    cont = find_continue(els)
    if cont is not None:
        tap(cont["cx"], cont["cy"]); time.sleep(SETTLE_AFTER_CONTINUE); return "continue"
    # 魔术方块（数学小游戏）：标题「把数字拖入框中，让每行、每列及对角线相加都等于 N」。
    # 它有 challenge_check_button，必须在「题目 → one_step」之前拦，否则会被当 unknown 题。
    if any(e["type"] == "StaticText" and "对角线" in ev(e) and re.search(r"等于\s*\d+", ev(e)) for e in els):
        from .games import magiccube
        print("  magiccube: auto-play")
        if magiccube.play():
            return "magiccube"
    # 赚钱达人（数学小游戏）：标题「选择最有利的选项」，59 秒倒计时
    if "选择最有利的选项" in heading(els):
        from .games import moneymaker
        print("  moneymaker: auto-play")
        if moneymaker.play() is not None:
            return "moneymaker"
    # question screen
    chk = find_check(els)
    if chk is not None and ev(chk) != "继续":
        return one_step(els, src)
    if chk is not None and ev(chk) == "继续":
        tap(chk["cx"], chk["cy"]); time.sleep(SETTLE_AFTER_CONTINUE); return "continue(generic)"
    # 数学填字（小游戏 / 路径上的「游戏：数学填字」节点）：没有 challenge_check_button，检查是左下角普通按钮。
    # heading「在空格中输入正确答案」竖式题也用，所以还要形状指纹：≥8 个 TextField 且横纵各 ≥3 列/行
    if chk is None and "在空格中输入正确答案" in heading(els) and _looks_like_mathcross_grid(els):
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
    # 单元路径页/课程卡片上的启动按钮（如「开始复习 +5 经验」）不一定带 id，且常在中部 (cy≈430)
    for e in els:
        t = ev(e)
        if e["type"] == "Button" and "开始" in t and ("经验" in t or "复习" in t) and not _is_denied(t):
            print("  start button:", t); tap(e["cx"], e["cy"]); return "start_text"
    # 小游戏开始页的「开始游戏」按钮
    for e in els:
        if e["type"] == "Button" and ev(e) == "开始游戏" and not _is_denied(ev(e)):
            print("  start game button"); tap(e["cx"], e["cy"]); return "start_game"
    # popup buttons: prefer explicit dismiss/close buttons, then bottom primary buttons
    close_c = [e for e in els if e["type"] == "Button" and ev(e) and any(k in ev(e).lower() for k in POPUP_CLOSE)
               and not _is_denied(ev(e))]
    if close_c:
        # 非题目界面、又不是底部唯一弹窗时才优先关闭（避免把答题页的「跳过/关闭」误当弹窗关掉）
        if find_check(els) is None and find_continue(els) is None:
            e = max(close_c, key=lambda x: x["cy"])
            print("  popup close tap:", ev(e), e["cx"], e["cy"])
            tap(e["cx"], e["cy"]); return "popup_close:" + ev(e)
    cand = [e for e in els if e["type"] == "Button" and e["w"] > 200 and e["cy"] > 600 and ev(e)
            and not _is_denied(ev(e))]
    if cand:
        safe = [e for e in cand if _is_allowed(ev(e))]
        if safe:
            e = max(safe, key=lambda x: x["cy"])
            print("  popup tap:", ev(e), e["cx"], e["cy"])
            tap(e["cx"], e["cy"]); return "popup:" + ev(e)
        # 连胜庆祝页：有「分享」小按钮 + 一个大号个性化文案按钮（如「谁也挡不住小布HALY！」）→ 点后者继续
        if any(x["type"] == "Button" and ev(x) == "分享" for x in els):
            e = max(cand, key=lambda x: x["cy"])
            print("  streak popup tap:", ev(e), e["cx"], e["cy"])
            tap(e["cx"], e["cy"]); return "popup:" + ev(e)
        print("  popup button not in allow-list; refusing to tap:", [ev(x) for x in cand])
        print(summary(src))
        return "unknown"
    denied = [ev(e) for e in els if e["type"] == "Button" and e["w"] > 200 and e["cy"] > 600 and ev(e)
              and _is_denied(ev(e))]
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
    # 单元路径页：部分页面没有 path_active_lesson id，只有 Cell「第 N 级」
    cells = [e for e in els if e["type"] == "Cell" and re.match(r"^第\s*\d+\s*级$", ev(e)) and e["cy"] > 200]
    if cells:
        e = cells[0]
        print("  path cell:", ev(e)); tap(e["cx"], e["cy"]); return "path_cell"
    # 非题目界面只有小「关闭」按钮（如 SUPER 付费墙刚弹出、内容还没加载）时点关闭，不报 unknown
    if find_check(els) is None and find_continue(els) is None:
        for e in els:
            if e["type"] == "Button" and ev(e) == "关闭":
                print("  close icon tap"); tap(e["cx"], e["cy"]); return "close_icon"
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
