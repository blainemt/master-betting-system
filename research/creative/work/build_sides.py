"""One row per (rung, side) with price, outcome, main-line reference, distance, model/baseline leans."""
import pandas as pd, numpy as np, re, unicodedata, sqlite3
def norm(s):
    if s is None or (isinstance(s,float) and np.isnan(s)): return ''
    s=unicodedata.normalize('NFKD', str(s)).encode('ascii','ignore').decode().lower()
    s=re.sub(r'[^a-z ]','',s); s=re.sub(r'\b(jr|sr|ii|iii|iv)\b','',s); return ' '.join(s.split())
G=pd.read_parquet('research/creative/work/rungs_graded_raw.parquet')
G=G[G.status=='ok'].copy()
G['grp']=np.where(G.mtype.str.startswith('prop'), G.series+'|'+G.event_id+'|'+G.pn,
          np.where(G.mtype=='spread', G.series+'|'+G.event_id+'|'+G.team.fillna(''), G.series+'|'+G.event_id))
G['yes_mid']=(G.yes_bid+G.yes_ask)/2
# main rung: yes_mid closest to 0.5
G['d50']=(G.yes_mid-0.5).abs()
main=G.sort_values(['d50','k']).groupby('grp').head(1)[['grp','k','yes_mid','ticker']].rename(columns={'k':'k_main','yes_mid':'main_yes_mid','ticker':'main_ticker'})
G=G.merge(main,on='grp',how='left')
G['n_rungs']=G.groupby('grp').k.transform('size')
S=[]
for side in ('yes','no'):
    s=G.copy(); s['side']=side
    s['price']=s.yes_ask if side=='yes' else s.no_ask
    s['bid']=s.yes_bid if side=='yes' else s.no_bid
    s['win']=s.yes_win if side=='yes' else ~s.yes_win.astype(bool)
    # direction: yes = over/high outcome; no = under
    s['dir']=np.where(side=='yes','over','under')
    # shape
    s['shape']=np.where(s.k< s.k_main, 'low', np.where(s.k>s.k_main,'high','main'))
    s['dist_rungs']=np.nan
    S.append(s)
S=pd.concat(S,ignore_index=True)
# rung index distance
S['rank_k']=S.groupby('grp').k.rank(method='dense')
mk=S.drop_duplicates('grp').set_index('grp')
S['main_rank']=S.grp.map(S[S.k==S.k_main].groupby('grp').rank_k.first())
S['dist_rungs']=S.rank_k-S.main_rank
S['rel_dist']=(S.k-S.k_main)
S.to_parquet('research/creative/work/sides_base.parquet')
print(len(S), S.grp.nunique())
print(S.groupby(['league','mtype']).grp.nunique())
print(S.drop_duplicates('grp').main_yes_mid.describe())
