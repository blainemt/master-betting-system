"""Offline W2 game-market inventory using the production placeable path."""
import hashlib
import json
import socket
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from engine import parlay_rules, placeable
from scripts.game_lines.placeable_audit import connect

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'research/loop_runs/confident_picks_wave15_2026-10-28'
SPORTS = ('nba', 'nhl', 'nfl')
MARKETS = ('ML', 'SPREAD', 'TOTAL')


def game_candidate(row):
    return (row.get('league') in SPORTS and not row.get('player')
            and row.get('market') in MARKETS)


def build(now=None):
    import top_lists
    now = now or datetime.now(timezone.utc)
    report = dict(captured_at=now.isoformat(), rules_sha256=hashlib.sha256(
        (ROOT / 'engine/parlay_rules.py').read_bytes()).hexdigest(),
        method='Read-only cached future PT-day events; exact captured asks; existing model adapters only. No network, orders, Odds API calls, or rule changes. Counts are source observations, potentially overlapping. pass_89/pass_90/pass_gap are cumulative; pass_confirmed equals numeric passes for non-props (participation gate not applicable). Cached evidence is not live revalidation.',
        dates={})
    with patch.object(socket.socket, 'connect', side_effect=RuntimeError('Offline audit: network prohibited')):
        c, s = connect('master.db'), connect('snapshots.db')
        try:
            for day in ('2026-10-28', '2026-10-29'):
                cells, qualified = {}, []
                for sport in SPORTS:
                    rows = [r for r in placeable.cached_extra_rows(c, s, sport, day, now) if game_candidate(r)]
                    for market in MARKETS:
                        cell = dict(candidates=0, scored=0, pass_89=0, pass_90=0,
                                    pass_gap=0, pass_confirmed=0, admitted=0)
                        excluded, sources = Counter(), Counter()
                        for row in (r for r in rows if r['market'] == market):
                            cell['candidates'] += 1
                            sources[row['candidate_source']] += 1
                            mp = top_lists.model_prob(row, day)
                            if not mp or mp.get('prob') is None or mp.get('skip') or mp.get('unranked'):
                                excluded[(mp or {}).get('skip') or (mp or {}).get('unranked') or placeable.missing_model_reason(row)] += 1
                                continue
                            cell['scored'] += 1
                            r = placeable.fields(dict(row, p_model=mp['prob']))
                            p, ask = r['p_model'], r['ask']
                            p_ok = parlay_rules._number(p) and .89 <= p <= 1
                            ask_ok = p_ok and parlay_rules._number(ask) and 0 < ask <= .90
                            gap_ok = ask_ok and p - ask <= parlay_rules.MAX_MODEL_ASK_GAP + 1e-12
                            cell['pass_89'] += int(p_ok)
                            cell['pass_90'] += int(ask_ok)
                            cell['pass_gap'] += int(gap_ok)
                            cell['pass_confirmed'] += int(gap_ok)
                            ok, reasons = parlay_rules.admit(r)
                            cell['admitted'] += int(ok)
                            if gap_ok:
                                qualified.append(dict(r, admitted=ok, rejection_reasons=reasons, model=mp))
                        cells[f'{sport}|{market}'] = dict(cell, sources=dict(sources), model_excluded=dict(excluded))
                report['dates'][day] = dict(cohorts=cells, numeric_qualifiers=qualified,
                    totals={k: sum(v[k] for v in cells.values()) for k in ('candidates', 'scored', 'pass_89', 'pass_90', 'pass_gap', 'pass_confirmed', 'admitted')})
        finally:
            c.close()
            s.close()
    return report


def main():
    report = build()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'W2_placeable_expansion.json').write_text(json.dumps(report, indent=2, default=str) + '\n')
    lines = ['# Wave15 W2 placeable expansion', '',
             'ML, SPREAD (including NHL puck lines), and TOTAL already enter the production placeable builder for NBA/NHL/NFL. confident_picks_rebuild consumes that builder; no missing market kind was found. No admission or estimator changes were needed.', '',
             'Offline cached inventory; no live validation, network calls, orders, or Odds API credits consumed. Existing retired NBA/NHL artifacts remain excluded. Counts may overlap across cached sources. All gate columns are cumulative. For non-props, confirmation is not applicable, so pass confirmed equals pass gap.', '',
             '| Date | Sport/market | Candidates | Scored | Pass 89 | Pass 90 | Pass gap | Pass confirmed | Admitted |',
             '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for day, result in report['dates'].items():
        for key, cell in result['cohorts'].items():
            lines.append('| ' + ' | '.join(map(str, [day, key] + [cell[k] for k in ('candidates','scored','pass_89','pass_90','pass_gap','pass_confirmed','admitted')])) + ' |')
    today = report['dates']['2026-10-28']['totals']['admitted']
    lines += ['', f'Today: {today} admitted non-prop observations. ' + ('No paper HC tickets; conditional rebuild was not triggered because no non-prop leg admits.' if not today else 'Rebuild requires current quote validation before any live-data claim.'), '',
              'The JSON records source counts and model exclusion reasons for every cohort. Rules remain Model ≥89%, ask ≤90¢, model-minus-ask gap ≤15 points, with existing participation and NBA prop YES requirements unchanged.']
    (OUT / 'W2_SUMMARY.md').write_text('\n'.join(lines) + '\n')
    print(json.dumps({day: result['totals'] for day, result in report['dates'].items()}, indent=2))


if __name__ == '__main__':
    main()
