# Exp 212 — IDEA-282 forward arm: NBA floor-leg shortfall (Strategy Lab; paper only)
Written and hash-locked before the ledger ran. Post-hoc lead being tested: Exp 210 V-270a NBA floor legs hit - ask -4.38pp [-7.24, -0.96] (n 123, 3 games, Dec 3 only).

## Population (forward only: leg date >= 2026-12-05; discovery days Dec 3-4 excluded)
- Primary arm = forward tracker: NBA legs, last pre-tip snapshot per (ticker, side), tracker `floor` == '80' (cal_p >= .80), leg date from ticker (26DECdd) >= 2026-12-05, graded finalized in forward_tracker/results.jsonl (y = 1 if result == side).
  Dec 2 seed rows (src import*) excluded.
- Secondary arm = real tickets: unique (ticker, side) legs on floor-tier tickets (model_floor not null) via exp197_lib.load() (graded_complete final regrades), sport nba, legdate >= 2026-12-05.
- Arms are reported separately; no pooling (different selection).

## Statistic
e = y - ask - fee, fee = logged per-leg fee (0.07*p*(1-p) unrounded). Game-clustered bootstrap B=2000 seed 20261208, 90% CI.
V-282a: same statistic for NBA YES and NBA NO separately (reported, not gated separately).

## Pass gate (one look)
mean e <= -3pp AND CI upper < 0 AND >= 200 legs AND >= 7 leg dates AND >= 40 games, on the primary (tracker) arm.
If met: NBA legs need cal >= .85 or leave the ladder (recommendation only; no live change). If trigger is reached and the gate fails: close the lead.
Look trigger: 200+ legs, 7+ dates, 40+ games. The ledger writes exp212_LOOK_282.json once and refuses a second look.
IDEA-56 fields reported on every state row.
