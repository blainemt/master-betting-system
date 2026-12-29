# CLA-758: Cross-Sport Transfer — Follow-through on CLA-715 (G715 niche-repo live/sharp gate as a pre-bet audit), pass 2

**Run:** 2026-12-28, Claude Architect worker, from 09:22 AM PT. **Status:** research, shadow prototype and spec only. **0 promotions.** Nothing here changes live tickets, Dabble slips or model code.
**Builds on:** CLA-715, which replayed the G715 gate on 7,358 placed NBA, NHL and NCAAB ticket-legs as of the placement second (Dec 1–25). CLA-715 left NFL out (no tracker quote path), had no NCAAF or MLB legs, and never saw the Dec 26 slate. This pass does not repeat CLA-715's soft-signal tables. It adds:
1. the **sport-agnostic hard rules of G715 replayed on every placed leg by sport**, including NFL and NCAAF (9,790 ticket-legs, 5,031 unique legs, Dec 1–26);
2. a **forward check on Dec 26**, a slate the G715 replay never saw (396 unique legs);
3. **cross-sport tests of the niche-repo idea itself**: entry-time `model_p` against the ask in each sport, plus Dabble model against Dabble no-vig;
4. **new live-timing and same-game tests** by sport: placement lead time, and same-game miss dispersion;
5. a **within-ticket check** of the one timing lead (§3.5);
6. a **cross-sport layer** for the gate (`cla758.cross_sport_gate.v1`): a per-sport config, sport-specific shadow flags, and a per-sport analog and test plan for all 6 core sports.

**Code and outputs:** `research/claude_architect/reports/CLA-758_scripts/` (README has every program).
**Execution note:** all numbers come from inline `jq`. `cla758_cross_sport_gate.py` is an **unexecuted** Python layer over the CLA-715 port, because `python3` needs approval in this runner.
**Safety:** I opened no SQLite database, `-wal`/`-shm` file, parquet file or protected app, and made no network call. I sent no order or RFQ, edited no production file, touched no daemon and ran no state-changing git command.
**Holdout:** the extract keeps only slates up to Dec 26 *and* tickers with game date ≤ Dec 26. Disclosure: one exploratory count of `result` labels per sport, run over the whole ledger before I applied that filter, included Dec 27 rows as aggregate counts. No Dec 27+ row entered any table or test.

---

## Executive summary

1. **Verdict: the G715 hard blocks transfer to every sport with placed legs, and the niche-repo boost does not transfer anywhere.** In NBA, NHL and NCAAB, entry-time `model_p` has a worse Brier score than the ask. So does `min(model, ask)`. Walk-forward model offsets are worse too. NFL's `model_p` is the ask to within 0.1c, so it carries no independent information. The Dabble model loses to Dabble no-vig in both NBA and NHL. **`p_leg` stays the Kalshi mid in all 6 sports. Boost = 0.**
2. **Dec 26 forward check (unseen by the G715 replay).** Blocked legs hit 4.9 pp under the ask (218 unique legs, game z −2.97). `*PROT` YES under 96c hit 5.2 pp under (170 legs, 9 games, z −3.57). Rule-clean legs ran +1.3 pp over the ask (178 legs). `*PROT` YES at 96c+ went 42 for 42.
3. **`*PROT` YES under 96c is the worst rule-break in both sports where it occurs:**
   - NBA: −4.6 pp on 579 unique legs (35 games, z −2.47);
   - NFL: −16.9 pp on 60 legs, but from only 4 games (NE–KC alone went 9 for 20).

   At 96c+, `*PROT` YES went 85 for 85 across NBA and NFL.
4. **Blocked legs carry more than all the excess ticket misses.** Over 9,790 ticket-legs, misses ran 175 above the ask. Blocked legs account for +211 of that; rule-clean legs ran 36 *better* than the ask. By sport:

   | Sport | Excess misses: blocked legs | Excess misses: clean legs |
   |---|---:|---:|
   | NBA | +137 | −19 |
   | NCAAB (all blocked) | +34 | — |
   | NFL | +29 | −9 |
   | NHL | +13 | −7 |

5. **New cross-sport findings (shadow and audit prints only):**
   - **NFL YES floors are same-game script legs.** Same-game miss dispersion is 8.7× binomial for NFL `*PROT` YES floors, against 2.5× for NBA. A same-game `*PROT` floor count belongs in the ticket audit, as a print only.
   - **NHL legs placed under 30 minutes before puck drop** hit 12.7 pp under the ask (43 legs, but only 6 games, z −2.65). **It fails the within-ticket check**: on the same ticket, near-tip NHL legs ran +7.8 pp *better* than that ticket's earlier legs (12 tickets, SE 8.6). The gap measures which games were picked, not timing (the CLA-756 `lead_h` trap). The flag stays a diagnostic print only.
   - **Missing NHL injury feed:** every Dec 28 NHL prop row sits in `HOLD_INJURY_NOT_EVALUATED` (121 of 137), because the tracker has no NHL injury labels. NHL needs a goalie/injury source before G715 can PASS its props.
6. **Combo efficiency:** 1 of 177 complete tickets (mean 36.4 legs) won at settlement, against 6.5 expected from the ask product. Three more rows are marked "won" despite a missed leg; they are cash-outs (the known loss-autopsy ledger trap: `legs_all.jsonl` counts cash-outs as wins, reconfirmed). Ticket length still dominates: each ticket carried about 4.8 expected misses even at the ask.

---

## 1. Scope and standing rules

| Rule | How this pass applies it |
|---|---|
| Core 6 only | Panel = NBA, NHL, NCAAB, NFL, NCAAF placed legs. MLB has none (offseason), so its section is design plus test plan. Soccer, tennis and UFC appear nowhere. G715 rule 1 blocks any non-core sport. |
| Protected Picks always on; `*PROT` on every YES prop | `B_NOPROT` = YES prop without `*PROT`; `B_PROT96` = `*PROT` YES with ask < 0.96 (on the ask paid). Both are G715 BLOCK codes, measured in every sport. |
| No NCAAB on live tickets | `B_NCAAB` blocks every NCAAB leg. NCAAB appears only as research rows (the placer already excludes it: `research/live_snipe/fast_parlay_placer.py:70,354`). |
| Dabble exactly 16 | The Dabble test (§3.4) is a leg-level anchor test. The ticket audit keeps `dabble_16_ok` from CLA-715. |
| Capped safer rung: switch player | No test or rule here changes rung choice. The builder rule from CLA-715 §5 stands. |
| Hit probability and calibration first | Every table shows hit rate against the ask paid, with Brier score, sample size, games and dates. |
| Dollars | The ticket audit carries `stake_usd`. No sizing rule is proposed. |
| No look-ahead; chronological | Hard rules use entry-time fields only (`ask`, `side`, ticker, `lead_h` at placement). The only fitted arm (C1 offset) fits on strictly earlier dates. |

## 2. Panel

| Step | Source | Rows |
|---|---|---:|
| Graded placed ticket-legs, slates up to Dec 26, game date ≤ Dec 26, with ask | `research/loss_autopsy/legs_all.jsonl` (now 12,418 rows) | 9,790 |
| By sport (ticket-legs / unique legs / games / dates) | | NBA 6,217 / 3,309 / 110 / 15; NHL 1,875 / 816 / 69 / 12; NCAAB 1,173 / 634 / 184 / 10; NFL 509 / 261 / 6 / 4; NCAAF 16 / 11 / 5 / 2 |
| Rows with a placement lead time (`lead_h`) | | 7,258 (none on Dec 25–26) |
| Dec 26 slate (never seen by the G715 replay) | | 1,586 ticket-legs, 396 unique legs |

- **Copy inflation is the same in every sport.** A leg sits on 1.45 (NCAAF) to 2.30 (NHL) tickets on average, and on up to 15. Every leg-level z below is computed on unique legs (first copy by slate date), clustered by game (ticker event segment).
- NFL has 261 unique legs but only 6 games. Game-clustered z-scores with 4–6 clusters are not reliable, and jq prints nonsense values (|z| > 10³) where a cell has one game. I quote NFL effects as per-game counts.
- `lead_h` is hours from placement to scheduled start (negative = in play). Dec 25–26 rows have none, so in-play legs on those slates are not flagged ("untimed").

## 3. Results

### 3.1 Hard rules by sport (unique legs, Dec 1–26; `a1_rules_by_sport.json`)

| Sport | Cell | n | Games | Hit | Ask | vs ask | Game z | Brier (ask) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | all | 3,309 | 110 | 0.874 | 0.878 | −0.41 pp | −0.59 | 0.106 |
| NBA | **rule-clean** | 1,720 | 95 | 0.904 | 0.890 | **+1.39** | 1.65 | 0.083 |
| NBA | `*PROT` YES < 96c | 579 | 35 | 0.833 | 0.879 | **−4.62** | **−2.47** | 0.140 |
| NBA | `*PROT` YES ≥ 96c | 80 | 28 | 1.000 | 0.976 | +2.43 | — | 0.001 |
| NBA | YES prop without `*PROT` | 747 | 93 | 0.846 | 0.849 | −0.30 | −0.22 | 0.123 |
| NBA | in play at placement | 322 | 24 | 0.854 | 0.879 | −2.44 | −1.22 | 0.128 |
| NHL | all | 816 | 69 | 0.851 | 0.849 | +0.15 | 0.10 | 0.118 |
| NHL | **rule-clean** | 680 | 61 | 0.860 | 0.856 | +0.39 | 0.22 | 0.114 |
| NHL | YES prop without `*PROT` | 54 | 24 | 0.741 | 0.716 | +2.46 | 0.47 | 0.178 |
| NHL | in play at placement | 86 | 15 | 0.849 | 0.879 | −3.03 | −1.05 | 0.114 |
| NCAAB | all (all blocked) | 634 | 184 | 0.823 | 0.853 | **−2.96** | −1.50 | 0.138 |
| NCAAB | YES prop without `*PROT` | 319 | 135 | 0.793 | 0.832 | −3.87 | −1.11 | 0.162 |
| NFL | all | 261 | 6 | 0.839 | 0.862 | −2.31 | (6 games) | 0.128 |
| NFL | **rule-clean** | 128 | 5 | 0.922 | 0.889 | +3.27 | (5 games) | 0.071 |
| NFL | `*PROT` YES < 96c | 60 | 4 | **0.683** | 0.853 | **−16.9** | (4 games) | 0.234 |
| NFL | `*PROT` YES ≥ 96c | 5 | 2 | 1.000 | 0.980 | +2.0 | — | 0.000 |
| NFL | YES prop without `*PROT` | 36 | 5 | 0.861 | 0.820 | +4.14 | — | 0.119 |
| NFL | in play at placement | 47 | **1** | 0.681 | 0.817 | −13.6 | (1 game: NE–KC Dec 21) | 0.217 |
| NCAAF | all | 11 | 5 | 0.818 | 0.751 | +6.7 | — | 0.168 |

NFL `*PROT` YES < 96c by game: NE–KC Dec 21 9/20 (ask 0.83), LAR–SEA Dec 25 7/7, CIN–IND Dec 26 6/10, WAS–MIN Dec 26 19/23. The NFL effect is one bad script game plus one mediocre one. The sign matches NBA, but the 4-game sample cannot measure the size.

**Reading.**
- The `*PROT` < 96c and in-play blocks point the same way in every sport that has them.
- Rule-clean legs sit at or above the ask in NBA, NHL and NFL.
- YES-without-`*PROT` is not a hit-rate rule. Its residual is near zero or positive in NBA, NHL and NFL. It exists to buy protection, as CLA-715 found.
- NCAAB is the one sport whose whole book runs under the ask (−3.0 pp). That supports the live exclusion.

### 3.2 Dec 26 forward check (`b1_dec26_split.json`)

The G715 replay never saw this slate.

| Window | Cell | Unique legs | Games | Hit | Ask | vs ask | Game z |
|---|---|---:|---:|---:|---:|---:|---:|
| Dec 1–25 | rule-clean | 2,356 | 146 | 0.893 | 0.881 | +1.21 pp | 1.48 |
| Dec 1–25 | blocked | 2,280 | 326 | 0.831 | 0.855 | −2.47 | −2.37 |
| Dec 1–25 | `*PROT` YES < 96c | 469 | 30 | 0.815 | 0.875 | −6.00 | −2.26 |
| **Dec 26** | **rule-clean** | 178 | 21 | 0.899 | 0.886 | **+1.31** | 0.73 |
| **Dec 26** | **blocked** | 218 | 15 | 0.826 | 0.875 | **−4.89** | **−2.97** |
| **Dec 26** | `*PROT` YES < 96c | 170 | 9 | 0.829 | 0.881 | **−5.17** | **−3.57** |
| **Dec 26** | `*PROT` YES ≥ 96c | 42 | 9 | 1.000 | 0.978 | +2.21 | — |
| Dec 26 | YES prop without `*PROT` | 48 | 14 | 0.813 | 0.852 | −3.90 | −0.83 |

Dec 26 by sport:

| Sport | Cell | n | Games | Result |
|---|---|---:|---:|---|
| NBA | `*PROT` < 96c | 137 | 7 | −3.9 pp, z −3.73 |
| NBA | clean | 128 | 8 | +0.5 pp |
| NFL | `*PROT` < 96c | 33 | 2 | −10.3 pp |
| NFL | clean | 7 | 2 | −9.9 pp (6 of 7 hit) |
| NHL | clean | 42 | 10 | +5.6 pp |

On the first fresh slate, the split matches CLA-715 in direction and size. This is one date, so it is a replication, not a promotion.

### 3.3 Where the excess ticket misses sit, by sport (`d1_excess_by_sport.json`)

| Sport | Ticket-legs | Misses | Expected at ask | Excess | Blocked excess | Clean excess | `*PROT` < 96c | In play |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 6,217 | 846 | 727.9 | +118.1 | +136.7 | −18.6 | +88.2 | +15.7 |
| NCAAB | 1,173 | 194 | 160.3 | +33.7 | +33.7 | — | — | −1.5 |
| NFL | 509 | 87 | 67.8 | +19.2 | +28.5 | −9.3 | +26.8 | +15.7 |
| NHL | 1,875 | 267 | 261.6 | +5.4 | +12.8 | −7.4 | — | +12.7 |
| NCAAF | 16 | 2 | 3.2 | −1.2 | −1.0 | −0.2 | — | — |
| **All** | **9,790** | | | **+175.2** | **+210.7** | **−35.5** | | |

These are money-weighted counts (ticket-legs), so copies count. In every sport, the legs G715 leaves had no excess misses. NHL's whole excess comes from in-play legs. NFL's comes from `*PROT` < 96c and one in-play game.

### 3.4 The niche-repo idea itself, by sport: entry-time model vs ask (`c1_model_vs_ask.json`, `h1_dabble_model_vs_q.json`)

Unique legs with ask 0.50–0.99 and `0 < model_p < 1`. ΔBrier is model minus ask, so positive means the model is worse.

| Sport | n | Games | Hit | Ask | Mean model | Brier ask | Brier model | Brier min(model, ask) | ΔBrier model (z) | Gap ≥ 2c: n, vs ask | Walk-forward offset ΔBrier (n, z) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| NBA | 2,293 | 84 | 0.876 | 0.880 | 0.880 | 0.1039 | 0.1049 | 0.1043 | +0.0010 (1.95) | 535, −1.2 pp | +0.00004 (1,874, 1.09) |
| NBA rule-clean | 1,318 | 73 | 0.904 | 0.892 | 0.894 | 0.0836 | 0.0839 | 0.0842 | +0.0003 (0.45) | 336, +1.5 pp (z 0.74) | +0.00005 (1,121, 0.32) |
| NCAAB | 436 | 123 | 0.819 | 0.850 | 0.871 | 0.1433 | 0.1481 | 0.1437 | +0.0048 (1.41) | 200, −5.2 pp | +0.0011 (181, 1.15) |
| NHL | 342 | 45 | 0.828 | 0.818 | 0.846 | 0.1308 | 0.1346 | 0.1314 | +0.0038 (1.22) | 200, −0.4 pp | +0.0010 (159, 1.63) |
| NFL | 118 | 4 | 0.932 | 0.875 | 0.875 | 0.0685 | 0.0678 | 0.0690 | −0.0008 (4 games) | 11 | too few dates |
| NCAAF | 10 | 5 | 0.800 | 0.734 | 0.732 | 0.1843 | 0.1851 | 0.1851 | — | 0 | — |

| Dabble (CLA-088 unique legs with `pm` and `q`) | n | Dates | Hit | No-vig q | Model pm | Brier q | Brier pm | Brier min |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 195 | 18 | 0.682 | 0.639 | 0.666 | 0.2057 | 0.2073 | 0.2074 |
| NHL | 214 | 16 | 0.659 | 0.646 | 0.661 | 0.2192 | 0.2264 | 0.2218 |

**Reading.**
- No sport with power shows a model edge over the market price.
  - NCAAB and NHL models overclaim by about 2–3c on average.
  - NBA's model sits at the ask and adds noise.
  - NFL and NCAAF entry-time `model_p` sits within 0.5c of the ask (NFL mean 0.8754 against 0.8748; the NCAAF bowl rows are ask − 0.5c), a price-anchored placeholder, so REPO_EV cannot fire there and should print `NOT_EVALUATED`, not `noEV`.
  - The walk-forward shrinkage coefficient for NHL ends negative (b = −0.16), meaning it learned to fade the model.
- For Dabble 16-leg accuracy, rank on the Dabble no-vig anchor, not the model. This confirms CLA-088 with a per-league Brier split.

### 3.5 Live timing by sport: placement lead time (`e1_lead_time.json`)

Legs clean of the NCAAB, YES-without-`*PROT` and `*PROT` < 96c blocks, unique per (leg, bucket):

| Sport | In play | 0–30 min | 30 min–2 h | 2–6 h | 6 h+ |
|---|---|---|---|---|---|
| NBA | 286: −2.9 pp (z −1.26) | 332: +0.7 | 744: +2.2 (z 1.86) | 578: −0.7 | 14: +4.1 |
| NHL | 91: −5.8 (z −1.60) | **43: −12.7 (z −2.65, 6 games)** | 279: +2.6 (z 1.21) | 344: −0.1 | 94: +0.5 |
| NFL | 47: −3.7 (1 game) | 11: +16.1 (1 game) | 36: +5.4 (2 games) | 6: −15.3 | — |

- **In play: −3 to −6 pp in all three sports.** The G715 in-play block transfers.
- **NHL inside 30 minutes looked like a lead, but it fails the within-ticket check.**
  - The 43 legs are all NO props or NO spreads, from 6 games. Dec 8 SEA–SJ (20 legs, 4 misses) and Dec 21 UTA–VAN (17 legs, 5 misses) dominate.
  - CLA-756 showed that `lead_h` is per leg, and one ticket spans games with different start times. So between-ticket lead buckets mostly measure *which game* a leg is on.
  - Within-ticket contrast (`e2_within_ticket_near_tip.json`): for each ticket with both kinds of leg, take the mean residual of legs placed under 30 min out minus the ticket's legs placed 30 min+ out. Legs blocked by the NCAAB, YES-without-`*PROT` and `*PROT` < 96c rules are excluded.

    | Near-tip legs from | Tickets | Dates | Near-tip legs | Mean within-ticket difference | SE | Tickets positive |
    |---|---:|---:|---:|---:|---:|---:|
    | NHL | 12 | 3 | 53 | **+7.8 pp** | 8.6 | 7 |
    | NBA | 34 | 8 | 368 | −1.1 pp | 3.6 | 19 |
    | NFL | 2 | 1 | 14 | −9.5 pp | 2.0 | 0 |

  - Inside the same ticket, NHL near-tip legs did *better*, so the −12.7 pp is game selection, not late information. `NEAR_TIP_NHL_SHADOW` stays in the prototype only as a logged diagnostic (expected null). No family look is opened.
- **NBA shows no lead-time effect** between tickets (no bucket clears |z| 2) or within tickets (−1.1 ± 3.6 pp).

### 3.6 Same-game miss dispersion by sport (`f1_same_game_dispersion.json`)

Dispersion ratio = Σ_games (misses − expected)² / Σ ask(1 − ask). It is 1.0 when legs are independent and priced at the ask. Values above 1 mean misses cluster by game, or the class runs under the ask.

| Sport | `*PROT` YES floors | YES props | NO props | Game lines |
|---|---|---|---|---|
| NBA | **2.50** (36 games, 659 legs) | 1.83 (95 games) | 1.44 (85) | 1.49 (16) |
| NFL | **8.67** (4 games, 65 legs; 3 games with 3+ misses) | 9.02 (6) | 0.94 (4) | — |
| NHL | — | 0.80 (24) | 1.83 (64) | 0.88 (3) |
| NCAAB | — | 3.00 (135) | 1.39 (152) | 0.82 (3) |

- YES floors on the same game are script-dependent in NBA and, far more, in NFL. A bad game script for one offence hits every floor on it at once. This matches CLA-321 ("an NFL floor is a script leg").
- NFL slates have 1–3 games, so NFL legs stack heavily per game. Tickets mixing NBA and NFL averaged 16.6 legs on their most-used game, against 6.7 for NBA-only tickets.
- NFL NO props are not overdispersed (0.94).

### 3.7 Tickets and combo efficiency (`g1_tickets.json`)

177 complete tickets (every leg graded, Dec 1–25; no complete Dec 26 tickets because `ticket_n_legs` is null there).

| Group | Tickets | Mean legs | Settled wins | Expected at ask product | Expected misses | Actual misses |
|---|---:|---:|---:|---:|---:|---:|
| All | 177 | 36.4 | **1** | 6.54 | 4.83 | 5.31 |
| No blocked leg | 10 | 34.6 | 0 | 0.30 | 4.47 | 4.40 |
| 1+ blocked leg | 167 | 36.5 | 1 | 6.24 | 4.85 | 5.36 |
| Any `*PROT` < 96c leg | 44 | 51.0 | 0 | 1.59 | 5.32 | 6.23 |
| ≤ 8 legs | 7 | 6.1 | 1 | 3.51 | 0.95 | 1.00 |
| Contains NFL (3 sport mixes) | 39 | 36–55 by mix | 0 settled | 0.19 | 5.5–7.1 by mix | 5.3–7.8 by mix |

- **Cash-out trap, reconfirmed.** Four rows are marked `ticket_won`. Three are Dec 25 NBA+NFL tickets (45–50 legs) that each missed one leg: `KXNBASTL-26DEC25DENGSW-DENDJONES5-3` NO, where the actual was 3 steals and `kalshi_outcome` is miss. Their P&L is positive, so they were cashed out before the miss. Count them as cash-outs, never as model wins.
- **The settled win** was a 6-leg NBA ticket on Dec 1.
- Clean tickets miss at the rate their prices imply (4.40 actual against 4.47 expected). Blocked tickets miss 0.5 more per ticket.
- For combo efficiency the lesson is the same as CLA-715: at 36 legs, about 4.8 expected misses make the ticket a near-certain loser even at fair leg prices. The audit should keep printing `expected_misses_mid`. Rung length is Blaine's call.

### 3.8 Dec 28 forward seed by sport (CLA-715 `shadow_cla715_dec28.jsonl`, quotes only)

| Sport | Rows | BLOCK | HOLD_REQUOTE | PASS | PASS at 85–99c | Wide quote | REPO_EV_USABLE |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | 450 | 160 | 0 | 290 | 127 | 0 | 107 |
| NCAAB | 388 | 388 | 0 | 0 | 0 | 152 | 276 |
| NHL | 137 | 16 | **121** | **0** | 0 | 10 | 64 |

The tracker has no NFL, NCAAF or MLB rows (0 lines with those sport keys in `research/forward_tracker/log.jsonl`). On Dec 28, no NHL prop can PASS, because the tracker writes injury labels for NBA only. G715 rightly refuses to pass a missing check, so this is a **data gap, not a gate bug**. It blocks the NHL transfer until a goalie/injury source is wired in (§4).

## 4. Transfer by sport: analog, data, expected effect, test plan

| Sport | G715 analog | Data available now | Expected effect on leg hit probability | Test plan |
|---|---|---|---|---|
| **NBA** | Full G715 as in CLA-715: hard blocks, in-play cap, quote and news holds, `p_leg` = mid | Tracker quote paths, ESPN and official injury labels, placed legs (tier A) | Leaving out blocked legs lifts placed-leg hit by about 3 pp against the ask on the legs dropped (`*PROT` < 96c −4.6 pp, in play −2.4 pp). Repo/model boost 0 | Forward: unique-leg residual by verdict on Dec 28+ (≥ 500 legs, 10+ dates). Keep counting S660-1 looks |
| **NHL** | G715 plus **goalie/injury feed** for `inj_now`; shadow `NEAR_TIP_NHL_SHADOW` (< 30 min to puck drop); on Dabble, wait for the ~2:30 PM PT goalie report | Tracker quotes (no injury labels), placed legs (tier A), NHL goalie config work (CLA-110) | In play −3.0 pp (blocked already). Near-tip −12.7 pp between tickets but +7.8 pp within ticket, so no timing effect. Model overclaims about 3c, so boost 0 | (1) Wire a goalie-confirmation and injury label into the shadow input. Measure the HOLD→PASS rate. (2) Score any timing idea within ticket at the submit re-quote (CLA-756), never on `lead_h` buckets |
| **NFL** | Hard blocks (all transfer); `NO_QUOTE_PATH_SPORT` (steam and quote age not evaluable); **same-game `*PROT` floor count** printed in the ticket audit; inactives check (90 min before kickoff) as `inj_now` | Placed legs (261 unique, **6 games**), `data/raw/nfl_games.csv`, ESPN NFL grading files; no tracker path | `*PROT` < 96c −16.9 pp (4 games). Same-game floor dispersion 8.7×. Clean legs +3.3 pp. Entry `model_p` = ask, so no model test is possible | (1) Add NFL legs to the tracker (or log the placer's live quote) so soft flags can be evaluated. (2) Per game, test whether tickets with more than k same-game `*PROT` floors lose more: ≥ 30 games before any cap is proposed. (3) Re-test `*PROT` < 96c on Dec 28+ NFL slates, unique legs |
| **NCAAB** | Live-excluded (`BLOCK_LIVE_EXCLUDED_SPORT`); research rows only | Tracker quotes, placed legs (tier A), ESPN summaries | Whole book −3.0 pp vs ask. Model overclaims 2.1c and runs 5.2 pp under its own model. Exclusion stays | Shadow-only: keep logging so a future lift decision rests on ≥ 1,000 unique legs. Never wire into live tickets unless Blaine changes the rule |
| **NCAAF** | Hard blocks; **bowl opt-out / transfer-portal list** as the injury hold; `NO_QUOTE_PATH_SPORT` | 11 placed unique legs (bowl ML/spread at 54–92c; 30 Dec 28+ legs sealed), `data/raw/cfb/games.jsonl`, `data/raw/cfb/summary` | Unknown (n = 11). Opt-outs are the largest pre-game news shock in bowls, so the news hold should matter most here | Log every bowl leg through the shadow gate with an opt-out label. Post-mortem after the bowl season (expected under 100 legs, so descriptive only) |
| **MLB** | Hard blocks; **confirmed-lineup and probable-pitcher hold** (`MLB_LINEUP_UNCONFIRMED`) as the analog of the 20-min news hold; weather hold for totals | No Kalshi legs (offseason). Schedules with probable pitchers and weather in `research/freebuff_runs/fbq530_work/raw/sched_2023..2025.json` (no lineups, no quotes) | Prop legs placed before the lineup card should miss more (scratches, rest days). Expected direction like NBA in play / news, size unknown | Historical: measure the probable-pitcher change rate from the schedules (no prices). Forward from Opening Day 2027: shadow every MLB leg and test unique-leg residual by `MLB_LINEUP_UNCONFIRMED` (≥ 300 legs, 15+ dates) |

Protected star floors in all sports: `*PROT` YES at 96c+ went 85/85 in NBA and NFL on this panel (CLA-660 reported 90/90 on tracker legs; the panels overlap, so the counts do not add). Keep the 96c floor everywhere. If the safer rung of a player is at its exposure cap, switch players rather than dropping to a tighter rung.

Right-tail breakouts (< 80c): no new evidence. Every cell here is 80c+ except NCAAF ML legs (11). G715 applies only its BLOCK codes there.

Independent tail-total and spread boosters: no sport has a booster block with power in this panel (game lines: NBA 664 unique legs, others under 40). The same BLOCK set applies, and the booster price is `p_leg`.

## 5. Prototype: cross-sport layer (`cla758.cross_sport_gate.v1`)

`cla758_cross_sport_gate.py` (unexecuted) wraps `cla715_niche_live_gate.evaluate` and `ticket_audit` (`research/claude_architect/reports/CLA-715_scripts/cla715_niche_live_gate.py:49,133`). It never changes `verdict` or `p_leg`.

### 5.1 Sport config

| Sport | Tier | `inj_source` | `near_tip_min` | `max_prot_floors_per_game` (print only) | Quote path |
|---|---|---|---|---|---|
| nba | A | ESPN NBA injuries + official PDF | — | — | yes |
| nhl | A | goalie confirmation + ESPN NHL injuries | 30 | — | yes |
| nfl | B | ESPN inactives (90 min) | — | 6 | no |
| ncaab | A | ESPN CBB injuries | — | — | yes (live-excluded) |
| ncaaf | B | bowl opt-out list | — | 6 | no |
| mlb | C | confirmed lineup + probable pitcher | — | — | no |

Evidence tiers:
- **A** = placed-leg replay with ≥ 50 games;
- **B** = placed legs from fewer than 10 games;
- **C** = no placed legs.

The cap of 6 is a placeholder for the print. No cap is proposed as a rule.

### 5.2 Added shadow fields (leg row)

`schema = "cla758.cross_sport_gate.v1"`, `g715_schema`, `sport_tier`, `inj_source`, `lead_min = (tip − now)/60`.

| Flag | Rule |
|---|---|
| `NEAR_TIP_NHL_SHADOW` | sport = nhl ∧ 0 ≤ lead_min < 30. Diagnostic only: it failed the within-ticket check (§3.5), so it is logged for post-mortems and must be scored within ticket |
| `INJ_SOURCE_MISSING` | is_prop ∧ the sport's injury source returned nothing (explains `HOLD_INJURY_NOT_EVALUATED`) |
| `MLB_LINEUP_UNCONFIRMED` | sport = mlb ∧ is_prop ∧ ¬lineup_confirmed |
| `NO_QUOTE_PATH_SPORT` | the sport has no tracker path, so steam and quote age print `NOT_EVALUATED` |

`selection_effect = "none_shadow_only"`.

### 5.3 Added ticket fields

| Field | Content |
|---|---|
| `same_game_prot_floors_max` | Most `*PROT` YES floors on one game |
| `prot_floor_cap_breaches_shadow` | Games over the sport placeholder cap (print) |
| `expected_misses_by_sport` | Σ(1 − p_leg) by sport |
| `near_tip_nhl_count`, `inj_source_missing_count` | Counts of the two flags |

The CLA-715 fields stay: `p_ticket_mid`, `expected_misses_mid`, `model_overclaim_x`, `dabble_16_ok`, `max_legs_per_game`, `ticket_verdict`.

### 5.4 Pseudocode

```
for leg in pool:                                   # all 6 core sports
    x = gate_input(leg, now=submit_time, live_quote, inj_label(sport_cfg[leg.sport].inj_source))
    row = evaluate_cross_sport(x)                  # = G715 verdict + sport flags
    if row.verdict == "BLOCK": drop
    elif row.verdict == "HOLD_REQUOTE": requote / wait for the sport's news source; re-evaluate; drop unless PASS
rank PASS legs by p_leg (Kalshi mid) | Dabble no-vig q (Dabble); entity and game caps;
    capped safer rung -> switch player (never a tighter rung)
ticket = ticket_audit_cross_sport(rows, stake_usd, builder)
assert ticket.ticket_verdict == "PASS" and (builder != "dabble" or ticket.dabble_16_ok)
write leg rows + ticket row to the immutable pre-bet snapshot; never --skip-audit
```

Unit tests in the file (unrun):
- the near-tip flag fires for NHL and leaves `p_leg` at the mid;
- NBA never gets the near-tip flag;
- NFL `*PROT` YES at 86c still BLOCKs and carries `NO_QUOTE_PATH_SPORT`;
- an MLB prop without a lineup is flagged.

## 6. Promotion criteria (none met)

1. **Engine fidelity:** the CLA-715 port passes its 16 fixtures and this layer passes its 4 tests once `python3` is approved. The jq and Python outputs must match on `placed_gate_input.jsonl`.
2. **Hard blocks per sport (process audit, not edge):** on Dec 28+ slates, unique legs:
   - NBA: rule-clean within ±2 pp of the ask (≥ 500 legs, 10+ dates).
   - NHL: same bar once its injury source is wired.
   - NFL: ≥ 30 games before any NFL-specific statement.
3. **New shadow families** need unique-leg date t ≤ −3.0 (or walk-forward ΔBrier < 0 at t ≥ 3.0 on single-contract paper tests), no single date carrying more than 25% of the residual, and an entry in the multiple-testing ledger:
   - `NEAR_TIP_NHL`: not a family (it failed the within-ticket check). Re-open only if a within-ticket contrast on ≥ 40 tickets shows ≤ −3 pp;
   - NFL same-game floor cap: ≥ 30 games, compared at the ticket level against tickets with the same leg count.
4. **Model or repo boost in any sport:** stays 0 unless a sport shows ΔBrier < 0 against the ask at t ≥ 3.0 walk-forward. None does.
5. **Blaine says yes** before any change to live tickets, Dabble slips or model code.

## 7. Multiple-testing ledger (`multiple_testing_ledger.jsonl`)

| Family | Cells | Best | Verdict |
|---|---:|---|---|
| A1 hard rules by sport | 35 | NBA `*PROT` < 96c −4.6 pp (z −2.47) | re-confirms standing rules |
| B1 Dec 26 split | 24 | Dec 26 `*PROT` < 96c −5.2 pp (z −3.57, 9 games) | forward replication |
| C1 model vs ask by sport | 25 | NFL ΔBrier −0.0008 (4 games, model ≈ ask) | null |
| D1 excess misses | 30 | blocked +211 vs clean −36 | descriptive |
| E1 lead time | 14 | NHL < 30 min −12.7 pp (z −2.65, 6 games) | game selection; see E2 |
| E2 within-ticket near-tip contrast | 4 | NHL +7.8 pp (12 tickets) | kills the E1 lead |
| F1 same-game dispersion | 17 | NFL YES floors 8.7× | descriptive |
| G1 tickets | 14 | 1/177 settled wins vs 6.5 expected | descriptive |
| H1 Dabble model vs q | 8 | model worse in both leagues | null |

This brief: 171 cells. Running total for the niche-repo × live/sharp topic: CLA-660 (22 walk-forward arms, 12 ranking arms, about 125 descriptive cells), CLA-715 (70), CLA-758 (171). At this count a z of 2.65 is not evidence on its own, and the NHL near-tip cell also failed its confound check.

Sibling check: CLA-757 (same day, CLA-716 cross-sport) independently found NFL `*PROT` < 96c at about −18 pp on 7 games. That agrees with −16.9 pp on 4 games here. Its panel definition differs, so the two are not independent confirmations.

## 8. Limitations and what I could not verify

- **Panel overlap.** Dec 1–25 legs overlap CLA-715's panel. Only the Dec 26 rows (396 unique legs, 21 games) are new to the G715 replay, and other briefs (CLA-740, CLA-742) have looked at Dec 26 settlements for other questions.
- **Hard rules only.** Without tracker paths, NFL and NCAAF rows cannot evaluate steam, quote age, wide-quote or news holds. Dec 25–26 rows have no `lead_h`, so in-play legs there are counted as clean. This biases the Dec 26 clean cell toward zero, not away.
- **NFL and NCAAF samples are tiny** (6 and 5 games). Every NFL number is a direction, not a size.
- **Entry `model_p` is not the same object in every sport.** For NFL and NCAAF it is a price-anchored value within 0.5c of the ask, so the "no model edge" result there is uninformative rather than negative.
- **Ledger traps:**
  - `ticket_won` includes cash-outs (§3.7);
  - Dec 26 `ticket_n_legs` is null, so no complete Dec 26 ticket table is possible;
  - settlement rows can be written at the first miss (CLA-742).
- **Dispersion ratio** mixes clustering with mean bias. It is a print, not a test.
- **MLB** has no data in this window. Its section is design plus plan.
- **Python unexecuted.** All results come from inline `jq`. I did not re-check that `legs_all.jsonl` was stable during the run (it grew to 12,418 rows since CLA-715). The extract is saved, so the numbers are reproducible from `legs758.jsonl`.

## 9. Files (`research/claude_architect/reports/CLA-758_scripts/`)

- `README.md`: programs and definitions.
- Extract: `legs758.jsonl`.
- Result tables:
  - `a1_rules_by_sport.json`, `b1_dec26_split.json`, `c1_model_vs_ask.json`;
  - `d1_excess_by_sport.json`, `e1_lead_time.json`, `e2_within_ticket_near_tip.json`, `f1_same_game_dispersion.json`;
  - `g1_tickets.json`, `h1_dabble_model_vs_q.json`.
- Prototype: `cla758_cross_sport_gate.py`.
- Ledger: `multiple_testing_ledger.jsonl`.
