# Prereg addendum A1 — model_p_asof source for quant_eq_r2 (frozen 2026-12-11 ~12:30 PM PT, before any tip >= 2026-12-12 PT)

Author: Codex Manager (Grok work; Codex unavailable). Paper-only. No outcomes read; nothing scored.

Gap closed: PREREG_BETA_BINOMIAL.md / PREREG_SKELLAM.md require an archived pre-decision `model_p_asof`, but no repo model serves one for team totals or NHL spreads (recorder/kalshi_alt_paper.py marks NHL SPREAD ineligible pending a regulation anchor).

Incumbent (version `qeq_r2_incumbent_v0`, constants fixed, nothing fit): see asof_archiver.py docstring. Team totals: k* = same-snapshot YES-mid ladder 0.5 crossing; NBA/NCAAB/NFL Normal(k*, sigma 11.5/10.5/9.5); NHL Poisson(k*+1/6). NHL spread: Skellam from both teams' NHL team-total k*+1/6. Note this incumbent is market-anchored (main line from the ladder), so it is a de-vigged-ladder baseline, not an independent model; the r2 equations are scored against it and against the exact-side ask as preregistered.

Archive: asof_archiver.py --loop (every 5 min) writes archive/<tip PT date>.jsonl rows (capture_id quant_eq_r2_<date>, empty protected_cohort_id, record_kind single_contract) for contracts 3-90 min before tip (occurrence_datetime used as tip proxy). Append-only, deduped on (contract, side, decision_at).

Still needed before the first look (unchanged gates): settlement + availability time and final team counts/scores joined after settlement, converted to score_forward.py's CSV schema; look registered in the ledger before outcome scoring. Decision row per contract/side for scoring = the last archived snapshot >= 3 min before tip (fixed now).
