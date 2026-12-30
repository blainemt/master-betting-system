historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.

# daexretry1_00-cla-824 — CLA-824 leg-selection rules: pass 3 walk-forward calibration, compliance-first ladders and Dabble16

## 1. Verdict and scope

**NO NOMINATION — 20 `KILLED_TEST_NONPOSITIVE`, 15 `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT`, 0 nominated.** This pass follows CLA-775 (live/sharp integration pass 3) and extends the immediately prior CLA-823 retry study with **new chronological walk-forward calibration tests, 35 new predeclared variants (7 per present sport), compliance-first ladder supply and p_walk-ranked exact-16 Dabble slips**. No bets, orders, RFQs, production edits, daemon actions, credentials, protected databases, branch changes or git commits were made. The named CLA-775 derived ticket exports and report markdown are absent locally, so the embedded CLA-775 report is the prior-input evidence and no actual ticket, `*PROT` marker, injury/news stamp, sharp-book poll or RFQ quote can be reread.

- **Source used:** full public local dataset `data/kalshi_legs/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz`; **full-file SHA-256 `1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28` verified** before any feature. Fallback not used; network retrieval not used.
- **Derived-input audit:** `research/claude_architect/reports/cla-775_live_and_sharp_market_integration_follow_through_on_report_c.md`, `research/claude_handoff/real_tickets_export.csv` and `research/claude_handoff/real_ticket_legs_export.csv` are **absent locally** (`exists=false`, `used=false`). No SQLite/protected database, `-wal`/`-shm`, recorder, port 8787, credentials, live model or production file was touched.
- **Strict sport isolation:** after checksum verification, rows were partitioned by `sport`; each present sport was parsed, split, calibrated, variant-tested, Dabble-selected and ladder-supply-tested independently. No feature, fitted parameter, calibration state, ranking or backtest pools sports. **50,022 source rows: NBA 13,615 / NCAAB 17,478 / NCAAF 10,816 / NFL 5,910 / NHL 2,203; MLB absent; excluded 0 non-core/other-sport rows and 0 non-core rows beyond the core-six partition; 39,206 rows are excluded from any one sport's isolated analysis.**
- **Ticker validation:** per-sport regex `^KX(SPORT)(GAME|SPREAD|TOTAL|PASSYDS|REC|RSHYDS|PTS|3PT|AST|REB)-`; NBA/NHL/NCAAB/NCAAF all valid, 0 mismatches/discards; **NFL 5,910 raw → 3,650 valid after 2,260 `KXNFLRECYDS-*` mismatches discarded**; MLB absent. Mismatched rows never enter any feature/statistic/model/test.
- **Splits:** train `<=2026-09-30`; test `2026-10-01..2026-11-30`; historical holdout `2026-12-01..2026-12-26`. Entry=ask; fee per contract `0.07*P*(1-P)` with P=ask dollars, **NOT ×100**; profit=`outcome_hit-ask-fee`; stakes in plain dollars.
- **Per-sport rows/splits:** NBA 13,615 (train 0 / test 4,657 / holdout 8,958; player rows holdout-only 6,105; YES props holdout 2,048); NFL 3,650 (234 / 2,913 / 503; player rows 3,147, YES props 438); NHL 2,203 (0 / 702 / 1,501; player rows 1,059 all holdout; YES prop 1); NCAAB 17,478 (2,004 / 9,644 / 5,830; 0 player props); NCAAF 10,816 (523 / 10,293 / 0; 0 player props, no holdout).
- **Duplicate exposure (full sports):** NBA 13,615 rows / 393 games / 55 dates, 393 multi-leg, max 95/game, 100% multi-leg rows, 393 both-sides, 0 duplicate tickers; NFL 3,650 / 110 / 41, 108 multi, max 61, 99.95%, 108 both, 0 dup; NHL 2,203 / 373 / 51, 373 multi, max 19, 100%, 365 both, 0 dup; NCAAB 17,478 / 3,012 / 179, 2,720 multi, max 17, 98.33%, 2,685 both, 7 dup; NCAAF 10,816 / 1,306 / 58, 1,081 multi, max 18, 97.92%, 988 both, 9 dup.

## 2. What pass 3 adds beyond CLA-823 (new data/tests, no repeat)

CLA-823 tested seven quote-only proxy rules per sport (35 variants) with raw ask thresholds, top-ask Dabble selection and unit-only ladder supply; it fitted no probability model. This pass does **not** repeat those five proxy rules or its top-ask selector. It adds:

1. **Chronological walk-forward calibration state per sport** (strictly prior-date state; no same-date or future outcomes) and **35 new p_walk-based variants** (7 per sport) testing calibration-gated protected floors, right-tail breakouts, boosters, tight books, 1pp/2pp walk-calibrated edge thresholds, and p_walk-ranked exact-16 Dabble slips.
2. **Compliance-first ladder supply** with eligible-leg gates (pregame; YES player prop `ask>=0.93` as *PROT proxy, or game Spread/Total `ask>=0.90`; no player NO), strict one-per-game and two-per-game-independence scenarios, unit/player/game caps and `distinct_games>=max(4,ceil(0.75*L))` veto. This is synthetic posted gross supply, not an executable RFQ or compliant ticket.
3. **Updated implementable rule spec** integrating CLA-775 L1–L6 freeze/book-count/news-re-lint/steam-shadow/in-game rules with CLA-823 ladder/Dabble rules, plus worked examples, shadow schema and forward promotion gates with **t-stat >= 3**.

## 3. Chronological walk-forward calibration results

Per sport independently: bucket = market class/side/stat (`player_yes`, `player_no`, `game_Spread`, `game_Total`, etc.) × side × 2.5c ask band (`.85-.875`, `.875-.90`, `.90-.925`, `.925-.95`); `p_walk = (prior_hits + 10*ask)/(prior_n + 10)`. For each date, all predictions use only dates strictly earlier; state updates after that date's predictions. No cross-sport state. `p_walk` is a **Kalshi-only calibration proxy**, not a sharp probability.

| Sport | Split | n / games / dates | Hit | Mean ask | Mean p_walk | Brier ask | Brier p_walk | ΔBrier (ask−p) | p−hit (pp) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | Test | 4,657 / 248 / 33 | .887266 | .906566 | .881453 | .099654 | .100548 | **-.000893** | -0.581 |
| NBA | Holdout | 8,958 / 145 / 22 | .894173 | .901933 | .894336 | .093897 | .094169 | **-.000272** | +0.016 |
| NFL | Train | 234 / 7 / 2 | .897436 | .909060 | .907087 | .091953 | .091945 | +.000008 | +0.965 |
| NFL | Test | 2,913 / 64 / 27 | .907655 | .906052 | .902613 | .082798 | .083373 | **-.000575** | -0.504 |
| NFL | Holdout | 503 / 39 / 12 | .906561 | .903877 | .898554 | .083552 | .085964 | **-.002412** | -0.801 |
| NHL | Test | 702 / 232 / 32 | .901709 | .893376 | .906911 | .087938 | .089740 | **-.001802** | +0.520 |
| NHL | Holdout | 1,501 / 141 / 19 | .888075 | .897528 | .887167 | .099443 | .100066 | **-.000623** | -0.091 |
| NCAAB | Train | 2,004 / 1,115 / 132 | .879741 | .898353 | .887276 | .104102 | .104852 | **-.000750** | +0.754 |
| NCAAB | Test | 9,644 / 1,168 / 28 | .883658 | .906393 | .869099 | .102273 | .102533 | **-.000260** | -1.456 |
| NCAAB | Holdout | 5,830 / 729 / 19 | .892453 | .905852 | .883564 | .095357 | .095383 | **-.000026** | -0.889 |
| NCAAF | Train | 523 / 362 / 15 | .898662 | .903537 | .882058 | .090011 | .097134 | **-.007123** | -1.660 |
| NCAAF | Test | 10,293 / 944 / 43 | .872826 | .900475 | .879759 | .110837 | .110552 | +.000286 | +0.693 |

**Calibration read:** p_walk beats ask Brier in only 2 of 12 populated sport/split cells (NFL train +0.000008, NCAAF test +0.000286) and is worse in the other 10, sometimes materially (NFL holdout -0.002412, NHL test -0.001802, NCAAF train -0.007123). Residual `p_walk−hit` is within about ±1.7pp, but its ranking/calibration does not beat the raw ask baseline reliably. **Do not promote p_walk as a standalone probability; use it as a shadow ranking/audit field and keep ask/mid as probability of record unless forward evidence clears t>=3.** Train0 for NBA/NHL prevents any fitted-model selection there and makes their test/holdout state order-dependent; that limitation is explicit.

## 4. New 35 predeclared variants (7 per present sport)

New variants are `cla824_<sport>_<key>`: `walk_pcal_protected_floor_yes_ge93`, `walk_pcal_right_tail_yes_89_93`, `walk_pcal_booster_game_ge93`, `walk_pcal_tight_quote_le5c`, `walk_pcal_net_edge_ge1pp`, `walk_pcal_net_edge_ge2pp`, `dabble16_walk_pcal_ranked`. Every threshold/proxy uses quotes only; p_walk uses only prior-date outcomes. Verdict gates are game/date-clustered SEs, larger reported; `KILLED_TEST_NONPOSITIVE` if test n>=5 with cluster SE and mean profit<=0; nomination impossible without adequate positive train/test/holdout and positive test+holdout CI, so NCAAF/NBA/NHL holdout/split gaps remain binding.

| Sport | Variant key | Train n / mean / SE | Test n / mean / SE | Holdout n / mean / SE | Verdict |
|---|---|---:|---:|---:|---|
| NBA | walk_pcal_protected_floor_yes_ge93 | 0 / n/a / n/a | 0 / n/a / n/a | 54 / -0.0355 / .0441 | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| NBA | walk_pcal_right_tail_yes_89_93 | 0 / n/a / n/a | 0 / n/a / n/a | 564 / -0.0096 / .0159 | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| NBA | walk_pcal_booster_game_ge93 | 0 / n/a / n/a | 240 / -0.0374 / .0236 | 124 / +0.0143 / .0223 | `KILLED_TEST_NONPOSITIVE` |
| NBA | walk_pcal_tight_quote_le5c | 0 / n/a / n/a | 1,106 / -0.0197 / .0174 | 2,816 / -0.0085 / .0071 | `KILLED_TEST_NONPOSITIVE` |
| NBA | walk_pcal_net_edge_ge1pp | 0 / n/a / n/a | 502 / -0.0056 / .0231 | 905 / -0.0091 / .0136 | `KILLED_TEST_NONPOSITIVE` |
| NBA | walk_pcal_net_edge_ge2pp | 0 / n/a / n/a | 336 / -0.0101 / .0273 | 429 / -0.0142 / .0159 | `KILLED_TEST_NONPOSITIVE` |
| NBA | dabble16_walk_pcal_ranked | 0 / n/a / n/a | 256 / -0.0247 / .0176 | 176 / +0.0120 / .0144 | `KILLED_TEST_NONPOSITIVE` |
| NFL | walk_pcal_protected_floor_yes_ge93 | 1 / +0.0654 / n/a | 6 / -0.2726 / .1754 | 0 / n/a / n/a | `KILLED_TEST_NONPOSITIVE` |
| NFL | walk_pcal_right_tail_yes_89_93 | 10 / -0.1053 / .1087 | 139 / +0.0269 / .0216 | 0 / n/a / n/a | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| NFL | walk_pcal_booster_game_ge93 | 0 / n/a / n/a | 0 / n/a / n/a | 66 / -0.0190 / .0481 | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| NFL | walk_pcal_tight_quote_le5c | 207 / -0.0182 / .0320 | 1,433 / -0.0053 / .0123 | 261 / -0.0167 / .0302 | `KILLED_TEST_NONPOSITIVE` |
| NFL | walk_pcal_net_edge_ge1pp | 7 / -0.1541 / n/a | 543 / +0.0024 / .0158 | 84 / -0.0606 / .0557 | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| NFL | walk_pcal_net_edge_ge2pp | 4 / -0.3613 / n/a | 256 / -0.0269 / .0220 | 30 / -0.1412 / .0797 | `KILLED_TEST_NONPOSITIVE` |
| NFL | dabble16_walk_pcal_ranked | 16 / +0.0496 / .0033 | 48 / -0.0534 / .0495 | 32 / -0.0345 / .0502 | `KILLED_TEST_NONPOSITIVE` |
| NHL | walk_pcal_protected_floor_yes_ge93 | 0 / n/a / n/a | 0 / n/a / n/a | 0 / n/a / n/a | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| NHL | walk_pcal_right_tail_yes_89_93 | 0 / n/a / n/a | 0 / n/a / n/a | 0 / n/a / n/a | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| NHL | walk_pcal_booster_game_ge93 | 0 / n/a / n/a | 44 / -0.0064 / .0425 | 16 / -0.1916 / .1053 | `KILLED_TEST_NONPOSITIVE` |
| NHL | walk_pcal_tight_quote_le5c | 0 / n/a / n/a | 448 / +0.0000 / .0169 | 729 / -0.0099 / .0143 | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| NHL | walk_pcal_net_edge_ge1pp | 0 / n/a / n/a | 332 / +0.0033 / .0192 | 306 / -0.0193 / .0229 | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| NHL | walk_pcal_net_edge_ge2pp | 0 / n/a / n/a | 270 / +0.0031 / .0215 | 192 / -0.0259 / .0338 | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| NHL | dabble16_walk_pcal_ranked | 0 / n/a / n/a | 208 / -0.0276 / .0265 | 176 / -0.0728 / .0318 | `KILLED_TEST_NONPOSITIVE` |
| NCAAB | walk_pcal_protected_floor_yes_ge93 | 0 / n/a / n/a | 0 / n/a / n/a | 0 / n/a / n/a | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| NCAAB | walk_pcal_right_tail_yes_89_93 | 0 / n/a / n/a | 0 / n/a / n/a | 0 / n/a / n/a | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| NCAAB | walk_pcal_booster_game_ge93 | 10 / -0.3468 / .1470 | 19 / -0.0925 / .1662 | 68 / -0.0522 / .0431 | `KILLED_TEST_NONPOSITIVE` |
| NCAAB | walk_pcal_tight_quote_le5c | 698 / -0.0114 / .0168 | 478 / -0.0474 / .0195 | 114 / -0.0830 / .0371 | `KILLED_TEST_NONPOSITIVE` |
| NCAAB | walk_pcal_net_edge_ge1pp | 359 / -0.0262 / .0211 | 170 / -0.0235 / .0242 | 13 / -0.0913 / .1044 | `KILLED_TEST_NONPOSITIVE` |
| NCAAB | walk_pcal_net_edge_ge2pp | 239 / -0.0225 / .0247 | 35 / -0.0755 / .0651 | 0 / n/a / n/a | `KILLED_TEST_NONPOSITIVE` |
| NCAAB | dabble16_walk_pcal_ranked | 352 / -0.0237 / .0195 | 432 / -0.0193 / .0169 | 304 / -0.0084 / .0143 | `KILLED_TEST_NONPOSITIVE` |
| NCAAF | walk_pcal_protected_floor_yes_ge93 | 0 / n/a / n/a | 0 / n/a / n/a | 0 / n/a / n/a | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| NCAAF | walk_pcal_right_tail_yes_89_93 | 0 / n/a / n/a | 0 / n/a / n/a | 0 / n/a / n/a | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |
| NCAAF | walk_pcal_booster_game_ge93 | 33 / -0.0312 / .0512 | 823 / -0.0261 / .0112 | 0 / n/a / n/a | `KILLED_TEST_NONPOSITIVE` |
| NCAAF | walk_pcal_tight_quote_le5c | 225 / -0.0364 / .0235 | 1,349 / -0.0238 / .0128 | 0 / n/a / n/a | `KILLED_TEST_NONPOSITIVE` |
| NCAAF | walk_pcal_net_edge_ge1pp | 133 / -0.0567 / .0368 | 837 / -0.0239 / .0137 | 0 / n/a / n/a | `KILLED_TEST_NONPOSITIVE` |
| NCAAF | walk_pcal_net_edge_ge2pp | 74 / -0.1036 / .0445 | 381 / -0.0019 / .0172 | 0 / n/a / n/a | `KILLED_TEST_NONPOSITIVE` |
| NCAAF | dabble16_walk_pcal_ranked | 96 / -0.0592 / .0429 | 160 / +0.0157 / .0175 | 0 / n/a / n/a | `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT` |

**Variant read:** all 35 test-adequate populated cells either lose on test (20 killed) or lack a required split (15 insufficient); 0 nominated. The tempting new post-hoc NFL right-tail cell (`test n139 +0.0269`, `p_walk` Brier .0612 vs ask .0615) still has negative train (`n10 -0.1053`) and zero holdout; it is not validated and does not beat the forward t>=3 bar. NCAAF p_walk-ranked Dabble test legs (`n160 +0.0157`) are test-only post-hoc with train negative and no holdout. The 1pp/2pp p_walk net-edge filters do not create a robust edge; many test cells remain slightly negative or become sparse. Full per-split n/games/dates/ask/bid/mid/fee/spread/hit/profit/calibration residual/Brier ask/Brier p_walk/walk edge/prior-n/cluster SEs/CI/total are in `variant_ledger.csv` (35 rows × 106 fields).

### 4.1 Exact-16 Dabble slips ranked by p_walk (not quote EV)

Selection: per sport/date, sort by descending p_walk (tie ask/ticker), max 1 per player, max 3 per game, max 1 per game-line unit; exactly 16 or skip. Synthetic, not actual Dabble slips; product_p is the product of leg p_walk.

| Sport | Split | Tickets (dates) | All-16 hits / rate | Mean product p_walk | Residual p_walk (pp) | Brier p_walk | Mean leg hit (p_walk / ask) |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | Test | 16 (16) | 3 / .1875 | .3026 | -11.51 | .1825 | .9180 / .9386 |
| NBA | Holdout | 11 (11) | 5 / .4545 | .3592 | +9.53 | .2976 | .9602 / .9446 |
| NFL | Train | 1 (1) | 1 / 1.000 | .4170 | +58.30 | .3399 | 1.0000 / .9469 |
| NFL | Test | 3 (3) | 0 / .0000 | .3720 | -37.20 | .1400 | .8958 / .9456 |
| NFL | Holdout | 2 (2) | 0 / .0000 | .4213 | -42.13 | .1784 | .9062 / .9366 |
| NHL | Test | 13 (13) | 3 / .2308 | .3186 | -8.78 | .2123 | .8846 / .9063 |
| NHL | Holdout | 11 (11) | 2 / .1818 | .2934 | -11.16 | .1748 | .8523 / .9200 |
| NCAAB | Train | 22 (22) | 5 / .2273 | .2317 | -0.44 | .1783 | .8892 / .9071 |
| NCAAB | Test | 27 (27) | 11 / .4074 | .3060 | +10.15 | .2612 | .9259 / .9413 |
| NCAAB | Holdout | 19 (19) | 8 / .4211 | .3091 | +11.19 | .2485 | .9375 / .9421 |
| NCAAF | Train | 6 (6) | 1 / .1667 | .4333 | -26.66 | .2022 | .8750 / .9297 |
| NCAAF | Test | 10 (10) | 6 / .6000 | .4051 | +19.49 | .3056 | .9625 / .9431 |

Skipped dates with fewer than 16 feasible legs: NBA 28, NFL 35, NHL 27, NCAAB 111, NCAAF 42. p_walk Brier is worse than ask-product Brier in 8 of 12 cells and residuals swing -42pp to +58pp; high p_walk product does not guarantee all-16 accuracy. Do not call 16-leg slips near-locks; do not treat p_walk product as calibrated until forward promotion.

### 4.2 Compliance-first synthetic ladder supply (not RFQ; no *PROT marker)

Eligible per rules: pregame; YES player prop `ask>=0.93` proxy for `*PROT`, or game Spread/Total `ask>=0.90`; exclude player NO, ML and non-game; max 1/unit, max 1/player; strict scenario max 1/game, two-per-game scenario max 2/game and independence veto unless `L>=4` and `distinct_games>=max(4,ceil(0.75L))`. Posted gross product is product(1/ask).

| Sport | Split | Strict 1/game: dates ind-ok/veto, median/max posted gross | Strict dates >=100x/250x/500x/1000x | Two-per-game ind-ok/veto, max gross |
|---|---|---:|---:|---:|
| NBA | Test | 29 / 4, 2.32x / 4.65x | 0 / 0 / 0 / 0 | 0 / 33, none |
| NBA | Holdout | 14 / 8, 2.32x / 4.75x | 0 / 0 / 0 / 0 | 0 / 22, none |
| NFL | Test | 1 / 12, 1.28x / 1.28x | 0 / 0 / 0 / 0 | 0 / 13, none |
| NFL | Holdout | 2 / 10, 3.76x / 3.76x | 0 / 0 / 0 / 0 | 0 / 12, none |
| NHL | Test | 23 / 9, 2.36x / 3.65x | 0 / 0 / 0 / 0 | 21 / 11, 5.10x |
| NHL | Holdout | 16 / 3, 2.01x / 3.13x | 0 / 0 / 0 / 0 | 13 / 6, 3.25x |
| NCAAB | Test | 27 / 1, 70.94x / 68,270.94x | 11 / 3 / 2 / 2 | 0 / 28, none |
| NCAAB | Holdout | 19 / 0, 23.02x / 54,918.65x | 4 / 4 / 3 / 3 | 0 / 19, none |
| NCAAF | Test | 18 / 25, 3.89x / 71,181.05x | 8 / 8 / 8 / 8 | 0 / 43, none |
| NCAAF | Train | 8 / 6, 17.54x / 113.61x | 1 / 0 / 0 / 0 | 8 / 6, 248.78x |

**Multiplier efficiency read:** under the strict one-leg-per-game cap, NBA/NFL/NHL synthetic posted products never reach 10x (max 4.65x test/4.75x holdout NBA, 1.28x/3.76x NFL, 3.65x/3.13x NHL). NCAAB/NCAAF multi-game slates can show huge raw synthetic >100x products, but NCAAB is excluded live, NCAAF has no holdout and no actual *PROT/RFQ quotes, and 25/43 NCAAF test dates fail the >=4 distinct-game independence minimum; two-per-game scenarios are independence-vetoed on nearly every date. **Never cite synthetic product as a buildable 100x/250x/500x/1000x ladder; emit `NOT_BUILDABLE` unless actual compliant RFQ supply clears target with independence.**

## 5. Red-team: most relevant prior candidate

Prior candidate: **`cla823_nfl_right_tail_breakout_proxy_yes_89_93`** from the immediate sibling CLA-823 retry ledger (the only populated positive-test cell; potential temptation for right-tail inclusion). Frozen rule/evaluation recomputation on verified NCAAF-scope-isolated NFL rows reproduces **all 82 prior ledger fields exactly** (`comparison_field_count=82`, `comparison_diffs={}`, `all_compared_fields_exact=true`).

- **Train:** n10 / 5 games / 1 date, hit `.8000`, ask `.8990`, mean **`-0.105350`**, reported **game** SE `.108718` (date null; 1 date), naive `.133523`, CI `[-.318437,+.107738]`, residual `-9.900pp`, Brier `.170290`, total `-1.053497`.
- **Test:** n161 / 58 games / 26 dates, hit `.937888`, ask `.903913`, mean **`+0.027904`**, reported **date** SE `.019206` > game `.018779` > naive `.019043` (ratio `1.0085`), CI `[-.009739,+.065547]`, residual `+3.398pp`, Brier `.059171`, t-stat `1.4529`, total `+4.492555`.
- **Holdout:** n0. **Pooled train+test:** n171 / 63 games / 27 dates, mean `+0.020111`, reported date SE `.019584` > game `.018909` > naive `.019553`, CI `[-.018274,+.058497]`, t-stat `1.027`, total `+3.439058`. Verdict `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT`; never nominated.
- **Leakage:** quote-only rule `YES player prop, 0.89 <= ask < 0.93`; no fitted model, no outcomes in rule, no cross-sport parameters; all dates `<=2026-12-26`; strict NFL only; ticker-valid; no sharp odds/devig; **no *PROT marker/ticket export**, and public asks cap at .95; zero holdout and negative train make it unusable for live promotion.
- **Duplicate exposure:** selected n171 / 63 games / 27 dates: **50 multi-leg games, max 7 legs/game, 92.40% multi-leg rows, 0 both-sides, 0 duplicate tickers**; train n10 / 5 / 1: 3 multi max3, 80% multi, both0; test n161 / 58 / 26: 47 multi max7, 93.17% multi, both0; holdout0. Full NFL 3,650 / 110 / 41: 108 multi, max61, 99.95%, both108, dup0. Test exposure heavily clustered by game.
- **Calibration error:** no fitted model; train hit .8000 vs ask .8990 (`-9.900pp`), Brier `.170290`; test hit .937888 vs ask .903913 (`+3.398pp`), Brier `.059171`; pooled hit .929825 vs ask .903626 (`+2.620pp`), Brier `.065669`. The test calibration sign flips from strongly negative train; test t only 1.45 and zero holdout.
- **Correlation error:** test naive SE understates reported date SE by 0.85% (ratio 1.0085), CIs span zero; train only one date so date clustering undefined and reported game SE `.108718` vs naive `.133523` (ratio .814); pooled ratio 1.0016, CI spans zero. Inference is not robust to sparse train/holdout and absent holdout.

**New pass-3 red-team note:** the new walk-pcal NFL right-tail variant `cla824_nfl_walk_pcal_right_tail_yes_89_93` (test n139 `+0.0269`, train n10 `-0.1053`, holdout0) does not fix the prior candidate's leakage/split problem: p_walk filter removes 22 test rows and slightly lowers test mean, still train-negative and zero holdout. Similarly CLA-775's L1 freeze/V1 candidate cannot be reread because the derived book/ticket exports are absent; it remains embedded evidence only, not verified here.

## 6. Explicit leg-selection rules (pass 3 integration)

### 6.1 Non-negotiable compliance and CLA-775 L1–L6

- Protected Picks **enabled on every Kalshi parlay**; **`*PROT` mandatory on every YES player prop**; no player NO ceiling; no unprotected YES prop; core six sports only (no soccer/tennis/UFC/other); NCAAB excluded from live Kalshi combos; MLB absent until data/approval; auto cash-out locked OFF; research/shadow only until Blaine's approval.
- **L1 freeze V1:** compute V1 once from first eligible two-way main-line open and freeze; later lines logged as `pwf_last`/`steam_pp`, never change admission; no steam rescue.
- **L2 book quality:** require `book_open_nb >= 2` on open; 1-book or missing = `NOT_EVALUATED` (never passes).
- **L3 as-of/source:** `book_open_ts < evaluation_ts`, same slate, two-way O/U main line only; never one-sided alt Over at rung; use our poll time.
- **L4 news re-lint:** any status change on either team between lint and fill triggers full re-lint of every game leg (status, twin quote <=60s, R1 ask); V1 not recomputed; own-player Out/DTD blocks.
- **L5 steam shadow only:** `steam_rescue_shadow` true if V1 fired and steam>=+2pp; never admits; `steam_against_kept` shadow only; budget cost ~-0.058 per rescued leg vs -0.022 KEPT in CLA-775.
- **L6 in-game:** no V1/R1/R2 evaluation after trusted tip-5m; in-game state post-mortem only.
- Staleness at submit: Kalshi ask re-read <=60s; twin quote <=15m and width<=5c; injury poll <=15m in final 2h; trusted tip=min(ESPN,Odds API).

### 6.2 Kalshi protected combo ladders (100x/250x/500x/1000x)

- **Inclusion:** `*PROT` YES player floors require ask >=96c, tight book width<=5c, `p_floor=min(2*ask_c, ask_c+bid_c)/200 >= floor` (R4), pregame lead T-6h..T-10m; game Spread/Total ladder core ask>=90c with R4 floor and tight book; alt-tail booster candidates ask>=85c, one per game max, only with L2B sharp-move hold; no player NO ceilings; no same-game strike stacking. Public proxy `ask>=93c` is not a substitute for live 96c *PROT.
- **Walk-calibration shadow gate:** log `p_walk` and require manual review only if `p_walk < ask` for protected star floor? **Not live admission**: evidence shows p_walk does not beat ask Brier reliably; keep p_walk as ranking/audit field, not a veto/admission rule, until forward t>=3. Right-tail breakout `p_walk>=ask, 0.89<=ask<0.93` is **shadow only** (new NFL test +2.69c, train -10.53c, zero holdout); no live inclusion.
- **Veto/requote:** stale submit book -> `REQUOTE_SUBMIT_BOOK_STALE`; move>=2c against -> re-rank; news in flight <20m -> `HOLD_NEWS_IN_FLIGHT`; L2B sharp consensus>=2pp against booster -> hold/requote; missing clock/start -> block; in-play -> block; `*PROT` ask below96c -> `BLOCK_PROT_UNDER_96C`, **switch to different player, never tighter rung** if safer rung capped.
- **Exposure caps (plain dollars, shadow defaults):** per ticket 100x $1.00, 250x $1.00, 500x $0.50, 1000x $0.25; per slate <=$2.50; per day <=$5.00; per game <=$1.50; max 1 leg per game-line unit; max 1 per *PROT player-stat; no two rungs same player; bankroll 1.5% single ticket /5% daily /25% drawdown stop; capped fractional Kelly f=0.10 shadow only.
- **Independence:** one leg per game-line unit; max one booster per game; max 2 legs/game only if one game-line + one *PROT floor from different team/stat; zero same-player multi-rung; zero both-sides same market; zero same-team same-stat correlation; for 100x+ require L>=4 and distinct_games>=max(4,ceil(0.75L)); if fails `INDEPENDENCE_VETO` and `NOT_BUILDABLE`. Two-per-game independent supply is vetoed on nearly all public dates; use strict one-per-game for safe supply.
- **Combo multiplier efficiency:** compute **target rung only after** compliance eligibility, unit/player/game cap and independence; posted gross product=prod(1/ask). If compliant product <100/250/500/1000x, output `NOT_BUILDABLE`; never force same-game multi-strikes to inflate multiple. Strict one-per-game synthetic products do not clear 10x for NBA/NFL/NHL; NCAAF/NCAAB raw synthetic >100x is not compliant RFQ evidence (NCAAB excluded, NCAAF no holdout).

### 6.3 Dabble 16-leg slips

- **Exactly 16 legs or `NO_SLIP`**; never pad with correlated legs; core sports only; pregame; *PROT mandatory on every YES player prop; no player NO ceiling; no NCAAB live until approved; NHL goalie/injury re-rank after 2:30 PM PT.
- **Ranking:** by calibrated probability `p_leg` (current mid; for `*PROT` >=96c use ask; shadow `p_walk` may be logged as tie/audit, never quote EV), not product EV. New walk p_walk ranking did not improve all-16 calibration: NBA test 3/16 (.1875) vs product_p .3026 residual -11.51pp, NFL test 0/3 vs .372 residual -37.20pp, NHL test 3/13 residual -8.78pp, NCAAB test 11/27 residual +10.15pp but Brier p worse than ask (.2612 vs .2394), NCAAF test 6/10 (+19.49pp) but train 1/6 (-26.66pp) and no holdout. Require shadow validation before considering p_walk ranking live.
- **Caps/independence:** max 1 player, max 3 per game, max 1 per game-line unit, max 1 player floor per team; no both sides same market; at most 2 same-family legs; if fewer than16 feasible -> NO_SLIP. Log `mid_pull_age_min`, mover count, goalie-window completion, product p, all-16 hit, Brier, and correlation concentration.

### 6.4 Shadow-output schema (extends CLA-823)

| Schema | Required fields |
|---|---|
| `cla824.walk_cal.v1` | `sport, date, ticker, market_bucket, side, ask_band, ask, p_walk, walk_prior_hits, walk_prior_n, walk_bucket, walk_net_edge, updated_after_date, prediction_ts_guard` |
| `cla824.leg_rules.v1` (extends `cla823.leg_rules.v1`) | all CLA-823 leg fields plus `p_walk, walk_prior_n, l1_v1_state, l2_book_open_nb, l3_as_of_ok, l4_relint_triggered, l5_steam_pp, l5_steam_rescue_shadow, l6_pregame_ok, compliance_eligible, ladder_target_rung, compliance_posted_gross, independence_ok` |
| `cla824.compliance_ladder.v1` | `sport, date, split, scenario, n_legs, distinct_games, posted_gross_product, target_rung, independence_ok, action(NOT_BUILDABLE|SHADOW_BUILDABLE), stake_cap_usd, max_per_game_legs, expected_value_shadow` |
| `cla824.dabble16.v1` (extends `cla823.dabble16.v1`) | `sport, date, n_picked, exact16, ranking_key, p_leg_source(mid|ask_prot|p_walk_shadow), product_p_leg, product_p_walk_shadow, product_ask, all16_hit, brier_product_p, brier_product_ask, max_per_player, max_per_game, max_per_unit, action="NONE"` |
| `cla824.postmortem.v1` | `ticket_id, leg_id, primary_reason, secondary_flags[], l6_code, miss_after_news, at_place_is_build_copy, book_source, submit_book_age_s, max_twin_age_s, inj_poll_age_s, stake_usd, daily_exposure_usd, p_leg_record, p_walk_shadow` |

All outputs are research/shadow; `action` is never a live order. Every executed sample keeps `shadow_only=true` and `auto_cashout=OFF`.

### 6.5 Promotion criteria (pre-registered)

1. **Forward data minimum:** chronological forward only (Dec 27+; unseal only after Blaine releases it), at least 14 slates, clustered by game/date; no rule change without new pre-registration. **t-stat >=3** for any positive claim.
2. **Walk calibration:** `p_walk` must beat raw ask Brier on >=10 of 12 sport/split forward cells and have residual `p_walk−hit` within ±1.5pp on >=150 forward legs; otherwise it stays shadow/audit only and never gates live admission.
3. **Protected star floors:** *PROT YES >=96c, pregame, tight, L1/L2 pass; hit rate at/above ask ±1.5pp on >=150 forward legs; 100% `BLOCK_PROT_UNDER_96C`; safer cap hit switches player, never tighter rung; post-news re-lint audit miss rate <= base.
4. **Right-tail breakouts:** shadow only; promote only if forward test n>=100, train-positive, holdout-positive, hit>=ask and game/date cluster CI lower>0 with t>=3.
5. **Boosters:** one/game max; L2B sharp-hold logged; forward held/requoted boosters hit at/above requote mid; any veto/offset requires forward t>=3; no live boost from steam/timing/news.
6. **Dabble16:** >=20 forward slates; exactly16 or NO_SLIP 100%; realized all-16 hits within Poisson-binomial 90% band of product p_leg; Brier(all16)<=product baseline; leg residual hit−ask not below -2pp; no correlated padding.
7. **Ladders 100x/250x/500x/1000x:** >=20 forward shadow tickets per rung; `fill_fair>=60%`; positive net after fee; forward t>=3; R12 `NOT_BUILDABLE` fires whenever compliant supply<target or independence veto; NCAAB excluded, MLB absent; NCAAB/NCAAF raw synthetic supply never counts as compliant ticket.
8. **Audit:** postmortem codes on 100% misses; immutable `book_source/submit_time/stake/daily_exposure`; zero missing schema fields; any `AT_PLACE_IS_BUILD_COPY` WARN blocks promotion; Blaine's explicit approval required. **Nothing goes live without Blaine's approval; historical results can only KILL or NOMINATE for forward paper test.**

## 7. Worked examples (shadow only; stakes in plain dollars)

- **E1 — Protected star floor with news after open.** Kalshi `*PROT` YES player floor at ask `.97`, book 97/96, lead 2h40m, tight. L2 open has 2 books, `v1_open` frozen. A teammate status changes after open: L4 triggers full re-lint; if re-read ask falls to `.95`, emit `BLOCK_PROT_UNDER_96C` and switch to a *different player* 96c+ floor, never his tighter 3+ rung; 100x leg cap $1.00, slate cap $2.50.
- **E2 — Right-tail breakout (new p_walk proxy).** NFL YES player prop .90 ask, p_walk .927 >= ask; new pass-3 test n139 +2.69c but train n10 -10.53c and holdout0. Action `SHADOW_ONLY`; log p_walk and ask, do not add to live ladder until forward t>=3 and holdout passes. If used in Dabble shadow, still exact16 and *PROT required.
- **E3 — Extreme tail-total booster with sharp move.** NHL Total NO Over 9.5 at 93/91, lead 3h; one booster per game. Odds API two-way main line moves 2.5pp against: `L2B_HOLD_REQUOTE_BOOK_MOVE`; recheck 1-2 polls <=10m; if Kalshi moves to 90/88, R4 floor fails -> drop and swap another game's booster; 500x cap $0.50, per-game cap $1.50 total.
- **E4 — 1000x ladder refusal.** Request 1000x, 90c floor, $0.25 stake. Strict one-per-game compliant supply max 4.65x test NBA / 3.65x NHL / 1.28x NFL; no 10x, let alone 1000x. If NCAAF test raw synthetic shows 8/43 dates >=1000x, it has no holdout, no actual *PROT 96c markers/RFQ, and 25/43 test dates fail >=4 distinct games; emit `NOT_BUILDABLE(1000x)` and do not stack same-game strikes. Offer only shadow log.
- **E5 — Dabble 16 exact.** Pull current mids <=30m; *PROT mandatory on YES props; rank by p_leg (not quote EV), max1/player, max3/game, max1/unit. If only 15 feasible -> `NO_SLIP`; never pad. Example NBA holdout synthetic: 5/11 all16 hit vs product p_walk .359 (residual +9.53pp), but NBA test 3/16 .1875 vs .303 (-11.51pp); do not call a 16-leg slip a near-lock; $2.50 slip within $5 daily only if no other exposure.
- **E6 — Post-bet audit.** Any miss gets primary block/hold code plus L6 code (`MOVED_SINCE_BUILD`, `BOOK_MOVE_HELD`, `NEWS_HELD`, `EARLY_DEFER_IGNORED`, `STALE_BUILD_BOOK`, `AT_PLACE_IS_BUILD_COPY`, `NONE`); if build book age at submit >3600s and no submit GET, tag `STALE_BUILD_BOOK`; if all at_place fields equal build copy and pool older than120s, emit `AT_PLACE_IS_BUILD_COPY` WARN. Postmortem reports miss share by code and `miss_after_news`; no skipping audit.

## 8. Leakage, red-team audit and limits

- Strict per-sport isolation and ticker validation before features; no cross-sport pooling, parameters or calibration. Walk-forward state is per sport and date-strict; outcome not used until after date predictions. New variant thresholds predeclared before split evaluation; no nomination selected from test.
- **Absent inputs:** CLA-775 derived ticket/book/injury exports and `real_tickets_export.csv`/`real_ticket_legs_export.csv` do not exist locally; CLA-775 embedded numbers cannot be independently recomputed. No `*PROT` marker exists in public dataset; all protected-floor proxies are quote-only and ask-capped at .95, so live 96c *PROT cannot be tested. No actual sharp polls, RFQs, order clocks, queue/fill or ticket data. All ladder/Dabble figures are synthetic.
- **Split shift:** NBA/NHL player props are holdout-only; NFL train/test player props, holdout game-only; NCAAF no holdout; NCAAB no props and excluded live; MLB absent. NBA/NHL train0 makes p_walk for test/holdout order-dependent and prevents fitted eligibility. p_walk did not beat ask Brier in 10/12 populated cells.
- **Correlation/duplicate:** full sports have pervasive multi-leg rows (97.9%-100%) and both-sided games; compliance caps reduce but cannot eliminate latent same-game correlation; selected duplicates are severe (e.g. prior NFL right-tail 92.40% multi-leg rows, max7/game; NCAAB/NCAAF synthetic ladder products are not independent). NCAAF no holdout. All outputs `action="NONE"`; no live action.
- **Multiple testing:** 35 new variants across 5 present sports plus calibration/ladder/Dabble diagnostics; no formal winner survives; test-positive cells are post-hoc and lack train+holdout. Forward bar is t>=3 and Blaine approval.

## 9. Files and reproduction

- `analyze.py` — checksum locator, strict per-sport parser/ticker validation, chronological walk-forward calibration, 35 p_walk variants, p_walk-ranked exact-16 Dabble selector, compliance-first ladder supply, prior-candidate exact replay, clustered metrics, ledger writer.
- `test_analyze.py` — deterministic tests for checksum/isolation/ticker/fee/splits, walk-forward chronology/p_walk, variants/verdicts, Dabble16, ladder supply, prior red-team exact replay, report LF/four-file checks.
- `report.md` — this report.
- `variant_ledger.csv` — 35 rows × 106 fields, all-split metrics/verdicts.

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B outputs/daexretry1_00-cla-824/analyze.py
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s outputs/daexretry1_00-cla-824 -p 'test_*.py' -v
```

Research conclusion: pass-3 walk-forward calibration does not beat raw ask Brier reliably (worse in 10 of 12 populated sport/split cells), new p_walk variants produce **20 killed test, 15 insufficient, 0 nominations**, compliance-first ladders cannot manufacture 100x+ supply in NBA/NFL/NHL and NCAAB/NCAAF raw synthetics are not valid RFQ/compliance evidence, and exact-16 p_walk Dabble slips remain volatile. **NO NOMINATION; observed ticket/sharp/RFQ data and Blaine's approval are required before any live step.** Historical results can only kill an idea or nominate it for a forward paper test. Nothing goes live without Blaine's approval.
