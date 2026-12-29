#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Persistent in-process iCTRL RPC client (same v1 envelope, HMAC-SHA256 only).

Reuses one HTTP keep-alive connection and does the envelope in-process,
avoiding the per-call CLI process spawn + whoami round trip.
"""
import json, os, time, secrets, base64, hmac, hashlib, http.client

STORE = os.path.expanduser("~/.ictrl/token.json")
LABEL_MAC = b"ictrl-v1|mac"
LABEL_ENC_REQ = b"ictrl-v1|enc-req"
LABEL_ENC_RESP = b"ictrl-v1|enc-resp"

# 只有读类方法可以安全重发（重试/换连接不会改变设备状态）
IDEMPOTENT = {"page_source", "screenshot", "logs", "device_info"}

def _hmac(key, data):
    return hmac.new(key, data, hashlib.sha256).digest()

def _keystream_xor(key, nonce, data):
    block = key.ljust(64, b"\0") if len(key) <= 64 else hashlib.sha256(key).digest().ljust(64, b"\0")
    inner = hashlib.sha256(bytes(b ^ 0x36 for b in block))
    outer = hashlib.sha256(bytes(b ^ 0x5C for b in block))
    out = bytearray()
    counter = 0
    while len(out) < len(data):
        i = inner.copy()
        i.update(nonce + counter.to_bytes(4, "big"))
        o = outer.copy()
        o.update(i.digest())
        out += o.digest()
        counter += 1
    n = len(data)
    if n == 0:
        return b""
    return (int.from_bytes(data, "big") ^ int.from_bytes(bytes(out[:n]), "big")).to_bytes(n, "big")

class FastRPC:
    def __init__(self, host="127.0.0.1", port=8200):
        self.host = host; self.port = port
        d = json.load(open(STORE))
        rec = None
        for k, v in d.items():
            if isinstance(v, dict) and "key" in v and "tok" in v:
                rec = v; break
        if rec is None:
            raise RuntimeError("no token record")
        self.key = bytes.fromhex(rec["key"])
        self.tok = rec["tok"]
        self.conn = None
        self.rid = 0

    def _get_conn(self, timeout=None):
        timeout = 60.0 if timeout is None else float(timeout)
        if self.conn is None:
            self.conn = http.client.HTTPConnection(self.host, self.port, timeout=timeout)
        else:
            self.conn.timeout = timeout
            try:
                if self.conn.sock is not None:
                    self.conn.sock.settimeout(timeout)
            except Exception:
                pass
        return self.conn

    def _reset(self):
        try:
            if self.conn: self.conn.close()
        except Exception:
            pass
        self.conn = None

    def call(self, method, params=None, timeout=60.0):
        self.rid += 1
        body = json.dumps({"jsonrpc": "2.0", "method": method, "params": params or {}, "id": self.rid}).encode()
        nonce = secrets.token_bytes(16)
        ts = int(time.time())
        k_enc = _hmac(self.key, LABEL_ENC_REQ + nonce)
        k_mac = _hmac(self.key, LABEL_MAC + nonce)
        ct = _keystream_xor(k_enc, nonce, body)
        signed = b"v1" + bytes.fromhex(self.tok) + ts.to_bytes(8, "big") + nonce + ct
        tag = _hmac(k_mac, signed)
        payload = json.dumps({"v": 1, "tok": self.tok, "ts": ts, "nonce": nonce.hex(),
                              "ct": base64.b64encode(ct).decode(), "tag": tag.hex()}).encode()
        idem = method in IDEMPOTENT
        # 非幂等操作（tap/drag/type…）不复用旧连接、不重试：请求可能已被服务端执行，
        # 重发会把同一个动作做两次（旧连接也可能早已被服务端关掉）。
        if not idem:
            self._reset()
        status = None; data = b""
        attempts = 2 if idem else 1
        for attempt in range(attempts):
            try:
                c = self._get_conn(timeout)
                c.request("POST", "/rpc", body=payload,
                          headers={"Content-Type": "application/json", "Connection": "keep-alive"})
                r = c.getresponse()
                data = r.read()
                status = r.status
                break
            except Exception:
                self._reset()
                if attempt == attempts - 1:
                    raise
        if status != 200:
            raise RuntimeError("rpc %s: %s" % (status, data[:200]))
        resp = json.loads(data)
        resp_ct = base64.b64decode(resp["ct"])
        expect = _hmac(k_mac, b"resp" + nonce + resp_ct)
        if not hmac.compare_digest(expect, bytes.fromhex(resp["tag"])):
            raise RuntimeError("response MAC mismatch")
        k_enc_resp = _hmac(self.key, LABEL_ENC_RESP + nonce)
        return json.loads(_keystream_xor(k_enc_resp, nonce, resp_ct))

if __name__ == "__main__":
    import sys
    rpc = FastRPC()
    t0 = time.time()
    for i in range(3):
        out = rpc.call("page_source", {"visible_only": True, "max_children": 100})
    print("FastRPC page_source avg:", round((time.time() - t0) / 3, 3), "s")
    print("keys:", list(out.keys())[:8])
