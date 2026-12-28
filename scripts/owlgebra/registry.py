#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""owlgebra.registry — 题型 handler 注册表 + solve_current 路由。

用法：
    @register("选择正确答案", "select the answer", topic="算术")
    def solve_xxx(els, h=None): ...

关键词对 heading 的小写做子串匹配；也可传可调用对象（吃小写 heading → bool）。
按注册顺序（= 模块里的定义顺序）先到先得。
"""
from .base import heading

_REGISTRY = []


def register(*keywords, topic=""):
    def deco(fn):
        _REGISTRY.append((keywords, fn, topic))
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
    for kws, fn, topic in _REGISTRY:
        for kw in kws:
            if _hit(kw, hl):
                return fn(els, h)
    return None


def types():
    """已注册题型：[(keywords, func_name, topic), …]"""
    return [(k, fn.__name__, t) for k, fn, t in _REGISTRY]
