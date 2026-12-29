"""Exp 213: scout-2026-12-08-215 OOS check on our own Kalshi forward tracker (PAPER, read-only).
Claim (Scout #215, fit 2023-25 book props): 3-point-dependent scorers' 80-95% points floors hit ~3 pp further under price than low-three scorers.
Pre-registered here before running (Dec 8 2026 ~6:05 PM PT):
 - Legs: forward_tracker NBA KXNBAPTS, side yes (points floor), floor '80', src live, logged pre-tip, last pre-tip row per (ticker, side), finalized result, ask .80-.95 inclusive.
 - Feature: three-dependence = model P(3PM >= 2) for the same player-game from the tracker's KXNBA3PT ladder (last pre-tip row, converted to yes-side), divided by points threshold (per-point three reliance proxy); terciles within threshold bucket (<12, 12-18, 18-24, 24+) as in the scout.
 - Outcome e = y - ask - fee. Primary contrast = mean e(high tercile) - mean e(low tercile), game-clustered bootstrap B 2000, 90% CI.
 - Pass (replication): contrast <= -2pp, CI upper < 0, sign agrees on both date halves (Dec 3-5 vs Dec 6+). Else NOT REPLICATED. n_days < 14 -> TOO SHORT flag regardless.
 - Descriptive only: same contrast on side no.
"""
import json, os, re, numpy as np, pandas as pd
H=os.path.dirname(os.path.abspath(__file__)); FT=os.path.join(H,'..','forward_tracker')
res={}
for l in open(os.path.join(FT,'results.jsonl')):
    try: t=json.loads(l)
    except Exception: continue
    if t.get('status')=='finalized' and t.get('result') in ('yes','no'): res[t['ticker']]=t['result']
last={}
for l in open(os.path.join(FT,'log.jsonl')):
    if '"nba"' not in l: continue
    r=json.loads(l)
    if r.get('sport')!='nba' or str(r.get('src','')).startswith('import'): continue
    if r.get('tip') and r.get('logged_at') and r['logged_at']>r['tip']: continue
    mk=r['ticker'].split('-')[0]
    if mk not in ('KXNBAPTS','KXNBA3PT'): continue
    k=(r['ticker'],r['side'])
    if k not in last or r['logged_at']>=last[k]['logged_at']: last[k]=r
p3={}
for (tk,side),r in last.items():
    if not tk.startswith('KXNBA3PT') or r.get('model_p') is None: continue
    parts=tk.split('-'); thr=parts[-1]
    if thr!='2': continue
    py=r['model_p'] if side=='yes' else 1-r['model_p']
    p3.setdefault((parts[1],parts[2]),[]).append(py)
rows=[]
for (tk,side),r in last.items():
    if not tk.startswith('KXNBAPTS') or r.get('floor')!='80' or tk not in res or r.get('ask') is None: continue
    parts=tk.split('-'); key=(parts[1],parts[2]); thr=float(parts[-1])
    if key not in p3: continue
    ask=float(r['ask'])
    if side=='yes' and not (0.80<=ask<=0.95): continue
    y=1.0 if res[tk]==side else 0.0
    rows.append(dict(tk=tk,side=side,date=parts[1][:7],game=parts[1],thr=thr,f=np.mean(p3[key])/thr,y=y,ask=ask,fee=float(r.get('fee') or 0)))
d=pd.DataFrame(rows); d['e']=d.y-d.ask-d.fee
d['bk']=pd.cut(d.thr,[-1,11.99,17.99,23.99,999],labels=['<12','12-18','18-24','24+'])
def terc(g):
    g=g.copy(); g['t']=pd.qcut(g.f.rank(method='first'),3,labels=['low','mid','high']) if len(g)>=3 else np.nan; return g
rng=np.random.default_rng(213)
def contrast(g):
    h=g[g.t=='high'].e; lo=g[g.t=='low'].e
    return h.mean()-lo.mean() if len(h) and len(lo) else np.nan
def boot(g,B=2000):
    games=g.game.unique(); idx={k:v for k,v in g.groupby('game')}; out=[]
    for _ in range(B):
        s=pd.concat([idx[x] for x in rng.choice(games,len(games))]); out.append(contrast(s))
    return np.nanpercentile(out,[5,95])
out={}
for side in ('yes','no'):
    g=d[d.side==side]
    if g.empty: out[side]={'n':0}; continue
    g=pd.concat([terc(x) for _,x in g.groupby('bk',observed=True)])
    c=contrast(g); ci=boot(g)
    halves={}
    for nm,m in (('dec3_5',g.date<='26DEC05'),('dec6p',g.date>'26DEC05')):
        gg=g[m]; halves[nm]=dict(n=int(len(gg)),contrast_pp=round(100*contrast(gg),2) if len(gg) else None)
    terc_tab={t:dict(n=int((g.t==t).sum()),hit=round(g[g.t==t].y.mean(),4),ask_fee=round((g[g.t==t].ask+g[g.t==t].fee).mean(),4),e_pp=round(100*g[g.t==t].e.mean(),2)) for t in ('low','mid','high')}
    out[side]=dict(n=int(len(g)),games=int(g.game.nunique()),dates=sorted(g.date.unique().tolist()),terciles=terc_tab,contrast_pp=round(100*c,2),ci90=[round(100*ci[0],2),round(100*ci[1],2)],halves=halves)
y=out.get('yes',{})
ok=y.get('n',0)>0 and y['contrast_pp']<=-2 and y['ci90'][1]<0 and all((h['contrast_pp'] or 0)<0 for h in y['halves'].values())
out['verdict']=('REPLICATED' if ok else 'NOT REPLICATED')+' (TOO SHORT: n_days<14)'
print(json.dumps(out,indent=1)); json.dump(out,open(os.path.join(H,'exp213_scout215_results.json'),'w'),indent=1)
