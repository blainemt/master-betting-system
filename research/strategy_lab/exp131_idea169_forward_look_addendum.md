# Exp 131 forward-look addendum (IDEA-169 / Exp 134) — described sub-analysis only

**This file does not replace or edit** `exp131_nhl_points_yes_forward.py`, `exp131_nhl_points_yes_forward_spec.md`, or `exp131_nhl_points_yes_offsets_frozen.json`. Those remain frozen (SHA-256 in `exp131_nhl_points_yes_SHA256.txt`). The Exp 131 FLAG rule is unchanged.

## What is added

When the frozen Dec 2–9 look is scored once, on or after Dec 10 2026 06:00 PT, also *print* the following pre-specified splits on the same primary population (every quoted KXNHLPTS YES leg with ask in [0.50, 0.94], last snapshot at least 15 minutes before puck drop). They are a described sub-analysis of that one look, not a second look and not a new flag.

Restrict the splits below to the **0.50–0.65 ask band** (the cell that held the Nov 6–27 shortfall: n=769, mean r −0.0731). Nothing from Dec 2–9 is used to retune the tier rule.

Use the **Exp 134 registered tier definition** (`exp134_idea169_nhl_pts_depth_no.py` / results JSON):

1. **Rung:** 1+ (threshold 1) vs 2+ (threshold ≥ 2). In-sample primary band is 762 vs 7; 2+ may remain uninformative.
2. **Player tier, no lookahead:** cached official NHL boxscores only (`data/raw/nhl_box`); gameDate strictly before the scored game day. Match players by ticker team + sweater number. Among skaters with **≥ 3 prior games**, rank by prior mean TOI within team: **top** = forwards ranks 1–6 or defense ranks 1–4; **depth** = everyone else with enough prior games. Players with <3 prior games are a separate low-sample cell, not folded into depth. PP1 is not scored (basic boxes have no PP TOI).
3. **NO-side r at 1-bid** on the same YES legs, where a NO quote exists: YES bid := 1 − NO ask; r_NO = (1−y) − no_ask − 0.07·no_ask·(1−no_ask). Print mean r_NO and a game-clustered 95% CI (seed 134 or 169 / B=2000, or the main look's seed/cluster). Legs with no NO quote are dropped and counted.

Print IDEA-56 (`date_min`, `date_max`, `n_days`, `n_games`) on each cell. The Dec 2–9 window is always **TOO SHORT**.

These prints do not change FLAG / LEANS-NEGATIVE-NOT-FLAGGED / NO FLAG, which still use the frozen whole primary-set rule only.

## In-sample finding (do not use to change the flag)

Official Exp 134 (commit e2b50e0de): the .50–.65 shortfall sits on **top** skaters' 1+ rung (n=704, 84% of the shortfall), not on depth (n=43, CI touches 0). NO-side r at 1-bid is +0.0135 [−0.0269, +0.0530], consistent with fair. That result is exploratory, on the exposed Nov 6–27 sample, and is not a reason to peek or retune the Dec 2–9 look.
