#!/usr/bin/env python3
"""Helper for iCTRL calls via the ictrl CLI."""
import os, json, subprocess, sys, re

ICTRL_SH = os.environ.get("ICTRL_SH", "/root/.ictrl/bin/ictrl.sh")
ICTRL = "sh " + ICTRL_SH

# 只有读类方法可以在 RPC 失败后回退 CLI 重试（非幂等操作可能已在服务端执行）
_READ_ONLY = {"page_source", "screenshot", "logs", "device_info"}

_RPC = [None]

def _get_rpc():
    if _RPC[0] is None:
        try:
            import fastrpc
            _RPC[0] = fastrpc.FastRPC()
        except Exception:
            _RPC[0] = None
            return None
    return _RPC[0]

def call(method, params=None, timeout=60):
    # fast path: in-process persistent client (~0.2s/page_source vs ~0.75s CLI)
    rpc = _get_rpc()
    if rpc:
        try:
            return rpc.call(method, params or {}, timeout=timeout)
        except Exception:
            try:
                if rpc.conn: rpc.conn.close()
            except Exception:
                pass
            _RPC[0] = None
            # 请求可能已到达服务端并执行；非只读操作不要再经 CLI 执行一遍
            if method not in _READ_ONLY:
                raise
    # fallback: CLI
    cmd = ["sh", ICTRL_SH, "call", method]
    if params is not None:
        cmd.append(json.dumps(params, ensure_ascii=False))
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if out.returncode != 0:
        raise RuntimeError("ictrl CLI %s failed (exit %s): %s" %
                           (method, out.returncode, (out.stderr or out.stdout).strip()[:300]))
    txt = out.stdout.strip()
    try:
        d = json.loads(txt)
    except Exception:
        return {"raw": txt, "err": out.stderr}
    return d

def result_of(d):
    return d.get("result", d)

def page_source(visible=True, max_children=200):
    d = call("page_source", {"visible_only": visible, "max_children": max_children})
    r = d.get("result", {})
    return r

ELEM_RE = re.compile(r"^\s*(?P<type>[A-Za-z]+)(?:,\s*label:\s*'(?P<label>(?:[^'\\]|\\.)*)')?(?:,\s*value:\s*'(?P<value>(?:[^'\\]|\\.)*)')?(?:,\s*id:\s*'(?P<id>(?:[^'\\]|\\.)*)')?,\s*\{\{(?P<x>-?\d+),\s*(?P<y>-?\d+)\},\s*\{(?P<w>\d+),\s*(?P<h>\d+)\}\}\s*$")
_ESC_RE = re.compile(r"\\(['\"\\])")


def _unescape(s):
    return _ESC_RE.sub(r"\1", s) if s else ""


def parse(src):
    out = []
    for line in src.splitlines():
        m = ELEM_RE.match(line)
        if m:
            g = m.groupdict()
            out.append({
                "type": g["type"],
                "label": _unescape(g["label"]),
                "value": _unescape(g["value"]),
                "id": _unescape(g["id"]),
                "x": int(g["x"]), "y": int(g["y"]),
                "w": int(g["w"]), "h": int(g["h"]),
                "cx": int(g["x"]) + int(g["w"]) // 2,
                "cy": int(g["y"]) + int(g["h"]) // 2,
            })
    return out

def summary(src):
    els = parse(src)
    lines = []
    for e in els:
        if e["type"] in ("Other", "Window", "Application", "Toolbar"):
            continue
        lab = e["label"].replace("\u200e", "").strip()
        extra = ""
        if e["id"]:
            extra += f" id={e['id']}"
        if e["value"]:
            extra += f" val={e['value']}"
        lines.append(f"{e['type']} [{e['cx']},{e['cy']}] ({e['x']},{e['y']},{e['w']}x{e['h']}) {lab!r}{extra}")
    return "\n".join(lines)

if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "ps"
    if cmd == "ps":
        r = page_source()
        print(summary(r.get("source", "")))
    elif cmd == "tap":
        x, y = int(sys.argv[2]), int(sys.argv[3])
        d = call("tap", {"x": x, "y": y})
        r = d.get("result", d)
        print(json.dumps({k: r.get(k) for k in ("message", "hit", "hit_warning")}, ensure_ascii=False))
        print("settle:", r.get("settle"))
        if r.get("settle", {}).get("stable"):
            src = page_source().get("source", "")
            print(summary(src))
    elif cmd == "shot":
        d = call("screenshot", {"scale": 1})
        r = d.get("result", {})
        import base64
        data = r.get("data") or r.get("image")
        path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "shot.jpg")
        open(path, "wb").write(base64.b64decode(data))
        print("saved", path)
