#!/usr/bin/env python3
"""GB200-005 v2 discovery: NBA live-state 80-95% band accuracy family (research only).

Pre-registered BEFORE any holdout scoring:
  - Family band_state: the same 715 state-rule grid as v1, tested at p0=0.80
    (H0: leader-win rate <= 0.80). BH q=0.10 within family + Bonferroni family.
  - Freeze criteria (discovery-only): see FREEZE dict below.
  - Holdout verdicts (band): CONFIRMED iff hold_game_n>=10 and hold_hit>=0.80 and
    hold_game_hit>=0.80; NOT CONFIRMED iff (hold_game_n>=10 and either <0.80) or
    (hold_game_n>=5 and either <0.75); else INCONCLUSIVE.
  - Family band_calib: 3 ask sub-bands [0.80,0.85), [0.85,0.90), [0.90,0.95] on
    matched leader live ML quotes; cluster p for edge>0; BH q=0.10 within the 3.
  - State-bucket rows are descriptive only (no selection).
Price columns are REUSED from v1 ledger_discovery.csv family price_80_95
  (already BH-tested there: 0/715 passed, best q=0.1507) - not re-tested.
"""
import json, math, hashlib, sys
from pathlib import Path
import numpy as np, pandas as pd
from scipy.stats import binom

sys.path.insert(0, '/workspace/master-betting/research/freebuff_runs/gb200_005_work')
from build_005_discovery import (make_grid, mask_for_rule, wilson_lo, cluster_p,
                                 bh_adjust)

BASE = Path('/workspace/master-betting')
WORK = BASE / 'research/freebuff_runs/gb200_005_work'

BAND_LO, BAND_HI = 0.80, 0.95
FREEZE = dict(disc_n=100, disc_games=20, disc_dates=5,
              hit_lo=0.80, hit_hi=0.95, wilson_lo=0.80,
              game_hit_lo=0.80, game_wilson_lo=0.75,
              folds_n_ge5=2, folds_hit80=2, min_fold_hit=0.75,
              folds_game_hit80=2, min_fold_game_hit=0.75,
              mt='bh_q<=0.10 (p0=0.80 family) or bonferroni family')


def fold_band_stats(st, mask):
    out = {}
    for f in ['F1', 'F2', 'F3']:
        fm = mask & (st['fold'].values == f)
        n = int(fm.sum())
        games = int(st.loc[fm, 'event_id'].nunique()) if n else 0
        hit = float(st.loc[fm, 'leader_won'].mean()) if n else float('nan')
        if n:
            sub = st.loc[fm, ['event_id', 'ts', 'leader_won']].sort_values(['event_id', 'ts'])
            first = sub.groupby('event_id', as_index=False).first()
            gn = len(first); ghit = float(first['leader_won'].mean())
        else:
            gn = 0; ghit = float('nan')
        out[f'{f}_n'] = n; out[f'{f}_games'] = games; out[f'{f}_hit'] = hit
        out[f'{f}_game_n'] = gn; out[f'{f}_game_hit'] = ghit
    return out


def main():
    st = pd.read_parquet(WORK / 'states_discovery.parquet')
    q = pd.read_parquet(WORK / 'quotes_discovery.parquet')
    led = pd.read_csv(WORK / 'ledger_discovery.csv')
    p80 = led[led.family == 'price_80_95'].set_index(
        led[led.family == 'price_80_95']['variant_id'].str.replace('PB', 'S', regex=False))
    print('states', len(st), 'quotes', len(q), 'v1 ledger', len(led))

    st_game_codes, st_game_uniques = pd.factorize(st['event_id']); G_sg = len(st_game_uniques)
    st_date_codes, st_date_uniques = pd.factorize(st['slate_date']); G_sd = len(st_date_uniques)
    st_y = st['leader_won'].values.astype(float)

    rules = make_grid()
    rows = []
    for r in rules:
        m = mask_for_rule(st, r)
        n = int(m.sum())
        k = int(st_y[m].sum()) if n else 0
        hit = k / n if n else float('nan')
        games = int(st.loc[m, 'event_id'].nunique()) if n else 0
        dates = int(st.loc[m, 'slate_date'].nunique()) if n else 0
        if n:
            p_binom = float(binom.sf(k - 1, n, BAND_LO))
            p_game, _ = cluster_p(st_y[m], st_game_codes[m], G_sg, p0=BAND_LO)
            p_date, _ = cluster_p(st_y[m], st_date_codes[m], G_sd, p0=BAND_LO)
            p_cons = max(p_binom, p_game, p_date)
            sub = st.loc[m, ['event_id', 'ts', 'leader_won']].sort_values(['event_id', 'ts'])
            first = sub.groupby('event_id', as_index=False).first()
            gn = len(first); gk = int(first['leader_won'].sum()); ghit = gk / gn
            gwlo = wilson_lo(gk, gn)
        else:
            p_binom = p_game = p_date = p_cons = 1.0
            gn = 0; ghit = float('nan'); gwlo = float('nan')
        wlo = wilson_lo(k, n)
        fs = fold_band_stats(st, m)
        folds_n5 = sum(1 for f in ['F1', 'F2', 'F3'] if fs[f'{f}_games'] >= 5)
        folds_hit80 = sum(1 for f in ['F1', 'F2', 'F3']
                          if fs[f'{f}_games'] >= 5 and fs[f'{f}_hit'] >= BAND_LO)
        min_fold_hit = min([fs[f'{f}_hit'] for f in ['F1', 'F2', 'F3']
                            if fs[f'{f}_games'] >= 5], default=float('nan'))
        folds_game_hit80 = sum(1 for f in ['F1', 'F2', 'F3']
                               if fs[f'{f}_game_n'] >= 5 and fs[f'{f}_game_hit'] >= BAND_LO)
        min_fold_game_hit = min([fs[f'{f}_game_hit'] for f in ['F1', 'F2', 'F3']
                                 if fs[f'{f}_game_n'] >= 5], default=float('nan'))
        msig = hashlib.md5(np.packbits(m).tobytes()).hexdigest()[:16]
        # reuse v1 price_80_95 row (same mask) for price columns
        prow = p80.loc[r['rule_id']] if r['rule_id'] in p80.index else None
        if prow is not None:
            pr = dict(pn=int(prow['disc_n']), pg=int(prow['disc_games']), pd_=int(prow['disc_dates']),
                      phit=float(prow['disc_hit']), pask=float(prow['disc_ask']),
                      pedge=float(prow['disc_edge']), pp=float(prow['p_edge_cons']),
                      pbh=float(prow['bh_q']) if not pd.isna(prow['bh_q']) else 1.0,
                      pf2hit=float(prow['b_F2_hit']), pf3hit=float(prow['b_F3_hit']))
        else:
            pr = dict(pn=0, pg=0, pd_=0, phit=float('nan'), pask=float('nan'),
                      pedge=float('nan'), pp=1.0, pbh=1.0,
                      pf2hit=float('nan'), pf3hit=float('nan'))
        rows.append(dict(variant_id=r['rule_id'], family='band_state', rule=r['rule'],
                         mask_desc=r['mask_desc'], scope=r['scope'], T=r['T'], M=r['M'],
                         mask_sig=msig, disc_n=n, disc_games=games, disc_dates=dates,
                         disc_hit=hit, disc_wilson_lo=wlo, disc_game_n=gn,
                         disc_game_hit=ghit, disc_game_wilson_lo=gwlo,
                         p_binom=p_binom, p_game_cluster=p_game, p_date_cluster=p_date,
                         p_cons=p_cons, folds_n_ge5=folds_n5, folds_hit80=folds_hit80,
                         min_fold_hit=min_fold_hit, folds_game_hit80=folds_game_hit80,
                         min_fold_game_hit=min_fold_game_hit,
                         in_band=bool(n and BAND_LO <= hit <= BAND_HI),
                         **fs, **{f'price80_{k}': v for k, v in pr.items()}))
    ledb = pd.DataFrame(rows)
    pv = ledb['p_cons'].fillna(1.0).values
    qq, rej = bh_adjust(pv, q=0.10)
    ledb['bh_q'] = qq
    ledb['bh_pass_010'] = rej
    ledb['bonferroni_family_pass_010'] = pv <= (0.10 / len(ledb))
    ledb['mt_pass'] = ledb['bh_pass_010'] | ledb['bonferroni_family_pass_010']

    # freeze (discovery only)
    F = FREEZE
    cand = ledb[(ledb.disc_n >= F['disc_n']) & (ledb.disc_games >= F['disc_games']) &
                (ledb.disc_dates >= F['disc_dates']) &
                (ledb.disc_hit >= F['hit_lo']) & (ledb.disc_hit <= F['hit_hi']) &
                (ledb.disc_wilson_lo >= F['wilson_lo']) &
                (ledb.disc_game_hit >= F['game_hit_lo']) &
                (ledb.disc_game_wilson_lo >= F['game_wilson_lo']) &
                (ledb.folds_n_ge5 >= F['folds_n_ge5']) &
                (ledb.folds_hit80 >= F['folds_hit80']) &
                (ledb.min_fold_hit >= F['min_fold_hit']) &
                (ledb.folds_game_hit80 >= F['folds_game_hit80']) &
                (ledb.min_fold_game_hit >= F['min_fold_game_hit']) &
                (ledb.mt_pass)].copy()
    # unique masks: representative = most disc_games, then lowest variant_id
    cand = cand.sort_values(['disc_games', 'disc_hit'], ascending=[False, False])
    cand_u = cand.drop_duplicates('mask_sig', keep='first')
    excluded_nearlock = int(((ledb.disc_n >= F['disc_n']) & (ledb.disc_hit > F['hit_hi'])).sum())
    inband_ct = int(ledb.in_band.sum())

    # ---- calibration family: 3 ask sub-bands on matched leader quotes ----
    qy = q['leader_won'].values.astype(float); qa = q['ask_yes'].values.astype(float)
    q_game_codes, q_game_uniques = pd.factorize(q['event_id']); G_qg = len(q_game_uniques)
    q_date_codes, q_date_uniques = pd.factorize(q['slate_date']); G_qd = len(q_date_uniques)
    cal_rows = []
    for lo, hi, name in [(0.80, 0.85, 'ask[0.80,0.85)'), (0.85, 0.90, 'ask[0.85,0.90)'),
                         (0.90, 0.95, 'ask[0.90,0.95]')]:
        m = (qa >= lo) & (qa < hi if hi < 0.95 else qa <= hi)
        n = int(m.sum())
        if n:
            hh = float(qy[m].mean()); aa = float(qa[m].mean()); ee = hh - aa
            gg = int(q.loc[m, 'event_id'].nunique()); dd = int(q.loc[m, 'slate_date'].nunique())
            pg, _ = cluster_p(qy[m] - qa[m], q_game_codes[m], G_qg, p0=0.0)
            pdte, _ = cluster_p(qy[m] - qa[m], q_date_codes[m], G_qd, p0=0.0)
            pc = max(pg, pdte)
            w = wilson_lo(int(qy[m].sum()), n)
            fs = {}
            for f in ['F1', 'F2', 'F3']:
                fm = m & (q['fold'].values == f)
                fn = int(fm.sum())
                fs[f'{f}_n'] = fn
                fs[f'{f}_hit'] = float(qy[fm].mean()) if fn else float('nan')
                fs[f'{f}_ask'] = float(qa[fm].mean()) if fn else float('nan')
        else:
            hh = aa = ee = float('nan'); gg = dd = 0; pc = 1.0; w = float('nan')
            fs = {f'{f}_{k}': (float('nan') if k in ('hit', 'ask') else 0)
                  for f in ['F1', 'F2', 'F3'] for k in ('n', 'hit', 'ask')}
        cal_rows.append(dict(variant_id=f'CAL_{name}', family='band_calib', rule=name,
                             disc_n=n, disc_games=gg, disc_dates=dd, disc_hit=hh,
                             disc_ask=aa, disc_edge=ee, disc_wilson_lo=w,
                             p_edge_cons=pc, **fs))
    caldf = pd.DataFrame(cal_rows)
    cq, crej = bh_adjust(caldf['p_edge_cons'].fillna(1.0).values, q=0.10)
    caldf['bh_q'] = cq; caldf['bh_pass_010'] = crej

    # descriptive state buckets for band quotes
    bq = q[(q.ask_yes >= 0.80) & (q.ask_yes <= 0.95)].copy()
    def mb(m):
        return '1-4' if m < 5 else ('5-7' if m < 8 else ('8-11' if m < 12 else '12+'))
    def cb(r):
        if r.period >= 5: return 'OT'
        if r.period <= 2: return 'Q1-Q2'
        return '<=180s' if r.psec <= 180 else ('181-420s' if r.psec <= 420 else '>420s')
    bq['margin_bucket'] = bq['margin'].apply(mb)
    bq['clock_bucket'] = bq.apply(cb, axis=1)
    buck = []
    for (cbk, mbk), g in bq.groupby(['clock_bucket', 'margin_bucket']):
        n = len(g)
        buck.append(dict(clock=cbk, margin=mbk, n=n, games=int(g.event_id.nunique()),
                         hit=float(g.leader_won.mean()), ask=float(g.ask_yes.mean()),
                         edge=float(g.leader_won.mean() - g.ask_yes.mean()),
                         wilson_lo=wilson_lo(int(g.leader_won.sum()), n)))
    buckdf = pd.DataFrame(buck).sort_values('n', ascending=False)

    ledb.to_csv(WORK / 'ledger_band_discovery.csv', index=False)
    caldf.to_csv(WORK / 'calib_band_discovery.csv', index=False)
    buckdf.to_csv(WORK / 'band_quote_buckets.csv', index=False)
    frozen = dict(generated='discovery-only; holdout untouched at freeze time',
                  freeze_criteria=FREEZE, band_lo=BAND_LO, band_hi=BAND_HI,
                  band_state_grid=int(len(ledb)), band_state_in_band=inband_ct,
                  band_state_bh_pass=int(ledb.bh_pass_010.sum()),
                  band_state_bonf_pass=int(ledb.bonferroni_family_pass_010.sum()),
                  band_state_mt_pass=int(ledb.mt_pass.sum()),
                  band_state_frozen_param=cand.to_dict('records'),
                  band_state_frozen_unique=cand_u.to_dict('records'),
                  excluded_nearlock_gt95=excluded_nearlock,
                  calib_grid=int(len(caldf)),
                  price80_reused_from_v1=dict(grid=715, bh_pass=0, best_q=0.1507))
    with open(WORK / 'band_candidates_frozen.json', 'w') as f:
        json.dump(frozen, f, indent=1, default=str)
    print('\nBAND_STATE grid', len(ledb), 'in_band', inband_ct,
          'bh_pass', int(ledb.bh_pass_010.sum()),
          'bonf', int(ledb.bonferroni_family_pass_010.sum()),
          'mt_pass', int(ledb.mt_pass.sum()))
    print('frozen param', len(cand), 'unique masks', len(cand_u),
          'excluded near-lock >0.95', excluded_nearlock)
    print('\nFROZEN band candidates (unique):')
    cols = ['variant_id', 'rule', 'disc_n', 'disc_games', 'disc_dates', 'disc_hit',
            'disc_wilson_lo', 'disc_game_hit', 'bh_q', 'F1_hit', 'F2_hit', 'F3_hit',
            'min_fold_hit', 'price80_pn', 'price80_phit', 'price80_pask', 'mask_sig']
    print(cand_u[cols].to_string(index=False))
    print('\nCALIBRATION sub-bands:')
    print(caldf[['variant_id', 'disc_n', 'disc_games', 'disc_dates', 'disc_hit',
                 'disc_ask', 'disc_edge', 'p_edge_cons', 'bh_q', 'bh_pass_010',
                 'F1_hit', 'F2_hit', 'F3_hit']].to_string(index=False))
    print('\nSTATE buckets on band quotes (descriptive):')
    print(buckdf.to_string(index=False))
    print('\nwrote ledger_band_discovery.csv, calib_band_discovery.csv,',
          'band_quote_buckets.csv, band_candidates_frozen.json')


if __name__ == '__main__':
    main()
