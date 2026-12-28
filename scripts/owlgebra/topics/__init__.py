"""按多邻国「学习主题」分组的题型 handler —— 第一级 = 主题（两级结构：主题 → 题型）。

学习主题（App「学习主题」页里的那些；「数学小游戏」不在这里，见 owlgebra/games/）：
  arithmetic/        算术第 1 级 / 第 2 级（包：每个题型一个文件，import 顺序 = 注册优先级）
  geometry/          几何（占位包）
  algebra/           代数（占位包）

注意：「认识时间」「用直尺测量」是「年级」视图里的单元，不是「学习主题」，所以不在这里。
新增主题：本目录建 xxx/ 包（__init__.py + 题型文件），或先建 xxx.py；然后在本文件 import。
"""
from . import arithmetic   # noqa: F401
from . import geometry     # noqa: F401
from . import algebra      # noqa: F401
