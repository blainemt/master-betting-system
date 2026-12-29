"""scout-2026-12-11-339: NBA props the game after a blowout-shortened outing. If a starter's previous game was a blowout (|margin|>=20) and he played well under his usual minutes,
do trailing means and book lines undershoot him next game? Read-only, exploratory. Inputs: data/nba_factors/player_features.pkl, data/projection_cache/nba_*_scored.pkl."""
import pandas as pd, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
d=pd.read_pickle('data/nba_factors/player_features.pkl')
d=d[d.dnp==0].sort_values(['pid','date']).copy(); g=d.groupby(['pid','season'])
for st in ['min','pts','reb','ast','tpm']:
    d[st+'_e']=g[st].transform(lambda x:x.shift().ewm(halflife=8,min_periods=8).mean())   # through previous game
    d[st+'_e2']=g[st].transform(lambda x:x.shift(2).ewm(halflife=8,min_periods=8).mean()) # before previous game
d['pmin']=g['min'].shift(); d['pmargin']=g['margin'].shift(); d['pdate']=g['date'].shift()
d['gap']=(pd.to_datetime(d.date)-pd.to_datetime(d.pdate)).dt.days
s=d[(d.min_e2>=24)&d.pmin.notna()&(d.gap<=4)&d.season.isin([2023,2024,2025])].copy()
s['dip']=s.pmin-s.min_e2
s['grp']=np.select([(s.pmargin.abs()>=20)&(s.dip<=-6),(s.pmargin.abs()>=20),(s.dip<=-6)],['blowout_dip','blowout_nodip','dip_noblowout'],'normal')
P('A. next-game stat minus trailing EWM (through prev game), players with pre-prev EWM min>=24, gap<=4 days, 2023-25')
for gname in ['normal','blowout_dip','blowout_nodip','dip_noblowout']:
    q=s[s.grp==gname]
    P(f"  {gname:14s} n {len(q):6d} prev dip {q.dip.mean():+.1f} | min {(q['min']-q.min_e).mean():+.2f} (vs pre-prev EWM {(q['min']-q.min_e2).mean():+.2f}) | pts {(q.pts-q.pts_e).mean():+.2f} reb {(q.reb-q.reb_e).mean():+.2f} ast {(q.ast-q.ast_e).mean():+.2f} tpm {(q.tpm-q.tpm_e).mean():+.2f}")
P('   (blowout_dip by season, pts resid):',' '.join(f"{y}:{(s[(s.grp=='blowout_dip')&(s.season==y)].pts-s[(s.grp=='blowout_dip')&(s.season==y)].pts_e).mean():+.2f}" for y in (2023,2024,2025)))
key=s[['gid','pid','grp','dip']].copy(); key['gid']=key.gid.astype(str); key['pid']=key.pid.astype(str)
P('B. book props over side y - no-vig market_p by group (game-clustered se)')
for mk in ['points','rebounds','assists','threes']:
    x=pd.read_pickle(f'data/projection_cache/nba_{mk}_scored.pkl'); x['gid']=x.gid.astype(str); x['pid']=x.pid.astype(str)
    x=x.merge(key,on=['gid','pid'],how='inner'); x['rm']=x.y-x.market_p
    parts=[]
    for gname in ['normal','blowout_dip','blowout_nodip','dip_noblowout']:
        q=x[x.grp==gname]
        if len(q)<30: parts.append(f"{gname}:n{len(q)}"); continue
        gg=q.groupby('gid').rm.sum(); se=float(np.sqrt(len(gg)*gg.var(ddof=0))/len(q))
        parts.append(f"{gname}:{q.rm.mean():+.4f}(se{se:.4f},n{len(q)})")
    P(f"  {mk:9s} "+' '.join(parts))
    if mk=='points':
        q=x[x.grp=='blowout_dip']
        P(f"     points blowout_dip: mean line {q.line.mean():.1f}, mean mu (our raw proj) {q.mu.mean():.2f}, mean actual {q.actual.mean():.2f}; normal: line {x[x.grp=='normal'].line.mean():.1f} mu {x[x.grp=='normal'].mu.mean():.2f} actual {x[x.grp=='normal'].actual.mean():.2f}")
        P(f"     mu-actual blowout_dip {(q.mu-q.actual).mean():+.2f} vs normal {(x[x.grp=='normal'].mu-x[x.grp=='normal'].actual).mean():+.2f}; line-actual {(q.line-q.actual).mean():+.2f} vs {(x[x.grp=='normal'].line-x[x.grp=='normal'].actual).mean():+.2f}")
open('research/web_scout/scout339_nba_post_blowout_minutes.out.txt','w').write('\n'.join(out)+'\n')
