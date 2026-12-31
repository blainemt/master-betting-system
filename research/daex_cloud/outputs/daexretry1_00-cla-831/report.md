historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.

# CLA-831 — Failure-mode and post-mortem review: follow-through on CLA-804 (pass 3)

**Verdict: NO LIVE PROMOTION.** The CLA-804 layer's strongest failure modes are clock, class-name and archive-age defects, not a missing edge in the leg families. Fixing those defects is a correctness requirement; it does not authorize live use. New sport-isolated postmortem evidence on 50,022 graded legs confirms that the reference high-probability rule has near-zero calibration in most OOS cells but negative dollar profit after spread/fee, no tested leg fix raises matched 5-leg ticket hit rates, and the best new ticket signal is a small-sample NCAAB 4-leg-proxy calibration signal that needs forward shadow confirmation (`t < 1` here, far below the `t >= 3` bar).

Research/spec/prototype only: no bets, orders, RFQs, production edits, daemon restarts, databases, WAL/SHM, recorder, port 8787, credentials, secret reads, or git mutations. Core six sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB); sports are processed separately with no cross-sport features, calibration, rankings, or ticket mixing. MLB has zero rows in the supplied public leg file and is reported as unavailable, not as a negative result.

## 1. Source availability and exact data used

Two kinds of settled evidence are used, kept separate:

1. **Embedded CLA-804 pass-3 settled summary (provided in the brief, not recomputed).** It covers Dec 3–26, 2026 graded outcomes: 10,953 ticket-legs, 1,741 kept ticket-legs, 927 unique kept legs, and 116 settled replay tickets; the Dec 27+ holdout stayed sealed. The reference exports named in the brief (`research/claude_handoff/real_tickets_export.csv`, `research/claude_handoff/real_ticket_legs_export.csv`) and any JSONL postmortem files were **not present in this checkout or under `/home/node`**, and I did not access databases/network to reconstruct them. The embedded CLA-804 numbers are therefore cited as prior-pass settled evidence, not newly re-derived rows.

2. **New reproducible postmortem on the local public Kalshi leg dataset.** File `data/kalshi_legs/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz`; full-file SHA-256 verified as `1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28`. It has 50,022 raw rows, dates 2025-11-03 through 2026-12-26, and 47,391 base-eligible rows after mandatory exclusions. Every labelled sport matches its `kalshi_ticker` prefix (0 mismatches); there are 0 post-cutoff rows and 0 out-of-core rows. This is the only data used for new quantitative tables.

### Exclusions and coverage

| Check | Rows | Handling |
|---|---:|---|
| Non-core sport | 0 | Drop by rule |
| Date after 2026-12-26 | 0 | Drop by rule |
| Ticker / labelled sport mismatch | 0 | Drop by rule |
| YES player props (`player_yes`) | 2,620 | Excluded from production base |
| — missing mandatory `*PROT` | 2,620 | All fail (NBA 2,048; NFL 571; NHL 1; train 33; test 538; holdout 2,049) |
| `*PROT` tickers in whole file | 0 | Mandatory 96c/`*PROT` gate has zero positive coverage here |
| One-sided quotes | 11 | `REQUOTE`, never ranked |
| Ask outside 0.85–0.95 | 0 | — |
| Duplicate full ids | 0 | — |
| Same date+ticker on both sides | 16 pairs / 32 rows | Flagged; never co-selectable |

Base-eligible counts by sport/split: NBA 0/4,657/6,910; NFL 369/4,467/503; NHL 0/702/1,500; NCAAB 2,004/9,636/5,829; NCAAF 523/10,291/0; MLB 0/0/0 (train/test/holdout). NBA/NHL have no train rows, NFL train is only 2 dates / 7 games of `player_no`, NCAAF train has 15 dates, and NCAAB is research-only per accepted CLA-781 scope.

### Exact common definitions

- Entry `ask`; `p_leg = mid = (bid + ask) / 2`; `fee = 0.07 * P * (1 - P)` in dollars (`P` in dollars, never `*100`); `profit = outcome_hit - ask - fee`.
- `width_c = round(100 * (ask - bid), 6)` cents.
- Freshness: player props `quote_age_min <= 30`; game markets `<= 120` (tight-game ablation `<= 60`).
- Public proxy `P0_REF`: width<=8, fresh, `mid >= 0.90`, plus mandatory two-sided, date, sport/ticker, and `*PROT` gates. This is the closest public proxy to CLA-804 v2.1's 8c width / 0.90 mid floor / phase gate; it is not the production layer.
- `class_canon` spelling map: `PROT_FLOOR_YES`, `prot_yes_floor`, `PROT_YES_96` -> `PROT_YES`; `PROP_CEILING_NO`; `TAIL_TOTAL_NO`; `ALT_SPREAD_NO`; `TOTAL_YES_FLOOR`. Public rows are mapped to proxy families (e.g., player_yes -> `PROT_YES_MISSING_PROT`, player_no -> `PROP_CEILING_NO`, game_total NO -> `TAIL_TOTAL_NO`, game_team NO -> `ALT_SPREAD_NO`).
- Kalshi combo rules enforced by `validate_combo_rules`: `protected_picks=True`; `*PROT` mandatory on every YES prop; YES prop ask >=0.96; max 16 legs; `auto_cash_out=False`; plain positive finite dollar stake; single sport/date; max 2 legs/game; max 1 game-level leg/game; one leg/player; unique ticker.
- Dabble slips: exactly 16 legs; same mandatory sport/date/independence/dollar rules; Kalshi-proxy Dabble tables use Kalshi asks as a proxy only because actual Dabble odds/settlement are absent.
- Tier 1 is the safest ceiling (`ask >= 0.90`), tier 2 `>=0.87`, tier 3 `>=0.84`, tier 4 lower. If a tier-1 player is capped, switch to a different player at tier 1 (`choose_same_tier_replacement`); if none exists, refuse the ticket — never drop to a tighter tier.

## 2. Prior-pass failure review (embedded CLA-804 settled evidence)

The prior report already settled these failure modes; I preserve them as the primary postmortem of the production replay:

- **D1 class-name bug:** code tested `PROT_YES_96`, while data used `PROT_FLOOR_YES` / `prot_yes_floor`; the *PROT band check and C4 never fired on any of 67 kept *PROT legs (218 ticket-legs). This is the highest-impact correctness failure because it silently disables both the protected-floor and injury checks.
- **D2/D3 occurrence clock:** occurrence-derived starts sit 170 minutes (p0–p75; max 180) after true start; 109 rows (65 legs, 15 games, 10 builds; 44 *PROT) passed the old proxy as pregame while already 20–179 minutes in-play (median 141). Shifting occurrence-derived starts by −3h blocks them. Null `start_source` (412 rows) is the same trap.
- **D4/D5/D12/D13 control defects:** unbounded REPRICE loop, unbounded HOLD, zero-timestamp bug, and float-fragile `abs(ask_submit-ask_build)>0.01` (0.96−0.95 is 0.0100000000000000089).
- **D6/D7/D8/D14:** NCAAB live-ticket block missing, player Out/Doubtful status ignored, MLB injury hold missing, and non-core sport assertion could crash a batch.
- **D9/D11 blind flags:** steam had zero tracker path on *PROT (pool path later covered 1,454/1,795 = 81%, with 0 rows at ≤−3c and 8 at ≤−2c); sharp-cache age is not a line-change timestamp, so `SHARP_CHANGE_UNKNOWN` must be explicit; only 138/17,110 *PROT rows have any sharp field.
- **C4 archive-age gate:** replay held 731 unique legs (hit 94.9 vs ask 93.9, +1.0 SE 0.9) and dropped 71 (hit 91.5 vs ask 93.4, −1.8 SE 4.7); only 93/927 kept legs passed outright. Snapshot age flips sign by half (fresh ≤60m: early +5.3, late −1.1) and a walk-forward offset worsened Brier by +0.0599 over 620 legs. Fix: fetch at submit; never use archive age as a selector.
- **C1 REPRICE economics:** build-to-build *PROT ask moved >1c on 2.8% of pairs and left the 96c/30c band on 3.6%; other families ≤1.6%. Under 60 minutes, 5.2% moved / 4.8% exited. A 60-second re-read upper bound is acceptable (<5% criterion), but it must be bounded and stored.
- **Ticket replay counterfactuals (prior pass):** Policy A (kept set) 116 tickets / 68 all-hit / expected 58.65 / z +2.05; B (fetch-cleared HOLD) 109 / 64 / 56.19 / +1.76; C (only BLOCK_INPLAY) 109 / 62 / 54.50 / +1.70; D (block only already-started legs) 113 / 66 / 56.44 / +2.12. Failing closed lost 22 no-clock legs that all hit (4 tickets, 4 wins, D→C); blocking 10 started NFL legs (9/10 hit) lost 3 tickets and 2 wins (A→D). The correct response is to **fill the clock** with Odds API commence or occurrence−3h, not open the gate.
- **Pre-bet audit consequence:** these are pre-bet audit failures (missing start-source normalization, class canonicalization, status, clock, and bounded retry state), not evidence for relaxing thresholds. D1–D14 fixes still need owner review and Blaine's approval before any production change.

## 3. New quantitative postmortem — leg rules and two-sided counterfactuals

Train `<=2026-09-30`; test `2026-10-01..2026-11-30`; historical holdout `2026-12-01..2026-12-26`. Selection is sport-local train-only with minimum n>=200, dates>=20, games>=50, positive calibration gap, and Brier no worse than that sport's reference. Only **NCAAB** selected a rule: `F04_fresh_tight` (width<=8, tight fresh: props<=30m/game<=60m, mid>=0.90), **research-only**, n=793 train / 3,605 test / 2,681 holdout. All other sports selected **NONE** (NBA/NHL no train rows; NFL only 2 dates/7 games; NCAAF 15 dates; MLB absent). No cross-sport selection.

### Reference P0 (and selected NCAAB F04) — all splits

SE columns are **game / date** clustered; the larger value is used for t. Profit is net after `0.07*ask*(1-ask)`.

| Sport / rule / split | n (games/dates) | Hit | Mean p=mid | Gap hit−p | Brier | ECE | Net profit | SE gap G/D (max) | t gap | SE profit G/D (max) | t profit |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---:|
| NBA P0 train | 0 | — | — | — | — | — | — | — | — | — | — |
| NBA P0 test | 2,018 (203/28) | 0.9148 | 0.9225 | -0.0077 | 0.0779 | 0.0172 | -0.0217 | 0.0090/0.0089 (0.0090) | -0.85 | 0.0090/0.0088 (0.0090) | -2.40 |
| NBA P0 holdout | 3,100 (136/20) | 0.9219 | 0.9223 | -0.0004 | 0.0721 | 0.0100 | -0.0142 | 0.0059/0.0087 (0.0087) | -0.04 | 0.0059/0.0087 (0.0087) | -1.64 |
| NFL P0 train | 224 (6/2) | 0.9241 | 0.9255 | -0.0014 | 0.0695 | 0.0251 | -0.0143 | 0.0196/0.0013 (0.0196) | -0.07 | 0.0193/0.0020 (0.0193) | -0.74 |
| NFL P0 test | 2,534 (63/27) | 0.9250 | 0.9241 | +0.0009 | 0.0693 | 0.0033 | -0.0115 | 0.0077/0.0070 (0.0077) | +0.12 | 0.0077/0.0069 (0.0077) | -1.50 |
| NFL P0 holdout | 244 (36/10) | 0.9303 | 0.9244 | +0.0059 | 0.0646 | 0.0221 | -0.0039 | 0.0203/0.0133 (0.0203) | +0.29 | 0.0203/0.0133 (0.0203) | -0.19 |
| NHL P0 train | 0 | — | — | — | — | — | — | — | — | — | — |
| NHL P0 test | 208 (175/30) | 0.9327 | 0.9179 | +0.0148 | 0.0631 | 0.0248 | +0.0026 | 0.0173/0.0153 (0.0173) | +0.86 | 0.0173/0.0153 (0.0173) | +0.15 |
| NHL P0 holdout | 621 (139/19) | 0.9130 | 0.9191 | -0.0061 | 0.0800 | 0.0313 | -0.0197 | 0.0137/0.0109 (0.0137) | -0.45 | 0.0136/0.0107 (0.0136) | -1.45 |
| NCAAB F04 selected train | 793 (442/115) | 0.9445 | 0.9248 | +0.0198 | 0.0528 | 0.0198 | +0.0091 | 0.0111/0.0113 (0.0113) | +1.76 | 0.0111/0.0113 (0.0113) | +0.81 |
| NCAAB F04 selected test | 3,605 (1,057/28) | 0.9204 | 0.9189 | +0.0015 | 0.0732 | 0.0057 | -0.0180 | 0.0054/0.0049 (0.0054) | +0.27 | 0.0054/0.0048 (0.0054) | -3.34 |
| NCAAB F04 selected holdout | 2,681 (626/17) | 0.9194 | 0.9208 | -0.0013 | 0.0740 | 0.0078 | -0.0166 | 0.0062/0.0052 (0.0062) | -0.22 | 0.0062/0.0053 (0.0062) | -2.67 |
| NCAAF P0 train | 219 (185/14) | 0.9498 | 0.9214 | +0.0283 | 0.0489 | 0.0340 | +0.0167 | 0.0160/0.0147 (0.0160) | +1.77 | 0.0160/0.0145 (0.0160) | +1.05 |
| NCAAF P0 test | 3,324 (735/43) | 0.9182 | 0.9209 | -0.0027 | 0.0747 | 0.0088 | -0.0154 | 0.0072/0.0053 (0.0072) | -0.38 | 0.0072/0.0055 (0.0072) | -2.15 |
| NCAAF P0 holdout | 0 | — | — | — | — | — | — | — | — | — | — |
| MLB | 0 | — | — | — | — | — | — | — | — | — | — |

NCAAB P0 test/holdout were almost identical: hit 0.9199/0.9191, gap +0.0010/−0.0016, profit −0.0187/−0.0169, t −3.49/−2.73. **Progress toward the 75%+ target:** leg-level hit rates in 85–95c are already 88–95%; ticket-level accuracy is the bottleneck, below 75% in many 5-leg OOS cells and 16-leg cells. No true-probability improvement is claimed from price alone; `mid` calibration is close to zero OOS while net profit remains negative (spread + fee + adverse selection).

### Two-sided counterfactual table (missed legs removed vs passed winners admitted)

`Δhit` is variant hit minus P0 on the same sport/split. **Removed misses/winners** are P0-selected legs rejected by the fix; **added winners/misses** are P0-excluded legs admitted by the loosening. Matched 5-leg ticket delta is the hit-rate change on dates with a ticket under both rules.

| Variant | Sport/split (examples) | Δhit vs P0 | Removed misses | Removed winners | Added winners | Added misses | Matched 5-leg ticket Δ |
|---|---|---:|---:|---:|---:|---:|---:|
| F01 width<=5 | NCAAB test | +0.20pp | 30 | 255 | 0 | 0 | 0.00pp |
| F01 width<=5 | NCAAB holdout | -0.06pp | 0 | 19 | 0 | 0 | 0.00pp |
| F01 width<=5 | NCAAF test | +0.21pp | 14 | 76 | 0 | 0 | 0.00pp |
| F04 fresh_tight | NCAAB test | +0.05pp | 21 | 220 | 0 | 0 | 0.00pp |
| F04 fresh_tight | NCAAB holdout | +0.03pp | 2 | 13 | 0 | 0 | 0.00pp |
| F04 fresh_tight | NBA holdout | -0.08pp | 16 | 218 | 0 | 0 | 0.00pp |
| F04 fresh_tight | NFL holdout | -0.30pp | 0 | 10 | 0 | 0 | 0.00pp |
| F06 mid>=0.92 | NCAAB test | +0.60pp | 181 | 1,950 | 0 | 0 | 0.00pp |
| F06 mid>=0.92 | NCAAB holdout | +0.57pp | 107 | 1,112 | 0 | 0 | 0.00pp |
| F06 mid>=0.92 | NCAAF test | +1.88pp | 165 | 1,461 | 0 | 0 | 0.00pp |
| F06 mid>=0.92 | NHL test | +1.68pp | 9 | 100 | 0 | 0 | 0.00pp (supply 15→9) |
| F06 mid>=0.92 | NHL holdout | -1.57pp | 23 | 296 | 0 | 0 | 0.00pp (supply 17→15) |
| F03 no width guard | NCAAB test | +0.01pp | 0 | 0 | 26 | 2 | 0.00pp |
| F05 no freshness | NCAAB test | +0.02pp | 0 | 0 | 104 | 8 | 0.00pp |
| F05 no freshness | NBA test | -0.34pp | 0 | 0 | 386 | 45 | -4.55pp (supply 22→26) |
| F05 no freshness | NHL test | -0.79pp | 0 | 0 | 52 | 6 | 0.00pp (supply 15→20) |
| F05 no freshness | NCAAB holdout | +0.03pp | 0 | 0 | 113 | 9 | 0.00pp (supply 17→19; overall hit 0.684 vs 0.765) |
| F08 mid>=0.88 | NCAAB test | -1.20pp | 0 | 0 | 1,450 | 198 | 0.00pp |
| F08 mid>=0.88 | NCAAF test | -1.57pp | 0 | 0 | 1,345 | 203 | 0.00pp |
| F09 no mid floor | NCAAB test | -3.45pp | 0 | 0 | 4,152 | 687 | 0.00pp |
| F09 no mid floor | NCAAF test | -3.54pp | 0 | 0 | 4,202 | 691 | 0.00pp |

**Interpretation.** Tightening width/freshness removes far more passed winners than missed losers (e.g., NCAAB test F01: 255 winners lost for 30 misses removed), leaving calibration nearly unchanged. Raising the mid floor to 0.92 removes many winners but yields the largest leg-hit increase (+0.6 to +1.9pp) while destroying supply; matched ticket hits do not improve. Loosening admission admits passed winners but at high miss cost and generally lowers hit rate (F08/F09). No tested leg fix raises matched 5-leg ticket hit rates. These are counterfactuals on a public proxy, not production evidence; they nominate guardrails for forward shadow testing, not live tightening.

### Booster / family slices under P0 (OOS; full all-split rows in ledger)

| Family (public proxy) | Sport / split | n | Hit | Mean p=mid | Gap | Brier | Net profit | t profit |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| PROT_YES missing *PROT (research only) | NBA holdout | 696 | 0.9124 | 0.9187 | -0.0063 | 0.0800 | -0.0206 | -1.73 |
| PROT_YES missing *PROT (research only) | NFL test | 106 | 0.9434 | 0.9136 | +0.0298 | 0.0543 | +0.0183 | +0.75 |
| PROP_CEILING_NO | NBA holdout | 1,664 | 0.9237 | 0.9203 | +0.0034 | 0.0706 | -0.0117 | -1.66 |
| PROP_CEILING_NO | NFL test | 2,534 | 0.9250 | 0.9241 | +0.0009 | 0.0693 | -0.0115 | -1.50 |
| PROP_CEILING_NO | NHL holdout | 461 | 0.9176 | 0.9187 | -0.0011 | 0.0761 | -0.0158 | -1.09 |
| TAIL_TOTAL_NO | NBA test | 564 | 0.9273 | 0.9214 | +0.0059 | 0.0673 | -0.0099 | -0.55 |
| TAIL_TOTAL_NO | NBA holdout | 368 | 0.9538 | 0.9215 | +0.0323 | 0.0448 | +0.0186 | +1.12 |
| TAIL_TOTAL_NO | NCAAB test | 1,117 | 0.9230 | 0.9170 | +0.0060 | 0.0710 | -0.0139 | -1.32 |
| TAIL_TOTAL_NO | NCAAB holdout | 729 | 0.9191 | 0.9170 | +0.0020 | 0.0740 | -0.0151 | -1.15 |
| TAIL_TOTAL_NO | NCAAF test | 640 | 0.9187 | 0.9199 | -0.0012 | 0.0739 | -0.0140 | -1.06 |
| ALT_SPREAD_NO | NBA test | 903 | 0.9059 | 0.9236 | -0.0178 | 0.0855 | -0.0305 | -2.05 |
| ALT_SPREAD_NO | NBA holdout | 694 | 0.9049 | 0.9265 | -0.0216 | 0.0865 | -0.0334 | -1.89 |
| ALT_SPREAD_NO | NCAAB test | 1,089 | 0.9201 | 0.9215 | -0.0014 | 0.0734 | -0.0202 | -2.16 |
| ALT_SPREAD_NO | NCAAB holdout | 885 | 0.9186 | 0.9251 | -0.0064 | 0.0749 | -0.0202 | -2.14 |
| ALT_SPREAD_NO | NCAAF test | 1,939 | 0.9195 | 0.9216 | -0.0020 | 0.0736 | -0.0146 | -1.47 |
| TOTAL_YES_FLOOR | NCAAB test | 1,288 | 0.9154 | 0.9176 | -0.0022 | 0.0775 | -0.0230 | -2.32 |
| TOTAL_YES_FLOOR | NCAAB holdout | 907 | 0.9173 | 0.9189 | -0.0015 | 0.0761 | -0.0172 | -1.38 |

Tail-total NO is better calibrated than alt-spread NO in NBA and NCAAB OOS; NBA tail-total holdout is the only large positive gap (+3.23pp) but still below `t=3` and not seen as strongly in NHL/NCAAF/NFL. Alt-spread NO is consistently negative in NBA/NCAAB OOS. Treat tail-total/spread independence as a hypothesis to track, not a live edge; enforce max 2 legs/game and max 1 game-level leg/game.

## 4. Ticket-level postmortem: 5-leg combos, Dabble 16-leg, multiplier efficiency

### 5-leg Kalshi-proxy combo reference (P0, $1.00 stake, single ticket fee on product ask)

| Sport / split | Tickets | All-hit | Mean product p | Brier | Net $ P&L | t profit (date) | Mean fair mult |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA test | 22 | 0.6818 | 0.7473 | 0.2210 | -0.1320 | -1.02 | 1.294 |
| NBA holdout | 16 | 0.8125 | 0.7489 | 0.1552 | +0.0345 | +0.27 | 1.294 |
| NFL train | 1 | 1.0000 | 0.7536 | 0.0607 | +0.2722 | — | 1.292 |
| NFL test | 9 | 0.7778 | 0.7536 | 0.1734 | -0.0105 | -0.06 | 1.292 |
| NFL holdout | 2 | 0.5000 | 0.7536 | 0.3143 | -0.3639 | -0.57 | 1.292 |
| NHL test | 15 | 0.8000 | 0.6843 | 0.1830 | +0.1118 | +0.75 | 1.406 |
| NHL holdout | 17 | 0.5882 | 0.7221 | 0.2531 | -0.2394 | -1.50 | 1.329 |
| NCAAB train | 34 | 0.7353 | 0.7097 | 0.1975 | -0.0115 | -0.11 | 1.367 |
| NCAAB test | 27 | 0.7778 | 0.7388 | 0.1765 | -0.0072 | -0.07 | 1.296 |
| NCAAB holdout | 17 | 0.7647 | 0.7501 | 0.1786 | -0.0271 | -0.20 | 1.293 |
| NCAAF train | 6 | 0.3333 | 0.7300 | 0.3677 | -0.5738 | -2.13 | 1.336 |
| NCAAF test | 14 | 0.7143 | 0.7488 | 0.2081 | -0.0848 | -0.53 | 1.299 |

Ticket hit rates are dominated by product-of-leg risk: 5-leg hit rates are far below the 75% main-line target in many cells, and positive expected product p does not translate to profit after fee/ask. No ticket fix improved matched hit rate (all matched Δ = 0.00pp for width/freshness/mid thresholds; loosening freshness lowered NBA test matched hit by −4.55pp and reduced NCAAB holdout overall hit to 0.684). The methodologically strongest ticket result is not a threshold tweak — it is that **ticket length** matters more than marginal leg filters.

### Dabble 16-leg proxy (exact 16 legs, single sport/date, mid-ranked)

| Variant / sport / split | Tickets | All-hit | Mean product p | Brier | Net $ P&L | Matched delta vs D16_REF |
|---|---:|---:|---:|---:|---:|---:|
| D16_REF NBA holdout | 6 | 0.3333 | 0.4010 | 0.2252 | -0.2712 | 0 |
| D16_REF NHL holdout | 6 | 0.3333 | 0.3324 | 0.2343 | -0.1211 | 0 |
| D16_REF NCAAB test | 25 | 0.4400 | 0.3559 | 0.2551 | -0.0141 | 0 |
| D16_REF NCAAB holdout | 12 | 0.3333 | 0.3815 | 0.2253 | -0.2560 | 0 |
| D16_REF NCAAF train | 4 | 0.2500 | 0.3485 | 0.2020 | -0.3551 | 0 |
| D16_REF NCAAF test | 8 | 0.3750 | 0.4034 | 0.2365 | -0.1801 | 0 |
| D16_F01_WIDTH5 NCAAB test | 24 | 0.4167 | 0.3591 | 0.2440 | -0.0699 | 0 |
| D16_F06_MID92 NHL holdout | 5 | 0.2000 | 0.3380 | 0.1844 | -0.4894 | 0 (supply 6→5) |
| D16_F08_MID88 NCAAB test | 26 | 0.4231 | 0.3510 | 0.2473 | -0.0520 | 0 |
| D16_ASK_ONLY_VETO NCAAB test | 25 | 0.4800 | 0.3541 | 0.2669 | +0.0568 | +4.00pp |
| D16_ASK_ONLY_VETO NCAAB holdout | 12 | 0.2500 | 0.3809 | 0.2061 | -0.4477 | -8.33pp |

Dabble 16-leg proxy all-hit rates are 20–44%, far below 75%, and OOS dollars are negative. Ask-only ranking beats mid on NCAAB test (+4pp) but loses badly on holdout (−8.3pp); the two-sided mid-anchor rule remains the safer prespecified ranking, not an established edge. Fixes do not raise matched 16-leg hit rate; a HOLD blocks finalization until fetched, and **exactly 16 legs or no slip** remains mandatory. On NHL slates, build after the goalie/injury window (about 2:30 PM PT) as CLA-804 specified.

### Combo multiplier efficiency (NCAAB reference proxy, all splits)

| Legs | Mean fair multiplier (holdout) | Test all-hit | Test net $ P&L | Holdout all-hit | Holdout net $ P&L | Train net $ P&L |
|---:|---:|---:|---:|---:|---:|---:|
| 2 | 1.108 | 0.8889 | -0.0214 | 1.0000 | +0.1005 | +0.0459 |
| 3 | 1.166 | 0.8519 | -0.0158 | 1.0000 | +0.1548 | +0.0210 |
| 4 | 1.228 | 0.8519 | +0.0333 | 0.8824 | +0.0694 | +0.0076 |
| 5 | 1.293 | 0.7778 | -0.0072 | 0.7647 | -0.0271 | -0.0115 |
| 6 | 1.362 | 0.7407 | -0.0056 | 0.6471 | -0.1358 | +0.0498 |
| 8 | 1.515 | 0.6667 | -0.0040 | 0.4706 | -0.3061 | +0.0049 |
| 10 | 1.682 | 0.5385 | -0.1082 | 0.4375 | -0.2872 | -0.0499 |
| 12 | 1.881 | 0.4400 | -0.1985 | 0.3750 | -0.3206 | +0.0654 (n=4) |
| 16 | 2.315 | 0.4400 | -0.0141 | 0.3333 | -0.2560 | — (no 16-leg train slips) |

NCAAB 4-leg is the only consistent split pattern (positive net P&L train/test/holdout, hit 0.79/0.85/0.88), but t is only 0.57/0.40/0.71 and n is 48/27/17; it is a **nominated forward shadow calibration test**, not live evidence. Other sports do not replicate cleanly (NFL 3-leg test +0.0393 but holdout −0.230; NHL 4-leg test +0.0498 but holdout −0.175). Longer tickets consume multiplier efficiently on paper (16-leg fair multiplier ~2.3–2.6x) but all-hit probability and dollar returns deteriorate; 100x/250x/500x/1000x targets require at least 29/34/39/43 legs at the best 85c price (and 90/108/122/135 at 95c), far beyond the 16-leg safe cap. **Block 100x+ ladders; do not relax the cap or substitute lower tiers.**

## 5. Pre-bet and post-mortem audit prototype

### Public-data pre-bet audit counts (all 50,022 raw rows)

`prebet_audit` returns `KEEP / REQUOTE / DROP` with reasons: **KEEP 40,576; DROP 7,138; REQUOTE 2,308**. Reason counts: `width_gt_5` 5,288; `stale_quote_requote` 2,308; `yes_prop_below_96c_floor` 2,620; `yes_prop_missing_prot` 2,620; `one_sided_quote_requote` 11. Stale/news/one-sided are `REQUOTE`, not permanent drop; missing PROT/96c floor and structural mismatches are hard drops. The 2,620 YES props fail mandatory gates and are not reselected; the 802 OOS research YES props that would otherwise pass width/fresh/mid (NBA holdout 696; NFL test 106) stay excluded.

### Defect regression fixtures implemented (new tests)

`live_layer_decision` implements the CLA-804 v2 checks and is covered by fixtures for all 14 defects:
- D1 canonical classes (`PROT_FLOOR_YES`, `prot_yes_floor`, `PROT_YES_96` -> `PROT_YES`).
- D2/D3 occurrence time shift −3h; null `start_source` treated as occurrence-derived; pregame block uses `min` clock; zero timestamp missing (D12).
- D4 REPRICE cap after 2 retries (`DROP_REPRICE_LOOP`); D13 tolerance 0.0101 not 0.01.
- D5 HOLD bounded at 5 min or under 10 min to tip (`DROP_STALE`).
- D6 NCAAB live-ticket block; D7 Out/Doubtful block and Questionable flag; D8 MLB injury hold; D14 non-core returns `BLOCK_RULE_SPORT` instead of raising.
- D9/D11 flags: `SHARP_CHANGE_UNKNOWN` unless a real `sharp_change_ts` exists; `SHARP_STALE` if change older than 10 min; steam/rebuy flags; D10 `p_leg = min(ask_submit, first_wave_price)`.

### Shadow output schemas

**Leg schema `cla831.postmortem.v1`** (actual row from 2026-11-01 NCAAB test):

```json
{
  "schema": "cla831.postmortem.v1",
  "sport": "NCAAB",
  "date": "2026-11-01",
  "game": "NCAAB:26NOV01NDVILL",
  "ticker": "KXNCAAMBSPREAD-26NOV01NDVILL-ND9",
  "side": "no",
  "leg_type": "game_team",
  "class_canon": "ALT_SPREAD_NO",
  "ask": 0.94,
  "bid": 0.90,
  "mid": 0.92,
  "p_leg": 0.92,
  "width_c": 4.0,
  "quote_age_min": 30.0,
  "fresh_ok": true,
  "width_ok": true,
  "two_sided": true,
  "prot_ok": true,
  "yes_prop_floor_ok": true,
  "prebet_action": "KEEP",
  "prebet_reasons": [],
  "selected": true,
  "selection_effect": "none_shadow_only",
  "would_order": false,
  "fee": 0.003948,
  "y": 1.0,
  "d": 0.056052,
  "failure_labels": []
}
```

**Ticket schema `cla831.ticket_postmortem.v1`** adds: `platform` (`kalshi`/`dabble`), `leg_count` (16 exactly for Dabble; <=16 for Kalshi), `protected_picks`, `auto_cash_out` (must be `false`), `stake_dollars` (plain dollars), `product_ask`, `product_mid`, `ticket_fee`, `mult_fair = 1/product_ask`, `selection_effect`, `would_order=false`, `outcome_hit`/`y`, `d` (sized dollar P&L), and `failure_labels`. All records are shadow-only; `would_order` is always false.

### Prototype pseudocode (full code in `analyze.py`)

```python
# 1) live/config audit (fixtures above)
def live_layer_decision(rec):
    if rec.sport not in CORE6: return BLOCK_RULE_SPORT
    if rec.sport == "NCAAB" and rec.live_ticket: return BLOCK_RULE_NCAAB
    if rec.v21_action != "PASS": return rec.v21_action
    tip = min(sched, espn, oddsapi, occ - 3h if occ_source not commence else occ)
    if tip is None or now >= tip: return BLOCK_INPLAY
    if quote_age_s > 60: return HOLD (bounded) / DROP_STALE
    if abs(ask_submit-ask_build) > 0.0101:
        return REPRICE unless reprice_n >= 2 -> DROP_REPRICE_LOOP
    if cls == PROT_YES and (ask < .96 or bid < .30): return REPRICE
    if own_status in OUT/DOUBTFUL: return BLOCK_OWN_STATUS
    if cls in (PROT_YES, PROP_CEILING_NO) and inj_age > 15m: return HOLD_REFRESH
    return KEEP with flags (sharp/steam/news/status)

# 2) postmortem leg / ticket
def prebet_audit(row): hard_drop | requote | width_drop | KEEP
def ticket_postmortem(legs, platform, stake_dollars=1.0):
    validate_combo_rules(protected_picks=True, *PROT/96c, exact 16 for Dabble,
                         auto_cash_out=False, one sport/date, independence)
    return cla831.ticket_postmortem.v1 with p_ticket=prod(ask), fee=.07*P*(1-P)
```

## 6. Fix recommendations and priority impact

1. **First: fix the clock and class-name bugs, then audit before betting.** D1/D2/D3 affect every *PROT leg and in-game state; implement canonical class mapping, `occ - 3h` with null-source routing, fail-closed missing clock, and a prebet audit that stores `tip_src`, `cls_canon`, `ask_build`, `ask_submit`, `quote_ts`, flags, and `would_order=false`. This protects the mandatory `Protected Picks` + `*PROT`/96c gates and prevents in-play tickets.
2. **Protected star floors / right-tail breakouts.** Maintain `*PROT`+96c floor; the public missing-PROT YES research rows (NBA holdout hit 0.912, NFL test 0.943) cannot be admitted. No right-tail breakout evidence exists in the embedded settled data; keep watching as a shadow cell, not a rule.
3. **Tail-total NO vs alt-spread NO boosters.** Prefer independent tail-total NO over alt-spread NO for forward shadow tracking in NBA/NCAAB (better calibration, though still not t>=3 and negative after fee); enforce max 2/game, max 1 game-level/game; do not cross-sport pool.
4. **Dabble 16-leg accuracy.** Keep mid/no-vig two-sided anchor and exact 16-leg validation; block on HOLD until fetch clears; NHL build window after goalie/injury update. Proxy hit rates 20–44% are not promotion-grade; no threshold fix raised matched 16-leg hits.
5. **Combo multiplier efficiency.** Keep 4-leg NCAAB proxy as the leading forward shadow candidate (`<1` significantly positive; `t~0.4–0.7`), and track 2–4-leg lengths separately by sport; block 100x/250x/500x/1000x ladders under 16-leg cap. Do not chase multiplier by adding legs.
6. **Pre-bet/post-mortem audit.** Record every candidate leg/ticket in immutable shadow JSONL with `selection_effect=none_shadow_only`, `would_order=false`; join settlements in postmortem; tag failure labels (`WIDE_MISS`, `STALE_MISS`, `LOW_MID_MISS`, `PROT_GATE_MISS`, `PASSED_WINNER`, clock/status flags). Review the audit's D1–D14 fixtures before any production change.

## 7. Promotion criteria and next tests (nothing promoted here)

- **Forward promotion bar:** `t >= 3.0` on unique settled legs/tickets with game- and date-clustered SEs, reporting the larger SE; positive mean dollar profit after fee; both early/late halves same sign; calibration gap `|hit - mean_p| <= 0.01`, ECE <=0.015, Brier no worse than sport baseline; sample minimums `>=200` legs / `>=20` dates / `>=50` games or `>=100` tickets / `>=20` dates. No optional stopping and no cross-sport pooling.
- **Preregistered next shadow tests:** (a) canonical-class/clock/prebet audit on the next ≥3 slates (REPRICE <5%; all occurrence rows labelled `occ_minus_3h`); (b) C4 HOLD-and-fetch only, never archive-age gate; (c) NCAAB 4-leg vs 5-leg combo proxy, per-sport only, measured on frozen rule; (d) tail-total NO vs alt-spread NO calibration watch; (e) actual Dabble odds/settlement postmortem (Kalshi proxy cannot promote Dabble); (f) protected star floor / right-tail breakout shadow cells with actual *PROT coverage. Kill any cell that fails calibration or t<3 at its preregistered checkpoint.
- **No live use without Blaine's approval.** The 14 defect fixes and candidate rule changes are research findings requiring owner review; no production code was edited.

## 8. Risks and limitations

- Prior settled replay totals are from the embedded CLA-804 report because the named derived exports/JSONL files were absent; I could not re-audit row-level j773 records or reproduce the 116-ticket replay from raw files. The public dataset has no placed-ticket IDs, RFQ fills, injury snapshots, sharp-book change stamps, or occurrence-vs-start fields; clock/status/C4/D1–D14 are therefore fixture-tested from the prior specification, not re-estimated on production rows.
- Public postmortem is an 85–95c Kalshi-proxy ticket construction, not actual placed tickets or combo quotes; no same-game correlation, actual combo fee, or fill haircut is modeled beyond single-ticket fee on product ask. Product-of-leg-asks assumes independence and understates loss under positive correlation.
- `*PROT` and 96c floor have zero coverage in the public file; all YES props fail mandatory PROT, so any signal there is research-only.
- NCAAB is research-only; NBA/NHL lack train data; NFL/NCAAF train samples are small cluster counts; MLB is absent. Multiple variants were inspected (738 ledger rows), so forward tests must treat these as hypotheses and not recycle thresholds post hoc.
- Dollar P&L uses a $1.00 shadow stake; production caps/fill sizes and `Protected Picks` insurance payout are not observed or approved.

## 9. Reproduce

From `/home/node/Projects/daex-cloud-bundles`:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B outputs/daexretry1_00-cla-831/analyze.py
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s outputs/daexretry1_00-cla-831 -p 'test_*.py' -v
```

Files in `outputs/daexretry1_00-cla-831/`: `report.md`, `analyze.py`, `test_analyze.py`, `variant_ledger.csv` (738 rows: 20 leg variants, 7 Kalshi 5-leg ticket variants, 5 Dabble proxies, 9 multiplier sizes; all splits/sports; zero MLB rows). No `__pycache__`, database access, network, orders, or git mutations.
