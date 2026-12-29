"""小学二年级 —— 6 个单元（与 App「年级」视图一致）。

  小学二年级入门 / 加减法入门 / 多个数的加减运算 / 500 以内的加减运算 / 认识时间 / 用直尺测量

目前只有「认识时间」有专属 handler（钟表题）；其余单元的题走 ../common/ 里的通用题型。
"""
from . import time
from . import measurement  # noqa: F401  (认识时间：钟表题 —— 要排在上层 common 的 fillseq 之前)
