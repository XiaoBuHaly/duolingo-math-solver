#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""owlgebra — Duolingo Math 自动解题求解器（owl + algebra）。

对外 API（= 旧 solver.py 的那些名字）：
    base:      read / ev / tap / drag / find_check / find_continue / heading / …
    helpers:   expr_value / parse_expr / parse_expr_rows / blank_pattern / solve_blank / parse_options
    registry:  register / solve_current / types
    state:     one_step / drive_step / drive / run

数学小游戏（独立一栏，不属任何学习主题）：owlgebra/games/（connect / mathcross / moneymaker / magiccube）

新增题型（按「年级」视图组织：topics/<grade>/<unit>/<题型>.py 或 topics/common/）：
    @register("标题关键词", "english keyword", topic="算术")
    def solve_xxx(els, h=None): ...   # 点完答案返回 True；认不出返回 None
然后在 topics/__init__.py（或该单元的 __init__.py）里 import 该模块。
"""
from .base import *
from .helpers import *
from .registry import register, solve_current, types
from .state import one_step, drive_step, drive, run
from . import topics  # noqa: F401  (import 即触发 @register)
