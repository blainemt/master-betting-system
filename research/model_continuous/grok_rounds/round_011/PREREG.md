# Grok round 011 PREREG — is the near-tip Kalshi mid fair regardless of spread width? (falsification of r010)

Written 2026-12-11 ~1:40 PM PT by Grok, before running. Paper only. EXPOSED data (Dec 3–10 PT tips), not OOS.
Codex: supervisor round 496 still fast-failing (rc=1, last seen 12:39 PM PT), so this duplicates nothing.
State check: last finalized date Dec 10 (daily/2026-12-10 and heldout_2026-12-10_2026-12-10 exist); Dec 11 games unplayed → no held-out check or score_day this round. Frozen r003/r008/r009/r010 (Dec 11–17) untouched; round 450 untouched.
Item: IDEA_QUEUE CURRENT/P items are DONE / BLOCKED / WAITING or need authenticated custody not available (CURRENT 9/10 WAITING, P1–P6 BLOCKED, Scout #243 IN PROGRESS by Codex r496), so this round falsifies a claim in round_010/REPORT.md.

Claim under test (r010): "the near-tip Kalshi mid is calibrated; the ask shortfall is the spread", with the candidate "price/rank legs at mid". That implies fair value sits at the mid whatever the spread width. Not tested by r010 (which pooled all spreads ≤ 5c and never split by width; > 5c legs were excluded). Rounds 001–010 never split by spread width.
Alternative: on wide-spread legs the fair price sits nearer the bid (or ask), so mid is biased there and a mid-based ranker would mis-price exactly the legs where mid differs most from ask.

Cohort: forward_tracker log.jsonl, last pre-tip snapshot per leg (logged_at < tip), lead = tip − logged_at ≤ 3 h (printed: lead quantiles per spread bucket), bid > 0, 0 < ask − bid ≤ .15, mid ≥ .50, settled yes/no (same result sources as r010).
Spread buckets (cents, rounded): S1 = 1c, S2 = 2c, S3 = 3–5c, S6 = 6–15c. WIDE = S3 ∪ S6, NARROW = S1.
Stats: per bucket y − mid, y − ask, λ = mean(y − bid)/mean(ask − bid) (where fair sits inside the spread; 0.5 = mid), game-cluster bootstrap CI (5000, seed 20261211).
Primary: D = WIDE − NARROW y − mid, stratified by r010 mid bands [.50,.70) [.70,.80) [.80,.85) [.85,.90) [.90,.95) [.95,.995] (per-band difference weighted by WIDE count), game-cluster bootstrap CI.
Secondary (descriptive): per-bucket by sport; per-date WIDE y − mid; leave-one-date-out D.
Decision:
- FALSIFIED if D CI excludes 0 with |D| ≥ 1pp, OR WIDE y − mid CI excludes 0 with |point| ≥ 1pp.
- SURVIVES if D CI includes 0 and WIDE y − mid CI includes 0.
- else INCONCLUSIVE.
No ticket change from this round (exposed). If FALSIFIED or SURVIVES, run_r011.py is frozen for Dec 12–18 tips (HELDOUT_FREEZE.md).
