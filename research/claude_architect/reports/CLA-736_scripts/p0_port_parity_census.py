"""CLA-736 P0: full parity census of the CLA-710 Python port against its jq outputs.

The CLA-710 unittest stops at the first mismatch. This counts every mismatch, by field,
for the original port and for the patched copy (cla736_ump_block_fixed.py).
Run: python3 research/claude_architect/reports/CLA-736_scripts/p0_port_parity_census.py
"""
import collections
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "CLA-710_scripts")


def load_mod(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def load(name):
    with open(os.path.join(SRC, name)) as f:
        return json.load(f)


def norm(v):
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, float) and v.is_integer():
        return int(v)
    if isinstance(v, list):
        return [norm(x) for x in v]
    if isinstance(v, dict):
        return {k: norm(x) for k, x in v.items()}
    return v


CASES = [("fixture_bundle.json", "fixture_out.json"),
         ("replay_20260925_bundle_backfill.json", "replay_20260925_out_backfill.json"),
         ("replay_20260925_bundle_simclock.json", "replay_20260925_out_simclock.json")]


def census(mod):
    out = {}
    for src, ref in CASES:
        py, jq = norm(mod.build(load(src))), norm(load(ref))
        bad = collections.Counter()
        n_fields = 0
        for a, b in zip(py["legs"], jq["legs"]):
            for k in b:
                n_fields += 1
                if a.get(k) != b[k]:
                    bad[k] += 1
        out[src] = {"legs": len(jq["legs"]), "fields_checked": n_fields,
                    "mismatch_by_field": dict(bad),
                    "tickets_equal": py["tickets"] == jq["tickets"]}
    return out


if __name__ == "__main__":
    orig = load_mod(os.path.join(SRC, "cla710_ump_block.py"), "orig")
    fixed = load_mod(os.path.join(HERE, "cla736_ump_block_fixed.py"), "fixed")
    res = {"original_port": census(orig), "patched_port": census(fixed)}
    with open(os.path.join(HERE, "out_p0_port_parity.json"), "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res, indent=1))
