# GB200-034-R3 — NCAAF B_nearlocks (Refill Pass 3)

**Lane:** GB-200 zero-miss, NCAAF B_nearlocks (NCAAF only; never pooled). **Pass:** refill pass 3. **Date:** 2026-12-30 (PT). **Mode:** research only; read-only inputs; no bets, no orders, no DB access/writes, no live-system edits, no git changes.

New versioned report (`00_FBQ-GB200-034-R3_ncaaf_B_near.md`; not git-tracked before this pass). Earlier 034 reports (`GB200-034.md`, `00_FBQ-GB200-034-R2_ncaaf_B_near.md`), other NCAAF lane reports (033-R2, 035-R2, 036-R2, 038-R2, 039-R2), NBA/NHL near-lock reports, and prior sweep/variant ledgers (033, 033-R1, 034 first pass/R1/R2, 039) were read for dedup and red-team only; none were modified.

## Summary

- **What R3 added.** 307 **new** NCAAF variants: **204 Kalshi 85–95** (ask-rung × Spread side × team position × line band × new 2026 schedule team-strength / rank / division / week / site), **97 historical 2023–2024 closing-moneyline** (new contexts and cuts), **6 export fill-price** variants. Exact mask dedup excluded 1,063 prior Kalshi masks (17 new cells matched prior exact masks), 8 prior historical masks, and 1 prior export mask; 423 Kalshi / 25 historical / 3 export cells were skipped as n < 50 / 10 / 5. **Cumulative 034 lane variants = 1,147 prior + 307 new = 1,454.**
- **Kalshi 2026 still has zero 97c+ quotes.** `kalshi_legs_85_95.csv.gz` NCAAF: **10,816 legs, 58 slates, 1,306 games (2026-08-27..2026-11-28)**; ask is capped at 0.95 in this extract, **0 rows have ask >= 0.97 on every slate**; **0 official holdout rows** (date >= 2026-12-28).
- **Kalshi new-variant result:** **0 of 204** new Kalshi variants pass BH q=0.10 or Bonferroni under the conservative gate `p_cons = max(game-cluster p, date-cluster p, binomial p)`; 79 are fold-stable; **0 discovery pass**. All 204 are **NOT CONFIRMED**. Several new cells hit 97–100% at 95c but fail multiplicity (within-family BH q = 0.49–0.68; Bonferroni 1.0) and have no holdout. Under a combined-with-prior BH sensitivity (2,287 prior p-values of mixed definitions), 6 new Kalshi cells pass BH but **0 pass Bonferroni**; treat those as sensitivity only, not confirmed.
- **Schedule mechanism + red-team of R2 top candidate (unchanged verdict).** Joined all 10,816 Kalshi rows to the 2026 point-in-time schedule (ET dates; strictly-prior team features non-null for **6,381 / 6,463 team legs = 98.7%**). R2 top candidate `ask==0.95 & Spread & side=no & team_pos=first & famlegs>=7 & line<=14`: **116/116 = 100.0%** at 0.950 (edge +5.00pp), 22 dates / 93 games, 3/3 folds +5.00pp, one-leg-per-game **93/93** (exact p=0.0085), leave-one-date-out min +5.00pp, leave-one-game-out min +5.00pp. Mechanism: 82.8% of the selected teams are weaker by prior win rate (mean team win rate 0.432 vs opponent 0.667; mean prior margin −1.29 vs +9.90), 93.96% conference games, 98.28% FBS-vs-FBS. Actual cushion (`line − team win margin`) has **min +1, p10 +10.5, median +25**; **0 cases** where the team won by more than its ticker threshold. Closest wins: AUB beat UGA by 3 vs line 4, TROY beat JMU by 3 vs line 4, TEM beat MEM by 4 vs line 5. Verdict stays **INCONCLUSIVE (no 2026 holdout; fails Bonferroni; date-cluster p=0.0014, binomial p=0.0026)**.
- **Schedule strength does not beat quote-family depth.** Adding `team_wp < opp_wp` to the same ask-95 / away / line<=14 slice gives **130 legs, 127 hits = 97.69%** at 0.950 (+2.69pp; folds +0.12 / +5.00 / +2.37pp), 19 dates / 111 games, one-leg-per-game 108/111 (98.1%); it fails discovery (p_cons 0.106; BH q 0.68). The 3 misses are all `famlegs<7` (EIUWEBB famlegs 3, DAYBUT famlegs 1, MURRINST famlegs 4); with `famlegs>=7` it is 96/96 (100%) but that is a subset of the prior R2 candidate. The observed separator is the quote-family depth condition (`famlegs>=7`), not the schedule-strength feature; schedule strength explains the mechanism but does not improve separation.
- **Does price reflect it? No at 0.95; yes/overpriced at 0.93–0.94.** For `Spread & side=no & away & line<=14`, hit vs ask by rung: **ask 0.95: 164/168 = 97.62% (edge +2.62pp)**; ask 0.94: 138/154 = 89.61% (**−4.39pp**); ask 0.93: 150/163 = 92.02% (**−0.98pp**); ask <=0.92: 1,016/1,171 = 86.76% (**−1.83pp**). With `team_weaker & famlegs>=7`: ask 0.95 **96/96 = 100% (+5.00pp)**, ask 0.94 81/92 = 88.04% (**−5.96pp**), ask 0.93 85/94 = 90.43% (**−2.57pp**), <=0.92 541/616 = 87.82% (**−1.00pp**). The same situation at 0.93–0.94 is a clear AVOID cell: n=237, hit 88.61% vs price 93.49% (**−4.88pp**; folds F1 −4.58, F2 +1.49, F3 −11.89pp; 2/3 negative; p_cons 0.113; NOT CONFIRMED, but operationally useful as a price-reflection warning).
- **New 80–95% band candidate (discovery only, no holdout):** `ask<=0.92 & Spread & side=no & team_pos=home & team_wp<=0.33 & line 11–14` — **n=75, 73 hits = 97.33%** at mean ask **0.8877** (edge **+8.56pp**), folds +7.62 / +7.24 / +10.96pp (3/3), p_cons 0.032, BH q 0.62, Bonferroni 1.0 → **NOT CONFIRMED**.
- **Historical 2023–2024 new contexts:** 97 new variants; **10 pass BH q=0.10, 0 pass Bonferroni, 8 confirmed temporal** (both 2023 and 2024 hit ≥97% with positive edge). All 8 are subsets/refinements of the prior R2 confirmed `fair>=0.90 & favourite ranked` (123/123) and are not independent confirmation. Best new rows: `fair>=0.900 & fav_ranked & opponent unranked` **120/120 = 100%** at fair 0.9409 (+5.91pp; 2023 74/74, 2024 46/46; BH q 0.030, Bonferroni 0.063 fails); `fair>=0.900 & fav_ranked & FBS-vs-FBS` **114/114** at 0.9390 (+6.10pp; 71/71 and 43/43; Bonferroni 0.072 fails); `fair>=0.910 & fav_ranked` **111/111** at 0.9442 (+5.58pp; 71/71 and 40/40; Bonferroni 0.162 fails). Red-team of the R2 rule: leave-one-date-out min **+5.90pp**, leave-one-game-out min **+5.94pp**, week<=4 60/60, week>=5 63/63, only 4 wins by ≤3 points, median win margin 28 points. **Book-odds temporal evidence only; not 2026 Kalshi and not an executable price.**
- **Holdout:** main Kalshi extract **0** rows >= 2026-12-28; `real_distinct_legs` cfb **0** rows >= 2026-12-28 (68 rows total, 4 dates, 0 at >=0.95 or >=0.97; unchanged). Supplemental export has only the same single settled holdout game already reported in R1/R2: 2026-12-29 ET HOU-ORE, **9 distinct settled legs, 9/9 hit, mean fill 0.8748**; 5 distinct legs on 2026-12-30 are unfinalized; 0 settled at fill >=0.94 or >=0.97. **No rule is CONFIRMED on holdout.**
- **Near-lock supply per slate (Kalshi 2026):** quoted ask >=0.97 = **0.00 / slate**; R2 near-lock rule = **2.00 / slate** (116 total; 22 active slates, 5.27 / active, max 20); R3 schedule-strength rule = **2.24 / slate** (130; 19 active, 6.84 / active, max 21; 97.69% hit); R3 schedule + famlegs>=7 = **1.66 / slate** (96; 19 active, 5.05 / active, max 15; 100%); R2 80–92 band rule = **7.93 / slate** (460; 24 active, 19.17 / active, max 94). Historical closing fair>=0.97 = **2.16 / active slate** (41 games over 19 active slates, median 1, max 12); fair>=0.90 & favourite ranked = **2.62 / active slate** (123 over 47 active slates, max 12).

## Data and method

- **Sport:** NCAAF only (`NCAAF` in Kalshi; `cfb` in real distinct; NCAAF lake). No pooling across sports.
- **Kalshi universe A (primary):** `research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz`, NCAAF, real asks 0.85–0.95: 10,816 legs, 58 slates, 1,306 games, 2026-08-27..2026-11-28. Folds: F1 2026-08-27..10-17; F2 2026-10-20..11-07; F3 2026-11-10..11-28. No row is on/after 2026-12-28.
- **New schedule join (read-only):** existing `join_games_038.csv` mapping (date+game → schedule `game_id`), with the 9 known wrong fuzzy matches fixed (same fixes as 039-R2). `data/lake/sport=ncaaf/table=schedule/season=2026` joined on **ET dates** (`start_date` UTC → America/New_York), never raw UTC date slicing. Team features use **only completed games with kickoff strictly earlier** than the current kickoff: prior win rate, prior mean margin, last-4/last-8 margin, rest days; division, conference, AP rank, week, neutral site, FBS game flag are pregame schedule fields. Coverage: 10,816/10,816 game rows matched; team features non-null 6,381/6,463 team legs (98.7%; 4,353 legs are Total with no team side). Pregame 2026 `ncaaf_games_pit.parquet` spread/total joined where available and tested only in one named diagnostic (`pit_abs_spread_8-14`).
- **New R3 Kalshi variants (204):** new categorical fields: ask rung (eq95/eq94/eq93/le92), team position (away/home), line band (<=7, 8–10, 11–14, >14), `famlegs>=7`, prior team win-rate vs opponent (`team_weaker/stronger/equal`), team/opponent win-rate bins, team-margin sign, division match (FBS/FBS, FBS/FCS, FCS/FBS, FCS/FCS), rank state (team/opp/both/none), week bin, conference/neutral, and pitch spread diagnostic. Grids + 16 named hypotheses; every tested cell is in `ledger_kalshi_new_R3.csv`; exact mask signatures of prior 034 first-pass (436 atoms+pairs), R1 (349) and R2 (268) cells were reconstructed and excluded (1,063 unique prior masks; 17 new cells matched a prior exact mask).
- **Inference:** conservative `p_cons = max(game-cluster p, date-cluster p, exact binomial p vs mean ask)`; cluster by game and by date. Fold stability = n≥15 folds with same edge sign as discovery. BH q=0.10 and Bonferroni α=0.05 within new family; global over all 307 new variants; combined-with-prior sensitivity over 2,287 prior p-values. No synthetic `translated_main_fair` rows; no ROI/EDGE=True claim (gap is hit − real ask in probability points; no maker ROI claim, so maker adverse-selection simulation is not applicable).
- **Verdict rule:** CONFIRMED requires discovery multiplicity pass, fold stability, and holdout n≥10 / hit≥0.97 / edge≥−0.01. A candidate failing discovery multiplicity is NOT CONFIRMED; a discovery pass with no holdout is INCONCLUSIVE. Historical CONFIRMED_TEMPORAL requires 2023 and 2024 each n≥10, hit≥0.97, 2024 edge≥−0.01, plus BH pass; it is explicitly book-odds temporal evidence, not 2026 Kalshi.
- **Historical universe B:** 2023–2024 ESPN closing consensus moneyline (`closing_lines_espn`) joined to `schedule` final scores; 2,542 completed games (2023: 1,458; 2024: 1,084); fair = consensus de-vigged favourite probability; hit = favourite won. Max fair 0.9761; no games at fair>=0.98 or >=0.99. 2023 discovery, 2024 temporal validation. New contexts/cuts (top-10/top-5 ranked favourite, both ranked, ranked × week/site/conf/spread/division, new cuts 0.91/0.935/0.945/0.955/0.965); prior historical exact masks excluded (8).
- **Export universe C:** `research/claude_handoff/real_ticket_legs_export.csv`, NCAAF, ET slate dates converted from UTC timestamps with `America/New_York` (fallback ticker date for missing timestamps): 598 raw rows → 404 distinct ticker+side legs, 379 settled, 108 with fill_mean, 86 with model_prob, 0 conflicts. New fill-price variants: 6 evaluated; holdout scored once at the end (same 2026-12-29 game).
- **Guardrails:** no database opened; no recorders, live models, port 8787, or running processes touched; no credentials read; no bets/orders; no git commit/push. Local compute was lightweight (single process, small parquet/CSV inputs, <512 MB; no heavy offload needed). No prediction dumps created; only compact CSV/JSON/MD/scripts remain. No existing report overwritten.

## Candidate filters

Gap = hit − mean real ask (probability points; not ROI). Fold stability = F1/F2/F3 edges for Kalshi (n≥15 per fold with same sign) or 2023/2024 for historical. Holdout n=0 for all Kalshi rows; 2024 is temporal book-odds validation, not an untouched holdout. "CONFIRMED" on historical rows means temporal replication in book odds only; all R3 new historical confirmations are subsets of the prior R2 rule and fail Bonferroni.

| Sport | Universe / rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---|---|---|
| NCAAF | Kalshi R3: `ask==0.95 & Spread & side=no & away & line<=14 & team_wp<opp_wp & FBS-vs-FBS` | 97 / 100.0% / 0.950 | 3/3 (+5.00 / +5.00 / +5.00pp) | 0 / — / — | **NOT CONFIRMED** (p_cons 0.0069; BH q 0.494; Bonferroni 1.0; no holdout) |
| NCAAF | Kalshi R3: `ask==0.95 & Spread & side=no & away & line<=14 & team_wp<opp_wp & famlegs>=7` | 96 / 100.0% / 0.950 | 3/3 (+5.00 / +5.00 / +5.00pp) | 0 / — / — | **NOT CONFIRMED** (BH q 0.494; subset of R2 candidate; no holdout) |
| NCAAF | Kalshi R3: `ask==0.95 & Spread & side=no & away & FBS-vs-FBS` | 161 / 98.76% (159) / 0.950 | 3/3 (+2.78 / +3.57 / +5.00pp) | 0 / — / — | **NOT CONFIRMED** (p_cons 0.0117; BH q 0.495; Bonferroni 1.0) |
| NCAAF | Kalshi R3: `ask==0.95 & Spread & side=no & away & line<=14 & team_wp<=0.50 & opp_wp>=0.50` | 86 / 100.0% / 0.950 | 3/3 (+5.00 / +5.00 / +5.00pp) | 0 / — / — | **NOT CONFIRMED** (p_cons 0.0121; BH q 0.495; no holdout) |
| NCAAF | Kalshi R3: `ask<=0.92 & Spread & side=no & home & team_wp<=0.33 & line 11–14` | 75 / 97.33% (73) / 0.8877 | 3/3 (+7.62 / +7.24 / +10.96pp) | 0 / — / — | **NOT CONFIRMED** (p_cons 0.032; BH q 0.624; Bonferroni 1.0) |
| NCAAF | Kalshi R3: `ask==0.95 & Spread & side=no & away & line<=14 & team_wp<opp_wp` | 130 / 97.69% (127) / 0.950 | 3/3 (+0.12 / +5.00 / +2.37pp) | 0 / — / — | **NOT CONFIRMED** (p_cons 0.106; BH q 0.680; 3 misses all famlegs<7) |
| NCAAF | Kalshi R3 AVOID: `ask 0.93–0.94 & Spread & side=no & away & line<=14 & team_wp<opp_wp` | 237 / 88.61% (210) / 0.9349 | 2/3 negative (−4.58 / +1.49 / −11.89pp) | 0 / — / — | **NOT CONFIRMED** (AVOID; p_cons 0.113; BH q 0.680) |
| NCAAF | Kalshi R3 AVOID: `ask<=0.92 & Spread & side=no & home & week 5–9` | 1,063 / 83.82% (891) / 0.8862 | 2/2 tested negative (−3.20 / −7.32pp) | 0 / — / — | **NOT CONFIRMED** (AVOID; p_cons 0.019; BH q 0.624) |
| NCAAF | Kalshi R2 carryover red-team: `ask==0.95 & Spread & side=no & team_pos=first & famlegs>=7 & line<=14` | 116 / 100.0% / 0.950 | 3/3 (+5.00 / +5.00 / +5.00pp); one-leg/game 93/93; LODO min +5.00; LOGO min +5.00 | 0 / — / — | **INCONCLUSIVE** (no holdout; R2 BH q 0.070, Bonferroni fail; date-cluster p 0.0014) |
| NCAAF | Historical R3: `fair>=0.900 & favourite ranked & opponent unranked` | 120 / 100.0% / 0.9409 | 2023: 74/74, fair 0.942; 2024: 46/46, fair 0.939 | 46 / 100.0% / 0.9390 | **CONFIRMED** temporal book odds only (BH q 0.030; Bonferroni 0.063 fail; subset of prior rule) |
| NCAAF | Historical R3: `fair>=0.900 & favourite ranked & FBS-vs-FBS` | 114 / 100.0% / 0.9390 | 2023: 71/71, fair 0.941; 2024: 43/43, fair 0.936 | 43 / 100.0% / 0.9360 | **CONFIRMED** temporal book odds only (BH q 0.030; Bonferroni 0.072 fail; subset of prior rule) |
| NCAAF | Historical R3: `fair>=0.910 & favourite ranked` | 111 / 100.0% / 0.9442 | 2023: 71/71, fair 0.944; 2024: 40/40, fair 0.945 | 40 / 100.0% / 0.9446 | **CONFIRMED** temporal book odds only (BH q 0.041; Bonferroni 0.162 fail; subset of prior rule) |
| NCAAF | Historical R3: `fair>=0.900 & favourite ranked & favourite home` | 92 / 100.0% / 0.9432 | 2023: 55/55, fair 0.945; 2024: 37/37, fair 0.941 | 37 / 100.0% / 0.9408 | **CONFIRMED** temporal book odds only (BH q 0.072; Bonferroni 0.434 fail) |
| NCAAF | Historical R2 carryover red-team: `fair>=0.90 & favourite ranked` | 123 / 100.0% / 0.9403 | 2023: 76/76; 2024: 47/47; LODO min +5.90; LOGO min +5.94; week<=4 60/60; week>=5 63/63 | 47 / 100.0% / 0.9386 | **CONFIRMED** temporal book odds only (prior R2; not 2026 Kalshi) |
| NCAAF | Export R3: `fill_mean>=0.91` | 21 / 80.95% (17) / 0.9248 | n/a (pre-holdout dates) | 2 / 100.0% / 0.9317 (same HOU-ORE game) | **INCONCLUSIVE** (descriptive; edge −11.5pp pre-holdout; holdout 1 game) |
| NCAAF | Export holdout reference: settled distinct holdout legs | — | — | 9 / 100.0% / 0.8748 | **INCONCLUSIVE** (one game, same rows reported in R1/R2) |

*Full candidate rows and all 8 confirmed historical cells are in `candidate_filters_R3.csv` and `ledger_historical_new_R3.csv`. Kalshi ask>=0.97 is absent by extract construction, so no quoted 97c+ cell exists.*

## Near-lock counts per slate

### 2026 Kalshi NCAAF 85–95 (58 slates; 10,816 legs; 1,306 games)

| Count basis | Total legs | Mean / slate | Active slates | Mean / active slate | Median / slate | Max / slate |
|---|---:|---:|---:|---:|---:|---:|
| Quotes ask >= 0.97 (observed) | 0 | 0.00 | 0 | — | 0 | 0 |
| Quotes ask == 0.95 | 914 | 15.76 | 43 | 21.26 | 2 | 148 |
| R1 candidate `eq95 & famlegs>=10` | 103 | 1.78 | 20 | 5.15 | 0 | 21 |
| R2 candidate `eq95 & Spread & side=no & away & famlegs>=7 & line<=14` | 116 | 2.00 | 22 | 5.27 | 0 | 20 |
| R3 schedule rule `eq95 & Spread & side=no & away & line<=14 & team_weaker` | 130 | 2.24 | 19 | 6.84 | 0 | 21 |
| R3 schedule + `famlegs>=7` (100% hit, 96/96) | 96 | 1.66 | 19 | 5.05 | 0 | 15 |
| R3 wider schedule `eq95 & Spread & side=no & line<=14 & team_weaker` | 198 | 3.41 | 22 | 9.00 | 0 | 30 |
| R3 AVOID `ask 0.93–0.94 & Spread & side=no & away & line<=14 & team_weaker` | 237 | 4.09 | 25 | 9.48 | 0 | 31 |
| R2 80–92 band `ask<=0.92 & Spread & team_pos=first & famlegs>=10` | 460 | 7.93 | 24 | 19.17 | 0 | 94 |

**How many 97%+ near-lock legs per slate:** **0 quoted** at ask>=0.97. Fitted near-lock rules give about **2.0 per slate on all 58 slates** (5.3 per active slate; max 20) for the R2 rule, **2.2 per slate** (6.8 active; max 21) for the R3 schedule-strength rule at 97.69% hit, and **1.7 per slate** (5.1 active; max 15) for the 100%-hit 96-leg schedule+famlegs subset. The broader 80–92 band adds about **7.9 per slate** (19.2 active; max 94) at ~95.2% hit (R2).

Top slates (counts; hits in parentheses where relevant; full per-slate file `per_slate_kalshi_NCAAF_R3.csv`):

| Slate | ask==0.95 | R2 rule n (hits) | R3 schedule n (hits) | R3 wider schedule n (hits) | R3 schedule + famlegs>=7 n (hits) | R2 80–92 band n |
|---|---:|---:|---:|---:|---:|---:|
| 2026-11-21 | 148 | 13 (13) | 16 (16) | 19 (19) | 13 (13) | 49 |
| 2026-11-14 | 90 | 10 (10) | 11 (10) | 17 (16) | 6 (6) | 23 |
| 2026-10-03 | 80 | 8 (8) | 13 (13) | 18 (18) | 5 (5) | 49 |
| 2026-10-17 | 91 | 11 (11) | 14 (13) | 25 (23) | 11 (11) | 94 |
| 2026-11-07 | 101 | 10 (10) | 13 (13) | 18 (17) | 10 (10) | 31 |
| 2026-10-31 | 92 | 13 (13) | 15 (15) | 21 (21) | 11 (11) | 40 |
| 2026-10-24 | 118 | 20 (20) | 21 (21) | 30 (28) | 15 (15) | 41 |
| 2026-10-10 | 66 | 10 (10) | 11 (10) | 17 (16) | 9 (9) | 44 |

### Historical closing consensus (NCAAF 2023–2024, 2,542 completed games)

| Rule | Games | Active slates | Mean / active slate | Median / active | Max / slate | Hit / fair |
|---|---:|---:|---:|---:|---:|---:|
| `fav_prob >= 0.97` | 41 (2023: 17; 2024: 24) | 19 | 2.16 | 1 | 12 | 100.0% / 0.9743 |
| `fav_prob >= 0.95` | 117 (2023: 67; 2024: 50) | 39 | 3.00 | 2 | 15 | 100.0% / 0.9652 |
| `fav_prob >= 0.90 & favourite ranked` | 123 (2023: 76; 2024: 47) | 47 | 2.62 | 2 | 12 | 100.0% / 0.9403 |
| `fav_prob >= 0.90 & top-10 ranked favourite` | 65 (2023: 41; 2024: 24) | 37 | 1.76 | 1 | 6 | 100.0% / 0.9435 |

Historical market max fair is 0.9761: true 97–99% book-odds near-locks are scarce (~2.2 per active slate at fair>=0.97). No consensus games at fair>=0.98 or >=0.99.

### Supplemental export / real legs

- Real distinct cfb: 68 legs across 5 dates, max price 0.94, 0 at >=0.95, 0 at >=0.97, 0 holdout (unchanged from R1/R2; no new real-leg variants tested at n<50).
- Export NCAAF: 404 distinct ticker+side legs, 379 settled, 108 with fill_mean, 86 with model_prob. Pre-holdout `fill_mean>=0.94`: 6 legs on 2 dates (5 on 2026-11-03, 1 on 2026-11-28); pre-holdout `model_prob>=0.95`: 0; 0 at fill>=0.97. (Holdout has 6 distinct at model_prob>=0.95: 3 on 2026-12-29 and 3 on 2026-12-30.)
- Holdout slates: 2026-12-29 ET: 9 distinct legs (1 game, HOU-ORE), 9 settled, 9/9 hit, mean fill 0.8748, 0 at fill>=0.94, 0 at >=0.97, 3 at model_prob>=0.95. 2026-12-30: 5 distinct legs (2 games), 0 settled (unfinalized). Same rows already reported in R1/R2.

## Red-team details

- **R2 top candidate (`eq95 & Spread & side=no & first & famlegs>=7 & line<=14`):** 116 legs, 116 hits (100%), mean ask 0.950. 22 dates / 93 games; top-date share 17.2% (2026-10-24), drop-top-date edge +5.00pp; leave-one-date-out min +5.00pp; top-game share 2.6% (UVASMU), drop-top-game edge +5.00pp; leave-one-game-out min +5.00pp; one-leg-per-game (highest line/ask) 93/93 = 100% (exact p=0.0085); game-level all-legs-hit rate 100%. Schedule mechanism: 116/116 match team features; 82.8% team_weaker; mean team win rate 0.432 vs opp 0.667; mean team prior margin −1.29 vs opp +9.90; FBS-vs-FBS 98.3%; conference 94.0%; mean week 8.86. Margin-of-safety: min cushion +1, p10 +10.5, median +25, max +64; 0 legs where team won by more than its ticker threshold; 12.1% of teams won outright, always by less than the line (closest AUB 3 vs line 4, TROY 3 vs line 4, TEM 4 vs line 5). **Conclusion:** robust against date/game concentration and mechanically safe in-sample, but no 2026 holdout, Bonferroni fail, and the R2 BH pass was borderline (q 0.070); stays **INCONCLUSIVE**, not deployable as confirmed.
- **R3 schedule-strength variants:** `team_weaker` is descriptive, not a cleaner separator. The 130-leg version adds 34 `famlegs<7` legs and 3 misses (all famlegs<7); the famlegs>=7 subset is 96/96 and overlaps the R2 116-leg candidate. Do not treat schedule strength as independent confirmation of the R2 rule.
- **Price reflection:** the 0.95 ask rung is uniquely high-hit in-sample (97.6–100% across the near-lock slices) while the same situation at 0.93–0.94 is calibrated/overpriced (88–91% hit; negative edge). This is consistent with a near-lock price ceiling / stale or shallow ask at the top of the extract, not with a broad mispricing across the band. The 0.93–0.94 cell is an AVOID flag (edge −4.9pp overall), but it fails fold sign (2/3 negative) and multiplicity; label NOT CONFIRMED.
- **Historical R2 confirmed rule:** red-team splits: 47 dates; LODO min +5.90pp; LOGO min +5.94pp; week<=4 60/60 and week>=5 63/63; home favourite 83/83 and away favourite 40/40; 4 wins by ≤3 points, 12 by ≤7; minimum favourite win margin 1 point, median 28. Replicates across both seasons and all splits, but all R3 new historical confirmations are subsets of this rule (shared rows), so they add refinement, not independent confirmation; Bonferroni fails on every new historical cell.
- **Export:** new variants all show negative or flat pre-holdout edge (fill_mean>=0.91: −11.5pp; fill_mean>=0.88: −3.8pp; spread|fill>=0.90: 5/8 = 62.5% vs 90.5c, −28pp; total|side=yes|fill>=0.90: 20/22 = 90.9% vs 92.1c, −1.2pp) and no multiplicity pass. Holdout is the same single HOU-ORE game; the frozen `fill_mean>=0.91` rule scores 2/2 and `fill_mean>=0.88` 5/5 on it, which is one-game noise, not confirmation.

## Holdout detail

- **Official cutoff:** slate date on/after 2026-12-28 ET. Main Kalshi 85–95 max date 2026-11-28: **n=0**. `real_distinct_legs` cfb max placed_date 2026-12-26: **n=0**.
- **Supplemental export:** 2026-12-29 ET HOU-ORE is the only settled holdout game: 14 distinct legs total across 2026-12-29/30, 9 settled (all hit, mean fill 0.8748, max fill 0.95), 5 unfinalized on 2026-12-30. This is the **same game/rows already reported in R1 and R2**, not fresh evidence. Because it is one game and has 0 rows at fill>=0.94 or >=0.97, it cannot confirm or reject any Kalshi candidate.
- **Frozen scoring:** candidates frozen in `frozen_manifest_R3.json` before the final holdout read; Kalshi candidates all have holdout n=0; historical 2024 is temporal book-odds validation, not an untouched holdout; export holdout gives only 2/2 or 5/5 on the one game. **CONFIRMED on holdout = 0.**

## Multiple-testing ledger and files

- **New R3 variants:** **307 total = 204 Kalshi + 97 historical + 6 export.**
  - Kalshi: 204 tested after 423 small-n and 34 internal duplicates and 17 prior-exact masks excluded; within-family BH(cons) pass **0**, Bonferroni pass **0**, fold-ok 79, discovery pass **0** (0 KEEP, 0 AVOID). Combined-with-prior-p sensitivity: 6 BH pass, 0 Bonferroni; global-over-307 BH pass 0 for Kalshi.
  - Historical: 97 tested after 25 small-n and 8 prior-exact excluded; BH(cons) pass **10**, Bonferroni pass **0**, discovery pass **10**, CONFIRMED_TEMPORAL **8**, NOT_CONFIRMED 68, INCONCLUSIVE_SMALL 21. Global-over-307 BH pass 3 (all historical; q≈0.094), Bonferroni pass **0**.
  - Export: 6 tested after 3 small-n, 1 prior-exact, 1 internal duplicate; BH(cons) pass **0**, Bonferroni **0**; 5 INCONCLUSIVE_DESCRIPTIVE, 1 NOT_CONFIRMED_SMALL_N.
  - Prior 034 counts included in combined sensitivity: first pass 436 Kalshi + 4 historical; R1 349 Kalshi + 29 real; R2 268 Kalshi + 54 historical + 7 export = **1,147**. Cumulative 034 tracked = **1,454**.
- **Work dir:** `research/freebuff_runs/00_FBQ-GB200-034-R3_ncaaf_B_near_work/`
  - `gb200_034_r3_ncaaf_nearlocks.py`, `run.log`
  - `ledger_kalshi_new_R3.csv` (204), `ledger_historical_new_R3.csv` (97), `ledger_export_R3.csv` (6), `variant_ledger_034R3.csv` (307 with global/combined multiplicity)
  - `candidate_filters_R3.csv`, `frozen_manifest_R3.json`, `holdout_summary_R3.json`, `summary_034R3.json`
  - `redteam_R3.csv`, `redteam_mechanism_R3.csv`, `redteam_historical_R3.csv`, `redteam_price_reflection_R3.csv`, `redteam_r2_candidate_closest_rows.csv`
  - `reference_segments_R3.csv`, `per_slate_kalshi_NCAAF_R3.csv`, `per_slate_historical_R3.csv`, `per_slate_export_NCAAF_R3.csv`, `top_slates_R3.csv`
  - `missing_rows_r2_candidate_misses.csv` (empty), `missing_rows_r3_a_misses.csv`, `missing_rows_r3_b_misses.csv`, `missing_rows_r3_c_misses.csv` (empty)
  - `report_034R3.md` (copy of this report)
- **Disk hygiene:** no raw prediction CSV/parquet dumps were created; only compact ledgers/JSON/CSV/MD/scripts remain. No shared input parquet or other study file was deleted or modified.

## Practical read-out for the 4:30 AM ladder

1. **Quoted 97c+ NCAAF near-locks still do not exist in the Kalshi 85–95 extract:** 0 quote rows at ask>=0.97 on all 58 slates; the extract tops out at 0.95. The near-lock status has to come from the situation filter.
2. **Near-lock shortlist (discovery only, no holdout):** R2 rule `ask==0.95 & Spread & side=no & away (first ticker team) & famlegs>=7 & line<=14` — 116/116 hit, 22 dates / 93 games, one-leg-per-game 93/93, ~2.0 legs/slate (5.3 per active slate, max 20). Treat as **INCONCLUSIVE**, not confirmed. The R3 schedule-strength version (`team_wp < opp_wp`) hits 97.69% on 130 legs but adds 3 famlegs<7 misses and fails discovery; do not replace famlegs>=7 with schedule strength.
3. **Price warning:** at 0.93–0.94, the same Spread-side-no / away / line<=14 situation hit only 88.6–89.6% vs 93–94c (edge −4.4 to −6.2pp), and with `team_weaker` it is 88.6% vs 93.49c (−4.88pp). Avoid treating 0.93–0.94 in this family as near-locks.
4. **80–95% band new list:** `ask<=0.92 & Spread & side=no & home & team_wp<=0.33 & line 11–14` — 97.33% hit (73/75) at 88.77c (+8.56pp), 3/3 folds, but n=75, p_cons 0.032, BH q 0.62, no holdout → **NOT CONFIRMED**; shortlist only.
5. **Historical book-odds reference (not 2026 Kalshi):** ranked favourite with closing fair>=0.90 replicates 123/123 across 2023–2024; new subsets (opponent unranked 120/120 at 0.9409; FBS-vs-FBS 114/114 at 0.9390; fair>=0.91 111/111 at 0.9442) also replicate but are subsets of the same rule and fail Bonferroni. Use as prior/context only.
6. **What would confirm:** 2026–27 live Kalshi NCAAF rows at 0.95–0.99 on/after 2026-12-28 (currently 0 in main extracts) with the frozen R2/R3 rules scored once; until then the near-lock rules remain unconfirmed and the price-reflection edge at the 0.95 rung is only in-sample evidence.
