#!/usr/bin/env python3
"""Compare the existing frozen integration function on fictional inputs only."""
import importlib.util
import json
import sys
sys.dont_write_bytecode = True
from pathlib import Path
import numpy as np

path = Path(__file__).resolve().parents[1] / '..' / 'large_parlay_joint_2026-12-01' / 'lpj.py'
spec = importlib.util.spec_from_file_location('frozen_lpj', path)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def calculate(n, ps, signs, games, rho, cross):
    mod.NODES = n
    mod.FX, mod.FW = np.polynomial.hermite_e.hermegauss(n)
    mod.FW = mod.FW / mod.FW.sum()
    return mod.joint(np.array(ps), np.array(signs), np.array(games), np.repeat(rho, len(ps)), cross)

cases = [
    ('16 same game, rho .10, p .70', [0.7]*16, [1]*16, [0]*16, .10, 0),
    ('16 same game, rho .60, p .70', [0.7]*16, [1]*16, [0]*16, .60, 0),
    ('40 same game, rho .60, p .55', [0.55]*40, [1]*40, [0]*40, .60, 0),
    ('16 mixed sides in 4 games', [0.7]*16, [1,-1]*8, [i//4 for i in range(16)], .235, .005),
    ('10 cross-game, rho .02', [0.7]*10, [1]*10, list(range(10)), .04, .02),
]
out=[]
for label, p, s, g, rg, rx in cases:
    vals = {str(n): calculate(n,p,s,g,rg,rx) for n in (24,48,96)}
    assert all(np.isfinite(v) and 0 < v < 1 for v in vals.values())
    out.append({'case': label, 'q': vals, 'relative_24_vs_96': vals['24']/vals['96']-1, 'relative_48_vs_96': vals['48']/vals['96']-1})
assert abs(out[1]['relative_48_vs_96']) < abs(out[1]['relative_24_vs_96'])
print(json.dumps(out, indent=2))
