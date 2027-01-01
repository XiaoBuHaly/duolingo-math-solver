#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线回归测试：不需要 iPhone、iCTRL、网络或截图，全部用假元素/假设备响应驱动。

运行：
    python3 -m unittest discover -s tests -v
"""
import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import duo  # noqa: E402
import owlgebra.base as base  # noqa: E402
import owlgebra.state as state  # noqa: E402
from owlgebra.helpers import (  # noqa: E402
    blank_pattern, expr_value, frac_value, parse_expr, parse_expr_rows,
    parse_options, solve_blank,
)
from owlgebra.topics.common.fillseq import _sequence_values  # noqa: E402
from owlgebra.games.mathcross import (  # noqa: E402
    find_runs, pattern_of, solve as mathcross_solve,
)
from owlgebra.games.magiccube import parse as magic_parse, solve as magic_solve  # noqa: E402
from owlgebra.games.moneymaker import outcome  # noqa: E402
from owlgebra.topics.common.vertical import solve_vertical  # noqa: E402
from owlgebra.topics.grade2.time.time_reading import (  # noqa: E402
    clock_to_minutes, elapsed_answer, fmt_time, parse_clock_label,
    parse_cn_time, parse_time_text,
)


def el(kind, label="", x=0, y=0, w=0, h=0, value="", eid=""):
    return {
        "type": kind, "label": label, "value": value, "id": eid,
        "x": x, "y": y, "w": w, "h": h,
        "cx": x + w // 2, "cy": y + h // 2,
    }


def quiet(fn, *args, **kwargs):
    with redirect_stdout(io.StringIO()):
        return fn(*args, **kwargs)


class HelpersTest(unittest.TestCase):
    def test_safe_fraction_eval(self):
        self.assertEqual(frac_value("2+3×4"), 14)
        self.assertEqual(frac_value("(2+3)×4"), 20)
        self.assertEqual(frac_value("1÷2+1÷4"), frac_value("3÷4"))
        self.assertIsNone(frac_value("__import__('os').system('id')"))
        self.assertIsNone(frac_value("2**100"))
        self.assertIsNone(frac_value("1÷0"))
        self.assertEqual(expr_value("5−2"), 3)

    def test_parse_expr_and_rows(self):
        els = [
            el("StaticText", "选择正确答案", x=20, y=125, w=200, h=30),
            el("StaticText", "5+", x=40, y=220, w=24, h=24),
            el("StaticText", "3", x=64, y=220, w=16, h=24),
        ]
        self.assertEqual(parse_expr(els), "5+3")
        rows = [
            el("StaticText", "20", x=100, y=200, w=28, h=28),
            el("StaticText", "10", x=100, y=250, w=28, h=28),
            el("StaticText", "+9", x=90, y=300, w=40, h=28),
        ]
        self.assertEqual(parse_expr_rows(rows), "20+10+9")
        self.assertEqual(expr_value(parse_expr_rows(rows)), 39)

    def test_blank_pattern_and_solution(self):
        els = [
            el("StaticText", "3+", x=30, y=220, w=30, h=24),
            el("TextField", "", x=64, y=216, w=44, h=32),
            el("StaticText", "=10", x=112, y=220, w=44, h=24),
        ]
        pat = blank_pattern(els)
        self.assertEqual(pat, "3+{x}=10")
        self.assertEqual(solve_blank(pat), 7)
        self.assertIsNone(solve_blank("3+{x}=1"))

    def test_duplicate_option_buttons_are_merged(self):
        b1 = el("Button", "7", x=100, y=450, w=120, h=100)
        b2 = el("Button", "", x=100, y=450, w=120, h=100)
        child = el("StaticText", "7", x=130, y=475, w=40, h=30)
        opts = parse_options([b1, b2, child])
        self.assertEqual(len(opts), 1)
        self.assertEqual(opts[0][1], "7")


class DuoParseTest(unittest.TestCase):
    def test_parse_unescapes_label_and_keeps_geometry(self):
        src = r"StaticText, label: 'What\'s 2+3?', id: 'q', {{10, 20}, {100, 40}}"
        els = duo.parse(src)
        self.assertEqual(len(els), 1)
        self.assertEqual(els[0]["label"], "What's 2+3?")
        self.assertEqual(els[0]["id"], "q")
        self.assertEqual((els[0]["cx"], els[0]["cy"]), (60, 40))

    def test_parse_value_and_escaped_backslash(self):
        src = r"TextField, label: '答案', value: '1\\2', {{0, 0}, {40, 40}}"
        els = duo.parse(src)
        self.assertEqual(els[0]["value"], "1\\2")
        self.assertEqual(els[0]["label"], "答案")


class FillFieldsTest(unittest.TestCase):
    def setUp(self):
        self.f = el("TextField", "", x=90, y=200, w=50, h=40)

    def test_length_mismatch_is_rejected_without_tapping(self):
        with patch.object(base, "tap") as tap, patch.object(base, "type_text") as tt:
            ok = quiet(base.fill_fields, [self.f], [self.f], ["1", "2"],
                       use_type=True, auto_focus=False, verify=False)
        self.assertFalse(ok)
        tap.assert_not_called()
        tt.assert_not_called()

    def test_auto_focus_skips_first_tap_and_verifies(self):
        filled = el("TextField", "", x=90, y=200, w=50, h=40, value="7")
        with patch.object(base, "type_text", return_value={"message": "Fast typed"}) as tt, \
                patch.object(base, "read", return_value=([filled], "")), \
                patch.object(base, "tap") as tap:
            ok = quiet(base.fill_fields, [self.f], [self.f], ["7"],
                       use_type=True, auto_focus=True, verify=True)
        self.assertTrue(ok)
        tap.assert_not_called()
        tt.assert_called_once_with("7", clear=False)

    def test_missing_readback_field_refuses_success(self):
        with patch.object(base, "type_text", return_value={"message": "Fast typed"}), \
                patch.object(base, "read", return_value=([], "")), \
                patch.object(base, "tap") as tap:
            ok = quiet(base.fill_fields, [self.f], [self.f], ["7"],
                       use_type=True, auto_focus=True, verify=True)
        self.assertFalse(ok)
        tap.assert_not_called()

    def test_mismatch_is_retyped_and_rechecked(self):
        wrong = el("TextField", "", x=90, y=200, w=50, h=40, value="1")
        right = el("TextField", "", x=90, y=200, w=50, h=40, value="7")
        with patch.object(base, "type_text", side_effect=[
                    {"message": "Fast typed"}, {"message": "Cleared and typed"}]) as tt, \
                patch.object(base, "read", side_effect=[([wrong], ""), ([right], "")]), \
                patch.object(base, "tap") as tap:
            ok = quiet(base.fill_fields, [self.f], [self.f], ["7"],
                       use_type=True, auto_focus=True, verify=True)
        self.assertTrue(ok)
        self.assertEqual(tt.call_count, 2)
        tt.assert_any_call("7", clear=True)
        tap.assert_called_once_with(90 + 25, 200 + 20)

    def test_retry_that_stays_wrong_returns_false(self):
        wrong = el("TextField", "", x=90, y=200, w=50, h=40, value="1")
        with patch.object(base, "type_text", return_value={"message": "Fast typed"}), \
                patch.object(base, "read", return_value=([wrong], "")), \
                patch.object(base, "tap"):
            ok = quiet(base.fill_fields, [self.f], [self.f], ["7"],
                       use_type=True, auto_focus=True, verify=True)
        self.assertFalse(ok)

    def test_keypad_fallback(self):
        key7 = el("Button", "7", x=280, y=680, w=80, h=80)
        filled = el("TextField", "", x=90, y=200, w=50, h=40, value="7")
        with patch.object(base, "read", return_value=([filled, key7], "")), \
                patch.object(base, "tap") as tap:
            ok = quiet(base.fill_fields, [self.f, key7], [self.f], ["7"],
                       use_type=False, auto_focus=False, verify=True)
        self.assertTrue(ok)
        self.assertEqual(tap.call_count, 2)  # 点输入框 + 点键盘 7


class VerticalTest(unittest.TestCase):
    def test_negative_result_is_solved(self):
        # 1□ − 30 = −18  →  □=2
        field = el("TextField", "", x=110, y=200, w=40, h=30)
        els = [
            el("StaticText", "1", x=80, y=200, w=20, h=30),
            field,
            el("StaticText", "−30", x=80, y=260, w=50, h=30),
            el("StaticText", "−18", x=80, y=320, w=50, h=30),
        ]
        with patch("owlgebra.topics.common.vertical.fill_fields", return_value=True) as fill:
            ok = quiet(solve_vertical, els)
        self.assertTrue(ok)
        fill.assert_called_once()
        self.assertEqual(fill.call_args[0][2], [2])


class FillSeqTest(unittest.TestCase):
    def test_blank_between_known_values(self):
        self.assertEqual(_sequence_values([("g", 3), ("f", None), ("g", 9)]), [6])

    def test_blank_before_known_values(self):
        self.assertEqual(_sequence_values([("f", None), ("g", 6), ("g", 9)]), [3])

    def test_multiple_blanks_and_consistency_check(self):
        atoms = [("g", 3), ("f", None), ("g", 9), ("f", None)]
        self.assertEqual(_sequence_values(atoms), [6, 12])
        self.assertIsNone(_sequence_values([("g", 2), ("f", None), ("g", 6), ("g", 11)]))
        self.assertIsNone(_sequence_values([("g", 3), ("f", None), ("g", 8)]))

    def test_heading_step_used_when_no_anchor(self):
        self.assertEqual(_sequence_values([("f", None), ("f", None)], 3), [3, 6])
        self.assertIsNone(_sequence_values([("f", None)]))


class MoneymakerTest(unittest.TestCase):
    def test_outcome_forms(self):
        self.assertAlmostEqual(outcome(["+$5"], 10), 15)
        self.assertAlmostEqual(outcome(["+$1", "+$2"], 100), 103)
        self.assertAlmostEqual(outcome(["-$3"], 10), 7)
        self.assertAlmostEqual(outcome(["+10%"], 100), 110)
        self.assertAlmostEqual(outcome(["×2"], 100), 200)
        self.assertAlmostEqual(outcome(["×", "5", "3"], 30), 50)
        self.assertAlmostEqual(outcome(["×", "5", "/", "3"], 30), 50)
        self.assertAlmostEqual(outcome(["×5/3"], 30), 50)
        self.assertIsNone(outcome(["??"], 10))
        self.assertIsNone(outcome(["×", "1", "0"], 10))

    def test_play_picks_best_among_all_options(self):
        from owlgebra.games import moneymaker
        opts = [
            (el("Button", "", x=10, y=500, w=170, h=170), ["+$1"]),
            (el("Button", "", x=210, y=500, w=170, h=170), ["×2"]),
            (el("Button", "", x=10, y=300, w=170, h=170), ["+$5"]),
        ]
        with patch.object(moneymaker, "read_money", return_value=10.0), \
                patch.object(moneymaker, "read", return_value=([], "")), \
                patch.object(moneymaker, "options", side_effect=[opts, []]), \
                patch.object(moneymaker, "call") as call_mock, \
                patch.object(moneymaker.time, "sleep"):
            final = quiet(moneymaker.play, verbose=False)
        self.assertEqual(final, 20.0)
        self.assertEqual(call_mock.call_count, 1)
        self.assertEqual(call_mock.call_args[0][1]["x"], 295)


class MathCrossTest(unittest.TestCase):
    @staticmethod
    def cell(value=""):
        return {"value": value}

    def test_find_runs_horizontal(self):
        fields = [el("TextField", "", x=100 + 40 * i, y=200, w=36, h=36) for i in range(5)]
        runs = find_runs(fields)
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0][0], "H")
        self.assertEqual(len(runs[0][1]), 5)

    def test_pattern_of_and_single_unknown(self):
        keys = [(0, 0), (40, 0), (80, 0), (120, 0), (160, 0)]
        vals = ["", "+", "1", "=", "3"]
        grid = {k: self.cell(v) for k, v in zip(keys, vals)}
        pat = pattern_of(keys, grid)
        self.assertEqual(pat, "{0,0}+1=3")
        assign, unknown = mathcross_solve([("H", keys)], grid)
        self.assertEqual(assign, {(0, 0): "2"})
        self.assertEqual(unknown, {(0, 0)})

    def test_chain_two_unknowns(self):
        # a+1=b（横）且 b+2=5（竖），共享 b 格
        h_keys = [(0, 0), (40, 0), (80, 0), (120, 0), (160, 0)]
        v_keys = [(160, 0), (160, 40), (160, 80), (160, 120), (160, 160)]
        grid = {
            (0, 0): self.cell(""), (40, 0): self.cell("+"), (80, 0): self.cell("1"),
            (120, 0): self.cell("="), (160, 0): self.cell(""),
            (160, 40): self.cell("+"), (160, 80): self.cell("2"),
            (160, 120): self.cell("="), (160, 160): self.cell("5"),
        }
        assign, unknown = mathcross_solve([("H", h_keys), ("V", v_keys)], grid)
        self.assertEqual(assign, {(160, 0): "3", (0, 0): "2"})
        self.assertEqual(unknown, {(0, 0), (160, 0)})

    def test_conflicting_first_guess_is_rejected(self):
        h_keys = [(0, 0), (40, 0), (80, 0), (120, 0), (160, 0)]
        v_keys = [(0, 0), (0, 40), (0, 80), (0, 120), (0, 160)]
        grid = {
            (0, 0): self.cell(""), (40, 0): self.cell("+"), (80, 0): self.cell("1"),
            (120, 0): self.cell("="), (160, 0): self.cell("3"),
            (0, 40): self.cell("+"), (0, 80): self.cell("2"),
            (0, 120): self.cell("="), (0, 160): self.cell("5"),
        }
        assign, unknown = mathcross_solve([("H", h_keys), ("V", v_keys)], grid)
        self.assertEqual(assign, {})
        self.assertIn((0, 0), unknown)


class MagicCubeTest(unittest.TestCase):
    def test_parse_ignores_numbers_outside_grid(self):
        els = [
            el("StaticText", "把数字拖入框中，让每行、每列及对角线相加都等于 15", x=20, y=130, w=350, h=50),
            el("Button", "8", x=76, y=240, w=80, h=80),
            el("Button", "1", x=156, y=240, w=80, h=80),
            el("Button", "99", x=20, y=600, w=80, h=80),
            el("Button", "7", x=300, y=200, w=80, h=80),
        ]
        n, mat, bank = quiet(magic_parse, els)
        self.assertEqual(n, 15)
        self.assertEqual(mat[0][0], 8)
        self.assertEqual(mat[0][1], 1)
        self.assertIsNone(mat[0][2])       # 超出一个格宽的 7 不该被吸附
        self.assertEqual([v for v, _x, _y in bank], [99])

    def test_solve_completes_magic_square(self):
        mat = [[8, 1, 6], [None, None, None], [None, None, None]]
        bank = [(v, 0, 0) for v in (3, 5, 7, 4, 9, 2)]
        res = magic_solve(15, mat, bank)
        self.assertIsNotNone(res)
        _moves, solved = res
        expected = [[8, 1, 6], [3, 5, 7], [4, 9, 2]]
        self.assertEqual(solved, expected)


class TimeTextTest(unittest.TestCase):
    def test_parse_time_text(self):
        self.assertEqual(parse_time_text("6:00"), 360)
        self.assertEqual(parse_time_text("12:00"), 0)
        self.assertEqual(parse_time_text("12:30"), 30)
        self.assertEqual(parse_time_text("24:00"), 0)
        self.assertIsNone(parse_time_text("24:30"))
        self.assertIsNone(parse_time_text("3:60"))

    def test_clock_label_and_conversion(self):
        self.assertEqual(parse_clock_label("时针指向 8，分针指向 12"), 480)
        self.assertEqual(parse_clock_label("时针指向 3，分针指向 6"), 210)
        self.assertEqual(clock_to_minutes(0, 0), 0)
        self.assertEqual(clock_to_minutes(90, 0), 180)
        self.assertEqual(clock_to_minutes(359.5, 354), 719)
        self.assertEqual(fmt_time(0), "12:00")
        self.assertEqual(fmt_time(65), "1:05")
        self.assertEqual(fmt_time(719), "11:59")

    def test_parse_cn_time(self):
        self.assertEqual(parse_cn_time("十点一刻"), (10, 15))
        self.assertEqual(parse_cn_time("三点半"), (3, 30))
        self.assertEqual(parse_cn_time("八点零五分"), (8, 5))
        self.assertEqual(parse_cn_time("差一刻两点"), (1, 45))
        self.assertEqual(parse_cn_time("差五分三点"), (2, 55))
        self.assertEqual(parse_cn_time("12:30"), (0, 30))
        self.assertEqual(parse_cn_time("三点七十分"), (4, 10))
        self.assertIsNone(parse_cn_time("12:90"))

    def test_elapsed_units_chinese_and_english(self):
        self.assertEqual(elapsed_answer(60, "过了多少小时"), 1)
        self.assertEqual(elapsed_answer(90, "过了多少分钟"), 90)
        self.assertEqual(elapsed_answer(60, "How many hours"), 1)
        self.assertEqual(elapsed_answer(90, "How many hours"), "1.5")
        self.assertEqual(elapsed_answer(60, "How many minutes"), 60)
        self.assertEqual(elapsed_answer(60, "How much time"), 1)


class StateSafetyTest(unittest.TestCase):
    def run_drive(self, els):
        with patch.object(state, "read", return_value=(els, "")), \
                patch.object(state, "_recognizable", return_value=True), \
                patch.object(state, "tap") as tap, \
                patch.object(state.time, "sleep"):
            LAST = state.LAST_BUNDLE
            old = LAST.get("b")
            LAST["b"] = None
            try:
                st = quiet(state.drive_step)
            finally:
                LAST["b"] = old
        return st, tap

    def test_uppercase_super_button_is_never_tapped(self):
        els = [el("Button", "SUPER", x=50, y=650, w=290, h=70)]
        st, tap = self.run_drive(els)
        self.assertEqual(st, "unknown")
        tap.assert_not_called()

    def test_paid_start_button_is_rejected(self):
        els = [el("Button", "开始复习 SUPER", x=50, y=400, w=290, h=70)]
        st, tap = self.run_drive(els)
        self.assertEqual(st, "unknown")
        tap.assert_not_called()

    def test_safe_popup_and_start_button_still_work(self):
        popup = [el("Button", "领取奖励", x=40, y=620, w=300, h=70)]
        st, tap = self.run_drive(popup)
        self.assertEqual(st, "popup:领取奖励")
        tap.assert_called_once()
        start = [el("Button", "开始复习 +5 经验", x=40, y=410, w=300, h=70)]
        st2, tap2 = self.run_drive(start)
        self.assertEqual(st2, "start_text")
        tap2.assert_called_once()

    def test_wrong_banner_heuristic(self):
        self.assertFalse(state._looks_wrong("Select the correct answer"))
        self.assertFalse(state._looks_wrong("Choose the correct answer"))
        self.assertTrue(state._looks_wrong("Correct answer: 7"))
        self.assertTrue(state._looks_wrong("你的答案"))

    def test_chinese_question_titles_are_not_wrong_banners(self):
        # 批改页仍带题干标题（历史 dump 可证）；这些标题里含「正确答案」三字，不能被当答错
        for title in ("选择正确答案", "输入正确答案", "在空格中输入正确答案"):
            self.assertFalse(state._looks_wrong(title), title)
        for banner in ("不正确", "正确答案：3", "正确答案: 7", "正确答案是 7", "正确答案为 3"):
            self.assertTrue(state._looks_wrong(banner), banner)

    def test_english_paywall_buttons_are_never_tapped(self):
        for label in ("Subscribe", "Start free trial", "Unlock now", "Buy now", "Renew", "Upgrade to Super",
                      "Invite friends", "Share"):
            els = [el("Button", label, x=40, y=650, w=310, h=70)]
            st, tap = self.run_drive(els)
            self.assertEqual(st, "unknown", label)
            tap.assert_not_called()

    def test_chinese_invite_and_remind_buttons_are_never_tapped(self):
        for label in ("邀请星野小星野", "提醒一下", "分享"):
            els = [el("Button", label, x=40, y=650, w=310, h=70)]
            st, tap = self.run_drive(els)
            self.assertEqual(st, "unknown", label)
            tap.assert_not_called()

    def test_whitelisted_dismiss_buttons_still_work(self):
        for label in ("别提醒了", "下次再说", "稍后", "知道了", "打开宝箱", "我可以"):
            els = [el("Button", label, x=40, y=650, w=310, h=70)]
            st, tap = self.run_drive(els)
            self.assertEqual(st, "popup:" + label)
            tap.assert_called_once()

    def test_streak_page_cta_with_share_button_is_tapped(self):
        els = [el("Button", "分享", x=14, y=754, w=51, h=48),
               el("Button", "谁也挡不住小布HALY！", x=75, y=754, w=301, h=48)]
        st, tap = self.run_drive(els)
        self.assertTrue(st.startswith("popup:"), st)
        tap.assert_called_once()

    def test_unlisted_bottom_button_is_not_tapped(self):
        els = [el("Button", "小布haly棒棒哒！", x=40, y=650, w=310, h=70)]
        st, tap = self.run_drive(els)
        self.assertEqual(st, "unknown")
        tap.assert_not_called()


class TapHitTest(unittest.TestCase):
    def test_tap_warns_on_miss_and_strict_raises(self):
        fake = {"result": {"message": "tapped", "hit": False, "hit_warning": "no element at point"}}
        buf = io.StringIO()
        with patch.object(base, "call", return_value=fake), redirect_stdout(buf):
            r = base.tap(10, 20)
        self.assertEqual(r.get("hit"), False)
        self.assertIn("[tap miss?]", buf.getvalue())
        with patch.object(base, "call", return_value=fake), redirect_stdout(io.StringIO()):
            with self.assertRaises(base.TapMissed):
                base.tap(10, 20, strict=True)

    def test_tap_ok_does_not_warn(self):
        fake = {"result": {"message": "tapped", "hit": True}}
        buf = io.StringIO()
        with patch.object(base, "call", return_value=fake), redirect_stdout(buf):
            base.tap(10, 20, strict=True)
        self.assertNotIn("tap miss", buf.getvalue())


class ChoiceOptionsTest(unittest.TestCase):
    def test_keypad_digit_buttons_are_not_options(self):
        from owlgebra.topics.common.choice import _options
        els = [
            el("Button", "7", x=30, y=638, w=105, h=41),          # 数字键盘键（h≈41）
            el("Button", "", x=16, y=520, w=170, h=120),          # 真选项 1
            el("StaticText", "7", x=60, y=540, w=40, h=40),
            el("Button", "", x=206, y=520, w=170, h=120),         # 真选项 2
            el("StaticText", "8", x=250, y=540, w=40, h=40),
        ]
        opts = _options(els)
        self.assertEqual([t for _, t in opts], ["7", "8"])
        self.assertTrue(all(b["h"] >= 60 for b, _ in opts))


class RunnerRecoverTest(unittest.TestCase):
    def test_recover_errors_excludes_runtime_error(self):
        import importlib
        runner = importlib.import_module("runner")
        self.assertNotIn(RuntimeError, runner.RECOVER_ERRORS)
        self.assertNotIn(OSError, runner.RECOVER_ERRORS)
        self.assertIn(TimeoutError, runner.RECOVER_ERRORS)
        self.assertIn(ConnectionError, runner.RECOVER_ERRORS)


class RegistryRoutingTest(unittest.TestCase):
    def _with_registry(self, entries, heading_text):
        from owlgebra import registry
        saved = list(registry._REGISTRY)
        saved_seq = registry._SEQ[0]
        try:
            registry._REGISTRY.clear(); registry._SEQ[0] = 0
            calls = []
            for kw, prio, name in entries:
                def make(name=name):
                    def fn(els, h=None):
                        calls.append(name); return name
                    return fn
                registry.register(kw, priority=prio)(make())
            els = [el("StaticText", heading_text, x=16, y=120, w=361, h=24)]
            r = quiet(registry.solve_current, els, "")
            return r, calls
        finally:
            registry._REGISTRY[:] = saved
            registry._SEQ[0] = saved_seq

    def test_longer_keyword_wins_within_same_priority(self):
        r, calls = self._with_registry([("how many hours", 10, "elapsed"),
                                        ("how many hours is", 10, "hour_timeline")],
                                       "How many hours is the clock showing?")
        self.assertEqual(r, "hour_timeline")
        self.assertEqual(calls, ["hour_timeline"])

    def test_priority_still_dominates_keyword_length(self):
        r, calls = self._with_registry([("short", 10, "high_prio"),
                                        ("a much longer keyword", 0, "low_prio")],
                                       "short a much longer keyword")
        self.assertEqual(r, "high_prio")


class MultiEqualsTest(unittest.TestCase):
    def test_chain_equation(self):
        from owlgebra.games.mathcross import _equation_ok
        self.assertTrue(_equation_ok("2+3=5=5", {}))
        self.assertFalse(_equation_ok("2+3=5=6", {}))
        self.assertTrue(_equation_ok("2+3=5", {}))
        self.assertIsNone(_equation_ok("2+{1,2}=5", {}))


class MoneyTextTest(unittest.TestCase):
    def test_parse_money_text(self):
        from owlgebra.games.moneymaker import parse_money_text
        self.assertEqual(parse_money_text("$0"), 0.0)
        self.assertEqual(parse_money_text("$O"), 0.0)
        self.assertEqual(parse_money_text("$508.50"), 508.5)
        self.assertEqual(parse_money_text("$1,234.56"), 1234.56)
        self.assertIsNone(parse_money_text("nothing here"))


class GamesDispatchTest(unittest.TestCase):
    def _drive(self, els, target):
        with patch.object(state, "read", return_value=(els, "")), \
                patch.object(state, "_recognizable", return_value=True), \
                patch(target) as play, \
                patch.object(state.time, "sleep"), \
                patch.object(state, "tap"):
            old = state.LAST_BUNDLE.get("b"); state.LAST_BUNDLE["b"] = None
            try:
                st = quiet(state.drive_step)
            finally:
                state.LAST_BUNDLE["b"] = old
        return st, play

    def test_moneymaker_screen_dispatches(self):
        els = [el("StaticText", "选择最有利的选项", x=16, y=120, w=361, h=24)]
        st, play = self._drive(els, "owlgebra.games.moneymaker.play")
        self.assertEqual(st, "moneymaker")
        play.assert_called_once()

    def test_magiccube_screen_dispatches_before_one_step(self):
        els = [el("StaticText", "把数字拖入框中，让每行、每列及对角线相加都等于 15", x=16, y=120, w=361, h=24),
               el("Button", "检查", x=16, y=740, w=361, h=48, eid="challenge_check_button")]
        st, play = self._drive(els, "owlgebra.games.magiccube.play")
        self.assertEqual(st, "magiccube")
        play.assert_called_once()

    def test_start_game_button(self):
        els = [el("Button", "开始游戏", x=16, y=754, w=361, h=48)]
        with patch.object(state, "read", return_value=(els, "")), \
                patch.object(state, "_recognizable", return_value=True), \
                patch.object(state, "tap") as tap, \
                patch.object(state.time, "sleep"):
            old = state.LAST_BUNDLE.get("b"); state.LAST_BUNDLE["b"] = None
            try:
                st = quiet(state.drive_step)
            finally:
                state.LAST_BUNDLE["b"] = old
        self.assertEqual(st, "start_game")
        tap.assert_called_once()


class ClockModuleSplitTest(unittest.TestCase):
    def test_reexports_kept_for_other_modules(self):
        # common/match.py 用 parse_time_text / parse_clock_label；common/pattern.py 用 solve_clock_pattern
        from owlgebra.topics.grade2.time import time_reading as tr
        for name in ("parse_time_text", "parse_clock_label", "solve_clock_pattern",
                     "clock_to_minutes", "fmt_time", "parse_cn_time", "elapsed_answer",
                     "_near", "_clock_state_tips", "_blue_comps", "_shot_clock"):
            self.assertTrue(hasattr(tr, name), name)

    def test_clock_text_is_pure(self):
        # clock_text 不依赖图像库（import 它不应该要求 numpy/PIL 可用）
        from owlgebra.topics.grade2.time import clock_text as ct
        self.assertEqual(ct.parse_cn_time("十点一刻"), (10, 15))
        self.assertEqual(ct.fmt_time(65), "1:05")
        self.assertFalse(hasattr(ct, "np"))

    def test_blue_comps_fast_matches_reference(self):
        # 新实现（run-length + 并查集）与逐像素 BFS 在合成小图上结果一致
        from owlgebra.topics.grade2.time import clock_vision as cv
        np = cv.np
        if np is None:
            self.skipTest("numpy/PIL not available")
        a = np.zeros((40, 40, 3), dtype=int)
        a[5:15, 5:15, 2] = 255; a[5:15, 5:15, 0] = 0       # 100px 方块（蓝色）
        a[20:23, 20:30, 2] = 255                            # 30px 小条（应被 <80 过滤）
        a[30:36, 4:9, 2] = 255; a[30:36, 4:9, 0] = 0        # 30px 方块（过滤）
        comps = cv._blue_comps(a, 0, 40)
        self.assertEqual([c["n"] for c in comps], [100])
        self.assertAlmostEqual(comps[0]["cx"], 9.5, places=3)
        self.assertAlmostEqual(comps[0]["cy"], 9.5, places=3)
        self.assertAlmostEqual(comps[0]["fill"], 1.0, places=3)


class OneStepFreshCheckTest(unittest.TestCase):
    def test_check_tap_uses_fresh_coords_after_typing(self):
        els = [el("TextField", "", x=16, y=400, w=361, h=40),
               el("Button", "检查", x=16, y=740, w=361, h=48, eid="challenge_check_button")]
        moved = [el("TextField", "", x=16, y=400, w=361, h=40),
                 el("Button", "检查", x=16, y=700, w=361, h=48, eid="challenge_check_button")]
        banner = [el("Button", "继续", x=16, y=750, w=361, h=48, eid="grading_banner_continue")]
        taps = []
        with patch.object(state, "read", side_effect=[(moved, ""), (banner, "")]), \
                patch.object(state, "tap", side_effect=lambda x, y, **k: taps.append((x, y))), \
                patch.object(state.time, "sleep"), \
                patch.object(state.registry, "solve_current", return_value=True):
            st = quiet(state.one_step, els, "")
        self.assertEqual(st, "graded")
        self.assertIn((196, 724), taps)          # 重读后的新检查按钮中心 (y=700+24)
        self.assertNotIn((196, 764), taps)       # 旧的过期坐标 (y=740+24)


class DragHitTest(unittest.TestCase):
    def test_drag_warns_on_miss_and_strict_raises(self):
        fake = {"result": {"message": "dragged", "hit": False, "hit_warning": "no element at start"}}
        buf = io.StringIO()
        with patch.object(base, "call", return_value=fake), redirect_stdout(buf):
            r = base.drag([{"x": 1, "y": 2}, {"x": 3, "y": 4}])
        self.assertIs(r.get("hit"), False)
        self.assertIn("[drag miss?]", buf.getvalue())
        with patch.object(base, "call", return_value=fake), redirect_stdout(io.StringIO()):
            with self.assertRaises(base.TapMissed):
                base.drag([{"x": 1, "y": 2}], strict=True)


class MathcrossFingerprintTest(unittest.TestCase):
    def _drive(self, els):
        with patch.object(state, "read", return_value=(els, "")), \
                patch.object(state, "_recognizable", return_value=True), \
                patch("owlgebra.games.mathcross.play", return_value=True) as play, \
                patch.object(state, "tap") as tap, patch.object(state.time, "sleep"):
            old = state.LAST_BUNDLE.get("b"); state.LAST_BUNDLE["b"] = None
            try:
                st = quiet(state.drive_step)
            finally:
                state.LAST_BUNDLE["b"] = old
        return st, play, tap

    def test_grid_dispatches_to_mathcross(self):
        grid = [el("TextField", "", x=40 + 40 * c, y=200 + 40 * r, w=36, h=36) for r in range(3) for c in range(3)]
        els = [el("StaticText", "在空格中输入正确答案", x=16, y=120, w=361, h=24)] + grid
        st, play, _ = self._drive(els)
        self.assertEqual(st, "mathcross")
        play.assert_called_once()

    def test_few_fields_are_not_a_mathcross_grid(self):
        els = [el("StaticText", "在空格中输入正确答案", x=16, y=120, w=361, h=24),
               el("TextField", "", x=16, y=400, w=361, h=40)]
        st, play, _ = self._drive(els)
        self.assertNotEqual(st, "mathcross")
        play.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
