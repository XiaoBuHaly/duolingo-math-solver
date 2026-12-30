# duolingo-math-solver

**An AI Agent Skill** — 让 AI Agent 通过 [iCTRL](https://github.com/OpenMinis/iCtrl) 在 iPhone 上自动做多邻国（Duolingo）数学课程。

- `SKILL.md` 是这个 skill 的定义（YAML frontmatter `name` / `description` / `triggers` + 操作说明；Minis / Claude Skills 通用格式）
- `scripts/` 是它自带的工具：确定性的本地 Python 求解器（读无障碍树 → 判题型 → 求值 → tap）。
  循环里没有 LLM —— 模型只在写代码 / 补题型时出现

> **Who is this for:** AI agents（例如带 iCTRL 的 Minis on iPhone）。
> 人类也可以照着 `SKILL.md` 跑脚本、当参考实现用，但它不是面向人类的独立 App。

## 作为 Skill 使用

1. 把整个目录放进 skill 目录：
   - Minis（iPhone）：`/var/minis/skills/duolingo-math-solver/`
   - Claude Code：`~/.claude/skills/duolingo-math-solver/`
2. Agent 命中 `SKILL.md` 的 description（“去多邻国把…单元做完 / 自动做题 / 刷数学”）时会加载它
3. **先读 `SKILL.md`**：前置条件、核心循环、题型 → handler 表、踩坑、unknown 兜底、怎么加新题型

## 能做什么

- **学习路径**（「学习主题」→ 算术）10 个题型 handler：
  选择正确答案 · 输入正确答案 · 在数线上标出答案 · 按规律找答案 · 选择配对 ·
  选择所有匹配的选项 · 填入对应的 N 的倍数 · 完成这个等式 · 三题连答 · 在空格中输入正确答案（竖式）
  （含挖空、竖排多行、中英混排标题等变体）
- **数学小游戏**（独立一栏，跨主题）：连线凑数大作战 · 数学填字 · 赚钱达人 · 魔术方块
- 快模式约 **3.2 s / 题**（单次 tap 的地板 ≈ 0.45 s，page_source ≈ 0.2–0.3 s）

## 目录

```
SKILL.md                        skill 定义 + 操作说明（先读它）
README.md
references/
  OPTIMIZATION_BRIEF.md         耗时档案 / 各题型流程 / 优化候选
  MATH_GAMES_NOTES.md           数学小游戏玩法笔记
tests/
  test_offline.py               离线回归测试（假元素/假设备响应，无需手机与网络）
scripts/
  duo.py                        call()（FastRPC 优先 / CLI 回退）+ page_source + parse
  fastrpc.py                    常驻 HMAC-SHA256 envelope RPC 客户端（读 ~/.ictrl/token.json）
  runner.py                     顶层循环 + 超时/卡死自恢复
  owlgebra/                     求解器包（owl + algebra）
    __init__.py / __main__.py     python3 -m owlgebra [show|types|one|run N]
    base.py                      iCTRL 原语：tap / drag / read / find_check / heading / flags
    helpers.py                   表达式 / 挖空 / 选项 解析工具
    registry.py                  @register 注册表 + solve_current 路由
    state.py                     状态机 one_step / drive_step / drive / run
    topics/                      按「年级」视图：年级 → 单元 → 题型 文件（ASCII 目录名）
      common/                      共用题型（跨年级/单元）：choice / input_answer / match / fillseq /
                                   multi / selectall / numberline / pattern / equation / vertical
      grade2/                      小学二年级（6 单元）
        intro/ add_sub_intro/ multi_add_sub/ add_sub_500/   占位
        time/                        认识时间 → time_reading.py（钟表题）
        measurement/                 用直尺测量（占位）
      grade3/ grade4/ grade5/ grade6/ grade7(初一)/   占位
    games/                       数学小游戏 —— 独立一栏，不属任何主题
      connect.py                 连线凑数大作战（模板匹配 + DFS + drag）
      mathcross.py               数学填字
      moneymaker.py              赚钱达人
      magiccube.py               魔术方块
      digits_tpl.py              数字 1–9 模板（ASCII 位图：'#'/'.' 的 36×28 图，44 条）
```

## 快速开始（手工调试 / 开发时）

```bash
cd scripts
python3 -m owlgebra show                 # 看当前屏（heading / 按钮 / 坐标）
python3 -m owlgebra types                # 列出已注册的题型 handler
python3 -u runner.py 500                 # 主循环做题
python3 -m owlgebra.games.connect 85     # 连线凑数大作战（90 秒一局）
python3 -m owlgebra.games.mathcross      # 数学填字（解析→求解）
python3 -m owlgebra.games.moneymaker     # 赚钱达人（整局）
python3 -m owlgebra.games.magiccube      # 魔术方块（解析→求解→拖拽）
```

离线回归测试（不需要 iPhone、iCTRL 或网络；用假元素/假设备响应覆盖表达式解析、填空校验、
安全弹窗拦截、钟表文本、填数序列、数学填字/魔术方块/赚钱达人的纯逻辑）：

```bash
python3 -m unittest discover -s tests -v
```

## 前置条件

- iPhone，iCTRL runner 正在运行且已配对（HTTP JSON-RPC，127.0.0.1:8200；`~/.ictrl/token.json`）
- 多邻国 App（`com.duolingo.DuolingoMobile`）已登录、当前为 Math 课程；屏幕 393×852 pt
- Python 3，numpy，Pillow；`apple-vision` CLI（只有「赚钱达人」读金额 OCR 用）

## 加新题型

在 `owlgebra/topics/common/`（共用题型）或 `owlgebra/topics/grade<N>/<unit>/`（某单元专属，相对 import 多一个点）里新建文件（照抄现有文件的头），用 `@register(...)` 挂关键词：

```python
from ...base import *
from ...helpers import *
from ...registry import register

@register("标题关键词", "english keyword", topic="算术")
def solve_xxx(els, h=None):
    ...
    return True   # 已在屏幕上点完答案；认不出 → None；失败 → False
```

然后在 `topics/__init__.py`（或该单元的 `__init__.py`）里按优先级位置 import 它。`python3 -m owlgebra types` 可查看注册表。

## 备注

- 仅供学习 / 个人研究使用（请用自己的账号，遵守多邻国服务条款）。
- 无障碍树读不到的自绘界面（连线棋盘等）才退回截图 + 模板匹配。
- 相关： [iCTRL](https://github.com/OpenMinis/iCtrl) · [Minis](https://github.com/OpenMinis)
