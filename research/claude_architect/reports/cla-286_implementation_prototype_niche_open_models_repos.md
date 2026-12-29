# CLA-286: Implementation Prototype for "Niche open models / repos"

Date: 2026-12-27, 13:25 to about 14:10 PT. Author: Claude Architect, Worker 6. This is research and prototype work only. I opened no SQLite database, edited no production file, sent no order or RFQ, restarted no daemon, and made no git commit. I opened no results for games on or after Dec 27, 2026; the Dec 27 file in this folder is an ungraded forward seed.

Scripts and outputs: `research/claude_architect/reports/CLA-286_scripts/`.

## Executive summary

1. **What gets built.** CLA-196 rejected every recipe in this section of `external_models_gap_audit_2026-12-23.md` as a source of leg probability. Three shadow-only fields came out of it, and this brief builds them as a working prototype with as-of state, a leg schema and a ticket schema. The fields are:
   - `NEW_CATEGORY`, from ryanfrigo's forward-only evidence gate;
   - `MODEL_GAP_WARN`, from the EV step of edge-nba;
   - Kalshi-leg CLV, from SharpLab.

   Two guards ride along with them: `PROT_FLOOR_OK` (a `*PROT` YES leg qualifies only at 96c or above) and `NEEDS_PROT_TWIN`. **No field changes a leg probability.** The leg probability stays the tight-quote mid, which matches CLA-265, CLA-273 and CLA-277.
2. **The jq stages ran end to end. The Python port did not run** (`python3` is refused in this runner). Six stages produced every number below. A stdlib Python port and a unittest file check against jq-generated fixtures. They were written alongside the stages and never executed (§7).
3. **Parity with CLA-196 is exact on the main flag.** Walk-forward `NEW_CATEGORY` on placed legs, Dec 1–25 test dates, excluding `*PROT` YES:
   - flagged: 548 legs, 2.22 pp below ask (SE 1.21);
   - rest: 5,744 legs, +0.17 pp (SE 0.46).

   Leg counts and gaps match CLA-196 to the second decimal. The SE differs only because CLA-196 applied the G/(G−1) factor. The §4.1 parity table is CR0 and every other table is CR1.
4. **The Dec 26 forward day cannot test `NEW_CATEGORY`.** Every cell was mature by then, so the flag fired on 3 placed legs (2 hits). It fires on 0 of the 1,310 Dec 27 candidates. Its real use is at the opening of a new sport or class. Every MLB cell starts at zero placed legs, and `ncaaf|LINE_no` (14) and `nfl|LINE_no` (19) are still under 30.
5. **Correction to CLA-196: `MODEL_GAP_WARN` as defined (cal_p − ask ≥ 2c, ask ≥ 80c) carries no warning.** CLA-196's −1.6 pp and −4.1 pp figures belong to its isotonic score, not to production `cal_p`. Tracked legs, Dec 3–25, tight quotes:
   - flagged legs hit **0.52 pp above the mid** (SE 0.77, 1,841 legs, 19 dates), against −0.01 for unflagged legs;
   - at 90c+ they hit +1.13 pp (SE 0.86, 732 legs).

   At a 5c threshold the flag is −1.83 pp against the mid (SE 1.10, 829 legs). Every one of those legs is NCAAB, and NCAAB is excluded from live tickets. The flag is kept as a logged field and must never gate.
6. **CLV is a post-mortem field only.** On Dec 3–25, legs whose price fell 2c or more hit 2.75 pp below their first ask (SE 0.31, 10,495 legs) and 0.71 pp above the close. The ratio of shortfall to price drop is 0.79, against CLA-196's 0.78. On the unseen Dec 26 slate the ratio is 0.46 (468 legs): shortfall −2.21 pp (SE 1.98) against a −4.85c mean drop. That is inside the 0.3–1.7 kill band and below the 0.6–1.4 keep band, so after one date the field stays shadow.
7. **The `*PROT` floor is the one rule with a large, repeated effect.** On ticket-leg rows, `*PROT` YES under 96c hit 80.6% against an 87.3c ask (701 rows, 8 dates, SE 0.7 pp); at 96c+, 89 of 89. On Dec 26 alone, 141 of 170 rows hit at an 88.1c ask, and 40 of 40 at 96c+. In the 339-ticket replay, the 54 tickets carrying a sub-96c `*PROT` leg won 0 times against 1.82 expected at the ask product, and their legs missed 20% more often than their asks implied. `*PROT` stays mandatory on every YES player prop. The guard only decides which `*PROT` legs qualify.
8. **Ranking for Dabble 16-leg slips.** Top 16 legs, one per game, over 19 slates with 16+ games:
   - by mid: 296 of 304 hit, 11 perfect slates;
   - by `cal_p`: 292 of 304, 9 perfect slates;
   - by mid with `MODEL_GAP_WARN` legs removed: identical to mid, because flagged legs never reach the mid's top 16.

   Slips stay at exactly 16 legs.
9. **Verdict: SHADOW ONLY, nothing to promote.** The prototype is ready to run as a nightly shadow writer. The criteria in §8 need forward t ≥ 3.0 on post-Dec 27 data and an untouched holdout. No field qualifies today.

---

## 1. Scope

The heading "Niche open models / repos" (`external_models_gap_audit_2026-12-23.md:52-57`) lists six repositories: LeSingh1/edge-nba and edge-models, xpoes123/SharpLab, ayan-goel's market-making bot, braedonsaunders/homerun, OctagonAI/kalshi-trading-bot-cli and ryanfrigo/kalshi-ai-trading-bot. It also lists two Polymarket leaderboards, which are mostly tennis and soccer and therefore out of scope. CLA-196 (`cla-196_walk_forward_validation_niche_open_models_repos.md`) turned the list into five recipes, A–E, and rejected all of them as probability or selection rules. This brief builds what CLA-196 left as shadow items, re-measures them on data CLA-196 did not have (the placed legs and tracked quotes of Dec 26, and the 339-ticket replay), and fixes one mis-cited number.

| Repo idea | CLA-196 verdict | What this prototype does with it |
|---|---|---|
| Isotonic calibration (edge-nba, edge-models) | Reject: Brier +0.0028 against the mid, z 3.7 | Not built. The leg probability is the tight mid |
| EV selection, cal_p − ask ≥ τ (edge-nba, OctagonAI) | Reject as a selector; keep as a warning | `MODEL_GAP_WARN` logged, re-measured (§4.2): no warning value at 2c |
| Half-Kelly sizing (OctagonAI) | Reject (−$1,137 on $65,450 staked) | Not built. Stakes stay as Blaine sets them, in dollars |
| CLV tracking (SharpLab) | Post-mortem field | `clv_c`, `CLV_NEG` filled after the game (§4.3) |
| Category auto-block (ryanfrigo) | Reject: anti-persistent | `cell_track_gap_pp` logged only, never a gate |
| Forward-only evidence gate (ryanfrigo) | Shadow flag | `NEW_CATEGORY` (§4.1) |
| Order-book recording and shadow-fill replay (Homerun, ayan-goel) | Not testable from files | Not built. Research workers may not send RFQs |

I did not fetch the repositories: web access is withheld in this runner. Their descriptions come from the repo notes CLA-196 cites.

## 2. Data

All inputs are JSONL files that earlier briefs extracted from files on disk. No database was opened.

| Input | Source file | Rows | Dates | Use |
|---|---|---:|---|---|
| Placed ticket legs (ask, result, class) | `CLA-276_scripts/ledger.jsonl` (`src == "plc"`) | 8,021 | Oct 21–Dec 26 (46 dates) | `NEW_CATEGORY`, `*PROT` floor |
| Tracked legs, first and last pre-game quote, Dec 3–25 | `CLA-090_scripts/legs_fl.jsonl` | 25,712 | 20 dates | CLV, `MODEL_GAP_WARN`, top 16 |
| Tracked quotes, Dec 26 | `CLA-277_scripts/raw26.jsonl` (6,154 rows) plus results in `asof26.jsonl` | 1,265 legs | Dec 26 | Forward day |
| Real tickets with graded legs | `CLA-277_scripts/ticket_inputs_replay.jsonl` | 339 tickets, 10,914 legs, $584.39 staked | Oct 21–Dec 26 (42 slates) | Ticket shadow rows |
| Dec 27 candidate legs (ungraded) | `CLA-276_scripts/shadow_legs_2026-12-27.jsonl` | 1,310 | Dec 27 | Forward seed |

Coverage:
- Tracked legs are NBA, NCAAB and NHL only.
- Placed legs add NFL and NCAAF.
- MLB is out of season, so no MLB leg exists. That is exactly the case `NEW_CATEGORY` is built for.
- Placed-ledger rows are ticket-leg rows: one leg can appear on several tickets at different asks (CLA-276 trap). The `*PROT` figures below therefore count rows, not unique legs.

Method:
- Walk-forward by slate date. Every as-of field for date *d* uses only rows dated strictly before *d*.
- The first 10 placed dates are a warm-up and are not scored, as in CLA-196.
- Gaps are hit minus price, in pp, with standard errors clustered by date. A single date is clustered by game. Every table uses CR1, with the √(G/(G−1)) factor, except the first table of §4.1, which is CR0.
- A quote is tight if the spread is no wider than 5c. On the tracked panel the test is 2 × (ask − mid) ≤ 0.0501.

## 3. Prototype design

### 3.1 Stages

| Stage | File (jq, ran) | Input → output | What it computes |
|---|---|---|---|
| S1 | `s1_cell_state.jq` | placed ledger → `s1_cell_state.jsonl` (688 rows) | For each as-of date (46 placed dates plus Dec 27) and each cell `sport|class5`: `n`, `nd` (dates), `hits`, `ask_sum`, `gap_pp`. Only strictly earlier dates count |
| S2 | `s2_wf_placed.jq` | S1 + placed ledger → `s2_wf_placed.jsonl` (8,021) | Per placed leg: `n_prior`, `NEW_CATEGORY`, `PROT_FLOOR_OK`, date index `di` |
| S3a / S3b | `s3a_trk26.jq`, `s3b_trk_dec03_25.jq` | raw26 + asof26 → `s3_trk26.jsonl` (1,265); legs_fl → `s3_trk_dec03_25.jsonl` (25,712) | One row per tracked leg in a common layout: first ask and mid (`fa`, `fm`, `c0`), last ask and mid (`la`, `lm`, `c1`), result `y` |
| S4 | `s4_trk_flags.jq` | S3 → `s4_trk_flags.jsonl` (26,977) | `tight`, `p_leg`, `model_gap`, `MODEL_GAP_WARN`, `MODEL_GAP_WARN5`, `clv_c`, `clv_b`, `CLV_NEG` |
| S5 | `s5_ticket_replay.jq` | S1 + ticket replay → `s5_ticket_replay.jsonl` (339) | Ticket shadow rows `cla286.niche_repo.ticket.v1`: flag counts, expected misses at ask, ask product, result |
| S6 | `s6_forward_seed.jq` | S1 (as of Dec 27) + Dec 27 candidates → `shadow_legs_2026-12-27.jsonl` (1,310) | Leg shadow rows `cla286.niche_repo.leg.v1` |

Python port: `cla286_niche_repo_shadow.py` (stdlib only; CLI subcommands `cell-state`, `wf-placed`, `trk-flags`, `tickets`, `seed`, `summary`). Tests: `test_cla286_niche_repo_shadow.py` (unittest against `tests/fx_*` fixtures). Both were written for parity with the jq and **not executed in this session**. The README in the scripts folder gives run order and status.

### 3.2 Feature definitions (exact)

| Field | Definition | Known | Threshold source |
|---|---|---|---|
| `cell` | `sport + "|" + class5`; `class5 ∈ {PROT_YES, YES_PROP, NO_PROP, LINE_yes, LINE_no}`. For tickets: `NO_CEIL → NO_PROP`; `ML` and `TAIL` map to `LINE_<side>`, with the side taken from the leg id | pre-bet | CLA-196 §5.1 |
| `tight_quote` | spread ≤ 5c (`width_c ≤ 5`; on tracked rows 2 × (ask − mid) ≤ 0.0501) | pre-bet | CLA-125 |
| `p_leg` | the mid when `tight_quote`, else null with `p_leg_src = "none_wide_quote"` | pre-bet | CLA-265, CLA-273, CLA-277 |
| `model_gap` | `cal_p − ask`, rounded to 4 dp (half away from zero) | pre-bet | edge-nba EV step |
| `MODEL_GAP_WARN` | `model_gap ≥ 0.02` and ask ≥ 0.80. Logged only | pre-bet | CLA-196 |
| `MODEL_GAP_WARN5` | `model_gap ≥ 0.05` and ask ≥ 0.80. Logged only; hypothesis H2 | pre-bet | this brief, chosen after seeing data |
| `cell_prior_n`, `cell_prior_dates` | placed graded legs (and their distinct dates) in `cell` dated strictly before the slate date; 0 if the cell is absent | pre-bet | S1 |
| `cell_track_gap_pp` | earlier mean (hit − ask) in `cell`. **Logged, must not gate** (category gaps flip sign: CLA-196 §3.12) | pre-bet | ryanfrigo |
| `NEW_CATEGORY` | `cell_prior_n < 30` and `class5 ≠ PROT_YES` | pre-bet | CLA-196 |
| `PROT_FLOOR_OK` | `class5 == PROT_YES`: ask ≥ 0.96; null otherwise | pre-bet | CLA-178, CLA-184, CLA-210 |
| `NEEDS_PROT_TWIN` | `class5 == YES_PROP` (a standard YES player prop). The leg must be swapped for its `*PROT` twin before it may go on any Kalshi ticket | pre-bet | Standing order |
| `LIVE_EXCLUDED_SPORT` | sport is NCAAB, or outside the six core sports | pre-bet | Standing order |
| `clv_c` | 100 × (last pre-game mid − entry ask), rounded to 0.01c | post-game | SharpLab |
| `CLV_NEG` | `clv_c ≤ −2.00` | post-game | CLA-196 |

Ticket fields (`cla286.niche_repo.ticket.v1`):
- identity: `ticket_id`, `slate`, `tag`, `stake_usd` (dollars), `n_legs`, `legs[]` (each with `cs`, `c5`, `ask`, `y`, `n_prior`, `NEW_CATEGORY`, `PROT_SUB96`);
- flag counts: `n_new_cat`, `n_prot_sub96`;
- pricing: `exp_misses_ask` = Σ(1 − ask), `p_all_ask` = Π ask;
- result: `won`, `misses`.

### 3.3 Leg-shadow logic (the core of `cla286_niche_repo_shadow.py`)

```python
NEW_CAT_N, GAP_WARN, GAP_WARN5, WARN_MIN_ASK, PROT_FLOOR, CLV_NEG_C = 30, 0.02, 0.05, 0.80, 0.96, -2.0
CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}

def jround(x, dp):                      # jq round is half away from zero
    f = 10 ** dp
    return math.copysign(math.floor(abs(x) * f + 0.5), x) / f

def leg_shadow(c, cell_state, asof):
    cell = c["sport"] + "|" + c["class5"]
    st = cell_state.get(cell, {"n": 0, "nd": 0, "gap_pp": None})
    tight = (c.get("width_c") if c.get("width_c") is not None else 99) <= 5
    mg = None if c.get("cal_p") is None else jround(c["cal_p"] - c["ask"], 4)
    return {
        "schema": "cla286.niche_repo.leg.v1", "shadow_only": True, "asof_date": asof,
        "cell": cell, "tight_quote": tight,
        "p_leg": c["mid"] if tight else None, "p_leg_src": "mid" if tight else "none_wide_quote",
        "model_gap": mg,
        "MODEL_GAP_WARN": mg is not None and mg >= GAP_WARN and c["ask"] >= WARN_MIN_ASK,
        "MODEL_GAP_WARN5": mg is not None and mg >= GAP_WARN5 and c["ask"] >= WARN_MIN_ASK,
        "cell_prior_n": st["n"], "cell_prior_dates": st["nd"], "cell_track_gap_pp": st["gap_pp"],
        "NEW_CATEGORY": st["n"] < NEW_CAT_N and c["class5"] != "PROT_YES",
        "PROT_FLOOR_OK": (c["ask"] >= PROT_FLOOR) if c["class5"] == "PROT_YES" else None,
        "NEEDS_PROT_TWIN": c["class5"] == "YES_PROP",
        "LIVE_EXCLUDED_SPORT": c["sport"] == "ncaab" or c["sport"] not in CORE,
        "clv_c": None, "CLV_NEG": None, "result": None,
        # plus pass-through identity and quote fields: leg_id, ticker, side, sport, family,
        # player, game_id, tip, quote_t, is_prot, class5, ask, bid, mid, width_c, cal_p
    }

def postmortem_fill(row, last_pregame_mid, result):
    row["clv_c"] = None if last_pregame_mid is None else jround(100 * (last_pregame_mid - row["ask"]), 2)
    row["CLV_NEG"] = None if row["clv_c"] is None else row["clv_c"] <= CLV_NEG_C
    row["result"] = result
    return row
```

Nightly pseudocode (shadow only; it writes files and changes no ticket):

```
asof = today (PT)
state = cell_state(placed graded legs with date < asof)            # S1
for leg in today's candidate pool (six core sports):
    row = leg_shadow(leg, state, asof)                              # S6
    append row -> research/claude_architect/shadow/cla286_leg_<asof>.jsonl
for ticket the builder proposes (Kalshi: Protected Picks enabled):
    append ticket_shadow(ticket, state) -> cla286_ticket_<asof>.jsonl   # S5
after grading (next day):
    postmortem_fill(row, last tracker mid before tip, result) for every logged leg
weekly: summary(gap vs mid and vs ask, by flag, date-clustered CR1 SE)
```

## 4. Results

### 4.1 `NEW_CATEGORY` (ryanfrigo forward-only evidence gate)

Placed legs, walk-forward (date index 10 onward). Gap = hit − ask, SE clustered by date. **This first table uses CR0, with no small-sample factor**, so its SEs run about 3% below CR1. All other tables in §4, including the breakdowns below, use CR1.

| Set | n | Dates | Games | Hit | Ask | Gap pp (SE) |
|---|---:|---:|---:|---:|---:|---:|
| Parity, Dec 1–25 test dates: `n_prior < 30`, all classes | 880 | 18 | 165 | 80.80% | 85.10% | −4.31 (1.46; CLA-196 1.50) |
| Parity: flagged (excluding `*PROT` YES) | 548 | 17 | 149 | 82.12% | 84.34% | −2.22 (1.21; CLA-196 1.25) |
| Parity: rest (excluding `*PROT` YES) | 5,744 | 34 | 514 | 86.25% | 86.08% | +0.17 (0.46) |
| Parity: flagged, ask 90c+ | 232 | 11 | 88 | 91.81% | 93.11% | −1.30 (1.74) |
| Parity: rest, ask 90c+ | 2,280 | 29 | 364 | 92.85% | 92.90% | −0.05 (0.50) |
| Through Dec 26: flagged | 551 | 18 | 151 | 82.03% | 84.37% | −2.34 (1.22) |
| Through Dec 26: rest | 5,924 | 35 | 534 | 86.23% | 86.05% | +0.17 (0.45) |
| Through Dec 26: flagged, 90c+ | 234 | 12 | 90 | 91.88% | 93.10% | −1.22 (1.72) |
| Dec 26 only: flagged (game-clustered) | 3 | 1 | 2 | 66.67% | 90.33% | −23.67 (14.93) |
| Dec 26 only: rest | 180 | 1 | 20 | 85.56% | 85.39% | +0.16 (2.38) |

Parity: leg counts and gaps reproduce CLA-196 exactly. The SE gap is the G/(G−1) factor; for 18 dates, √(18/17) × 1.46 = 1.50.

Breakdowns, walk-forward through Dec 26. These are descriptive, not separate tests.

| Slice of flagged legs | n | Dates | Gap pp (SE) | Same slice unflagged |
|---|---:|---:|---:|---:|
| NBA | 114 | 2 | −2.16 (3.13) | +0.41 (0.54), 3,679 legs |
| NCAAB (live-excluded) | 154 | 5 | −4.81 (1.43) | −2.32 (2.42), 500 |
| NCAAF | 33 | 2 | +0.94 (0.43) | 1 leg |
| NFL | 172 | 8 | −1.80 (1.21) | −0.47 (1.00), 529 |
| NHL | 78 | 7 | −0.30 (6.31) | +0.73 (1.13), 1,215 |
| `LINE_no` | 164 | 11 | −2.70 (3.06) | |
| `LINE_yes` | 153 | 7 | +0.73 (5.22) | |
| `NO_PROP` | 213 | 3 | −4.22 (2.02) | |
| `YES_PROP` | 21 | 4 | −2.76 (9.24) | |
| November | 384 | 10 | −1.56 (1.41) | |
| December | 167 | 8 | −4.13 (1.43) | |

Reading:
- The direction holds in 4 of 5 sports and in both months.
- Without NCAAB, which is excluded from live tickets, the flagged-minus-rest contrast is about −1.8 pp (−1.38 against +0.40). I computed that weighted figure from the rows above, not as a separate clustered test.
- Its t-statistic is well short of 3.

The flag will matter most at season or class openings: MLB in spring, NFL and NCAAF props after a gap, new prop families. On Dec 27 it fires on none of the 1,310 candidates. The cells still under 30 at the Dec 27 as-of point are `ncaab|YES_PROP` (5), `ncaaf|LINE_no` (14) and `nfl|LINE_no` (19), plus every absent cell, which includes all of MLB.

### 4.2 `MODEL_GAP_WARN` (edge-nba / OctagonAI EV step): correcting CLA-196

CLA-196 §5.1 defined the warning on production `cal_p` but quoted the −1.6 pp (80c+) and −4.1 pp (90c+) results of its **isotonic** score (`iso_cat`, §3.5). Its own §3.5 rows for raw `c` at τ = 0.02 are −0.42 pp (SE 1.08) and −0.06 pp (SE 1.05), both null. Here it is re-measured on the last pre-game quote, tight quotes, ask ≥ 80c, Dec 3–25.

| Set | n | Dates | Hit | Gap vs ask pp (SE) | Mean mid | Gap vs mid pp (SE) |
|---|---:|---:|---:|---:|---:|---:|
| `MODEL_GAP_WARN` (2c) | 1,841 | 19 | 87.56% | −0.50 (0.75) | 87.04% | **+0.52 (0.77)** |
| not flagged | 16,027 | 20 | 89.06% | −1.02 (0.32) | 89.07% | −0.01 (0.31) |
| 2c, ask 90c+ | 732 | 19 | 93.03% | 0.00 (0.85) | 91.91% | +1.13 (0.86) |
| not flagged, 90c+ | 8,835 | 20 | 93.19% | −1.07 (0.22) | 93.17% | +0.01 (0.20) |
| `MODEL_GAP_WARN5` (5c) | 829 | 19 | 83.72% | −2.83 (1.08) | 85.55% | −1.83 (1.10) |
| 5c, Dec 3–13 | 484 | 11 | 83.06% | | 85.48% | −2.42 (1.27) |
| 5c, Dec 14–25 | 345 | 8 | 84.64% | | 85.65% | −1.01 (2.13) |
| 5c, ask 90c+ | 253 | 19 | 90.91% | | 90.62% | +0.29 (2.01) |
| Dec 26, 2c (game-clustered) | 3 | 1 | 66.67% | −16.33 (33.8) | | |
| Dec 26, not flagged | 831 | 1 | 88.93% | +0.05 (0.97) | | |

- The 2c flag runs the wrong way for a warning: flagged legs beat the mid. By sport, NCAAB is −1.01 against the ask (1,684 legs) and NHL is +4.94 (157 legs).
- The 5c version is negative in both halves, but all 829 legs are NCAAB lines. NCAAB is excluded from live tickets, and the result is null at 90c+.
- On the live sports (NBA, NHL) the flag barely fires: 3 legs on Dec 26 and 2 of the 1,310 Dec 27 candidates.

**Decision:** keep `model_gap` and both flags as logged fields for the post-mortem. Never remove, add or re-weight a leg on them. A large model-over-ask gap means the model disagrees with the price, and the price has been the better probability every time it has been tested.

### 4.3 Kalshi-leg CLV (SharpLab): post-mortem field

CLV = last pre-game mid − first quoted ask, in cents. The buckets are ≤ −2c, flat and ≥ +2c.

| Window | Bucket | n | Hit | First ask | Gap vs first ask pp (SE) | Gap vs close pp (SE) | Mean CLV c |
|---|---|---:|---:|---:|---:|---:|---:|
| Dec 3–25 | ≤ −2c | 10,495 | 82.51% | 85.25% | −2.75 (0.31) | +0.71 (0.31) | −3.46 |
| Dec 3–25 | flat | 13,862 | 84.32% | 84.76% | −0.44 (0.23) | +0.06 (0.22) | |
| Dec 3–25 | ≥ +2c | 1,355 | 80.37% | 74.89% | +5.48 (1.60) | +1.78 (1.60) | |
| Dec 3–25, first mid 90c+ | ≤ −2c | 3,633 | 92.35% | 95.48% | −3.14 (0.36) | | |
| Dec 26 | ≤ −2c | 468 | 84.40% | 86.61% | −2.21 (1.98) | +2.64 (2.08) | −4.85 |
| Dec 26 | flat | 733 | 83.77% | 83.59% | +0.18 (1.43) | +0.51 (1.44) | −0.34 |
| Dec 26 | ≥ +2c | 64 | 82.81% | 78.30% | +4.52 (4.19) | +1.17 (4.28) | +3.34 |
| Dec 26, first mid 90c+ | ≤ −2c | 139 | 94.96% | 96.53% | −1.57 (1.81) | | −4.27 |

- The ≤ −2c gap matches CLA-196 exactly (−2.75 pp). My bucket counts differ by 433 legs (10,495 against 10,062): I round `clv_c` to 0.01c, so moves of exactly 2c land in the outer buckets. A raw floating-point `≤ −0.02` gives 10,230. CLA-196's exact comparison is not recorded on disk.
- The shortfall-to-drop ratio is 0.79 on Dec 3–25 and 0.46 on Dec 26. The Dec 26 shortfall to the close was +2.64 pp: the market dropped more than the outcomes justified.
- CLV is known only after the bet, so it stays a post-mortem measure of entry timing and never becomes a pre-bet signal (CLA-196 §3.11: model edge predicts 3% of the later move).

### 4.4 `*PROT` floor guard (`PROT_FLOOR_OK`)

Placed ticket-leg rows, walk-forward set:

| Set | Rows | Dates | Hit | Ask | Gap pp (SE) |
|---|---:|---:|---:|---:|---:|
| `*PROT` YES under 96c | 701 | 8 | 80.60% | 87.30% | −6.70 (0.70) |
| `*PROT` YES 96c+ | 89 | 5 | 100.00% | 97.48% | +2.52 (0.21) |
| Dec 26, under 96c | 170 | 1 | 82.94% | 88.1c | −5.2 |
| Dec 26, 96c+ | 40 | 1 | 100.00% | 97.7c | +2.3 |

This repeats CLA-184, CLA-210, CLA-276 and CLA-277. One caution from CLA-277 applies: by date, most of the sub-96c shortfall comes from Dec 21–22. Dec 23–26 hit 86.5% against 87.1c on 148 unique legs. Dec 26 alone here is −5.2 pp on ticket rows. **The guard does not remove Protected Picks.** Every Kalshi parlay keeps Protected Picks on, and every YES player prop must be a `*PROT` market. The guard tells the builder which `*PROT` rungs are fit to use as anchors. If the 96c+ rung on a player is at its exposure cap, the builder switches to another player; it does not step down to a cheaper, riskier rung on the same player.

### 4.5 Ticket shadow replay (pre-bet audit view)

339 real Kalshi tickets, $584.39 staked, Oct 21–Dec 26. `exp_wins` = Σ of the ask products.

| Group | Tickets | Stake | Won | Expected wins at ask | Leg misses | Expected misses at ask |
|---|---:|---:|---:|---:|---:|---:|
| All | 339 | $584.39 | 6 | 13.75 | 1,687 | 1,590.2 |
| ≥ 1 `NEW_CATEGORY` leg | 120 | $198.95 | 2 | 4.69 | 606 | 579.8 (+4.5%) |
| no `NEW_CATEGORY` leg | 219 | $385.44 | 4 | 9.06 | 1,081 | 1,010.4 (+7.0%) |
| ≥ 1 `*PROT` YES under 96c | 54 | $94.48 | 0 | 1.82 | 331 | 275.6 (+20.1%) |
| neither flag | 177 | $309.71 | 4 | 7.38 | 841 | 806.9 (+4.2%) |
| Dec 26 | 23 | $115.92 | 0 | 0.69 | 106 | 91.3 |

- Flagged legs inside tickets: 979 of 1,237 hit against an ask sum of 997.16, which is 1.5 pp short. That count includes the warm-up dates, when every cell was new.
- At ticket level `NEW_CATEGORY` does not separate results. Both groups win about 44% of what the ask product implies.
- The `*PROT` sub-96c group is the only clear separation.
- The whole book wins well under half of its ask-implied count, as CLA-276 and CLA-277 found. This brief offers no remedy for that.

### 4.6 Dabble 16-leg slips

Top 16 tracked legs on tight quotes, one per game, ties broken by ask and then ticker. Slates with 16+ games (19 slates, Dec 3–26):

| Rank by | Legs | Hits | Hit rate | Perfect slates |
|---|---:|---:|---:|---:|
| Mid | 304 | 296 | 97.4% | 11 |
| `cal_p` | 304 | 292 | 96.1% | 9 |
| Mid, `MODEL_GAP_WARN` legs removed | 304 | 296 | 97.4% | 11 |
| Dec 26 (all three) | 16 | 15 | 93.8% | 0 |

A Dabble slip is always exactly 16 legs. The Dabble builder should read `p_leg` (the mid) as its ranking key. None of this prototype's flags would change a slip. The tracked pool is a Kalshi-quote proxy, not the Dabble board (CLA-196 §3.14 covers graded Dabble legs).

## 5. Shadow-output schema and consumer contracts

### 5.1 Leg row `cla286.niche_repo.leg.v1` (one JSON object per candidate leg)

| Field | Type | Notes |
|---|---|---|
| `schema`, `shadow_only` (always true), `asof_date` | string, bool, string | |
| `leg_id`, `ticker`, `side`, `sport`, `family`, `player`, `game_id` | string | six core sports only |
| `tip`, `quote_t` | int (epoch s) | |
| `is_prot`, `class5`, `cell` | bool, string, string | |
| `ask`, `bid`, `mid`, `width_c` | number | dollars per contract; width in cents |
| `tight_quote`, `p_leg`, `p_leg_src` | bool, number or null, string | `p_leg` is the leg probability for parlay math and ranking |
| `cal_p`, `model_gap` | number or null | logged |
| `MODEL_GAP_WARN`, `MODEL_GAP_WARN5` | bool | logged, never a gate |
| `cell_prior_n`, `cell_prior_dates`, `cell_track_gap_pp` | int, int, number or null | strictly earlier dates; the gap is logged only |
| `NEW_CATEGORY` | bool | shadow |
| `PROT_FLOOR_OK` | bool or null | null unless `class5 == PROT_YES` |
| `NEEDS_PROT_TWIN` | bool | a standard YES prop; must become `*PROT` before use |
| `LIVE_EXCLUDED_SPORT` | bool | NCAAB, or a non-core sport |
| `clv_c`, `CLV_NEG`, `result` | number, bool, 0/1, or null | filled by the post-mortem |

### 5.2 Ticket row `cla286.niche_repo.ticket.v1`

See §3.2. One object per proposed or placed ticket. `stake_usd` is in dollars.

### 5.3 How each consumer reads it (shadow phase)

| Consumer | Reads | Shadow behaviour | Hard rules it must already enforce (unchanged) |
|---|---|---|---|
| Kalshi parlay builder | `p_leg`, `tight_quote`, `NEEDS_PROT_TWIN`, `PROT_FLOOR_OK`, `LIVE_EXCLUDED_SPORT` | Log only. Leg probability = `p_leg`. No leg is removed by a CLA-286 flag | Protected Picks on every ticket; `*PROT` on every YES player prop; no NCAAB legs on live tickets; when a safer rung is capped, switch player, never step down to a tighter rung |
| Dabble 16-leg builder | `p_leg` as the ranking key; `game_id` for one-per-game spread | Log only | Exactly 16 legs |
| Pre-bet audit | ticket row: `n_new_cat`, `n_prot_sub96`, `exp_misses_ask`, `p_all_ask` | Print as WARN lines on the immutable pre-bet snapshot; never block | Existing audit; never `--skip-audit` |
| Post-mortem | `clv_c`, `CLV_NEG`, `result`, flags | Weekly table of gap vs mid and vs ask by flag, with date-clustered SE | |

## 6. Unit-test examples

The fork writes these into `test_cla286_niche_repo_shadow.py` (unittest) and `tests/fx_*` fixtures. The expected fixture outputs come from running the jq stages. The Python side was not executed in this session.

| Case | Input | Expected |
|---|---|---|
| Threshold, cell size | `cell_prior_n` 29, class `NO_PROP` | `NEW_CATEGORY` true |
| | `cell_prior_n` 30 | false |
| | `PROT_YES`, `cell_prior_n` 0 | false (`*PROT` never flagged) |
| `*PROT` floor | `PROT_YES`, ask 0.95 | `PROT_FLOOR_OK` false |
| | ask 0.96 | true |
| | `NO_PROP` | null |
| Quote width | `width_c` 5 | `tight_quote` true, `p_leg` = mid |
| | `width_c` 6 | false, `p_leg` null, `p_leg_src` `none_wide_quote` |
| Model gap | `cal_p` 0.92, ask 0.90 (gap exactly 0.02 after 4 dp rounding) | `MODEL_GAP_WARN` true |
| | ask 0.79, gap 0.05 | both flags false (ask under 80c) |
| | `cal_p` null | `model_gap` null, flags false |
| CLV | entry ask 0.90, last mid 0.88 | `clv_c` −2.00, `CLV_NEG` true |
| | last mid 0.885 | `clv_c` −1.50, false |
| | last mid null | `clv_c` null, `CLV_NEG` null |
| Rounding | `jround(2.5, 0)`, `jround(-2.5, 0)` | 3, −3 (jq semantics, not Python banker's rounding) |
| Sport guard | sport `ncaab` | `LIVE_EXCLUDED_SPORT` true |
| | `nba` | false |
| Ticket class map | `ML` leg `…:no` | class `LINE_no` |
| | `TAIL` leg `…:yes` | `LINE_yes` |
| | `NO_CEIL` | `NO_PROP` |
| Ticket | legs with asks 0.9 and 0.8 | `p_all_ask` 0.72, `exp_misses_ask` 0.3 |

## 7. What ran and what did not

- **Ran (jq, inline):** S1–S6 and every summary in §4. Outputs are in the scripts folder.
- **Re-run check:** the saved `s6_forward_seed.jq`, run again on the real inputs, reproduces all 1,310 forward-seed rows with zero differences.
- **Written, not executed:** `cla286_niche_repo_shadow.py` (450 lines) and `test_cla286_niche_repo_shadow.py` (41 tests: fixture parity, every threshold edge case, the rounding helper, and an import check that no order client or SQLite module is loaded). The port was desk-checked against each `.jq` file, with three notes:
  - It raises on a ticket with null `legs`, as jq errors there.
  - It mirrors jq's substring behaviour of `inside` in the sport guard, which is harmless for real sport codes.
  - Its `gap_summary` defaults to CR1, with a switch for CR0. `python3` is refused in this runner. The first Python run should be `python3 -I test_cla286_niche_repo_shadow.py` from the scripts folder. A failure there means a port defect, not a change in any result above.
- The `.jq` files are verbatim copies of the programs that ran. Saved `.jq` files cannot be executed by path here; `jq -f` is refused.

## 8. Promotion criteria (forward, post-Dec 27 data only)

These criteria were written after seeing the data. They apply to new slates only. Every version tested counts in `multiple_testing_ledger.jsonl`. **Untouched holdout:** all graded legs from slates dated Jan 18–31, 2027, not opened until a promotion decision is put to Blaine. Nothing goes live without Blaine's yes.

| Field | Shadow → candidate for Blaine's review | Kill |
|---|---|---|
| `NEW_CATEGORY` as a dollar cap (never a veto) | On non-NCAAB live sports: 400+ flagged legs on 15+ new dates; gap vs ask ≤ −2.0 pp with forward t ≤ −3.0 (date-clustered CR1); same sign in 3 of 4 sport groups; confirmed on the holdout. Proposed cap: at most $2 of stake per slate on tickets carrying a flagged leg until the cell reaches 30 graded legs | Gap above −0.5 pp on 400+ legs |
| `MODEL_GAP_WARN` (2c) | Not eligible. Logged only | Already null (+0.52 pp vs mid) |
| `MODEL_GAP_WARN5` (5c) | Only if it fires on 300+ non-NCAAB legs with gap vs mid ≤ −2.0 pp and t ≤ −3.0 | Gap above −0.5 pp on 300+ legs, or still NCAAB-only after 30 dates |
| CLV in the post-mortem | Ratio of (hit − entry ask) to mean CLV in the ≤ −2c bucket stays within 0.6–1.4 over 20+ new dates | Ratio outside 0.3–1.7 over 10+ new dates |
| `PROT_FLOOR_OK` | Already the standing rule (96c+). Keep monitoring the sub-96c gap by date, because CLA-277 found it concentrated on Dec 21–22 | Sub-96c `*PROT` YES within 1 pp of ask on 300+ unique legs over 10+ new dates: then re-open the floor (Blaine decides) |
| Category auto-block, isotonic, EV selection, Kelly | Do not promote | Rejected in CLA-196 |

## 9. Multiple-testing ledger (this brief)

`CLA-286_scripts/multiple_testing_ledger.jsonl` lists 14 tested versions (T01–T14) with n, gap, SE and t. No version reaches |t| ≥ 3 except two that are not new hypotheses:
- T01 and T02, `NEW_CATEGORY` replication and walk-forward, at t ≈ −1.9;
- the `*PROT` sub-96c gap in §4.4, about t = −9.6 on ticket rows, which is a re-measurement of an existing rule.

Families: CLA-196 tested several dozen settings on the same section (its §3 tables). AFL-25-era leg studies carry a family of about 4,920 (CLA-309). Against those, nothing here is a discovery.

## 10. Standing-rules check

- **Sports:** six core sports only. NCAAB appears in research panels and is marked `LIVE_EXCLUDED_SPORT`. No soccer, tennis or UFC was analysed (the Polymarket leaderboards were skipped).
- **Protected Picks** stay on for every Kalshi parlay, and `*PROT` is mandatory on every YES player prop. The prototype marks standard YES props `NEEDS_PROT_TWIN` and never relaxes this.
- **Dabble** slips are exactly 16 legs.
- **Exposure cap:** switch player, never a tighter rung on the same player (§4.4, §5.3).
- **Criteria:** true hit probability and calibration (gap vs mid, Brier per CLA-196) are the criteria. EV appears only as the recipe under test.
- **Stakes** are in dollars throughout.
- **Prohibited actions:** no bets, RFQs, database opens, production edits, daemon restarts, commits or pushes. No secrets were read or printed.

## 11. Verified, hypothesised, not verified

**Verified in this run:** every number in §4 (jq outputs in the scripts folder); exact parity with CLA-196 on `NEW_CATEGORY` counts and gaps, and on the CLV gap; and the CLA-196 mis-citation (its §3.5 raw-`c` rows against its §5.1 definition).

**Hypotheses:**
- New cells under-hit their ask by about 2 pp (t ≈ −1.9; strongest in NCAAB, which is live-excluded).
- The 5c model-gap flag marks NCAAB line errors.

**Not verified:**
- The six repositories' contents (no web access).
- The Python port: not executed.
- Whether a protected leg whose player sits is stored as a miss in the placed ledger (CLA-276 trap). The `*PROT` rates assume it is not.
- The Dabble board itself: the top 16 uses tracked Kalshi legs.
- NFL, NCAAF and MLB on the tracked panel: none exist.
- The exact CLV threshold CLA-196 used: bucket counts differ by 1.7%, gaps agree.

## 12. Reproduction

Run S1 → S2; S3a and S3b → S4; S1 → S5; S1 → S6. Each program is one line: paste it inline as `jq -s -c '<program>' <input>` or `cat <inputs> | jq -c -n '<program>'`, exactly as recorded in `README.md` and `summaries.md` in `CLA-286_scripts/`. Each stage takes seconds. Outputs:
- `s1_cell_state.jsonl`, `s2_wf_placed.jsonl`;
- `s3_trk26.jsonl`, `s3_trk_dec03_25.jsonl`, `s4_trk_flags.jsonl`;
- `s5_ticket_replay.jsonl`;
- `shadow_legs_2026-12-27.jsonl`;
- `multiple_testing_ledger.jsonl`.
