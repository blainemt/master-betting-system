# Round 27895 — clock training-outcome timing guard

## Head-coach review

R27894 built and tested a synthetic clock comparison, but its date-only training filter can admit a prior-date game that had not finished by the next prediction. That would contaminate the historical walk-forward comparison. The wider program has not established positive expected value at executable prices; individual substantive reviews of all prior rounds remain incomplete.

## Work and result

The [timed clock wrapper](timed_clock.py) advances the unfinished clock-model item. For each UTC game date, both the clock and no-clock models train on the same earlier-date games whose declared final-availability timestamps precede the earliest test observation, strictly. Same-date games never enter the fit. All states in a game must agree on timing, and observations must lie between kickoff and final availability. The wrapper retains R27894's model features, equal per-game training weights, paired game-cluster scoring and Holm adjustment. The deliberately conservative daily cutoff can exclude outcomes that became available later that day.

Five [synthetic tests](test_timed_clock.py) pass, including a game finishing across midnight, a final exactly at the cutoff, changed ineligible outcomes, invalid timestamps and inconsistent game timing. The engineering specification was committed as `4364a77ff` before tests. The imported R27894 harness had SHA-256 `2357a65e6339a3ce07ac9ee58e04ddf5daff5f09d79a3af7e93d9a2c19eddddd` at this check. Run:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/round_27895 -p 'test_timed_clock.py' -v
```

This **does not complete the requested historical test**. No historical states or outcomes were opened, and no Brier score, log loss, confidence interval or market result was produced. Timestamps passed to the wrapper are assertions by its caller, not verified receipt times. Historical possession semantics, spread sign and pregame custody, final availability, overlap and family eligibility still need to be established. R27761's already-scored college comparison cannot be rerun. The existing live-clock and live-mid prospective registrations retain their stop rules and seals. A real new study also must satisfy close-as-many-as-you-open, register an eligible look in advance, and respect all embargoes; no existing preregistration was closed, retired or modified here. We have not established that every possible eligible existing study is accounted for.

## Economics and custody

There is no new model-versus-market evidence, paper ROI, 750x+ paper ticket, fill or hit. At fair gross payouts, 750x and 1000x require joint hit rates of 0.1333% and 0.1000%, respectively, before costs; this engineering work estimates neither. The shared scoreboard already contains unrelated working-tree changes, so this round records its no-new-evidence entry locally in [SCOREBOARD_ENTRY.md](SCOREBOARD_ENTRY.md) without staging those edits.

No fwd_dec3 gate, sealed outcome, live DB, real-bet file, placement code or protected process was accessed. No bet, order or RFQ was placed. Free space was approximately 21 GiB, below the 25 GB trigger; this round created no bulky derived files to compress and deleted nothing.
