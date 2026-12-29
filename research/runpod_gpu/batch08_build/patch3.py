p='run_gpu_batch08.py'
s=open(p).read()
old='''        pct = float((ref < q).mean())
        if len(a) >= 10:
            return float(np.quantile(a, pct)), "earlier_slice_rank_mapped_from_highprob_reference", int(len(a))
        return q, "earlier_highprob_reference", int(len(ref))'''
new='''        return q, "earlier_highprob_reference_ask_ge_0.80", int(len(ref))'''
assert old in s; s=s.replace(old,new,1)
s=s.replace("rank quantile of earlier OOS main-sport legs with ask>=0.80 mapped onto earlier slice scores (source logged per fold)", "threshold = (1-frac) quantile of earlier OOS main-sport legs with ask>=0.80 (source logged per fold)")
open(p,'w').write(s)
print('patched')
