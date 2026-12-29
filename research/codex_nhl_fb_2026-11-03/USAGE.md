# Daily scoring

All scripts write only beneath this research directory. They do not import a
trading client, place bets, modify operational models, grade shared stores,
rebuild frozen lists, restart processes or delete files.

From the repository root:

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_nhl_fb_2026-11-03/run.py --date 2026-11-04 --days 4 --refresh-public
```

This captures bounded unauthenticated ESPN schedules, the actual Dabble board,
and Kalshi game markets, storing receipts here. It reads the existing quote and
lineup DBs in `mode=ro`, and writes dated `scores_DATE.json`, `.json.gz`, and
`.csv` files. Use the actual local slate date. Without `--refresh-public`, the
saved snapshot is scored with stale/future timestamps explicitly failing gates.
The local anytime-TD parser covers the `anytime-touchdown` type omitted by the
legacy board parser. Historical TD offers are recovered from the existing raw
football captures. Actual Under availability can be recorded, but every TD Less
candidate is excluded by Blaine's More-only rule.

The compact model bundles and per-line support table under `artifacts/` permit
scoring without retraining. Only load these trusted locally generated pickle
files; Python/sklearn versions and source cutoffs are in their manifest. Existing
repo raw result caches are still needed to warm historical player/team context.

Each candidate includes:

* Sport, player and team/opponent when applicable; event and scheduled start.
* Exact offered side and line; Kalshi ticker, rules, ask and capture time.
* `model_p`, `raw_p`, projected mean/TOI, exposure uncertainty, and push mass.
* Exact-line/side/five-point-bucket evidence in both chronological folds.
* Assumed fee-inclusive break-even and probability edge, or unknown Dabble
  entry break-even. `--entry-break-even 0.60` is an example input, not a default
  payout assertion. Never substitute the board's decimal display price for a
  standalone Dabble payout.
* `calibration_supported`, `screen_passes`, `eligible_for_daily_build`, and
  explicit exclusions. `screen_passes` is preliminary. Every challenger remains
  paper-only until a separate independent priced-edge validation succeeds.

Kalshi uses a one-contract general taker cost, with default multiplier 1 and
centicent rounding. Override `scorer.py --fee-multiplier M` only after verifying
the series. This is not maker-combo pricing. Same-game rows and opposite sides
are correlated, and no joint entry probability is calculated by this scorer.

# Explicit offers

`scorer.py --date DATE --days 4 --offers input.json` accepts a JSON array, but
each `event_id` must still identify a unique future event in the captured slate.
Player identity and team must resolve to the played-history pool. An unmatched
new player is withheld rather than assigned a fabricated identity.

Example Dabble input (replace with a verified current offer):

```json
[
  {
    "sport": "nhl",
    "venue": "Dabble",
    "event_id": "401892645",
    "player": "Connor Bedard",
    "market": "player_shots_on_goal",
    "side": "More",
    "line": 2.5,
    "offered_more": true,
    "offered_less": false,
    "captured_at": "2026-11-04T16:00:00Z"
  }
]
```

More/Less require their actual offered-side flag. TD is More-only. Kalshi player
inputs use `side: "Yes"` or `"No"`, `ask` in dollars, and either an explicit
strict-greater boundary `line` or integer `threshold` for N+. For example,
`threshold: 2` means at least two, i.e. effective boundary 1.5. A threshold must
be a nonnegative integer. Integer Dabble lines retain a void mass.

Normalized game inputs use a modeled family (`MONEYLINE`, `SPREAD`, `TOTAL`,
`TEAM_TOTAL_HOME`, `TEAM_TOTAL_AWAY`, or the CFB `1H_` versions), `line`, `side`,
`ask`, and `yes_direction`. Home margin is home minus away. A Yes contract for
the away team winning by over 1.5 has `line: -1.5`, `yes_direction: "Less"`.
Default public capture normalizes these signs from each market's settlement rule.

# Reproduce the evidence

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_nhl_fb_2026-11-03/run.py --date 2026-11-04 --days 4 --rebuild --refresh-public
python3 -m pytest research/codex_nhl_fb_2026-11-03/test_models.py -q
```

Rebuild reads the existing NHL official boxes/splits/shared-shift caches,
nflverse player/snaps/games caches, CFB ESPN summaries, and recorded offered
lines. It never invokes upstream cache writers. Existing prior feature exports
are reused as immutable hierarchical features and extended from newer raw
results. Full OOS rows, fitted intermediate models and raw public receipts are
local generated files. Published metrics, normal-line replay rows, compact
models, support tables, hashes and dated outputs provide reviewable evidence.

The two folds are season 2025 (train through 2023, calibrate 2024) and season
2026 (train through 2024, calibrate 2025). Neither fold is repeatedly tuned.
These seasons were already available to earlier repository research, so a new
prospective slate remains necessary for production promotion.
