#!/usr/bin/env python3
"""GB200-005 v2 holdout: frozen 80-95% band state rules, scored ONCE (research only).

Verdict rule (pre-registered in band_005_discovery.py, before this run):
  CONFIRMED      : hold_game_n>=10 and hold_hit>=0.80 and hold_game_hit>=0.80
  NOT CONFIRMED  : (hold_game_n>=10 and (hold_hit<0.80 or hold_game_hit<0.80))
                   or (hold_game_n>=5 and (hold_hit<0.75 or hold_game_hit<0.75))
  else           : INCONCLUSIVE
Price columns use matched leader live ML asks (dec28 forward file; no dec29 price
file exists) restricted to ask in [0.80,0.95]; descriptive only - no ROI/EDGE claim.
"""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd

sys.path.insert(0, '/workspace/master-betting/research/freebuff_runs/gb200_005_work')
from build_005_discovery import mask_for_rule, wilson_lo, cluster_p, bh_adjust
from score_005_holdout import load_capture_states, load_holdout_prices, rule_tcol

BASE = Path('/workspace/master-betting')
WORK = BASE / 'research/freebuff_runs/gb200_005_work'
BAND_LO, BAND_HI = 0.80, 0.95


def band_verdict(d):
    gn, hit, ghit = d['hold_game_n'], d['hold_hit'], d['hold_game_hit']
    if gn >= 10:
        return 'CONFIRMED' if (hit >= BAND_LO and ghit >= BAND_LO) else 'NOT CONFIRMED'
    if gn >= 5 and (hit < 0.75 or ghit < 0.75):
        return 'NOT CONFIRMED'
    return 'INCONCLUSIVE'


def score_state(st, r):
    r = dict(r); r['tcol'] = rule_tcol(r)
    mm = mask_for_rule(st, r)
    n = int(mm.sum())
    if not n:
        return dict(hold_n=0, hold_games=0, hold_dates=0, hold_hit=float('nan'),
                    hold_wilson_lo=float('nan'), hold_game_n=0, hold_game_hit=float('nan'),
                    hold_game_wilson_lo=float('nan'), hold_d28_n=0, hold_d28_hit=float('nan'),
                    hold_d29_n=0, hold_d29_hit=float('nan'))
    sub = st.loc[mm]
    k = int(sub['leader_won'].sum())
    first = sub[['event_id', 'ts', 'leader_won']].sort_values(['event_id', 'ts']).groupby(
        'event_id', as_index=False).first()
    gn = len(first); gk = int(first['leader_won'].sum())
    d28 = sub[sub.slate_date == '2026-12-28']; d29 = sub[sub.slate_date == '2026-12-29']
    return dict(hold_n=n, hold_games=int(sub['event_id'].nunique()),
                hold_dates=int(sub['slate_date'].nunique()), hold_hit=k / n,
                hold_wilson_lo=wilson_lo(k, n), hold_game_n=gn, hold_game_hit=gk / gn,
                hold_game_wilson_lo=wilson_lo(gk, gn),
                hold_d28_n=int(len(d28)), hold_d28_hit=float(d28['leader_won'].mean()) if len(d28) else float('nan'),
                hold_d29_n=int(len(d29)), hold_d29_hit=float(d29['leader_won'].mean()) if len(d29) else float('nan'))


def score_price(qj, r):
    r = dict(r); r['tcol'] = rule_tcol(r)
    mm = mask_for_rule(qj, r)
    b = qj.loc[mm & (qj.ask_yes >= BAND_LO) & (qj.ask_yes <= BAND_HI)]
    if len(b):
        return dict(price80_n=len(b), price80_games=int(b.event_id.nunique()),
                    price80_hit=float(b.leader_won.mean()),
                    price80_ask=float(b.ask_yes.mean()),
                    price80_edge=float(b.leader_won.mean() - b.ask_yes.mean()))
    return dict(price80_n=0, price80_games=0, price80_hit=float('nan'),
                price80_ask=float('nan'), price80_edge=float('nan'))


def main():
    man = json.load(open(WORK / 'band_candidates_frozen.json'))
    st, skipped, nev = load_capture_states()
    qj, npr, ym = load_holdout_prices(st)
    print('HOLDOUT states', len(st), 'games', st.event_id.nunique(),
          'dates', sorted(st.slate_date.unique()), 'skipped', skipped)
    print('HOLDOUT quotes', len(qj), 'games', qj.event_id.nunique() if len(qj) else 0,
          'dates', sorted(qj.slate_date.unique()) if len(qj) else [],
          'y_mismatch', ym)
    rows = []
    for r in man['band_state_frozen_unique']:
        d = score_state(st, r)
        p = score_price(qj, r) if len(qj) else dict(
            price80_n=0, price80_games=0, price80_hit=float('nan'),
            price80_ask=float('nan'), price80_edge=float('nan'))
        row = {k: r.get(k) for k in ['variant_id', 'rule', 'mask_sig', 'scope', 'T', 'M',
                                     'disc_n', 'disc_games', 'disc_dates', 'disc_hit',
                                     'disc_wilson_lo', 'disc_game_n', 'disc_game_hit',
                                     'bh_q', 'F1_hit', 'F2_hit', 'F3_hit', 'min_fold_hit',
                                     'price80_pn', 'price80_phit', 'price80_pask',
                                     'price80_pedge']}
        row.update(d); row.update(p)
        row['verdict'] = band_verdict(d)
        rows.append(row)
    df = pd.DataFrame(rows)
    df.to_csv(WORK / 'holdout_band_results.csv', index=False)
    print('\nBAND frozen unique holdout (n=%d):' % len(df))
    cols = ['variant_id', 'rule', 'disc_games', 'disc_hit', 'disc_game_hit',
            'hold_n', 'hold_games', 'hold_hit', 'hold_game_n', 'hold_game_hit',
            'hold_d28_hit', 'hold_d29_hit', 'price80_n', 'price80_hit', 'price80_ask',
            'verdict']
    print(df[cols].sort_values(['verdict', 'hold_game_n'], ascending=[True, False]).to_string(index=False))
    print('\nVERDICTS:', df['verdict'].value_counts().to_dict())

    # holdout calibration sub-bands (descriptive; dec28 only)
    cal_rows = []
    if len(qj):
        for lo, hi, name in [(0.80, 0.85, 'ask[0.80,0.85)'), (0.85, 0.90, 'ask[0.85,0.90)'),
                             (0.90, 0.95, 'ask[0.90,0.95]')]:
            m = (qj.ask_yes >= lo) & (qj.ask_yes < hi if hi < 0.95 else qj.ask_yes <= hi)
            b = qj[m]
            n = len(b)
            if n:
                gc, gu = pd.factorize(b['event_id'])
                pg, _ = cluster_p(b.leader_won.values.astype(float) - b.ask_yes.values.astype(float),
                                  gc, len(gu), p0=0.0)
                cal_rows.append(dict(band=name, n=n, games=int(b.event_id.nunique()),
                                     hit=float(b.leader_won.mean()), ask=float(b.ask_yes.mean()),
                                     edge=float(b.leader_won.mean() - b.ask_yes.mean()),
                                     p_edge_game=pg, wilson_lo=wilson_lo(int(b.leader_won.sum()), n)))
            else:
                cal_rows.append(dict(band=name, n=0, games=0, hit=float('nan'), ask=float('nan'),
                                     edge=float('nan'), p_edge_game=1.0, wilson_lo=float('nan')))
    cdf = pd.DataFrame(cal_rows)
    cdf.to_csv(WORK / 'holdout_band_calib.csv', index=False)
    print('\nHOLDOUT calibration sub-bands (dec28 price only):')
    print(cdf.to_string(index=False))
    summary = dict(holdout_states=len(st), holdout_games=int(st.event_id.nunique()),
                   holdout_dates=sorted(st.slate_date.unique().tolist()),
                   holdout_price_quotes=len(qj),
                   holdout_price_games=int(qj.event_id.nunique()) if len(qj) else 0,
                   frozen_unique=len(df),
                   verdict_counts=df['verdict'].value_counts().to_dict())
    json.dump(summary, open(WORK / 'holdout_band_summary.json', 'w'), indent=1, default=str)
    print('\nwrote holdout_band_results.csv, holdout_band_calib.csv, holdout_band_summary.json')


if __name__ == '__main__':
    main()
