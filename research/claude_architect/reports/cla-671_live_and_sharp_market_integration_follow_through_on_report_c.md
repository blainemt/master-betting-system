# CLA-671 — Live and Sharp-Market Integration: follow-through on CLA-641 ("Findings": GB-145 §3 RFQ findings × steam, injury news and in-game state)

Claude, Chief Quant and Pre-Live Auditor. Dec 28, 2026, 06:53–07:25 AM PT. Research, spec and prototype only. I placed no bets and sent no RFQs. I opened no database and no parquet, edited no production code and started no daemons. I read results through Dec 26 only; the Dec 27+ holdout stays sealed. Scope is the six core sports. NCAAB numbers appear only where a sibling extract carries them, and NCAAB stays excluded from live Kalshi tickets.

## Executive summary

1. **CLA-641's headline did not repeat on the first unseen day.** On Dec 26, legs placed after their game started hit **87.9% against an 87.9c ask (66 legs, 8 games, −0.06 pp, SE 3.3)**. Over Dec 1–25 the same rule gave −4.1 pp. Pooled over Dec 1–26, the in-play shortfall is **−3.5 pp (SE 1.9, 490 legs, 46 games, t −1.9)**. Seven of the nine days with 10+ in-play legs were negative (one-sided sign-test p 0.09). The effect is real in direction but small and unproven.
2. **The cause is cushion chasing, and the fix is the price anchor, not a timing gate.** On in-play legs with a readable last pregame mid, the hit rate is **84.4% against that mid (85.3c, −0.9 pp)** but **against a fill ask of 90.4c (−6.0 pp, t −2.8)**; n is 180 legs on 20 games. Where the ask had risen 3c or more since pregame, the pregame mid was calibrated (+1.5 pp, n 105). Legs whose live ask cleared a 0.90 floor while their pregame mid did not hit **79.7% at a 92.9c ask (n 69, −13.2 pp, t −3.0)**.
3. **Minutes-in thresholds are not robust.** CLA-641 found the first 20 minutes worst (−10.2 pp, all series). CLA-655 found 20+ minutes worst (−10.4 pp, tracker-quoted series). Both hold in their own subsets (§2.4). So no minutes-in threshold goes into the gate. The rule is simpler: Kalshi tickets and Dabble 16s take pregame legs only, with in-play status recomputed at submission.
4. **The in-play markup on fills survives, at a smaller size.**
   - Within day it is +1.01 log per unit of in-play share (SE 0.19).
   - Controlling for leg count, same-game share and `*PROT` share, it is **+0.73 (SE 0.30)**.
   - Leaving out Dec 16 gives 0.63.
   - On 25x+ fills it is +1.19 (SE 0.31).
   - Same-game concentration carries part of the CLA-641 number: its coefficient is +1.66 (SE 0.52).
5. **At ticket level the stakes are small.** All 39 tickets with in-play legs (Dec 1–26) lost. Swapping each in-play leg for a pregame leg at the same ask would have added about 0.14 expected wins in total. The case for blocking in-play legs is payout (point 4) plus calibration (point 2), not rescued tickets.
6. **Gate v2 is executed, not just specified.** `CLA-671_scripts/cla671_live_sharp_gate.py` passes 24/24 unit tests and was replayed over every Dec 1–26 placed leg. In live-ticket mode at a 0.85 floor, the kept legs hit **90.9% against a 91.0c ask (2,177 legs)**, and on Dec 26 the kept legs ran −1.5 pp (SE 1.4, n 184). Steam and news checks are NOT_EVALUATED in history. They also cannot run on today's pool:
   - None of the 124 NBA props has a sharp price.
   - Every `sharp_age_min` reads 0.0, because it is the age of the cache file.
   - Every sharp match is derived or model-mapped, not exact.
7. **Audit flag for Blaine (outside this brief's data scope).** `data/real_kalshi_combos.jsonl` records 13 live tickets placed on Dec 27 after the 12:36 PM PT research-only override ($39.12, all `owner_requested: true`). It also records 10 live tickets on Dec 28 at 04:32 and 06:43 AM PT ($49.57, `owner_requested` null, placer `fast_parlay_placer.py`). I cannot verify authorisation from the repo. Nothing was changed.

**No promotion.** Nothing reaches forward t ≥ 3.0 after Holm correction. All gates stay shadow until Blaine reviews them.

---

## 1. What a follow-through on CLA-641 needed to do

CLA-641 left four open items:

- (a) its in-play findings were fitted on Dec 1–25, with 404 of 424 legs on Dec 16–25;
- (b) its proposed fix, "price a live leg from the pregame mid plus game state", was never tested directly;
- (c) the markup coefficient rested on six mixed days and had no controls;
- (d) the gate was a spec that had never been run, because jq was the only tool available.

Since then, sibling briefs CLA-644, 648, 650, 651, 652, 655, 657 and 660 have added code-path facts and partly conflicting cells. This report addresses all four items, using Python, which this session allowed.

### 1.1 Data (all read-only)

| Source | Use | Rows |
|---|---|---|
| `reports/CLA-641_scripts/tl_lead.jsonl` | Dec 1–25 ticket-legs with minutes to start | 9,761 |
| `reports/CLA-650_scripts/j650.jsonl`, Dec 26 rows only | Dec 26 ticket-legs with fill ask, outcome `y` and ticket `ts`. `lead` is null on every Dec 26 row, so I recomputed it. No `26DEC27`+ ticker token was present. | 1,718 (1,539 with a start time) |
| `reports/CLA-641_scripts/tips.jsonl`, `CLA-407_scripts/kickoffs.jsonl` | Game start times (tracker tip; NFL kickoffs) | 981 games; 61 kickoffs |
| `reports/CLA-641_scripts/pl_join.jsonl` | Last pre-tip tracker mid `mlast` for Dec 1–25 legs, and the mid at placement `mnow` | 4,470 |
| `reports/CLA-638_scripts/path.jsonl` | Last pre-tip quote `aL`/`bL` per leg, with `*PROT` mapped to its standard twin (CLA-303: PROT mid = standard mid) | 32,773 |
| `reports/CLA-641_scripts/fills_rows.jsonl` | Fill price over product of asks, plus in-play leg counts | 147 usable fills, 12 days |
| `data/prewarm_pool/latest_pool.json` | Gate-input coverage on today's pool, built 04:31 AM PT. Prices and metadata only. | 171 legs |
| `data/real_kalshi_combos.jsonl` | Schema, and placement metadata for slates ≥ Dec 27 (no result fields) | — |

The merged panel is `CLA-671_scripts/panel671.jsonl` (11,479 ticket-legs). Unless stated otherwise, statistics follow the CLA-641 convention:

- non-NCAAB legs only;
- one row per `ticker:side` at its earliest placement;
- residual = hit − ask;
- SE clustered by game, with day-clustered SE shown where it matters.

**Look-ahead control.** The pregame anchor is the last mid quoted before the start. It is used only for legs placed after the start, so it is always known at placement. For pregame legs the only mid used is `mnow`, the tracker quote at or before placement.

---

## 2. Results

### 2.1 Reproduction

`s4_analysis.py` A1 reproduces CLA-641 exactly:

| Cell | Legs | Residual | SE |
|---|---|---|---|
| In play | 424 | −0.0405 | 0.0207 |
| Pregame | 3,276 | −0.0036 | 0.0075 |
| First 20 min | 117 | −0.1018 | 0.0379 |

### 2.2 Dec 26 forward day (rules frozen at CLA-641 values)

| Cell | Legs | Games | Ask | Hit | Hit − ask | SE |
|---|---|---|---|---|---|---|
| **In play, all** | 66 | 8 | 0.879 | 0.879 | **−0.001** | 0.033 |
| Pregame, all | 288 | 19 | 0.878 | 0.861 | −0.017 | 0.019 |
| In play, first 20 min (G-LIVE-2) | 13 | 1 | 0.955 | 0.846 | −0.109 | — (1 game) |
| In play, 20–60 min | 29 | 4 | 0.882 | 0.931 | +0.049 | 0.004 |
| In play, 60–120 min | 24 | 4 | 0.835 | 0.833 | −0.002 | 0.061 |
| In play, posted ≥ 25x (G-LIVE-1) | 63 | 8 | 0.881 | 0.873 | −0.008 | 0.035 |
| In play, ask ≥ 97c (G-CUSHION) | 16 | 4 | 0.987 | **1.000** | +0.013 | — |
| In play, `*PROT` YES | 45 | 5 | 0.918 | 0.933 | +0.015 | 0.043 |
| Pregame, `*PROT` YES | 152 | 9 | 0.899 | 0.862 | **−0.037** | 0.020 |
| In play NBA / NHL / NFL | 41 / 19 / 6 | 4 / 3 / 1 | — | — | −0.002 / −0.010 / +0.040 | — |

Reading:

- No CLA-641 gate cell is negative on the forward day, except the one-game first-20 cell.
- G-CUSHION would have removed 16 legs that all hit. I drop it as a stand-alone rule (§4).
- The pregame `*PROT` cell (−3.7 pp at an 89.9c mean) again supports the standing advice that `*PROT` YES needs 96c+ (CLA-276/296/297). It has nothing to do with timing.

### 2.3 Pooled Dec 1–26 and per date (`s8_pooled.json`, A3)

| Cell | Legs | Games / days | Hit − ask | SE game / day | t game |
|---|---|---|---|---|---|
| In play | 490 | 46 / 9 | −0.035 | 0.019 / 0.016 | −1.89 |
| Pregame | 3,564 | 155 / 14 | −0.005 | 0.007 / 0.006 | −0.66 |
| First 20 min | 130 | 11 / 5 | −0.103 | 0.034 / 0.031 | −3.01 |
| 20+ min | 360 | 44 / 9 | −0.011 | 0.018 / 0.015 | −0.60 |

In-play residual by date, for days with 10 or more legs:

| Date | Residual (pp) | Legs | Games |
|---|---|---|---|
| Dec 8 | +3.2 | 20 | 11 |
| Dec 16 | −0.7 | 68 | 4 |
| Dec 17 | +24 | 15 | 3 |
| Dec 18 | −13.7 | 25 | 3 |
| Dec 21 | −17.2 | 38 | 1 |
| Dec 22 | −3.1 | 52 | 1 |
| Dec 23 | −4.5 | 188 | 13 |
| Dec 25 | −4.9 | 18 | 2 |
| Dec 26 | −0.1 | 66 | 8 |

Notes:

- The first-20 cell reaches t −3.0 only because 117 of its 130 legs come from the window in which CLA-641 discovered it. It spans 11 games. It also fails the reconciliation in §2.4.
- Against roughly 100 looks across CLA-641 and this brief, Holm needs |t| ≈ 3.5. The cell does not reach that.

### 2.4 Reconciling CLA-641 with CLA-655 (A8)

| Subset | In play < 20 min | In play ≥ 20 min |
|---|---|---|
| All series, CLA-641 convention | **−10.2 pp** (117 legs, 10 games) | −1.7 (307, 36) |
| Tracker-quoted, non-PROT series, ask ≥ 0.80 (CLA-655 subset) | −2.1 (30, 7) | **−10.2** (89, 16) |

The worst minutes-in bucket flips with the subset. The first-20 loss sits in legs the tracker does not quote: NFL (2 games) and NBA `*PROT` or untracked legs. The 20+ loss sits in tracker-quoted NBA 3PM and points legs. Neither is a timing law. What the two subsets share is that **the ask had moved up since pregame** (§2.5). The gate therefore uses no minutes-in threshold.

### 2.5 The pregame anchor test (A4), CLA-641's proposed fix, tested

The sample is in-play legs whose last pre-start mid is readable: `pl_join.mlast`, or the CLA-638 last pre-tip quote with the `*PROT` twin mapping. Anchor coverage is 38% of in-play legs (159 of 424 on Dec 1–25, 21 of 66 on Dec 26).

| Same legs (n 180, 20 games, Dec 1–26) | Mean p | Hit | Hit − p | SE | Brier |
|---|---|---|---|---|---|
| Live fill ask | 0.904 | 0.844 | **−0.060** | 0.021 | 0.1366 |
| Pregame anchor mid | 0.853 | 0.844 | **−0.009** | 0.024 | 0.1368 |

Paired Brier difference (ask − anchor): −0.00015, SE 0.0053. The anchor fixes the **level**, not the **ranking**. Its value is therefore in the floor test, not as a better probability to rank by.

| Floor test (in play, pooled) | Legs | Hit | Mean p | Hit − p (SE) |
|---|---|---|---|---|
| Admitted on ask ≥ 0.90 | 113 | 0.841 | 0.934 (ask) | −0.094 (0.027) |
| Admitted on anchor ≥ 0.90 | 55 | 0.909 | 0.922 (anchor) | −0.013 (0.030) |
| **Ask ≥ 0.90 but anchor < 0.90** | 69 | **0.797** | 0.929 (ask) | **−0.132 (0.044)** |
| Admitted on ask ≥ 0.85 | 158 | 0.835 | 0.917 | −0.082 (0.025) |
| Admitted on anchor ≥ 0.85 | 116 | 0.845 | 0.898 | −0.053 (0.022) |
| Ask ≥ 0.85 but anchor < 0.85 | 53 | 0.830 | 0.900 | −0.070 (0.055) |

Split by move since pregame:

| Move since pregame | Legs | Hit − ask | Hit − anchor |
|---|---|---|---|
| Ask rose 3c+ | 105 | −0.079 | +0.015 |
| Flat (within 3c) | 57 | −0.057 | −0.046 |
| Ask fell 3c+ | 18 | +0.044 | −0.027 |

Pregame control: on 1,820 pregame legs the fill ask is calibrated (+0.3 pp). The tracker `mnow` reads +1.0 pp, a slightly low mid. So the anchor-versus-ask gap is specific to legs placed in play.

**Mechanism, now confirmed on three independent cuts** (CLA-635 NBA manual path, CLA-655 P4 and this test). Early in-game moves raise the live ask on some legs. The placer's ask-based floor and the `phase == "live"` ranking (`prewarm_pool.py:1046-1047` returns `side_ask`) select those legs. The legs then hit at about their pregame value.

The live ask is not miscalibrated in general. CLA-651 found the in-game mid calibrated to expiry on 229 late sides. The loss comes from **selection on a risen ask**.

### 2.6 Markup robustness (A7)

Regression of `ln(P/A)` with day fixed effects and day-clustered SEs; 147 fills on 12 days.

| Specification | `ln posted` | In-play share | Other |
|---|---|---|---|
| Base (CLA-641 repro) | 0.272 (0.066) | **1.011 (0.189)** | — |
| + legs, same-game share, `*PROT` share | 0.253 (0.028) | **0.735 (0.300)** | legs +0.005 (0.005); max same-game share +1.66 (0.52); PROT share −29 (8.3), driven by a few fills |
| Posted ≥ 25x only (138 fills, 11 days) | 0.314 (0.081) | **1.195 (0.305)** | — |

Leave-one-day-out, in-play coefficient: 0.63 without Dec 16, 1.14 without Dec 21, about 1.01 for every other day.

Only five days in this filter carry both pregame and in-play fills: Dec 8, 16, 17, 21 and 25. CLA-641 counted six under a slightly different known-start filter.

**In dollars.** A $5 ticket posted at 500x with 37% in-play legs pays about $5 × 500 / e^(0.735 × 0.37) ≈ **$1,900**, against $2,500 all-pregame. CLA-641's estimate was $1,700. The payout case for keeping in-play legs off 25x+ tickets stands, at roughly three-quarters of CLA-641's size.

### 2.7 Ticket-level replay (A6)

The sample is tickets with at least one in-play leg, excluding NCAAB tickets and tickets with any leg lacking a start time. Voided legs are dropped. A ticket counts as won only if every remaining leg hit; Protected Picks is not modelled.

| Window | Tickets | Realised wins | Expected wins at asks | Expected wins, in-play legs swapped for same-ask pregame legs | Lost only on in-play legs |
|---|---|---|---|---|---|
| Dec 1–25 | 27 | 0 | 0.13 | 0.03 | 3 |
| Dec 26 | 12 | 0 | 0.15 | 0.11 | 4 |

The swap column keeps every pregame leg's real result and gives each swapped leg an ask − 0.4 pp hit probability. Most of these tickets also lost a pregame leg, so blocking in-play legs would have rescued about 0.14 tickets in expectation. Pregame-only is a calibration and payout rule, not a ticket-saver.

### 2.8 Replay of gate v2 on placed legs (`s7_replay.json`)

Unique legs at the earliest placement, Dec 1–26, non-NCAAB, ask known: 4,098, of which 4,072 are graded. History cannot supply book stamps, sharp books or news, so those checks read NOT_EVALUATED. The bid is approximated as ask − 1c.

Floor 0.85, live-ticket mode:

| Outcome | Legs | Games | Ask | Hit | Hit − ask (SE) |
|---|---|---|---|---|---|
| KEPT (PASS) | 2,177 | 137 | 0.910 | 0.909 | −0.001 (0.007) |
| BLOCK: PREGAME_ONLY | 415 | 42 | 0.871 | 0.834 | −0.037 (0.020) |
| BLOCK: YES_PROP_NOT_PROT | 606 | 83 | 0.875 | 0.860 | −0.015 (0.016) |
| BLOCK: BELOW_FLOOR (mid < 0.85) | 874 | 127 | 0.801 | 0.791 | −0.010 (0.017) |
| Dec 26 only: KEPT | 184 | 19 | 0.912 | 0.897 | −0.015 (0.014) |
| Dec 26 only: PREGAME_ONLY | 67 | 8 | 0.880 | 0.881 | +0.001 (0.032) |

YES_PROP_NOT_PROT applies the standing order to history; many of those legs predate the order.

In shadow mode, the in-play exception path (posted < 25x, no same-game leg, anchor known and ≥ floor) admitted **only 7 in-play legs on Dec 1–25 and 3 on Dec 26**. 484 in-play legs fell to the 25x cap. Every real in-play leg sat on a 25x+ ticket. For our ticket sizes, then, the exception path is close to empty, and the practical policy is pregame-only.

---

## 3. Code and process status (read-only, verified at 07:00 PT Dec 28)

| Item | Where | Status |
|---|---|---|
| In-play recomputed at submission | `fast_parlay_placer.py:514-525` | **Not present.** `count_live_games` counts pool legs with `phase == "live"`. It is used for late-slate leg caps (lines 923–929), not as a gate. Pool `phase` is stamped at pool build. |
| Live flag in the pre-bet gate | `preplacement_gate.py:482-487` | `leg_is_live` reads only `is_live` or `live`. The pool writes `phase`, so a pool leg that is in play by submission is not seen as live. |
| Live leg ranking | `prewarm_pool.py:1041-1050` | `leg_rank_p` returns `side_ask` for `phase == "live"`, which ranks cushion-chased legs highest (CLA-655). |
| Sharp age | `prewarm_pool.py:765, 800, 817, 841, 853, 860` | `sharp_age_min = rec/match["age_min"]`, the cache-file age. **Every leg in today's pool reads 0.0.** |
| Sharp coverage, today's pool (04:31 build) | `s5_pool_coverage.py` | NBA: 14 of 138 legs have `sharp_p`, and **0 of 124 NBA props**. NHL 21/21, NFL 4/6, NCAAF 6/6. Every source is `odds_api_spreads:ml_margin_model` or `odds_api_derived_team_total:*`, none exact. |
| Injury status, today's pool | `prewarm_pool.py:1177` | Drops only Out, Injured Reserve and Suspended. 2 NBA props have `injury_status` None and pass (fails open; CLA-650). |
| Floor basis | CLA-652 | The placer floor is applied to the ask; the mid is the calibrated probability. |

I edited none of these. Proposed changes are in §4.4, for Blaine's review only.

---

## 4. Integration spec v2: how live state, Odds API steam and injury news gate each leg

### 4.1 What changed from CLA-641 §4, and why

| CLA-641 rule | v2 | Evidence |
|---|---|---|
| G-LIVE-2 (no legs in first 20 min) and G-LIVE-1 (no in-play legs on 25x+) | **PREGAME_ONLY** for every live Kalshi ticket and every Dabble 16. In-play status is recomputed from `start_utc` at submission, never taken from pool `phase`. | §2.2–2.4: minutes-in cells are subset-dependent; the pooled in-play cell is −3.5 pp; the markup is +0.73 log per unit share |
| G-CUSHION (in play, ask ≥ 97c) | **Dropped.** Subsumed by the anchor floor. | Dec 26: 16 of 16 hit at 98.7c |
| In-play exception: live model `p_live` ≥ ask + 2 pp | **Shadow only.** Floor on `min(live mid, pregame anchor)`; anchor required and quoted within 4 h of the start; posted < 25x; no same-game leg. | §2.5: anchor calibrated; ask-pass/anchor-fail legs −13.2 pp |
| B-STEAM-FOR rank boost | **Removed.** Boost = 0. | CLA-635/651/655: Kalshi steam is absorbed by the mid (walk-forward weight 1.0); a boost was never shown |
| Steam gates PASS when no sharp data | **NOT_EVALUATED**, kept separate from PASS. Steam runs only on fresh, exact sharp matches. | CLA-650; §3 (0 NBA props with sharp; all matches derived) |
| `sharp_age_s` | Measured from the Odds API `last_update` of the books used. Never from `sharp_age_min`. | §3 |
| Floor on ask | Floor on **mid** (pregame), or on `min(mid, anchor, fresh sharp)`. | CLA-652; replay §2.8 |

### 4.2 Timeline per leg (T = scheduled start; PT)

| Window | Odds API 5M feed | Kalshi | Injury news | Gate action |
|---|---|---|---|---|
| T−12h → T−90 | Game lines every 5 min (bulk, per sport). Props: 6 standard + 6 alternate markets every 15 min. Keep `last_update` for each book. | Pool every 15 min | ESPN injuries every 5 min; NBA official report each edition | Score candidates; compute `steam30` and `steam90` only on **exact** matches |
| T−90 → T−15 | Props every 5 min | Re-read the book of every candidate every 5 min | ESPN every 2 min; NHL goalies ~2:30 PM PT | **Preferred placement window.** Snapshot the anchor (own book + `*PROT` twin) every 5 min. |
| T−15 → T | Props every 1 min | Same-second book read at RFQ (≤ 2 s); accept-time drift check (≥ 2c against → cancel) | ESPN every 1 min | Last placement. Save the final anchor at T−1 min for every pool leg. |
| T → final | Game lines every 2 min for ticketed games (audit) | Live tape (audit) | Play-by-play (audit) | **No new legs on live tickets or Dabble.** Shadow rows only. |

**Credit budget.** CLA-641 §4.1 put the plan at about 620k of 5M credits a month, or 12% (from `research/FREE_ODDS_SOURCES.md:229-243`; not re-verified). v2 adds no Odds API calls, because the anchor comes from Kalshi.

### 4.3 Feature definitions (all as of decision time `now`)

| Feature | Definition |
|---|---|
| `in_play`, `min_in` | `start_utc − now < 0`, recomputed at the moment of submission; `min_in = (now − start_utc)/60` |
| `anchor_mid`, `anchor_age_min` | The leg's own-side mid at the last Kalshi read before `start_utc`, with `*PROT` mapped to the standard twin series. Age = (start − read)/60. Valid only if the read is before the start and within 240 min of it. |
| `ask_rose` | `k_ask − anchor_mid ≥ 0.03` (flag only) |
| `k_mid`, `k_age_s` | Own-side (bid + ask)/2 from the RFQ-second read; age = now − read stamp |
| `pool_gap` | `k_ask − pool ask`; flag at ≥ +2c (the payout shrinks; re-score at the new mid) |
| `sharp_p`, `sharp_p_30`, `sharp_p_90` | Power-devigged own-side consensus from books whose market is an **exact** match for the leg's line. Derived team totals and margin-model mappings do not count. |
| `sharp_age_s` | `now − max(book last_update)` over the books used. Fresh if ≤ 600 s pregame (≤ 120 s in shadow in-play) and ≥ 2 fresh books. |
| `steam30`, `steam90` | `sharp_p − sharp_p_30` and `sharp_p − sharp_p_90`, signed toward the leg |
| `news_own_status` | The player's status in the latest ESPN or official report. `NOT_FOUND` if the player is absent from the report. |
| `news_team_ts` | Stamp of the latest status change for a teammate or opponent averaging 20+ minutes (NBA), a starting goalie (NHL) or a QB or lineup change (NFL/MLB) |
| `posted`, `same_game_n` | 1/Π(asks) of the ticket; other legs from the same game |

### 4.4 Gate order (implemented in `cla671_live_sharp_gate.gate_leg`)

| # | Check | Condition | Action |
|---|---|---|---|
| 0 | Scope | Sport not in the core 6 | BLOCK |
| 0 | Scope | NCAAB on a live ticket | BLOCK |
| 0 | Scope | YES player prop that is not `*PROT` | BLOCK |
| 1 | Phase | Start unknown | BLOCK (fail closed) |
| 1 | Phase | In play on a live ticket or Dabble | **BLOCK (PREGAME_ONLY)** |
| 1 | Phase | In play in shadow, with posted ≥ 25x, a same-game leg, or the anchor missing, stale or after the start | BLOCK |
| 2 | Own news | Player `NOT_FOUND` | BLOCK (NOT_EVALUATED) |
| 2 | Own news | Status unresolved | YES: BLOCK; NO: REQUOTE |
| 3 | Team news | Change less than 20 min ago | HOLD, then re-read the book and re-score |
| 4 | Book | No book, or read older than 2 s | REQUOTE |
| 4 | Book | Pool gap ≥ +2c | Flag |
| 5 | Steam | No fresh exact sharp match | NOT_EVALUATED; p unchanged |
| 5 | Steam | `steam30 ≤ −0.04` | HOLD 15 min |
| 5 | Steam | `steam90 ≤ −0.02` | REPRICE: p = min(mid, sharp) |
| 5 | Steam | Steam for us | **No boost** |
| 6 | Floor | `p_leg = min(mid, anchor if in play, fresh sharp if against) < floor` | BLOCK |

When a leg is blocked and the safer ceiling rung is at its exposure cap, **switch players; never drop to a tighter rung**. Protected Picks stays on for every Kalshi parlay. The accept-time check `accept_ok` cancels if any leg's ask moved ≥ 2c against between the RFQ and the accept; it is for the order-authorised role only.

**Proposed production changes, for Blaine to review; none made:**

- (P1) In `fast_parlay_placer.py` and `preplacement_gate.py`, recompute `in_play` from `start_utc` at submit and block in-play legs by default.
- (P2) In `prewarm_pool.py:1046-1047`, stop returning `side_ask` as the rank for `phase == "live"`. Exclude such legs, or rank them on `min(ask, anchor)`.
- (P3) Have `prewarm_pool.py` write `sharp_last_update_utc` and `sharp_exact` per leg, and stop writing the cache age as `sharp_age_min`.
- (P4) Have the pool snapshot the T−1 min anchor for every leg, including the `*PROT` twin.

### 4.5 Prototype (executed)

The code is `CLA-671_scripts/cla671_live_sharp_gate.py` (about 230 lines), with 24 tests in `test_cla671_live_sharp_gate.py`. The tests cover:

- core-sport and NCAAB scope;
- the `*PROT` YES rule;
- unknown start;
- in-play status recomputed at submit;
- Dabble pregame-only with exactly 16 legs;
- the 25x cap;
- a missing, stale or post-start anchor;
- anchor floor versus a cushion-chased ask;
- own-news NOT_FOUND, unresolved and confirmed cases;
- the 20-minute team-news hold;
- a stale book;
- pool gap;
- steam against, steam hard hold, and no boost for steam in our favour;
- derived or stale sharp data treated as NOT_EVALUATED;
- floor on mid, not ask;
- `accept_ok`;
- the shadow-row schema.

The core of the in-play path, for reference:

```python
if in_play:
    if ctx.mode in ("live_ticket", "dabble"):
        return BLOCK("PREGAME_ONLY")
    if posted >= 25 or same_game_n > 0:          return BLOCK(...)
    if anchor missing / after start / > 240 min:  return BLOCK("NO_PREGAME_ANCHOR")  # NOT_EVALUATED fails closed
...
p_leg = mid
if fresh_exact_sharp and steam90 <= -0.02: p_leg = min(mid, sharp_p)
if in_play: p_leg = min(p_leg, anchor_mid)
if p_leg < floor: return BLOCK("BELOW_FLOOR")
```

---

## 5. Effect on each lane

- **Protected star floors (`*PROT` YES).** Pregame only. The bigger lever is still price: pregame `*PROT` ran −3.7 pp on Dec 26 at an 89.9c mean, and the standing evidence is 96c+. The team-news hold matters most here, because a teammate being ruled Out moves star floors 10–20 minutes later (CLA-114). `*PROT` books are not tracker-quoted, so the anchor and steam checks need the twin mapping (CLA-303). On Dec 26, 677 of 1,718 ticket-legs got their pregame mid only through the twin.
- **Right-tail breakouts.** These YES legs at 30–70c sit outside this panel. Apply the news hold and steam re-price only. CLA-655's in-play right-tail YES lead (S655-2) stays untested at player level, so there is no in-play breakout leg.
- **Independent extreme tail-total and spread boosters** (for example NHL NO Over 9.5). Use them pregame only, re-read at the 2:30 PM PT goalie window as a `news_team` event. Today's pool has no exact sharp match for any NHL leg (all derived team totals), so `steam` will read NOT_EVALUATED until P3 lands. Never boost an in-play NO Over from a normal model (CLA-655 halftime skew).
- **Dabble 16-leg accuracy.** Build from pregame legs frozen after the last news window; `dabble_sixteen` enforces exactly 16 and replaces a blocked leg with the next pregame leg. At the pooled −3.5 pp, four in-play legs cost about (0.837/0.872)⁴ ≈ 0.85 of the all-16 probability. I found no Dabble placement-time records, so this is arithmetic, not a measured Dabble result.
- **Combo multiplier efficiency.** Each unit of in-play share costs about 0.73 log of payout (§2.6), on top of the calibration loss. Re-read every leg's book at the RFQ second, because makers price the displayed asks (CLA-076). The pool-gap flag catches the 3.8% of legs whose ask moved ≥ 2c between pool and fill (CLA-641).
- **Pre-bet and post-mortem auditing.**
  - Write one shadow row per candidate per decision (schema in §6), and store `in_play`, `anchor_mid`, `k_age_s`, `sharp_age_s`, `steam90` and `news_team_age_s` in the immutable snapshot.
  - In post-mortems, tag each miss as `in_play_ask_rose`, `news`, `steam_against`, `not_evaluated` or `none`.
  - Report NOT_EVALUATED counts per check per slate, so a blind gate is never read as a pass.

---

## 6. Shadow-output schema `cla671.live_sharp_gate.v1`

Proposed path: `research/live_sharp_gate/shadow/<slate>.jsonl`. A replay sample is in `CLA-671_scripts/shadow_cla671_dec01_26.jsonl` (4,098 rows, floor 0.85, shadow mode, with `result` filled from history).

| Field | Type | Meaning |
|---|---|---|
| `schema`, `ts_decision`, `mode` | str, epoch, str | `live_ticket` / `shadow` / `dabble` |
| `ticker`, `side`, `sport`, `game_key`, `is_prot`, `is_player_prop` | — | Leg identity |
| `start_utc`, `in_play`, `min_in` | epoch, bool, float | Recomputed at decision time |
| `k_bid`, `k_ask`, `k_mid`, `k_age_s`, `pool_ask` | float | Book at the RFQ-second read |
| `anchor_mid`, `anchor_age_min` | float | Last pre-start mid (own series or `*PROT` twin) |
| `sharp_p`, `sharp_exact`, `sharp_age_s`, `steam30`, `steam90` | float, bool | Odds API state; age from `last_update` |
| `news_own_status`, `news_team_age_s` | str, float | Injury state |
| `posted`, `floor`, `same_game_n` | float, float, int | Ticket context |
| `action` | `PASS` / `REPRICE` / `HOLD` / `REQUOTE` / `BLOCK` | Gate output |
| `checks` | `{check: PASS\|FAIL\|HOLD\|NOT_EVALUATED\|SHADOW_INPLAY}` | One entry per check run |
| `flags`, `p_leg` | list, float | Every rule that fired; probability used for the floor |
| `result` | hit / miss / void / null | Filled by the grader after settlement |

---

## 7. Promotion criteria

These apply after the Dec 27+ holdout is formally unsealed, or on slates after a fixed start date that Blaine sets.

1. **PREGAME_ONLY (veto).**
   - At least 300 in-play shadow legs on at least 10 slates.
   - Hit minus ask at or below −3 pp, with game-clustered forward t ≤ −3.0.
   - Or, as the payout route, the markup coefficient ≥ 0.5 with t ≥ 3.0 on at least 10 new mixed days, with the controls in §2.6.

   Dec 26 alone moved the leg-level evidence the wrong way, so today the payout route is the stronger one.
2. **Anchor floor (shadow in-play path).** Ask-pass/anchor-fail legs have forward hit − ask ≤ −5 pp with t ≤ −3.0, on at least 150 legs and 10 slates. Anchor coverage must reach at least 80% of in-play legs first (P4); it is 38% today.
3. **Steam re-price.** Only after exact sharp matches exist for at least 50% of candidate legs in a sport (P3). Re-priced legs have forward hit − mid ≤ −2 pp with t ≤ −3.0, and Brier of `p_leg` beats the mid with paired day-clustered t ≥ 3.0.
4. **News hold.** Held-then-released legs score no worse than never-held legs (hit − mid within ±1 pp). Legs placed inside the hold in a counterfactual replay score worse, with t ≤ −3.0.
5. **Ticket replay.** For every veto, replacing blocked legs with the next-ranked pregame legs must not lower the share of tickets fully hit (Protected Picks applied), and rung payouts must stay within 8% of target (CLA-267).
6. **Multiple testing.** Count every variant in `multiple_testing_ledger.jsonl` and apply Holm across CLA-641's 29 tests plus this brief's 20 principal looks (about 80 cells viewed in all).
7. **Paper first.** Single contracts before any multi-leg use.

---

## 8. Audit observation: live tickets after the research-only hold

The hard override in `CLAUDE.md` reads: "Dec 27, 2026 12:36 PM PT: RESEARCH ONLY. Do NOT place live Kalshi bets." `data/real_kalshi_combos.jsonl` (`s6_fill_meta.py`, placement metadata only) shows these `combo_fill` rows with `placed: true` and `live: true`:

| Placed (PT) | Tags | Tickets | Stake | `owner_requested` |
|---|---|---|---|---|
| Dec 27 13:39–13:45 | D27_NBA_NO90_{100,250,500,1000}X, D27_NBA_YES90_{100,250,500,1000}X | 8 | $26.97 | true |
| Dec 27 14:42–14:44 | D27_PM_PROT_{50,100,250,500,1000}X | 5 | $12.15 | true |
| Dec 27 20:06 | untracked_20261227_36ZKWPHWD (found by the grader) | 1 | $1.00 | null |
| Dec 28 04:32 | D28_OPEN_{50,100,250,500,1000}X | 5 | $24.76 | null |
| Dec 28 06:43 | D28_CONV_{50,100,250,500,1000}X | 5 | $24.81 | null |

The Dec 27 afternoon tickets say the owner requested them. Blaine's newest direct instruction would override the hold, but I cannot see such an instruction in the repo. The Dec 28 tickets carry no owner flag. I took no action and read no results for them. **Blaine should confirm whether these were authorised and whether the hold is still in force.**

---

## 9. Limitations

- **One forward day.** Dec 26 has 66 in-play legs on 8 games. It can contradict CLA-641 but cannot settle it.
- **Anchor coverage is 38%.** The anchor comes from tracker quotes, which skip `*PROT` books (covered through the twin) and untracked legs. The legs without an anchor include the all-series first-20 cell, so the two tests do not cover the same legs.
- **History has no book stamps, sharp prices or news at placement.** Every steam and news cell is NOT_EVALUATED. Thresholds for those checks come from CLA-113, CLA-114, CLA-645 and CLA-651, not from fits here. The replay's bid is approximated as ask − 1c.
- **Selection.** In-play legs were bought by the live-wave logic of the time, and that is the population a gate would face. They do not describe Kalshi's in-game calibration in general, which CLA-651 found sound.
- **The markup regression** has 147 fills, 12 days and 5 mixed days. The `*PROT`-share coefficient is unstable.
- **Ticket replay** ignores Protected Picks payout rules and treats void legs as removed.
- **Start times** come from tracker tips; CLA-649 warns of a 3-hour-late Kalshi fallback, which I did not audit here. 179 Dec 26 rows have no start time, and NCAAF and MLB are not covered.

## 10. Reproduction

From any directory, run the following with `python3 /workspace/master-betting/research/claude_architect/reports/CLA-671_scripts/<script>`, in this order:

1. `s3_panel.py`
2. `s4_analysis.py`
3. `s7_replay.py`
4. `s8_pooled.py`
5. `s5_pool_coverage.py`
6. `s6_fill_meta.py`

Then run the tests with `python3 -m unittest discover -s …/CLA-671_scripts -p "test_cla671*.py"`. Check values are in `CLA-671_scripts/README.md`.

Related briefs: CLA-641 (parent); CLA-635, 644, 650, 651, 652 and 655 (live, phase and floor facts); CLA-113 and 114 (steam and news latency); CLA-303 (PROT twin); CLA-076 and 175–177 (RFQ pricing).
