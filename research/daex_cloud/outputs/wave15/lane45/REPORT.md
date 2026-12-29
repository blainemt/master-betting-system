# Lane 45 — Independent audit of Lane 42 guard wrapper and Lane 43 fill/fair leg-cap conflict

**Research only. Synthetic data only. Never place bets.** No network, databases, port
8787, secrets, git switch/checkout/add/commit/push, or PRs. No source files were
modified; only `outputs/lane45/` was written. This is an audit; **no proposition to go
live is made**.

## 1. Sources present and files read

Required source folders are present: `outputs/lane42/`, `outputs/lane43/`, plus the
referenced `outputs/lane31/` and `outputs/lane33/`. **No source folders were missing.**
`outputs/daex247_*` folders are present in the shared worktree but were **not read** and
are out of scope. No files under `outputs/lane42/`, `outputs/lane43/`, `outputs/lane31/`,
or `outputs/lane33/` were modified (hashes unchanged before/after; no `__pycache__`).

Files read, with SHA-256 and byte size (pinned in `audit_results.json`):

| File | Bytes | SHA-256 |
|---|---:|---|
| `outputs/lane42/REPORT.md` | 14950 | `c3cf2edc04b0627cbd81bd2dcded388c5984c4e048f071d14848af125cf52a87` |
| `outputs/lane42/guard_holes.py` | 36601 | `bb404d9ca51c3f987101cc4b57279755123f4882f9678d34a69bdf5d5888e0c5` |
| `outputs/lane42/guard_results.json` | 31457 | `b42edd44000260f41bd2353deab2286a98aee6a6d4a65040e63c91ed93563fb1` |
| `outputs/lane42/test_guard_holes.py` | 19461 | `21940bb28fd97ed40d5a3f2d7b6036b1859be5d6dfebfa3c2a59453d4fbbda13` |
| `outputs/lane43/REPORT.md` | 5766 | `34c6db1824b836f4c77c49ec4f2e81fb5b992f78096ef339dd1b11118bda9be0` |
| `outputs/lane43/conflict_results.json` | 20328 | `03d26bc905497306d7b39d2b9caa434d2dbe57fca4bbf49eb6b6b1d2e66f0131` |
| `outputs/lane43/fill_fair_gb145.py` | 9729 | `c32caa6835488c304bfe241b18c46a0c948f2e0422a509e2e8aa36746e97bee3` |
| `outputs/lane43/test_fill_fair_gb145.py` | 4306 | `adc4d0fdce41f8a6dd2cadc4f9e50bc1d34a42c8f6c12c570b4b6f51e22110ad` |
| `outputs/lane31/combo_and_mlb_hook.py` | 54926 | `9a22411def48379a8f6a4caea0cc1c814aad1e4af243229072ee38979850ff74` |
| `outputs/lane31/REPORT.md` | 15224 | `4613ffe8e42606480199f87ea01ad1ccae708fbf084ad392cd7e6c257436bfc7` |
| `outputs/lane33/gb145_multiplier_audit.py` | 10867 | `5cd7468132bb54a2d64578cbb76b87a2a9001fcacb03ed208b49ab1d496afccf` |
| `outputs/lane33/results_summary.json` | 20913 | `db46e928f4d4161652aaa7912461deaf53af71bae129e39250777b2e57671e63` |
| `outputs/lane33/REPORT.md` | 6068 | `d6099a80c363484141277d044caa2c7bfe30c19f26283279be1f48783784a63e` |

Method: sources were loaded read-only from source text via `exec` (no import bytecode
writes), and all metrics were independently recomputed in `audit_lane42_lane43.py` from
the synthetic profiles/data on disk; no network was used.

## 2. Overall verdict

**ALL_REPRODUCED: 15/15 audited claims reproduced, 0 disputed** (Lane 42: 6/6; Lane 43:
9/9). No source files were changed. Details in `audit_results.json` (`claim_index`,
`lane42_audit`, `lane43_audit`).

| Area | Claims tested | Reproduced | Disputed |
|---|---:|---:|---:|
| Lane 42 guard holes + wrapper | 6 | 6 | 0 |
| Lane 43 fill/fair + GB-145 conflict | 9 | 9 | 0 |
| **Total** | **15** | **15** | **0** |

## 3. Lane 42 audit — reproduced vs disputed

### 3.1 Lane 33 guard-hole reproduction (synthetic)

| Claim | Recomputed result | Status |
|---|---|---|
| `stake=float('nan')` bypasses Lane 33 exposure cap in 21/21 feasible cells | 21/21 feasible cells; normal finite $5 cap skips capped top player 21/21; NaN stake puts capped top player on slip **21/21** (bypass rate 1.0); `skipped_capped=[]` all bypassed cells | **Reproduced** |
| Feasible cells by sport | NBA 2, NFL 4, NHL 3, NCAAB 4, NCAAF 4, MLB 4 = 21 | **Reproduced** |
| `side="yes"` without `*PROT` accepted | `check_leg` accepts; router accepts and malformed leg is in returned slip | **Reproduced** |
| missing `side` without `*PROT` accepted | `check_leg` accepts; router accepts and malformed leg is in returned slip | **Reproduced** |
| Uppercase `side="YES"` without `*PROT` rejected (control) | `check_leg` rejects with `AuditError`; router rejects | **Reproduced** |

Extended probes: `Yes`, `"YES "`, `None` side also accepted by Lane 33 `check_leg`
without `*PROT`; lowercase `yes` with `*PROT` accepted; uppercase `YES` with `*PROT`
accepted. This confirms the Lane 42 report's causality (Lane 33 checks `*PROT` only when
`side == "YES"` exactly).

### 3.2 Lane 42 guarded-wrapper audit (research-only wrapper)

The audit imported Lane 42's `guard_holes.py` read-only and called `guarded_route`
directly on synthetic Lane 33 pools, in addition to checking Lane 42's saved results.

| Wrapper claim | Recomputed result | Status |
|---|---|---|
| Rejects NaN/inf/non-positive/non-numeric/bool stakes | **9/9** malformed stakes raised `GuardError` (`nan`, `+inf`, `-inf`, 0, -5, `True`, `False`, `"5"`, `None`) | **Reproduced** |
| Rejects side / `*PROT` bypasses | **7/7** malformed side cases raised `GuardError` (lowercase/mixed/whitespace/None/missing side without `*PROT`, lowercase `yes` with `*PROT`, uppercase `YES` without `*PROT`) | **Reproduced** |
| Additional wrapper strictness (caps / ledgers) | **6/6** bad caps and **6/6** bad ledgers raised `GuardError`; valid uppercase `YES` + `*PROT` leg passes | **Reproduced** (consistent) |
| Valid-input parity: 21/21 baseline and 21/21 normal-cap routes | 21 feasible cells checked; **21/21** baseline routes exactly equal Lane 33 `route`; **21/21** normal-cap routes exactly equal; normal-cap top player skipped 21/21; NaN stake rejected by wrapper 21/21; mismatches `[]` | **Reproduced** |

**Disputed Lane 42 claims: none.** Caveat: the wrapper is explicitly research-only; this
audit verifies its behavior and parity on synthetic inputs, not any live placement
integration. No proposition to deploy it is made.

## 4. Lane 43 audit — reproduced vs disputed

### 4.1 Route reconstruction and fill/fair

Independent reconstruction from Lane 33 saved profiles reproduced **21/21** routed cells
with **0 route mismatches**, max absolute route-metric difference **0.0** versus Lane 43's
saved values (and 0 mismatches versus Lane 33's saved summary rows).

| Claim | Recomputed result | Status |
|---|---|---|
| 11 of 21 routed cells below .60 fill/fair under penalised model | **11/21**; exact cells: `NBA_100x`, `NBA_250x`, `NFL_100x`, `NFL_250x`, `NFL_500x`, `NFL_1000x`, `NHL_100x`, `NHL_250x`, `NHL_500x`, `MLB_500x`, `MLB_1000x` | **Reproduced** |
| 0 of 21 below .60 under independence | **0/21** | **Reproduced** |
| Net-of-fee basis gives 13 below .60 | **13/21** | **Reproduced** |
| 20-leg .405 fill/fair EV and context | EV at .405 = **-0.6229742383** (rounds -0.623); EV at .60 = **-0.4416242383**; breakeven = **1.0748647723** | **Reproduced** |

### 4.2 GB-145 16-leg conflict and joint-floor location

| Claim | Recomputed result | Status |
|---|---|---|
| All 21 Lane 33 routes exceed 16 legs | **21/21**; min **19**, max **35**; per-cell leg counts match Lane 43 saved values | **Reproduced** |
| Lane 31 CLA-304 vetoes all 21 routes for leg cap alone | **21/21** vetoed; **21/21** failed checks exactly `["dabble_leg_cap"]`; cutting to 16 legs passes CLA-304 **21/21**; saved route gate results match | **Reproduced** |
| **Disputed location claim:** joint floors live in CLA-305 booster table, not `evaluate_gb145` | Source inspection: `evaluate_gb145` has no `min_joint_hit`/joint-floor check; `booster_sensitivity` uses `min_joint_hit` and `below_joint_floor`; `marginal_leg_effect` has separate `min_joint_hit` / `joint_hit_below_floor` stop. Behavior: 16-leg ticket with tiny joint **0.01^16 = 1e-32** **passes** CLA-304 (`failed=[]`); 17 legs veto only for `dabble_leg_cap`; `marginal_leg_effect` on tiny add stops with `joint_hit_below_floor`; `booster_sensitivity` at 100x reports `min_joint_hit=0.008`, `effective_cap_boosters=0`, all sensitivity rows `below_joint_floor=True` | **Reproduced** |
| Joint floors × ladder | Lane 31 `LADDERS` min joint hit `{100x: 0.008, 250x: 0.004, 500x: 0.002, 1000x: 0.001}`; × ladder = `{0.8, 1.0, 1.0, 1.0}` matches Lane 43 | **Reproduced** |
| Lane 31 liquidity gate fill/fair behavior | `.599` → **veto** (`fill_fair_below_absolute_floor`); `.600` → **pass**; `.601` → **pass**; `.405` → **veto**; missing `fill_fair` → **pass**. `evaluate_gb145` source has no `fill_fair` check; `liquidity_gate` does. Lane 43 saved probes match | **Reproduced** |
| Lane 33 report omitted fill/fair floor context | Lane 33 `REPORT.md` has no `0.405`; says fill/fair floor is "not modelled" while mentioning fill/fair | **Reproduced** |

**Disputed Lane 43 claims: none.** In particular, Lane 43's correction of the earlier
floor-location statement **reproduces**: the CLA-304 `evaluate_gb145` function has no
joint floor check; joint floors are in the CLA-305 booster table (Lane 31 `LADDERS` /
`booster_sensitivity`), and `marginal_leg_effect` has its own separate 0.001 stop. The
16-leg near-zero-joint probe passes CLA-304. No claim is made about which GB-145
definition should be authoritative; that remains an owner decision (and no go-live
proposal is made here).

**Not re-adjudicated:** Lane 43's within-16 route search table and CLA-305 booster-count
caps were not part of this audit's claim set; `daex247_*` folders were not read.

## 5. Verified vs hypothesized

**Verified on synthetic inputs (deterministic, tested):**

- Lane 42's Lane 33 guard-hole findings reproduce: NaN stake bypass 21/21; lowercase and
  missing side bypass at `check_leg` and route level.
- Lane 42's research-only wrapper rejects all tested malformed stakes, caps, ledgers and
  side/`*PROT` bypasses, and preserves exact valid-route parity on 21/21 baseline and
  21/21 normal-cap cells.
- Lane 43's fill/fair counts (11 penalised, 0 independent, 13 net basis), 20-leg EV
  context, route leg lengths (all >16; 19–35), CLA-304 leg-cap vetoes (21/21), and its
  correction about joint-floor location reproduce independently.
- Lane 31 `liquidity_gate` fill/fair behavior and `evaluate_gb145` absence of fill/fair
  checks reproduce.

**Hypothesized / not validated:**

- All Lane 31/33/42/43 probabilities, quotes, markups, penalties, profiles, fees, caps,
  floors, thresholds, dates and synthetic outcomes are policy assumptions, not measured
  real-world data.
- No real venue behavior, fill quality, profitability, live placement safety, or real
  out-of-sample edge is validated. Nothing here proposes going live.

## 6. Preregistered OOS scoring plan (not executed; research only)

1. **Freeze first:** pin SHA-256 hashes of the audited files, this audit module, both
   rule sets (Lane 42 wrapper strict rules; Lane 43 fill/fair definitions and CLA-304/305
   rules) before collecting any future evaluation data. Any change creates a new version
   scored only on subsequent untouched data.
2. **Window:** keep the `2026-12-28..2027-02-25` holdout untouched. Any future evaluation
   starts no earlier than **2027-02-26** (or the next approved window), in fixed
   chronological blocks (e.g. weekly), each Core 6 sport separately, with no network or
   prohibited database access unless separately approved; no bets are placed.
3. **Frozen replay corpora:**
   - **Guard wrapper:** synthetic/approved adversarial inputs covering NaN/±inf/zero/
     negative/non-numeric/bool stakes, NaN/inf/negative/bad ledgers and caps, side
     casing/missing/null/whitespace with and without exact `*PROT`, plus valid-leg
     controls; run frozen original Lane 33 route and Lane 42 guarded wrapper on the same
     snapshots.
   - **Fill/fair conflict:** reconstruct routes from the frozen Lane 33 profiles and
     record both gross-of-fee (`gross × joint p`) and net-of-fee (`net_return × joint p`)
     fill/fair bases, independent and penalised joint probability; run frozen Lane 31
     CLA-304 `evaluate_gb145` and inspect CLA-305/`marginal_leg_effect` floor behavior.
4. **Primary endpoints (all labeled synthetic/shadow until real data approval):**
   - Guard: malformed-input rejection rate (target **100%**), capped-player leak count
     (target **0**), `*PROT` bypass count (target **0**), valid-route parity exact match
     rate on baseline and normal-cap routes (target **100%**), false-rejection rate on
     valid legs/slips with Wilson 95% intervals.
   - Fill/fair: share of routed cells below .60 on each basis (gross vs net; penalised
     vs independent), median/quantiles of fill/fair, share with missing `fill_fair`,
     route leg-count distribution, CLA-304 veto counts and failed-check reason counts.
   - Floor location audit: run frozen `evaluate_gb145` and booster/marginal endpoints on
     near-zero-joint and normal-joint tickets; record where floors bind; no assumption
     that a location claim is resolved by synthetic data.
5. **Sample sizes and inference:** at least 25 adversarial probes per category per block
   and at least 200 valid legs per sport block for inferential claims (smaller samples
   are exploratory only); report `n`, means/counts, Wilson or bootstrap cluster intervals
   (cluster by slate date), and Bonferroni across six sports where applicable. Freeze
   scoring rules before data collection; no post-hoc threshold tuning.
6. **Decision rules:** adopt/recommend nothing on these synthetic results; any live change
   would require a separate reviewed change and 100% malformed rejection, 0 leaks,
   100% valid parity, and a filled preregistered real-data window. Never place bets,
   never access prohibited databases/port 8787/secrets, and never claim real edge from
   synthetic results.
