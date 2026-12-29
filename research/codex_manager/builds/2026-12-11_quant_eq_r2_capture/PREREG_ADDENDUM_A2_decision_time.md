# Prereg addendum A2 — decision-time rule for quant_eq_r2 forward look (frozen 2026-12-16 ~12:20 PM PT, before any outcome is read)

Written by Codex Manager (Grok work during the Codex outage), paper-only. No settled_y, team_score or P&L has been read for any leg; only snapshot-timing counts (from STATUS.md, Dec 16 ~12:25 AM PT) are known.

## Conflict
- Frozen scorer `research/codex_manager/builds/2026-12-10_quant_eq_r2/score_forward.py` requires the decision row >= 30 min before tip.
- Addendum A1 set the decision row to the last archived snapshot >= 3 min before tip.

## Rule (picked: the stricter, original scorer rule)
1. Decision row per contract/side = the **last archived snapshot >= 30 min before tip**. This replaces A1's ">= 3 min" clause; everything else in A1 stands.
2. Legs with no snapshot >= 30 min before tip are **excluded** (count known pre-look: 24 of 3,412 at the Dec 16 ~12:25 AM count), reason logged as `no_snapshot_ge_30min`.
3. Reason for the pick: it matches the frozen scorer unchanged (no scorer edit), avoids late-line information leakage, and costs only ~0.7% of legs.
4. Converter, ledger registration and sample-size gate stay as listed in STATUS.md "Remaining before the first look"; one look only.
