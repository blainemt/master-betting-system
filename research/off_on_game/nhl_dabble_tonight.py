import json,pandas as pd,numpy as np,unicodedata
nz=lambda s: unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()
D=pd.read_pickle('cache/logs.pkl'); H=D[(D.lg=='nhl')&(D.grp!='goalies')&(~D.dnp)&(D.toi>0)].copy().sort_values('date')
dab=json.load(open('/workspace/dabble_dec10_tracker/legs.json'))
off={'McDavid':None}
print('player | side line | price | szn rate>=k | L5 rate | L5 PPTOI vs szn | L5 TOI vs szn | L5 SOG vs szn | pos | prev | result | flags')
for slip,v in dab.items():
    for l in v:
        if l['league']!='nhl': continue
        p=H[H.name.map(nz)==nz(l['player'])]; pre=p[p.date<'2026-12-10']; tn=p[p.date=='2026-12-10']
        st={'points':'p','assists':'a'}[l['stat']]; k=int(np.floor(l['line'])+1)
        x=pre[st].values; r=(x>=k).mean(); r5=(x[-5:]>=k).mean()
        ppd=pre.pptoi.tail(5).mean()-pre.pptoi.mean(); td=pre.toi.tail(5).mean()-pre.toi.mean(); sd=pre.sog.tail(5).mean()-pre.sog.mean()
        pos='D' if (pre.grp=='defenses').mean()>.5 else 'F'
        act=tn[st].iloc[0] if len(tn) else None
        side=l['side']; won=None if act is None else (act>=k if side=='more' else act<k)
        f=[]
        if side=='more':
            if (pre.p.values[-5:]>=1).mean()<=.4: f.append('cold L5<=2/5')
            if sd<=-1: f.append('SOG L5 down 1+')
            if pos=='D': f.append('defenseman')
            if ppd<=-1: f.append('PPTOI down 1+ min')
        else:
            if tn.team_spread.iloc[0]<0 if len(tn) and tn.team_spread.notna().iloc[0] else False: f.append('team favored')
            if ppd>=1: f.append('PPTOI up 1+ min')
        print(f"{l['player']} | {side} {l['line']} | {l.get('p_est')} | {r:.2f} (n{len(x)}) | {r5:.1f} | {ppd:+.1f} | {td:+.1f} | {sd:+.1f} | {pos} | {int(x[-1])} | {act} {'WIN' if won else 'MISS'} | {f}")
