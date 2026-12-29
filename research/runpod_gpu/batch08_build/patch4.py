p='run_gpu_batch08.py'
s=open(p).read()
old='''    if len(a) >= min_n:
        return float(np.quantile(a, 1 - frac)), "earlier_same_slice", int(len(a))
    ref = np.asarray(prev_ref, float); ref = ref[np.isfinite(ref)]
    if len(ref) >= min_n:
        q = float(np.quantile(ref, 1 - frac))
        return q, "earlier_highprob_reference_ask_ge_0.80", int(len(ref))
    if len(a) >= 10:
        return float(np.quantile(a, 1 - frac)), "earlier_same_slice_small", int(len(a))
    return np.nan, "none", 0'''
new='''    if len(a) >= 10:
        return float(np.quantile(a, 1 - frac)), ("earlier_same_slice" if len(a) >= min_n else "earlier_same_slice_small"), int(len(a))
    ref = np.asarray(prev_ref, float); ref = ref[np.isfinite(ref)]
    if len(ref) >= min_n:
        return float(np.quantile(ref, 1 - frac)), "earlier_highprob_reference_ask_ge_0.80", int(len(ref))
    return np.nan, "none", 0'''
assert old in s; s=s.replace(old,new,1)
s=s.replace("if earlier slice < 50 scored legs, threshold = (1-frac) quantile of earlier OOS main-sport legs with ask>=0.80 (source logged per fold)", "if earlier slice has < 10 scored legs, threshold = (1-frac) quantile of earlier OOS main-sport legs with ask>=0.80 (source logged per fold); actual fraction flagged is always reported")
open(p,'w').write(s)
print('patched')
