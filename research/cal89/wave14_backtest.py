"""Frozen-history robustness audit; no network, DB or production writes."""
import hashlib
import json
from collections import defaultdict

from engine.parlay_rules import _number
from research.cal89.wave10_backtest import ROOT, market, numeric, summary
from research.cal89.wave13_joint import confirmed

DEST = ROOT / 'research/loop_runs/confident_picks_wave14_2026-10-28'


def selected_summary(rows):
    """Keep missing grades in coverage; exclude them only from scored metrics."""
    rows = list(rows)
    graded = [r for r in rows if type(r.get('y')) is int and r['y'] in (0, 1)]
    stats = summary(graded)
    games = defaultdict(list)
    missing_game = 0
    for r in graded:
        game = r.get('event_id') or r.get('game')
        if not game:
            missing_game += 1
            continue
        games[(r.get('date'), str(game))].append(r)
    means = [sum(r['y'] for r in rs)/len(rs) for rs in games.values()]
    return dict(stats, selected=len(rows), ungraded=len(rows)-len(graded),
                known_game_clusters=len(games), missing_game_rows=missing_game,
                game_balanced_hit_rate=sum(means)/len(means) if means else None,
                largest_game_share=max(map(len, games.values()), default=0)/len(graded) if graded else None)


def robustness(rows):
    rows = list(rows)
    dates = sorted({r.get('date') for r in rows if r.get('date') not in (None, 'unknown', '')})
    nights = {d: selected_summary(r for r in rows if r.get('date') == d) for d in dates}
    # A held-out date is never used to fit or change a threshold. This is sensitivity,
    # not a trained walk-forward model or a source of new independent observations.
    leave_out = {d: selected_summary(r for r in rows if r.get('date') in dates and r['date'] != d)
                 for d in dates}
    hits = [v['hit_rate'] for v in leave_out.values() if v['hit_rate'] is not None]
    return dict(overall=selected_summary(rows), nights=nights, leave_one_night_out=leave_out,
                leave_one_night_out_hit_range=[min(hits), max(hits)] if hits else None,
                unknown_date_selected=sum(r.get('date') in (None, 'unknown', '') for r in rows))


def build(rows):
    groups = defaultdict(list)
    for r in rows:
        if r.get('league') in ('nba', 'nhl'):
            groups['/'.join((r['league'], r['source'], r['timing'], market(r)))].append(r)
    out = {}
    for name, rs in sorted(groups.items()):
        joint = [r for r in rs if numeric(r)]
        out[name] = dict(captures=len(rs),
                         model_ge89=robustness(r for r in rs if _number(r.get('p')) and .89 <= r['p'] <= 1),
                         numeric_joint=robustness(joint),
                         confirmed_joint=robustness(r for r in joint if confirmed(r)))
    return out


def main():
    source = ROOT / 'research/cal89/wave13_joint.json'
    raw = source.read_bytes()
    archive = json.loads(raw)
    cohorts = build(archive['rows'])
    report = dict(status='NOT-READY', input=str(source.relative_to(ROOT)),
                  input_sha256=hashlib.sha256(raw).hexdigest(),
                  filters=dict(model_min=.89, ask_max=.90, gap_max=.15,
                               starter=True, in_lineup=True, player_required=True),
                  inherited_conflicts=archive['conflicts'], cohorts=cohorts)
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST/'W3_backtest.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    pct = lambda x: '—' if x is None else f'{x:.1%}'
    lines = ['# Wave14 W3 — algorithm backtest extension', '',
             '**SYSTEM READY / TONIGHT EMPTY remains the supplied operational status. Historical ≥89% reliability is NOT SUPPORTED by this audit.**', '',
             'Offline robustness extension of frozen Wave13 earliest-contract history. No new graded nights are created. Model≥89%, ask≤90¢, gap≤15 points and explicit boolean starter AND in_lineup remain fixed. Confirmed cohorts require a player; team markets appear only in numeric diagnostics. This script does not re-run the full production admission or ticket scanner and cannot establish executable supply.', '',
             '| League/source/timing/market | Numeric wins/graded (selected) | Nights | Game-balanced hit | Largest game share | Leave-night-out hit range | Confirmed wins/graded |',
             '|---|---:|---:|---:|---:|---|---:|']
    for name, c in cohorts.items():
        a, b = c['numeric_joint'], c['confirmed_joint']['overall']
        s = a['overall']; span = a['leave_one_night_out_hit_range']
        interval = '—' if span is None else '–'.join(map(pct, span))
        lines.append(f"| {name} | {s['wins']}/{s['n']} ({s['selected']}) | {len(a['nights'])} | {pct(s['game_balanced_hit_rate'])} | {pct(s['largest_game_share'])} | {interval} | {b['wins']}/{b['n']} |")
    lines += ['', '## Model-only concentration (diagnostic, before price and participation)', '',
              '| Cohort | Wins/graded | Nights | Leave-night-out hit range |',
              '|---|---:|---:|---|']
    for name, c in cohorts.items():
        a = c['model_ge89']; s = a['overall']
        if not s['selected']:
            continue
        span = a['leave_one_night_out_hit_range']
        interval = '—' if span is None else '–'.join(map(pct, span))
        lines.append(f"| {name} | {s['wins']}/{s['n']} | {len(a['nights'])} | {interval} |")
    lines += ['', '## Interpretation and limits', '',
              'All numeric-joint evidence in this frozen archive is concentrated in single-night cohorts, leaving no scored remainder when that night is removed. Model-only cohorts above provide broader sensitivity diagnostics but cannot validate the stricter joint selection.', '',
              'Selection precedes grade availability: ungraded selected contracts remain in the denominator reported as selected, but never become losses or wins. The JSON includes per-night coverage, mean model, Brier, leg-level Wilson intervals, omitted-night metrics and unknown game/date counts. Unknown dates contribute only to overall metrics; unknown games never become a shared fabricated game. Game IDs are clustered with event night. Game-balanced hit averages each known game’s leg hit fraction equally; it is a sensitivity diagnostic, not a ticket hit rate or dependence-adjusted confidence interval. Largest game share uses all graded legs as denominator, with missing-game coverage shown separately in JSON.', '',
              'Leave-one-night-out removes each known event night in turn without fitting, tuning or changing the selection rule. A single-night cohort has no scored remainder. The range measures historical concentration; it is not prospective validation or a confidence interval. Sources overlap and remain separate, as do league, timing and market. Post-start pregame probabilities cannot validate a live estimator. Wilson intervals remain independent-leg descriptions and do not account for clustering.', '',
              'The numeric NHL and live cohorts cannot substitute for confirmed pregame NHL points-under evidence or NBA PROP YES evidence. A high numeric hit rate with zero confirmed observations does not establish the required admission probability. Synthetic confirmation fixture success establishes pipeline behavior only; it supplies no empirical outcomes. No threshold search, outcomes enrichment, external API calls, DB mutations, app restart or order submission occurs.', '',
              'Next evidence needed: freeze pregame model, executable ask and timestamped confirmed participation together, select by unchanged production rules, then grade future nights and paper tickets. Until then, retain current policy and distinguish numeric candidates from placeable tickets.', '',
              f"Input SHA256: `{report['input_sha256']}`. Inherited excluded conflicts: `{report['inherited_conflicts']}`.", '',
              'Reproduce: `python3 -m research.cal89.wave14_backtest`.',
              'Tests: `python3 -m pytest -q tests/test_cal89_wave14.py tests/test_cal89_wave13.py tests/test_cal89_ticket_backtest.py`.']
    (DEST/'ALGO.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(cohorts=len(cohorts), confirmed_graded=sum(c['confirmed_joint']['overall']['n'] for c in cohorts.values())), indent=2))


if __name__ == '__main__':
    main()
