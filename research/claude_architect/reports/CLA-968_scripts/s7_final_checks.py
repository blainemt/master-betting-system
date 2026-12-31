"""CLA-968 final consistency checks: ledger totals, flag checksum, and a search of the
saved outputs for the check values quoted in README.md and the report. Read-only."""
import hashlib
import json
import os

D = os.path.dirname(os.path.abspath(__file__)) + "/"


def walk(o, p=""):
    if isinstance(o, dict):
        for k, v in o.items():
            yield from walk(v, p + "/" + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o):
            yield from walk(v, p + "/" + str(i))
    elif isinstance(o, (int, float)) and not isinstance(o, bool):
        yield p, o


looks = promoted = rows = 0
zmax = {}
for line in open(D + "multiple_testing_ledger.jsonl"):
    line = line.strip()
    if not line:
        continue
    r = json.loads(line)
    label = str(r.get("family", r.get("test", rows)))
    if label.strip().upper().startswith("TOTAL"):
        print("ledger TOTAL row says looks", r.get("looks"), "promoted", r.get("promoted"))
        continue
    rows += 1
    looks += int(r.get("looks", 0))
    promoted += int(r.get("promoted", 0))
    zmax[label[:50]] = r.get("best_abs_z")
print("ledger rows", rows, "looks", looks, "promoted", promoted)
for k, v in zmax.items():
    print("  ", k, v)

h = hashlib.md5()
with open(D + "wf968_flags.jsonl", "rb") as f:
    for chunk in iter(lambda: f.read(1 << 20), b""):
        h.update(chunk)
print("wf968_flags md5", h.hexdigest())

TARGETS = [
    ("o3_agreement_edge.json", [2.59, -0.017, 0.061]),
    ("o2b_gate_detail.json", [-0.64, -1.34, -1.06]),
    ("o6_top16_shortfall.json", [-0.138, 0.166, -0.098, 0.052]),
    ("o5_nhl_pull_mainline.json", [3.5, 0.215]),
]
for fn, ts in TARGETS:
    seen = {t: 0 for t in ts}
    shown = 0
    for p, v in walk(json.load(open(D + fn))):
        for t in ts:
            tol = 0.0051 if abs(t) < 3 else 0.051
            if abs(v - t) < tol or abs(v * 100 - t) < tol:
                seen[t] += 1
                if seen[t] <= 2 and shown < 14:
                    print(fn, t, "->", p[-90:], round(v, 5))
                    shown += 1
    print(fn, "match counts", seen)

sealed = json.load(open(D + "sealed_forward_tests_dec27_on.json"))
tests = sealed.get("tests", sealed) if isinstance(sealed, dict) else sealed
print("sealed tests", len(tests))
print("frozen cells", len(json.load(open(D + "frozen_cell_flags_dec26.json")).get("cells", [])))
