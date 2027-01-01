---
name: duolingo-math-solver
description: 在 iPhone 上自动做多邻国（Duolingo）数学课程：用 iCTRL 读无障碍树 + 本地 Python 求解器循环（判题型→求值→tap）完成「学习」路径各个单元（选择/输入/数线/规律/配对/多选/竖式等），也能自动玩数学小游戏（连线凑数、数学填字、赚钱达人、魔术方块）。用户说“去多邻国把…单元做完”“自动做题/刷数学”时使用。
triggers: 多邻国, duolingo, 多邻国数学, 连线凑数
---

# 多邻国数学 · 自动做题

用 iCTRL（见 `ictrl-phone-control` skill）操控 iPhone 上的多邻国 Math 课程自动做题。
**循环里没有 LLM**：本地 Python 读无障碍树 → 判题型 → 求值 → tap；LLM 只在写代码/补题型时出现。

## 前置条件

- iCTRL 正在运行且已配对（`~/.ictrl/token.json` 里有 device 记录；`/schema` 能 200）
- 多邻国已登录、Math 课程（中文 UI；题干中英混排）；屏幕 393×852 pt
- Python3 + PIL + numpy；`apple-vision` CLI（只有「赚钱达人」的金额 OCR 用）
- 脚本目录：`scripts/`（本 skill 内，可直接 cd 进去跑）

## 快速开始

```bash
cd /var/minis/skills/duolingo-math-solver/scripts
python3 -m owlgebra show        # 看当前屏 summary（heading / 按钮 / 坐标）
python3 -m owlgebra types       # 列出已注册的题型 handler
python3 -u runner.py 500        # 主循环做题；后台：nohup python3 -u runner.py 500 > runner.log 2>&1 &
python3 -m owlgebra.games.connect 85    # 连线凑数小游戏（runner 卡在游戏屏时手动跑）
python3 -m owlgebra.games.mathcross     # 数学填字：解析→求解（只打印，不点）
python3 -m owlgebra.games.magiccube     # 魔术方块：解析→求解→拖拽
python3 -m owlgebra.games.moneymaker    # 赚钱达人：整局自动玩
python3 -m unittest discover -s tests -v  # 离线回归测试（无需手机/iCTRL/网络）
```

入口导航：
- 启动：`call launch_app {"bundle_id":"com.duolingo.DuolingoMobile"}`
- 底栏：学习 `tab_skill_tree`(37,794) · 特别任务 · 数学小游戏 `tab_mathPuzzles`(164,794) · 等级 · 宝石小店 · 消息中心
- 学习 tab 可能停在「每日巩固练习」路径。要回课程：点返回 (30,165) → 数学总览「年级」tab (97,133) → 点「小学二年级」行 (~196,210) 展开 → 点单元行
- 看进度：年级页「小学二年级 N / 6」（完成打绿勾）
- **不要点「跳级到这儿？」**（用户明确拒绝跳级；popup 规则里已排除 "跳级"）

## 多邻国数学的真实层级（2026-12-28 用 App 核对）

课程总览（左上返回键 → 数学页）有两个并列视图，是同一批内容的两种切法：

- **「学习主题」5 项**：算术第 1 级 · 算术第 2 级 · 几何 · 代数 · 每日巩固练习
  - 每个主题展开是一串「单元」：
    - 算术第 1 级：找规律 / 加法、减法、乘法 / 除法入门 / 数字的加减运算 / 大数的加减运算 / 乘法运算 / 乘法的基本性质 / 除法 …
    - 几何：组合图形的面积和边长 / 多边形的面积和周长 / 坐标系 / 坐标系上的多边形 / 绝对值和距离
    - 代数：等式运算 / 代数方程 / 四则运算方程 / 含系数的方程 / 含分数和小数的方程
- **「年级」**：小学二年级 → 6 个单元：小学二年级入门 / 加减法入门 / 多个数的加减运算 / 500 以内的加减运算 / 认识时间 / 用直尺测量
  → 「认识时间」「用直尺测量」是**年级视图的单元**，不是学习主题
- **数学小游戏**（底栏 `tab_mathPuzzles`）4 个：数学填字 / 连线凑数大作战 / 赚钱达人 / 魔术方块。独立 tab，也会当**路径节点**出现在单元里（例：500 以内的加减运算 里有「游戏：数学填字」）→ 不隶属任何主题
- **代码按「年级」视图组织**（2026-12-29 改）：`topics/grade2/` = 小学二年级（6 单元：intro / add_sub_intro / multi_add_sub / add_sub_500 / time / measurement）；`topics/common/` = 跨年级共用题型（选择/输入/数线/规律/配对/多选/等式/竖式）；`topics/grade3…grade7` 占位；`owlgebra/games/` = 数学小游戏（独立一栏）。「学习主题」(算术第 1/2 级 / 几何 / 代数) 只是 App 的另一种切法，**不建目录**

## 核心循环（runner.py → owlgebra.drive_step → one_step）

1. `read()` = `page_source(visible_only, max_children 260)` → `parse()` → 元素 `{type,label,value,id,x,y,w,h,cx,cy}`
2. 过渡空窗：`_recognizable(els)` 为假（如只有「退出」）→ sleep 0.05 + 重读，≤6 s
3. 按顺序分类：
   - **批改页**：id `grading_banner_continue` 或底部「继续 / 我成功了」→ tap
   - **题目**：id `challenge_check_button` → `heading(els)`（y 110–160 的 StaticText）→ `solve_current()` 路由 handler
     → handler 内 tap（`settle:false`）→ tap 检查（用同一份 els 缓存的 chk 坐标）→ **poll**（read + 0.05 s）直到
       「继续」出现（→ 立即 tap，返回）或 题干签名变了（下一题）或 5 s 超时
   - **路径页**：`path_lesson_start_button`（「开始 +N 经验」）/ `path_active_lesson` cell / Button「打开宝箱」
   - **结算**：`session_complete_continue`（领取经验）
   - **宝箱**：id `tiered_chest`（全屏 Button）→ tap(196,426)
   - **弹窗**：底部大按钮（Button，w>200，cy>600，label 非空）**默认不点**——只有文案命中 `POPUP_ALLOW` 白名单
     （继续/关闭/领取/下次再说/别提醒了/稍后/…，英文按单词边界）才 tap；命中 `POPUP_DENY`（跳级/宝石/购买/订阅/支付/充值/花费/能量/升级/立即购买/免费试用/订购/立省/开通/续费/super/邀请/提醒一下/分享 + 英文 subscribe/buy/purchase/trial/unlock/renew/upgrade/invite/share/remind）拒点；
     其余未知名白名单外的大按钮一律不点并返回 `unknown`（连胜庆祝页 = 有「分享」小按钮 + 大号文案按钮时例外，点后者）。消费/邀请类操作永不自动点
   - 都不是 → 返回 `unknown`：停、打印 summary；runner 重试 5 次（每次 0.9 s）后退出 → 人工看
   - **答错**：批改页文字含「不正确/你的答案/正确答案：/正确答案是」或英文 "incorrect / your answer / correct answer:" → 记 `dump_error("wrong")` 后继续，返回状态 `wrong`；
     注意不能用裸的「正确答案」——题干标题「选择正确答案/输入正确答案」会让答对也误报（one_step 里还会把标题文本本身排除出判定）
     runner 连续 3 次 `wrong` 自动停；`unknown` / `timeout` 也会 `dump_error` 存现场到 `scripts/debug_errors/<时间>_<tag>/`（screen.jpg + tree.txt + info.txt，log.txt 一行一条；只保留最新 200 份）
4. 每步检查 `LAST_BUNDLE`（page_source 的 bundle_id）：不是多邻国 → `launch_app` 拉回前台（用户切去 Minis 时）

`runner.py` 另外处理：超时/连接异常（`TimeoutError/ConnectionError/OSError/RuntimeError/subprocess.TimeoutExpired`）→ `recover()`：
`config{stop_server:true}` → `apple-open ictrl://` → 轮询 `/schema` 200 → `launch_app`。恢复计数在每步成功后清零；连续 3 次 `wrong` 会停。

`duo.call()`：`page_source/screenshot/logs/device_info` 是只读、失败可重试并回退 CLI；**tap/drag/type 等非幂等操作失败不重试、不回退 CLI**（避免同一动作执行两次）。

## 题型 → handler（owlgebra/topics/common/<题型>.py + topics/grade2/time/time_reading.py；按 heading 关键词中英双语路由）

| 标题（中文 / 英文） | 函数 | 要点 |
|---|---|---|
| 选择正确答案 / Select the answer | `solve_choice` | StaticText 按 x 拼表达式 → eval；失败：`parse_expr_rows`（竖排多行，行间补「+」，如 20/10/+9 → 39）；有 TextField 挖空 → `blank_pattern`+`solve_blank` 枚举 0–200；选项按 label 或 expr_value 匹配 |
| 输入正确答案 / Type the answer | `solve_keypad` | eval（可挖空）→ `fill_fields`（首格自动聚焦、type 失败回退屏幕键盘；无 TextField 时纯键盘兜底） |
| 在数线上标出答案 / Answer on the line / 尽可能给出准确的答案 / Get as close as you can | `solve_numberline` | 刻度 StaticText（cy 400–600）→ 线性插值/外推 x；`drag` 从最左刻度到目标 x，y = tick.cy+88（滑块中心 ~600），duration 1.4 |
| 按规律找答案 | `solve_pattern` | 左右两列（x<196 / ≥196）各自 eval 成数列 → 等公差 → 候选 → 选项 expr_value==候选 |
| 选择配对 | `solve_match` | 172×172 大按钮两列；`btext()` = label 或子 StaticText 拼接；左列 eval ↔ 右列数字 |
| 选择所有匹配的选项 | `solve_selectall` | 顶部大数字（h≈56）；2×2 选项按钮求值 == 目标 → 全选 |
| 填入对应的 N 的倍数 / fill in | `solve_fillseq` | 按整行位置标出已知数与空格，用标题给的 N 或已知数差求等差序列（支持空格在开头/中间/多个空格），再逐格输入 |
| 完成这个等式 / Complete the equation | `solve_equation` | 方块 Button 60–90px 去重（round(cx/8),round(cy/8)）；**优先 k=3（5 格 = 3 数 + 2 运算符）**，再 k=2、4；数字/op 排列 eval == target |
| 三题连答 | `solve_multi` | 每行 a+b=[TF]；按 field 行取 token 求值 → 逐格输入 |
| 在空格中输入正确答案（竖式） | `solve_vertical` | 按 cy 分行（容差 60）→ 行内拼串、TF→`{bN}` → 过滤出数字行 → 加数行求和 == 结果行，枚举 0–9 |
| 数学小游戏（**独立一栏**，不属于任何学习主题） | `owlgebra/games/` | 见下 |

其它约定：
- **`AUTO_FOCUS_FIRST`**：填空题第一个空格不用 tap（多邻国自动聚焦首格）；`AUTO_FOCUS_VERIFY=True` 打完读一次屏确认首格（不行才回退去点），设 False 可再省 ~0.25 s
- **`USE_TYPE`（2026-12-24 起）**：输入数字用 `type{text, fast:true, settle:false}` 一次打整串（≈0.45 s，和一次 tap 一样，但几位数都一次），代替逐位 tap 数字键盘；`type_text(v)` 封装在 owlgebra.base 里，失败自动回退 tap。`solve_keypad / solve_fillseq / solve_multi / solve_vertical / time_reading`、`mathcross.fill`（强制键盘）都通过 `fill_fields` 使用。注意：type 只能打进**当前聚焦**的框——第一个空格免 tap（自动聚焦），后面的格子要先 `tap(field)` 再 type（多邻国**不会**自动跳到下一格；连打会 append 进同一格）。`type` 带 `x,y` 反而慢（1.7 s，内部 sleep 0.5 s），别用；`clear:true` 要发退格（1.6 s），只在纠错时用
- **`SETTLE_AFTER_CONTINUE = 0.35`**：点「继续」后等 0.35 s 再做下一步。太快（~0.3 s 内）点选项 / 拖数线滑块 / type 偶尔会丢（选项没选上、滑块不动、字没进框）→ 检查空点、poll 超时 unknown
- 所有 tap/drag 都带 `settle:false`（快了 ~1.3 s/次）；`FAST=True` 在 owlgebra/base.py 顶部
- `parse_expr` 的 heading 过滤：cy<160 且 h≥20 的 StaticText 不算算式 token

### 认识时间（`owlgebra/topics/grade2/time/`：time_reading.py handler + clock_text.py 纯解析 + clock_vision.py 截图读钟/拖针）
- 拆三层：`clock_text.py`（parse_cn_time / parse_clock_label / clock_to_minutes / fmt_time / elapsed_answer，无 numpy 依赖）；`clock_vision.py`（`_blue_comps` 按行 run+并查集 → `_disks` → `_hub_hand_pts` → `_hands_for_disk` / `_clock_state_tips`（numpy 向量化聚类）/ `_clocks_from_comps` / `_drag_hand_tip`）；`time_reading.py` 只留 handler（re-export 上面两模块的名字，match.py / pattern.py / tests 照旧 import 它）
- 读钟 `_hub_hand_pts` 只取「从钟心向外延伸的指针蓝块」（连通块 `near/rmax ≤ 0.45`），**不要把外圈蓝色高亮数字（如蓝色「11」「12」）算进指针聚类**——否则 11:00 会读成 12:01
- **拖针（标出以下时间）要处理时针联动**：时针会随分针转动（像真钟），`tgt_h = hh*30 + mm*0.5` 已含分钟偏移，但仍要「先调分 → 再调时 → 重新读屏核对两根针」最多 3 轮；判据 = 分针在目标 ±3°、时针 ±6°、且按两针读出时间 == 目标时间。**达不到返回 False（`one_step` 不点检查）**，绝不要带着误差提交
- 「过了多少小时/分钟」同时识别中英文单位（How many hours/minutes），避免英文题把小时差当成分钟数

## 数学小游戏（底栏 tab_mathPuzzles）——独立于「学习主题」的一栏

四个小游戏跨所有主题/年级都会出现，不归 topics/ 下任何主题；代码单列在 `owlgebra/games/`。

四张卡（Button）：数学填字(102,341) · 连线凑数大作战(290,341) · 赚钱达人(102,573) · 魔术方块(290,573)
→ 介绍页「开始游戏」(196,778) → 玩 → 结算「领取经验」(`session_complete_continue`) → 奖励弹窗（drive_step 过）→ 回列表（列表页 drive_step 会 unknown，正常）

`drive_step` 已接入 4 个游戏的分发：数学填字（无 `challenge_check_button` + 标题「在空格中输入正确答案」）、连线凑数、
**魔术方块**（StaticText 含「对角线」且「等于 N」——它有 `challenge_check_button`，分支放在「题目→one_step」之前）、
**赚钱达人**（标题「选择最有利的选项」）；「开始游戏」按钮也有独立分支 `start_game`。

### 连线凑数大作战（owlgebra/games/connect.py）
- 棋盘是自绘：无障碍树里只有「？？？」+ 全屏 Toolbar → `screenshot` → PIL crop(20,380,380,720) → 4×4 格中心 XS=[78,157,236,314]、YS=[428,509,591,673] → 每格裁中心 28×36 → 二值化(>110) → 模板匹配 `owlgebra/games/digits_tpl.py`（44 条，数字 1–9；ASCII 位图 '#'/'.' 36×28）；候选差 <0.012 时用 ±1px 位移容差复核（解决 6/8 混淆）
- 标题：`连线相加结果为 N 的数字` / `连线相减结果为 N 的数字` / `找出相加后等于 N 的数字连线路径` → `state()` 里正则 `(?:结果为|等于)\s*(\d+)` + 相加/相减 → op
- 规则：**沿相邻格（4 邻，同目标才放开对角）的路径**；op=add → 路径上所有数之和 == N；op=sub → 从起点开始依次相减 == N（如 8−5−3=0）
- 执行：沿路径中心 drag（中心/中点交替）；分数没变 → 该路径进黑名单（同棋盘不再选），得分 +1 清空
- 通过：≥3 条 → 「游戏完成！N 条」1 星 5 经验（29 条 3 星）；1 条不算
- 每轮迭代 ~1.2–1.6 s；90 s 能连 ~29 条

### 数学填字（owlgebra/games/mathcross.py）
- TextField 网格（约 40×40/格）；横/竖**连续**格 = 算式（横向左→右、纵向从上→下）；数字键盘 + 「检查」(72,797)；**这题的「检查」不认 `type` 填的格子**，所以 `mathcross.fill` 调 `fill_fields(..., use_type=False, auto_focus=False, verify=False)` 用屏幕键盘逐格点
- 解析：`(cx,cy)` → 网格；`find_runs` 找连续段（步长 ~40）→ `pattern_of` 生成 `{cx,cy}` 占位模式（如 `9-{277,219}=5`）
- 求解：带回溯的约束求解——只差 1 个未知数的等式枚举候选，每次赋值后校验所有已填满的等式，冲突就回退换候选（不再采用与别的等式冲突的首个局部解）；`fill()` 逐格 tap+数字 → 点检查

### 赚钱达人（owlgebra/games/moneymaker.py）
- 59 s 倒计时；每轮两张选项卡（172×172），顶部钞票 = 当前金额（**图，树里没有**）
- 选项形式：`+$N`/`-$N`（一张卡两行就相加）、`+P%`/`-P%`、`×N`、`× a/b`（树里拆成 `['×','5','3']`）
- 做法：`read_money()` 读起始金额，之后纯数学跟踪；每轮 `outcome()` 算两种选择的结果，挑大；`play()` 循环直到选项消失（倒计时归零）
- **金额 OCR**：Vision 直接读钞票上的白字会读成 `$O` 或漏读 → 先 `_ocr_money_from_bill()`：上半屏绿色掩码找钞票 bbox → crop → 灰度 → `>180` 白字二值化 → 反色 → 放大 4x → OCR → `parse_money_text()`（O→0 / l→1 / S→5 归一）；失败才回退旧的整屏 OCR
- 实测：整局自动打（drive_step 分发）通过，一局约 60–65 秒；10 局测试里结算金额与跟踪基本一致（最后一轮若撞倒计时归零会被截掉）

### 魔术方块（owlgebra/games/magiccube.py）
- 标题「把数字拖入框中，让每行、每列及对角线相加都等于 N」→ 取 N
- 3×3：已给数字是 Button，空格不在树里；格心 XS=[116,196,276]、YS=[280,360,440]；下方数字池 6 个 Button
- 求解：池数字全排列填空格（≤720）→ 校验 3 行 3 列 2 对角线 == N
- 执行：`drag`（数字池中心 → 格心，3 点 0.5s）→ 检查（`challenge_check_button`）→「好棒！」→「冲啊/继续」→ 领取经验
- 真机已由 `drive_step` 自动分发通过（`magiccube` → continue → claim_xp）

## 关键实测数据（决定策略）

| 操作 | 耗时 |
|---|---|
| `tap` settle:false | 0.44–0.53 s（**地板**：一次 XCSynthesizedEventRecord synth 往返） |
| `tap` 默认 settle | 1.74–1.96 s（+1.2–1.3 s 轮询帧比较） |
| `page_source` | 0.20–0.31 s（参数不影响） |
| `screenshot` scale1 q40/q20 | 0.24 / 0.17 s |
| `drag` duration d | ≈0.45 + d |
| `type` 默认（带校验） | 2.26 s / 2 字符（慢，别用） |
| `type` fast:true + settle:false | 0.44–0.55 s / 次（1–3 位数一样，约等于一次 tap） |
| `type` 带 x,y（tap 聚焦+type） | 1.72 s（内部 sleep 0.5 s；不如 tap+type 分两次 ≈0.9 s） |
| `type` clear:true | +1.1 s（发退格） |
| 2 并发 tap | 被串行（0.90 s），无收益 |

- 快模式 ≈ **3.2 s/题**（15 题 47.7 s）；旧版 ≈10 s/题。3 次 tap + 4–6 次 read 是基本盘。
- 不可用：多点触控（无 API）、批量 tap（iCTRL 内部 `tapSequence` 未暴露）、drag 代替配对点击（无效）
- 更多测量/优化候选见 `references/OPTIMIZATION_BRIEF.md`

## 踩坑清单

- **下一题入场动画未落定时操作会丢**（2026-12-24）：点「继续」后 ~0.3 s 内点选项 / 拖滑块 / type，偶尔整个没生效（截图确认选项未高亮、滑块在 0、输入框空）→ 已加 `SETTLE_AFTER_CONTINUE = 0.35`（tap(continue) 后 sleep）。
- **英文题干 + 乘法**（2026-12-24）：复习课出现英语界面（Type the answer / Select the answer / Answer on the line / Match the pairs / Complete the equation），且算式有 `×` → `expr_value` 已支持 × ÷（转 * / 再 eval，整除结果回 int）。
- **能量耗尽**（2026-12-24）：弹窗「需要能量才能继续！」→「花费 600 颗宝石重新注入」(196,730) / 「稍后重试」(196,794，回题目)。退出课还会弹「练习无上限」推广页（左上 关闭 36,86）。要不要花宝石由用户定。
- **选项卡 Button 同框成对出现**（2026-12-23 新版树）：每个选项有 2 个同坐标 Button（一个有 label、一个空 label 带子 StaticText）→ 会导致多选（选择所有匹配的选项）被点两次抵消。已加 `uniq_btns()` 按中心点去重（parse_options / solve_selectall / solve_match 都已用）。
- **引导页新账号流程**：学生 → 年级(二~初三) → 2 分钟热身（实测 solver 能做完，含「提交」+「难度刚刚好」问卷）→ 上滑连胜 → 我坚持，不放弃 → 选 7 天 → 我能行！ → 创建档案 → 手机号/微信/Apple 注册（需用户本人）
- **iCTRL 卡死**（kAXErrorServerNotFound / page_source >15 s）：`config{stop_server:true}` → `apple-open ictrl://` → 轮询 `/schema` 至 200 → `launch_app` 多邻国（进度还在）
- **用户切去别的 App**：page_source 的 bundle_id 不是多邻国 → launch_app 拉回；否则会点到别的 App
- **读屏空窗**（过渡动画）：`_recognizable` 循环 + runner 重试
- **弹窗**：领取碎片 / 交换 / 打开 2 个宝箱 / 领取下一个奖励 / 我可以！/ 下次再说 → 底部大按钮规则
- **「跳级到这儿？」** 会被底部大按钮规则误点 → 排除含「跳级」的 label
- **领完经验可能跳到数学小游戏 tab**：点 学习 tab 回去
- **单元做完后**：学习 tab 默认回到「每日巩固练习」；要回年级页看进度：返回(30,165) → 年级 tab
- **题型变体多**：同一题常有多版式（竖排/挖空/分数/多行）——遇到 unknown 时按 summary 的形状补一个分支

## 遇到没写过的题型（unknown 兜底）

`solve_current()` 认不出 heading → 打印 `UNKNOWN QUESTION:` + `summary(src)`（每个元素的 type / label / 坐标）→ 返回 `unknown` → runner 重试 5 次（0.9 s）后停。此时**什么都没点**，题目还摆在屏上。

处理流程：

1. `tail -30 runner.log`：看 `HEADING: …` 和 summary 的元素/坐标，判断版式。
2. **快速手动过题**（不写代码）：`python3 -m owlgebra show` 对照屏幕 → 算出答案 → 直接
   `python3 -c "from duo import call; call('tap', {'x':196,'y':622,'settle':False})"` 点答案 →（需要就）点检查 (196,794) → 点继续 → `nohup python3 -u runner.py 500 > runner.log 2>&1 &` 继续。
3. **补 handler**（长期方案）：在 `owlgebra/topics/<主题>/<题型>.py` 写
   `@register("标题关键词", "english keyword", topic="算术")` + `def solve_xxx(els, h=None)`；返回 True 表示「答案已点完」，one_step 会接着点检查。
   - 验证一次：`python3 -c "from owlgebra import drive_step; print(drive_step())"`；`python3 -m owlgebra types` 看是否注册上
   - 通过后重启 runner。
4. `failed`（handler 中途失败，可能已点过几处）→ 先 `python3 -m owlgebra show` 看屏幕现在是什么状态，再决定手动补完或重试。

现成零件可直接复用：`parse_expr` / `parse_expr_rows`（竖排多行）/ `blank_pattern`+`solve_blank`（挖空枚举）/ `expr_value` / `parse_options`（大按钮选项）/ 数字键盘 keymap（Button 数字且 cy>560）。

## 文件地图

```
duolingo-math-solver/
├── SKILL.md
├── scripts/
│   ├── owlgebra/                求解器包（owl + algebra）
│   │   ├── __init__.py          对外 API：read / ev / tap / heading / solve_current / drive_step / register / types …
│   │   ├── __main__.py          python3 -m owlgebra [one|run N|show|types]
│   │   ├── base.py              iCTRL 原语：tap / drag / read / find_check / find_continue / heading / flags…
│   │   ├── helpers.py           解析工具：expr_value / parse_expr / parse_expr_rows / blank_pattern / solve_blank / parse_options
│   │   ├── registry.py          @register 注册表 + solve_current() 路由
│   │   ├── state.py             状态机：one_step / drive_step / drive / run
│   │   ├── topics/              ★ 按「年级」视图：年级 → 单元 → 题型 文件（ASCII 目录名）
│   │   │   ├── __init__.py          import 顺序 = 注册优先级：common 前3 → grade2 → 其余 common
│   │   │   ├── common/              共用题型（跨年级/单元；原 topics/arithmetic 的通用部分）
│   │   │   │   ├── input_answer.py    输入正确答案 + 数字键盘（solve_input_answer / solve_keypad）
│   │   │   │   ├── choice.py          选择正确答案
│   │   │   │   ├── match.py           选择配对（数值 / 时长 / 分数小时 ↔ 钟面）
│   │   │   │   ├── fillseq.py         填入对应的 N 的倍数
│   │   │   │   ├── multi.py           三题连答
│   │   │   │   ├── selectall.py       选择所有匹配的选项
│   │   │   │   ├── numberline.py      在数线上标出答案 / 尽可能准确
│   │   │   │   ├── pattern.py         按规律找答案（含钟面选项）
│   │   │   │   ├── equation.py        完成这个等式
│   │   │   │   └── vertical.py        在空格中输入正确答案（竖式，被 input_answer import）
│   │   │   ├── grade2/              小学二年级（App「年级」视图的 6 个单元）
│   │   │   │   ├── intro/             小学二年级入门（占位）
│   │   │   │   ├── add_sub_intro/     加减法入门（占位）
│   │   │   │   ├── multi_add_sub/     多个数的加减运算（占位）
│   │   │   │   ├── add_sub_500/       500 以内的加减运算（占位）
│   │   │   │   ├── time/              认识时间 → time_reading.py（handler）＋ clock_text.py 纯解析 ＋ clock_vision.py 读钟/拖针
│   │   │   │   └── measurement/       用直尺测量（占位）
│   │   │   └── grade3/ grade4/ grade5/ grade6/ grade7(初一)/   占位（__init__.py 只有 docstring）
│   │   └── games/               ★ 数学小游戏（独立一栏：不属于任何学习主题，跨主题都会出现）
│   │       ├── connect.py         连线凑数大作战（模板匹配 + DFS + drag + 黑名单）
│   │       ├── mathcross.py       数学填字
│   │       ├── moneymaker.py      赚钱达人
│   │       ├── magiccube.py       魔术方块
│   │       └── digits_tpl.py      connect 的数字 1–9 模板（44 条 ASCII 位图，'#'/'.' 36×28）
│   ├── duo.py          call()（优先 FastRPC，回退 CLI）+ page_source + parse/summary
│   ├── fastrpc.py      v1 HMAC-SHA256 envelope + HTTP keep-alive（读 ~/.ictrl/token.json）
│   └── runner.py       顶层循环 + 超时恢复（stop_server → ictrl:// → /schema → launch_app）
└── references/
    ├── OPTIMIZATION_BRIEF.md   完整的耗时档案、各题型流程、优化候选
    └── MATH_GAMES_NOTES.md     数学小游戏玩法笔记
```

## owlgebra 结构（加新题 / 加新单元 / 加新年级）

- 旧 `solver.py` 已改名拆成 `owlgebra/` 包：`from owlgebra import read, ev, tap, find_check, heading, drive_step, one_step, solve_current, register, types, USE_TYPE, type_text …`
- 路由 = 注册表：`owlgebra/registry.py` 的 `@register(关键词…, priority=0)` 按 **priority 大→小**（同 priority 按注册顺序）做 heading 小写子串匹配（可传 lambda）。钟表题用 `priority=10`，不再依赖 import 顺序压过 fillseq 的「填入」
- **层级（按「年级」视图）**：`topics/<grade>/<unit>/<题型>.py` → `topics/grade2/time/time_reading.py` 这样 3 级
  - 目录名用 ASCII：年级 `grade2..grade7`（grade7=初一），单元 `intro / add_sub_intro / multi_add_sub / add_sub_500 / time / measurement`
  - `common/` = 跨年级/单元共用题型（旧 arithmetic 里的通用 handler）
  - 注册顺序在 `topics/__init__.py` 里手动排：`common 的前三个 → grade2 → 其余 common`；但**优先级由 `priority` 决定（大者先匹配）**，`time_reading` 用 `priority=10` 压过 `fillseq` 的「填入」，不再依赖 import 顺序
  - 相对 import：`common/x.py` 用 3 个点（`from ...base import *`）；`grade2/time/x.py` 用 4 个点（`from ....base import *`）
- 加一个**共用新题型** → `topics/common/` 新建 `xxx.py`（照抄现有文件的头），再在 `topics/__init__.py` 的 import 序列里按优先级插
- 加一个**某单元专属题型** → `topics/grade2/<unit>/` 下新建 `xxx.py`（4 个点 import），该单元的 `__init__.py` 里 `from . import xxx`
- 加一个**新单元** → `topics/grade2/` 下开新目录 + `__init__.py`（docstring + import），再在 `grade2/__init__.py` import（并注意它在 `topics/__init__.py` 里的位置要不要挪到 fillseq 前）
- 加一个**新年级** → `topics/grade3/…` 已经有了（占位）；有题时往里放 `<unit>/<题型>.py`，并 import
- 「学习主题」（算术第 1/2 级 / 几何 / 代数）是 App 的另一种切法，**不建目录**；「数学小游戏」是独立一栏 → `owlgebra/games/`
- 公共零件不够用 → 放 `helpers.py`（纯解析：`frac_value` AST 安全求值 / `expr_value` / `button_text` / `parse_options`…）或 `base.py`（屏幕原语：`tap` / `drag` / `read` / `fill_fields` 多字段填写）
- **所有 TextField 填空统一走 `fill_fields(els, fields, vals, use_type=…, auto_focus=…, verify=…, keymap=…)`**（base.py，2026-12-29 收敛）：首格依赖自动聚焦不点（`auto_focus`），已有正确值跳过、已有错值 `type clear=True` 重填（不 append 成 123），打完读屏核对**所有写过的格子**、不符的点框清空重填；键盘回退支持 0-9 及 `:`（`：`）、`.`、`-`（`−` 等全角）键，比对时做全角负号/冒号/空格归一。**不要在 handler 里手写 `tap(tf)` + `type_text`**。特殊场景传参：`mathcross`（数学填字）用 `use_type=False, auto_focus=False, verify=False`（它的「检查」不认 type 填的格子，必须每格点一下再点屏幕键盘）
- `python3 -m owlgebra types` 随时看注册表
