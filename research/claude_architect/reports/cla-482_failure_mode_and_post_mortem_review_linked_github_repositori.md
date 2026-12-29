# CLA-482: Failure-Mode and Post-Mortem Review of the Linked GitHub Repositories (ranked by best thread score)

Claude Architect, worker 4. Written Dec 27, 2026, 11:21 PM–11:40 PM PT. This is research only: no bet, RFQ, order, production edit, daemon action or git operation was made. No SQLite database was opened. Every input row is dated Dec 26, 2026 or earlier, so the Dec 27+ holdout stays sealed.

Scope: NBA, NFL, NHL, NCAAB and NCAAF. The panel has 6 NCAAF legs and no MLB legs, because December has no MLB games. No soccer, tennis or UFC rows were used.

---

## Executive summary

The GitHub section of `research/discovery/reddit_alpha/catalog.md:628–703` lists 74 repository and gist links. Earlier briefs settled their ideas as pricing or selection rules: CLA-203, CLA-293 and CLA-391 found no leg-selection signal, and CLA-473 found model-edge selection null. This brief does something different. It points the repositories' best-documented **failure modes** back at our own settled tickets. The main one is the sports-quant reviewer's finding of "hindsight bin selection plus ranking leakage". The others are Bernoulli's "meltdown" clustering, oddsquant's dropping-odds steam, and the "bet only when the top 3 agree" consensus rule.

Panel: 9,481 placed ticket-legs on 232 tickets, Dec 3–26 (`CLA-473_scripts/pl473.jsonl`). That reduces to 223 complete tickets and 4,545 unique two-sided legs with a bid of at least 30c.

1. **Our own standing cuts are hindsight bins on two slates.**
   - Unique legs, against the Kalshi mid, walk-forward: none of the 12 flag families tested reached z ≤ −2 on the data available *before* any slate (§3.1). The exception is WIDE5, which reached z −2.01 on Dec 25 and then ran +0.6 pp on the 115 legs after that.
   - P96 (*PROT YES under 96c) reads −3.9 pp, z −1.85, on 640 unique legs. Every one of them is from Dec 21 or later.
   - The 23 ticket rescues credited to P96 (exact random-drop null 5.82) come from only **17 distinct miss sets on 3 dates**. Clustered by slate, the excess over the null is 17.18 tickets with **t = 1.52 over 15 dates**, and 16.7 of the 17.18 fall on Dec 25–26 (§3.2).
   - STAND3 (all three standing cuts) gives t 1.45. B85 is the only cut spread over many dates: t 2.20, with excess on 6 slates.
   - The cuts stay in place: they are cheap and point in the right direction. But the "rescue count against the null" statistic treats tickets as independent when they share legs. It overstates the evidence about fourfold.
2. **A walk-forward class "booster" selector would have bought a sign flip first** (§3.3).
   - ALT_SPREAD_NO legs (after the standing cuts) ran +11.3 pp over the mid on Dec 3–18 (35 legs, z 3.07). They then ran **−9.9 pp on Dec 19–26 (99 legs, z −1.98)**.
   - A selector that adopted classes only from earlier dates picked ALT_SPREAD_NO on Dec 21 and lost 10.1 pp on that day's 42 legs. This is the sports-quant failure reproduced on our own legs.
   - The same selector's one durable pick was **TAIL_TOTAL_NO**, adopted Dec 22 onward: **+9.2 pp over the mid on 52 out-of-sample legs, z 2.86**. On S3-compliant tickets the class ran 14 misses against 33.0 expected over 196 placed ticket-legs.
   - Dropping tail-total NO legs would have rescued 0 tickets (null 1.72). They are the strongest leg class we place. This supports the standing order's "vetted extreme tail-total booster" and gives z just under the promotion bar of 3.
3. **"Meltdown" games are not the problem; same-player stacks are** (§3.4).
   - Misses by *different* players in the same game co-occur at 1.14× independence (311 games, z 0.76). After the standing cuts the ratio is 0.92.
   - Misses on the *same player* co-occur at **2.13× independence (1,114 player-game units, z 3.88)**: NBA 1.83 (z 2.6), NCAAB 4.89 (z 2.56), NFL 2.63 (z 1.91), NHL 1.17.
   - But a one-leg-per-player cap inside a ticket would have rescued **0 tickets against a null of 0.11**. After the standing cuts it rescues 2 against 0.82.
   - For an all-or-nothing parlay, positive miss correlation *raises* P(all hit) above the product of the mids. The real cost is exposure: one player's bad night kills every ticket that carries him. The fix belongs in the wave exposure ledger (player = one exposure key), not in a per-ticket veto. This fits the standing rule: switch player rather than drop to a tighter rung.
4. **Consensus ("only bet when the top 3 agree") is null** (§3.5). On 1,045 standing-compliant unique legs with two model probabilities:
   - both models above the mid: +2.6 pp (543 legs);
   - both below: +2.4 pp (233 legs);
   - split: −0.6 pp (269 legs).

   Agreement adds nothing over the mid.
5. **Dropping odds after placement explain almost none of the losses** (re-used from CLA-473). Legs that fell 3c or more after placement number 176 placed ticket-legs. Dropping them rescues 0 tickets (null 0.20). That is post-placement information anyway, so it cannot be a pre-bet rule. This matches oddsquant's finding that dropping odds are already priced.
6. **Dabble 16** (§3.6): 844 graded legs on 67 slips hit 66.6% against a model 67.1%. Same-game misses co-occur at 1.22× (228 slip-games, z 0.65), and slip-level dispersion is 1.05 (z 0.36). There is no same-game meltdown to engineer around. Dabble accuracy is a leg-probability problem, not a correlation problem.
7. **Dollars (hindsight replay at the 0.881 fill factor, §4).**

   | Rule set | Stake replayed | Replay gross | Expected gross at mid |
   |---|---:|---:|---:|
   | As placed | $415.85 | $6.45 | $215.77 |
   | STAND3 | $405.67 | $309.91 | $260.32 |
   | STAND3 + drop game-line legs | $404.22 | $326.81 | $262.21 |

   The extra $16.90 from dropping game-line legs is a two-slate hindsight number, worth only +$1.89 in expectation. It is a shadow flag, not a rule.

**What to change (spec only, nothing promoted):**
- **(F1) Audit fix.** Every post-mortem rescue claim must also report distinct miss sets, date-clustered t, and the share of the top-two dates. Adopt it now: it changes reporting, not tickets.
- **(F2)** Tail-total NO stays the preferred booster class and goes to a paper forward test on the sealed holdout.
- **(F3)** Game-line legs get a shadow `UNPROVEN` flag.
- **(F4)** The wave exposure ledger counts each player as one exposure key.
- **(F5)** Consensus and form rules stay out.

---

## 1. Topic, scope and what is new

### 1.1 The section

`catalog.md:628–703` ranks 74 GitHub and gist links by the best score of the Reddit thread that linked them. The score adds 5 points just for containing a GitHub link. In-scope repositories by failure mode:

| # | Repository (thread score) | Sport | Documented idea or failure | Our analogue tested here |
|---|---|---|---|---|
| 1 | thadhutch/sports-quant (57.38) | NFL | 50-model walk-forward O/U ensemble; bet only when the top 3 agree; a commenter found **ranking leakage and hindsight bin selection** | §3.1–3.3 hindsight audit of our own cuts and classes; §3.5 consensus |
| 2 | enzo111-qcoder/football-market-residual-quant (53.87) | soccer, out of scope | Market-implied baseline plus residual; ML failed to beat the line | Pattern only: the mid is the baseline throughout. No soccer data used. |
| 3 | Murray2061/Bernoullis-on-the-Mound (45.25) | MLB | Entropy classes Zen / Drama / **Meltdown** for pitcher outcomes | §3.4 game and player meltdown clustering (no MLB legs in December) |
| 4 | celal-ay/oddsquant-football-clv-sample (39.37) | soccer, out of scope | Do **dropping odds** beat the vig? | Re-used CLA-473 post-placement move test (§3.7) |
| 5–7 | mlb-elo-demo, playerElo (34.48) | MLB | Player Elo / form | CLA-391 settled: null |
| 8 | Manometer-bet/manometer-agent (33.32) | any | Extension that auto-places bets | §3.2 rescue accounting; CLA-293/391 wave duplicates |
| 9 | parlayparlor/nba-prop-prediction-model (32.21) | NBA | Prop model | CLA-473 settled: model-edge null |
| 10, 30 | Pitcher-Deception-Score, fatigueDetector | MLB | Statcast fatigue / deception | No December MLB legs; not testable |
| 26 | JCL80/hotstreakfront (23.43) | NBA | Heat-check streaks | CLA-391 settled: null |
| 36 | mattabets/NBA-Prop-Model (19.55) | NBA | Prop model | CLA-473 settled |
| others | nba_api, nba-sql, statsapi, scrapers | — | Data tooling | Not a leg rule |

Soccer and tennis repositories (statsbomb, tennis_atp and the two football ones) are listed only to say they are excluded. Prediction-market tooling (pmxt, polymarket-wallet-auditor, OpenPoly) is execution tooling and is not tested.

### 1.2 Already settled (not re-run)

- CLA-203, CLA-293, CLA-391: repository recipes, the selection audit, hot-hand record and L20 form are null against the mid. A same-day leak fakes +5.6 pp. Wave overlap costs the chance of cashing any ticket, not expected dollars.
- CLA-473: model-edge drops rescue below the random-drop null. On placed legs, `p_engine < ask` is the *PROT under 96c haircut itself.
- CLA-474: the YES-under-96c veto equals P96 ∪ unprotected-YES, leg for leg. 952 placed YES legs had no ask at placement.

### 1.3 New here

1. Walk-forward **discoverability** of each standing cut: would it have been adopted from earlier data, and did it hold afterwards?
2. **Rescue de-duplication**: distinct miss sets and a date-clustered t for ticket-rescue claims.
3. A walk-forward **class booster selector** (the sports-quant failure on our own legs).
4. **Co-miss clustering** within games and within players (meltdown), with the parlay-direction caveat and a per-ticket cap counterfactual.
5. **Consensus** of two model sources against the mid.
6. A Dabble 16 same-game check.
7. Incremental two-sided ticket counterfactuals after the standing cuts, with dollars.

---

## 2. Data and methods

| Input | Rows | Use |
|---|---:|---|
| `reports/CLA-473_scripts/pl473.jsonl` (built from CLA-453 placed legs joined to CLA-286 tracker flags) | 9,481 ticket-legs, 232 tickets, Dec 3–26 | All Kalshi passes |
| `reports/CLA-088_scripts/legs_u.jsonl` (`in16 == true`, `pf` and `hit` present) | 844 legs, 67 slips | Dabble pass |
| `research/discovery/reddit_alpha/catalog.md:628–703` | 74 links | Topic map |

Definitions (all fields from `pl473.jsonl`):

- `y`: leg result (1 = hit). `a`: ask at placement. `b`: bid. `mid`: (bid + ask) / 2 at placement. `w`: width in cents. `cls`: leg class. `unit` = game + player. `game`: event key. `ticket`: order id. `d`: slate date. `ts`: placement time.
- Unique leg: the first placement of each `ticker|side`, with `mid` present and `b ≥ 0.30`. Empty books give meaningless mids (CLA-473 trap). Result: 4,545 legs.
- S3 (standing cuts):
  - P96 = `cls == PROT_FLOOR_YES and a < 0.96`;
  - STDYES = `cls == STD_PROP_YES` (unprotected YES prop);
  - NCAAB = `sport == ncaab`.
- Calibration statistic: gap = mean(y − mid). SE is game-clustered: sqrt(Σ_game (Σ(y − mid − gap))²) / n. z = gap / SE.
- Exact random-drop null: for a ticket with n legs and M misses, randomly dropping k legs removes every miss with probability Π_{i<M} (k − i)/(n − i). It is 0 if k ≥ n (CLA-473).
- Co-miss ratio for a group G with miss indicators m_i and q_i = 1 − mid_i:
  - observed pairs O = M(M − 1), where M = Σ m_i;
  - expected E = (Σ q_i)² − Σ q_i²;
  - ratio = ΣO / ΣE;
  - z = mean(O − E) / (sd(O − E)/√groups).

  Under independence O and E agree in expectation. Cross-player within game = game pairs minus within-player pairs.
- Every number came from a single-line inline `jq` program (§11). `python3` was refused in this runner, so the prototype (§7) was **not executed**.

---

## 3. Results

### 3.1 Hindsight audit: would our cuts have been found before we used them?

For each flag F and each slate d, the pre-d statistic uses unique flagged legs with date < d. "Adopt" means the first d with pre-d n ≥ 100 and z ≤ −2 (or ≤ −3).

| Flag | Unique legs | Full gap pp (z) | Dec 3–18 | Dec 19–26 | Adopted at z ≤ −2? | After adoption |
|---|---:|---|---|---|---|---|
| P96 (*PROT YES < 96c) | 640 | −3.9 (−1.85) | none (starts Dec 21) | −3.9 (−1.85) | never | — |
| STDYES | 641 | −1.4 (−0.84) | +0.1 (0.08) | −4.7 (−1.34) | never | — |
| NCAAB | 501 | −2.5 (−1.16) | −3.1 (−1.29) | +1.2 (0.32) | never | — |
| B85 (ask < 85c) | 1,211 | −1.6 (−1.08) | −1.1 | −2.3 | never | — |
| WIDE5 (width ≥ 5c) | 579 | −3.3 (−1.75) | −11.4 (−2.25; 54 legs) | −2.5 (−1.23) | **Dec 25** (pre z −2.01) | **+0.6 (0.16), 115 legs** |
| K85 (κ < 0.85) | 1,014 | −2.1 (−1.64) | −4.5 | −1.5 | never | — |
| E3 (model ≥ mid + 3c) | 825 | −1.0 (−0.56) | −1.3 | −0.3 | never | — |
| TOTAL_FLOOR_YES | 262 | −2.3 (−0.63) | −4.3 | +1.9 | never | — |
| MONEYLINE_YES | 44 | +0.2 | +3.2 | −7.9 | never | — |
| ALT_SPREAD_NO | 331 | −2.0 (−0.91) | +1.7 | −7.7 (−1.92) | never | — |
| PROP_CEILING_NO | 2,311 | **+1.6 (1.94)** | +0.9 | +2.4 (2.22) | n/a (positive) | — |
| TAIL_TOTAL_NO | 180 | +1.8 (0.59) | −7.2 (incl. NCAAB) | **+8.3 (3.52)** | n/a (positive) | — |

Findings:

1. On unique legs against the mid, no standing cut would have cleared a pre-registered z ≤ −2 before it went live. P96 has existed only since Dec 21. STDYES was +0.1 pp in the first half and only turned negative in the second. NCAAB was negative in the first half and positive in the second.
2. The one flag that did trigger, WIDE5 on Dec 25, then ran +0.6 pp. This is exactly the sports-quant failure mode: a bin chosen because it looked bad in the past, then neutral going forward.
3. The cuts were justified by ticket-level rescues (CLA-410 to CLA-474), not by leg calibration. §3.2 shows that statistic is much weaker than its headline.

### 3.2 Rescue accounting: what "23 rescued vs 5.82 null" is really worth

Rescue = a ticket that lost as placed, in which every kept leg hit, and the rule dropped at least one miss.

| Rule | Rescued | Null | Distinct miss sets | Distinct miss legs | Slates with rescues | Date-clustered excess (t, 15 dates) | Excess from top 2 dates |
|---|---:|---:|---:|---:|---|---|---|
| P96 | 23 | 5.82 | 17 | 40 | Dec 21, 25, 26 | 17.18 (**t 1.52**) | 16.69 (Dec 25: 8.41, Dec 26: 8.28) |
| STAND3 | 31 | 12.10 | 25 | 67 | 7 slates | 18.90 (**t 1.45**) | 19.05 |
| STDYES | 4 | 2.26 | 4 | 10 | Dec 10, 25, 26 | — | — |
| NCAAB | 4 | 3.49 | 4 | 17 | Dec 3, 4, 8 | — | — |
| WIDE5 | 7 | 2.58 | 4 | 11 | Dec 8, 23, 25 | — | — |
| B85 | 24 | 13.41 | 21 | 80 | 8 slates | 10.59 (**t 2.20**) | 3.92 + 2.91 |

Findings:

1. Tickets on the same slate share legs (CLA-293: 72% of losing tickets held a miss shared with another ticket). Twenty-three P96 rescues therefore carry the information of about 17 miss sets drawn from 2 slates. The leave-one-date-out minimum excess is 8.77 tickets, which is still positive. So the direction holds, but it rests on two nights.
2. B85 has the most evenly spread evidence of any cut, with excess on 6 slates. Its leg-level gap is still only −1.6 pp (z −1.08), and CLA-473 found its dollar replay worse (median multiplier 6.3).
3. **Fix F1 (audit, adopt now):** a rescue claim is reportable only with (a) distinct miss sets, (b) date-clustered t over all slates, and (c) the top-two-date share. Rules with top-two share > 0.8 are labelled `TWO_SLATE`. P96 and STAND3 are `TWO_SLATE` today.

### 3.3 Walk-forward class selector: the sports-quant trap on our own legs

Selector: on slate d, among S3-compliant unique legs, mark a class as a booster if its pre-d record has n ≥ 30, gap ≥ +2 pp and z ≥ 2. Out-of-sample legs are scored on d.

| Adopted | From | Out-of-sample legs | Hit | Mid | Gap pp | z |
|---|---|---:|---:|---:|---:|---:|
| ALT_SPREAD_NO | Dec 21 only | 42 | 76.2 | 86.3 | **−10.1** | −1.40 |
| TAIL_TOTAL_NO | Dec 22–26 | 52 | 92.3 | 83.1 | **+9.2** | 2.86 |
| PROT_FLOOR_YES (≥96c after S3) | Dec 24–26 | 48 | 100 | 95.3 | +4.7 | — (no misses) |
| All selected | | 142 | 90.1 | 88.2 | +2.0 | 0.73 |
| Not selected | | 2,621 | 88.2 | 86.6 | +1.5 | 2.11 |

Class stability after S3:

| Class | Dec 3–18 | Dec 19–26 | By sport |
|---|---|---|---|
| ALT_SPREAD_NO | +11.3 pp (35, z 3.07) | **−9.9 pp (99, z −1.98)** | NBA −3.9 (90), NHL −8.8 (35), NFL +7.7 (9) |
| TAIL_TOTAL_NO | +3.8 pp (34, z 0.66) | **+9.8 pp (81, z 4.01)** | NBA +7.5 (80, z 2.48), NHL +7.7 (28, z 1.63), NFL +15.7 (7) |
| PROP_CEILING_NO | +0.9 pp (1,326) | +2.4 pp (985, z 2.22) | NBA +1.7, NHL +1.4, NFL +1.0 |

ALT_SPREAD_NO misses concentrated on Dec 21 (10 against 5.8 expected) and Dec 23 (11 against 5.7).

Findings:

1. The selector's first pick was a class that had just reached z 3.07 on 35 legs, and it then lost 10 pp. Booster classes chosen by their past record are a coin flip at this sample size. The selected-minus-rest difference is +0.5 pp.
2. TAIL_TOTAL_NO is the exception: positive in both halves, in NBA and in NHL, and +9.2 pp out of sample. It is still below the forward t ≥ 3.0 bar and was found after looking at 9 classes. Bonferroni for 9 classes on the full-period z 3.35 gives p ≈ 0.007.
3. **Fix F2:** keep tail-total NO as the preferred independent booster class (standing order) and paper-test it on single contracts over the sealed Dec 27+ slates (§8).
4. **Fix F3 (shadow):** flag game-line legs (ALT_SPREAD_NO, TOTAL_FLOOR_YES, MONEYLINE_YES, SPREAD_YES) as `UNPROVEN` in the pre-bet audit output. No veto: §4 shows the gain is not distinguishable from the null.

### 3.4 Meltdown: do misses arrive together?

Unique legs with b ≥ 0.30:

| Grouping | Groups | Observed co-miss pairs | Expected (independent at mid) | Ratio | z |
|---|---:|---:|---:|---:|---:|
| Cross-player, same game, all | 311 games | 3,252 | 2,843.8 | 1.14 | 0.76 |
| — NBA | 94 | 2,308 | 2,168.9 | 1.06 | 0.33 |
| — NHL | 59 | 278 | 259.4 | 1.07 | 0.27 |
| — NFL | 12 | 642 | 389.9 | 1.65 | 0.79 |
| — NCAAB | 146 | 24 | 25.7 | 0.93 | −0.20 |
| — Dec 3–18 | 212 | 812 | 805.2 | 1.01 | 0.06 |
| — Dec 19–26 | 99 | 2,440 | 2,038.6 | 1.20 | 0.77 |
| — after S3 | 160 | 1,078 | 1,169.6 | 0.92 | −0.65 |
| **Same player (unit)** | 1,114 units | **406** | **190.3** | **2.13** | **3.88** |
| — NBA | 834 | 272 | 148.5 | 1.83 | 2.60 |
| — NCAAB | 131 | 74 | 15.1 | 4.89 | 2.56 |
| — NFL | 63 | 52 | 19.8 | 2.63 | 1.91 |
| — NHL | 86 | 8 | 6.8 | 1.17 | 0.31 |

Ticket counterfactual, one leg per player per ticket (keep the highest-mid leg):

| Panel | Tickets with a stacked player | Legs dropped | Dropped misses | Passed winners (dropped hits) | Dropped-leg hit rate | Rescued | Null |
|---|---:|---:|---:|---:|---:|---:|---:|
| As placed | 77 of 223 | 835 | 176 | 659 | 78.9% | **0** | 0.11 |
| After S3 | 54 of 214 | 284 | 47 | 237 | 83.5% | 2 | 0.82 |

Findings:

1. Game "meltdowns" across players are not a measurable failure: 1.14×, z 0.76, and 0.92× after S3. This agrees with CLA-348 and CLA-087.
2. Same-player legs do miss together (2.13×, z 3.88). For an all-hit parlay this *raises* P(all hit) relative to Π mid, so it is not a reason to cap stacks inside a ticket. The cap rescues nothing (0 vs 0.11).
3. The cost appears across tickets. A player's bust removes every ticket carrying any of his legs, which is the CLA-391 overlap cost with the player rather than the leg as the unit. **Fix F4 (spec):** the G4 wave caps from CLA-391 (leg on at most max(2, ⌈N/3⌉) tickets, top exposure ≤ 50% of wave dollars) are computed per `player_exposure_key` = unit, not per ticker.
4. NCAAB same-player stacking (4.89×) is another reason the NCAAB exclusion stays.
5. CLA-481, written the same evening on the top-120 thread topic, also reports same-player pairs at 2.13×. It used the same panel family, so this is a consistency check, not an independent replication.

### 3.5 Consensus: "only bet when the top 3 agree"

S3-compliant unique legs (2,763). Two-source subset: 1,045 legs where both `cpt` (true cal_p) and `mp` (model p) exist.

| Subset | n | Hit | Mid | Gap pp | z | Brier vs mid |
|---|---:|---:|---:|---:|---:|---:|
| All S3-compliant | 2,763 | 88.3 | 86.7 | +1.6 | 2.21 | 0.09838 |
| — mid ≥ 90 | 1,009 | 94.6 | 92.7 | +1.9 | 2.56 | 0.05069 |
| — mid 85–90 | 902 | 89.1 | 87.5 | +1.7 | 1.55 | 0.09688 |
| — mid < 85 | 852 | 79.8 | 78.8 | +1.0 | 0.66 | 0.15645 |
| Both models ≥ mid | 543 | 86.7 | 84.2 | +2.6 | 1.55 | 0.10947 |
| Both models < mid | 233 | 92.3 | 89.8 | +2.4 | 1.09 | 0.06988 |
| Split | 269 | 87.0 | 87.6 | −0.6 | −0.28 | 0.10645 |
| Both ≥ mid + 3c | 140 | 79.3 | 77.8 | +1.5 | 0.39 | 0.15872 |
| Both ≤ mid − 3c | 64 | 90.6 | 91.8 | −1.2 | −0.32 | 0.08321 |

Findings:

1. Agree-up minus agree-down is +0.2 pp. Consensus of our model sources carries no information beyond the mid. This repeats CLA-473's E3 null from the agreement side.
2. Once S3 legs are removed, compliant legs beat the mid by +1.6 pp (z 2.21), and by +1.9 pp at mid ≥ 90. The standing cuts leave a calibrated-to-slightly-conservative pool, consistent with the CLA-473 finding (+1.8 pp, z 2.6).

### 3.6 Dabble 16

844 graded legs on 67 slips, Oct–Dec (`CLA-088_scripts/legs_u.jsonl`, `in16`). Some slips lose legs to a null `pf`.

| Check | Value |
|---|---|
| Hit vs model `pf` | 66.6% vs 67.1% |
| Mean expected misses per slip | 4.14 |
| Slips with 0 misses | 3 of 67 |
| Same game within slip | 228 groups, ratio 1.22, z 0.65 |
| Slip-level dispersion (pairs) | ratio 1.05, z 0.36 |

The Dabble legs are calibrated to their model on average and do not cluster by game. The path to 16-of-16 is higher per-leg probability, not decorrelation. At a 67% average, P(16 of 16) ≈ 0.67^16 ≈ 0.0017. Each +1 pp on every leg multiplies that by about 1.27. Three slips had no misses, against an expected 67 × 0.0017 ≈ 0.11. Those three are probably slips with much higher average `pf`, or archive rows with mixed payout conventions (CLA-112 trap). This is not checked further here.

### 3.7 Dropping odds after placement (oddsquant analogue, re-used from CLA-473 p1/p2)

| Flag (after placement, uses later information) | Unique legs | Gap pp (z) | Ticket rescues vs null |
|---|---:|---|---|
| FALL3: last tracked mid ≥ 3c below placement mid | 89 | −3.2 (−0.84); Dec 19–26 +0.1 | 0 vs 0.20 |
| RISE12: mid rose 1–2c | 649 | +1.1 (0.80); Dec 19–26 +3.4 (1.99) | 2 vs 3.68 |

Post-placement moves are rare among the losses and are not a pre-bet signal. This agrees with the standing finding that early placement after injury checks is safe.

### 3.8 Passed winners in the unplaced universe (re-used from CLA-473 p11)

Tracker legs at 85–98c with tight quotes, Dec 3–26: 13,193 legs, hit 90.1 vs mid 90.0. Unplaced core legs without a model flag: 5,857 legs, +0.1 pp. The unplaced pool is calibrated, so no class of systematically missed winners exists to harvest. The passed-winner side of the ledger is the 3,057 hits dropped by STAND3 (CLA-473 p2), not unplaced legs.

---

## 4. Two-sided ticket counterfactuals

### 4.1 Incremental rules after S3 (214 tickets with S3-compliant legs; 32 would have been all-hit)

| Rule (dropped in addition to S3) | Tickets affected | Legs dropped | Dropped misses | Expected misses at mid | Passed winners | Rescued | Null | Rescue slates |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| ALT_SPREAD_NO | 79 | 223 | 45 | 38.7 | 178 | 3 | 2.22 | Dec 21 |
| TOTAL_FLOOR_YES | 48 | 113 | 16 | 17.0 | 97 | 1 | 0.72 | Dec 23 |
| MONEYLINE_YES | 22 | 28 | 11 | 7.2 | 17 | 0 | 0.28 | — |
| All game-line legs | 84 | 376 | 75 | 65.4 | 301 | 9 | 5.53 | Dec 21, 23, 26 |
| B85 | 140 | 1,206 | 270 | 273.7 | 936 | 22 | 16.60 | 7 slates |
| WIDE5 | 72 | 475 | 56 | 86.9 | 419 | 2 | 2.09 | Dec 23 |
| **TAIL_TOTAL_NO** | 67 | 196 | **14** | **33.0** | 182 | **0** | 1.72 | — |

### 4.2 Dollar replay (hindsight; stake × Π(1/ask kept) × 0.881 on all-hit kept sets)

| Rule set | Emptied tickets | Staked | Replay wins | Wins at ≥ 5x | Replay gross | Expected gross at mid | Median multiplier |
|---|---:|---:|---:|---:|---:|---:|---:|
| As placed | 0 | $415.85 | 1 | 0 | $6.45 | $215.77 | 218.2x |
| STAND3 | 9 | $405.67 | 32 | 10 | $309.91 | $260.32 | 21.8x |
| STAND3 + game-line | 10 | $404.22 | 40 | 10 | $326.81 | $262.21 | 17.5x |
| STAND3 + game-line + B85 | 49 | $351.16 | 52 | 1 | $185.89 | $231.21 | 6.3x |

The STAND3 row reproduces CLA-473 p12 exactly ($309.91 and $260.32), which checks the pipeline.

Readings:

1. As placed, $415.85 returned an expected $215.77 at the mid. That is a 48% expected loss before any luck. The leg mix, not luck, lost the money. STAND3 lifts expected gross by $44.55.
2. Adding the game-line drop is worth +$1.89 in expectation, so it is not a real fix yet (F3 stays shadow). B85 lowers expected gross by $31.00: it trades high-multiplier tickets for many small, likely ones.
3. Tail-total NO legs carried 14 misses against 33 expected. Removing them would have cost tickets. Keep them.

### 4.3 One-miss tickets (CLA-473 p9)

13 tickets lost by exactly one leg:

- 9 of the 13 sole killers were S3 legs.
- One 90c `KXNBAREBPROT` rebound floor on Dec 25 killed 4 of them.
- The other 4 killers were PROP_CEILING_NO legs at 86–90c.

No tail-total leg was a sole killer. The only game-line killers were two NCAAB legs, which S3 already removes.

---

## 5. Fixes, by priority area

| Area | Failure found | Fix | Status |
|---|---|---|---|
| Pre-bet / post-mortem auditing | Rescue counts treat shared-leg tickets as independent; two-slate evidence presented as 4× null | **F1**: report distinct miss sets, date-clustered t, top-two-date share; label `TWO_SLATE` when share > 0.8 | Reporting change; adopt in research reports now |
| Independent extreme tail-total boosters | Correctly favoured; strongest class (+9.2 pp OOS, 14 vs 33 misses) | **F2**: keep as preferred booster; paper forward test on single contracts | Not promoted (z 2.86 < 3) |
| Game-line spread/total/ML legs | ALT_SPREAD_NO sign flip −9.9 pp late; selector bought it | **F3**: shadow flag `UNPROVEN`; no veto | Shadow only |
| Protected star floors | P96 holds on direction (−3.9 pp, leave-one-date-out excess 8.77) but `TWO_SLATE` | Keep P96 and *PROT 96c+ rule; forward test on sealed slates | Standing rule unchanged |
| Right-tail breakouts / stacks | Same-player misses 2.13×; per-ticket cap rescues 0 | **F4**: count player as the exposure key in G4 wave caps; switch player rather than tighten rung | Spec |
| Combo multiplier efficiency | B85 halves expected gross; game-line drop is +$1.89 expected | Do not add B85; leave multipliers to rung rules | — |
| Dabble 16 | No same-game clustering; calibrated legs at 67% | Raise per-leg p (each +1 pp ≈ ×1.27 on P(16/16)); no correlation rule | — |
| Model consensus / form | Agree-up = agree-down | **F5**: never select on agreement or form | Closed |

---

## 6. Worked example (structure only, no Dec 27+ results opened)

Suppose a 100x Kalshi ticket candidate built from a pool with 14 S3-compliant legs: 6 *PROT floors at 96c+, 4 PROP_CEILING_NO at 88–93c, 2 TAIL_TOTAL_NO (NHL Over 9.5 NO at 90c, NBA Over 260.5 NO at 88c), 1 ALT_SPREAD_NO at 87c, and 1 second leg on a player already carried (rebounds floor 96c beside his points floor 97c).

- Pre-bet audit output: the ALT_SPREAD_NO leg gets `gameline_unproven = true` (shadow). The stacked player gets `same_player_stack = true`. The ticket ships unchanged because neither is a veto.
- The wave ledger reads `player_exposure_key`. If the same player already sits on ⌈N/3⌉ tickets in the wave, the placer switches to another player's 96c+ *PROT floor rather than a tighter rung on the same player (standing rule).
- After settlement, the post-mortem records each miss with its flags. Any rescue claim is reported with distinct miss sets and date-clustered t (F1).

Stakes stay as Blaine sets them, in dollars (for example $2.50 per ticket). Nothing here changes a stake.

---

## 7. Prototype and shadow schema

### 7.1 Prototype

`reports/CLA-482_scripts/cla482_postmortem_audit.py` is stdlib-only and **not executed**, because the runner refused `python3`. Its first run should be:

```
python3 -I research/claude_architect/reports/CLA-482_scripts/cla482_postmortem_audit.py --selftest
```

That run must print `selftest ok`. The self-test asserts the jq golden values from this report:

- P96: 23 rescued, null 5.82, 17 distinct miss sets;
- STAND3: 31 rescued, null 12.10;
- game-line after S3: 9 rescued, null 5.53;
- TAILNO after S3: 0 rescued, null 1.72;
- 406 same-player and 3,252 cross-player co-miss pairs;
- selector: 142 out-of-sample selected legs.

Core logic (abridged from the file):

```python
def rescue_audit(rows, rule, after_s3=False):
    for legs in tickets(rows, after_s3):            # complete tickets only
        drop = [r for r in legs if f(r)]; keep = [r for r in legs if not f(r)]
        m = misses(legs); p0 = null_p(len(legs), m, len(drop)) if keep else 0
        hit = drop and keep and all_hit(keep) and any_miss(drop)
        per_date[d] += (hit, p0); miss_sets.add(tuple(sorted(missed(drop))))
    x_d = rescued_d - null_d                         # one value per slate
    return rescued, null, len(miss_sets), sum(x_d), t(x_d), top2_share(x_d)

def comiss(unique_legs):                             # O = M(M-1), E = (Σq)^2 - Σq^2
    same_player = zt([pairs(g) for g in by_unit if len(g) >= 2])
    cross = zt([pairs(game) - Σ pairs(unit in game) for game in by_game])

def class_selector(rows):                            # adopt only from dates < d
    up_d = {c : n_pre >= 30 and gap_pre >= +2pp and z_pre >= 2}
```

### 7.2 Shadow schema `cla482.pm_audit.v1` (one row per unique placed leg; research output only)

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `"cla482.pm_audit.v1"` |
| `slate_date` | date | Slate date (PT) |
| `ticker`, `side` | str | Kalshi market and side |
| `sport` | str | nba / nfl / nhl / ncaab / ncaaf / mlb |
| `leg_class` | str | As in `pl473.cls` |
| `ask`, `mid` | float | At placement; mid only when bid ≥ 0.30 |
| `s3_block` | bool | P96 ∪ STDYES ∪ NCAAB |
| `class_wf_status` | enum | `WF_SUPPORTED` if the walk-forward selector had adopted the class before this slate, else `UNPROVEN` |
| `gameline_unproven` | bool | Class ∈ {ALT_SPREAD_NO, TOTAL_FLOOR_YES, MONEYLINE_YES, SPREAD_YES} |
| `same_player_stack` | bool | Ticket carries ≥ 2 legs on this unit |
| `player_exposure_key` | str | `game|player` unit; G4 wave caps count this key |
| `y` | int/null | Result, filled after settlement |

Per-rule post-mortem row `cla482.rescue_audit.v1`:

`{rule, after_s3, rescued, null, distinct_miss_sets, dates, excess, date_t, top2_date_share, label: "TWO_SLATE" | "MULTI_SLATE"}`.

---

## 8. Promotion criteria

Nothing here touches live code, tickets or Dabble slips until Blaine has seen it and said yes.

**F2 (tail-total NO as preferred booster), forward paper test on single contracts:**

1. Run from Dec 27 onward. The sealed holdout opens only after the rule is frozen as written here: class TAIL_TOTAL_NO, ask 85–98c, bid ≥ 30c, core sports excluding NCAAB.
2. At least 150 unique legs over at least 12 slates.
3. Gap against the mid ≥ +2 pp, game-clustered t ≥ 3.0.
4. Same sign in NBA and NHL separately.
5. Paired Brier against the mid improves at z ≤ −2 for a shrunk offset (mid + gap_pre × n/(n + 200)).
6. Logged in the multiple-testing ledger as one of 9 classes examined.

**F3 (game-line `UNPROVEN` veto), only if forward evidence appears:**

- dropped-leg gap ≤ −3 pp on ≥ 200 unique legs with t ≤ −3;
- rescue excess with date-clustered t ≥ 3 and top-two-date share ≤ 0.5;
- expected gross at mid not lower than STAND3 alone.

**F4 (player exposure key):** a spec change to the wave ledger, not a selection rule. It is accepted when a replay shows η (CLA-391) ≥ 0.90 at unchanged expected dollars.

**Any future rescue-based rule:** F1 reporting is mandatory. `TWO_SLATE` rules cannot be promoted on rescue evidence alone.

---

## 9. Multiple-testing ledger (this brief)

Also saved as `CLA-482_scripts/multiple_testing_ledger.jsonl`. There are 71 versions; none is promoted.

| Pass | Versions | Best result | Promoted |
|---|---:|---|---|
| pA hindsight audit | 12 flags × 2 thresholds | WIDE5 adopted Dec 25, then +0.6 | no |
| pB/pB2 co-miss | 1 family × 12 splits | same player 2.13×, z 3.88 (descriptive) | no |
| pC/pC2 rescue de-dup | 6 rules + 3 clustered | B85 t 2.20 | no |
| pD player cap | 2 | 2 vs 0.82 | no |
| pE Dabble | 3 | none | no |
| pF consensus | 9 splits | agree-up +2.6 vs agree-down +2.4 | no |
| pG/pH class selector | 1 selector, 9 classes | TAIL_TOTAL_NO +9.2 pp, z 2.86 OOS | no (below 3.0) |
| pI incremental | 7 | game-line 9 vs 5.53 | no |
| pJ dollars | 4 | STAND3 + game-line +$1.89 expected | no |

---

## 10. Verified, not verified, limits

**Verified:**

- Every number in §3–4 came from a jq run over the stated file.
- STAND3 dollar replay matches CLA-473 p12 to the cent.
- P96 rescue and null counts match CLA-473 p2 (23 and 5.82).
- The unique-leg ALL count matches CLA-473 (4,545).

**Not verified:**

- The Python prototype was not executed.
- The Dabble 0-miss slips (3 against 0.11 expected) were not traced.
- CLA-474's unpriced-YES legs (no ask) are not in this panel (`a != null` filter), so their failures are outside this review.

**Limits:**

- Leg classes and the S3 rules were all named after looking at Dec 3–26 data. This report's own class results (TAIL_TOTAL_NO) are subject to the same hindsight critique it makes. That is why F2 needs the sealed forward test.
- Game clustering is the right unit for legs, but tickets are clustered by slate. With 15 slates, t-statistics are coarse.
- The replay does not re-price trimmed tickets through RFQ. It uses Π(1/ask) × 0.881, the CLA-473 median fill ratio.

---

## 11. Files and programs

All in `research/claude_architect/reports/CLA-482_scripts/`. The exact jq programs are in `README.md`.

| File | Content |
|---|---|
| `pA_hindsight_bin_audit.jsonl` | 12 flags: full, halves, pre-adoption path, post-adoption |
| `pB_game_meltdown.json`, `pB2_meltdown_z.json` | Co-miss ratios and z |
| `pC_rescue_dedup.jsonl`, `pC2_rescue_date_cluster.jsonl` | Rescue de-duplication, date-clustered t |
| `pD_player_cap_cf.json` | One-leg-per-player counterfactual |
| `pE_dabble_cluster.json` | Dabble same-game check |
| `pF_consensus.json` | Consensus splits and S3-compliant calibration |
| `pG_class_stability.jsonl`, `pH_walkforward_class_selector.json` | Class stability and walk-forward selector |
| `pI_incremental_after_s3.jsonl` | Incremental two-sided counterfactuals |
| `pJ_dollar_replay.jsonl` | Dollar replay |
| `cla482_postmortem_audit.py` | Prototype (not executed) |
| `multiple_testing_ledger.jsonl` | Ledger |
