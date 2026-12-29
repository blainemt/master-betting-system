# CLA-542 — Cross-Sport Transfer: "1. What can go into a Kalshi combo right now"

**Worker:** Claude Architect, Worker 4 · **Written:** 2026-12-28, 01:27–02:05 PT · **Status:** research and shadow prototype only. No orders, no RFQs, no production edits, no SQLite, no daemons touched, no commit.
**Scope:** the 6 core sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). Soccer, tennis, darts, cricket, international basketball and non-sports events in the cross-category collection are left out completely.
**Personas:** Devon (builder) wrote sections 3–6. Maya (red-team) wrote section 7 and the verdict lines. Sora's exploration notes are in section 9.
**Holdout:** no result for any game on or after Dec 27, 2026 was opened. Every graded number uses games through Dec 25 (placed panel) or Dec 26 (unselected as-of panel). The Dec 28 pool in §5 has quotes only.

---

## 0. Bottom line

1. **The GB-145 §1 idea is an access map, not an accuracy signal, and that holds in every sport we could test.** On 9,751 settled placed contracts (Sep 23 – Dec 25), the legs the standing rules allow and the legs they block both hit at their ask, within about 1.6 pp in each sport (§4.2). A walk-forward sport × class offset learned only from earlier dates **never beats the ask**. It ties in NBA (Brier 0.08221 vs 0.08221, n 3,302) and is worse in NHL, NFL, NCAAB and NCAAF (§4.3). **0 promotions.**
2. **What transfers is the structure, and it varies a lot by sport.** Protected (`*PROT`) series exist **only in NBA (10) and NFL (8)**. Because every YES player prop must be `*PROT`, **NHL, NCAAF and (in 2027) MLB have no allowed YES player-prop leg at all**. Their "protected star floor" analog has to be a team-level YES floor (team total over a low line, or the favorite's alt spread) or a NO ceiling. NCAAB is in the collection but excluded by rule. MLB has **zero** series in the collection (offseason).
3. **The secure tier carries over to NHL and NFL but not, so far, to NCAAF.** The tier is a tight book (≤5¢), an anchor of 90¢ or more, and an ask of at least 96¢ on protected YES. Placed secure legs hit 93.5% at a 93.2¢ ask in NBA (n 1,221), 94.6% at 93.9¢ in NFL (n 202), and 93.2% at 92.6¢ in NHL (n 398). Every fold is within 2 pp, and every gap is under 0.5 game-clustered SE. NCAAF secure legs hit **25 of 30 at a 91.7¢ ask (−8.4 pp, z −1.3, 17 games, 3 dates)**. That is too thin to act on, but it is enough to keep NCAAF legs out of the secure tier until a proper sample exists (shadow rule S542-2).
4. **On unselected legs, NHL NO ceilings are as well calibrated as NBA's.** Tight-book legs priced 30 minutes before first tip (Dec 3–26): NHL 90–95¢ hit 92.0% against a 90.8% mid-anchor (n 537, z +0.9), and NBA hit 92.3% against 91.1% (n 1,903, z +2.0). The mid is the leg probability in both sports.
5. **The binding constraint is the multiplier you get per unit of risk, not access.** Define the fair log-multiple kept per leg as `keep = ln(ask)/ln(mid)`. With the mid as the true probability and full credit for independent legs (GB-145), a ticket built at multiplier M has EV per dollar of about **M^(1 − 1/keep)**. On the Dec 28 pool, keep is **0.92–0.95 for NHL, NFL and NCAAF spread NO and the NFL tail-total NO**, but **0.70–0.74 for NBA and NFL protected floors and NHL team-total NO (wide books)**. At 100x that is about $0.67–0.79 of EV per $1 for the first group, against $0.14–0.20 for the second (§5.3). The best leg in each sport is the one with the **tightest book**, not the highest price.
6. **There is little independent secure supply right now.** The 23:50 PT Dec 27 pool for the Dec 28 slate has 31 secure legs across **11 independent games** (NBA 4, NHL 4, NCAAF 2, NFL 1). Taking the best leg per game multiplies to a 0.591 mid and a 1.47x ask multiple. Ladder rungs of 50x and up therefore need non-secure legs or same-game legs, and both have known costs (§5.2).

---

## 1. Inputs, tool notes and what was not used

| Input | Content | Use |
|---|---|---|
| `research/discovery/all_sport_booster_universe.md` | GB-145 eligibility, booster counts, RFQ credit | Reference topic |
| `research/discovery/gb145_rfq_experiments/series_table.json` | 187 series, Dec 26 17:00 PT snapshot | Sport registry (§3) |
| `reports/CLA-171_scripts/plc_cls.jsonl` | 9,751 unique settled placed contracts, Sep 23 – Dec 25, with eligibility class, ask, outcome, game | Placed panel (§4.1–4.3, 4.5) |
| `reports/CLA-306_scripts/replay_asof_v2.jsonl` | 18,607 linted legs priced 30 min before each slate's first tip (NBA and NHL props) | Unselected panel (§4.4) |
| `reports/CLA-070_scripts/wf_buckets.jsonl` | MLB K/outs walk-forward reliability buckets, 2024–2026 (model only) | MLB analog (§4.6) |
| `data/prewarm_pool/latest_pool.json` | 86 legs, generated 2026-12-27 23:50:39 PT, slates Dec 27–28 | "Right now" supply (§5) |
| `reports/CLA-295_scripts/placed_cell_table_2026-12-27.json` | sport × class table vs ask | Cross-check |

- Quantitative passes are one-line jq programs. They are saved with their outputs in `research/claude_architect/reports/CLA-542_scripts/` (README lists them). `python3` exists on the box, but running it here needed approval, so the Python prototype `combo_transfer_lint.py` was **written but not executed**. Its backtest subcommand re-implements the jq tables and has to be run once to cross-check them before any use (§6.4).
- Not used: `data/odds_hist.db`. The brief forbids every SQLite file, which is stricter than the runbook. Also not used: any Dec 27+ results, and the web.
- Placed-panel limits: NCAAB and NCAAF rows are mostly game lines, NFL rows cover 9 dates, and MLB has 9 Sep 23 moneyline rows with no ask (not graded here).

---

## 2. The idea under transfer

GB-145 §1 says the cross-category collections (`KXMVECROSSCATEGORY-R`, `-SHARD1-R`, `-1MISS-R` = Protected Picks, `-2MISS-R`, `KXMVESPORTSMULTIGAMEEXTENDED-R`) all list the same 1,836 events. It also says some events are YES-only, protected player props exist only in NBA and NFL, and NCAAB is listed but excluded by Blaine's rule.

The transfer question has two parts:

- **(T1) Access.** For each sport, which leg families can legally go on a live ticket under the standing rules (Protected Picks on, `*PROT` on every YES player prop, no NCAAB, no NO on YES-only events)?
- **(T2) Leg accuracy.** Does a leg's class or eligibility status say anything about its true hit probability beyond the price? If it did, the access map would also be a selection signal.

---

## 3. Sport-by-sport registry (T1)

Built from the series table (snapshot Dec 26 17:00 PT). Output: `CLA-542_scripts/sport_registry_20261226.jsonl`, schema `cla542.sport_registry.v1`. Seven core-sport series had a blank sport label and were assigned by prefix (`KXNBARACE`, `KXNCAAF`, `KXNCAAFFINALIST`, `KXNCAAMB1H`, `KXNFLFIRSTTDTEAM`, `KXNHL1P`, `KXNHLF10G`).

| Sport | Series in collection | YES-only | `*PROT` series | Standard prop series (YES blocked) | Tight 90¢+ sides, all open dates | Live-ticket status |
|---|---|---|---|---|---|---|
| NBA | 32 | 4 (GAME, 1H, 1Q, RACE) | 10 | 10, each with a `*PROT` twin (route YES to it) | 683 | Allowed |
| NFL | 38 | 0 | 8 | 14 (8 have a `*PROT` twin; 6 have none: PASSATT, PASSCOMP, PASSYDSPRECISE, RSHATT, 1HTD, FIRSTTD). The 2 team-TD series are team-level | 1,222 | Allowed |
| NHL | 12 | 0 | **0** | 4 (GOAL, PTS, AST, FIRSTGOAL); **no SOG or saves series is listed** | 282 | Allowed, but YES player props are impossible |
| NCAAF | 13 | 3 (`KXNCAAF`, FINALIST, SF) | 0 | 0 (no player props listed) | 83 | Allowed (bowl season) |
| NCAAB | 7 (MBGAME, MBSPREAD, MBTOTAL, MB1H, WB×3) | 2 | 0 | 0 | 39 | **Excluded by rule** |
| MLB | **0** | — | — | — | 0 | Offseason; none listed |

Rule mapping applied to every series:

```
yes_ok(series) = sport != ncaab  AND  kind != "prop"            # standard player props: YES only via *PROT twin
no_ok(series)  = sport != ncaab  AND  NOT yes_only  AND  kind != "prot_prop"
                 # NO on a *PROT series is an owner decision still pending (CLA-295: 180 such ticket-legs placed Dec 27)
```

**What this means for each target leg type:**

| Leg family | NBA | NFL | NHL | NCAAF | NCAAB | MLB (2027) |
|---|---|---|---|---|---|---|
| Protected star floor (`*PROT` YES) | Yes, 10 families | Yes, 8 families | **No market** | **No market** | Excluded | Unknown; check when the season lists |
| Analog when no `*PROT` exists | — | Team-TD types: team total YES | Team total YES over 0.5/1.5, favourite 1P or full-game alt spread YES on non-YES-only events | Team total YES, alt spread | — | Team total YES, run-line alt |
| Right-tail breakout (player YES) | `*PROT` only | `*PROT` only | Blocked | Blocked | Excluded | Blocked unless a `*PROT` series appears |
| Extreme tail total / spread NO | TOTAL, TEAMTOTAL, SPREAD, 1H/1Q | TOTAL, TEAMTOTAL, SPREAD, WINMARGIN, 1H/1Q | TOTAL (NO Over 9.5), TEAMTOTAL, SPREAD, 1P | TOTAL, TEAMTOTAL, SPREAD, 1H/1Q | Excluded | TOTAL, run line (when listed) |
| Player NO ceiling | Allowed by the collection; runbook warns against "NO ceiling traps" | Same | Same (GOAL/PTS/AST) | None listed | Excluded | When listed |

---

## 4. Leg accuracy by sport (T2)

### 4.1 Placed legs by sport × class × price band (vs ask)

`CLA-542_scripts/band_table.jsonl`. These rows are selected legs (ones that were actually placed). Ask is the side ask at placement. SE is game-clustered. Cells with 20 or more legs:

| Sport | Class | Band | n | Games | Dates | Hit | Ask | Gap | SE | z |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA | A `*PROT` YES | 85–90 | 143 | 29 | 6 | 0.853 | 0.870 | −0.017 | 0.023 | −0.7 |
| NBA | A `*PROT` YES | 90–95 | 188 | 30 | 5 | 0.846 | 0.921 | **−0.075** | 0.035 | −2.1 |
| NBA | A `*PROT` YES | 95+ | 62 | 28 | 5 | 0.984 | 0.968 | +0.016 | 0.016 | +1.0 |
| NBA | B std YES (blocked) | 90–95 | 506 | 159 | 30 | 0.915 | 0.919 | −0.004 | 0.013 | −0.3 |
| NBA | C NO ceiling | 85–90 | 582 | 119 | 21 | 0.888 | 0.872 | +0.016 | 0.012 | +1.3 |
| NBA | C NO ceiling | 90–95 | 831 | 120 | 20 | 0.922 | 0.921 | +0.001 | 0.010 | +0.1 |
| NBA | C NO ceiling | 95+ | 233 | 55 | 14 | 0.966 | 0.968 | −0.002 | 0.010 | −0.2 |
| NBA | D total YES | 85–90 / 90–95 | 56 / 60 | 34 / 37 | 10 | 0.875 / 0.917 | 0.873 / 0.923 | ≈0 | 0.05 | ≈0 |
| NBA | E total NO | 85–90 / 90–95 | 43 / 23 | 26 / 15 | 10 / 7 | 0.930 / 1.000 | 0.868 / 0.921 | +0.06 / +0.08 | 0.05 / 0.03 | +1.4 / +2.9 |
| NBA | G spread NO | 85–90 | 47 | 23 | 8 | 0.872 | 0.875 | −0.003 | 0.045 | −0.1 |
| NFL | C NO ceiling | 85–90 / 90–95 / 95+ | 101 / 107 / 82 | 23–24 | 5–6 | 0.851 / 0.925 / 0.963 | 0.869 / 0.922 / 0.961 | ≈0 | 0.02–0.03 | −0.6 / +0.1 / +0.1 |
| NFL | B std YES (blocked) | 85–90 | 39 | 22 | 7 | 0.872 | 0.869 | +0.003 | 0.054 | +0.1 |
| NHL | C NO ceiling | 85–90 / 90–95 / 95+ | 361 / 298 / 56 | 84 / 58 / 17 | 14 / 14 / 9 | 0.886 / 0.933 / 0.929 | 0.872 / 0.920 / 0.956 | +0.014 / +0.013 / −0.027 | 0.016 / 0.018 / 0.035 | +0.9 / +0.7 / −0.8 |
| NHL | D total YES | 85–90 | 21 | 21 | 4 | 1.000 | 0.871 | +0.129 | 0.028 | (+4.6, 4 dates) |
| NCAAB | D total YES | 85–90 / 90–95 | 49 / 80 | 49 / 66 | 6 | 0.837 / 0.838 | 0.872 / 0.924 | −0.04 / **−0.09** | 0.05 | −0.7 / −1.8 |
| NCAAB | E total NO | 85–90 / 90–95 | 39 / 42 | 37 / 35 | 4 / 5 | 0.949 / 0.833 | 0.875 / 0.915 | +0.07 / −0.08 | 0.04 / 0.06 | +2.0 / −1.4 |
| NCAAB | G spread NO | 85–90 / 90–95 | 62 / 93 | 62 / 85 | 7 / 8 | 0.823 / 0.968 | 0.875 / 0.924 | −0.05 / +0.04 | 0.05 / 0.02 | −1.1 / +2.3 |
| NCAAF | D total YES | 90–95 | 22 | 15 | 3 | 0.909 | 0.921 | −0.012 | 0.053 | −0.2 |

How to read it: the only cell that repeats an earlier finding is NBA `*PROT` YES at 90–95¢ (−7.5 pp; CLA-210/261/295 already found that protected floors are secure only at 96¢+). The NCAAB rows swing sign from one band to the next, which is noise around the ask on 4–8 dates. The NHL total-YES +12.9 pp comes from 21 legs on 4 dates, and the NBA total-NO 23/23 is one picked cell among roughly 80. Neither survives a multiple-testing count (section 7, M3).

### 4.2 Rule-allowed vs rule-blocked, by sport

`CLA-542_scripts/allowed_blocked.jsonl`. Allowed means not NCAAB and not a standard YES prop. Secure means allowed, with ask ≥ 90¢, and ask ≥ 96¢ for `*PROT` YES. The placed panel has no bids, so this uses the price-only form of the tier.

| Sport | Allowed 85¢+ (n, hit / ask) | Blocked 85¢+ (n, hit / ask) | Allowed 90¢+ | Blocked 90¢+ | **Secure** (n, games, hit / ask, z) |
|---|---|---|---|---|---|
| NBA | 2,298, 0.908 / 0.909 | 1,050, 0.909 / 0.906 | 1,425, 0.924 / 0.931 | 640, 0.923 / 0.928 | **1,221, 157 g, 0.935 / 0.932, +0.4** |
| NFL | 332, 0.901 / 0.914 | 54, 0.889 / 0.888 | 213, 0.934 / 0.938 | 15, 0.933 / 0.940 | **202, 37 g, 0.946 / 0.939, +0.4** |
| NHL | 801, 0.909 / 0.899 | 1, — | 398, 0.932 / 0.926 | 1, — | **398, 76 g, 0.932 / 0.926, +0.4** |
| NCAAF | 45, 0.867 / 0.908 | — | 30, 0.833 / 0.917 | — | **30, 17 g, 0.833 / 0.917, −1.3** |
| NCAAB | — | 455, 0.890 / 0.905 | — | 276, 0.909 / 0.925 | (excluded; would be 276 legs, 0.909 / 0.925, z −0.9) |

**Verdict T2 (Maya):** in every sport, the access rules leave leg accuracy unchanged relative to price. Blocked standard YES props hit at their ask just as the allowed classes do (NBA 0.909 vs 0.906). The rules do not buy accuracy and do not cost it; they move legs onto contracts with different payouts. This matches CLA-171 and CLA-215 for NBA, and the result now holds in NFL and NHL too.

### 4.3 Walk-forward: does a sport × class offset beat the ask?

Design: placed legs at ask ≥ 85¢, ordered by game date. For each test date, the offset for a (sport, class) cell is `Σ(y − ask) / (n_prior + 100)`, computed only from strictly earlier dates. The prediction is `clip(ask + offset, 0.01, 0.995)`. A leg is scored only if its cell has at least one earlier leg. SE is the game-clustered SE of the mean Brier difference. Output: `wf_sport_class_offset.jsonl`.

| Sport | Test legs | Dates | Brier, ask | Brier, ask + offset | Δ (offset − ask) | SE of Δ | Verdict |
|---|---|---|---|---|---|---|---|
| NBA | 3,302 | 33 | 0.08221 | 0.08221 | 0.00000 | 0.00013 | tie |
| NHL | 768 | 20 | 0.08169 | 0.08183 | +0.00014 | 0.00037 | worse (n.s.) |
| NFL | 294 | 10 | 0.07179 | 0.07269 | +0.00090 | 0.00039 | **worse, z +2.3** |
| NCAAB | 424 | 13 | 0.09997 | 0.10051 | +0.00054 | 0.00047 | worse (n.s.) |
| NCAAF | 24 | 2 | 0.04461 | 0.04606 | +0.00145 | 0.00056 | worse (tiny n) |

The class offset fails out of sample in every sport. That gives 5 more tested versions and 0 promotions. It also confirms CLA-295's sport and sport × class shifts on a different shrinkage and fold design.

### 4.4 Unselected legs: NBA → NHL transfer of the NO-ceiling and standard-YES calibration

`CLA-542_scripts/asof_unselected_bands.jsonl`. These are all tight-book tracker legs priced 30 minutes before each slate's first tip, Dec 3–26, so there is no selection effect. `p_leg` is the CLA-306 anchor (own mid when the book is tight).

| Sport | Class | Band (ask) | n | Games | Dates | Hit | p_leg | Ask | Gap vs p_leg | z | Brier p_leg / ask |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | B std YES | 85–90 | 1,040 | 117 | 18 | 0.870 | 0.862 | 0.870 | +0.008 | +0.7 | 0.1122 / 0.1121 |
| NBA | B std YES | 90–95 | 959 | 117 | 18 | 0.901 | 0.909 | 0.917 | −0.008 | −0.7 | 0.0894 / 0.0896 |
| NBA | B std YES | 95+ | 232 | 104 | 18 | 0.961 | 0.950 | 0.961 | +0.011 | +0.9 | 0.0373 / 0.0372 |
| NBA | C NO ceiling | 85–90 | 1,875 | 117 | 18 | 0.866 | 0.863 | 0.871 | +0.003 | +0.4 | 0.1157 / 0.1157 |
| NBA | C NO ceiling | 90–95 | 1,903 | 117 | 18 | 0.923 | 0.911 | 0.920 | +0.012 | +2.0 | 0.0706 / 0.0705 |
| NBA | C NO ceiling | 95+ | 1,169 | 117 | 18 | 0.949 | 0.954 | 0.965 | −0.005 | −0.8 | 0.0485 / 0.0488 |
| NHL | C NO ceiling | 85–90 | 483 | 106 | 14 | 0.851 | 0.861 | 0.871 | −0.010 | −0.5 | 0.1270 / 0.1272 |
| NHL | C NO ceiling | 90–95 | 537 | 104 | 14 | 0.920 | 0.908 | 0.919 | +0.012 | +0.9 | 0.0742 / 0.0738 |
| NHL | C NO ceiling | 95+ | 140 | 63 | 12 | 0.950 | 0.943 | 0.958 | +0.007 | +0.3 | 0.0475 / 0.0475 |

NHL NO ceilings track the mid as closely as NBA's do, so the "mid is the leg probability" rule carries over. The one cell beyond 1.5 SE (NBA NO 90–95¢, +1.2 pp, z 2.0) is the same mild NO-side cheapness that CLA-393 and later post-mortems logged. It is below t 3 and remains a shadow note only.

### 4.5 Secure tier by chronological fold

`CLA-542_scripts/secure_folds.jsonl` (placed legs, price-only tier):

| Sport | Before Dec 1 | Dec 1–15 | Dec 16–25 |
|---|---|---|---|
| NBA | 291 legs, 0.948 / 0.933 | 263, 0.932 / 0.922 | 667, 0.931 / 0.936 |
| NFL | 141, 0.943 / 0.945 | — | 61 (4 games), 0.951 / 0.925 |
| NHL | 136, 0.941 / 0.924 | 123, 0.911 / 0.928 | 139, 0.942 / 0.926 |
| NCAAF | 30, **0.833 / 0.917** | — | — |
| NCAAB (excluded) | 22, 0.955 / 0.923 | 209, 0.909 / 0.927 | 45, 0.889 / 0.918 |

In NBA, NFL and NHL, every fold is within ±2 pp of its ask. The NCAAB counterfactual drifts downward (+3.2 → −1.8 → −2.9 pp). That is not significant, but it is consistent with keeping the exclusion.

### 4.6 MLB (no Kalshi combo data until the 2027 season)

There are no MLB series in the collection, and only 9 MLB moneyline contracts were placed (Sep 23, no ask). The available evidence is model-only: the MLB specialist's walk-forward K and outs rung buckets for 2024–2026, summed over rungs, against the model's own prediction:

| Stat / side | 85–90 (pred → hit, 2024 / 2025 / 2026) | 90–95 | 95–100 |
|---|---|---|---|
| K YES | 0.876 → 0.872 / 0.880 / 0.888 | 0.926 → 0.925 / 0.924 / 0.924 | 0.970 → 0.968 / 0.966 / 0.967 |
| K NO | 0.876 → 0.865 / 0.860 / 0.880 | 0.927 → 0.919 / 0.920 / 0.924 | 0.978 → 0.976 / 0.974 / 0.979 |
| Outs YES | 0.876 → 0.875 / 0.877 / 0.880 | 0.926 → 0.930 / 0.931 / 0.929 | 0.965 → 0.961 / 0.962 / 0.963 |
| Outs NO | 0.875 → 0.856 / 0.878 / 0.876 | 0.925 → 0.911 / 0.931 / 0.936 | 0.973 → 0.971 / 0.974 / 0.989 |

The MLB model can produce calibrated 90%+ pitcher floors. **But under the `*PROT` rule, MLB YES K/outs floors cannot go on a Kalshi ticket unless Kalshi lists MLB `*PROT` series.** Earlier briefs (CLA-525, CLA-532) found MLB K floors are priced in or have the wrong sign against the market. For Kalshi, MLB's transferable legs are run-line and total NO tails and team-total YES floors. MLB player floors belong in **Dabble**, where `*PROT` does not apply. Their Dabble value is untested.

---

## 5. "Right now": the Dec 28 pool through the transfer lens

The pool was generated at 2026-12-27 23:50:39 PT for the Dec 27–28 slates. It has 86 legs: NBA 50, NHL 21, NFL 9, NCAAF 6. By type: 39 `*PROT` YES floors, 20 spread NO, 12 team-total NO, 14 team-total YES, and 1 tail-total NO. Eight tail-total candidates were dropped by the tail vet. The pool contains **no player NO ceilings**, which is consistent with the runbook's "no NO ceiling traps." NCAAB team legs excluded: 0, because NCAAB is not on this pool. These are quotes only. Shadow rows are in `CLA-542_scripts/shadow_pool_legs_20261228.jsonl`, schema `cla542.sport_leg.v1`.

### 5.1 Secure supply by sport

Secure here means a tight book (≤5¢), mid ≥ 90¢, and ask ≥ 96¢ for `*PROT` YES. Wide books anchored at ask − 3¢ are not secure: CLA-306 found that wide 90¢+ books hit 85.4% against a 95.3¢ ask.

| Sport | Legs | Secure legs | Secure independent games | Notes |
|---|---|---|---|---|
| NBA | 50 | 18 | 4 | All 34 `*PROT` floors come from **one game** (NOP@TOR); only 2 are secure. Other games' `*PROT` books were not yet in the pool at 23:50. |
| NHL | 21 | 4 | 4 | Team-total NO; 3 more have wide books. Spread NO and team-total YES are tight but all below 90¢. |
| NCAAF | 6 | 5 | 2 | Bowls; spread NO and team totals. Under S542-2 these count as secure but **not** as a 90%+ claim. |
| NFL | 9 | 4 | 1 | One game. No `*PROT` floor reaches 96¢; all have wide books (mean width 7.5¢). |
| **Total** | 86 | **31** | **11** | Best leg per game: product of mids 0.591, product of asks 0.678 → **1.47x** at ask |

### 5.2 What that supply implies for the ladder

Eleven independent secure legs reach only about 1.5x. A 50x rung needs `Σ ln(1/ask) = 3.91`. At a typical secure ask of 0.95, that takes about 76 legs. So every 50x–1000x rung **must** take one or more of the following:
(a) non-secure legs at 80–90¢,
(b) more than one leg per game, which GB-145 shows the RFQ pays at 92–96% credit and sometimes below base, or
(c) lower-probability anchors.
None of these is free. Access to more sports adds independent games, and that is the only cost-free source of extra multiplier. That is why the transfer value of this topic sits with NHL, NCAAF and, in 2027, MLB **game-level** legs, not with player props.

### 5.3 Multiplier efficiency per leg type (`keep = ln(ask)/ln(mid)`, Dec 28 pool, legs with mid ≥ 85¢)

| Sport | Leg type | n | Mean width | Median keep | Mean mid/ask |
|---|---|---|---|---|---|
| NHL | spread NO | 4 | 1.5¢ | **0.95** | 0.992 |
| NFL | tail-total NO | 1 | 1.0¢ | **0.93** | 0.995 |
| NFL | spread NO | 2 | 1.0¢ | **0.92** | 0.995 |
| NCAAF | team-total NO | 1 | 1.0¢ | 0.89 | 0.995 |
| NCAAF | spread NO | 2 | 1.5¢ | 0.85 | 0.992 |
| NHL | team-total YES | 4 | 3.8¢ | 0.86 | 0.979 |
| NBA | spread NO | 8 | 1.6¢ | 0.80 | 0.992 |
| NBA / NCAAF / NFL | team-total YES | 4 / 2 / 1 | 3.0 / 1.5 / 1.0¢ | 0.75 / 0.80 / 0.80 | 0.98–0.99 |
| NBA | `*PROT` YES floor | 18 | 5.0¢ | **0.74** | 0.973 |
| NFL | `*PROT` YES floor | 2 | 7.5¢ | **0.70** | 0.959 |
| NHL | team-total NO | 7 | 4.9¢ | **0.70** | 0.975 |
| NBA | team-total NO | 4 | 3.5¢ | 0.66 | 0.982 |

Assume the mid is the true probability (CLA-261/274/306), independent legs are credited at about 100% of 1/ask (GB-145 §3), and the ticket is built from legs with a common keep. Then the ticket's EV per dollar is `M^(1 − 1/keep)`:

| keep | 10x | 50x | 100x | 1000x |
|---|---|---|---|---|
| 0.95 | $0.89 | $0.81 | $0.79 | $0.70 |
| 0.92 | $0.82 | $0.71 | $0.67 | $0.55 |
| 0.85 | $0.67 | $0.50 | $0.44 | $0.30 |
| 0.80 | $0.56 | $0.38 | $0.32 | $0.18 |
| 0.74 | $0.45 | $0.25 | $0.20 | $0.09 |
| 0.70 | $0.37 | $0.19 | $0.14 | $0.05 |

This gives a mechanical account of the CLA-290 finding (big tickets return about $0.40 per $1). On high-priced legs, half-spread cost compounds with log-multiple. The same 2¢ of half-spread costs far more keep on a 97¢ leg (keep 0.59) than on an 85¢ leg (keep 0.87). Caveats: the formula ignores the Protected Picks one-miss payout structure, the maker's own combo pricing beyond the product of asks, and any true edge. It ranks leg types; it does not forecast a ticket.

**Cross-sport transfer of "multiplier efficiency":** the best leg in every sport is the one with the **tightest** book at a useful price, usually spread NO or a tail-total NO. Protected floors are the least efficient leg on the board in both sports where they exist. They stay mandatory for YES player props by rule, but each one included should be justified by its probability, not by its multiplier.

---

## 6. Deliverable: features, thresholds, prototype, shadow schema, promotion criteria

### 6.1 Exact feature definitions

| Feature | Definition (all as of quote time `t ≤ placement`) |
|---|---|
| `sport` | From the series prefix: `KXNCAAMB*`/`KXNCAAWB*` → ncaab; `KXNCAAF*` → ncaaf; `KXNBA*`, `KXNFL*`, `KXNHL*`, `KXMLB*` → the league. The blank-label series in the GB-145 table are mapped by prefix. |
| `kind` | `prot_prop` if the series contains `PROT`; `team_prop` for FIRSTTDTEAM/TEAMFIRSTTD; `prop` for player-stat series; `team_total`, `total`, `spread` (includes WINMARGIN), else `game` |
| `yes_only` | Registry flag from the collection snapshot (side NO not combo-eligible) |
| `yes_ok`, `no_ok` | §3 rule mapping |
| `mid`, `width` | `(ask + bid)/2`, `ask − bid` for the side being bought |
| `tight` | `width ≤ 0.05` |
| `p_anchor` | `mid` if tight, else `ask − 0.03` (CLA-215/306) |
| `empty_book` | `bid < 0.30` and `ask ≥ 0.85` → BLOCK (CLA-306: 34% hit) |
| `secure` | PASS, tight, `p_anchor ≥ 0.90`, and `ask ≥ 0.96` if `*PROT` YES. **S542-2:** NCAAF legs are flagged `secure_unproven` until 150 graded NCAAF secure legs over 15 or more games show a hit rate no lower than ask − 2 pp |
| `fair_log_keep` | `ln(ask)/ln(mid)` (needs 0 < mid < 1, ask < 1) |
| `p_max_warn` | `ask ≥ 0.985` → re-quote and confirm the best maker is still present (GB-145 finding 3) |
| `indep_game` | The game key is not already on the ticket. A non-independent leg carries an expected 4–8% RFQ haircut |

### 6.2 Pseudocode (ticket assembly view; the placer itself is not changed)

```
registry = build_registry(series_snapshot)               # refresh at least daily; stale > 24 h → WARN
for leg in pool:
    row = lint_leg(leg, registry)                         # §6.1 features, BLOCK/WARN reasons
rows_ok = [r for r in rows if r.struct_status == "PASS"]
# 1. anchors: one per independent game, highest p_anchor among secure rows, tie-break by fair_log_keep
anchors = best_per_game(rows_ok, key=(secure, p_anchor, fair_log_keep))
# 2. multiplier fill: add independent-game legs ranked by fair_log_keep (not by edge, not by ask),
#    respecting Blaine's probability floor on p_anchor and the switch-player rule on capped rungs
# 3. only then same-game legs, re-quoting after each addition; drop any addition that lowers the best quote
# 4. ticket lint: exp_miss = Σ(1 − p_anchor); log the registry snapshot age and the per-sport mix
```

### 6.3 Shadow-output schemas

`cla542.sport_registry.v1`: `snapshot, series, sport, kind, yes_only, protected, d90, a90, yes_ok, no_ok, why`.

`cla542.sport_leg.v1` (as written to `shadow_pool_legs_20261228.jsonl`): `pool_generated, ticker, side, sport, series, kind, game, leg_type, ask, bid, mid, width, tight, p_anchor, p_anchor_source, struct_status, block_reasons[], warn_reasons[], secure, fair_log_keep, start_utc, model_p`. A grading job adds `outcome, graded_at`, and only after Blaine lifts the Dec 27+ seal for that date.

`cla542.sport_supply.v1`: `sport, legs, pass, secure_legs, secure_games, best_per_game_prod_anchor, best_per_game_prod_ask`.

### 6.4 Prototype

- `CLA-542_scripts/combo_transfer_lint.py` (stdlib only; `registry`, `lint`, `backtest` subcommands). **Not executed in this session**, because running it needed approval. Before use, run `backtest` and check that it reproduces §4.2 and §4.3 (golden values in the README). One known simplification: `kind_of` uses a regex prop list, so a new series family can misclassify. Treat an unknown series as BLOCK until it is added to the registry.
- The jq equivalents that were run, and their outputs, are listed in `CLA-542_scripts/README.md`.

### 6.5 Promotion criteria (nothing here is promoted)

| ID | Candidate | Status | Promote only if |
|---|---|---|---|
| S542-1 | Rank independent fill legs by `fair_log_keep` (tightest book first) rather than by ask or edge | Shadow (structural; dollar value only) | On 20 or more forward slates, tickets built keep-first show a higher realised `prod(mid/ask) × fill_to_fair` than the current order, with hit rate unchanged (no worse than −1 pp) and forward t ≥ 3.0 on the per-ticket value ratio. Then Blaine approves. |
| S542-2 | NCAAF `secure_unproven` flag (no 90%+ claim on NCAAF legs) | Shadow veto | It is a conservative label, so it can sit in shadow logs now. Lifting it needs 150 graded NCAAF secure legs over 15+ games with a hit no lower than ask − 2 pp. Bowl season ends around Jan 19, so this will probably not resolve before next season. |
| S542-3 | NHL / MLB team-level YES floor as the "star floor" analog | Spec only | Unselected as-of panel of 300+ legs per sport with Brier ≤ the mid's and hit ≥ mid − 1 pp. Then paper single contracts, then Blaine. |
| — | Sport × class offset | **Rejected** (5 versions, §4.3) | — |

Multiple-testing ledger for this brief: 5 walk-forward offset versions (one per sport), about 79 descriptive band cells (§4.1), 9 unselected cells (§4.4) and 3 shadow candidates. Nothing is close to t 3. No holdout was touched.

---

## 7. Red-team (Maya)

- **M1. Selection bias in §4.1–4.2.** The placed panel holds legs that someone chose, so a class-level gap could be a selection effect rather than a class effect. The unselected panel (§4.4) answers this for NBA and NHL props. It does **not** cover game lines in NFL, NCAAF or NCAAB, which have no unselected as-of quote panel on disk outside SQLite. Those sports' T2 verdict therefore rests on selected legs.
- **M2. Price-only secure tier on the placed panel.** It has no bid, so "tight" cannot be checked there. Wide-book legs inflate the denominator and, per CLA-306, pull the hit rate down. The §4.2 secure numbers are a lower bound for a true tight-book tier.
- **M3. Cell mining.** Among about 80 placed cells, the largest |z| are NHL total-YES 85–90 (+4.6, 21 legs, 4 dates, one clustered day), NCAAB spread-YES 90–95 (+3.5, 14 legs) and NBA total-NO 90–95 (+2.9, 23 legs). With 80 cells, three values of |z| near 3 are what chance produces. None is reported as a lead.
- **M4. NCAAF −8.4 pp.** This is 30 legs, 17 games and 3 dates, all from before December. It could be one bad Saturday. That is why S542-2 is a label, not a filter on tickets.
- **M5. Keep-ratio EV.** `M^(1−1/keep)` treats the mid as truth and assumes the maker pays the product of asks. GB-145 measured about 100% credit, but on one evening with one base ticket. Protected Picks (1-miss) payouts are not the product of asks either. The formula is a ranking device. Do not quote its dollar levels as forecasts.
- **M6. Registry staleness.** The registry comes from one Dec 26 snapshot. MLB series, any new NHL `*PROT` family, and CFP-round NCAAF events will change it. Production should refresh the registry from the live collection and BLOCK any series it does not know.
- **M7. Pool timing.** The 23:50 pool was built before most Dec 28 `*PROT` books were posted, so "4 NBA secure games" understates the NBA supply at placement time. It is a lower bound, as M2 is.

---

## 8. Per-sport transfer summary (analog, data, expected effect, test plan)

| Sport | Analog of "what can go in" | Data on disk (no SQLite) | Expected effect on leg hit probability | Test plan |
|---|---|---|---|---|
| **NBA** | Full access: `*PROT` YES (10 families), NO ceilings, totals, spreads, 1H/1Q; YES-only GAME/1H/1Q/RACE | Placed panel (5,443), unselected props (16,204), Dec 28 pool | **None from access.** Calibrated at the mid; `*PROT` YES is secure only at 96¢+ | Done (§4). Forward: grade S542-1 keep ordering on shadow rows once the seal lifts |
| **NFL** | `*PROT` YES (8 families); 6 prop families have no twin (YES blocked); game lines; WINMARGIN | Placed panel (1,392; 9 dates) | None; secure tier 94.6% / 93.9¢. `*PROT` books are widest here (7.5¢), so keep is about 0.70 | Week-clustered re-test after the regular season ends (≥ 17 weeks); `*PROT` 96¢+ split |
| **NHL** | **No `*PROT`, no SOG/saves series** → no YES player legs. Team-total YES and spread/total NO carry the slate | Placed (1,847), unselected NO ceilings (2,403), pool | None; NO ceilings calibrated (§4.4). Spread NO has the best keep on the board (0.95) | S542-3: build the unselected team-total YES panel from tracker quotes (JSON, not SQLite); 300+ legs |
| **NCAAF** | Game lines only; 3 YES-only series; bowls/CFP | Placed (347; 53 priced) | **Possibly negative at 90¢+ (−8.4 pp, n 30)**; unproven | S542-2 label; grade bowl legs Dec 28 – Jan 19 after the seal lifts; 150-leg gate |
| **NCAAB** | Listed but **excluded by rule** | Placed (709), ESPN summaries | Counterfactual drifts −1.8 to −2.9 pp in December (n.s.) | No live test. Keep the exclusion; refresh the counterfactual in shadow monthly |
| **MLB** | None in the collection (offseason). 2027: run line, totals, team totals; YES player floors only if `*PROT` appears | Model walk-forward buckets 2024–2026 | Model calibrated at 85–100%, but Kalshi YES player floors are blocked by rule; K floors were priced in by earlier briefs | On opening week 2027, snapshot the registry; if no MLB `*PROT`, route player floors to Dabble research only |

**Dabble (16 legs exactly).** The access map does not apply, because Dabble is not a Kalshi combo. The transfer lesson that does carry over is that class membership does not predict accuracy; the leg probability is the de-vigged price. For a 16-leg slip, the CLA-306 pick list filled 16 secure legs on 13 of 19 slates at 95.6% per leg. A 16-leg slip at 95.6% per leg is clean 48.7% of the time if legs are independent (0.956^16). Adding NHL, NCAAF and MLB game-level legs is the cheapest way to fill the list without same-game stacking.

**Pre-bet and post-mortem auditing.** Add three checks to the audit specification (spec only; no code change):
(1) the registry snapshot age, and BLOCK unknown series;
(2) `yes_ok`/`no_ok` per leg, including the pending owner decision on NO on `*PROT`;
(3) per-ticket `Σ fair_log_keep`-weighted spread cost, so a post-mortem can separate "lost to variance" from "paid too much half-spread."

---

## 9. Exploration log (Sora, 15% slot)

- The keep ratio explains why "more 97¢ legs" is a trap at big multipliers: a 2¢ half-spread on a 97¢ leg (mid 95¢) costs about 41% of that leg's fair log-multiple (keep 0.59), while the same spread on an 85¢ leg (mid 83¢) costs about 13% (keep 0.87). Testable: realised value per dollar on past tickets should fall with their share of 95¢+ legs, holding M fixed. Sent to Maya. Tickets through Dec 25 can test this without opening the holdout.
- NHL is the only core sport with zero YES player-prop access and no SOG series, yet its spread NO books are the tightest on the board. Hypothesis: NHL game lines are the cheapest multiplier in the collection per unit of risk. Test it on placed NHL spread-NO legs, keep vs realised hit (CLA-305/298 extracts).
- Dead end: hoping that eligibility class leaks accuracy (for example, that "YES-only" events are mispriced). Every test since CLA-171 says no, and this brief adds four sports. Closing the family.
- MLB 2027: whether Kalshi will list MLB `*PROT` decides whether the strong MLB pitcher-floor model is usable on Kalshi at all. The check costs one registry snapshot in March.

---

## 10. Files

`research/claude_architect/reports/CLA-542_scripts/`:
`sport_registry_20261226.jsonl`, `band_table.jsonl`, `allowed_blocked.jsonl`, `wf_sport_class_offset.jsonl`, `asof_unselected_bands.jsonl`, `secure_folds.jsonl`, `shadow_pool_legs_20261228.jsonl`, `combo_transfer_lint.py` (not executed), `README.md`.
