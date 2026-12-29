# CoS-024 eval set: selection rule (written and hash-locked BEFORE the set is built)
Paper only. Source: settled real tickets, graded via the final regrade rows (exp197_lib.load(); 61 tickets, 1,501 ticket-legs, 904 unique (ticker, side) legs, leg dates Dec 1-4). Unit = one unique leg (ticker + ':' + side); a leg on several tickets is one case.

## Pool
Unique legs that have a forward-tracker last-pre-tip row (research/forward_tracker; the Dec 8 10:02 AM graded set, built by exp202_tilt.build). Tracker rows exist for legs dated Dec 2 (58), Dec 3 (389) and Dec 4 (96): 543 legs. Legs dated Dec 1 and most of Dec 2 have no tracker row, and their receipts carry no spread, so spread and gap8 cannot be read; they are EXCLUDED. (Checked: no other source has spread for them.)
Fields, all from that tracker row (the leg's last pre-tip snapshot): ask, cal_p, model_p, spread = ask - bid, gap8 = (model_p - ask >= .08). sport from the ticker (nba / nhl / ncaab); family = the ticker's series (KXNBA..., KXNHL..., KXNCAAMB...). ticket_id = the alphabetically first ticket tag among the graded tickets that carry the leg; n_tickets_carrying is recorded.
Outcome (real result of the leg's side) is written ONLY to outcomes.json (separate file).

## Composition: 20 cases = 6 forced + 14 drawn
FORCED (6, all misses, the Dec 3 shared legs named by the Assistant Coach): McDavid PTS 3+ NO, O'Reilly PTS 2+ NO, Cissoko PTS 5+ YES, P. Williams REB 2+ YES, Okoro REB 2+ YES, K. George AST 4+ YES.
DRAWN (14) by numpy default_rng(20261208), from the pool minus the 6 forced legs, in this fixed stratum order, sampling without replacement inside each stratum from the stratum's legs sorted by leg key:
  1. nba, miss: 2      2. nhl, miss: 1      3. ncaab, miss: 1      (3 further misses; total misses 9 of 20 = 45% >= 1/3)
  4. nba, hit: 4       5. nhl, hit: 4       6. ncaab, hit: 3      (11 hits)
If a stratum has fewer legs than its quota the shortfall is filled from the same outcome in the next sport in the order nba, nhl, ncaab (documented in the README if it happens).
case_id = E01..E20 in the order: the 6 forced legs (order above), then the drawn legs in stratum order, then within stratum in draw order.

## Files
cases.json (features only, no outcome), outcomes.json (case_id -> "hit" | "miss"), SELECTION_SPEC.md, build_eval_set.py, grade.py, README.md, baselines/*.json, baseline_scores.json, EVAL_SET_SHA256.txt (sha256 of cases.json, outcomes.json, SELECTION_SPEC.md, build_eval_set.py, grade.py, README.md).
