import sys, importlib.util, numpy as np, pandas as pd
spec=importlib.util.spec_from_file_location('b18','run_gpu_batch18.py'); b=importlib.util.module_from_spec(spec); spec.loader.exec_module(b)
D,info,cov=b.build_dataset('batch18_build/data')
G=D[D.graded]
print('corr mid vs hit', np.corrcoef(G.mid, G.yes_hit.astype(float))[0,1])
for k,d in G.groupby(['sport','kind']):
    print(k, len(d), 'hit', round(d.yes_hit.mean(),3), 'mid', round(d.mid.mean(),3), 'brier', round(((d.yes_hit-d.yes_ask)**2).mean(),4))
bk=G[G.p_book_yes.notna()]
for k,d in bk.groupby(['kind','book_src']):
    print(k, len(d), 'corr book-mid', round(np.corrcoef(d.p_book_yes, d.mid)[0,1],3), 'mean book', round(d.p_book_yes.mean(),3), 'mid', round(d.mid.mean(),3), 'brier book', round(((d.yes_hit-d.p_book_yes)**2).mean(),4), 'brier ask', round(((d.yes_hit-d.yes_ask)**2).mean(),4))
print(G.groupby('sport')[['is_b2b','three_in_four','four_in_six','altitude_venue']].mean())
print(G[['minutes_last_3g','minutes_last_7d','inj_out_usage','absent_last1_usage','away_streak_len','rest_diff_days']].describe().T)
# lookahead check
x=D[D.inj_snapshot_ts.notna()] if 'inj_snapshot_ts' in D else D.iloc[:0]
it=pd.to_datetime(x.inj_snapshot_ts, utc=True)
print('injury rows', len(x), 'violations inj_ts >= snap_ts', int((it >= x.snap_ts).sum()), 'violations inj_ts >= start', int((it >= x.start).sum()))
print(D.decision_rule.value_counts())
