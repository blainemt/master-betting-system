# REPORT — altcoef_fwd_dec9 (A1-A4), status as of Thu 2026-12-10 ~12:35 PM PT

Executed the Dec 9 3:15 PM PT redirect in `lanes/alt_line_coeffs/MISSION.md` (the lane stopped at round 159 and never ran it). Paper only. Grok-run (Codex unavailable until Dec 15).
Preregs committed first (`c7916e662`), before any outcome value was read. Scorer: `score_altcoef_fwd.py`; tests: `test_score_altcoef_fwd.py` (19 pass).

**Leakage caveat:** Dec 9 outcomes were already settled when the preregs were written, so Dec 9 is forward in time but not preregistered in advance. The clean test is legs tipping at or after 2026-12-10 14:00 PT. Dec 9 / Dec 10-pre-cutoff are reported separately as descriptive "retro" and never gated.

## Verdict per factor (no look taken yet; nothing scored, no outcome read)
| factor | sports computable as-of | sample today | verdict |
|---|---|---|---|
| A1 coaching | none (no timestamped coach / rotation source, no frozen candidate) | 0 | NEEDS_FORWARD_DATA (not computable; needs a new prereg addendum with a source) |
| A2 back-to-back fatigue | NBA (nba_b2b term, matchup_feed schedule), NHL (nhl_b2b_side term, NHL schedule); NCAAB not (no frozen coefficient) | Dec 10 prospective legs unsettled (NBA 1,718 legs / 13 games, NHL 229 legs / 11 games computable); NHL Dec 9 retro 60 legs (2 YES, 58 NO) | NEEDS_FORWARD_DATA (0 settled prospective legs; gate = 150 legs, 30 games, 3 PT dates) |
| A3 hot streak f_ewm3 | NBA only (needs projection file + >=3 prior box scores; 4 legs dropped for <3 games); NHL / NCAAB not | NBA Dec 10: 1,714 legs computable, unsettled | NEEDS_FORWARD_DATA (0 settled) |
| A4 matchup | none (no as-of opponent-allowance source, no frozen candidate; `opp_b2b` is inside A2) | 0 | NEEDS_FORWARD_DATA (not computable) |

Dec 9 had no NBA slate. NCAAB (the bulk of the settled Dec 9 legs) cannot be scored for any factor: no frozen candidate exists, and fitting one now would be a new model.
The NHL YES side is nearly empty (8 prospective legs); its side test will be INSUFFICIENT_SIDE unless it grows.

## What the first look will show, and its limits
The candidate is the already-frozen Matchup Engineer term (`data/iteration/matchup_terms_v1.json`, sha-pinned, fitted Nov 15-Dec 7 on Dabble picks), applied to the tracker's `model_p`. It also recalibrates (shrinks) high-p legs, so candidate-vs-ask mostly measures that shrinkage; the verdict therefore also requires the isolating comparison to `p_iso` (same recalibration, factor neutral). Games dominate: hundreds of legs share one game, hence the 30-game gate.

## Next steps (routine)
Each 3-hour check: `python3 research/codex_manager/altcoef_fwd_dec9/score_altcoef_fwd.py --status` (counts only). When A2 or A3 prints GATE_MET (expected about Dec 12-14 once NBA/NHL Dec 10-12 settle):
1. `--register A2` (or A3), then `git add` + `git commit --only` the new `look_ledger/altcoef_fwd_dec9_<F>.jsonl` and `.manifest.json`.
2. `--score A2` (it refuses unless prereg + ledger are committed), write the verdict here, commit `RESULT_<F>.json` and this REPORT.
One look per factor; do not rescore. After both are scored recompute Holm once across the scored tests.

## A2 look 1 of 1 — SCORED Dec 15 2026 9:16 PM PT (Codex Manager, Grok-run)
Registered 9:16:37 PM PT (commit 8fdbb4967; manifest sha256 e202c3cf…, 4,479 legs / 59 games, tips through Dec 14 PT, no outcome values read at registration), then scored once (RESULT_A2.json). Candidate = frozen matchup_terms_v1 b2b term on tracker model_p; compare vs ask and vs p_iso (same recalibration, factor neutral).

| side | segment | legs / games | hit | mean ask | hit − ask [95% CI] | ROI/$ | Δ vs p_iso (LL) | Holm p (8) | verdict |
|---|---|---|---|---|---|---|---|---|---|
| YES | prospective Dec 10+ | 1,380 / 41 | 81.0% | 82.1% | −1.1pp [−3.2, +1.2] | −2.5% | +0.0001 | 0.41 | INCONCLUSIVE |
| NO | prospective Dec 10+ | 3,040 / 56 | 81.3% | 83.7% | −2.4pp [−4.0, −0.7] | −3.9% | +0.0001 | 0.16 | FAIL |
| YES / NO | retro Dec 9–10 pre-cutoff | 2 / 57 legs | — | — | — | — | — | — | DESCRIPTIVE only |

**Verdict: A2 back-to-back fatigue does not earn a place in the model.** The fatigue term changes almost nothing versus the factor-neutral recalibration (Δ ≈ 0.0001), and the legs it touches hit below their asks on both sides. No ticket or model change. One look taken; do not rescore. Holm across scored tests is recomputed once after A3 is scored.
Caveat: the box was restored from backup about 8:27 PM PT Dec 15; repo history and dangling commits show no earlier A2 registration, so this is treated as the only look.


## A3 look 1 of 1 — SCORED Dec 17 2026 3:17 AM PT (Codex Manager, Grok-run)
Registered 3:16:32 AM PT (commit after prereg c7916e662; manifest sha256 6232f340…, 5,424 legs / 41 games, NBA only, tips through Dec 16 PT, no outcome values read at registration), then scored once (RESULT_A3.json). Candidate = frozen hot_streak_ewm3 term on tracker model_p; compared vs ask and vs p_iso (same recalibration, factor neutral).

| side | segment | legs / games | hit | mean ask | hit − ask [95% CI] | ROI/$ | Δ vs p_iso (LL) | Holm p (8) | verdict |
|---|---|---|---|---|---|---|---|---|---|
| YES | prospective Dec 10+ | 1,935 / 41 | 81.7% | 82.0% | −0.3pp [−2.1, +1.6] | −1.5% | −0.0007 (CI crosses 0) | 0.004 | FAIL |
| NO | prospective Dec 10+ | 3,489 / 41 | 82.3% | 84.2% | −1.9pp [−3.4, −0.3] | −3.2% | −0.0008 (CI crosses 0) | 0.004 | FAIL |

The small Holm p is in the wrong direction: candidate log loss is WORSE than the ask (Δ LL vs ask +0.046 YES, +0.038 NO, CIs above 0), so the PASS rule (LL-vs-ask CI upper < 0 and LL-vs-p_iso CI upper < 0) fails on both sides.

**Verdict: A3 hot-streak does not earn a place in the model.** The hot-streak term adds nothing measurable beyond the factor-neutral recalibration, and the touched legs hit below their asks (clearly on NO). No ticket or model change. One look taken; do not rescore.

**Holm across scored tests (recomputed once, A2 + A3, family 8):** no test passes. A2 YES INCONCLUSIVE, A2 NO FAIL, A3 YES FAIL, A3 NO FAIL. A1 coaching and A4 matchup stay NEEDS_FORWARD_DATA (no frozen candidate). The Dec 9 alt-line coefficient forward program is closed for A2/A3.

