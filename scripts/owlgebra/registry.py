#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""owlgebra.registry — 题型 handler 注册表 + solve_current 路由。

用法：
    @register("选择正确答案", "select the answer", topic="算术")
    def solve_xxx(els, h=None): ...

关键词对 heading 的小写做子串匹配；也可传可调用对象（吃小写 heading → bool）。
priority 越大越先匹配（默认 0）；同 priority 按注册顺序（= 模块 import 顺序）先到先得。
需要压过通用关键词的专属题型（如钟表题 vs 「填入」）用 priority=10，别依赖 import 顺序。
"""
from .base import heading

_REGISTRY = []      # [(priority, seq, keywords, fn, topic)]
_SEQ = [0]


def register(*keywords, topic="", priority=0):
    def deco(fn):
        _SEQ[0] += 1
        _REGISTRY.append((priority, _SEQ[0], keywords, fn, topic))
        _REGISTRY.sort(key=lambda t: (-t[0], t[1]))
        return fn
    return deco


def _hit(kw, hl):
    if callable(kw):
        return bool(kw(hl))
    return kw.lower() in hl


def solve_current(els, src):
    h = heading(els)
    hl = h.lower()
    print("HEADING:", h)
    for _prio, _seq, kws, fn, topic in _REGISTRY:
        for kw in kws:
            if _hit(kw, hl):
                return fn(els, h)
    return None


def types():
    """已注册题型：[(keywords, func_name, topic), …]（按实际匹配顺序）"""
    return [(k, fn.__name__, t) for _prio, _seq, k, fn, t in _REGISTRY]
