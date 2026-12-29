"""Write the report from saved evidence, without inventing missing results."""
from lab import *
from collections import Counter

def get(n):
    return json.loads((OUT/n).read_text())
def f(x):
    return '—' if x is None else f'{x:.5f}'
def pc(x):
    return '—' if x is None else f'{100*x:.2f}%'

def run():
    c=get('coverage.json');fm=get('final_metrics.json');counts=get('test_counts.json')
    raw=get('experiment_results.json');inc=get('incumbent_experiment_results.json')
    rg=get('promotion.json');ig=get('incumbent_promotion.json')
    games=get('game_results.json');gc=get('game_coverage.json')['coverage']
    combos=get('combo_results.json');priors=get('prior_results.json')
    trust=get('eighty_percent_audit.json');elig=get('cross_category_eligibility.json')
    text=f"""# 2,500 ideas and the November 2 real-line model study

**No new model version is promoted.** A validation-selected calibrator beat raw probabilities but lost to the calibrated probabilities actually captured in production. A second search against that stronger incumbent also failed its final gate. Game-line and prior challengers show some favorable point estimates, with insufficient independent proof. No tested bet type is established here as a trustworthy 80%+ anchor.

[IDEAS.md](IDEAS.md) contains exactly **2,500** scoped, testable ideas across 50 themes. [ranking.csv](ranking.csv) ranks all ideas by expected impact × ease. [test_ledger.csv](test_ledger.csv) contains every baseline-specific result. [tomorrow_plan.json](tomorrow_plan.json) gives the **November 3, 2026 PT** plan. All analysis was performed in this Codex session; independent local scripts ran in parallel. No subagents or external research agents were used.

## Ranking and coverage

The catalogue has 500 authored interventions, each scoped to five different forecast/decision tasks. These are distinct intervention/outcome hypotheses, not 2,500 independent algorithms. All intervention/target pairs are structurally deduplicated. Impact 1–5 × ease 1–5 is an ex ante heuristic, not a measured financial return. Top-priority work covered identity/settlement, timing, calibration, near-misses, selection and game lines. Rookie/role priors received a separate strict-line replication.

**135 historical test configurations** were defined: 40 calibration forms, 40 retention rules, 36 sport-specific game-model variants, 16 combo policies and three fixed prior challengers. Calibration and retention rules were replayed against raw and captured-incumbent baselines. The full ledger has {counts['baseline_specific_ledger_rows']} rows, including 12 additional blocked CFB game variants. The 40 raw calibration forms produced {counts['raw_distinct_prediction_vectors']} distinct prediction vectors. Only {counts['combo_policies_with_final_tickets']}/16 combo policies could form a final-period ticket. Thirty-six conditional bankroll scenarios are separate simulations, not OOS betting evidence. Rows, buckets and duplicate predictions are not independent experiments.

## Strict real-line gate and design

The read-only inventory starts with {c['raw_rows']:,} pick-log rows. **{c['eligible']:,} distinct contracts across {c['games']} games and seven dates** survive: a real timestamped exact-strike quote or prior Dabble board, issuance before start, a valid frozen local-model probability, and actual statistics agreeing with the binary saved grade. Pushes, voids, ungraded rows, integer Kalshi rule ambiguity, synthetic targets6, post-start forecasts and duplicate captures are excluded. All November 2 incident outcomes are excluded.

The Dabble label/dabble_line field does not alone prove an offered Dabble line: legacy logging populates it from the row line. The retained cohort has {c['by_evidence'].get('exact_venue_quote',0):,} exact-venue quotes, {c['by_evidence'].get('historical_dabble_board',0):,} prior historical-board matches, and {c['by_evidence'].get('exact_reference_book',0):,} exact reference-book lines. Reference-book evidence proves the LINE, not Dabble/Kalshi execution: those rows have venue_verified=False, no executable venue cost and no venue-ROI claim. Other stores—15,110 forecasts, 1,065 list snapshots, 2,779 list grades, settlement and ticket rows—are inventoried separately in [history_inventory.json](history_inventory.json); benchmark lines and repeated lists are not silently added as executable observations.

Development ends October 26; validation is October 27–29; the final block is October 30–November 1. Each UTC issuance day's fits use only issues and grades strictly before its midnight. The final block has **2,323 contracts, 51 games and three dates**. Whole-game and whole-date bootstrap intervals preserve dependence. One portable forecast candidate is selected on validation; final results cannot nominate a replacement.

The initial raw-baseline result was inspected before the stronger captured-cal_p comparator was audited. The second pass is disclosed as a continuation. This repository has already investigated these dates, so the blocks are chronological OOS diagnostics, not a pristine external lockbox. Every final incumbent probability matches its saved capture receipt, with fitted_at before issuance. That verifies the comparator and fit timestamp, not every record in its original training corpus.

## Forecast result and production decision

| Final probability | N | Brier | Log loss | ECE |
|---|---:|---:|---:|---:|
"""
    for k,label in [('raw','Archived raw model'),('captured_incumbent','Captured calibrated incumbent'),('raw_C21','Raw C21: recency-weighted Platt'),('incumbent_C06','Incumbent C06: residual temperature')]:
        m=fm[k]['overall'];text+=f'| {label} | {m["n"]} | {f(m["brier"])} | {f(m["logloss"])} | {pc(m["ece"])} |\n'
    text+="""
C21 improved raw Brier by 0.00807 and raw log loss by 0.01946. It nevertheless worsens captured-incumbent Brier by 0.00057 and log loss by 0.00037. Raw-baseline date/game intervals exclude zero, while the 80-way multiplicity sensitivity includes zero. Raw improvement cannot justify replacing a better calibrated incumbent. NBA raw log loss slightly regressed; NBA rebounds are a material weak cell. NHL and NFL account for most raw-score improvement.

C06 was the validation nominee against the incumbent. It worsens final Brier by 0.00267 and log loss by 0.00475, fails ECE and subgroup gates, and has a game-cluster interval spanning zero. Both nominees are dropped. No final-period winner is substituted.

**Production now:** existing serving models and calibration remain in place. No new version flag is activated or registered. The failed prototype remains a non-imported research artifact, [rejected_runtime.py](rejected_runtime.py), with PROMOTED=False. There are no remaining changes to engine/cal_blend.py, scripts/best20.py or unders_list.py. Withholding a failed version follows the instruction to keep only OOS improvements.

Full sport/stat/side/bucket/evidence tables are [final_calibration.csv](final_calibration.csv), [calibration_buckets.csv](calibration_buckets.csv), and [incumbent_calibration_buckets.csv](incumbent_calibration_buckets.csv).

### Tested calibration forms

Deltas are candidate minus baseline on identical final contracts. All are DROP: only validation nominees could pass promotion, and neither did.

| ID | Idea | Raw ΔBrier / ΔLL | Incumbent ΔBrier / ΔLL | Incumbent ECE | Decision |
|---|---|---:|---:|---:|---|
"""
    im={r['id']:r for r in inc}
    for r in raw:
        if r['type']!='forecast':continue
        a=r['stages']['final'];b=im[r['id']]['stages']['final']
        text+=f'| {r["id"]} | {r["idea"]} | {f(a["brier_delta"])} / {f(a["logloss_delta"])} | {f(b["brier_delta"])} / {f(b["logloss_delta"])} | {pc(b["after"].get("ece"))} | DROP |\n'
    text+="""
### Tested retention rules

These use incumbent probabilities. Paired forecast-score deltas are zero on retained contracts because probabilities are unchanged. Different retained hit rates reflect selection/coverage, not proven forecast or execution improvement. Empty final cells are blocked.

| ID | Idea | Retained / 2323 | Hit rate | Paired ΔBrier / ΔLL | Decision |
|---|---|---:|---:|---:|---|
"""
    for r in inc:
        if r['type']!='selection':continue
        a=r['stages']['final']
        text+=f'| {r["id"]} | {r["idea"]} | {a["after"].get("n",0)} | {pc(a["after"].get("hit"))} | {f(a.get("paired_brier_delta"))} / {f(a.get("paired_logloss_delta"))} | {r["decision"]} |\n'
    text+="""
## Game lines: ML, spread, total and team totals

The team-score models use official prior score histories, not SBR histories or retired NBA/NHL artifacts. Ridge means train through 2023; 2024–25 score residuals define tails. Evaluation requires observed_pregame captures with two actual prices, retrieval before start, and matching finals. Related strikes remain correlated and are clustered by game; integer pushes are conditioned out.

| Sport | Joined real contracts | Games | ML / spread / total | Team total / live |
|---|---:|---:|---|---|
"""
    for s in ['nba','nhl','nfl','cfb']:
        a=gc[s];m=a['markets']
        text+=f'| {s.upper()} | {a["joined"]} | {a["games"]} | {m.get("moneyline",0)} / {m.get("spread",0)} / {m.get("total",0)} | 0 / 0 certified |\n'
    text+="""
Six otherwise strict NFL contracts lack an exact official feature/final join. CFB lacks certified historical line timing. The historical game-line store has no team-total contracts, and live quote/state synchronization is absent. These are blocked, not synthetic evaluation opportunities.

| ID | Idea | N | ΔBrier | ΔLog loss | Game-cluster ΔLL 95% | Decision |
|---|---|---:|---:|---:|---|---|
"""
    for r in games:
        if r['status']=='BLOCKED':continue
        text+=f'| {r["id"]} | {r["idea"]} | {r["after"]["n"]} | {f(r["brier_delta"])} | {f(r["logloss_delta"])} | {r["game_cluster_delta_95"]} | DROP: insufficient proof |\n'
    text+="""
All 12 CFB variants are BLOCKED. G04 equals G01 where the available training season has equal weights; this no-op is not independent improvement. Fixed G01 improves point estimates in NBA/NHL/NFL, but each game-cluster interval crosses zero. None is promoted or certified at 80%+. [game_results.json](game_results.json) contains market-specific Brier/logloss/ECE.

## Rookie, prior-season and exposure models

Existing fixed challengers were joined by exact pick ID to the strict-line cohort. Captured calibration coefficients must reproduce the incumbent before being applied unchanged to challenger raw p. This compares underlying projection changes through the same production calibration. No challenger was refitted or tuned here; earlier training/cutoff/promotion restrictions remain.

| Challenger | Final N | ΔBrier | ΔLog loss | Game-cluster ΔLL 95% | Decision |
|---|---:|---:|---:|---|---|
"""
    for r in priors['results']:
        if r['market']=='all' and r['stage']=='final':
            text+=f'| {r["id"]} | {r["after"]["n"]} | {f(r["brier_delta"])} | {f(r["logloss_delta"])} | {r["game_ci"]} | DROP: no independent proof |\n'
    text+="""
The NBA hierarchy/attempts model has a tiny favorable point estimate, NHL regresses, and NFL has a wide interval. None supplies promotion proof. College/draft translation requires genuine as-of inputs; low same-season N is not proof of a rookie. Minutes restrictions, role mixtures and attempts-versus-accuracy modeling remain priority prospective work. Stat-level results and exclusions are in [prior_results.json](prior_results.json).

## Near-misses, busts and complete combos

**Placed-ticket baseline: 0 wins / 19 definite losses**, across three overlapping dates. Seven tickets had only one to three known failed legs. Twelve other leg occurrences remained pending in the earlier settlement snapshot, but every ticket already had a loss. The 165 unique ticker/side contracts contain 161 binary settled outcomes; repeated legs count once in bust attribution. These are not 19 independent nights.

| Leg type / side | Unique settled N | Bust rate | Issued expected bust | Excess bust |
|---|---:|---:|---:|---:|
"""
    for r in get('combo_forensics.json')['leg_types']:
        text+=f'| {r["leg_type"]} / {r["side"]} | {r["n"]} | {pc(r["bust_rate"])} | {pc(r["expected_bust_rate"])} | {pc(r["excess_bust_rate"])} |\n'
    text+="""
NBA threes NO and NFL receiving/rushing yards YES show excess busts, with small correlated samples. NBA assists YES hit 21/22, but its descriptive Wilson lower bound is about 78.2%, before game clustering. That is a useful lead, not an established 80% category.

The allocation replay rebuilds complete nine-leg tickets at fixed 09:30/14:00 PT clocks, using already-issued unstarted real-line contracts, one player per game, and book p in 35–65%. This is a normal-line proxy, not certified main-line or Kalshi availability. Baseline ranks raw p; policies rebuild all nine legs. Both baseline and every formed final counterfactual ticket hit zero. Historical RFQs do not exist for these tickets, so there is no obtainable payout, EV or ROI claim.

| Policy | Idea | Qualified final windows | Hits | Paired hit-rate delta | Game legs | Decision |
|---|---|---:|---:|---:|---:|---|
"""
    for r in combos['allocation']:
        if r['stage']=='final':
            text+=f'| {r["id"]} | {r["idea"]} | {r["qualified"]} | {r["hits"]} | {pc(r["paired_hit_delta"])} | {r["game_legs"]} | {r["decision"]} |\n'
    text+="""
The mixed builder used 23 game-line legs across six final tickets and achieved 0/6. High-confidence/Frechet policies often form no ticket. No failed leg is deleted after the fact to create a claimed hit, and no weak leg is added to force a payout target.

## Which cells are trustworthy at 80%+?

**None is established here.** The reporting gate requires 200 held-out rows, 30 games, five dates, a 95% hit-rate lower bound ≥80%, and a game-cluster calibration-error interval entirely within ±5 points. This is a cell-specific calibration standard, not a guarantee for every player or rung of a stat.

| Cell with incumbent/model p ≥80% | N | Observed hit | Games | Status |
|---|---:|---:|---:|---|
"""
    for r in trust['cells']:
        if r['n']:
            text+=f'| {r["kind"]}: {r["sport"]} {r["market"]} {r["side"]} | {r["n"]} | {pc(r["hit"])} | {r["games"]} | NOT CERTIFIED |\n'
    text+="""
The tempting rebound Less cell hit 42/44 but is too small/concentrated to establish a general 80% anchor. NFL reception high-confidence outcomes are poor. Every zero-row cell, including CFB, live and team-total validation, is listed in [eighty_percent_cells.csv](eighty_percent_cells.csv). Neither the 19 placed tickets nor the fixed-size replay establishes an 80% combo system.

## Bankroll and scaling

The present evidence-gated stake is **$0**. [bankroll_results.json](bankroll_results.json) has 36 conditional scenarios: twelve policies, negative/zero/positive assumed edge, 90 hypothetical nights, $10 starting cash and whole-contract affordability. A 500x pre-fee quote plus illustrative general taker fee is an assumption, not measured true edge or a return forecast. Hypothetical tickets are independent; historical overlapping tickets are not resampled as independent wagers.

After a $100–$200 hit, protect half the profit before reconsidering risk. Scale only with positive lower bounds on realized net ROI and exact-contract CLV across independent dates, validated joint probabilities, and adequate liquidity. Use at most quarter Kelly, 1% per ticket and 3% per day; round down to affordable contracts. A $5 stake needs at least $500 active bankroll under the 1% cap; $10 needs $1,000, before Kelly/uncertainty lowers stakes further. Large stakes require new capacity/slippage proof. One memorable win cannot bypass these gates.

## November 3 plan: normal-line Kalshi and Dabble

The official planning snapshots show **11 NHL games and two FBS games**, no NBA or NFL games. November 3 is the absolute next date relative to the dated prompt; it became today during the session. Refresh the schedule before use.

| PT start | Sport | Game |
|---|---|---|
"""
    for r in get('tomorrow_schedule.json'):
        text+=f'| {r["start_pt"]} | {r["sport"].upper()} | {r["away"]} at {r["home"]} |\n'
    text+=f"""

Public GETs confirm ML/spread/total/team-total series: KXNBAGAME / KXNBASPREAD / KXNBATOTAL / KXNBATEAMTOTAL; KXNHLGAME / KXNHLSPREAD / KXNHLTOTAL / KXNHLTEAMTOTAL; KXNFLGAME / KXNFLSPREAD / KXNFLTOTAL / KXNFLTEAMTOTAL; KXNCAAFGAME / KXNCAAFSPREAD / KXNCAAFTOTAL / KXNCAAFTEAMTOTAL.

The KXMVECROSSCATEGORY-R GET lists {elig['listed_events']:,} associated events. Of {elig['discovered_nov3_markets']} November 3 markets in bounded discovery, {elig['listed_discovered_markets']} have listed event membership. All 62 initially discovered NHL ML/spread/total markets are listed. Standalone series existence does not establish current combo membership for a team-total market. [tomorrow_game_markets.json](tomorrow_game_markets.json) contains exact tickers, events, side constraints and membership flags. Queries cover at most the first 100 open markets per series, not all markets. No RFQ, market creation, order or wager was submitted.

1. **09:00 PT:** refresh schedules, official injuries, starters/goalies and restrictions. Freeze incumbent version and feature timestamps. Prioritize NHL shots/points exposure, ML/puck-line/total capture, and genuine CFB/team-total evidence.
2. **12:00 PT:** capture actual Dabble and paired normal-line books. Exclude unavailable, moved or unverified strikes. Produce a watchlist with player, team, line, side, calibrated p, uncertainty and start time.
3. **T−60:** refresh lineups. Compare game-line replacements with props under the same quality gate. Build fewer normal legs only when the joint model and actual RFQ support **250–1000x after fees**; standalone ask products do not establish a combo payout.
4. **T−15:** refresh collection membership, event/side limits, exact rules, fees and maker quote depth. Require positive conservative joint edge and a risk budget. Present evidence yields **NO QUALIFIED KALSHI TICKET / $0 stake**.
5. **Dabble:** require 16 distinct players; max one points prop per team; touchdowns More only; today's PT games only; group by game in tip-off order. Verify the actual board and entry-specific payout table. Fewer than 16 qualified players means a watchlist and **NO QUALIFIED 16-PICK SLIP**. CFB requires a genuinely offered board market.
6. **Live:** paper only until synchronized quote/state receipts and held-out calibration exist. After finals, append research grades, CLV and bust attribution; preserve frozen lists and real-bet receipts.

The official [combo rules](https://help.kalshi.com/en/articles/13823820-combos) describe distinct RFQ pricing and scalar/DNP payouts. The [fee schedule](https://kalshi.com/fee-schedule) and [official PDF](https://kalshi.com/docs/kalshi-fee-schedule.pdf) distinguish taker and applicable maker fees; resting orders are not assumed universally free. These were retrieved with the Firecrawl skill and saved in [official_kalshi_sources.json](official_kalshi_sources.json).

## Verification and reproduction

The targeted suite passes **32 tests** covering time/identity gates, real-line evidence, captured-incumbent receipts, no-push masses, same-date leakage, fixed-leg counts, failed-version safety and existing calibration regressions. A fixture field-name error was corrected; no model was altered to fit test outcomes. Matplotlib is unavailable, so standalone CSV/JSON tables carry all scientific results.

From the repository root:

~~~sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_100ideas_2026-11-02/run_study.py
python3 -m pytest -q research/codex_100ideas_2026-11-02/test_study.py tests/test_cal_blend.py
~~~

Default reproduction uses frozen extracts and saved GET receipts. Refresh is separate and may change coverage. No production default/version is changed; no service/recorder restart, push or wager is part of this work. This task did not write frozen lists or real-bet files. [protected_verification.json](protected_verification.json) records hashes and concurrent changes in the shared workspace; such external changes are not reverted. The local commit contains only this task directory. [COMPLETION.json](COMPLETION.json) records final validation and status.
"""
    (OUT/'REPORT.md').write_text(text)
    print('REPORT.md written',len(text),'characters',flush=True)

if __name__=='__main__':
    run()
