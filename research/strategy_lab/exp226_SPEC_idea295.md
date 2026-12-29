# Exp 225 exploratory spec: IDEA-295 drift dose-response (Ideas Bot run 108). PAPER, read-only. Not a formal prereg.
Written 4:05 AM PT Dec 9 2026, hash-locked before the script was run.

Data: research/forward_tracker/log.jsonl + results.jsonl (settled yes/no only). Leg = unique (ticker, side).
Early quote = snapshot with the LARGEST lead >= 8h; late quote = snapshot with the SMALLEST lead in (0, 3h]. Both books bid > 0 and ask-bid <= 6c (same construction as scout #236).
Window: tip date (PT) 2026-12-03..2026-12-08. Primary population: late ask in [0.70, 0.99).
Drift d = late mid - early mid, in cents. Bins: F6 d<=-6; F4 -6<d<=-4; F2 -4<d<=-2; FLAT -2<d<2; S2 2<=d<4; S4 4<=d<6; S6 d>=6. Bin centres for slope: -7,-5,-3,0,3,5,7.
Outcome e = y - a - 0.07 a (1-a) at the late ask a (fee-adjusted return per $1 contract price unit).
Primary test (pre-stated): leg-level OLS slope of e on bin centre. 2000 game-clustered bootstrap resamples (seed 295), plus date-clustered.
PASS (dose-response) needs ALL: slope < 0 with game-clustered 95% CI upper < 0; ordering e(FLAT) <= e(F2) <= e(F4 u F6); chronological halves (Dec 3-5, Dec 6-8) slopes both negative.
Ticket-use bar (separate): faded bin (d<=-4) e > 0 with game CI lower > 0 AND date CI lower > 0. Otherwise shadow only.
Descriptive (no pass/fail): per-bin e at late ask and hit-minus-late-mid; V-295a steamed into the 80s veto (late ask >= .80, d >= +4) e of removed legs vs FLAT; V-295b same bins on NHL points (series KXNHLPTS) only.
Multiple comparisons: counts 3 cells (primary slope, V-295a, V-295b) toward grid m as exploratory external rows; Holm over these 3.
Counterargument stated up front: bins are thin; #236 used the mid not the ask; fades may be injury news; Exp 156/IDEA-214 found 2c fallers ~ flat. Prior ~20%.
