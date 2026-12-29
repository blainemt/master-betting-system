# Round 132 preregistration v1 — appearance and contract audit

Commit this file and coaching board before fetching NBA box responses,
calculating source discrepancies, or searching contract terms. Paper only.
This is data-quality research, not an edge or independent OOS promotion.
Discovery is 2022–23 and 2023–24; validation 2024–25; chronological
development check 2025–26; 2026–27 and all named sealed pools remain sealed.
This audit samples validation and development seasons only; prior work has
exposed both. Never access data/real_bets.

## R132-A: independent box and source alignment

In each of seasons 2024–25 and 2025–26 use only the existing season-specific
parquet `lanes/nba_sims/round_50/game_logs_<season>.parquet`, restricted to
its game_id, player_id, team, season, minutes, pts fields. Obtain the
lexically sorted unique regular-season game IDs with prefix 002, choose
20 distinct IDs per season with numpy default_rng seed 1322026, separately
in chronological season order and no substitution. Compute the sample IDs
before requesting data, then request exactly once per ID from public
`https://cdn.nba.com/static/json/liveData/boxscore/boxscore_<ID>.json`,
with timeout 12 seconds and no cookies/auth. Retain compressed response
bytes and HTTP status, local request timing and SHA-256 within this round.
Failures are missing, never coded zero or replaced. If fewer than 10 valid
complete NBA boxes in either season, mark comparison UNTESTABLE; otherwise
report response coverage and selection limitations.

Per game require returned game ID equals requested ID, exactly two team
objects, nonempty player arrays, unique NBA person IDs, recognizable
ISO-8601 player minutes and a final game status. Count NBA players with
positive official seconds as appearances, official zero seconds as
nonappearances. Match source on game and numeric player ID. Source appearance
means finite minutes >0. Compare two directional discordances: official
appearance omitted/nonpositive in source vs official nonappearance recorded
positive in source; independently count source positive player IDs absent from
official roster. Where both have positive minutes, compare official
seconds >=1800 vs source minutes >=30 and count both directions. Record 0–59
second appearances, source representation and points if available. These are
descriptive source/target checks, not actionable pricing gaps.

The two fixed two-sided tests use each game's signed discordance count:
missing-positive minus false-positive and false-negative 30-minute threshold
minus false-positive threshold, respectively. Use 20,000 game-level
Rademacher sign flips with +1 correction, seed 132500 plus test index; report
game bootstrap 95% CIs (10,000 draws, seed 132100 plus endpoint) for mean
signed difference per official player for first test, and per jointly
positive matched player for second. Recompute ratio per resample. No p-value
if denominator or all discordance counts are zero. Report denominators,
pooled and seasonal directional counts and response attrition. These tests
measure difference in *error directions*, not accuracy or an edge. A bad or
incomplete official response can invalidate the audit, so any inferred error
is provisional pending independent provenance and finality validation.

Family: two scored tests plus five candidate slots below, set untestable
slots to p=1; BH and BY across seven. Missing endpoints count p=1. Prior
scored tests at least 433,539, plus number of these actually scored; concurrent
work can increase it. The complete cumulative p-value ledger is unavailable,
so cumulative BH/BY cannot honestly be calculated; report count-only
Bonferroni sensitivity rather than fabricate a cumulative q. No source
accuracy conclusion is a model promotion or evidence of executable edge.

## R132-B: exact rules evidence

Read current public official Kalshi documentation and a specific NBA points
series rule, not current-season market, quote, game or settlement data. Save
URLs, access time and concise verbatim snippets within quote limits. Determine
if both inactive and active-but-no-appearance cases are defined, whether an
early exit is action, and how intermediate settlement or refund works. Mark
unavailable or ambiguous whenever the official text does not settle a case;
do not infer a void. Series rules can change and are not historical proof.

## Five additional blind spots and three extrapolations

B132-1: subminute participation omitted by one stats feed could falsely
classify action versus DNP, or official feed can itself be wrong; tested by A.
B132-2: a status feed can lead or lag a maker withdrawal during injury news;
B132-3: an active-without-appearance scalar settlement can produce different
NO and YES economics than an assumed void; B132-4: quote-depth recovery can
lag mid recovery after roster correction; B132-5: listing selection can
reverse apparent conditional calibration; B132-6: correlated shared
nonappearance can change combo joint action and payoff. B132-2–6 need
independently timestamped future data and remain UNTESTABLE here.

F132-1: public precise appearance feeds should reduce cross-feed action
discrepancies over time, but coverage can deteriorate; F132-2: low-exposure
reserve props may retain longer post-correction depth recovery than main
lines, but automated shared engines may reverse the gap; F132-3: an explicit
scalar settlement rule can raise the gap between predicted win probability
and expected payout for doubtful players, but availability pricing can offset
it. Competing signs must be tested. Adoption mechanism is cheap data × money
at risk × publicity; thin-market cost and missing data are rival structural
explanations. Freeze exact eligible cohorts and thresholds before outcomes,
cluster by game/news, and correct across each family before any future tests.

## Forward and economics

Regrade F1/P1–P3, B18/C8.7, B25, F12, F125–F131 only on a mature eligible
nonsealed independent cohort, if one is established. Economic tests need a
prequote frozen probability, matched native sized ask and contract settlement;
both directions, game clusters, BH/BY, fee proxy .07*P*(1-P), ROI
sum(settlement-P-fee)/sum(P+fee), and +1 cent price stress with fee
recalculated. Intermediate/void settlement requires its actual returned
amount, not binary-only scoring; rounded actual fees may differ. Never use
retail quotes as native Kalshi fills. No actual 750x ticket payout or joint
probability follows from this audit; gross break-even is 1/750 and 1/1000.

All output is round-local except optional shared log appends; shared registries
are outside the write boundary. No RFQs, bets, orders, venue tickets, protected
service edits, file deletions or pushes.
