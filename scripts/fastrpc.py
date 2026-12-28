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

    def _get_conn(self):
        if self.conn is None:
            self.conn = http.client.HTTPConnection(self.host, self.port, timeout=120)
        return self.conn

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
        status = None; data = b""
        for attempt in range(2):
            try:
                c = self._get_conn()
                c.request("POST", "/rpc", body=payload,
                          headers={"Content-Type": "application/json", "Connection": "keep-alive"})
                r = c.getresponse()
                data = r.read()
                status = r.status
                break
            except Exception:
                try:
                    if self.conn: self.conn.close()
                except Exception:
                    pass
                self.conn = None
                if attempt == 1:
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
