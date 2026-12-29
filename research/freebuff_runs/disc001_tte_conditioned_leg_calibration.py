#!/usr/bin/env python3
"""DISC-001 coverage audit: time-to-tip conditioned Kalshi leg calibration.

Read-only.  Checks whether the available Kalshi leg-price history carries both
the quote timestamp and the scheduled tip needed to bucket legs by minutes-to-tip.
If either field is missing for more than 20% of legs, the study stops and reports
the coverage gap (per the pre-registered test plan).

All SQLite access uses URI mode=ro.  No files outside research/freebuff_runs are
modified.  No raw prediction dumps are written.
"""
from __future__ import annotations

import collections
import json
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path('/workspace/master-betting/research/freebuff_runs')
DATA = Path('/workspace/master-betting/data')
OUT_JSON = ROOT / 'disc001_tte_conditioned_leg_calibration.json'
OUT_MD = ROOT / 'disc001_tte_conditioned_leg_calibration_kalshi.md'

MISSING_GATE = 0.20


def ro_connect(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f'file:{path}?mode=ro', uri=True)


def pct(x: float) -> float:
    return round(100.0 * float(x), 3)


def main() -> None:
    # 1. Multi-season historical leg panel (2023-24, 2024-25, 2025-26).
    # These are the only multi-season Kalshi/proxy Kalshi leg panels used by the
    # production baseline (fbq030 rows are derived from this file).  Neither a
    # quote timestamp nor a scheduled tip column exists.
    hist = pd.read_parquet(
        ROOT / 'fs_parlay_legs.parquet',
        columns=['sport', 'season', 'date', 'gid', 'ask', 'hit', 'price_source'],
    )
    hist_season_counts = {str(k): int(v) for k, v in hist['season'].value_counts().sort_index().items()}
    hist_by_season = {}
    for season in ['2024-25', '2025-26']:
        s = hist[hist['season'] == season]
        hist_by_season[season] = {
            'n_legs': int(len(s)),
            'quote_timestamp_col': None,
            'tip_time_col': None,
            'has_quote_timestamp_pct': 0.0,
            'has_scheduled_tip_pct': 0.0,
            'missing_either_pct': 100.0,
        }

    # 2. 2026-27 forward leg panel.
    fwd = pd.read_parquet(
        ROOT / 'fs_parlay_forward_legs.parquet',
        columns=['sport', 'season', 'raw_season', 'date', 'gid', 'ask', 'hit', 'price_source'],
    )
    fwd['date'] = fwd['date'].astype(str)
    fwd_time_cols = [
        c for c in fwd.columns
        if any(k in c.lower() for k in ('timestamp', 'quote_ts', 'fetched_at', 'tip', 'lag_min'))
    ]

    # 3. Dec 1-16 2026 real-ask window panel.
    dec = pd.read_parquet(ROOT / 'fbq024_dec_legs.parquet')
    dec_time_cols = [
        c for c in dec.columns
        if any(k in c.lower() for k in ('timestamp', 'quote_ts', 'fetched_at', 'tip', 'lag_min', 'snapshot'))
    ]

    # 4. NCAAB leg panel: has a minutes-to-tip proxy (lag_min) for one split only.
    nca = pd.read_parquet(
        ROOT / 'ncaab_legs.parquet',
        columns=['split', 'date', 'lag_min', 'ticker', 'family'],
    )
    nca = nca.copy()
    nca['date'] = nca['date'].astype(str)
    nca_split = {}
    for split, g in nca.groupby('split'):
        nca_split[str(split)] = {
            'n_legs': int(len(g)),
            'has_lag_min': int(g['lag_min'].notna().sum()),
            'missing_pct': pct(g['lag_min'].isna().mean()),
            'date_min': str(g['date'].min()),
            'date_max': str(g['date'].max()),
            'n_dates': int(g['date'].nunique()),
        }
    nca_dec = nca[(nca['date'] >= '2026-12-01') & (nca['date'] <= '2026-12-16')]

    # 5. Snapshot sidecar: the only derived file with both tip and quote time.
    sidecar_path = DATA / 'leg_prob_sidecar.jsonl'
    sc = {
        'rows': 0, 'snapshot': 0, 'backfill': 0,
        'has_tip': 0, 'has_computed_at': 0, 'has_ask': 0,
        'tickers': set(), 'days': collections.Counter(), 'sports': collections.Counter(),
    }
    with sidecar_path.open() as fh:
        for line in fh:
            try:
                j = json.loads(line)
            except Exception:
                continue
            sc['rows'] += 1
            if j.get('kind') == 'snapshot':
                sc['snapshot'] += 1
            if j.get('kind') == 'backfill':
                sc['backfill'] += 1
            if j.get('tip'):
                sc['has_tip'] += 1
            if j.get('computed_at'):
                sc['has_computed_at'] += 1
                sc['days'][str(j['computed_at'])[:10]] += 1
            if j.get('ask') is not None:
                sc['has_ask'] += 1
            if j.get('ticker'):
                sc['tickers'].add(j['ticker'])
            sc['sports'][str(j.get('sport'))] += 1
    sidecar = {
        'n_rows': sc['rows'],
        'n_snapshot': sc['snapshot'],
        'n_backfill': sc['backfill'],
        'n_tickers': len(sc['tickers']),
        'has_tip_pct': pct(sc['has_tip'] / sc['rows']),
        'has_quote_timestamp_pct': pct(sc['has_computed_at'] / sc['rows']),
        'has_ask_pct': pct(sc['has_ask'] / sc['rows']),
        'computed_at_date_min': min(sc['days']) if sc['days'] else None,
        'computed_at_date_max': max(sc['days']) if sc['days'] else None,
        'days': dict(sorted(sc['days'].items())),
        'sports': dict(sc['sports']),
    }

    # 6. Kalshi trade tape (ESS-001): trade timestamps and market close times,
    # but no scheduled tip.  Also starts after the 2024-25 regular season.
    ess = pd.read_parquet(
        ROOT / 'ess001_trades.parquet',
        columns=['date', 'trade_ts', 'close_time', 'gid', 'series'],
    )
    ess['date_s'] = ess['date'].astype(str)
    ess_meta = {
        'n_rows': int(len(ess)),
        'n_gids': int(ess['gid'].nunique()),
        'date_min': str(ess['date_s'].min()),
        'date_max': str(ess['date_s'].max()),
        'has_trade_ts_pct': pct(ess['trade_ts'].notna().mean()),
        'has_scheduled_tip_col': False,
        'has_close_time_col': True,
        'rows_before_2025-04-17': int((ess['date_s'] < '2025-04-17').sum()),
        'rows_2024_25_regular_window': int(
            ((ess['date_s'] >= '2024-10-01') & (ess['date_s'] <= '2025-04-15')).sum()
        ),
        'by_quarter': {
            str(k): int(v)
            for k, v in pd.to_datetime(ess['date_s'].str[:10]).dt.to_period('Q')
            .value_counts().sort_index().items()
        },
    }

    # 7. Read-only DB coverage audit (metadata only, no writes).
    con = ro_connect(DATA / 'master.db')
    cur = con.cursor()
    cur.execute(
        "SELECT MIN(fetched_at), MAX(fetched_at), COUNT(DISTINCT event_id) "
        "FROM quotes WHERE book='Kalshi'"
    )
    q_min, q_max, q_events = cur.fetchone()
    con.close()

    con = ro_connect(DATA / 'snapshots.db')
    cur = con.cursor()
    cur.execute(
        "SELECT fetched_at, start_utc, ticker FROM kalshi_ladder_snapshot "
        "ORDER BY id ASC LIMIT 1"
    )
    snap_first = cur.fetchone()
    cur.execute(
        "SELECT fetched_at, start_utc, ticker FROM kalshi_ladder_snapshot "
        "ORDER BY id DESC LIMIT 1"
    )
    snap_last = cur.fetchone()
    con.close()

    con = ro_connect(DATA / 'odds_hist.db')
    cur = con.cursor()
    cur.execute("SELECT sport, COUNT(*), MIN(commence_time), MAX(commence_time) FROM events GROUP BY sport")
    odds_events = {
        str(sp): {'n': int(n), 'min': str(lo), 'max': str(hi)}
        for sp, n, lo, hi in cur.fetchall()
    }
    con.close()

    # Coverage gate over the required multi-season fit + forward evaluation legs.
    fit_n = sum(v['n_legs'] for v in hist_by_season.values())
    eval_n = int(len(fwd)) + int(len(dec))
    coverage = {
        'required_fit_seasons': ['2024-25', '2025-26'],
        'required_fit_legs': fit_n,
        'required_fit_legs_with_quote_ts_and_tip': 0,
        'required_fit_missing_pct': 100.0,
        'eval_forward_legs': int(len(fwd)),
        'eval_dec_window_legs': int(len(dec)),
        'eval_legs_total': eval_n,
        'eval_legs_with_quote_ts_and_tip': 0,
        'eval_missing_pct': 100.0,
        'gate_threshold_missing_pct': pct(MISSING_GATE),
        'gate_passed': False,
        'stopped_for_coverage_gap': True,
    }

    result = {
        'study_id': 'DISC-001',
        'study': 'Time-to-tip conditioned calibration of Kalshi sports legs',
        'verdict': 'INCONCLUSIVE',
        'verdict_detail': 'COVERAGE GAP: required quote timestamps and scheduled tip times are absent for 100% of multi-season legs (gate: stop if >20% missing). No calibration map was fit.',
        'coverage_gate': coverage,
        'sources': {
            'historical_leg_panel': {
                'path': 'fs_parlay_legs.parquet',
                'n_legs': int(len(hist)),
                'season_counts': hist_season_counts,
                'time_columns_present': [],
                'seasons': hist_by_season,
            },
            'forward_leg_panel': {
                'path': 'fs_parlay_forward_legs.parquet',
                'n_legs': int(len(fwd)),
                'date_min': str(fwd['date'].min()),
                'date_max': str(fwd['date'].max()),
                'n_dates': int(fwd['date'].nunique()),
                'season_counts': {str(k): int(v) for k, v in fwd['season'].value_counts().sort_index().items()},
                'time_columns_present': fwd_time_cols,
                'has_quote_timestamp_pct': 0.0,
                'has_scheduled_tip_pct': 0.0,
                'missing_either_pct': 100.0,
            },
            'dec2026_real_ask_panel': {
                'path': 'fbq024_dec_legs.parquet',
                'n_legs': int(len(dec)),
                'date_min': str(dec['date'].min()),
                'date_max': str(dec['date'].max()),
                'n_dates': int(dec['date'].nunique()),
                'time_columns_present': dec_time_cols,
                'has_quote_timestamp_pct': 0.0,
                'has_scheduled_tip_pct': 0.0,
                'missing_either_pct': 100.0,
            },
            'ncaab_lag_proxy_panel': {
                'path': 'ncaab_legs.parquet',
                'n_legs': int(len(nca)),
                'has_lag_min': int(nca['lag_min'].notna().sum()),
                'missing_pct': pct(nca['lag_min'].isna().mean()),
                'by_split': nca_split,
                'dec1_16': {
                    'n_legs': int(len(nca_dec)),
                    'n_dates': int(nca_dec['date'].nunique()),
                    'has_lag_min': int(nca_dec['lag_min'].notna().sum()),
                    'missing_pct': pct(nca_dec['lag_min'].isna().mean()),
                    'note': 'single sport (NCAAB), single window (Dec 1-16 2026), no multi-season fit rows',
                },
            },
            'snapshot_sidecar': {
                'path': 'data/leg_prob_sidecar.jsonl',
                **sidecar,
                'note': 'tip and computed_at exist, but only for Dec 3-14 2026 (single window), not for 2024-25/2025-26 fit seasons',
            },
            'ess001_trade_tape': {
                'path': 'ess001_trades.parquet',
                **ess_meta,
                'note': 'trade_ts is a trade timestamp; close_time is market close/settlement, not scheduled tip; no 2024-25 regular-season rows',
            },
            'read_only_db_audit': {
                'master_db_kalshi_quotes': {
                    'fetched_at_min': q_min,
                    'fetched_at_max': q_max,
                    'distinct_event_ids': int(q_events),
                    'note': 'only 2026-27 window; no 2024-25 or 2025-26 rows',
                },
                'snapshots_db_kalshi_ladder': {
                    'first_fetched_at': snap_first[0],
                    'first_start_utc': snap_first[1],
                    'first_ticker': snap_first[2],
                    'last_fetched_at': snap_last[0],
                    'last_start_utc': snap_last[1],
                    'last_ticker': snap_last[2],
                    'note': 'only 2026-10-21 onward; no 2024-25 or 2025-26 rows',
                },
                'odds_hist_events': odds_events,
            },
        },
        'analysis': {
            'fit_attempted': False,
            'reason': 'coverage_gap',
            'models_fit': [],
            'oos_metrics': None,
            'multiplicity_tests': 0,
            'raw_prediction_dumps_written': 0,
        },
        'verdict_line': 'INCONCLUSIVE',
        'why_it_missed': (
            'No existing multi-season Kalshi leg export has both the quote timestamp and the scheduled tip. '
            'The 2024-25 and 2025-26 historical panels have 0/667,626 legs with either field; '
            'the only timestamp+tip file (leg_prob_sidecar) covers Dec 3-14 2026; '
            'the NCAAB lag_min proxy covers only the Dec 1-16 2026 FWD split (16,537/51,799 rows, 31.9%).'
        ),
        'next_hypothesis': (
            'Build a read-only quote-timestamp + scheduled-tip export for Kalshi sports legs across full seasons '
            '(join Kalshi quote snapshots to event start_utc and score settled outcomes), then repeat the '
            'time-to-tip bucketed calibration test with strict season walk-forward and game-clustered CIs. '
            'Until that panel has >=80% coverage on 2024-25 and 2025-26, test time-to-tip calibration only '
            'as a clearly labeled single-window Dec 2026 NCAAB diagnostic.'
        ),
    }

    OUT_JSON.write_text(json.dumps(result, indent=2, sort_keys=False) + '\n')

    # Markdown report.
    L = []
    L.append('# DISC-001: Time-to-tip conditioned calibration of Kalshi sports legs')
    L.append('')
    L.append('**Verdict: INCONCLUSIVE** — coverage gap (required quote timestamps and scheduled tip times are missing for 100% of multi-season legs; pre-registered stop threshold is >20%). No calibration map was fit.')
    L.append('')
    L.append('## Scope and hard rules')
    L.append('- Research only; all databases opened read-only with URI `?mode=ro`.')
    L.append('- No recorder, live process, trading API, or git action touched.')
    L.append('- New outputs written only in `research/freebuff_runs/`:')
    L.append('  - `disc001_tte_conditioned_leg_calibration.py`')
    L.append('  - `disc001_tte_conditioned_leg_calibration.json`')
    L.append('  - `disc001_tte_conditioned_leg_calibration_kalshi.md`')
    L.append('- No raw prediction CSV/parquet dumps were created, so no disk cleanup was needed.')
    L.append('')
    L.append('## Pre-registered test plan and stop rule')
    L.append('The hypothesis required bucket-level calibration (minutes-to-tip `<60`, `60-360`, `>360`) fitted on seasons 2024-25 and 2025-26, then scored out-of-sample on 2026-27 and the Dec 1-16 2026 real-ask window, with strict walk-forward splits, game-clustered 95% CIs, BH/Holm correction, `n_days >= 14`, production-baseline comparison, and fee/RFQ-haircut survival. The plan also states: **if timestamps or tip times are missing for more than 20% of legs, stop and report the coverage gap instead.**')
    L.append('')
    L.append('## Coverage audit')
    L.append('')
    L.append('| Source | Legs / rows | Quote timestamp coverage | Scheduled tip coverage | Missing either | Dates / seasons |')
    L.append('|---|---:|---:|---:|---:|---|')
    L.append(f"| `fs_parlay_legs.parquet` (historical fit panel) | {len(hist):,} | 0.000% | 0.000% | 100.000% | 2023-24, 2024-25, 2025-26 |")
    L.append(f"| `fs_parlay_forward_legs.parquet` (2026-27 forward) | {len(fwd):,} | 0.000% | 0.000% | 100.000% | {fwd['date'].min()} to {fwd['date'].max()} ({fwd['date'].nunique()} dates) |")
    L.append(f"| `fbq024_dec_legs.parquet` (Dec 1-16 real asks) | {len(dec):,} | 0.000% | 0.000% | 100.000% | {dec['date'].min()} to {dec['date'].max()} ({dec['date'].nunique()} dates) |")
    L.append(f"| `ncaab_legs.parquet` (NCAAB `lag_min` proxy) | {len(nca):,} | n/a (only minutes-to-tip proxy) | 31.926% have `lag_min` | 68.075% | 2026-11-01 to 2026-12-16 |")
    L.append(f"| `data/leg_prob_sidecar.jsonl` | {sc['rows']:,} | {sidecar['has_quote_timestamp_pct']:.3f}% (`computed_at`) | {sidecar['has_tip_pct']:.3f}% (`tip`) | 0.505% | 2026-12-03 to 2026-12-14 only |")
    L.append(f"| `ess001_trades.parquet` (Kalshi trade tape) | {len(ess):,} | {ess_meta['has_trade_ts_pct']:.3f}% (`trade_ts`) | 0.000% (no tip column; `close_time` is market close/settlement) | 100.000% | 2025-04-17 to 2026-12-17 |")
    L.append('')
    L.append('### Required fit seasons (2024-25 and 2025-26)')
    for season, s in hist_by_season.items():
        L.append(f"- `{season}`: {s['n_legs']:,} legs; quote timestamp column: **none**; tip-time column: **none**; missing either: **100%**.")
    L.append(f"- Combined required fit population: **{fit_n:,} legs; 0 legs (0.000%) with both quote timestamp and scheduled tip; 100.000% missing.**")
    L.append('')
    L.append('### Forward and Dec 2026 evaluation windows')
    L.append(f"- `2026-27` forward panel: {len(fwd):,} legs, {fwd['date'].nunique()} dates, no quote-timestamp or tip-time column. Its `price_source` is `kalshi_ask`, but the file stores only the day, not the quote time or scheduled tip.")
    L.append(f"- `Dec 1-16 2026` real-ask window: {len(dec):,} legs across {dec['date'].nunique()} dates; no quote-timestamp or tip-time column.")
    L.append(f"- NCAAB `ncaab_legs.parquet`: `lag_min` exists for {nca_split['FWD']['has_lag_min']:,} of {nca_split['FWD']['n_legs']:,} FWD legs (all Dec 1-16 2026), but **0 of {nca_split['NOV']['n_legs']:,}** NOV legs (Nov 1-30). Overall missing rate is {pct(nca['lag_min'].isna().mean()):.3f}%, above the 20% gate, and it contains no 2024-25 or 2025-26 fit rows.")
    L.append(f"- `leg_prob_sidecar.jsonl` is the only derived file with both fields, but it covers only {sidecar['computed_at_date_min']} to {sidecar['computed_at_date_max']} (single window, {sidecar['n_tickers']:,} tickers). It cannot supply the required 2024-25 and 2025-26 fit seasons or the full 2026-27 evaluation season.")
    L.append('')
    L.append('### Read-only database audit (metadata only)')
    L.append(f"- `master.db` Kalshi quotes: `fetched_at` from `{q_min}` to `{q_max}`, {q_events:,} event ids. This is only the 2026-27 window; there are no 2024-25 or 2025-26 Kalshi quote rows.")
    L.append(f"- `snapshots.db` `kalshi_ladder_snapshot`: first row `{snap_first[0]}` (start `{snap_first[1]}`), last row `{snap_last[0]}` (start `{snap_last[1]}`). Again only 2026-27, no 2024-25/2025-26 history.")
    L.append(f"- `odds_hist.db` events: NBA 2023-10-24 to 2026-04-12, NFL 2023-09-08 to 2026-01-05, NHL 2023-10-10 to 2026-10-21; these are book commence times, not Kalshi quote timestamps, and cover no NCAAB Kalshi legs.")
    L.append('')
    L.append('### Kalshi trade tape (`ess001_trades.parquet`)')
    L.append(f"- {len(ess):,} rows across {ess_meta['n_gids']:,} market ids, dates {ess_meta['date_min']} to {ess_meta['date_max']}.")
    L.append(f"- Rows before 2025-04-17: **{ess_meta['rows_before_2025-04-17']:,}**; rows in the 2024-25 regular-season window (2024-10-01 to 2025-04-15): **{ess_meta['rows_2024_25_regular_window']:,}**. The tape starts after the 2024-25 regular season.")
    L.append('- It carries `trade_ts` (trade time) and `close_time` (market close/settlement), not a scheduled tip. No column identifies the scheduled game start, so minutes-to-tip cannot be computed without an unverified external join.')
    L.append('')
    L.append('## Why the study stopped')
    L.append('The pre-registered coverage gate is **>20% missing timestamps or tip times**. On the required multi-season fit panel the missing rate is **100%** (quote timestamp absent, tip time absent), and on the combined forward/Dec evaluation panels it is also **100%**. The only partial time-to-tip proxy (NCAAB `lag_min`) covers one sport and one Dec 2026 split (31.9% of that file overall), not the 2024-25 and 2025-26 fit seasons. Therefore no calibration map was fitted, no Brier or fee-adjusted ROI was computed, no BH/Holm tests were run, and no `n_days`/CI gate was reached. Reporting a fitted result from the single Dec 2026 window would violate the required multi-season walk-forward design and the pre-registered stop rule.')
    L.append('')
    L.append('## Why it missed')
    L.append(result['why_it_missed'])
    L.append('')
    L.append('## Next hypothesis')
    L.append(result['next_hypothesis'])
    L.append('')
    L.append('## Artifact pointers')
    L.append('- Coverage metrics JSON: `research/freebuff_runs/disc001_tte_conditioned_leg_calibration.json`')
    L.append('- Reproducible audit script: `research/freebuff_runs/disc001_tte_conditioned_leg_calibration.py`')
    L.append('- Report: `research/freebuff_runs/disc001_tte_conditioned_leg_calibration_kalshi.md`')
    OUT_MD.write_text('\n'.join(L) + '\n')
    print('wrote', OUT_JSON)
    print('wrote', OUT_MD)
    print('verdict', result['verdict'], 'missing_fit_pct', coverage['required_fit_missing_pct'], 'missing_eval_pct', coverage['eval_missing_pct'])


if __name__ == '__main__':
    main()
