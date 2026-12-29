# scout320: CBB rivalry proxy test after Cox (2026, J Econ Finance, doi 10.1007/s12197-026-09786-6: CFB rivalry games ->
# lower favorite cover probability, strongest outside the Power Five). Proxy: annual non-conference series = pairs that meet
# exactly once in each of the 3 training seasons and never twice in a season (conference pairs meet twice or are in the same
# inferred conference). read-only, exploratory.
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
cl=pd.read_parquet('data/cbb/closing_lines.parquet').dropna(subset=['home_spread']).sort_values('priority').drop_duplicates('game_id')
g=pd.read_parquet('data/cbb/games.parquet')
P('games cols:',[c for c in g.columns][:40])
g=g[g.final==True]
d=g.merge(cl[['game_id','home_spread','total']],on='game_id')
d['t']=pd.to_datetime(d.start_utc,utc=True)
d['pair']=[tuple(sorted((a,b))) for a,b in zip(d.home_id,d.away_id)]
conf_cols=[c for c in g.columns if 'conf' in c.lower()]
P('conference-like cols:',conf_cols)
# inferred conference: union-find over pairs that meet 2+ times in a season (any season)
cnt=d.groupby(['season','pair']).size()
par={}
def f(x):
    par.setdefault(x,x)
    while par[x]!=x: par[x]=par[par[x]]; x=par[x]
    return x
for (s,(a,b)),n in cnt.items():
    if n>=2: par[f(a)]=f(b)
d['same_conf']=(d.home_conference.notna()&(d.home_conference==d.away_conference)).values  # use the file's conference columns (union-find over-merged via MTE/tourney rematches)
if 'conference_game' in d.columns: d['same_conf']=d['conference_game'].fillna(False).astype(bool)|d['same_conf']
seasons=sorted(d.season.unique().tolist()); P('seasons',seasons, 'n games',len(d))
train=[s for s in seasons if s<=2026]
nc=d[~d.same_conf]
per=nc[nc.season.isin(train)].groupby('pair').season.agg(['nunique','size'])
annual=set(per[(per['nunique']>=len(train))&(per['size']==per['nunique'])].index)
P('same-conference share',round(float(d.same_conf.mean()),3))
P('annual non-conference series pairs (all',len(train),'training seasons):',len(annual))
d['annual']=d.pair.isin(annual)&~d.same_conf
d['fav_resid']=np.where(d.home_spread<0,1,-1)*((d.home_score-d.away_score)+d.home_spread)
d['abs_sp']=d.home_spread.abs()
d['neutral']=d['neutral_site'].fillna(False) if 'neutral_site' in d.columns else False
d=d[d.home_spread!=0]
def rep(x,lbl):
    nz=x[x.fav_resid!=0]
    if len(x)<40: P(f'    {lbl:40s} n={len(x)} (too few)'); return
    P(f'    {lbl:40s} n={len(x):5d} |spread| {x.abs_sp.mean():5.1f} fav resid {x.fav_resid.mean():+5.2f} (se {x.fav_resid.std()/np.sqrt(len(x)):.2f}) fav covers {100*(nz.fav_resid>0).mean():5.1f}%')
for name,sm in (('train 2024-26',d.season.isin(train)),('holdout 2027 (2026-27 so far)',d.season>=2027)):
    x=d[sm]; P(f'== {name}')
    rep(x[x.annual],'annual non-con series (rivalry proxy)')
    rep(x[~x.same_conf&~x.annual],'other non-conference')
    rep(x[x.same_conf],'conference')
    # spread-matched control: other non-con within same |spread| bins
    a=x[x.annual]; o=x[~x.same_conf&~x.annual]
    if len(a)>=40:
        bins=[0,3,6,10,15,40]; a_b=pd.cut(a.abs_sp,bins); o_b=pd.cut(o.abs_sp,bins)
        om=o.groupby(o_b,observed=True).fav_resid.mean(); w=a_b.value_counts(normalize=True)
        ctrl=sum(w[k]*om.get(k,np.nan) for k in w.index if k in om.index)
        P(f'    spread-matched other non-con fav resid {ctrl:+.2f} -> annual minus matched {a.fav_resid.mean()-ctrl:+.2f}')
        for lo,hi in [(0,6),(6,40)]:
            rep(a[(a.abs_sp>lo)&(a.abs_sp<=hi)],f'annual, |spread| {lo}-{hi}'); rep(o[(o.abs_sp>lo)&(o.abs_sp<=hi)],f'other non-con, |spread| {lo}-{hi}'); cc=x[x.same_conf]; rep(cc[(cc.abs_sp>lo)&(cc.abs_sp<=hi)],f'conference, |spread| {lo}-{hi}')
        tt=a.dropna(subset=['total']); 
        if len(tt)>40: P(f'    annual total resid {(tt.home_score+tt.away_score-tt.total).mean():+.2f} (se {(tt.home_score+tt.away_score-tt.total).std()/np.sqrt(len(tt)):.2f}, n={len(tt)})')
nm=dict(zip(d.home_id,d.home_display)); nm.update(dict(zip(d.away_id,d.away_display)))
P('== sample annual pairs:', [f'{nm.get(a)}-{nm.get(b)}' for a,b in list(sorted(annual))[:25]])
open('research/web_scout/scout320_cbb_rivalry_series.out.txt','w').write('\n'.join(out)+'\n')
