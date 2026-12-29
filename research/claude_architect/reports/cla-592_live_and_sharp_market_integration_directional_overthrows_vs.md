# CLA-592: Live and sharp-market integration — directional overthrows vs underthrows (NFL-02)

**Worker 7, Claude Architect. Written December 28, 2026, about 4:30 AM PT. Research, spec and prototype only.** No bets, no RFQs, no production edits, no SQLite access. Games from December 27, 2026 onward were excluded from every computation (holdout lock). Tags: **[M]** measured in this run, **[C]** arithmetic on measured numbers, **[P]** from a prior brief (cited), **[S]** specification, not validated.

---

## 0. Read this first

1. **Miss direction is not a live signal either.** Inside one NFL game, a quarterback's first-half share of misses that were deep does not predict his second-half share: r = 0.04 on 121 QB-games (Oct–Nov −0.04, Dec +0.18). The only part of first-half inaccuracy that carries into the second half is the overall short-miss rate (r 0.24), and most of that is ordinary completion percentage (0.13 once first-half completion % is held fixed) [M, §2.1].
2. **At halftime, direction overlays do not beat a simple control on high-probability second-half legs.** Walk-forward (train Oct 22–Nov 30, 105 QB-games; test Dec 1–26, 43 QB-games), four legs at 84–93% base rates. A direction tercile shift changed the Brier score by −0.0002 to −0.0025 (each |t| < 1.6). A short-miss shift changed it by −0.0049 to +0.0046. There were 1–5 test misses per leg. Nothing passes [M, §2.2].
3. **The live-market numbers that matter for winning legs are not about direction.** On the real December tickets (graded legs Dec 14–26):
   - Passing legs placed in-play hit **71.1% against an average ask of 87.0%** (83 legs, but only 5 games, and two of those games, NE–KC and WAS–MIN, account for most of the shortfall).
   - Passing legs placed less than an hour before kickoff hit 85.5% against 88.4%.
   - Passing legs carrying the pregame direction tag were all from one or two games: DIR_LONG hit 44.4% on 18 legs from one game, DIR_SHORT 76.9% on 13 legs from one game.

   These are descriptive cluster numbers, not edges [M, §2.3].
4. **A change of quarterback is the injury news that matters for this topic, and it is an identity check, not a direction model.** 5 of 162 team-games (3.1%) had a second passer with 5+ attempts, and in all 5 the second passer started after halftime [M, §2.4]. Every same-team QB and receiving leg depends on who is throwing. CLA-313 measured receiving floors at 78.2% vs 84.7% when the expected starter was not the main passer (after the fact) [P].
5. **The sharp market does not trade direction between open and close.** On 1,277 NFL team-games from 2021–23 (Pinnacle-inclusive Odds API opens and closes, CLA-591's extract), the implied-team-total move was −0.06 / +0.03 / −0.03 points by direction tercile (SE about 0.045) [M, §2.5]. The only steam that matters here is the starter-change alarm (an ITT drop of 2.5 points or more was a starter change 22 of 32 times, CLA-591 [P]). That feeds gate G1.
6. **No direction signal is promoted. The deliverable is a gate.** It keeps the direction tag at weight 0, as rule D0 of CLA-218/407 already does. It enforces six checks before placement: QB identity, staleness, sharp-steam and venue moves (CLA-090 thresholds), in-play passing legs, quote width and *PROT YES under 96c, and one leg per player. §3 has the exact rules, §4 the shadow schema, §5 the prototype, §6 the promotion criteria.
7. **Ticket arithmetic [C].** If the in-play record held, each in-play passing leg at an 87c ask would carry about 0.711 / 0.870 = 0.82 of its priced value. On a $10.00 ticket that is about $1.83 of expected value lost per such leg. Because the record comes from 5 games, treat this as an upper bound. The same-player rule from CLA-407 removes 30 of 318 misses at a median 1.15x multiplier cost [P].
8. **Multiple-testing ledger entry:** 8 walk-forward overlay tests (4 legs × 2 features) and 0 passes. Also 1 pricing test (direction vs ITT move, null), 11 descriptive within-game correlations, 10 descriptive timing cells and 4 descriptive direction-tag cells, none used for selection. NFL-02 now has six briefs (CLA-128, 218, 313, 407, 499, 592), all null for live use.

---

## 1. What NFL-02 is and what is already settled

The catalog item (`research/discovery/niche_micro_stats_catalog.md`, NFL-02) asks for separate overthrow and underthrow counts by air-yard bucket and pressure. It is marked **NEEDS SCRAPER**: no local paid column or checked free NFL field separates high/long misses from low/short ones. It also warns not to infer direction from CPOE.

Prior findings this brief does not re-derive [P]:

| Brief | Finding |
|---|---|
| CLA-128 | No miss-direction data on disk. Depth-of-miss proxies persist across games about as much as CPOE (10-game block r ≈ 0.37). In 132 tests, no proxy improved YES floors, NO ceilings or NFL tail totals (1 better, 11 worse). |
| CLA-218 | Built the shadow direction tagger (`DIR_LONG` / `DIR_SHORT` / `DIR_NONE` / `QB_NO_HISTORY` / `GAME_LEVEL`). |
| CLA-313 | Direction flags as a veto on the 90%+ floor pool: short −1.2 pp (−3.4 to +1.1), long +1.0 pp. Pair correlations: same player two floors 0.55, QB with own receiver 0.14, two receivers 0.01. NO Over tail total vs same-game QB floors −0.04 to −0.06. |
| CLA-407 | On 87 real December tickets, flagged legs caused 14 of 640 misses and removing them saved 0 tickets. The real failure modes were in-play legs and same-player co-misses. |
| CLA-499 | NHL missed-shot reason is the only true direction label on disk. Direction split-half r 0.12–0.19 across games. One shadow lead on 1+ SOG floors (t ≈ 1 on the 85%+ pool). |
| CLA-090 / CLA-113 | Sharp-consensus moves of 2 pp or more against a tail leg cut its hit rate by about the size of the move (NBA, NCAAB, MLB). NFL opens exist for only 35 games, so NFL is untestable. Pass-through coefficients: 1.00 for a Kalshi mid move, 0.85 for a book consensus move. |
| CLA-114 | Kalshi reprices teammates' props 10–20 minutes after an ESPN injury stamp. Our archive sees the item a median 21 minutes after the stamp, so re-quote after news rather than shifting probabilities. |

The new question here is whether direction becomes useful **when combined with** live state, sharp steam or injury news. §2 tests what the files on disk allow.

---

## 2. Evidence measured in this run

### 2.1 Within-game persistence of miss direction [M]

**Data.** ESPN play-by-play text from 81 completed NFL games, October 22 to December 26, 2026 (`data/raw/grading/espn_nfl_*.json`; 8 files dated December 27 or later were excluded by Pacific kickoff date). ESPN marks every pass `short` or `deep` (with a side), including incompletions. Halves: H1 = Q1–Q2, H2 = Q3 plus overtime. Extract: `CLA-592_scripts/qb_halves.jsonl`, 363 passer-team-half rows.

**Feature definitions** (per QB, per half):
- `short_miss_rate = inc_short / att`, where `inc_short` counts incompletions with no `deep` tag and excludes interceptions. This is the underthrow-type stand-in.
- `deep_miss_rate = inc_deep / att`. This is the overthrow-type stand-in.
- `deep_share_of_misses = (inc_deep + 0.5) / (inc_short + inc_deep + 1)`. This is the direction stand-in, shrunk toward 0.5.
- `att` counts receptions, incompletions, passing TDs and interceptions. Sacks and penalty plays are excluded.

**Sample:** QB-games with 10+ attempts in both halves, n = 121.

| H1 feature → H2 | r (all, n=121) | Oct–Nov (n=83) | Dec 1–26 (n=38) |
|---|---:|---:|---:|
| Short-miss rate → short-miss rate | **0.243** | 0.313 | 0.055 |
| Same, holding H1 completion % fixed (partial) | 0.134 | 0.106 | 0.142 |
| Deep-miss rate → deep-miss rate | 0.059 | – | – |
| **Deep share of misses → deep share of misses** | **0.041** | −0.043 | 0.184 |
| Completion % → completion % | 0.173 | 0.231 | 0.047 |
| Deep-attempt share → deep-attempt share | 0.080 | – | – |
| Yards/attempt → yards/attempt | 0.161 | – | – |
| Attempts → attempts | −0.052 | – | – |
| Short-miss rate → H2 completion %, partial on H1 completion % | −0.074 | −0.091 | −0.065 |
| Short-miss rate → H2 yards, partial on H1 YPA | −0.040 | +0.039 | −0.297 |
| Deep share of misses → H2 yards, partial on H1 YPA | +0.122 | +0.102 | +0.185 |

The standard error of r at n = 121 is about 0.09. The direction stand-in does not persist inside a game. That is weaker than its cross-game persistence (CLA-499: 0.12–0.19) and much weaker than volume. The one consistent sign is that a high deep-miss share in H1 goes with more H2 yards (+0.12, same sign in both periods). It is not significant (t ≈ 1.3). It reads as a QB who keeps throwing deep, not as an accuracy effect. It is logged as a Sora note in §7, not as a lead.

### 2.2 Halftime walk-forward on second-half legs [M]

**Protocol.** The prediction time is halftime, and the inputs are H1 statistics only. Rows are QB-games with 10+ H1 attempts. **H2 is not filtered**: a benched or injured QB keeps his row with zero H2 production, so there is no look-ahead. Training uses Oct 22 to Nov 30 (105 rows), testing Dec 1 to 26 (43 rows). Tercile cuts and shifts are fitted on training only.

Models:
- **Constant**: the training base rate.
- **Control**: rate by H1-volume tercile (H1 yards for yards legs, H1 completions for completion legs), shrunk with 2 pseudo-rows toward the base rate.
- **+dir**: the control plus a training-fitted additive shift by H1 `deep_share_of_misses` tercile, shrunk with 5 pseudo-rows.
- **+short**: the same with `short_miss_rate`.

The legs are second-half floors set near Kalshi's 85–93% band: H2 pass yards ≥ 42 or ≥ 60, H2 completions ≥ 4 or ≥ 5.

| Leg | Train rate | Test hit | Test misses | Brier const | Brier control | Brier +dir | Brier +short | Δ(+dir − control) ± SE | Δ(+short − control) ± SE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| H2 yds ≥ 42 | 89.5% | 93.0% | 3 | 0.0661 | 0.0653 | 0.0639 | 0.0699 | −0.0014 ± 0.0023 | +0.0046 ± 0.0028 |
| H2 yds ≥ 60 | 83.8% | 88.4% | 5 | 0.1048 | 0.1043 | 0.1023 | 0.1068 | −0.0020 ± 0.0048 | +0.0025 ± 0.0032 |
| H2 cmp ≥ 4 | 93.3% | 97.7% | 1 | 0.0246 | 0.0266 | 0.0263 | 0.0263 | −0.0002 ± 0.0016 | −0.0003 ± 0.0020 |
| H2 cmp ≥ 5 | 88.6% | 93.0% | 3 | 0.0669 | 0.0676 | 0.0651 | 0.0627 | −0.0025 ± 0.0016 | −0.0049 ± 0.0036 |

**Calibration.** In December every leg hit 3.5 to 4.6 pp more often than its training rate. The miss rate fell in all four cases. That is a period shift, and it dwarfs any overlay. The test hit rate by direction tercile for H2 yards ≥ 60 was 90.9% (n 11), 80.0% (15) and 94.1% (17). That pattern is not monotone, and the middle tercile is lowest on three of four legs, which is the signature of noise. The fitted training shifts also changed sign between legs (lowest direction tercile +0.8 pp on yards ≥ 42 vs −5.2 pp on yards ≥ 60).

**Verdict:** no halftime direction or short-miss overlay. Even a true effect of this size (≤ 0.005 Brier) would need hundreds of first-observation legs to detect. The NFL season does not supply that before the holdout and forward window close.

### 2.3 Real placed NFL legs by placement timing [M]

**Source:** `CLA-407_scripts/dec_nfl_legs_v2.jsonl`, the 864 December NFL ticket-legs with placement time from UUIDv7 order ids or fills. Rows were restricted to slate dates before Dec 27, graded hit/miss, with a known ask. Passing legs are classes `pass_qb` and `pass_rec`. LIVE means placed after kickoff.

| Class | Timing | Legs | Games | Hit | Mean ask | Hit − ask | Brier of ask |
|---|---|---:|---:|---:|---:|---:|---:|
| Passing | LIVE | 83 | 5 | 71.1% | 87.0% | −15.9 pp | 0.2095 |
| Passing | PRE < 1 h | 159 | 3 | 85.5% | 88.4% | −2.9 pp | 0.1241 |
| Passing | PRE 1–6 h | 77 | 4 | 77.9% | 81.3% | −3.4 pp | 0.1989 |
| Passing | PRE ≥ 6 h | 86 | 4 | 77.9% | 85.9% | −8.0 pp | 0.1711 |
| Other NFL | LIVE | 56 | 4 | 71.4% | 87.5% | −16.1 pp | 0.2216 |
| Other NFL | PRE < 1 h | 56 | 3 | 89.3% | 87.3% | +2.0 pp | 0.0976 |
| Other NFL | PRE 1–6 h | 21 | 4 | 81.0% | 77.6% | +3.4 pp | 0.1804 |
| Other NFL | PRE ≥ 6 h | 28 | 14 | 75.0% | 70.4% | +4.6 pp | 0.1517 |

LIVE legs by game, all classes:

| Game | Legs (unique tickers) | Hit | Mean ask |
|---|---:|---:|---:|
| BUF–DEN Dec 25 | 11 (11) | 91% | 89% |
| CIN–IND Dec 26 | 20 (8) | 100% | 96% |
| NE–KC Dec 21 | 81 (60) | 65% | 85% |
| SF–LAC Dec 17 | 4 (4) | 75% | 77% |
| WAS–MIN Dec 26 | 23 (7) | 57% | 88% |

Passing legs by pregame direction tag:

| Tag | Legs | Unique | Games | Hit | Ask |
|---|---:|---:|---:|---:|---:|
| DIR_NONE | 328 | 143 | 7 | 80.8% | 86.0% |
| QB_NO_HISTORY | 50 | 31 | 2 | 80.0% | 87.5% |
| DIR_LONG | 18 | 11 | 1 | 44.4% | 87.0% |
| DIR_SHORT | 13 | 6 | 1 | 76.9% | 84.0% |

**Reading.** The in-play shortfall comes from two games and repeats tickers across tickets. The ask is not shown to be wrong in general: CLA-075 found in-game Kalshi asks well calibrated at 90–99c on spread/total ladders [P]. What the table does show is that the class in which our tickets actually lost was in-play passing and other NFL legs. Those legs are UNMODELED under `research/live_game/LIVE_LEG_STATUS.md`. The direction-tag cells are single-game clusters, and the DIR_LONG cell is the GB–CHI game that CLA-407 already showed was not predictable from the flag [P].

### 2.4 In-game QB changes [M]

In the 81-game extract, 5 of 162 team-games (3.1%) had a second passer with 5+ attempts:

| Game id | Team | Passer change |
|---|---|---|
| 401873024 | ARI | Brissett 19 H1 att → Minshew 20 H2 att |
| 401873051 | MIN | Wentz 16/8 → Brosmer 7 H2 att |
| 401873054 | NYJ | Smith 17 H1 → Klubnik 18 H2 |
| 401873077 | MIN | Cousins 18/18, Wentz 5 H2 att |
| 401873092 | ARI | Johnson 9/6 → Slovis 11 H2 |

All five second passers first appear in H2. So a live leg on a team's passing game that is placed or held after halftime carries about a 3% chance per team-game that the passer it was priced on is gone. A pregame leg carries the pregame version of that risk, the starter listed as Questionable or a late inactive. That is the injury-news channel for this topic, and it needs an identity check rather than a direction model.

### 2.5 Steam and direction: does the sharp market trade direction between open and close? [M]

The sibling brief CLA-591 (NFL-01, same day) found a jq-readable sharp NFL open/close source: `data/odds_api_historical/nfl_open_afl14/` (10 books including Pinnacle, Sept 2020 to Feb 2024). It reduced that source to team-games with the implied-team-total (ITT) move from open to close (`CLA-591_scripts/glx.jsonl`) [P].

I joined it to the CLA-128 as-of direction stand-in (`tg.jsonl` field `dir`, the as-of window of the expected starter) on `game_id|team`. The join kept only games where the starter did not change in either file and the window had 150+ attempts: **1,277 team-games, 2021–2023** (425 / 428 / 424 by season). Output: `CLA-592_scripts/dir_vs_itt_move.json`.

| `dir` tercile (cuts −0.606 / 0.682) | Team-games | Mean ITT move, open → close (points) | SE | Mean passing-yards residual vs CLA-591 model |
|---|---:|---:|---:|---:|
| Low | 425 | −0.060 | 0.043 | +0.4 |
| Middle | 426 | +0.026 | 0.043 | −3.8 |
| High | 426 | −0.030 | 0.045 | −1.4 |

The market does not move on miss direction between open and close: low − high = −0.03 ± 0.06 points. Direction does not show up in the outcome either: there is no gradient in passing-yard residuals. This matches CLA-591's reading for overall accuracy (moves of +0.01 / −0.13 behind accurate / inaccurate starters, already priced at the open) and its main finding: **a drop of 2.5 points or more in the ITT is a starter-change alarm** (22 of 32) [P]. In this topic, steam is an identity signal (gate G1), not a direction signal. The terciles above are cut on the pooled sample, so this is a descriptive pricing check, not a selection rule.

What still cannot be tested here:
- **The Odds API archive** is parquet, which this runner cannot read (python3 refused; no `duckdb` binary). It carries featured lines every 30–60 minutes and props only at the close [P CLA-114], so sharp-book QB-prop steam cannot be timed against outcomes from disk.
- **NCAAF** is the only sport where both a direction stand-in (ESPN short/deep text on 99% of incompletions, CLA-499) and open/close lines (`games_ncaaf.jsonl`) exist. NCAAF pass-through appears only for moves of 6 pp or more [P CLA-113]. That join is the one steam × direction test still open (§7, test T592-3).
- **NHL period-level miss direction** cannot be tested: the uncompressed NHL play-by-play folder that CLA-499 used was archived on December 28, and `.gz` reads are refused.

---

## 3. Integration spec: timing, staleness, gates [S unless marked]

### 3.1 Signal inventory and when each is read

| Signal | Source | Read at | Max age at placement | Use |
|---|---|---|---|---|
| Pregame direction tag | CLA-218 tagger on CLA-128 `tg.jsonl` window features (NFL), ESPN text (NCAAF) | Slate build, T-24h to T-6h | n/a (as-of the last completed game) | **Logged, weight 0** (D0) |
| QB identity / status | ESPN `injuries` block and team depth chart in the game summary JSON, official NFL injury report, Kalshi player-prop availability (a missing QB ladder is itself a signal) | T-6h, T-90m, T-30m, and on every injury-feed change | **30 min** | Gate G1 |
| Sharp consensus on QB / receiver props and game total | CLA-090 scanner on Odds API 5M: `player_pass_yds`, `player_pass_completions`, `player_pass_attempts`, `player_pass_tds`, `player_pass_interceptions`, `player_receptions`, `player_reception_yds`, alternates where offered, plus `totals`/`spreads` | Every scanner poll (CLA-090 §2.2 schedule) | Provider age ≤ 120 s inside T-90m, ≤ 300 s earlier; ≥ 4 fresh families | Gates G2, G3 |
| Kalshi venue quote | Kalshi market GET (bid/ask) | At ticket build and again just before submit | 60 s | G3, G5 |
| Live game state | `research/live_game/capture/*.jsonl` (live_state_v1, 45 s cadence) | Only if a leg is placed after kickoff | 120 s, and `score_mismatch_sb_vs_pbp` false | G4 |
| Weather (wind) for outdoor NFL/NCAAF | Odds-day forecast at kickoff | T-6h, T-90m | 90 min | Logged only (hypothesis T592-4) |

### 3.2 Exact feature definitions

Probabilities are for our side of the leg. All times are UTC in files and PT in reports.

| Feature | Definition |
|---|---|
| `dir_tag` | The CLA-218 tag for the team's expected starter as of the last completed game: `DIR_LONG`, `DIR_SHORT`, `DIR_NONE`, `QB_NO_HISTORY`, or `GAME_LEVEL` for non-passing game legs. Never recomputed in-game. |
| `dir_weight` | Constant 0.0 until §6 is met. |
| `expected_qb` | The previous game's primary passer (CLA-128 `tg.jsonl` rule), overridden by the team's official starter announcement if one exists. |
| `qb_status` | Latest of {official report status, ESPN injury status} for `expected_qb`: ACTIVE / QUESTIONABLE / DOUBTFUL / OUT / INACTIVE. |
| `qb_status_age_min` | Minutes since the status source was last fetched successfully (fetch time, not item stamp). CLA-114 found the item reaches us a median 21 min after its stamp. |
| `active_qb_live` | In-game: the passer on the team's last 3 pass plays in the ESPN play-by-play. Changed when it differs from `expected_qb` on 2 consecutive reads. |
| `dp_book`, `dp_venue`, `venue_move_confirmed`, `absorbed_share`, `p_adj` | Exactly as CLA-090 §2.4. Probability units: 0.02 = 2 pp. |
| `phase` | PRE if now < kickoff, else LIVE. |
| `tape_age_s` | Now minus the latest live_state_v1 `fetched` time for the event. |
| `same_player_n` | Count of this player's legs already on the ticket (any rung). |
| `quote_width` | Kalshi ask − bid for our side. |

### 3.3 Staleness checks, in order

1. **QB identity freshness.** For any NFL/NCAAF `pass_qb` or `pass_rec` leg: `qb_status_age_min ≤ 30`, or the leg is UNVERIFIED. In the final 90 minutes, fetch again within 10 minutes of submit.
2. **Book freshness.** Use CLA-090's `fresh` rule. Fewer than 4 fresh families gives `NO_FRESH_QUOTE` (UNVERIFIED, never PASS).
3. **Venue freshness.** Kalshi bid/ask must be at most 60 s old at submit. Width above 5c gives `WIDE_QUOTE` (FLAG; CLA-125 quote-width trap).
4. **Live state freshness.** `tape_age_s ≤ 120` and no score mismatch, or `LIVE_STATE_STALE` (UNVERIFIED). Cross-check the score against the Kalshi ladder (highest rung with a 99c+ YES bid), per the CLA-124 stale-score trap [P].
5. **Model freshness.** If `t_ref` is more than 6 h old and any of steps 1 to 4 changed state since `t_ref`, re-price the leg: re-quote, do not shift probabilities (CLA-114 [P]).

### 3.4 Gate rules

| Rule | Condition | Flag | Status | Evidence |
|---|---|---|---|---|
| **D0** | Any `dir_tag` | `DIR_*` logged | no change | Six null briefs, §2.1–2.2 |
| **G1a** | `qb_status ∈ {OUT, DOUBTFUL, INACTIVE}`, or the official starter differs from `expected_qb` | `QB_CHANGED` | **BLOCK** all same-team `pass_qb`/`pass_rec` legs, then re-price opponent passing legs and the game total | CLA-313 78.2% vs 84.7% [P]; §2.4 |
| **G1b** | `qb_status = QUESTIONABLE` (or GTD) inside T-6h | `QB_UNCERTAIN` | FLAG (re-quote at T-30m; BLOCK if still uncertain at submit) | CLA-114: Day-To-Day players sit 29–69% depending on horizon (NBA) [P] |
| **G1c** | LIVE and `active_qb_live ≠ expected_qb` | `QB_CHANGED_LIVE` | BLOCK | §2.4 |
| **G1d** | Status source stale (> 30 min) | `QB_STATUS_STALE` | UNVERIFIED | §3.3 |
| **G1e** | Sharp-consensus implied team total down ≥ 2.5 points since `t_ref` with no identity news on file | `ITT_IDENTITY_ALARM` | FLAG all same-team passing legs; fetch identity sources at once; BLOCK if not resolved by submit | CLA-591: 22 of 32 such drops were starter changes [P] |
| **G2** | `dp_book ≤ −0.02` (4+ fresh families) | `SHARP_MOVED_AGAINST` | FLAG; BLOCK at ≤ −0.04 | CLA-090 §1.3/§1.6 [P] |
| **G3** | `dp_venue ≤ −2c`, confirmed | `VENUE_MOVED_AGAINST` | FLAG; BLOCK at ≤ −5c | CLA-090 §1.3 [P] |
| **G3s** | Book moved, venue did not absorb (`absorbed_share < 0.5`) | `STALE_VENUE_PRICE` | adds to G2; shadow-only | CLA-090 §2.6 [P] |
| **G4** | LIVE and `cls ∈ {pass_qb, pass_rec}` | `LIVE_PASSING_UNMODELED` | **BLOCK** | §2.3; LIVE_LEG_STATUS.md |
| **G4b** | LIVE, other classes | `LIVE_UNMODELED` | FLAG (UNMODELED label; `model_p` may not be a floor input) | LIVE_LEG_STATUS.md |
| **G5** | `is_prot` YES with ask < 0.96 | `PROT_YES_UNDER_96C` | FLAG | CLA-276/296 [P] |
| **G5b** | YES player prop not on a `*PROT` series | `YES_PROP_NOT_PROT` | BLOCK | Standing order |
| **G6** | `same_player_n ≥ 1` | `SAME_PLAYER_STACK` | FLAG; builder keeps the safest rung only | CLA-313 r 0.55, CLA-407 [P] |
| – | Sport outside the six | `NON_CORE_SPORT` | UNVERIFIED, no signal | Standing order |

**What a consumer does** (same words as CLA-090 §2.7):
- **FLAG** means re-price now, and keep the leg only if it still clears its rung floor.
- **BLOCK** means replace it with a different player in the same rung class. On a `QB_CHANGED` block, the replacement may not come from the same team's passing game (`exclude_team_passing=true`). If the safer ceiling rung is at its exposure cap, switch player; never drop to a tighter rung. A YES prop is replaced only by another `*PROT` market, and the ticket keeps Protected Picks enabled (`keep_prot=true`). A Dabble slip is refilled to exactly 16 legs (`dabble_keep_16=true`). NO replacements go through the BP-87 NO-leg gate.
- **UNVERIFIED** is never PASS.

### 3.5 What this means for each leg family

| Family | Rule |
|---|---|
| **Protected star floors** (QB passing yards / completions, WR1 receiving *PROT YES) | Place pregame inside T-90m after G1 passes, at a 96c+ ask. No direction adjustment. Re-quote after any QB news. On a QB change the whole team's passing tree is blocked, not just the QB. |
| **Right-tail breakouts** (300+ passing yards, 40+ yard completion, 100+ receiving) | The only consistent direction-type sign is +0.12 for deep share of misses → H2 yards (§2.1, n.s.) and the CLA-128 20+ yard-reception survivor (Brier −0.00032) [P]. Neither is a 90% leg. Keep these off Kalshi parlays as anchors. In Dabble they are ordinary picks with no direction tilt. |
| **Independent extreme tail-total boosters** (NFL/NCAAF NO Over extreme totals) | These are not independent of same-game QB floors: −0.04 to −0.06 at close +17 to +28 (CLA-313) [P]. Rule: no NO Over tail total in a game where the ticket also holds that game's QB passing floor. A QB change (G1a) re-prices the total before any booster stays on. |
| **Dabble 16-leg** | The gate runs on each candidate. A BLOCK is refilled from the next-ranked different-player leg so the slip stays at exactly 16. No direction tilt in ranking. Rank by the Kalshi mid where one exists (CLA-204 [P]). |
| **Combo multiplier efficiency** | Do not buy multiplier with in-play passing legs (G4). Each one at an 87c ask was worth about 0.82 of its price on the December record [C, 5 games]. Same-player stacks cost accuracy, not just price (G6). |
| **Pre-bet audit** | Write one shadow row per leg (§4) into the immutable pre-bet snapshot. The audit reads `status`. `dir_tag` is information only. |
| **Post-mortem** | For every graded miss, attribute it to {QB change, steam against, in-play, same-player co-miss, period shift, none}. Report the share of misses whose flag fired before placement. The direction tag is reported as a column so its 0-weight null keeps being re-checked for free. |

### 3.6 Mirror and inverse (EE² axis 3)

- **Underthrow mirror = receiver NO ceilings.** A short-missing QB would push receiving yards under. CLA-313 already found NO ceilings flat (+0.2 pp) under the flag [P], and player NO ceiling traps are banned on live tickets. No action.
- **QB-change mirror = backup-QB opponent.** The opponent of a team that loses its starter faces a worse offence. Re-price the opponent's defensive and team-total legs; do not shift them by hand (CLA-114: re-quote, do not shift).
- **Book reaction.** Sportsbooks pull QB props within minutes of starter news. Kalshi moved teammates' props 10–20 minutes after the stamp in the NBA [P]. A missing Kalshi or book ladder on a QB is treated as `QB_UNCERTAIN` until the identity source confirms.

---

## 4. Shadow output schema

One JSON line per evaluated leg, written beside the pre-bet snapshot (`research/claude_architect/reports/CLA-592_scripts/shadow/<slate>_<label>.jsonl` during research; the production location is the owner's choice).

```json
{
  "schema": "cla592_dir_live_gate_v1",
  "evaluated_utc": "2026-12-29T00:41:07+00:00",
  "ticker": "KXNFLPASSYDSPROT-...",
  "side": "yes",
  "sport": "NFL",
  "cls": "pass_qb",
  "player": "QB short name",
  "team": "XXX",
  "game_key": "XXXYYY",
  "phase": "PRE",
  "ask": 0.96, "bid": 0.94, "model_p": 0.955, "is_prot": true,
  "dir_tag": "DIR_SHORT", "dir_weight": 0.0,
  "flags": ["QB_UNCERTAIN"],
  "status": "FLAG",
  "detail": {"expected_qb": "...", "listed_status": "QUESTIONABLE", "qb_status_age_min": 7.5,
             "dp_book": -0.006, "dp_venue": 0.0, "steam_severity": null,
             "tape_age_s": null, "period": null, "sec_remaining": null},
  "keep_prot": true, "dabble_keep_16": true,
  "replace_hint": null,
  "outcome": null
}
```

- `status`: PASS / FLAG / BLOCK / UNVERIFIED.
- `flags` is a closed list: `QB_CHANGED`, `QB_UNCERTAIN`, `ITT_IDENTITY_ALARM`, `QB_CHANGED_LIVE`, `QB_STATUS_STALE`, `QB_STATUS_UNKNOWN`, `SHARP_MOVED_AGAINST`, `VENUE_MOVED_AGAINST`, `STALE_VENUE_PRICE`, `NO_FRESH_QUOTE`, `LIVE_PASSING_UNMODELED`, `LIVE_UNMODELED`, `LIVE_STATE_STALE`, `LIVE_STATE_MISSING`, `WIDE_QUOTE`, `PROT_YES_UNDER_96C`, `YES_PROP_NOT_PROT`, `SAME_PLAYER_STACK`, `NON_CORE_SPORT`.
- `replace_hint`, present only on BLOCK, is `{"rule": "different_player_same_rung_class", "exclude_team_passing": bool, "keep_prot": true, "dabble_keep_16": true}`.
- `outcome` is filled by the grader after settlement and is the only field written later.
- No field names a stake, an order verb or a price to trade.

---

## 5. Prototype

`research/claude_architect/reports/CLA-592_scripts/cla592_direction_live_gate.py` uses only the standard library and was **not executed**, because the runner refuses `python3 script.py`. It implements §3.3–§3.4 and writes the §4 rows. Inputs are a candidate-leg list, the CLA-090 scanner lookup, a QB-identity file, live-state tape rows and pregame direction tags. Outputs are one shadow JSONL and a status-count line on stdout. It reads no environment variables and touches no database.

Core logic (pseudocode):

```
for leg in candidates:
    if sport not in CORE6: UNVERIFIED NON_CORE_SPORT; continue
    if sport in {NFL, NCAAF} and cls in {pass_qb, pass_rec}:
        log dir_tag (weight 0)
        G1: qb status fresh <= 30 min else UNVERIFIED
            OUT/DOUBTFUL/INACTIVE or starter != expected -> BLOCK (exclude team passing)
            QUESTIONABLE -> FLAG
            live passer != expected (2 reads) -> BLOCK
    G2/G3: scanner dp_book / dp_venue thresholds (CLA-090) else NO_FRESH_QUOTE
    if LIVE: tape fresh <= 120 s and no mismatch else UNVERIFIED
             passing class -> BLOCK; other -> FLAG UNMODELED
    G5: width > 5c FLAG; *PROT YES < 96c FLAG; YES prop not *PROT BLOCK
    G6: second leg on same player -> FLAG
    status = max severity (PASS < FLAG < UNVERIFIED < BLOCK)
```

Before any use: add fixtures for each rule (a QB OUT row, a stale status, a 2 pp move, a live passing leg, a 95c *PROT YES, a same-player pair). Run them once the runner allows Python, and check one real pre-Dec-27 ticket's receipts (`data/real_bets/<slate>_<label>.json`, jq-readable, no outcomes) through the gate in dry mode.

---

## 6. Promotion criteria

| Item | To move from shadow to the pre-bet audit (Blaine sign-off required in every case) |
|---|---|
| `dir_weight` above 0 (any direction overlay, pregame or live) | Forward, first-observation legs after a registered freeze: ≥ 300 legs across ≥ 40 games in the 85%+ band. A game-clustered Brier difference against the **Kalshi mid** with its 90% interval entirely below 0, forward t ≥ 3.0, the same sign in both halves of the forward window, counted in the multiple-testing ledger (this brief adds 8 tests), with one untouched holdout. Given §2.2 effect sizes (≤ 0.005 Brier), this is not reachable within the 2026 NFL season. |
| G1 (QB identity BLOCK / FLAG) | Hygiene rule, no edge claim needed. Requirements: 2 weeks of shadow rows with zero false BLOCKs on the identity check (a BLOCKed QB who then started and played the whole game), and the post-mortem attribution showing which misses it would have removed. |
| G2/G3 | Follow CLA-090's §5 gates. This brief adds nothing to their thresholds. |
| G4 (in-play passing BLOCK) | Already the policy direction of LIVE_LEG_STATUS.md. Lifting it needs that file's criterion: a registered live_p rule beating the ask on 30+ games and 150+ first-observation legs in the cell. |
| G6 | Already measured (CLA-313/407). Promotion is a portfolio-policy decision for Blaine, not an edge question. |

---

## 7. Open tests and the exploration log (Maya / Sora)

**Maya's red-team notes on this brief:**
- The §2.3 timing table is not a test. It has 5 in-play games, repeated tickers across tickets, and asks recorded at fill. It argues for a gate on an UNMODELED class, which needs no edge claim, and should not be quoted as a "−16 pp live edge".
- §2.2 has a December period shift of +3.5 to +4.6 pp on every leg. Any overlay fitted on Oct–Nov looks worse than it is in December. That is why the Brier differences are compared against the same control, not the constant.
- ESPN's short/deep tag uses 15 air yards. It is not overthrow vs underthrow: an underthrown deep ball is still "deep". The catalog's NEEDS SCRAPER label stands.
- ESPN pickcenter spread/total in the extract (`sp`, `ou`) may be a look-ahead close. They were not used in any test.

**Queued tests** (not run; each counts as a ledger entry when run):
- **T592-1 (NFL, forward):** score G1 on the remaining 2026 regular-season games in shadow. Metric: share of graded passing-leg misses that had a QB flag before placement.
- **T592-2 (NFL, Sora note):** H1 deep share of misses → H2 yards, partial +0.12 (same sign Oct–Nov and Dec, n.s.). Re-test on 2025 ESPN play text if an archive exists. It is a deep-intent volume trait, not accuracy, so expect it to be priced.
- **T592-3 (NCAAF steam × direction):** join ESPN short/deep incompletion shares (as-of) to `CLA-113_scripts/games_ncaaf.jsonl` open/close. Does the close move against the passing side of high short-miss QBs more than average, and does the leg outcome follow the close (pass-through)? This is the only sport where both pieces exist.
- **T592-4 (contrarian, wind × deep-miss):** outdoor NFL/NCAAF games with forecast wind ≥ 15 mph × the QB's deep-miss share → passing yards floors and the NO Over game total. Needs a weather-at-kickoff source (CLA-086 noted the gap).

**Exploration-log bullets** (for `research/alpha_scanner/EXPLORATION_LOG.md`, to be appended by its owner):
- Miss direction does not persist within a game (r 0.04, n 121). Dead end for live gating.
- Overall short-miss rate persists within a game (r 0.24) but is mostly completion %. It does not lift H2 legs walk-forward.
- The real NFL losses in December were in-play legs and same-player stacks. A QB-identity check and an in-play passing BLOCK cover the mechanisms with evidence.
- Hypothesis for Maya: wind × deep-miss QB (T592-4).

---

## 8. Reproduction

All programs are inline jq, run from `/workspace/master-betting/research/claude_architect/reports/CLA-592_scripts/` unless noted. Source files are passed by explicit name, because a glob over `data/` is refused in this runner.

**P1 — per-half extract** (writes `qb_halves.jsonl`; run in `data/raw/grading/` with the 89 `espn_nfl_*.json` names listed explicitly):

```
jq -c '(.header.competitions[0]) as $c
 | ($c.competitors | map({key: .team.id, value: .team.abbreviation}) | from_entries) as $tm
 | ($c.competitors | map(select(.homeAway=="home"))[0].team.abbreviation) as $home
 | (.pickcenter[0] // {}) as $pc
 | (($c.date | sub("Z$";":00Z") | fromdateiso8601) - 28800 | strftime("%Y-%m-%d")) as $ptd
 | select($ptd < "2026-12-27")
 | [ .drives.previous[]?.plays[]?
     | select(.type.text | IN("Pass Reception","Pass Incompletion","Passing Touchdown","Pass Interception Return"))
     | (.text | capture("(?<q>[A-Z][A-Za-z.-]+) pass (?<rest>.*)")?) as $m | select($m != null)
     | {q: $m.q, tm: $tm[.start.team.id], h: (if .period.number <= 2 then 1 else 2 end),
        c: (.type.text | IN("Pass Reception","Passing Touchdown")),
        i: (.type.text == "Pass Interception Return"),
        deep: ($m.rest | test("^(incomplete )?deep")),
        y: (if (.type.text | IN("Pass Reception","Passing Touchdown")) then .statYardage else 0 end)} ]
 | group_by(.q + "_" + .tm + "_" + (.h|tostring))
 | map({gid: $c.id, ptd: $ptd, done: $c.status.type.completed, home: $home, sp: $pc.spread, ou: $pc.overUnder,
        q: .[0].q, tm: .[0].tm, h: .[0].h, att: length, cmp: (map(select(.c))|length),
        yds: (map(.y)|add), int: (map(select(.i))|length),
        inc_s: (map(select((.c|not) and (.i|not) and (.deep|not)))|length),
        inc_d: (map(select((.c|not) and (.i|not) and .deep))|length),
        att_d: (map(select(.deep))|length)})[]' <89 files>
```

Golden values: 363 rows, 81 games, Pacific dates 2026-10-22 to 2026-12-26.

**P2 — within-game correlations.** Slurp, group by `gid_q_tm`, keep pairs with `att ≥ 10` in both halves (n = 121), and compute Pearson r with `def corr(a;b)` and the partial `pc(x;y;z) = (r_xy − r_xz·r_zy)/sqrt((1−r_xz²)(1−r_zy²))`. Golden values: short-miss r 0.243, direction share r 0.041, completion % r 0.173.

**P3/P4 — halftime walk-forward and paired deltas.** Rows have H1 `att ≥ 10`, H2 defaulting to zero. Train is `ptd < "2026-12-01"`. Tercile cuts are `[s[n/3], s[2n/3]]` on training values (direction cuts 0.1875 / 0.3571, short-miss cuts 0.200 / 0.278, H1 yards cuts 94 / 140, H1 completions cuts 9 / 12). Control rates are shrunk with 2 pseudo-rows and tercile shifts with 5. Output is `halftime_wf.jsonl` and `halftime_wf_deltas.jsonl` (golden values in §2.2).

**P5 — real-leg timing table.** On `CLA-407_scripts/dec_nfl_legs_v2.jsonl`: `select(.d < 261227 and (.o=="hit" or .o=="miss") and .ask != null)`, `pass = (.cls|test("^pass"))`, timing bucket from `.timing` and `.lead_h`, grouped by `[pass, bucket]` (golden values in §2.3).

**P7 — direction vs ITT move.** Run `cat CLA-128_scripts/tg.jsonl CLA-591_scripts/glx.jsonl | jq -s` and build a map from the `mk=="_tg"` rows keyed by `k`. Join glx rows (`ok==1`) on `g + "|" + tm`, keep `f.ok==1` and `f.natt >= 150`, and cut terciles of `f.dir` (pooled). Report mean `mv` with SE and mean `py − empy`. Golden value: n = 1,277.

**P6 — QB changes.** On `qb_halves.jsonl`, group by `gid_tm` and passer and count team-games with 2+ passers having 5+ attempts. Golden value: 5 of 162.

**Runner notes.** python3 script execution was refused, and there is no duckdb binary. A glob over `data/raw/grading` needs approval, so pass names explicitly. `mkdir` inside a refused compound command does not run, so create folders with the file writer. `cd` combined with `>` is refused, so use absolute paths. The analysis took about 6 minutes of wall clock (04:24–04:30 PT) plus writing.
