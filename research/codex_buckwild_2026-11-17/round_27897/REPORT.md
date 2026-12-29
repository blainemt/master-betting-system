# Round 27897 — connect timed pre-snap states to the clock harness

## Head-coach review

R27896 corrected an end-of-play score leak, but left that adapter disconnected from the timing-safe scorer. The last four clock rounds have produced synthetic tools, not the requested historical result. Earlier exposed results against weak baselines, repeated gate reports and unpriced replays do not prove an executable edge. This round closes one engineering gap, not the research question. An individual substantive critique of every earlier round remains incomplete. Five possible research directions and the selected scope are recorded in [PREREG.md](PREREG.md).

## Work completed

[clock_pipeline.py](clock_pipeline.py) composes the corrected R27896 pre-play score mapping and R27895 timed walk-forward scorer. For caller-supplied regulation snaps, it selects the first snap on or after each specified game-clock boundary and carries the selected snap's actual observation timestamp into the model input. It rejects inconsistent team/game identities, reversed or duplicate observation times, clocks moving backwards in game time, final availability at or before a snap, and a snap selected for multiple boundaries. A boundary with no subsequent snap is omitted. It uses possession and pre-play scores, ignoring post-play totals. Per-game timing and spread are inputs, not independently verified facts.

The engineering specification was committed as `d65c5521f` before implementation and testing. Four new [synthetic tests](test_clock_pipeline.py) pass, including end-to-end propagation through the timed walk-forward model. The five R27893, five R27894, five R27895 and four R27896 tests also pass: 23 tests total. Run:

```sh
for round in 27893 27894 27895 27896 27897; do
  PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
    python3 -m unittest discover -s "research/codex_buckwild_2026-11-17/round_$round" -p 'test_*.py' -q || exit 1
done
```

## What remains

No historical rows or outcomes were opened and no statistical look was registered or scored. This is **not** the requested historical comparison: there are no new Brier scores, log losses, game-clustered intervals or Holm results. A legitimate empirical run still needs to satisfy close-as-many-as-you-open, reconcile family and sample eligibility and embargo overlap, commit a statistical preregistration and ledger entry before scoring, and independently authenticate snap chronology, possession semantics, pregame spread and final-availability times. The adapter does not create or verify such evidence. The previously scored college clock sample must not be rerun; its exposed result lacked authenticated possession and pregame spread. No model has been promoted or wired live.

The original NHL frozen forecasts were already graded, and the historical v3 workload test is recorded in [R27760](../round_27760/REPORT.md). The inclusive 70–90% player-line curve and frozen research-only haircut, including the single exact-90% leg, were already documented in [R27830](../round_27830/boundary_090/REPORT.md). The as-of A1/A3/A4 coefficients remain governed by their 30-slate and coverage gates; this work does not waive or score them. No claim is made that all future quantitative research is exhausted.

## Scoreboard and custody

No new market comparison, fee-adjusted paper ROI, calibrated joint probability, 750x+ ticket, fill or hit exists. At a gross payout of 750x or 1000x, fair breakeven is 0.1333% or 0.1000%, respectively, before fees; this work does not estimate ticket value. The shared scoreboard already has unrelated working-tree edits, so the scoped [scoreboard entry](SCOREBOARD_ENTRY.md) preserves the no-new-score result without staging others' work. Broad regrading was not performed in this one-item round.

No fwd_dec3 gate, sealed outcomes, live databases, real-bet data, placement code or protected process was accessed. No bet, order or RFQ was placed. About 20 GiB was free, below 25 GB; this round created no bulky derived files to compress and deleted nothing.
