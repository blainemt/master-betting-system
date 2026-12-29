#!/usr/bin/env python3
"""Render the experiment report from its saved measurements."""
import csv
import json
from pathlib import Path

P = Path(__file__).resolve().parent
def load(name):
    return json.loads((P/name).read_text())
def pct(x):
    return '—' if x is None else f'{100*x:.2f}%'
def val(x):
    return '—' if x is None else f'{x:.5f}'
def comparison(label, result):
    a, b = result['before'], result['after']
    return f"| {label} | {a['n']:,} | {pct(a['hit_rate'])} | {val(a['brier'])} → {val(b['brier'])} | {val(a['logloss'])} → {val(b['logloss'])} | {pct(a['ece'])} → {pct(b['ece'])} |"


def main():
    m = load('metrics.json'); k = load('kalshi_metrics.json'); incident = load('nov2_regraded.json')
    hist = load('history_diagnosis.json'); inventory = load('graded_inventory.json'); gate = load('promotion.json')
    artifact = load('model_artifact.json'); coverage = load('box_coverage.json'); today = load('today_normal_combo.json')
    ci = m['graded']['ci']; hci = m['synthetic']['ci']
    rows = [comparison('Historical pseudo lines; refitted v1 recipe', m['synthetic']['overall'])]
    rows += [comparison('Historical '+label, r) for label, r in m['synthetic']['group'].items()]
    rows.append(comparison('All paired posted Dabble/Kalshi props', m['graded']['overall']))
    for dim in ['venue', 'side', 'rookie_status', 'market']:
        for label, r in m['graded'][dim].items():
            rows.append(comparison(label, r))
    lines = ["# NBA new-player prior repair and normal-line Kalshi replay — 2026-11-02", '',
        f"**Decision: do not promote `{gate['candidate']}`.** The candidate improves average posted-prop Brier and log loss, but the paired intervals include no improvement, only {ci['clusters']} dates are available, and Kalshi/assists regress. Rookie calibration is still insufficient. The active review policy remains `{gate['serving_policy']}`. No orders or service restarts were made.", '',
        'The earlier independent audit is preserved in [independent_audit/REPORT.md](independent_audit/REPORT.md). It evaluates a different hierarchical candidate and controlled V3 replay; its results are not pooled with the candidate or Kalshi replay here. Both evaluations reject promotion.', '',
        '## Diagnosis', '',
        '`history_n=6` is not the full modeling sample. [models/history_metadata.py](../../models/history_metadata.py) deliberately reports same-season positive-minute appearances; `sample_n` in each market reports the capped modeling history. The captured prediction has `sample_n=100` for Cade and Bane and `sample_n=6` for Yaxel. Across Dabble candidates the current-season counts include 2, 4, 5, 6, 7 and unknown, rather than six for everybody. Small NBA history is real for Yaxel; the claim that all veterans have no prior is false.', '',
        '| Player | All earlier NBA appearances | Last-season NBA games | Current-season games | Served market sample_n |',
        '|---|---:|---:|---:|---:|']
    for name in ['Cade Cunningham', 'Desmond Bane', 'Yaxel Lendeborg']:
        h = next(r for r in hist if r['player'] == name)
        r = next(r for r in incident['incident'] if r['player'] == name)
        lines.append(f"| {name} | {h['total_n']} | {h['by_season'].get('2025',0)} | {h['by_season'].get('2026',0)} | {r['incumbent_sample_n']} |")
    lines += ['',
        'The actual prediction path is `models/registry.py` → `models/v2/runtime.py` → captured daily NBA PMFs. Daily generation loads all locally verified regular-season seasons, uses date-batched state and the selected saved artifacts. [incumbent_artifacts.json](incumbent_artifacts.json) records the actual unpickled model classes, offsets, inputs and training cutoffs:', '',
        '| Market | Selected family / probability distribution | History and prior construction |',
        '|---|---|---|',
        '| Points | `v3_glm_empirical`; empirical count residual distribution | 7-appearance-half-life minutes × shrunk per-minute rate, with GLM correction and additional 3/14-half-life, usage, pace and position features |',
        '| Rebounds | `v3_glm_empirical`; empirical count residual distribution | Same feature/history architecture as points |',
        '| Assists | `v3_glm`; NB2, alpha 0.103941 | Same feature/history architecture; directly models assists |',
        '| Threes | `v3_glm`; NB2, alpha 0.144004 | Same feature/history architecture; directly models makes, with no 3PA × accuracy chain |',
        '| PRA | `p0_minutes_rate150_nb2_empirical`; empirical count residuals on the joint sum | L5 minutes × (all earlier P+R+A + 150 × .75)/(all earlier minutes + 150); no explicit season separation |', '',
        'In [V3State](../../models/v2/nba/v3_features.py), the shrink target is position × historical starting role, not a single league mean. It pools all earlier box rows in that group with a 100-minute default anchor (points .46, rebounds .18, assists .11, threes .05 per minute). The player rate uses up to 60 earlier appearances, appearance decay at half-lives 3/7/14 and 150 prior minutes. Histories persist across seasons; calendar offseason length does not reset the appearance decay. The GLM offsets actually selected are `points_chain_h7`, `rebounds_chain_h7`, `assists_chain_h7`, `threes_chain_h7`; the final mean can move either way after its correction.', '',
        '[p0.nba_features](../../models/v2/market/p0.py) has a misleading “same-season / prior-season anchor” docstring: its NBA implementation sums all supplied history and uses fixed defaults. It does not implement the separate own-player previous-season anchor that the comment suggests. PRA uses that helper. [models/nba.py](../../models/nba.py), the older fallback, does use L10 mean minutes and L25 per-minute rates with 150 minutes of league shrink. Its runtime league aggregate includes the full loaded archive, so blindly replaying that runtime at historical dates would leak future league totals; this experiment reconstructs running earlier-date totals instead.', '',
        'Role shrink can lower a high-volume shooter, but that does not explain every Under. Isolating the served V3 rate shrink before its GLM correction gives:', '',
        '| Player | Own decayed 3PM/min | Role prior 3PM/min | Prior weight | Mean change caused by rate shrink |',
        '|---|---:|---:|---:|---:|']
    for h in hist:
        lines.append(f"| {h['player']} | {h['own_weighted_threes_per_minute']:.5f} | {h['role_threes_per_minute']:.5f} | {pct(h['shrink_weight'])} | {h['projection_decrease_from_role_shrink']:+.3f} threes |")
    lines += ['',
        'Thus shrink pushes Bane and Yaxel down, while it pushes Cade slightly up. Yaxel has roughly half his effective rate weight in a broad forward/starter prior that lacks shooting volume. [history_diagnosis.json](history_diagnosis.json) preserves the calculation and each player’s six recent attempts/makes/minutes.', '',
        'The selector adds an Under concentration: 14 of the 16 archived selections are Less. The conservative policy compresses probabilities above .5, caps points at .64, then the Dabble selector requires .65. Consequently no points leg can qualify there. The function also preserves probabilities below .5 unchanged, so the two displayed side estimates need not sum to one. These are decision estimates, not a calibrated two-sided distribution. A few missed Unders do not establish a universal Under forecasting bias: on the full graded sample, saved Unders actually won more often than their mean saved probability. Direction and bucket results below distinguish selection concentration from calibration.', '',
        '## Implemented candidate', '',
        f"[models/nba_hierarchical.py](../../models/nba_hierarchical.py) implements `{artifact['version']}` as an isolated research model. For each rate:", '',
        '```text',
        'r_new = (n_current * current_per_minute_rate + k * player_prior_rate) / (n_current + k)',
        'k = min(20, previous_season_games), or 8 archetype games if no previous NBA season',
        'mu_threes = projected_minutes * blended_3PA_per_minute * posterior_3P_percentage',
        '```', '',
        'The own last-season rate receives only 60 minutes of peer smoothing. A newcomer prior pools up to 20 earlier-season peers of the same position, nearest by usage-opportunities per 36 and 3PA per 36; peers are exposure-capped and similarity weighted. Usage is a box-score proxy (FGA + .44 FTA + turnovers), not measured possession share. There is no league-average fallback. A timestamped, translated draft/college rate profile is supported, but no unverified college translations were invented; this run uses role archetypes. Without role/minute evidence or eligible position peers, it declines to project.', '',
        'Minutes use the last five appearances, restricting to recent starts when at least three are starts and at least two of the last three are starts. They do not use the target game’s minutes or starter flag. 3P accuracy has a beta prior: up to 200 prior attempts for veterans, 50 for newcomer peers. Current attempts update accuracy separately from volume. The count distribution moment-matches NB attempt thinning plus beta accuracy uncertainty; it is an approximation, not an exact beta/NB mixture. PRA variance is fitted to observed joint P+R+A, preserving aggregate covariance rather than summing independent variances. Strict integer Less excludes push mass.', '',
        'Dispersion fits use Oct–Dec 2024; monotone side-consistent logistic calibration uses Jan–Apr 2025. Shapes, priors and the calibration are frozen before the Oct 2025–Nov 2026 test. The test does not tune them on Nov 2 outcomes. Artifact timing is checked at scoring time. These are chronological retrospective tests on an archive already used in other repository research, not a newly blind prospective holdout.', '',
        '## Out-of-sample results', '',
        f"The box archive contains {sum(v['games'] for v in coverage.values()):,} completed regular-season games across 2023–26 season starts. The paired historical test contains {m['synthetic']['overall']['before']['n']:,} market/player-game observations ({m['synthetic']['overall']['before']['n']//5:,} player-games, five markets) over {hci['clusters']} UTC dates. Its strikes are **synthetic** floor(L10 mean)+.5, with a fixed incumbent-favorite side. Before is a refitted v1 recipe, not a reconstruction of the served historical V3 family. This cannot establish Kalshi profit or serving-V3 superiority.", '',
        f"For real posted props, all stored Dabble/Kalshi pick rows and every frozen-list version/grade are scanned read-only. Earliest proven pregame binary contracts are deduplicated by venue, event, normalized player, market, side and line. Final box statistics independently verify saved grades. Other sports and unsupported markets are inventoried, not scored by an NBA model. Pushes, voids, missing probabilities/history, pending boxes and unproven timing are excluded explicitly. Nov 2 date and later rows are held out of this evaluation. A saved Nov 1 slip without an original issuance timestamp is inventoried but excluded rather than assigning it an invented timestamp. See [graded_inventory.json](graded_inventory.json), [graded_file_inventory.json](graded_file_inventory.json) and [graded_source_extract.jsonl.gz](graded_source_extract.jsonl.gz).", '',
        f"There are {inventory['unique_paired_posted_contracts']:,} paired posted contracts, across only {ci['clusters']} UTC dates. Before uses the saved model probability from its original source; it is not retrospectively recomputed. These contracts include both sides and overlapping list sources, which are correlated; the bootstrap clusters entire dates. Frozen lists are inputs only and were not rewritten. Binary scoring is conditional on playing and on graded support; it does not estimate availability/DNP probabilities.", '',
        '| Cohort | n | Fixed-contract hit rate | Brier before → after | Log loss before → after | ECE before → after |',
        '|---|---:|---:|---:|---:|---:|', *rows, '',
        'Hit rate stays fixed in these paired comparisons because the contract/side/outcome is fixed. Changes in bucket membership are reported separately. ECE uses ten equal-width bins. “Confirmed rookie” requires earlier same-season roster experience=0; veteran requires experience>0. Unknown remains unknown. The large historical newcomer group means no earlier NBA season in the archive, not proof of rookie eligibility.', '',
        f"Posted paired Brier gain: {ci['brier']['gain']:.5f}, 95% date-cluster interval [{ci['brier']['lo']:.5f}, {ci['brier']['hi']:.5f}]. Log-loss gain: {ci['logloss']['gain']:.5f}, interval [{ci['logloss']['lo']:.5f}, {ci['logloss']['hi']:.5f}]. Positive gain is better. Historical pseudo-line gains are {hci['brier']['gain']:.5f} Brier and {hci['logloss']['gain']:.5f} log loss, but those have a different baseline and market construction.", '',
        'The uncalibrated hierarchical candidate is also preserved (`after_raw`) so improvements from the probability correction are not attributed solely to the prior. Per-market, per-side and per-rookie-status/observed-history calibration and hit rates are in [calibration.csv](calibration.csv), including historical synthetic and posted cohorts. Aggregate posted bucket results follow:', '',
        '| Version | Probability bucket | n | Mean p | Hit rate | Brier | Log loss |',
        '|---|---|---:|---:|---:|---:|---:|']
    with (P/'calibration.csv').open() as f:
        for r in csv.DictReader(f):
            if r['cohort'] == 'graded_posted_props' and r['dimension'] == 'all' and r['version'] in ('before', 'after'):
                lines.append(f"| {r['version']} | {r['bucket']}% | {r['n']} | {pct(float(r['predicted']))} | {pct(float(r['hit_rate']))} | {val(float(r['brier']))} | {val(float(r['logloss']))} |")
    independent = P/'independent_audit/graded_metrics.json'
    if independent.exists():
        other = json.loads(independent.read_text())['overall']['all']
        independent_historical = load('independent_audit/historical_metrics.json')['overall']['all']
        lines += ['',
            'The independently retained audit provides an additional controlled serving-family comparison, using its own uncalibrated hierarchical candidate and different rate/accuracy regularization. Its historical test is 2025–26 only, and its real-line baseline replays frozen served families rather than using the saved logged probabilities. Its sample and estimand differ, so these rows are deliberately separate:', '',
            '| Independent audit cohort | n | Fixed-contract hit rate | Brier before → after | Log loss before → after | ECE before → after |',
            '|---|---:|---:|---:|---:|---:|',
            comparison('Independent historical serving-family recipe', independent_historical),
            comparison('Independent controlled posted-contract replay', other), '',
            'That audit also fails its confidence/calibration gates and reports rookie ECE worsening to 10.76%. Its original report, source receipts, model and tests remain available unchanged under `independent_audit`; its candidate was not substituted into the parlay experiment.']
    lines += ['', '## Nov 2 incident legs', '',
        'These are retrospective reforecasts using only dates before Nov 2, not bets or a new live slip. The reported Cade and Bane threes legs occur in `dabble_candidates`, but neither is in the archived `dabble_selected`; Bane’s selected leg is assists. The report therefore evaluates the exact user-reported threes contracts explicitly rather than silently substituting the latest selected slip. All 16 archived selected legs are separately re-graded in [nov2_regraded.json](nov2_regraded.json).', '',
        '| Player / Less line | Old raw p / policy p | New calibrated Less p | New More p | Mean old → new | New minutes | New 3PA × 3P% | Outcome evidence |',
        '|---|---:|---:|---:|---:|---:|---:|---|']
    for name in ['Cade Cunningham', 'Desmond Bane', 'Yaxel Lendeborg']:
        r = next(x for x in incident['incident'] if x['player'] == name); p = r['projection']
        outcome = 'User reported 4: Less loses' if r['user_reported_threes'] == 4 else 'User reported 2+ live; final unknown'
        lines.append(f"| {name} {r['line']} | {pct(r['before_raw'])} / {pct(r['before_policy'])} | {pct(r['after'])} | {pct(r['after_over'])} | {r['incumbent_mean']:.3f} → {p['means']['threes']:.3f} | {p['minutes']:.1f} | {p['means']['three_attempts']:.2f} × {pct(p['three_pct'])} | {outcome} |")
    lines += ['',
        'The corrected model does **not** justify an automatic More flip on Yaxel. Its pregame More estimate is still below 50%. Nor does a last-season blend automatically raise every veteran: Bane’s previous-season shooting volume is below his hot six-game current sample, so the explicit blend lowers his mean. That is a substantive limitation of the requested prior rule, not a reason to tune it retrospectively until the known outcome looks favorable.', '',
        '## Kalshi normal-line challenge', '',
        f"The read-only ladder extract contains {k['audit']['snapshot_rows']:,} NBA snapshots. `game_lines.db` contains game moneylines/spreads/totals and **zero Kalshi rows**, so it cannot supply historical player-prop asks. In-play `live_snipe` scans are inventoried separately and excluded from pregame probability calibration. Existing combo fills/grades are read only as observational evidence. Exact extracts and outputs: [kalshi_quote_extract.jsonl.gz](kalshi_quote_extract.jsonl.gz), [kalshi_candidates.jsonl.gz](kalshi_candidates.jsonl.gz), [kalshi_replays.json](kalshi_replays.json), [kalshi_metrics.json](kalshi_metrics.json).", '',
        'A normal line is the closest available Kalshi rung to a previously captured balanced Dabble main line, with the same scheduled event, player and stat, at most 2.5 points or 1 count away. This is explicitly a nearest normal rung, not an assertion that Kalshi labels its own main lines. A separately labelled closest-to-50%-market-price rung is only a proxy on dates without a sportsbook reference. Each normal candidate has a 25–75¢ ask and at least a 3 percentage-point model-minus-ask gap. The selector uses one player once, at most two legs per event, 8–15 legs, and product-of-ask indicative gross return 500–1000x. It may return no feasible combo.', '',
        'For every slate, all prices and main-line references must be captured before a single decision time, 30 minutes before the earliest scheduled start. The historical availability replay allows quotes up to 24 hours old; it does not assume they remained executable. The ready builder defaults to 15 minutes. DNP/missing outcomes do not remove candidates before selection; a known losing leg resolves the conjunction, otherwise missing/scalar outcomes remain unresolved. No target minutes, starters or final statistics enter the selector.', '',
        '| Strategy | Slates scanned | Feasible combos | Wins / resolved | Hit rate | Equal-unit hypothetical ROI |',
        '|---|---:|---:|---:|---:|---:|']
    for label, title in [('normal', 'Normal main-reference rungs, 8–15 legs'), ('center_proxy', 'Market-center proxy, 8–15 legs'),
                         ('alt40_edge', '40 easy Yes alts, same ≥3pp edge rule'), ('alt40_padding', '40 easy Yes alts, edge rule relaxed')]:
        r = k[label]
        lines.append(f"| {title} | {r['slates']} | {r['combos']} | {r['wins']} / {r['resolved']} | {pct(r['hit_rate'])} | {pct(r['roi'])} |")
    lines += ['',
        f"Those are the same payout target and recorded quote universe. The unconstrained-edge 40-leg arm is a labelled padding comparison, not a proposed value strategy. Because feasible dates differ, this is not a balanced randomized head-to-head test; the per-date receipts show the overlap. The normal strategy has only {k['normal']['resolved']} resolved trials after exact scheduled-fixture matching. Zero wins is entirely compatible with a rare fair 500–1000x event, so these results establish neither positive expected value nor statistical inferiority. The per-leg evidence is more informative:", '',
        '| Normal-line probability source | Side observations | Mean p | Hit rate | Brier | Log loss |',
        '|---|---:|---:|---:|---:|---:|']
    for label, r in [('Kalshi normalized paired asks', k['per_leg']['normal']['market_no_vig']),
                     ('Candidate, all normal sides', k['per_leg']['normal']['model']),
                     ('Candidate, normal Over', k['per_leg']['normal']['sides']['over']),
                     ('Candidate, normal Under', k['per_leg']['normal']['sides']['under']),
                     ('Candidate, selected normal-combo legs', k['selected_leg_calibration']['normal']['model'])]:
        lines.append(f"| {label} | {r['n']} | {pct(r['predicted'])} | {pct(r['hit_rate'])} | {val(r['brier'])} | {val(r['logloss'])} |")
    lines += ['',
        'Both sides of each normal contract are included, so pooled hit/mean probabilities of 50% are a mathematical consequence, not calibration proof. There are half as many distinct contracts as side observations. Candidate probabilities score worse than the paired-price benchmark on normal lines, and the selected apparent-edge legs are overconfident. Detailed probability buckets and sides are in [kalshi_calibration.csv](kalshi_calibration.csv). No validated main-line edge is established.', '',
        '**Pricing limitation:** product of asks is not an executable combo price. Every simulated multiplier/ROI is labelled hypothetical; a 5% stake-surcharge sensitivity is included, not represented as the current exchange fee formula. Correlation within a game is not estimated from these few slates. Product model probabilities assume independence and are accompanied by broad joint probability bounds. No historical RFQ for a newly selected combo exists. The already-recorded Oct 31 40-leg D800 combo had an actual 0.0011 quoted price (~909x before fees), versus a 0.0004147 product of asks (~2412x). Its receipt/official grades show a loss, ROI −100%; that one observational result is not a matched counterfactual.', '',
        '## Builder and reproducibility', '',
        '[build_normal_combo.py](build_normal_combo.py) is a standalone stdlib CLI with no network, credentials or order-code imports. It accepts an explicit candidate schema, rejects unverified main lines, stale/started quotes and nonpositive model edge, enforces player/game constraints and returns either a paper combo or an explicit infeasibility result. It uses a bounded deterministic beam search, not an exact optimizer. Production-mode inputs require `calibration_status=validated`; the current candidate is deliberately research-only.', '',
        '```bash',
        'python3 research/codex_fix_newplayers_2026-11-02/build_normal_combo.py candidates.json --output combo.json',
        '',
        '# Reproduce the archived Nov 2 preview, allowing research-only probabilities:',
        'python3 research/codex_fix_newplayers_2026-11-02/build_normal_combo.py \\',
        '  research/codex_fix_newplayers_2026-11-02/today_normal_candidates.json \\',
        f"  --as-of '{today['asof']}' --max-age-minutes 60 --research-only \\",
        '  --output research/codex_fix_newplayers_2026-11-02/today_normal_combo_reproduced.json',
        '```', '']
    if today['combo']:
        c = today['combo']
        lines += [f"The captured Nov 2 example returns {c['n_legs']} legs and an indicative {c['indicative_gross_multiplier']:.1f}x product multiplier. It is an archived paper preview, not a current actionable quote. [today_normal_combo.json](today_normal_combo.json) contains every leg, model p, exact side and Kalshi ask. The default current-time invocation must not be used to revive this archived quote.", '']
    lines += ['```bash',
        'python3 research/codex_fix_newplayers_2026-11-02/backtest.py',
        'python3 research/codex_fix_newplayers_2026-11-02/kalshi_backtest.py',
        'python3 research/codex_fix_newplayers_2026-11-02/write_report.py',
        'python3 -m pytest -q tests/test_nba_hierarchical.py tests/test_conservative_review.py',
        '```', '',
        'Saved metrics/receipts are the exact reported run; reruns consult read-only local data and may see subsequently recorded grades. The code writes only this research directory. The test run passed 35 tests, covering own-season weighting, newcomer peers, no league fallback, attempt/accuracy separation, recent starts, date leakage, artifact cutoffs, integer push handling, stale/unvalidated candidate rejection, payout bounds, duplicate-player/event constraints and selection independence from outcomes.', '',
        '## Promotion gate and preservation', '',
        'The candidate is not wired into `today_slips` generation because the promotion condition failed. Required posted evidence is still missing: both paired score intervals must show improvement over enough independent dates, newcomer calibration must hold, and important market/venue cohorts must avoid material regression. The exact failures in [promotion.json](promotion.json) are:', '',
        *[f'- `{reason}`' for reason in gate['reasons']], '',
        'Further work should collect a prospective unchanged-policy record at real normal-line asks, validate the rookie/role priors and separately calibrate the selected edge region. The existing evidence does not authorize promotion of either the NBA policy or the 500–1000x combo strategy.', '',
        'Protected hashes are recorded in [protected_before.json](protected_before.json) and [protected_verification.json](protected_verification.json). No task command writes `data/real_bets` or `data/lists`. All real-bet files and primary frozen JSON lists match their initial hashes. With the existing services continuing, 19 rendered list artifacts changed during the run; those observed changes are recorded and were neither restored nor included in this commit. All 22 checked serving artifacts match. Existing unrelated workspace/index changes, including any independent audit artifacts, are excluded from this local commit. The original app/recorder PIDs and start times are recorded; port 8787 and the recorder were not restarted. No real bets or pushes were made.', '']
    (P/'REPORT.md').write_text('\n'.join(lines))


if __name__ == '__main__':
    main()
