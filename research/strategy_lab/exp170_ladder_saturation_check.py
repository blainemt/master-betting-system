"""Exp 170: verify quote saturation above ~750x posted. Prereg exp170_PREREG_ladder_saturation_check.md"""
import json, math, numpy as np
from scipy.stats import spearmanr
R='/workspace/master-betting/research'; SEED=170; B=4000
rows=[json.loads(l) for l in open(f'{R}/bankroll_scaling/safe_leg_requote_log.jsonl')]
import sys
CUT=sys.argv[1] if len(sys.argv)>1 else '9999'
OUT=sys.argv[2] if len(sys.argv)>2 else 'exp170_ladder_saturation_check_results.json'
new=[r for r in rows if '2026-12-01T17:45'<=str(r.get('ts_pt',''))<=CUT]
D={}
for r in new:
    if r.get('tag') and r.get('posted_mult'):
        d=D.setdefault((r['source'],r['tag']),dict(pcts=[],ts=[])); d['posted']=float(r['posted_mult']); d['n_legs']=int(r['n_legs']); d['ts'].append(r['ts_pt'])
        if r.get('pct_of_posted_quote'): d['pcts'].append(float(r['pct_of_posted_quote']))
for r in new:
    if r.get('event')=='skip' and isinstance(r.get('best'),list):
        for b in r['best']:
            k=(r['source'],b['tag'])
            if k in D and b.get('pct') is not None: D[k]['pcts'].append(float(b['pct']))
S=[dict(k=k,posted=d['posted'],legs=d['n_legs'],pct=max(d['pcts']),ts=min(d['ts'])) for k,d in D.items() if d['pcts']]
for s in S: s['q']=s['posted']*s['pct']
out={'n_rounds_total':len(D),'n_scored':len(S)}
ms=json.load(open(f'{R}/market_scout/sweep13_H17_results.json'))['rounds']
a=sorted((round(x['posted'],2),round(x['q'],3)) for x in S); b=sorted((round(x['posted'],2),round(x['q'],3)) for x in ms)
out['match_market_scout_rounds']=(a==b); out['max_abs_q_diff']=max(abs(x[1]-y[1]) for x,y in zip(a,b)) if len(a)==len(b) else None
days=sorted({s['ts'][:10] for s in S}); out['date_min']=days[0]; out['date_max']=days[-1]; out['n_days']=len(days)
P=np.array([s['posted'] for s in S]); Q=np.array([s['q'] for s in S]); L=np.array([s['legs'] for s in S]); PC=Q/P
rng=np.random.default_rng(SEED); n=len(S)
sp=lambda x,y: float(spearmanr(x,y)[0])
idx=rng.integers(0,n,(B,n))
bs=[sp(P[i],Q[i]) for i in idx]; out['S1_spearman_posted_q']=dict(rho=round(sp(P,Q),3),ci=[round(float(np.percentile(bs,2.5)),3),round(float(np.percentile(bs,97.5)),3)])
bs=[sp(P[i],PC[i]) for i in idx]; null=[sp(P,rng.permutation(Q)/P) for _ in range(5000)]
out['S2_spearman_posted_q_over_posted']=dict(rho=round(sp(P,PC),3),ci=[round(float(np.percentile(bs,2.5)),3),round(float(np.percentile(bs,97.5)),3)],shuffle_null_median=round(float(np.median(null)),3),shuffle_null_95=[round(float(np.percentile(null,2.5)),3),round(float(np.percentile(null,97.5)),3)])
bk={}
for nm,lo,hi in (('<300',0,300),('300-750',300,750),('750-1500',750,1500),('>=1500',1500,1e9)):
    m=(P>=lo)&(P<hi); bk[nm]=dict(n=int(m.sum()),median_q=round(float(np.median(Q[m])),1) if m.any() else None,median_pct=round(float(np.median(PC[m])),3) if m.any() else None,max_q=round(float(Q[m].max()),1) if m.any() else None)
out['S3_buckets']=bk; out['S4_q_ge_1000']=int((Q>=1000).sum()); out['max_q']=round(float(Q.max()),1)
def slope(m,ii=None):
    x=np.log(P[m]); y=np.log(Q[m]); return float(np.polyfit(x,y,1)[0])
hi=P>=750; Ph,Qh,Lh=P[hi],Q[hi],L[hi]; nh=hi.sum()
sl=[]; ih=rng.integers(0,nh,(B,nh))
for i in ih:
    if np.ptp(np.log(Ph[i]))>0: sl.append(float(np.polyfit(np.log(Ph[i]),np.log(Qh[i]),1)[0]))
ci=[round(float(np.percentile(sl,2.5)),3),round(float(np.percentile(sl,97.5)),3)]
verd='SATURATED' if ci[1]<0.5 else 'NOT SATURATED' if ci[0]>0.5 else 'INCONCLUSIVE'
out['S5_slope_logq_logposted_ge750']=dict(n=int(nh),slope=round(slope(hi),3),ci=ci,verdict=verd,confidence='LOW (n<30)')
lo_=P<750; sl2=[]; il=rng.integers(0,lo_.sum(),(B,lo_.sum())); Pl,Ql=P[lo_],Q[lo_]
for i in il: sl2.append(float(np.polyfit(np.log(Pl[i]),np.log(Ql[i]),1)[0]))
out['desc_slope_lt750']=dict(n=int(lo_.sum()),slope=round(slope(lo_),3),ci=[round(float(np.percentile(sl2,2.5)),3),round(float(np.percentile(sl2,97.5)),3)])
out['desc_spearman_posted_q_within_ge750']=round(sp(Ph,Qh),3); out['desc_spearman_legs_q_within_ge750']=dict(rho=round(sp(Lh,Qh),3),n=int(nh))
out['desc_legs_split_ge750']=dict(le20=dict(n=int((Lh<=20).sum()),median_q=round(float(np.median(Qh[Lh<=20])),1)),gt20=dict(n=int((Lh>20).sum()),median_q=round(float(np.median(Qh[Lh>20])),1)))
cuts=np.percentile(P,[100/3,200/3]); out['terciles_cut_points_posted']=[round(float(c),1) for c in cuts]
t=np.digitize(P,cuts); out['terciles']={f'T{j+1}':dict(n=int((t==j).sum()),posted_range=[round(float(P[t==j].min()),1),round(float(P[t==j].max()),1)],median_q=round(float(np.median(Q[t==j])),1),median_pct=round(float(np.median(PC[t==j])),3),median_legs=float(np.median(L[t==j]))) for j in range(3)}
json.dump(out,open('/workspace/master-betting/research/strategy_lab/'+OUT,'w'),indent=1)

