#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""认识时间 · 纯文本/角度换算（不依赖 numpy / Pillow，可离线测试）。

parse_time_text（"6:00"→360）、parse_clock_label（「时针指向 X，分针指向 Y」）、
parse_cn_time（十点一刻/差五分三点…）、clock_to_minutes（两针角度→分钟数）、
fmt_time、hour_minutes、minute_value、elapsed_answer、_angdiff/_near（角度差）。
"""
import re

__all__ = ["parse_time_text", "parse_clock_label", "cn2int", "parse_cn_time", "fmt_time",
           "clock_to_minutes", "hour_minutes", "minute_value", "elapsed_answer", "_angdiff", "_near"]

def parse_time_text(s):
    """'6:00' → 360（分钟数）；失败 None。"""
    m = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", s or "")
    if not m:
        return None
    h, mi = int(m.group(1)), int(m.group(2))
    if mi >= 60 or h > 24 or (h == 24 and mi):
        return None
    return (h % 12) * 60 + mi


def parse_clock_label(s):
    """'图为一块钟表，时针指向 8，分针指向 12' → 480（分钟数）；失败 None。"""
    mh = re.search(r"时针指向\s*(\d+)", s or "")
    mm = re.search(r"分针指向\s*(\d+)", s or "")
    if not mh or not mm:
        return None
    h = int(mh.group(1)) % 12
    mi = (int(mm.group(1)) % 12) * 5   # 分针指向 12 → 0 分，指向 1 → 5 分 …
    return h * 60 + mi


def cn2int(s):
    """中文数字（≤99）→ int：'十'=10, '十五'=15, '二十'=20, '四十五'=45, '零五'=5。"""
    s = (s or "").strip()
    if not s:
        return None
    if s.isdigit():
        return int(s)
    if s[0] in ("零", "〇") and len(s) == 2 and s[1] in _CN:
        return _CN[s[1]]
    if "十" in s:
        a, b = s.split("十", 1)
        tens = _CN.get(a, None) if a else 1
        ones = _CN.get(b, 0) if b else 0
        if tens is None:
            return None
        return tens * 10 + ones
    if len(s) == 1 and s in _CN:
        return _CN[s]
    return None


def parse_cn_time(s):
    """'十点一刻' → (10, 15)；'三点半' → (3, 30)；'八点零五分' → (8, 5)；'差一刻两点' → (1, 45)。"""
    s = (s or "").strip().replace("时", "点").replace("：", ":")
    # 「差一刻两点」= 两点差一刻 = 1:45；「差五分三点」= 2:55
    m = re.match(r"^差(.*?)([零〇一二两三四五六七八九十\d]+点.*)$", s)
    if m:
        delta_s, rest = m.group(1), m.group(2)
        base = parse_cn_time(rest)
        if base:
            if "刻" in delta_s:
                k = cn2int(delta_s.replace("刻", "")) or 1
                delta = k * 15
            else:
                delta = cn2int(delta_s.replace("分", "")) or 0
            total = (base[0] * 60 + base[1] - delta) % 720
            return (total // 60 or 12, total % 60)
    m = re.match(r"^\s*(\d{1,2}):(\d{2})\s*$", s)
    if m:
        hh, mm = int(m.group(1)), int(m.group(2))
        if mm >= 60 or hh > 24 or (hh == 24 and mm):
            return None
        return hh % 12, mm
    m = re.match(r"^(.*?)点(.*)$", s)
    if not m:
        return None
    hh = cn2int(m.group(1))
    rest = m.group(2).strip()
    if hh is None:
        return None
    if rest in ("", "整", "钟"):
        mm = 0
    elif rest == "半":
        mm = 30
    elif "刻" in rest:
        n = rest.replace("刻", "")
        k = cn2int(n) if n else 1
        if k is None:
            return None
        mm = k * 15
    elif rest.endswith("分"):
        mm = cn2int(rest[:-1])
    elif rest.endswith("分") is False and cn2int(rest) is not None:
        mm = cn2int(rest)
    else:
        return None
    if mm is None:
        return None
    if mm >= 60:
        hh += mm // 60
        mm %= 60
    return hh % 12, mm


_CN = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
       "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def _angdiff(a, b):
    return abs((a - b + 180) % 360 - 180)


def hour_minutes(hdeg, mdeg):
    """整点题的稳健读法：若一根针指向 12（±10°）→ 另一根就是时针（整点）。

    是整点 → 返回 hour*60；否则退回 clock_to_minutes。
    """
    dh = _angdiff(hdeg, 0.0); dm = _angdiff(mdeg, 0.0)
    if dm <= 10 and dh > 10:
        return (round(hdeg / 30.0) % 12) * 60
    if dh <= 10 and dm > 10:
        return (round(mdeg / 30.0) % 12) * 60
    if dh <= 10 and dm <= 10:
        return 0
    return clock_to_minutes(hdeg, mdeg)


def minute_value(hdeg, mdeg):
    """「这是多少分钟？」：分钟数 0–59。一根针指着 12 时，另一根就是分针（避免针长判反）。"""
    dh = _angdiff(hdeg, 0.0); dm = _angdiff(mdeg, 0.0)
    if dh <= 10 and dm > 10:
        return round(mdeg / 6.0) % 60
    if dm <= 10 and dh > 10:
        return round(hdeg / 6.0) % 60
    return round(mdeg / 6.0) % 60


def clock_to_minutes(hour_deg, minute_deg):
    minute = round(minute_deg / 6.0) % 60
    hour = round(hour_deg / 30.0 - minute / 60.0) % 12
    return hour * 60 + minute


def elapsed_answer(d, heading):
    """把两钟差值换算成题干要求的单位（中英文均支持）。"""
    h = heading or ""
    low = h.lower()
    if "小时" in h or "hour" in low:
        val = d / 60.0
        if abs(val - round(val)) < 1e-6:
            return int(round(val))
        return "%g" % round(val, 2)
    if "分钟" in h or "minute" in low:
        return d
    return d // 60 if d % 60 == 0 else d


def fmt_time(minutes):
    hh = minutes // 60; mm = minutes % 60
    if hh == 0:
        hh = 12
    return "%d:%02d" % (hh, mm)


def _near(a, b, tol=8):
    return abs((a - b + 180) % 360 - 180) <= tol

