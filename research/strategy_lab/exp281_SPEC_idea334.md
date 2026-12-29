# Exp 281 (IDEA-334 off-curve rungs) SPEC — hash-locked 10:01 PM PT Dec 9 2026, before any outcome is read
Claimed 281 via claim_exp.py (owner routine-2026-12-09-2200). PAPER ONLY. Recorder research/ncaab/capture/quotes.jsonl read-only; settlement = settle_status caches (load_known) + exp265 results + Kalshi public GET via settle_status.settle_status (retries per that module). row_type == "leg_grades" rows never used. Sides lower-case. YES and NO of a rung are never pooled. Unsettled legs (result not yes/no) are counted as unsettled, never void.
## Universe and ladder
Series KXNCAAMBSPREAD and KXNCAAMBTOTAL. Per event and series: the latest recorder run with 0 < lead <= 3h before tip with >= 3 valid quotes (0 < yb < ya < 1) — exactly exp278_veto.extract(). In-sample = tip dates (PT) 2026-12-01..2026-12-09 (9 dates, TOO SHORT, IN-SAMPLE). Nov 28-29: none (recorder starts Dec 1).
## LOO fit
For each rung r: take the OTHER rungs of the same ladder in the same run, mids (yb+ya)/2 restricted to 0.02 <= mid <= 0.98. Require >= 5 such other rungs (and >= 2 distinct strikes); else rung excluded (counted). Fit by least squares on mids (scipy least_squares, same starts/bounds as Exp 251 / Exp 267):
- spread: P(team wins by over x) = C((sgn*loc - x)/sc), sgn = +1 for team A (alphabetically first team code on the ladder), -1 otherwise; starts loc in (-30,-15,0,15,30), sc 11; bounds loc [-80,80], sc [3,40]. Rung team must be one of the fitted teams.
- total: P(total over x) = C((T - x)/sc); starts T in (median-10, median, median+10), sc 16; bounds T [60,260], sc [3,40].
- C = standard normal CDF (fit "normal") or Student-t df 5 CDF (fit "t5"). Same ladder, two fits, reported separately.
P_side = P (yes) or 1 - P (no). Leg prices: yes ask = ya, bid = yb; no ask = 1 - yb, bid = 1 - ya. Leg kept iff 0 < bid < ask < 1 and 0.03 < mid < 0.97.
residual = ask - P_side (in cents). Bins: B1 residual <= -4c; B2 -4c < r <= -2c; B3 -2c < r <= 0; B4 r > 0. "<= -2c" = B1 union B2.
## Outcome
y = 1 iff the rung settles to the leg side. e = y - ask - 0.07*ask*(1-ask) (Kalshi fee as in exp278 / X.e_leg). Per cell: n legs, n games, dates, hit, mean ask, mean residual, mean e (cents) with 95% game-clustered bootstrap CI (X.boot_mean, 2000 draws, seed 20261209 as the module uses).
## Cells (m)
In-sample: market (spread,total) x side (yes,no) x fit (normal,t5) x bins B1-B4 = 32; plus the "<= -2c" union per market x side x fit = 8; plus V-334c (cheap, in-sample only): residual >= +4c per market x side x fit = 8. Total in-sample cells m = 48.
## Forward ledger
exp281_idea334.py freeze: events with tip date >= 2026-12-10 (PT) whose tip has passed (finished or in progress after tip; the frozen run is pre-tip by construction, lead > 0), per event the latest pre-tip SPREAD and TOTAL runs (quotes) written once per event to exp281_forward/frozen.jsonl with frozen_at. score: recomputes LOO fits from frozen quotes, settles, writes exp281_forward/score_log.jsonl.
PRIMARY decision cells (4): fit normal, bin "<= -2c", per market x side (spread yes, spread no, total yes, total no). t5 reported beside, decides nothing. Gate per decision cell: >= 14 tip dates AND >= 150 settled legs in that cell; one look per cell when first met -> exp281_forward/LOOK_<market>_<side>.json written once. KEEP iff game-CI lower > 0; KILL iff point <= 0; else INCONCLUSIVE. Forward looks add 4 to m (+4 t5 descriptive, not decisions).
## Overlap
Scout #256 (CBB ladder neighbor residual: mid minus logit interpolation of the two neighbor rungs, rich side, hit-mid) is related; difference stated in results (LOO global fit vs local two-neighbor interpolation; ask not mid; e after fee; cheap side as the signal; YES/NO split).
