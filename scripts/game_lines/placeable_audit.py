"""Read-only Wave12 audit. Run with python3 -m scripts.game_lines.placeable_audit."""
import csv
import json
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from engine import parlay_rules, placeable
from models.v2 import runtime
from research.cal89.wave10_backtest import load, filters

ROOT = Path(__file__).resolve().parents[2]
MARKETS = ('ML', 'SPREAD', 'TOTAL')


def game_row(row):
    return not row.get('player') and str(row.get('market', '')).upper() in MARKETS


def historical(rows):
    groups = defaultdict(list)
    for row in rows:
        if game_row(row) and row.get('y') in (0, 1):
            groups[f"{row['source']}/{row['timing']}/{row['league']}/{row['market']}"].append(row)
    return {key: filters(rs) for key, rs in sorted(groups.items())}


def connect(name):
    c = sqlite3.connect((ROOT / 'data' / name).as_uri() + '?mode=ro', uri=True)
    c.row_factory = sqlite3.Row
    c.execute('BEGIN')
    return c


def build(date='2026-10-28', now=None):
    import top_lists
    import game_model
    now = now or datetime.now(timezone.utc)
    c, snapshots = connect('master.db'), connect('snapshots.db')
    try:
        candidates, scored, excluded = [], [], Counter()
        for sport in ('nba', 'nfl', 'nhl', 'mlb'):
            for row in placeable.cached_extra_rows(c, snapshots, sport, date, now):
                if not game_row(row):
                    continue
                candidates.append(row)
                mp = top_lists.model_prob(row, date)
                if not mp or mp.get('prob') is None or mp.get('skip') or mp.get('unranked'):
                    excluded[f"{sport}/{row['market']}/{placeable.missing_model_reason(row)}"] += 1
                    continue
                scored.append(dict(row, p_model=mp['prob'], model_version=mp.get('version'), model_note=mp.get('note')))
        archived, conflicts = load(c)
        forecast_inventory = [dict(r) for r in c.execute("SELECT league,market,model,count(*) AS n,sum(y IN (0,1)) AS graded FROM forecasts WHERE player IS NULL OR player='' GROUP BY 1,2,3")]
    finally:
        c.close()
        snapshots.close()
    daily = []
    for path in sorted((ROOT / 'data/predictions').glob('games_*.json')):
        gs = json.loads(path.read_text()).get('games', [])
        daily.append(dict(path=str(path.relative_to(ROOT)), leagues=dict(Counter(g['league'] for g in gs)),
                          supported=sum(g['league'].upper() not in runtime.RETIRED_GAME_LEAGUES for g in gs)))
    cv = []
    for path in sorted((ROOT / 'models/v2/games/artifacts').glob('*_cv.csv')):
        rows = list(csv.DictReader(path.open()))
        families = [k for k in (rows[0] if rows else {}) if k not in ('date', 'season', 'home', 'away', 'y', 'market')]
        cv.append(dict(path=str(path.relative_to(ROOT)), n=len(rows), retired=path.name.split('_')[0].upper() in runtime.RETIRED_GAME_LEAGUES,
                       model89_by_family={k:sum(max(float(r[k]), 1-float(r[k])) >= .89 for r in rows if r[k]) for k in families},
                       ask_available=False, gate_intersection=None))
    lines = connect('game_lines.db')
    try:
        line_inventory = [dict(r) for r in lines.execute('SELECT sport,market,count(*) AS n,sum(price_assumed) AS assumed_price_rows FROM game_lines GROUP BY 1,2')]
    finally:
        lines.close()
    return dict(date=date, captured_at=now.isoformat(), status='NOT-READY' if not scored else 'SEE_ADMISSION',
                methodology='Offline cached evidence only; no orders/network. Tonight uses future PT-day events and explicit captured Kalshi asks. Candidate sources may overlap. Historical earliest captures retain source/timing cohorts; pick_log price is an execution-price proxy, not proven best ask. Retired historical models are diagnostic only. CV families are separate diagnostics, not selected production forecasts; no quote join or invented asks. No market price substituted for Model %. No gates changed.',
                tonight=dict(candidates=len(candidates), cohorts=dict(Counter(f"{r['league']}/{r['market']}" for r in candidates)), model_excluded=dict(excluded), selection=placeable.select(scored), captured_ask_le90=sum(0 < r['venue_price'] <= .90 for r in candidates), candidate_sources=dict(Counter(r['candidate_source'] for r in candidates))),
                historical=historical(archived), historical_conflicts=conflicts,
                forecasts_inventory=forecast_inventory, daily_forecasts=daily, cv_inventory=cv, game_lines_inventory=line_inventory,
                simulator=game_model.simulator().__name__ if game_model.simulator() else None,
                required_artifacts={
                    'NBA_NHL':'Retrain and validate game models on permitted non-SBR score histories; retain provenance, prior-only feature cutoffs, temporal CV and calibrated exact-contract forecasts. Existing SBR-derived pickles/CSVs/daily files remain retired.',
                    'NFL_ML':'A fresh games_<date>.json with NFL event identity, p_home_win, model version and features_asof from saved nfl_h2h model and strictly earlier history; existing daily cache has no supported NFL entry.',
                    'SPREAD_TOTAL':'A supported simulator probability hook or cached exact-side/line forecast adapter backed by a calibrated margin/total distribution, including integer push/greater-than semantics. NFL existing spread fallback is explicitly unvalidated. Existing totals pickles/CV are not a served daily total forecast.',
                    'HISTORICAL_INTERSECTION':'Frozen pregame exact-contract model probability with version/cutoff, event/side/line identity, explicit contemporaneous Kalshi ask and timestamp, and binary settlement. Historical sportsbook American odds and assumed juice are not Kalshi asks.'})


def main():
    report = build()
    path = ROOT / 'research/cal89/gamelines_wave12_2026-10-28.json'
    path.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(dict(path=str(path), tonight=report['tonight']['selection']['counts'], candidates=report['tonight']['candidates'], historical=report['historical']), indent=2))


if __name__ == '__main__':
    main()
