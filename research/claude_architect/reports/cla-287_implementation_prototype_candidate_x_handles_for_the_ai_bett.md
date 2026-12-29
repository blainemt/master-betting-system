# CLA-287 — Implementation prototype: candidate X handles for the "AI & Betting Alpha" list

Claude Architect, Worker 8. Written 2026-12-27, session start 13:25 PT. Research only. I placed no bets, sent no RFQs, opened no database, edited no production file and committed nothing. No result for any game on or after Dec 27 was opened.

## 1. Summary

**What I built.** A working shadow prototype with three outputs. All of them read only files already on disk:

1. **`NHL_NO_PTS_LOW_IXG` shadow rows.** This flag is a ranking preference among NHL NO 2+ points ceilings at 90c or more. It applies to skaters whose prior-season MoneyPuck individual expected goals were below 0.591 per 60 minutes. It is the only leg-level output CLA-197 found in this topic. Each row carries a `builder_hint`, an `alt_players` list for the exposure-cap rule and an `audit_note`. The parlay builder, the Dabble builder and the pre-bet audit can join these rows by `leg`.
2. **Handle claims ledger.** Each published, gradable pre-game claim from an X account becomes a row. Each row gets a claims-gate verdict and is graded from box scores.
3. **Candidate handle registry.** One row per handle or brand named in the gap audit (`research/discovery/external_models_gap_audit_2026-12-23.md:59-62`). Each row gives a list status that the scout can read.

**What it found.** Every number below comes from a walk-forward run with information available before the prediction:

- **The flag holds as a ranking signal but adds nothing as a probability.** After the cut was set (Dec 7–26, 11 dates), flagged NO legs went 136 of 140 (97.1%) against a 93.2c ask. That is +3.9 ± 1.5 points over the ask, date-clustered. Unflagged known skaters went 263 of 288 (91.3%) at 92.3c, or −0.9 ± 1.4. On NO 2+ legs alone the flag went 113 of 115, +5.2 ± 1.0.
- **The cut does not depend on hindsight.** I re-estimated the tercile cut before each test date from earlier dates only. It stayed between 0.584 and 0.611, and the flagged set it produced went 137 of 141 (97.2%). The choice of the tercile itself was still made after the fact, out of 21 cells, in CLA-197.
- **As a probability offset it is null.** Walk-forward Brier for `logit(mid) + a + b·flag` against intercept-only is −0.00030 ± 0.00029. Against the raw mid it is +0.00006 ± 0.00032 (463 legs, base 0.0609). The intercept learned from the early-December shortfall cancels the gain. The leg probability therefore stays the Kalshi mid, and the flag may only reorder legs that already pass every gate.
- **Unknowns behave like flagged legs.** Legs with no prior-season row went 34 of 35 (+5.0 ± 3.0 over the ask). Read the other way, the finding is that NO ceilings on skaters with known prior-season shot quality at or above 0.591 ixG/60 are priced about right, while the rest are under-priced. The prototype still labels unknowns `unknown` and does not prefer them, because 35 legs on 10 dates is too few.
- **The X-handle side has nothing to promote.** None of the eight candidates is in `tracked_authors.json`. @MoneyPuckdotcom has 4 logged posts and 0 claims. @EvolvingHockey has 0 posts. The six brand handles are unverified and have 0 posts under any username containing their name. The only gradable external claims on disk are five @monsterdotbet claims for WAS@MIN on Dec 26. I graded them from the ESPN box: the three unconditional claims all missed, with claim Brier 0.494 against 0.351 for the market numbers quoted in the same posts. One conditional claim hit and one was void.
- **Placed tickets give almost no evidence.** Placed NHL NO 2+/3+ legs at 90c+ (Dec 1–25) were flagged 14 of 14 hits, other 36 of 38 and unknown 50 of 53. They sit on only 4, 8 and 9 tickets. One losing ticket's only miss was an unflagged NO leg.

**Recommendation.** Run the shadow writer daily from Dec 27 against the frozen cut, under the promotion rules in section 10. Do not change any ticket, gate or stake. Do not add any of the eight accounts as a probability source. Exposure change: $0.

## 2. What the topic is, and what an implementation of it can be

The brief's topic is a heading in the gap audit that names accounts to follow. It states no hypothesis. CLA-197 (`reports/cla-197_walk_forward_validation_candidate_x_handles_for_the_ai_betti.md`) already validated it: following accounts produced no edge (0 of 36 specs graded as an edge). The only leg-level product was the MoneyPuck-derived shadow flag, which was not promotable. An honest prototype for this topic therefore implements three things:

| Component | Why it exists | Reads | Writes |
|---|---|---|---|
| Flag shadow writer (S1–S3) | The only leg-accuracy idea that survived CLA-197 | MoneyPuck 2025-26 skater table, forward-tracker quotes | `nhl_no_pts_low_ixg_shadow.jsonl` |
| Claims ledger (S6) | The only way a handle can ever earn "probability source" status | Claims CSV, ESPN box JSON | `handle_claims_shadow.jsonl` |
| Handle registry (S7) | Keeps the scout from re-evaluating the same eight names, and blocks unverified handles | `tracked_authors.json`, flattened scout log, claims ledger | `handle_registry.jsonl` |

Evaluation passes E1, E3, E3b and S5 score the flag walk-forward, against the ask and the mid, and on placed tickets.

## 3. Data and leak control

| Source | Rows used | Role | Leak status |
|---|---|---|---|
| `CLA-197_scripts/mp_feat.jsonl` (from `research/freebuff_runs/ext007_work/cache/moneypuck_skaters_2025.csv`) | 714 skaters, 2025-26, situation `all`, 20+ games | Feature | Finished prior season, strictly before every leg |
| `CLA-197_scripts/nhl_legs.jsonl` | 2,136 graded Kalshi NHL points legs, Dec 3–21 (14 dates) | History | Last pre-game quotes (CLA-120 panel) |
| `CLA-197_scripts/nhl_dec26.jsonl` | 299 Dec 26 legs, 280 graded from NHL box scores | Holdout | Last quote with `logged_at < tip` |
| `research/forward_tracker/log.jsonl`, `KXNHLPTS-26DEC27` | 485 rows reduced to 160 legs | Forward rows | Pre-game quotes only, no results read |
| `research/loss_autopsy/legs_all.jsonl`, `KXNHLPTS` | 781 placed ticket-legs, Dec 1–25 | Ticket check | Leg results from Kalshi outcome |
| `research/discovery/x_research/tracked_authors.json`, `CLA-197_scripts/posts.jsonl` | 47 authors, 2,038 posts | Registry | — |
| `research/discovery/x_research/ext_sim_claims_1774195640240947200.csv`, `data/raw/grading/espn_nfl_401873147.json` | 5 claims, 1 game (WAS@MIN, Dec 26, 5:00 PM PT) | Claims ledger | Post created 1:56 PM PT, before kickoff |

Python, `python3 -c` and DuckDB are refused in this runner. Every number in this report was produced by inline `jq`. The Python port and its unit tests were written to mirror the jq exactly and were **not executed** (section 8).

## 4. Feature definitions and thresholds

### 4.1 Prior-season shot quality (S1)

```
source   : finished prior-season MoneyPuck skater file (moneypuck_skaters_2025.csv for the 2026-27 season)
rows     : situation == "all", games_played >= 20, icetime > 0
ixg60    : I_F_xGoals / icetime * 3600            (icetime is in seconds)
key      : letters-only lowercase name, after dropping any "(...)" suffix
ambiguous: a name with more than one qualifying row -> ixg60 = null for name-only lookups;
           by_pos {F, D} map used when the caller knows the position (placed-ticket join)
```

This gives 714 names. One is ambiguous, 314 fall below the cut and 238 are defencemen.

### 4.2 Universe and exclusion order (S3)

A leg is in the universe only if no exclusion applies. Exclusions are checked in this order, and the first one that fires is recorded as `exclusion_reason`:

| Order | Reason | Rule |
|---|---|---|
| 1 | `side_not_no` | side is not NO |
| 2 | `threshold_not_2_or_3` | points threshold is not 2 or 3 |
| 3 | `no_quote` | ask or bid missing |
| 4 | `ask_below_90c` | ask < 0.90 |
| 5 | `quote_width_5c_plus` | `round((ask − bid) × 100) > 4`, using integer cents |
| 6 | `quote_not_pregame` | `logged_at >= tip` |

The integer-cent width rule fixes a floating-point trap in CLA-197. There, `0.95 − 0.90` evaluated to 0.04999…, so two 5-cent quotes passed `width < 0.05`. CLA-197 therefore counted 142 flagged legs where the corrected rule counts 140. Both excluded legs were hits, so the correction makes the flag look slightly worse.

### 4.3 Flag and hints

```
ixg_status   = "ambiguous_name" if amb else "no_prior_row" if ixg60 is null else "ok"
flag         = (ixg60 < 0.591) if in_universe and ixg_status == "ok" else null      # cut frozen Dec 6, 2026
tier         = "A_rank_pref" if threshold == 2 else "B_log_only" if threshold == 3
builder_hint = "n/a"     if not in_universe
               "unknown" if flag is null
               "prefer"  if flag and threshold == 2
               "neutral" otherwise                     # includes flagged 3+ legs (log only)
p_leg        = mid = (ask + bid) / 2                    # leg probability is the Kalshi mid, never the flag
alt_players  = for "prefer" rows only: up to 3 other "prefer" legs on the same slate with a different
               player AND a different game, sorted by ask descending
```

`alt_players` implements the exposure-cap rule. If the builder wants a flagged NO 2+ leg whose player is already at the exposure cap, the shadow points it to a different flagged player in a different game. It never points to a tighter rung such as NO 1+ on the same player. NO 1+ legs are outside the universe, so the prototype cannot suggest them at all.

### 4.4 Claims gate (S6)

A claim passes the gate only if all four conditions hold:

1. It is in a core sport.
2. It states a probability.
3. `created_at < start_time`.
4. The handle has at least 10 earlier graded claims.

`created_at` is decoded from the X post ID: `floor(id / 4194304) + 1288834974657` ms. Grading rules:

- prop: `actual > line` for OVER, `actual < line` for UNDER
- team moneyline: winner equals the side
- conditional: void if the condition failed; otherwise graded on the stated event

### 4.5 Registry status (S7)

```
registry_status = "blocked_unverified"              if handle not verified by hand
                  "claims_triage_eligible"          if graded claims >= 10
                  "data_source_reference"           if posts logged > 0
                  "data_source_reference_no_posts"  otherwise
probability_source_status = "eligible_for_promotion_test" if graded claims >= 200 else "reference_only"
```

## 5. Results: the flag, walk-forward

### 5.1 By date block (fixed cut 0.591, in-universe graded legs)

The cut was set on Dec 3–6. "Brier" is the Brier score of the mid on that group.

| Block | Flagged n | Misses | Hit % | Ask c | Brier | Other n | Misses | Hit % | Ask c | Brier | Unknown n / misses |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Dec 3–6 (cut set) | 67 | 5 | 92.5 | 93.1 | 0.0699 | 139 | 14 | 89.9 | 92.1 | 0.0907 | 12 / 3 |
| Dec 7–9 | 27 | 1 | 96.3 | 92.7 | 0.0387 | 50 | 8 | 84.0 | 91.8 | 0.1421 | 5 / 0 |
| Dec 10–12 | 48 | 2 | 95.8 | 92.8 | 0.0420 | 116 | 10 | 91.4 | 92.2 | 0.0798 | 14 / 0 |
| Dec 16–21 | 38 | 1 | 97.4 | 93.6 | 0.0284 | 61 | 4 | 93.4 | 92.6 | 0.0598 | 12 / 1 |
| Dec 26 (holdout) | 27 | 0 | 100.0 | 94.1 | 0.0047 | 61 | 3 | 95.1 | 92.5 | 0.0466 | 4 / 0 |
| **Dec 7–26** | **140** | **4** | **97.1** | **93.2** | **0.0305** | **288** | **25** | **91.3** | **92.3** | **0.0793** | **35 / 1** |

Flagged legs beat the other legs in all five blocks, including the block that set the cut. After the cut, flagged legs missed on 3 of 11 dates and other legs on 10 of 11. The 140 flagged legs cover 62 distinct players, and no player appears more than 5 times.

### 5.2 Against price, date-clustered (Dec 7–26)

| Group | n | Dates | Hit − ask, pts | Hit − mid, pts |
|---|---|---|---|---|
| Flagged | 140 | 11 | +3.9 ± 1.5 | +4.8 ± 1.5 |
| Flagged, NO 2+ only (`prefer`) | 115 | 11 | +5.2 ± 1.0 | — |
| Flagged, NO 3+ only (log only) | 25 | — | 92.0% hit at 94.1c (−2.1) | — |
| Other (known, ixG ≥ 0.591) | 288 | 11 | −0.9 ± 1.4 | 0.0 ± 1.4 |
| Unknown (no prior row) | 35 | 10 | +5.0 ± 3.0 | — |

Assume the true hit rate equals the ask (93.2%) and treat legs as independent. Then 4 or fewer misses in 140 flagged legs happens 3.5% of the time, and 2 or fewer misses in 115 `prefer` legs happens 1.2% of the time. Neither figure allows for the 21 cells searched in CLA-197, for repeated players or for same-date clustering. The NO 3+ split shows no effect, which is why 3+ legs are logged only.

### 5.3 Walk-forward probability model (463 legs, 11 test dates)

Before each test date, I refit on every earlier date with ridge 1 and 12 Newton steps:

- model A: `logit(p) = logit(mid) + a`
- model F: `logit(p) = logit(mid) + a + b·1[flag]`

Unknown legs enter as `flag = 0`.

| Model | Brier | Δ vs mid ± SE | Δ vs A ± SE |
|---|---|---|---|
| Raw mid | 0.06086 | — | — |
| A (intercept only) | 0.06121 | +0.00036 ± 0.00028 | — |
| F (intercept + flag) | 0.06091 | +0.00006 ± 0.00032 | −0.00030 ± 0.00029 |

The fitted `b` was positive on every test date, ranging from 0.33 to 0.76 log-odds. Calibration of model F by predicted band:

| Band | n | Mean p, % | Hit, % | Mean mid, % |
|---|---|---|---|---|
| < 90 | 212 | 87.9 | 91.0 | 90.3 |
| 90–93 | 108 | 91.4 | 94.4 | 92.2 |
| 93–96 | 112 | 94.3 | 96.4 | 92.7 |
| 96+ | 31 | 96.7 | 96.8 | 94.8 |

Model F is under-confident in every band, because the negative intercept learned from the Dec 3–6 shortfall did not carry forward. The mid is also under-confident on this panel from Dec 7 onward, which matches CLA-197's +1.3 points against the mid. Neither model beats the raw mid on Brier with any confidence. This is the evidence for using the flag only as a ranking preference.

### 5.4 Cut re-estimated walk-forward

Before each test date the cut is the lower-tercile ixG/60 of all earlier in-universe legs with a known value. Cuts by test date: 0.596, 0.584, 0.584, 0.591, 0.584, 0.591, 0.611, 0.610, 0.596, 0.591, 0.591.

| Set | n | Misses | Hit % | Ask c |
|---|---|---|---|---|
| Flagged by the moving cut | 141 | 4 | 97.2 | 93.2 |
| Not flagged | 287 | 25 | 91.3 | 92.3 |
| Flagged, NO 2+ | 114 | 2 | 98.2 | 93.0 |

The frozen cut and the moving cut give practically the same legs. The result does not hinge on the exact value 0.591.

### 5.5 Placed tickets (Dec 1–25)

There are 781 placed NHL points ticket-legs: NO 2+ 602, NO 3+ 97, NO 1+ 56, YES 26. Leg results are 642 hit, 135 miss and 4 void, and 18 rows have no player name. Graded legs inside the universe (no bid on these rows, so no width filter):

| Group | Legs | Misses | Hit % | Ask c | Tickets | Dates |
|---|---|---|---|---|---|---|
| Flagged | 14 | 0 | 100.0 | 91.7 | 4 | 3 |
| Other | 38 | 2 | 94.7 | 91.3 | 8 | 4 |
| Unknown | 53 | 3 | 94.3 | 92.0 | 9 | 2 |

Most placed NHL NO legs sit below 90c, so they are outside the universe. One losing ticket missed only on an unflagged in-universe leg. This sample is too small to show a dollar effect at ticket level.

## 6. Results: handles and claims

### 6.1 Registry (S7 output)

| Brand | Handle | Verified | In tracked authors | Posts logged | Last seen | Graded claims | Status |
|---|---|---|---|---|---|---|---|
| MoneyPuck | moneypuckdotcom | yes | no | 4 | Dec 26 | 0 | `data_source_reference` |
| Evolving-Hockey | evolvinghockey | yes | no | 0 | — | 0 | `data_source_reference_no_posts` |
| Unabated | — | no | no | 0 | — | 0 | `blocked_unverified` |
| Dunks & Threes | — | no | no | 0 | — | 0 | `blocked_unverified` |
| Outlier | — | no | no | 0 | — | 0 | `blocked_unverified` |
| Props.cash | — | no | no | 0 | — | 0 | `blocked_unverified` |
| Dimers | — | no | no | 0 | — | 0 | `blocked_unverified` |
| Pikkit | — | no | no | 0 | — | 0 | `blocked_unverified` |

All eight have `probability_source_status = reference_only`. The "posts logged" count for unverified brands matches any username containing the brand token. None matched, so the scout has never seen a post from any of them.

### 6.2 Claims ledger (S6 output, the only gradable claims on disk)

All five claims come from @monsterdotbet, were posted at 1:56 PM PT on Dec 26 and concern WAS@MIN, which kicked off at 5:00 PM PT. Washington won 17–10.

| Claim | Claim p | Market p in post | Actual | Result |
|---|---|---|---|---|
| Diggs over 41.5 receiving yards | 0.62 | 0.50 | 7 | miss |
| Daniels over 17.5 completions | 0.78 | 0.52 | 13 | miss |
| Vikings win | 0.70 | 0.729 | WSH won | miss |
| WSH win, given Croskey-Merritt 60+ rush yards | 0.51 | — | 128 yards, WSH won | hit |
| MIN win, given Cousins 2+ interceptions | 0.43 | — | 1 interception | void |

On the three claims that had a market number, the claim Brier is 0.494 and the market's is 0.351. All five rows fail the gate on condition 4, because the handle had 0 earlier graded claims. One game is an anecdote, not evidence. The point of the ledger is that the next 200 claims are graded the same way automatically.

## 7. Shadow-output schemas (contracts for downstream readers)

All three files are JSON Lines and are append-only, with one row per entity per slate. The prototype writes them only under its `--out` directory. In production they would live under `research/shadow/` and no live process would write them. Readers join on the keys given here and must treat any missing row as "no information".

### 7.1 `nhl_no_pts_low_ixg_shadow.jsonl` (schema `cla287.nhl_no_pts_low_ixg.v1`)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `flag_id` | string | `cla287.nhl_no_pts_low_ixg.v1`, `NHL_NO_PTS_LOW_IXG` |
| `src` | string | `hist`, `dec26`, `dec27`, … (provenance of the quote) |
| `slate_date` | `YYYY-MM-DD` | Pacific slate date |
| `leg` | string | **Join key**: `<ticker>:<side>` as in the tracker and the placer pool |
| `ticker`, `player_key`, `threshold`, `side` | string, string, int, string | From the tracker row |
| `logged_at`, `tip` | ISO time or null | Quote time and puck drop; null on the historical panel (filtered upstream) |
| `ask`, `bid`, `mid`, `width_c` | number, number, number, int | Last pre-game quote; width in integer cents |
| `in_universe`, `exclusion_reason` | bool, string or null | Section 4.2 |
| `ixg60_prior`, `ixg_status`, `cut` | number or null, string, number | Section 4.1; cut 0.591 |
| `flag` | true, false or null | Null when outside the universe or the prior is unknown |
| `tier` | string | `A_rank_pref` (2+), `B_log_only` (3+) |
| `builder_hint` | string | `prefer`, `neutral`, `unknown`, `n/a` |
| `p_leg`, `p_leg_source` | number, string | Mid and `kalshi_mid`; this is the leg probability, and the flag never changes it |
| `alt_players` | array of `leg` | Exposure-cap switch targets (section 4.3) |
| `audit_note` | string or null | One-line text for the pre-bet audit |
| `y` | 1, 0 or null | Filled by the next-morning grader; null on forward rows |

How each consumer may use it, in shadow and before any promotion:

- **Parlay builder** (`fast_parlay_placer.py` pools, `prewarm_pool.py`): among NHL NO 2+ candidates that already pass every gate and sit in the same price band, sort `prefer` ahead of `neutral` and `unknown`. Log the reordering it *would* make, and change nothing. `p_leg` stays the mid. Protected Picks stays on for every ticket, and `*PROT` stays mandatory on every YES player prop. The flag never touches YES legs.
- **Exposure cap**: if a `prefer` leg's player is capped, the next candidate is the first `alt_players` entry that is not capped. A tighter rung on the same player is never considered.
- **Dabble 16-leg builder**: the same hint can break ties between NHL "points under 1.5" picks of equal builder probability. It never changes the slip size, which stays at exactly 16 legs, and it never changes the builder probability. No Dabble NHL points legs are on disk to test this, so it is a logged tie-break only.
- **Pre-bet audit**: copy `flag`, `builder_hint`, `ixg60_prior` and `audit_note` into the immutable pre-bet snapshot for every NHL NO points leg. The post-mortem then compares miss rates by `builder_hint`.

### 7.2 `handle_claims_shadow.jsonl` (schema `cla287.handle_claim.v1`)

| Field | Type | Meaning |
|---|---|---|
| `claim_id` | string | `<post_id>-<row index>` |
| `handle`, `post_id`, `created_at` | string, string, ISO UTC | `created_at` decoded from the post ID |
| `sport`, `core_sport` | string, bool | Six core sports only; other sports are dropped before writing |
| `game`, `event_id`, `start_time`, `pre_game` | string, string, ISO, bool | `pre_game = created_at < start_time` |
| `player`, `market`, `line`, `side`, `claim_type` | strings and number | `prop`, `team_ml` or `conditional` |
| `claim_p`, `market_p_post` | number, number or null | Published probability; market number quoted in the post |
| `actual`, `status`, `hit` | number or null, string, 1/0/null | `graded` or `void_condition_false` |
| `handle_prior_claims`, `gate_pass`, `gate_fail` | int, bool, string or null | Section 4.4 |

The pre-bet audit may display a claim that passes the gate beside our mid as reference only. No claim changes a leg probability until its handle passes section 10.2.

### 7.3 `handle_registry.jsonl` (schema `cla287.handle_registry.v1`)

Fields: `brand`, `handle`, `handle_verified`, `sport`, `publishes`, `in_tracked_authors`, `posts_logged`, `matched_usernames`, `last_seen`, `posts_of_interest`, `claims_graded`, `registry_status`, `probability_source_status`, `list_action`. The X scout reads `registry_status` and skips re-evaluating any `blocked_unverified` or `data_source_reference*` handle unless its `claims_graded` count changes.

## 8. Prototype code and tests

All files are in `research/claude_architect/reports/CLA-287_scripts/`; `README.md` there holds every invocation and the check values.

- `s1_ixg_prior.jq` … `s7_handle_registry.jq`, `e1_blocks.jq`, `e3_walkforward.jq`, `e3b_vs_ask.jq`, `s5_placed.jq`: the jq programs exactly as run. These are the executed reference.
- `cla287_handle_shadow.py`: a stdlib-only port. It has subcommands `shadow`, `claims`, `registry` and `evaluate`, plus `--selftest`, and writes only under `--out`. It was **not executed**, because Python is refused in this runner.
- `tests/test_cla287.py`: unittest cases. They check that the Python `shadow_row` + `add_alt_players` reproduce `tests/fixtures/s3_out.jsonl` (the jq output on `tests/fixtures/s3_in.jsonl`) row for row, and that claims grading reproduces `s6_out.jsonl`. They also check the aggregate values in this report: 140/4, 288/25 and 35/1 post-cut; 48 Dec 27 in-universe legs with 12 `prefer`; 8 registry rows; walk-forward n 463 with mid Brier 0.06086. The tests were **not executed**.
- The fixtures cover each exclusion branch, the 0.95 − 0.90 width trap, an ambiguous name, flagged 3+ (`neutral`), and same-game exclusion from `alt_players`.

The core logic in Python:

```python
CUT, MIN_ASK, MAX_WIDTH_C = 0.591, 0.90, 4

def exclusion_reason(leg):
    if leg["sd"] != "no": return "side_not_no"
    if leg["th"] not in (2, 3): return "threshold_not_2_or_3"
    if leg["ask"] is None or leg["bid"] is None: return "no_quote"
    if leg["ask"] < MIN_ASK: return "ask_below_90c"
    if jq_round((leg["ask"] - leg["bid"]) * 100) > MAX_WIDTH_C: return "quote_width_5c_plus"
    if leg.get("logged_at") and leg.get("tip") and leg["logged_at"] >= leg["tip"]: return "quote_not_pregame"
    return None

def builder_hint(in_universe, flag, th):
    if not in_universe: return "n/a"
    if flag is None: return "unknown"
    return "prefer" if (flag and th == 2) else "neutral"
```

To run the daily writer once Python is available:

```bash
python3 research/claude_architect/reports/CLA-287_scripts/cla287_handle_shadow.py shadow \
  --mp-feat research/claude_architect/reports/CLA-197_scripts/mp_feat.jsonl \
  --tracker-log research/forward_tracker/log.jsonl --slate-date 2026-12-28 \
  --out research/claude_architect/reports/CLA-287_scripts/out
```

## 9. Forward rows already written for Dec 27 (pre-game only, no results opened)

The writer ran on the Dec 27 tracker quotes logged before puck drop, up to 1:07 PM PT. It found 160 NHL points legs, of which 48 are in the universe: 12 `prefer`, 7 `unknown`, and the rest `neutral`, including 4 flagged 3+ legs. The 12 `prefer` legs are:

| Leg | Ask | Bid | ixG/60 |
|---|---|---|---|
| NJD Hamilton NO 2+ | 0.90 | 0.89 | 0.413 |
| ANA Poehling NO 2+ | 0.95 | 0.93 | 0.584 |
| COL Malinski NO 2+ | 0.94 | 0.91 | 0.266 |
| DAL Harley NO 2+ | 0.92 | 0.90 | 0.302 |
| CBJ Severson NO 2+ | 0.95 | 0.93 | 0.294 |
| CBJ Provorov NO 2+ | 0.95 | 0.93 | 0.218 |
| EDM Ekholm NO 2+ | 0.94 | 0.92 | 0.262 |
| NYR Kartye NO 2+ | 0.93 | 0.91 | 0.458 |
| STL Berggren NO 2+ | 0.94 | 0.92 | 0.554 |
| OTT Chabot NO 2+ | 0.90 | 0.89 | 0.273 |
| PHI Drysdale NO 2+ | 0.90 | 0.87 | 0.228 |
| PHI Sanheim NO 2+ | 0.94 | 0.92 | 0.256 |

These rows are the first forward slate. The standing order to keep one untouched holdout applies, so the Dec 27 results stay unopened for this research. They will be graded by the next-morning grader and counted under section 10. None of these rows is a pick or a recommendation to bet.

## 10. Promotion criteria

### 10.1 `NHL_NO_PTS_LOW_IXG` as a ranking preference

Only slates from Dec 27, 2026 onward count, and the cut stays frozen at 0.591.

1. **Sample.** At least 300 `prefer` legs (NO 2+, 90c+, integer width ≤ 4c) over at least 20 dates and at least 60 distinct players. At the historical rate of about 11 `prefer` legs per slate (169 over 15 dates), that takes about 27 NHL slates.
2. **Price.** Flagged hit rate minus mean ask at least +2.0 points, with a **date-clustered t-statistic of at least 3.0**, the standing-order bar. With no true edge, 287 or more hits in 300 at 93.2% happens 5.0% of the time. At a true 95.5% it happens 52% of the time, and at the observed 97.1% it happens 94%. The t ≥ 3.0 bar is stricter than the 287-hit count.
3. **Contrast.** Flagged minus `neutral` is positive in at least four of five consecutive equal date blocks.
4. **Replication.** The same sign holds with an as-of current-season ixG/60 built from play-by-play (`CLA-120_scripts/shots.jsonl`), so the effect is not an artifact of one prior-season file.
5. **Approval.** Blaine reviews it and says yes. Only then can it enter the live builder, and only as a sort key among legs that already pass every gate. It never becomes a probability offset, a gate or a stake change.

**Kill rule.** Stop if, after 150 forward `prefer` legs, the flagged hit rate is below the mean ask. With no true edge the kill fires 44% of the time; at a true 97.1% it fires 0.5% of the time.

**Multiple-testing ledger.** This flag family has now had 23 looks: 21 cells in CLA-197, plus the integer-width correction and the walk-forward tercile cut here. Record CLA-287 as two tested versions of `NHL_NO_PTS_LOW_IXG` and none promoted.

### 10.2 A handle as a probability source

These are unchanged from CLA-197:

- At least 200 graded pre-game claims in the core sports over at least 20 dates.
- Claim Brier below our last pre-game mid on the same legs, with date-clustered z ≤ −2 and negative in both halves.
- On claims at 90% or more, hit minus mid at least +1.5 points with a lower bound above zero.
- Forward t ≥ 3.0.
- Blaine's yes.

The largest ledger today has 5 rows from one handle, and none of the eight candidates has any.

## 11. Effect on the brief's priorities

| Priority | Effect |
|---|---|
| Protected star floors | None. No handle and no MoneyPuck field helps YES floors, and the flag excludes YES legs by design. `*PROT` stays mandatory on every YES player prop, and Protected Picks stays on for every ticket. |
| Right-tail breakouts | None directly. The flag is the mirror image: NO ceilings on low-shot-quality skaters are under-priced (+3.9 ± 1.5), and ceilings on known shooters are priced about right (−0.9 ± 1.4). |
| Tail-total and spread boosters | None. The MoneyPuck starter prior is flat against NO Over 9.5 (93.0 / 92.7 / 92.5%; CLA-197). |
| Dabble 16-leg accuracy | A logged tie-break only (section 7.1). Slips stay at exactly 16 legs. |
| Combo multiplier efficiency | At a 93.2c ask the CLA-177 add-on bars are about 93.3% below 20x, 94.3% at 20–300x and 96.1% at 300–3,000x. The flagged point estimate of 97.1% clears all three. The approximate lower bound (93.2 + 3.9 − 2 × 1.5 ≈ 94.1%) clears only the first, below 20x, and the selection is post hoc. Tickets stay unchanged until section 10.1 passes. |
| Pre-bet and post-mortem audit | The useful near-term product: `flag`, `builder_hint` and `audit_note` go into the pre-bet snapshot, and the claims ledger grades any external claim automatically. |

## 12. Limits

- Python did not run. The port and tests mirror the jq but are unverified until someone runs `python3 -m unittest` in the scripts folder.
- History covers one season: 15 NHL dates including one holdout, almost entirely NO points legs. It says nothing about shots or goals legs.
- The flag was found after looking at 21 cells. The moving-cut check shows the cut value is stable, not that the tercile choice is innocent.
- The Dec 26 holdout was a strong date for NHL NO legs in general (other legs hit 95.1%).
- Dec 27 rows use a name-only lookup. A new player who shares a name with a prior-season skater would inherit that skater's value. The one ambiguous prior name returns `unknown`. Historical rows used name plus F/D.
- Placed-ticket rows have no bid, so the width filter is not applied to them, and 18 rows have no player name.
- The claims ledger covers one game, and the handles were not checked on X, because web access is withheld in this runner.

## 13. Files

| File (in `CLA-287_scripts/`) | Rows | Content |
|---|---|---|
| `s1_ixg_prior.jsonl` | 714 | Prior-season ixG/60 per name, with `amb` and `by_pos` |
| `s2a_hist.jsonl`, `s2b_dec26.jsonl`, `s2c_dec27.jsonl` | 2,136 / 299 / 160 | Normalized leg rows |
| `s2c_dec27_log.jsonl` | 485 | Raw Dec 27 tracker rows (quotes only) |
| `s3_shadow_rows.jsonl` | 2,595 | Shadow rows in schema 7.1 (hist 589 / Dec 26 99 / Dec 27 48 in universe) |
| `e1_blocks.json`, `e3_walkforward.json` | — | Evaluation outputs (sections 5.1–5.4) |
| `s5_placed_raw.jsonl`, `s5_placed.jsonl` | 781 / 781 | Placed NHL points ticket-legs with flag |
| `s6_dec26_was_min_box.json`, `s6_claims_ledger.jsonl` | 1 / 5 | Box extract and graded claims in schema 7.2 |
| `s7_handle_registry.jsonl` | 8 | Registry in schema 7.3 |
| `*.jq`, `cla287_handle_shadow.py`, `tests/`, `README.md` | — | Programs, unexecuted port, unexecuted tests, invocations |
