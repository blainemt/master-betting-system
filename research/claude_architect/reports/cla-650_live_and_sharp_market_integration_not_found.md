# CLA-650 — Live and Sharp-Market Integration: "Not found"

Claude Architect, worker 5 · 2026-12-28, about 06:22–07:00 AM PT · research, spec and prototype only.

**Topic source.** `research/discovery/2026-12-24_discovery.md` §"Not found": no new subreddit, GitHub repo or Kaggle page was verified that run. As in CLA-465 and CLA-557, the operational reading of "Not found" is **missing evidence at placement**: a leg placed with no ask, no bid, no fill row, no tracker quote before placement, no model probability, no injury status, or with Protected Picks off or unrecorded. This brief asks how that state combines with (a) sharp-book steam and injury news from The Odds API feed and (b) live in-game state, and how it should gate or boost legs before placement.

**Holdout.** Every graded row is from a game dated Dec 26, 2026 or earlier (inputs are the CLA-465/557 Dec 3–26 extracts). No Dec 27+ result was opened. Today's prewarm pool (`data/prewarm_pool/latest_pool.json`, generated 04:31 AM PT Dec 28) was read only for field coverage, not results.

**Method note.** `python3` needed approval in this runner and did not run. Every number below comes from an inline, read-only `jq` program over JSONL files already on disk (bodies in `CLA-650_scripts/README.md`). No SQLite database, `-wal`/`-shm` file, network call, order or RFQ was touched. The pseudocode in §9 and `CLA-650_scripts/cla650_found_live_gate.py` are **unexecuted**.

---

## 1. Executive summary

1. **Missing evidence does not compound live or steam risk.** Missing-evidence legs are placed in play far more often (no-ask / untracked legs 33.1% in play vs 13.2% overall). But against their own price, flagged in-play legs hit at or above price: no-ask legs in the first 20 minutes +1.6 pp (n 137, SE 2.8), after 20 minutes +2.7 (n 25). Unflagged in-play legs are −0.9 and −2.5.
2. **The one alarming raw cell is sport mix.** In-play legs with no tracker quote before placement are −8.2 pp against the as-of class base in the first 20 minutes (n 144, 19 games, SE 4.0). Inside date × sport × class strata the in-play gap is **+3.1 pp (SE 3.5, 15 strata, 181 vs 343 legs)**. The raw gap comes from NFL and NHL in-play legs, which the tracker barely covers. Within NBA, the no-tracker in-play legs are +0.1 pp against price (n 272).
3. **Walk-forward offsets lose in all 10 arms** (5 flags × live/pregame, expanding by date, test Dec 16–26, shrink n/(n+50)). Best: no-ask × live, ΔBrier +0.0002 (z 0.33). Worst: any-flag × pregame, −0.0012 (z −1.94, wrong direction). Missing evidence is **not a probability signal**, live or pregame, which confirms CLA-465 and CLA-557.
4. **Calibration holds by band.** Flagged legs: 85–90¢ hit 85.9% at a mean price of 87.5% (n 1,565, Brier 0.120); 90–95¢ hit 90.0% at 91.9% (n 1,417). Unflagged: 86.1% at 87.4% and 91.0% at 91.8%. Both sets sit 1–2 pp under price in the core bands, which is the known ask-over-mid markup, not a flag effect.
5. **The real cost of "not found" is blindness, not misses.** The steam, re-quote and in-play gates from CLA-607/629/637/640/641 need a pre-placement quote path. That path exists for only **48% of NBA pregame placements, 41% NHL, 90% NCAAB, and 0% NFL/NCAAF**, and **8% of NHL in-play placements**. Only 20–32% of NBA/NHL pregame placements had a quote no older than 90 minutes. On these legs every live and sharp gate passes silently because it has nothing to read.
6. **Code audit: three fail-open paths and one key mismatch** (read-only; no code changed):
   - `prewarm_pool.py:1177` drops a prop only when `injury_status` is Out/IR/Suspended. When the player is missing from the model file, `injury_status` is `None` and the leg passes. Today's pool has exactly this case: 2 `NO_MODEL_P` *PROT props (Paul George STL, Collin Murray-Boyles BLK) with no injury status at all.
   - `prewarm_pool.py:1183` keeps legs whose `best_p` is `None` (the probability gate fails open). The placer's `validate_negative_edge_legs` later fails closed on a missing `model_p`, so this is caught downstream, but only on the placer path. CLA-577 found the manual path skips it.
   - `sharp_age_min` is cache-file mtime (`prewarm_pool.py:598`), not bookmaker `last_update`. Prop caches are accepted up to 720 minutes old (`:577`). The pool stores no per-leg Kalshi quote timestamp, only `generated_pt`.
   - The pool marks live legs with `phase: "live"`, but `preplacement_gate.leg_is_live` reads only `is_live` / `live`. A pool-sourced in-play leg is therefore treated as pregame by the late-news gate. That fails closed (the late report goes stale after 120 minutes), so it is safe, but the exemption never fires and in-play legs get no live-specific check.
7. **Deliverable.** A **FOUND × FRESH evidence gate** (`cla650.found_live.v1`, §9). Each evidence item gets one of three states: FOUND_FRESH, FOUND_STALE or NOT_FOUND. NOT_FOUND blocks only when the gate that needed the item cannot be evaluated another way: injury status for a player prop pregame, a fresh quote for an in-play leg, the consensus total for a tail-total booster. Otherwise NOT_FOUND is logged and does **not** move the leg probability. No leg is boosted for having evidence. **Promotion: none.** The gate is an audit and coverage fix, so shadow first (§10).

---

## 2. Data and joins

| Input | Rows | Use |
|---|---|---|
| `CLA-557_scripts/rows557b.jsonl` | 10,953 placed legs (Dec 3–26) | Flags `fA` no ask, `fB` no bid, `fF` no fill row, `fT` no tracker quote before placement, `fM` no model p, `fI` NBA no tracker injury label, `unt` untracked fill, `pp` Protected Picks; as-of class base `base`; price `p2` (placer mid → placer ask → tracker mid fallback) |
| `CLA-641_scripts/tl_lead.jsonl` | 9,761 | `lead` = minutes from placement to start (tracker tip, NFL kickoff file) |
| `CLA-641_scripts/pl_join.jsonl` | 4,470 | Pre-placement quote state: `nq`, `age`, `mnow`, `m60`, `wnow`, `mlast` |
| `CLA-644_scripts/j644.jsonl` | per contract | Tracker F/H/L mids, ESPN injury labels `fi/hi/li` |

Join key: `ticket | market | side`, where `ticket` is the second `-` segment of the `KXMVECROSSCATEGORY` combo ticker. Output: `CLA-650_scripts/j650.jsonl` (10,953 rows). Coverage: `lead` 8,643 rows, pre-placement quote 4,453, tracker path 4,224. In play (`lead ≤ 0`): 1,140.

Phases: P1 more than 6 h before start, P2 1–6 h, P3 0–1 h, L1 0–20 min in play, L2 more than 20 min in play. Cells keep legs with at least 30 prior as-of class legs (`np > 29`). Residuals are y − p2 (price) and y − base (as-of class hit rate). SEs are game-clustered.

**ESPN injury labels are too sparse to test.** On the placed legs they read "Not listed" 2,513, Day-To-Day 23, Questionable 3, null 8,414. CLA-557's NBA Day-To-Day cell (−7.9 pp, n 10) stays a shadow lead. It is not re-tested here.

---

## 3. In-play share by evidence flag

| Flag | Legs with lead | In play | Share in play |
|---|---|---|---|
| all legs | 8,643 | 1,140 | 13.2% |
| `fA` no ask (= untracked fill) | 891 | 295 | **33.1%** |
| `fF` no fill row | 934 | 260 | 27.8% |
| `fM` no model p | 1,133 | 339 | 29.9% |
| `fT` no tracker quote before placement | 4,269 | 694 | 16.3% |
| `fI` NBA no injury label | 2,558 | 378 | 14.8% |

The in-play untracked fills are mostly `U_…` / `U16_…` manual tags and `D23N_…` / `D23_LIVE_…` waves (`U_Y3YMFGARX` 36 legs, `D23N_100` 35, `U16_TEIRXGR6S` 34, placed up to 182 minutes into the game). **Missing evidence and in-play placement share one source: manual and live-wave tickets placed outside the placer.** A gate has to handle both together.

---

## 4. Hit rate by phase × flag (P1)

Placement level, residual against price p2 (pp, game-clustered SE). Full table in `p1_phase_flag.json`.

| Phase | All legs n / hit / r (SE) | `fA` = 1 | `fA` = 0 | `fT` = 1 | `fT` = 0 | `fM` = 1 |
|---|---|---|---|---|---|---|
| P1 > 6 h | 609 / 81.3 / −4.1 (3.7) | 5 / — | 604 / −4.1 (3.7) | 463 / −1.1 (2.5) | 146 / −13.3 (11.2) | 5 / — |
| P2 1–6 h | 3,656 / 85.8 / −0.9 (1.4) | 37 / +11.6 (3.7) | 3,619 / −1.1 (1.4) | 1,753 / −0.7 (2.2) | 1,903 / −1.2 (1.6) | 61 / +4.2 (1.8) |
| P3 0–1 h | 1,530 / 87.6 / +2.8 (2.5) | 64 / −9.6 (4.5) | 1,466 / +3.3 (2.5) | 557 / +4.4 (5.6) | 973 / +1.8 (2.0) | 174 / +21.6 (8.6)* |
| L1 0–20 min | 340 / 87.1 / +0.1 (1.9) | 137 / **+1.6 (2.8)** | 203 / −0.9 (2.6) | 91 / −6.9 (4.8) | 249 / +2.7 (1.8) | 9 / — |
| L2 > 20 min | 480 / 81.7 / −2.2 (2.0) | 25 / +2.7 (5.9) | 455 / −2.5 (2.1) | 294 / −1.3 (2.7) | 186 / −3.6 (3.5) | 126 / +0.9 (4.8) |

\* Empty-book / out-of-band quotes (p2 mean 68.7%). This is the CLA-557 artefact: an empty-book price is not a probability.

Read: (i) the no-ask in-play legs are no worse than priced in-play legs. (ii) The only negative flag × live cell is `fT` × L1 (−6.9 against price, n 91 on only 7 games; −8.2 against base, n 144). (iii) The P3 no-ask cell (−9.6, n 64, 19 games) is pregame, matches no other cell, and is one of 50 descriptive cells. The Holm threshold for 50 cells is |z| ≥ 3.29, and it fails that.

**Against the as-of class base**, the steepest in-play cell is `fM` × L2: −7.7 pp (n 167, SE 3.5). Against price it is +0.9. That is price composition again: those legs were cheap, at a mean price of 76%.

---

## 5. Is `fT` × in-play real? Stratified test (P3)

In-play legs only, flagged minus unflagged within date × sport × class strata, weights n₁n₀/(n₁+n₀):

| | Strata | n flagged | n unflagged | Estimate | SE |
|---|---|---|---|---|---|
| `fT` × in play | 15 | 181 | 343 | **+3.1 pp** | 3.5 |

By sport, in play, against price:

| Sport | `fT` = 0: n / r (SE) | `fT` = 1: n / r (SE) |
|---|---|---|
| NBA | 380 / −1.3 (2.1) | 272 / +0.1 (1.5) |
| NCAAB* | 42 / +17.8 (6.5) | 24 / +9.4 (8.4) |
| NFL | 0 | 22 / −38.9 (19.2), 2 games |
| NHL | 13 / −20.8 (6.2), 2 games | 67 / −6.1 (7.8), 4 games |

\* NCAAB is excluded from live tickets by standing order. It is shown for completeness only.

The flagged in-play composition is the tell. NFL in-play *PROT floors went 2 for 8 (`D21_NFLNBA70_*`), NFL standard YES props went 6 for 10 (`U_VPF6MXO5C`), and NBA in-play ALT_SPREAD_NO went 13 for 20 (`D23N_*`). NFL has no tracker series at all (CLA-557), so every NFL leg is `fT` = 1. **The flag carries no information beyond sport and class. In-play NFL legs are thin and loss-heavy, and the reason is NFL in-play placement (CLA-641: −4.1 pp against the ask in play), not the missing quote.**

---

## 6. Steam and quote age × missing evidence (P2)

Legs that had a pre-placement tracker quote, against price:

| 60-min drift before placement | not flagged (`fA`/`fF`/`fM` = 0) | flagged |
|---|---|---|
| flat (\|Δ\| < 3¢) | 2,979 / 86.0 / −0.2 (1.3) | 271 / 86.0 / +0.2 (2.2) |
| against (≤ −3¢) | 16 / 68.8 / −11.8 (10.8) | 1 |
| toward (≥ +3¢) | 15 / 80.0 / −6.7 (15.8) | 5 |
| no 60-min-earlier quote | 167 / 79.0 / −9.1 (4.0) | 3 |

| Quote age at placement | not flagged | flagged |
|---|---|---|
| ≤ 90 min | 1,964 / −2.0 (1.6) | 157 / −2.2 (3.0) |
| > 90 min | 1,213 / +1.2 (1.7) | 123 / +3.2 (3.2) |

- **Steam × not-found is untestable.** Only 37 legs with a pre-placement quote moved 3¢ or more in the prior hour. The tracker's 60-minute drift is almost always flat at placement, so CLA-640's ≥4¢ steam block fires on about 1% of legs where it can be computed at all.
- **"No quote 60 min earlier" is the one live-relevant gap**: −9.1 pp (n 167, 29 games, SE 4.0, z −2.3). These are legs whose first tracker quote came less than an hour before placement, so they are newly listed or newly in band. This is a **quote-history depth** effect and is distinct from the flags. It is one cell among many, so it stays a shadow lead (**S650-1**, §10), not a rule.
- Quote age above 90 minutes is not worse here (+1.2 / +3.2), which agrees with CLA-637: age losses come from one-sided books, and age is null once width is 5¢ or less.
- **Post-placement drift is blind for `fT` legs.** 2,699 of the 2,773 pregame `fT` legs never enter the tracker before tip (`nolm`), so even a T−15 re-check has nothing to read. The tracker does not cover them at all.

---

## 7. Walk-forward offset test (P4) and calibration (P5)

**P4.** For each flag F and phase (live / pregame) and each test date from Dec 16 to Dec 26, the offset is δ = Σ(y − p2) / (n + 50) over flagged legs on strictly earlier dates. The test compares p2 with clip(p2 + δ). ΔBrier = Brier(p2) − Brier(p2 + δ); positive means the offset helps.

| Flag | Phase | n test | Games | Brier p2 | Brier p2 + δ | ΔBrier | z |
|---|---|---|---|---|---|---|---|
| `fA` | live | 162 | 30 | 0.0992 | 0.0990 | +0.0002 | 0.33 |
| `fA` | pre | 106 | 37 | 0.1574 | 0.1595 | −0.0021 | −0.85 |
| `fF` | live | 154 | 27 | 0.0972 | 0.0970 | +0.0002 | 0.35 |
| `fF` | pre | 185 | 38 | 0.1197 | 0.1211 | −0.0014 | −1.01 |
| `fM` | live | 118 | 9 | 0.1706 | 0.1738 | −0.0033 | −0.98 |
| `fM` | pre | 140 | 18 | 0.0615 | 0.0631 | −0.0016 | −0.59 |
| `fT` | live | 368 | 27 | 0.1521 | 0.1540 | −0.0019 | −1.40 |
| `fT` | pre | 2,124 | 88 | 0.1181 | 0.1196 | −0.0014 | −1.71 |
| any | live | 530 | 51 | 0.1360 | 0.1372 | −0.0012 | −1.24 |
| any | pre | 2,242 | 108 | 0.1200 | 0.1212 | −0.0012 | −1.94 |

**No arm improves Brier by a meaningful amount, and 8 of 10 get worse.** The price p2 is the leg probability whether evidence is missing or not, and whether the leg is placed live or pregame.

**P5 calibration (`p5_coverage_cal.json`)**, legs with a price, n > 29 class priors:

| Price band | Unflagged n / hit / mean p2 / Brier | Flagged (any of `fA`/`fF`/`fM`/`fT`) n / hit / mean p2 / Brier |
|---|---|---|
| < 80¢ | 476 / 69.3 / 71.9 / 0.230 | 646 / 73.2 / 70.1 / 0.215 |
| 80–85¢ | 586 / 84.1 / 82.9 / 0.133 | 656 / 82.0 / 82.5 / 0.147 |
| 85–90¢ | 1,342 / 86.1 / 87.4 / 0.119 | 1,565 / 85.9 / 87.5 / 0.120 |
| 90–95¢ | 1,261 / 91.0 / 91.8 / 0.082 | 1,417 / 90.0 / 91.9 / 0.090 |
| 95¢+ | 50 / 98.0 / 95.8 / 0.020 | 322 / 98.1 / 96.4 / 0.018 |

For the research priority (85%+ and 90%+ legs), the flagged 90–95¢ band misses price by 1.9 pp and the unflagged band by 0.8 pp. Game-clustered, that 1.1 pp difference is inside noise (about 105 vs 171 games).

---

## 8. Evidence coverage at placement: what the live and sharp gates can actually see

Share of placed legs (%) with each evidence item, by sport × phase (`p5_coverage_cal.json`; UNK = no start time joined):

| Sport | Phase | n | Ask | Fill row | Tracker quote before placement | 60-min steam computable | Quote ≤ 90 min old | Pre-tip mid | Model p | PP = true | Any flag |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | pre | 4,458 | 92.5 | 91.5 | 51.1 | 48.2 | 31.8 | 51.6 | 91.2 | 21.2 | 50.7 |
| NBA | live | 758 | 74.7 | 79.3 | 50.1 | 49.5 | 30.2 | 31.5 | 84.6 | 37.9 | 66.5 |
| NHL | pre | 1,599 | 97.8 | 97.8 | 43.4 | 41.2 | 20.1 | 43.7 | 93.0 | 0 | 57.2 |
| NHL | live | 155 | 69.0 | 69.0 | **8.4** | 8.4 | 1.9 | 8.4 | 8.4 | 0 | 100 |
| NFL | pre | 389 | 55.3 | 46.3 | **0** | 0 | 0 | 0 | 44.2 | 0 | 100 |
| NFL | live | 125 | 76.8 | 76.8 | 0 | 0 | 0 | 0 | 73.6 | 0 | 100 |
| NCAAB* | pre | 1,057 | 95.2 | 95.2 | 90.4 | 90.3 | 58.8 | 87.3 | 93.1 | 0 | 12.4 |
| NCAAF | UNK | 13 | 46.2 | 23.1 | 0 | 0 | 0 | 0 | 0 | 46.2 | 100 |

"PP = true" is the Protected Picks flag as recorded on fill rows. A 0 means not recorded as true; CLA-465 found false on 26 tickets and nothing recorded on 203.

**Implication.** CLA-607 (re-quote when the last quote is more than 2 h before tip), CLA-629 (re-quote when stale over 90 min), CLA-640 (block on unabsorbed steam ≥ 4¢ against) and CLA-641 (in-play placement −4.1 pp) are each written against a tracker quote path. Under today's coverage those gates are blind on about half of NBA/NHL pregame legs and on all NFL legs. Being blind is not a probability penalty (§7). It is an audit defect: **the gate reports PASS when it should report NOT_EVALUATED.**

**Today's pool (Dec 28 04:31, fields only):** 171 legs (NBA 138, NHL 21, NFL 6, NCAAF 6), all pregame. `model_p` null on 47, `sharp_p` null on 126, both null on 2 (the two `NO_MODEL_P` *PROT props with `injury_status` null). `sharp_age_min` = 0.0 on all 45 sharp legs, because the cache was fetched in the same run, which says nothing about bookmaker update times. Drops: price/rules 2,031, collapse 210, dedupe 27, prob_gate 8, injury_out 0.

---

## 9. Specification: `cla650.found_live.v1` evidence gate

### 9.1 Evidence items (exact definitions)

Each item E is computed at placement time `t_place` (UTC). Its state is one of FOUND_FRESH, FOUND_STALE or NOT_FOUND.

| Item | Source at `t_place` | FOUND_FRESH if | FOUND_STALE if | NOT_FOUND if |
|---|---|---|---|---|
| `ask` | Kalshi orderbook GET for the leg's side | ask present, `t_place − t_quote ≤ 5 min` (pregame) or `≤ 60 s` (in play) | present but older | no ask / empty book |
| `bid` | same GET | bid ≥ 0.30 (CLA-637 one-sided threshold) | 0 < bid < 0.30 (one-sided) | no bid |
| `quote_hist` | forward tracker `log.jsonl` (contract, side) | ≥ 1 quote in `[t_place − 75, t_place − 45]` min **and** last quote ≤ 90 min old | last quote > 90 min old, or no quote 45–75 min earlier | 0 tracker quotes before `t_place` |
| `steam60` | tracker mid now − mid 60 min earlier | computable from `quote_hist` FOUND_FRESH | — | `quote_hist` ≠ FOUND_FRESH |
| `sharp_game` | Odds API game payload | the matched bookmaker's `last_update` ≤ 20 min before `t_place` | matched, `last_update` older | no matched event or outcome |
| `sharp_prop` | Odds API prop cache | bookmaker `last_update` ≤ 60 min | ≤ 720 min | no match / older |
| `injury` (player props, NBA/NFL/NHL) | model-file `injury_status` **or** ESPN/team report row **for this player** | player row found, report `reported_at` ≥ tip − 90 min and ≤ 120 min old | row found, report older | **player not found in any report** |
| `goalie` (NHL legs) | `load_repo_nhl_goalies` | both CONFIRMED | projected only | missing |
| `model_p` | pool `model_p` | present | — | null |
| `start` | Odds API `commence_time` → `phase` | present and `phase` recomputed at `t_place` (not at pool build) | — | Kalshi occurrence only (`start_source` unreliable) |
| `pp` | ticket `protected_picks` | true | — | false or absent |

**`phase` must be recomputed at `t_place`**: `live = commence_utc ≤ t_place`. Write it as both `phase` and `is_live`, so `preplacement_gate.leg_is_live` sees it.

### 9.2 Actions (fail-closed only where a needed gate cannot run)

| Rule | Condition | Action |
|---|---|---|
| G1 PP | `pp` ≠ true on any Kalshi ticket | **BLOCK ticket** (standing order: Protected Picks always on) |
| G2 PROT | YES player prop whose series does not end in `PROT` | **BLOCK leg** (standing order) |
| G3 injury | player prop, pregame, `injury` = NOT_FOUND | **BLOCK leg** (switch players). Today this leg passes `prewarm_pool.py:1177` |
| G4 in-play quote | `phase` = live and `ask` ≠ FOUND_FRESH (60 s) | **BLOCK leg** (CLA-641: in-play fills already pay +5.6¢ markup) |
| G5 tail booster | tail-total / extreme-spread booster with `sharp_game` NOT_FOUND | **BLOCK leg** (already fail-closed: `consensus_total_unmatched`) |
| G6 NHL goalie | NHL leg pregame, `goalie` ≠ FOUND_FRESH | **BLOCK leg** (BP-85 already does this) |
| G7 steam | `steam60` FOUND_FRESH and ≤ −0.04 with sharp not moved the same way | BLOCK leg (CLA-640) |
| G8 blind steam | `steam60` NOT_FOUND | **NOT_EVALUATED**: write the reason, do **not** block, do **not** change p. Fallback: one fresh orderbook GET at `t_place` (fills `ask`/`bid`) |
| G9 history depth | `quote_hist` FOUND_STALE because there is no quote 45–75 min earlier | shadow tag **S650-1** only |
| G10 model | `model_p` NOT_FOUND | BLOCK (existing `validate_negative_edge_legs`; also enforce on manual / `U_` paths, per CLA-577) |
| G11 probability | every other NOT_FOUND / STALE | leg probability stays `p = mid` (CLA-274/586), with no haircut and no boost |

**No boost from evidence.** "All evidence FOUND_FRESH" is not a reason to raise p or the rung. §7 shows evidence state carries no probability information.

**Ceiling rule.** If G3 or G4 blocks the safer ceiling rung of player X, or X's safer rung is at its exposure cap, take the same rung on a different player. Never move to a tighter rung on X.

**Dabble (always exactly 16 legs).** Apply G3, G6 and G11 to every Dabble candidate. A NOT_FOUND injury row replaces the leg with the next-ranked FOUND leg so the slip stays at exactly 16. On NHL slates the goalie / injury window (about 2:30 PM PT) must pass before finalizing.

**Combo multiplier efficiency.** G8 never blocks, so it never shrinks the leg supply (CLA-374: a void is multiplier waste). G3/G4 blocks fall mostly on manual or live tickets (§3), where CLA-641 already found −4.1 pp in play.

### 9.3 Pseudocode

```
for leg in ticket.legs:
    ev = evidence(leg, t_place)            # dict item -> (state, age_s, source)
    leg.phase = "live" if leg.commence_utc and leg.commence_utc <= t_place else "pregame"
    leg.is_live = leg.phase == "live"
    reasons, notes = [], []
    if leg.is_player_prop and leg.side == "yes" and not leg.series.endswith("PROT"): reasons.append("G2_not_prot")
    if leg.is_player_prop and not leg.is_live and ev.injury.state == NOT_FOUND:   reasons.append("G3_injury_not_found")
    if leg.is_live and ev.ask.state != FOUND_FRESH:                               reasons.append("G4_live_quote_not_fresh")
    if leg.kind in BOOSTER_KINDS and ev.sharp_game.state == NOT_FOUND:            reasons.append("G5_booster_sharp_not_found")
    if leg.sport == "nhl" and not leg.is_live and ev.goalie.state != FOUND_FRESH: reasons.append("G6_goalie")
    if ev.steam60.state == FOUND_FRESH and ev.steam60.value <= -0.04 and not ev.sharp_moved_same_way:
        reasons.append("G7_steam_against")
    if ev.steam60.state == NOT_FOUND: notes.append("G8_steam_not_evaluated")
    if ev.quote_hist.state == FOUND_STALE and ev.quote_hist.no_prior_45_75: notes.append("S650_1_shallow_history")
    if ev.model_p.state == NOT_FOUND: reasons.append("G10_model_missing")
    leg.p = leg.mid                        # G11: evidence state never changes p
    emit_shadow_row(leg, ev, reasons, notes)
if ticket.protected_picks is not True: block_ticket("G1_pp_off")
```

### 9.4 Shadow output schema (`cla650.found_live.v1`, one JSONL row per candidate leg)

```
{
  "schema": "cla650.found_live.v1",
  "run_id": str, "t_place_utc": str, "ticket_label": str|null,
  "ticker": str, "side": "yes"|"no", "sport": "nba"|"nfl"|"nhl"|"ncaab"|"ncaaf"|"mlb",
  "cls": str, "game_key": str, "player": str|null,
  "phase": "pregame"|"live", "minutes_to_start": float|null, "start_source": str,
  "mid": float|null, "ask": float|null, "bid": float|null, "width": float|null,
  "evidence": {
    "<item>": {"state": "FOUND_FRESH"|"FOUND_STALE"|"NOT_FOUND", "age_s": float|null, "source": str|null}
  },
  "steam60": float|null, "sharp_move60": float|null,
  "blocks": [str], "notes": [str],
  "decision": "PASS"|"BLOCK"|"NOT_EVALUATED",
  "p_leg": float|null, "p_source": "mid",
  "graded": null            # filled later by the post-mortem join: {"y": 0|1, "graded_at": str}
}
```

### 9.5 Prototype

`CLA-650_scripts/cla650_found_live_gate.py` (stdlib only, **not executed**) implements `evidence()`, the G1–G11 decisions and the row writer against a pool leg dict plus optional tracker / Odds API / injury inputs. It does no network I/O and has no order path. Its test block asserts the two cases seen in today's pool. A `NO_MODEL_P` *PROT prop with null injury → BLOCK `G3` + `G10`. A pregame NBA leg with no tracker history → PASS with note `G8`.

---

## 10. Shadow leads, multiple testing, promotion

**Multiple-testing ledger (`CLA-650_scripts/multiple_testing_ledger.jsonl`):** 50 descriptive phase × flag cells (two anchors), 1 stratified test, 10 walk-forward arms and 8 steam/age cells. Nothing reaches Holm at the family level (smallest p: S650-1, z −2.3, p ≈ 0.02; Holm needs p < 0.05/69 ≈ 0.0007).

| Lead | Definition | Evidence | Status |
|---|---|---|---|
| S650-1 shallow quote history | first tracker quote < 60 min before placement (no quote 45–75 min earlier), pregame | −9.1 pp vs price, n 167, 29 games, SE 4.0 | shadow: tag only |
| S557-1 (carried) | NBA ESPN Day-To-Day player prop | −7.9 pp, n 10 | shadow: tag only |

**Promotion criteria for any leg-probability use (S650-1 or a flag offset):** the standing requirements apply. Paper-test on single contracts; walk-forward ΔBrier > 0 with game-clustered z ≥ 3.0 on forward data after Dec 27 (the sealed holdout stays closed until the Backtest 05 sequence opens it); at least 300 forward legs and 40 games; Holm across this ledger; and Blaine's sign-off. **None qualify today.**

**Promotion criteria for the audit gate itself (G3, G4, phase-key fix, G8 reason code):** these are fail-closed audit fixes, not alpha. Run them in shadow for 3 slates and report. (a) The G3/G4 block rate per sport, which should be under 5% of placer-path legs, because §3 puts most blocks on manual / live waves. (b) G8 NOT_EVALUATED coverage per sport × phase, to compare against §8. (c) Zero change in p for any leg. Then Blaine decides. Nothing here changes live code without his yes. The research-only hold of Dec 27 applies.

---

## 11. Impact on winning each parlay leg

| Lane | Effect of this brief |
|---|---|
| Protected star floors (*PROT YES) | G3 removes floors whose player has no injury row. Today that is 2 of 126 pool props. The 96¢ PROT rule (CLA-276/296) is unchanged and stays the dominant rescue. |
| Right-tail breakouts | No change. Missing evidence is not a tail signal. |
| Independent tail-total / spread boosters | G5 is already enforced (`consensus_total_unmatched` fails closed). The spec adds the bookmaker `last_update` age in place of cache mtime. |
| Dabble 16 | G3/G6 replacement keeps exactly 16 legs. Expected accuracy change about 0 (§7). The gain is avoiding a void from a scratched player. |
| Combo multiplier efficiency | G8 never blocks, so no supply loss. G4 blocks only in-play legs without a fresh book. |
| Pre-bet / post-mortem audit | Main benefit. Every leg row records which gates actually ran. Post-mortems can separate "gate passed" from "gate blind", which CLA-465 showed the panel cannot do today. |

---

## 12. Limitations

- Tracker coverage limits the sample itself. The legs where live/steam evidence is missing are the legs on which steam effects cannot be measured. A fresh orderbook GET at placement (G8 fallback) is the only way to close this for NFL.
- `lead` uses the earliest tracker tip per game and NFL kickoff files. 2,310 rows (UNK) have no start time and were left out of phase cells.
- Odds API bookmaker `last_update` is not stored in any extract I could read here. The sharp-age item in §9.1 is specified, not measured.
- Placement level with game clustering; legs on several tickets count once per placement. CLA-557's unique-contract collapse gave the same signs for the pregame flags.
- No Python ran. Every figure is reproducible from the inline jq bodies in the README.
