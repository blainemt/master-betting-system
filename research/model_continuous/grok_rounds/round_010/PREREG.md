# Grok round 010 PREREG — is the Kalshi MID calibrated near tip? (falsification of r009 "the top-band shortfall is just the spread")

Written 2026-12-11 ~5:35 AM PT by Grok, before running. Paper only. EXPOSED data (Dec 3–10 PT tips), not OOS.
Codex: supervisor round 496 still fast-failing (rc=1, last 05:29 PT), so this duplicates nothing.

Claim under test (r009): near-tip top-band legs hit about their MID (−0.5pp [−1.9,+0.8]); the −1.85pp vs ask is spread cost. If true, pricing legs at mid is honest across bands.
Cohort: forward_tracker log.jsonl, last pre-tip snapshot per leg (logged_at < tip), lead = tip − logged_at ≤ 3 h (printed: lead quantiles), bid > 0, ask − bid ≤ .05, settled yes/no. Banding by MID = (ask+bid)/2.
Bands: [.50,.70) [.70,.80) [.80,.85) [.85,.90) [.90,.95) [.95,.995].
Stats: y − mid per band, game-cluster bootstrap CI (5000, seed 20261211), Holm across bands; OLS slope of (y − mid) on mid with game-bootstrap CI; top-band y − mid by lead bucket (≤1 h, 1–3 h, >3 h tight) and by sport.
Decision:
- FALSIFIED if top band (mid ≥ .95) y − mid game-CI upper < 0, OR slope CI entirely < 0 with ≥1 band Holm p < .05 negative.
- SURVIVES if top band CI includes 0, |point| < 1pp, and no band Holm p < .05.
- else INCONCLUSIVE.
No ticket change from this round (exposed). Held-out: if FALSIFIED or SURVIVES, the same script is frozen for Dec 11–17 tips.
