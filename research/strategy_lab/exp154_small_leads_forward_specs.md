# Exp 154 — MINIMAL forward specs for leads that had no frozen spec (SMALL_LEADS_2026-12-03.md)
Frozen Dec 2 2026 ~11:25 PM PT by Strategy Lab. Exploratory, paper only, not the formal prereg registry. No RFQ, no order, no live change. Do not edit; a change is a new file with a new SHA-256.
Every spec: window = event date >= 2026-12-03 PT, ONE look, n_days < 14 is IDEA-56 TOO SHORT and no verdict, Nov 28-29 never used, game-clustered bootstrap B = 10000.
Scorers marked "not yet written" are specified here and must be written (and hashed) BEFORE the first look; they may not be tuned after seeing Dec 3+ results.

## F1 — 2-cent price-rise skip (cost cut). Reference implementation: the angle-3 block of exp147_struct_analyze.py
Population: NBA/NHL prop sides, own-side ask in [.85, .99] at the S-2h snapshot (exp43 method), event date >= 2026-12-03. rise = S-2h ask minus the last candle ask <= S-4h; ROSE = rise >= +0.02.
Statistic: diff = mean r(ROSE) - mean r(FLAT, |rise| < .02), r = (y - a - .07 a (1-a)) x 100. SUCCESS: diff CI upper < 0 over the window AND in both halves AND >= 700 ROSE legs. Prior (Exp 147, Nov 6-27, 21 d, 248 games): ROSE n 1,419 r -5.05c vs FLAT n 19,561 -1.68c, diff -3.37c [-5.26, -1.62].
Earliest look: the first morning after 14 settled event days (Dec 17 2026 6:00 AM PT if every day has games). Needs exp43-style S-5h..S-2h hourly candles + settlements for Dec 3+ (public GETs; Exp 56 grader / exp43 fetch). Scorer: not yet written (20-line date filter of the angle-3 block). Real-ticket tagging: exp154_exp151_addendum.py (frozen with the SHA list). Counted in m: 3.

## F2 — NBA late-lead scalp (IDEA-128, standalone single leg, NOT a parlay leg). Reference: exp40_scout86_tail.py
Population: NBA games, first crossing of mid >= .97 after S+5 min, spread <= 5c; buy the leader at the NEXT valid minute's ask (1-min candles, public GETs after the games finalize).
Statistic: losses / crossings; fee-adjusted cents per $1. SUCCESS: >= 150 new crossings over >= 14 days with exact 95% upper loss-rate bound < the break-even loss rate at the mean ask (about 2.0% at ask .979 incl. fee; recompute at the look).
Prior: 0 losses in 196 (Oct 20-Nov 27, 37 days), upper bound 1.86%; holdout Nov 15-27 0/61 (12 days, upper 5.9%, TOO SHORT). Crossing rate ~5.3 per day, so 150 crossings is about 28 days: earliest look about Dec 31 2026 (estimate from 196 / 37 days). Not placeable pregame, depth unknown, 44 of 240 crossings had no valid next-minute quote. Scorer: not yet written (re-run of the Exp 102 / exp40 recompute on Dec 3+ games).

## F3 — NFL receptions NO ask < .70, model-free public-candle version (the grid cell is model-covered k_legs, which has no NFL forward)
Population: Kalshi NFL player-receptions props (family player_receptions in k_legs; the series ticker is to be read from k_legs, not assumed), NO side, own-side ask < .70 at S-2h (exp44 horizon method, public candles). Window: games >= Dec 3 2026.
Statistic: r per leg, game-clustered. SUCCESS: both halves (by game date) r > 0, CI lower > 0 over the window, >= 40 games AND >= 150 legs. NFL has about 3 game days per week, so n_days >= 14 is roughly 5 NFL weeks (about Jan 4-5 2027, estimate, not from a schedule file): until then the label is TOO SHORT and no verdict.
Prior (Exp 140 U2a, Nov 6-29 NFL, 14 games, 7 days): n 308, hit .5649 vs ask .4061, r +14.41c; late +15.10 [+4.89, +24.3] (214 legs, 10 games, 6 days); barred Nov 28-29 -4.87 (57 legs). Scorer: not yet written. Counted in m: 2.

## F4 — leg-factor ~1.00 mid-ask tight-spread cells (IDEA-127), cost-structure only
Population: NBA+NHL props, own-side ask .35-.50 and .65-.80, spread <= .02, S-2h, events >= Dec 3. Statistic: h = sum(y)/sum(ask) ex-fee, game-clustered. SUCCESS (for the ticket arithmetic only, never for single legs): h lower bound >= .995 in both halves at >= 14 days. After the one combo fee EV stays < 1 at any size; this only tells whether the cheap shape's haircut is ~0.
Prior: .65-.80 tight h .999 [.987, 1.010], .35-.50 tight .995 [.975, 1.015] (Nov 6-27, 21 d, 311 games). Nov 30 .65-.80 1.052 [1.002, 1.098] is ONE day. Earliest look Dec 17 6:00 AM PT. Scorer: not yet written. Counted in m: 4.

## F5 — IDEA-210 cheap-anchor leg cell (leg level)
Population: k_legs-style model-covered NBA/NHL NO legs, ask .50-.65, calibrated p >= ask + .05 (needs the model pipeline to keep producing graded legs; none since Nov 29 as of Dec 2). Statistic: h = sum(y)/sum(ask). SUCCESS: h lower bound > 1.0 in both halves at >= 14 days. Prior (Exp 154): n 1,337, 211 games, 17 days, h .9946 [.9342, 1.0531]; mean cal .669 vs hit .566 vs ask .567, i.e. the +10-point calibrated gap is not real. Earliest look when 14 graded model days exist after Dec 3.

## Existing frozen specs used by SMALL_LEADS (not restated)
exp143_idea177_spread_gate_forward_spec.md (cc3cde93920aa4a1f5468480a17dba5ae0080801718d5c3fada3ddf7d1f698e1; script 5b13a07c...; look after >= 14 settled nights from Dec 3).
exp149_watch_spec_nba_1q_total_no.json (f158aefae17e3530ad962069bd63fcf249e6cfea9a6a7eae7bef88083cdef069; one look when n_days >= 14 and n >= 150).
exp153_idea185_forward_spec.md (befbacc8498ad1cdc34ab471a40c6e17dee596d2b802169ba75f6b08fc159103; look on or after Dec 17 6:00 AM PT).
PREREG_IDEA97_CBB_FAV_FILLER.md (open prereg; first look when forward CBB n_days >= 14 AND n_games >= 300, TOO SHORT if not by 2027-02-15).
