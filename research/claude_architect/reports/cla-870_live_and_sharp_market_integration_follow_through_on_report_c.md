# CLA-870: Live and sharp-market integration of the CLA-809 leg-selection rules (pass 3)

**Worker:** Claude Architect, Worker 7 (The Architect/Professor; Devon builds, Maya audits, Sora explores)
**Written:** Dec 30, 2026, 1:15 AM to about 2:00 AM PT
**Status:** research, spec and prototype only

I placed no bets and sent or accepted no RFQs. I opened no SQLite database, no `-wal`/`-shm` file, no parquet file and no protected app. I edited no production file, restarted no daemon and ran no git command.

**Holdout:**
- Every graded row is for a game dated Dec 26, 2026 or earlier.
- From the Dec 29 23:53 PT prewarm pool and its `odds_cache` files I read only field counts and file times. I read no outcomes.

**Reference input:** `research/claude_architect/reports/cla-809_leg_selection_rules_findings.md`. Its rules R1 to R8 are:
- R1: a ρ-ordered fixed-multiplier builder.
- R2: rank by p for fixed-count slots.
- R3: a spread-tax budget.
- R4: use as few anchors as possible.
- R5: a 97c+ width veto.
- R6: re-quote at placement.
- R7: a ladder integrity check.
- R8: a 70c research floor.

**Scripts and extracts:** `research/claude_architect/reports/CLA-870_scripts/` (README, `p870.jsonl`, `s5_builder_timing.jsonl`, ledger, prototype).

---

## 0. Summary

### What this pass asks

CLA-809 settled what to build: ρ order to a fixed multiplier, with the tight mid as the leg probability. It left the live layer to a single line (R6: "re-quote at placement; score every leg at its latest mid"). This pass tests what that line hides:

1. Does Kalshi steam between draft and placement carry information beyond the new mid in the **70–90c band that R1 actually buys**? CLA-809 T1b tested only 90–99c.
2. Does a **draft built 6 hours early** still hold at placement, and what does holding it cost?
3. Do quote age, width changes and injury-label changes gate anything?
4. Does the **sharp-book opening line** (Odds API, no-vig, walk-forward) add anything to the mid in the ρ band?
5. What does the standing "switch player, never a tighter rung" rule cost the ρ builder?

### Headline

- **Re-quote is a price rule, not an accuracy rule, and it must be a full rebuild.**
  - A ρ draft built 6 hours before tip shares only **26%** of its legs with the ticket rebuilt 30 minutes before tip.
  - **30% of 100x drafts (6 of 20 dates)** no longer reach 100x at placement asks.
  - Held drafts keep a fair share of **0.854 against 0.885** for the rebuild at 100x, and **0.808 against 0.861** at 1000x.
  - Held draft legs are still calibrated to their placement mids (excess misses +0.21 per ticket, z 0.64). So the loss is multiplier and spread, not hit rate.
- **Large moves pass through; small moves partly revert.**
  - Moves of 3c or more: the late mid is calibrated (all |z| ≤ 1.28 in cells with n ≥ 250). The 6 h mid misses by up to +6.2 pp (props) and +5.5 pp (NCAAB 90–99, z 4.59). Never score a moved leg at its draft price.
  - Moves of 1–2.5c revert: in 70–90c props, y − m30 = −1.59 × move (game-clustered z −3.08).
  - That small-move signal **does not survive walk-forward as a calibrator**: Brier −2.6e-4, t −0.66. As a **selector** inside the ρ builder (S870-1, "ADJ"), it cut realized misses per ticket by 0.80 at 100x (t −1.49) and 1.07 at 1000x (t −1.38). Against each build's own expected misses, the cut is −1.21 at 100x (t −2.31). That is a **shadow lead only**; it clears neither t ≥ 3 nor the 110-cell ledger.
- **Staleness, width change and injury-label change gate nothing in the tracker universe.**
  - No quote-age bucket shows a staleness penalty at the placement mid (largest |z| 2.49, positive, a level effect).
  - A fresher 10-minute re-quote moves Brier by at most 0.0007.
  - Width widening of 2c or more, and changes in the NBA injury label, are null (|z| ≤ 2.0, with the largest on n = 29).
- **The sharp-book open does not beat the mid in the ρ band.**
  - 70–90c: Brier 0.1564 (mid) vs 0.1578 (sharp).
  - Sharp-below-mid-by-3c legs hit −3.0 pp under the mid (z −1.12, n 366). That is the CLA-799 V1 direction, too weak at 70–90c to gate.
  - The V1 veto stays where CLA-799 put it (90–96c, at least 2 books).
- **"Switch player, never a tighter rung" is almost free at 100x and costs 12% at 1000x.**
  - Forcing the safest rung per entity (SAFE) keeps fair share 0.884 vs 0.885 at 100x (4 more legs) and 0.755 vs 0.861 at 1000x (15 more legs).
  - Misses equal expected in both. On props only (no NCAAB), the 1000x cost is 0.829 vs 0.862.
- **Live feed gaps found tonight:**
  - The pool's `sharp_age_min` is 0 on all 154 sharp-priced legs. That is the same defect CLA-801 found, and it is still present.
  - `odds_cache/game_nfl.json` was last written **Dec 28 19:56 PT, about 28 hours before the 23:53 pool**. Every other sport's cache was written at pool time. Any NFL `sharp_p` would carry a 28-hour-old price labelled age 0. There are no NFL legs in tonight's pool, so nothing was exposed.

| # | New test | n | Result |
|---|---|---:|---|
| S1 | Steam bucket × band × group: hit vs late (30 min) and early (6 h) mid | 21,011 | Moves of 3c+ pass through. Small moves revert: props 70–90 fell 1–2.5c +2.8 pp (z 2.88); rose 1–2.5c −1.9 pp (z −1.95) |
| S1b | Small-move slope; walk-forward Brier of p = m − λ·sp | 19,286 | Slope b −1.59 (z −3.08) in props 70–90; walk-forward null in all 4 groups (best t −1.16) |
| S1c | Which side moved (bid only, ask only, both, opposite) | 17,192 (cells n ≥ 100) | Reversion appears in both-sides moves (props +2.5 / −1.7 pp, NCAAB +2.0 / −2.2 pp), so it is not just width flicker |
| S2 | Quote age at decision; 10 min re-quote | 26,772 | No staleness penalty at any age; re-quote Brier change ≤ 0.0007 |
| S5 | Builder replay: 6 h draft vs rebuild vs SAFE vs ADJ, 22 dates | 88 tickets-rows | Draft overlap 26%; 30% of drafts miss the rung; ADJ misses −0.80 per ticket (t −1.49) |
| S7 | Width change; NBA injury-label change | 21,011 | Null |
| S8 | Sharp-book open fair p vs mid (NBA props, Dec 21–26) | 3,030 | Mid wins Brier at 70–90c; sharp below by 3c+ −3.0 pp (z −1.12) |
| S9 | Tonight's pool and caches (prices and file times only) | 242 legs | `sharp_age_min` ≡ 0; NFL cache 28 h old; 3 legs flagged `phase: live` |

### Rules this pass adds (shadow only; nothing goes live without Blaine's yes)

1. **L1, full rebuild at placement (R6 made explicit).** Re-quote every candidate leg and rebuild the ticket from the placement-time pool. Never patch the draft. The draft is used only to pre-stage RFQs and run injury checks.
2. **L2, staleness gates on inputs, not on legs.**
   - Placement quotes must be ≤ 20 minutes old (re-read otherwise).
   - `sharp_p` is ignored unless its source cache file is ≤ 30 minutes old.
   - Start times must be verified (fail-closed).
   - No placement inside the last 10 minutes.
   - Quote age is not a leg veto (S2 null).
3. **L3, steam handling.**
   - Moves of 3c or more: re-score at the new mid (already R6) and log `STEAM_LARGE_PASS_THROUGH`.
   - Moves of 1–2.5c: log only.
   - The S870-1 ADJ re-rank runs in shadow beside the live ρ order.
4. **L4, sharp veto stays CLA-799 V1 only** (90–96c, ≥ 2 books, fresh cache). There is no sharp boost and no 70–90c sharp gate.
5. **L5, safest rung on player entities.**
   - Within a player entity, use only the safest eligible rung (SAFE). The cost at 100x is nil, and the rule matches the standing order and CLA-733.
   - Game-line and team-total ladders keep free ρ across rungs (calibrated in T6 and S5) at 100x and 250x.
   - At 500x and up, show Blaine the SAFE cost before placement.
6. **L6, in-play stays out of ρ tickets.** Pregame only, and fail-closed on start: CLA-745 and CLA-868 found the in-play loss is concentrated in the first 20–25% of a game (−8.4 to −9.9 pp).

All earlier rules are unchanged:
- `*PROT` on every YES player prop, at 96c+ and ≤ 4c wide at the **submit** quote (CLA-778).
- No NCAAB on live tickets.
- No player NO ceilings.
- One leg per entity.
- Switch player rather than drop to a tighter rung.
- The CLA-809 T ≤ 0.35 spread-tax budget.
- Dabble at exactly 16 legs.

---

## 1. Scope, data and guardrails

**Sports.** NBA, NFL, NHL, NCAAB, NCAAF and MLB only.
- The graded tracker panel covers NBA props (points, rebounds, assists, threes), NHL points, and NCAAB moneyline, spread and total.
- **All tracker game lines are NCAAB.** NCAAB is research context only, so every builder result is also shown without it ("nonc", which is NBA and NHL props).
- The tracker carries no `*PROT` series, no NFL, NCAAF or MLB legs, and no tail-total boosters for non-NCAAB sports (CLA-773 also noted it is blind to these). Rules for those classes are inherited and labelled as untested here.

**Data read.**

| Source | Rows | Use |
|---|---:|---|
| `CLA-809_scripts/h809.jsonl` | 32,100 | Quotes at tip − 720, 360, 180, 90, 30 and 10 min, plus outcome |
| `CLA-781_scripts/g781.jsonl` | 32,100 | Class, injury labels, news flag |
| `CLA-809_scripts/lad_in.jsonl` | 32,097 | Entity key (player × stat × game, game total, team spread) |
| `CLA-799_scripts/trk_base.jsonl` | 3,291 | Untraded tight NBA props, Dec 21–26, with `pwf` (sharp-book opening no-vig, CLA-684 walk-forward) |
| `data/prewarm_pool/latest_pool.json` | 242 legs | Field counts only (generated Dec 29 23:53:32 PT) |
| `data/prewarm_pool/odds_cache/*.json` | 5 files | File times only |

These were joined into `CLA-870_scripts/p870.jsonl`: 32,100 legs, Dec 3–26, of which 25,354 have both a 6 h and a 30 min quote.

**Point-in-time discipline.**
- Every feature uses quotes logged at or before its horizon.
- λ in S1b and S5 is fitted only on dates strictly before the test date, with 5 burn-in dates.
- `pwf` is CLA-684's walk-forward price from opening lines stamped before the Kalshi quote.

**Tooling.** The parallel runner refuses `python3` ("requires approval"), so every number is inline `jq`. The prototype is **unexecuted**; I checked its self-test by hand (§6.3).

**Multiple testing.** 110 cells in 10 families (`multiple_testing_ledger.jsonl`). The Bonferroni bar at 110 cells is |z| ≈ 3.5, and nothing clears it. The best result is the S1b in-sample slope at z −3.08, which then fails walk-forward.

---

## 2. What earlier passes settled (not re-tested)

| Source | Settled result | Use here |
|---|---|---|
| CLA-113 | Sharp steam passes through to the Kalshi mid one-for-one | Large-move result (S1) agrees |
| CLA-114 / CLA-708 | Kalshi lags ESPN injury news by 10–20 min; ESPN's own detection lag has a median of 128 min, so an ESPN-driven news gate cannot fire in time | No injury-feed gate; news is a re-quote trigger |
| CLA-769 / CLA-805 | The moved-leg loss is steam-against only, and it is selection: the universe is calibrated at the new mid. S769-1 was null on the universe | S1 tests the ρ band directly |
| CLA-801 | Pool `sharp_age_min` is always 0. A `*PROT` 96c, 4c-wide anchor fails the gate 18% of the time within 20 min; 75% of those are width flicker and 45% revert | L2 uses cache file age; anchors gate at submit |
| CLA-778 | The submit quote binds; there is no walk-forward offset. Dabble start ≥ finalize + 15 min | L1; Dabble timing |
| CLA-799 | V1 (sharp open ≤ ask − 3c, 90–96c, ≥ 2 books) vetoes legs 16–19 pp under the ask (z −3.68 tracked; −4.18 pooled) | L4 keeps V1 as is |
| CLA-733 | Taking the minimum-ρ leg per entity picks the tighter rung: 91.2% vs 95.7% hits (z 5.31) | S5 SAFE measures the cost |
| CLA-745 / CLA-868 | In-play loss is the first 20–25% of the game (−9.9 / −8.4 pp); pregame mid is calibrated from 18 h to 10 min | L6 |
| CLA-809 | ρ builder (T6), mid calibrated at every horizon at 90–99c (T1), RFQ markup scales with M, not legs (T7) | Base layer |

---

## 3. New tests

### 3.1 S1: does steam carry information beyond the placement mid?

**Panel.**
- Tight legs (width 1–5c) at the 30 min quote, with a 6 h quote present.
- sp = m30 − m360, on our side, in cents, rounded to the half cent.
- Δ is hit − mid in pp, with game-clustered z.

| Group | Band | Move | n | Games | Hit | m30 | m360 | Δ vs m30 (z) | Δ vs m360 (z) | Brier m30 / m360 |
|---|---|---|---:|---:|---:|---:|---:|---|---|---|
| NCAAB | 70–90 | fell ≥ 3c | 297 | 177 | 0.764 | 0.791 | 0.831 | −2.7 (−0.77) | −6.7 (−1.94) | 0.1808 / 0.1838 |
| NCAAB | 70–90 | fell 1–2.5c | 1,175 | 512 | 0.831 | 0.816 | 0.832 | +1.4 (1.03) | −0.1 (−0.06) | 0.1389 / 0.1386 |
| NCAAB | 70–90 | flat | 2,163 | 602 | 0.827 | 0.818 | 0.818 | +0.8 (0.83) | +0.8 (0.83) | 0.1409 |
| NCAAB | 70–90 | rose 1–2.5c | 1,209 | 518 | 0.802 | 0.817 | 0.802 | −1.5 (−1.05) | +0.1 (0.04) | 0.1552 / 0.1548 |
| NCAAB | 70–90 | rose ≥ 3c | 435 | 233 | 0.816 | 0.813 | 0.768 | +0.3 (0.15) | **+4.8 (2.08)** | 0.1474 / 0.1497 |
| NCAAB | 90–99 | fell 1–2.5c | 526 | 321 | 0.941 | 0.927 | 0.940 | +1.4 (1.31) | +0.1 (0.12) | 0.0550 / 0.0549 |
| NCAAB | 90–99 | flat | 2,641 | 620 | 0.945 | 0.945 | 0.945 | 0.0 (−0.06) | 0.0 | 0.0513 |
| NCAAB | 90–99 | rose 1–2.5c | 1,239 | 488 | 0.934 | 0.943 | 0.928 | −0.9 (−1.04) | +0.6 (0.72) | 0.0609 |
| NCAAB | 90–99 | rose ≥ 3c | 383 | 175 | 0.958 | 0.949 | 0.903 | +1.0 (0.81) | **+5.5 (4.59)** | 0.0390 / 0.0421 |
| Props | 70–90 | fell ≥ 3c | 257 | 85 | 0.825 | 0.790 | 0.833 | +3.5 (1.28) | −0.8 (−0.29) | 0.1432 / 0.1443 |
| Props | 70–90 | fell 1–2.5c | 1,675 | 166 | 0.834 | 0.806 | 0.820 | **+2.8 (2.88)** | +1.4 (1.46) | 0.1369 / 0.1363 |
| Props | 70–90 | flat | 4,118 | 175 | 0.817 | 0.811 | 0.811 | +0.7 (1.06) | +0.7 | 0.1460 |
| Props | 70–90 | rose 1–2.5c | 1,756 | 146 | 0.793 | 0.811 | 0.797 | −1.9 (−1.95) | −0.5 (−0.48) | 0.1600 / 0.1597 |
| Props | 70–90 | rose ≥ 3c | 273 | 78 | 0.821 | 0.802 | 0.758 | +1.9 (0.83) | **+6.2 (2.77)** | 0.1476 / 0.1525 |
| Props | 90–99 | fell 1–2.5c | 399 | 127 | 0.947 | 0.926 | 0.938 | +2.2 (1.81) | +0.9 (0.75) | 0.0501 / 0.0498 |
| Props | 90–99 | flat | 1,889 | 164 | 0.935 | 0.932 | 0.932 | +0.3 (0.50) | +0.3 | 0.0608 |
| Props | 90–99 | rose 1–2.5c | 496 | 108 | 0.919 | 0.927 | 0.913 | −0.7 (−0.52) | +0.6 (0.44) | 0.0741 |

Three tiny cells are omitted: NCAAB 90–99 fell ≥ 3c (n 21), props 90–99 fell ≥ 3c (n 14), and props 90–99 rose ≥ 3c (n 45, −10.6 pp, z −1.51). The NCAAB 90–99 fell ≥ 3c cell went 21/21.

**Reading.**
- **Moves of 3c or more pass through.** The late mid is calibrated (|z| ≤ 1.28), and the early mid is wrong by 4.8–6.2 pp in the direction of the move (z up to 4.59). This repeats CLA-113 at the ρ band and confirms R6: score a moved leg at the new mid.
- **Moves of 1–2.5c partly revert.** Fallers hit above their new mid and risers below it, in both groups and both bands. On average the hit lands near or past the early mid. The 1–2.5c movers are the bulk of "steam" by count: 8,475 of the 21,011 S1-panel legs (40%), against 1,725 (8%) at 3c or more.

### 3.2 S1b: is the small-move reversion usable?

The panel is small moves only (|sp| < 2.75c). I fit a no-intercept OLS of (y − m30) on sp, with game-clustered SE. Walk-forward: λ is refitted on strictly earlier dates, the test uses p = m30 − λ·sp, and I report the per-date paired Brier difference against m30.

| Group | Band | n small | Slope b | z | Walk-forward dates | λ first → last | Mean ΔBrier (×1e-4) | t | Dates better |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|
| NCAAB | 70–90 | 4,547 | −1.19 | −1.89 | 13 | 0.04 → 1.20 | −1.94 | −1.16 | 9 |
| NCAAB | 90–99 | 4,406 | −0.51 | −1.21 | 14 | −0.31 → 0.54 | +0.21 | 0.86 | 6 |
| Props | 70–90 | 7,549 | **−1.59** | **−3.08** | 10 | 3.04 → 1.96 | −2.57 | −0.66 | 6 |
| Props | 90–99 | 2,784 | −0.75 | −1.20 | 10 | 1.17 → 0.78 | −8.41 | −0.97 | 7 |

**Reading.**
- The in-sample slope is real-looking in props 70–90 (z −3.08).
- As a calibrator it buys at most 2.6e-4 of Brier, and nowhere near significance walk-forward. **So the mid stays the leg probability.** This matches CLA-868's "Kalshi drift ≥ 3c uninformative" and CLA-780's "the mid beats every offset".

### 3.3 S1c: is the reversion just bid-ask flicker?

If a small move were only one side of the book flickering, a wider quote would drag the mid while the "true" price stayed at the ask. The panel is |Δask| ≤ 2c and |Δbid| ≤ 3c between 6 h and 30 min, at 70–99c.

| Group | Move type | Direction | n | Hit | Mid | Δ vs mid (z) | Δ vs ask (z) | Mean Δwidth (c) |
|---|---|---|---:|---:|---:|---|---|---:|
| Props | none | flat | 2,377 | 0.838 | 0.841 | −0.3 (−0.51) | −1.0 (−1.55) | 0 |
| Props | bid only | down | 559 | 0.882 | 0.848 | +3.4 (2.43) | +2.2 (1.55) | +1.2 |
| Props | bid only | up | 1,062 | 0.846 | 0.849 | −0.3 (−0.30) | −0.9 (−0.91) | −1.2 |
| Props | ask only | down | 1,246 | 0.868 | 0.852 | +1.6 (1.57) | +1.0 (0.93) | −1.2 |
| Props | ask only | up | 675 | 0.853 | 0.858 | −0.5 (−0.37) | −1.7 (−1.27) | +1.1 |
| Props | both, same way | down | 1,446 | 0.847 | 0.823 | **+2.5 (2.43)** | +1.7 (1.72) | −0.1 |
| Props | both, same way | up | 1,733 | 0.819 | 0.836 | −1.7 (−1.68) | **−2.4 (−2.38)** | −0.1 |
| NCAAB | none | flat | 1,509 | 0.907 | 0.897 | +1.0 (1.22) | −0.2 (−0.30) | 0 |
| NCAAB | bid only | up | 1,373 | 0.889 | 0.896 | −0.7 (−0.71) | −1.8 (−1.87) | −1.5 |
| NCAAB | ask only | down | 931 | 0.885 | 0.872 | +1.3 (1.06) | +0.3 (0.21) | −1.3 |
| NCAAB | both, same way | down | 796 | 0.873 | 0.853 | +2.0 (1.42) | +0.8 (0.58) | −0.2 |
| NCAAB | both, same way | up | 997 | 0.835 | 0.857 | −2.2 (−1.45) | **−3.3 (−2.18)** | −0.5 |
| NCAAB | opposite | flat | 602 | 0.852 | 0.881 | −2.9 (−1.79) | −4.1 (−2.50) | −2.1 |

Cells with n < 100 or Δask > 2c are not shown.

**Reading.**
- The reversion is present when **both** sides move together with no width change: props +2.5 / −1.7 pp, NCAAB +2.0 / −2.2 pp. So it is a level overshoot, not width flicker.
- The single strongest cell is props "bid only, down" (+3.4, z 2.43). There the width grows by 1.2c and the ask is the better estimate (+2.2 vs ask). That is the same flicker CLA-801 saw on `*PROT` anchors.
- **Practical consequence for anchors:** a `*PROT` anchor whose bid drops 1–2c, with the ask unchanged, is not news. It fails the 4c width gate only if the drop is large. Keep the gate at the **submit** quote and re-read once before dropping the anchor (§4.3).

### 3.4 S2: quote age and the 10-minute re-quote

Age is minutes between the 30 min decision point and the last logged quote. "Re-quote" is the subset with a fresher, still-tight quote at 10 minutes.

| Group | Band | Age (min) | n | Games | Hit | m30 | Δ (z) | Re-quote n | Brier m30 → m10 |
|---|---|---|---:|---:|---:|---:|---|---:|---|
| NCAAB | 70–90 | 15–60 | 3,667 | 638 | 0.819 | 0.817 | +0.2 (0.19) | 419 | 0.1611 → 0.1610 |
| NCAAB | 70–90 | 60–180 | 1,252 | 495 | 0.827 | 0.817 | +0.9 (0.73) | 164 | 0.1195 → 0.1199 |
| NCAAB | 70–90 | 180+ | 696 | 392 | 0.818 | 0.809 | +0.9 (0.56) | 65 | 0.1380 → 0.1385 |
| NCAAB | 90–99 | 15–60 | 2,970 | 618 | 0.935 | 0.938 | −0.3 (−0.57) | 338 | 0.0720 → 0.0723 |
| NCAAB | 90–99 | 60–180 | 1,404 | 526 | 0.950 | 0.944 | +0.6 (0.85) | 159 | 0.0626 → 0.0623 |
| NCAAB | 90–99 | 180+ | 1,102 | 490 | 0.967 | 0.954 | +1.3 (2.18) | 97 | 0.0380 → 0.0382 |
| Props | 70–90 | 15–60 | 6,817 | 223 | 0.821 | 0.810 | +1.1 (2.49) | 1,378 | 0.1467 → 0.1460 |
| Props | 70–90 | 60–180 | 2,625 | 209 | 0.815 | 0.807 | +0.8 (1.03) | 407 | 0.1375 → 0.1372 |
| Props | 70–90 | 180+ | 1,938 | 169 | 0.788 | 0.803 | −1.6 (−1.74) | 312 | 0.1399 → 0.1392 |
| Props | 90–99 | 15–60 | 2,513 | 209 | 0.935 | 0.931 | +0.4 (0.73) | 504 | 0.0646 → 0.0644 |
| Props | 90–99 | 60–180 | 968 | 176 | 0.936 | 0.930 | +0.6 (0.64) | 152 | 0.0723 → 0.0718 |
| Props | 90–99 | 180+ | 678 | 144 | 0.931 | 0.929 | +0.1 (0.14) | 114 | 0.0575 → 0.0571 |

Ages of 15 minutes or less have n ≤ 87 and are not shown. The tracker logs about every 15 minutes, so a fresh quote is usually 15–60 minutes old at the decision point.

**Reading.** A stale but tight quote is calibrated, and a fresher re-quote changes Brier by at most 0.0007. Quote age is therefore **not a leg veto**. It matters only as an **input-integrity** check: the multiplier and the spread tax must be computed on the quote that will actually be submitted (CLA-778), and the draft quote is often not that quote (S5).

### 3.5 S5: draft versus placement, and the cost of the safest rung

**Setup.** This is a per-date replay on Dec 3–26 with the CLA-809 T6 caps: one leg per entity, at most 4 per game, and width 1–5c with mid 0.70–0.99 at the build horizon. Variants:
- **R30:** ρ order on the 30 min quote. This is CLA-809's B rule and the reference.
- **D6:** ρ order on the 6 h quote, then held and placed at the 30 min quotes.
- **SAFE:** R30, using only the safest (max-mid) eligible rung per entity.
- **ADJ (S870-1):** ρ computed on p_adj = clip(m30 − λ·sp, 0.5, 0.989) for small moves. λ is walk-forward, ranging 0.89–1.35, and the variant is scored from the sixth date on.

Expected misses are Σ(1 − m30). "Excess" is realized minus expected, with a date-clustered z.

| Universe | Rung | Variant | Dates | Legs | Overlap with R30 | Ineligible at 30 min | Still reaches M at 30 min | Fair share at 30 min | Expected misses | Realized misses | Excess z |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 100x | R30 | 21 | 14.5 | | 0 | 21/21 | **0.885** | 4.14 | 4.19 | 0.17 |
| All | 100x | D6 | 20 | 15.5 | **0.26** | 9.7% | **14/20** | 0.854 | 4.14 | 4.35 | 0.64 |
| All | 100x | SAFE | 19 | 18.5 | 0.06 | 0 | 19/19 | 0.884 | 4.22 | 4.58 | 0.87 |
| All | 100x | ADJ | 15 | 33.8 | 0.16 | 0 | 15/15 | 0.745 | 4.56 | **3.60** | −1.79 |
| All | 1000x | R30 | 19 | 21.4 | | 0 | 19/19 | **0.861** | 6.18 | 6.26 | 0.27 |
| All | 1000x | D6 | 18 | 23.2 | 0.25 | 9.1% | 14/18 | 0.808 | 6.18 | 6.28 | 0.23 |
| All | 1000x | SAFE | 19 | 36.4 | 0.07 | 0 | 19/19 | 0.755 | 6.45 | 6.63 | 0.37 |
| All | 1000x | ADJ | 14 | 47.1 | 0.13 | 0 | 14/14 | 0.684 | 6.69 | **5.43** | −1.77 |
| No NCAAB | 100x | R30 | 17 | 14.1 | | 0 | 17/17 | 0.906 | 4.10 | 4.12 | 0.04 |
| No NCAAB | 100x | D6 | 13 | 14.4 | 0.33 | 10.7% | 11/13 | 0.879 | 4.10 | 4.08 | −0.04 |
| No NCAAB | 100x | SAFE | 14 | 18.4 | 0.08 | 0 | 14/14 | 0.888 | 4.20 | 4.29 | 0.15 |
| No NCAAB | 100x | ADJ | 11 | 30.6 | 0.34 | 0 | 11/11 | 0.809 | 4.43 | 3.91 | −1.04 |
| No NCAAB | 1000x | R30 | 14 | 21.1 | | 0 | 14/14 | 0.862 | 6.13 | 6.07 | −0.11 |
| No NCAAB | 1000x | D6 | 11 | 22.8 | 0.33 | 10.8% | 11/11 | 0.815 | 6.19 | 6.18 | −0.01 |
| No NCAAB | 1000x | SAFE | 12 | 29.4 | 0.10 | 0 | 12/12 | 0.829 | 6.34 | 5.50 | −1.06 |
| No NCAAB | 1000x | ADJ | 9 | 42.8 | 0.31 | 0 | 9/9 | 0.739 | 6.59 | 5.67 | −1.13 |

**Paired against R30 on the same dates** (excess misses = realized − expected, per ticket; date-clustered t):

| Universe | Rung | D6 | SAFE | ADJ excess | ADJ raw misses | ADJ, earlier half / later half |
|---|---|---|---|---|---|---|
| All | 100x | +0.26 (t 0.61) | +0.37 (0.72) | **−1.21 (−2.31)** | −0.80 (−1.49), 8/15 dates lower | −0.93 (−1.09) / −1.54 (−2.46) |
| All | 1000x | +0.17 (0.35) | +0.09 (0.19) | **−1.58 (−2.06)** | −1.07 (−1.38), 7/14 | −1.47 (−1.01) / −1.68 (−2.61) |
| No NCAAB | 100x | +0.16 (0.55) | +0.34 (0.66) | −0.78 (−1.76) | −0.45 (−1.05) | −0.70 / −0.88 |
| No NCAAB | 1000x | +0.04 (0.07) | −0.52 (−0.65) | −0.54 (−0.67) | −0.11 (−0.14) | +0.68 / −1.51 |

**Reading.**
1. **D6, the held draft, has a price problem, not an accuracy problem.**
   - Its legs miss as their placement mids say (excess +0.26, t 0.61).
   - But three quarters of its legs are not the ones the placement-time builder would choose (overlap 26%), and about 10% are no longer eligible.
   - 30% of 100x drafts fall short of 100x at placement asks (Σ ln(1/a) fell 0.048 on average), and fair share is 3.5% lower at 100x and 6.2% lower at 1000x.
   - **So R6 must be a full rebuild.** Re-pricing the draft, or swapping only its failed legs, still leaves 74% of the legs off the placement-time ρ order.
2. **SAFE costs little where tickets are realistic.** At 100x, fair share is equal (0.884 vs 0.885) with 4 more legs. At 1000x it costs 12% across all lines, and 4% on props only (0.829 vs 0.862). Misses are equal or better. Within player entities this is also the standing-order direction, so **L5 adopts SAFE for player entities.**
3. **ADJ is the only variant that beats R30 on realized misses.**
   - It prefers small fallers, which hit above their mid in S1. It also needs about twice the legs, because the re-rank pulls in high-mid fallers that buy little multiplier.
   - Its fair share at the 30 min mid is lower (0.745 vs 0.885 at 100x). But if the reversion is real, the mid understates those legs, and realized misses are what decide an all-or-nothing ticket.
   - The point estimate is −0.80 misses per 100x ticket. With legs near 80c (−ln p ≈ 1.12 × (1 − p)), that would raise P(win) about e^(0.8×1.12) ≈ **2.4x** if real. It is **not** significant (raw t −1.49, 15 dates). It weakens without NCAAB (−0.45, t −1.05), and the 110-cell ledger puts the bar near z 3.5.
   - **Verdict: S870-1 is a shadow lead.** Run it beside R30 on every pool refresh; it goes nowhere near live until §7 P2 passes.

### 3.6 S7: width change and injury-label change

| Cell | n | Hit | Mid | Δ vs m30 (z) | Δ vs ask (z) |
|---|---:|---:|---:|---|---|
| NCAAB, narrowed ≥ 2c | 4,488 | 0.877 | 0.878 | −0.1 (−0.15) | −1.3 (−1.87) |
| NCAAB, widened ≥ 2c | 122 | 0.852 | 0.882 | −2.9 (−0.82) | −4.9 (−1.37) |
| NBA props, widened ≥ 2c | 547 | 0.857 | 0.844 | +1.4 (1.03) | −0.4 (−0.28) |
| NHL props, widened ≥ 2c | 29 | 0.931 | 0.848 | +8.3 (2.00) | +6.6 (1.59) |
| NBA, injury label changed on path | 109 | 0.853 | 0.843 | +1.1 (0.33) | |
| NBA, "Day-To-Day" at decision | 138 | | | +4.0 (1.23) | |

**Reading.**
- Widening is not a miss signal; at most it is a re-quote trigger.
- The NBA injury-label change is null. The leg is calibrated at its post-news mid, as CLA-767, CLA-777 and CLA-779 found.
- The tracker writes no NHL labels, so NHL goalie news cannot be tested here. That is why the 2:30 PM PT NHL goalie wait stays a procedural rule.

### 3.7 S8: the sharp-book opening line in the ρ band

`CLA-799_scripts/trk_base.jsonl`: untraded tight NBA props, Dec 21–26, 41 games. gap = pwf − mid.

| Band | Gap | n | Hit | Mid | pwf | Δ vs mid (z) | Δ vs pwf (z) | Brier mid / pwf |
|---|---|---:|---:|---:|---:|---|---|---|
| 70–90 | sharp below by ≥ 3c | 366 | 0.760 | 0.789 | 0.720 | −3.0 (−1.12) | +3.9 (1.44) | 0.1798 / 0.1841 |
| 70–90 | within 3c | 1,200 | 0.814 | 0.812 | 0.814 | +0.2 (0.20) | 0.0 | 0.1498 / 0.1498 |
| 70–90 | sharp above by ≥ 3c | 625 | 0.805 | 0.797 | 0.853 | +0.8 (0.35) | −4.8 (−2.24) | 0.1554 / 0.1578 |
| 90–99 | sharp below by ≥ 3c | 44 | 0.841 | 0.924 | 0.872 | −8.3 (−1.71) | −3.1 (−0.65) | 0.1384 / 0.1331 |
| 90–99 | within 3c | 728 | 0.933 | 0.934 | 0.943 | −0.2 (−0.15) | −1.0 (−0.92) | 0.0627 / 0.0626 |
| 90–99 | sharp above by ≥ 3c | 67 | 0.940 | 0.918 | 0.957 | +2.3 (0.82) | −1.6 (−0.58) | 0.0561 / 0.0566 |

Pooled Brier at 70–90 is 0.1564 for the mid, 0.1578 for pwf and 0.1565 for their average. At 90–99 it is 0.0662, 0.0658 and 0.0659. corr(gap, sp) is −0.33 at 70–90 and −0.49 at 90–99. The sign is mechanical: the open is fixed, so a falling Kalshi mid widens the gap.

**Reading.**
- In the ρ band the sharp open is **worse** than the mid as a probability.
- A sharp-below-mid leg runs about 3 pp under its mid (z −1.12), which is the V1 direction but far too weak to gate on alone.
- The "sharp above" boost is null (+0.8).
- At 90–99 the sharp-below cell (n 44) overlaps CLA-799's V1 sample. It is not new evidence.
- **L4 therefore keeps V1 exactly as CLA-799 specified it, and adds no sharp boost.**

### 3.8 S9: tonight's pool and feed health (prices and file times only)

Pool generated Dec 29 23:53:32 PT:
- 242 legs: NBA 81, NCAAB 135, NCAAF 10, NHL 16.
- 57 are `protected`. 199 have bid present and width ≤ 4c.
- Phase: 239 `pregame`, **3 `live`**.
- Start source: 211 `odds_api_commence`, 31 `espn_schedule`.
- Ask bands: 112 at 96c+, 70 at 90–96, 36 at 85–90, 24 under 85.

Feed findings:
- **`sharp_age_min` is 0.0 on all 154 legs with `sharp_p`.** This is the field CLA-801 reported as broken, and it is still uninformative.
- **`odds_cache` file times:** NBA, NCAAB, NCAAF and NHL were written at 23:53:41–45, the same run. **NFL was written Dec 28 19:56:12, about 28 hours earlier.**
  - Any NFL leg priced from that cache would show a 28-hour-old `sharp_p` with age 0. Neither V1 nor any sharp-based ranking can detect this without a file-age check.
  - Tonight's pool has no NFL legs, so nothing was exposed. NFL's late-season slate makes this a live risk for the next NFL pool.
- **Three `phase: live` legs** sit in a pregame-labelled pool. L0 must fail closed on them for any ρ ticket (CLA-745, CLA-804).

---

## 4. Integration spec: timing, staleness and gating

### 4.1 Timeline (all PT)

| Step | When | What happens | Source |
|---|---|---|---|
| T−6 h to T−3 h | Morning or early afternoon | **Draft** ρ build (advisory). Pre-check injuries, size the rung and the tax budget, and decide whether the rung is feasible (CLA-809 T8, CLA-774) | CLA-809 R6 |
| NHL slate | After about 2:30 PM | Goalie and injury confirmation before any NHL leg or NHL tail-total booster is final. Dabble on NHL slates waits too | Standing order |
| Placement window | T−90 to T−10 min | **Full rebuild** from a freshly re-read pool (L1). Every quote ≤ 20 min old. sharp_p used only if its cache file is ≤ 30 min old | S5, S2, S9 |
| Submit | Same minute as rebuild | `*PROT` anchors gated at the **submit** quote: ask ≥ 96c, width ≤ 4c. One re-read if width alone fails (S1c flicker) | CLA-778, CLA-801 |
| Never | Last 10 min; after start | No ρ-ticket placement; in-play legs are blocked | CLA-809 R6, L6 |

Early placement costs no accuracy (CLA-809 T1; CLA-868). The window is set by **price and feasibility**, not hit rate: the rebuild must use the prices that will actually fill.

### 4.2 Staleness checks (input integrity)

| Check | Definition | Threshold | Action |
|---|---|---|---|
| `quote_age_min` | asof − the leg's last Kalshi quote time | > 20 | Re-read the market; never place on the old quote |
| `sharp_cache_age_min` | asof − mtime of `odds_cache/game_<sport>.json` used for the leg | > 30 | Set sharp_p to null for that leg (V1 cannot fire); flag `SHARP_STALE` |
| `start_verified` | start from a confirmed schedule source, start − asof ≥ 10 min | false | Block (fail-closed, CLA-804) |
| `phase` | pool phase | `live` | Block on ρ tickets (L6) |
| `pool_age_min` | asof − `generated_pt` | > 15 | Rebuild the pool (`--loop --interval-min 15` cadence) |

### 4.3 Gate or boost by leg type

| Leg type | Gate (blocks) | Boost (ranks up) | Live/steam handling | Tested here? |
|---|---|---|---|---|
| **`*PROT` YES star floor (anchor)** | ask < 96c or width > 4c **at submit**; not `*PROT` | None. Fixed-count slot, ranked by p̂ (CLA-809 R2/R4) | A width-only failure (bid dropped, ask held) gets one re-read before the anchor is dropped (S1c: bid-only moves are flicker) | Indirect (S1c on standard props) |
| **Right-tail breakout YES** | Must be `*PROT`; same 96c/4c gate | None | CLA-869 S869-1 (DK spread ≥ 2 against the player's team, NBA YES −12 pp) stays shadow | No |
| **Game-line / team-total multiplier legs** | V_WIDE, V_97_WIDE, floor 0.80 live / 0.70 shadow, V_NCAAB live | ρ order (R1); ADJ in shadow only | Moves of 3c+: new mid (pass-through). 1–2.5c: telemetry | Yes (NCAAB proxy) |
| **Independent extreme tail-total / spread booster** | Booster vetting (goalies, xG, referees); exclusive game (CLA-380); V1 if 90–96c | None | Re-quote; after a 3c+ move toward the tail, re-run the booster vetting at the new price, and drop the booster if it is no longer extreme | No |
| **Player NO ceiling** | Always blocked (standing order) | | | |
| **Dabble 16** | Exactly 16 legs; one per player; NCAAB research only | Rank by latest no-vig p (R2) | Full re-quote at finalize (CLA-703); start ≥ finalize + 15 min (CLA-778); NHL after 2:30 PM | No (no Dabble quote paths) |

### 4.4 Combo multiplier efficiency

- The RFQ markup scales with the posted multiple, not the leg count (CLA-809 T7; CLA-772 fill model).
- The rebuild changes the multiple by a mean of −0.048 in ln M at 100x when a draft is held (S5). A held draft therefore needs extra legs to reach the rung, and each extra leg adds about 1.5% spread tax (CLA-809 T3).
- In-play-majority tickets fill at about 0.4x of matched pregame tickets (CLA-777), which is another reason for L6.

### 4.5 Pre-bet snapshot and post-mortem fields

The immutable pre-bet snapshot (never `--skip-audit`) must add, per leg:
- `draft_quote` {t, a, b} and `submit_quote` {t, a, b}
- `sp_c` (submit mid − draft-horizon or 6 h mid, in cents) and `steam_class` ∈ {flat, small_fall, small_rise, large_pass_through}
- `quote_age_min` and `sharp_cache_age_min`
- `in_draft` (bool) and `safe_rung` (bool)

Post-mortem, after Blaine unseals the dates:
- excess misses = realized − Σ(1 − submit mid), by steam class;
- the ADJ shadow ticket's realized misses on the same slate.

---

## 5. Feature definitions and thresholds

| Feature | Definition | Threshold or use |
|---|---|---|
| `mid` | (ask + bid)/2 at the submit quote; no bid means ineligible | p̂ = mid (minus certified class haircuts, CLA-796) |
| `width_c` | round((ask − bid) × 100) | ≤ 4 (all); anchors ≤ 4 at submit |
| `mid_6h` | mid of the last quote at or before start − 6 h (or the draft quote) | For sp |
| `sp_c` | 100 × (mid − mid_6h), rounded to 0.5 | |sp_c| ≥ 3 → large (pass-through); 1 ≤ |sp_c| < 3 → small |
| `p_adj` (shadow) | clip(mid − λ·sp, 0.5, 0.989) if |sp_c| < 2.75, else mid; λ walk-forward on earlier dates (prior 1.0) | Shadow ranking only |
| `rho` | ln(1/ask)/ln(1/p̂) | R1 order |
| `quote_age_min` | asof − quote time | ≤ 20 or re-read |
| `sharp_cache_age_min` | asof − cache file mtime | ≤ 30 or sharp_p = null |
| `sharp_gap_c` | 100 × (sharp_p − ask), with books ≥ 2 | ≤ −3 at 90–96c → V1 veto |
| `safe_rung` | the leg is the max-mid eligible rung of its player entity | Required for player entities (L5) |
| `T` | Σ ln(ask/mid) | ≤ 0.35 (R3) |

### 5.1 Pseudocode

```
asof = now()
pool = reread_pool_if_older_than(15 min)                     # L2
for leg in pool:
    leg.submit_quote = get_quote(leg) if age(leg.quote) > 20 min else leg.quote   # L1/L2 (GET only)
    if sharp_cache_age(leg.sport) > 30 min: leg.sharp_p = None; flag(leg, SHARP_STALE)
legs = [l for l in pool if not veto(l, asof)]                 # L0, standing orders, CLA-809 vetoes, V1
legs = safest_rung_per_player_entity(legs)                    # L5
anchors = top_k(legs.prot_yes, key=p_hat, k=n_anchor(M))      # R2/R4, gated at the submit quote
for M in requested_rungs:
    live  = rho_fill(anchors, legs.non_anchor, key=rho(ask, mid), until=lnM >= ln M)
    shadow = rho_fill(anchors, legs.non_anchor, key=rho(ask, p_adj(leg, lam_wf)), until=lnM >= ln M)
    emit(shadow_row(live, "rho_mid"), shadow_row(shadow, "rho_adj_shadow"))
    if not live.reached or live.T > 0.35: SKIP(M)             # R3
    # placement only on Blaine's explicit request, via fast_parlay_placer with --stake in dollars
```

---

## 6. Shadow output and prototype

### 6.1 Schema `cla870.live_rho_shadow.v1`

One row per (pool snapshot, variant, rung). This is a superset of `cla809.rho_builder_shadow.v1`.

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla870.live_rho_shadow.v1` |
| `pool_generated`, `asof` | ISO str, epoch | Pool stamp; build time |
| `variant` | `rho_mid` \| `rho_adj_shadow` | Live candidate order vs S870-1 |
| `rung`, `reached`, `within_tax_budget` | int, bool, bool | |
| `n_legs`, `posted_mult`, `p_win_mid`, `spread_tax`, `fair_share` | | As in CLA-809 |
| `exp_misses_mid` | float | Σ(1 − mid) |
| `n_small_rise`, `n_small_fall` | int | Steam mix of the chosen legs |
| `lam` | float \| null | λ used by ADJ |
| `eligible_legs`, `veto_counts` | int, object | Funnel, including `L0_*`, `L1_REQUOTE`, `L4_SHARP_V1`, `V_*` |
| `legs` | [str] | `ticker:side` |

Forward scorer, appended after settlement and only for dates Blaine unseals:
- `misses`, `all_hit`
- per-leg `steam_class` with its outcome
- `payout_per_stake` if a ticket was placed.

### 6.2 Prototype

`CLA-870_scripts/cla870_live_rho_shadow.py` contains:
- `veto()` (stages L0–L4 plus the standing-order and CLA-809 vetoes);
- `annotate()` (steam and stale-sharp flags);
- `p_adj()`, `rho()` and `build()`;
- `run()` (both variants per rung);
- `_selftest()` (7 assertions).

It reads nothing itself, never imports `kq`, and sends no request.

### 6.3 Self-test, checked by hand (unexecuted)

| Case | Input | Expected | Hand check |
|---|---|---|---|
| a | NHL NO, 80/79c, quote fresh, start +2 h, mid_6h 0.80 | no veto; p_adj = 0.795 + 0.005 = 0.800 | mid 0.795, sp −0.005 → p_adj 0.800 ✓ |
| b | NCAAB, live universe | V_NCAAB | ✓ |
| c | `*PROT` YES at 95/94c | V_PROT_LT96 | ✓ |
| d | Quote 60 min old | L1_REQUOTE | 60 > 20 ✓ |
| e | Start in 5 min | L0_TOO_LATE_OR_INPLAY | 300 s < 600 s ✓ |
| f | mid 0.795, mid_6h 0.75 | STEAM_LARGE_PASS_THROUGH; p_adj = mid | sp +4.5c ≥ 3 ✓ |

---

## 7. Promotion criteria (Devon builds, Maya audits)

Nothing here changes live tickets until Blaine has seen it and says yes.

- **P1, L1 full rebuild and L2 staleness.** These are integrity rules, not edges. Promote after a parity replay shows the prototype reproduces the S5 R30 rows exactly on Dec 3–26 (golden values in the README). Maya also needs to confirm `sharp_cache_age_min` is computed from the file the leg was priced from.
- **P2, S870-1 ADJ re-rank.** Shadow beside R30 on every pool refresh. Promote only if all of these hold:
  - forward realized misses per ticket on unsealed dates, ADJ − R30, have t ≤ −3.0 over at least 20 dates, on the **no-NCAAB** universe;
  - leg-level calibration of ADJ-chosen small fallers holds at their p_adj (|z| < 2);
  - the leg counts stay feasible under the live caps (CLA-774);
  - every variant is counted in the ledger (110 cells now).
- **P3, L5 SAFE for player entities.** It aligns with the standing order, so the only check is the dollar cost. Report the SAFE vs R30 fair-share ratio on every shadow row. If the median at the requested rung is below 0.90, tell Blaine before placement.
- **P4, NFL cache staleness.** Fixing it means changing the production pool builder, which is outside this brief's permissions. It goes to Blaine and Grok Bot as an ops item (§8).
- **Holdout.** Dec 27+ outcomes stay sealed. One untouched holdout block is kept for the P2 decision.

---

## 8. Worked examples (stakes in dollars)

**1. A held 6 h draft vs a rebuild at 100x, $2.50 stake.**
- RFQ efficiency from the CLA-809 T7 model: eff ≈ 2.73 × 100^−0.339 × e^(0.0036n) ≈ 0.60 at n = 14.5. Expected return = stake × eff × fair share.

| Build | Fair share | P(win) at mid | Reaches 100x at placement | Expected return on $2.50 |
|---|---:|---:|---|---:|
| Rebuild at T−30 (R30) | 0.885 | 0.89% | Always | $2.50 × 0.60 × 0.885 = **$1.33** |
| Held 6 h draft (D6) | 0.854 | 0.85% | 70% of the time | $2.50 × 0.60 × 0.854 = **$1.28**, and the rest need extra legs |

- Both lose money at 100x (CLA-809: the RFQ markup dominates). The rebuild loses less and always reaches the rung.

**2. A small faller vs a small riser (S1, props 70–90).**
- Two NBA standard-series legs both show mid 0.80 at T−30. Leg A fell from 0.82 (sp −2c); leg B rose from 0.78 (sp +2c).
- The live ρ order treats them as equal. The S1 cells say A hits about 0.83 and B about 0.78.
- ADJ (λ ≈ 1) ranks A at p_adj 0.82 and B at 0.78. Both are still scored at their mids for every live number.
- These are standard props, so neither is live-eligible as a YES prop without `*PROT`, and NO ceilings are barred. The example shows the mechanism only.

**3. A `*PROT` anchor that flickers.**
- At draft: 96c ask, 95c bid. At submit: 96c ask, 91c bid (5c wide).
- L1 re-reads once. If the bid is back within 4c, keep the anchor. If not, drop it and take the next `*PROT` YES by p̂.
- Never move to a tighter rung of the same player (standing order).

**4. An NFL leg priced from a 28-hour-old cache.**
- `sharp_p` reads 0.93 with `sharp_age_min` 0, but the cache file is 28 h old.
- L2 nulls `sharp_p` and flags `SHARP_STALE`. V1 cannot fire on stale data.
- The leg can still enter on its Kalshi mid, which is calibrated at every age (S2).

**5. Dabble 16 on an NHL night.**
- Wait for the 2:30 PM PT goalie reports, re-read every leg's no-vig price, and take the 16 highest-p legs (one per player).
- Set the slip start at finalize + 15 min or later. Blaine places it himself.

---

## 9. EE² expansion (brief)

- **Horizontal:** L1, L2 and L6 apply to every sport and rung. L5 applies to all player entities. ADJ is tested on NBA and NHL props and NCAAB lines only; NFL, NCAAF and MLB need their own forward legs.
- **Vertical:** feed freshness (data) → mid at submit (calibration) → ρ, SAFE, ADJ (selection) → posted M and eff (RFQ) → submit-quote anchor gate (placement) → steam-class misses (audit).
- **Mirror:** large moves are information and pass through; small moves are partly noise and revert. The 1–2.5c "steam" legs are the ones where the mid most over-reacts.
- **Second-order:** if Kalshi makers start anchoring to the sharp books faster, small-move reversion shrinks and ADJ's λ walks toward 0. The walk-forward λ (0.89–1.35 after the five burn-in dates) is the monitor.
- **Automation (zero Grok):** run the prototype against every 15-minute prewarm refresh, append rows to a shadow JSONL, and alert when any sport's `odds_cache` file is more than 30 minutes older than the pool.

---

## 10. Limits

- Every number comes from inline jq. The prototype is unexecuted.
- **The tracker has no `*PROT`, no NFL, NCAAF or MLB, and no non-NCAAB game lines.** The ρ-band evidence is NCAAB lines and standard NBA/NHL props, neither of which is live-eligible. Live-eligible classes inherit the rules.
- The S5 replay uses the CLA-809 T6 caps (4 per game) rather than the live 3 per game, and there is no anchor slot.
- ADJ is scored on 9–15 walk-forward dates, and all-hit outcomes are too rare to test directly.
- S8 covers six dates (Dec 21–26) and NBA props only.
- The sharp feed is the Odds API opening line as CLA-684 processed it. No intraday 5-minute sharp series is in the jq-readable extracts, so "sharp steam" here means Kalshi steam plus a fixed sharp anchor.
- Injury labels exist only for NBA in the tracker, and the injury snapshots stopped on Dec 27 16:45 (CLA-808).
