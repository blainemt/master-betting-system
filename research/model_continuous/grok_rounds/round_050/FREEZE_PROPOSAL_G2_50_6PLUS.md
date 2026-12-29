# Frozen-rule proposal (NOT frozen, NOT scored): 2-game 50x tier-1-first on 6+ game slates
Proposed Dec 16 2026 ~4:30 AM PT in round 050. Paper only. Nothing here has been scored on Dec 15 or later.
Status: proposal only. It becomes a freeze only if Blaine or the parent decides to adopt it. No live ticket change.

## Rule
- Slate: NHL dates with 6 or more eligible games.
- Games: 2 games drawn from the slate's eligible games.
- Legs: NHL points/assists NO legs from the eligible pool, tier 1 first (random order within tier), then tier 2. Up to 30 build attempts.
- Price: payout after the ANCH10 markup (2.65 anchored at the 4 real NHL prop fills; legs +0.0081; max legs/game +0.0281). Adverse check: ANCH10H (max legs/game +0.0378).
- Band: payout after markup in 40–64x (the 50x band). Stake $1 per ticket.
- Score: R_adj = hits / Σ(1/payout), with a date bootstrap CI.

## Pass bar (all required)
1. R_adj CI lower bound > 1 under ANCH10 and ANCH10H.
2. Without the top 2 dates, R_adj > 1 (pass 158).
3. Top date ≤ 50% of hits.
4. At least 10 eligible held-out slates (Blindspots pass 158 suggestion) and at least 3 hit dates.
5. Scored once, with no changes after the first look.

## Data needed
Placement-time asks for the NHL points/assists legs on each held-out slate, plus settled results, stored outside the protected databases.
As of Dec 16 4:20 AM PT: no full slate-wide placement-ask capture for Dec 15+ NHL props was found outside the protected databases. The quote-time log has no NHL prop rows after the Dec 13 slate. Partial Dec 15 NHL prop quotes exist only for legs that appeared on tracked combo tickets (live_tracker/ot736f_study/recon_legs.json: 46 legs, 7 games). That is not enough for this rule.

## In-sample reference (exposed)
Round 050, second half Nov 19 – Dec 14: R_adj 2.60 [1.03, 4.37] ANCH10, 2.55 [0.81, 4.51] ANCH10H; without top 2 dates 1.53 / 1.34; first half 0.31. INCONCLUSIVE.
