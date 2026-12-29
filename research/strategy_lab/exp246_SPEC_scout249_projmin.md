# Exp 246 SPEC (claimed 11:03 AM PT Dec 9 2026 via claim_exp.py; hash-locked in exp246_SHA256.txt BEFORE extract/join/score): Scout #249 proj_min >= 34 NBA YES back-check, netting out the general YES lean
Paper only, read-only. Script exp246_scout249_projmin.py (`extract`, `score`). Outputs exp246_scout249_projmin_results.json/.md; exp246_data/ (ticker->player map) untracked if > 5 MB, hash recorded.
## Minutes source
data/predictions/nba_<PT date>.json (the main daily file only; no _HHMM reruns), field players.<name>.projected_minutes (the same field the forward tracker logs as proj_min, per research/results_grading/from_forward_tracker/logger.py). Usable only if the file's `generated` time is before the game's start_utc (else the leg is dropped, counted). Dates with no file are dropped (counted). Join: snapshots.db (mode=ro) ticker -> player, player_norm, event_id (ESPN id); predictions player keyed by (event_id, normalized name: lowercase letters only); fallback by normalized name alone within the date file if unique. Unjoined legs counted.
## Universe
The Exp 240 NBA YES universe (Exp 239 near-tip <=6h extract; KXNBAPTS/REB/AST/3PT; YES; 0<bid<ask<1; mid .80-.99; settled yes/no; scalar dropped), Oct 21-Dec 1. Lead (hours) from the Exp 239 extract row.
## Primary (pre-stated)
Bins of proj_min: [0,24), [24,30), [30,34), [34,inf). Per bin: hit-minus-mid and e at ask after fees, game- and date-clustered 95% CIs (2000, seed 20261209). PRIMARY contrast: (34+ hit-minus-mid) minus (rest hit-minus-mid), joint game-clustered bootstrap (and date-clustered). Also e at ask for 34+ and the e contrast. Print date_min/date_max/n_days/n everywhere.
SUPPORTED iff primary contrast > 0 with game CI lower > 0 AND date CI lower > 0. KILLED iff primary contrast <= 0. Otherwise INCONCLUSIVE.
## V-308a spec curve (always run, counted): 12 specs = proj_min threshold {32, 34, 36} x lead {<=3h, <=6h} x stats {all four, points/rebounds/assists only}; statistic = threshold+ minus rest hit-minus-mid, game CI. Freeze-worthy iff >= 75% of specs share the primary's sign AND >= 25% have the game CI excluding 0 in that direction.
## Forward
Freeze the forward shadow (p = mid + 3pp on near-tip YES 80-99 NBA prop legs with proj_min >= 34; kill if game-level hit-minus-mid <= 0 at 60 holdout games) ONLY if SUPPORTED and the spec curve is freeze-worthy. Otherwise freeze nothing and say so.
## m: cells = 4 bins (hit-mid) + 2 e cells (34+, rest) + 2 contrasts (hit-mid, e) + 12 spec-curve = 20.
