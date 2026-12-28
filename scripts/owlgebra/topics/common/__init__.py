"""共用题型 handler（跨年级 / 单元都会出现的题型）—— 不在某个具体年级下的都放这里。

  input_answer.py  输入正确答案 / 数字键盘（solve_input_answer / solve_keypad，竖式优先）
  choice.py        选择正确答案
  match.py         选择配对（数值 / 时长 / 分数小时 ↔ 钟面）
  fillseq.py       填入对应的 N 的倍数
  multi.py         三题连答
  selectall.py     选择所有匹配的选项
  numberline.py    在数线上标出答案 / 尽可能准确
  pattern.py       按规律找答案（含钟面选项）
  equation.py      完成这个等式
  vertical.py      在空格中输入正确答案（竖式，被 input_answer 内部 import）

（导入顺序写在上层 topics/__init__.py；time_reading 在 小学二年级/认识时间/，而且必须注册在
 fillseq 之前，所以它的 import 夹在这一串中间）
"""
