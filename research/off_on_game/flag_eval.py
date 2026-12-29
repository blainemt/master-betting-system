# Apply the off-game flag score (validated on 3 seasons in test_tails.py) to real Kalshi NBA legs Dec 1-10.
import json,re,unicodedata,pandas as pd,numpy as np
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower(); s=re.sub(r'[^a-z ]','',s); s=re.sub(r'\b(jr|sr|ii|iii|iv)\b','',s); return ' '.join(s.split())
D=pd.read_pickle('cache/logs.pkl'); N=D[(D.lg=='nba')].copy(); N['nk']=N.name.map(norm)
G={k:v.sort_values('date') for k,v in N.groupby('nk')}
NAME=dict(zip(N.pid,N.name))
def keyout(team,gid,date):
    pre=N[(N.team==team)&(N.date<date)&(~N.dnp)]
    av=pre.groupby('pid')['min'].mean(); keys=set(av[(av>=24)&(pre.groupby('pid').size()>=5)].index)
    present=set(N[(N.gid==gid)&(N.team==team)&(~N.dnp)].pid)
    return [NAME[p] for p in keys-present]
STAT={'KXNBA3PT':'tpm','KXNBAPTS':'pts','KXNBAREB':'reb','KXNBAAST':'ast'}
def flags(name,stat,k,side,price,date):
    p=G.get(norm(name))
    if p is None: return None
    pre=p[(p.date<date)&(~p.dnp)]; tn=p[p.date==date]
    if len(pre)<8 or not len(tn): return None
    x=pre[stat].values; hk=(x>=k); r20=hk[-20:].mean(); l3=np.nanmean(x[-3:]); prv=x[-1]
    t=tn.iloc[0]; f=[]
    if side=='yes':
        if r20<price-0.10: f.append('r20<price-10')
        if t.starter is False or t.starter==0: f.append('bench')
        if (pre['min'].tail(10)<20).mean()>=.3: f.append('min<20 in 30%+ of L10')
        if l3<k: f.append('L3<k')
        if (t.starter is False or t.starter==0) and pre.starter.iloc[-1]: f.append('demoted')
        res=None if t.dnp else int(t[stat]>=k)
    else:
        if r20>(1-price)+0.10: f.append('r20 reach>implied+10')
        if t.starter and not pre.starter.iloc[-1]: f.append('promoted')
        if l3>=k-.5: f.append('L3>=k-0.5')
        if prv>=k: f.append('prev>=k')
        ko=keyout(t.team,t.gid,date)
        if ko:
            kp=[p for p,nm_ in NAME.items() if nm_ in ko]
            gids_with=set(N[(N.pid.isin(kp))&(~N.dnp)].gid)
            wo=pre[~pre.gid.isin(gids_with)]
            wo=wo[wo.gid.isin(set(N[(N.team==t.team)].gid))]
            nwo=len(wo); rwo=(wo[stat]>=k).mean() if nwo else np.nan
            if nwo>=2 and rwo>(1-price)+0.10: f.append(f'with-without: reach {rwo:.2f} in {nwo} games without '+'/'.join(ko))
            elif nwo<2: f.append('NEW absence (<2 prior games without '+'/'.join(ko)+')')
            extra=dict(ko=ko,nwo=nwo,rwo=rwo)
        res=None if t.dnp else int(t[stat]<k)
    return dict(flags=f,score=len(f),hit=res,actual=None if t.dnp else t[stat],r20=r20)
rows=[]
L=[json.loads(l) for l in open('../loss_autopsy/legs_all.jsonl')]
seen=set()
for l in L:
    if l.get('sport')!='nba' or l.get('market') not in STAT: continue
    key=(l['ticker'],l['side'])
    if key in seen: continue
    seen.add(key)
    k=float(l['thr']) if l.get('thr') is not None else float(str(l['line']).rstrip('+'))
    r=flags(l['player'],STAT[l['market']],k,l['side'],l['ask'],pd.Timestamp(l['slate_date']))
    if r: rows.append(dict(date=l['slate_date'],player=l['player'],market=l['market'],k=k,side=l['side'],ask=l['ask'],**r))
for l in json.load(open('dec10_kalshi_legs.json')):
    nm,th=l['leg'].rsplit(':',1); k=float(th.strip().rstrip('+'))
    price=l.get('side_ask') or l.get('ask')
    r=flags(nm.strip(),STAT[l['market']],k,l['side'],price,pd.Timestamp('2026-12-10'))
    if r: rows.append(dict(date='2026-12-10',player=nm.strip(),market=l['market'],k=k,side=l['side'],ask=price,tickets=','.join(l['tickets']),**r))
R=pd.DataFrame(rows); R=R[R.hit.notna()]
R.to_csv('flag_eval_kalshi_nba.csv',index=False)
print('legs',len(R),R.date.value_counts().sort_index().to_dict())
for per,sub in [('Dec1-9',R[R.date<'2026-12-10']),('Dec10',R[R.date=='2026-12-10']),('ALL',R)]:
    for side in ['yes','no']:
        s=sub[sub.side==side]
        for sc,g in s.groupby(s.score.clip(upper=2)):
            print(f'{per} {side} score={sc}{"+" if sc==2 else ""}: n={len(g)} hit={g.hit.mean():.3f} ask={g.ask.mean():.3f} misses={int((1-g.hit).sum())}')
print(R[(R.date=='2026-12-10')&(R.hit==0)][['player','market','k','side','ask','actual','flags']].to_string())
