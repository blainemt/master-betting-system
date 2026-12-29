#!/usr/bin/env python3
"""Stage 1: real-Kalshi F3 + historical real-vig cell discovery (lightweight, no Monte Carlo)."""
import json, math, numpy as np, pandas as pd
from pathlib import Path

ROOT = Path('/workspace/master-betting')
RUNS = ROOT/'research/freebuff_runs'
WORK = RUNS/'fbqwin85_work'

def fee_vec(p):
    p = np.clip(np.asarray(p, float), 0, 1)
    return np.ceil(0.07*p*(1-p)*100 - 1e-12)/100.0

def cluster_t(x, groups):
    x = np.asarray(x, float); g = np.asarray(groups)
    n = len(x)
    if n < 2: return np.nan, np.nan, 0
    m = x.mean()
    df = pd.DataFrame({'x': x, 'g': g})
    S = df.groupby('g')['x'].agg(['sum','count'])
    G = len(S)
    if G < 2: return m, np.nan, G
    T = S['sum'] - S['count']*m
    var = (G/(G-1)) * (T**2).sum() / (n**2)
    se = math.sqrt(max(var, 1e-18))
    return m, m/se if se > 0 else np.nan, G

def summarize(df, group_cols, label):
    rows = []
    for key, g in df.groupby(group_cols, dropna=False):
        if not isinstance(key, tuple): key = (key,)
        n = len(g)
        roi = g['roi'].values
        m, t, G = cluster_t(roi, g['slate_date'].values)
        rows.append({**{c: key[i] for i,c in enumerate(group_cols)}, 'n': n,
                     'ask_mean': float(g['ask'].mean()), 'hit': float(g['hit'].mean()),
                     'fee_mean': float(g['fee'].mean()), 'roi': float(m), 'cluster_t': float(t) if t==t else None,
                     'n_dates': int(G), 'n_games': int(g['game_key'].nunique())})
    return rows

def main():
    d = pd.read_parquet(WORK/'f3_pregame_panel.parquet')
    d['fee'] = fee_vec(d['ask'])
    d['roi'] = (d['hit'] - d['ask'] - d['fee'])/d['ask']
    d['model_edge'] = d['model_p'] - d['ask']
    d = d[(d['ask']>=0.80)&(d['ask']<=0.96)&(d['spread']<=0.05)&(d['slate_date']<='2026-12-26')].copy()
    d['band'] = pd.cut(d['ask'], [0.7999,0.85,0.90,0.96], labels=['80-85','85-90','90-96']).astype(str)
    d['is_core'] = d['sport'].isin(['NBA','NHL'])
    dates = sorted(d['slate_date'].unique())
    cut = dates[len(dates)//2 - 1]
    d['split'] = np.where(d['slate_date']<=cut,'train','test')
    print('F3 band rows', len(d), 'legs', d['ticker'].nunique(), 'dates', len(dates), 'cut', cut)
    print('splits', d.groupby('split').agg(n=('hit','size'),dates=('slate_date','nunique')).to_dict())

    # pre-declared cell families
    tests = []
    # F1: sport x series x side x band
    famA = summarize(d, ['sport','series','side','band'], 'A_base')
    for r in famA: r['family']='A_base'
    # F2: sport x series x side x band x edge sign (>=0.02 vs <0.02)
    d['edge_bin'] = np.where(d['model_edge']>=0.02,'edge_ge_02', np.where(d['model_edge']>=-0.02,'edge_mid','edge_lt_m02'))
    famB = summarize(d, ['sport','series','side','band','edge_bin'], 'B_edge')
    for r in famB: r['family']='B_edge'
    # F3: NBA props with proj_minutes high vs low, x side x band
    nba = d[d['sport']=='NBA'].copy()
    med_min = nba.groupby('series')['proj_minutes'].transform('median')
    nba['min_bin'] = np.where(nba['proj_minutes'].isna(), 'na', np.where(nba['proj_minutes']>=med_min,'high_min','low_min'))
    famC = summarize(nba, ['series','side','band','min_bin'], 'C_minutes')
    for r in famC: r['family']='C_minutes'
    # F4: NCAAB spread/total alt rank bucket x side x band
    nc = d[d['sport']=='NCAAB'].copy()
    nc['rank_bin'] = np.where(nc['main_line_rank']>=10, 'extreme_alt', 'near_main')
    famD = summarize(nc, ['series','side','band','rank_bin'], 'D_ncaab_alt')
    for r in famD: r['family']='D_ncaab_alt'
    # F5: NCAAB spread favorite YES / underdog NO at extreme lines
    famE = summarize(nc[nc['series']=='KXNCAAMBSPREAD'], ['side','band','rank_bin'], 'E_ncaab_spread')
    for r in famE: r['family']='E_ncaab_spread'

    allcells = famA+famB+famC+famD+famE
    # walk-forward train/test for each cell definition
    def wf_table(df, group_cols, family):
        out=[]
        for key, g in df.groupby(group_cols, dropna=False):
            if not isinstance(key, tuple): key=()
            elif False: pass
        return out
    def add_wf(cells, df, group_cols, family):
        for r in cells:
            mask = pd.Series(True, index=df.index)
            for c in group_cols:
                mask &= (df[c]==r[c])
            g = df[mask]
            tr = g[g['split']=='train']; te = g[g['split']=='test']
            r['train_n']=len(tr); r['test_n']=len(te)
            r['train_roi']=float(tr['roi'].mean()) if len(tr) else None
            r['test_roi']=float(te['roi'].mean()) if len(te) else None
            if len(te)>=2:
                _, tt, Gt = cluster_t(te['roi'].values, te['slate_date'].values)
                r['test_cluster_t']=float(tt) if tt==tt else None; r['test_dates']=Gt
            else: r['test_cluster_t']=None; r['test_dates']=len(te['slate_date'].unique()) if len(te) else 0
            r['test_hit']=float(te['hit'].mean()) if len(te) else None
            r['test_ask']=float(te['ask'].mean()) if len(te) else None
    add_wf(famA,d,['sport','series','side','band'],'A_base')
    add_wf(famB,d,['sport','series','side','band','edge_bin'],'B_edge')
    add_wf(famC,nba,['series','side','band','min_bin'],'C_minutes')
    add_wf(famD,nc,['series','side','band','rank_bin'],'D_ncaab_alt')
    add_wf(famE,nc[nc['series']=='KXNCAAMBSPREAD'],['side','band','rank_bin'],'E_ncaab_spread')
    cells = pd.DataFrame(allcells)
    cells.to_csv(WORK/'f3_cells.csv', index=False)
    print('\nTop train-positive cells (train_n>=25, train_roi>0) with test stats:')
    sel = cells[(cells['train_n']>=25)&(cells['train_roi']>0)].sort_values('train_roi',ascending=False)
    print(sel.head(30).to_string(index=False))
    print('\nCore pooled by sport/side/band:')
    core = d[d['is_core']]
    print(pd.DataFrame(summarize(core,['sport','side','band'],'core')).to_string(index=False))

    # ---------------- historical real-vig cross-check ----------------
    h = pd.read_parquet(RUNS/'fs_parlay_legs.parquet', columns=['sport','season','price_source','market','side','ask','fair','hit','date','f_abs_spread'])
    h = h[h['price_source'].isin(['book_contract','consensus_main'])].copy()
    h['fee'] = fee_vec(h['ask'])
    h = h[(h['ask']>=0.80)&(h['ask']<=0.96)].copy()
    h['roi'] = (h['hit']-h['ask']-h['fee'])/h['ask']
    h['band'] = pd.cut(h['ask'], [0.7999,0.85,0.90,0.96], labels=['80-85','85-90','90-96']).astype(str)
    h['slate_date'] = h['date'].astype(str)
    h['game_key'] = h.get('market','')  # placeholder for clustering; use date cluster
    hrows=[]
    for key,g in h.groupby(['price_source','sport','market','side','band']):
        m,t,G = cluster_t(g['roi'].values, g['slate_date'].values)
        hrows.append({'price_source':key[0],'sport':key[1],'market':key[2],'side':key[3],'band':key[4],
                      'n':len(g),'ask_mean':float(g['ask'].mean()),'hit':float(g['hit'].mean()),
                      'fair_mean':float(g['fair'].mean()),'roi':float(m),'cluster_t':float(t) if t==t else None,'n_dates':G})
    hist = pd.DataFrame(hrows)
    hist.to_csv(WORK/'hist_realvig_cells.csv', index=False)
    print('\nHistorical real-vig cells:')
    print(hist.sort_values('roi',ascending=False).head(20).to_string(index=False))

    # write json summary for stage2
    summary = {
        'f3_band_rows': int(len(d)), 'f3_legs': int(d['ticker'].nunique()),
        'f3_dates': len(dates), 'f3_date_min': dates[0], 'f3_date_max': dates[-1],
        'f3_split_cut': cut,
        'f3_train_rows': int((d['split']=='train').sum()), 'f3_test_rows': int((d['split']=='test').sum()),
        'core_rows': int(len(core)), 'core_dates': int(core['slate_date'].nunique()),
        'f3_cells': allcells, 'hist_cells': hrows,
        'n_tests_f3': len(allcells), 'n_tests_hist': len(hrows),
    }
    json.dump(summary, open(WORK/'stage1_summary.json','w'), default=str)
    print('\nstage1 saved; f3 tests',len(allcells),'hist tests',len(hrows))

if __name__=='__main__':
    main()
