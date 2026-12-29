#!/usr/bin/env python3
"""MR-49 EXPLORATORY (not in PREREG; labelled as such): (1) placebo selection nulls for the gate rule, (2) Dec 9 completed with now-finalized games."""
import csv,json,sys,copy,glob,numpy as np
from scipy.stats import norm
sys.dont_write_bytecode=True
ROOT='/workspace/master-betting'; R=ROOT+'/research/model_continuous/'; MY=R+'mr49_mr47_gate_subset_2026-12-09/'; M48=R+'mr48_dec09_scoring_2026-12-09/'
sys.path.insert(0,ROOT)
from research.cbb import market_anchor as MA
SEED=20261203;B=2000
rows=list(csv.DictReader(open(R+'mr47_cbb_blowout_spread_no_2026-12-09/F_legs.csv')))
for r in rows:
    for k in ['X','S','ask','p_pre','p_anch','p_ladder','mid','y','S_fit','sd_fit']: r[k]=float(r[k])
band=[r for r in rows if 0.85<=r['ask']<0.95]
ask=np.array([r['ask'] for r in band]); pa=np.array([r['p_anch'] for r in band]); pl=np.array([r['p_ladder'] for r in band])
res_all=np.array([r['p_anch']-r['p_ladder'] for r in rows])
rng=np.random.default_rng(SEED)
OUT={}
obs=(pa-pl)[(pa>ask)&(pa<=ask+0.05)]
OUT['observed_gate12_gap_pp']=round(100*float(obs.mean()),2); OUT['n_band']=len(band)
def run(draw):
    means=[];ns=[]
    for _ in range(B):
        pf=draw(); m=(pf>ask)&(pf<=ask+0.05); ns.append(int(m.sum()))
        if m.sum(): means.append(float((pf-pl)[m].mean()))
    return dict(reps_with_selection=len(means),mean_selected_n=round(float(np.mean(ns)),2),mean_gap_pp=round(100*float(np.mean(means)),2),p2_5=round(100*float(np.percentile(means,2.5)),2),p97_5=round(100*float(np.percentile(means,97.5)),2),
                share_reps_gap_ge_observed=round(float(np.mean(np.array(means)>=obs.mean())),3))
OUT['null_ladder_plus_resampled_residual (biased, pop mean %.2fpp)'%(100*res_all.mean())]=run(lambda: pl+rng.choice(res_all,len(pl)))
OUT['null_ladder_plus_centered_residual']=run(lambda: pl+rng.choice(res_all-res_all.mean(),len(pl)))
OUT['null_permute_p_anch_within_band']=run(lambda: rng.permutation(pa))
OUT['gate12_anch_minus_ask_pp']=round(100*float((pa-ask)[(pa>ask)&(pa<=ask+0.05)].mean()),2)
OUT['gate12_ladder_minus_ask_pp']=round(100*float((pl-ask)[(pa>ask)&(pa<=ask+0.05)].mean()),2)
# ---- Dec 9 completed: all finalized Dec 9 F1-type legs from the committed cbbpool snapshot
HP=ROOT+'/research/live_snipe/dec09_hp/'
C=json.load(open(HP+'cbbpool.json')); Ca=copy.deepcopy(C); MA.apply(Ca); CA={(c['t'],c['bet_side']):c for c in Ca}
L=json.load(open(M48+'ladder_fits_dec09.json'))
RES={}
for f in glob.glob(M48+'raw/events/*.json'):
    for m in json.load(open(f))['markets']: RES[m['ticker']]=(m['status'],m['result'])
Fset={r['t'] for r in rows if r['pool']=='dec09_hp'}
new=[]
for c in C:
    if c['bet_side']!='no' or c.get('mkt')!='SPREAD' or c.get('book_home_spread') is None or c['t'] not in L: continue
    hs=c['book_home_spread']; line=-hs if c['side']=='home' else hs
    if line<=0 or c['X']-abs(hs)<15: continue
    st,rs=RES.get(c['t'],(None,None))
    if st not in ('finalized','settled') or rs not in ('yes','no'): continue
    a=CA[(c['t'],'no')]
    new.append(dict(t=c['t'],gid=str(c['game']),ask=c['ask'],mid=(c['no_ask']+c['no_bid'])/2,p_pre=c['p_cal'],p_anch=a['p_cal'],p_ladder=L[c['t']]['p_ladder_no'],y=float(rs=='no'),in_F=c['t'] in Fset))
OUT['dec09_complete_F1like']=dict(n=len(new),games=len({r['gid'] for r in new}),in_original_F_legs=sum(r['in_F'] for r in new),F_legs_dec09_rows=len(Fset),
   F_legs_dec09_not_in_complete=sorted(Fset-{r['t'] for r in new}))
# cross-check shared rows
F={r['t']:r for r in rows if r['pool']=='dec09_hp'}
OUT['crosscheck_shared_rows']=dict(n=sum(r['in_F'] for r in new),max_abs_p_anch=max([abs(r['p_anch']-F[r['t']]['p_anch']) for r in new if r['in_F']] or [0]),max_abs_p_ladder=max([abs(r['p_ladder']-F[r['t']]['p_ladder']) for r in new if r['in_F']] or [0]),max_abs_ask=max([abs(r['ask']-F[r['t']]['ask']) for r in new if r['in_F']] or [0]))
def bm(v,g):
    v=np.asarray(v,float); gs=sorted(set(g)); gi={x:i for i,x in enumerate(gs)}; k=np.array([gi[x] for x in g]); S=np.bincount(k,weights=v,minlength=len(gs)); N=np.bincount(k,minlength=len(gs)).astype(float)
    idx=np.random.default_rng(SEED).integers(0,len(gs),(B,len(gs))); m=S[idx].sum(1)/N[idx].sum(1); return [round(100*float(v.mean()),2),round(100*float(np.percentile(m,2.5)),2),round(100*float(np.percentile(m,97.5)),2)]
g=[r for r in new if 0.85<=r['ask']<0.95 and r['ask']<r['p_anch']<=r['ask']+0.05]
OUT['dec09_complete_gate']=dict(n=len(g),games=len({r['gid'] for r in g}),legs=[r['t'].split('-')[-1] for r in g],hit=round(float(np.mean([r['y'] for r in g])),3),
   anch_minus_ladder_pp=bm([r['p_anch']-r['p_ladder'] for r in g],[r['gid'] for r in g]),anch_minus_ask_pp=bm([r['p_anch']-r['ask'] for r in g],[r['gid'] for r in g]),
   ladder_minus_ask_pp=bm([r['p_ladder']-r['ask'] for r in g],[r['gid'] for r in g]),hit_minus_ask_pp=bm([r['y']-r['ask'] for r in g],[r['gid'] for r in g]),
   hit_minus_ladder_pp=bm([r['y']-r['p_ladder'] for r in g],[r['gid'] for r in g]),hit_minus_p_anch_pp=bm([r['y']-r['p_anch'] for r in g],[r['gid'] for r in g]))
OUT['dec09_complete_pop']=dict(n=len(new),anch_minus_ladder_pp=bm([r['p_anch']-r['p_ladder'] for r in new],[r['gid'] for r in new]),hit=round(float(np.mean([r['y'] for r in new])),3),hit_minus_ask_pp=bm([r['y']-r['ask'] for r in new],[r['gid'] for r in new]))
# gate09 as actually run on the 14:20 fw_pool_g (spread NO all): all 7, now complete
fw={l['t']:l for l in json.load(open(HP+'fw_pool.json'))['legs']}; gg=json.load(open(HP+'fw_pool_g.json'))['legs']
a7=[]
for l in gg:
    a7.append(dict(t=l['t'],gid=l['game'],ask=l['ask'],p_anch=l['pre'],p_ladder=L[l['t']]['p_ladder_no'],y=float(RES[l['t']][1]=='no')))
OUT['actual_gate09_7legs']=dict(n=7,hit=round(float(np.mean([r['y'] for r in a7])),3),anch_minus_ladder_pp=bm([r['p_anch']-r['p_ladder'] for r in a7],[r['gid'] for r in a7]),anch_minus_ask_pp=bm([r['p_anch']-r['ask'] for r in a7],[r['gid'] for r in a7]),ladder_minus_ask_pp=bm([r['p_ladder']-r['ask'] for r in a7],[r['gid'] for r in a7]),
   hit_minus_ask_pp=bm([r['y']-r['ask'] for r in a7],[r['gid'] for r in a7]),hit_minus_ladder_pp=bm([r['y']-r['p_ladder'] for r in a7],[r['gid'] for r in a7]))
json.dump(OUT,open(MY+'exploratory_results.json','w'),indent=1)
print(json.dumps(OUT,indent=1))
