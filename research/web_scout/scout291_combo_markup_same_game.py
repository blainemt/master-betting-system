# scout id 291: does stacking legs from the same game raise the Kalshi combo RFQ markup on our real fills? Same-game pair share = sum_g C(k_g,2)/C(n,2), game key = ticker segment after the series. #237 found near-tip >=80% legs about independent, so any same-game markup is pure cost. read-only, exploratory.
import json, math, numpy as np
from collections import Counter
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
    n=len(L); A=math.prod(g['side_ask'] for g in L)
    gk=Counter(g['market_ticker'].split('-')[1] for g in L)
    sp=sum(k*(k-1)/2 for k in gk.values())/(n*(n-1)/2) if n>1 else 0
    R.append(dict(y=math.log(fill[tk]/A),n=n,lp=math.log(A),no=float(np.mean([g.get('side')=='no' for g in L])),sp=sp,maxk=max(gk.values()),ng=len(gk),won=x.get('ticket_result')=='yes'))
y=np.array([r['y'] for r in R]); sp=np.array([r['sp'] for r in R])
P('tickets',len(R),'same-game pair share: median %.3f p25 %.3f p75 %.3f; max legs from one game median %d'%(np.median(sp),np.percentile(sp,25),np.percentile(sp,75),int(np.median([r['maxk'] for r in R]))))
q=np.percentile(sp,[33.3,66.7])
for lbl,m in [('low',sp<=q[0]),('mid',(sp>q[0])&(sp<=q[1])),('high',sp>q[1])]:
    P(f'  tercile {lbl}: n={m.sum()} pair share {np.median(sp[m]):.3f} geo-mean markup {math.exp(y[m].mean()):.2f} median NO share {np.median([R[i]["no"] for i in np.where(m)[0]]):.2f} median legs {np.median([R[i]["n"] for i in np.where(m)[0]]):.0f}')
for cols,names in [(['sp'],['same_game_pair_share']),(['sp','lp','no','n'],['same_game_pair_share','log_product','no_share','n_legs'])]:
    X=np.column_stack([np.ones(len(R))]+[np.array([r[c] for r in R]) for c in cols])
    b,*_=np.linalg.lstsq(X,y,rcond=None); e=y-X@b; s2=e@e/(len(y)-X.shape[1]); se=np.sqrt(np.diag(s2*np.linalg.inv(X.T@X)))
    P('  OLS log markup on',names,'R2 %.3f'%(1-e@e/((y-y.mean())@(y-y.mean()))))
    for nm,bb,ss in zip(['const']+names,b,se): P(f'    {nm:22s} coef {bb:+.4f} se {ss:.4f} t {bb/ss:+.2f}')
open('research/web_scout/scout291_combo_markup_same_game.out.txt','w').write('\n'.join(out)+'\n')
