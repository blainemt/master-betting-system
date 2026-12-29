# Granular per-player profiles for every Dec 10 Kalshi leg and Dabble pick (pregame data = games before Dec 10).
import json,re,pandas as pd,numpy as np,unicodedata
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower(); s=re.sub(r'[^a-z ]','',s); s=re.sub(r'\b(jr|sr|ii|iii|iv)\b','',s); return ' '.join(s.split())
D=pd.read_pickle('cache/logs.pkl'); D['nk']=D.name.map(norm)
TODAY=pd.Timestamp('2026-12-10')
nba=D[D.lg=='nba'].copy(); nhl=D[(D.lg=='nhl')&(D.grp!='goalies')].copy()
# key teammates: season avg min>=24 (nba) or toi>=17 (nhl) among games played before today
def key_players(df,mcol,thr):
    pl=df[(df.date<TODAY)&(~df.dnp)]
    avg=pl.groupby(['team','pid'])[mcol].mean(); return set(avg[avg>=thr].index)
KN=key_players(nba,'min',24); KH=key_players(nhl,'toi',17)
def outs(df,keys,mcol):
    # per team-game, key players listed DNP or missing from box
    res={}
    for (t,g),grp in df.groupby(['team','gid']):
        present=set(grp[~grp.dnp].pid); team_keys={p for (tt,p) in keys if tt==t}
        res[(t,g)]=team_keys-present
    return res
ON=outs(nba,KN,'min'); OH=outs(nhl,KH,'toi')
names={**dict(zip(nba.pid,nba.name))}; namesh=dict(zip(nhl.pid,nhl.name))
STAT={'KXNBA3PT':'tpm','KXNBAPTS':'pts','KXNBAREB':'reb','KXNBAAST':'ast'}
def prof(lg,player,stat,k,side,ask,tonight_team=None):
    df=nba if lg=='nba' else nhl
    p=df[df.nk==norm(player)]
    if tonight_team is not None and len(p) and p.team.nunique()>1: p=p[p.team==tonight_team] if (p.team==tonight_team).any() else p
    if not len(p): return {'player':player,'err':'no log'}
    tn=p[p.date==TODAY]; pre=p[(p.date<TODAY)&(~p.dnp)].sort_values('date')
    mcol='min' if lg=='nba' else 'toi'
    x=pre[stat].values; n=len(x)
    hitk=(x>=k)
    out=dict(player=player,team=p.team.iloc[-1],stat=stat,k=k,side=side,ask=ask,n=n)
    if n==0: return out
    out['season_rate_ge_k']=hitk.mean(); out['l10_rate_ge_k']=hitk[-10:].mean(); out['l5_rate_ge_k']=hitk[-5:].mean()
    out['last10']=list(map(lambda v:int(v) if v==v else None,x[-10:]))
    out['mean']=float(np.nanmean(x)); out['sd']=float(np.nanstd(x))
    out['min_season']=pre[mcol].mean(); out['min_l3']=pre[mcol].tail(3).mean(); out['min_last10']=[round(v,1) for v in pre[mcol].tail(10)]
    if lg=='nhl': out['pptoi_season']=pre.pptoi.mean(); out['pptoi_l3']=pre.pptoi.tail(3).mean()
    out['starter_share_l5']=pre.starter.tail(5).mean() if lg=='nba' else None
    # tonight context
    if len(tn):
        t=tn.iloc[0]
        out.update(t_home=int(t.home),t_opp=t.opp,t_spread=t.team_spread,t_total=t.total,t_actual=None if t.dnp else t[stat],t_min=None if t.dnp else t[mcol],t_starter=t.starter,t_dnp=bool(t.dnp),t_margin=t.margin)
        prev=pre.date.max(); out['rest_days']=(TODAY-prev).days-1
        o=(ON if lg=='nba' else OH).get((t.team,t.gid),set()); out['t_key_teammates_out']=[(names if lg=='nba' else namesh).get(i) for i in o]
    # busts: YES side bust = below k ; NO side bust = reached k
    bust=(x<k) if side in('yes','more') else (x>=k)
    out['bust_rate_season']=bust.mean(); out['n_busts']=int(bust.sum())
    # condition splits for this player's busts
    pre=pre.assign(bust=bust)
    pre['b2b']=(pre.date.diff().dt.days==1).astype(int)
    pre['bigspread']=(pre.team_spread.abs()>=8).astype(int) if pre.team_spread.notna().any() else 0
    pre['kout']=[len((ON if lg=='nba' else OH).get((a,b),set())) for a,b in zip(pre.team,pre.gid)]
    pre['lowmin']=(pre[mcol]<pre[mcol].mean()-4 if lg=='nba' else pre[mcol]<pre[mcol].mean()-2).astype(int)
    sp={}
    for c in ['home','b2b','bigspread','lowmin']:
        for v in [0,1]:
            z=pre[pre[c]==v]; sp[f'{c}={v}']=(len(z),round(z.bust.mean(),3) if len(z) else None)
    z=pre[pre.kout>0]; sp['key_teammate_out']=(len(z),round(z.bust.mean(),3) if len(z) else None)
    out['splits']=sp
    if len(tn):
        z=pre[pre.opp==tn.iloc[0].opp]; out['vs_opp_this_season']=(len(z),list(z[stat].astype(int)))
    out['bust_games']=[f"{d:%m/%d} {'vs' if h else '@'}{o} {int(s)} in {m:.0f}m spr{sp_ if sp_==sp_ else 'na'} mar{int(mg)}" for d,h,o,s,m,sp_,mg in zip(pre[pre.bust].date,pre[pre.bust].home,pre[pre.bust].opp,pre[pre.bust][stat],pre[pre.bust][mcol],pre[pre.bust].team_spread,pre[pre.bust].margin)][-6:]
    # validated tail-score flags (see test_tails.py) computed from own log; base = Kalshi/Dabble price of this side
    r20=hitk[-20:].mean(); l3=np.nanmean(x[-3:]); prv=x[-1]
    if side in ('yes','more'):
        f=[]
        if ask is not None and r20<ask-0.10: f.append('own L20 rate < price-10')
        if lg=='nba' and len(tn) and tn.iloc[0].starter is False: f.append('bench tonight')
        if lg=='nba' and (pre['min'].tail(10)<20).mean()>=.3: f.append('>=30% of L10 games under 20 min')
        if l3<k: f.append('L3 avg below line')
        if lg=='nba' and len(tn) and tn.iloc[0].starter is False and pre.starter.iloc[-1]: f.append('demoted to bench')
    else:
        f=[]
        if ask is not None and r20>(1-ask)+0.10: f.append('own L20 reach rate > implied+10')
        if lg=='nba' and len(tn) and tn.iloc[0].starter and not pre.starter.iloc[-1]: f.append('promoted to starter')
        if l3>=k-.5: f.append('L3 avg at/above line')
        if prv>=k: f.append('last game reached line')
    out['r20']=r20; out['flags']=f; out['score']=len(f)
    return out
P=[]
legs=json.load(open('dec10_kalshi_legs.json'))
for l in legs:
    nm,th=l['leg'].rsplit(':',1); k=float(th.strip().rstrip('+'))
    st=STAT[l['market']]; ask=l.get('side_ask') or l.get('ask')
    team=l['ticker'].split('-')[2][:3] if False else None
    r=prof('nba',nm.strip(),st,k,l['side'],ask); r['src']='kalshi'; r['tickets']=l['tickets']; r['model_p']=l.get('model_p'); P.append(r)
dab=json.load(open('/workspace/dabble_dec10_tracker/legs.json'))
smap={'points':'p','assists':'a','threes':'tpm'}
for slip,v in dab.items():
    for l in v:
        st=smap[l['stat']] if l['league']=='nhl' else 'tpm'
        k=np.floor(l['line'])+1  # more 0.5 -> >=1 ; less 1.5 -> bust if >=2
        side='more' if l['side']=='more' else 'less'
        price=l.get('p_est') or 0.65
        r=prof(l['league'],l['player'],st,k,side,price if side=='more' else price); r['src']='dabble_'+slip; P.append(r)
pd.to_pickle(P,'cache/profiles.pkl')
json.dump(P,open('profiles_dec10.json','w'),default=lambda o: o.item() if hasattr(o,'item') else str(o),indent=0)
print(len(P), sum(1 for r in P if 'err' in r), [r['player'] for r in P if 'err' in r][:20])
