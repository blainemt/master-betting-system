# scout323: mechanism of #321/#322 (CBB conference-newcomer over lean): pace or efficiency? For each conference game,
# expected possessions = mean of both teams' season-average possessions in their OTHER games (leave-one-out); efficiency
# = points per possession vs the same leave-one-out baseline. Compare newcomer vs incumbent-only games within conference-season. read-only, exploratory.
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['home_spread','total']).sort_values('priority').drop_duplicates('game_id')
g=pd.read_parquet('data/cbb/games.parquet'); g=g[(g.final==True)&g.possessions.notna()&(g.possessions>40)]
tc=pd.concat([g[['season','home_id','home_conference']].set_axis(['season','team','conf'],axis=1),g[['season','away_id','away_conference']].set_axis(['season','team','conf'],axis=1)]).dropna()
tc=tc.groupby(['season','team']).conf.agg(lambda s:s.mode().iloc[0]).reset_index()
prev=tc.assign(season=tc.season+1).rename(columns={'conf':'prev_conf'})
tc=tc.merge(prev,on=['season','team'],how='left'); new=set(zip(*tc[tc.prev_conf.notna()&(tc.prev_conf!=tc.conf)][['season','team']].values.T))
g=g.assign(pts=g.home_score+g.away_score, ppp=(g.home_score+g.away_score)/g.possessions)
# leave-one-out team-season means of possessions and ppp
long=pd.concat([g[['game_id','season','home_id','possessions','ppp']].rename(columns={'home_id':'team'}),g[['game_id','season','away_id','possessions','ppp']].rename(columns={'away_id':'team'})])
s=long.groupby(['season','team']).agg(ps=('possessions','sum'),qs=('ppp','sum'),n=('game_id','size')).reset_index()
long=long.merge(s,on=['season','team']); long=long[long.n>=8]
long['loo_pos']=(long.ps-long.possessions)/(long.n-1); long['loo_ppp']=(long.qs-long.ppp)/(long.n-1)
e=long.groupby('game_id').agg(exp_pos=('loo_pos','mean'),exp_ppp=('loo_ppp','mean'),k=('team','size')).reset_index(); e=e[e.k==2]
d=g.merge(e,on='game_id').merge(cl[['game_id','total']],on='game_id')
d=d[d.home_conference.notna()&(d.home_conference==d.away_conference)&d.season.isin([2024,2025,2026])].copy()
d['t']=pd.to_datetime(d.start_utc,utc=True); d=d.sort_values('t')
d['anynew']=[(s_,h) in new or (s_,a) in new for s_,h,a in zip(d.season,d.home_id,d.away_id)]
k={}; ks=[]
for s_,h,a in zip(d.season,d.home_id,d.away_id):
    k[(s_,h)]=k.get((s_,h),0)+1; k[(s_,a)]=k.get((s_,a),0)+1; ks.append(min(k[(s_,h)],k[(s_,a)]))
d['k']=ks; d['cs']=d.season.astype(str)+'/'+d.home_conference.astype(str)
d['pos_res']=d.possessions-d.exp_pos; d['ppp_res']=100*(d.ppp-d.exp_ppp); d['tot_res']=d.pts-d.total
d['close_pos']=d.total/d.exp_ppp  # possessions implied by the close at baseline efficiency
mix=d.groupby('cs').anynew.agg(['sum','size']); mixed=mix[(mix['sum']>=15)&(mix['size']-mix['sum']>=15)].index
d=d[d.cs.isin(mixed)]
P('conference-seasons:',len(mixed),'games',len(d),'newcomer games',int(d.anynew.sum()))
def gap(x,col):
    per=x.groupby(['cs','anynew'])[col].agg(['mean','size']).unstack().dropna(); w=per[('size',True)]
    return ((per[('mean',True)]-per[('mean',False)])*w).sum()/w.sum(), int(w.sum())
for lbl,m in (('all',d.k>0),('games 1-6',d.k<=6),('games 7+',d.k>6)):
    x=d[m]; P(f'== {lbl}')
    for col,u in (('tot_res','pts vs close'),('pos_res','possessions vs LOO team avg'),('ppp_res','pts per 100 poss vs LOO avg'),('pts','raw points')):
        gp,n=gap(x,col); P(f'    {u:32s} within-conf-season gap {gp:+.2f} (n new {n})')
open('research/web_scout/scout323_cbb_newcomer_pace.out.txt','w').write('\n'.join(out)+'\n')
