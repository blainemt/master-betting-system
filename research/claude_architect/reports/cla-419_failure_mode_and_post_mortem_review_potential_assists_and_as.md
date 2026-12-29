# CLA-419: Failure-mode and post-mortem review — potential assists and assist-to-pass % (NBA-03)

Claude (Chief Quant and Pre-Live Auditor). Written December 27, 2026, 9:45–10:40 PM PT. Research only: no bets, RFQs, production edits, daemon restarts or commits. No SQLite database, `-wal`/`-shm` file or box-store snapshot was opened, and `data/` was never searched recursively.

This is the fourth brief on catalog item NBA-03 (`research/discovery/niche_micro_stats_catalog.md:57`). It follows CLA-140 (walk-forward validation), CLA-230 (shadow prototype) and CLA-325 (leg-selection rules). Python ran in this session, so every number marked **[M]** was printed by a script in `research/claude_architect/reports/CLA-419_scripts/` (§11). **[C]** marks a number cited from an earlier report; **[P]** marks a proposal that has not been tested.

**Holdout seal.** Every ticket used here has all of its dated leg tickers at token 26DEC26 or earlier. The seal uses the ticker date token, not `slate_date` (the CLA-396 trap). No result for a game on or after December 27 was opened.

## Executive summary

1. **The assists stat did not sink our tickets. Reusing the same legs did.** We have 297 graded Kalshi tickets with an NBA assists leg (October 21 to December 26). Only 2 won. Taking out every assists leg would have saved 8, all from October 28 to December 2 and all on stakes of about $1. Of the 70 December tickets with a recorded fill ($212.88 staked, none won), **none lost to assists misses alone**. Assists legs caused 62 of their 395 misses.
2. **Assists legs are priced correctly one at a time and lose money in aggregate.**
   - Counted once each, the 841 unique assists legs with an ask hit 86.8% against an 86.9% ask.
   - Counted once per ticket they sat on, they hit 84.6% against 87.7%.
   - `*PROT` YES legs show the gap most: 83.6% against 89.4% unique (−5.8 ± 2.2 pp), but 80.1% against 90.9% per ticket (−10.8 ± 2.3). On their own dates, 56 of the 89 missed `*PROT` YES ticket slots came from that date's two most-used assists legs.
   - On December 26, Brandon Ingram 2+ was on 16 tickets and Cameron Boozer 2+ on 13. Both missed, and they account for 29 of that day's 40 missed `*PROT` assists slots.
3. **Potential assists and assist-to-pass add no veto, for the fourth time.**
   - Two-sided contrasts on placed legs, against the ask: thin potential-assist volume +1.6 ± 4.9 pp; low assist-to-pass share −2.1 ± 4.7; lost passing target −5.3 ± 7.8; 20-game window hit rate −2.0 ± 4.3.
   - Every walk-forward haircut built from these flags made Brier worse.
   - Assists per potential assist (conversion) changes sign between the quote panel and placed legs.
4. **Why the legs missed (post-mortem on the realised box, 47 missed YES floors with a box score):**
   - the player's share of teammate makes collapsed: 22;
   - his minutes collapsed: 9;
   - his team made fewer shots while he was on the floor: 8;
   - missed by one assist: 6;
   - other: 2.

   The share collapses are the part potential-assist data would describe, and nothing measured before tip-off predicted them.
5. **Fixes ranked by how much they would have lifted ticket hit rates:**
   - (a) A day-level, cross-wave cap on how many tickets one assists leg may appear on, enforced by switching to another player. The wave cap added on December 26 at 8:48 PM PT covers only one wave.
   - (b) Treat `*PROT` YES assists legs under 96c as the leading at-risk cell. They hit 79.8% against 87.4% (104 unique legs); legs at 96c or more hit 24 of 24.
   - (c) Keep CLA-325's price–cushion conflict tag shadow-only.
   - (d) Add no potential-assist veto, no assist-to-pass veto and no change to Dabble assists.
6. **Nothing is promoted.** This brief ran 33 tested versions, recorded in the multiple-testing count. Protected Picks stays on and `*PROT` stays mandatory on every YES player prop. Dabble slips stay at exactly 16 legs. The stake change is $0.

---

## 0. Verdict

| Question | Answer | Evidence |
|---|---|---|
| Did assists legs cost us tickets? | Rarely, and not in December | Ticket-level: 8 of 297 lost to assists alone; 0 of 70 December fill-recorded tickets [M] |
| Were assists legs mispriced? | No, leg by leg; yes in the way they were reused | Unique legs −0.2 pp; ticket slots −3.1 pp; reuse buckets in §2.2 [M] |
| Does potential-assist or assist-to-pass data predict the misses? | No | §4: every flag's two-sided contrast is within 1.3 SE of zero (lost passing target −5.3 ± 7.8, z ≈ −0.7); every walk-forward haircut except the price cliff made Brier worse; conversion flips sign out of sample [M] |
| What would have raised ticket hit rates? | Spreading tickets across more players (a cap that switches players), the 96c `*PROT` cliff, and shorter tickets | §5 [M]; the cliff was found earlier in CLA-276, CLA-296 and CLA-394 [C] |
| Dabble 16-leg accuracy? | Assists unders are close to coin flips. The sample is too small for a rule | 64 graded unders hit 59.4% against a 63.8% model probability [M] |

---

## 1. Sources, seals and joins

| Input | Rows used | Notes |
|---|---|---|
| `data/real_kalshi_combos.jsonl`, `leg_grades` rows | 786 rows → 737 sealed → 572 deduplicated graded tickets → **297 with an NBA assists leg** | Deduplicated by combo ticker, keeping the row with the fewest unfinalized legs (the CLA-407 method). After deduplication 0 tickets have unfinalized legs |
| Same file, `combo_fill` rows | 115 fills; 70 match assists tickets | Source of stake and filled multiplier. Fills exist only from mid-December |
| `research/loss_autopsy/legs_all.jsonl` | 8,440 rows | Adds player id, actual, minutes and DNP flag where present (649 of the 1,617 assists slots have `actual`) |
| `CLA-140_scripts/pg140.jsonl` | 7,578 player-games, October 20–December 25 | Box line plus on-floor teammate attempts and makes by shot type and the player's assists by type |
| `CLA-140_scripts/feat140.jsonl`, `legs140.jsonl` | 3,636 rows; 2,581 real quotes, December 3–25 | Twin features; quote panel used for the two-sided "passed winner" tests |
| `CLA-230_scripts/tgt230.jsonl` | 3,942 rows | Lost-target share `prev.tos` |
| `CLA-088_scripts/legs_u.jsonl` | 77 graded Dabble NBA assists legs (73 with a model probability) | October 21–December 25 |

**Assists slots and unique legs.**

- **Ticket × assists-leg slots:** 1,617 in total (1,354 hit, 247 missed, 16 void). They break down into 421 `*PROT` YES, 557 standard YES and 623 NO; the remaining 16 are the voids.
- **Unique legs** (ticker plus side): 906 graded, 841 of them with an ask. By month: October 125 slots, November 319, December 1,173.

**Player join.**

- Joined on the ledger player id for 623 slots and on the ticker player token for 829.
- 165 could not be joined. These are mostly accented names, and tokens ending in a position code such as `CHADSCHRODERPG`.
- 1,445 joined slots have an as-of 20-game window (1,267 have 8 or more games).

**Timing guards.**

- Every feature uses only player-games with a Pacific date before the leg's game date.
- Realised fields (box assists, minutes, on-floor teammate makes that night) are used only to grade and attribute misses.
- The play-by-play archive has a hole: November 18–30, part of December 22–23, December 25, and all of December 26 [C: CLA-230]. Of the 49 missed unique YES legs, 26 have no box score on disk for that night; their miss mechanism is `NO_BOX`.

**Own twin check.** The potential-assist twin was rebuilt from `pg140` for every leg, including December 26, which `feat140` lacks. Assists per potential assist from the rebuilt twin correlates **r = 0.995** with CLA-140's on the 452 legs where both exist [M].

**Scope.** NBA only. The stat has no tracked source in the other five core sports, and NCAAB legs are excluded from live tickets by standing order.

---

## 2. Where the assists failures were

### 2.1 Slot versus unique leg [M]

Gap = hit rate minus mean ask, in percentage points. Standard errors are clustered by slate date; G is the number of dates.

| Cell | Ticket slots: n, hit, ask, gap | Unique legs: n, hit, ask, gap |
|---|---|---|
| `*PROT` YES | 377, 80.1%, 0.909, **−10.8 ± 2.3** (G 6) | 128, 83.6%, 0.894, −5.8 ± 2.2 |
| Standard YES | 521, 83.9%, 0.836, +0.3 ± 2.6 (G 30) | 334, 84.7%, 0.831, +1.6 ± 1.9 |
| NO ceilings | 578, 89.1%, 0.893, −0.2 ± 1.7 (G 20) | 379, 88.9%, 0.896, −0.7 ± 1.4 |
| All assists | 1,601, 84.6%, 0.877, −3.1 | 841, 86.8%, 0.869, −0.2 |

For comparison, on the same 297 tickets every other NBA market ran −1.2 pp per slot, NHL 0.0, NFL −5.9, and the NCAA series +1.0. Assists slots were 14.7% of the 1,676 misses on these tickets [M].

### 2.2 Reuse drives the `*PROT` gap [M]

Unique `*PROT` YES legs, by how many tickets each one sat on:

| Tickets per leg | Legs | Hit | Ask | Gap |
|---|---:|---:|---:|---:|
| 1 | 48 | 87.5% | 0.879 | −0.4 ± 1.4 |
| 2–4 | 51 | 82.4% | 0.888 | −6.4 ± 3.3 |
| 5–9 | 26 | 84.6% | 0.933 | −8.7 ± 6.5 |
| 10+ | 3 | 33.3% | 0.890 | −55.7 |

- Single-use legs are priced right. The legs we leaned on hardest missed more often.
- Part of this is selection: the most reused legs were the ones the builder rated safest, and a miss on one of them shows up on every ticket that carried it. Part of it is a December 21/26 date effect; see §2.3.
- Either way, the damage to tickets comes from concentration.

Missed `*PROT` YES slots by date, and the share from that date's two most-used legs:

| Date | Slots | Missed slots | Unique legs missed | From top-2 legs |
|---|---:|---:|---:|---|
| Dec 21 | 140 | 35 | 10 | 14 (Ingram 2+ ×8, Dosunmu 2+ ×6) |
| Dec 22 | 18 | 3 | 1 | 3 (N. Marshall 2+) |
| Dec 23 | 67 | 5 | 3 | 4 (Podziemski 2+ ×3) |
| Dec 25 | 16 | 3 | 1 | 3 (D. Mitchell 4+) |
| Dec 26 | 170 | 40 | 5 | **29** (Ingram 2+ ×16, Boozer 2+ ×13) |
| All `*PROT` dates (includes Nov 10) | 377 | 89 | | 56 |

**How the December 26 reuse happened.** Ingram 2+ was on 16 tickets: three or four rungs in each of four waves (`D26`, `D26EVE`, `D26LIVE`, `D26LATE`) plus three untracked tickets. Boozer 2+ followed the same pattern on 13 [M, `a9_out.txt`].

The ladder builder fills every rung safest-leg first, and the top rung takes every eligible leg (`research/live_snipe/fast_parlay_placer.py:474-494`). So a high-ask leg lands on every rung of a wave by construction.

The wave shared-leg cap is `SHARED_LEG_CAP = 2` with a 5 pp model-edge exemption (`fast_parlay_placer.py:81-82`, `543-627`). It was committed December 26 at 8:48 PM PT (`c3203d137`), after most December 26 tickets were built. Even if it had applied, two slots per wave across four waves still allows 8 of 35 tickets (23%). A text search of `fast_parlay_placer.py` found no day-level or cross-wave cap. That is a search result, not a full read of the file.

### 2.3 Date clustering [M]

Unique YES legs (all series) ran −7.7 pp on December 21 (49 legs) and on December 26 (34 legs), against +1.3 pp on December 23 (48 legs). `*PROT` YES has only 6–7 slate dates, so its clustered standard errors are fragile.

On the same `*PROT` dates, standard YES legs at 0.90–0.96 ran −3.9 ± 4.5 (8 legs). `*PROT` YES legs in that band ran −10.5 ± 3.8 (44 legs). The gap leans toward the `*PROT` series, but the standard-series sample is too small to separate the series from the dates. CLA-394 found the two series matched within +0.4 pp on a larger sample [C].

### 2.4 Standing-order compliance at the time [M]

From December 21 to 26 we still placed 287 assists NO-ceiling slots and 55 standard-series YES slots. The current placer rejects both: "player/non-team NO not allowed" and "YES player prop is not *PROT" (`fast_parlay_placer.py:364-370`). The ledger does not show whether those tickets were built before that check or through another path. NO ceilings ran −0.7 pp unique and standard YES +1.6 pp, so on this sample neither rule changes accuracy. Both rules stay as written.

---

## 3. Post-mortem: why the legs missed

### 3.1 Mechanism classes (realised box only; never a feature)

For a missed YES floor, checked in this order:

- `DNP`: no minutes.
- `MINUTES`: minutes under 0.75 × the as-of 20-game minutes.
- `VOLUME`: on-floor teammate makes under 0.75 × (as-of makes per minute × tonight's minutes).
- `SHARE`: assists ÷ on-floor teammate makes under 0.6 × the as-of share.
- `NARROW`: finished exactly one assist short.
- `OTHER`: none of the above.

NO ceilings use the mirror classes `MIN_UP`, `SHARE_UP`, `VOLUME_UP` and `NARROW`.

| Side | With a box score | Share | Minutes | Volume | Narrow | Other | No box |
|---|---:|---:|---:|---:|---:|---:|---:|
| YES, unique misses | 47 | **22** (47%) | 9 (19%) | 8 (17%) | 6 | 2 | 26 (+2 no history) |
| YES, slot-weighted | 105 | 61 | 20 | 12 | 10 | 2 | 71 |
| NO, unique misses | 36 | 24 share up (67%) | 8 minutes up | 0 volume up | 3 | 1 | 9 |

- This repeats CLA-140's split, where 23 of 28 high-confidence floor misses were share-driven [C]. In a single game, about 75% of the variance in assists is the player's share of teammate makes, 17% is shot volume while he is on the floor, and 10% is teammate shooting [C: CLA-140].
- Potential assists measure the volume-and-conversion part, which is the minority of misses. The share part comes from game script and role, and nothing pre-game in our data sees it.
- Missed YES floors finished on: 2+ legs at 1 assist (28) or 0 (11); 4+ legs at 3 (7).

### 3.2 Every missed `*PROT` YES leg [M]

| Date | Leg | Ask | Tickets | Cushion class | m20 / n20 | min20 → min | PA per game | AST ÷ pass proxy | Realised | Mechanism |
|---|---|---:|---:|---|---|---|---:|---:|---:|---|
| Nov 10 | SGA 4+ | 0.81 | 3 | BARE | 4.9 / 10 | 32.9 → 29 | 11.2 | 0.15 | 3 | VOLUME |
| Dec 21 | B. Ingram 2+ | 0.88 | 8 | UNVERIFIED | 4.7 / 7 | 30.3 → 24 | 10.1 | 0.20 | 0 | SHARE |
| Dec 21 | A. Dosunmu 2+ | 0.91 | 6 | BARE | 3.0 / 20 | 34.2 → 24 | 6.9 | 0.15 | 1 | MINUTES |
| Dec 21 | J. McDaniels 2+ | 0.91 | 6 | THIN | 4.4 / 20 | 34.9 → 32 | 9.5 | 0.21 | 0 | SHARE |
| Dec 21 | B. Burries 2+ | 0.92 | 4 | BARE | 3.0 / 20 | 24.9 → 33 | 7.4 | 0.20 | 1 | SHARE |
| Dec 21 | J. Randle 2+ | 0.94 | 4 | THIN | 4.4 / 20 | 33.9 → 22 | 10.3 | 0.17 | 1 | MINUTES |
| Dec 21 | B. Adebayo 2+ | 0.86 | 2 | BARE | 3.3 / 20 | 33.2 → 36 | 7.4 | 0.16 | 0 | SHARE |
| Dec 21 | Q. Grimes 2+ | 0.75 | 2 | BARE | 2.9 / 20 | 29.9 → 20 | 6.0 | 0.19 | 0 | MINUTES |
| Dec 21 | Z. Williamson 2+ | 0.81 | 1 | UNVERIFIED | — | — | — | — | — | NO_BOX |
| Dec 21 | C. Braun 2+ | 0.75 | 1 | BARE | 2.4 / 19 | 33.1 → 19 | 5.5 | 0.18 | 1 | MINUTES |
| Dec 21 | M. Strus 2+ | 0.79 | 1 | BARE | 2.8 / 15 | 24.3 → 20 | 6.0 | 0.24 | 1 | VOLUME |
| Dec 22 | N. Marshall 2+ | 0.81 | 3 | BARE | 3.1 / 18 | — | 7.0 | 0.21 | — | NO_BOX |
| Dec 23 | B. Podziemski 2+ | 0.91 | 3 | UNVERIFIED | — | — | — | — | — | NO_BOX |
| Dec 23 | G. Antetokounmpo 4+ | 0.82 | 1 | BARE | 5.8 / 20 | — | 13.9 | 0.19 | — | NO_BOX |
| Dec 23 | T. Maxey 4+ | 0.83 | 1 | BARE | 5.1 / 20 | — | 11.6 | 0.19 | — | NO_BOX |
| Dec 25 | D. Mitchell 4+ | 0.95 | 3 | CORE | 9.3 / 20 | 35.1 → 20 | 19.8 | 0.38 | 2 | MINUTES |
| Dec 26 | B. Ingram 2+ | 0.90 | 16 | THIN | 4.1 / 8 | — | 9.4 | 0.19 | — | NO_BOX |
| Dec 26 | C. Boozer 2+ | 0.85 | 13 | CORE | 5.1 / 15 | — | 11.0 | 0.22 | — | NO_BOX |
| Dec 26 | D. Murray 2+ | 0.92 | 6 | BARE | 3.8 / 16 | — | 8.4 | 0.21 | — | NO_BOX |
| Dec 26 | K. Wagler 2+ | 0.82 | 4 | BARE | 2.5 / 20 | — | 6.0 | 0.16 | — | NO_BOX |
| Dec 26 | J. Green 2+ | 0.88 | 1 | UNVERIFIED | — | — | — | — | — | NO_BOX |

Column notes: m20 is the player's mean assists over his last 20 games on disk, and n20 the number of those games. "AST ÷ pass proxy" is assists ÷ (assists + FGA + 0.44 FTA + turnovers), the stand-in for assist-to-pass %, because true passes are not on disk.

What the table shows:

- 18 of the 21 are 2+ floors, the rung CLA-325 found weakest for players averaging under 5 [C].
- 13 of 21 are BARE or UNVERIFIED, and only 2 are CORE.
- Every one of the 21 was priced under 96c.
- Potential assists per game for the 2+ misses run from 5.5 to 11.0. The 2+ `*PROT` hits sit in the same range (§4.1), so the twin does not separate them.

---

## 4. Two-sided tests of the topic features

### 4.1 Leg-level contrasts on placed legs [M]

These are unique legs. "Unflagged" means the same side without the flag. The contrast is the flagged gap minus the unflagged gap, with date-clustered standard errors combined. Every threshold was fixed before the outcome was read; most come from earlier briefs.

| Flag | Definition | Flagged: n, hit, ask, gap | Unflagged: n, hit, ask, gap | Contrast |
|---|---|---|---|---|
| PA_THIN | YES; 0.5 × potential assists per game < rung + 0.5 | 42, 69.0%, 0.680, +1.0 ± 4.3 | 420, 86.0%, 0.865, −0.6 | +1.6 ± 4.9 |
| LOW_A2P | YES; assist-to-pass proxy < 0.15 | 55, 76.4%, 0.787, −2.3 ± 4.3 | 407, 85.5%, 0.857, −0.2 | −2.1 ± 4.7 |
| LOST_TGT | YES; CLA-230 `prev.tos` ≥ 0.20 | 62, 79.0%, 0.840, −5.0 ± 7.6 | 400, 85.3%, 0.850, +0.3 | −5.3 ± 7.8 |
| WIN_RATE | YES; last-20 window cleared the rung in < 85% of games | 150, 76.7%, 0.784, −1.8 ± 4.0 | 312, 88.1%, 0.879, +0.2 | −2.0 ± 4.3 |
| WEAK_CUSH | YES; CLA-325 class BARE or UNVERIFIED | 318, 81.1%, 0.815, −0.3 ± 2.2 | 144, 91.7%, 0.924, −0.7 | +0.4 ± 3.3 |
| PROT_U96 | `*PROT` YES with ask < 0.96 | 104, 79.8%, 0.874, **−7.6 ± 2.3** | 358, 85.8%, 0.841, +1.6 | **−9.2 ± 2.9** |
| OVEREXP (slots) | Slot beyond 25% of the day's assists tickets | 105, 80.0%, 0.859, −5.9 ± 7.5 | 1,371, 85.3%, 0.878, −2.5 | −3.4 ± 7.6 |
| NO_CEIL | Any assists NO | 379, 88.9%, 0.896, −0.7 ± 1.4 | YES 462, 84.4%, 0.849, −0.4 | −0.2 ± 2.3 |

How to read the table:

- The topic flags pick out legs that hit less often. The market already prices them lower, so the gap against the ask stays near zero.
- `PROT_U96` is the only contrast past 3 SE. It is not new (CLA-276, CLA-296, CLA-394), and it rests on 6–7 dates.
- Within `*PROT` dates, legs at 0.96 or more hit **24 of 24** (unique) and 94 of 94 (slots).

### 4.2 Cushion class inside `*PROT` [M]

| `*PROT` YES unique | n | Hit | Ask | Gap |
|---|---:|---:|---:|---:|
| CORE + THIN | 57 | 91.2% | 0.931 | −1.9 ± 3.7 |
| BARE + UNVERIFIED | 71 | 77.5% | 0.864 | −8.9 ± 1.5 |
| CORE + THIN, ask ≥ 0.90 | 45 | 91.1% | 0.948 | −3.6 ± 3.9 |
| BARE + UNVERIFIED, ask ≥ 0.90 (the CLA-325 conflict tag) | 23 | 82.6% | 0.933 | −10.7 ± 2.4 |
| December 26 only: weak class at 0.90+ / strong class at 0.90+ | 7 / 13 | 85.7% / 92.3% | 0.951 / 0.958 | −9.4 / −3.5 |

- The conflict tag points the same way as in CLA-325. But these legs overlap CLA-325's own sample: its quote panel covers December 3–25, and December 26 was its only out-of-sample day. So this is **not an independent confirmation**.
- Ticket slots show why class alone is not enough. CORE and THIN slots ran −9.6 ± 3.8, because Boozer (CORE) sat on 13 tickets and Mitchell (CORE) on 3.

### 4.3 Conversion (assists per potential assist), the one topic-specific lead [M]

Conversion terciles were cut on the December 3–15 quotes (0.4346 and 0.4588) and applied unchanged afterwards. Low conversion means many potential assists that teammates missed. Gaps are against the tight Kalshi mid.

| Sample | Low conversion | Mid | High |
|---|---|---|---|
| Quote panel, YES 0.90+, December 3–15 | 34, −4.8 ± 7.3 | 40, +7.0 | 42, −2.9 ± 4.8 |
| Quote panel, YES 0.90+, December 16–25 | 27, −10.4 ± 10.1 | 34, +1.9 | 45, +3.0 ± 2.7 |
| Quote panel, NO 0.90+, all dates | 163, −1.1 ± 1.3 | 151, −2.0 | 160, +0.9 ± 1.4 |
| Placed unique YES 0.90+ (vs ask) | 50, −3.3 ± 5.5 | 52, −3.3 | 66, **−7.6 ± 4.1** |
| Placed unique NO 0.90+ (vs ask) | 80, **−6.8 ± 2.2** | 80, +1.1 | 55, +0.8 |

- On the quote panel, low-conversion YES floors look weak: −7.3 ± 5.7 pooled, 24 players.
- On placed legs the weakest YES tercile is the *high*-conversion one. The sign flips between samples.
- Placed NO ceilings on low-conversion players ran −6.8 ± 2.2. That fits regression to the mean (unlucky passers bounce up), but the quote panel shows only −1.1 ± 1.3, and NO ceilings are already banned.
- Walk-forward on the quote panel (YES 0.90+, 222 legs): a low-conversion haircut moves Brier from 0.0694 to 0.0694 (−0.4 × 10⁻⁴). A high-conversion bonus makes it worse (+4.0 × 10⁻⁴).
- Assists per potential assist relative to raw assists, high tercile, ran −5.0 pp (73 legs). Luck terciles ran −2.9 / +2.7 / 0.0. Both are noise at this size.

**Verdict:** conversion is logged as a diagnostic only.

### 4.4 Walk-forward Brier on placed unique legs [M]

Each flag gets a haircut equal to its mean gap on earlier dates, shrunk by n ÷ (n + 40). It is applied to the ask on each new date (841 legs):

| Flag | Flagged | Brier, ask | Brier, adjusted | Change (× 10⁻⁴) |
|---|---:|---:|---:|---:|
| PROT_U96 | 104 | 0.1131 | 0.1128 | **−3.3** |
| WEAK_CUSH | 318 | 0.1131 | 0.1134 | +2.8 |
| PA_THIN | 42 | 0.1131 | 0.1132 | +0.6 |
| LOW_A2P | 55 | 0.1131 | 0.1132 | +0.7 |
| LOST_TGT | 62 | 0.1131 | 0.1133 | +2.0 |
| WIN_RATE | 150 | 0.1131 | 0.1134 | +2.7 |
| STD_YES | 334 | 0.1131 | 0.1133 | +1.2 |

Only the price cliff improves Brier, and by a small amount.

### 4.5 Calibration of the ask on placed unique assists legs [M]

| Ask band | n | Hit | Mean ask | Brier |
|---|---:|---:|---:|---:|
| < 0.80 | 133 | 76.7% | 0.685 | 0.180 |
| 0.80–0.85 | 107 | 74.8% | 0.822 | 0.195 |
| 0.85–0.90 | 174 | 89.7% | 0.872 | 0.093 |
| 0.90–0.93 | 150 | **82.7%** | 0.911 | 0.150 |
| 0.93–0.96 | 161 | 95.7% | 0.939 | 0.042 |
| ≥ 0.96 | 116 | 95.7% | 0.976 | 0.042 |

The 0.90–0.93 band is the hole, on both sides [M, `a10_out.txt`]:

- YES: 81.1% of 74 legs. 51 of them are 2+ floors, and 35 of the 45 with history are on players averaging under 5 assists.
- NO ceilings: 84.2% of 76 legs.

---

## 5. Ticket counterfactuals

### 5.1 Dropping flagged assists legs, no replacement [M]

These are the 297 tickets with an assists leg. Tickets are "saved" when every miss on them sits in the dropped set. "Median multiplier kept" is the median product of the dropped legs' asks over the tickets the rule touches; the multiplier shrinks by that factor.

| Rule | Tickets touched | Legs dropped | Misses removed | Winners passed | Tickets saved | Left on 1 miss | Median multiplier kept |
|---|---:|---:|---:|---:|---:|---:|---:|
| PROT_U96 | 72 | 288 | 75 | 208 | 0 | 3 | 0.69 |
| WEAK_CUSH | 184 | 609 | 113 | 491 | 8 | 10 | 0.75 |
| PA_THIN | 40 | 74 | 24 | 50 | 0 | 8 | 0.71 |
| LOW_A2P | 71 | 109 | 28 | 81 | 1 | 7 | 0.86 |
| LOST_TGT | 71 | 133 | 37 | 96 | 0 | 2 | 0.82 |
| Topic union (PA_THIN, LOW_A2P or LOST_TGT) | 131 | 256 | 69 | 187 | 3 | 11 | 0.81 |
| OVEREXP (25% day cap) | 47 | 110 | 25 | 85 | 1 | 5 | 0.80 |
| Standing (NO ceilings, standard YES) | 259 | 1,191 | 158 | 1,022 | 8 | 25 | 0.65 |
| Every assists leg | 297 | 1,617 | 247 | 1,354 | 8 | 26 | 0.60 |

Miss count per ticket before any rule:

| Misses | 0 | 1 | 2 | 3 | 4 | 5 | 6 or more |
|---|---:|---:|---:|---:|---:|---:|---:|
| Tickets | 2 | 22 | 28 | 27 | 36 | 33 | 149 |

- The 8 savable tickets ran October 28 to December 2. Each had 14 to 42 legs, and every miss on them was a standard-series YES assists leg that was BARE or UNVERIFIED. Four of them, on December 2, carried 2+ legs priced 0.53–0.60, which are boosters, not floors.
- None of the 8 has a recorded fill, so the dollars forgone cannot be computed. The four with a ledger stake carried about $1.06 each.

### 5.2 Switch player instead of drop [M]

Each dropped leg is replaced by a CORE-class `*PROT`-equivalent leg that hits with probability p_rep:

| Rule | Wins as placed | Expected wins, p_rep 0.96 | Expected wins, p_rep 0.93 |
|---|---:|---:|---:|
| WEAK_CUSH | 2 | 7.0 | 5.5 |
| Standing + PROT_U96 | 2 | 6.4 | 4.7 |
| OVEREXP | 2 | 2.9 | 2.8 |
| PROT_U96 | 2 | 2.0 | 2.0 |

Where p_rep comes from: on the quote panel, CORE YES quotes at 0.90+ under 5c wide hit 95.6% against 0.959 (December 3–15, 45 legs) and 97.2% against 0.951 (December 16–25, 36 legs). THIN quotes hit 97.6% and then 89.6% [M]. So a switch pool exists most days, though it is thin.

### 5.3 December, in dollars [M]

| | Tickets | Staked | Won |
|---|---:|---:|---:|
| December fill-recorded tickets with an assists leg | 70 | $212.88 | 0 |
| With at least one assists miss | 36 | $113.73 | 0 |

- Assists legs were 62 of the 395 misses on these tickets.
- On 0 tickets were assists the only misses. On 2 tickets, removing the assists misses would have left one other miss.
- The closest case is a December 23 ticket: 96 legs, 35 of them assists, 2 misses (1 assists), $1.49 staked, filled at 359.5×.

### 5.4 Ticket length is the binding failure (context, not this topic) [M]

Expected wins are the sum of each ticket's joint ask, on the 270 tickets with asks for at least 90% of legs:

| Legs per ticket | Tickets | Mean joint ask | Expected wins | Actual wins |
|---|---:|---:|---:|---:|
| 1–7 | 1 | 0.6750 | 0.68 | 0 |
| 8–15 | 31 | 0.0615 | 1.91 | 0 |
| 16–29 | 65 | 0.0276 | 1.80 | 1 |
| 30–59 | 126 | 0.0108 | 1.37 | 0 |
| 60+ | 47 | 0.0014 | 0.07 | 0 |

- The median ticket carried 37 legs, and 149 of 297 tickets had six or more misses.
- Even perfect assists selection cannot rescue a ticket whose other 30 legs carry four misses.
- Expected 5.8 wins on these 270 tickets, actual 1. That is a ticket-construction problem, and exactly what per-slot underperformance compounding over many legs produces.

---

## 6. Dabble 16-leg accuracy [M]

There are 77 graded Dabble NBA assists legs (October 21 to December 25), all inside 16-leg slips; 73 carry a model probability.

| Side | n | Hit | Model p | Gap (date-clustered) |
|---|---:|---:|---:|---:|
| Under ("less") | 64 | 59.4% | 0.638 | −4.4 ± 6.8 (14 dates) |
| Over ("more") | 9 | 77.8% | 0.563 | +21.5 ± 6.3 (4 dates) |

- Under misses are right-tail breakouts: Jamal Shead 16 assists on a 6.5 line, Collin Gillespie 10 on 3.5, Dyson Daniels 12 on 5.5. Eight of them came on October 30.
- By cushion (line minus as-of 20-game mean, 59 joined), unders with a cushion of 0 to 1.5 assists hit 50.0% against a 64.6% model probability (32 legs, 10 dates).
- That points the same way as the assists NO-ceiling finding from CLA-140 and CLA-325 [C], but it is too small to act on.
- **No Dabble rule is proposed.** If Blaine wants one, the natural shadow check is "assists under only with a cushion of 2+ assists" [P], logged until it reaches about 150 graded legs. Slips stay at exactly 16 legs either way.

---

## 7. Fixes ranked by ticket impact

All of these are proposals for Blaine. None is live.

**F1 — Day-level, cross-wave exposure cap, enforced by switching players** [P; risk control]

- Rule: one assists leg (ticker plus side) on at most 25% of the slate's planned tickets. Legs priced at 96c or more may sit on up to 50%. Count across every wave and any untracked ticket. When the cap binds, take a different player's floor at the same or a safer rung; never the same player's tighter rung.
- Why the 50% allowance keys on price rather than cushion class: `*PROT` assists slots at 0.96 or more hit 94 of 94, while Boozer 2+ was CORE at 85c and missed on 13 tickets.
- What it would have changed [M, `a10_out.txt`]: on December 26, Ingram 2+ (16 tickets) and Boozer 2+ (13) would each have been held to 9 of 35. That removes 11 of the day's 29 missed slots from those two legs. Across all dates it removes 25 missed slots and 82 hit slots, which would be refilled by switching players.
- A CORE-based 50% allowance, the first draft of this rule, removes only 7 missed slots on December 26 (21 in all).
- It adds the cross-wave layer that the wave cap (`fast_parlay_placer.py:81`, `550`) lacks.
- It also removes the model-edge exemption for assists legs, because model edge is not evidence: the mid is the leg probability [C: CLA-204, CLA-261, CLA-274].
- Why this is first: the per-slot gap comes from concentration, not from mispricing (§2.2). No t-test is needed for a cap that limits correlated exposure, but it is Blaine's call.

**F2 — 96c cliff on `*PROT` YES assists floors** [C/M; already a lead]

- Under 0.96: 79.8% against 87.4% (104 unique legs). At 0.96 or more: 24 of 24.
- This brief adds only that the 0.90–0.93 band of assists 2+ floors is the worst cell (§4.5).
- Keep it as the CLA-394 lead under its own forward test. Do not double-count it with a cushion haircut (the CLA-397 lesson [C]).

**F3 — Price–cushion conflict tag stays shadow** [M]

- Same direction here (−10.7 ± 2.4 on 23 legs), but the sample is not independent of CLA-325's.
- Its CLA-325 forward test (about 260 flagged legs) stands.

**F4 — No potential-assist, assist-to-pass, lost-target or conversion veto** [M]

- 33 tested versions in this brief, none promotable (§9.3).
- Log the twins as diagnostics in the shadow row only.

**F5 — Post-mortem attribution on every graded assists leg** [P; audit]

- Write `miss_mechanism` (§3.1) into each graded leg so the next review can count SHARE, MINUTES and VOLUME without rebuilding lineups.
- First, backfill the ESPN summary hole for November 18–30 and December 22–26. 26 of the 49 missed unique YES legs could not be attributed without it.

**F6 — Shorter tickets** [context]

- This is outside this topic's scope and is the largest lever (§5.4).
- It belongs to the combo-construction briefs (CLA-305, CLA-393), not to NBA-03.

---

## 8. Prototype and shadow schema

`CLA-419_scripts/cla419_assists_audit.py` was **executed in this session**: `--selftest` passed 24 checks, and `--replay` re-tagged all 1,617 sealed slots. Its parts:

- `cushion_class()`: the CLA-325 cut points, frozen.
- `pa_twin()`: the CLA-140 potential-assist twin.
- `audit_leg()`: pre-bet tags.
- `miss_mechanism()`: post-mortem attribution.
- `--selftest` and `--replay`.

Shadow row, schema `cla419.nba03.audit.v1`, one row per ticket × assists leg, written before placement:

```json
{"schema": "cla419.nba03.audit.v1", "slate": "2026-12-26", "combo": "<ticket id or planned label>",
 "ticker": "KXNBAASTPROT-26DEC26MEMLAC-LACBINGRAM7-2", "side": "yes", "prot": true, "rung": 2, "ask": 0.90,
 "cushion_class": "THIN", "m20": 4.12, "n20": 8,
 "day_slot_index": 16, "day_cap": 9,
 "tags": ["WARN_PROT_UNDER_96", "SWITCH_PLAYER_DAY_CAP"],
 "topic_diag": {"pa20": 9.39, "conv20": 0.44, "a2p": 0.19, "tos": null},
 "stake_change_usd": 0.0,
 "outcome_postmortem": "miss", "miss_mechanism": "NO_BOX"}
```

Tag meanings:

| Tag | Action |
|---|---|
| `BLOCK_NO_CEILING`, `BLOCK_STD_YES` | Already enforced by `fast_parlay_placer.py:364-370` |
| `WARN_PROT_UNDER_96` | Shadow |
| `SHADOW_PRICE_CUSHION_CONFLICT` | Shadow |
| `SWITCH_PLAYER_DAY_CAP` | The F1 proposal |

`outcome_postmortem` and `miss_mechanism` are filled only after settlement.

Replay on sealed history [M]:

| Tag | Slots | Hit rate |
|---|---:|---:|
| `BLOCK_NO_CEILING` | 623 | 88.9% |
| `BLOCK_STD_YES` | 557 | 84.0% |
| `WARN_PROT_UNDER_96` | 283 | 73.5% |
| `SHADOW_PRICE_CUSHION_CONFLICT` | 84 | 75.0% |
| `SWITCH_PLAYER_DAY_CAP` | 107 | 76.6% |

Integration pseudocode for F1 (proposal; not applied to production):

```text
before build_wave(pool, ...):
    day_usage = count of (ticker, side) over data/real_bets/<slate>_*.json receipts already placed today
    planned   = tickets already placed today + tickets in this wave
for each candidate assists leg l, in safest-first order:
    cap = ceil((0.50 if l.ask >= 0.96 else 0.25) * planned)
    if day_usage[l] >= cap:
        candidates = other players' assists or other *PROT floors, same or safer rung, ask >= floor, not on ticket
        take candidates[0] if any, else drop l      # never l's own tighter rung
    else:
        day_usage[l] += 1
no model-edge exemption for player-prop legs
```

---

## 9. Promotion criteria and forward test

### 9.1 Rules for any promotion

Every promotion needs all of the following:

- Blaine has seen it and said yes.
- It is forward-only and pre-registered.
- The December 27 slate stays an untouched holdout.
- Backtest 05 stays first.
- Forward t ≥ 3.0, clustered by slate date.
- The same sign in both halves of the forward window.
- A walk-forward Brier gain over the tight mid.
- A single-contract paper test before any ticket use.

### 9.2 Forward tests to run (start December 28)

| ID | Hypothesis | Measure | Stop and decide |
|---|---|---|---|
| FT-419-A (F1) | A day cap lowers the share of a day's missed assists slots coming from the top-2 legs | Share of missed slots from the top-2 legs, and the number of tickets on 0–1 misses, for days with the cap logged in shadow against actual | 20 slate dates; Blaine decides, since it is a risk control |
| FT-419-B (F3) | Weak-cushion `*PROT` floors at 0.90+ hit under their ask | Unique legs, gap against ask, date-clustered | About 260 flagged legs [C: CLA-325] or 40 dates |
| FT-419-C (diagnostic) | Low conversion predicts a breakout above a ceiling | Quote-panel NO legs at 0.90+, gap against mid | Log only; review at 30 dates; NO ceilings stay banned regardless |

### 9.3 Multiple-testing count for this brief (33 versions)

| Group | Versions |
|---|---:|
| Leg-level flags | 9 |
| `*PROT` class splits | 2 |
| Walk-forward haircuts | 7 |
| Conversion tercile panels | 6 |
| Conversion walk-forward arms | 2 |
| Potential-assist-to-assist tercile | 1 |
| Luck tercile | 1 |
| Dabble side and cushion splits | 2 |
| Day-cap variants | 3 |
| **Total** | **33** |

No version is promoted. The one contrast past 3 SE (the price cliff) is a prior lead, not a discovery here.

---

## 10. Limits and what was not verified

- **True tracking data is absent.** Potential assists, passes made and secondary assists (NBA Stats `leaguedashptstats`, Passing) are not on disk. Everything here uses the play-by-play twin and a box-score proxy for assist-to-pass [C: CLA-140].
- **The archive hole.** No box score exists for December 26 or for most of December 22–25, so 26 of 49 missed unique YES legs have mechanism `NO_BOX`.
- **Few `*PROT` dates.** `*PROT` YES spans 6–7 slate dates, so clustered errors with that few clusters understate uncertainty. Treat any `*PROT` z above about 2.5 as suggestive only.
- **The day cap is untested as a whole policy.** OVEREXP uses ticket order within a day as a proxy for placement order. Placement times were not joined, so which slot is "the 10th" is approximate.
- **Fill data starts mid-December.** Stake and multiplier exist only for fill-recorded tickets. The 8 savable tickets have no fill, so their forgone payout is unknown.
- **165 assists slots (10%) had no player join.** These are mostly accented names and position-suffix tokens.
- **Code references are to the working tree on December 27, 10:30 PM PT.** That is `fast_parlay_placer.py` at its December 26 commit `c3203d137` plus any uncommitted edits; I did not diff the file. Other agents edit production files during sessions; recheck the line numbers before acting on them.
- **I did not verify** whether the December 21–26 NO-ceiling and standard-YES placements predate the placer's standing-rule check or came through another path (§2.4).

---

## 11. Files

All in `research/claude_architect/reports/CLA-419_scripts/`. Each script ran with `python3 <script>`, and its stdout was saved beside it.

| File | Content |
|---|---|
| `stage1_tickets.py` → `tickets.jsonl`, `ast_legs.jsonl` | Sealed, deduplicated graded tickets (572); assists slots (1,617) with ledger enrichment |
| `stage2_features.py` → `ast_legs_feat.jsonl` | As-of window (m20, min20, n20, sd, window rung rate), own potential-assist twin (pa20, pa36, conv20), assist-to-pass proxy, CLA-140 and CLA-230 twins, realised box (`r_*`, post-mortem only) |
| `a1_concentration_mechanism.py` → `a1_out.txt`, `unique_legs.jsonl` | Slot against unique, reuse buckets, top-2 concentration, miss mechanisms |
| `a2_flags_counterfactuals.py` → `a2_out.txt`, `ast_legs_flagged.jsonl`, `fills_slim.json` | Flags, leg contrasts, ticket counterfactuals |
| `a3_dates_tickets_walkforward.py` → `a3_out.txt` | Same-date series comparison, assists-only losers, ticket length, walk-forward Brier, calibration, switch pool |
| `a4_details.py` → `a4_out.txt` | Missed `*PROT` table, class inside `*PROT`, December dollars, luck and potential-assist terciles, Dabble |
| `a5_conversion_test.py` → `a5_out.txt` | Conversion tercile test, both sides, walk-forward |
| `a6_context.py` → `a6_out.txt` | Market-group gaps, switch-player counterfactual |
| `a7_compliance.py` → `a7_out.txt` | Side and series mix by date |
| `a8_dabble_cushion.py` → `a8_out.txt` | Dabble assists by cushion |
| `a9_wave_tags.py` → `a9_out.txt` | Waves carrying the most-reused legs |
| `a10_checks.py` → `a10_out.txt` | 0.90–0.93 band composition; day-cap variants (CORE 50%, ask ≥ 0.96 at 50%, flat 25%) |
| `cla419_assists_audit.py` → `shadow_replay.jsonl` | Prototype (selftest passes) and replay |
| `peek.py` | Field-layout check of the reused extracts |
