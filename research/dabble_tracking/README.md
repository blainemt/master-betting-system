# Dabble tracking

`slips/*.json` contains one immutable delivery/version per manifest. A new slip
needs `slip_id`, delivery `date` in Pacific time, `source`, `title`, `mode`, and
`legs` with player, team, league, market, line, side, explicit period
(`full_game` or `1q`), and ESPN event ID. A missing period on a delivered
manifest remains unknown and unresolved; never backfill the frozen manifest.
Use `cohort: delivered` for an actual delivered ticket, `archived_revision` for
superseded drafts, `offered_variant` for an optional variant, and
`ungrouped_candidates` for a pool whose ticket grouping is unknown. Backups do
not automatically enter the main ticket. Historical violations remain visible.

Run the settlement checks:

```bash
python3 -m unittest research.dabble_tracking.test_grade_dabble -v
```

`--check` compares a saved output with the current grader. Historical outputs
from before the stricter identity/period checks require their original pinned
grader for exact reproduction; do not overwrite them to make a check pass.

For a new audit, add new manifests, choose a new output and snapshot directory,
and allow public ESPN GET requests if local final summaries are unavailable:

```bash
python3 research/dabble_tracking/grade_dabble.py \
  --since 2026-10-25 --through 2026-11-03 \
  --snapshot-dir research/dabble_tracking/snapshots/2026-11-04 \
  --output-dir research/dabble_tracking/results/2026-11-04 \
  --allow-network
```

For an audit of specific saved manifests, repeat `--manifest /path/to/file.json`
once per source. The summary records the selected paths, byte hashes and slot
counts, and labels this as an explicit scope. An explicit subset does not
establish coverage of every delivery. The default still selects every JSON
manifest in `slips/`; `--since` and `--through` choose scorecard dates, not which
manifest files are read.

All selected manifests are structurally checked before database reads, evidence
initialization or snapshot/output writes. A malformed file or duplicate path or
slip ID rejects the whole intake with its path and offending fields; nothing
is silently skipped. Candidate exports with fields such as `pl`, `tm`, `lg` and
`stat` are not delivery manifests. Preserve them separately; do not invent
delivery identity, native offer evidence, period or placement to make them fit.
Missing contract periods and other settlement evidence on otherwise valid
manifests stay in the unresolved denominator. Existing saved cohort conventions
are retained, including legacy files without a cohort and explicitly unknown
entry modes. These conventions establish no verified app offer.

Summary schema version 4 retains input hashes, scope and reference provenance,
and preserves compact recorder method metadata in new snapshots. Historical summaries need
their pinned grader for exact reproduction; use new output and snapshot paths
for a new audit rather than overwriting an old result.

New summaries also contain additive `forecast_intake` schema 1 accounting for
all recorder snapshot slots before normalization. Unsupported markets, directions
and strikes retain their original IDs, slot numbers and raw contract fields in
`forecast_intake_exclusions.json.gz` alongside the new ledger and summary. The
summary binds that sidecar by SHA-256; `--check` compares it without writing it.
These are excluded input records, not first selections, lost bets or independent
trials. Accepted normalization also verifies no US app offer. Existing market
normalization and selected comparison rows are unchanged. Historical outputs
still need their pinned graders; frozen snapshots are never backfilled.

Recorder normalization requires a finite, non-boolean strike before contract
matching. Finite numeric text, zero and signed strikes retain their existing
conversion. Boolean values, NaN/infinity (including text forms), and conversion
overflow stay in the exclusion sidecar as `line_normalization_error`, preserving
raw identity, snapshot slot and first-failure order. These exclusions are
ungraded inputs, not losses or voids. Stored numbers such as 1.0 cannot reveal
boolean or precision provenance lost before this boundary. Only recorder intake
changes; low-level grading still expects normalized contracts, and historical
audits require their pinned grader. See round 49's protocol and reproduction.

Recorder pregame selection and strike-reference eligibility require known,
timezone-aware shown and event-start clocks with shown strictly before start.
Two naive clocks cannot establish pregame status. The first forecast is chosen
by absolute shown instant, then native numeric recorder ID, per venue and exact
contract; input/file order and ISO text order cannot choose a later forecast.
Identical time/ID duplicates retain source-slot order. The additive
`forecast_intake.decision_timing` counts every accepted recorder slot before
window and first-selection filters, including unknown clocks and at/after-start
appearances. These are selection-ineligible inputs, not losses or voids; their
original snapshots remain unchanged. Timing supplies no fresh forecast, US app
offer, verified source or calibrated probability. Delivered-manifest grading
and outcome arithmetic are unchanged. Historical outputs require their pinned
grader; choose new output/snapshot paths for a new audit. See round 50.

Within `forecast_intake`, additive `settlement_support` schema 1 counts which
accepted recorder slots have an implemented sport/stat/period settlement path.
Its denominator is all accepted snapshot slots before date, first-selection
and comparison filters. Repeated IDs remain separate slots; normalization
exclusions remain in the separate exclusion accounting. Unsupported reasons
and explicit-period versus legacy-default counts are retained, including empty
inputs. Support verifies no identity, final evidence, sports grade, US app
offer or calibrated probability. It does not admit or remove selected rows.

The grader refuses to overwrite existing ledger, summary or intake sidecar files. The initial
two task-created files in `data/real_bets/` are the historical snapshot; later
runs must use new paths. `grade_dabble_exec.py` is the legacy implementation and
also refuses to overwrite them. Neither script places bets or restarts services.

The database is opened with SQLite `mode=ro`. `pick_log_snapshot.json.gz` and
`event_snapshot.json` freeze inputs. `evidence/` contains compact final boxes,
game-specific roster evidence, and source URLs/hashes. The compressed
`normal_line_audit_*.json.gz` maps every comparison observation to its original
pick-log ID, exact strike, final result, and box. Only the compact audit evidence
is required for offline replay; the older `boxes/` download directory is unused.

Explicit DNPs void; integer ties drop out. Missing athletes stay unresolved.
Saved event IDs must match every available final header/competition ID; at
least one native event ID is required. Saved player teams must match the
matched box player team. Missing or contradictory identities and unsupported
periods stay unresolved before DNP, stat or supplemental grading. The saved
team is preserved; a different team in a box cannot silently replace it.
Supplemental full-game roster stats cannot grade quarter contracts or rescue
an identity rejection. A name shared by distinct native athlete IDs in the
box remains unresolved as `ambiguous_final_athlete_identity`, even if the saved
pick has no ESPN athlete ID. Supplemental evidence cannot turn that conflict
into a win, loss, push or DNP void. Repeated category rows for one athlete ID
and valid supplemental recovery of a box-absent player retain their behavior.
When a single nonempty boxscore athlete ID is already matched but the requested
stat is missing, supplemental recovery must use that same ID even when the
saved pick has no ESPN ID. A missing supplemental ID remains unresolved as
`missing_supplemental_athlete_id`; a different ID as
`supplemental_athlete_id_mismatch`, before a stat or DNP can settle the leg.
The comparison does not backfill any saved requested ID. Legacy recovery with
neither a requested nor a usable native ID retains its existing behavior;
this repair does not authenticate that unanchored supplemental evidence.
This stricter replay can differ from the old audit;
use a new output/snapshot directory and leave the old evidence unchanged.
Settlement also checks implementation support for the sport, stat and period
before fetching evidence, voiding a DNP or using supplemental statistics.
Full-game support follows the grader's explicit SPECS table plus NFL anytime
TDs; NBA first-quarter support is points and rebounds only. Recognized market
names outside those combinations remain unresolved as
`unsupported_sport_market` or `unsupported_market_period`. Their input and
selected-row denominators remain intact. This does not assert that a product
is invalid everywhere or unavailable at a venue; it says this grader has no
supported settlement path. Previously saved outputs require their pinned
grader. No frozen record is rewritten or promoted into an app-offer certificate.
Legacy forecast-log rows and low-level callers without an explicit period
still use their old full-game convention; that convention verifies no app
period, offer or selected-policy calibration cohort.
For zero-touch NFL players, an exact event roster, immutable athlete ID,
`gamesPlayed=1`, and an explicit numeric stat can establish a zero. Passing TDs
are excluded from anytime TDs. Box-derived NFL touchdown zero inference needs
exactly one matched player-team container and the required native category on
that same team, with a native athletes list and exactly one TD column. Opponent
categories, duplicate required categories and absent TD columns cannot establish
a zero. Anytime TD requires all four rushing, receiving, kick-return and punt-return
categories; explicit rushing/receiving TD rows retain their direct path. These
checks do not prove that a provider omitted no player rows or establish official
venue settlement. Before player matching, malformed boxscore traversal containers
(including explicit nulls or non-list players/statistics/athletes) now leave the
leg unresolved with `malformed_boxscore_containers`. Missing fields retain their
empty defaults. This rejection covers every team branch because an incomplete
branch can hide a conflicting player identity. It precedes DNP and supplemental
fallback; the leg remains active for slip accounting. Cache slimming preserves
the invalid boxscore subtree so a reload cannot turn it into zero evidence.
This is a container-shape check; header/PBP and scalar-field validation remain
outside its scope. It supplies no additional sports or venue adjudication.
Quarter picks require complete play-by-play and
full-game point reconciliation. Never substitute full-game statistics for 1Q.
Supplemental statistics and `gamesPlayed` must be finite native JSON numbers;
booleans, numeric strings, nulls and non-finite values cannot establish a grade.
Invalid cached statistics remain unresolved. An anytime-TD total is available
only when every required native component and its sum are valid numbers.
Supplemental statistics also follow the native integer/sign domain: counts
must be nonnegative integers; NFL/CFB yardage may be a signed integer. Native
JSON floats encoding integers remain usable. Fractional counts or yards and
negative counts stay unresolved as `invalid_supplemental_stat`, including on
existing cache hits. New roster parsing checks each anytime-TD component before
summing, so invalid components cannot cancel into a valid-looking total. Existing
caches are read unchanged; a valid cached aggregate without its original
components does not establish how it was constructed. Supplemental threes are
a made count, while native box threes retain their made-attempted format.
Valid signed integer yardage and explicit zero remain usable; an explicit DNP
still voids. These domain checks set no upper plausibility bound and establish
neither provider completeness nor official venue adjudication.
New supplemental roster parsing also requires unique category and statistic
names before constructing the compact record. Duplicate categories make that
category unavailable; duplicate statistics make only that statistic unavailable,
including `gamesPlayed` and each anytime-TD component. Equal duplicates are also
unavailable. Field order cannot choose a winner, and category fragments are not
merged. Unrelated unique fields keep their existing paths, as does explicit DNP
after contract and identity checks. This applies to newly parsed raw evidence;
existing compact caches are read unchanged and cannot establish whether raw
fields were duplicated before aggregation. Native box repeated-category behavior
is separate and unchanged. See the round-48 protocol and reproduction notes.
The main box-stat boundary also rejects boolean statistic cells, catches
oversized-number conversion overflow, and requires finite composite and
anytime-TD sums. Valid ESPN numeric text and made-attempted threes keep their
existing interpretation. An invalid applicable boolean cell cannot be hidden
by another numeric copy of that cell. The final grade boundary refuses
non-numeric or non-finite actuals; these remain unresolved, not zero. This is
not comprehensive validation of the quarter play-by-play schema. Historical
outputs require their pinned grader; do not overwrite prior audits.

Native box statistic containers also require each present category `labels`
and `keys` field to be a list of strings and each present non-DNP athlete
`stats` field to be a list. A string such as `"12"` must never become a count
of 1 through character indexing. Malformed arrays leave the entire box
unresolved as `malformed_boxscore_stat_arrays`, including unrelated malformed
branches, and block supplemental recovery. New compact caches preserve the
rejected subtree verbatim, including null fields. Missing fields retain their
empty defaults; empty lists, valid labels-to-keys fallback, ignored DNP stats
and existing cell validation retain their behavior. Shape checks establish no
column alignment, source completeness or venue adjudication. Previously
compacted evidence cannot establish what was lost before capture. See round 51.

The broad forecast comparison's legacy inclusion rule is `dabble_line == line`.
Model fallbacks can write both fields; equality establishes no normal US app
offer. The original full population is retained for descriptive compatibility.
Each row now also identifies its earliest exact event/player/stat/strike/side/
period Dabble-labeled reference and whether that record existed by the forecast's
timezone-aware shown time. Future-only, missing exact-side/period and unknown-clock
references remain visible in separate cohorts. An earlier captured strike still
establishes no app availability, normal/adjusted badge or payout. Explicit
`line_source` labels are retained when present; absent labels stay unknown and
are never inferred from a price, flags or the venue name. Legacy snapshot schemas
often did not retain that field. Every row in this comparison remains unverified
for US app offers and supplies no calibration admission. Audit filenames retain
the old `normal_line_audit_...` spelling for compatibility, not as verification.

For new database snapshots the grader also retains the saved
`entry_snapshot_json.capture_probabilities.market_method`, its schema and parse
status. Individual entries are limited to 64 KiB before transport; only compact
metadata is kept. Optional direct `line_source` columns remain separate. The
reference annotation reports both locations and their resolution. Conflicting
origin labels remain unknown; missing, malformed, unsupported or oversized
metadata never becomes an offer. A recorded market method may describe a
benchmark or model family; it does not authenticate the strike's actual source.
Existing snapshots are read unchanged without consulting the current database,
so absent historical metadata is never backfilled. These labels establish no
native contract, US availability, badge, payout or calibration eligibility.

For delivered manifests, `normal` is the saved strike, including a shield/boost
on that strike; actual multipliers remain unknown. Deduplication retains the
first pregame forecast per venue, event, normalized player, stat, strike, and
side. Displayed forecasts are not additional placed bets. The primary delivered scorecard also
deduplicates repeated ticket exposure and excludes ambiguous candidate pools.

The standard Hedge break-even solves the full tier-weighted binomial expected
return, including partial wins. Wilson intervals describe marginal accuracy;
they do not account for same-game dependence, shared players, selective
availability, or unknown actual payouts. No realized-dollar ROI is inferred.

`extract_history.py` reconstructs the original Oct 21–Nov 2 archive from saved
sources; it is a one-shot archive rebuild, not the new-slip entry command. It
does not edit original lists or the database. The Nov 1 TD manifests include
two Nov 2 Seattle game legs because that is what the delivered sources said;
the ledger retains both delivery and actual event dates.

## Dabble 16 builder rules (updated Dec 3, 2026, per Blaine)

- NO per-game and NO per-team leg cap. Take as many legs per game as the best p_est supports. Only 1 leg per player. The old "max 2 per game / 2 per team" rule is removed (builders/2026-12-03_dabble16/select_v2.py is the current selector; copy it for new days).
- `app_not_offered.json` lists sides the app is known NOT to offer (player/market/side/line/date/source). Builders must read it on every run and drop matches. An entry with `player: null` excludes the whole type. Currently the whole NHL assists Less 0.5 type is excluded (Blaine app check Dec 3: 14 of 14 checked players had no Less side). Only an app observation (screenshot/app_offers.py evidence) re-admits a leg.
- Every public-feed leg is labelled `feed-only, unverified in app` unless app_offers.py evidence or a report from Blaine verifies it. A feed-lopsided hint (opposite side priced >= 4.0 decimal or this side no-vig >= 78%) deprioritizes a leg; it is not proof either way.
- A slip replaced by a rebuild gets `superseded_by`, `cohort: archived_revision` and `exclude_from_grading: true`; `grade_dabble.py` (default slips/ scan) skips manifests with `exclude_from_grading`, and picks_log.jsonl rows of the old slip carry `superseded_by`. Explicit `--manifest` runs still read whatever is passed.

- Dec 3 ~1:10 PM PT: Jeremy Lauzon (VGK) NHL points Less 0.5 is confirmed not offered. Every other NHL points Less 0.5 leg is flagged unverified-and-likely-missing and is deprioritized by a 5-point p_est penalty versus NBA pts/reb/ast/PRA/3PM, NHL shots on goal, and NHL points Less 1.5 or More, until Blaine confirms a Less 0.5 points side is offered. These legs can still fill the slip when clearly better or when 16 preferred legs are not available. See select_v3.py / write_v3.py.

- Dec 3 ~1:20 PM PT same-team same-stat rule (Blaine): the app said "Cannot combine points projection with points projection using players from the same team." Treat this as applying to ANY same-stat pair from one team (points, assists, threes, shots, rebounds, etc.). At most ONE leg per team per stat type on a slip; More/Less does not matter. Cross-stat legs from the same team are allowed. There is still no per-game cap. Enforced in builders/2026-12-03_dabble16/select_v4.py (copy this for later days). Backups may share a team+stat with a slip leg or with each other only as replacements: a backup lists which slip leg(s) it can legally replace, and must not be swapped in together with another backup that shares its team+stat.
- Dec 3 ~1:20 PM PT label mismatch: Jaccob Slavin and Alexander Nikishin (CAR) are labeled ASSISTS in the app, not points. Their public-feed 'points' lines are excluded (app_not_offered.json status confirmed_label_mismatch).
