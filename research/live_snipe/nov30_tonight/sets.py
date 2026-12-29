"""Build candidate sets. NBA only (NFL v4 is research-paper; 30d NFL 80-90 band hit 67.1% vs 84.8% predicted). NHL: no modeled leg >=0.80."""
import json,math
C=[c for c in json.load(open('pool.json')) if c['sport']=='NBA']
def key(c): return (c['player'],c['ser'])
def ok(c,th,slack=0.01): return c['model_p']>=th and c['ask']<=c['model_p']+slack and c['model_p']-c['ask']<=0.12
def pick(th,slack=0.01,exclude=()):
    best={}
    for c in C:
        if not ok(c,th,slack) or c['t'] in exclude: continue
        k=key(c)
        if k not in best or c['model_p']>best[k]['model_p']: best[k]=c
    return sorted(best.values(),key=lambda c:-c['model_p'])
def summ(L):
    mp=math.prod(c['model_p'] for c in L); ap=math.prod(c['ask'] for c in L)
    from collections import Counter
    return dict(n=len(L),games=dict(Counter(c['game'] for c in L)),model_1inN=round(1/mp,1),ask_1inN=round(1/ap,1),exp_miss=round(sum(1-c['model_p'] for c in L),2),model_over_ask=round(mp/ap,3))
for th,sl in ((0.9,0.01),(0.85,0.01),(0.8,0.01),(0.8,0.03),(0.78,0.03)):
    L=pick(th,sl); print(th,sl,summ(L))
L=pick(0.9); 
for c in L: print(c['game'],c['player'],c['ser'],c['line'],c['ask'],c['model_p'])
