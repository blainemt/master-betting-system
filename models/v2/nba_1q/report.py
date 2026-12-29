"""Render a report from saved metrics; no evaluation or fitting here."""
import json
from .data import OUT,ROOT
R=ROOT/'research/nba_1q'
def render():
    v=json.loads((OUT/'validation.json').read_text()); m=json.loads((R/'metrics.json').read_text())
    text='''# NBA first-quarter points and rebounds — RESEARCH

Default off (`NBA_1Q_MODEL=1` explicitly enables research inference). No app/server integration, no wagers, no changes to frozen lists or real bets.

## Data and accounting

Public ESPN summary play-by-play (`https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=ID`), local full summaries plus `data/nba_factors/summary_slim/` joined to `data/raw/nba_box/`. Slim scoring flags are reconstructed from successful-shot text and score increments. Full summaries take precedence. New fetches are cached only in `data/nba_1q/summary/`; refresh is sequential, at most one request per 1.1 seconds. The Oct 21–30 scoreboard audit downloaded 35 missing completed summaries. Existing historical coverage is regular-season focused; this is not a claim of every NBA postseason game.

'''
    text+=f"Coverage: {v['games']:,} games, {v['player_games']:,} player-games, {v['start']} through {v['end']} (ESPN UTC calendar dates). Points mismatch: **{v['points_mismatch_rate']:.4%}** ({v['points_mismatches']}); rebounds mismatch: **{v['rebounds_mismatch_rate']:.4%}** ({v['rebounds_mismatches']}). Both exceed 99% agreement. Parse errors: {len(v['errors'])}.\n\n"
    text+='''Validation compares all-period derived player totals against full-game box scores, not Q1 versus full-game totals. Rebounds require an athlete participant and exact Offensive/Defensive Rebound type; team/deadball rebounds are excluded. Residual discrepancies can reflect ESPN attribution corrections. Games with any scoring attribution mismatch are excluded from modeling; rebound discrepancies are reported rather than silently rewritten. Starters initialize the Q1 floor, substitutions credit elapsed minutes to the outgoing player, and remaining players are credited to the horn. This is an estimate without official stint reconciliation. Assists use the second participant on successful assisted shots. Pace is FGA + 0.44 FTA + TOV, a proxy rather than exact possessions.

Derived data: `data/nba_1q/player_q1.pkl`. UTC date batching is conservative: features use dates strictly earlier than the target date, including no same-day updates. No full-game prediction cache was assumed to be point-in-time. Instead, rolling last-5/10 full-game expectations are the pregame projection and baseline line proxy. Historical realized starter flag and minutes are used only as prior-game inputs; current-game role is used only for evaluation strata.

## Frozen design and forward splits

'''
    for k,x in m['splits'].items(): text+=f"- {k}: {x['start']}–{x['end']}; {x['n']:,} player-games / {x['games']:,} games.\n"
    text+='''
At least five prior player games are required for evaluation. There is no survivor filter based on future games, but these results are conditional on playing and do not model DNP/void risk. The last complete season is split into early calibration and later holdout, as explicitly allowed by this task; it is not a wholly untouched full-season holdout. Current-season results are also separated in the metrics artifact. Data-accounting bugs were corrected before the final rerun; no model hyperparameters were tuned to holdout outcomes.

Features: rolling Q1/full-game form, shrunk player Q1 share with historical position priors, expected starter rate and Q1/full-game minutes, prior team pace and opponent Q1 scoring/rebound allowance, home/away and rest. Position priors are pooled across roles; expected starter/minutes features provide role conditioning. Opponent rebound allowance is an empirical player-rebound proxy, not a rebound-chance tracking statistic.

Families fixed before evaluation: Poisson GLM, histogram Poisson boosting, XGBoost Poisson, LightGBM Poisson, empirical count classifier (ExtraTrees), and equal-probability GLM/empirical/LightGBM ensemble. The empirical count distribution preserves 0/2/3-point lumpiness and models zero mass directly. Parametric families use training-only variance/mean dispersion (not separately fit by role; role enters their mean). Seed 20261030, two training threads. Family selection uses raw nearest-strike log loss on calibration data only; isotonic calibration is fitted only there. Both selected families are empirical. There is no subsequent test-driven rescue of the failed ladder calibrator.

Baseline: mean = 0.27 × rolling full-game expectation; NB variance/mean 2.4 for points, 1.3 for rebounds. Nearest strike = floor(baseline mean)+0.5, bounded to 0.5–12.5; ladder = all half-point strikes through mean+3, capped at 12.5. One over label per strike is scored; Less is its exact complement, so Brier/log loss are identical for the two sides. Ladder rows within a player-game are correlated and do not represent independent bets.

## Out-of-sample metrics

| Stat / lines / role | Family | n | Brier | Log loss | ECE (10 bins) |
|---|---|---:|---:|---:|---:|
'''
    for stat,market in m['markets'].items():
        for lines,groups in market['evaluations'].items():
            for role,pair in groups.items():
                for kind,x in pair.items(): text+=f"| {stat} / {lines} / {role} | {kind} | {x['n']:,} | {x['brier']:.5f} | {x['logloss']:.5f} | {x['ece']:.5f} |\n"
    text+='\n## Confident tail (one preferred side per strike, p ≥ 60%)\n\n| Stat / lines / role | Family | Tail n | Share | Mean claim | Hit rate |\n|---|---|---:|---:|---:|---:|\n'
    for stat,market in m['markets'].items():
        for lines,groups in market['evaluations'].items():
            for role,pair in groups.items():
                if role not in ('all','starters','bench'): continue
                for kind,x in pair.items(): text+=f"| {stat} / {lines} / {role} | {kind} | {x['tail_n']:,} | {x['tail_share']:.2%} | {x['tail_pred']:.2%} | {x['tail_hit']:.2%} |\n"
    text+='\n## Reliability (nearest strike, all players)\n\n| Stat | Family | Probability bin | n | Mean probability | Observed over rate |\n|---|---|---|---:|---:|---:|\n'
    for stat,market in m['markets'].items():
        for kind,x in market['evaluations']['nearest']['all'].items():
            for b in x['bins']:
                if b['n']: text+=f"| {stat} | {kind} | {b['lo']:.1f}–{b['hi']:.1f} | {b['n']:,} | {b['pred']:.3f} | {b['obs']:.3f} |\n"
    text+='\nFull role/ladder reliability bins and family calibration scores are in `metrics.json`. Paired date-cluster bootstrap (1,000 resamples) baseline minus model log-loss intervals:\n\n'
    for stat,market in m['markets'].items(): text+=f"- {stat}: {market['date_cluster_bootstrap_logloss_gain_95ci']}; shuffled-training-label GLM calibration log loss {market['shuffled_label_calibration_logloss']:.5f}.\n"
    text+='''
Leakage checks: assert every feature max date < target date; same-game label mutation test including starters/minutes; shuffled training labels evaluated only on calibration data. The >0.03 nearest-strike log-loss gain trigger for dropping the most important feature was not reached. Importance is saved for inspection. We do not claim the shuffled count GLM must be 0.693: outcome base rates vary by strike.

## Decision and calibration standard

**RESEARCH for both stats.** Nearest-strike Brier and log loss improve, but calibration fitted only at nearest strikes fails badly across the ladder, including extreme isotonic outputs. That is a substantive failure, not evidence of a betting edge. No model was retuned after observing it.

`data/iteration/list_model_calibration.md` requires official graded lists, model-source rows, one grade per unique leg, and pushes excluded. `docs/architecture/MODEL_V2.md` additionally requires proven OOS gap buckets with N ≥ 200 (`top_lists.py:PROVEN_N`) and a 95% lower confidence bound exceeding mean break-even. Synthetic historical strikes do not satisfy that standard; no actual historical Dabble-strike or prospective official-list record exists here. Aggregate tail hit rates do not certify individual high-probability bins. Thus neither stat can be promoted even if its nearest-strike score improves.

## Commands and operations

```bash
python3 scripts/dabble_1q_capture.py                  # one shot; returns if daemon owns lock
python3 scripts/dabble_1q_capture.py --loop           # foreground daily loop
python3 -m models.v2.nba_1q.refresh --start 2026-10-21 --end 2026-10-30
python3 -m models.v2.nba_1q.data
python3 -m models.v2.nba_1q.train
python3 -m models.v2.nba_1q.report
NBA_1Q_MODEL=1 python3 -m models.v2.nba_1q.predict --date 2026-10-30
python3 -m models.v2.nba_1q.grade --poll --commit-final
python3 -m pytest -q tests/test_nba_1q.py
kill "$(cat data/nba_1q/capture.pid)"                 # stop only this capture daemon
kill "$(cat data/nba_1q/grade.pid)"                   # stop only this grader
```

The capture daemon has a nonblocking advisory lock, PID in `data/nba_1q/capture.pid`, and log in `capture.log`. It wakes every 20 minutes during 10:00–19:30 America/Los_Angeles, daily. Only future advertised starts without actualStart or a live/closed fixture state are ingested. Each JSONL selection retains raw market/selection/price, UTC capture time, fixture and matchup identity. All snapshots remain; `lines/DATE_last_pregame.json` marks the latest valid snapshot per fixture/player/stat/side (older strikes are superseded). This is last observed pregame, not guaranteed closing line. Raw fixture responses are separately cached. Capture retains every first-quarter market type, while probabilities support points/rebounds only. The daemon does not restart itself after machine reboot.

Research prediction output is `data/nba_1q/predictions/DATE.json`, matching captured lines and retaining unmatched/unsupported statuses. Current matchup context is resolved where the local scoreboard and latest team agree; otherwise the latest-known team/opponent is used with an explicit warning. Current roster changes, injuries and confirmed lineup changes remain unverified. No live app integration.

Tonight's grading uses final ESPN summaries, polls every 10 minutes until 23:30 PT, and writes `GRADE_2026-10-30.md` plus machine-readable grades. With `--commit-final`, it makes a local commit of only that grade document after all five finals (or at the deadline); its hash is written to `data/nba_1q/grade_commit.txt`. This does not push. Pending and unmatched players remain explicit; no inferred wins. The preliminary Shannon selection was marked skip and is excluded. Research probabilities for tonight use only prior dates and are sanity checks, not OOS evidence.

Next: collect prospective strikes and confirmed lineups; reconcile ESPN rebound revisions and substitution stints; preregister a ladder-aware calibration design on a new earlier fold and reserve a fresh holdout before attempting promotion. Daily raw capture and fetched summaries can grow; runtime artifacts and large caches remain untracked. Nothing touches the server, recorder, other workers, real bets or frozen lists.
'''
    pid=(OUT/'capture.pid').read_text().strip() if (OUT/'capture.pid').exists() else 'missing'
    text+='\nCapture PID at report generation: '+pid+'. Verify with `ps -p '+pid+' -o pid,args`.\n'
    (R/'REPORT.md').write_text(text)
if __name__=='__main__': render()
