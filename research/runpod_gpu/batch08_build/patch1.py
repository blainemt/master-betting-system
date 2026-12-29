p='run_gpu_batch08.py'
s=open(p).read()
assert s.count('ratio *= r.ask; n_changed += 1')==2
s=s.replace('ratio *= r.ask; n_changed += 1','ratio /= r.ask; n_changed += 1  # dropping a leg lowers the payout multiple, raising cost')
old='''def strategy_eval(prot_oos):'''
new='''def slice_threshold(prev_slice, prev_ref, frac, min_n=50):
    """Within-slice threshold from strictly earlier OOS scores. If the earlier slice has < min_n scored legs,
    use the rank quantile of earlier OOS main-sport high-probability legs (ask >= 0.80) mapped onto the earlier
    slice score distribution when available."""
    a = np.asarray(prev_slice, float); a = a[np.isfinite(a)]
    if len(a) >= min_n:
        return float(np.quantile(a, 1 - frac)), "earlier_same_slice", int(len(a))
    ref = np.asarray(prev_ref, float); ref = ref[np.isfinite(ref)]
    if len(ref) >= min_n:
        q = float(np.quantile(ref, 1 - frac))
        pct = float((ref < q).mean())
        if len(a) >= 10:
            return float(np.quantile(a, pct)), "earlier_slice_rank_mapped_from_highprob_reference", int(len(a))
        return q, "earlier_highprob_reference", int(len(ref))
    if len(a) >= 10:
        return float(np.quantile(a, 1 - frac)), "earlier_same_slice_small", int(len(a))
    return np.nan, "none", 0

def strategy_eval(prot_oos):'''
assert old in s; s=s.replace(old,new,1)
old='''            prev = sl[sl["fold_order"] < fo]
'''
new='''            prev = sl[sl["fold_order"] < fo]
            prev_ref = prot_oos[(prot_oos["fold_order"] < fo) & prot_oos["sport"].isin(MAIN) & (prot_oos["ask"] >= 0.80)]
'''
assert old in s; s=s.replace(old,new,1)
old='''                thr = within_slice_threshold(prev["p_ens_bust"].values, frac)
'''
new='''                thr, thr_src, thr_n = slice_threshold(prev["p_ens_bust"].values, prev_ref["p_ens_bust"].values, frac)
'''
assert old in s; s=s.replace(old,new,1)
old='''"n_skipped": int((~played).sum()), "threshold": thr, "rows": t})'''
new='''"n_skipped": int((~played).sum()), "threshold": thr, "threshold_source": thr_src, "threshold_n": thr_n, "rows": t})'''
assert old in s; s=s.replace(old,new,1)
old='''                      "thresholds": [p["threshold"] for p in parts]})'''
new='''                      "thresholds": [p["threshold"] for p in parts],
                      "threshold_sources": [p.get("threshold_source") for p in parts]})'''
assert old in s; s=s.replace(old,new,1)
old='''                          "wf_actual_frac_flagged": wf.get("actual_frac_flagged"),
'''
new='''                          "wf_actual_frac_flagged": wf.get("actual_frac_flagged"),
                          "forward_threshold_sources": fw.get("threshold_sources"),
'''
assert old in s; s=s.replace(old,new,1)
s=s.replace('"method": "within-slice quantile (1-frac) of ensemble bust scores from strictly earlier OOS folds, same slice"', '"method": "within-slice quantile (1-frac) of ensemble bust scores from strictly earlier OOS folds, same slice; if earlier slice < 50 scored legs, rank quantile of earlier OOS main-sport legs with ask>=0.80 mapped onto earlier slice scores (source logged per fold)"')
old='''        n_prot += 1
        flagged'''
new='''        flagged'''
assert old in s; s=s.replace(old,new,1)
old='''        is_p = r.protected == 1
'''
new='''        is_p = r.protected == 1
        if is_p and r.result != "void":
            n_prot += 1
'''
assert old in s; s=s.replace(old,new,1)
open(p,'w').write(s)
print("patched")
