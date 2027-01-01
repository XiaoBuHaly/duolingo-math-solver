#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""赚钱达人（「数学小游戏」之一）。

59 秒倒计时；每轮两张选项卡，顶部钞票 = 当前金额（图像绘制，无障碍树里没有）。
选项卡形式：+$N / -$N（一张卡两行就相加）、+P% / -P%、×N、× a/b（树里拆成 ['×','5','3']）。
做法：screenshot → apple-vision OCR 读一次当前金额（取上半屏的 $ 文本），之后自己跟踪；
每轮算两种选择的结果金额，挑大的。play() 跑完整局。

用法：python3 -m owlgebra.games.moneymaker
"""
import os, sys, time, re, json, subprocess, base64, tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))  # → scripts/ (duo.py)
from duo import call
from owlgebra import read, ev

BASE = os.path.dirname(os.path.abspath(__file__))

def screenshot(path=None):
    if path is None:
        path = os.path.join(tempfile.gettempdir(), "owlgebra_moneymaker_%d.jpg" % os.getpid())
    d = call("screenshot", {"scale": 1})
    r = d.get("result", {})
    data = r.get("data") or r.get("image")
    open(path, "wb").write(base64.b64decode(data))
    return path

def ocr_blocks(path):
    out = subprocess.run(["apple-vision", "ocr", path, "--compact"], capture_output=True, text=True, timeout=30)
    return json.loads(out.stdout)["data"]["blocks"]

def parse_money_text(txt):
    """从 OCR 文本里解析金额。Vision 常把钞票上的 0 读成 O、5 读成 S、1 读成 l/I（如 "$O" "$508.50"）。"""
    m = re.search(r"\$\s*([0-9OoIlS,.]+)", txt or "")
    if not m:
        return None
    s = m.group(1).replace(",", "").replace(" ", "")
    s = s.replace("O", "0").replace("o", "0").replace("I", "1").replace("l", "1").replace("S", "5")
    try:
        return float(s)
    except Exception:
        return None


def _ocr_money_from_bill(path):
    """裁剪绿色钞票 → 白字阈值二值化 → 放大 4x → OCR。

    真机实测：Vision 直接读整屏/原始钞票会把白字 "$0" 读成 "$O" 或漏读；
    二值化 + 4x 后能稳定读出 "$0" / "$508.50"。（需要 PIL + numpy，缺了就返回 None 走老方法）
    """
    try:
        from PIL import Image, ImageOps
        import numpy as np
    except Exception:
        return None
    try:
        im = Image.open(path).convert("RGB")
        a = np.asarray(im).astype(int)
        H = a.shape[0]
        g = (a[:, :, 1] > 150) & (a[:, :, 1] - a[:, :, 0] > 20) & (a[:, :, 1] - a[:, :, 2] > 60)
        top = g[:int(H * 0.55), :]      # 钞票在上半屏；选项卡片的绿色小钞票在下半屏
        ys, xs = np.where(top)
        if len(xs) < 500:
            return None
        x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
        bill = im.crop((x0, y0, x1 + 1, y1 + 1))
        arr = np.asarray(ImageOps.grayscale(bill))
        thr = (arr > 180).astype(np.uint8) * 255
        out = Image.fromarray(255 - thr).resize((bill.width * 4, bill.height * 4), Image.LANCZOS)
        tmp = path + ".bill.png"
        out.save(tmp)
        blocks = ocr_blocks(tmp)
        try:
            os.remove(tmp)
        except OSError:
            pass
        return parse_money_text(" ".join(b.get("text", "") for b in blocks))
    except Exception:
        return None


def read_money():
    """OCR the money bill (upper-middle of screen). Returns float or None."""
    p = screenshot()
    v = _ocr_money_from_bill(p)
    if v is not None:
        return v
    blocks = ocr_blocks(p)
    best = None
    best_area = -1.0
    for b in blocks:
        txt = b.get("text", "")
        m = re.search(r"\$\s*([\d,]+(?:\.\d+)?)", txt)
        if not m:
            continue
        x, y, w, h = b["bbox"]        # Vision bbox: origin bottom-left, y up
        cy = y + h / 2
        if cy <= 0.45:                # money bill sits in the upper half
            continue
        area = w * h                  # 钞票字最大；选项卡片里的小数字不抢
        if area > best_area:
            best_area = area
            best = float(m.group(1).replace(",", ""))
    return best

def options(els):
    btns = [e for e in els if e["type"] == "Button" and e["w"] >= 100 and e["h"] >= 100 and e["cy"] < 760]
    res = []
    for b in btns:
        inside = [t for t in els if t["type"] == "StaticText"
                  and b["x"] - 2 <= t["cx"] <= b["x"] + b["w"] + 2
                  and b["y"] - 2 <= t["cy"] <= b["y"] + b["h"] + 2 and ev(t)]
        res.append((b, [ev(t) for t in inside]))
    return res

def outcome(txts, money):
    """Money after applying an option. None if the option text is unknown."""
    ts = [t.replace(" ", "").replace("−", "-").replace("＋", "+").replace("／", "/") for t in txts]
    val = money
    i = 0
    while i < len(ts):
        t = ts[i]
        if t == "×" and i + 2 < len(ts) and re.fullmatch(r"\d+", ts[i + 1]):
            if ts[i + 2] == "/" and i + 3 < len(ts) and re.fullmatch(r"\d+", ts[i + 3]):
                den = float(ts[i + 3])
                if den == 0:
                    return None
                val = val * float(ts[i + 1]) / den
                i += 4
                continue
            if re.fullmatch(r"\d+", ts[i + 2]):
                den = float(ts[i + 2])
                if den == 0:
                    return None
                val = val * float(ts[i + 1]) / den
                i += 3
                continue
        m = re.match(r"^×(\d+(?:\.\d+)?)/(\d+(?:\.\d+)?)$", t)
        if m:
            den = float(m.group(2))
            if den == 0:
                return None
            val = val * float(m.group(1)) / den
            i += 1
            continue
        m = re.match(r"^([+-]?)\$([\d,.]+)$", t)
        if m:
            v = float(m.group(2).replace(",", ""))
            val = val + v if m.group(1) != "-" else val - v
            i += 1; continue
        m = re.match(r"^([+-])(\d+(?:\.\d+)?)%$", t)
        if m:
            p = float(m.group(2)) / 100
            val = val * (1 + p if m.group(1) == "+" else 1 - p)
            i += 1; continue
        m = re.match(r"^×(\d+(?:\.\d+)?)$", t)
        if m:
            val = val * float(m.group(1)); i += 1; continue
        return None
    return val

def play(max_rounds=80, verbose=True):
    """Play one session. Returns final tracked money."""
    money = read_money()
    if money is None:
        print("cannot read starting money; aborting instead of playing blind")
        return None
    if verbose:
        print("start money:", money, flush=True)
    rounds = 0
    while rounds < max_rounds:
        els, src = read()
        opts = options(els)
        if len(opts) < 2:
            break
        outs = [outcome(ts, money) for _, ts in opts]
        if any(o is None for o in outs):
            print("UNKNOWN OPTION:", [ts for _, ts in opts], "money", money)
            return money
        pick = max(range(len(outs)), key=lambda i: outs[i])
        if verbose:
            print("money %.2f | %s => pick %s"
                  % (money, " | ".join("%s -> %.2f" % (opts[i][1], outs[i]) for i in range(len(opts))),
                     opts[pick][1]), flush=True)
        call("tap", {"x": opts[pick][0]["cx"], "y": opts[pick][0]["cy"], "settle": False})
        money = outs[pick]
        rounds += 1
        time.sleep(0.4)
    return money

if __name__ == "__main__":
    m = play()
    print("tracked final money:", m)
