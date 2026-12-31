historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.

# CLA-836: Failure-Mode and Post-Mortem Review — Pass 3 Follow-Through on CLA-796 (Research Only)

**Task:** `daex247_01236_00-llmr-cla-836`. **Mode:** research, specification and prototype only. No bets, orders, RFQs, production edits, database access, port 8787, network calls, secrets, daemon restarts, or git push/PR were used. All historical dates were previously researched; this is not blind and no forward claim is made.

## 0. Verdict and missing reference inputs

**NO NOMINATION. None of the 42 new sport-specific variants (V4594-V4635) is promotable.**

The brief's named reference inputs are **not present** in this lane or in the bundle-only workspace:

| Reference input | Status |
|---|---|
| `research/claude_architect/reports/cla-796_implementation_prototype_findings.md` | **Missing** |
| `research/claude_handoff/real_tickets_export.csv` | **Missing** |
| `research/claude_handoff/real_ticket_legs_export.csv` | **Missing** |

`README.md` confirms the workspace is bundle-brief-only (`Only the markdown briefs under bundles/`). No settled ticket/leg postmortem JSONL/CSV export exists here, so no claim is made about actual placed tickets. This pass reasons from the verified local public Kalshi 85-95c pregame extract, its settled leg outcomes, and deterministic reconstructed 4-leg tickets and exact-16 slips. It extends available prior reports CLA-825 and CLA-822 with **new two-sided counterfactuals (missed legs and passed winners)** — removed winners/missed legs vs removed losers/prevented busts, plus kept winners/passed winners — and **paired ticket-level hit-rate comparisons**; it does not repeat their sharp-book, translator, same-game pair, or baseline slip panels.

**Accounting:** runtime scan of prior `variant_ledger.csv` files finds prior global cumulative index **4,593**; prior strict sport counts NBA 825, NFL 1,007, NHL 907, NCAAB 958, NCAAF 793, MLB 35. This pass adds **42 new variants** (7 per core sport), IDs **V4594-V4635**, and **126 ledger rows**. Cumulative sport counts become NBA 832, NFL 1,014, NHL 914, NCAAB 965, NCAAF 800, MLB 42. No sport is pooled in any feature, model, filter, ticket, slip, pair, calibration, or Brier score.

| Verdict | Variants | What it covers |
|---|---:|---|
| `UNTESTABLE (train sample below floor)` | 17 | Leg gates in NBA/NHL/MLB (zero train rows), NFL (thin 2-date train), NCAAB boosters (48 train legs), and the rest of the sparse cells. |
| `UNTESTABLE (train ticket sample below floor)` | 12 | All 4-leg and exact-16 slip/ticket gates: fewer than 100 train tickets/slips in every sport. |
| `diagnostic only` | 6 | One `>=92c` cross-game booster pair diagnostic per sport. |
| `KILL (fails train ticket counterfactual)` | 3 | NCAAB star-floor/clean-core V4615, NCAAB clean-core V4616, and NCAAB fresh/narrow V4617 all KILL because the paired 4-leg ticket hit-rate delta is 0 on train (and later splits). |
| `KILL (fails holdout calibration)` | 2 | NCAAF star-floor/clean-core V4622 and clean-core V4623: positive train/test, **zero holdout rows**. |
| `KILL (fails train calibration)` | 2 | NCAAF fresh/narrow V4624 (train t 1.21) and NCAAF `>=92c` booster V4625 (train t 1.46). |

### Key findings

1. **Leg filters can raise leg hit rate while doing nothing for reconstructed ticket hit rate.** NCAAB clean-core (`ask >= 90c`) raises leg hit rate **+4.30pp train / +2.23pp test / +1.63pp holdout** over the 85-95c pool, and NCAAB fresh/narrow (`ask>=90c, quote<=60m, width<=3c`) raises it **+5.86pp / +3.62pp / +1.48pp**. Both have positive train calibration but **zero paired 4-leg ticket wins gained and zero lost** because the top-mid 4-leg tickets already consist of legs that pass the filter; the filter only removes legs outside the selected ticket. Both are **KILL** (train ticket counterfactual delta 0; fresh/narrow also has test/holdout ROI negative and holdout calibration negative).
2. **The two-sided counterfactual exposes the cost: most removed legs were winners.** NCAAB clean-core removes **808 winners vs 161 losers** train, **3,053 vs 554** test, and **1,875 vs 293** holdout. Fresh/narrow removes **895 vs 184** train, **5,768 vs 882** test, **2,580 vs 359** holdout. The filter improves the retained leg hit rate, but it discards far more missed winners than prevented busts; it does not add ticket wins. This is a failure-mode insight, not a promoted rule.
3. **Protected Picks cannot be empirically certified from this extract.** Historical rows contain **0 `*PROT` suffixes** and max ask **0.95**, below the live 96c YES-player-prop floor. On NBA holdout player-YES rows, `>=93c` has 383 legs / hit **91.38%** vs 1,665 legs / **88.95%** below 93c (below93 removed 1,481 winners vs 184 losers). NFL test: `>=93c` 24 legs / **91.67%** vs 514 / **90.47%** below 93c (removed 465 winners vs 49 losers); NFL train has only 1 leg `>=93c`; NHL has only 1 player-YES row (holdout below93). `*PROT` and `>=96c` remain **payload guards only**, not backtested facts.
4. **Right-tail (`<90c`) legs are mostly winners by raw count, but not good enough after fee and not a ticket fix.** NCAAB `<90c` hit **83.38% train / 84.64% test / 86.49% holdout** on 969 / 3,607 / 2,168 legs; NCAAF **85.71% / 84.33%** on 189 / 4,672. Removing them improves clean-core leg hit rate but deletes 1,875-5,768 winning legs per NCAAB split and gives **0 paired ticket wins gained**; the earlier CLA-825 finding that NCAAB/NCAAF 85-90c right-tail proxies KILL remains intact.
5. **Stricter `>=92c` independent Total/Spread booster gate does not improve ticket hit rates.** Restricting to one lowest-ask booster per game-family gives NCAAB test **-11.11pp** and holdout **-15.79pp** on paired 4-leg tickets (test wins gained/lost **1/4**, holdout **0/3**), while train has only 48 legs (UNTESTABLE). NBA booster restriction gives test **-10.34pp** (3 gained / 6 lost) and holdout **-14.29pp** (2 gained / 4 lost). NHL booster holdout is **-7.69pp**. No booster gate is nominated.
6. **Dabble exact-16 clean/fresh slips remain noisy and under the train floor.** NCAAB exact-16 (`ask>=90c, quote<=120m, width<=3c, max2/game`) gives only **1 train slip** (0% hit vs 25.17% product-mid), **24 test slips** (41.67% vs 35.36%, calibration +6.31pp, t 0.61) and **17 holdout slips** (23.53% vs 37.57%, -14.04pp, t -1.33); NBA test 13 slips 30.77% vs 37.35%, holdout 9 slips 11.11% vs 38.92%; NHL test 3 slips 0% vs 25.10%; NCAAF train 5 slips 20% vs 32.80%, test 10 slips 50% vs 39.53%. Exact-16 stays hard; auto cash-out stays OFF; no slip rule is promoted.
7. **Clean-core ladder multiplier ceiling is mathematically below 100x.** With 35 legs and every leg priced `>=0.90`, the absolute maximum gross multiplier is `(1/0.90)^35 = 39.95x < 100x`. Observed clean-core maximum is **39.95x** in NCAAB/NBA/NCAAF (where 35 legs exist), NFL 12.01x, NHL 5.10x, MLB none; **0 of 282 sport-dates with candidates reach 100x** (NBA 55, NFL 38, NHL 51, NCAAB 81, NCAAF 57 dates `all`; some dates have candidates only outside train/test population). Combo multiplier efficiency cannot be fixed by filtering out right-tail legs; it needs genuinely calibrated lower-priced legs, which this 85-95c extract does not contain.
8. **Cross-game booster pairs at `>=92c` are still not positively dependent in test.** NCAAB test **3,008 pairs / 1,157 games / 27 dates**, joint misses 23 vs 24.48 expected, R **0.939** (SE 0.259), rho **-0.0101** (SE 0.0235), near independent; holdout **1,876 / 718 / 19**, joint 12 vs 12.63, R 0.950, rho +0.0051, near independent. NCAAF test 2,099 pairs, R 0.895, rho -0.0078, near independent. NHL test/holdout rho -0.069 / -0.152, negative/conservative. **NBA holdout** has R **2.368** (SE 1.308), rho +0.0936 (SE 0.0753) on 420 pairs / 144 games / 21 dates — flagged **POSITIVE BOOSTER DEPENDENCE REVIEW** at diagnostic level, small and not significant; do not claim independence there and do not add a p_leg uplift.
9. **Forward promotion bar remains t-stat >= 3.** Historical exploratory gate is train n>=100, games>=30, dates>=10, positive train calibration with clustered t>=1.645, positive test/holdout calibration, and for factors paired ticket delta >0. Nothing met it; no rule changes `p_leg`. A forward paper test requires new unsealed dates, settled-only grading, measured fills and Blaine's approval.

## 1. Data, checksum, strict sport isolation and audit

- **Local source:** `data/kalshi_legs/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz` in this worktree. Dataset not committed; no network or fallback used.
- **Full-file SHA-256 expected and observed:** `1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28` (verified before parsing).
- **Rows:** **50,022** raw / **50,022** retained. Excluded: non-core sport **0**, date after 2026-12-26 **0**, invalid outcome/parse **0**, non-pregame (`quote_minutes_before_start <= 0`) **0**, ask outside 0.85-0.95 **0**, duplicate `(sport, ticker, side)` **0**. Historical data has **0 `*PROT` suffixes**, max ask **0.95**, no row reaching the live 96c YES-prop floor.
- **Strict sport isolation:** each sport was loaded, verified, filtered, scored and compared with its own ticker prefix/token whitelist; no sport was pooled in features, filters, tickets, slips, pairs, calibration or Brier. MLB has zero rows (spec-only).

| Sport | Prefix | Retained | Train | Test | Holdout | Dates retained | Player rows |
|---|---|---:|---:|---:|---:|---|---:|
| NBA | `KXNBA` | 13,615 | 0 | 4,657 | 8,958 | 2026-10-21..2026-12-26 | 6,105 |
| NFL | `KXNFL` | 5,910 | 402 | 5,005 | 503 | 2026-09-27..2026-12-26 | 5,407 |
| NHL | `KXNHL` | 2,203 | 0 | 702 | 1,501 | 2026-10-21..2026-12-26 | 1,059 |
| NCAAB | `KXNCAAMB` | 17,478 | 2,004 | 9,644 | 5,830 | 2025-11-03..2026-12-23 | 0 |
| NCAAF | `KXNCAAF` | 10,816 | 523 | 10,293 | 0 | 2026-08-27..2026-11-28 | 0 |
| MLB | `KXMLB` | 0 | 0 | 0 | 0 | none | 0 |

- **Ticker verification:** every retained ticker matched its sport prefix and allowed token; mismatches **0** everywhere. Tokens: NBA GAME 6 / SPREAD 3,340 / TOTAL 4,164 / REB 1,769 / 3PT 1,593 / PTS 1,530 / AST 1,213; NFL GAME 5 / PASSYDS 391 / REC 1,642 / RECYDS 2,260 / RSHYDS 1,114 / SPREAD 295 / TOTAL 203; NHL PTS 1,059 / SPREAD 320 / TOTAL 824; NCAAB GAME 2,194 / SPREAD 5,466 / TOTAL 9,818; NCAAF GAME 433 / SPREAD 6,030 / TOTAL 4,353.
- **Splits:** train `<= 2026-09-30`; test `2026-10-01..2026-11-30`; holdout `2026-12-01..2026-12-26`. All comparisons use splits separately; no training selection uses test/holdout.
- **Price/outcome conventions:** entry is ask; taker fee per contract `0.07*P*(1-P)` with P in dollars; `profit = outcome_hit - ask - fee`; ROI denominator is total cost; `mid=(bid+ask)/2`; calibration is `mean(hit - mid)`; Brier is `mean((mid - hit)^2)`; SE is the larger finite game/date clustered SE. For reconstructed multi-game tickets, date clustering is the valid coarser cluster; game clustering is not separately identified because one ticket spans four games.
- **Missing live fields:** `live_phase`, `commence_utc`, `book_read_timestamp`, `sharp_book_quote`, `steam_60m_delta`, `injury_snapshot`, `rfq_fill_fair`, `actual_ticket_payout` are absent. No claim is made about real fills, live ticket payout, cash-out values or sharp-book gates.

## 2. What pass 3 adds and exact definitions

| Concept | Exact definition in this pass |
|---|---|
| **Base leg pool** | All retained rows in one sport (85-95c pregame); no pooling across sports. |
| **Protected-star + clean-core gate** | Reject player-NO rows; keep player-YES only if `ask >= 0.93`; keep non-player legs only if `ask >= 0.90`. `*PROT`/96c are separate payload checks (historically absent). |
| **Clean-core right-tail exit** | Keep only `ask >= 0.90` (removes the 85-90c right-tail proxy). |
| **Fresh/narrow audit gate** | Keep only `ask >= 0.90`, `quote_minutes_before_start <= 60`, and `ask - bid <= 0.03` (3c). |
| **Independent extreme-tail booster gate** | Keep `leg_type in (game_total, game_team)` and `stat_family in (Total, Spread)` with `ask >= 0.92`, then keep the lowest-ask leg per `(date, game, stat_family)` (one Total and one Spread per game). |
| **Reconstructed 4-leg ticket** | Deterministic single ticket per date: dedupe exposure, sort by highest `mid` (tie lower ask/ticker/side), take top 4 with **max 1 leg/game**, one player per player; ticket wins iff all 4 hit; predicted probability is product of mids. |
| **Exact-16 Dabble slip** | Exactly 16 legs per date from `ask>=0.90`, `quote<=120m`, `width<=3c`, no player NO, **max 2 legs/game**, one per player, one game Total/Spread market per game. No 15- or 17-leg padding. |
| **`>=92c` booster pair** | Deterministic same-date cross-game one-to-one pairing of primary boosters (dedupe by game/family/side, lowest ask) at `ask>=0.92`; R = observed joint misses / independent expected misses; rho = residual correlation. |
| **Clean-core ladder ceiling** | Per date, only player-YES or game Total/Spread legs with `ask>=0.90`; max 35 legs, max 3/game, one player leg/player, one Total and one Spread/game; greedy lowest ask maximizes gross multiple. No sub-90 right-tail legs allowed. |
| **Two-sided counterfactual leg fields** | `kept_winners`, `kept_losers`, `removed_winners` (missed winners / false negatives), `removed_losers` (prevented busts), plus base vs gated hit rate, calibration, Brier, ROI delta. |
| **Two-sided ticket counterfactual** | On dates where both base and gated 4-leg tickets exist, compare all-hit rates and count `ticket_wins_gained` / `ticket_wins_lost`. No result is inferred from unpaired dates. |

### 2.1 Pseudocode / prototype Python

The executable prototype is in `analyze.py`: `build_ticket`, `build_dabble16`, `paired_ticket_counterfactual`, `independent_boosters`, `cross_game_booster_pairs`, `max_mult_clean_for_date`, `guard_pre_bet`, and `grade_postmortem`.

```python
# Two-sided leg gate + paired ticket counterfactual (one sport at a time)
def evaluate_gate(sport_rows, gate):
    gated = [r for r in sport_rows if gate(r)]
    leg_cf = compare_kept_vs_base(sport_rows, gated)  # winners/losers on both sides
    base_tickets = {date: build_ticket(rows) for date, rows in by_date(sport_rows)}
    gate_tickets = {date: build_ticket(rows) for date, rows in by_date(gated)}
    paired = sorted(set(base_tickets) & set(gate_tickets))
    gains = sum(not base_tickets[d].won and gate_tickets[d].won for d in paired)
    losses = sum(base_tickets[d].won and not gate_tickets[d].won for d in paired)
    return leg_cf, (len(paired), gains, losses,
                    100.0 * (gains - losses) / len(paired) if paired else None)

def build_ticket(rows, size=4, max_per_game=1):
    pool = dedupe_best_mid_per_exposure(rows)
    pool.sort(key=lambda r: (-r["mid"], r["ask"], r["ticker"], r["side"]))
    chosen, games, players = [], Counter(), set()
    for r in pool:
        if len(chosen) == size: break
        if max_per_game and games[r["game"]] >= max_per_game: continue
        if r["player"] and r["player"] in players: continue
        chosen.append(r); games[r["game"]] += 1
        if r["player"]: players.add(r["player"])
    if len(chosen) != size: return None
    return {"won": int(all(r["hit"] for r in chosen)),
            "predicted": prod(r["mid"] for r in chosen), "legs": chosen}
```

### 2.2 Shadow-output schema

`SHADOW_SCHEMA_FIELDS` in `analyze.py` defines the mandatory shadow row. Until Blaine approves promotion, every row has `action="log_only"` and `shadow_stake_usd=0.0`; stakes in live examples are plain positive USD with at most two decimals (illustrative `$5.00` stake for a ticket/slip; caps remain Kalshi `$50/player, $100/game, $250/slate` and Dabble `$25/player, $50/game, $100/slate`).

```json
{
  "schema_version": "cla836.postmortem.v1",
  "as_of_utc": 1798567200,
  "run_id": "string",
  "slate_date": "YYYY-MM-DD",
  "sport": "NBA|NFL|NHL|NCAAB|NCAAF|MLB",
  "platform": "kalshi|dabble",
  "ticket_id": "string",
  "stake_usd": 5.0,
  "protected_picks_enabled": true,
  "auto_cashout_off": true,
  "target_mult": 100,
  "legs": [
    {"ticker": "KX...", "side": "yes", "leg_type": "player_yes",
     "stat_family": "PTS", "game": "g", "player": "P1",
     "bid": 0.94, "ask": 0.95, "mid": 0.945, "width": 0.01,
     "quote_minutes_before_start": 30.0, "is_player_prop": true,
     "product_code": "KX...-*PROT", "p_leg": 0.945,
     "outcome_hit": null, "vetoes": []}
  ],
  "pair_classes": {"same_team_diff_player": 0, "same_player_nested": 0,
                   "game_total_spread_same": 0, "cross_game_booster_pairs": 0},
  "vetoes": [],
  "exposure_checks": {"player_cap_usd": 50.0, "game_cap_usd": 100.0,
                      "slate_cap_usd": 250.0, "rung_changed": false,
                      "do_not_drop_rung": true},
  "ticket_counterfactual": {"paired_ticket_dates": null,
                            "ticket_hit_delta_pp": null,
                            "ticket_wins_gained": 0, "ticket_wins_lost": 0},
  "postmortem": {"settled_only": true, "hit": null, "hit_minus_mid": null,
                 "brier_mid": null, "cluster_se_game": null,
                 "cluster_se_date": null, "clustered_t": null,
                 "missed_legs": null, "passed_winners": null},
  "action": "log_only",
  "shadow_stake_usd": 0.0
}
```

### 2.3 Pre-bet and post-mortem prototype checks

- **Pre-bet (`guard_pre_bet`):** core-6 single sport; `protected_picks_enabled == true` on every Kalshi parlay; `auto_cashout_off == true`; finite positive USD stake with <=2 decimals; Kalshi 1-35 legs or Dabble exactly 16; every YES player prop has exact `*PROT` suffix and `ask >= 0.96`; no live player NO ceiling; duplicate player veto; width <=8c; max 3 legs/game. It returns sorted veto codes and never places an order. Tests cover missing `*PROT`, 95c YES prop, player NO, NaN stake, auto-cashout false, and 15-leg Dabble.
- **Post-mortem (`grade_postmortem`):** grades only `outcome_hit in (0,1)`; computes `brier_mid=(mid-outcome)^2` and `calibration=outcome-mid`; ignores any cash-out field. Unsettled rows return `SETTLED_OUTCOME_REQUIRED`. A two-sided review must record both `removed_winners`/missed winners and `removed_losers`/passed losers, not only the selected side.
- **Future ticket export ingestion (not available here):** when `real_tickets_export.csv`/`real_ticket_legs_export.csv` exist, the same postmortem must be run per sport × archetype × price band × split, with settled-only grading, exact-16/caps audit, and no pooling. This report does not invent those files.

## 3. Results

### 3.1 Leg-gate two-sided counterfactuals (24 variants)

Cells show `posted / hit% / calibration pp / ROI after ask+fee% / clustered t_cal`; `—` means no rows. `removed W/L` = removed winners (missed winners) vs removed losers (prevented busts). All 24 leg-gate variants have their full rows in `variant_ledger.csv`; below are all splits.

| Variant (sport / rule) | Train | Test | Holdout | Train removed W/L | Verdict |
|---|---|---|---|---|---|
| V4594 NBA star-floor93 + game>=90 | 0 | 2,973 / 90.649 / -1.030 / -2.707 / -1.270 | 2,232 / 91.488 / -0.737 / -2.201 / -0.664 | 0/0 | UNTESTABLE |
| V4595 NBA clean-core>=90 | 0 | 2,973 / 90.649 / -1.030 / -2.707 / -1.270 | 5,141 / 91.364 / -0.092 / -1.760 / -0.146 | 0/0 | UNTESTABLE |
| V4596 NBA fresh60/narrow3>=90 | 0 | 11 / 100.000 / +7.909 / +6.809 / — | 4,126 / 91.226 / -0.376 / -1.833 / -0.558 | 0/0 | UNTESTABLE |
| V4597 NBA booster>=92 one/family | 0 | 496 / 90.524 / -0.890 / -2.496 / -0.653 | 289 / 89.965 / -1.550 / -3.094 / -0.813 | 0/0 | UNTESTABLE |
| V4601 NFL star-floor93 + game>=90 | 1 / 100 / +10.000 / +7.003 / — | 24 / 91.667 / -1.688 / -2.930 / -0.276 | 299 / 93.646 / +1.527 / +0.560 / +0.787 | 0/0 | UNTESTABLE |
| V4602 NFL clean-core>=90 | 264 / 92.424 / +0.335 / -1.060 / 0.208 | 3,113 / 92.098 / +0.165 / -1.178 / 0.213 | 299 / 93.646 / +1.527 / +0.560 / 0.787 | 122/16 | UNTESTABLE (train games/dates) |
| V4603 NFL fresh60/narrow3>=90 | 249 / 92.370 / +0.241 / -1.080 / 0.153 | 3,044 / 92.050 / +0.110 / -1.216 / 0.141 | 266 / 92.857 / +0.788 / -0.235 / 0.367 | 136/17 | UNTESTABLE (train games/dates) |
| V4604 NFL booster>=92 one/family | 0 | 0 | 77 / 93.506 / +1.507 / +0.528 / 0.549 | 0/0 | UNTESTABLE |
| V4608 NHL star-floor93 + game>=90 | 0 | 319 / 91.849 / +0.420 / -0.882 / 0.272 | 204 / 89.706 / -1.765 / -3.083 / -0.812 | 0/0 | UNTESTABLE |
| V4609 NHL clean-core>=90 | 0 | 319 / 91.849 / +0.420 / -0.882 / 0.272 | 799 / 90.738 / -0.576 / -2.149 / -0.466 | 0/0 | UNTESTABLE |
| V4610 NHL fresh60/narrow3>=90 | 0 | 1 / 100 / +7.000 / +5.938 / — | 720 / 90.833 / -0.516 / -1.988 / -0.405 | 0/0 | UNTESTABLE |
| V4611 NHL booster>=92 one/family | 0 | 211 / 92.891 / +0.656 / -0.613 / 0.371 | 123 / 89.431 / -3.085 / -4.400 / -1.108 | 0/0 | UNTESTABLE |
| V4615 NCAAB star-floor93 + game>=90 | 1,035 / 92.270 / +1.792 / -0.826 / 1.730 | 6,037 / 90.591 / +0.507 / -2.828 / 0.994 | 3,662 / 90.879 / -0.255 / -2.414 / -0.438 | 808/161 | KILL (train ticket delta 0) |
| V4616 NCAAB clean-core>=90 | 1,035 / 92.270 / +1.792 / -0.826 / 1.730 | 6,037 / 90.591 / +0.507 / -2.828 / 0.994 | 3,662 / 90.879 / -0.255 / -2.414 / -0.438 | 808/161 | KILL (train ticket delta 0) |
| V4617 NCAAB fresh60/narrow3>=90 | 925 / 93.838 / +1.814 / +0.804 / 1.672 | 2,994 / 91.984 / +0.492 / -1.137 / 0.801 | 2,891 / 90.730 / -0.922 / -2.534 / -1.417 | 895/184 | KILL (train ticket delta 0) |
| V4618 NCAAB booster>=92 one/family | 48 / 79.167 / +3.469 / -15.730 / 0.604 | 2,063 / 90.693 / -0.181 / -3.053 / -0.241 | 1,328 / 91.943 / +0.460 / -1.638 / 0.479 | 1,725/231 | UNTESTABLE (48 train legs) |
| V4622 NCAAF star-floor93 + game>=90 | 334 / 92.216 / +3.714 / -0.510 / 2.783 | 5,621 / 89.735 / +0.183 / -3.503 / 0.316 | 0 | 162/27 | KILL (fails holdout: empty) |
| V4623 NCAAF clean-core>=90 | 334 / 92.216 / +3.714 / -0.510 / 2.783 | 5,621 / 89.735 / +0.183 / -3.503 / 0.316 | 0 | 162/27 | KILL (fails holdout: empty) |
| V4624 NCAAF fresh60/narrow3>=90 | 263 / 93.536 / +1.945 / +0.868 / 1.212 | 3,745 / 91.215 / -0.437 / -1.723 / -0.588 | 0 | 224/36 | KILL (fails train t 1.645) |
| V4625 NCAAF booster>=92 one/family | 139 / 92.086 / +3.338 / -1.457 / 1.462 | 1,731 / 89.659 / +0.166 / -3.886 / 0.232 | 0 | 342/42 | KILL (fails train t 1.645) |
| V4629-V4632 MLB four leg gates | 0 | 0 | 0 | 0/0 | UNTESTABLE (zero rows) |

**Ticket-level counterfactual consequence:** for NCAAB clean-core and star-floor, paired 4-leg ticket hit rates are identical base vs gated on **62 train / 27 test / 19 holdout** paired dates (79.03% / 81.48% / 78.95%, delta **0.00pp**, 0 wins gained / 0 lost). For NCAAB fresh/narrow they are identical on **55 train / 27 test / 17 holdout** paired dates (80.00% / 81.48% / 88.24%, delta **0.00pp**, 0/0). For NCAAB booster restriction, paired test tickets fall **81.48% -> 70.37% (-11.11pp, 1 gained / 4 lost)** and holdout **78.95% -> 63.16% (-15.79pp, 0 gained / 3 lost)**. NBA booster restriction falls test **65.52% -> 55.17% (-10.34pp, 3/6)** and holdout **85.71% -> 71.43% (-14.29pp, 2/4)**; NBA star-floor holdout falls **85.71% -> 78.57% (-7.14pp, 1/2)**; NHL booster holdout falls **61.54% -> 53.85% (-7.69pp)**. **No tested leg gate produced a positive paired ticket hit-rate delta in any populated split.**

### 3.2 Reconstructed 4-leg and exact-16 slip variants (12 variants)

| Variant | Train tickets / hit% / product-mid% / calibration pp / Brier | Test | Holdout | Verdict |
|---|---|---|---|---|
| V4598 NBA 4-leg clean>=90 | 0 | 29 / 65.517 / 79.300 / -13.783 / 0.2443 | 14 / 85.714 / 79.420 / +6.295 / 0.1256 | UNTESTABLE (<100 train tickets) |
| V4599 NBA Dabble16 clean/fresh | 0 | 13 / 30.769 / 37.347 / -6.578 / 0.2158 | 9 / 11.111 / 38.921 / -27.810 / 0.1734 | UNTESTABLE |
| V4605 NFL 4-leg clean>=90 | 1 / 100 / 79.749 / +20.251 / 0.0410 | 9 / 77.778 / 79.656 / -1.878 / 0.1736 | 2 / 50.000 / 79.749 / -29.749 / 0.3385 | UNTESTABLE |
| V4606 NFL Dabble16 clean/fresh | 0 | 0 | 2 / 50.000 / 38.974 / +11.027 / 0.2663 | UNTESTABLE |
| V4612 NHL 4-leg clean>=90 | 0 | 23 / 69.565 / 74.158 / -4.592 / 0.2166 | 17 / 70.588 / 77.042 / -6.454 / 0.2172 | UNTESTABLE |
| V4613 NHL Dabble16 clean/fresh | 0 | 3 / 0.000 / 25.104 / -25.104 / 0.0631 | 1 / 0.000 / 25.170 / -25.170 / 0.0634 | UNTESTABLE |
| V4619 NCAAB 4-leg clean>=90 | 62 / 79.032 / 73.497 / +5.535 / 0.1713 (t 1.05) | 27 / 81.482 / 78.728 / +2.753 / 0.1519 | 19 / 78.947 / 78.949 / -0.001 / 0.1562 | UNTESTABLE (<100 train tickets) |
| V4620 NCAAB Dabble16 clean/fresh | 1 / 0.000 / 25.167 / -25.167 / 0.0633 | 24 / 41.667 / 35.361 / +6.306 / 0.2512 (t 0.61) | 17 / 23.529 / 37.570 / -14.041 / 0.1994 | UNTESTABLE |
| V4626 NCAAF 4-leg clean>=90 | 8 / 62.500 / 77.030 / -14.530 / 0.2586 | 18 / 77.778 / 78.934 / -1.157 / 0.1749 | 0 | UNTESTABLE |
| V4627 NCAAF Dabble16 clean/fresh | 5 / 20.000 / 32.802 / -12.802 / 0.1737 | 10 / 50.000 / 39.534 / +10.466 / 0.2588 | 0 | UNTESTABLE |
| V4633-V4634 MLB 4-leg & Dabble16 | 0 | 0 | 0 | UNTESTABLE |

Exact-16 slips are always exactly 16 legs and respect max 2/game, one player, one game market; no weaker 15-leg or duplicated leg is used to fill a spot. Overlapping slips/dates are not independent live entries; these are reconstructed proxies, not actual Dabble tickets. NCAAB slip signs flip from +6.31pp test to -14.04pp holdout and NBA from -6.58pp to -27.81pp, consistent with CLA-825/822: product-of-mid is not a reliable 16-leg accuracy guarantee.

### 3.3 Cross-game booster pair diagnostics at `>=92c` (6 variants, diagnostic only)

| Sport / split | Pairs / games / dates | Joint / expected misses | R (SE) | rho (SE) | Label |
|---|---:|---:|---:|---:|---|
| NBA test | 727 / 247 / 32 | 6 / 5.19 | 1.156 (0.499) | -0.0070 (0.0374) | CROSS-GAME BOOSTER NEAR INDEPENDENT |
| NBA holdout | 420 / 144 / 21 | 7 / 2.96 | 2.368 (1.308) | +0.0936 (0.0753) | POSITIVE BOOSTER DEPENDENCE REVIEW |
| NFL holdout | 88 / 32 / 5 | 0 / 0.54 | 0.000 (0.000) | -0.0682 (0.0353) | UNTESTABLE (pairs<100) |
| NHL test | 210 / 187 / 30 | 0 / 1.27 | 0.000 (0.000) | -0.0695 (0.0362) | NEGATIVE CORRELATION (CONSERVATIVE) |
| NHL holdout | 123 / 111 / 19 | 0 / 0.68 | 0.000 (0.000) | -0.1523 (0.0463) | NEGATIVE CORRELATION (CONSERVATIVE) |
| NCAAB train | 33 / 32 / 10 | 0 / 1.99 | 0.000 (0.000) | -0.2673 (0.2010) | UNTESTABLE (pairs<100) |
| NCAAB test | 3,008 / 1,157 / 27 | 23 / 24.48 | 0.939 (0.259) | -0.0101 (0.0235) | CROSS-GAME BOOSTER NEAR INDEPENDENT |
| NCAAB holdout | 1,876 / 718 / 19 | 12 / 12.63 | 0.950 (0.218) | +0.0051 (0.0196) | CROSS-GAME BOOSTER NEAR INDEPENDENT |
| NCAAF train | 141 / 127 / 11 | 2 / 3.83 | 0.523 (0.173) | -0.0190 (0.0379) | INCONCLUSIVE |
| NCAAF test | 2,099 / 922 / 37 | 21 / 23.45 | 0.895 (0.244) | -0.0078 (0.0241) | CROSS-GAME BOOSTER NEAR INDEPENDENT |
| MLB / NBA/NFL/NHL/NCAAF other cells | 0 | 0 | — | — | UNTESTABLE |

Reading: test evidence does not show harmful positive clustering for NCAAB/NCAAF/NHL; NBA holdout is a **review flag** (R>1.25, positive rho, but t≈1.24 and small 21-date sample). Keep cross-game boosters as the default; do not claim an independence uplift or multiply `p_leg`; no same-game Total+Spread expansion is justified.

### 3.4 Protected-star floor and right-tail two-sided audit

| Segment | Legs | Winners | Losers | Hit rate | Interpretation |
|---|---:|---:|---:|---:|---|
| NBA holdout player-YES `<93c` | 1,665 | 1,481 | 184 | 88.95% | Removed by 93c floor; 1,481 missed winners vs 184 prevented busts |
| NBA holdout player-YES `>=93c` | 383 | 350 | 33 | 91.38% | Higher raw hit rate, but no train/test player-YES rows for validation |
| NFL train player-YES `<93c` | 32 | 28 | 4 | 87.50% | Only 1 leg `>=93c` (1/1) |
| NFL test player-YES `<93c` | 514 | 465 | 49 | 90.47% | 465 missed winners vs 49 prevented busts |
| NFL test player-YES `>=93c` | 24 | 22 | 2 | 91.67% | Small; no holdout player-YES rows |
| NCAAB train `<90c` | 969 | 808 | 161 | 83.38% | Right-tail proxy removed by clean-core; 808 missed winners vs 161 busts |
| NCAAB test `<90c` | 3,607 | 3,053 | 554 | 84.64% | 3,053 missed winners vs 554 busts |
| NCAAB holdout `<90c` | 2,168 | 1,875 | 293 | 86.49% | 1,875 missed winners vs 293 busts |
| NCAAF train `<90c` | 189 | 162 | 27 | 85.71% | Clean-core raises leg hit rate but KILLs on empty holdout |
| NCAAF test `<90c` | 4,672 | 3,940 | 732 | 84.33% | 3,940 missed winners vs 732 busts |
| NBA test / holdout `<90c` | 1,684 / 3,817 | 1,437 / 3,313 | 247 / 504 | 85.33% / 86.80% | Same pattern |
| NHL test / holdout `<90c` | 383 / 702 | 340 / 608 | 43 / 94 | 88.77% / 86.61% | Same pattern |

`*PROT` suffix rows = **0** in every sport/split; max ask = **0.95**. Protected Picks enabled, `*PROT`, >=96c YES-prop floor, and no-player-NO-ceilings are enforced in the prototype guard as payload/audit requirements, not established historical edge.

### 3.5 Clean-core combo multiplier efficiency

| Sport | Dates with candidates (all / train / test / holdout) | Median legs (all) | Median max mult (all) | Max max mult (all) | Dates reaching 100x | Median product-mid |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 55 / 0 / 33 / 22 | 15 | 4.804 | **39.95x** | 0 / 55 | 0.1894 |
| NFL | 38 / 1 / 25 / 12 | 3 | 1.327 | 12.014x | 0 / 38 | 0.7351 |
| NHL | 51 / 0 / 32 / 19 | 7 | 1.833 | 5.102x | 0 / 51 | 0.5163 |
| NCAAB | 81 / 34 / 28 / 19 | 30 | 15.053 | **39.95x** | 0 / 81 | 0.0300 |
| NCAAF | 57 / 14 / 43 / 0 | 6 | 1.763 | **39.95x** | 0 / 57 | 0.5402 |
| MLB | 0 | — | — | — | 0 | — |

The theoretical 35-leg maximum at `ask=0.90` is **39.95x**, well short of 100x; observed NCAAB median max is 36.17x test / 30.32x holdout with median product-mid only 0.0157 / 0.0201. At a plain `$5.00` stake, even the 39.95x gross ceiling returns `$199.75` gross (before fees), not the `$500.00` needed for 100x; and product-mid near 1.6-2.0% shows the hit probability is tiny. Removing right-tail legs to raise hit rate makes 100x mathematically impossible under the 35-leg cap; adding back uncalibrated 85-90c legs produces the earlier CLA-825 KILL/noise. Keep `LADDER_INFEASIBLE` and never drop a protected star to a tighter rung to force a multiplier.

### 3.6 Comparison with prior findings and what changes

- **Agrees with CLA-825:** 85-90c right-tail proxies fail training in NCAAB/NCAAF; high-price depth has no stable edge after fees; Dabble exact-16 and booster sleeves are noisy; cross-game boosters show no harmful positive clustering in test; ladder 100x is infeasible on 85-95c legs.
- **Adds:** two-sided missed-winner vs prevented-loser accounting; paired 4-leg ticket hit counterfactual; protected-star mixed floor gate; fresh<=60m/narrow<=3c audit gate; stricter >=92c booster gate and pair test; clean-core ladder ceiling; executable pre-bet/postmortem guard and schema; NBA holdout positive booster-dependence review flag.
- **Remains unverified:** actual settled-ticket exports and CLA-796 report are missing; no real Kalshi entries/exits, RFQ fills, payout multipliers, cash-out values, live phase, commence times, sharp quotes, steam, injury snapshots or `*PROT` historical rows. No live deployment is authorized.

## 4. Promotion criteria, shadow plan and next steps

**Standing forward promotion bar: t-stat >= 3.** A historical KILL/NOMINATE gate is not approval; every result remains research until forward shadow data exists.

| Area | Forward shadow requirement | Kill / hold |
|---|---|---|
| Protected star floor (`player_yes YES >=93c`, `*PROT`, live >=96c) | Per sport separately: >=300 settled forward player-YES legs across >=30 dates, calibration vs mid positive with clustered **t>=3**, Brier no worse than mid, `*PROT`/96c/guard audit 100% clean | Kill if t<0 or calibration flips in two consecutive 4-week windows; never waive *PROT/96c |
| Right-tail exit / clean-core gate | Forward >=300 settled legs per sport and paired 4-leg ticket shadow >=100 tickets / >=30 dates; require **positive paired ticket hit-rate delta** and no ROI reversal after ask+fee | Kill if paired ticket delta <=0 or Brier worse; do not remove winners merely to raise leg hit rate |
| Extreme-tail boosters `>=92c` independent | Separate Total and Spread shadow; >=100 cross-game pairs / >=20 games / >=10 dates, rho CI includes 0 and R 0.80-1.25 | Flag positive-dependence review if R>1.25 and rho t>=1.645; never add p_leg uplift |
| Fresh/narrow pre-bet audit (`quote<=60m`, `width<=3c`) | Shadow every leg including vetoed; compare gated vs base ticket wins gained/lost; promote only if paired ticket delta and net ROI both positive at **t>=3** | Keep as requote/execution telemetry unless forward evidence clears; never alter p_leg for width/age |
| Dabble exact-16 clean/fresh | Per sport: >=100 forward slips across >=30 dates, all-hit calibration positive **t>=3**, Brier no worse than product-mid, exact-16/max2/player/market caps audit clean; NCAAB remains research-only | Kill if t<0 at n>=100 or two consecutive 4-week-negative windows; never pad 15 or drop a rung; auto cash-out OFF |
| Clean-core ladder 100x | Do not request 100x unless new calibrated sub-90c legs exist and forward shadow shows >=100 pairs/20 games/10 dates without positive clustering; keep `LADDER_INFEASIBLE` for 39.95x ceiling | Do not relax protected star floor or drop to tighter rung; no live order without Blaine approval |
| Post-mortem audit | Every settled slip logs removed winners/losers, ticket wins gained/lost, calibration, Brier, game/date clustered SE, exact-16/caps, cap substitutions and `rung_changed=false` | Never use cash-out fields, never pool sports, never treat overlapping slips as independent |

**Immediate implementable fixes that survive review:** keep Protected Picks enabled on every Kalshi parlay; enforce `*PROT` + >=96c on every YES player prop; keep Dabble exactly 16 with no padding; keep auto cash-out OFF; stake in plain USD; write both `missed_legs`/removed winners and `passed_winners`/kept winners in postmortem; compute paired ticket counterfactuals before claiming a leg filter improves ticket hit rates; return `LADDER_INFEASIBLE` when the clean-core ceiling is short. **No change to production models or live p_leg is recommended.**

## 5. Verified vs hypothesized / limits

**Verified on local data (synthetic historical research):** SHA-256 and strict sport-isolation counts (50,022 retained, non-core 0, mismatch 0); split boundaries/max-date cap; fee/Brier/calibration/ROI and game/date clustered SE; 42 new variants V4594-V4635 and 126 ledger rows; two-sided leg and paired-ticket counterfactuals including removed winners/losers and ticket wins gained/lost; protected-star floor audit; right-tail audit; exact-16 clean/fresh slip proxies; `>=92c` booster pair diagnostics; clean-core ladder ceiling; pre-bet guard and settled-only postmortem grader; missing reference-input flags.

**Hypothesized / limits:** CLA-796 report and both real ticket/leg export CSVs are absent, so this pass cannot inspect actual settled tickets or reproduce CLA-796's exact postmortem. All data is 85-95c pregame Kalshi only; no actual parlays/Dabble slips, order book, fill/fair, payout, cash-out, live state, commence times, sharp quotes, steam, injury or *PROT suffix exist. NBA/NHL have zero train rows; NFL train has only 402 rows over 2 dates; NCAAF has no December holdout and no player props; NCAAB/NCAAF have zero player rows; MLB has zero rows. Ticket/slip reconstructions choose deterministic top-mid legs and are not actual placed tickets; overlapping slips/dates are not independent. Protected-star floor breaks are proxies using 85-95c asks, not live 96c+ `*PROT` props. Ladder ceiling is best-price arithmetic without liquidity/fee/fill modeling. All historical dates were already researched, so results are not blind and no forward result is claimed. Nothing here is live approval; Blaine's explicit approval is required for any production change or forward allocation.
