# scout322: confound check of #321 (CBB conference-newcomer totals over). Compare newcomer games with incumbent-only games
# in the SAME conference-season, and split games 7+ into regular season vs conference tournament (neutral / March). read-only, exploratory.
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['home_spread','total']).sort_values('priority').drop_duplicates('game_id')
g=pd.read_parquet('data/cbb/games.parquet'); g=g[g.final==True]
tc=pd.concat([g[['season','home_id','home_conference']].set_axis(['season','team','conf'],axis=1),g[['season','away_id','away_conference']].set_axis(['season','team','conf'],axis=1)]).dropna()
tc=tc.groupby(['season','team']).conf.agg(lambda s:s.mode().iloc[0]).reset_index()
prev=tc.assign(season=tc.season+1).rename(columns={'conf':'prev_conf'})
tc=tc.merge(prev,on=['season','team'],how='left'); new=set(zip(*tc[tc.prev_conf.notna()&(tc.prev_conf!=tc.conf)][['season','team']].values.T))
d=g.merge(cl[['game_id','home_spread','total']],on='game_id')
d=d[d.home_conference.notna()&(d.home_conference==d.away_conference)&d.season.isin([2024,2025,2026])].copy()
d['t']=pd.to_datetime(d.start_utc,utc=True); d=d.sort_values('t')
d['anynew']=[(s,h) in new or (s,a) in new for s,h,a in zip(d.season,d.home_id,d.away_id)]
d['tr']=d.home_score+d.away_score-d.total
# conference game index (min over the two teams)
k={}; ks=[]
for s,h,a in zip(d.season,d.home_id,d.away_id):
    k[(s,h)]=k.get((s,h),0)+1; k[(s,a)]=k.get((s,a),0)+1; ks.append(min(k[(s,h)],k[(s,a)]))
d['k']=ks; d['mo']=d.t.dt.tz_convert('US/Eastern').dt.month
d['tourney']=(d.neutral.fillna(False).astype(bool))&(d.mo==3)
d['cs']=d.season.astype(str)+'/'+d.home_conference.astype(str)
mix=d.groupby('cs').anynew.agg(['sum','size']); mixed=mix[(mix['sum']>=15)&(mix['size']-mix['sum']>=15)].index
P('conference-seasons with newcomers (>=15 games each side):',len(mixed))
def gap(x,lbl):
    x=x[x.cs.isin(mixed)]
    if x.anynew.sum()<40: P(f'    {lbl:42s} too few'); return
    per=x.groupby(['cs','anynew']).tr.agg(['mean','size']).unstack()
    per=per.dropna(); w=per[('size',True)]
    gp=((per[('mean',True)]-per[('mean',False)])*w).sum()/w.sum()
    a=x[x.anynew]; se=a.tr.std()/np.sqrt(len(a))
    P(f'    {lbl:42s} within-conf-season gap {gp:+.2f} pts (newcomer-game se ~{se:.2f}, n new {len(a)}, n old {int((~x.anynew).sum())}, conf-seasons {len(per)})')
P('== within same conference-season (removes conference/season level)')
gap(d,'all conference games'); gap(d[d.k<=6],'conf games 1-6'); gap(d[(d.k>6)&~d.tourney],'conf games 7+, regular season'); gap(d[d.tourney],'conference tournament (neutral, March)')
P('== per conference-season gaps (all games)')
for cs in mixed:
    x=d[d.cs==cs]; a=x[x.anynew]; b=x[~x.anynew]
    P(f'    {cs:12s} newcomers-games {a.tr.mean():+5.2f} (n={len(a)}) others {b.tr.mean():+5.2f} (n={len(b)}) gap {a.tr.mean()-b.tr.mean():+5.2f}')
P('== raw (#321-style) for reference: games 7+ regular vs tourney')
for lbl,m in (('7+ regular',(d.k>6)&~d.tourney),('tourney',d.tourney)):
    a=d[m&d.anynew]; b=d[m&~d.anynew]; P(f'    {lbl}: newcomer {a.tr.mean():+.2f} (n={len(a)}) others {b.tr.mean():+.2f} (n={len(b)})')
open('research/web_scout/scout322_cbb_newcomer_confound.out.txt','w').write('\n'.join(out)+'\n')
