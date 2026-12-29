# FBQ-AC1228-6 — NBA YES90 winning-construction replication + hold-vs-cash-out EV

- **Verdict:** **NO EDGE** (EDGE=False, deployable_fix=False; confidence=medium-high).
- **Generated:** 2026-12-29T02:10:19.350918+00:00 (research only; no bets, no DB writes, no secrets, Dec 28+ holdout unopened).
- **Scope:** Task 1 win autopsy (D27_NBA_YES90_100X/250X vs 27 Dec 27 losers vs all graded tickets since Nov 10), Task 2 YES90 frozen-rule replication (all available NBA seasons; real-ask F3 primary + synthetic historical diagnostic), Task 3 hold-vs-cash-out EV and pre-registered cash-out rule.

## 0. Strongest counterargument first

The Dec 27 YES90 winners did win with all legs at ≥0.90 and every player prop injury-'Not listed', so the construction clearly can win. But two facts undercut a quick EDGE claim: (1) the two winners were the *smaller* cards (77 and 97 legs); the 500X/1000X cards needed only one extra leg — Trey Murphy III 1+ threes (ask 0.92) — to lose both, and the 1000X also added 16 period totals; (2) across the broader since-Nov-10 placed sample, NBA YES legs in the 0.90–0.95 band hit 90.5% vs 91.9% ask (−1.4pp), and on the full F3 real-ask Dec 2026 panel the frozen YES90 rule makes **negative fee-adjusted ROI vs ask** with CIs that include zero. Winning on one slate is not a construction edge.

## 1. Data, coverage & guardrails

- **Combos source:** `data/real_kalshi_combos.jsonl` read-only; 604 unique graded tickets, 467 graded tickets since 2026-11-10 (deduped latest complete `leg_grades`).
- **F3 real-ask NBA panel:** props 16567 rows / 19 ET dates; game totals 3769 rows / 20 ET dates; combined 21 NBA ET dates (2026-12-03..2026-12-27).
- **F3 coverage gate:** full multi-date `quote_time_log`-derived panels + `results.jsonl` / final scores; no single-date `real_kalshi_combos.jsonl` slice; ET slate dates converted from UTC game start to America/New_York.
- **Historical seasons:** `fs_parlay_legs.parquet` NBA `translated_main_fair` (zero-vig, fair==ask) = 631,421 rows across 2023-24..2025-26; `consensus_main` has **0** NBA YES legs in 0.90–0.98 (main lines only). Historical rows are used for hit-rate / joint-calibration only; **no ROI/EDGE claim** is made from them. `translated_main_fair` count used in ROI/EDGE = 0.
- **Fees:** exact single-leg taker fee `ceil(7*p*(1-p)-1e-12)/100` per $1-face contract; combo entry/close fee uses recorded `0.07*C*p*(1-p)` (verified against D27 close fills).
- **Dual baseline:** executable market ask and vig-free fair (two-sided de-vig mid). **Raw model_p is never treated as truth:** walk-forward Platt calibration on prior F3 dates is reported below.
- **Inference / multiplicity:** game- and date-clustered bootstrap 95% CIs (B=2000); Benjamini-Hochberg across all registered looks.
- **No maker-ROI claim** anywhere; taker-only. No SQLite/database opened. Dec 28+ holdout untouched. No intermediate raw prediction dumps created.

## 2. Task 1 — Win autopsy

### 2.1 The two winners at a glance

- **D27_NBA_YES90_100X:** 77 legs, 63 player props + 9 team totals + 5 game totals; 63 unique players across 11 games; max 12 legs/game; product of pregame asks 0.005643; stake $3.4937; payout if held $466.66.
- **D27_NBA_YES90_250X:** 97 legs, 66 player props + 20 team totals + 11 game totals; 66 unique players across 11 games; max 12 legs/game; product of pregame asks 0.001117; stake $3.4039; payout if held $1060.60.
- **Union:** 99 distinct legs; 75 on both cards. **Side:** {'yes': 99}. **Ask range:** 0.90–0.99 (median 0.93). **Series:** {'KXNBAREBPROT': 40, 'KXNBAASTPROT': 12, 'KXNBAPTSPROT': 5, 'KXNBA3PTPROT': 11, 'KXNBATOTAL': 11, 'KXNBATEAMTOTAL': 20}.
- **Role/minutes certainty:** all 68 player props had `injury_status=Not listed`; cold_start False; history_n ≥ 6; projected minutes 16.3–36.5 (median 31.0); pregame_starter field was null in the D27 model file. **Cushion:** all player props had floor_strike − projection ≤ -2.02 (min -12.41; z ≤ −1.05); cushion bins {'-5..-3': 38, '-3..-2': 16, '<=-5': 14, 'N/A (total)': 31}.
- **Why they won:** the card was a deep-cushion, protected-prop + totals YES ladder (all legs ≥0.90, all player legs injury-clear and high-minute), not a model-edge parlay. It happened to clear every leg on a slate where the 0.90–0.95 NBA band ran hot (+2.8pp); across the broader sample that same NBA YES band is negative (−1.4pp).

### 2.2 The losers (Dec 27, 29 tickets: 2 won, 27 lost)

- 2129 ticket-legs; leg hit rate 0.9202; 45 distinct missed legs.
- **Top missed legs (tickets killed):**

| Missed leg | Sport | Series | Side | Ask | model_p | Tickets killed |
|---|---|---|---|---:|---:|---:|
| `KXNFLRECYDSPROT-26DEC27JACDAL-JACPWASHINGTON11-25` | NFL | KXNFLRECYDSPROT | yes | 0.91 | 0.9082 | 14 |
| `KXNBAGAME-26DEC27OKCHOU-HOU` | NBA | KXNBAGAME | yes |  | null | 9 |
| `KXNFLPASSTDSPROT-26DEC27TENLV-LVFMENDOZA15-1` | NFL | KXNFLPASSTDSPROT | yes | 0.9 | null | 9 |
| `KXNBASPREAD-26DEC27CHAMIA-CHA5` | NBA | KXNBASPREAD | no | 0.86 | null | 7 |
| `KXNBA3PTPROT-26DEC27BKNNYK-BKNTMURPHY25-1` | NBA | KXNBA3PTPROT | yes | 0.92 | 0.9113 | 7 |
| `KXNFLSPREAD-26DEC27SFKC-KC10` | NFL | KXNFLSPREAD | no | 0.85 | null | 6 |
| `KXNHLSPREAD-26DEC27BOSNJ-BOS3` | NHL | KXNHLSPREAD | no | 0.89 | null | 6 |
| `KXNBAREBPROT-26DEC27UTASAC-SACDACUFF5-2` | NBA | KXNBAREBPROT | yes | 0.85 | 0.8115 | 5 |
| `KXNFLPASSTDSPROT-26DEC27SFKC-SFBPURDY13-1` | NFL | KXNFLPASSTDSPROT | yes | 0.88 | null | 5 |
| `KXNFLRECYDSPROT-26DEC27TENLV-LVTTUCKER1-10` | NFL | KXNFLRECYDSPROT | yes | 0.87 | 0.9356 | 5 |
| `KXNBAPRAPROT-26DEC27WASCLE-CLEPWATSON8-10` | NBA | KXNBAPRAPROT | yes | 0.86 | 0.7908 | 4 |
| `KXNBAREBPROT-26DEC27BKNNYK-NYKMBRIDGES25-2` | NBA | KXNBAREBPROT | yes | 0.88 | 0.8513 | 4 |
| `KXNFLRSHYDSPROT-26DEC27SFKC-SFCMCCAFFREY23-30` | NFL | KXNFLRSHYDSPROT | yes | 0.88 | 0.8657 | 4 |
| `KXNFLRECYDSPROT-26DEC27TENLV-TENGHELM84-15` | NFL | KXNFLRECYDSPROT | yes | 0.86 | 0.8491 | 4 |

- **Class signature on Dec 27 (ticket-legs):**

| Ask band | n | Hit rate | Mean ask | Δ vs ask (pp) |
|---|---:|---:|---:|---:|
| 0.90-0.95 | 1388 | 0.944 | 0.916 | +2.8 |
| 0.95+ | 350 | 1.000 | 0.962 | +3.8 |
| 0.85-0.90 | 347 | 0.761 | 0.867 | -10.6 |

| Sport\|family\|side | n | Hit rate | Mean ask | Δ vs ask (pp) |
|---|---:|---:|---:|---:|
| NBA|player_prop|yes | 1247 | 0.950 | 0.925 | +2.5 |
| NBA|spread|no | 211 | 0.929 | 0.896 | +3.3 |
| NBA|player_prop|no | 180 | 0.911 | 0.913 | -0.2 |
| NFL|player_prop|yes | 149 | 0.705 | 0.893 | -18.9 |
| NBA|team_total|yes | 120 | 1.000 | 0.909 | +9.1 |
| NBA|game_total|yes | 38 | 1.000 | 0.907 | +9.3 |
| NFL|spread|no | 37 | 0.838 | 0.881 | -4.3 |
| NHL|spread|no | 35 | 0.857 | 0.885 | -2.8 |
| NBA|team_total|no | 16 | 1.000 | 0.914 | +8.6 |
| NBA|period_total|yes | 16 | 1.000 | 0.914 | +8.6 |
| NBA|game_total|no | 9 | 1.000 | 0.912 | +8.8 |
| NBA|moneyline|yes | 8 | 0.000 | 0.912 | -91.2 |

- **What killed the losers:** NFL YES volume props (Parker Washington 25+ rec yds killed 14 tickets; Mendoza/Purdy pass TD 9+5; Tre Tucker/Gunnar Helm/CMC), unmodeled game lines/team totals/spreads (HOU ML 9 tickets, Charlotte spread 7, KC/San Jose/Boston spreads, NJ over), low-price NBA YES player props (0.85–0.90 band −10.6pp on Dec 27; Tre Tucker, Bridges/Acuff/George rebounds, Jokic 8+ reb model 0.619 vs ask 0.86), and NO stat props on steals/blocks (model null). The winners' exact leg class (NBA YES ≥0.90, protected props, injury-clear) was not what killed these; the killer was leg quality outside the YES90 signature.

- **YES90 mirror losers (500X/1000X):** both lost on the *same single extra leg*, `KXNBA3PTPROT-26DEC27BKNNYK-BKNTMURPHY25-1` (Trey Murphy III 1+ threes, ask 0.92, model_p 0.9113, 0-4 3PT in 26 min). The 100X/250X cards had the 2+ rebound leg on Murphy (which hit) and did not include the 1+ threes leg (and the 1000X added 16 period totals). Chasing the higher multiple by adding one fragile leg destroyed both cards. **Lesson: cap the card at the smaller leg count; do not add extra legs to reach a target multiple.**

### 2.3 All graded tickets since Nov 10 (leg_grades)

- 467 tickets, 17374 ticket-legs, 8818 distinct legs.
- **Distinct legs by ask band (all sports):**

| Band | n | Hit rate | Mean ask | Δ vs ask (pp) |
|---|---:|---:|---:|---:|
| 0.90-0.95 | 2644 | 0.915 | 0.919 | -0.4 |
| 0.85-0.90 | 2082 | 0.869 | 0.872 | -0.2 |
| <0.80 | 1198 | 0.706 | 0.704 | +0.2 |
| 0.80-0.85 | 1146 | 0.790 | 0.822 | -3.2 |
| 0.95+ | 680 | 0.969 | 0.965 | +0.5 |

- **Distinct NBA legs by band and side:**

| Band\|side | n | Hit rate | Mean ask | Δ vs ask (pp) |
|---|---:|---:|---:|---:|
| 0.90-0.95|no | 1027 | 0.925 | 0.920 | +0.5 |
| 0.90-0.95|yes | 833 | 0.905 | 0.919 | -1.4 |
| 0.85-0.90|no | 704 | 0.889 | 0.872 | +1.8 |
| 0.85-0.90|yes | 629 | 0.852 | 0.872 | -1.9 |
| 0.80-0.85|yes | 382 | 0.801 | 0.823 | -2.2 |
| <0.80|yes | 340 | 0.700 | 0.699 | +0.1 |
| 0.80-0.85|no | 313 | 0.792 | 0.823 | -3.0 |
| 0.95+|yes | 262 | 0.973 | 0.965 | +0.8 |
| 0.95+|no | 229 | 0.969 | 0.968 | +0.1 |
| <0.80|no | 179 | 0.788 | 0.737 | +5.0 |

- **Distinct NBA legs by family/side:**

| Family\|side | n | Hit rate | Mean ask | Δ vs ask (pp) |
|---|---:|---:|---:|---:|
| player_prop|yes | 2141 | 0.856 | 0.871 | -1.5 |
| player_prop|no | 2052 | 0.895 | 0.891 | +0.4 |
| spread|no | 208 | 0.846 | 0.857 | -1.1 |
| team_total|yes | 124 | 0.855 | 0.839 | +1.6 |
| game_total|yes | 86 | 0.837 | 0.843 | -0.6 |
| game_total|no | 85 | 0.918 | 0.857 | +6.0 |
| other|no | 61 | 0.902 | 0.829 | +7.2 |
| team_total|no | 44 | 0.909 | 0.872 | +3.7 |
| other|yes | 30 | 0.667 | 0.825 | -15.8 |
| spread|yes | 27 | 0.852 | 0.746 | +10.6 |
| period_total|yes | 26 | 0.962 | 0.895 | +6.7 |
| moneyline|yes | 12 | 0.917 | 0.793 | +12.3 |
| period_total|no | 2 | 0.500 | 0.840 | -34.0 |

- **Role certainty subset (injury status present on 563 distinct legs):** [{'class': 'Not listed', 'n': 515, 'hit_rate': 0.8971, 'ask_mean': 0.8928, 'delta_pp': 0.43}, {'class': 'Active', 'n': 48, 'hit_rate': 0.8125, 'ask_mean': 0.9004, 'delta_pp': -8.79}]. Coverage is limited to recent tickets whose placement leg rows survived; older backfills lack the field.
- **Which classes held up / killed:** Held up: NBA team_total YES (+1.6pp), NBA game_total NO (+6.0pp), 0.95+ YES (+0.8pp), 0.85–0.90 NO (+1.8pp), and on Dec 27 specifically 0.90–0.95 (+2.8pp). Killed: NFL player_prop YES on ticket-legs (−10.3pp), NCAAB game_total YES on ticket-legs (−7.7pp), NBA player_prop YES (distinct −1.5pp; 0.90–0.95 YES −1.4pp, 0.85–0.90 YES −1.9pp), and sub-0.85 NBA props. The YES90 construction sits in a **negative-expectation class on the full sample** even though it hit on Dec 27.

### 2.4 Every leg on the two winning tickets

Full per-leg records (including projection mean/sd, cushion, minutes, role) are in the JSON (`task1.winner_legs`). Compact list:

| Game | Market | Player / line | Ticket(s) | Side | Ask | model_p | Line−proj | ProjMin | Injury | Outcome |
|---|---|---|---|---|---:|---:|---:|---:|---|---|
| 26DEC27UTASAC | player_prop | Domantas Sabonis 7.5 | 100X,250X | yes | 0.91 | 0.8917 | -4.89 | 30.0 | Not listed | hit |
| 26DEC27PHILAC | player_prop | Brook Lopez 1.5 | 100X,250X | yes | 0.91 | 0.9342 | -3.52 | 23.5 | Not listed | hit |
| 26DEC27CHAMIA | player_prop | Bobby Portis 1.5 | 100X,250X | yes | 0.90 | 0.8908 | -2.91 | 17.5 | Not listed | hit |
| 26DEC27UTASAC | player_prop | Maxime Raynaud 1.5 | 100X,250X | yes | 0.92 | 0.9221 | -3.33 | 16.3 | Not listed | hit |
| 26DEC27UTASAC | player_prop | Jaren Jackson Jr. 1.5 | 100X,250X | yes | 0.90 | 0.9009 | -3.04 | 20.8 | Not listed | hit |
| 26DEC27BKNNYK | player_prop | Karl-Anthony Towns 7.5 | 100X,250X | yes | 0.91 | 0.9214 | -5.44 | 33.9 | Not listed | hit |
| 26DEC27MILORL | player_prop | Tristan da Silva 1.5 | 100X,250X | yes | 0.93 | 0.881 | -2.80 | 31.4 | Not listed | hit |
| 26DEC27ATLSAS | player_prop | Onyeka Okongwu 3.5 | 100X,250X | yes | 0.93 | 0.9045 | -3.92 | 30.5 | Not listed | hit |
| 26DEC27UTASAC | player_prop | Darius Acuff Jr. 3.5 | 100X,250X | yes | 0.94 | 0.8914 | -4.34 | 36.4 | Not listed | hit |
| 26DEC27INDDEN | player_prop | Ivica Zubac 5.5 | 100X,250X | yes | 0.93 | 0.9675 | -6.08 | 27.7 | Not listed | hit |
| 26DEC27CHAMIA | player_prop | Giannis Antetokounmpo 5.5 | 100X | yes | 0.94 | 0.97 | -6.18 | 31.0 | Not listed | hit |
| 26DEC27PORDET | player_prop | Jrue Holiday 1.5 | 100X,250X | yes | 0.91 | 0.8949 | -2.94 | 30.1 | Not listed | hit |
| 26DEC27PORDET | player_prop | Deni Avdija 3.5 | 100X,250X | yes | 0.92 | 0.9271 | -4.29 | 35.0 | Not listed | hit |
| 26DEC27MEMLAL | player_prop | Cedric Coward 9.5 | 100X,250X | yes | 0.93 | 0.9014 | -9.64 | 30.0 | Not listed | hit |
| 26DEC27BKNNYK | player_prop | Jalen Brunson 14.5 | 100X,250X | yes | 0.93 | 0.9199 | -11.96 | 36.5 | Not listed | hit |
| 26DEC27UTASAC | player_prop | De'Andre Hunter 1.5 | 100X,250X | yes | 0.93 | 0.8978 | -3.00 | 33.7 | Not listed | hit |
| 26DEC27WASCLE | player_prop | Anthony Davis 5.5 | 100X,250X | yes | 0.95 | 0.9692 | -6.14 | 34.9 | Not listed | hit |
| 26DEC27MINGSW | player_prop | LaMelo Ball 1.5 | 100X,250X | yes | 0.95 | 0.9136 | -3.21 | 31.5 | Not listed | hit |
| 26DEC27BKNNYK | player_prop | Josh Hart 1.5 | 100X,250X | yes | 0.94 | 0.9157 | -3.33 | 32.9 | Not listed | hit |
| 26DEC27WASCLE | player_prop | James Harden 9.5 | 100X,250X | yes | 0.94 | 0.9143 | -10.13 | 34.4 | Not listed | hit |
| 26DEC27MINGSW | player_prop | Draymond Green 1.5 | 100X,250X | yes | 0.93 | 0.8932 | -2.94 | 25.9 | Not listed | hit |
| 26DEC27MINGSW | player_prop | Yaxel Lendeborg 1.5 | 100X,250X | yes | 0.92 | 0.9193 | -3.40 | 32.6 | Not listed | hit |
| 26DEC27PORDET | player_prop | Ausar Thompson 3.5 | 100X,250X | yes | 0.93 | 0.9315 | -4.38 | 29.9 | Not listed | hit |
| 26DEC27MEMLAL | player_prop | Jake LaRavia 1.5 | 100X,250X | yes | 0.93 | 0.8889 | -2.89 | 27.6 | Not listed | hit |
| 26DEC27MILORL | player_prop | Anthony Black 1.5 | 100X,250X | yes | 0.94 | 0.8939 | -2.92 | 30.6 | Not listed | hit |
| 26DEC27WASCLE | player_prop | Jarrett Allen 3.5 | 100X,250X | yes | 0.96 | 0.9635 | -5.16 | 28.6 | Not listed | hit |
| 26DEC27UTASAC | player_prop | Keyonte George 9.5 | 100X,250X | yes | 0.95 | 0.9134 | -10.09 | 34.5 | Not listed | hit |
| 26DEC27BKNNYK | player_prop | OG Anunoby 1.5 | 100X,250X | yes | 0.96 | 0.9542 | -3.93 | 33.5 | Not listed | hit |
| 26DEC27BKNNYK | player_prop | Danny Wolf 1.5 | 100X,250X | yes | 0.96 | 0.9541 | -3.93 | 24.7 | Not listed | hit |
| 26DEC27PORDET | player_prop | Toumani Camara 1.5 | 100X,250X | yes | 0.95 | 0.9294 | -3.44 | 34.6 | Not listed | hit |
| 26DEC27ATLSAS | player_prop | Dyson Daniels 3.5 | 100X,250X | yes | 0.95 | 0.9556 | -4.92 | 33.2 | Not listed | hit |
| 26DEC27BKNNYK | player_prop | Trey Murphy III 1.5 | 100X,250X | yes | 0.93 | 0.917 | -3.26 | 33.7 | Not listed | hit |
| 26DEC27BKNNYK | player_prop | Day'Ron Sharpe 3.5 | 100X,250X | yes | 0.94 | 0.9536 | -4.87 | 27.3 | Not listed | hit |
| 26DEC27MINGSW | player_prop | Brandin Podziemski 1.5 | 100X,250X | yes | 0.96 | 0.9136 | -3.21 | 33.9 | Not listed | hit |
| 26DEC27UTASAC | player_prop | Ace Bailey 1.5 | 100X,250X | yes | 0.97 | 0.905 | -3.09 | 31.1 | Not listed | hit |
| 26DEC27CHAMIA | player_prop | Bam Adebayo 3.5 | 100X,250X | yes | 0.95 | 0.9196 | -4.16 | 32.3 | Not listed | hit |
| 26DEC27INDDEN | player_prop | Derrick Jones Jr. 1.5 | 100X,250X | yes | 0.95 | 0.9304 | -3.46 | 26.2 | Not listed | hit |
| 26DEC27MILORL | player_prop | Ryan Rollins 1.5 | 100X,250X | yes | 0.94 | 0.9094 | -3.20 | 28.4 | Not listed | hit |
| 26DEC27WASCLE | player_prop | Evan Mobley 3.5 | 100X,250X | yes | 0.97 | 0.9507 | -4.80 | 32.7 | Not listed | hit |
| 26DEC27MILORL | player_prop | Brayden Burries 1.5 | 100X,250X | yes | 0.96 | 0.9572 | -4.00 | 28.2 | Not listed | hit |
| 26DEC27BKNNYK | player_prop | Julius Randle 9.5 | 100X,250X | yes | 0.95 | 0.9582 | -12.41 | 34.7 | Not listed | hit |
| 26DEC27ATLSAS | player_prop | Tobias Harris 1.5 | 100X,250X | yes | 0.96 | 0.9679 | -4.31 | 22.1 | Not listed | hit |
| 26DEC27WASCLE | player_prop | Donovan Mitchell 1.5 | 100X,250X | yes | 0.97 | 0.9399 | -3.94 | 34.6 | Not listed | hit |
| 26DEC27PHILAC | player_prop | Tyrese Maxey 1.5 | 100X,250X | yes | 0.98 | 0.9014 | -3.05 | 34.3 | Not listed | hit |
| 26DEC27PORDET | player_prop | Donovan Clingan 5.5 | 100X,250X | yes | 0.96 | 0.909 | -4.64 | 28.1 | Not listed | hit |
| 26DEC27CHAMIA | player_prop | Brandon Miller 1.5 | 100X,250X | yes | 0.97 | 0.9396 | -3.62 | 32.4 | Not listed | hit |
| 26DEC27ATLSAS | player_prop | Julian Champagnie 1.5 | 100X | yes | 0.99 | 0.9542 | -3.93 | 30.9 | Not listed | hit |
| 26DEC27PHILAC | player_prop | Jaylen Brown 1.5 | 100X,250X | yes | 0.97 | 0.9074 | -3.12 | 30.4 | Not listed | hit |
| 26DEC27MINGSW | player_prop | Jaden McDaniels 1.5 | 100X,250X | yes | 0.98 | 0.9839 | -5.04 | 35.1 | Not listed | hit |
| 26DEC27WASCLE | player_prop | Trae Young 3.5 | 100X,250X | yes | 0.98 | 0.9256 | -5.32 | 33.7 | Not listed | hit |
| 26DEC27PHILAC | player_prop | Aaron Gordon 1.5 | 100X,250X | yes | 0.98 | 0.9339 | -3.52 | 27.3 | Not listed | hit |
| 26DEC27UTASAC | player_prop | Jaxson Hayes 1.5 | 100X,250X | yes | 0.98 | 0.9842 | -5.07 | 22.6 | Not listed | hit |
| 26DEC27PORDET | player_prop | Daniss Jenkins 0.5 | 100X,250X | yes | 0.90 | 0.8932 | -2.14 | 32.1 | Not listed | hit |
| 26DEC27MILORL | player_prop | Desmond Bane 1.5 | 100X,250X | yes | 0.90 | 0.8949 | -3.20 | 33.9 | Not listed | hit |
| 26DEC27WASCLE | player_prop | Sam Merrill 0.5 | 100X,250X | yes | 0.90 | 0.8835 | -2.02 | 26.7 | Not listed | hit |
| 26DEC27BKNNYK | player_prop | Mikel Brown Jr. 0.5 | 100X,250X | yes | 0.92 | 0.9324 | -2.79 | 29.6 | Not listed | hit |
| 26DEC27UTASAC | player_prop | Zach LaVine 0.5 | 100X,250X | yes | 0.91 | 0.8991 | -2.22 | 30.6 | Not listed | hit |
| 26DEC27MILORL | player_prop | Tyler Herro 0.5 | 100X,250X | yes | 0.93 | 0.8969 | -2.19 | 31.8 | Not listed | hit |
| 26DEC27PORDET | player_prop | Duncan Robinson 0.5 | 100X,250X | yes | 0.94 | 0.9364 | -2.88 | 29.6 | Not listed | hit |
| 26DEC27CHAMIA | player_prop | Grayson Allen 0.5 | 100X,250X | yes | 0.93 | 0.8875 | -2.07 | 28.5 | Not listed | hit |
| 26DEC27PORDET | player_prop | Isaiah Joe 0.5 | 100X,250X | yes | 0.96 | 0.905 | -2.30 | 28.3 | Not listed | hit |
| 26DEC27UTASAC | player_prop | Lauri Markkanen 0.5 | 100X,250X | yes | 0.96 | 0.9428 | -3.04 | 32.0 | Not listed | hit |
| 26DEC27INDDEN | player_prop | Jamal Murray 0.5 | 100X,250X | yes | 0.96 | 0.9217 | -2.58 | 34.8 | Not listed | hit |
| 26DEC27WASCLE | game_total | -26DEC27WASCLE-208 | 100X,250X | yes | 0.90 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27INDDEN | game_total | -26DEC27INDDEN-211 | 100X,250X | yes | 0.91 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27PHILAC | team_total | DEC27PHILAC-PHI102 | 100X,250X | yes | 0.90 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27ATLSAS | team_total | 6DEC27ATLSAS-ATL93 | 100X,250X | yes | 0.91 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27MEMLAL | team_total | 6DEC27MEMLAL-MEM97 | 100X,250X | yes | 0.90 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27PHILAC | game_total | -26DEC27PHILAC-198 | 100X,250X | yes | 0.91 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27INDDEN | team_total | 6DEC27INDDEN-IND96 | 100X,250X | yes | 0.91 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27BKNNYK | team_total | 6DEC27BKNNYK-NYK98 | 100X,250X | yes | 0.91 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27UTASAC | team_total | DEC27UTASAC-UTA104 | 100X,250X | yes | 0.91 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27MINGSW | team_total | DEC27MINGSW-GSW101 | 100X,250X | yes | 0.90 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27ATLSAS | game_total | -26DEC27ATLSAS-197 | 100X,250X | yes | 0.91 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27PORDET | game_total | -26DEC27PORDET-199 | 100X,250X | yes | 0.90 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27PORDET | team_total | 6DEC27PORDET-DET96 | 100X,250X | yes | 0.90 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27PHILAC | team_total | 6DEC27PHILAC-LAC92 | 100X,250X | yes | 0.90 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27CHAMIA | player_prop | Giannis Antetokounmpo 1.5 | 250X | yes | 0.97 | 0.9023 | -3.07 | 31.0 | Not listed | hit |
| 26DEC27PHILAC | player_prop | VJ Edgecombe 1.5 | 250X | yes | 0.97 | 0.8888 | -2.84 | 34.1 | Not listed | hit |
| 26DEC27PORDET | player_prop | Ja Morant 1.5 | 250X | yes | 0.98 | 0.9481 | -4.21 | 31.1 | Not listed | hit |
| 26DEC27MILORL | player_prop | Jalen Suggs 1.5 | 250X | yes | 0.97 | 0.9635 | -4.18 | 29.2 | Not listed | hit |
| 26DEC27MEMLAL | player_prop | Cameron Boozer 1.5 | 250X | yes | 0.98 | 0.9915 | -5.74 | 27.9 | Not listed | hit |
| 26DEC27CHAMIA | team_total | 6DEC27CHAMIA-CHA90 | 250X | yes | 0.90 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27CHAMIA | game_total | -26DEC27CHAMIA-196 | 250X | yes | 0.91 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27INDDEN | team_total | DEC27INDDEN-DEN108 | 250X | yes | 0.91 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27MILORL | game_total | -26DEC27MILORL-201 | 250X | yes | 0.90 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27MILORL | team_total | 6DEC27MILORL-MIL92 | 250X | yes | 0.92 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27MEMLAL | game_total | -26DEC27MEMLAL-201 | 250X | yes | 0.91 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27UTASAC | game_total | -26DEC27UTASAC-214 | 250X | yes | 0.90 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27MINGSW | game_total | -26DEC27MINGSW-208 | 250X | yes | 0.91 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27BKNNYK | game_total | -26DEC27BKNNYK-191 | 250X | yes | 0.91 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27BKNNYK | team_total | 6DEC27BKNNYK-BKN87 | 250X | yes | 0.92 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27CHAMIA | team_total | 6DEC27CHAMIA-MIA99 | 250X | yes | 0.92 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27WASCLE | team_total | 6DEC27WASCLE-WAS95 | 250X | yes | 0.91 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27MEMLAL | team_total | 6DEC27MEMLAL-LAL97 | 250X | yes | 0.92 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27MILORL | team_total | DEC27MILORL-ORL101 | 250X | yes | 0.92 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27MINGSW | team_total | DEC27MINGSW-MIN100 | 250X | yes | 0.92 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27PORDET | team_total | 6DEC27PORDET-POR95 | 250X | yes | 0.91 | null | N/A | N/A | N/A (team/game total) | hit |
| 26DEC27ATLSAS | team_total | 6DEC27ATLSAS-SAS96 | 250X | yes | 0.92 | null | N/A | N/A | N/A (team/game total) | hit |

## 3. Task 2 — YES90 frozen-rule replication

### 3.1 Frozen rule

- Side **YES only**; ask band **0.90–0.98**; spread ≤ 0.05; **max 12 legs per game**; **one leg per player**; one game total per game.
- Whitelist: player props: rebounds/assists/points/threes, game total (over), team total (over) — unavailable in F3 tracked panel. Excluded: period totals (1H/1Q), spreads, moneyline, NO sides.
- Role/minutes gate (F3): player props: injury_status=='Not listed' AND proj_minutes>=16 (winners min 16.3, all Not listed, cold_start False, history_n>=6). Historical proxy: player props: f_pct_min24>=0.8 AND f_n_prior>=6.
- Ticket construction: game ticket = all eligible legs in a game; date ticket = all eligible legs on the ET slate date after caps (YES90-style multi-game card).

### 3.2 F3 real-Kalshi-ask primary (Dec 2026, 21 NBA ET dates)

- **Eligible legs:** 984 legs over 21 ET dates / 142 games.
- **Per-leg:** hit **0.9167** vs mean ask **0.9175** (Δ -0.09pp; 95% date CI -1.88..+1.65, p=0.898) and vs vig-free fair **0.9075** (Δ +0.92pp; date CI -0.87..+2.64).
- **Per-leg fee-adjusted ROI (real asks):** **-1.17%** (95% date CI -3.10%..+0.70%, p=0.225; game CI -3.07%..+0.70%). vs vig-free fair: -0.09% (date CI -2.04%..+1.79%).
- **Game-ticket joint (n≥2, 129 tickets, 21 dates, rho=0.0):** empirical joint hit **0.5349** vs correlation-adjusted implied ask **0.5289** (indep 0.5289; Δ +0.60pp) and implied fair **0.4883** (Δ +4.65pp). Combo-proxy ROI at real asks **-2.02%** (date CI -16.45%..+11.78%, p=0.767); single-leg bundle ROI **-1.20%** (date CI -3.06%..+0.70%, p=0.221).
- **Date-ticket joint (YES90-style, 21 dates, rho=0.0):** 3 winning dates; joint hit **0.1429** vs corr-adj implied ask **0.1476** (expected wins sum 3.10) and implied fair 0.1285. Combo-proxy ROI at real asks **-6.80%** (date CI -100.00%..+131.38%, p=0.911); bundle ROI -1.17% (date CI -3.12%..+0.77%).
- **Correlation-adjustment check:** fitted same-game copula rho = **0.0** (3353 same-game pairs; train-only rho 0.0); residual correlation of hit minus market is ≈0. Sensitivity rho=0.10 changes combo-proxy ROI only by ~-5.72pp. The small observed joint-vs-product gap is calibration, not dependence.

### 3.3 Model_p calibration (raw model_p is not trusted)

- Primary-band props: 859; walk-forward Platt available on 648 legs / 12 dates. Raw model_p mean 0.8810 vs calibrated mean 0.9178 vs hit 0.9090 vs ask 0.9195 vs fair 0.9092.
- Brier: raw model 0.0865, calibrated 0.0840, ask 0.0829, fair 0.0828. Log-loss: raw 0.3196, calibrated 0.3145, ask 0.3059, fair 0.3050.
- Model beats ask/fair Brier? calibrated-vs-ask=False, calibrated-vs-fair=False; logloss calibrated-vs-ask=False, calibrated-vs-fair=False. Raw model_p is materially underconfident (mean 0.881 vs hit 0.909) and must not be used raw.

### 3.4 Historical seasons (all available: 2023-24, 2024-25, 2025-26) — synthetic diagnostic only

- Coverage: translated_main_fair is zero-vig synthetic (fair==ask): hit/joint diagnostic only; ROI/EDGE banned. consensus_main only has main lines (0 YES legs in 0.90-0.98). NBA rows: consensus_main 147886, yes 0.90–0.98 0; translated_main_fair 631421.
- Rule: band 0.90-0.98, side YES, props only, f_pct_min24>=0.8, f_n_prior>=6 (role proxy), one per player, cap 12/game. Strict seasonal walk-forward for rho: 2024-25 uses 2023-24 fit; 2025-26 uses 2023-24+2024-25 fit; 2023-24 is descriptive reference.

| Season | rho | Legs | Leg hit | Ask=fair | Δ (pp) | Game tickets (n≥2) | Joint hit | Implied ind | Implied corr | Δ vs corr (pp) | Date tickets | Date joint hit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2023-24 | 0.0 | 2613 | 0.918 | 0.921 | -0.25 | 391 | 0.573 | 0.582 | 0.582 | -0.87 | 141 | 0.234 |
| 2024-25 | 0.0 | 2725 | 0.939 | 0.921 | +1.79 | 433 | 0.684 | 0.601 | 0.601 | +8.22 | 161 | 0.385 |
| 2025-26 | 0.0 | 2689 | 0.927 | 0.920 | +0.77 | 428 | 0.636 | 0.600 | 0.600 | +3.58 | 161 | 0.354 |

- **Reading:** On zero-vig synthetic historical prices the rule looks mildly positive in 2024-25/2025-26 (hit above ask), but these rows are `fair==ask` translated synthetic prices and **cannot support an ROI/EDGE claim**; their per-leg edge shrinks and turns negative on real F3 asks (above). They are retained only as calibration/joint diagnostics and to show the historical baseline lacks real alt-line Kalshi quotes.

### 3.5 Placed PROT legs since Nov 10 (real asks, auxiliary)

- 494 distinct placed NBA PROT YES legs in 0.90–0.98 across 7 dates: hit 0.8947 vs ask 0.9330 (Δ -3.83pp); fee-adjusted ROI -5.12% (date CI -9.10%..-0.23%, p=0.040). By series: [('KXNBA2DPROT', 3, 3.3), ('KXNBA3PTPROT', 88, -2.9), ('KXNBAASTPROT', 91, -6.8), ('KXNBAPRAPROT', 11, -2.2), ('KXNBAPTSPROT', 71, -9.6), ('KXNBAREBPROT', 230, -1.4)]. **Selection-biased** (placed by ticket builders, not the full universe); auxiliary only, not in the EDGE gate.

### 3.6 Looks & Benjamini-Hochberg

| Look | Metric | Estimate | 95% CI | p (two-sided) | n | clusters | q_BH |
|---|---|---:|---|---:|---:|---:|---:|
| F3_primary_legs_roi | roi_ask | -0.01171 | [-0.03099, 0.00704] | 0.2250 | 984 | 21 | 0.3987 |
| F3_primary_game_tickets_combo_roi | combo_roi_ask_ge2 | -0.02016 | [-0.16451, 0.11778] | 0.7670 | 129 | 21 | 0.8149 |
| F3_primary_game_tickets_bundle_roi | bundle_roi_ask_ge2 | -0.01197 | [-0.03065, 0.007] | 0.2210 | 129 | 21 | 0.3987 |
| F3_primary_date_tickets_combo_roi | combo_roi_ask | -0.068 | [-1.0, 1.31381] | 0.9110 | 21 | 21 | 0.9110 |
| F3_band_090_095_legs_roi | roi_ask | -0.01253 | [-0.03364, 0.00819] | 0.2520 | 934 | 21 | 0.3987 |
| F3_band_085_095_legs_roi | roi_ask | -0.01153 | [-0.02867, 0.00913] | 0.2580 | 1307 | 21 | 0.3987 |
| F3_band_090_099_legs_roi | roi_ask | -0.01165 | [-0.03077, 0.00701] | 0.2250 | 989 | 21 | 0.3987 |
| F3_props_only_legs_roi | roi_ask | -0.01395 | [-0.03351, 0.00523] | 0.1570 | 859 | 19 | 0.3987 |
| F3_no_role_gate_legs_roi | roi_ask | -0.00966 | [-0.02843, 0.00866] | 0.3210 | 1009 | 21 | 0.4198 |
| F3_role_min24_legs_roi | roi_ask | -0.01077 | [-0.03183, 0.00965] | 0.3080 | 870 | 21 | 0.4198 |
| F3_max8_game_tickets_combo_roi | combo_roi_ask_ge2 | -0.02599 | [-0.17505, 0.11205] | 0.6950 | 129 | 21 | 0.7877 |
| F3_model_gate_pcal_gt_ask_legs_roi | roi_ask | -0.02882 | [-0.06881, 0.01547] | 0.1910 | 315 | 12 | 0.3987 |
| F3_model_gate_pcal_gt_ask_fee_legs_roi | roi_ask | -0.02822 | [-0.08175, 0.03369] | 0.3770 | 186 | 12 | 0.4578 |
| F3_test_window_dec11_27_legs_roi | roi_ask | -0.01971 | [-0.04136, 0.00175] | 0.0780 | 741 | 14 | 0.3987 |
| HIST_2024-25_hit_minus_ask | hit_minus_ask_pp_synthetic | 1.78959 | [0.8646, 2.67636] | 0.0005 | 2725 | 161 | 0.0085 |
| HIST_2025-26_hit_minus_ask | hit_minus_ask_pp_synthetic | 0.76543 | [-0.24699, 1.75738] | 0.1330 | 2689 | 161 | 0.3987 |
| PROT_placed_legs_since_nov10_roi | roi_ask | -0.0512 | [-0.09104, -0.00234] | 0.0400 | 494 | 7 | 0.3400 |

- **BH:** 17 registered looks; significant q≤0.05 (real-ask gate) = **0** (incl. synthetic diagnostic = 1); min q real-ask = 0.3400 (all looks 0.0085).
- **EDGE gate:** dates≥15 True, legs≥50 True, primary legs ROI>0 with CI>0 False, game combo CI>0 False, date combo CI>0 False, BH ok False, two-baseline Brier ok False → **all_pass=False**.

## 4. Task 3 — Hold vs cash-out EV

### 4.1 Recorded close/bid events

- 18 recorded close events: 14 later won, 4 later lost; aggregate net cash-out revenue $1316.21 vs hold payoff $10988.58 → sell-minus-hold **$-9672.37** (dominated by the two D27 YES90 cash-outs).

| Tag | Date | Contracts | Bid (yes) | Fee/contract | Net bid | Sell net | Hold payoff | Sell−hold | Won |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| KXMVECROSSCATEGORY-S2026KVAPH4ZPF3P524C2-HDPK7WSRY | 2026-11-28 | 10000.0 | 0.0009 | 6.295e-05 | 0.0008 | 8.37 | 0.0 | 8.37 | False |
| KXMVECROSSCATEGORY-S2026YY7V3MMRKB4F35QA-OGD3UCF6E | 2026-11-28 | 10000.0 | 0.001 | 6.993e-05 | 0.0009 | 9.3 | 0.0 | 9.3 | False |
| KXMVECROSSCATEGORY-S2026D2D3IY6U7GVFMRHA-AVY7GW3C5 | 2026-11-26 | 639.53 | 0.018 | 0.0012373774490641565 | 0.0168 | 10.72 | 0.0 | 10.72 | False |
| KXMVECROSSCATEGORY-S2026KPHU2G6NVZEUSPGL-DAZW37GH3 | 2026-11-26 | 5000.0 | 0.0099 | 0.00068614 | 0.0092 | 46.07 | 0.0 | 46.07 | False |
| KXMVECROSSCATEGORY-S20264754BE877A7-D02F86A98D2 | 2026-10-01 | 2245.09 | 0.012 | 0.0008299355482408277 | 0.0112 | 25.08 | 2245.09 | -2220.01 | True |
| KXMVECROSSCATEGORY0-S2026AOJEH6CS3BYA7GQB-T7FWFBLSZ | 2026-11-21 | 2608.69 | 0.0075 | 0.0005210948790389045 | 0.007 | 18.21 | 2608.69 | -2590.48 | True |
| KXMVECROSSCATEGORY0-S2026LSLK3ZAAFON3PE3Z-ULH7RUT6N | 2026-11-21 | 1000 | 0.021 | 0.0014392 | 0.0196 | 19.56 | 1000.0 | -980.44 | True |
| KXMVECROSSCATEGORY0-S2026WHOALVHSGR7KUCVE-JK3T26WY4 | 2026-11-21 | 1014.49 | 0.02 | 0.0013720194383384755 | 0.0186 | 18.9 | 1014.49 | -995.59 | True |
| U15_EF3OT736F | 2026-12-15 | 31.91 | 0.633 | 0.01626230021936697 | 0.6167 | 19.68 | 31.91 | -12.23 | True |
| U15_352PKOKQD | 2026-12-15 | 14.0 | 0.876 | 0.007607142857142857 | 0.8684 | 12.16 | 14.0 | -1.84 | True |
| U15_W2OOXWOEE | 2026-12-15 | 96.44 | 0.395 | 0.016728535877229365 | 0.3783 | 36.48 | 96.44 | -59.96 | True |
| D25W4_45 | 2026-12-25 | 247.52 | 0.42 | 0.01705235940530058 | 0.4029 | 99.74 | 247.52 | -147.78 | True |
| D25W4_45_PROT | 2026-12-25 | 1044.88 | 0.376 | 0.016423685016461218 | 0.3596 | 375.71 | 1044.88 | -669.17 | True |
| D25W5_90PLUS | 2026-12-25 | 166.66 | 0.463 | 0.017404176167046682 | 0.4456 | 74.26 | 166.66 | -92.4 | True |
| D26_COS089_10 | 2026-12-26 | 11.25 | 0.933 | 0.004377777777777778 | 0.9286 | 10.45 | 11.25 | -0.8 | True |
| D26_80_250X | 2026-12-26 | 980.39 | 0.009 | 0.0006243535735778619 | 0.0084 | 8.21 | 980.39 | -972.18 | True |
| D27_NBA_YES90_100X | 2026-12-27 | 466.66 | 0.576 | 0.01709587279818283 | 0.5589 | 260.82 | 466.66 | -205.84 | True |
| D27_NBA_YES90_250X | 2026-12-27 | 1060.6 | 0.261 | 0.013501602866302096 | 0.2475 | 262.5 | 1060.6 | -798.1 | True |

### 4.2 D27 YES90 cash-out detail and EV

- **D27_NBA_YES90_100X:** 77 legs, 466.66 contracts; recorded cash-out bid **0.576**, combo fee 0.01710/contract, net bid **0.5589**/contract. If the bid is the fair remaining probability (no informational edge), holding beats selling by the fee **0.01710/contract = 2.97% of bid**, plus any spread. Realized: cash-out net $260.82 vs hold $466.66 → sell-minus-hold **$-205.84**.
  - Pre-registered threshold p_rem* = net_bid − max(0.005, 0.10*bid) = **0.5013**; under p_rem=bid (0.576) the rule says HOLD (True).
  - At cash-out (~2026-12-27 22:23:53.103998-05:00 ET): approx 56 legs already decided, 21 remaining in 4 games; stale pregame product ask 0.235 / mid 0.170 (ignores in-game progress; the recorded combo bid is the only in-game p_rem mark because PROT legs are not in quote_time_log).
- **D27_NBA_YES90_250X:** 97 legs, 1060.6 contracts; recorded cash-out bid **0.261**, combo fee 0.01350/contract, net bid **0.2475**/contract. If the bid is the fair remaining probability (no informational edge), holding beats selling by the fee **0.01350/contract = 5.17% of bid**, plus any spread. Realized: cash-out net $262.50 vs hold $1060.60 → sell-minus-hold **$-798.10**.
  - Pre-registered threshold p_rem* = net_bid − max(0.005, 0.10*bid) = **0.2214**; under p_rem=bid (0.261) the rule says HOLD (True).
  - At cash-out (~2026-12-27 22:23:42.804627-05:00 ET): approx 69 legs already decided, 28 remaining in 4 games; stale pregame product ask 0.143 / mid 0.095 (ignores in-game progress; the recorded combo bid is the only in-game p_rem mark because PROT legs are not in quote_time_log).

### 4.3 Pre-registered cash-out rule (FBQ-881 produced NO EDGE, no policy)

- **Default: HOLD to settlement.** Sell only if **p_rem_hat <= net_bid - max(0.005, 0.10*bid), where net_bid = bid - 0.07*bid*(1-bid) per contract, and p_rem_hat must be a calibrated conditional probability or a live leg mark**.
- **Forbidden inputs:** stale pregame leg products after tip; raw uncalibrated model_p. **No-edge assumption:** if no certified model beats the bid, p_rem_hat = recorded bid, so net_bid < bid and the rule never sells (hold dominates by fee + spread). Under p_rem=bid the rule never sells (sell count on recorded events = 0).
- **Salvage case:** if all remaining legs are already lost (p_rem_hat=0) and bid > ~0.01, selling salvages residual value.
- FBQ-881 cite: verdict NO EDGE, deployable_fix False, confidence medium-high. FBQ-881 produced NO EDGE and no deployable sell policy; its next branch was maker sell-at-bid simulation, which would require FBQ-400 maker_fill_simulator on fbq404_work/shadow_sim.parquet if any maker-ROI claim were made. None is made here..
- **Oracle diagnostic (not tradeable; uses realized won as p_rem):** 18 close events; would sell 2, winners sold incorrectly 0. This is only a threshold-behaviour check; a forward rule needs a certified p_rem model, which does not currently exist.

## 5. Task 4 — Verdict & next branch

**NO EDGE** (EDGE=False, deployable_fix=False, confidence=medium-high).

- Why: On the real Kalshi ask F3 panel the frozen YES90 rule over 984 legs / 21 ET dates produces -1.17% fee-adjusted ROI (95% date CI -3.10%..+0.70%), negative both vs ask (hit−ask -0.09pp) and after fees; game-ticket and date-ticket combo proxies are also negative with CIs crossing zero; no real-ask look survives BH (min q real-ask=0.340); the calibrated model does not beat both baseline market probabilities; and historical positive cells come only from zero-vig synthetic `translated_main_fair` prices, which are banned for ROI/EDGE.
- The Dec 27 win was a real outcome but not a repeatable positive-EV construction: same-footprint YES90 cards with one extra fragile leg (Trey Murphy 1+ 3PM) lost both 500X/1000X cards, and the wider since-Nov-10 NBA YES 0.90–0.95 band is negative vs ask.
- **If it had passed, deployable spec for Bet Placer:** YES-only, ask 0.90–0.98, playable whitelist player props + team/game totals, one leg per player, max 12 legs per game, injury='Not listed' + proj_minutes≥16, keep card at the smaller frozen leg count (no extra leg to chase higher multiple), enter combo RFQ at/below correlation-adjusted ask joint, hold to settlement (no bid cash-out). **Not deployed because EDGE gate failed.**
- **Next branch that could beat it:** (1) build a real-ask **PROT-series** panel (KXNBA*PROT contracts are absent from `quote_time_log`; collect PROT quotes + outcomes across ≥15 ET dates and add live leg marks) and test whether the protected-prop premium is mispriced; (2) test the **mirror/fade**: NBA YES high-price props underperform ask, so evaluate NO-side / fade-YES at real asks with the same role gate, after fees and BH; (3) only test maker sell-at-bid cash-out policies with FBQ-400 `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (adverse-selection priced in) — do not deploy a cash-out policy before that.

Artifacts: `research/freebuff_runs/fbq-ac1228-6_nba_yes90_win_replication.py`, `.json`, `.md`. No raw prediction dumps kept; no tracked report overwritten (only appended to MASTER_FINDINGS.md per task).