# scout251: Blaine's real Kalshi combo legs (data/real_kalshi_combos.jsonl graded rows): leg hit rate vs side_ask by how the leg was priced (model_source) and by ask band; read-only, exploratory
import json, collections, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
legs={}
for l in open('data/real_kalshi_combos.jsonl'):
    try: r=json.loads(l)
    except: continue
    if not isinstance(r,dict) or r.get('event') is not None or not isinstance(r.get('legs'),list): continue
    for g in r['legs']:
        if not isinstance(g,dict) or g.get('outcome') not in ('hit','miss') or g.get('side_ask') is None: continue
        legs[(r.get('ticker') or r.get('order_id'),g.get('market_ticker'),g.get('side'))]=g   # later rows (corrections) overwrite
L=list(legs.values())
P('graded real-ticket legs',len(L),'tickets',len(set(k[0] for k in legs)))
def rep(s,label):
    if len(s)<20: P(f'  {label:36s} n={len(s)} (too few)'); return
    y=np.array([g['outcome']=='hit' for g in s],float); a=np.array([float(g['side_ask']) for g in s])
    pc=[g['p_cal'] for g in s if isinstance(g.get('p_cal'),(int,float))]
    P(f'  {label:36s} n={len(s):4d} hit {100*y.mean():5.1f} ask {100*a.mean():5.1f} hit-ask {100*(y-a).mean():+.1f} (naive se {100*np.sqrt(max(y.mean()*(1-y.mean()),1e-9)/len(s)):.1f}) p_cal {100*np.mean(pc) if pc else float("nan"):.1f} (n {len(pc)})')
src=collections.Counter(str(g.get('model_source')) for g in L); P('model_source counts',src.most_common())
P('== by model_source'); [rep([g for g in L if str(g.get('model_source'))==s_],s_) for s_,_ in src.most_common()]
P('== by side_ask band'); [rep([g for g in L if lo<=float(g['side_ask'])<hi],f'ask [{lo},{hi})') for lo,hi in [(0,0.7),(0.7,0.8),(0.8,0.9),(0.9,0.95),(0.95,1.01)]]
P('== by sport'); sp=collections.Counter(str(g.get('sport')) for g in L); [rep([g for g in L if str(g.get('sport'))==s_],s_) for s_,_ in sp.most_common()]
P('== ask>=0.80, by model_source'); [rep([g for g in L if str(g.get('model_source'))==s_ and float(g['side_ask'])>=0.80],s_) for s_,_ in src.most_common()]
open('research/web_scout/scout251_real_legs.out.txt','w').write('\n'.join(out)+'\n')

P('== UNIQUE legs (market_ticker, side), first-seen ask; game-clustered se')
U={}
for k,g in legs.items():
    kk=(k[1],k[2])
    if kk not in U: U[kk]=g
UL=list(U.values()); P('unique legs',len(UL))
def ev(t): 
    p=(t or '').split('-'); return p[1] if len(p)>1 else t
def repu(s,label):
    if len(s)<20: P(f'  {label:36s} n={len(s)} (too few)'); return
    y=np.array([g['outcome']=='hit' for g in s],float); a=np.array([float(g['side_ask']) for g in s]); d=y-a
    cl=collections.defaultdict(float)
    for g,di in zip(s,d): cl[ev(g.get('market_ticker'))]+=di
    se=np.sqrt(sum(v*v for v in cl.values()))/len(s)
    pc=[g['p_cal'] for g in s if isinstance(g.get('p_cal'),(int,float))]
    P(f'  {label:36s} n={len(s):4d} games {len(cl):3d} hit {100*y.mean():5.1f} ask {100*a.mean():5.1f} hit-ask {100*d.mean():+.1f} (cl se {100*se:.1f}) p_cal {100*np.mean(pc) if pc else float("nan"):.1f} (n {len(pc)})')
for lo,hi in [(0,0.7),(0.7,0.75),(0.75,0.8),(0.8,0.85),(0.85,0.9),(0.9,0.95),(0.95,1.01)]:
    repu([g for g in UL if lo<=float(g['side_ask'])<hi],f'ask [{lo},{hi})')
P('-- ask 0.70-0.80 by sport')
for s_ in ['nba','nhl','cbb','nfl','None']:
    repu([g for g in UL if str(g.get('sport'))==s_ and 0.7<=float(g['side_ask'])<0.8],s_)
open('research/web_scout/scout251_real_legs.out.txt','w').write('\n'.join(out)+'\n')


P('== leg reuse: unique legs by number of real tickets they were on (winner\'s-curse check)')
cnt=collections.Counter((k[1],k[2]) for k in legs)
for lo,hi,lab in [(1,2,'1 ticket'),(2,4,'2-3 tickets'),(4,8,'4-7 tickets'),(8,10**6,'8+ tickets')]:
    s=[g for kk,g in U.items() if lo<=cnt[kk]<hi]
    repu(s,lab); repu([g for g in s if float(g['side_ask'])>=0.80],'   ask>=0.80'); repu([g for g in s if float(g['side_ask'])<0.80],'   ask<0.80')
s8=[(cnt[kk],g) for kk,g in U.items()]
P('ticket-weighted overall hit-ask',round(100*np.mean([(g['outcome']=='hit')-float(g['side_ask']) for g in L]),2),'unique-leg overall',round(100*np.mean([(g['outcome']=='hit')-float(g['side_ask']) for g in UL]),2))
open('research/web_scout/scout251_real_legs.out.txt','w').write('\n'.join(out)+'\n')

