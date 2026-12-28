> 早期版本记录（重构前的目录；路径按现在 scripts/ 的组织理解）。文中的 `solver.py` 现为 `owlgebra/` 包，`game3.py` 现为 `owlgebra/games/connect.py`。

# 多邻国数学自动做题 · 题型流程与耗时档案

> 给接手研究的 AI：这是一份「现状 + 实测数据」的交接文档，重点是每种题型的识别/计算/点击流程和每一步的耗时，方便你找优化点。
> 时间 2026-12-22。设备：iPhone（屏幕 393×852 points，scale 3），iOS 27.4。
> 代码目录：`/var/minis/workspace/duo/`（solver.py / runner.py / fastrpc.py / duo.py / game3.py）

---

## 0. TL;DR

- 整个做题循环是**本地 Python 脚本 + iCTRL（XCUITest runner）**驱动 iOS 多邻国 App，**没有 LLM 参与每一题**（LLM 只写代码、补题型 handler）。
- 现状速度（快模式）：**≈3.2 s / 题**（15 题 47.7 s 实测）。之前的慢模式约 10 s/题。
- 典型选择题 ~3.2 s 的时间账：**3 次 tap × 0.47 s ≈ 1.4 s（44%）** + **4–6 次 page_source × 0.25 s ≈ 1.0–1.5 s（40%）** + 轮询 sleep 0.3–0.6 s，本地计算 <10 ms。
- 已实测/源码确认的硬约束：
  - 单次 tap 最少 **0.44–0.53 s**（一次 `XCSynthesizedEventRecord.synthesize()` 到 testmanagerd 的往返；iCTRL 源码注释原话 "most of a tap's cost"）。不是人为限速。
  - 并发发多个 RPC 会被服务端 UI 队列**串行**（2 个并发 tap 总耗时 0.90 s）。
  - 没有多点触控 API；没有「批量点击」API（iCTRL 内部有 `tapSequence`，但未暴露）。
  - page_source（读无障碍树）固定 0.2–0.3 s，改参数不省时；screenshot 略便宜（0.17–0.24 s）。

---

## 1. 技术栈与数据通路

```
Minis 对话（LLM）  ──只写脚本 / 看日志 / 补 handler，不在做题循环里
        │ shell_execute
iSH · Alpine Linux（就在这台手机里，Python 3.12）
   ├─ duo.py        call(method, params) 薄封装：优先 fastrpc，失败回退 CLI
   ├─ fastrpc.py    常驻 HTTP keep-alive + v1 HMAC-SHA256 envelope（同一把 key）
   ├─ solver.py     状态机 + 各题型 handler（~730 行）
   ├─ runner.py     顶层循环：drive_step + 超时/卡死自恢复
   └─ game3.py      连线凑数大作战（截图 + 模板匹配 + DFS）
        │ 加密 JSON-RPC 2.0 over HTTP 127.0.0.1:8200
iCTRL（XCUITest runner，github.com/OpenMinis/iCtrl）
        │ 无障碍树快照 / 合成触摸事件
多邻国 App（com.duolingo.DuolingoMobile，Math 课程；中文 UI，但题干中英混排）
```

- iCTRL API 里我们用的：`page_source`（读 UI 无障碍树）、`tap`、`drag`、`screenshot`、`launch_app`、`logs`、`config`。
- 坐标：所有 frame 都是 points（393×852）。`page_source` 返回文本树，每行形如：
  `Button, label: '检查', id: 'challenge_check_button', {{16, 770}, {361, 48}}`
  解析后是 `{type, label, value, id, x, y, w, h, cx, cy}` 的结构。

---

## 2. 原子操作实测耗时（本机，2026-12-22 实测）

| 操作 | 参数 | 耗时 | 备注 |
|---|---|---|---|
| `page_source` | `{visible_only:true, max_children:260}` | **0.20–0.31 s** | 改 `max_children` 60、加 `filter` 都不变 → 是快照本身开销（README 称 p50 416 ms） |
| `tap` | `{x,y,settle:false}`（fast 默认 true） | **0.44–0.53 s** | 6 连击实测 0.523/0.534/0.528/0.444/0.479/0.526 s |
| `tap` | `{x,y}`（默认 settle:true） | **1.74–1.96 s** | 多出的 ~1.2–1.3 s 是 iCTRL 自己的 settle 轮询（帧比较等屏幕稳定） |
| `drag` | 3 点路径，duration 0.25 s | **0.74 s** | ≈ 0.45 往返 + duration |
| `drag` | duration 0.2 s | 0.63 s | |
| `screenshot` | `{scale:1, quality:40}` | **0.236 s** | 返回 base64 ~113 KB |
| `screenshot` | `{scale:1, quality:20}` | **0.170 s** | |
| `type` | `{text:"62", x, y}` | **2.26 s**（2 字符） | 比点两次屏幕键盘（0.94 s）还慢 → 弃用 |
| 2 个并发 `tap`（两条连接） | | 总 **0.902 s**（A 0.46 / B 0.90 完成） | 服务端 UI 队列串行，无并发收益 |

### iCTRL 源码里的关键证据（FastActionHandler.swift）

```swift
func fastTap(x: Double, y: Double) -> ... {
    let eventRecord = XCSynthesizedEventRecord(name: "Fast Tap")
    let eventPath = XCPointerEventPath(forTouchAt: point, offset: 0.0)
    eventPath.pressDown(atOffset: 0.0)
    eventPath.liftUp(atOffset: 0.05)
    eventRecord.add(eventPath)
    try eventRecord.synthesize()   // ← 一次到 testmanagerd 的往返，一次 tap 成本的大头
}

/// Taps one after another in a single synthesized record: one round trip
/// to testmanagerd instead of one per tap, which is most of a tap's cost.
func tapSequence(_ points: [CGPoint], gap: TimeInterval = 0.1) -> Bool
```

- `tapSequence(points, gap)` 只被 `type` 的「软键盘敲字」模式（`via:"keyboard"`）使用，**没有暴露成 RPC**（/schema 的 35 个方法里没有）。
- 坐标 tap 默认走 fast（合成事件，跳过 XCUITest 的 quiescence 等待）；原生 `XCUIElement.tap()` 会等 app idle（`waitForIdleTimeout` 默认 10 s）。
- `/schema` 里触摸相关方法只有**单指**：`tap` / `double_tap` / `long_press` / `swipe` / `drag`（单指连续路径，points 2–64 个）。

---

## 3. 主循环状态机（solver.py：drive_step → one_step）

每次 `drive_step()`：

1. `read()` = `page_source(visible_only=True, max_children=260)` → parse 成元素表。
2. **过渡空窗**：`_recognizable(els)` 为假（例如只有「退出」按钮的过场帧）→ sleep 0.05 s 再读，最多 6 s。
3. 按顺序分类处理：
   - **已批改**：`find_continue(els)`——元素 id == `grading_banner_continue`，或底部（cy>700）Button 文案「继续 / 我成功了」→ tap → 返回。
   - **题目**：`find_check(els)`——id == `challenge_check_button`（label 通常是「检查 / 下一步」）。
     - `heading(els)`：y∈[110,160] 且高 ≥20 的 StaticText = 题型标题
     - `solve_current(els)` 按标题关键词（中英文同义词）路由到对应 handler
     - tap 检查按钮（直接用同一份 els 里缓存的 chk 坐标，不重读）
     - **poll**：循环 `read()`（每次后 sleep 0.05 s）直到：
       - a) 出现 continue → **立即 tap，返回 "graded"**（答题→检查→继续 合并为一步）；或
       - b) `challenge_check_button` 还在但题干签名变了 → 直接进下一题；或
       - c) 出现「领取经验」；或
       - d) 5 s 超时 → unknown
   - **路径页**：id `path_lesson_start_button`（「开始 +N 经验」）→ tap；id `path_active_lesson` 的 Cell → tap；Button「打开宝箱」→ tap
   - **课程结算**：id `session_complete_continue`（「领取经验」）→ tap
   - **宝箱**：id `tiered_chest`（全屏 Button）→ tap(196,426)
   - **各种弹窗**：底部大按钮（Button 且 w>200 且 cy>600，label 非空）→ tap（领取碎片 / 交换 / 继续 / 打开 2 个宝箱 / 领取下一个奖励 / 我可以！/ 下次再说 …）
   - 都不匹配 → `unknown`：停，打印 summary，人工补 handler。
4. 每步检查 `LAST_BUNDLE`（page_source 的 bundle_id）：不是多邻国就 `launch_app` 拉回来（用户切去 Minis 时）。

超时恢复（runner.py）：`config{stop_server:true}` → `apple-open ictrl://` → 轮询 `/schema` 200 → `launch_app` 多邻国。


---

## 4. 各题型：识别 → 计算 → 点击

记号：**T** = tap（≈0.47 s），**R** = page_source 读屏（≈0.25 s）。
「实测」是该题型一步（含 答题 + 检查 + 轮询 + 继续）的 drive_step 耗时（快模式）。

### 4.1 选择正确答案 / Select the answer
- **树**：标题；算式 token = 若干个 StaticText（y<400，数字/符号，空格也是独立 StaticText）；可能中间嵌一个 TextField（挖空）；3 个选项 Button（361×61，cy 437/515/592，label 是数字或算式）；检查 id=challenge_check_button（一般 (196,794)）。
- **识别/计算**（`solve_choice`）：
  - `parse_expr`：取 cy∈(40,400) 的 StaticText、按 x 排序拼接（排除标题）→ `"5+2="` → `eval` → 7。
  - 若 eval 失败：① 试 `parse_expr_rows`（上下两行排的竖式，如第一行 "50"、第二行 "+35" → "50+35" → 85）；② 若算式中有 TextField → `blank_pattern` 组成 `"{x}+4=6"` 的模板 → `solve_blank` 枚举 x∈[0,200] 使左右相等。
  - 选选项：label == str(val)，或 `expr_value(label) == val`（选项本身是算式时）。
- **点击**：选项 T → 检查 T → poll → 继续 T。
- **实测**：1.90 / 3.20 s。

### 4.2 输入正确答案 / Type the answer
- **树**：算式 + TextField + **数字键盘**（112×41 Button，3 列 x=[72,196,320] × 4 行 y=[638,691,744,797]：1–9、0、退格删除）；检查按钮通常在 (196,560)。
- **计算**：同 4.1（含挖空枚举）。
- **点击**：逐位 tap 数字键 → 检查 → poll → 继续。
- **实测**：2.50–2.54 s（2 位数）；位数多时 ~3.3 s。

### 4.3 在数线上标出答案 / Answer on the line / 尽可能给出准确的答案 / Get as close as you can
- **树**：算式（可能挖空）；刻度 StaticText 的 cy≈512（y 498–526）：如 `0,2,4,6,8,10`、`0,3,6,9,12`、或只有两端 `0` 和 `10`、`0` 和 `36`；检查 (196,794)。
- **计算**（`solve_numberline`）：刻度值→坐标线性插值/外推：`x = x_lo + (x_hi - x_lo) * (val - v_lo)/(v_hi - v_lo)`。
  - 拖动 y = 刻度 cy + 88（≈600，滑块中心）；起点 = 最左刻度 cx（滑块初始在最左）；
  - 用 9 个点、**duration=1.4 s** 的 drag 滑过去。
- **点击**：drag（1.4 s）→ 检查 T → poll → 继续。
- **实测**：3.36 / 3.42 s。
- ⚠ **明显可优化**：duration 1.4 s 是早期写死的硬编码，可缩到 0.2–0.3 s（drag 实测 0.25 s 路径总 0.74 s）。

### 4.4 按规律找答案
- **树**：多行两列——左列（x<196）是「1 + 1」「3」等，右列（x≥196）是「2」「3」「？」（也可能左右相反/算式在右）；选项是大方块 Button（172×172，label 或在子 StaticText）。
- **计算**（`solve_pattern`）：两列各自 `expr_value` 成数列 → 相邻差（`dl == dr` 且恒定）→ 推下一项 → 在选项里找 `expr_value == 候选`。
- **点击**：选项 T → 检查 → poll → 继续。
- **实测**：1.98–2.02 s。

### 4.5 选择配对
- **树**：左列 3 个 172×172 Button（算式，如 `40 + 19`），右列 3 个（数字，如 `53 / 44 / 59`）。
- **计算**（`solve_match`）：左列求值 → 找数值相等的右列 → 配对列表。
- **点击**：每一对：左 T、右 T（共 6 T）→ 检查 → poll → 继续。
- **实测**：5.45 s。
- **试验失败**：试图用一次 drag（左卡中心 → 右卡中心，0.25 s）代替两次点击——屏幕毫无反应，卡片没被选中也没配对（这题只认 tap-tap）。

### 4.6 选择所有匹配的选项
- **树**：顶部大数字（StaticText，高 56，cy≈244）；2×2 选项 Button 172×172（内含算式）。
- **计算**（`solve_selectall`）：对每个选项 `expr_value == 目标` → 全选。
- **点击**：每个匹配项各 T（1–3 次）→ 检查 → poll → 继续。
- **实测**：2.46–2.54 s。

### 4.7 填入对应的 N 的倍数
- **树**：一行数字/逗号 + 3 个 TextField（如 `12 , 9 , [ ] , [ ] , [ ]`）；同款数字键盘；按钮「下一步」(196,560)。
- **计算**（`solve_fillseq`）：用已给数字的最后差值（可正可负）顺延（`12,9` → −3 → 填 6,3,0）；只有一个已知数时用标题里的「N 的倍数」的 N。
- **点击**：每个空：field T → 逐位数字 T → 「下一步」T →（批改后）继续 T。
- **实测**：≈3.3 s。

### 4.8 完成这个等式 / Complete the equation
- **树**：顶部大数字目标；方块 Button 70×70（数字 1–9、0 和运算符 + / −；同一按钮在树里出现两次，需按 round(cx/8), round(cy/8), 统一减号 去重）；检查。
- **计算**（`solve_equation`）：去重后枚举 (a, op, b)（不同方块）使 `a op b == target`。
- **点击**：a T → op T → b T → 检查 T → poll → 继续。
- **实测**：2.94–4.27 s。

### 4.9 三题连答
- **树**：3 行「a + b = [TextField]」；同款数字键盘；「下一步」(560)。
- **计算**（`solve_multi`）：每行数组按字段 cy 归行求值。
- **点击**：每行：field T → 逐位数字 T → 「下一步」→ … → 继续。
- **实测**：5.79 s（约 9–12 次 T）。

### 4.10 在空格中输入正确答案（竖式）
- **树**：按行排的 token + TextField，例如第 1 行 `[ ] 0`、第 2 行 `+ [ ]`、第 3 行 `1 0`。
- **计算**（`solve_vertical`）：按 cy 分组成行（容差 60）→ 行内按 x 拼字符串，TextField 换成 `{b0},{b1}` → 找含运算符的行 → 拆出 operand1 / op+operand2 / result → 枚举 0–9 使等式成立。
- **点击**：每个 field T → 数字 T → 「下一步」。
- **实测**：3.32 s。

### 4.11 连线凑数大作战（游戏节点）
- **特殊**：棋盘是自绘的，**无障碍树里没有数字**（只有一个「？？？」StaticText 和覆盖全屏的 Toolbar）。
- **识别**（`game3.py`）：`screenshot(scale:1,quality:40)` → PIL crop(20,380,380,720) → ×3 放大 → **不用 OCR**（Vision OCR 会漏 3–4 个数字）→ **模板匹配**：
  - 格子中心：XS=[78,157,236,314]，YS=[428,509,591,673]（4×4）
  - 每格裁中心 28×36 → 二值化（>110）→ 与模板（来自一张人工读数的截图，数字 1–5）比较 mean|diff| → 最小且 <0.055 才算识别到
  - 目标 N：标题「连线相加结果为 N 的数字」
- **计算**：4 邻格 DFS 找「路径经过的所有数字之和 == N」（路径 ≥2 格，超过 N 剪枝；找不到时放开对角邻格）→ 取最短路径。
- **点击**：沿路径 drag（中心/中点交替的 2n-1 个点），duration = max(0.25, min(1.5, 0.12*len+0.15))。
- **循环**：state() 读 (target, timer, score) → screenshot → classify → dfs → drag → … 直到 timer ≤1。
- **单迭代 ≈ 1.2–1.6 s**（shot 0.24 + classify 0.02 + drag 0.5–1.0 + 读状态 0.3）。
- **实测**：90 s 连 29 条 →「游戏完成！29 条」3 星 +15 XP；另一次 12 条也「游戏完成」；只连 1 条时「谜题已完成」但 0 XP、节点不通过（需要多连）。

### 4.12 其它变体
挖空版的选择/输入/数线题都用 `blank_pattern` + `solve_blank`（枚举 x 使左右相等）统一处理。

---

## 5. 实测基准（快模式，2026-12-22 凌晨，24 个 drive_step）

| step | 结果 | 耗时 |
|---|---|---|
| 0 | start_lesson | 0.96 s |
| 1 | start_lesson | 0.80 s |
| 2 | 按规律找答案 | 2.02 s |
| 3 | 按规律找答案 | 1.98 s |
| 4 | 在空格中输入正确答案 | 3.32 s |
| 5 | 选择正确答案 | 3.20 s |
| 6 | 完成这个等式 | 2.94 s |
| 7 | 尽可能给出准确的答案（数线）| 3.42 s |
| 8 | 选择所有匹配的选项 | 2.54 s |
| 9 | 输入正确答案 | 2.54 s |
| 10 | 选择配对 | 5.45 s |
| 11 | 三题连答 | 5.79 s |
| 12 | 在数线上标出答案 | 3.36 s |
| 13 | 输入正确答案 | 2.51 s |
| 14 | 选择正确答案 | 1.90 s |
| 15 | 完成这个等式 | 4.27 s |
| 16 | 选择所有匹配的选项 | 2.46 s |
| 17 | claim_xp（领取经验）| 3.56 s |
| 18–20 | start_active ×3（路径页）| 1.41 / 0.77 / 0.79 s |
| 21–22 | start_lesson ×2 | 0.86 / 0.84 s |
| 23 | 按规律找答案 | 2.02 s |

- **24 steps = 59.7 s → 2.49 s/step**；其中 15 道题（step 2–16）**47.7 s → 3.18 s/题**。
- 旧版（settle 默认开 + 每 action 重读）对照：**5.1–5.9 s/step**，2 step/题 → **≈10.3 s/题**。

---

## 6. 一道典型选择题（~3.2 s）的时间账

| 项 | 次数 | 单价 | 小计 |
|---|---|---|---|
| tap：选项 | 1 | 0.47 | 0.47 |
| tap：检查 | 1 | 0.47 | 0.47 |
| tap：继续 | 1 | 0.47 | 0.47 |
| page_source：初读 | 1 | 0.25 | 0.25 |
| page_source：poll 等「继续」出现 | 1–3 | 0.25 | 0.25–0.75 |
| page_source：等下一题就绪（read 轮询）| 1–2 | 0.25 | 0.25–0.50 |
| sleep 间隙（poll 每次 0.05）| | | 0.2–0.5 |
| 本地计算（eval/枚举） | | <0.01 | ≈0 |
| **合计** | | | **≈ 2.4–3.5 s** |

---

## 7. 已验证的约束与否定的试验

| 试验 | 结果 |
|---|---|
| `tap {settle:false}` | 0.44–0.53 s，稳定；这就是 tap 的地板（XCUITest synth 往返） |
| 两个 tap 并发（两条连接） | 被服务端串行：A 0.46 s、B 0.90 s 完成，总 0.90 s → 并发无收益 |
| `tap fast:true` 与默认 | 一样快（坐标 tap 默认就走 fast/synth） |
| `page_source` 换小 `max_children`(60) / 加 `filter` | 时间不变（0.31 → 0.305 / 0.286 s）→ 快照成本固定 |
| `screenshot` | 0.17–0.24 s，比 page_source 便宜 ~0.05–0.1 s |
| `type` 直接输入 "62" | 2.26 s，慢于点两次数字键（0.94 s）→ 不用 |
| drag 代替「配对题」的两次 tap | 无反应（Duolingo 只认 tap-tap）→ 不用 |
| 多点触控（两指同时按）| iCTRL API 不存在（触摸类只有单指方法）|
| 批量 tap / tapSequence | iCTRL 源码内部有，但**未暴露 RPC**（/schema 无此方法）|
| 原生 `XCUIElement.tap()` | 更慢：会等 app idle（waitForIdleTimeout 默认 10 s）→ 不用 |

---

## 8. 优化候选（按预估收益排序，供研究）

1. **数线题 drag duration 1.4 → 0.25 s**：直接省 ~1.1 s/题（数线题占 3.36 s 的 1/3）。一行改动。
2. **轮询用 screenshot 替代 page_source**：截图 0.17–0.24 s vs page_source 0.25–0.31 s；也可以只裁一小块（如底部按钮区）做像素判定「继续是否出现 / 检查是否变绿」。每题 4–6 次读 → 省 0.3–0.6 s。
3. **定时盲点**：检查后等固定 Δ（需测「批改横幅」出现时间的分布），直接 tap (196,794) 的继续。可省掉 poll 的 0.3–0.8 s，但有误点风险（时机不对可能点到别的东西）。
4. **iCTRL 开放 `tapSequence`**（一条 `XCSynthesizedEventRecord` 里放多个点，gap 0.1 s）：这是最大的结构性收益 ——「选项 + 检查 + 继续」三次 0.47 s → 可望压到 ~0.3 s 量级（1.4 s → ~0.3–0.5 s）。需要 iCTRL 侧改（属 feature request，不是脚本能改的）。
5. **填空/三题连答里能不能省掉「tap field」**：现在是 每个空 field T → 数字 T…；如果输完一个 field 后焦点自动跳到下一个（或能直接连续输入），3 个空能省 3 次 T（~1.4 s）。未测。
6. **「继续」的替代**：Duolingo 是否支持手势/自动进入下一题？未发现；必须 tap。
7. 别的想法：一次 `drag` 能不能当多个 tap 用？（drag 是一条连续 touch，不是 tap 序列，理论上不行；未深测）

---

## 9. 代码地图（接手可直接读）

| 文件 | 行数 | 作用 |
|---|---|---|
| `duo.py` | ~106 | `call(method, params)`：先 FastRPC，异常回落 CLI；`page_source()` 封装；`parse(src)` → 元素表 |
| `fastrpc.py` | ~103 | `FastRPC.call()`：持久 HTTPConnection + v1 envelope（`_hmac` / `_keystream_xor`，key 在 `~/.ictrl/token.json`） |
| `solver.py` | ~730 | 解析/状态机/题型 handler：`parse_expr`, `parse_expr_rows`, `blank_pattern`, `solve_blank`, `solve_choice`, `solve_keypad`, `solve_numberline`, `solve_pattern`, `solve_match`, `solve_fillseq`, `solve_multi`, `solve_selectall`, `solve_equation`, `solve_vertical`, `solve_current`（按 heading 路由）, `one_step`（答题→检查→poll→继续）, `drive_step`, `_recognizable` |
| `runner.py` | ~101 | 顶层 `drive_step` 循环 + 超时恢复（stop_server → ictrl:// → /schema → launch_app）；`unknown` 时多轮重试（0.9 s） |
| `game3.py` | ~139 | 连线游戏：截图→模板匹配→DFS→drag 循环 |
| `techstack.html` | 13 KB | 可交互的可视化页（架构图/循环动画/游戏 demo） |

运行方式（在 iSH shell 里）：
```bash
cd /var/minis/workspace/duo
python3 -u runner.py 500          # 后台跑：nohup python3 -u runner.py 500 > runner.log 2>&1 &
python3 solver.py show            # 打印当前屏 summary
```

依赖：Python 3.12、PIL、numpy；`apple-vision` CLI（OCR，仅备用）；iCTRL 服务在 127.0.0.1:8200。
iCTRL 的 token 在 `~/.ictrl/token.json`（device:<id> → {tok, key, client_name}）。
