#!/usr/bin/env python3
"""MA-03: Period-market same-game positive-correlation stacks on real Kalshi asks.

Selects one high-price (85-95c) leg per game x family x team x side (closest to 0.88),
forms predeclared same-game period pairs, and compares realized joint hit against the
product of real Kalshi asks, exact fees, and empirical RFQ haircuts:
  - 1H total + 1Q total (same side)
  - 1H team total + 1H total (same side)
  - team A + team B 1H team totals (same side)
  - 1H total + 2H total (same side)
  - NHL 1P total + 2P total (same side)

Research only. Read-only inputs. No bets / APIs / live wiring.
Artifacts: ma03_period_corr_stacks.json / .md inside research/freebuff_runs/.
"""
import os, sys, json, datetime
import numpy as np
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
FB = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, FB)
from period_loader import load_period_panel
import frozen_evaluator as fe

STUDY = 'MA-03'
OUT_JSON = os.path.join(FB, 'ma03_period_corr_stacks.json')
OUT_MD = os.path.join(FB, 'ma03_period_corr_stacks.md')
TMP_DIR = os.path.join(HERE, 'tmp_ma03')
os.makedirs(TMP_DIR, exist_ok=True)

# Empirical RFQ haircut references (fill/fair payout multiplier)
H_MAIN = 0.834   # W4-D27 actual 2-19-leg fills median fill/fair
H_ALT = 0.862    # DISC-002 empirical RFQ haircut (~13.8%)
H_BEST = 0.900   # optimistic sensitivity


def build_legs(df, lo=0.85, hi=0.95):
    rows = []
    for side, price, y in [('YES', df['ask'].values, df['y'].values),
                           ('NO', 1.0 - df['bid'].values, 1 - df['y'].values)]:
        t = df.copy()
        t['side'] = side
        t['price'] = price
        t['y'] = y
        t = t[(t['price'] >= lo) & (t['price'] < hi)]
        rows.append(t)
    legs = pd.concat(rows, ignore_index=True)
    legs['dist'] = (legs['price'] - 0.88).abs()
    legs = legs.sort_values(['dist', 'ticker']).drop_duplicates(['game_key', 'family', 'team', 'side'])
    return legs


def make_pairs(legs, la, lb, same_team=False, same_side=True, team_none_any=False, dedupe_unordered=False):
    A = legs[legs['family'].isin(la)].copy()
    B = legs[legs['family'].isin(lb)].copy()
    if team_none_any:
        A['team'] = 'any'; B['team'] = 'any'
    keys = ['game_key', 'et_date']
    if same_team:
        keys.append('team')
    if same_side:
        keys.append('side')
    m = A.merge(B, on=keys, suffixes=('_a', '_b'))
    m = m[m['ticker_a'] != m['ticker_b']].copy()
    if dedupe_unordered:
        m['pair_key'] = [tuple(sorted([a, b])) for a, b in zip(m['ticker_a'], m['ticker_b'])]
        m = m.drop_duplicates('pair_key')
    return m


def pair_metrics(m):
    if len(m) == 0:
        return None
    ya = m['y_a'].values.astype(float); yb = m['y_b'].values.astype(float)
    pa = m['price_a'].values.astype(float); pb = m['price_b'].values.astype(float)
    joint = ya * yb
    prod = pa * pb
    fee_per_dollar = np.ceil(np.round(0.07 * (1.0 - prod) * 100.0, 6) - 1e-9) / 100.0
    roi_flat = (joint / prod - 1.0 - fee_per_dollar) / (1.0 + fee_per_dollar)
    roi_h834 = (H_MAIN * joint / prod - 1.0 - fee_per_dollar) / (1.0 + fee_per_dollar)
    roi_h862 = (H_ALT * joint / prod - 1.0 - fee_per_dollar) / (1.0 + fee_per_dollar)
    roi_h900 = (H_BEST * joint / prod - 1.0 - fee_per_dollar) / (1.0 + fee_per_dollar)
    # date-cluster t on per-date aggregate ROI (flat-$1 convention)
    df = pd.DataFrame({'net': roi_flat * (1.0 + fee_per_dollar), 'cap': 1.0 + fee_per_dollar,
                       'date': m['et_date'].values, 'joint': joint})
    d = df.groupby('date').agg(net=('net', 'sum'), cap=('cap', 'sum'))
    droi = (d['net'] / d['cap']).values
    D = len(droi)
    if D >= 2 and np.std(droi, ddof=1) > 0:
        t = float(np.mean(droi) / (np.std(droi, ddof=1) / np.sqrt(D)))
        p = float(stats.t.sf(t, df=D - 1))
    else:
        t, p = 0.0, 1.0
    hitA = float(ya.mean()); hitB = float(yb.mean()); j = float(joint.mean())
    lift = float(j / (hitA * hitB)) if hitA > 0 and hitB > 0 else None
    breakeven_h = float(prod.mean() * (1 + fee_per_dollar.mean()) / j) if j > 0 else None
    return dict(n=int(len(m)), dates=int(m['et_date'].nunique()), games=int(m['game_key'].nunique()),
                mean_pa=float(pa.mean()), mean_pb=float(pb.mean()), mean_product=float(prod.mean()),
                hit_a=hitA, hit_b=hitB, joint_hit=j, lift=lift,
                roi_flat_post_fee=float(roi_flat.sum() / (1.0 + fee_per_dollar).sum()),
                roi_flat_train=None, roi_flat_test=None,
                roi_h834=float(roi_h834.sum() / (1.0 + fee_per_dollar).sum()),
                roi_h862=float(roi_h862.sum() / (1.0 + fee_per_dollar).sum()),
                roi_h900=float(roi_h900.sum() / (1.0 + fee_per_dollar).sum()),
                breakeven_haircut=breakeven_h, cluster_t_date=t, p_one_sided=p)


def main():
    t0 = datetime.datetime.now(datetime.timezone.utc)
    df = load_period_panel()
    raw_cov = dict(rows=int(len(df)), dates=int(df['et_date'].nunique()),
                   date_min=str(df['et_date'].min()), date_max=str(df['et_date'].max()))
    df = df[df['spread'] <= 0.05].copy()
    dates = sorted(df['et_date'].unique())
    split_date = dates[len(dates) // 2 - 1]
    legs = build_legs(df, 0.85, 0.95)
    legs_wide = build_legs(df, 0.80, 0.95)

    fams = [
        ('1Htot+1Qtot', ['KXNBA1HTOTAL'], ['KXNBA1QTOTAL'], False, True, False, False),
        ('1Hteam+1Htot', ['KXNBA1HTEAMTOTAL'], ['KXNBA1HTOTAL'], False, True, True, False),
        ('teamA+teamB', ['KXNBA1HTEAMTOTAL'], ['KXNBA1HTEAMTOTAL'], False, True, True, True),
        ('1Htot+2Htot', ['KXNBA1HTOTAL'], ['KXNBA2HTOTAL'], False, True, False, False),
        ('1Ptot+2Ptot', ['KXNHL1PTOTAL'], ['KXNHL2PTOTAL'], False, True, False, False),
    ]
    underpowered = []
    variants = []
    for fname, la, lb, st, ss, tna, dedup in fams:
        m = make_pairs(legs, la, lb, same_team=st, same_side=ss, team_none_any=tna, dedupe_unordered=dedup)
        for side, g in m.groupby('side'):
            if len(g) < 50 or g['et_date'].nunique() < 5:
                underpowered.append(dict(family=fname, side=side, n=int(len(g)),
                                         dates=int(g['et_date'].nunique()), games=int(g['game_key'].nunique())))
                continue
            full = pair_metrics(g)
            tr_g = g[g['et_date'] <= split_date]
            te_g = g[g['et_date'] > split_date]
            tr = pair_metrics(tr_g)
            te = pair_metrics(te_g)
            full['roi_flat_train'] = tr['roi_flat_post_fee'] if tr else None
            full['roi_flat_test'] = te['roi_flat_post_fee'] if te else None
            name = f'{fname}|{side}'
            # frozen evaluator canonical eval + log
            tmp_csv = os.path.join(TMP_DIR, 'tmp.csv')
            pd.DataFrame({'date': g['et_date'].values, 'outcome': (g['y_a'].values * g['y_b'].values),
                          'price': (g['price_a'].values * g['price_b'].values),
                          'gid': g['game_key'].values}).to_csv(tmp_csv, index=False)
            try:
                mfe, _ = fe.log_evaluation(tmp_csv, STUDY, name, status='discard',
                                           family='period_positive_corr_stacks', write_log=True, B=300,
                                           note='period same-game positive-correlation stack, real asks')
                fe_roi = mfe.get('roi_post_fee'); fe_ci = mfe.get('roi_post_fee_boot95_cluster')
            except Exception:
                fe_roi, fe_ci = None, None
            rec = dict(variant=name, family=fname, side=side, full=full,
                       fe_roi_post_fee=fe_roi, fe_ci_cluster=fe_ci)
            variants.append(rec)
    # BH over formal pair variants (flat-$1 ROI, no haircut)
    pvals = [r['full']['p_one_sided'] for r in variants]
    qs = fe.benjamini_hochberg(pvals)
    for r, q in zip(variants, qs):
        r['bh_q'] = q
        f = r['full']
        r['winner_flag'] = bool(q is not None and q <= 0.05 and f['n'] >= 50 and f['dates'] >= 15
                                and f['roi_flat_post_fee'] > 0 and (f['roi_flat_train'] or -1) > 0
                                and (f['roi_flat_test'] or -1) > 0 and f['cluster_t_date'] >= 3.0
                                and (f['roi_h834'] or -1) > 0)
    variants.sort(key=lambda r: r['full']['roi_flat_post_fee'], reverse=True)

    # wide-band sensitivity 80-95 (descriptive)
    sens = []
    for fname, la, lb, st, ss, tna, dedup in fams:
        m = make_pairs(legs_wide, la, lb, same_team=st, same_side=ss, team_none_any=tna, dedupe_unordered=dedup)
        for side, g in m.groupby('side'):
            if len(g) < 50 or g['et_date'].nunique() < 5:
                continue
            pm = pair_metrics(g)
            sens.append(dict(variant=f'{fname}|{side}', **pm))
    sens.sort(key=lambda r: r['roi_flat_post_fee'], reverse=True)

    winners = [r for r in variants if r['winner_flag']]
    verdict = 'NO EDGE' if not winners else 'CANDIDATE EDGE — fails RFQ haircut audit, forward shadow only'
    out = dict(study=STUDY, generated_utc=t0.isoformat(),
               title='Period-market same-game positive-correlation stacks on real Kalshi asks',
               verdict=verdict, edge=bool(winners), deployable_fix=False,
               guardrails=dict(
                   source='research/strategy_lab/leg_selection_grid_data/periods/snapshots.json + mk_*.json',
                   quote_timing='pre-tip top-of-book (lag 120-300 min), no sizes',
                   real_ask_only=True, synthetic_ask_used=False,
                   fee='exact taker order fee; flat-$1 canonical evaluator formula plus per-contract sensitivity',
                   et_date_source='close_time UTC -> America/New_York',
                   max_date='2026-12-26', excluded_dates=['2026-11-28', '2026-11-29'],
                   spread_filter='bid-ask <= 0.05', split=f'train dates <= {split_date}',
                   leg_selection='one leg per game x family x team x side with 85<=price<95 closest to 0.88',
                   haircuts={'W4_actual_median': H_MAIN, 'DISC002': H_ALT, 'optimistic': H_BEST},
                   maker_claim=False,
               ),
               coverage=dict(panel=raw_cov, selected_legs_85_95=int(len(legs)),
                             selected_legs_80_95=int(len(legs_wide))),
               n_formal_variants=len(variants),
               bh_certified_winners=int(len(winners)),
               underpowered=underpowered,
               variants=variants,
               wide_band_sensitivity=sens[:12])
    with open(OUT_JSON, 'w') as fh:
        json.dump(out, fh, indent=2, default=str)

    L = []
    L.append('# MA-03 — Period-market same-game positive-correlation stacks\n')
    L.append(f"**Verdict: {verdict}** (EDGE={out['edge']}, DEPLOYABLE_FIX=False; research only).\n")
    L.append(f"Generated: {out['generated_utc']}\n")
    L.append('## 1. What was tested\n')
    L.append('Untested high-leverage idea: same-game **period-market positive-correlation stacks** built from real Kalshi 85–95c legs (one leg per game × family × team × side closest to 88c). Pair families: 1H total + 1Q total, 1H team total + 1H total, team A + team B 1H team totals, 1H total + 2H total, NHL 1P total + 2P total. For each pair we compare realized joint hit with the product of real asks after exact fees and after empirical RFQ haircuts (W4 median 0.834, DISC-002 0.862, optimistic 0.90), and report break-even haircut.\n\n')
    L.append('## 2. Data & guardrails\n')
    L.append(f"- Real Kalshi period panel: {raw_cov['rows']:,} tickers, {raw_cov['dates']} ET dates ({raw_cov['date_min']}..{raw_cov['date_max']}), pre-tip quotes T−2h, spread ≤5c.\n")
    L.append(f"- Selected legs: {len(legs):,} in 85–95c; {len(legs_wide):,} in 80–95c (sensitivity). Split date {split_date}.\n")
    L.append('- Real asks only; exact taker fees; no synthetic asks; no maker claim; dates > 2026-12-26 and Nov 28–29 excluded.\n\n')
    L.append('## 3. Results\n')
    L.append(f"- Formal pair variants: {len(variants)}; BH q≤0.05 winners (with n≥50, ≥15 dates, positive full/train/test, cluster t≥3, positive after h=0.834): **{len(winners)}**.\n")
    L.append('| variant | n | dates | price prod | hit A | hit B | joint | lift | ROI 0% haircut | ROI h=.834 | ROI h=.862 | break-even h | cluster t | BH q | train/test ROI |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|\n')
    for r in variants:
        f = r['full']
        L.append(f"| {r['variant']} | {f['n']} | {f['dates']} | {f['mean_product']:.3f} | {f['hit_a']:.3f} | {f['hit_b']:.3f} | {f['joint_hit']:.3f} | {f['lift']:.3f} | {f['roi_flat_post_fee']*100:+.2f}% | {f['roi_h834']*100:+.2f}% | {f['roi_h862']*100:+.2f}% | {f['breakeven_haircut']:.3f} | {f['cluster_t_date']:.2f} | {r['bh_q']:.3g} | {(f['roi_flat_train'] or 0)*100:+.2f}% / {(f['roi_flat_test'] or 0)*100:+.2f}% |\n")
    if underpowered:
        L.append('\nUnderpowered pair cells (<50 pairs or <5 dates, not BH-tested): ' + '; '.join(f"{u['family']}|{u['side']} n={u['n']}" for u in underpowered) + '\n')
    L.append('\n### Broad-band 80–95c sensitivity (descriptive)\n')
    L.append('| variant | n | dates | price prod | joint | lift | ROI 0% | ROI h=.834 | break-even h |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|\n')
    for r in sens[:10]:
        L.append(f"| {r['variant']} | {r['n']} | {r['dates']} | {r['mean_product']:.3f} | {r['joint_hit']:.3f} | {r['lift']:.3f} | {r['roi_flat_post_fee']*100:+.2f}% | {r['roi_h834']*100:+.2f}% | {r['breakeven_haircut']:.3f} |\n")
    L.append('\n## 4. Red-team notes\n')
    L.append('- The pair selection is deterministic on pregame prices only; no outcome-based selection. Date-cluster t and fixed chronological split are reported.\n')
    L.append('- Pair legs are correlated by construction; `n` pairs overstate independent games (pairs per game up to 2–4). Treat cluster t and game counts as the real sample-size discipline.\n')
    L.append('- No actual RFQ fill quotes exist for period-market combos; haircut stress uses W4/DISC-002 empirical fill/fair values from full-game combos. Any 0%-haircut positive cell that fails at h=0.834 is not actionable.\n')
    L.append('- Single 2026-27 season; forward shadow dates after 2026-12-26 stay unopened.\n\n')
    L.append('## 5. Files\n- `research/freebuff_runs/ma03_period_corr_stacks.py`\n- `research/freebuff_runs/ma03_period_corr_stacks.json`\n- `research/freebuff_runs/ma03_period_corr_stacks.md`\n')
    with open(OUT_MD, 'w') as fh:
        fh.write(''.join(L))

    print('MA-03 done', verdict, 'variants', len(variants), 'winners', len(winners))
    for r in variants:
        f = r['full']
        print(f"  {r['variant']} n={f['n']} games={f['games']} d={f['dates']} prod={f['mean_product']:.3f} joint={f['joint_hit']:.3f} lift={f['lift']:.3f} roi0={f['roi_flat_post_fee']*100:+.2f}% roi834={f['roi_h834']*100:+.2f}% be_h={f['breakeven_haircut']:.3f} t={f['cluster_t_date']:.2f} q={r['bh_q']:.3g}")


if __name__ == '__main__':
    main()
