# Round 27846 — soccer joint scoring dependence

## Head-coach review

R27845's decayed form lost to the equal-weight baseline, and its result had no executable market prices. Repeated tests on exposed history are not proof of an edge. Individual substantive critiques of all preceding rounds remain unfinished. Six possible drills are in the [preregistration](PREREG.md); this round tests one joint-probability equation from backlog B-SCI-03.

## Result: no improvement established

The target was both teams scoring at least once in an EPL match. The baseline multiplies the two teams' smoothed scoring frequencies from up to ten earlier matches. The candidate adds a shrunk home/away scoring covariance measured over up to 200 earlier league matches, respecting the joint probability bounds. Same-date games cannot update one another. These are chronological predictions on **exposed historical seasons**, not a blind prospective holdout. The correction can absorb marginal errors as well as dependence, and is not a causal correlation estimate.

The evaluation covers **735 matches**: 365 in 2019–20 and 370 in 2020–21. The frozen source checks validated 380 distinct matches, 20 teams and each home/away pairing in all three seasons, including the initialization season.

| Metric | Product baseline | Dependence candidate | Candidate − baseline | 95% match-bootstrap CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.259244 | 0.260107 | +0.000863 | [−0.000009, +0.001789] | 0.0824 |
| Log loss | 0.713690 | 0.715752 | +0.002062 | [+0.000155, +0.004096] | 0.0824 |

Lower is better; neither comparison survives the two-metric Holm correction. The unadjusted log-loss interval excludes zero, but does not establish a Holm-adjusted result. Baseline mean forecast was **46.20%**, candidate **45.18%**, and observed joint occurrence **49.80%**. The candidate's descriptive 70–90% band contains only 18 matches, mean forecast **77.26%**, observed **66.67%**; it is too small and selected for a general haircut. Whole-match bootstrap intervals do not separately cover repeated teams, date dependence, refit uncertainty, historical revisions or the broad adaptive search.

No timestamp-matched Kalshi prices, fees, contract settlement mapping, depth or fills were joined. Market log loss, paper ROI, executable edge and joint parlay value are unavailable. No model is promoted or wired live.

## Custody and checks

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/EPL_R27846_LOOK.jsonl) were committed as `3d6ee7d2c` before this analysis. This is the first look in this family and conservatively the second look on the overlapping R27845 sample. All four archived source hashes matched; the [result](results.json) and [scored ledger record](../../codex_manager/look_ledger/EPL_R27846_SCORED.jsonl) preserve the evidence. Three synthetic tests passed for probability bounds, date isolation and rejection of an incomplete source. The [runner](study.py) refuses a second score.

The as-of A1/A3/A4 coefficient preregistration remains unfit and unscored under its unchanged 30-slate and input-coverage gates; it is not waived or retired. This round did not check the fwd_dec3 gate, open sealed outcomes, use a live database or real-bet data, change placement code or protected processes, or place bets or orders.

The [scoreboard entry](SCOREBOARD_ENTRY.md) preserves the result; the shared scoreboard had pre-existing unrelated edits, so its appended entry is left unstaged. No priced 750x+ paper ticket, verified fill, fill-adjusted joint value or new paper hit was produced. Fair pre-fee break-even is 0.1333% for 750x and 0.1000% for 1000x. Broad regrading was not performed in this one-item round. Free space was below 25 GB; this round created no bulky eligible derived files to compress. No files were deleted.
