"""按多邻国「年级」视图组织的题型 handler（一级 = 年级 → 二级 = 单元 → 题型文件）。

  年级（App「年级」tab）：grade2 = 小学二年级，grade3…grade6，grade7 = 初一
    grade2/                  小学二年级 —— 6 个单元
      intro/                 小学二年级入门
      add_sub_intro/         加减法入门
      multi_add_sub/         多个数的加减运算
      add_sub_500/           500 以内的加减运算
      time/                  认识时间（time_reading.py：钟表题）
      measurement/           用直尺测量（占位）
    grade3..grade7/          占位（题目先走 common/ 的通用题型）
  common/                  共用题型（跨年级 / 单元）：选择/输入/数线/规律/配对/多选/等式/竖式…

（「学习主题」的算术第 1 级 / 第 2 级 / 几何 / 代数 是 App 的另一种切法，不在这里建目录。）
「数学小游戏」在 owlgebra/games/。

import 顺序 = 注册优先级（先到先得）：common 的前三个 → grade2（认识时间，要排在 fillseq 前面）→ 其余 common。
"""
from .common import input_answer, choice, match  # noqa: F401
from . import grade2  # noqa: F401
from .common import fillseq, multi, selectall, numberline, pattern, equation  # noqa: F401
