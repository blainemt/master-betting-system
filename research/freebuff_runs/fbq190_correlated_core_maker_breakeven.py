#!/usr/bin/env python3
"""FBQ-190: Same-player correlated 2/3-leg cores: exact maker haircut break-even H*.
Read-only inputs: fs_nba_base.parquet, fs_nfl_contracts_features.parquet, rfq_fills.csv.
Outputs: fbq190_correlated_core_maker_breakeven.{json,md} + cells csv (small).
Economics (per $1-payout contract): cost(H)=prod_p/H, prod_p=prod of no-vig leg probs.
  ROI_taker(H) = (q - E[cost+fee_taker(cost)])/E[cost+fee], fee=ceil(0.07*p*(1-p)*100)/100.
  H* solves ROI=0. No-fee H*=E[prod]/q = 1/J_model. Observed haircut H_obs from rfq_fills K<=6.
"""
import json, math, itertools
import numpy as np, pandas as pd
from pathlib import Path

ROOT = Path('/workspace/master-betting/research/freebuff_runs')
SEED, B = 190, 1000
rng = np.random.default_rng(SEED)
H_GRID = [0.65,0.70,0.75,0.80,0.85,0.90,0.95]

def fee(p, coef):
    p = np.asarray(p, float)
    out = np.ceil(coef*p*(1-p)*100 - 1e-12)/100.0
    return np.where((p>0)&(p<1), out, 0.0)

def roi_at(hit, prod, H, coef):
    c = prod/H
    cf = c + fee(c, coef)
    return (hit.mean()-cf.mean())/cf.mean(), cf.mean()

def hstar_exact(hit, prod, coef):
    lo, hi = 0.05, 2.0
    def f(H):
        r,_ = roi_at(hit, prod, H, coef); return r
    if f(hi) < 0: return np.nan
    for _ in range(60):
        mid = 0.5*(lo+hi)
        if f(mid) >= 0: hi = mid
        else: lo = mid
    return 0.5*(lo+hi)

def boot_cluster(cl_sums, cl_keys, col_idx, hit_i, prod_i, extra):
    """cl_sums: (nclust,k) sums. extra: dict name->(cluster_sum_vector, per-ticket fn?) handled outside.
    Returns bootstrap totals (B,k) via resampling clusters."""
    ncl = cl_sums.shape[0]
    idx = rng.integers(0, ncl, size=(B, ncl))
    # counts matrix multiplication
    counts = np.zeros((B, ncl))
    for b in range(B):
        u,c = np.unique(idx[b], return_counts=True); counts[b,u] = c
    return counts @ cl_sums

# ---------- RFQ observed haircuts ----------
r = pd.read_csv(ROOT/'rfq_fills.csv', low_memory=False)
r['haircut'] = r['allin_mult']/r['posted_mult']
sub = r[r.n_legs<=6].copy()
h_by_k = sub.groupby('n_legs')['haircut'].agg(['count','mean','min','max']).to_dict('index')
H_K2 = float(sub[sub.n_legs==2]['haircut'].mean()) if (sub.n_legs==2).any() else np.nan
H_K4 = float(sub[sub.n_legs==4]['haircut'].mean()) if (sub.n_legs==4).any() else np.nan
H_K26 = float(sub['haircut'].mean())  # K<=6 pooled mean
H_OBS = {2: H_K2, 3: float(np.nanmean([H_K2,H_K4]))}  # 3-leg: interp K2/K4 (documented)
print('RFQ haircuts K<=6:', h_by_k, 'H_K2',H_K2,'H_K4',H_K4,'H_obs3',H_OBS[3])

# ---------- Load panels (main lines only, one row per line) ----------
nba = pd.read_parquet(ROOT/'fs_nba_base.parquet', columns=['gid','pid','date_et','season','stat','line','actual','over','nv_over'])
nba = nba.rename(columns={'date_et':'date'})
nba['p_over'] = nba['nv_over']; nba['hit_over'] = nba['over'].astype(int)
nba['md'] = nba['date'].astype(str).str[5:10]
nba = nba[~nba['md'].isin(['11-28','11-29'])].copy()

nfl = pd.read_parquet(ROOT/'fs_nfl_contracts_features.parquet',
    columns=['gid','pid','date','season','market','line','actual','y','over_decimal','under_decimal','modal'])
nfl = nfl[nfl['modal']==True].copy()
po = 1/nfl['over_decimal']; pu = 1/nfl['under_decimal']
nfl['p_over'] = po/(po+pu); nfl['hit_over'] = nfl['y'].astype(int)
mmap = {'player_receptions':'rec','player_reception_yds':'recyds','player_rush_yds':'rushyds'}
nfl['stat'] = nfl['market'].map(mmap); nfl['season'] = nfl['season'].astype(str)
nfl['date'] = pd.to_datetime(nfl['date']).dt.date.astype(str)
nfl['md'] = nfl['date'].str[5:10]
nfl = nfl[~nfl['md'].isin(['11-28','11-29'])].copy()
print('nba rows', len(nba), 'nfl main rows', len(nfl))

def pivot(df, sport):
    # one row per (gid,pid,stat) guaranteed by main-line filter / base construction
    d = df.drop_duplicates(['gid','pid','stat'])
    p = d.pivot_table(index=['gid','pid','date','season'], columns='stat', values='p_over', aggfunc='first')
    h = d.pivot_table(index=['gid','pid','date','season'], columns='stat', values='hit_over', aggfunc='first')
    return p, h

PN, HN = pivot(nba,'NBA'); PF, HF = pivot(nfl,'NFL')
print('NBA pivot', PN.shape, 'NFL pivot', PF.shape)

# ---------- Core enumeration ----------
def sides2(a_side, b_side):
    return (a_side, b_side)
cells_spec = []  # (sport, name, stats tuple, side pattern str, gated bool)
nba_pairs = [('pts','reb'),('pts','ast'),('pts','tpm'),('reb','ast'),('reb','tpm'),('ast','tpm')]
for a,b in nba_pairs:
    for pat in ['OO','UU','OU','UO']:
        cells_spec.append(('NBA', f'{a}_{b}_{pat}', P1:=None))
cells_spec = []
for a,b in nba_pairs:
    for si,pat in enumerate(['OO','UU','OU','UO']):
        cells_spec.append(dict(sport='NBA', core=f'{a}+{b}', stats=(a,b), pat=pat, gated=False))
for trio in [('pts','reb','ast'),('pts','reb','tpm'),('pts','ast','tpm'),('reb','ast','tpm')]:
    for pat in ['OOO','UUU']:
        cells_spec.append(dict(sport='NBA', core='+'.join(trio), stats=trio, pat=pat, gated=False))
# gated (GH-008-style high-prob) subset: all legs p_side>=0.60, OO/UU 2-leg only
for a,b in nba_pairs:
    for pat in ['OO','UU']:
        cells_spec.append(dict(sport='NBA', core=f'{a}+{b}', stats=(a,b), pat=pat, gated=True))
nfl_pairs = [('rec','recyds'),('recyds','rushyds'),('rec','rushyds')]
for a,b in nfl_pairs:
    for pat in ['OO','UU','OU','UO']:
        cells_spec.append(dict(sport='NFL', core=f'{a}+{b}', stats=(a,b), pat=pat, gated=False))
cells_spec.append(dict(sport='NFL', core='rec+recyds+rushyds', stats=('rec','recyds','rushyds'), pat='OOO', gated=False))
cells_spec.append(dict(sport='NFL', core='rec+recyds+rushyds', stats=('rec','recyds','rushyds'), pat='UUU', gated=False))
for pat in ['OO','UU']:
    cells_spec.append(dict(sport='NFL', core='rec+recyds', stats=('rec','recyds'), pat=pat, gated=True))
print('core specs:', len(cells_spec))

FOLDS = {'NBA': {'F1':'2024-25','F2':'2025-26'}, 'NFL': {'F1':'2024','F2':'2025'}}
TRAIN = {'NBA': {'F1':['2023-24'],'F2':['2023-24','2024-25']}, 'NFL': {'F1':['2023'],'F2':['2023','2024']}}

def leg_arrays(P,H, stats, pat, season_val):
    idx = P.reset_index()
    m = (idx['season']==season_val)
    for s in stats: m &= idx[s].notna()
    idx = idx[m]
    hidx = H.reset_index()[['gid','pid','date','season']].copy()
    # align H to P index order via merge on keys (tickets already filtered by P presence; require H present too)
    key = ['gid','pid','date','season']
    mm = idx[key+list(stats)].merge(H.reset_index()[key+list(stats)], on=key, suffixes=('_p','_h'), how='inner')
    prod = np.ones(len(mm)); hit = np.ones(len(mm), int); marg_hit=[]; marg_p=[]
    gate_ok = np.ones(len(mm), bool)
    for j,(s,ps) in enumerate(zip(stats,pat)):
        p_over = mm[f'{s}_p'].to_numpy(float); h_over = mm[f'{s}_h'].to_numpy(float)
        p_side = p_over if ps=='O' else 1-p_over
        h_side = h_over.astype(int) if ps=='O' else 1-h_over.astype(int)
        prod *= p_side; hit *= h_side
        marg_hit.append(h_side.mean()); marg_p.append(p_side.mean())
        gate_ok &= (p_side>=0.60)
    return mm, prod, hit, marg_hit, marg_p, gate_ok

results = []
for spec in cells_spec:
    P,Hh = (PN,HN) if spec['sport']=='NBA' else (PF,HF)
    K = len(spec['stats']); hobs = H_OBS.get(K, H_K26)
    for fold in ['F1','F2']:
        mm, prod, hit, mh, mp, gate_ok = leg_arrays(P,Hh, spec['stats'], spec['pat'], FOLDS[spec['sport']][fold])
        if spec['gated']:
            keep = gate_ok
            mm = mm[keep].reset_index(drop=True); prod=prod[keep]; hit=hit[keep]
            mh=[x for x in mh]; mp=[x for x in mp]  # marginals reported ungated-conditional approx (n/a gated recompute below)
        n = len(hit)
        if n < 30 or hit.sum()==0:
            results.append(dict(**spec, fold=fold, n=int(n), skip=True)); continue
        q = float(hit.mean()); mprod = float(prod.mean())
        jmodel = q/mprod if mprod>0 else np.nan
        jfreq = q/float(np.prod(mh)) if np.prod(mh)>0 else np.nan
        hoverp = float(np.mean(hit/np.maximum(prod,1e-12)))
        roi_t_obs,_ = roi_at(hit.astype(float), prod, hobs, 0.07)
        roi_m_obs,_ = roi_at(hit.astype(float), prod, hobs, 0.0175)
        roi_m0_obs,_ = roi_at(hit.astype(float), prod, hobs, 0.0)
        hs_t = hstar_exact(hit.astype(float), prod, 0.07)
        hs_m = hstar_exact(hit.astype(float), prod, 0.0175)
        hs_0 = hstar_exact(hit.astype(float), prod, 0.0)
        grid_t = {str(h): float(roi_at(hit.astype(float), prod, h, 0.07)[0]) for h in H_GRID}
        # cluster bootstrap (gid & date): sums per cluster
        cf_t = prod/hobs + fee(prod/hobs, 0.07)
        dfc = pd.DataFrame({'gid':mm['gid'].astype(str).values,'date':mm['date'].astype(str).values,
                            'hit':hit.astype(float),'prod':prod,'cf':cf_t,'prod2':prod**2,'hop':hit/np.maximum(prod,1e-12)})
        def boot(col):
            g = dfc.groupby(col)[['hit','prod','prod2','cf','hop']].sum()
            nn = dfc.groupby(col).size().to_numpy(float)
            S = np.column_stack([g['hit'].to_numpy(), g['prod'].to_numpy(), g['prod2'].to_numpy(), g['cf'].to_numpy(), g['hop'].to_numpy(), nn])
            counts = np.zeros((B, S.shape[0]))
            idxr = rng.integers(0, S.shape[0], size=(B, S.shape[0]))
            for b_ in range(B):
                u,c = np.unique(idxr[b_], return_counts=True); counts[b_,u]=c
            T = counts @ S  # B x 6 totals
            n_ = T[:,4+1]; qq=T[:,0]/n_; mp_=T[:,1]/n_
            # continuous-fee H* (quadratic in x=1/H): E[hit]=x*Ep + a*(x*Ep - x^2*Ep2), a=coef; solve for x
            def hs_cont(a):
                Ep=mp_; Ep2=T[:,2]/n_; Eh=qq
                # -a*Ep2 x^2 + (1+a)Ep x - Eh = 0
                Aq=-a*Ep2; Bq=(1+a)*Ep; Cq=-Eh
                disc=np.maximum(Bq**2-4*Aq*Cq,0)
                x=(-Bq+np.sqrt(disc))/(2*Aq) if a>0 else Eh/np.maximum(Ep,1e-12)
                # take root in (0, ...): quadratic opens downward (Aq<0), smaller positive root:
                x2=(-Bq-np.sqrt(disc))/(2*Aq) if a>0 else x
                xx=np.where((x>0)&(x<10),x,x2)
                return 1/np.maximum(xx,1e-9)
            hs0_b = mp_/np.maximum(qq,1e-12)
            hsT_b = hs_cont(0.07); hsM_b = hs_cont(0.0175)
            roi_b = (T[:,0]-T[:,3])/np.maximum(T[:,3],1e-12)
            J_b = qq/np.maximum(mp_,1e-12)
            return dict(J=J_b, hs0=hs0_b, hsT=hsT_b, hsM=hsM_b, roi=roi_b)
        bg = boot('gid'); bd = boot('date')
        def ci(x): return [float(np.percentile(x,2.5)), float(np.percentile(x,97.5))]
        def p_le0(x): return float((1+np.sum(x<=0))/(B+1))
        def p_ge1(x): return float((1+np.sum(x<=1.0))/(B+1))
        results.append(dict(
            sport=spec['sport'], core=spec['core'], stats=list(spec['stats']), pat=spec['pat'], gated=bool(spec['gated']),
            fold=fold, test_season=FOLDS[spec['sport']][fold], K=K, n=int(n), n_gid=int(mm['gid'].nunique()), n_date=int(mm['date'].nunique()),
            q=q, mean_prod=mprod, marg_hit=[float(x) for x in mh], marg_p=[float(x) for x in mp],
            J_model=float(jmodel), J_freq=float(jfreq), mean_hit_over_prod=hoverp, Hstar_stake=(1/hoverp if hoverp>0 else np.nan),
            Hobs=float(hobs), roi_taker_obs=float(roi_t_obs), roi_maker_obs=float(roi_m_obs), roi_maker0_obs=float(roi_m0_obs),
            Hstar_taker=float(hs_t), Hstar_maker=float(hs_m), Hstar_nofee=float(hs_0),
            J_gid_ci=ci(bg['J']), J_date_ci=ci(bd['J']),
            hsT_gid_ci=ci(bg['hsT']), hsT_date_ci=ci(bd['hsT']), hsM_gid_ci=ci(bg['hsM']),
            roi_gid_ci=ci(bg['roi']), roi_date_ci=ci(bd['roi']),
            p_roi_gid=p_le0(bg['roi']), p_roi_date=p_le0(bd['roi']), p_J_gid=p_ge1(bg['J']), p_J_date=p_ge1(bd['J']),
            roi_grid_taker=grid_t, skip=False))
    print(spec['sport'], spec['core'], spec['pat'], 'gated' if spec['gated'] else '', 'done')

# BH + Holm over ROI (taker@Hobs, gid-cluster one-sided p) across all non-skipped cells
def bh(pvals):
    p=np.array(pvals,float); n=len(p); o=np.argsort(p); ranked=p[o]
    q=ranked*n/(np.arange(1,n+1)); q=np.minimum.accumulate(q[::-1])[::-1]
    out=np.empty(n); out[o]=np.minimum(q,1.0); return out
def holm(pvals):
    p=np.array(pvals,float); n=len(p); o=np.argsort(p); ranked=p[o]
    adj=ranked*(n-np.arange(n)); adj=np.maximum.accumulate(adj)
    out=np.empty(n); out[o]=np.minimum(adj,1.0); return out
live=[r for r in results if not r.get('skip')]
pg=[r['p_roi_gid'] for r in live]; pd_=[r['p_roi_date'] for r in live]
qbh=bh(pg); ph=holm(pg); qbh_d=bh(pd_)
key=lambda r: (r['sport'],r['core'],r['pat'],r['gated'],r['fold'])
for r,qq,hh,dd in zip(live,qbh,ph,qbh_d):
    r['q_bh_roi_gid']=float(qq); r['p_holm_roi_gid']=float(hh); r['q_bh_roi_date']=float(dd)
    r.pop('roi_grid_taker',None) if False else None

json.dump(dict(study='FBQ-190', seed=SEED, B=B, H_grid=H_GRID,
               haircuts_by_k={str(k):{kk:float(vv) for kk,vv in v.items()} for k,v in h_by_k.items()},
               H_K2=H_K2, H_K4=H_K4, H_obs3=H_OBS[3],
               folds={s:{f:[s_ for s_ in v] for f,v in TRAIN[s].items()} for s,v in FOLDS.items()},
               cells=results), open(ROOT/'fbq190_correlated_core_maker_breakeven.json','w'), indent=1, default=str)
pd.DataFrame([{k:v for k,v in r.items() if k!='roi_grid_taker'} | {f'roi_t_H{h}':r.get('roi_grid_taker',{}).get(str(h)) for h in H_GRID} for r in results]).to_csv(ROOT/'fbq190_cells.csv', index=False)
print('live cells', len(live), 'of', len(results))
# headline scan
for r in sorted(live, key=lambda x: x.get('q_bh_roi_gid',1))[:15]:
    print(r['sport'],r['core'],r['pat'],'g' if r['gated'] else '',r['fold'],f"n={r['n']} J={r['J_model']:.3f} [{r['J_gid_ci'][0]:.3f},{r['J_gid_ci'][1]:.3f}] ROI_t={r['roi_taker_obs']*100:.2f}% dateCI={r['roi_date_ci']} q={r['q_bh_roi_gid']:.3g} H*t={r['Hstar_taker']:.3f}")
print('done')
