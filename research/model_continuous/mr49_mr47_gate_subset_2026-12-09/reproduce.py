#!/usr/bin/env python3
"""MR-49: gate-subset recheck of MR-47. Follows PREREG.md. Reads F_legs.csv as committed; no live files."""
import csv,json,sys,math,collections,numpy as np
from scipy.stats import norm
sys.dont_write_bytecode=True
R='/workspace/master-betting/research/model_continuous/'; MY=R+'mr49_mr47_gate_subset_2026-12-09/'
SEED=20261203;B=2000
rows=list(csv.DictReader(open(R+'mr47_cbb_blowout_spread_no_2026-12-09/F_legs.csv')))
NUM=['X','S','c','ask','bid','p_pre','p_anch','raw','p_ladder','mid','y','S_fit','sd_fit','npts','margin']
for r in rows:
    for k in NUM: r[k]=float(r[k]) if r[k]!='' else None
n0=len(rows); rows=[r for r in rows if r['y'] is not None and r['p_ladder'] is not None]
OUT=dict(n_rows=n0,n_used=len(rows),games=len({r['gid'] for r in rows}))
name=lambda r:r['t'].split('-',1)[1]
def boot_mean(vals,games,mode='leg',seed=SEED):
    v=np.asarray(vals,float); gs=sorted(set(games)); gi={g:i for i,g in enumerate(gs)}; k=np.array([gi[g] for g in games])
    S=np.bincount(k,weights=v,minlength=len(gs)); N=np.bincount(k,minlength=len(gs)).astype(float)
    rng=np.random.default_rng(seed); idx=rng.integers(0,len(gs),(B,len(gs)))
    if mode=='leg': m=S[idx].sum(1)/N[idx].sum(1); pt=v.mean()
    else: gm=S/N; m=gm[idx].mean(1); pt=gm.mean()
    return [round(float(pt),4),round(float(np.percentile(m,2.5)),4),round(float(np.percentile(m,97.5)),4)]
def stat(rs,f,mode='leg'):
    if not rs: return None
    return boot_mean([f(r) for r in rs],[r['gid'] for r in rs],mode)
def ll(p,y):
    p=min(max(p,1e-6),1-1e-6); return -(y*math.log(p)+(1-y)*math.log(1-p))
def summarize(rs):
    if not rs: return dict(n=0)
    o=dict(n=len(rs),games=len({r['gid'] for r in rs}),hit=round(float(np.mean([r['y'] for r in rs])),4))
    for k in ('ask','p_anch','p_ladder','mid','p_pre'): o['mean_'+k]=round(float(np.mean([r[k] for r in rs])),4)
    o['hit_minus_ask_pp']=[round(100*x,2) for x in stat(rs,lambda r:r['y']-r['ask'])]
    o['hit_minus_p_anch_pp']=[round(100*x,2) for x in stat(rs,lambda r:r['y']-r['p_anch'])]
    o['hit_minus_p_ladder_pp']=[round(100*x,2) for x in stat(rs,lambda r:r['y']-r['p_ladder'])]
    o['hit_minus_mid_pp']=[round(100*x,2) for x in stat(rs,lambda r:r['y']-r['mid'])]
    o['anch_minus_ladder_pp_leg']=[round(100*x,2) for x in stat(rs,lambda r:r['p_anch']-r['p_ladder'],'leg')]
    o['anch_minus_ladder_pp_gamemean']=[round(100*x,2) for x in stat(rs,lambda r:r['p_anch']-r['p_ladder'],'game')]
    o['share_legs_anch_gt_ladder']=round(float(np.mean([r['p_anch']>r['p_ladder'] for r in rs])),3)
    gg=collections.defaultdict(list)
    for r in rs: gg[r['gid']].append(r['p_anch']-r['p_ladder'])
    o['share_games_gap_gt0']=round(float(np.mean([np.mean(v)>0 for v in gg.values()])),3)
    o['anch_minus_ask_pp']=[round(100*x,2) for x in stat(rs,lambda r:r['p_anch']-r['ask'])]
    o['ladder_minus_ask_pp']=[round(100*x,2) for x in stat(rs,lambda r:r['p_ladder']-r['ask'])]
    o['mid_minus_ask_pp']=[round(100*x,2) for x in stat(rs,lambda r:r['mid']-r['ask'])]
    for nm,fa,fb in (('Brier anch-ladder',lambda r:(r['p_anch']-r['y'])**2,lambda r:(r['p_ladder']-r['y'])**2),
                     ('Brier anch-ask',lambda r:(r['p_anch']-r['y'])**2,lambda r:(r['ask']-r['y'])**2),
                     ('Brier ladder-ask',lambda r:(r['p_ladder']-r['y'])**2,lambda r:(r['ask']-r['y'])**2),
                     ('LL anch-ladder',lambda r:ll(r['p_anch'],r['y']),lambda r:ll(r['p_ladder'],r['y'])),
                     ('LL anch-ask',lambda r:ll(r['p_anch'],r['y']),lambda r:ll(r['ask'],r['y'])),
                     ('LL ladder-ask',lambda r:ll(r['p_ladder'],r['y']),lambda r:ll(r['ask'],r['y']))):
        o[nm]=[round(x,4) for x in stat(rs,lambda r:fa(r)-fb(r))]
    return o
inband=lambda r:0.85<=r['ask']<0.95
gate=lambda r:inband(r) and r['ask']<r['p_anch']<=r['ask']+0.05
G12=[r for r in rows if gate(r)]
OUT['GATE12_legs']=[name(r) for r in G12]
OUT['listed_by_blindspots']=['VCU41','DUKE50','DUKE45','HP46','HP41','ASU37','WASH37','DEP47','MICH22','MARQ50','XAV49','XAV44']
OUT['legs_match_blindspots']=sorted(x.split('-')[-1] if False else x for x in [name(r).split('-')[-1] for r in G12])==sorted(OUT['listed_by_blindspots'])
# real gate09 dedupe within F_legs: one rung per game, highest p_anch then higher ask
byg=collections.defaultdict(list)
for r in G12: byg[r['gid']].append(r)
GREAL=[max(v,key=lambda r:(r['p_anch'],r['ask'])) for v in byg.values()]
ROWS={'ALL F_legs (POP89)':rows,
 'F1 registered (src=book, X-S>=15)':[r for r in rows if r['src']=='book' and r['X']-r['S']>=15],
 'GATE12 (primary)':G12,'GATE_REAL (one rung/game)':GREAL,
 'GATE12 book-S only':[r for r in G12 if r['src']=='book'],
 'GATE12 minus MARQ50':[r for r in G12 if not r['t'].endswith('MARQ50')],
 'BAND_REJ (same ask band, gate rejects)':[r for r in rows if inband(r) and not gate(r)],
 'BAND all (ask .85-.95)':[r for r in rows if inband(r)],
 'LAD_SEL (ask<p_ladder<=ask+.05)':[r for r in rows if inband(r) and r['ask']<r['p_ladder']<=r['ask']+0.05],
 'MID_SEL (ask<mid<=ask+.05)':[r for r in rows if inband(r) and r['ask']<r['mid']<=r['ask']+0.05],
 'DEC09-only GATE12':[r for r in G12 if r['pool']=='dec09_hp']}
OUT['rows']={k:summarize(v) for k,v in ROWS.items()}
OUT['GATE12_pool_counts']=dict(collections.Counter(r['pool'] for r in G12))
# mirror comparators
def mirror(rs,f): return None if not rs else [round(100*x,2) for x in stat(rs,f)]
OUT['mirror']=dict(
 gate12_anch_minus_ladder=mirror(G12,lambda r:r['p_anch']-r['p_ladder']),
 lad_sel_ladder_minus_anch=mirror(ROWS['LAD_SEL (ask<p_ladder<=ask+.05)'],lambda r:r['p_ladder']-r['p_anch']),
 lad_sel_ladder_minus_ask=mirror(ROWS['LAD_SEL (ask<p_ladder<=ask+.05)'],lambda r:r['p_ladder']-r['ask']),
 mid_sel_mid_minus_anch=mirror(ROWS['MID_SEL (ask<mid<=ask+.05)'],lambda r:r['mid']-r['p_anch']),
 mid_sel_ladder_minus_anch=mirror(ROWS['MID_SEL (ask<mid<=ask+.05)'],lambda r:r['p_ladder']-r['p_anch']),
 mid_sel_anch_minus_ladder=mirror(ROWS['MID_SEL (ask<mid<=ask+.05)'],lambda r:r['p_anch']-r['p_ladder']),
 gate12_anch_minus_ask=mirror(G12,lambda r:r['p_anch']-r['ask']),
 gate12_ladder_minus_ask=mirror(G12,lambda r:r['p_ladder']-r['ask']),
 gate12_mid_minus_ask=mirror(G12,lambda r:r['mid']-r['ask']))
# ladder-centre decomposition
chk=max(abs(r['p_ladder']-norm.cdf((r['X']-r['S_fit'])/r['sd_fit'])) for r in rows); OUT['ladder_formula_max_abs_dev']=float(chk)
def p_sd(r,sd): return float(norm.cdf((r['X']-r['S_fit'])/sd))
dev=[abs(r['p_anch']-min(r['p_pre'],p_sd(r,11.1734))) for r in rows]
OUT['approx_anchor_dev']=dict(max_all=round(float(max(dev)),4),max_gate12=round(max(abs(r['p_anch']-min(r['p_pre'],p_sd(r,11.1734))) for r in G12),4),
   n_gt_0p01=int(sum(d>0.01 for d in dev)), mean_abs_gate12=round(float(np.mean([abs(r['p_anch']-min(r['p_pre'],p_sd(r,11.1734))) for r in G12])),4))
for r in rows: r['_sdpart']=p_sd(r,11.1734)-r['p_ladder']; r['_rest']=r['p_anch']-r['_sdpart']-r['p_ladder']
OUT['decomp_gate12_pp']=dict(sd_part=mirror(G12,lambda r:r['_sdpart']),remainder=mirror(G12,lambda r:r['_rest']),total=mirror(G12,lambda r:r['p_anch']-r['p_ladder']))
OUT['decomp_pop_pp']=dict(sd_part=mirror(rows,lambda r:r['_sdpart']),remainder=mirror(rows,lambda r:r['_rest']))
OUT['gate12_regime']=dict(share_absS_fit_ge15=round(float(np.mean([abs(r['S_fit'])>=15 for r in G12])),3),
   n_absS_fit_ge15=int(sum(abs(r['S_fit'])>=15 for r in G12)),
   share_absS_ge15=round(float(np.mean([abs(r['S'])>=15 for r in G12])),3),n_absS_ge15=int(sum(abs(r['S'])>=15 for r in G12)),
   pop_share_absS_fit_ge15=round(float(np.mean([abs(r['S_fit'])>=15 for r in rows])),3),
   sd_fit_gate12_mean=round(float(np.mean([r['sd_fit'] for r in G12])),2),sd_fit_pop_mean=round(float(np.mean([r['sd_fit'] for r in rows])),2))
# wider sd counterfactual (registered approximation)
OUT['wider_sd']={}
for sd in (11.1734,12.0,12.5):
    P=lambda r:min(r['p_pre'],p_sd(r,sd))
    rs2=[dict(r,p_anch=P(r)) for r in rows]; g2=[r for r in rs2 if gate(r)]
    ent=dict(n=len(g2),games=len({r['gid'] for r in g2}),legs=[name(r).split('-')[-1] for r in g2])
    if g2:
        ent['anch_minus_ladder_pp_leg']=[round(100*x,2) for x in stat(g2,lambda r:r['p_anch']-r['p_ladder'])]
        ent['hit']=round(float(np.mean([r['y'] for r in g2])),4); ent['mean_ask']=round(float(np.mean([r['ask'] for r in g2])),4); ent['mean_p']=round(float(np.mean([r['p_anch'] for r in g2])),4); ent['mean_ladder']=round(float(np.mean([r['p_ladder'] for r in g2])),4)
    # same 12 legs repriced (no re-gating)
    ent['orig12_repriced_gap_pp']=[round(100*x,2) for x in stat([dict(r,p_anch=P(r)) for r in G12],lambda r:r['p_anch']-r['p_ladder'])]
    ent['orig12_repriced_hit_minus_p_pp']=[round(100*x,2) for x in stat([dict(r,p_anch=P(r)) for r in G12],lambda r:r['y']-r['p_anch'])]
    OUT['wider_sd'][str(sd)]=ent
# pop-level wider-sd (all F_legs, gap)
OUT['wider_sd_pop_gap_pp']={str(sd):mirror([dict(r,p_anch=min(r['p_pre'],p_sd(r,sd))) for r in rows],lambda r:r['p_anch']-r['p_ladder']) for sd in (11.1734,12.0,12.5)}
# real-gate comparison: dec09 rows vs fw_pool pre
fw={l['t']:l for l in json.load(open('/workspace/master-betting/research/live_snipe/dec09_hp/fw_pool.json'))['legs']}
cmp=[]
for r in rows:
    if r['pool']=='dec09_hp' and r['t'] in fw:
        cmp.append((name(r).split('-')[-1],r['ask'],fw[r['t']]['ask'],round(r['p_anch'],4),round(fw[r['t']]['pre'],4),fw[r['t']]['src']))
OUT['dec09_F_vs_fwpool']=dict(n_dec09_rows=sum(r['pool']=='dec09_hp' for r in rows),n_in_fwpool=len(cmp),max_abs_p_diff=max([abs(a[3]-a[4]) for a in cmp]) if cmp else None,max_abs_ask_diff=max([abs(a[1]-a[2]) for a in cmp]) if cmp else None,rows=cmp)
# actual gate09 admitted (fw_pool_g) membership in F_legs
gg=json.load(open('/workspace/master-betting/research/live_snipe/dec09_hp/fw_pool_g.json'))['legs']; inF={r['t'] for r in rows}
OUT['gate09_actual_in_F']=dict(admitted=[l['t'].split('-')[-1] for l in gg],in_F_legs=[l['t'].split('-')[-1] for l in gg if l['t'] in inF])
# gate rule replica check: apply gate09 numeric conditions to the dec09 fw_pool legs using pool pre, compare to fw_pool_g
fwl=json.load(open('/workspace/master-betting/research/live_snipe/dec09_hp/fw_pool.json'))['legs']
num=[l['t'].split('-')[-1] for l in fwl if l['src']=='model' and 0.85<=l['ask']<0.95 and l['ask']<l['pre']<=l['ask']+0.05]
OUT['gate09_numeric_on_fwpool']=dict(n_numeric_pass=len(num),legs=num,after_dedupe_n=len(gg))
# legs table
with open(MY+'gate12_legs.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['leg','gid','pool','src','X','S','S_fit','sd_fit','ask','mid','p_pre','p_anch','p_ladder','anch_minus_ladder','y','margin'])
    for r in sorted(G12,key=lambda r:r['pool']): w.writerow([name(r),r['gid'],r['pool'],r['src'],r['X'],round(r['S'],2),round(r['S_fit'],2),round(r['sd_fit'],2),r['ask'],round(r['mid'],4),round(r['p_pre'],4),round(r['p_anch'],4),round(r['p_ladder'],4),round(r['p_anch']-r['p_ladder'],4),int(r['y']),r['margin']])
json.dump(OUT,open(MY+'results.json','w'),indent=1)
print(json.dumps(OUT,indent=1))
