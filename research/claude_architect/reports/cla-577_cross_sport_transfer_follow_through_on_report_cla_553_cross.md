# CLA-577: Follow-through on CLA-553, cross-sport transfer of "Source status"

Worker 8, 2026-12-28, from 02:41 PT. This is research and spec only: no bets, no RFQs, no production edits, no daemon restarts and no commits. No SQLite database was opened. `data/real_kalshi_combos.jsonl` was read as a JSONL file. No result for a game on Dec 27 or later was opened, because the panel `CLA-461_scripts/tl3.jsonl` stops at Dec 26 and the sealed holdout stays sealed. `python3` needs approval in this runner, so every number comes from single-line jq programs. Programs and extracts are in `research/claude_architect/reports/CLA-577_scripts/` (README P1–P15).

Reference: `reports/cla-553_cross_sport_transfer_source_status.md`. A sibling brief, CLA-556 ("Source status this run"), ran 02:10–02:40 PT on the same panel and already did CLA-553's action A1 (football phase from order times and kickoffs). This follow-through builds on it rather than repeating it.

## 0. Verdict

1. **CLA-553's action A2 ("find why NCAAF and NFL legs have no ask") is answered, and the answer is not sport-specific.** A missing ask belongs to the whole ticket, not to the leg: 3,485 of the 3,535 ask-less ticket-legs (98.6%) sit on tickets where *no* leg has an ask. These are tickets placed outside the placer:
   - Oct–Nov tickets backfilled from the Kalshi API with no placement record.
   - Blaine's manual legs files (`blaine_nov26…29_*`).
   - December tickets tagged `U_*`, `U14_…U17_*`, `untracked_2026122x_*` and `blaine_manual_2026122x_*`.
   NFL and NCAAF only *look* worse because a larger share of their tickets went that way. The fix is a placement-path rule, not an NCAAF placer patch.
2. **Ask-less legs can be graded in aggregate from the ticket's own fill price.** The combo price per contract runs above the product of the leg asks by a stable 1.37% of log price per leg: median per-leg gap 0.0137, Nov 0.0138, Dec 0.0135. Fitted on Sep–Nov and tested on December, the proxy `â = exp(ln(px)/n − 0.0162) + 0.0026` recovers each ticket's mean leg ask with a leg-weighted error of +0.2 pp, MAE 1.1 pp and p90 1.9 pp (165 tickets, 6,265 legs). That is good enough for post-mortem aggregates. It is never good enough for one leg or for selection.
3. **Off-placer tickets are not systematically worse legs.** Hit minus implied price, unpriced minus priced: Oct −10.9 pp (SE 2.8), Nov +0.4 (SE 1.6), Dec +3.3 (SE 2.3). The sign flips. A missing source record is a recording gap, not an accuracy signal. That makes it the third sport-independent null in this family, after freshness and width (CLA-553) and coverage (CLA-556).
4. **What the off-placer path does lose is the availability check.** This is the main new finding, NBA only:
   - Of the 20 unique NBA legs whose player was ESPN-listed (Doubtful, Questionable or Probable) at placement, **15 (75%)** were on off-placer tickets. Off-placer tickets hold only 12.1% of unlisted legs.
   - **9 of 33** off-placer NBA tickets carried a listed player, against **7 of 222** placer tickets (27% vs 3.2%, two-proportion z ≈ 5.3, though same-day tickets share players).
   - All 4 listed-player voids were on off-placer tickets.
   - The placer's leg checks work. Tickets that skip it skip them too.
5. **CLA-553's NBA void-prior table is thinner than it looks.** Scored on 3,580 unique placed NBA legs with a placement-time tier, it beats a constant on void Brier (68.7 vs 74.9 ×10⁻⁴; +14.4 nats). **All of that gain comes from one player-game**: CHI J. Smith on Dec 19, Doubtful, three legs on one off-placer ticket, voided after leaving in Q2. Its "fresh Questionable" prior of 0.45 came from tip − 60 history. At placement, fresh Questionable voided **1 of 8**. Updated, it falls to about 0.36, below CLA-553's own 0.40 swap threshold.
6. **Phase coverage correction.** NCAAF's "38% phased" (CLA-556) and "0%" (CLA-553) are historical. Since Nov 1, 194 of 215 NCAAF ticket-legs are phased (90%). The unphased legs are Sep–Oct, for which the repo holds no ESPN CFB kickoff file: `games.jsonl` has 9 October games, and `scoreboard/` starts Oct 26.
7. **The largest current audit gap by sport is NFL.** In December, 226 of 496 unique settled NFL legs (46%) had no recorded ask. The other sports: NBA 13%, NHL 12%, NCAAB 7%.
8. **Promotions: 0.** This brief adds 17 looks to the ledger, which brings this family to 58. Deliverables:
   - a v2 spec that fixes eight defects in CLA-553's prototype (§6);
   - a `placement_path` / `ask_source` extension to the shadow schema;
   - one process recommendation for Blaine: route every Kalshi ticket, manual ones included, through a path that records leg asks and runs the availability check.

## 1. Reconciliation: CLA-553 vs CLA-556 vs this run

| Claim | CLA-553 | CLA-556 | CLA-577 finding | Use |
|---|---|---|---|---|
| NFL legs with phase | 0% (tracker only) | 91.3% (order id + `nfl_games.csv` kickoff) | 556 is right. The remaining 211 have no order id | 556 |
| NCAAF legs with phase | 0% | 38.4% | Sep 0/32, Oct 2/274, **Nov 194/215 (90%)**, Dec 9/13 | NCAAF is phase-checkable since November |
| Why NCAAF/NFL lack asks | "placer does not write NCAAF asks" (hypothesis) | "placer must record the ask" | **Ticket-level, off-placer path**: 98.6% of ask-less legs are on all-ask-less tickets (§3.1) | close 553 A2 as misdirected |
| NBA after-start, hit − ask | −1.4 (SE 2.0, n 284, tracker phase) | −3.0 (SE 1.7, n 432, union phase) | Same direction, both null. 556's window split (+1.7, +3.4, −3.1) shows instability | phase stays process control only |
| Void cost | ≈ 10% of payout per voided leg; Σ ln(1/a) NBA 7.25 | 0.57% of total log-multiplier (NBA) | Consistent: 10% per affected ticket, under 1% in aggregate | both |
| NHL void prior | 0.010 (11/1,131 NO legs since Nov 1) | 1.5% (22/1,482, all dates) | Pre-Nov voids were graded late (CLA-398). Use **0.010** for current slates | 553 |
| NBA Q_FRESH void prior | 0.45 (tip − 60) | 1 of 8 at placement | 1/8 at placement; posterior ≈ 0.36 | do not swap on Q_FRESH (§3.5) |
| NBA OUT_D void prior | 0.94 (15/16, tip − 60) | 3/3 Doubtful placed legs voided | The 3 are **one player-game** | keep the must-swap rule; evidence at placement is n = 1 |

## 2. Data and method

- **Placed ticket-legs:** `CLA-461_scripts/tl3.jsonl` (18,336 graded ticket-legs, Sep 23–Dec 26, voids included). Unique leg = ticker + side. Hit = `o == "hit"`. Voids are excluded from hit rates. Women's college basketball (4 legs) is out of scope.
- **Ticket metadata (new, P1):** every non-correction `leg_grades` row of `data/real_kalshi_combos.jsonl` (833 rows), keeping `placement_sources`, legs with `side_ask`, and tag. Join key: `tl3.tk` equals the middle segment of the combo ticker.
- **Placement path:** a ticket is **off-placer** when no leg has a recorded ask. §3.1 shows this coincides with an empty or ask-less placement source and with the `U_`, `untracked_` and `blaine_manual_` tags. All other tickets are **placer**.
- **Ticket fill price (P4):** cost / contracts from the fill rows (`combo_fill`, `accept_fill`, `mve_rfq` and similar). 443 tickets. 11 with fill prices more than 5% apart are dropped from price work.
- **Implied leg price (P6, P7):** `â = exp(ln(px)/n − g) + j`. Here `g` is the median per-leg log gap between the fill price and Σ ln(ask) on fully priced tickets, and `j = 0.0026` is the mean Jensen gap between the arithmetic and geometric mean ask. Walk-forward: `g` is fitted on Sep–Nov and tested on December.
- **Uncertainty:** price-proxy comparisons cluster by ticket, SE = √Σ_t(hits_t − â_t·settled_t)² / Σ settled. Two-proportion z for path shares. The calibration table in §3.7 is unclustered and descriptive only.
- **Player-game:** event token + ticker player token with jersey digits stripped.

## 3. Results

### 3.1 Why legs have no ask (P2, P3)

Ticket-legs by sport and the ask completeness of their ticket:

| Sport | All-ask tickets / legs | No-ask tickets / legs | of which no placement source | Partial tickets / legs (legs with ask) |
|---|---|---|---|---|
| NBA | 353 / 8,952 | 72 / 1,238 | 842 legs | 3 / 94 (85) |
| NHL | 206 / 2,944 | 49 / 768 | 599 | 2 / 42 (5) |
| NFL | 127 / 1,504 | 75 / 914 | 729 | 2 / 10 (6) |
| NCAAB | 115 / 1,239 | 15 / 84 | 70 | 0 |
| NCAAF | 11 / 62 | 38 / 472 | 321 | 0 |
| MLB | 0 | 1 / 9 | 9 | 0 |

No-ask tickets by month and source (P3; 143 tickets with metadata):

| Month | Tickets | Source of the record |
|---|---|---|
| Sep | 4 | none (API backfill) |
| Oct | 60 | 58 none; 2 early legs files without asks |
| Nov | 34 | 15 none; 16 manual legs files (`blaine_nov26…29_*`, `kalshi_nov28_*`) and 3 receipt files without leg asks |
| Dec | 45 | 30 with no source (`U_*`, `U14_…U17_*`, `untracked_*`, `blaine_manual_*`); 13 whose only source is a fill row in `real_kalshi_combos.jsonl` with no leg prices; 2 others (`blaine_nov30_nfl_spreads…`, `D23N_100` receipt) |

Reading:
- The ask comes from a placement record. `model_fields_from` names the source, for example `data/real_bets/kalshi_combo_2026-10-21_legs.json:yes_ask`; I checked only that example's provenance string. A ticket built anywhere else (the Kalshi app, a manual legs list, a recovered untracked fill) carries only the combo price.
- The per-sport pattern follows how each sport was bet. Football was bet heavily by hand in Oct–Nov, so 88% of NCAAF and 38% of NFL ticket-legs have no ask.
- **This is the cross-sport transfer of "source status" that matters for auditing.** The source that goes missing is the placement record, and it goes missing by path, in every sport alike.

### 3.2 An implied leg price from the ticket fill (P6, P7)

On 315 fully priced tickets with a consistent fill price:

| Quantity | Value |
|---|---|
| Median per-leg log gap `g` = (ln px − Σ ln a)/n | 0.0137 (IQR 0.0056–0.0279) |
| By month | Oct 0.0188 (26 tickets), Nov 0.0138 (124), Dec 0.0135 (165) |
| Total gap by leg count | under 10 legs 0.05; 10–19: 0.26; 20–34: 0.46; 35+: 0.69 (a 35+ leg ticket costs about 2× the product of its asks) |
| Jensen term, mean(a) − exp(mean ln a) | +0.26 pp |
| **Walk-forward** (fit Sep–Nov `g` = 0.0162; test Dec, 165 tickets, 6,265 legs) | leg-weighted error **+0.2 pp**, MAE **1.1 pp**, p90 **1.9 pp** |
| Single-sport December tickets | NBA −0.7 pp (22), NCAAB −1.6 (5), NFL +2.1 (1) |

The combo price includes the RFQ maker's markup, about 1.4% per leg in log terms, so `g` has to come out before the proxy means anything. This is consistent with the RFQ haircut findings (GB-145, CLA-311). The proxy is a **ticket-level** mean. It cannot split a multi-sport ticket by sport, and it says nothing about which leg was expensive.

### 3.3 Grading the off-placer tickets (P8)

Settled legs, hit rate against `â` (in-sample `g` = 0.0137; the walk-forward `g` moves every row by under 0.3 pp), ticket-clustered SE:

| Month | Path | Tickets | Settled legs | Hit % | `â` % | Mean ask % | Hit − `â` (pp) | SE | Tickets won |
|---|---|---|---|---|---|---|---|---|---|
| Sep | off-placer | 4 | 56 | 75.0 | 74.7 | n/a | +0.3 | 3.2 | 0 |
| Oct | placer | 26 | 537 | 83.1 | 80.2 | 79.4 | +2.9 | 2.1 | 2 |
| Oct | off-placer | 60 | 1,300 | 68.3 | 76.3 | n/a | **−8.0** | 1.9 | 0 |
| Nov | placer | 124 | 3,728 | 84.1 | 85.1 | 84.1 | −1.0 | 0.6 | 3 |
| Nov | off-placer | 34 | 607 | 71.8 | 72.4 | n/a | −0.6 | 1.5 | 0 |
| Dec | placer | 165 | 6,232 | 83.8 | 86.8 | 86.4 | −3.0 | 0.5 | 1 |
| Dec | off-placer | 15 | 461 | 87.0 | 86.7 | n/a | +0.3 | 2.2 | 3 |

Off-placer minus placer: Oct −10.9 pp (SE 2.8), Nov +0.4 (1.6), Dec +3.3 (2.3).

Reading:
- October's off-placer tickets were bad legs. That month was the pre-placer era of long, cheap football and mixed tickets.
- November is level. In December the off-placer tickets did slightly *better* and won 3 of 15. Their 30 other December tickets lack a usable fill price.
- No direction survives a month split, so **missing records do not predict misses**.
- The December placer row (−3.0 vs `â`, −2.6 vs ask) is the known "tickets miss against asks" result (CLA-295), not a path effect.

### 3.4 What the off-placer path skips: availability (P11–P13)

NBA unique player legs with a placement-time ESPN tier (`tp`, Dec 3–26):

| | Unique legs | On off-placer tickets | Share |
|---|---|---|---|
| Listed at placement (Doubtful / Q / Probable) | 20 | 15 | **75%** |
| Not listed, or snapshot old | 3,560 | 431 | 12.1% |

| Path | NBA tickets | Tickets with a listed leg | Listed player-games | Listed ticket-legs (voids) |
|---|---|---|---|---|
| placer | 222 | 7 (3.2%) | 3 | 7 (0) |
| off-placer | 33 | 9 (27%) | 12 | 16 (4) |

- The binomial tail for 15 of 20 at a 12.1% base is 1.5 × 10⁻¹⁰ if legs were independent. They are not (6 legs share one Dec 19 ticket). The ticket-level z of about 5.3 is the fairer statistic, and it is still an overstatement, because tickets on the same day share players.
- The placer path carried listed players 7 times, with 0 voids. Those were Probable or Questionable stars it let through, which matches CLA-373: placer legs carry `injury_status`.
- **NFL shows no such split** (P12). Questionable share: placer 28 of 1,321 ticket-legs (2.1%), off-placer 16 of 584 (2.7%). The NFL feed is too stale to separate anyone (CLA-553 §3.5).

Voids by path (P13, player-games):

| Sport | Placer voids / player-games | Off-placer | Note |
|---|---|---|---|
| NBA | 20 / 1,927 (1.04%) | 3 / 468 (0.64%) | off-placer includes the Dec 19 Doubtful player |
| NFL | 2 / 496 (0.40%) | 4 / 340 (1.18%) | 5 of the 8 off-placer void ticket-legs are protected exits |
| NHL | 11 / 1,052 (1.05%) | 10 / 480 (2.08%) | off-placer NHL is mostly Oct–Nov, when voids were graded late |
| Pooled | 33 / 3,475 (0.95%) | 17 / 1,288 (1.32%) | z ≈ 1.1 (NHL alone ≈ 1.6) |

**Void rates do not differ by path.** The concentration of listed players on off-placer tickets therefore did not cost much in December: 4 void ticket-legs, roughly 0.4 of log multiplier. The finding is about **control**. Off the placer, nothing stops a fresh Out player, and SS-1 (must-swap) cannot be enforced.

### 3.5 Re-scoring CLA-553's void-prior table at placement (P9, P10)

Unique NBA legs by placement-time tier:

| Tier at placement | Legs | Voids (kind) | Settled | Hit % | Mean ask % (where present) |
|---|---|---|---|---|---|
| DOUBTFUL | 3 | 3 (left in Q2) | 0 | n/a | n/a |
| Q_FRESH | 8 | 1 (DNP) | 7 | 71.4 | 93.0 (1 leg) |
| Q_OLD | 3 | 0 | 3 | 66.7 | n/a |
| PROBABLE | 6 | 0 | 6 | 100 | 84.3 |
| NOT_LISTED (snapshot ≤ 180 min) | 3,112 | 19 (DNP 8, Q2 exit 5, PROT exit 6) | 3,093 | 87.2 | 87.9 |
| OLD (snapshot > 180 min) | 424 | 4 | 420 | 87.6 | 87.1 |
| no as-of snapshot | 1,474 | 13 | 1,461 | 84.7 | 85.4 |

Table vs constant on the 3,580 legs with a tier (27 voids, base 0.75%): Brier ×10⁻⁴ 74.9 (constant) vs 68.7 (table), log-likelihood +14.4 nats. The three DOUBTFUL legs alone contribute 3 × ln(0.94/0.0075) ≈ 14.5 nats, so **the remaining 3,577 legs add nothing**. Those three legs are one player-game: CHI J. Smith on Dec 19, all on ticket `U_3KVR24F2C`. The table was also fitted on the same December slates, so this is not out of sample.

Consequences:
- **OUT_D must-swap stays.** The mechanism is overwhelming at tip − 60 (CLA-300: 15/16) and costs little to keep. The placement-time evidence, though, is one event.
- **Q_FRESH should not trigger a swap.** At placement it voided 1 of 8 (Kuminga, Dec 25, on a manual ticket). With CLA-300's 9/20 as a prior, the posterior is (9+1)/(20+8) ≈ 0.36, which is under the 0.40 SWAP threshold. A Questionable tag hours before tip is not the same state as one at tip − 60. Use CONFIRM: re-check at T − 75 and swap only if the player is then Out or Doubtful.
- The OLD-snapshot void rate (0.94%) is close to NOT_LISTED (0.61%). The stale fallback in CLA-553's code (0.007) is fine numerically, but it hides a stale OUT (§6, D3).

### 3.6 Phase coverage (P15)

NCAAF ticket-legs by month: Sep 32 legs, 32 unknown (no order id); Oct 274, 272 unknown (no kickoff source on disk before Oct 26); **Nov 215, 21 unknown**; Dec 13, 4 unknown (no order id). For current slates, NCAAF phase works from `data/raw/cfb/games.jsonl` and `scoreboard/`. The rest of CLA-556's 184 unmatched game codes are October games with no kickoff data, not code mismatches. The remaining Nov 28 mismatches (`OKLAMIZZ`, `LIBMOSU`, `DAYTNTC`, `IWMONT`, `LIUNAU`, `PURIND`) are FCS games or abbreviation differences.

### 3.7 December calibration of placed legs by sport (P14, unique settled legs with an ask, Dec 1–26)

| Sport | n (no ask) | Hit % | Ask % | Brier at ask | Brier at base rate | <80 | 80–85 | 85–90 | 90–95 | 95+ |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA | 3,385 (498) | 87.0 | 87.6 | 0.1087 | 0.1131 | 306: 72.9/71.0 | 511: 79.1/82.3 | 1,009: 88.3/87.2 | 1,269: 90.2/92.0 | 290: 97.2/96.9 |
| NHL | 791 (111) | 84.8 | 84.6 | 0.1199 | 0.1287 | 170: 68.2/70.3 | 124: 85.5/82.3 | 222: 86.5/87.2 | 231: 93.5/91.9 | 44: 93.2/95.5 |
| NFL | 270 (**226**) | 80.7 | 85.2 | 0.1498 | 0.1555 | 47: 70.2/72.6 | 61: 68.9/81.3 | 74: 82.4/87.4 | 69: 91.3/91.9 | 19: 100/96.1 |
| NCAAB | 616 (44) | 82.1 | 85.3 | 0.1393 | 0.1467 | 148: 69.6/72.3 | 65: 72.3/82.0 | 155: 84.5/87.3 | 221: 90.0/92.2 | 27: 96.3/95.8 |
| NCAAF | 2 (4) | 100 | 91.0 | n/a | n/a | | | | 2: 100/91.0 | |

Cells show n: hit% / ask%. Unclustered and descriptive only. CLA-556's game-clustered NFL pre-game figure is −2.3 pp (SE 1.6).

Reading:
- NBA and NHL legs are calibrated to the ask within 2 pp in every bin. NHL at 80–85 even runs 3 pp over.
- NFL and NCAAB run 3–12 pp under in the 80–90 bins. NCAAB is already off live tickets. NFL is the sport where post-mortems most need asks, and it is also the sport missing them most: 46% of December NFL legs.
- The 90–95c band runs 0.6–2.2 pp under the ask in every sport with data. That matches the standing finding that the ask is about 1 pp high and the mid is the leg probability.

## 4. Per-sport transfer cards (updated)

"Effect" = expected change in true leg hit probability (vs the mid) for legs a rule keeps or swaps.

**NBA (source sport).**
- **Analog:** ESPN tier at decision (fresh ≤ 180 min) plus placement path.
- **Data:** `data/raw/nba_v2/injuries/*.json`; void truth from `didNotPlay`; asks on 87% of December legs.
- **Effect on hit probability:** 0 for legs that settle. Void effect: OUT_D ≈ 0.94 at tip − 60 (placement-time evidence is one player-game); Q_FRESH ≈ 0.36 at placement.
- **Protected star floors:** a *PROT YES leg on a fresh OUT_D player is a near-certain void. Swap to another *PROT YES player at 96c+, and switch players rather than tighten the rung if the safer rung is capped.
- **Test plan:** forward-log placement-time tier and path. Re-score the table on unsealed slates with ≥ 10 distinct listed player-games.

**NHL.**
- **Analog:** same-day scratch and goalie confirmation.
- **Data:** none that is decision-time (CLA-553 §3.4; CLA-556 §5.4: prior-game dressed status is null).
- **Effect:** voids about 1.0% of NO player legs; no measured hit effect. Path makes no significant difference (2.08% vs 1.05% of player-games, z ≈ 1.6, date-confounded).
- **Boosters:** goalie confirmation stays a manual check (standing NHL rule: wait for about 2:30 PM PT reports).
- **Test plan:** CLA-553 A3 (lineup capture at start − 120 and − 75), then the tier test.

**NFL.**
- **Analog:** inactives at kickoff − 90; ESPN status carried forward.
- **Data:** feed stale (median 9 h); asks missing on 46% of December legs, mostly off-placer.
- **Effect:** voids 0.4–1.2% of player-games; protected exits are not forecastable. No path difference in Questionable share.
- **Test plan:** (1) grade NFL off-placer tickets with `â` in every post-mortem; (2) inactives capture (CLA-553 A5); (3) re-test the 80–90c under-run once 300+ priced unique legs exist per half-season.

**NCAAB.**
- **Analog:** line freshness.
- **Data:** tracker stopped Dec 23; asks on 93%.
- **Effect:** nil live (excluded by standing order). The 80–90c bins under-run by 3–10 pp unclustered, in line with CLA-556 (−3.1 pp, SE 2.1).
- **Test plan:** none live; keep it research only.

**NCAAF.**
- **Analog:** kickoff, opt-outs, ask at placement.
- **Data:** phase 90% since Nov. Asks are missing because 38 of 49 tickets were hand-built.
- **Effect:** unmeasurable on hit rate (2 priced December legs). Off-placer NCAAF-only tickets (Sep–Nov, 15 tickets, 294 settled legs) graded by `â` went −4.6 pp (SE 2.7).
- **Test plan:** route through the placer or a manual adapter (§5, SSX2-0); grade with `â` until then.

**MLB.**
- **Analog:** lineup card and probable pitcher.
- **Data:** off-season; one September ticket (9 legs, no ask; 6 of 9 hit vs `â` 0.59).
- **Effect:** expected largest void source of the six sports in 2027.
- **Test plan:** CLA-553 A4 capture spec, plus the path rule from day one.

**Leg-class impact.**

| Leg class | What changes here |
|---|---|
| *PROT star floors | OUT_D must-swap needs a path that can see the tier, so manual tickets need the adapter. Q_FRESH moves to CONFIRM. A replacement stays *PROT YES at 96c+, with player switch on cap |
| Right-tail breakouts | none |
| Tail-total / spread boosters | none from status. NFL boosters cannot be graded on off-placer tickets without `â` |
| Dabble 16-leg | Dabble slips are by construction an off-placer path (Blaine places them), so the availability check is manual. The board (§5) should print a 16-row pre-finalise checklist with tier, snapshot age and the NHL goalie/injury window |
| Combo multiplier efficiency | the RFQ markup is about 1.4% per leg of log price (§3.2), a much larger multiplier cost than voids (under 1%). It belongs to the RFQ and leg-count briefs, not to source status |
| Pre-bet / post-mortem audit | add `placement_path` and `ask_source`; grade off-placer tickets with `â`; harmonise phase convention |

## 5. Specification v2: cross-sport source board (shadow)

### 5.1 New and changed fields (on top of `cla553.source_status_xs.v1` and `cla556.source_status_xs.v1`)

| Field | Definition | Values / threshold |
|---|---|---|
| `placement_path` | how the ticket was built | `placer` (fast_parlay_placer / place_combo receipts with leg asks), `manual_adapter` (proposed: manual legs entered through a GET-only adapter that writes asks and runs checks), `off_placer` (no leg ask recorded) |
| `ask_source` | provenance of the leg price | `placer_leg`, `receipt`, `implied_ticket_proxy`, `none` |
| `ticket_px` | fill cost / contracts | number |
| `ask_proxy` | `exp(ln(ticket_px)/n − g) + 0.0026`, with `g` refit monthly on fully priced tickets (current 0.0162 Sep–Nov fit; Dec in-sample 0.0135) | ticket-level; same value on every leg of the ticket |
| `phase` (v2 convention) | `pre` if `t < start − 15 min`; `kick` if `start − 15 ≤ t < start`; `live` if `t ≥ start` | replaces CLA-553's ±15 "tipping" |
| `avail_tier_stale` | last known tier carried forward when the snapshot is older than the window | bool; tier is kept, not dropped |
| `avail_action` | `MUST_SWAP` (OUT_D, any age in NBA; NFL OUT / D / IR carried forward), `CONFIRM` (Q_FRESH or Q in NFL; re-check at T − 75), `NONE` | |

### 5.2 Rules (shadow; no probability shifts; `p_shift` = 0)

```
SSX2-0  placement_path == off_placer                         -> post-mortem flag OFF_PLACER; grade with ask_proxy (aggregate only);
                                                                 process recommendation: every Kalshi ticket goes through placer or manual_adapter
SSX2-1  phase in {kick, live} and no live tag                -> audit BLOCK (binding only with Blaine's yes)
SSX2-2  phase unknown                                        -> audit WARN, record in post-mortem
SSX2-3  avail_action == MUST_SWAP                            -> builder SWAP_PLAYER: same stat and side, *PROT YES at 96c+ for YES props,
                                                                 mid no lower than 0.5c below, player not at wave exposure cap
SSX2-3b avail_action == CONFIRM                              -> re-check tier at T-75; MUST_SWAP only if then OUT_D
SSX2-4  sport == nhl and pre-game and now < min(14:30 PT, start - 30 min)
                                                             -> WAIT (finalise after goalie/injury window); label NO_AVAIL_FEED
SSX2-5  width, change age, model age, tracker coverage, ask_source  -> telemetry only
SSX2-6  safer rung of swap target at exposure cap            -> switch to a different player; never a tighter rung on the same player
```

### 5.3 Prototype v2 (Python, not executed in this runner)

```python
"""cla577 source board v2: shadow only. No orders, no RFQs, no DB access."""
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
import math

G_LEG = 0.0162          # refit monthly: median (ln px - sum ln ask)/n on fully priced tickets
JENSEN = 0.0026
FRESH_MIN = {"nba": 180, "nfl": 360, "nhl": 120, "mlb": 120}
VOID_P = {("nba", "OUT_D"): 0.94, ("nba", "Q_FRESH"): 0.36, ("nba", "Q_OLD"): 0.03, ("nba", "PROBABLE"): 0.03,
          ("nba", "NOT_LISTED"): 0.006, ("nba", "STALE_UNLISTED"): 0.009,
          ("nfl", "OUT_D"): 0.90, ("nfl", "Q"): 0.05, ("nfl", None): 0.006,
          ("nhl", "NOT_IN_LINEUP"): 0.90, ("nhl", None): 0.010,
          ("mlb", "NOT_IN_LINEUP"): 0.95, ("mlb", None): 0.03, ("ncaab", None): 0.0, ("ncaaf", None): 0.0}
MUST_SWAP = {("nba", "OUT_D"), ("nfl", "OUT_D"), ("nhl", "NOT_IN_LINEUP"), ("mlb", "NOT_IN_LINEUP")}
CONFIRM = {("nba", "Q_FRESH"), ("nfl", "Q")}

def _utc(x: datetime | None) -> datetime | None:
    if x is None:
        return None
    return x.replace(tzinfo=timezone.utc) if x.tzinfo is None else x.astimezone(timezone.utc)

def ask_proxy(ticket_px: float | None, n_legs: int) -> float | None:
    if not ticket_px or ticket_px <= 0 or n_legs <= 0:
        return None
    return math.exp(math.log(ticket_px) / n_legs - G_LEG) + JENSEN

def phase(decision: datetime, start: datetime | None) -> str:
    decision, start = _utc(decision), _utc(start)
    if start is None:
        return "unknown"
    if decision >= start:
        return "live"
    return "kick" if decision >= start - timedelta(minutes=15) else "pre"

def avail(sport: str, tier: str | None, fetched: datetime | None, t: datetime) -> tuple[str | None, bool, str]:
    """Returns (tier, stale, fetch_state). Stale tiers are carried forward, not dropped."""
    if sport in ("ncaab", "ncaaf"):
        return None, False, "NA"
    if fetched is None:
        return None, False, "MISSING"
    age = (_utc(t) - _utc(fetched)).total_seconds() / 60
    stale = age > FRESH_MIN.get(sport, 180)
    return tier, stale, ("STALE" if stale else "OK")

def board_row(leg: dict, now_pt_hhmm: int) -> dict:
    t, start = _utc(leg["decision_utc"]), _utc(leg.get("start_utc"))
    ph = phase(t, start)
    tier, stale, fs = avail(leg["sport"], leg.get("tier"), leg.get("avail_fetched_utc"), t)
    key = (leg["sport"], tier)
    if tier == "NOT_LISTED" and stale and leg["sport"] == "nba":
        key = ("nba", "STALE_UNLISTED")
    vp = VOID_P.get(key, VOID_P.get((leg["sport"], None), 0.007))
    acts = []
    if ph in ("kick", "live") and not leg.get("live_tag"):
        acts.append("BLOCK_PHASE")
    if ph == "unknown":
        acts.append("WARN_PHASE_UNKNOWN")
    if key in MUST_SWAP:                      # OUT_D swaps even when the snapshot is stale
        acts.append("SWAP_PLAYER")
    elif key in CONFIRM:
        acts.append("CONFIRM_T75")
    if leg["sport"] == "nhl" and ph == "pre" and start is not None:
        if now_pt_hhmm < 1430 and t < start - timedelta(minutes=30):
            acts.append("WAIT_SOURCE")
    path = leg.get("placement_path", "off_placer" if leg.get("ask") is None else "placer")
    if path == "off_placer":
        acts.append("OFF_PLACER")
    proxy = ask_proxy(leg.get("ticket_px"), leg.get("ticket_n_legs", 0)) if leg.get("ask") is None else None
    return {"schema": "cla577.source_status_xs.v2", "leg": leg["leg"], "sport": leg["sport"], "side": leg["side"],
            "phase": ph, "phase_conv": "v2", "avail_tier": tier, "avail_tier_stale": stale, "avail_fetch_state": fs,
            "void_p": vp, "placement_path": path,
            "ask_source": leg.get("ask_source") or ("implied_ticket_proxy" if proxy else ("placer_leg" if leg.get("ask") else "none")),
            "ask": leg.get("ask"), "ask_proxy": proxy, "p_shift": 0.0, "actions": acts or ["none"]}
```

Fixture expectations for a port test (derived from the rules, not executed):
- NBA leg, tier `OUT_D`, snapshot 400 min old → `SWAP_PLAYER`, `avail_tier_stale` true.
- NBA `Q_FRESH` → `CONFIRM_T75`, no swap.
- NFL `OUT_D` → `SWAP_PLAYER`.
- NHL pre-game leg at 11:00 PT with start at 16:00 PT → `WAIT_SOURCE`.
- The same leg at 14:45 PT → no `WAIT_SOURCE`.
- A leg with no ask on a 20-leg ticket at px 0.10 → `ask_proxy` = exp(ln 0.10/20 − 0.0162) + 0.0026 ≈ 0.8795, `OFF_PLACER`.
- Decision 5 min after start → `live` (CLA-553 would have said `tipping`).

## 6. Desk-check of CLA-553's prototype (§5.3 there)

| # | Defect | Effect | Fixed in v2 |
|---|---|---|---|
| D1 | `WAIT_SOURCE` fires whenever an NHL/MLB fetch state is not OK, and NHL has no source, so it fires on every pre-game NHL leg forever. The rule text's "or start − 30 min" escape is missing in code | if bound, blocks all NHL legs | time-boxed to the 2:30 PM PT window or start − 30 |
| D2 | `avail_tier` defines NFL `OUT_D`/`Q`, but `VOID_P` has no NFL tier keys, so an NFL Out player gets 0.006 and never triggers SWAP | contradicts CLA-370 SS-1 and CLA-556 SX-2 | NFL tier keys and an explicit MUST_SWAP set |
| D3 | A stale snapshot sets the tier to None, so an OUT player whose snapshot passes 180 min falls back to the unlisted rate | a stale OUT is silently cleared | tier carried forward with `avail_tier_stale`; OUT_D swaps at any age |
| D4 | Phase uses ±15 min "tipping", which conflicts with CLA-556's kick/live; a leg 5 min after start is "tipping" in one and "live" in the other | cross-brief counts disagree | single v2 convention |
| D5 | Naive and aware datetimes are mixed without a guard (TypeError at runtime) | crash | `_utc()` normaliser |
| D6 | No placement-path or ask-source field | the main failure path (§3.4) is invisible | `placement_path`, `ask_source`, `ask_proxy` |
| D7 | SWAP threshold 0.40 sits between Q_FRESH at tip − 60 (0.45) and at placement (about 0.36) | would swap players who mostly play | swap set by tier, not threshold; Q_FRESH → CONFIRM |
| D8 | NHL and MLB have constant void priors, so SWAP can never fire even after a lineup capture lands | dead rule | `NOT_IN_LINEUP` keys ready |

## 7. Promotion criteria

1. **SSX2-0 (route every ticket through a recording path)** is a process control, not a research promotion. Evidence: listed NBA players appear on 27% of off-placer tickets vs 3.2% of placer tickets. It needs Blaine's yes, because it changes how manual tickets are placed. Nothing here edits the placer.
2. **`ask_proxy` in post-mortems** is allowed for ticket- and sport-level aggregates when the rolling-month walk-forward leg-weighted error stays within ±0.5 pp and the MAE within 1.5 pp (current: +0.2 pp, 1.1 pp). It must never feed selection, sizing or a per-leg verdict.
3. **Void table (MUST_SWAP / CONFIRM)**: forward on unsealed slates, at least 30 voids and at least 10 distinct listed player-games at placement, void Brier z ≤ −3.0 against a constant, and swapped-in legs hitting within 1 pp of their mid. Today: 1 player-game.
4. **Any accuracy rule from source status**: forward t ≥ 3.0 on single contracts with an untouched holdout. None qualifies, and the family stays closed for accuracy in all six sports: freshness (CLA-182/209/272/553), coverage (CLA-556), and path (this brief).
5. Nothing goes into live tickets, Dabble slips or model code until Blaine has seen it and said yes.

## 8. Actions (none executed)

| # | Action | Lane | Cost | Value |
|---|---|---|---|---|
| B1 | Manual-entry adapter: Blaine's or Grok's hand-built tickets pass their legs through a GET-only check that writes per-leg asks, order time and ESPN tier before or right after the order | ops, needs Blaine | small | restores the availability check on the 27% of off-placer NBA tickets that carried a listed player; makes NFL/NCAAF gradable |
| B2 | Add `ask_proxy` and `placement_path` to the loss-autopsy / post-mortem pipeline (research copy only) | Claude research | jq only | 3,485 ask-less ticket-legs become aggregate-gradable |
| B3 | Back-fill true leg asks for December off-placer tickets from Kalshi public market history at the UUIDv7 order time (GET only; whether that endpoint needs credentials is unverified here) | research, after Blaine okays the API call | small | replaces the proxy with real asks for the 45 December tickets |
| B4 | Fix D1–D8 in any implementation of the CLA-553 board (§5.3 v2) | research | none | avoids a dead NFL swap and a permanent NHL hold |
| B5 | Close CLA-553 A2 ("placer writes NCAAF asks") as misdirected; keep A3–A5 (NHL lineup, MLB lineup card, NFL inactives captures) | queue hygiene | none | |
| B6 | Re-score the void table forward once Dec 27+ results are released for research | research | jq only | first real placement-time test with more than one listed player-game |

## 9. Multiple-testing ledger, limitations, files

**Looks added: 17.**
- P8: 7 month × path cells and 3 differences.
- P11: 1 ticket-share test.
- P12: 1 NFL status test.
- P13: 3 sports plus 1 pooled void test.
- P10: 1 table-vs-constant score.

The proxy walk-forward (P7) is a measurement check, not an edge test. **Promotions: 0.** Family running total with CLA-553: 58 looks.

Limitations:
- "Off-placer" is inferred from the absence of any recorded leg ask. Tags (`U_`, `untracked_`, `blaine_manual_`) and empty placement sources support it, but a placer ticket whose record was lost would be misclassified. In December, 13 tickets have only a fill row as source.
- The price proxy is ticket-level and assumes the maker markup per leg is stable. It drifted from 0.0188 in October to 0.0135 in December, so refit it monthly. Eleven tickets with inconsistent fill prices were dropped, and 30 of 45 December off-placer tickets had no usable price.
- The listed-tier finding is NBA only, Dec 3–26, with 20 listed legs on 15 player-games. Ticket z ≈ 5.3 assumes independent tickets; same-day tickets share players, so the true evidence is weaker.
- Void kinds come from CLA-461 (`vk`). "Left in Q2" voids for a Doubtful player imply the player started. How Kalshi rules decide when a player who appears counts as void was not checked (no web access).
- The calibration table in §3.7 is unclustered.

Files:
- Report: `research/claude_architect/reports/cla-577_cross_sport_transfer_follow_through_on_report_cla_553_cross.md`
- Scripts and extracts: `research/claude_architect/reports/CLA-577_scripts/` (`README.md` P1–P15, `lg_meta.jsonl`, `ticket_px.jsonl`, `tickets.jsonl`)
- Reused: `CLA-461_scripts/tl3.jsonl`, `CLA-370_scripts/nfl_legs_labeled.jsonl`, `CLA-556_scripts/fb_phase2.jsonl`, CLA-300 tip − 60 tiers
