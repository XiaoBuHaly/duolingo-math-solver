#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""算术 · 认识时间（钟表）。「认识时间」是年级视图里的单元，不是学习主题，handler 归在算术下。"""
import re

from ...base import *


def parse_time_text(s):
    """'6:00' → 360（分钟数）；失败 None。"""
    m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", s or "")
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2))
    if mi >= 60 or h > 24:
        return None
    return (h % 12) * 60 + mi


def parse_clock_label(s):
    """'图为一块钟表，时针指向 8，分针指向 12' → 480（分钟数）；失败 None。"""
    mh = re.search(r"时针指向\s*(\d+)", s or "")
    mm = re.search(r"分针指向\s*(\d+)", s or "")
    if not mh or not mm:
        return None
    h = int(mh.group(1)) % 12
    mi = (int(mm.group(1)) % 12) * 5   # 分针指向 12 → 0 分，指向 1 → 5 分 …
    return h * 60 + mi


def solve_clock_pattern(opts, pairs):
    """「按规律找答案」的钟面变体：左列是时间文字，右列是钟面（a11y 读不到）。

    选项是两张钟面，可用 label 里的「时针指向 X，分针指向 Y」解析出时间。
    规律按「左列文字 = 右侧钟面」的对应关系取最后一行左侧的时间。
    """
    qleft = None
    for l, r in pairs:
        if "?" in (l + r) or "\uff1f" in (l + r):
            qleft = l
    if qleft is None:
        return None
    qv = parse_time_text(qleft)
    parsed = [(b, t, parse_clock_label(t)) for b, t in opts]
    if qv is not None:
        for b, t, v in parsed:
            if v == qv:
                tap(b["cx"], b["cy"])
                return True
    # 兜底：左列时间等差数列的下一项
    lv = [parse_time_text(l) for l, _ in pairs]
    lv = [v for v in lv if v is not None]
    if len(lv) >= 2:
        nxt = lv[-1] + (lv[-1] - lv[-2])
        for b, t, v in parsed:
            if v == nxt:
                tap(b["cx"], b["cy"])
                return True
    return None
