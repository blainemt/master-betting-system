# Slips for Blaine — October 30, 2026

**PARTIAL — first full draft 9:43 AM PT. Proposals only; nothing placed.** PrizePicks lines require in-app confirmation (public API 403); DK Predictions prices/availability require in-app confirmation. Kalshi prices below are public proxy asks, never inputs to OUR Model. The regular-line DK ticket is paper-only with a $0 stake because selected-cohort edge is not certified.

## PrizePicks first: one protected six-pick Flex

Read **[PRIZEPICKS_FLEX.md](PRIZEPICKS_FLEX.md)** for the ready-to-read lineup, standard versus hypothetical Goblin comparison, P(6), P(5), P(4), and promo EV. Conditional stake **$20** from **$24.84**, reserve **$4.84**. This is the explicit protected-promo exception to normal 5–10% test sizing and the earlier 35% cap. Confirm all six posted PP lines, the $25 cap, balance funding, opt-in and protection slider. Without confirmed protection use a $2 test or pass; never submit both versions. Published minimum is $1, subject to account/contest limits.

Standard six (Dabble fallback; confirm PP):
- Jamison Battle, ORL@TOR at 4:30 PM PT: Less 1.5 threes; raw Model 81.80%, calibrated 70.31%.
- Al Horford, LAL@GS at 7:00 PM PT: Less 1.5 threes; raw Model 64.55%, calibrated 67.63%.
- Nolan Traore, DET@BKN at 4:30 PM PT: Less 15.5 points_rebounds_assists; raw Model 73.87%, calibrated 66.87%.
- LeBron James, NY@PHI at 4:30 PM PT: Less 1.5 threes; raw Model 70.98%, calibrated 65.72%.
- Obi Toppin, IND@MIA at 5:00 PM PT: Less 22.5 points_rebounds_assists; raw Model 68.77%, calibrated 64.94%.
- Josh Giddey, CHI@BOS at 4:30 PM PT: Less 1.5 threes; raw Model 60.65%, calibrated 64.18%.

The six games are distinct. Calibrated independent P(6/6) **8.71%**, exactly 5 **26.27%**, exactly 4 **32.96%**. Standard tiers 25x / 2x / 0.4x produce $500 / $40 / $8 gross at $20. Model-scored expected cash **<redacted>**, plus noncash protection valued separately in the Flex file. These scores are conditional model estimates with calibration/line-transfer uncertainty, not validated returns.

## DraftKings Predictions (1): soft ALT-LINE parlay

**Two legs, two games; conditional $3 model-test allocation. At current proxy prices, recommend $0 and wait for a better combined quote.** This retains the $3 allocation only if the in-app combined price passes break-even after fees. Do not add legs to chase a multiplier.

| Player | Game / start PT | Pick | Live calibrated Model score | Raw incumbent | Exact book NV | Book-NB comparator | Kalshi YES ask | Quote captured |
|---|---|---|---:|---:|---:|---:|---:|---|
| Aaron Gordon | DEN@PHX / 7:00 PM PT | 2+ Rebounds | 93.63% | 91.45% | unavailable | 95.81% | 98.00% | 2026-10-30T16:43:23.720664+00:00 |
| Brandon Miller | CHA@WSH / 4:00 PM PT | 2+ Rebounds | 93.38% | 89.96% | unavailable | 96.79% | 98.00% | 2026-10-30T16:43:24.436669+00:00 |

Live floor Model is the existing `daily_plan` floor calibration, with the independent sportsbook Book-NB blend where the preview supplies it. The raw incumbent column is retained for transparency. **Book-NB is an extrapolated comparison at a floor, not an exact-strike posted no-vig probability.** Its main-line anchor and provenance are in JSON. No Kalshi/DK quote feeds the Model calculation.

Independent calibrated-leg product: **87.43%**. Two separate games and distinct players; no player is repeated in the proposed standard PP lineup. The Goblin scenario is an alternative, and may overlap these players; do not fund it as an additional entry. Floor calibration is not a certified joint forecast; saved-model and reconstructed-history panels have version/provenance limits. Product is conditional independence, without a fitted correlation adjustment.

Kalshi proxy joint cost **0.96040 per $1 payout**, gross multiplier **1.0412x** (American approx **-2425**). **This is the product of standalone asks, not an executable Kalshi or DK parlay quote.** At $3: gross win payout **$3.12**, net win profit **$0.12**, modeled expected gross **$2.73**, EV **$-0.27** (-8.97% per dollar), before any fees. Thus no positive-EV claim at this proxy price.

A $1-settlement combo must cost **less than 0.87427**, or offer a gross multiplier **greater than 1.1438x**, to pass modeled break-even before fees. Example entry-price ceiling 0.87 is illustrative only and must be compared against the refreshed Model. Include actual DK fees and rounding before allocating the conditional $3. DK's posted combo payout and eligibility must be confirmed in-app; public webpage access did not yield a verified unauthenticated quote endpoint, and JS asset requests were denied. No login, order, RFQ, or authenticated call was made.

## DraftKings Predictions (2): REGULAR-LINE parlay

**Paper candidate only; suggested stake $0.** The corrected regular-line request prioritizes calibrated edge rather than near-lock hit probability, so these legs may score below 85%. This ticket is shown for review and pricing, but does not clear the strict requirement for an edge demonstrated to hold up in the selected OOS cohort. Do not fund it merely because its Model-scored proxy EV is positive.

| Player | Game / start PT | Pick | Raw Model | Calibrated score | Exact paired book NV | Cal−NV pp | Kalshi NO ask |
|---|---|---|---:|---:|---:|---:|---:|
| Miles Bridges | DEN@PHX / 7:00 PM PT | Less 14.5 points | 56.99% | 53.22% | 44.59% | +8.63 | 49.00% |
| Jonathan Kuminga | LAC@MIN / 5:00 PM PT | Less 14.5 points | 58.51% | 55.71% | 48.75% | +6.96 | 49.00% |

Two players, two separate games. Exact half-point lines match the Kalshi NO-of-floor contracts; no nearest-strike substitution. Main-line status uses the current Dabble board and paired sportsbook line as a proxy and remains unconfirmed for DK. These were the two highest calibrated-minus-exact-book edges within NBA points Less with raw gap (0,15pp), a distinct game per leg and an exact Kalshi ask proxy.

Independent calibrated joint Model score **29.65%**. Proxy joint cost **0.24010**, gross multiplier **4.1649x** (American **+316**). A hypothetical $3 stake would return **$12.49** gross if both hit, expected gross **$3.70**, modeled EV **$+0.70** (+23.49% per dollar), before fees. Actual stake remains **$0**. Public price captures: 2026-10-30T16:43:25.139725+00:00, 2026-10-30T16:43:25.849840+00:00. This product of standalone asks is not a posted DK/Kalshi combo quote.

Evidence boundary: fixed NBA points Less, raw Model−retained book NV (0,15pp), archived pregame saved forecasts: **n=74 contracts/24 games**, realized hit minus NV **+11.41%**, 5,000 whole-game bootstrap 95% CI **[+1.19%, +20.41%]**. The newest Oct29 subset (8 contracts) is **−0.88pp** vs NV. Historical NV may interpolate across strikes; these are four reused dates, not a fresh validation or actual-price ROI. This fixed diagnostic is fully reported across all ten NBA side/stat types in `raw/regular_type_edge_diagnostic.json`; no calibrator was fitted. It supports investigation of the type but does not certify the current ranked pair's calibrated edge. The stronger phrase “edge held up out of sample” is therefore not asserted. Keep its contemplated $3 in reserve unless the final combo/moreless evidence specifically clears the cohort.


Lower-score diagnostic lines with the largest calibrated-minus-exact-book gap (not eligible slips, not confirmed DK lines):

| Player | Game / start PT | Direction / Dabble line | Raw Model | Calibrated | Book NV | Cal−NV pp |
|---|---|---|---:|---:|---:|---:|
| Jalen Green | DEN@PHX / 7:00 PM PT | Less 1.5 threes | 42.97% | 45.95% | 35.44% | +10.51 |
| Josh Hart | NY@PHI / 4:30 PM PT | Less 3.5 assists | 53.91% | 50.22% | 40.03% | +10.19 |
| Jalen Green | DEN@PHX / 7:00 PM PT | Less 21.5 points_rebounds_assists | 55.01% | 51.29% | 41.65% | +9.64 |
| Pascal Siakam | IND@MIA / 5:00 PM PT | Less 3.5 assists | 52.18% | 51.00% | 41.86% | +9.13 |
| Miles Bridges | DEN@PHX / 7:00 PM PT | Less 1.5 threes | 58.61% | 53.46% | 44.59% | +8.88 |
| Dillon Brooks | DEN@PHX / 7:00 PM PT | Less 1.5 threes | 44.16% | 48.67% | 39.83% | +8.84 |

These are offered Dabble strikes with exact sportsbook comparisons, not authenticated DK main-line offers. No nearest Kalshi strike is used as an exact main-line price. A positive calibrated-minus-book number alone does not establish out-of-sample edge.

## Bankroll and exclusions

- **PrizePicks $24.84:** one conditional protected $20 Flex, $4.84 reserve; otherwise $2 test/$22.84 reserve or pass. No extra Power or Goblin entry.
- **DK Predictions $79.10:** conditional $3 for ALT only if the actual combined price beats modeled break-even after fees; $0 REGULAR, **$76.10 reserve if the conditional ALT is taken**, $79.10 if passing both. This is below the requested ~$4–8 test range because no valid regular ticket and no favorable proxy quote are available. Do not increase stakes to fill a budget.
- Omit NHL alt spreads, NHL 1+ point floors, NBA alt spreads, NBA assist floors and NHL 2.5 SOG Less from funded proposals. Do not stack NHL NOT-over-total with no-goal. No supported NHL/game-line candidates are present in today's near-lock preview. This conservative use of warnings is not a claim that every exclusion is newly statistically proven.
- Model−book gaps ≥15pp are not treated as free edge. Do not replace injury-gated omissions or change a line without repricing that exact contract. No same-player duplication within any entry; six games for PP, two for ALT. No cross-game independence guarantee is claimed.

## Evidence, quote status, and refresh

Final combo audit **NOT_PROMOTED**: no held-out combo selector was established. Saved NBA rebound floors ≥85% won 80/88 (90.91%) vs mean Model 92.92%; the 93–97 band won 32/35 (91.43%) vs Model 94.69%. These are relevant cautions for ALT, not a new individual-leg correction. The broader saved 90–93 band won 32/38 (84.21%); the saved 93–97 band won 117/125 (93.60%). Current-blend replay and historical Book-NB surrogate panels are different forecasts and are not substituted for live Model calibration. No earlier-qualified same-game correlation family exists. Thus retain one leg per game, no player repetition, no NHL NOT-over/no-goal stack, no promotion and no validated-joint-hit claim. See [combo STATUS](../combo_rules_2026-10-30/STATUS.md) and [RESULTS](../combo_rules_2026-10-30/RESULTS.md).

The More/Less final audit **NOT_PROMOTABLE** reinforces the NHL SOG 2.5 Less exclusion: raw ≥85% at that strike hit 8/14 (57.14%), inconsistent with an 85% claim. All NHL SOG Less raw ≥85% hit 13/21 (61.90%) vs mean Model 89.5%. Dabble high raw-score cells and Kalshi high-under-strike cells cannot be interchanged. Read [More/Less RESULTS](../moreless_2026-10-30/RESULTS.md). R7 status is **SURVIVOR_NOT_GO**: its NHL points finding does not supply a qualified regular-line leg or authorize a live change; it is excluded from ticket selection.

Current More/Less audit: saved Dabble NBA under rebounds n=496, hit 56.65% vs mean Model 61.81%, residual CI below zero; NHL unders n=640, hit 59.06% vs Model 66.04%, residual CI below zero. Broad NBA under-PRA evidence is not a verified selected-ticket edge. Calibrated % uses current existing parameters prospectively, no new fitting. High raw Model is not an established near-lock rate.

Parallel reports are copied read-only to raw/ when present; `slips.json.parallel_reports_read` records exactly which existed. Final reports have been read; their absence of a qualified combo selector is applied by retaining paper-only regular status and no validated-joint claims. Later revisions will be copied at refresh. Sources remain separately labeled rather than pooling saved Models, retrospective reconstruction, and Book-NB surrogate history.

Freshness: timestamps above are capture times in UTC; current report time is at top. The public recorder runs independently and is untouched. No app or recorder restart. Final public quotes, injury checks and parallel outputs are scheduled for ~12:00 PM PT, with a 12:25 PM PT worker cutoff before the 12:30 hard stop. `refresh_state.json` reports actual completion; a scheduled refresh is not a completed refresh.

Payout/minimum/promo sources: [official PrizePicks payouts](https://www.prizepicks.com/help-center/payouts), [official Player Picks](https://www.prizepicks.com/help-center/player-picks), [official Flex Friday](https://www.prizepicks.com/promos/flex-friday). All individual details-screen payouts and account promo terms must be confirmed. The Flex deliverable was written before the full draft; both were available by 9:16 AM PT, before their deadlines. Audit trail: `slips.json`, `prizepicks_flex.json`, public fetch metadata and copied source reports under `raw/`. No changes to live code, lists, plans, CHANGELOG or NEGATIVE_RESULTS; no commits.
