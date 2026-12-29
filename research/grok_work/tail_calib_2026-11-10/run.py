# Tail calibration (deep alt lines) model vs market, one row per ticker (yes side), graded NBA props Nov 5 + Nov 9.
# Pre-stated: "model tails overconfident" counts only if in the p_model>=0.85 or <=0.15 bucket the model's log loss is
# worse than market on BOTH dates, game-clustered bootstrap CI excluding 0 on the pooled set.
import json, random
exec(open('../sameteam_logo_2026-11-10/base.py').read())
rows=[r for r in train_menu+test_menu if r['side']=='yes' and r['p_mkt'] is not None]
def ll(p,y): p=clip(p); return -(y*math.log(p)+(1-y)*math.log(1-p))
out={}
for name,f in [('tail',lambda r:r['p_model']>=.85 or r['p_model']<=.15),('mid',lambda r:.15<r['p_model']<.85)]:
    for date in ('2026-11-05','2026-11-09','all'):
        rs=[r for r in rows if f(r) and (date=='all' or r['date']==date)]
        if not rs: continue
        d=[ll(r['p_model'],r['y'])-ll(r['p_mkt'],r['y']) for r in rs]
        hi=[r for r in rs if r['p_model']>=.5]
        out[f'{name}|{date}']=dict(n=len(rs),games=len({r['event_id'] for r in rs}),ll_model=sum(ll(r['p_model'],r['y']) for r in rs)/len(rs),
            ll_mkt=sum(ll(r['p_mkt'],r['y']) for r in rs)/len(rs),delta=sum(d)/len(d),
            hi_side_hit=(sum(r['y'] for r in hi)/len(hi) if hi else None),hi_side_p=(sum(r['p_model'] for r in hi)/len(hi) if hi else None),
            hi_side_mkt=(sum(r['p_mkt'] for r in hi)/len(hi) if hi else None),n_hi=len(hi))
        if date=='all':
            g={}
            for r,x in zip(rs,d): g.setdefault(r['event_id'],[]).append(x)
            G=list(g.values()); random.seed(1); bs=[]
            for _ in range(3000):
                s=[random.choice(G) for _ in G]; bs.append(sum(map(sum,s))/sum(map(len,s)))
            bs.sort(); out[f'{name}|all']['ci95']=[bs[75],bs[2924]]
for k,v in out.items(): print(k,json.dumps({a:(round(b,4) if isinstance(b,float) else b) for a,b in v.items()}))
json.dump(out,open('result.json','w'),indent=1)
