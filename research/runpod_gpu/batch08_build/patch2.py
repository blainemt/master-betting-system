p='run_gpu_batch08.py'
s=open(p).read()
old='''            prev_ref = prot_oos[(prot_oos["fold_order"] < fo) & prot_oos["sport"].isin(MAIN) & (prot_oos["ask"] >= 0.80)]'''
new='''            prev_ref = oos_all[(oos_all["fold_order"] < fo) & oos_all["sport"].isin(MAIN) & (oos_all["ask"] >= 0.80)]'''
assert old in s; s=s.replace(old,new,1)
old='''def strategy_eval(prot_oos):'''
new='''def strategy_eval(prot_oos, oos_all):'''
assert old in s; s=s.replace(old,new,1)
old='''    stage3 = strategy_eval(prot_oos)'''
new='''    stage3 = strategy_eval(prot_oos, oos.drop_duplicates("leg_key"))'''
assert old in s; s=s.replace(old,new,1)
old='''            thr = within_slice_threshold(prot_oos[(prot_oos["fold_order"] < fo) & prot_oos["sport"].isin(MAIN)]["p_ens_bust"].values, 0.20)'''
new='''            ref_prev = oos[(oos["fold_order"] < fo) & oos["sport"].isin(MAIN) & (oos["ask"] >= 0.80)]["p_ens_bust"].values
            thr = slice_threshold(prot_oos[(prot_oos["fold_order"] < fo) & prot_oos["sport"].isin(MAIN)]["p_ens_bust"].values, ref_prev, 0.20)[0]'''
assert old in s; s=s.replace(old,new,1)
old='''    thr_fwd = within_slice_threshold(main_prev_fwd, 0.20)'''
new='''    ref_fwd = oos[(oos["kind"] == "wf") & oos["sport"].isin(MAIN) & (oos["ask"] >= 0.80)]["p_ens_bust"].values
    thr_fwd = slice_threshold(main_prev_fwd, ref_fwd, 0.20)[0]'''
assert old in s; s=s.replace(old,new,1)
open(p,'w').write(s)
print('patched')
