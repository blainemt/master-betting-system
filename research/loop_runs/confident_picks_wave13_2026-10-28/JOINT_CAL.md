# Wave13 historical starter-gated joint calibration

**≥89% claim: NOT SUPPORTED.**

Joint = model probability ≥89%, captured Kalshi ask/proxy ≤90%, model minus ask ≤15 percentage points, player present, and captured starter=True AND in_lineup=True. Thresholds are unchanged. Team markets are excluded from the starter-confirmed cohort.

| League/source/timing | Binary n | Numeric joint wins/n | Confirmed wins/n | Confirmed hit | Wilson 95% | Games |
|---|---:|---:|---:|---:|---|---:|
| nba/list_snapshots/pregame | 383 | 19/22 | 0/0 | — | —–— | 0 |
| nba/live_scans_v1/live | 818 | 9/10 | 0/0 | — | —–— | 0 |
| nba/pick_log/post_start | 253 | 0/0 | 0/0 | — | —–— | 0 |
| nba/pick_log/pregame | 4436 | 0/0 | 0/0 | — | —–— | 0 |
| nba/real_kalshi/post_start | 10 | 0/0 | 0/0 | — | —–— | 0 |
| nba/real_kalshi/pregame | 46 | 0/0 | 0/0 | — | —–— | 0 |
| nhl/list_snapshots/pregame | 99 | 0/0 | 0/0 | — | —–— | 0 |
| nhl/pick_log/post_start | 416 | 0/0 | 0/0 | — | —–— | 0 |
| nhl/pick_log/pregame | 1522 | 0/0 | 0/0 | — | —–— | 0 |

## Evidence and limits

All locally available pick_log and list_snapshots captures and grades are read in one read-only DB transaction, without a date cutoff. Live scan files with local finals and archived real Kalshi grades are included separately. Capper picks lack the captured model/ask/role inputs for this filter; ticket settlements are not additional leg trials. JSON preserves raw grade inventory, excluded conflicting contracts, all audit rows, role exclusions and missing live-final coverage.

Earliest exact contract capture is selected before threshold or outcome filtering; later grades supply outcomes only. Conflicting outcomes and nonbinary/ungraded outcomes are excluded. No final-box starter inference or retrospective lineup enrichment. All list versions are diagnostic. Sources overlap and are never pooled; NBA and NHL and pregame/post-start/live/unknown timing remain separate. Real Kalshi archived grades are box-derived, not official settlement. pick_log price is a logged execution-price proxy, not a proven historical best ask. Missing asks fail closed.

The descriptive support flag requires the two-sided Wilson 95% lower bound to reach 89%. Empty cohorts provide no evidence; lack of support does not prove the true hit probability is below 89%. Wilson assumes independent legs and understates uncertainty for correlated props; this is not prospective validation, ticket calibration, or an executable supply claim. Post-start captures of pregame probabilities do not validate a live model.

Reproduce: `python3 -m research.cal89.wave13_joint`.
Audit artifact: `research/cal89/wave13_joint.json`. No production constants or thresholds edited.
