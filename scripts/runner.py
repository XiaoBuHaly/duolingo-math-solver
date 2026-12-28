#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Robust driver: runs drive_step in a loop, auto-recovers iCTRL on timeouts."""
import os, sys, time, subprocess, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from owlgebra import drive_step

ICTRL = ["sh", "/root/.ictrl/bin/ictrl.sh"]
DUO = "com.duolingo.DuolingoMobile"

def schema_ok(timeout=2):
    try:
        r = urllib.request.urlopen("http://127.0.0.1:8200/schema", timeout=timeout)
        return r.status == 200
    except Exception:
        return False

def recover():
    print("[recover] stopping server ...", flush=True)
    try:
        subprocess.run(ICTRL + ["call", "config", '{"stop_server":true}'], timeout=6, capture_output=True)
    except Exception as e:
        print("  stop exc", repr(e))
    for i in range(16):
        if not schema_ok(1):
            break
        time.sleep(0.5)
    print("  down:", not schema_ok(1), flush=True)
    for attempt in range(5):
        try:
            subprocess.run(["apple-open", "ictrl://"], capture_output=True, timeout=10)
        except Exception as e:
            print("  open exc", repr(e))
        for i in range(24):
            if schema_ok(1):
                break
            time.sleep(0.5)
        if schema_ok(1):
            break
    up = schema_ok(2)
    print("  up:", up, flush=True)
    if up:
        try:
            subprocess.run(ICTRL + ["call", "device_info"], timeout=30, capture_output=True)
        except Exception:
            pass
        try:
            subprocess.run(ICTRL + ["call", "launch_app", '{"bundle_id":"%s"}' % DUO], timeout=30, capture_output=True)
        except Exception:
            pass
        time.sleep(0.5)
    return up

def main(max_steps=200):
    i = 0
    rec = 0
    while i < max_steps:
        print("=== step", i, flush=True)
        try:
            st = drive_step()
        except (subprocess.TimeoutExpired, TimeoutError, ConnectionError) as ex:
            print("TIMEOUT:", ex.cmd, flush=True)
            rec += 1
            if rec > 3:
                print("too many recoveries"); break
            if not recover():
                print("recover failed"); break
            continue
        except Exception as ex:
            print("EXC:", repr(ex), flush=True)
            break
        print(" ->", st, flush=True)
        if st in ("unknown", "failed"):
            # maybe a transient/animating screen: re-read a few times
            recovered_step = False
            for k in range(5):
                time.sleep(0.9)
                try:
                    st2 = drive_step()
                    print(" -> retry:", st2, flush=True)
                    if st2 not in ("unknown", "failed"):
                        recovered_step = True
                        break
                except (subprocess.TimeoutExpired, TimeoutError, ConnectionError):
                    if recover():
                        recovered_step = True
                        break
            if recovered_step:
                i += 1
                continue
            break
        if st not in ("continue", "continue(generic)"):
            pass
        i += 1
    print("DONE steps=", i)

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    main(n)
