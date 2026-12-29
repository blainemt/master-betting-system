# scout id 289: what drives the Kalshi combo markup on our real fills (#288)? OLS of log(fill/product(side_ask)) on n_legs, log product, mean leg ask, share of CBB legs, share of NBA/NHL prop legs, and number of distinct games. read-only, exploratory.
import json, math, numpy as np
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
fill={};G={}
for l in open('data/real_kalshi_combos.jsonl'):
    try: x=json.loads(l)
    except: continue
    if x.get('row_type')=='leg_grades':
        if x.get('graded_complete') and x.get('ticket_type')=='combo': G[x['ticker']]=x
    else:
        tk=x.get('ticker'); fp=x.get('fill_yes_price')
        if tk and isinstance(fp,(int,float)) and 0<fp<1: fill[tk]=fp
R=[]
for tk,x in G.items():
    L=x['legs']
    if tk not in fill or not L or any(not isinstance(g.get('side_ask'),(int,float)) for g in L): continue
    asks=[g['side_ask'] for g in L]; A=math.prod(asks)
    ser=[str(g.get('series','')) for g in L]
    games=set(g['market_ticker'].split('-')[1] if g.get('market_ticker','').count('-')>=1 else g.get('market_ticker') for g in L)
    cbb=np.mean([s.startswith('KXNCAAMB') for s in ser]); prop=np.mean([any(k in s for k in ('PTS','REB','AST','3PT','PTSNHL','KXNHLPTS','SOG','KXNBA3')) for s in ser])
    no=np.mean([g.get('side')=='no' for g in L])
    R.append(dict(y=math.log(fill[tk]/A),n=len(L),lp=math.log(A),ma=float(np.mean(asks)),cbb=float(cbb),prop=float(prop),ng=len(games),no=float(no),mx=1/fill[tk]))
P('tickets',len(R))
X=np.array([[1,r['n'],r['lp'],r['ma'],r['cbb'],r['no'],r['ng']/r['n']] for r in R]); y=np.array([r['y'] for r in R])
names=['const','n_legs','log_product','mean_leg_ask','cbb_share','no_side_share','games_per_leg']
b,res,rk,sv=np.linalg.lstsq(X,y,rcond=None); e=y-X@b; s2=e@e/(len(y)-X.shape[1]); cov=s2*np.linalg.inv(X.T@X); se=np.sqrt(np.diag(cov))
for nm,bb,ss in zip(names,b,se): P(f'  {nm:15s} coef {bb:+.4f} se {ss:.4f} t {bb/ss:+.2f}')
P('  R2 %.3f'%(1-e@e/((y-y.mean())@(y-y.mean()))))
for nm in ['cbb','no','ma']:
    v=np.array([r[nm] for r in R]); med=np.median(v)
    lo=y[v<=med]; hi=y[v>med]
    P(f'  split {nm} at median {med:.3f}: markup (exp mean log) low {math.exp(lo.mean()):.2f} (n={len(lo)}) high {math.exp(hi.mean()):.2f} (n={len(hi)})')
mx=np.array([r['mx'] for r in R]); 
for lo_,hi_ in [(0,200),(200,500),(500,1000),(1000,1e9)]:
    m=(mx>=lo_)&(mx<hi_)
    if m.sum()>=4: P(f'  payout {lo_}-{hi_ if hi_<1e9 else "inf"}x: n={m.sum()} median markup {math.exp(np.median(y[m])):.2f} median legs {np.median(X[m,1]):.0f}')
open('research/web_scout/scout289_combo_markup_drivers.out.txt','w').write('\n'.join(out)+'\n')
