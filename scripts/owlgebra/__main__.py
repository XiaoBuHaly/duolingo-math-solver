#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""python3 -m owlgebra [one | run N | show | types]"""
import sys


def main():
    from . import one_step, run, read
    from .registry import types
    from duo import summary

    cmd = sys.argv[1] if len(sys.argv) > 1 else "one"
    if cmd == "one":
        one_step()
    elif cmd == "run":
        from .state import drive
        drive(int(sys.argv[2]) if len(sys.argv) > 2 else 20)
    elif cmd == "show":
        els, src = read()
        print(summary(src))
    elif cmd == "types":
        for kws, name, topic in types():
            print("[%s] %s: %s" % (topic, name, ", ".join(k if isinstance(k, str) else "<lambda>" for k in kws)))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
