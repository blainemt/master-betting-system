# Lane 81 — Synthetic minutes and role gate for side-first props

**Result: 12 PAPER_PASS / 165 PAPER_REJECT overall (177 synthetic cases). All 54 insecure-role cases and all 12 against-lean cases were rejected. No live placement path exists. Tests: 26 deterministic tests passed.** All metrics are **SYNTHETIC** research output. No real market data, no bets, no databases/recorder/port 8787, and no real out-of-sample edge were used or claimed. Nothing goes live without Blaine's approval.

## Gate implemented

A synthetic side-first prop leg passes only when all of the following hold:
- **Role:** `projected_minutes >= 25`, or starter equivalent with no minutes restriction; `minutes_restriction` false; low blowout-bench risk; injury status not `Out`/`Doubtful`/`Questionable`/`GTD`/`DTD`; not just-traded.
- **Side-first direction:** `OVER` lean -> `YES` on an alt line lower than the main line; `UNDER` lean -> `NO` on an alt line higher than the main line. Against-lean alts reject even with high probability.
- **Model probability:** `model_p` present, `>= 0.85`, and `>= ask`.
- **Protection:** every `YES` player prop ticker ends with the exact tag `*PROT`.
- **Stakes:** positive finite numeric dollars only.
- **Scope/date:** core 6 only (**NBA, NFL, NHL, NCAAB, NCAAF, MLB**); `SOCCER`, `TENNIS`, `UFC` rejected; synthetic dates through **2026-12-26** allowed; dates on or after **2026-12-27** (including **2026-12-28..2027-02-25** holdout) rejected.

## Counts (synthetic)

| Scope / sport | Total | PAPER_PASS | PAPER_REJECT |
|---|---:|---:|---:|
| **Overall** | **177** | **12** | **165** |
| NBA | 29 | 2 | 27 |
| NFL | 29 | 2 | 27 |
| NHL | 29 | 2 | 27 |
| NCAAB | 29 | 2 | 27 |
| NCAAF | 29 | 2 | 27 |
| MLB | 29 | 2 | 27 |
| SOCCER (rejected submission) | 1 | 0 | 1 |
| TENNIS (rejected submission) | 1 | 0 | 1 |
| UFC (rejected submission) | 1 | 0 | 1 |

Each core sport includes two passing controls: an OVER/YES lower-line secure-minutes case anchored at the 2026-12-26 boundary with `model_p = ask = 0.85`, and an UNDER/NO higher-line starter-equivalent low-minutes case without restriction. Every core sport also includes 27 deterministic rejects covering short minutes, minutes restriction, blowout-bench risk, all five injury statuses, just-traded, both against-lean directions, missing/low model probability, invalid `*PROT` tags, invalid stakes, cutoff/holdout dates, and non-synthetic labels.

**Insecure-role cases:** 54 across the six sports, **all rejected**. **Against-lean cases:** 12 across the six sports, **all rejected**.

## Live placement confirmation

`placement_capability()` returns `placement_mode = PAPER_ONLY`, `live_placement_path_exists = False`, and `paper_only_validation = True`; `LIVE_PATH` is `False`. Every row is labeled `PAPER_ONLY`, and the script contains no network, brokerage, order-submission, or live execution path.

## Verified behavior vs. hypothesis

Verified on the synthetic grid: the minutes/role gate, injury and just-traded exclusions, exact `*PROT` enforcement, side-first direction checks, model-probability floors, stake validation, sport/date guards, and absence of any live placement path. **Hypothesis only, not proven here:** whether these gates would produce near-perfect alt-line accuracy or 75%+ main-line accuracy on real data. That requires a separately authorized, preregistered out-of-sample paper test; no real edge is claimed.

## Tests

`test_side_first_role_gate.py` contains **26 deterministic tests**, all passing (`python3 -B -m unittest discover -s outputs/lane81 -p 'test_*.py' -v`, 26 tests OK). Coverage includes secure minutes, starter equivalence with/without restriction, short/invalid minutes, blowout risk, every injury status, just-traded, both side-first directions and against-lean cases, model probability missing/floor/ask/invalid, exact `*PROT`, all invalid stake classes, sport/date/holdout gates, generated counts, rejection of all insecure-role and against-lean cases, no live placement path, summary consistency, and deterministic rebuild.
