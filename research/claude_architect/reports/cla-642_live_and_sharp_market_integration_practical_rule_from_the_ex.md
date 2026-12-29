# CLA-642 — Live and sharp-market integration: "Practical rule from the experiments"

**Worker:** Claude Architect, Worker 7 · **Written:** 2026-12-28, 06:10–06:40 PT · **Status:** research, spec and shadow prototype only. No orders, no RFQs, no production edits, no SQLite, no daemons touched, no commit, no push.
**Source rule:** `research/discovery/all_sport_booster_universe.md` §3, "Practical rule from the experiments" (GB-145, four bullets written after the Dec 26 RFQ session).
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. NCAAB appears as a research panel only and stays off live Kalshi tickets. The Dec 26 experiment's soccer rows are ignored.
**Personas:** Devon (builder) wrote §3–§7. Maya (red team) wrote §9 and the verdict lines. Sora's notes are in §10.
**Holdout:** every graded number uses games before Dec 27, 2026. The only Dec 28 file read (`data/prewarm_pool/latest_pool.json`, generated 04:31 PT) holds quotes only. No outcome was joined to it.
**Tooling:** this runner needs approval for `python3`, so every number comes from one-line `jq` programs. The program bodies are in `CLA-642_scripts/README.md`. The Python prototype `CLA-642_scripts/cla642_live_rule.py` has **not been run**.
**Lineage:** CLA-178/211 (walk-forward test of the rule), CLA-268/299 (prototype), CLA-363 (leg rules), CLA-457/484 (post-mortem), CLA-549/578 (cross-sport), CLA-635 (live/sharp eligibility; this report reuses its tracker panel).

---

## 0. Bottom line

The GB-145 rule has four parts. Stack independent 85–99¢ legs. Avoid same-game adds that only raise payout. Re-quote after each add and confirm the best maker is still quoting. Keep `*PROT` and Protected Picks on. This brief asks what live sharp-book steam, injury news and in-game state change in that rule. **They change when a leg is priced and how legs are grouped. They do not change the probability a leg is given.**

1. **"Independent" holds across games in every sport, and inside a game except for NHL teammates.** Correlation of outcome residuals (hit minus last pre-game mid) for one leg per player or line family, mids 80–97¢:

   | Sport | Same team, different player | Opposing team, same game | Different game, same slate |
   |---|---|---|---|
   | NBA | −0.019 (SE 0.012, 3,823 pairs) | −0.015 (SE 0.012, 4,363 pairs) | −0.002 (SE 0.002, 68,654 pairs) |
   | NHL | **+0.119 (SE 0.030, 3,508 pairs)** | +0.005 (SE 0.018, 4,913 pairs) | +0.002 (SE 0.006, 69,443 pairs) |
   | NCAAB (line families) | +0.055 (SE 0.043, 962 pairs; same game) | — | −0.005 (SE 0.001, 93,235 pairs) |

   The NHL legs are all NO points ceilings. A team goal credits up to three of its skaters, so same-team NO legs tend to win or lose together. The effect is the same in both date halves: +0.120 (SE 0.032) before Dec 15 and +0.116 (SE 0.086) after.
2. **Steam, news and live state do not add same-game dependence.** NBA same-game ρ is −0.007 (SE 0.020) in the 24 games where some player's injury label changed before tip and −0.020 (SE 0.009) in games with a 5¢+ move. On placed NBA live legs (Dec 23 `LIVE` tickets) it is −0.047 (SE 0.021, 12 games), against −0.029 (SE 0.014) for pregame placed legs. There is no need for a separate correlation penalty for steam, news or live NBA legs.
3. **Staleness does not spread within a game.** If a leg's own quote did not move in the last hour, it hit at its mid even when another player in the same game moved 3¢ or more, or had an injury label change:
   - NBA, another leg moved: 0.912 vs mid 0.909 (z +0.38, 1,301 legs).
   - NBA, another player's label changed: 0.926 vs 0.912 (z +1.16, 349 legs).
   - NCAAB, another line moved: 0.920 vs 0.932 (z −0.54).

   So a news event triggers a **re-quote of the game**, not a probability shift on its other legs.
4. **Locking cross-game legs early is fine for accuracy; the cost is news exposure.** First quotes taken 1–24+ hours before tip are calibrated, and their Brier score is at most 0.0011 worse than the last pre-game quote in any sport and horizon. What grows with horizon is the share of legs that move 2¢ or more before tip: NBA 7.4% at 1–3 h, 22.8% at 12–24 h and 27.8% at 24 h+.
5. **Ticket-level replay.** I built 88 six-leg rule tickets: one leg per game, 85–97¢, NBA/NHL/NCAAB, 18 dates. 57 survived. The predicted counts were 53.3 at the first quote, 54.0 at T−60 and 54.1 at the last quote (date-clustered z +0.89 at T−60). Brier scores were 0.2262 / 0.2243 / 0.2254. The age of the quote does not change ticket calibration on average.
6. **One new lead was tested and closed.** Legs whose quote stayed flat for two hours or more ("quiet quotes") hit above their mid in NBA (0.924 vs 0.911, z +1.93) and NCAAB (0.951 vs 0.928, z +1.73). A walk-forward offset on top of the mid made Brier **worse** in all three sports:
   - NBA: +0.000069 (SE 0.000146).
   - NCAAB: +0.00033 (SE 0.00023).
   - NHL: +0.0015 (SE 0.0007).

   No boost. 4 probability versions tested in this brief, 0 promoted (§11).
7. **Dabble shows the same team clustering against its own engine probability.** On 537 unique graded slip legs (Oct 21 – Dec 11), same-team same-side pairs had residual correlation +0.135 in NBA (SE 0.070, 210 pairs) and +0.245 in NHL (SE 0.153, 107 pairs). Cross-event pairs were +0.020 and +0.073. The engine's errors are shared within a team; the Kalshi mid's errors are not (NBA, point 1). This is a shadow cap, not a rule (§4, R7).
8. **The practical rule, live/sharp edition (§4):**
   - Price every leg off its current side mid, quoted 10 minutes or less before submit.
   - Hold and re-quote the whole game for 20 minutes after an Out/Doubtful stamp, and hold any game line whose sharp book moved 2 pp or more since our Kalshi quote.
   - Block live legs that lack a live-state probability.
   - Stack across games first.
   - Allow at most 2 NHL NO-points legs per team. Switch to another team or game, never to a tighter rung.
   - Accept an add only if the re-quote keeps the best maker and pays at least 97% of the leg's face multiple (100% for same-game adds).
   - Submit within 60 seconds of the last re-quote.
9. **Today's pool (04:31 PT, 171 legs, 14 games) through the shadow gate:** 70 BLOCK (all wide quotes), 101 HOLD_REQUOTE, 0 ELIGIBLE. Every leg is 105 minutes old at evaluation, and 109 `*PROT` floors are flagged under 96¢. **This pool cannot be submitted as is under the rule. It must be re-quoted first.** NHL legs today are team totals and spreads, so the team cap does not bind.

Nothing here is promoted. The live hold stays on.

---

## 1. What the rule says and what this brief adds

| GB-145 bullet | Settled so far (lineage) | Live/sharp question tested here |
|---|---|---|
| Stack independent 85–99¢ legs from other games or sports | Cross-game legs independent; independence is a price rule, not an accuracy rule (CLA-178, 268) | Does independence hold inside a game, by team, and under steam, news and live state? (§3.1–3.2, 3.6) |
| Avoid same-game adds that only raise payout | Makers haircut same-game adds: 90.5% credit, the quote dropped 9 times in 12 (CLA-268). Real fills under 25x showed no price cost (CLA-178) | Does news or steam in a game make its other legs stale? (§3.3) |
| Re-quote after each add; check best maker, especially at 99–100¢ | No quote log after Dec 26; guard specified (CLA-268) | Freshness clock for the re-quote; how old may the legs be when the ticket is built? (§3.4–3.5) |
| `*PROT` on every YES prop; Protected Picks on | `*PROT` YES under 96¢ hit about 5–6 pp under ask; 96¢+ went 73/73 (CLA-635) | Kept as hard checks; nothing new tested |

Terms:

- **Mid:** (bid + ask)/2 on the selected side. It is the leg probability `p_leg` everywhere in this report.
- **F / H / L:** first tracker quote, last quote at least 60 minutes before tip, last pre-game quote (CLA-182 panel).
- **Unit:** one player in one game (player props) or one line family in one game (NCAAB moneyline/spread/total).
- **Residual correlation ρ:** mean pairwise covariance of (y − mid) between two units, divided by the mean mid × (1 − mid). It is 0 if outcomes are independent given the mids.
- **Kappa:** ln(mid)/ln(ask), the survival a leg costs per unit of payout it adds (CLA-268).

---

## 2. Data

| Source | Rows used | Notes |
|---|---|---|
| `reports/CLA-635_scripts/st635.jsonl` (built from the CLA-182 tracker panel) | 29,674 graded legs (NBA 13,299; NCAAB 14,313; NHL 2,062), Dec 3–26 | F/H/L mids and widths, hours to tip, ESPN injury labels at F/H/L, outcome `y` (side hit) |
| `reports/CLA-588_scripts/fill_legs_y.jsonl` | 3,203 graded combo-fill legs, Dec 23–26 | ticket tag, game, ask/bid, outcome. "Live" = tag contains `LIVE` (the Dec 23 `D23_LIVE_*` tickets) |
| `reports/CLA-055_scripts/legs_graded.jsonl` | 537 unique graded Dabble legs with an engine p (NBA 235, NHL 262, NFL 40), Oct 21 – Dec 11 | engine `p`, team, event, side |
| `data/prewarm_pool/latest_pool.json` | 171 legs, generated 04:31 PT Dec 28 | quotes only, for the shadow run |
| `reports/CLA-639_scripts/p6_out.json` (sibling, in progress) | 70 ticket files Dec 26–28 | quote-to-fill seconds and sharp-age quartiles, cited only for timing |

What is not covered: NFL, NCAAF and MLB legs are missing from the tracker panel, so §3.1–3.5 cover NBA, NHL and NCAAB only. NFL appears in the fill panel (4 games) and in Dabble (40 legs). MLB has no in-season data. Odds API book prices per leg are not on disk in a jq-readable form: pool `sharp_p` covers 166 of 4,214 ticket legs, all game lines (CLA-639 p6). So sharp steam is tested through its Kalshi footprint, not directly. Earlier briefs found that book steam passes into the Kalshi mid one for one (CLA-113, 594, 607, 635).

---

## 3. Results

### 3.1 Where dependence lives (pass A2)

One representative leg per unit (the one with mid closest to 0.90, mids 0.80–0.97, width ≤ 5¢). Residuals are taken against the last pre-game mid. SEs are clustered by game for within-game pairs and by date for cross-game pairs.

| Sport | Units | Games | Dates | Hit | Mid | Same team ρ (SE) | Opp team ρ (SE) | Cross-game ρ (SE) |
|---|---|---|---|---|---|---|---|---|
| NBA | 1,346 | 104 | 17 | 0.906 | 0.899 | −0.019 (0.012) | −0.015 (0.012) | −0.002 (0.002) |
| NHL | 1,302 | 97 | 14 | 0.894 | 0.877 | **+0.119 (0.030)** | +0.005 (0.018) | +0.002 (0.006) |
| NCAAB | 1,527 | 709 | 20 | 0.907 | 0.902 | +0.055 (0.043)¹ | — | −0.005 (0.001) |

¹ NCAAB units are line families, so "same team" means "same game".

By side and date half (pass G1):

| Sport | Half | NO share | Same team, all pairs | Same team, same side | Same team, opposite side |
|---|---|---|---|---|---|
| NBA | before Dec 15 (10 dates) | 71% | −0.038 (0.020) | −0.015 (0.029) | −0.071 (740 pairs) |
| NBA | Dec 15 on (7 dates) | 70% | −0.002 (0.015) | −0.020 (0.021) | +0.023 (842 pairs) |
| NHL | before Dec 15 (10 dates) | 100% | +0.120 (0.032) | +0.121 (0.032) | 20 pairs |
| NHL | Dec 15 on (4 dates) | 100% | +0.116 (0.086) | +0.116 (0.086) | none |

**Size of the NHL effect.** At the panel's mean NHL mid of 0.877, ρ = 0.119 adds a covariance of about 0.119 × 0.108 = 0.013 to each same-team pair. Two same-team NO legs then both hit about 78.2% of the time, against 76.9% if they were independent. That is **good for survival** if a maker pays the pair as independent. Makers do not: same-game adds were credited 90.5% on Dec 26 (CLA-268). The real cost is **concentration**. One team-level event (a goalie pull, a line change announced late, a 5-on-3) moves every same-team leg at once. Any news hold for an NHL player leg therefore has to cover the whole team, not just the player.

**Verdict (Maya):** a construction rule, not a probability rule. The ticket's joint probability may keep using the product of mids (it slightly understates NHL same-team survival), but the sequencer caps NHL same-team NO-points legs. NBA "same game, different player" is independent enough to stack on accuracy grounds; GB-145's price haircut still applies.

### 3.2 Does steam, news or live state raise dependence? (passes A1, E1)

Same-game pairs (all units in the game) by the game's pre-tip state. "News" means some player in the game changed ESPN label between the first and last quote. "Steam5" means some unit moved 5¢ or more between the first and last quote.

| Sport | Game state | Games | Pairs | ρ (SE) | Hit − mid (pp) |
|---|---|---|---|---|---|
| NBA | news | 24 | 1,805 | −0.007 (0.020) | +1.9 |
| NBA | steam5 (no news) | 66 | 5,254 | −0.020 (0.009) | −0.2 |
| NBA | move 2–5¢ | 13 | 1,022 | −0.017 (0.024) | +3.0 |
| NHL | steam5 | 48 | 4,084 | +0.047 (0.016) | +1.7 |
| NHL | move 2–5¢ | 42 | 3,737 | +0.071 (0.023) | +2.8 |
| NHL | flat | 7 | 600 | −0.021 (0.042) | −4.8 |
| NCAAB | steam5 | 560 | 808 | +0.071 (0.049) | +0.3 |
| NCAAB | move 2–5¢ | 96 | 132 | −0.014 (0.083) | +1.8 |

The NHL rows mix same-team (+0.12) and opposing-team (≈0) pairs, so their ≈+0.05 to +0.07 is the team effect diluted, not a steam effect. With many legs per game, almost every NBA and NHL game qualifies as "steam5", so this split is weak. It still shows no sign that news or steam games carry extra joint risk.

Placed combo legs (pass E1; unique contracts, one leg per unit, game-clustered SE):

| Sport | Placement | Legs | Games with 2+ units | Pairs | ρ (SE) | Hit | Mid |
|---|---|---|---|---|---|---|---|
| NBA | pregame tickets | 955 | 27 | 1,850 | −0.029 (0.014) | 0.889 | 0.890 |
| NBA | live tickets (`D23_LIVE_*`) | 194 | 12 | 352 | −0.047 (0.021) | 0.881 | 0.884 |
| NFL | pregame | 95 | 4 | 321 | +0.072 (0.057) | 0.863 | 0.863 |
| NHL | pregame | 34 | 6 | 58 | +0.156 (n too small for a SE) | 0.971 | 0.865 |

Live NBA legs on the same game are not more dependent than pregame ones. These live legs hit at their mid here (0.881 vs 0.884). CLA-635's −5.5 pp live finding was against the **ask** on manual-path placements (156 legs). The two do not conflict; the live block in §4 rests on CLA-635.

### 3.3 Does staleness spread inside a game? (pass B1)

Legs with mid ≥ 0.85, width ≤ 5¢ at H and L, and at least 30 minutes between H and L. "Own flat" means the leg's own quote moved less than 1¢ from H to L. The context is what happened to **other** units in the same game over the same hour.

| Sport | Own quote | Context | Legs | Games | Hit | Mid H | Mid L | z vs L | Brier L − H |
|---|---|---|---|---|---|---|---|---|---|
| NBA | flat | another player's label changed | 349 | 17 | 0.926 | 0.911 | 0.912 | +1.16 | +0.00015 |
| NBA | flat | another unit moved ≥ 3¢ | 1,301 | 71 | 0.912 | 0.909 | 0.909 | +0.38 | −0.00008 |
| NBA | flat | game flat | 625 | 44 | 0.904 | 0.909 | 0.909 | −0.46 | −0.00018 |
| NBA | moved | another player's label changed | 269 | 17 | 0.896 | 0.895 | 0.899 | −0.21 | +0.00057 |
| NBA | moved | another unit moved ≥ 3¢ | 907 | 69 | 0.905 | 0.897 | 0.898 | +0.67 | +0.00002 |
| NCAAB | flat | another line moved ≥ 3¢ | 175 | 73 | 0.920 | 0.932 | 0.932 | −0.54 | +0.00011 |
| NCAAB | flat | game flat | 2,721 | 594 | 0.923 | 0.920 | 0.920 | +0.48 | −0.00011 |
| NCAAB | moved | game flat | 1,167 | 483 | 0.892 | 0.906 | 0.906 | −1.32 | −0.00015 |
| NHL | flat | another unit moved ≥ 3¢ | 23 | 6 | 0.913 | 0.902 | 0.900 | +0.19 | +0.00031 |
| NHL | flat | game flat | 328 | 83 | 0.899 | 0.897 | 0.897 | +0.11 | +0.00004 |

**No contagion.** A leg that did not re-price when its teammate's news broke was not left stale. If anything it hit above its mid (+1.4 pp, z +1.16). Kalshi re-prices the affected legs and leaves the unaffected ones correct (consistent with CLA-114: teammates re-priced 10–20 minutes after an ESPN Out stamp).

**Verdict (Maya):** do not shift any probability on game news. Operationally, a news stamp still forces a fresh quote on every leg in that game before submit. Re-quoting costs one GET per leg, and the 20-minute window is where the leg's own re-price may not have landed yet (CLA-635).

### 3.4 How early may a cross-game ticket lock its later legs? (pass D1)

First-quote mid ≥ 0.85, width ≤ 5¢ at F and L, bucketed by hours from the first quote to tip. Brier F − L is how much worse the first quote is than the last pre-game quote on the same legs (SE clustered by game).

| Sport | Hours to tip at F | Legs | Games | Hit | Mid F | Mid L | z vs F | Brier F | Brier F − L (SE) | Moved ≥ 2¢ F→L |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA | 1–3 | 1,197 | 57 | 0.914 | 0.907 | 0.908 | +0.71 | 0.0770 | +0.00004 (0.00024) | 7.4% |
| NBA | 3–6 | 464 | 48 | 0.899 | 0.905 | 0.907 | −0.46 | 0.0916 | +0.00091 (0.00038) | 11.4% |
| NBA | 6–12 | 1,790 | 65 | 0.923 | 0.905 | 0.906 | +3.03 | 0.0706 | −0.00030 (0.00026) | 17.1% |
| NBA | 12–24 | 1,039 | 38 | 0.892 | 0.907 | 0.906 | −1.41 | 0.0952 | −0.00000 (0.00038) | 22.8% |
| NBA | 24+ | 237 | 14 | 0.886 | 0.909 | 0.903 | −1.32 | 0.0983 | +0.00093 (0.00108) | 27.8% |
| NCAAB | 1–3 | 214 | 75 | 0.958 | 0.937 | 0.937 | +0.83 | 0.0407 | −0.00004 (0.00012) | 2.3% |
| NCAAB | 3–6 | 450 | 125 | 0.949 | 0.930 | 0.930 | +1.36 | 0.0479 | +0.00029 (0.00026) | 3.8% |
| NCAAB | 6–12 | 229 | 134 | 0.952 | 0.947 | 0.946 | +0.31 | 0.0448 | −0.00001 (0.00030) | 9.6% |
| NCAAB | 12–24 | 403 | 163 | 0.926 | 0.925 | 0.929 | +0.03 | 0.0675 | +0.00114 (0.00063) | 24.8% |
| NCAAB | 24+ | 172 | 157 | 0.965 | 0.938 | 0.942 | +1.93 | 0.0334 | +0.00038 (0.00047) | 19.2% |
| NHL | 1–3 | 86 | 18 | 0.884 | 0.904 | 0.905 | −0.48 | 0.0996 | −0.00058 (0.00024) | 1.2% |
| NHL | 3–6 | 111 | 35 | 0.955 | 0.910 | 0.907 | +1.91 | 0.0467 | −0.00056 (0.00029) | 10.8% |
| NHL | 6–12 | 389 | 75 | 0.889 | 0.892 | 0.889 | −0.14 | 0.1001 | −0.00046 (0.00034) | 13.4% |

The NBA 6–12 h row (+1.8 pp, z +3.0) is under its last mid by the same amount, so it is a slate effect, not a horizon effect. The 3–6 h NBA cell (+0.00091, about 2.4 SE) is the only bucket where the first quote is clearly worse, and it is not monotone in horizon. With 13 cells tested, one cell at 2.4 SE is what chance alone would produce.

**Verdict:** early locking is consistent with the standing order ("prefer pregame tickets placed early after injury checks"). The price of locking far legs early is the 20–28% of them that will move before tip: news exposure, not mis-calibration. That is what the void-risk block and the "own injury tag" block in §4 are for. NHL legs never appeared earlier than 12 h in this panel, so nothing is shown there.

### 3.5 Rule tickets priced at different quote vintages (pass F1)

Per date, legs with H mid 0.85–0.97, width ≤ 5¢ at F, H and L. One leg per game (closest to 0.92 at H), sorted by tip and cut into six-leg tickets. NBA, NHL and NCAAB were mixed, which is allowed because cross-game legs are independent (§3.1).

| Pricing | Tickets | Dates | Survived | Predicted | Brier |
|---|---|---|---|---|---|
| First quote F | 88 | 18 | 57 | 53.34 | 0.2262 |
| T−60 quote H | 88 | 18 | 57 | 53.99 | 0.2243 |
| Last quote L | 88 | 18 | 57 | 54.12 | 0.2254 |

Date-clustered SD of (survived − predicted at H) is 3.37, so +3.0 tickets is z +0.89. Split by whether any leg moved 2¢ or more from F to H:

| Subset | Tickets | Survived | Pred F | Pred H | Pred L |
|---|---|---|---|---|---|
| at least one moved leg | 50 | 28 | 29.78 | 30.41 | 30.49 |
| no moved leg | 38 | 29 | 23.55 | 23.57 | — |

The "no moved leg" tickets beat their price by 5.4 tickets. That led to the quiet-quote test in §3.7, which closed it.

### 3.6 Dabble: team clustering against the engine probability (pass I1)

Unique graded Dabble legs (CLA-055 extract, archive and recent eras, Oct 21 – Dec 11). Residual = hit − engine `p`. Same-team-side means the same event, team and over/under side.

| League | Legs | Events | Dates | Hit | Engine p | Same team, same side ρ (SE) | Other same-event pairs ρ (SE) | Cross-event ρ (SE) |
|---|---|---|---|---|---|---|---|---|
| NBA | 235 | 80 | 16 | 0.617 | 0.624 | **+0.135 (0.070), 210 pairs** | −0.054 (0.053) | +0.020 (0.012) |
| NHL | 262 | 95 | 17 | 0.618 | 0.668 | +0.245 (0.153), 107 pairs | +0.023 (0.074) | +0.073 (0.079) |
| NFL | 40 | 14 | 2 | 0.675 | 0.731 | 7 pairs (not shown) | −0.166 (0.171) | — |

The Kalshi mid does not show the NBA same-team effect (§3.1, −0.019). The Dabble engine does, at z 1.9. The likely cause is that the engine's pace and minutes assumptions are shared by every player on a team, so one wrong team-level input moves all of that team's "less" legs together. A 16-leg slip that holds three "less" legs from one team is one bet on that team's environment, not three bets. This is a **shadow cap** (two legs per team-side per slip) with a forward test (§8). Dabble stays at exactly 16 legs, and the cap only decides which 16.

### 3.7 Quiet-quote lead: tested and closed (passes H1, H2)

Legs with H mid 0.85–0.97, tight quotes, by whether the quote moved from F to H:

| Sport | F→H span | F→H move | Legs | Games | Mean quotes | Hit | Mid H | z |
|---|---|---|---|---|---|---|---|---|
| NBA | ≥ 2 h | flat (< 1¢) | 1,586 | 84 | 6.4 | 0.924 | 0.911 | +1.93 |
| NBA | ≥ 2 h | moved | 1,603 | 83 | 7.0 | 0.898 | 0.899 | −0.13 |
| NCAAB | ≥ 2 h | flat | 405 | 223 | 5.0 | 0.951 | 0.928 | +1.73 |
| NCAAB | ≥ 2 h | moved | 356 | 203 | 6.8 | 0.902 | 0.907 | −0.27 |
| NHL | ≥ 2 h | flat | 221 | 76 | 5.3 | 0.887 | 0.897 | −0.46 |
| NHL | ≥ 2 h | moved | 171 | 62 | 5.6 | 0.889 | 0.887 | +0.07 |

Walk-forward test: offset b(flat/moved) = sum of (y − mid H) on strictly earlier dates divided by (n + 100), applied from Dec 9 on.

| Sport | Test legs | Games | Dates | Flat legs hit / mid | Last b flat | Brier (mid) | Brier change with offset (SE) |
|---|---|---|---|---|---|---|---|
| NBA | 2,437 | 64 | 10 | 0.923 / 0.912 | +0.015 | 0.08032 | +0.000069 (0.000146) |
| NCAAB | 607 | 227 | 13 | 0.955 / 0.928 | +0.017 | 0.05702 | +0.000331 (0.000231) |
| NHL | 237 | 39 | 7 | 0.906 / 0.897 | −0.006 | 0.07290 | +0.001467 (0.000729) |

The offset hurts in every sport. The excess hit rate on flat legs is real in-sample but too small and noisy to improve forecasts. **Closed: no quiet-quote boost.**

---

## 4. The practical rule, live/sharp edition (spec)

Each line says what it gates, where the evidence is, and whether it is a standing rule (hard), a construction rule, or a shadow rule. Nothing below changes a leg's probability: `p_leg` is always the current side mid.

| ID | Rule | Threshold | Type | Evidence |
|---|---|---|---|---|
| R0 | Standing checks: Protected Picks on every Kalshi parlay; `*PROT` on every YES player prop; no NCAAB legs on live tickets; six core sports only; Dabble exactly 16 legs; stakes in dollars | — | hard | standing orders |
| R1 | **Price off the current mid only.** Quote age at submit ≤ 10 min; otherwise `REQUOTE_STALE_QUOTE`. Never carry a probability from an older snapshot; no steam boost; no quiet-quote boost | 10 min | hard | CLA-635 §0.1; §3.5, §3.7 here |
| R2 | **Game news hold.** After any Out/Doubtful/Questionable→Out stamp in a game, hold every leg in that game for 20 min, then re-quote all of them. No probability shift on unaffected legs. NHL: player legs wait for confirmed starting goalies (about 2:30 PM PT). For NHL player legs, a news stamp on any teammate holds the whole team | 20 min | construction | CLA-114, CLA-635; §3.3 no contagion |
| R3 | **Own-tag void block.** A leg whose own player carries any injury tag other than "Not listed"/"Active" is blocked (void risk on `*PROT` floors) | — | hard (shadow-verified) | CLA-635 §0.3, CLA-398 voids |
| R4 | **Sharp freshness.** For game lines (spreads, tail totals, team totals), `sharp_age_min` must be `now − max(book last_update)` for that market (not the cache file's modified time) and ≤ 30 min. If the book line moved ≥ 2 pp implied since our Kalshi quote, hold and re-quote; steam passes into the mid, so wait for it | 30 min; 2 pp | construction | CLA-113, 594, 607, 635 §0.5 |
| R5 | **Live legs.** A leg in a started game needs its own live-state probability (NHL: CLA-617 pregame-mid Poisson; NBA: CLA-602/605 halftime tables) stamped ≤ 60 s before submit. Otherwise block. Live same-game NBA legs need no extra correlation penalty (§3.2) | 60 s | hard | CLA-635 §0.4; §3.2 |
| R6 | **New-game-first stacking.** Add legs from games not yet on the ticket first; one leg per unit; band 85–97¢ (98¢+ padding stopped); order by kappa, then by mid | 85–97¢ | construction | GB-145; CLA-178, 268; §3.1 |
| R7 | **Team caps.** Kalshi: ≤ 2 NHL NO-points legs per team per ticket. Dabble (shadow): ≤ 2 legs per team-side per 16-leg slip. When a cap or a safer rung's exposure cap binds, **switch to a different player in another team or game; never move to a tighter rung on the same player** | 2 | construction (Kalshi NHL), shadow (Dabble) | §3.1, §3.6 |
| R8 | **Re-quote guard.** After each add, re-quote. Accept only if the best maker from the prior quote is still quoting and credit = (new multiple / old multiple) ÷ (1/ask) is ≥ 0.97 for a new-game leg and ≥ 1.00 for a same-game leg, and the multiple rose. Above 25x posted, expect partial credit and judge against the fill, not the posted multiple | 0.97 / 1.00; 25x | construction | GB-145 §3; CLA-178 fill credit; CLA-268 guard |
| R9 | **Submit window.** Submit within 60 s of the last re-quote. Quote-to-fill on Dec 26–28 tickets was 8.2 / 12.3 / 16.6 s (quartiles, CLA-639 p6), so 60 s is ample | 60 s | hard | CLA-639 (sibling) |
| R10 | **Secure floors.** A `*PROT` YES floor counts as a secure 90%+ leg only at ask ≥ 96¢. Below 96¢ it is allowed but flagged `PROT_UNDER_96` and never used as an anchor | 96¢ | construction | CLA-276, 296, 635 |

**What the rule means for each leg family the brief names:**

- **Protected star floors (`*PROT` YES).** R0, R1, R3 and R10 apply. Live/sharp information never raises a floor's probability. News holds it, and an own tag blocks it. Anchors must be ≥ 96¢ on a fresh quote.
- **Right-tail breakouts.** These are never anchors. When a scorer is ruled out, teammates' YES breakouts are re-priced by Kalshi in 10–20 min (CLA-114/602/609). R2's hold makes sure we price after that re-price, not before. No boost.
- **Independent extreme tail-total and spread boosters.** These are the cleanest use of R6, because cross-game ρ ≈ 0 in every sport. R4 is the main live/sharp gate. NHL tail totals also wait for goalies (R2). A same-game total next to NHL NO-points legs counts as a same-game add (R8 at ≥ 1.00 credit), because low scoring helps both.
- **Dabble 16-leg accuracy.** The slip is exactly 16 legs. Apply R1–R3 to the Dabble board's own lines (Blaine places slips). The R7 shadow cap spreads the 16 legs across team environments.
- **Combo multiplier efficiency.** R6 plus R8. Independent legs are paid near face under 25x. The guard catches a maker that drops out; kappa ranks what to add.
- **Pre-bet and post-mortem auditing.** `ticket_audit` and `postmortem` (§6, §7) record quote age, news state, team clusters and the re-quote trail for every ticket. Each miss is attributed to one of: stale quote, news after lock, same-team cluster, `*PROT` under 96¢, or priced risk.

---

## 5. Timing on a slate day (PT)

| Time | Step | Gate |
|---|---|---|
| Morning (prewarm, every 15 min) | Build the pool; tag each leg with unit, team and game keys; compute kappa | none (pool only) |
| Any time ≥ 3 h before first tip | Early pregame tickets: cross-game legs from all slates; lock early legs is fine (§3.4) | R0, R1, R3, R6, R7, R10 |
| On every ESPN/Odds API injury change | Start a 20-min hold on that game (whole team for NHL player legs) | R2 |
| On every Odds API 5-min book update | If the implied line moved ≥ 2 pp since the Kalshi quote, hold that market | R4 |
| About 2:30 PM PT | NHL goalies confirmed; release NHL holds; re-quote NHL legs | R2 |
| T−60 to T−10 min before each game | Last pregame window for that game's legs; quote age ≤ 10 min | R1 |
| After tip | Only legs with a live-state p stamped ≤ 60 s | R5 |
| Build | Add leg → re-quote → guard → next leg; submit ≤ 60 s after last re-quote | R8, R9 |
| After settlement | Post-mortem attribution; append to ledger | §7.3 |

---

## 6. Prototype

`CLA-642_scripts/cla642_live_rule.py` (about 300 lines, standard library only, **not executed here**) implements:

- `leg_gate(leg, now_ts, game_news)` → `cla642_live_rule_leg.v1` record with `block`, `flag`, `verdict ∈ {BLOCK, HOLD_REQUOTE, ELIGIBLE}`.
- `build_ticket(legs, gates, target_posted, max_legs, used_units)` → new-game-first sequencer. It uses ELIGIBLE in-band legs only, one leg per unit, and the NHL team cap. A capped unit is skipped, so the next player is chosen, never a tighter rung.
- `requote_guard(before, after, added, same_game)` → credit, maker kept, accept.
- `ticket_audit(ticket, gates, now_ts, stake_usd, protected_picks_on, last_requote_ts, venue)` → `cla642_ticket_audit.v1`. Hard fails: Protected Picks off, Dabble ≠ 16, non-eligible leg, re-quote too old, duplicate unit, and (shadow) Dabble team-side cluster.
- `postmortem(audit, outcomes, news_after_lock, live_moves)` → one cause per missed leg.

Core gate in pseudocode:

```
for leg in pool:
    block = []
    if sport not in CORE6 or sport == NCAAB:            block += [scope]
    if side == yes and player_prop and not protected:  block += [YES_PROP_NOT_PROT]
    if ask - bid > 0.05:                               block += [WIDE_QUOTE]
    if own injury tag not in {Not listed, Active}:     block += [OWN_INJURY_TAG]
    if phase == live and (live_p missing or live_state_age > 60 s): block += [LIVE_NEEDS_LIVE_P]
    flag = []
    if now - quote_ts > 10 min:                         flag += [REQUOTE_STALE_QUOTE]
    if now - last_news_ts(game) < 20 min:              flag += [HOLD_GAME_NEWS]
    if game_line and now - book_last_update > 30 min:  flag += [SHARP_STALE]
    if |book implied move since quote| >= 2 pp:        flag += [HOLD_SHARP_MOVE]
    if protected yes and ask < 0.96:                   flag += [PROT_UNDER_96]
    verdict = BLOCK if block else HOLD_REQUOTE if any hold/requote flag else ELIGIBLE
    p_leg = current side mid                            # never shifted
```

The same gate ran as one inline jq program on today's pool (§7.2).

---

## 7. Shadow output

### 7.1 Schemas

`cla642_live_rule_leg.v1` (one row per pool leg per evaluation):

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `cla642_live_rule_leg.v1` |
| `ticker`, `side`, `sport`, `game_key`, `leg_type`, `series`, `player`, `protected`, `phase` | — | from the pool leg |
| `team_key` | str | `game_key:` + first 3 letters of the ticker's player segment (player legs), else `game_key:series` |
| `unit_key` | str | `game_key:player` (player legs) or `game_key:series` |
| `ask`, `bid`, `mid`, `width` | float | side quote; `mid` is `p_leg` |
| `quote_age_min` | int | evaluation time − quote time (the pool generation time until per-leg quote stamps exist) |
| `mins_to_start` | int | `start_utc` − evaluation time |
| `team_rank` | int | rank of the leg by mid within its `team_key` |
| `block`, `flag` | list[str] | gate codes from §6 |
| `verdict` | str | BLOCK / HOLD_REQUOTE / ELIGIBLE |

`cla642_ticket_audit.v1` (one row per candidate or placed ticket): `venue`, `n_legs`, `games`, `p_ticket_indep` (product of mids), `posted_mult`, `stake_usd`, `max_quote_age_min`, `requote_trail` (list of `{added_ticker, credit, maker_kept, accept, ts}`), `hard_fail`, `verdict`, `legs` (the leg rows).

`cla642_postmortem.v1` (one row per missed leg): `ticket_id`, `ticker`, `cause ∈ {STALE_QUOTE_AT_SUBMIT, NEWS_AFTER_LOCK, SAME_TEAM_CLUSTER, PROT_UNDER_96, PRICED_RISK}`, `p_leg`, `live_move_pp`.

### 7.2 Today's run (quotes only)

`CLA-642_scripts/shadow_cla642_pool_20261228_0431.jsonl`, evaluated at about 06:16 PT on the 04:31 PT pool:

| Item | Count |
|---|---|
| Legs | 171 (NBA 138 in 4 games; NHL 21 in 7; NFL 6 in 1; NCAAF 6 in 2) |
| Leg types | 126 `*PROT` YES floors, 20 spread NO, 11 team-total NO, 14 team-total YES |
| BLOCK | 70 (all `WIDE_QUOTE`) |
| HOLD_REQUOTE | 101 (every unblocked leg: quote age 105 min) |
| ELIGIBLE now | 0 |
| `PROT_UNDER_96` flags | 109 |
| Unblocked and not `PROT_UNDER_96` | 49 legs across 14 games |
| NHL team cap | did not bind (no NHL player NO legs in today's pool) |
| Earliest start | 283 min after evaluation |

This agrees with CLA-635's run on the same file: the pool is a candidate list, not a submit list. The rule's first practical effect today is that **nothing from a 04:31 pool may be submitted without re-quoting**, and only 49 legs over 14 games are candidates for a secure or standard leg after re-quote.

### 7.3 Forward logging spec

Append one `cla642_live_rule_leg.v1` row per pool leg on every prewarm cycle (15 min) to `research/claude_architect/reports/CLA-642_scripts/forward/` (shadow only). Add one `cla642_ticket_audit.v1` row per ticket the placer would build, and one `cla642_postmortem.v1` row per missed leg after settlement. A real per-leg quote timestamp and the Odds API `last_update` per market are needed. Until the pool carries them, `quote_age_min` is the pool's generation age.

---

## 8. Promotion criteria

Nothing reaches live tickets, Dabble slips or live code until Blaine has seen it and said yes. Each test uses data from after Dec 27 only after the holdout seal is lifted, counts in the multiple-testing ledger, and keeps one untouched holdout week.

| Rule | Forward test | Pass bar |
|---|---|---|
| R1 freshness (≤ 10 min) | Shadow legs submitted at age > 10 min vs ≤ 10 min, hit − mid at submit | Stale legs worse by ≥ 1 pp with t ≥ 3.0 (otherwise R1 stays as hygiene, not as an edge) |
| R2 game news hold | Legs in held games priced at hold start vs after re-quote; Brier difference | Re-quoted Brier better with t ≥ 3.0 over ≥ 2 weeks, ≥ 300 held legs |
| R4 sharp freshness | Book-moved-≥ 2 pp legs: Kalshi mid at our quote vs 10 min later | Later mid Brier better, t ≥ 3.0 |
| R7 NHL team cap (Kalshi) | Same-team NO-points ρ on new dates | ρ ≥ 0.05 with t ≥ 3.0 (about 3,500 new pairs, about 3 weeks of NHL slates) |
| R7 Dabble team-side cap | Same-team-side ρ against engine p on new slips | ρ ≥ 0.05 with t ≥ 3.0; and capped slips' leg hit rate not lower than uncapped |
| R8 re-quote guard | Needs a re-quote log (no RFQs from research workers; only Blaine-approved placement runs log quotes) | Accepted adds' fill credit ≥ 0.97 on ≥ 50 adds; rejected adds would have cost ≥ 3% |
| R5 live block | Live legs with vs without a live-state p | Live-p legs within ±2 pp of their p (calibration) on ≥ 300 legs |

---

## 9. Red team (Maya)

1. **Selection of the representative leg.** One leg per unit, chosen by its mid closest to 0.90, is a choice made with pre-tip information, so it introduces no look-ahead. It does mix NO and YES sides in NBA, which dilutes same-team effects. The same-side split (§3.1, G1) gives −0.015 and −0.020, which is still null.
2. **NHL ρ could be ladder leakage.** Units are player-level with digits stripped from the ticker's player code, so two rungs of one player collapse to one unit. Two players with identical codes after stripping digits would merge, which would only lower the pair count. The +0.12 survives in both halves.
3. **Team code from the first three letters.** Two-letter team codes would put a player into a wrong "team". The NHL ticker sample (`BUFJDOAN91` in `26DEC03BUFCGY`) uses three-letter codes; any misfiled pairs would bias ρ toward the opposing-team value (≈0), so +0.12 is if anything understated.
4. **"Steam5" is a weak state.** Almost every multi-leg game qualifies, so §3.2 is directional. The stronger evidence is the per-leg contagion test (§3.3).
5. **Live sample.** 194 live NBA legs over 12 games, all from Dec 23 `LIVE` tags. NHL and NFL live dependence is not shown. R5's live block rests on CLA-635's −5.5 pp against the ask, not on this panel.
6. **Dabble ρ is against the engine p, not a market price.** It says the engine's errors cluster by team. It does not say the slip is mispriced against Dabble's own lines. The NHL estimate has an SE of 0.153.
7. **Multiple testing.** Four probability arms were tested here (§11). All are null, and no threshold was tuned on the results. The 10-minute, 20-minute, 30-minute and 2 pp numbers come from earlier briefs, not from these passes.
8. **Scope gaps.** NFL, NCAAF and MLB are absent from the tracker panel. Every R-rule is assumed to carry over for NFL/NCAAF game lines (R4 especially) but is **not shown** there.
9. **Production caveat repeated from CLA-635.** `sharp_age_min` in the pool is the cache file's age (`prewarm_pool.py:598`), so R4 cannot be enforced honestly until per-market `last_update` is carried. This report does not touch that code.

---

## 10. Sora's notes (open exploration, 3 contrarian hypotheses)

1. **Hazard-model view of NHL teammates.** Treat each team's goals as a Poisson process. A NO-points ladder on k teammates is then a bet on "fewer than m team goals with these k on ice". Price that joint probability from the pregame-mid Poisson (CLA-617) instead of the product of mids. If a maker ever pays a same-team pair at full independent credit, the pair carries about +1.7% relative survival for free (§3.1). On Dec 26 makers paid only cross-game stacks at full credit. **Testable:** RFQ quotes on same-team NO pairs vs the Poisson joint. This needs a Blaine-approved quote log.
2. **Inverse of the news hold.** When a star is ruled Out, the opposing team's NO ceilings are re-priced too (opponent pace and garbage time). Our contagion test found no staleness on same-game legs, so the opposite-team re-price already lands within the hour. A 5-minute-resolution tracker would show whether there is a 0–10 minute window. **Dead end at our sampling interval; logged as untestable.**
3. **Engine-error factor model for Dabble.** The +0.135 NBA same-team ρ against the engine suggests a team-level latent error. A one-factor model (team pace/minutes shock) fitted on slips' residuals could shrink all of a team's legs together after the first slip of the day settles early games. **Testable** on the 1,089-leg CLA-088 table with a walk-forward split.

---

## 11. Multiple-testing ledger (this brief)

| # | Version | Data | Result | Promoted |
|---|---|---|---|---|
| 1 | Game-news contagion offset (stale legs in news games) | st635, NBA/NCAAB/NHL | null (z −0.54 to +1.16) | no |
| 2 | Other-unit steam contagion | st635 | null | no |
| 3 | Quote vintage F vs H vs L for ticket pricing | 88 rule tickets | null (Brier 0.2262 / 0.2243 / 0.2254) | no |
| 4 | Quiet-quote walk-forward offset | st635, test from Dec 9 | worse in all three sports | no |
| — | NHL same-team cap, Dabble team-side cap | construction / shadow rules, not probability arms | shadow | no |

Running total for the live/sharp row: CLA-635 recorded 3 versions; this brief adds 4. **7 tested, 0 promoted.**

---

## 12. Reproducibility

All outputs are in `research/claude_architect/reports/CLA-642_scripts/`:

| File | Pass |
|---|---|
| `a1_samegame_dependence_by_state.json` | A1, §3.2 |
| `a2_dependence_team_split.json` | A2, §3.1 |
| `g1_sameteam_side_halves.json` | G1, §3.1 |
| `b1_game_contagion.json` | B1, §3.3 |
| `d1_first_quote_horizon.json` | D1, §3.4 |
| `f1_ticket_replay_quote_vintage.json` | F1, §3.5 |
| `e1_live_vs_pregame_samegame.json` | E1, §3.2 |
| `h1_flat_vs_moved_legs.json`, `h2_quiet_quote_walkforward.json` | H1/H2, §3.7 |
| `i1_dabble_team_dependence.json` | I1, §3.6 |
| `shadow_cla642_pool_20261228_0431.jsonl` | §7.2 |
| `cla642_live_rule.py` | §6 prototype (not run) |
| `README.md` | program bodies |
