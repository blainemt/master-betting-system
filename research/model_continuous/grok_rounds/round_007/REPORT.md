# Grok round 007 REPORT — does a broad Kalshi YES premium show up in NBA player props? (falsification of r006)

Written 2026-12-10 ~5:45 PM PT by Grok. Paper only. PREREG.md + run_r007.py committed before running (fd532ef6c; pre-run indentation-typo fix 0325370d7, no logic change). Numbers: results.json, run.log.
Held-out r001 check: NOT scoreable (Dec 10 tips run 1–7 PM+ PT; Dec 10 not finalized; last finalized date Dec 9). r003 CBB-overs held-out Dec 10–16: not scoreable. score_day: daily/2026-12-09 exists; no newer settled date. Codex out until Dec 15 9:53 PM PT.
Cohort lead check (tip − logged_at), NBA props pooled: min 0.28 h, median 0.82 h, 90th pct 4.75 h, max 18.8 h; 292 legs over 3 h excluded → primary 1,778 legs / 20 games / 6 dates (593 YES, 1,185 NO). The tracker has no NBA legs on Dec 9, so there are 6 dates, not 7.

## Counterarguments first
1. Only 20 games and 6 dates. Legs within a game are heavily correlated, so the effective sample is small, and the CIs (about ±3.5pp pooled, ±6–9pp per market) cannot rule out a 2pp premium.
2. NBA prop YES legs are low-threshold overs and NO legs are high-threshold unders. That selection differs from CBB totals and spreads, so a null here does not prove the absence of a YES premium in other families.
3. The prereg's "≥5 of 7 LODO" rule had to run on 6 dates. It is moot because the point estimate already meets SURVIVES.
4. Rebounds lean the *opposite* way: NO ran 3.2pp below ask, D +3.9pp, date-CI [+1.9, +6.3] but game-CI [−0.6, +8.4]. After Holm across the 4 markets nothing is significant (min p_boot 0.082 → adj 0.33). This is look 1 of the split; it is descriptive only.

## Results (EXPOSED, last pre-tip, ask .75–.97, spread ≤ .05, lead ≤ 3 h)
| family | n (YES/NO) | YES hit − ask | NO hit − ask | D = YES − NO | game-CI | date-CI | LODO D < 0 | D vs mid |
|---|---|---|---|---|---|---|---|---|
| NBA props POOLED (decisive) | 1,778 (593/1,185) | +0.9pp [−1.7, +3.6] | −0.4pp [−2.4, +1.4] | **+1.3pp** | [−2.2, +4.8] | [−3.6, +4.9] | 1 of 6 | +1.3pp [−2.2, +4.8] |
| assists | 337 (110/227) | −1.5pp | −2.0pp | +0.4pp | [−8.8, +9.2] | [−10.9, +8.0] | 3 of 6 | +0.4pp |
| points | 459 (149/310) | +2.6pp | +0.5pp | +2.1pp | [−4.3, +9.1] | [−7.5, +10.0] | 1 of 6 | +2.0pp |
| rebounds | 508 (210/298) | +0.6pp | −3.2pp [−6.2, −0.0] | +3.9pp | [−0.6, +8.4] | [+1.9, +6.3] | 0 of 6 | +3.8pp |
| threes | 474 (124/350) | +1.6pp | +2.2pp | −0.6pp | [−8.5, +6.5] | [−8.1, +4.2] | 4 of 6 | −0.7pp |
Stale (>3 h) pooled D: +7.1pp (292 legs, context only).

## Decision (preregistered)
Pooled D point = +1.3pp ≥ −1.0pp → **SURVIVES**. Round 006's claim holds on an independent sport/market family. NBA prop YES legs landed slightly *above* ask and NO slightly below, so at equal ask a YES leg is not worse than a NO leg on Kalshi NBA props. Taken with r006 (CBB spreads D +1.4pp), there is no sign of a venue-wide YES-taker premium. The r003 CBB-overs shortfall stays best explained as totals-specific/under-week (r005), and round 003's frozen Dec 10–16 held-out is still the only gate. No new held-out freeze (not FALSIFIED).

## Counts
Exposed: 1,778 NBA prop legs (decisive), split into 337/459/508/474 by market. Held-out OOS: 0. Promotions: 0. Looks: YES-vs-NO split on Dec 3–8 NBA props, look 1.

## Ticket-building implication
None. Do not tilt NBA prop legs toward YES or NO by side. The rebounds-NO lean is a 1-look exposed descriptive with a game-CI crossing 0 after Holm; it is not a rule.

VERDICT_SUMMARY: SURVIVES (EXPOSED) — no broad Kalshi YES premium: NBA player-prop YES vs NO at equal ask D +1.3pp [−2.2, +4.8] game-CI (1,778 legs/20 games/6 dates, YES +0.9pp, NO −0.4pp vs ask, 1/6 LODO D < 0; per-market none significant after Holm, rebounds leans NO-rich +3.9pp), so r006's claim stands and r003's CBB-overs shortfall remains totals-specific pending its Dec 10–16 held-out; no ticket change; 0 OOS, 0 promotions; confidence: moderate (only 20 games; can't exclude a ~2pp effect)
