#!/usr/bin/env python3
"""Print the walk-forward summary as a compact table (reads wf_summary.json beside this file)."""
import json
import os

here = os.path.dirname(os.path.abspath(__file__))
S = json.load(open(os.path.join(here, "wf_summary.json")))
print("sport mkt class q | n dates | hit | mean F V1 V2 V3 | dB V3-F (se) | dB V2-V1 (se) | dB V3-V1 (se)")
for c in S["cells"]:
    def f(a, b):
        m, se = c[f"dBrier_{a}_vs_{b}"], c[f"se_{a}_vs_{b}"]
        return f"{m*1e4:+.2f}({(se or 0)*1e4:.2f})"
    print(f"{c['sport']:5} {c['market']:6} {c['leg_class']:7} {c['q']:.2f} | {c['n']:5} {c['n_dates']:4} | {c['hit']*100:5.1f} | "
          f"{c['mean_pF']*100:5.1f} {c['mean_pV1']*100:5.1f} {c['mean_pV2']*100:5.1f} {c['mean_pV3']*100:5.1f} | "
          f"{f('pV3','pF')} | {f('pV2','pV1')} | {f('pV3','pV1')}")
