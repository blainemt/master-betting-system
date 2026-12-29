# scout252: real-ticket legs by Kalshi series/side (unique legs, first-seen ask, game-clustered se); focus NFL anytime-TD NO and CBB total YES; read-only, exploratory
import json, collections, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
legs={}; first={}
for l in open('data/real_kalshi_combos.jsonl'):
    try: r=json.loads(l)
    except: continue
    if not isinstance(r,dict) or r.get('event') is not None or not isinstance(r.get('legs'),list): continue
    for g in r['legs']:
        if not isinstance(g,dict) or g.get('outcome') not in ('hit','miss') or g.get('side_ask') is None: continue
        k=(g.get('market_ticker'),g.get('side'))
        if k not in legs: legs[k]=g
UL=list(legs.values()); P('unique graded legs',len(UL))
ev=lambda t:(t or '').split('-')[1] if '-' in (t or '') else t
def rep(s,label):
    if len(s)<15: P(f'  {label:34s} n={len(s)} (too few)'); return
    y=np.array([g['outcome']=='hit' for g in s],float); a=np.array([float(g['side_ask']) for g in s]); d=y-a
    cl=collections.defaultdict(float)
    for g,di in zip(s,d): cl[ev(g['market_ticker'])]+=di
    se=np.sqrt(sum(v*v for v in cl.values()))/len(s)
    P(f'  {label:34s} n={len(s):4d} games {len(cl):3d} hit {100*y.mean():5.1f} ask {100*a.mean():5.1f} hit-ask {100*d.mean():+.1f} (cl se {100*se:.1f})')
P('== all series x side, ask>=0.75, n>=60')
ser=collections.Counter((g['market_ticker'].split('-')[0],g.get('side')) for g in UL)
for (s_,sd),n in ser.most_common(60):
    s=[g for g in UL if g['market_ticker'].split('-')[0]==s_ and g.get('side')==sd and float(g['side_ask'])>=0.75]
    if len(s)>=60: rep(s,f'{s_} {sd}')
td=[g for g in UL if g['market_ticker'].startswith('KXNFLTD-') and g.get('side')=='no']
P('== KXNFLTD NO (player does not score a TD)')
for lo,hi in [(0,0.75),(0.75,0.85),(0.85,0.9),(0.9,1.01)]: rep([g for g in td if lo<=float(g['side_ask'])<hi],f'ask [{lo},{hi})')
src=collections.Counter(str(g.get('model_source'))[:50] for g in td); P('  model_source',src.most_common(6))
P('  game codes',sorted(collections.Counter(ev(g['market_ticker']) for g in td).items())[:30])
tot=[g for g in UL if g['market_ticker'].startswith('KXNCAAMBTOTAL-')]
P('== KXNCAAMBTOTAL by side (cf. #241)')
for sd in ['yes','no']:
    for lo,hi in [(0.7,0.8),(0.8,0.9),(0.9,1.01)]: rep([g for g in tot if g.get('side')==sd and lo<=float(g['side_ask'])<hi],f'{sd} ask [{lo},{hi})')
open('research/web_scout/scout252_real_series.out.txt','w').write('\n'.join(out)+'\n')
