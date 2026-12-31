# CLA-882 — Live and sharp-market integration: follow-through on CLA-797 (as-of live/sharp block v2), pass 3

Claude Architect Worker 3 (Architect/Professor; Devon builds, Maya audits, Sora explores), 2026-12-30, 02:06 to about 02:55 AM PT. Research, audit and shadow prototype only.

**What I did not do.** I placed no bets, sent or accepted no RFQs, touched no Dabble slip, edited no production code, restarted nothing and ran no git command. I opened no SQLite database, no `-wal`/`-shm` file, no parquet file and no protected app, and made no network call. I printed no secrets. Nothing was sent to Runpod: every pass ran locally in seconds.

**Seal.** Graded outcomes were read for one slate only: **Dec 23, 2026**, restricted to tickers with a date token of `26DEC23`–`26DEC26`. For the Dec 27, 28 and 29 slates I read only fill-time fields (order clock, quotes, start times, phase labels, injury and state stamps, Protected Picks flags). No result, settlement or grade for a Dec 27+ game was opened. Dec 25–26 rows were re-run for process parity only; their outcomes stay as CLA-797 reported them.

**Runner limits.** `python3` needs approval in this runner, so **every number comes from executed inline `jq`**. The v2.1 prototype is three jq stages (`CLA-882_scripts/stage_p882.jq`, `stage_g882.jq`, `stage_t882.jq`). CLA-797's Python port was not updated and remains unexecuted; it is now one version behind.

**Evidence tags.** [M] measured here · [R] taken from a named earlier report · [P] proposed, not tested.

---

## Executive summary

CLA-797 built `cla797.asof_live.v2` and replayed it on two slates (Dec 25–26). It left five items owed: feed G4 with real book polls, forward-log the news flags, join other sports' news, run the Python port, and get the receipt fields approved. It also listed ten stage defects found on a desk-check. This pass does three new things: it fixes the defects in an executed **v2.1**, it grades a **third date (Dec 23)** that v2 never saw, and it runs the stage as a **process census on the first 106 tickets placed after the Dec 27 directive** (Dec 27–29, 6,288 legs, no outcomes).

1. **v2 would have crashed or failed open on the new placer's rows. v2.1 is executed and fixes it.** [M]
   - v2's time parser cannot read `2026-12-24T03:30Z` (no seconds). That form is on every Dec 23 leg tip and on the Dec 29 `game_tip_utc`.
   - v2 read ticket-level `live: true` as "in-play ticket". On Dec 27–29 that flag is true on **105 of 106 tickets**, including all 28 Dec 27 tickets whose legs are all labelled pregame. It marks a live order, not an in-play ticket. Read v2's way, it switches off the pregame in-play block.
   - v2.1 ignores `live`, takes the mode from an explicit `ticket_mode` (fallback: tag), parses all five timestamp shapes on disk, and adds four things: a start-conflict flag, a per-sport early-phase block, an in-game state freshness gate (G5), and an NCAAB switch.
   - The 19 CLA-797 regression assertions pass 19/19 on v2.1. Twelve new fixture legs cover the new branches.
2. **Third date: the two-date "in-play is not a loss" result does not hold on Dec 23.** [M]
   - Legal legs placed in the first 20 minutes of play hit **80.8% against an ask of 88.6** (52 legs, 5 games, −7.8 pp, game z −1.70; 10 misses against 5.95 expected).
   - Legal legs placed later than that hit 88.7% against 88.8 (53 legs).
   - Pooled with CLA-797's Dec 25–26 cells: first 20 minutes −5.7 pp (63 legs, 10 misses vs 6.41); after 20 minutes +0.1 pp (92 legs, 11 vs 11.09).
   - So the in-play shortfall is the early window, and it comes and goes by date. G1's early block stays a process rule; three dates cannot make it an accuracy veto.
3. **The +5 pp "everything legal beats its ask" effect on Dec 25–26 was a date effect.** [M] On Dec 23, legal pregame legs hit 92.9% against an ask of 92.5 (367 legs, +0.45 pp, z 0.33, Brier 0.064). PASS-type cells carry no excess once the Christmas slates are set aside. `p_leg` stays the mid (ask for `*PROT` at 96c+).
4. **`*PROT` YES under 96c loses on Dec 23 too; 96c+ is perfect again.** [M] Under 96c: 109 legs, 84.4% vs 90.1 (−5.7 pp, z −1.73, 17 misses vs 10.8). At 96c+: **30/30**. Pooled with Dec 25–26: under 96c −4.8 pp on 318 legs (51 misses vs 35.7); 96c+ 75/75.
5. **Yet 85–89% of the `*PROT` YES legs placed on Dec 27–29 were under 96c.** [M] Counts by slate: 1,184 of 1,396, 998 of 1,155, 193 of 216. CLA-871 traced this to the live band's `max_ask 0.95`, which excludes the 96c+ class. This is a research rule, not a standing order, so it is a finding for Blaine, not a compliance breach.
6. **Compliance moved the right way after Dec 27, then slipped on Dec 29.** [M]
   - Unprotected YES props: 75 / 123 / 148 legs on Dec 23 / 25 / 26, then **0 / 0 / 0** on Dec 27–29.
   - Protected Picks off: 10 and 22 tickets on Dec 25–26, **0 and 0** on Dec 27–28, then **13 of 47** on Dec 29 (the `D29_RINSER_CBB*` family, `D29_RINSER_LOCKS75`, `D29_NIGHT_2`).
   - Missing start time: 0 legs on Dec 27–28, then **997 of 2,316 legs (43%)** on Dec 29, on 18 tickets (the `D29_RETRY_*` and `D29_RINSER_*` paths; 893 of the legs are NCAAB).
7. **Freshness gates can pass for the first time, on one path each.** [M]
   - Injury: the five `D29_OPEN_*` tickets stamp `injury_fetched_at` on 150 legs. The fetch was 2–4 minutes old at the order. G3 is FRESH on 146 player legs. Every other player leg on Dec 27–29 (3,020) is `STATUS_NO_CLOCK` or `NO_RECORD`.
   - In-game state: the `D29_LIVE*` tickets stamp `quoted_state_at` on all 156 in-play legs, 4–34 seconds before the order (median 6 s). G5 passes all 156. The 950 in-play legs on Dec 23–28 have no stamp.
8. **Sharp-book steam (G4) is still blind on 100% of placed legs.** [M] No fill row carries two polls. A single `sharp_p` exists on 551 of 7,961 Dec 26–29 legs (6.9%). Only 291 of those carry `sharp_age_min`, and it is exactly 0 on 133 (it is the cache file's age, CLA-635). The Odds API 5M feed's `commence_time` does reach fills (`start_source = odds_api_commence` on 1,561 legs).
9. **Start-time defects reached real fills.** [M]
   - Dec 28: 96 legs carry a start 170 minutes (19 NHL) or 180 minutes (77 NBA) later than the Odds API or ESPN start. None was placed in play, because the v2.1 start is the minimum over sources.
   - Dec 27: 16 `*PROT` legs on four tickets filled 1–6 minutes **after** the start while their phase label still said pregame. The phase was computed at build; the RFQ took the ticket past the start.
10. **Nothing is promoted.** Everything stays shadow with `action = "NONE"`. §7 gives the acceptance targets and where each stands today.

---

## 0. Data and what ran

| Source | Use |
|---|---|
| `data/real_kalshi_combos.jsonl`, `event == "combo_fill"`, `slate_date` Dec 23, 25–29 → `CLA-882_scripts/cf882.jsonl` (slim: fill-time fields only) | Order clock, quotes, starts, phase, injury and state stamps, `live`, `protected_picks` |
| `research/loss_autopsy/legs_all.jsonl` (read-only) | Results for **Dec 23 only**, joined on `combo|ticker|side`, token filter `26DEC23`–`26DEC26` |
| `CLA-689_scripts/sched689.jsonl`, `ev689c.jsonl`; `CLA-797_scripts/overrides797.jsonl` | ESPN NBA schedule, 20+ minute Out events with ESPN stamp and archive capture, NFL kickoff overrides |
| `CLA-797_scripts/fixtures797.jsonl`, `fixtures797_expected.jsonl` | Regression baseline |

| Slate | Fill rows with legs | Leg rows | Outcomes read? |
|---|---:|---:|---|
| Dec 23 | 17 | 939 | **Yes** (639 unique graded legs, 16 tickets, 15 NBA games) |
| Dec 25 | 22 | 665 | No (CLA-797 owns these) |
| Dec 26 | 40 | 1,673 | No |
| Dec 27 | 28 | 2,085 | No (sealed) |
| Dec 28 | 31 | 1,887 | No (sealed) |
| Dec 29 | 47 | 2,316 | No (sealed) |
| **Total** | **185** | **9,565** | |

Units, as in CLA-797: graded cells use one row per leg-side at its earliest placement; SEs are clustered by game. A z on a one-game cell is not reported.

---

## 1. v2.1: what changed and why

| # | v2 behaviour (CLA-797 §10 or found here) | v2.1 | Evidence |
|---|---|---|---|
| 1 | `ts` fails on `YYYY-MM-DDTHH:MMZ` | One parser for `Z`, `±HH:MM`, fractional seconds, missing seconds; a string with no zone returns null | Dec 23 tips, Dec 29 `game_tip_utc` [M] |
| 2 | `live == true` → live ticket | `live` is echoed as `live_flag` and never read. Mode = `ticket_mode` if given, else `live` when the tag contains `LIVE` or `LATE`, else `pregame`; `mode_source` records which | `live` true on 105/106 Dec 27–29 tickets [M] |
| 3 | Start = min(leg tip, override, schedule, same-game) | Adds `start_utc`, `sharp_commence_utc` (Odds API) and `game_tip_utc`; writes `start_gap_min` and `start_conflict` (gap > 10 min) | 96 conflicting legs on Dec 28 [M] |
| 4 | Any `1H`/`2H`/`1Q` series treated as a game line (fail-open on first-half player props) | Game line = series contains `GAME`, `SPREAD`, `TOTAL` or `WINNER`; everything else with a player-shaped third segment is a player prop | Fixture N11 [M] |
| 5 | Live tickets block only the first 20 minutes | Adds `BLOCK_EARLY_PHASE_LIVE` out to 25% of the game: 35 min NBA, 47 NFL, 39 NHL, 51 NCAAF, 31 NCAAB, 44 MLB (wall-clock) | CLA-868: first quarter of the game −8.4 pp on 6/6 dates [R] |
| 6 | No in-game state check | **G5**: an in-play leg needs `state_check.as_of_utc` (or `quoted_state_at`) within 120 s of the order; older → `HOLD_STALE_STATE`; missing → `NO_STATE` (REFETCH) | CLA-873 S873-1 stale tape −4.7 pp [R]; Dec 29 stamps [M] |
| 7 | G3 read only `injury_check.fetched_utc` | Also reads `injury_fetched_at`; writes `inj_age_min` | 150 stamped legs on Dec 29 [M] |
| 8 | Non-NBA player legs got `g3b = NA` (looks like a pass) | `NOT_EVALUATED` | CLA-650 rule: blind is not PASS [R] |
| 9 | NCAAB always blocked | `cfg882.ncaab_live` switch, default off. BLAINE_STANDING_ORDERS now records "NCAAB allowed (Dec 29, 9:06 AM)", while the runbook and this brief still exclude it from live tickets; the switch lets Blaine's ruling decide without a code change | §3.4 [M] |
| 10 | `side` case-sensitive; `protected_picks: "false"` (string) → null | Lower-cased side; string booleans parsed; null → `PROTECTED_PICKS_UNKNOWN` | Fixture FIX_F [M] |
| 11 | Ticket verdict saturates at BLOCK | Ticket row adds `block_share`, `n_early`, `n_start_conflict`, `inj_fresh_share`, `n_state_missing` for ranking | §3.5 [M] |

Not changed: G0 price rule (96c), G2 (width ≤ 8c, re-quote at 3c over mid), G3 limits (5/10/60 minutes), G3b (20-minute hold), S767-1, G4 thresholds, the `p_leg` anchor, the switch-player replacement hint, and `action = "NONE"`.

**Still open from CLA-797 §10:** ESPN athlete-id matching for teammate exclusion, a timezone-aware date token (needed before March), and Doubtful/Questionable events.

---

## 2. Dec 23: a third graded date (`out_t1_dec23_graded.json`)

All Dec 23 legs are NBA. The order clock is `order.created_time` on 16 tickets and `fills[0].created_time` on one. Leg tips are on 904 of 939 rows; the ESPN schedule fills the other 35. No start is unknown.

### 2.1 By phase and class (unique legs)

| Cell | n | Games | Hit | Ask | Hit − ask, pp (game z) | Brier (ask) | Misses / expected |
|---|---:|---:|---:|---:|---:|---:|---|
| All graded | 639 | 15 | 89.51 | 91.14 | −1.62 (−1.24) | 0.092 | 67 / 56.6 |
| Legal, pregame | 367 | 15 | 92.92 | 92.46 | +0.45 (0.33) | 0.064 | 26 / 27.7 |
| Legal, in-play at the order | 105 | 9 | 84.76 | 88.67 | −3.90 (−0.94) | 0.129 | 16 / 11.9 |
| — first 20 min of play | 52 | 5 | **80.77** | 88.56 | **−7.79 (−1.70)** | 0.158 | 10 / 5.95 |
| — 20–35 min | 0 | — | — | — | — | — | — |
| — after 35 min | 53 | 8 | 88.68 | 88.77 | −0.09 (−0.02) | 0.100 | 6 / 5.95 |
| `*PROT` YES under 96c | 109 | 13 | 84.40 | 90.08 | **−5.68 (−1.73)** | 0.134 | 17 / 10.8 |
| `*PROT` YES 96c+ | 30 | 11 | **100** | 97.90 | +2.10 | 0.001 | 0 / 0.63 |
| Unprotected YES prop | 58 | 12 | 86.21 | 89.19 | −2.98 (−0.77) | 0.120 | 8 / 6.27 |
| NO ceiling 8–12 min after a 20+ min teammate Out (G3b HOLD) | 7 | 1 | 85.71 | 94.14 | −8.43 (one game) | 0.103 | 1 / 0.41 |
| YES leg with a teammate Out in the prior 6 h (INFO_YES) | 39 | — | 92.31 | 91.10 | +1.2 | — | 3 / 3.47 |

"Legal" means no G0 reason: not NCAAB, not `*PROT` YES under 96c, not an unprotected YES prop.

The first-20 legs sit on six ticket families: `D23L_100` (19 legs, 2 misses), `D23L_500` (3, 1), `D23N_100/250/500` (20, 3) and `D23_LIVE` (10 legs on one game, 4 misses).

### 2.2 By v2.1 verdict

| `g_final` | n | Games | Hit | Ask | Hit − ask, pp (z) | Brier (ask) | Misses / expected |
|---|---:|---:|---:|---:|---:|---:|---|
| PASS | 33 | 6 | 87.88 | 87.55 | +0.33 (0.06) | 0.107 | 4 / 4.11 |
| REFETCH (no injury record, or in-play with no state stamp) | 315 | 15 | 93.33 | 92.64 | +0.70 (0.44) | 0.061 | 21 / 23.2 |
| REQUOTE | 24 | 9 | 100 | 95.87 | +4.13 | 0.003 | 0 / 0.99 |
| HOLD | 7 | 1 | 85.71 | 94.14 | −8.43 | 0.103 | 1 / 0.41 |
| **BLOCK** | 260 | 14 | **84.23** | 89.25 | **−5.02 (−2.04)** | 0.134 | **41 / 27.9** |

BLOCK by first reason: `PROT_YES_UNDER_96C` 109 (above); `YES_PROP_WITHOUT_PROT` 58 (above); `BLOCK_IN_PLAY_ON_PREGAME` 83 legs on 7 games, 85.54% vs 88.58 (−3.04 pp, z −0.90, 12 misses vs 9.48); `BLOCK_FIRST20_LIVE` 10 legs on one game, 60.0% vs 86.2 (4 misses vs 1.38).

Every Dec 23 player leg is `NO_RECORD` at G3 (799 of 799 ticket-legs). That is why the PASS set is only 33 legs: the other clean legs land in REFETCH, where they hit at their ask.

### 2.3 Three dates pooled (Dec 23 here + Dec 25–26 from CLA-797 §2)

| Cell | Legs | Misses | Expected at ask | Hit | Ask | Hit − ask, pp | Dec 23 alone | Dec 25–26 alone |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Legal, pregame | 663 | 48 | 64.5 | 92.76 | 90.28 | +2.48 | +0.45 | +5.00 |
| Legal, in-play | 155 | 21 | 17.5 | 86.45 | 88.71 | −2.26 | −3.90 | +1.20 |
| — first 20 min | 63 | 10 | 6.41 | 84.13 | 89.83 | **−5.70** | −7.79 | +4.18 |
| — after 20 min | 92 | 11 | 11.09 | 88.04 | 87.95 | +0.10 | −0.09 | +0.36 |
| `*PROT` YES under 96c | 318 | 51 | 35.7 | 83.96 | 88.77 | **−4.81** | −5.68 | −4.38 |
| `*PROT` YES 96c+ | 75 | 0 | 1.63 | 100 | 97.8 | +2.2 | +2.10 | +2.24 |
| Unprotected YES prop | 142 | 23 | 20.2 | 83.80 | 85.80 | −2.0 | −2.98 | −1.36 |

Before clustering, the pooled first-20 cell is about z −1.5 and the under-96c cell about z −2.7. Game clustering lowers both.

**Read.**
- **The early window is where in-play placements lose, when they lose.** After the early window, placed legs hit at the ask on all three dates. This matches CLA-745 (first 20 minutes −9.9 pp) and CLA-868 (first quarter of the game −8.4 pp). CLA-797's 11/11 on Dec 25–26 was a small cell of mostly 96c+ `*PROT` legs.
- **Legal pregame legs are calibrated to the ask on Dec 23.** The gate adds no hit rate beyond removing the banned classes.
- **The 96c rule holds on a third date,** with the same sign and size.
- **News.** The seven held NO ceilings are all Washington legs placed 8–12 minutes after a 20+ minute teammate was stamped Out. One missed (Sarr 3+ threes NO at 0.84). YES legs with teammate news hit at their ask. Both agree with CLA-797: fresh news is a hold on NO ceilings and is priced on YES floors. I do not add these seven to the pooled S767-1 or G3b tallies, because CLA-767's Dec 8–23 window may already hold them under a different clock.

---

## 3. Process census on the Dec 27–29 fills (no outcomes; `out_c2_gate_census_by_slate.json`, `out_c3_detail.json`, `out_c4_ticket_census.json`)

### 3.1 Clock, start and phase

| Slate | Tickets | Trusted order clock | Start unknown (legs) | Start conflict > 10 min (legs) | In-play legs at the order | of which first 20 min | Ticket `live` flag true | In-play legs with a state stamp |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Dec 23 | 17 | 17 | 0 | 0 | 292 | 142 | 0 | 0 |
| Dec 25 | 22 | 22 | 25 | 0 | 28 | 10 | 7 | 0 |
| Dec 26 | 40 | 40 | 116 | 0 | 197 | 37 | 13 | 0 |
| Dec 27 | 28 | 28 | 0 | 0 | 16 | 16 | **28** | 0 |
| Dec 28 | 31 | 31 | 0 | **96** | 417 | 147 | **31** | 0 |
| Dec 29 | 47 | 47 | **997** | 0 | 156 | 0 | **46** | **156** |

- **The order clock is solved.** All 185 tickets resolve from `order.created_time` (168), `fills[0].created_time` (12) or the UUIDv7 order id (5). CLA-797's acceptance target of 99% is met on fills.
- **Dec 27, 16 legs.** `D27_PROT_A_1000X`, `D27_PROT_B_1000X`, `D27_PROT_C90_1000X` and `D27_PROT_C90_500X` filled 1–6 minutes after their game's start. Each leg's own `phase` says pregame. The check ran at build; the order landed after the start.
- **Dec 28, 417 legs.** All are on the `D28_EVE_85*` and `D28_EVE_90*` tickets, and their leg `phase` says live, so the placer knew. No ticket states its mode. Without an explicit `ticket_mode`, v2.1 blocks all 417. With `ticket_mode = live`, it would block 269 at G1 (147 in the first 20 minutes, 122 in the early phase) and leave the other 148 waiting at G5 for a state stamp (REFETCH), unless G0 blocks them first. v2, misreading `live`, would have passed 270 of the 417 at G1.
- **Dec 28, 96 conflicts.** 77 NBA legs carry a start 180 minutes after the ESPN tip and 19 NHL legs a start 170 minutes after the Odds API commence. This is the fallback-start defect of CLA-704 and CLA-804 arriving on fills. All 96 were pregame against the earlier start as well.
- **Dec 29, 997 legs with no start.** By path: `D29_RINSER_CBB*` 557 NCAAB, `D29_RETRY_1000X*` 234, `D29_RETRY_500X*` 162, `D29_RINSER_LOCKS75` 35, `D29_RINSER_NBA` 9. These fill rows carry `game`, `card` and `espn_id` and no start field. The stage fails closed on them.

### 3.2 Standing rules and research rules

| Slate | `*PROT` YES legs | under 96c | Share under 96c | Unprotected YES props | Protected Picks off (tickets) | Unknown |
|---|---:|---:|---:|---:|---:|---:|
| Dec 23 | 266 | 184 | 69% | 75 | 0 | 0 |
| Dec 25 | 152 | 149 | 98% | 123 | 10 | 0 |
| Dec 26 | 942 | 742 | 79% | 148 | 22 | 4 |
| Dec 27 | 1,396 | 1,184 | 85% | **0** | **0** | 0 |
| Dec 28 | 1,155 | 998 | 86% | **0** | **0** | 1 |
| Dec 29 | 216 | 193 | 89% | **0** | **13** | 0 |

- The two standing orders (Protected Picks on; `*PROT` on every YES player prop) were met on every Dec 27–28 ticket.
- On Dec 29 the unprotected-YES count stays at 0, but 13 tickets record `protected_picks: false`. The standing order says every Kalshi parlay ticket uses Protected Picks. Whether an all-game-line NCAAB ticket is exempt is Blaine's call; the stage flags it either way.
- The 96c price rule is research, not an order. The placer's band is doing the opposite of it (CLA-871).

### 3.3 Injury and state freshness

| Slate | Player legs | `NO_RECORD` | `STATUS_NO_CLOCK` | `FRESH` | Fetch age at the order |
|---|---:|---:|---:|---:|---|
| Dec 23 | 799 | 799 | 0 | 0 | — |
| Dec 25 | 599 | 296 | 303 | 0 | — |
| Dec 26 | 1,512 | 921 | 591 | 0 | — |
| Dec 27 | 1,547 | 27 | 1,520 | 0 | — |
| Dec 28 | 1,155 | 10 | 1,145 | 0 | — |
| Dec 29 | 464 | 318 | 0 | **146** | 2–4 min (median 2) on the 150 stamped legs |

- Dec 27–28 fixed coverage (a status on 98–99% of player legs) but not timing. Dec 29 fixed timing on one path (`D29_OPEN_*`) and lost coverage on the rest.
- A 2–4 minute fetch passes even the tightest limit (5 minutes inside T−30). The freshness rule is achievable in production as written.
- The teammate field CLA-797 asked for (`teammates_out_20min[]` with stamps) is on no row. G3b and S767-1 still run from the research archive, which CLA-808 found stopped on Dec 27 at 16:45 PT. For Dec 27–29, G3b is effectively blind.
- In-game state: 156 of 156 Dec 29 in-play legs carry `quoted_state_at`, 4–34 s before the order. The 120 s limit has wide room.

### 3.4 Sharp-book coverage and the NCAAB switch

- **One poll, rarely.** `sharp_p` is present on 12, 38, 259 and 242 legs on Dec 26–29 (551 of 7,961, 6.9%). `sharp_age_min` is on 291 of them (12, 38, 144, 97); it is 0.0 on 133 and at most 19.4 minutes. No row has a second poll, a poll time or a Kalshi mid move, so G4 is `NOT_EVALUATED` on all 9,565 legs.
- **NCAAB.** On Dec 29, 1,258 of 2,316 legs are NCAAB. With `ncaab_live` off, v2.1 blocks all of them. With it on (gate stage re-run on the Dec 29 rows): 362 pass, 893 block on unknown start, 2 block as in-play on a pregame ticket, 1 re-quotes. Slate totals move from 535 PASS / 1,554 BLOCK to 897 PASS / 1,191 BLOCK. The switch does not rescue the path that writes no start time.

### 3.5 Tickets

| Slate | Tickets | Verdict BLOCK | No blocked leg | Median block share | Median legs |
|---|---:|---:|---:|---:|---:|
| Dec 23 | 17 | 17 | 0 | 0.52 | 54 |
| Dec 25 | 22 | 22 | 0 | 0.46 | 33 |
| Dec 26 | 40 | 40 | 0 | 0.64 | 34 |
| Dec 27 | 28 | 24 | **4** | 0.67 | 73 |
| Dec 28 | 31 | 30 | 1 | 0.60 | 65 |
| Dec 29 | 47 | 47 | 0 | 0.69 | 53 |

Five tickets since Dec 27 carry no blocked leg (1 PASS, 3 REQUOTE, 1 REFETCH). They are the first in the record. The typical ticket still has 60–70% of its legs in a blocked class, almost all of it `*PROT` YES under 96c. Median ticket length rose from 33–34 legs to 53–73; CLA-796 found misses flat in leg count, so length compounds the class problem.

---

## 4. How the block combines with the Odds API 5M feed, injury news and in-game state

Each input has a clock, a staleness limit and one action. Limits marked [M] are checked against real stamps above; [R] come from the cited report; [P] are untested.

| Input | Clock the stage reads | Stale when | Gate and action | Status today |
|---|---|---|---|---|
| Order time | `order.created_time` → `fills[0].created_time` → UUIDv7 → `submit_utc` → `ts_pt` → `ts_utc` → `logged_at_pt` | No trusted source | G1 `BLOCK_NO_CLOCK` | 185/185 trusted [M] |
| Game start | min of leg start, **Odds API `commence_time`**, ESPN schedule, override, same-game legs | No source, or sources differ by > 10 min | G1 `BLOCK_START_UNKNOWN`; `start_conflict` flag, earliest start wins | 0 unknown Dec 27–28, 43% Dec 29; 96 conflicts Dec 28 [M] |
| Ticket mode | `ticket_mode` on the request | Absent → treated as pregame | Pregame: any in-play leg blocks. Live: block the first 20 min and out to 25% of the game | On 0 of 185 tickets [M] |
| Submit cut-off | `lead_min` at build | `lead_min < 5` on a pregame ticket | Do not send the RFQ; switch the leg to a later game | 16 legs filled 1–6 min late on Dec 27 [M]; threshold [P] |
| Kalshi quote | Orderbook GET at submit | Not two-sided, width > 8c, or ask ≥ 3c over mid | G2 REQUOTE; `p_leg` = mid, or ask for `*PROT` 96c+ | Unchanged [R: CLA-741, CLA-797] |
| Injury report | `injury_check.fetched_utc` / `injury_fetched_at` | Older than 5 min inside T−30, 10 min inside T−150, else 60 min | G3 REFETCH, then re-evaluate | 146 FRESH legs, 2–4 min old [M] |
| Teammate news | `teammates_out_20min[].stamp_utc` from the same fetch | Out stamped < 20 min before the order, on a NO ceiling | G3b HOLD 20 min or until the mid moves ≥ 2c, then re-quote; switch player, never a tighter rung. YES floors: INFO only | Field on no row; archive ended Dec 27 [M, R] |
| Odds API 5M steam | `book_check {devig_p:[p0,p1], poll_epoch:[t0,t1], kalshi_mid_move_c}` | Fewer than two polls ≥ 300 s apart, or last poll > 6 min old [P] | Book moved ≥ 2c against the leg with Kalshi mid flat (< 1c) → G4 REQUOTE. A re-read fully absorbs steam (CLA-874), so no haircut and no boost | `NOT_EVALUATED` on 100% [M] |
| In-game state | `state_check.as_of_utc` / `quoted_state_at` | Older than 120 s at the order, or missing, on an in-play leg | G5 `HOLD_STALE_STATE` / `NO_STATE` (REFETCH) | 156/156 stamped on Dec 29, 4–34 s [M] |

**Order of operations at placement** [P]: (1) GET quotes and state; (2) fetch injuries if the G3 limit is exceeded; (3) read the latest two 5M polls; (4) run stage P then G with `submit_utc = now`; (5) drop BLOCK legs and replace each with a different player or game; (6) re-run until every leg is PASS; (7) check `lead_min ≥ 5` for every pregame leg; (8) send the RFQ; (9) write the leg and ticket rows next to the receipt.

**Gates, not boosts.** Nothing measured here or in the sibling passes supports raising a leg's probability. Three inputs are useful for ranking only: the ask anchor on `*PROT` 96c+ (75/75), teammate-out news on YES floors (at or above the ask), and the after-early-window live cell (at the ask, so no haircut either).

### Pseudocode (matches the executed jq)

```python
def gate_leg(leg, ticket, cfg):
    placed = first_non_null(ticket.order_created, ticket.fill0_created, uuid7_time(ticket.order_id),
                            ticket.submit_utc, ticket.ts_pt, ticket.ts_utc, ticket.logged_at_pt)
    starts = non_null(leg.tip, leg.start_utc, leg.game_tip_utc, leg.sharp_commence_utc,
                      override.get(leg.game), espn_sched.get(leg.game), same_game_min(ticket, leg.game))
    start = min(starts) if starts else None
    start_conflict = bool(starts) and (max(starts) - min(starts)) > 600
    lead = floor((start - placed) / 60) if start is not None and placed is not None else None
    mode = ticket.ticket_mode or ("live" if re.search("LIVE|LATE", ticket.tag or "") else "pregame")
    early = {"nba": 35, "nfl": 47, "nhl": 39, "ncaaf": 51, "ncaab": 31, "mlb": 44}.get(leg.sport, 35)

    g0 = []
    if leg.sport == "other": g0.append("SPORT_NOT_CORE6")
    if leg.sport == "ncaab" and not cfg.ncaab_live: g0.append("NCAAB_EXCLUDED")
    if leg.is_prot and leg.side == "yes" and (leg.ask is None or leg.ask < 0.96): g0.append("PROT_YES_UNDER_96C")
    if leg.is_player and leg.side == "yes" and not leg.is_prot: g0.append("YES_PROP_WITHOUT_PROT")

    if start is None: g1 = "BLOCK_START_UNKNOWN"
    elif lead is None: g1 = "BLOCK_NO_CLOCK"
    elif lead < 0 and mode == "pregame": g1 = "BLOCK_IN_PLAY_ON_PREGAME"
    elif -20 <= lead < 0: g1 = "BLOCK_FIRST20_LIVE"
    elif -early <= lead < 0: g1 = "BLOCK_EARLY_PHASE_LIVE"
    else: g1 = "PASS"

    two_sided = leg.bid is not None and leg.ask is not None and leg.bid > 0 and leg.ask - leg.bid <= 0.0801
    mid = (leg.bid + leg.ask) / 2 if two_sided else None
    g2 = "NO_TWO_SIDED" if not two_sided else ("REQUOTE_OVER_MID" if leg.ask - mid >= 0.0299 else "PASS")
    p_leg = leg.ask if (leg.is_prot and leg.ask is not None and leg.ask >= 0.96) else mid

    age = (placed - leg.injury_fetched) / 60 if leg.injury_fetched and placed else None
    limit = 5 if (lead or 0) <= 30 else 10 if lead <= 150 else 60
    g3 = ("NA" if not leg.is_player else ("FRESH" if age <= limit else "REFETCH") if age is not None
          else "STATUS_NO_CLOCK" if leg.injury_status else "NO_RECORD")

    news = teammate_outs_20min(leg, window_s=21600, before=placed)       # NBA only today
    lag = floor((placed - max(n.stamp for n in news)) / 60) if news else None
    g3b = ("HOLD_NEWS_LAG" if leg.side == "no" and lag is not None and lag < 20 else
           "INFO_YES" if leg.side == "yes" and lag is not None else
           "PASS" if leg.is_player and leg.sport == "nba" else
           "NOT_EVALUATED" if leg.is_player else "NA")

    bk = leg.book_check
    g4 = "NOT_EVALUATED"
    if bk and len(bk.devig_p) >= 2 and bk.poll_epoch[1] - bk.poll_epoch[0] >= 300:
        g4 = "REQUOTE_BOOK_MOVE" if (100 * (bk.devig_p[1] - bk.devig_p[0]) <= -2
                                     and abs(bk.kalshi_mid_move_c or 0) < 1) else "PASS"

    s_age = placed - leg.state_as_of if leg.state_as_of and placed else None
    g5 = ("NA" if lead is None or lead >= 0 else "NO_STATE" if s_age is None
          else "HOLD_STALE_STATE" if abs(s_age) > 120 else "PASS")

    if g0 or g1.startswith("BLOCK"): final = "BLOCK"
    elif g3b == "HOLD_NEWS_LAG" or g5 == "HOLD_STALE_STATE": final = "HOLD"
    elif g2 != "PASS" or g4 == "REQUOTE_BOOK_MOVE": final = "REQUOTE"
    elif g3 in ("NO_RECORD", "REFETCH") or g5 == "NO_STATE": final = "REFETCH"
    else: final = "PASS"
    return final   # action is always "NONE" in shadow
```

This Python is a specification and was **not executed**. The executed reference is the jq.

---

## 5. Prototype files and shadow schemas

All in `research/claude_architect/reports/CLA-882_scripts/`.

| File | What | Executed? |
|---|---|---|
| `stage_p882.jq` | Stage P: clock, mode, start, quotes, teammate news → one prepared row per leg | Yes (fixtures, 9,565 real legs) |
| `stage_g882.jq` | Stage G: gates G0–G5, `p_leg`, verdict → `cla882.asof_live.v2_1` | Yes |
| `stage_t882.jq` | Stage T: ticket row `cla882.asof_ticket.v2_1` from leg rows | Yes |
| `cf882.jsonl`, `prep882.jsonl`, `replay882.jsonl`, `tickets882.jsonl` | Slim fill extract, stage outputs on real rows | Yes |
| `g23.jsonl`, `out_t1_dec23_graded.json` | Dec 23 graded join and cells | Yes |
| `out_c2_gate_census_by_slate.json`, `out_c3_detail.json`, `out_c4_ticket_census.json` | §3 tables | Yes |
| `fixtures882_base.jsonl`, `fixtures882_new.jsonl`, `fixtures882_out.jsonl`, `fixtures882_tickets.jsonl` | Fixtures and outputs | Yes |
| `README.md` | Run commands, checks, traps | — |

The stage was split in three because a single program over about 10,000 characters is refused by this runner's command parser. P needs the whole stream (`jq -n` with `inputs`); G is a per-row map; T is a `jq -s` group by ticket index.

**Leg row `cla882.asof_live.v2_1`.** All v2 fields, plus:
`tix` (ticket index in the stream), `slate`, `leg_start_source` (the row's own label), `start_gap_min`, `start_conflict`, `espn_gap_min`, `mode_source` (`ticket_mode` | `tag` | `default`), `live_flag` (echo, never read), `pp`, `leg_phase` (echo), `inj_age_min`, `sharp_p`, `sharp_age_min` (echoes), `state_age_s`, `g5`. `phase` gains `INPLAY_EARLY`; `g1` gains `BLOCK_EARLY_PHASE_LIVE`; `g3b` gains `NOT_EVALUATED`.

**Ticket row `cla882.asof_ticket.v2_1`.** All v2 fields, plus:
`tix`, `slate`, `mode_source`, `live_flag`, `n_early`, `n_start_conflict`, `inj_fresh_share`, `n_state_missing`, `block_share`. `pp_flag` gains `PROTECTED_PICKS_UNKNOWN`.

**Inputs added:** `{"cfg882": {"ncaab_live": bool}}`; ticket `ticket_mode`, `ts_utc`; leg `start_utc`, `sharp_commence_utc`, `game_tip_utc`, `injury_fetched_at`, `quoted_state_at`, `state_check.as_of_utc`.

**Tests.**
- Regression: the 19 CLA-797 expectations pass 19/19 against v2.1 output. The base fixtures differ from CLA-797's in one way: the live fixture ticket now carries `ticket_mode: "live"` and a state stamp, because v2.1 no longer reads `live` and requires state on in-play legs.
- New branches (12 legs on three tickets), each read against its design: no-seconds tip parsed (lead −40); `live: true` with no mode → `BLOCK_IN_PLAY_ON_PREGAME`; upper-case `NO` side; string `"false"` → Protected Picks off; 30 minutes into an NBA game on a live ticket → `BLOCK_EARLY_PHASE_LIVE`; state 360 s old → `HOLD_STALE_STATE`; no state → REFETCH; NHL player leg → `g3b = NOT_EVALUATED` with a 3-minute fetch FRESH; 170-minute start conflict flagged with the earlier start used; first-half player prop YES without `*PROT` → BLOCK; fetch 90 minutes old at T−140 → REFETCH.
- Not asserted by a saved test file: the 12 new legs (checked by reading the output). Not executed: the `cfg882` row parse in stage P (the switch was exercised on the stage-G side with real Dec 29 rows).

**Consumers** are as CLA-797 §6, with three changes: the builder must send `ticket_mode`; a live builder must attach `state_check` to every in-play leg; the pre-bet audit goes RED on `n_start_conflict > 0`, `n_state_missing > 0` or `pp_flag` of either kind.

**Dabble 16.** The selector is unchanged (PASS and pregame only, at most 1 leg per player and 3 per game, exactly 16 or no build) and was not re-run this pass. One input changes: on a slate with no injury records, REFETCH legs become eligible once a fetch returns FRESH. On Dec 23 that class hit 93.3% against an ask of 92.6 (315 legs), so excluding it would cost supply without buying accuracy.

---

## 6. Impact on the brief's priorities

| Area | Finding this pass | Change |
|---|---|---|
| Protected star floors | 96c+: 30/30 on Dec 23 (75/75 pooled). Under 96c: −5.7 pp (−4.8 pooled, 318 legs). Yet 85–89% of placed `*PROT` YES legs on Dec 27–29 were under 96c | Keep G0 at 96c in shadow; put the band conflict (CLA-871) in front of Blaine |
| Right-tail breakouts, YES floors | Teammate-out YES legs 36/39 against 35.5 expected | INFO only |
| NO ceilings | 7 held legs, 1 miss vs 0.41; teammate stamps absent from every receipt | G3b stays a hold; switch player, never tighten the rung |
| Extreme tail-total and spread boosters | G4 blind on 100%; Odds API start reaches 1,561 legs; 96 start conflicts | Two-poll `book_check`; start-conflict flag |
| Dabble 16-leg accuracy | REFETCH legs hit at their ask | Fetch, then admit; selector unchanged |
| Combo multiplier efficiency | Median 60–70% of a ticket's legs are in a blocked class; 5 clean tickets since Dec 27 | Use `block_share` to rank, not the saturated verdict |
| Pre-bet and post-mortem auditing | Clock 185/185; `live` flag mislabelled; 16 legs filled after the start; 997 legs with no start; Protected Picks off on 13 Dec 29 tickets | Ticket-row flags; submit cut-off; `ticket_mode` |

---

## 7. Promotion and acceptance criteria (pre-registered)

Process targets (each needs one full week of slates):

| # | Target | Today |
|---|---|---|
| 1 | Trusted order clock on ≥ 99% of fills | **Met** on Dec 23–29 fills (185/185) |
| 2 | `start_source != none` on ≥ 98% of legs and zero start conflicts | Dec 27: met. Dec 28: 96 conflicts. Dec 29: 57% |
| 3 | Explicit `ticket_mode` on 100% of tickets | 0% |
| 4 | Zero legs filled after the start on a pregame ticket | Dec 27: 16 |
| 5 | G3 `NO_RECORD + STATUS_NO_CLOCK` < 5% of player legs, with teammate stamps | Dec 27–28: 100%. Dec 29: 68.5% |
| 6 | State stamp ≤ 120 s on 100% of in-play legs | Dec 29: 156/156 (one slate); earlier 0/950 |
| 7 | Two Odds API polls on ≥ 80% of game-line legs | 0% |
| 8 | Protected Picks on for 100% of tickets, or Blaine rules an exemption | Dec 27–28: met. Dec 29: 34 of 47 |

Accuracy claims (after the seal is lifted; every run goes in the multiple-testing ledger; live use needs forward t ≥ 3.0 and Blaine's yes):

- **Early-window block as an accuracy veto:** ≥ 150 legal first-20 or early-phase legs on ≥ 10 post-seal dates, hit − ask ≤ −5 pp, game-clustered z ≤ −3, same sign in both halves. Today: 63 legs on 3 dates, −5.7 pp, z about −1.5. Until then it is a process rule.
- **G3b and S767-1:** unchanged from CLA-797 §7 (≥ 60 flagged NO ceilings on ≥ 10 dates; retire by 2027-02-28 if unmet).
- **`p_leg` offsets from any gate: none.** Legal pregame legs are calibrated to the ask on Dec 23.
- **Dabble selector:** unchanged (≥ 20 forward slates).

---

## 8. Maya red-team

- **Dec 23 is not a forward test.** It precedes CLA-797's window, and CLA-745 and CLA-767 (which set the 20-minute and news thresholds) drew on Dec 8–23 under other clocks. It is out-of-sample for the v2 stage only. The first clean forward test is the first slate after the seal is lifted.
- **One sport, 15 games.** Every Dec 23 leg is NBA. The first-20 cell is 5 games; one game (`D23_LIVE`) holds 4 of its 10 misses. Game clustering understates dependence within a slate.
- **Tag fallback for mode is a heuristic.** `D23L_*`, `D23N_*` and `D28_EVE_*` do not match `LIVE|LATE`, so their in-play legs count as pregame-ticket violations though the placer may have meant live tickets. That affects the block label, not the hit rates in §2.1 (those are by phase).
- **The Dec 27–29 census says nothing about outcomes.** A flagged leg may well have won. No claim is made that the flags cost money on those slates.
- **"BLOCK" mixes orders and research.** Protected Picks and `*PROT` on YES props are standing orders. The 96c floor is a research rule that Blaine has not approved for live use.
- **Earliest-start-wins can over-block** if one source is wrongly early. I saw only late errors (+170, +180 minutes).
- **Early-phase minutes are borrowed,** not refit: 25% of an assumed wall-clock game length per sport, from CLA-868's finding. Dec 23 had no legs in the NBA 20–35 minute band, so the extension beyond 20 minutes is untested here.
- **The 2–4 minute injury fetch ages are from one path on one slate.** The stamp may be written when the pool is built and copied forward; 2–4 minutes says the order followed quickly, not that every path will.
- **Asks on Dec 23 rows are `side_ask` at fill** with a leg-side `bid` (checked on NO legs: `ask == side_ask`).
- **Prototype coverage gaps** are listed in §5: 12 new fixture legs unasserted, the cfg parse unexecuted, no Python.
- **Multiplicity.** About 30 cells this pass. Largest |z| is 2.04 (the BLOCK cell, a class mix). Bonferroni needs about 3.1. Nothing is promoted.
- **Scope.** NBA, NHL, NCAAB, NCAAF and NFL rows appear in the census; MLB has no December placements. No soccer, tennis or UFC.

## 9. Sora: three notes for the backlog

1. **Submit latency as a hazard.** The 16 late Dec 27 legs are all on 500X and 1000X tickets. If long tickets take longer to quote, the submit cut-off should scale with leg count. Test: order time minus build time against `n_legs` on the receipts. [P]
2. **Mirror of the early-window loss.** If asks in the first 20 minutes over-state YES floors, the same books may under-state the other side. This needs unplaced first-20 quotes from the tracker, not placed legs. [P]
3. **`quoted_state_at` as a research clock.** It gives a per-leg in-game timestamp within seconds of the order. Joined to ESPN play wall-clocks (CLA-837's method) it would give score state at placement for every live leg from Dec 29 on, once the seal is lifted. [P]

## 10. Multiple-testing ledger entry

`CLA-882, family live/sharp × CLA-797 pass 3 (v2.1 stage; Dec 23 third date: phase, class, verdict and news cells; Dec 23–29 process census without outcomes), tests ~30, max |z| 2.04 (BLOCK class-mix cell, one date, descriptive). First-20 in-play −7.8 pp on Dec 23 (52 legs), pooled −5.7 on 63 legs / 3 dates (z ~ −1.5): CLA-797's in-play null was date-specific. Legal pregame +0.45 on Dec 23: the Dec 25–26 +5 pp was a date effect. *PROT YES <96c −5.7 (pooled −4.8, 318 legs); 96c+ 75/75. Promoted 0. Defects: ticket live flag is order mode on 105/106 Dec 27–29 tickets; no-seconds timestamps; 96 start conflicts (+170/+180 min) on Dec 28; 16 legs filled after start on Dec 27; 997 legs with no start and 13 tickets with Protected Picks off on Dec 29; G4 blind on 100%.`

## 11. Still owed

1. **Blaine:** (a) rule on Protected Picks for the Dec 29 `RINSER` and `NIGHT_2` paths; (b) rule on NCAAB for live tickets, since the standing-orders file and the runbook now disagree; (c) decide whether the live `*PROT` band should admit 96c+ and drop under-96c (CLA-871 and §3.2); (d) approve the receipt fields: `ticket_mode`, `teammates_out_20min[]`, `book_check`, and a start time on every leg.
2. **Port v2.1 to Python** and run it where `python3` is allowed; diff against `replay882.jsonl` and `tickets882.jsonl`.
3. **Write an expected file** for the 12 new fixture legs and a cfg-row fixture.
4. **Feed G4** from two consecutive Odds API 5M polls at build and at submit.
5. **Forward-log** v2.1 on the first slate after the seal is lifted; grade the early-window, G3b and G5 cells there and nowhere earlier.
6. **Join NHL goalie confirmations and NFL inactives** as injury-event rows so `g3b` stops returning `NOT_EVALUATED` for those sports.
