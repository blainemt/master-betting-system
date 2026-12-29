# CLA-677: Follow-through on CLA-644, Live and Sharp-Market Integration of "5. Status at 5:23 PM PT"

**Author:** Claude Architect, Worker 2 · **Written:** Mon Dec 28 2026, 07:01–07:25 PT · **Status:** research, spec and shadow only.

**Guardrails.** No SQLite database was opened: not `master.db`, `pm.db`, `snapshots.db` or `odds_hist.db`, and no `-wal`/`-shm` file. I placed no order, sent or accepted no RFQ, edited no production code, touched no daemon, and made no commit or push. The **research-only hold of Dec 27, 12:36 PM PT** applies. Nothing here goes into a live Kalshi ticket or a Dabble slip until Blaine has seen it and said yes.

**Holdout.** Every graded leg comes from a game dated Dec 26, 2026 or earlier. No result for a Dec 27+ game was opened.

**Runner.** `python3` needs approval in this runner. Every number comes from inline one-line `jq` programs run over extracts already on disk. `CLA-677_scripts/cla677_phase_live_gate_v2.py` is an **unexecuted** prototype; it includes a 6-assertion `--selftest`. The program bodies and the values to reproduce are in `CLA-677_scripts/README.md`.

**Evidence tags.** **[M]** measured in this run · **[R]** taken from a named repo report · **[S]** spec or proposal.

---

## 0. Bottom line

1. **CLA-644's numbers reproduce exactly on its own panel, but its headline does not hold on the wider one.**
   - On `j644`, NBA in-game legs went 0.845 against an average ask of 0.902 (155 legs, z −2.68). At 90–96¢ they went 0.840 against 0.925 (z −2.98) [M]. That panel has only 16 games and 5 dates, and Dec 23 supplies 91 of the 155 legs.
   - On the larger CLA-650 ticket panel (436 unique in-game legs across NBA, NFL and NHL, 42 games, 9 dates), the shortfall is **−3.3 pp, not −5.7**: 0.858 against 0.891, z −2.15 [M].
   - In-game hit rate **does rise with the ask**: 0.765, 0.871, 0.874 and 0.909 in the 80/85/90/96¢ bands. So "about 85% whatever the ask" overstates the case. The ask is compressed, not uninformative.
2. **The in-game shortfall is broad and consistent, but no single cell is strong.**
   - It appears in every leg family: −2.7 to −4.6 pp across booster NOs, prop NO ceilings, `*PROT` floors under 96¢ and unprotected YES props [M].
   - It appears in all three sports: NBA −3.5, NFL −3.1, NHL −2.1.
   - Leave-one-date-out z runs from −1.37 (dropping Dec 23) to −2.48.
   - Pregame legs in the same files are calibrated (NBA 0.887 against 0.892, 2,349 legs).
   - No in-game `*PROT` 96¢+ leg was ever placed. That class went 45 of 45 pregame.
3. **CLA-644's L1 rule `min(ask − 0.05, 0.85)` should be replaced by plain `ask − 0.05`.** I ran a walk-forward test (7 test dates, 360 legs, 27 games) [M]:

   | Arm | ΔBrier (improvement) | t |
   |---|---|---|
   | `ask − 0.05` | +0.0021 | 1.18 (best arm) |
   | CLA-644 L1, with the 0.85 cap | +0.0016 | 0.76 |
   | Walk-forward haircut | +0.0007 | 0.97 |
   | Constant in-game hit rate | Brier 0.1352, worse than the ask's 0.1339 | — |

   **The 0.85 cap throws away real resolution.** None of these arms is close to t 3.0.
4. **The process gap CLA-644 found is still open, and it is wider than CLA-644 described** [M, code read at 07:05 PT]:
   - `fast_parlay_placer.py` (1,116 lines) has no phase check in `standing_rule_problems` (lines 342–383).
   - It does read the pool's `phase` in `count_live_games` (514–525), and uses it to switch **on** late-slate mode when 1 to 5 games are live (`LATE_SLATE_MAX_LIVE_GAMES = 5`, caps of 12–26 legs; lines 78–80 and 923–926). The placer treats in-play games as a reason to build bigger tickets, not as a block.
   - `prewarm_pool.py` sets `phase` at **pool build time** (1160–1172), ranks live legs by the live ask (1041–1049), and falls back to the Kalshi start clock, which runs 3 h late (CLA-649).
   - CLA-673 measured the result: 58 in-game legs passed a pregame gate at build time, and 42 still passed after a submit-time recompute on the pool clock [R].
   - Across the 45 placed tickets that contained in-game legs, those legs averaged **18.8 per ticket (39% of legs)** [M].
5. **Dollar impact [M→S].** One in-game leg multiplies expected return by about 0.858 / 0.891 = 0.963, or 0.948 in the 90–96¢ band. A pregame NBA leg multiplies it by 0.994. On a $5 ticket:
   - one in-game leg costs about **$0.19**;
   - five cost about **$0.86**;
   - the observed average of 19 costs about **$2.56**, roughly half the ticket's expected return.
6. **Steam, sharp books and injury news add no in-game edge here.**
   - The live "chase" split (live ask minus pregame mid) is non-monotone and null (86 legs, 13 games) [M].
   - In-play book quotes are not stamped in the pool: `prob_stale_pregame` is set, and `sharp_age_min` is the cache age (CLA-635) [R]. So an in-game sharp veto is **NOT_EVALUATED**, never PASS.
   - Injury news stays a 20-minute hold (CLA-114) [R].
7. **Recommendation [S], 0 promotions.** Keep the CLA-644 integration principle: status, steam, news and game state are timestamped holds and blocks, not boosters. Change the mechanics:
   - **L0′:** recompute phase at T_submit from a trusted clock (the Odds API commence time, else the ESPN scoreboard). Fail closed on the Kalshi fallback clock. Require at least 2 minutes to start on pregame tickets.
   - **Late slate:** late-slate mode should source only from games that have not started.
   - **L1′:** on a ticket Blaine explicitly asks to be live, price in-game legs at `ask − 0.05` in shadow.
   - **D1–D12:** fix the 12 prototype defects listed in §6.

---

## 1. What CLA-644 claimed and what this follow-through tests

CLA-644 put the GB-145 queue-status heading in live and sharp terms. Its result: evidence status (U0/T1/E30) does not change what steam, quote age, book shape or news say about a leg, and **in-game legs miss whatever their status**. It proposed:
- **L0**, a phase gate;
- **L1**, a live price `min(ask − 0.05, 0.85)`;
- **S0/S1**, status freshness and untested-class rules;
- **Q1–Q3, N1, X1**, re-quote, book-shape, injury and sharp holds or vetoes;
- **K1**, closing the steam × status question.

It also shipped an unexecuted prototype (`cla644_status_live_gate.py`).

This follow-through asks five questions:

| # | Question | Section |
|---|---|---|
| F1 | Do CLA-644's in-game numbers reproduce, and do they hold on a wider, independently built panel? | §3.1–3.3 |
| F2 | Is L1 the right live price under walk-forward? | §3.4 |
| F3 | What does the in-game problem cost at the ticket level, in dollars? | §3.5 |
| F4 | Does any live, steam or sharp signal separate in-game winners from losers? | §3.6 |
| F5 | Is the code gap still open, and does the proposed gate's clock actually work? | §3.7, §6 |

The status × steam result (K1, closed) was not re-opened. CLA-644's walk-forward on it was clean and in agreement with CLA-635.

## 2. Data and definitions

| Source | Rows | Use |
|---|---|---|
| `CLA-644_scripts/j644.jsonl` | 7,272 placed legs. 4,334 have a CLA-182 placement stamp (`hz` = minutes to tip; negative = in-game) | Reproduce CLA-644; live ask against the last pregame mid `lm` |
| `CLA-650_scripts/j650.jsonl` | 10,953 ticket-leg rows on 277 tickets, games Dec 3–26. `lead` = minutes from ticket placement to start; `a` ask; `p2` the CLA-650 anchor | Wider in-game panel; ticket-level effects |

- **Unique contract.** In j650, I kept the earliest placement per `ticker+side`. Band 0.80 ≤ a ≤ 0.99. **NCAAB excluded** (banned from live tickets; its `p2` is also degenerate in-game, with a mean of 0.598).
- **In-game.** `lead ≤ 0` (j650) or `hz < 0` (j644).
- **Clock agreement [M].** 2,747 legs appear in both panels, and their phase labels agree on 2,691. The other 56 are pregame by the j644 stamp and in-game by j650. The disagreement only runs that way, which fits a placement-time difference between ticket copies. Median absolute difference: 0 minutes. Six legs differ by more than 60 minutes.
- **Statistics.** Residual `r = y − a`. Game-clustered SE. Walk-forward fits use strictly earlier dates only.

## 3. Results

### 3.1 CLA-644 reproduces on j644 [M]

| Cut | n | Games | Dates | Hit | Ask | pp | z |
|---|---|---|---|---|---|---|---|
| Pregame (non-NCAAB) | 1,939 | 119 | 11 | 0.888 | 0.888 | −0.1 | −0.08 |
| In-game, all (NBA) | 155 | 16 | 5 | 0.845 | 0.902 | −5.7 | −2.68 |
| In-game 80–85¢ | 19 | 8 | 4 | 0.895 | 0.824 | +7.1 | 1.44 |
| In-game 85–90¢ | 41 | 15 | 4 | 0.829 | 0.872 | −4.3 | −0.67 |
| In-game 90–96¢ | 81 | 15 | 4 | 0.840 | 0.925 | −8.6 | −2.98 |
| In-game 96–99¢ | 14 | 8 | 4 | 0.857 | 0.964 | −10.6 | −1.06 |
| 0–20 min after tip | 64 | 7 | 2 | 0.859 | 0.910 | −5.0 | −2.72 |
| 20–60 min | 63 | 6 | 3 | 0.825 | 0.898 | −7.3 | −1.40 |
| 60–120 min | 28 | 9 | 3 | 0.857 | 0.895 | −3.8 | −0.74 |

By date: Dec 23 has 91 legs at −5.1, Dec 18 has 25 legs at −13.7, Dec 22 has 34 legs from one game at −1.2, and Dec 16/17 have 5 legs. Every CLA-644 value matches. **The concentration is the issue:** two dates carry 75% of the panel.

### 3.2 The wider panel (j650): smaller shortfall, same sign everywhere [M]

| Sport | In-game n | Games | Dates | Hit | Ask | pp vs ask (z) | Pregame n | Pregame pp vs ask (z) |
|---|---|---|---|---|---|---|---|---|
| NBA | 352 | 27 | 8 | 0.858 | 0.893 | −3.5 (−1.99) | 2,349 | −0.5 (−0.58) |
| NFL | 40 | 3 | 3 | 0.850 | 0.881 | −3.1 (−1.54) | 107 | −1.4 (−0.35) |
| NHL | 44 | 12 | 2 | 0.864 | 0.884 | −2.1 (−0.37) | 521 | +0.8 (0.44) |
| **Non-NCAAB** | **436** | **42** | **9** | **0.858** | **0.891** | **−3.3 (−2.15)** | — | — |

| In-game band | n | Games | Hit | Ask | pp | z |
|---|---|---|---|---|---|---|
| 80–85¢ | 68 | 17 | 0.765 | 0.827 | −6.3 | −1.55 |
| 85–90¢ | 163 | 33 | 0.871 | 0.872 | −0.1 | −0.05 |
| 90–96¢ | 183 | 32 | 0.874 | 0.922 | −4.8 | −2.31 |
| 96–99¢ | 22 | 14 | 0.909 | 0.963 | −5.4 | −0.84 |

- **Hit rate rises with the ask**, from 0.765 to 0.909 across the bands, but at roughly 0.9 of the ask's slope, and with a level gap of 3–5 pp at 90¢+. That is a compressed, overconfident price, not a flat 85%.
- **Minutes since tip:** 0–20 min −3.7 (160 legs), 20–60 −4.5 (137), 60–120 −1.2 (111), 120+ −3.2 (28). There is no clean decay, so a minutes-since-tip exemption has no support. (CLA-641 found −10 pp in the first 20 minutes on a ticket-leg basis [R]. With unique contracts here it is −3.7.)
- **Leave one date out:** z −2.48 (drop Dec 10), −2.27, −2.22, −2.20, −1.97, −1.93, −1.91, −1.77 (drop Dec 18), −1.37 (drop Dec 23). The sign holds whichever date is dropped. The size depends on Dec 23 (190 legs, −4.4).
- **By date:** Dec 8 +3.2, Dec 10 +2.7, Dec 16 −1.6, Dec 17 +11 (4 legs), Dec 18 −13.7, Dec 21 −5.4, Dec 22 −3.1, Dec 23 −4.4, Dec 25 −8.8. That is 6 of 9 dates negative, and all of the last 6 dates negative except Dec 17.

### 3.3 By leg family: in-game against pregame [M]

| Family | In-game n (games) | In-game pp (z) | Pregame n (games) | Pregame pp (z) |
|---|---|---|---|---|
| `*PROT` floor YES ≥ 96¢ | **0** | — | 45 (21) | +2.6 (45/45) |
| `*PROT` floor YES < 96¢ | 50 (6) | −4.6 (−1.49) | 414 (31) | −5.6 (−2.39) |
| Booster NO (tail total, alt spread) | 61 (21) | −2.7 (−0.87) | 171 (57) | +1.7 (0.55) |
| Prop NO ceiling | 188 (24) | −3.5 (−1.54) | 1,829 (131) | +1.0 (1.17) |
| Unprotected YES prop | 96 (23) | −2.8 (−0.93) | 465 (59) | −1.7 (−1.03) |
| Other (ML, total-floor YES, spread YES) | 41 (13) | −2.8 (−0.34) | 53 (37) | +0.7 (0.14) |

- **The in-game penalty is a uniform 3–5 pp level shift.** It is not a family effect, so no family is safe to take in-game.
- **Booster NOs** turn from +1.7 pregame to −2.7 in-game. Pregame, they are close to free payout; in-game, they are not. This matters most for tail-total boosters, whose whole case is "near-certain".
- `*PROT` under 96¢ fails in both phases, as already known (CLA-296/452). The in-game result adds nothing to that rule.
- Two classes the placer's standing rules now block, NO ceilings and unprotected YES props, appear here because the panel covers tickets placed before those rules existed.

### 3.4 Walk-forward test of the live price (L1) [M]

The test dates are every date after the first two (Dec 16–25: 7 dates, 360 legs, 27 games). Parameters come from strictly earlier in-game legs. ΔBrier is relative to the ask; positive means better.

| Arm | Definition | Mean p | ΔBrier | t |
|---|---|---|---|---|
| p1 | `ask − 0.05` | 0.838 | **+0.00209** | **1.18** |
| p2x (CLA-644 L1) | `min(ask − 0.05, 0.85)` | 0.826 | +0.00161 | 0.76 |
| p3 | `ask − h`, with h = Σ(a − y) / (n + 20) on earlier dates | 0.877 | +0.00065 | 0.97 |
| p4 | `0.5·ask + 0.5·H`, with H the shrunk earlier in-game hit rate | 0.883 | +0.00001 | 0.01 |
| p5 | `min(ask, H + 0.03)` | 0.877 | +0.00059 | 1.07 |

Test-leg hit rate: 0.842. Brier: 0.1339 at the ask, **0.1319 at p1**, 0.1352 at the constant H.

**Calibration of p1 on the test legs:**

| Band | n | Hit | Ask | p1 |
|---|---|---|---|---|
| 80–85¢ | 68 | 0.765 | 0.827 | 0.777 |
| 85–90¢ | 135 | 0.859 | 0.871 | 0.821 (3.8 pp under) |
| 90–96¢ | 140 | 0.857 | 0.923 | 0.873 |
| 96–99¢ | 17 | 0.882 | 0.963 | 0.913 |

p1 helps in every sport: NBA ΔBrier +0.0023 (293 legs), NFL +0.0006 (40), NHL +0.0016 (27).

- **A constant probability loses to the ask**, so the in-game ask keeps real ranking information. CLA-644's 0.85 cap removes some of it, which is why p2x trails p1.
- p1 is the best arm, but its t of 1.18 is far from 3.0. At this effect size (ΔBrier ≈ 0.002, SE ≈ 0.0018 at 360 legs), t = 3 needs about (3 / 1.18)² × 360 ≈ **2,300 in-game legs**. December produced 436. **L1′ is a conservative display price for live tickets, not something to promote**, and it does not change which legs are placed.
- CLA-640 and CLA-644 disagreed on whether the pregame mid is a better in-game anchor [R]. On j644's 86 non-NCAAB in-game legs that have `lm`, the ask overstated the hit rate by 4.8 pp and the pregame mid understated it by 1.8 pp. The sample is too small to settle, and an anchor that ignores live game state cannot be right in general. Keep p1.

### 3.5 Ticket-level cost: combo multiplier efficiency [M→S]

- **Exposure.** 45 of the 277 graded tickets contained in-game legs. They averaged 18.8 in-game legs each, 39% of their legs. In-game legs appeared on every in-game date from Dec 8 to Dec 25. Tags include explicit live waves (`D16_LIVE_*`, `D17_LIVE40_*`, `D23L_*`) and generic waves (`D18_80P_*`, `D21_ALL85_*`, `D22_TODAY_*`). So in-game legs reached tickets that were not labelled live.
- **Outcomes.** Every group won 0 tickets. Their expected wins at the ask were 2.19 (60 tickets with no in-game legs), 0.01 (2 tickets with 2–3) and 0.14 (28 tickets with 4+). At ticket level the test is uninformative, so the cost has to be stated per leg.
- **Per-leg multiplier on expected return** (hit / ask):

  | Leg type | Multiplier |
  |---|---|
  | In-game, all bands | 0.963 |
  | In-game, 90–96¢ | 0.948 |
  | Pregame NBA | 0.994 |
  | Pregame booster NO | 1.020 |

- **Cost on a $5 ticket:**

  | In-game legs on the ticket | Expected return lost |
  |---|---|
  | 1 | 5 × (1 − 0.963) ≈ **$0.19** |
  | 5 | 5 × (1 − 0.963⁵) ≈ **$0.86** |
  | 19 (the observed average) | 5 × (1 − 0.963¹⁹) ≈ **$2.56** |

  The same 19 legs placed pregame would cost about 5 × (1 − 0.994¹⁹) ≈ $0.54.
- **Why it compounds.** The multiplier the combo pays is set from the asks. A level overstatement of 3–5 pp per leg therefore compounds against us one-for-one. This is the most expensive leak named in any of the CLA-644 follow-throughs.

### 3.6 Live "chase", steam and sharp signals inside in-game legs [M, R]

On j644, I bucketed the 86 non-NCAAB in-game legs that have a last pregame mid by `a − lm`:

| Bucket | n | Games | Hit | Ask | pp vs ask | pp vs `lm` |
|---|---|---|---|---|---|---|
| Ask fell (< 0) | 10 | 7 | 0.800 | 0.875 | −7.5 | −12.1 |
| 0–5¢ | 31 | 11 | 0.774 | 0.906 | −13.2 (z −2.26) | −10.6 |
| 5–10¢ | 20 | 10 | 1.000 | 0.928 | +7.2 | +14.2 |
| 10¢+ | 25 | 9 | 0.880 | 0.909 | −2.9 | +12.9 |

The pattern is non-monotone and comes from 13 games. **No chase or fade gate.** This agrees with CLA-640, where the live-ask chase hit at about the pregame mid [R].

- **Sharp books in play.** The pool marks `model_p` and `sharp_p` as `prob_stale_pregame` once a game is live (`prewarm_pool.py:1167–1171`). `sharp_age_min` is the cache-file age, not a bookmaker stamp (CLA-635) [R]. No placed in-game leg carries an in-play book quote, so **an in-game sharp veto cannot be evaluated from today's data**. It must report `NOT_EVALUATED` (CLA-650's blind-gate rule) [R].
- **Steam pregame.** Status × steam is closed (CLA-644 K1). Kalshi steam is absorbed by the current mid (CLA-635); DraftKings steam passes through one-for-one (CLA-113) [R]. None of these is a booster.
- **Injury news.** ESPN labels are the only news source on disk. Kalshi lags ESPN by 10–20 minutes (CLA-114), and news is priced by the next quote (CLA-635/653) [R]. The ESPN play-by-play carries no in-game injury text (CLA-033) [R], so in-game news cannot be tested. N1 stays a hold.

### 3.7 Code state: why the leak happens [M, code read 07:05 PT]

| File:lines | What it does | Effect |
|---|---|---|
| `prewarm_pool.py:1160–1166` | `phase = live if commence ≤ now` with `now` = **pool build time**; falls back to `kalshi_occurrence_datetime(unreliable)` with no recompute | A leg that starts between build and submit is labelled pregame. Kalshi-clock games run 3 h late (CLA-649) [R] |
| `prewarm_pool.py:1041–1049` | `leg_rank_p` returns the **live ask** for `phase == "live"` | In-game legs rank at their overstated price (§3.2) |
| `fast_parlay_placer.py:342–383` | `standing_rule_problems`: sport, PROT, NO rules, price, spread; **no phase or start check** | Nothing blocks an in-game leg |
| `fast_parlay_placer.py:514–525, 923–926, 78–80` | `count_live_games` reads pool `phase`; 1–5 live games turn **on** late-slate caps (12–26 legs) | In-play games trigger bigger tickets |
| CLA-673 P1 [R] | Leak at build: 58 legs in 16 games; at +15 min: 146 legs in 31 games; after a pool-clock recompute: 42 legs in 11 games | A recompute on the pool clock alone is not enough. The clock source must be trusted |

Both files had the same line counts (1,116 and 1,290) as when CLA-644 read them at 06:18 PT, so nothing has changed in between.

## 4. How the topic combines with Odds API steam, injury news and live state [S]

**The principle, kept from CLA-644:** every live or sharp input is a timestamped state that can hold, block or trigger a re-quote, and only the current Kalshi quote prices a leg. This follow-through adds three things: a **trusted clock**, a **submit-time recompute**, and an explicit **ticket mode**.

### 4.1 Timeline per ticket

| Time | Action | Source and staleness check |
|---|---|---|
| T_build (pool) | Screen only. `phase` and `rank_p` are informational | Pool `start_source` recorded. Kalshi fallback flagged `untrusted` |
| T_submit − 5 min | Re-fetch the Kalshi side quotes for every candidate leg | Quote age ≤ 90 min pregame (Q1); bid ≥ 0.30 (Q2); width ≤ 5¢ (Q3) |
| T_submit − 5 min | Re-read the Odds API events list (no credit cost per the repo notes) and recompute `mins_to_start` for every leg | Trusted clock: `odds_api_commence`, else the ESPN scoreboard; else **block** |
| T_submit − 5 min | Bookmaker `last_update` for any `sharp_p` used in X1 | ≤ 30 min pregame. `last_update` is a poll stamp (CLA-182 note), so it is an upper bound on freshness |
| T_submit − 5 min | ESPN injury label diff against the last read | Hold 20 min after any change on the player or a top-3 teammate (N1) |
| T_submit | Pregame ticket: every leg has `mins_to_start ≥ 2`, else block (L0′). Re-quote the combo after each addition | — |
| T_submit (live ticket, only on Blaine's explicit request) | In-game legs priced at `ask − 0.05` (L1′). Kalshi quote ≤ 2 min old. In-play book quote ≤ 2 min old, else X1 = NOT_EVALUATED | — |
| T+1 day | Post-mortem by phase × family × band against `p_shadow` | Grading join `ticker:side` |

**Odds API 5M budget arithmetic** [S; prices from `research/FREE_ODDS_SOURCES.md:225–243`, not verified live]:
- Each call costs markets × regions. Props come from the per-event endpoint at about one-minute update cadence.
- Pregame props: a 10-game NBA slate polled every 2 minutes for the last 3 hours, at 6 markets × 1 bookmaker group, costs 90 × 10 × 6 ≈ 5,400 credits.
- In-play polling for one live ticket's games at 1-minute cadence for 3 hours costs about 10,800 credits.
- The 5M plan's roughly 165,000 credits a day covers both many times over, so the budget does not constrain the staleness thresholds above.

### 4.2 By leg family

| Family | Timing | Staleness | Gate | Boost |
|---|---|---|---|---|
| **Protected star floors (`*PROT` YES)** | Pregame only. NBA ≥ 30 min before tip after the injury report; NFL after inactives | Trusted clock; quote ≤ 90 min; ESPN label stable 20 min | Block under 96¢. Block if in-game: no in-game 96¢+ `*PROT` has ever been placed, so there is no evidence it would hold, and the in-game < 96¢ class ran −4.6 pp | None |
| **Right-tail breakouts** (`*PROT` YES above the median rung) | Pregame only | Same | Same as floors. If the safer rung is at its exposure cap, **switch players**, never a tighter rung | None |
| **Independent extreme tail-total / spread NO boosters** | Pregame; NHL after goalie confirmation (~2:30 PM PT) | Trusted clock (pool `start_utc` +3 h trap); quote ≤ 90 min | Block in-game: pregame ×1.020, in-game ×0.97 (−2.7 pp). One per game; independent of other games on the ticket | None. They are payout levers |
| **Dabble 16-leg slips** | Finalise after the NHL goalie and injury reports. Blaine places them | Recompute every leg's start at finalisation | Any leg whose game has started, or that has an untrusted clock, is replaced by the next pregame leg from a **different player**, so the slip stays at exactly 16 | None |
| **Combo multiplier efficiency** | Re-quote after each addition | Best-maker check per quote (GB-145 §3.3) | In-game legs off pregame tickets; late-slate mode sources only from unstarted games | Pregame independent legs are close to free (×0.99–1.02) |
| **Pre-bet audit** | Immutable snapshot at T_submit | Record `clock_source`, `mins_to_start` at submit, `phase_pool`, quote, book and ESPN stamps | Audit **fails** if any leg on a pregame ticket has `phase != "pregame"` at submit or an untrusted clock | — |
| **Post-mortem** | Next morning | — | Report the in-game share per ticket, hit against `p_shadow`, and `pool_phase_stale` counts | — |

## 5. Rules, features and thresholds (v2) [S]

| ID | Rule | Feature (exact) | Threshold | Change vs CLA-644 | Evidence |
|---|---|---|---|---|---|
| **L0′** | Pregame ticket: block an in-game or unknown-clock leg | `mins_to_start = (start_trusted − T_submit)/60`; `start_trusted` = Odds API `commence_time` when `start_source == "odds_api_commence"`, else ESPN scoreboard start, else none → block | `mins_to_start < 2` → block | Was "pool `phase`"; now a submit-time recompute that fails closed | §3.2 z −2.15; §3.7; CLA-673 [R] |
| **L0-LS** | Late-slate mode counts and sources only unstarted games | `count_live_games` on recomputed phase; pool filtered to `phase == "pregame"` | — | New | §3.5 |
| **L1′** | Live ticket only: `p = ask − 0.05` | Live side ask | h = 0.05; no cap | Cap 0.85 dropped | §3.4 walk-forward t 1.18 against 0.76 |
| **LQ** | Live ticket: hold if the Kalshi quote is > 2 min old | `quote_age_min` | 2 | New | CLA-651 final-minute premium [R]; process control |
| S0/S1 | Status freshness and untested class | `status_age_min`, `n_own` | 30 min; U0 with no verdict → no stake | Unchanged; process control | CLA-644/459 [R] |
| Q1 | Pregame re-quote | `quote_age_min` | 90 | Unchanged | CLA-607/629 [R] |
| Q2 | One-sided book | `side_bid` | < 0.30 → block | Unchanged | CLA-637 [R] |
| Q3 | Wide or incomplete book | `spread`, `side_bid` | > 0.05, **or missing** → hold | Missing fields now hold (was treated as tight) | §6 D3/D4 |
| N1 | Injury lag hold | `injury_changed_min` | < 20 → hold; missing → NOT_EVALUATED | Explicit blind state | CLA-114/650 [R] |
| X1′ | Sharp veto | `sharp_p`, bookmaker `last_update` | `sharp_p < ask − 0.04` and stamp ≤ 30 min pregame (≤ 2 min in-game, and never on a `prob_stale_pregame` value) | In-game branch added; blind → NOT_EVALUATED | CLA-635/650 [R] |
| K1 | Steam × status | `hm − fm` | Closed; record only | Unchanged | CLA-644 walk-forward [R] |
| — | Live chase or fade | `a − lm` | **None** | New null | §3.6 |

Pseudocode, matching `CLA-677_scripts/cla677_phase_live_gate_v2.py`:

```
T_submit = given, else now + 15 min                     # CLA-673 build-to-submit lag
for leg in pool:
    family = prot_floor_yes | booster_no | moneyline | game_line_yes | prop_no_ceiling | std_prop_yes
    block if sport not core, NCAAB, std_prop_yes, game_line_yes, prop_no_ceiling, PROT YES < 0.96, ask missing
    hold  if bid or width missing; block if bid < 0.30; hold if width > 0.05
    start = commence if start_source == odds_api_commence else espn_start else None
    phase = unknown if start is None else (pregame if start - T_submit >= 2 min else live)
    block if phase == unknown
    block if phase == live and ticket_mode == pregame
    flag pool_phase_stale if pool.phase != phase
    p = mid if tight two-sided book else ask
    if phase == live: p = ask - 0.05
    hold if quote age unknown, > 90 min pregame, or > 2 min live
    N1: hold if injury changed < 20 min; NOT_EVALUATED if unknown
    X1: block if stamped sharp_p < ask - 0.04 (stamp <= 30 min pregame, <= 2 min live); else NOT_EVALUATED/PASS
    record steam bucket (no effect)
    emit shadow row
```

## 6. Desk-check of CLA-644's unexecuted prototype [M by reading]

`CLA-644_scripts/cla644_status_live_gate.py` (184 lines) was read in full. Defects:

| ID | Line | Defect | Consequence | v2 fix |
|---|---|---|---|---|
| **D1** | 95 | `phase = leg.get("phase") or (...)` trusts the pool's build-time phase first | Reproduces the CLA-673 leak: games that start between build and submit pass | Recompute at T_submit; pool phase only flagged |
| **D2** | 94 | Start taken from `start_utc` whatever `start_source` says | Kalshi fallback +3 h (CLA-649): in-game legs read as pregame | Trusted-clock list; otherwise block |
| **D3** | 87 | Missing ask becomes 0 | Band `lo`, `p_shadow` 0, no block | Block `ask_missing` |
| **D4** | 90 | Missing width becomes 0 and counts as tight | Mid used on an unknown book | Hold `book_incomplete_requote` |
| **D5** | 95 | No start time sets `phase = pregame` | Fails open; the report's own spec says "block as unknown" | Block `start_clock_untrusted` |
| **D6** | 121 | YES on spread/total (`game_line`) passes | Looser than the placer, which rejects it | Block `yes_on_spread_or_total_unsupported` |
| **D7** | 79/121 | Player NO ceilings pass | The placer blocks "player/non-team NO" | Block `player_no_ceiling_not_allowed` |
| **D8** | 136 | `pregame_ticket` defaults to True and there is no CLI mode | Every live leg is blocked even on a ticket Blaine asked to be live, so L1 never runs | `--ticket-mode pregame|live` |
| **D9** | 134 | 0.85 cap | Loses resolution (§3.4) | `ask − 0.05`, no cap |
| **D10** | 138 | Quote age checked only when `mins_to_start > 0` | Live legs are never re-quote-checked, though the in-game final-minute premium is real (CLA-651) | Live ≤ 2 min |
| **D11** | 171 | No status file sets `status_age = 1e9` | Every leg is held, so the shadow hold rate reads 100% | v2 drops S0 from the shadow; it stays in the status ledger |
| **D12** | 142–146 | `sharp_unstamped_ignored` is only a flag; the gates dict has no blind state | A blind veto is indistinguishable from PASS in the post-mortem (CLA-650) | `gates.X1/N1 ∈ {PASS, HOLD, BLOCK, NOT_EVALUATED}` |

v2 also takes `T_submit` as an input, defaulting to now + 15 min, so a pool scored minutes before submission is judged on the submit clock. The `--selftest` makes six assertions over five cases:
1. A pregame leg passes.
2. A leg starting 1 minute after submit is blocked, and it gets the `pool_phase_stale` flag (two assertions).
3. A Kalshi-clock leg is blocked.
4. A live leg on a live ticket passes and is priced at 0.92 from a 0.97 ask.
5. A missing bid holds the leg.

The missing-ask block (D3) has no selftest case. The selftest **has not been run**.

## 7. Shadow-output schema `cla677.phase_live_gate.v2` [S]

One JSONL row per pool leg per run:

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla677.phase_live_gate.v2` |
| `t_submit` | ISO UTC | Clock the gate was evaluated on |
| `ticket_mode` | str | `pregame` or `live` |
| `ticker`, `side`, `sport`, `series`, `family` | str | Leg identity (§5 families) |
| `phase` | str | `pregame`, `live` or `unknown`, recomputed at `t_submit` |
| `phase_pool` | str | The pool's build-time label (kept to measure staleness) |
| `clock_source` | str | `odds_api_commence`, `espn_scoreboard`, or the untrusted source name |
| `mins_to_start` | float | From the trusted clock at `t_submit` |
| `ask`, `bid`, `width`, `quote_age_min` | float | Kalshi side quote |
| `sharp_p`, `sharp_book_age_min`, `sharp_age_min_pool` | float | Stamped bookmaker age, alongside the pool's cache age (to expose the defect) |
| `injury_changed_min` | float | Minutes since the last ESPN label change |
| `kalshi_steam_2h` | float | Recorded only |
| `gates` | obj | `L0`, `N1`, `X1` states (`PASS`, `HOLD`, `BLOCK`, `NOT_EVALUATED`) |
| `p_shadow` | float | Tight mid, else ask; `ask − 0.05` if live |
| `action` | str | `pass`, `hold` or `block` |
| `flags` | list | Every rule that fired, including `pool_phase_stale:<a>-><b>` |

**Post-mortem join:** `ticker:side` → `y`. Report:
- hit, mean `p_shadow` and Brier by phase × family × band;
- the in-game legs per placed ticket;
- the count of `pool_phase_stale` and `start_clock_untrusted` flags per run.

## 8. Promotion criteria [S]

Nothing goes live without Blaine's sign-off. Every rule below is counted in the ledger (about 85 looks here), and the Dec 27+ holdout stays sealed until Blaine releases it.

| Rule | Promote when |
|---|---|
| **L0′ + L0-LS** | A process control, so it needs **Blaine's yes, not a t-stat**. The evidence is a consistent negative sign: 6 of 9 dates, every family, every sport, and leave-one-date-out z from −1.4 to −2.5. Forward check after approval: `pool_phase_stale` and `start_clock_untrusted` flags never reach a placed pregame ticket (audit = 0), and in-game share on pregame tickets = 0 |
| **L1′** | Forward walk-forward ΔBrier > 0 with t ≥ 3.0 (game-clustered) and calibration within 2 pp in the 85–90, 90–96 and 96–99¢ bands. At December's in-game volume this needs about 2,300 legs, so expect it to stay a shadow display price for live tickets |
| LQ, Q1–Q3, N1, X1′ | Holds and vetoes already backed by cited reports. Shadow-log hold rates and the realised hit of held against passed legs. Never promote as boosters. X1′ in-game needs an in-play bookmaker stamp before it can be evaluated at all |
| K1, live chase | Closed. Reopen only if a new slope survives walk-forward with t ≥ 3.0 outside NCAAB |

## 9. Limitations

- **Small in-game sample.** The in-game evidence is still thin once clustered: 42 games and 9 dates, and Dec 23 supplies 44% of the legs. NHL has 44 in-game legs from 12 games, and NFL 40 from 3.
- **Old tickets in the panel.** j650 includes tickets placed before the current standing rules (NO ceilings, unprotected YES), so its family mix is not today's. The family split shows the penalty is the same in every family.
- **Ticket placement time.** j650's `lead` is measured at ticket placement, from the CLA-650 clock. It agrees with the CLA-182 stamps on 98% of shared legs. The 56 disagreements all put the leg in-game in j650, which may slightly overstate j650's in-game count.
- **Asks may be proxies.** Asks on backfilled tickets may be fill-price proxies (CLA-577) [R].
- **Unexecuted prototype.** v2 has not been run, and its selftest has not been executed.
- **Code line numbers** refer to `fast_parlay_placer.py` (1,116 lines) and `prewarm_pool.py` (1,290 lines) as read at 07:05 PT on Dec 28.

## 10. Looks ledger

| Pass | Looks | Largest abs. z |
|---|---|---|
| P1 | 15 | 2.98 |
| P2 | 8 | 1.99 |
| P3 | 30 | 2.48 |
| P4 | 5 | 1.18 |
| P5 | 3 | — |
| P6 | 1 | — |
| P7 | 5 | 2.26 |
| P8 | 11 | 2.39 |
| P9 | 7 | — |

The total is about **85 looks**, so the two-sided Bonferroni line at α 0.05 is |z| ≈ 3.4. **No betting signal clears it.** The largest, 2.98, is CLA-644's own 90–96¢ cell, re-measured here. The recommended changes rest on process logic (block what we cannot price) and on a negative sign that is consistent across sports, families and dates. They do not rest on a new edge claim. Per-pass notes are in `CLA-677_scripts/multiple_testing_ledger.jsonl`.
