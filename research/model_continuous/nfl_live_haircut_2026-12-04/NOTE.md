# NFL live floor haircut (default −2pp) — Fri Dec 4, 2026

Paper only. Installed in `scripts/daily_plan.py` before the Sunday Dec 6 NFL builds. NBA / NHL / NCAA paths are unchanged. Nothing pushed.

## Evidence

Out-of-sample, all overconfident:

- Strategy Lab Exp 191 (037bd2242; fit 2023–24, scored 2025, 195 games): receptions at p≥.80 were −1.45pp [−2.64, −0.26]. Yardage was similar (rec yds −2.15, rush yds −2.52); yardage minus receptions was −0.61 [−1.84, +0.69], so this is a flat NFL shift, not a yardage-only story. The live path prices only 1–3 catch reception floors.
- MR-29 2026 holdout (`research/model_continuous/nfl_alt_dispersion_2026-12-04/`, REPORT ec0bee8c1; 57 book-anchor games / 72 Kalshi-rung games, below the 100-game bar): live reception path −1.1pp synthetic [−4.1, +1.8]; −4.2pp [−9.5, +0.9] on Kalshi rungs; passing legs (min(p, ask)≥.80 and ask≥.825) lost −7.2% after fees [−12.5, −2.3].

Counterarguments: 2026 n is too small to size this precisely (family CIs ~±4pp). Exp 191's −1.45pp is the tighter 2025 measurement; the 2026 Kalshi-rung gap and fee-adjusted loss are worse, so −2pp is a conservative *install* (it ships something before Sunday) but may be *under*-corrected vs the 4–5pp haircut MR-29 recommended for treating a reception floor as an 80% leg. Main-line Over drift in 2026 (−3.4pp on receptions) can explain part of the gap. The haircut does not fix scratch/inactives risk.

## Rule

Applied to the final NFL model p (after `floor_cal` / Book-NB blend; Book-NB is unused for NFL) and before the floor gates (soft display at model≥.85, stack eligibility at model≥.90 and model≥ask):

```
p_nfl = max(0, p - h)
```

`h` comes from env `NFL_FLOOR_HAIRCUT`. Default `0.02`. Each haircut NFL row keeps `model_pre_nfl_haircut` (the uncut p) and an informational flag `nfl haircut -2pp`. That flag does not itself veto eligibility; a cut that drops p below the gate does.

## Kill switch

Set `NFL_FLOOR_HAIRCUT=0` to disable (uncut p, no flag). Leave the env unset for the default −2pp. Invalid or negative values fall back to 0.02.

## Recheck

Re-score the live path once 2026 NFL has 100+ games with Kalshi rungs. Then remove, keep, or resize h from that one look. Do not retune on the 57/72-game window already used here.

## Dry-run (stored slate, not live outputs)

Dec 6 2026 has events but no Kalshi reception quotes yet. Replay used the most recent stored mixed slate, 2026-11-29, with `now` frozen at 17:50 UTC (10 minutes before first tip) and snapshot `fetched_at<=now`. Output went to `/tmp/nfl_live_haircut_dryrun/`, not `research/plans/`.

| | Before (h=0) | After (h=0.02) |
|---|---:|---:|
| Ladder rows | 2415 (NBA 1727, NFL 688, NHL 0) | identical |
| Soft floors (model≥.85, ask .80–.97) | 90 (NBA 75, NFL 15) | 85 (NBA 75, NFL 10) |
| NFL model≥.90 and model≥ask | 6 | 2 |

NBA soft legs were identical, including model and ask. NHL contributed no ladder rows on this slate, so the non-NFL check is NBA-only. `soft_passing_rules` was 0 on both sides because the shared registry currently abstains (zero certificates); that is pre-existing, not caused by the haircut.

NFL legs that left the soft list (pre-cut model fell through .85): Zay Flowers 3+ (BAL@HOU, .869→.849), Trey McBride 4+ (WSH@ARI, .867→.847, already not stack-eligible), Ja'Marr Chase 4+ (NO@CIN, .863→.843, already not stack-eligible), Christian McCaffrey 2+ (SEA@SF, .857→.837), Malik Washington 2+ (NYJ@MIA, .855→.835).

NFL legs that stayed in soft but lost the .90 / model≥ask stack gate: Tyler Warren 2+ (.906→.886), Ashton Jeanty 2+ (.902→.882), Malik Nabers 3+ (.926→.906 vs ask .91), George Kittle 2+ (.920→.900 vs ask .91). Still clearing that gate after the cut: Chase Brown 2+ (.929→.909 vs ask .90) and Jordyn Tyson 2+ (.921→.901 vs ask .90).
