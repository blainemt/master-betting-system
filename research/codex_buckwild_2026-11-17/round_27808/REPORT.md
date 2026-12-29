# Round 27808 — running-back rushing and receiving joint tails

## Head-coach review

R27807 improved on a simple team-run baseline but still overpredicted a key scoring floor, reused exposed history and had no real prices. The run of retrospective studies must not be mistaken for independent proof of an edge. The [preregistration](PREREG.md) considered six ideas and chose one joint-probability equation. Individual substantive critiques of every prior round remain unfinished.

## Result

The fixed positive dependence adjustment **worsened both proper scores** compared with independence. In 2,826 recorded running-back appearances across 544 games, the candidate predicted the joint event of 40+ rushing yards and fewer than 20 receiving yards at 26.71%, versus 22.79% observed. The independent baseline averaged 25.24%.

| Metric | Independence | FGM candidate | Candidate − baseline | 95% game-cluster CI | Holm-adjusted p |
|---|---:|---:|---:|---:|---:|
| Brier | 0.151219 | 0.151890 | +0.000671 | [+0.000097, +0.001244] | 0.0324 |
| Log loss | 0.465371 | 0.467310 | +0.001939 | [+0.000384, +0.003500] | 0.0324 |

Lower is better. Both tests show deterioration under the prespecified two-test Holm family; **neither meets the preregistered improvement criterion**. This does not establish the true dependence or rule out other mechanisms. Marginal rushing predictions averaged 38.66% versus 35.14% hits; receiving-under predictions averaged 71.78% versus 78.03% hits. Thus joint forecast errors also reflect marginal errors. The candidate's inclusive 70–90% band contained 50 correlated player-games, averaging 75.85% predicted versus 60.00% observed; this small descriptive slice does not validate a haircut.

Both equations use the same beta-smoothed marginal frequencies from the player's last eight recorded appearances, minimum five, strictly prior to the target week. The candidate applies `pq(1 + 0.5(1−p)(1−q))`; 0.5 was fixed as a research assumption, not estimated. Test seasons 2024 and 2025 supplied 1,408 and 1,418 appearances; earlier seasons initialized history and earlier test-season appearances could update later forecasts. The archive and seasons had been exposed to earlier research, and appearances condition on participation, so this is chronological out-of-fit analysis, not an independently blinded or prospectively selected cohort. Results and source hashes are in [results.json](results.json).

The 5,000-draw bootstrap keeps every player in a game together; confidence intervals are unadjusted and do not capture repeated players, common weeks or selection across the wider research program. Historical data receipt and correction timing were not authenticated. No timestamp-matched Kalshi asks, contract terms, fees, depth or fills were joined, so market log loss, ask-based paper ROI and executable edge are unavailable. No change is promoted or wired live.

## Custody and scoreboard

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/NFL_R27808_RB_JOINT_LOOK.jsonl) were committed as `8701844e3` before the selected historical outcomes were opened; the [scored look](../../codex_manager/look_ledger/NFL_R27808_RB_JOINT_SCORED.jsonl) records the first look for this family and exact joint sample. The study verifies that custody, rejects a second score, and logs source hashes. Three synthetic tests passed for previous-only history, duplicate exclusions, FGM arithmetic, Holm adjustment and clustered scoring. Reproduction requires a separate audited copy because the registered script refuses a second score.

The as-of A1/A3/A4 coefficient prereg remains unfit and unscored under its original 30-slate and coverage conditions. No fwd_dec3 gate check, sealed outcomes, live database, protected process, real-bet data or placement code was accessed. No priced 750x+ paper ticket or hit was produced; joint fill-adjusted EV is unknown. Fair gross break-even probabilities are 0.1333% at 750x and 0.1000% at 1000x before costs. Free space was roughly 22 GiB, below the 25 GB trigger; this round created no bulky finished derived files to archive, and deleted nothing. A [scoped scoreboard entry](SCOREBOARD_ENTRY.md) is also appended to the shared scoreboard without staging unrelated changes.
