#!/usr/bin/env python3
"""CLA-301: execute the CLA-265 Python port exactly as it was written.

The CLA-265 worker could not run python3. This runner loads the two files
by path (nothing is copied or edited, run with -B so no bytecode is written
into the CLA-265 folder), runs its selftest and its unittest suite, and
prints a JSON summary.

    python3 -B -I run_cla265_port_asis.py
"""
import importlib.util
import io
import json
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "CLA-265_scripts")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def main():
    m = load("rfq_multiplier_shadow", os.path.join(SRC, "rfq_multiplier_shadow.py"))
    buf = io.StringIO()
    old = sys.stdout
    sys.stdout = buf
    try:
        ok = m.selftest(os.path.join(SRC, "tests"))
    finally:
        sys.stdout = old
    selftest_out = json.loads(buf.getvalue().strip().splitlines()[-1])

    t = load("test_rfq_multiplier_shadow", os.path.join(SRC, "test_rfq_multiplier_shadow.py"))
    suite = unittest.defaultTestLoader.loadTestsFromModule(t)
    stream = io.StringIO()
    res = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    out = {
        "selftest_ok": ok, "selftest": selftest_out,
        "tests_run": res.testsRun,
        "failures": [str(f[0]) for f in res.failures],
        "errors": [str(e[0]) for e in res.errors],
        "detail": [(str(f[0]), f[1].strip().splitlines()[-1]) for f in res.failures + res.errors],
    }
    print(json.dumps(out, indent=1))
    return 0 if ok and res.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
