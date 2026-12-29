"""Render the report from saved results; no data sources or live services are changed."""
import json
from pathlib import Path
O=Path(__file__).resolve().parent;R=O.parents[1]
def read(n):return json.loads((O/n).read_text())
def n(x):return f'{x:+.5f}'
def ci(x):return '['+', '.join(n(q) for q in x)+']' if x is not None else 'n/a'
def metrics(a):return f"{n(a['brier'])} {ci(a['game_ci95'][0])} | {n(a['ll'])} {ci(a['game_ci95'][1])}"
t=read('ticket_results.json');r=read('recorder_results.json');c=read('cbb_prereg_results.json');a=read('analysis_results.json');old=json.loads((R/'research/nightly_deep_2026-12-02/analysis_results.json').read_text());f=read('frozen_refits.json');e=read('experiment_results.json');oldrel=json.loads((R/'research/nightly_deep_2026-12-02/reliability.json').read_text());newrel=read('reliability.json');b=[]
def add(s):b.append(s)
add('''# Nightly deep pass — December 3, 2026 Pacific

No promotion and no rollback. Differences below are candidate or model minus the same-side ask; negative Brier or log loss is better. Log loss clips probabilities to [.001,.999]. Recorded asks are price benchmarks, not proof of an individual-leg fill. All one-date and exposed diagnostics are exploratory; game clustering does not supply date-level replication.

## Grading (Dec 2)

The ledger records **18 tickets**, all settled losses: total all-in cost **$18.9531**, payout **$0**, net **−$18.9531**, realized ticket ROI **−100.00%**. This uses the corrected 8:15 PM entry, not its superseded subtotal. It is combo-fill ROI, not a hypothetical single-leg strategy. [Calculation](ledger_results.json).

The 18 located ticket receipts contain 287 distinct NBA/NHL ticker-sides; 286 have binary native settlement and one Towns market settled scalar and is excluded. The table reapplies the current `cal_prob` mapping after `serve_p_or_none` to saved model p and the recorded selected-side `live_ask`; where a side repeats across receipts the lexicographically first receipt is retained. Some NO `ask_at_place` fields are YES-side asks, so they are not used as NO asks. Exact leg quote timing and the mapping originally issued at that quote are not independently authenticated, and the selected tickets were not preregistered as this performance test. Clusters are games, with 10,000 paired bootstrap draws. [Receipts, labels and results](ticket_results.json).

| Sport / market | Sides / games | Production − ask Brier [game CI] | Production − ask log loss [game CI] |
|---|---:|---:|---:|''')
for k,v in t['segments'].items():add(f"| {k.replace('|',' / ')} | {v['n']} / {v['games']} | {metrics(v)} |")
add('''
The forward tracker imported the pre-tip, filtered Dec 2 YES pools into its seed after the slate; it is a selected diagnostic, not a preregistered prospective test. It contains 146 binary settled rows: 71 NBA rows in two games and 75 CBB rows in 11 games. The `cal_p` in the NBA rows is the tracker's rounded alt-ladder output; CBB `cal_p` is its separate reliability rule, not a promoted `cal_prob` cell. CBB market/team identity has not been independently audited. The following uses the seed's saved p and ask; CIs with only two NBA games are particularly unstable. [Tracker scoring](ticket_results.json).

| Sport / market, tracker rule | Sides / games | Tracker p − ask Brier [game CI] | Tracker p − ask log loss [game CI] |
|---|---:|---:|---:|''')
for k,v in t['forward_seed_segments'].items():add(f"| {k.replace('|',' / ')} | {v['n']} / {v['games']} | {metrics(v)} |")
add('''
The quote-time logger's only located snapshot was at 10:18 PM PT Dec 2 and all 2,182 rows have Dec 3 game dates: it did not capture the Dec 2 slate. The Dec 2 morning `daily_grading` log says **0 frozen legs**, and no separate Dec 2 paper freeze was found in the checked paper path. Absence here does not prove every archive was searched.

Recorder T−60 final-score-derived outcomes are a different population with both sides and multiple strikes, not native settlement receipts or contemporaneously issued reconstructed p. Production NBA/NHL game-line weights are zero, so production−ask and both CIs equal zero by construction. [Recorder details](recorder_results.json).

| Recorder market | Sides / games | Reconstructed − ask Brier [game CI] | Reconstructed − ask log loss [game CI] |
|---|---:|---:|---:|''')
for k,v in r['segments'].items():add(f"| {k.replace('|',' / ')} | {v['n']} / {v['games']} | {n(v['reconstructed_minus_ask_brier'])} {ci(v['reconstructed_game_ci95'][0])} | {n(v['reconstructed_minus_ask_logloss'])} {ci(v['reconstructed_game_ci95'][1])} |")
add('''
## Prereg scoring

The Dec 1 calibration freeze is `fc32a0e91` at 01:09:00 PT Dec 1; the Dec 2 freeze is `acc3dad6c` at 01:30:17 PT Dec 2. We matched earliest post-freeze YES shadow model/ask observations to native binary settlement. The candidate rule is **calculated afterward** from those observations; no independently issued candidate prediction was located, and contract/team identity is not independently audited. These are matching-input sensitivities, not qualifying issued forecasts or evidence of fills. In particular, the 60 Dec 2 games below must not be confused with the separately guarded CBB freeze: round 441 accounted for 54 priced games, accepted 20, and retained 34 exclusions. We do not override those exclusions or claim these 60 are 60 accepted games. [Shadow matching, skips, intervals and multiplicity](cbb_prereg_results.json); [receipts](cbb_prereg_receipts.json.gz).

| Calibration freeze / CBB cell | Sides / games / PT dates | Candidate − ask Brier [game CI] | Candidate − ask log loss [game CI] |
|---|---:|---:|---:|''')
for k,z in c['sets'].items():
 for fam,v in z['segments'].items():add(f"| {k} / {fam} | {v['n']} / {v['games']} / {v['dates']} | {metrics(v)} |")
add('''
College has no defined current alt-ladder production comparator, so ask is the specified comparison. Each cell requires **100 games and 30 dates**. The Dec 1 matched-input sensitivity has 111 games on two dates in each cell; the Dec 2 sensitivity has 60 games on one date in each cell. Independently issued candidate forecasts located: **0** for these matched samples. The game counts are upper bounds before identity/custody exclusions, not qualifying primary counts. The winner candidate has w=0 and is ask-identical.

The Dec 1 set specifies 24 one-sided tests, Holm and a five-set multiplier; the Dec 2 set specifies 24 tests and a six-set multiplier; unobserved tests count p=1. The two-date uncentered percentile resampling yields empirical zero tail frequency for both spread and total endpoints even after those multipliers, but two dates cannot estimate a credible date distribution and the required issuance and 30-date gates fail. The one-date set has no date CI and unavailable tests count p=1. No corrected significance or promotion is claimed from these diagnostic frequencies.

For **Nov 29 v1/v2**, the earlier authenticated Nov 29 paper sample remains NBA high prop **39 sides / 8 games / 1 date** and NFL high prop **85 / 4 / 1**, separately for both sets; no additional qualifying high-bucket primary observations were located. Against both production and ask, Nov 29 v1 NBA Brier −0.00024 [−0.00698, +0.00209] and log loss −0.00054 [−0.02555, +0.00986]; v2 +0.00049 [−0.00507, +0.00396] and +0.00127 [−0.01832, +0.01094]. Both NFL rules give +0.00094 [−0.00255, +0.00339] and +0.00441 [−0.00686, +0.01230]. These are the earlier paper scoring, not newly independent evidence. [Original calculations](../nightly_deep_2026-11-30/score_results.json).

For **Nov 30 v1/v2**, no qualifying unselected primary paper sides were located; neither has an authenticated game-line model/ask pair in the checked sources. The Dec 1 and Dec 2 calibration sets likewise have no qualifying NBA/NHL game, NBA/NFL high-prop, or CFB primary pair located; the Dec 2 forward seed contains zero NBA raw p≥.95 cases. All older game-line cells with only retrospective reconstruction remain unavailable. The four Nov 29/30 sets have 12 one-sided endpoints per set and their frozen set multipliers are respectively 1, 2, 3 and 4; missing tests count p=1. Each has a 100-game / 30-date per-cell gate, and no valid date-cluster significance is available from the one-date paper sample. The older Nov 30/Dec 1 selected-ticket sensitivities remain separate and ineligible; the Dec 2 selected-ticket high-bucket sensitivity contains zero eligible NBA sides. [Ticket sensitivity](prereg_results.json).

For the Nov 29 road-trip × early-tip experiment, Nov 30 goalie rebound × skater share experiment, Dec 1 crew-foul experiment, and Dec 2 tempo-mismatch experiment, **0 independently authenticated post-freeze feature-plus-prediction records** were located in the checked sources. Their forward effects, CIs and Holm results are unavailable, not zero-valued effects. Road-trip uses two Holm endpoints and requires sufficient independent games; goalie, crew and tempo use four tests, with the latter three requiring 100 games / 30 dates. The prior historical experiments remain exposed. This is a scoped archive check, not a repository-wide proof that no receipt exists. No promotion.

## Health/Rollbacks

Latest and prior windows are the most recent seven observed game dates each; date-cluster intervals use 3,000 resamples. Game-line p is reconstructed retrospectively; paper p is a replay of the current mapping on previously frozen selected rows. These are not independently issued fresh live forecasts. College rows are the previous pass's already exposed replay because its original replay parquet is now absent; their data end Nov 27. Warnings are unadjusted for monitoring multiplicity. [Current calculations](analysis_results.json); [previous college replay](../nightly_deep_2026-12-02/analysis_results.json); [earlier-only paper blends](walkforward_results.json).

| Scope / sport / market | Latest sides; date range | Model − ask Brier [date CI] | Model − ask log loss [date CI] | Prior Brier / log loss |
|---|---:|---:|---:|---:|''')
for k,v in list(a['health'].items())+[(k,v) for k,v in old['health'].items() if k.startswith('college_replay|')]:
 x=v['latest'];p=v['prior'];ds=x['dates'];pr=(n(p['brier'])+' / '+n(p['ll'])) if p else 'n/a';add(f"| {k.replace('|',' / ')} | {x['n']}; {ds[0]}–{ds[-1]} | {n(x['brier'])} {ci(x['ci95'][0])} | {n(x['ll'])} {ci(x['ci95'][1])} | {pr} |")
add('''
CBB spread/total/winner and CFB spread/winner remain above ask on both date intervals in the **stale exposed replay**, not on a newly certified live cohort. The NFL fitted prop blend remains a warning: 1,098 sides / 3 dates, +0.00235 Brier [+0.00044, +0.00482] and +0.00583 log loss [+0.00193, +0.01246] versus ask; it is not production. The NBA selected-ticket rebound, points and 3-point warnings from Dec 1 do **not** replicate in both Dec 2 ticket intervals; all six intervals span zero. The forward seed's NBA points and CBB total estimates are adverse on both game intervals, but use one date and selected, partly unaudited rows; the two-game NBA intervals are particularly unreliable. NHL reconstructed spread is adverse on both Dec 2 game intervals across just three games; its latest seven-date intervals span zero. NBA reconstructed total improved relative to its prior window; no latest-minus-prior deterioration interval requiring action was found in these game-line cells.

No rollback: no identified independently issued pregame record set proves that an actually promoted mapping degraded on outcomes settling after its Nov 28 promotion. The game-line production rule is ask-identical; the other warnings concern an unfrozen challenger, retrospective reconstruction, or small selected/uncertified samples. NFL/CFB fresh paper model/ask cohorts were not located, and the latest paper data stop Nov 29; this is a coverage limit, not evidence of no deterioration.

## Calibration refits/preregs

The four new game-line candidates and preregistration were committed at 01:15:52 PT, before Dec 3 games, in `391a41d82`. Training is through Dec 2; no same-data promotion. The training reconstruction is exposed. The new fit uses `serve_p_or_none` for **both** tails (p≤.05 or p≥.95 maps to ask), unlike the prior training script's upper-tail-only treatment. Thus NHL total's change reflects both the new date and the corrected lower-tail rule, not a clean incremental effect. [Frozen exact coefficients and hashes](frozen_refits.json); [preregistration](CALIBRATION_PREREG.md).

| New cell | Weight w | Training sides / games |
|---|---:|---:|''')
for k,v in f['fits'].items():add(f"| {k.replace('|',' / ')} | {v['w']:.2f} | {v['n']} / {v['games']} |")
add('''
NBA raw p≥.95 and NFL raw p∈[.80,.90) prop refits have exactly the same input population and coefficients as Dec 2, 229 / 48 and 492 / 18 respectively; they are not refrozen. CBB/CFB replay source through Nov 27 has no authenticated new training data located and its prior source parquet is absent; the six Dec 2 candidates remain as previously frozen, rather than being presented as fresh refits. The table below includes their previously saved in-sample buckets for continuity. Bucket boundaries use the before-refit production p for NBA/NFL or ask for college; n, means and observed hit rates refer to the same rows in each bucket. These are training reliabilities, not forward results. [Current buckets](reliability.json), [unchanged prior buckets](../nightly_deep_2026-12-02/reliability.json).

| Cell | Before probability bucket | n | Before mean | Refit mean | Hit rate |
|---|---:|---:|---:|---:|---:|''')
for k in sorted(set(newrel)|set(oldrel)):
 z=newrel.get(k,oldrel.get(k,[]))
 for v in z:add(f"| {k.replace('|',' / ')}{' (unchanged)' if k not in newrel else ''} | {v['bucket']} | {v['n']} | {v['before_mean']:.4f} | {v['refit_mean']:.4f} | {v['observed']:.4f} |")
add('''
The new freeze has four cells × two one-sided production comparisons, Holm within eight tests and a seven-set multiplier, missing p=1, and the same 100-game / 30-date gate with independently issued post-freeze predictions. NBA w=0 candidates are ask-identical and cannot pass as improvements.

## Experiment

Continuity could not be built honestly from the supplied historical rosters. The 2027 continuity CSV has 727 rows and all zero shares, whereas normalizing athlete IDs and matching same-team prior minutes produces nonzero shares for 585 of those 727 teams. The UConn roster lists labelled 2025 and 2026 are identical. Transfer IDs do match different teams, but roster season labels and prequote membership are not authenticated. These checks do not estimate a continuity effect. [Audit](continuity_audit.json).

The fallback `sigma(g)` experiment was preregistered in `36a501b0c` at 01:02:45 PT before scoring. It uses x=1/(1+min(prior home games, prior away games)), prior dates only, and fits squared final-minus-sportsbook-close error as a+b*x on seasons 2024–2026. Season 2027 is the final historical check, and all its Kalshi data had already been exposed. The fixed/variable sigma comparison uses an approximate normal z transformation of the saved v2 probability, one YES contract nearest 50¢ mid per game and market. It does not imply the sportsbook close was known at the time of the Kalshi ask or that the saved model was issued at the ask time. [Preregistration](EXPERIMENT_PREREG.md), [full results](experiment_results.json), [predictions](experiment_predictions.csv).

| Market | Training b, points² [game CI] / games | 2027 descriptive b, points² [game CI] / games |
|---|---:|---:|''')
for market,z in e['markets'].items():
 tr=z['train_game'];he=z['heldout_descriptive_game'];add(f"| {market} | {n(tr['b'])} {ci(tr['b_ci95'])} / {tr['games']} | {n(he['b'])} {ci(he['b_ci95'])} / {he['games']} |")
add('''
The 2027 coefficient is descriptive, estimated on 2027 outcomes; only 2024–2026 coefficients generate its challenger predictions. Ten prespecified two-sided tests comprise two residual-coefficient tests plus both losses versus fixed model and ask for both markets; date-bootstrap Holm controls that family. Asks and historical data are exposed. Monte Carlo p=0 in the result means zero opposite-sign draws out of 10,000, not a true zero probability.

| Market / comparison | Games / dates | Challenger difference Brier [date CI] | Challenger difference log loss [date CI] | Holm p, Brier / log loss |
|---|---:|---:|---:|---:|''')
for market,z in e['markets'].items():
 for comp in ('baseline','ask'):
  x=e['tests'][market+'_'+comp+'_brier'];y=e['tests'][market+'_'+comp+'_ll'];add(f"| {market} / {comp} | {x['games']} / {x['dates']} | {n(x['mean'])} {ci(x['date_ci95'])} | {n(y['mean'])} {ci(y['date_ci95'])} | {x['holm_p']:.4f} / {y['holm_p']:.4f} |")
for market,z in e['markets'].items():
 q=z['price'];add(f"\nFor {market}, the frozen challenger ≥ ask + $0.04 rule selected {q['selected']} hypothetical contracts, {q['hits']} wins, with {100*q['roi_after_fee']:+.2f}% ROI after per-contract rounded taker fees. No execution is established.")
add('''
The challenger is worse than ask on both markets in the exposed replay; it is not a forward winner and was not promoted. Forward sigma coefficients were separately frozen before Dec 3 play in `ea712c947`. To collect a qualifying case: save hashed timestamped schedules and team IDs and complete prior-game final/settlement receipts; compute and freeze g, the earlier-season a/b and baseline/model version and both probabilities **before** observing the target quote; then capture exact-side ticker, bid, ask, size and receipt time no later than T−60 and before tip. Preserve every candidate, even unselected ones, and native binary settlement receipts. At evaluation select the nearest-midpoint YES ticker per game/market with lexical tie-break and apply the fixed fee rule. Exclude uncertain identities, late/missing inputs, missing quote size, unissued predictions and changed schedules; the full 100-game / 30-date and Holm criteria are in the preregistration. No scheduler was installed.

The shared scoreboard already had another bot's uncommitted changes, so the genuinely new proposed paragraph is isolated in [scoreboard_append.txt](scoreboard_append.txt). The look ledger, negative registry and idea backlog were appended and committed separately. Verification checked 1,440 recorder sides, 720 complementary pairs, 286 binary ticket sides, 3,613 / 1,863 matched CBB sides by freeze, and chronological experiment outputs. `tests/test_alt_ladder.py` and `tests/test_serve_cap.py`: **15 passed**. No bets, RFQs, spend, Firecrawl, pushes, live-daemon changes or database writes were made.

COMMITS: 36a501b0c, 391a41d82, ea712c947, 536787d8f, 09e3a49c5, c9f9e2ed7, a08f5be0d, a95f26e9e

NIGHTLY_SUMMARY: promoted=none; rolled_back=none; flagged=stale CBB spread total winner replay, stale CFB spread winner replay, NFL fitted prop blend, selected forward-seed NBA points and CBB total, NHL reconstructed spread; key_learning=The exposed 2026–27 CBB sigma challenger was 0.02732 Brier worse than Kalshi asks across 1140 spread games; confidence=moderate''')
(O/'REPORT.md').write_text('\n'.join(b)+'\n')
