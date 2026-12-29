"""Exp 26 = IDEA-44 scoring per research/ideas/PREREG_NBA750x_LEGS_2026-11-29.md (frozen 12:12:50 PST Nov 29). Settle source: Kalshi market result (public API, pulled ~22:10 PT Nov 29, exp25_cache/idea44_results_raw.json). DNP/scalar excluded and counted."""
import csv,json,glob,random,os
H=os.path.dirname(os.path.abspath(__file__))
rows=list(csv.DictReader(open(os.path.join(H,'../ideas/PREREG_NBA750x_LEGS_2026-11-29_legs.csv'))))
res=json.load(open(os.path.join(H,'exp25_cache/idea44_results_raw.json')))
L=[];excl=[]
for r in rows:
    v=res[r['ticker']]['result']
    if v not in('yes','no'): excl.append((r['ticker'],res[r['ticker']].get('expiration_value')));continue
    L.append(dict(t=r['ticker'],g=r['game'],grp=r['group'],a=float(r['live_ask']),p=float(r['model_p']),y=1 if v=='yes' else 0))
def P1(ls): return sum(l['y']-l['a'] for l in ls)/len(ls)
def S1(ls):
    A=[l for l in ls if l['grp']=='model_ge_ask'];Bq=[l for l in ls if l['grp']=='model_lt_ask']
    if not A or not Bq: return float('nan')
    return P1(A)-P1(Bq)
def boot(f,ls):
    random.seed(1);gs=sorted(set(l['g'] for l in ls));by={g:[l for l in ls if l['g']==g] for g in gs};v=[]
    for _ in range(2000):
        s=[x for g in random.choices(gs,k=len(gs)) for x in by[g]];q=f(s)
        if q==q:v.append(q)
    v.sort();return [round(v[int(.025*len(v))],4),round(v[int(.975*len(v))-1],4)]
out=dict(n=len(L),excluded=excl,hits=sum(l['y'] for l in L),mean_ask=round(sum(l['a'] for l in L)/len(L),4),
 P1=round(P1(L),4),P1_ci=boot(P1,L),S1=round(S1(L),4),S1_ci=boot(S1,L))
for gname in('model_ge_ask','model_lt_ask'):
    g=[l for l in L if l['grp']==gname];out[gname]=dict(n=len(g),hits=sum(l['y'] for l in g),mean_ask=round(sum(l['a'] for l in g)/len(g),4),hit_minus_ask=round(P1(g),4),ci=boot(P1,g))
tk={}
for f in sorted(glob.glob(os.path.join(H,'../../data/real_bets/kalshi_nov29_NBA750x_*.json'))):
    d=json.load(open(f));legs=d['legs'];miss=0;dnp=0;n=0
    for lg in legs:
        t=lg.get('ticker') or lg.get('market_ticker');v=res.get(t,{}).get('result')
        n+=1
        if v=='no':miss+=1
        elif v not in('yes',):dnp+=1
    tk[d['receipt']['id']]=dict(legs=n,missed=miss,dnp_or_unknown=dnp,won=(miss==0 and dnp==0))
out['S2_tickets']=tk
json.dump(out,open(os.path.join(H,'exp26_idea44_results.json'),'w'),indent=1)
print(json.dumps(out,indent=1))
