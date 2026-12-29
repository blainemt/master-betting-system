"""Register every scored comparison of an overnight round in the shared look ledger."""
import sys, os, pandas as pd, math
sys.path.insert(0, '/workspace/master-betting/research/model_continuous'); import look_ledger as L
def reg(sample, rnd, csv, name_col='test', est='hit_minus_ask', lo='lo', hi='hi', n='n'):
    d = pd.read_csv(csv); k = 0
    for r in d.itertuples():
        e, a, b = getattr(r, est), getattr(r, lo), getattr(r, hi)
        ok = all(isinstance(x, float) and math.isfinite(x) for x in (e, a, b)) and a < e < b
        L.register_look(sample, rnd, str(getattr(r, name_col)), e if ok else None, [a, b] if ok else None, int(getattr(r, n)) if not pd.isna(getattr(r, n)) else None); k += 1
    return k
if __name__ == '__main__':
    print(reg(*sys.argv[1:4]))
