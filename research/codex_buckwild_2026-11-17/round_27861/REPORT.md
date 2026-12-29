# Round 27861 — college football team-total dispersion: aborted

## Head-coach review

R27860 produced a mixed result for a soccer joint-scoring equation, but both models overpredicted the event and neither had a verified market price. The recent run has repeatedly scored exposed historical data against weak baselines; it has not demonstrated a betting edge. Individual substantive critiques of every preceding round remain incomplete. Five possible drills and the selected idea are in [PREREG.md](PREREG.md).

## Result

**The registered test did not run.** The ESPN historical year endpoint returned only **25 events for 2024**, below the preregistered minimum of 400; its returned event dates ranged from January 1 through August 30. The process stopped at that gate before fetching 2025, making predictions, calculating losses, or opening a scored look. We have not established why the provider returned only these events. Changing query parameters, using another source, or relaxing the gate after seeing the response would violate this protocol. There is no Brier score, log loss, confidence interval, adjusted p-value, calibration estimate or market result to report.

The 2022 and 2023 responses returned 979 and 970 raw events respectively; passing the coarse count gate does not establish complete season coverage or point-in-time receipt. Their exact response bytes, together with the 2024 response, are preserved compressed alongside the [scorer](study.py). Their uncompressed SHA-256 digests are:

- 2022: `0b188058edcb4e45d64f5edec419c5289e4de16319f002ab5711f37afefcc957`
- 2023: `eb697953df69544a9348f320b71515f0623d52114ce128aff0084db13c5e727c`
- 2024: `79daa6bb1d4d24a610a64f456ee2483aebae026e2f97bca27d2b69a9ad34cd4b`

The protocol and [planned look](../../codex_manager/look_ledger/CFB_R27861_TEAM_POINTS_LOOK.jsonl) were committed as `d285d6e8d` before outcome responses were downloaded; code and three passing synthetic tests were committed as `283b2dd38` before the one attempted run. The [abort record](../../codex_manager/look_ledger/CFB_R27861_TEAM_POINTS_ABORT.jsonl) formally closes this planned attempt with zero scored looks. It does not establish that an alternate query is complete or that the equation works. Any future study would need separately specified and authenticated source coverage, family/sample eligibility, and a committed registration before its test; it must not be represented as the result of this protocol.

The previously open A1/A3/A4 as-of coefficient study remains formally unfit and unscored under its unchanged coverage and 30-slate gates. The prior clock, NHL v2/v3, and player-line reliability work are documented in R27761, R27760 and alt-line R74. No forward-gate check, sealed outcomes, live databases, real-bet files, placement code, or protected processes were accessed. No bet or order was placed.

## Scoreboard and constraints

No model or market metrics were generated, so the existing scoreboard is unchanged; [the portable entry](SCOREBOARD_ENTRY.md) records the abort without staging other processes' shared scoreboard edits. No 750x+ paper ticket, priced joint probability, fill or hit was produced. Gross fair break-even before fees is 0.1333% at 750x and 0.1000% at 1000x; this attempt supplies no evidence of positive EV. Disk availability was approximately 17 GiB, below the 25 GB trigger. The only new data are three already-compressed response files, totaling about 2.2 MiB; there are no bulky derived files from this round eligible for further compression, and no files were deleted.
