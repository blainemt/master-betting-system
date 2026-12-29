"""Replay the legs a fixed decision rule selects, rather than all eligible rows.

No model fitting, network, order, or writable database access. Quotes and labels
are kept separate from the outcome-blind selector. Missing quotes cannot turn
into synthetic fills. All historical comparisons remain research only.
"""
from collections import Counter
from pathlib import Path
import json

import numpy as np
import pandas as pd

from .core import block_ci, losses, scores, sha256, utc, wilson, write_json
from .data import ROOT, readonly
from .finance import kalshi_settle, pnl_summary
from .production import norm

THRESHOLDS = (.85, .90, .95, .97, .99)


def select_one(frame, *, executable=False):
    """First issuance per game, then highest p; stable row-id tie break.

    Determine the checkpoint BEFORE filtering quotes or probability thresholds.
    Later forecasts cannot retroactively choose an earlier favorable quote.
    Call separately for each predeclared strategy; alternate models are never
    pooled into a paper portfolio. Outcomes are not inspected here.
    """
    if frame.row_id.duplicated().any():
        raise ValueError('duplicate decision row_id')
    if not np.isfinite(frame.p).all() or not frame.p.between(0, 1).all():
        raise ValueError('invalid decision probability')
    d = frame.copy()
    d['_time'] = utc(d.captured_at)
    first = d.groupby(['sport', 'event_id'], observed=True)['_time'].transform('min')
    d = d[d._time.eq(first)]
    if executable:
        d = d[d.cost.notna() & d.p.gt(d.cost)]
    d = d.sort_values(['p', 'row_id'], ascending=[False, True], kind='stable')
    return d.drop_duplicates(['sport', 'event_id']).drop(columns='_time')


def tail_summary(d, *, comparisons):
    """One outcome per event; simultaneous Wilson bounds for reported tails.

    Date-block intervals are descriptive (not multiplicity adjusted). Passing a
    historical statistical check still cannot grant live certification here.
    """
    if d.duplicated(['sport', 'event_id']).any():
        raise ValueError('tail N requires one selected leg per event')
    out = []
    for threshold in THRESHOLDS:
        a = d[d.p.ge(threshold)]
        n = len(a)
        if not n:
            out.append({'threshold': threshold, 'n': 0, 'certified': False})
            continue
        p = float(a.p.mean()); hit = float(a.y.mean())
        ci = wilson(int(a.y.sum()), n, alpha=.05 / max(1, comparisons))
        gap = block_ci(a.y.to_numpy() - a.p.to_numpy(), a.captured_at.astype(str).str[:10], samples=400)
        passed = n >= 200 and ci[0] >= p - .02 and gap[0] is not None and gap[0] >= -.02
        out.append({'threshold': threshold, 'n': n, 'date_n': a.captured_at.astype(str).str[:10].nunique(),
                    'mean_p': p, 'hit_rate': hit, 'gap': hit - p,
                    'simultaneous_wilson': ci, 'descriptive_gap_date_ci95': gap,
                    'historical_statistical_check': bool(passed), 'certified': False})
    return out


def historical_selections(paths, out):
    """Existing outer-test probabilities: no refit or candidate re-selection.

    Synthetic fixed rungs / participant-only boxes are not venue contracts.
    Evaluate over/home and its exact binary complement separately. Never
    manufacture Dabble slips or prices from these diagnostic panels.
    """
    reports = {}; manifest = []
    comparisons = len(paths) * 2 * len(THRESHOLDS)
    for path in paths:
        d = pd.read_parquet(path, columns=['row_id', 'sport', 'event_id', 'market', 'side',
                                          'captured_at', 'y', 'p_selected', 'p_prior_normal'])
        d = d.rename(columns={'p_selected': 'p'})
        for side in ('original', 'complement'):
            a = d.copy()
            if side == 'complement':
                a['p'] = 1 - a.p; a['y'] = 1 - a.y
                a['p_prior_normal'] = 1 - a.p_prior_normal
            chosen = select_one(a)
            delta = losses(chosen.y, chosen.p) - losses(chosen.y, chosen.p_prior_normal)
            key = path.parent.name + '/' + side
            reports[key] = {'candidate_rows': len(a), 'selected_event_n': len(chosen),
                            **scores(chosen.y, chosen.p),
                            'paired_loss_vs_prior': float(delta.mean()),
                            'paired_loss_date_ci95': block_ci(delta, chosen.captured_at.astype(str).str[:10], samples=400),
                            'tails': tail_summary(chosen, comparisons=comparisons),
                            'evidence': 'reconstructed; participating players only for props',
                            'promoted': False}
        manifest.append({'path': str(path.relative_to(ROOT)), 'sha256': sha256(path)})
    write_json(out / 'selected_historical_tails.json', {
        'rule': 'First forecast time per game; highest p, row_id tie-break; one leg per game per sport/market/side.',
        'thresholds': THRESHOLDS, 'familywise_comparisons': comparisons, 'strategies': reports,
        'input_manifest': manifest, 'promoted': [],
        'limitations': ['Fixed diagnostic strikes are not historical venue lines.',
                        'Props condition on participation and exclude missing players/DNPs.',
                        'Historical timestamp proxies cannot certify a live leg.',
                        'Same-event selection and multiple thresholds are research diagnostics; no test-set winner is deployed.']})


def side_quote(q, side):
    """Recorded side ask; missing NO size may use its exact opposing YES bid.

    This is the same binary order-book level, only when both recorded prices
    agree. No spread, midpoint, historical close, or inferred fill substitutes.
    """
    ask = q.get(side + '_ask'); size = q.get(side + '_ask_size')
    source = 'recorded_side_ask_size'
    if side == 'no' and (pd.isna(size) or size < 1):
        bid = q.get('yes_bid')
        if pd.notna(ask) and pd.notna(bid) and abs(ask - (1 - bid)) < 1e-8:
            size = q.get('yes_bid_size'); source = 'recorded_opposing_yes_bid_size'
    if pd.isna(ask) or not 0 < ask < 1 or pd.isna(size) or size < 1:
        return None
    return float(ask), float(size), source


def captured_sides(forecasts, out):
    """Exact event/player/market/strike quote, at or before locked issuance.

    Reuse the already frozen round-1 cohort. Current models and newly backfilled
    outcomes are not substituted. M=1 fee sensitivity only, never real P&L.
    """
    d = pd.read_parquet(forecasts)
    c = readonly(ROOT / 'data/snapshots.db'); rows = []; rejected = Counter()
    for event, a in d.groupby('event_id', observed=True):
        q = pd.read_sql_query('''SELECT ticker,league,market,player,line,threshold,floor_strike,
          yes_bid,yes_ask,no_bid,no_ask,yes_bid_size,yes_ask_size,no_ask_size,fetched_at
          FROM kalshi_ladder_snapshot WHERE event_id=? AND fetched_at>=? AND fetched_at<?
          ORDER BY fetched_at,id''', c, params=(str(event), a.locked_at.min()[:10], a.start_utc.max()))
        if len(q):
            q['key'] = q.league + '|' + q.player.map(norm) + '|' + q.market.str.replace('PROP:', '', regex=False) + '|' + q.line.astype(str)
            q['ts'] = utc(q.fetched_at)
        groups = {k: g for k, g in q.groupby('key')} if len(q) else {}
        for r in a.to_dict('records'):
            key = r['sport'] + '|' + norm(r['player']) + '|' + r['market'] + '|' + str(float(r['line']))
            b = groups.get(key); selected_quote = None
            locked = pd.Timestamp(r['locked_at']); start = pd.Timestamp(r['start_utc'])
            if b is None:
                rejected['no_exact_contract_quote'] += 1
            else:
                before = b[b.ts.le(locked) & b.ts.lt(start)]
                if not len(before): rejected['no_preissuance_quote'] += 1
                elif before.ticker.nunique() != 1: rejected['ambiguous_ticker'] += 1
                else:
                    e = before.iloc[-1]
                    if (locked - e.ts).total_seconds() > 900: rejected['stale_quote'] += 1
                    elif (pd.isna(e.threshold) or pd.isna(e.floor_strike)
                          or abs(e.floor_strike - r['line']) > 1e-8
                          or abs(e.threshold - (r['line'] + .5)) > 1e-8):
                        rejected['unverified_threshold_semantics'] += 1
                    else: selected_quote = e
            for side in ('yes', 'no'):
                p = r['prob'] if side == 'yes' else 1 - r['prob']
                y = r['y'] if side == 'yes' else 1 - r['y']
                row = {'row_id': f'{r["id"]}:{side}', 'forecast_id': r['id'], 'model': r['model'],
                       'sport': r['sport'], 'market': r['market'], 'event_id': str(event),
                       'captured_at': r['locked_at'], 'date': r['date'], 'side': side,
                       'p': p, 'y': y, 'ask': None, 'cost': None, 'net': None, 'clv': None}
                sq = side_quote(selected_quote, side) if selected_quote is not None else None
                if selected_quote is not None and sq is None: rejected[side + '_missing_ask_or_size'] += 1
                if sq is not None:
                    ask, size, source = sq
                    row.update(kalshi_settle(ask=ask, size=size, contracts=1, y=y))
                    row.update(ask=ask, ticker=selected_quote.ticker, quote_at=selected_quote.fetched_at,
                               liquidity_source=source, quote_size=size)
                    close = b[b.ts.gt(locked) & b.ts.lt(start) & b.ticker.eq(selected_quote.ticker)]
                    if len(close):
                        e = close.iloc[-1]; bid = e[side + '_bid']; close_ask = e[side + '_ask']
                        if ((start - e.ts).total_seconds() <= 1800 and pd.notna(bid) and pd.notna(close_ask)
                                and 0 <= bid <= close_ask <= 1):
                            row['clv'] = float((bid + close_ask) / 2 - ask)
                rows.append(row)
    c.close(); allrows = pd.DataFrame(rows)
    allrows.to_parquet(out / 'captured_sides.parquet', index=False)
    reports = {}; comparisons = d.model.nunique() * 3 * len(THRESHOLDS)
    for model, a in allrows.groupby('model'):
        for side in ('yes', 'no', 'both'):
            b = a if side == 'both' else a[a.side.eq(side)]
            chosen = select_one(b, executable=True)
            for threshold in (0., .85):
                selected = chosen[chosen.p.ge(threshold)]
                cl = selected[selected.clv.notna()]
                reports[f'{model}/{side}/p>={threshold}'] = {
                    'n': len(selected), 'dates': selected.date.nunique(),
                    'mean_p': float(selected.p.mean()) if len(selected) else None,
                    'hit_rate': float(selected.y.mean()) if len(selected) else None,
                    'pnl_M1_scenario': pnl_summary(selected.to_dict('records')),
                    'clv': {'n': len(cl), 'mean': float(cl.clv.mean()) if len(cl) else None,
                            'date_ci95': block_ci(cl.clv, cl.date) if len(cl) else [None, None]},
                    'tails': tail_summary(selected, comparisons=comparisons) if threshold == 0 else [],
                    'promoted': False}
    write_json(out / 'captured_decisions.json', {
        'rule': 'Per existing model: first forecast issuance per game, positive edge after M=1 fee, highest p; one leg/game.',
        'source_forecasts': {'path': str(forecasts.relative_to(ROOT)), 'sha256': sha256(forecasts)},
        'frozen_forecasts': len(d), 'quote_side_matches': int(allrows.cost.notna().sum()),
        'rejected': dict(rejected), 'strategies': reports, 'promoted': [],
        'limitations': ['Feature lineage/fit history missing in frozen forecasts.',
                        'Only previously graded binary player outcomes; no DNP/void inference.',
                        'Historical series fee multipliers unverified: M=1 scenario, not executable certified profit.',
                        'Both-side selection is tested as research, not selected by best test ROI.',
                        'First checkpoint fixed before inspecting quote availability. Missing quotes cause abstention.',
                        'Displayed liquidity does not prove an actual fill. No tickets or real bets were placed.']})


def run(roots, forecasts, out):
    out.mkdir(parents=True, exist_ok=False)
    # Latest explicitly supplied root replaces an old run for the SAME market.
    paths = {}
    for root in roots:
        for p in sorted(root.glob('*/oos_predictions.parquet')):
            paths[p.parent.name] = p
    historical_selections(list(paths.values()), out)
    captured_sides(forecasts, out)


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('--root', type=Path, action='append', required=True)
    p.add_argument('--forecasts', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args(); run(a.root, a.forecasts, a.out)
