#!/usr/bin/env python3
"""MA-02: Period-market parity overlays & cross-period total basis (real Kalshi asks).

Two untested structural families on real Kalshi pregame period quotes:
  A) Short-middle overlay: buy period SPREAD YES at line s and buy period WINNER NO
     for the same team. Pays $1 unless the team wins by margin 1..floor(s); cost =
     spread_ask + (1 - winner_bid), fees = exact taker fee on each leg.
  B) Cross-period total basis: implied median 1H total vs implied median (1Q+2Q),
     2H vs (3Q+4Q), and sum of 1H team-total medians vs 1H total median.
     Trade the target half total (over if target median cheap vs components,
     under if rich) at the ~50c main rung for predeclared threshold deltas.

Research only. Read-only inputs. No bets / APIs / live wiring.
Artifacts: ma02_period_parity_basis.json / .md inside research/freebuff_runs/.
"""
import os, sys, json, datetime
import numpy as np
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
FB = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, FB)
from period_loader import load_period_panel, kalshi_fee_1, WINNER_OF_SPREAD
import frozen_evaluator as fe

STUDY = 'MA-02'
OUT_JSON = os.path.join(FB, 'ma02_period_parity_basis.json')
OUT_MD = os.path.join(FB, 'ma02_period_parity_basis.md')


def log_custom(variant_id, family, n, roi, pval, note):
    row = {
        'ts_pt': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%S+00:00'),
        'study_id': STUDY, 'variant_id': variant_id, 'family': family,
        'status': 'discard', 'n': int(n) if n is not None else None, 'brier': None,
        'roi_post_fee': float(roi) if roi is not None else None,
        'p_value': float(pval) if pval is not None else None,
        'preds_sha256': None, 'harness_version': fe.HARNESS_VERSION,
        'note': (note or '')[:300],
    }
    fe.append_log(row)


def roi_stats(net, staked, dates):
    net = np.asarray(net, float); staked = np.asarray(staked, float)
    if len(net) == 0:
        return None
    roi = float(net.sum() / staked.sum())
    df = pd.DataFrame({'net': net, 'staked': staked, 'date': dates})
    d = df.groupby('date').agg(net=('net', 'sum'), staked=('staked', 'sum'))
    droi = (d['net'] / d['staked']).values
    D = len(droi)
    if D >= 2 and np.std(droi, ddof=1) > 0:
        t = float(np.mean(droi) / (np.std(droi, ddof=1) / np.sqrt(D)))
        p = float(stats.t.sf(t, df=D - 1))
    else:
        t, p = 0.0, 1.0
    return dict(n=int(len(net)), dates=int(D), roi_post_fee=roi, cluster_t_date=t,
                p_one_sided=p)


def agg_overlay(sub):
    if len(sub) == 0:
        return None
    payoff = sub['payoff'].values.astype(float)
    cost = sub['cost'].values.astype(float)
    fees = sub['fees'].values.astype(float)
    net = payoff - cost - fees
    staked = cost + fees
    st = roi_stats(net, staked, sub['et_date'].values)
    st.update(mean_cost=float(cost.mean()), mean_fees=float(fees.mean()),
              mean_payoff=float(payoff.mean()),
              gross_edge_no_fee=float((payoff - cost).mean()),
              breakeven_hit=float((cost + fees).mean()),
              frac_cost_lt_1=float((cost < 1).mean()))
    return st


def agg_single(sub):
    if len(sub) == 0:
        return None
    y = sub['y'].values.astype(float)
    p = sub['price'].values.astype(float)
    f1 = kalshi_fee_1(p)
    net = y - p - f1
    staked = p + f1
    st = roi_stats(net, staked, sub['et_date'].values)
    st.update(mean_price=float(p.mean()), hit=float(y.mean()),
              hit_minus_price_pp=float((y.mean() - p.mean()) * 100.0))
    return st


def implied_median(g):
    g = g.dropna(subset=['strike']).sort_values('strike').drop_duplicates('strike')
    if len(g) < 4:
        return np.nan
    s = g['strike'].values
    m = (g['bid'].values + g['ask'].values) / 2.0
    for i in range(len(s) - 1):
        if m[i] >= 0.5 >= m[i + 1] and s[i + 1] > s[i]:
            return float(s[i] + (m[i] - 0.5) / max(1e-9, (m[i] - m[i + 1])) * (s[i + 1] - s[i]))
    return np.nan


def main():
    t0 = datetime.datetime.now(datetime.timezone.utc)
    df = load_period_panel()
    raw_cov = dict(rows=int(len(df)), dates=int(df['et_date'].nunique()),
                   date_min=str(df['et_date'].min()), date_max=str(df['et_date'].max()))
    df = df[df['spread'] <= 0.05].copy()
    dates = sorted(df['et_date'].unique())
    split_date = dates[len(dates) // 2 - 1]

    # ================= PART A: short-middle overlay =================
    sp = df[df['mtype'] == 'SPREAD'].copy()
    wi = df[df['mtype'] == 'WINNER'].copy()
    wmap = {}
    for r in wi.itertuples():
        wmap[(r.family.split('-')[0], r.game_key, r.team)] = r
    ov_rows = []
    for r in sp.itertuples():
        fam_key = r.family  # e.g. KXNBA1HSPREAD
        wfam = WINNER_OF_SPREAD.get(fam_key)
        if not wfam:
            continue
        w = wmap.get((wfam, r.game_key, r.team))
        if w is None:
            continue
        if abs(float(r.quote_ts) - float(w.quote_ts)) > 300:
            continue
        sp_y = int(r.y); w_y = int(w.y)
        if sp_y == 1 and w_y == 0:
            continue  # logical containment failure; drop
        payoff = 1.0 if (sp_y == 1 or w_y == 0) else 0.0
        no_ask = 1.0 - float(w.bid)
        if not (0 < no_ask < 1):
            continue
        cost = float(r.ask) + no_ask
        fees = float(kalshi_fee_1(float(r.ask))) + float(kalshi_fee_1(no_ask))
        ov_rows.append(dict(et_date=r.et_date, game_key=r.game_key, sport=r.sport,
                            period=r.period, family=fam_key, team=r.team,
                            strike=float(r.strike), sp_ask=float(r.ask), w_bid=float(w.bid),
                            cost=cost, fees=fees, payoff=payoff,
                            sp_y=sp_y, w_y=w_y))
    ov = pd.DataFrame(ov_rows)
    ov_cov = dict(matched_rows=int(len(ov)), games=int(ov['game_key'].nunique()) if len(ov) else 0,
                  dates=int(ov['et_date'].nunique()) if len(ov) else 0)

    overlay_variants = []
    if len(ov):
        ov['split'] = np.where(ov['et_date'] <= split_date, 'train', 'test')
        # formal cell variants: sport x period x strike, n>=50, dates>=5
        for gval, g in ov.groupby(['sport', 'period', 'strike']):
            if len(g) < 50 or g['et_date'].nunique() < 5:
                continue
            full = agg_overlay(g)
            tr = agg_overlay(g[g['split'] == 'train'])
            te = agg_overlay(g[g['split'] == 'test'])
            name = 'overlay|' + '|'.join(map(str, gval))
            rec = dict(variant=name, cell='|'.join(map(str, gval)),
                       full=full, train_roi=tr['roi_post_fee'] if tr else None,
                       test_roi=te['roi_post_fee'] if te else None,
                       train_n=tr['n'] if tr else 0, test_n=te['n'] if te else 0)
            overlay_variants.append(rec)
            log_custom(name, 'period_parity_overlay', full['n'], full['roi_post_fee'],
                       full['p_one_sided'], 'short-middle spread YES + winner NO overlay')
    ov_p = [r['full']['p_one_sided'] for r in overlay_variants]
    ov_q = fe.benjamini_hochberg(ov_p)
    for r, q in zip(overlay_variants, ov_q):
        r['bh_q'] = q
        f = r['full']
        r['winner_flag'] = bool(q is not None and q <= 0.05 and f['n'] >= 50 and f['dates'] >= 5
                                and f['roi_post_fee'] > 0 and (r['train_roi'] or -1) > 0
                                and (r['test_roi'] or -1) > 0 and f['cluster_t_date'] >= 3.0)
    overlay_variants.sort(key=lambda r: r['full']['roi_post_fee'], reverse=True)

    # ================= PART B: cross-period total basis =================
    tot = df[df['mtype'].isin(['TOTAL', 'TEAMTOTAL'])].copy()
    med = {}
    for (gk, fam), g in tot[tot['mtype'] == 'TOTAL'].groupby(['game_key', 'family']):
        if g['quote_ts'].max() - g['quote_ts'].min() > 600:
            continue
        v = implied_median(g)
        if np.isfinite(v):
            med[(gk, fam)] = v
    team_med = {}
    for (gk, team), g in tot[tot['mtype'] == 'TEAMTOTAL'].groupby(['game_key', 'team']):
        if g['quote_ts'].max() - g['quote_ts'].min() > 600:
            continue
        v = implied_median(g)
        if np.isfinite(v):
            team_med[(gk, team)] = v

    evd = {}
    for (gk, fam), v in med.items():
        evd.setdefault(gk, {})[fam] = v
    team_by_game = {}
    for (gk, tm), v in team_med.items():
        team_by_game.setdefault(gk, []).append(v)

    # map game_key -> et_date (from df; all rows same game)
    gk_date = df.groupby('game_key')['et_date'].first().to_dict()
    gk_sport = df.groupby('game_key')['sport'].first().to_dict()

    constructs = {
        '1H_vs_Q12': ('KXNBA1HTOTAL', ['KXNBA1HTOTAL', 'KXNBA1QTOTAL', 'KXNBA2QTOTAL'], lambda d: d['KXNBA1HTOTAL'] - (d['KXNBA1QTOTAL'] + d['KXNBA2QTOTAL'])),
        '2H_vs_Q34': ('KXNBA2HTOTAL', ['KXNBA2HTOTAL', 'KXNBA3QTOTAL', 'KXNBA4QTOTAL'], lambda d: d['KXNBA2HTOTAL'] - (d['KXNBA3QTOTAL'] + d['KXNBA4QTOTAL'])),
        'team_sum_vs_1H': ('KXNBA1HTOTAL', ['KXNBA1HTOTAL'], None),
    }

    # build candidate trades per construct x delta
    deltas = [0.10, 0.25, 0.50, 0.75, 1.00]
    basis_rows = []
    basis_meta = []
    for gk, d in evd.items():
        if gk_sport.get(gk) != 'NBA':
            continue
        et_date = gk_date.get(gk)
        if not et_date:
            continue
        specs = []
        if all(k in d for k in ['KXNBA1HTOTAL', 'KXNBA1QTOTAL', 'KXNBA2QTOTAL']):
            specs.append(('1H_vs_Q12', 'KXNBA1HTOTAL', d['KXNBA1HTOTAL'] - (d['KXNBA1QTOTAL'] + d['KXNBA2QTOTAL'])))
        if all(k in d for k in ['KXNBA2HTOTAL', 'KXNBA3QTOTAL', 'KXNBA4QTOTAL']):
            specs.append(('2H_vs_Q34', 'KXNBA2HTOTAL', d['KXNBA2HTOTAL'] - (d['KXNBA3QTOTAL'] + d['KXNBA4QTOTAL'])))
        tm = team_by_game.get(gk, [])
        if len(tm) == 2 and 'KXNBA1HTOTAL' in d:
            specs.append(('team_sum_vs_1H', 'KXNBA1HTOTAL', sum(tm) - d['KXNBA1HTOTAL']))
        for cname, target_fam, basis in specs:
            # target ladder: choose row with mid closest to 0.5, spread<=0.05
            tgt = df[(df['game_key'] == gk) & (df['family'] == target_fam)].copy()
            if len(tgt) == 0:
                continue
            tgt['mid'] = (tgt['bid'] + tgt['ask']) / 2.0
            tgt['dist'] = (tgt['mid'] - 0.5).abs()
            row = tgt.sort_values('dist').iloc[0]
            for delta in deltas:
                if abs(basis) < delta:
                    continue
                if basis <= -delta:
                    side = 'over'; price = float(row['ask']); outcome = int(row['y'])
                else:
                    side = 'under'; price = 1.0 - float(row['bid']); outcome = 1 - int(row['y'])
                if not (0 < price < 1):
                    continue
                basis_rows.append(dict(et_date=et_date, game_key=gk, construct=cname, delta=delta,
                                       basis=basis, side=side, price=price, y=outcome,
                                       strike=float(row['strike']), quote_ts=float(row['quote_ts'])))
    bdf = pd.DataFrame(basis_rows)
    basis_variants = []
    if len(bdf):
        bdf['split'] = np.where(bdf['et_date'] <= split_date, 'train', 'test')
        for (cname, delta), g in bdf.groupby(['construct', 'delta']):
            if len(g) < 50 or g['et_date'].nunique() < 5:
                basis_meta.append(dict(construct=cname, delta=delta, n=int(len(g)),
                                       dates=int(g['et_date'].nunique()), status='underpowered'))
                continue
            full = agg_single(g)
            tr = agg_single(g[g['split'] == 'train'])
            te = agg_single(g[g['split'] == 'test'])
            name = f"basis|{cname}|delta={delta:.2f}"
            rec = dict(variant=name, construct=cname, delta=delta, full=full,
                       train_roi=tr['roi_post_fee'] if tr else None,
                       test_roi=te['roi_post_fee'] if te else None,
                       train_n=tr['n'] if tr else 0, test_n=te['n'] if te else 0,
                       over_frac=float((g['side'] == 'over').mean()))
            basis_variants.append(rec)
            log_custom(name, 'period_total_basis', full['n'], full['roi_post_fee'],
                       full['p_one_sided'], 'cross-period implied total basis trade')
    b_p = [r['full']['p_one_sided'] for r in basis_variants]
    b_q = fe.benjamini_hochberg(b_p)
    for r, q in zip(basis_variants, b_q):
        r['bh_q'] = q
        f = r['full']
        r['winner_flag'] = bool(q is not None and q <= 0.05 and f['n'] >= 50 and f['dates'] >= 5
                                and f['roi_post_fee'] > 0 and (r['train_roi'] or -1) > 0
                                and (r['test_roi'] or -1) > 0 and f['cluster_t_date'] >= 3.0)
    basis_variants.sort(key=lambda r: r['full']['roi_post_fee'], reverse=True)

    # also report basis distribution
    basis_dist = {}
    for cname, g in bdf.groupby('construct') if len(bdf) else []:
        basis_dist[cname] = dict(events=int(g['game_key'].nunique()), trades=int(len(g)),
                                 mean_basis=float(g['basis'].mean()))

    winners = [r for r in overlay_variants if r['winner_flag']] + [r for r in basis_variants if r['winner_flag']]
    verdict = 'NO EDGE' if not winners else 'CANDIDATE EDGE — needs forward shadow'
    out = dict(study=STUDY, generated_utc=t0.isoformat(),
               title='Period-market parity overlays and cross-period total basis',
               verdict=verdict, edge=bool(winners), deployable_fix=False,
               guardrails=dict(
                   source='research/strategy_lab/leg_selection_grid_data/periods/snapshots.json + mk_*.json',
                   quote_timing='pre-tip top-of-book (lag 120-300 min), no sizes',
                   real_ask_only=True, synthetic_ask_used=False,
                   fee='exact taker ceil(0.07*p*(1-p)*100)/100 per leg/contract',
                   et_date_source='close_time UTC -> America/New_York',
                   max_date='2026-12-26', excluded_dates=['2026-11-28', '2026-11-29'],
                   spread_filter='bid-ask <= 0.05', split=f'train dates <= {split_date}',
                   maker_claim=False,
               ),
               coverage=dict(panel=raw_cov, overlay=ov_cov,
                             basis_trades=int(len(bdf)) if len(bdf) else 0,
                             basis_dist=basis_dist),
               n_overlay_variants=len(overlay_variants),
               n_basis_variants=len(basis_variants),
               n_underpowered_basis=sorted([m for m in basis_meta], key=lambda x: (x['construct'], x['delta'])),
               overlay_variants=overlay_variants,
               basis_variants=basis_variants,
               basis_underpowered=basis_meta)
    with open(OUT_JSON, 'w') as fh:
        json.dump(out, fh, indent=2, default=str)

    L = []
    L.append('# MA-02 — Period-market parity overlays and cross-period total basis\n')
    L.append(f"**Verdict: {verdict}** (EDGE={out['edge']}, DEPLOYABLE_FIX=False; research only).\n")
    L.append(f"Generated: {out['generated_utc']}\n")
    L.append('## 1. What was tested\n')
    L.append('- **A) Short-middle overlay (never-$0 unless exact-margin band):** buy period `SPREAD YES` at line s and period `WINNER NO` for the same team. Payoff is $1 unless the team wins by margin 1..floor(s); cost = spread ask + (1 − winner bid), plus exact taker fees on both legs.\n')
    L.append('- **B) Cross-period total basis:** implied median total from each Kalshi total ladder (mid-price 0.5 crossing); trade the target half total at its ~50c main rung when `target_median − sum(component_medians)` exceeds a predeclared threshold. Constructs: `1H vs 1Q+2Q`, `2H vs 3Q+4Q`, and `sum(1H team-total medians) vs 1H total`.\n\n')
    L.append('## 2. Data & guardrails\n')
    L.append(f"- Real Kalshi period panel: {raw_cov['rows']:,} tickers, {raw_cov['dates']} ET dates ({raw_cov['date_min']}..{raw_cov['date_max']}), pre-tip quotes (T−2h grid, no sizes), spread ≤ 5c.\n")
    L.append(f"- Overlay matched rows: {ov_cov['matched_rows']:,} legs across {ov_cov['games']} games / {ov_cov['dates']} dates.\n")
    L.append(f"- Basis trades: {len(bdf) if len(bdf) else 0} across constructs; split date {split_date}.\n")
    L.append('- ET dates from close_time UTC → America/New_York; dates > 2026-12-26 and Nov 28–29 excluded. No synthetic asks. Exact taker fee. No maker claim.\n\n')
    L.append('## 3. Overlay results (short-middle spread YES + winner NO)\n')
    L.append(f"- Formal variants (n≥50, ≥5 dates): {len(overlay_variants)}; BH winners: {sum(1 for r in overlay_variants if r['winner_flag'])}.\n")
    L.append('| cell | n | dates | mean cost | mean fees | hit/payoff | gross EV no fee | ROI post-fee | cluster t | BH q | train ROI | test ROI |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n')
    for r in overlay_variants[:12]:
        f = r['full']
        L.append(f"| {r['cell']} | {f['n']} | {f['dates']} | {f['mean_cost']:.3f} | {f['mean_fees']:.3f} | {f['mean_payoff']:.3f} | {f['gross_edge_no_fee']*100:+.2f}% | {f['roi_post_fee']*100:+.2f}% | {f['cluster_t_date']:.2f} | {r['bh_q']:.3g} | {(r['train_roi'] or 0)*100:+.2f}% | {(r['test_roi'] or 0)*100:+.2f}% |\n")
    L.append('\n## 4. Cross-period total basis results\n')
    L.append(f"- Formal variants (n≥50, ≥5 dates): {len(basis_variants)}; BH winners: {sum(1 for r in basis_variants if r['winner_flag'])}.\n")
    L.append('| variant | n | dates | mean price | hit | hit−price pp | ROI post-fee | cluster t | BH q | train ROI | test ROI | over frac |\n|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n')
    for r in basis_variants[:12]:
        f = r['full']
        L.append(f"| {r['variant']} | {f['n']} | {f['dates']} | {f['mean_price']:.3f} | {f['hit']:.4f} | {f['hit_minus_price_pp']:+.2f} | {f['roi_post_fee']*100:+.2f}% | {f['cluster_t_date']:.2f} | {r['bh_q']:.3g} | {(r['train_roi'] or 0)*100:+.2f}% | {(r['test_roi'] or 0)*100:+.2f}% | {r['over_frac']:.2f} |\n")
    if basis_meta:
        L.append('\nUnderpowered threshold cells (n<50 or <5 dates, not BH-tested): ' + '; '.join(f"{m['construct']} d={m['delta']} n={m['n']}" for m in basis_meta[:12]) + '\n')
    L.append('\n## 5. Red-team notes\n')
    L.append('- Single 2026-27 period season; quotes at T−2h top-of-book without depth; no cross-season replay exists for Kalshi period markets.\n')
    L.append('- Overlay is a 2-leg synthetic position; execution assumes both legs fill at displayed top-of-book; no RFQ/maker fill claim is made.\n')
    L.append('- Basis trades need the two component ladders to be quoted on the same T−2h snapshot (enforced ≤600s); threshold selection is predeclared and BH-corrected across all variants.\n')
    L.append('\n## 6. Files\n- `research/freebuff_runs/ma02_period_parity_basis.py`\n- `research/freebuff_runs/ma02_period_parity_basis.json`\n- `research/freebuff_runs/ma02_period_parity_basis.md`\n')
    with open(OUT_MD, 'w') as fh:
        fh.write(''.join(L))

    print('MA-02 done', verdict, 'overlay_vars', len(overlay_variants), 'basis_vars', len(basis_variants))
    for r in overlay_variants[:6]:
        f = r['full']; print(f"  OV {r['cell']} n={f['n']} cost={f['mean_cost']:.3f} payoff={f['mean_payoff']:.3f} roi={f['roi_post_fee']*100:+.2f}% t={f['cluster_t_date']:.2f}")
    for r in basis_variants[:6]:
        f = r['full']; print(f"  BA {r['variant']} n={f['n']} roi={f['roi_post_fee']*100:+.2f}% t={f['cluster_t_date']:.2f} q={r['bh_q']:.3g}")


if __name__ == '__main__':
    main()
