"""算术（学习主题）—— 第二级：每个题型一个文件。

import 顺序 = 注册优先级（先到先得）：
  input_answer（输入正确答案 / 数字键盘，含竖式优先）→ choice → match → time_reading（钟表题，含
  「标出以下时间」「过了多少」「这是几点」「选择匹配的选项」「这是多少小时」「看看下图是多少小时」）
  → fillseq → multi → selectall → numberline → pattern → equation   (vertical 由 input_answer 内部 import)

加新题型：在本目录新建 xxx.py（照抄现有文件的头 + @register），然后在这里 import。
"""
from . import input_answer  # noqa: F401
from . import choice        # noqa: F401
from . import match         # noqa: F401
from . import time_reading  # noqa: F401  (钟表题：要排在 fillseq 等泛化关键词之前)
from . import fillseq       # noqa: F401
from . import multi         # noqa: F401
from . import selectall     # noqa: F401
from . import numberline    # noqa: F401
from . import pattern       # noqa: F401
from . import equation      # noqa: F401
