# CLA-292 — Implementation Prototype: "Top 120 scored threads" (Reddit alpha catalog)

Claude Architect, Worker 7 · written 2026-12-27 (PT) · research, specification and prototype only · $0 at risk

Reference input: `research/discovery/reddit_alpha/catalog.md`, lines 503–626 (the "Top 120 scored threads" table; snapshot saved as `CLA-292_scripts/catalog_top120_snapshot.md`). Predecessor: CLA-202 (walk-forward validation of the same table). All files are in `research/claude_architect/reports/CLA-292_scripts/`.

---

## 0. Verdict

**The prototype runs end to end as four inline `jq` stages over files on disk and writes four shadow record types that the parlay builder, the Dabble 16-leg builder and the pre-bet audit can read. None of it changes a live ticket. One new forward test is registered. Nothing is promoted.**

The topic is a heading over a keyword-ranked list of 120 Reddit threads. CLA-202 already reduced it to what can be tested: the price anchor is confirmed, the "agreement" and "track-record confidence" gates are rejected, and two audit practices go to shadow (grade the post-mortem on closing-line value first; compute every class-level claim on unique legs with game-clustered errors). This brief turns those into working code and adds a forward day (Dec 26) that CLA-202 had not used for most of its tests.

| # | Stage (file) | What it computes | Result on data on disk | Status |
|---|---|---|---|---|
| 1 | Thread ledger (`stage1_thread_ledger.jq`) | One record per thread: excluded-sport filter, leg-relevance score, CLA-202 label joined **by thread id**, rule ids, status | The catalog was regenerated since CLA-202: 14 of 120 ranks moved (by one place). A join on rank would have mislabelled 14 rows. Triage sends 24 threads; 22 of them map to a leg (92%, against a 35% base rate) | Shadow tooling |
| 2 | Leg annotation (`stage2_leg_annotate.jq`) | Per candidate leg: `p_anchor` (the mid), `p_audit` (mid minus the protected-YES band haircut), tier, agreement cell, eight flags, `kalshi_action`, `dabble_rank_key`, thread references | Legs at T90 (anchor 0.90+): 93.75% hit against a 93.73% mid on 8,214 legs (Dec 3–25); 94.29% against 93.11% on 315 legs (Dec 26) | Shadow; the anchor is already the live rule |
| 3 | Closing-line-value post-mortem (`stage3_clv_postmortem.jq`, `stage3b_walkforward_flags.jq`) | Per leg: closing-line value, move bucket, stale-close test, record against entry and against close; walk-forward cell flags | Record against entry equals closing-line value plus a near-zero residual in every sport (NBA −1.66 = −1.45 + −0.21 pp). The `CLV_NEGATIVE` flag at −2.5 pp fires on 2 cells in 10 test days; the record-based flag fires on 15 cells and its forward gap (−1.5 pp) is about one standard error. **36% of tracked legs have no quote within 60 minutes of the start** | Shadow audit metric; neither flag is a gate |
| 4 | Evidence gate (`stage4_evidence_gate.jq`) | Per claim × window: unique legs, game-clustered or binomial-floor error, z, split-half sign test, legs needed for z = 3, verdict | 11 claim-windows scored. One clears z = 3 in sample: **when the model is at 0.90+ and the mid is not, the model overstates the hit rate by 8.6 pp (z −6.6, 1,473 legs)**. On Dec 26 it reversed (+6.6 pp on 34 legs, z 1.3). Protected YES 90–95c: −7.7 pp against the ask (z −2.6, 215 legs, 5 dates) | Reporting rule (adopted in CLA-202) now executable; `MODEL_ONLY_90` registered for forward test |

Standing rules are untouched and enforced in the code: Protected Picks stays on for every Kalshi parlay; every YES player prop must be a `*PROT` market (stage 2 marks any other YES prop `EXCLUDE`); NCAAB legs are marked `EXCLUDE` for live tickets; Dabble slips stay at exactly 16 legs; and a ceiling rung at its exposure cap is replaced by a different player, never by a tighter rung (that rule sits in the builder and is not touched here).

Before relying on this, the reader should know three things:

- **Python is refused in this runner.** Every number here comes from the inline `jq` programs saved beside this report. The Python port (`cla292_thread_rules.py`) and its unittest file were written against the `jq` golden outputs and **have not been executed** (section 11).
- **The leg panel covers NBA props, NCAAB lines and NHL props/lines only** (Kalshi forward tracker, Dec 3–26). NFL, NCAAF and MLB have no tracked panel; the code handles them, but nothing here measures them.
- **Dec 26 is one slate** (19 games, 1,187 legs). It is a forward check, not a test with power. Results for games on Dec 27 or later were not opened.

---

## 1. What was built, and why this shape

CLA-202's ledger of the 120 rows found 31 testable rows. Of those, 10 confirm rules already in force, 14 are nulls, 6 were new and 1 is a weak lead. So the useful "features" this table supports are not new predictors. They are:

1. **An index** that says, for each thread, whether its claim is in force, rejected, parked or out of scope, so that no future brief re-tests it by accident (stage 1).
2. **The price anchor and its warnings**, attached to each candidate leg with the thread that motivated each rule (stage 2). The thread ids let an auditor trace a flag back to its source.
3. **The closing-line-value-first post-mortem** of CLA-202 section 8.1 (stage 3).
4. **The evidence gate** of CLA-202 section 8.2, as a function any brief or monitor can call on any claim (stage 4).

Rule ids used in the records (each points to the threads that support it):

| Rule id | Meaning | Threads (catalog id) | State |
|---|---|---|---|
| `R_ANCHOR` | The Kalshi mid is the leg probability; the model does not override it | 1r21vru, 1ubletl, 1upss5h, 1yf7jy5, 1i65n8a, 1ylswcs, 1yoy7r6 | In force [R, CLA-184, CLA-274] |
| `R_AGREE_DIAG` | Agreement cell (model and mid both 0.90+) is reported, not gated | 1r21vru | Diagnostic only (CLA-202 4.1; section 6 here) |
| `R_NCAAB_CAP` | NCAAB price cap; NCAAB off live tickets | 1ylswcs | In force |
| `R_FRESH` | Prop edges last minutes; quote freshness matters | 1ymk169 | In force [R, CLA-114] |
| `R_UNIQUE_LEG` | Class claims on unique legs, game-clustered errors | 1tc3o7h, 1yri958 | Adopted reporting rule (CLA-202) |
| `R_CLV_FIRST` | Post-mortem grades closing-line value before the record | 1r2hqhh, 1yil9sj, 1yio09t, 1yrg6bw, 1yri958, 1yndpk0 | Shadow |
| `R_LEAK` | Leakage checklist, replay by date | 1l0r0vs, 1hw38vo | In force |
| `X_RECORD_CONF` | "Bootstrap confidence in my record" as promotion evidence | 1tc3o7h | Rejected (CLA-202 4.2) |
| `L_UMP_INDEX` | Outcome-level umpire index | 1yja7zz | Shadow for 2027 [R, CLA-096] |

Evidence tags: **[M]** measured in this run · **[R]** from an earlier report or its saved extract · **[D]** arithmetic on other numbers · **[H]** my judgment.

---

## 2. Data

No SQLite database was opened. Inputs:

| File | Rows | Use |
|---|---|---|
| `research/discovery/reddit_alpha/catalog.md:505-626` | 120 | Thread table (rank, score, subreddit, date, title, link) |
| `research/discovery/reddit_alpha/posts.jsonl` | 5,102 | Thread title, text, sport tag (for the score and the filter) |
| `CLA-202_scripts/labels.jsonl` | 120 | Scope, type and outcome labels (judgment, CLA-202) |
| `CLA-090_scripts/legs_fl.jsonl` | 25,712 | Tracked Kalshi legs Dec 3–25: first and last pre-game quote (tight quotes, spread ≤ 5c), `cal_p`, result |
| `research/forward_tracker/log.jsonl` (lines with `26DEC26` only) | 1,200 legs | Dec 26 first and last pre-game quotes, rebuilt with the CLA-090 rule [M] |
| `CLA-274_scripts/panel_trk26.jsonl` (Dec 26 rows) | 1,265 | Dec 26 results and game ids, joined on ticker + side: 1,187 of 1,200 matched |
| `CLA-103_scripts/panel_plc.jsonl` | 7,676 | Unique placed legs with the `prot` flag (Sep–Dec 25) |

Merged panel: `fl_all.jsonl`, 26,899 legs (`win` = `dev` for Dec 3–25, `fwd26` for Dec 26). Every feature in stages 2–4 uses only the leg's own pre-game quotes and the model's pre-game `cal_p`. The result enters only as the label `y`. Walk-forward flags in stage 3b use only dates strictly before the test date.

Definitions:

- **Ask**: the price to buy a leg, as a probability. **Mid**: (bid + ask) / 2. **`cal_p`**: the production model's calibrated probability.
- **Entry**: for stage 2 (pre-bet audit) the last pre-game quote; for stage 3 (post-mortem) the first recorded quote, standing in for the placement quote.
- **Close**: the last pre-game mid, if recorded 60 minutes or less before the scheduled start; otherwise `null` (stale).
- **Closing-line value (CLV)**: 100 × (close mid − entry ask), in percentage points (pp).
- **Gap**: hit rate minus the reference probability, in pp. Negative means the reference was too high.

---

## 3. Stage 1 — thread ledger

**Program:** `stage1_thread_ledger.jq` · **Output:** `thread_ledger.jsonl` (schema `cla292.thread_rule.v1`, 120 rows) [M].

Steps per table row:

1. Parse rank, score, subreddit, date and the thread id from the link (`/comments/<id>/`).
2. Join `posts.jsonl` on id for title, text and sport tag; join the CLA-202 label **on id**.
3. Excluded-sport filter: the regex `\b(soccer|tennis|ufc|mma|world cup|liga pro|kbo|1x2|european football|premier league|epl|bundesliga|serie a|la liga|table tennis|college baseball|cricket|esports)\b` on title + subreddit, or two or more distinct hits in title + text.
4. Leg-relevance score (CLA-202 section 8.3, unchanged weights): +3 six-sport or betting tag; +2 a stated sample; +2 a market benchmark word; +2 a validation word; +1 market vocabulary; −3 a tool word in the title.
5. `status` from the label: RULE → `IN_FORCE`, LEAD → `SHADOW`, NULL → `REJECTED`, NEW → `SHADOW` (row 5 → `REJECTED_GATE_KEEP_METHOD`), NODATA → `PARKED_NO_DATA`, NOLEG → `INDEX_ONLY`, EXCL → `EXCLUDED`.
6. `triage_send` = not excluded, score ≥ 5, and the thread states a claim or a method.

**Two defects found and fixed during the build [M]:**

| Defect | First version | Fixed version |
|---|---|---|
| Label join on rank | The catalog was regenerated after CLA-202 (`posts.jsonl` modified 06:33 PT Dec 27). Only 106 of 120 rank-to-id pairs still matched; the same 120 ids are present, 14 moved by one place | Join on thread id: 120 of 120 |
| Excluded-sport filter without word boundaries | `mma` matched "comma" and "summary"; 32 threads flagged, 19 of them not excluded-sport (including RULE rows 12, 22, 27) | Word-bounded and stricter on text: 13 flagged, 12 of them EXCL, 1 false positive (rank 119, an index-only post that mentions soccer and tennis) |

The fixed filter catches 12 of the 19 excluded rows. It misses 7, which have no excluded word in title, subreddit or text (a Bitcoin market, two football-tactics subreddits, a college-baseball post with one hit). The labelled status always overrides the filter, so a miss costs nothing on these 120 rows; it matters only for unlabelled new threads.

**Triage result [M on H labels]:**

| Selection | Threads | Leg-mappable (RULE, LEAD, NULL, NEW, NODATA) | Excluded sport | Of which RULE or NEW |
|---|---|---|---|---|
| All 120 | 120 | 42 (35%) | 19 | 16 |
| `triage_send` | 24 | 22 (92%) | 2 | 15 |
| Not sent | 96 | 20 (21%) | 17 | 1 |

Recall of leg-mappable threads is 22 of 42 (52%); precision is 22 of 24. This is scored on labels I did not assign (CLA-202's), but the score's weights were also CLA-202's and were written before CLA-202 looked at outcomes; the hard-filter wording is mine and was changed once after seeing the false positives above. **Count it as in-sample tooling, not a finding.** The 24 sent threads are listed in `thread_ledger.jsonl` (`select(.triage_send)`); 15 of them already have a verdict, so the triage adds new work only on a future harvest.

---

## 4. Stage 2 — leg annotation for builders and the pre-bet audit

**Program:** `stage2_leg_annotate.jq` · **Output:** `stage2_panel_out.jsonl` (schema `cla292.thread_leg.v1`, 26,899 rows, 0 errors) [M].

### 4.1 Feature definitions

| Field | Exact definition |
|---|---|
| `entry_mid` | (bid + ask) / 2; if only a mid is given, use it; bid = 2 × mid − ask |
| `spread_c` | round(100 × (ask − bid)) |
| `p_anchor` | `entry_mid`; if there is no bid, ask − 0.015 (`anchor_src` = `ASK_MINUS_HALFSPREAD`: the pooled record minus ask on 90c+ legs is about −1.5 pp [R, CLA-202]) |
| `prot` | Series (ticker text before the first `-`) ends in `PROT`, or the input says `prot: true` |
| `is_prop` | Family starts with `player_`, or the series contains PTS, REB, AST, 3PT, PRA, SOG, GOAL, REC, RUSH, PASS, KS, HITS or TB |
| `prot_haircut` | Protected YES leg with ask < 0.96: 0.09 below 0.85, 0.04 for 0.85–0.89, 0.07 for 0.90–0.95; else 0 (bands from CLA-274, fitted on six dates, held in sign on Dec 26 [R]) |
| `p_audit` | `p_anchor` − `prot_haircut` |
| `band` | `lt85`, `85-89`, `90-94`, `95+` on the ask |
| `tier` | `T90` if `p_audit` ≥ 0.90; `T85` if ≥ 0.85; else `BELOW85` |
| `agree_cell` | `both` / `model_only` / `mid_only` / `neither` at 0.90 on `cal_p` and `entry_mid`; `unknown` if either is missing |
| `flags` | In order: `OUT_OF_SCOPE` (sport not in the six), `NCAAB_LIVE_EXCLUDED`, `YES_PROP_NOT_PROT`, `PROT_YES_UNDER_96`, `MODEL_ONLY_90` (`cal_p` ≥ 0.90 and mid < 0.90), `MODEL_ABOVE_MID_3PP` (`cal_p` − mid ≥ 0.03), `WIDE_QUOTE` (spread > 5c), `NO_BID` |
| `kalshi_action` | `EXCLUDE` if any of the first three flags; else `WARN` if any flag; else `OK`. Shadow only |
| `dabble_rank_key` | `p_anchor` (no protected haircut: Dabble has no `*PROT` markets) |
| `thread_refs` | Union of the thread ids behind `rules_applied` |

### 4.2 Calibration by tier (pre-bet quote = last pre-game quote) [M]

Brier is the mean of (result − probability)²; lower is better. SE is clustered by game (Dec 3–25) and takes the larger of game-clustered and binomial for Dec 26, because 19 game clusters understate it.

| Window | Tier | Legs | Games | Hit % | Mid % | Ask % | Model % | Brier mid | Brier ask | Brier model | Gap vs mid pp (SE) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Dec 3–25 | T90 | 8,214 | 853 | 93.75 | 93.73 | 94.81 | 92.49 | 0.05796 | 0.05810 | 0.06047 | +0.02 (0.33) |
| Dec 3–25 | T85 | 4,972 | 835 | 87.79 | 87.39 | 88.36 | 87.10 | 0.10693 | 0.10697 | 0.10915 | +0.41 (0.51) |
| Dec 3–25 | below 85 | 12,526 | 891 | 74.80 | 74.13 | 74.96 | 77.68 | 0.18142 | 0.18139 | 0.18820 | +0.67 (0.49) |
| Dec 26 | T90 | 315 | 19 | 94.29 | 93.11 | 94.03 | 93.63 | 0.05387 | 0.05348 | 0.05355 | +1.18 (1.42) |
| Dec 26 | T85 | 250 | 19 | 88.00 | 87.38 | 88.29 | 88.08 | 0.10478 | 0.10474 | 0.10459 | +0.62 (1.28) |
| Dec 26 | below 85 | 622 | 19 | 77.01 | 75.85 | 76.69 | 76.75 | 0.17569 | 0.17561 | 0.17547 | +1.16 (1.96) |

The mid is the best-calibrated probability on the development window and is within one SE on Dec 26. On Dec 26 the three probabilities score within 0.0004 Brier of each other, because the model sat close to the market that day (section 6.2). For the research priority, **legs at 85%+ and 90%+ that hit at their stated rate**, the T90 tier is the set to build from: 93.75% realised on 8,214 legs.

### 4.3 Actions on the tracked panel [M]

| Window | `OK` | `WARN` | `EXCLUDE` |
|---|---|---|---|
| Dec 3–25 | 8,800 | 781 | 16,131 |
| Dec 26 | 799 | 65 | 323 |

`EXCLUDE` is large because the tracker follows NCAAB lines (11,919 legs) and standard (unprotected) YES props, both off live tickets by standing order. This is the intended behaviour: a candidate pool built from those series must be re-pointed to `*PROT` series before any YES prop can be used.

---

## 5. Stage 3 — closing-line-value-first post-mortem

**Programs:** `stage3_clv_postmortem.jq` (per leg) and `stage3b_walkforward_flags.jq` (cell flags) · **Output:** `stage3_clv_legs.jsonl` (schema `cla292.clv_leg.v1`, 26,899 rows) [M].

### 5.1 Stale closes

9,574 of 26,899 tracked legs (35.6%) have their last pre-game quote more than 60 minutes before the start: NBA 4,207 of 12,824, NCAAB 4,358 of 11,919, NHL 1,009 of 2,156 [M]. For those legs the close is unknown and stage 3 sets `close_stale: true`. **A post-mortem that takes "last tracked quote" as the close would mis-grade a third of legs.** The live audit should record its own close at T−5 minutes; until then the stale share is the first number to check in any CLV report.

### 5.2 Record against entry, split into closing-line value and residual (legs entered at 0.90+, fresh close) [M]

Record = 100 × (result − entry ask). It equals CLV + close residual exactly (residual = 100 × (result − close mid)).

| Window / sport | Legs | Games | Hit % | Record pp (SE game) | CLV pp (SE game) | Close residual pp |
|---|---|---|---|---|---|---|
| Dec 3–25 NBA | 2,540 | 104 | 91.97 | −1.66 (0.54) | −1.45 (0.07) | −0.21 |
| Dec 3–25 NCAAB | 3,577 | 621 | 92.37 | −2.30 (0.59) | −1.97 (0.03) | −0.33 |
| Dec 3–25 NHL | 313 | 91 | 91.37 | −1.68 (1.73) | −1.93 (0.10) | +0.25 |
| Dec 26 NBA | 171 | 8 | 92.98 | −0.50 (3.74) | −0.89 (0.13) | +0.39 |
| Dec 26 NHL | 36 | 10 | 100.0 | +6.33 (binomial 4.0) | −2.63 (0.20) | +8.96 |

In every development cell the record is within one SE of CLV, and CLV is measured 8 to 20 times more precisely. This replicates CLA-202 section 4.3 on the fresh-close subset. The Dec 26 NHL row is 36 of 36 hits; its game-clustered SE (0.39) is the "every leg hit" artefact, so the binomial SE is quoted instead.

### 5.3 Walk-forward cell flags [M]

For each test date from Dec 17 to Dec 26: cells = sport × family × side × entry band (legs entered at 0.85+ with a fresh close); training = the 14 preceding dates; a cell is scored if it has 100+ training legs. Flags: `CLV_NEG` if training CLV < −2.5 pp (CLA-202's threshold, set before this test); `REC_NEG` if the training record < −2.5 pp (the record-first alternative). 2,662 test legs on 8 test dates.

| Flag | Test legs | Games | Cells | Hit % | Record pp (SE) | CLV pp | Close residual pp (SE) |
|---|---|---|---|---|---|---|---|
| `CLV_NEG` | 74 | 36 | 2 | 83.78 | −7.03 (6.86) | −1.76 | −5.27 (7.01) |
| `CLV_OK` | 2,588 | 230 | 25 | 90.61 | −1.00 (0.67) | −1.32 | +0.32 (0.66) |
| `REC_NEG` | 930 | 208 | 15 | 89.46 | −2.17 (1.17) | −1.71 | −0.45 (1.17) |
| `REC_OK` | 1,732 | 211 | 24 | 90.94 | −0.63 (0.72) | −1.13 | +0.50 (0.71) |

Reading:

- `CLV_NEG` almost never fires: pooled CLV is already −1.3 to −2.0 pp (the half-spread), so −2.5 pp catches 2 cells. On 74 legs it is not estimable.
- `REC_NEG` cells did worse forward by 1.54 pp of record (SE about 1.4 [D: √(1.17² + 0.72²) = 1.37], z −1.1), but 0.58 pp of that is CLV: those cells were quoted wider or drifted more. Against the close the difference is −0.95 pp (z −0.7). **Neither flag predicts a worse hit rate against the close.** The mid at the close already holds what the record knew.

So stage 3 stays a grading tool: the post-mortem reports CLV first, the record second, and flags a cell only when the record departs from CLV by z ≥ 3 on 600+ unique legs (`CLOSE_SUSPECT`, CLA-202 8.1). It is not a pre-bet veto.

---

## 6. Stage 4 — evidence gate

**Programs:** `gate_input_build.jq` (claim rows), `stage4_evidence_gate.jq` · **Output:** `gate_out.jsonl` (schema `cla292.evidence_gate.v1`) [M].

### 6.1 Rules implemented

Per claim × window:

1. De-duplicate to unique legs (key: ticker + side, or the placed-leg row).
2. Gap = mean(result − reference). The reference is the mid where there is one, the model for "model" claims, and the ask for placed legs, which have no bid.
3. SE = max(game-clustered SE, binomial SE √(mean p(1−p) / n)). The floor covers few clusters and the "every leg hit" case.
4. Split-half sign test at the median date; `null` with one date.
5. Legs needed for z = 3 at the observed effect: (3 × SD / |gap|)² × design effect, where the design effect is (SE / binomial SE)².
6. Verdict: `NOT_ESTIMABLE` if fewer than 10 games. Otherwise, if |z| ≥ 3 and both halves have the same sign, `PASS_FORWARD_T3` on a forward window or `DEV_ONLY_NEEDS_FORWARD` on the development window. Otherwise `SUGGESTIVE` if |z| ≥ 2, else `NULL`.

### 6.2 Claims scored

| Claim (thread) | Window | Unique legs | Games | Dates | Hit % | Ref % | Gap pp | SE pp | z | Halves | Legs for z = 3 | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| C5 T90 legs vs mid (`R_ANCHOR`) | Dec 3–25 | 8,214 | 853 | 20 | 93.75 | 93.73 | +0.02 | 0.33 | 0.06 | differ | — | NULL (calibrated) |
| C5 | Dec 26 | 315 | 19 | 1 | 94.29 | 93.11 | +1.18 | 1.42 | 0.83 | — | 3,477 | NULL |
| C1 agree "both" vs mid (1r21vru) | Dec 3–25 | 6,852 | 848 | 20 | 93.87 | 93.90 | −0.03 | 0.34 | −0.10 | differ | — | NULL |
| C1 | Dec 26 | 312 | 19 | 1 | 94.55 | 93.13 | +1.42 | 1.43 | 0.99 | — | 2,300 | NULL |
| C1b agree "both" vs model | Dec 3–25 | 6,852 | 848 | 20 | 93.87 | 94.34 | −0.47 | 0.34 | −1.39 | agree | 34,596 | NULL |
| C1b | Dec 26 | 312 | 19 | 1 | 94.55 | 93.67 | +0.88 | 1.37 | 0.64 | — | 5,945 | NULL |
| C2 model only vs mid (1r21vru) | Dec 3–25 | 1,473 | 678 | 20 | 83.98 | 84.66 | −0.69 | 1.25 | −0.55 | agree | 45,290 | NULL |
| C2 | Dec 26 | 34 | 17 | 1 | 97.06 | 89.09 | +7.97 | 5.35 | 1.49 | — | 40 | NULL |
| **C2b model only vs model** | Dec 3–25 | 1,473 | 678 | 20 | 83.98 | 92.60 | **−8.63** | 1.31 | **−6.58** | agree (−7.0 / −9.8) | 616 | **DEV_ONLY_NEEDS_FORWARD** |
| C2b | Dec 26 | 34 | 17 | 1 | 97.06 | 90.46 | +6.60 | 5.04 | 1.31 | — | 59 | NULL |
| C4 `*PROT` YES 90–95c vs ask (placed) | Sep–Dec 25 | 215 | 34 | 5 | 84.65 | 92.32 | −7.67 | 2.90 | −2.64 | agree (−7.6 / −7.8) | 510 | SUGGESTIVE |

What the table says:

- **The mid needs no correction at 90%+ (C5, C1).** Adding "the model agrees" changes nothing against the mid; this is CLA-202's verdict on row 1, now on unique legs with the gate's own rules.
- **When the model is at 0.90+ but the market is not, trust the market (C2 vs C2b).** On Dec 3–25 those legs hit 84.0%, the mid said 84.7% and the model said 92.6%. The model's claim is 8.6 pp too high, with z −6.6 and both halves agreeing. This is the one in-sample effect in the table that clears the bar. It is not a new edge; it is the price-anchor rule seen from the model's side [R, CLA-274: 83.9% against a 92.6% model claim, the same population].
- **Dec 26 went the other way, on 34 legs.** Those legs hit 33 of 34, against a mid of 89.1% and a model of 90.5%. On Dec 26 the model sat only 1.4 pp above the mid on this cell, against 7.9 pp on Dec 3–25 [D: 90.46 − 89.09; 92.60 − 84.66], and the cell held 2.9% of legs against 5.7% [D: 34 / 1,187; 1,473 / 25,712]. The population behind the flag changed, so one day says little either way. The forward test in section 9 decides it.
- **Protected YES at 90–95c (C4)** reproduces the CLA-202/CLA-274 shortfall on unique placed legs: 84.7% against a 92.3% ask, z −2.6 on 34 games and 5 dates. It is `SUGGESTIVE`, and the gate says 510 unique legs are needed to show it at z = 3. No thread in the 120 addresses protected floors. The haircut in stage 2 is already registered elsewhere (CLA-274). **`*PROT` stays mandatory on every YES player prop**; the haircut only lowers the audit probability, never removes the protection.

---

## 7. Dabble 16-leg proxy replay [M]

No thread in the 120 concerns pick'em slips. To check `dabble_rank_key`, I built a 16-leg proxy slate per date from the tracked Kalshi panel: the best leg per game, then the top 16 games, ranked by `p_anchor` or by `cal_p`. This uses 19 dates with 16+ games. These are Kalshi legs, not Dabble legs; the test is of the ranking key, not of Dabble pricing.

| Ranking key | Slates | Hits of 304 | Expected (anchor) | Expected (model) | Slates 16 of 16 |
|---|---|---|---|---|---|
| `p_anchor` (mid) | 19 | 297 | 297.3 | — | 12 |
| `cal_p` (model) | 19 | 288 | 286.2 | 299.0 | 8 |

Ranked by the mid, the slates hit what the mid expected. Ranked by the model, they hit 9 fewer legs and four fewer perfect slates, and the model overstated its own picks by 11 hits. This matches CLA-274's 45-slate replay (33 against 20 wins) [R] and CLA-202 4.4 on real Dabble legs. Dabble slips stay exactly 16 legs; the builder should rank by the market anchor (no-vig price where Dabble has one), which it already does since v2.1 [R, CLA-096].

---

## 8. Effect on the six priorities

| Priority | What this prototype provides | Evidence |
|---|---|---|
| Protected star floors | `PROT_YES_UNDER_96` flag and band haircut in `p_audit`; `YES_PROP_NOT_PROT` → `EXCLUDE` enforces the standing rule | C4: 84.7% against 92.3% ask, z −2.6 (in-sample, 5 dates) |
| Right-tail breakouts (NO ceilings) | Nothing beyond the anchor; NO ceilings are calibrated to the price [R, CLA-202 section 5] | — |
| Independent tail-total and spread boosters | Nothing new; NCAAB lines are excluded from live tickets | — |
| Dabble 16-leg accuracy | `dabble_rank_key` = mid; ranking by model costs about 0.5 hits per slate | Section 7 |
| Combo multiplier efficiency | No pricing feature. `MODEL_ONLY_90` keeps legs whose true rate is about 84% off 90%+ tickets | C2b |
| Pre-bet and post-mortem auditing | Stage 2 record per leg; stage 3 CLV-first record with stale-close detection; stage 4 gate for any claim | Sections 4–6 |

---

## 9. Promotion criteria and the registered forward test

Nothing here is promoted. Each item needs Blaine's yes before it touches a live parlay, a Dabble slip or live model code.

**Registered now (before any Dec 27+ result is opened): forward test of `MODEL_ONLY_90` as a pre-bet `WARN`.**

- Population: tracked or candidate legs with `cal_p` ≥ 0.90 and last pre-game mid < 0.90, games from Dec 27, 2026, all six sports.
- Statistic: C2b gap (hit − `cal_p`) on unique legs, SE from `stage4_evidence_gate.jq`.
- Confirm when there are 616+ unique legs (the gate's own estimate at the dev effect) and the gap is ≤ −3 pp with z ≤ −3, with both halves negative. Then `MODEL_ONLY_90` can move from WARN to "model probability ignored for this leg". This duplicates the price anchor, so in practice it is a monitoring alarm on the model.
- Reject if the gap is > −1.5 pp at 616 legs.
- Also report C2 (hit − mid) on the same legs. If C2 is below −2 pp with z ≤ −3, the mid itself is too high in this cell, and that is a separate finding.

**Standing criteria for any stage output to leave shadow** (unchanged from CLA-202 8.2 and the standing orders):

1. Forward t-stat ≥ 3.0 from `stage4_evidence_gate.jq` on unique legs, on games after the registration date.
2. Same sign in both chronological halves of the forward window.
3. At least 10 game clusters; binomial floor applied.
4. Every tested version counted in the multiple-testing ledger (below), with one untouched holdout.
5. Paper-tested on single contracts first.

**Multiple-testing ledger entries from this brief (17 looks):**

| # | Look | Outcome |
|---|---|---|
| 1–2 | Stage 1 excluded-sport filter v1 (substring), v2 (word-bounded) | v2 kept; in-sample |
| 3 | Stage 1 triage score (CLA-202 weights) | 22 of 24 mappable; in-sample |
| 4–5 | Stage 3b `CLV_NEG`, `REC_NEG` walk-forward | Both null |
| 6–16 | Stage 4: 11 claim × window cells (C1, C1b, C2, C2b, C5 × 2 windows; C4 × 1) | One dev cell at z ≤ −3 (C2b) |
| 17 | Dabble proxy: two ranking keys (counted once) | Mid better |

Holdout: all games from Dec 27, 2026 onward are unopened and serve as the holdout for the registered test.

---

## 10. Shadow-output schemas

All records are JSON lines. None of them places, sizes or blocks a bet. A consumer must ignore unknown keys.

### 10.1 `cla292.thread_rule.v1` (stage 1, one per thread)

| Key | Type | Notes |
|---|---|---|
| `schema` | string | `cla292.thread_rule.v1` |
| `rank`, `rank_cla202` | int | Current catalog rank; rank in the CLA-202 labels |
| `id`, `sub`, `date` | string | Thread id, subreddit, post date |
| `alpha_score` | number | Catalog score |
| `sport_tag` | string or null | From `posts.jsonl` |
| `lr_parts` | object | `sp6`, `sample`, `bench`, `valid`, `market`, `tool` points |
| `lr_score` | int | Sum of `lr_parts` |
| `excl_words` | string[] | Distinct excluded-sport words found |
| `hard_excluded` | bool | Filter result |
| `scope`, `type`, `outcome` | string or null | CLA-202 label, joined on id |
| `status` | enum | `IN_FORCE`, `SHADOW`, `REJECTED`, `REJECTED_GATE_KEEP_METHOD`, `PARKED_NO_DATA`, `INDEX_ONLY`, `EXCLUDED`, `UNLABELLED` |
| `rules` | string[] | Rule ids (section 1) |
| `triage_send` | bool | Send to a research brief |

### 10.2 `cla292.thread_leg.v1` (stage 2, one per candidate leg) — read by the parlay builder, the Dabble builder and the pre-bet audit

| Key | Type | Consumer use |
|---|---|---|
| `schema`, `leg_key`, `sport`, `date`, `game`, `family`, `side` | string | Join keys (`leg_key` = ticker + `:` + side) |
| `is_prop`, `prot` | bool | Protected Picks checks |
| `entry_ask`, `entry_bid`, `entry_mid`, `spread_c` | number | Quote at annotation time |
| `cal_p` | number or null | Production model, for display only |
| `p_anchor`, `anchor_src` | number, enum | **Leg probability** for ticket products and Dabble ranking |
| `prot_haircut`, `p_audit` | number | Pre-bet audit probability (protected YES under 96c lowered) |
| `band`, `cell`, `tier` | string | `tier` T90 / T85 / BELOW85 on `p_audit`; builders filter on Blaine's requested floor against `p_audit` |
| `agree_cell` | enum | Diagnostic only |
| `flags` | string[] | Section 4.1, in fixed order |
| `kalshi_action` | enum | `OK` / `WARN` / `EXCLUDE` (shadow) |
| `dabble_rank_key` | number | Rank key for the 16-leg builder |
| `rules_applied`, `thread_refs` | string[] | Provenance |

### 10.3 `cla292.clv_leg.v1` (stage 3, one per graded leg)

`leg_key`, `sport`, `date`, `game`, `family`, `side`, `prot`, `entry_ask`, `entry_mid`, `close_mid` (null if stale), `close_lead_min`, `close_stale`, `clv_pp`, `move_pp`, `move_bucket` (`down3` ≤ −3, `down1` (−3, −1], `flat` (−1, +1), `up1` [+1, +3), `up3` ≥ +3), `entry_band`, `cell`, `copies` (tickets carrying the leg; 1 on tracker legs), `y`, `rec_pp`, `close_res_pp`.

### 10.4 `cla292.evidence_gate.v1` (stage 4, one per claim × window)

`claim`, `window`, `n_unique`, `n_games`, `n_dates`, `hit_pct`, `ref_pct`, `gap_pp`, `se_pp`, `se_kind` (`game_cluster` / `binomial_floor`), `z`, `half1_pp`, `half2_pp`, `halves_agree` (null with one date), `n_required_t3`, `verdict`.

### 10.5 How each consumer reads them (pseudocode)

```text
# Parlay builder (shadow): candidate pool -> stage 2 -> filter
for leg in annotate(pool):
    if leg.kalshi_action == "EXCLUDE": drop               # NCAAB, non-PROT YES prop, out of scope
    if leg.p_audit < requested_floor: drop                # Blaine's floor vs the audit probability
    if "MODEL_ONLY_90" in leg.flags: log_warn(leg)        # forward test, no block yet
    keep(leg, prob = leg.p_anchor)                        # ticket product uses the mid
# exposure: if the safer ceiling rung for a player is at its cap -> pick another player, never a tighter rung

# Dabble 16-leg builder (shadow): rank by dabble_rank_key, one leg per game, take exactly 16
# Pre-bet audit: attach the stage 2 record to the immutable pre-bet snapshot; report tier counts and flags per ticket
# Post-mortem: stage 3 per leg -> report stale share first, then CLV, then record; stage 4 on any class claim
```

---

## 11. Prototype files and what ran

| File | Ran? | Content |
|---|---|---|
| `stage1_thread_ledger.jq`, `stage2_leg_annotate.jq`, `stage3_clv_postmortem.jq`, `stage3b_walkforward_flags.jq`, `gate_input_build.jq`, `stage4_evidence_gate.jq` | **Yes**, each pasted inline (`jq -f` is refused) | The programs that produced every [M] number |
| `fl_d26_raw.jsonl`, `fl_all.jsonl` | Built here | Dec 26 first and last quotes; merged 26,899-leg panel |
| `thread_ledger.jsonl`, `stage2_panel_out.jsonl`, `stage3_clv_legs.jsonl`, `gate_input.jsonl`, `gate_out.jsonl` | Built here | Stage outputs |
| `cla292_thread_rules.py`, `test_cla292_thread_rules.py`, `tests/` | **No** (Python refused) | Stdlib port of all stages, CLI (`ledger`, `annotate`, `clv`, `gate`), unittest against `jq` goldens and hand examples |
| `README.md` | — | Program bodies, commands, check values |

One defect was found while building fixtures and fixed in the saved `stage2_leg_annotate.jq`. The program as run crashed on a row that has `tk` but no `l` and is not a `player_` family: an empty ticker split to `[]`, and the regex test failed on `null`. Every panel row has `l`, so the panel outputs and every number above are unchanged. Builder pools that send only `tk` need the saved version. Fixtures: 16 stage 2 rows (11 real, 5 synthetic: protected YES, unprotected YES prop, no bid, a wide protected quote, an out-of-scope sport), 11 stage 3 rows, 49 + 48 stage 4 rows, 10 stage 1 rows. Desk-check divergences are listed in `README.md`; none affects a reported number.

The port opens no database, reads no environment variable and places nothing. First step on a runner with Python: `python3 -m unittest research/claude_architect/reports/CLA-292_scripts/test_cla292_thread_rules.py`.

---

## 12. Caveats

- **Sports covered by measurement:** NBA, NCAAB and NHL only. NFL, NCAAF and MLB pass through the code, with no calibration evidence here.
- **Entry quote:** the tracker's first quote stands in for the placement quote in stage 3. Placed tickets carry their own entry, but `panel_plc.jsonl` has no bid and no close, so CLV on real placed legs is not measured here.
- **Protected haircut bands** are CLA-274's, fitted on six dates; C4 is the same population, so it is not independent confirmation.
- **Labels** in stage 1 are CLA-202's judgment. The triage score is in-sample on them.
- **Dec 26** is one slate of 19 games. Every Dec 26 row in section 6 has `halves_agree` null and cannot pass the gate alone.
- **The fixed thresholds** (0.90 agreement, −2.5 pp flags, 60-minute stale rule, 5c spread) were set by CLA-202 or by standing practice before these tests. The excluded-word list and the "two text hits" rule were changed once after the first run (section 3).
