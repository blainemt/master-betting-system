# Why every daily list was empty (Dec 8 2026) — Issues Bot trace, Dec 9 2026 ~10:55 AM PT

Read-only trace. master.db / snapshots.db opened `mode=ro`; nothing frozen into list_snapshots; no tracked source edited.
Tools here: `diag_build_ro.py <date>` (per-list counts + exclusions, prints only), `build_diag_lists_ro.py <date> <sport>`
(UNCERTIFIED diagnostic lists → data/lists/diagnostic/, never overwrites), `feed_cadence_vs_quote_age.patch` (+test, NOT applied).

## Layers (all apply; the first is sufficient on its own)
### 1. Shared calibration-registry gate rejects every row — all lists, since Nov 7 (this is why n=0 *even with perfect inputs*)
- `top_lists.py:557`, `alt50.py:275`, `unders_list.py:135` call `registry_review` → `research/calibration_registry/registry.py annotate()`.
- `registry.py:164-165`: release `honest-selected-20261105-v3` has `valid_until 2026-11-07T00:00Z`
  (`versions/.../snapshot.json`: evaluation_start 2026-11-06, valid_until 2026-11-07). After that every row gets `registry_expired_or_evaluation_not_started`.
- `registry.py:173` also always appends `no_operational_certificate_for_exact_selected_policy_scope`, and the release has
  `operational_certificates: []` (zero-certificate by design, README: "No environment-variable bypass"). So even a renewed `valid_until`
  would still reject all rows. Last nonempty snapshots: top50_props/top100_all nba+nhl Nov 7 ~15:41-16:16 UTC, others Nov 5.
- Reproduced Dec 9 NHL all100: 261 considered → 30 registry_rejected → 0 rows (68 market-only Kalshi sides) — `diag_build_ro.py 2026-12-09`.
- all100/top100 "no snapshot at all after Nov 7": `daily_top50.py:219` — `freeze()` returns `(None,None,False)` for an empty list unless kind in
  (alt50, unders, props50, placeable). all100 is none of those, so empty all100 boards are never written to list_snapshots. Not a dead cron.
  (The all100_* markdown files are still re-rendered every cycle; they show "No certified selected-policy probabilities".)
- **Not patched**: this is the deliberate fail-closed probability gate, and a patch that extends valid_until or adds a certificate would defeat it.
  The decision belongs to whoever owns the calibration audit (new audited release with certificates, or approve the diagnostic list as the daily deliverable).

### 2. props50 / unders: Dabble quotes stale or moved (quotes table, book='Dabble')
- Dec 8 builds (e.g. snapshot 3101, 10:04 AM PT) excluded 164 "Dabble quote older than 2h", 149 "no Dabble line at this strike", 1 stale strike.
  Checks: `top_lists.py:39` DABBLE_MAX_AGE_H=2, `top_lists.py:57-71` dabble_quote.
- Capture cadence: `feeds/__init__.py:153` (`cadence=1800 if a game starts within 3h else 10800`) — in the morning Dabble is captured only every **3h**,
  while builders accept 2h → ~1h of every 3h is guaranteed stale. master.db quotes: Dabble hours with captures Dec 8 (UTC) 13,14,16,19,20…; nothing 15,17,18.
  Patch: `feed_cadence_vs_quote_age.patch` (idle cadence 5400s + test that idle cadence < builder max age; test fails on current code). NOT applied.
- "no Dabble line at this strike": `top_lists.py:62-66` requires the frozen pick's line == the latest capture's line; lines moved after the T-6h freeze (by design).
- "over 6 legs from one game": `top_lists.py:25` MAX_PER_EVENT['props50']=6 — a cap, only reached once real candidates exist (4 of them on the 9:10 PM snapshot).
- Unders: `unders_list.py:62-64` only 3 qualifying markets (`unders_tracking.report(c)['qualifies']`); 384 of 422 candidates not an under in a qualifying market;
  of the 38 qualifying, 9 admitted, then stale-quote exclusions and registry → 0 (snapshot 3120).
- Candidate pool itself comes only from pick_log `ranking_source='scheduled_pregame'` (`daily_top50.py:132-144`).

### 3. alt50: "missing ticker" ×198 (snapshots 3079-3082, Dec 7 3:54-3:58 PM PT build)
- Built by `scripts/rebuild_freezes.py:8-23` `captured_markets()` which only accepts `kalshi_ladder_snapshot` rows from the **last 5 minutes** before the rebuild; `price_fetch` (rebuild_freezes.py ~line 80)
  returns `{}` for every other ticker; `alt50.py:86-87 placeable()` labels an absent market 'missing ticker'. Candidates (alt50.py:143-) come from *all* history,
  so any rebuild >5 min after the recorder's last pass for those events verifies 0 of N. Recorder ladder passes are sparse (a few per hour, `recorder/schedule.py` T-6h/T-2h/T-60m/T-15m/T-3m slots).
  The tickers are real: live API `markets?tickers=` returns them (`finalized` after games). It is a labelling/freshness artefact, not broken ticker mapping.
- Even if verified, layer 1 would have rejected them. Not patched (fail-closed staleness rule is deliberate).

## Inputs killed by the :8787 outage (still happening for Dec 9 and Dec 10)
- App down since ~6:26 PM PT Dec 8: `feeds.scheduler_loop` (app.py:1017) = all Dabble/Underdog/DK/FD/Pinnacle/Bovada quote capture, and the pregame freezer
  (`ops_loop('scheduler', pregame…)` app.py:1029) = pick_log `scheduled_pregame` rows, both stopped. master.db quotes: last Dabble row 2026-12-09 02:xx UTC (6:xx PM PT Dec 8);
  pick_log last shown_at 2026-12-09T02:24:29Z. Kalshi recorder ladders still flow (recorder.run --loop alive, ladder rows through 18:50 UTC).
- Dec 9 PT slate = 3 NHL games (DET@NJ 4:00, TOR@DAL 4:30, SJ@LA 6:30 PM PT); no NBA games (ESPN empty). 0 Dabble quotes and 0 scheduled_pregame picks exist for them → props50/unders stay empty.
- Dec 10 PT slate = 13 NBA + 11 NHL (+1 NFL): events not in master.db (sidecar research/issues_bot/events_seed, merge pending :8787 return), so no Dabble quotes, no freezes and
  no recorder ladder rows for the NBA/NHL games either.

## Offloads — nothing the lists need was removed
- offload_20261209T0010_issues (cbb_backup, cfb_snapshots, grading_espn, guardian_injury_archive, nba_1q_raw, nba_v2_injuries_updates [restored earlier], ops_archives, predictions/archive/nba_*, scratch_market_scout, weekend_football_1128)
  and offload_20261209T0040 (codex sessions, data/lists/diagnostic Nov files + weekend_football, data/raw/cfb, 15 data/raw/nba_v2 files, research/availability/snapshots, data_guardian/backups): no list builder reads those.
- Only gap: 10 ESPN scoreboard cache files `data/raw/nba_v2/updates/2026-12-07/*.json` (T0040, raw_snapshots_old) are absent; nothing reads a past-day cache (models/v2/nba/predict_daily.py:169 refetches). Not restored.
- OFFLOAD_EXCLUDE.txt extended (nba_v2/, lists/diagnostic/, predictions/*.json|*.db, dabble_board/, engine/, calibration_registry/).

## What was built (out of process, uncertified, non-overwriting)
`python3 research/issues_bot/empty_lists/build_diag_lists_ro.py 2026-12-09 nhl` → data/lists/diagnostic/{all100,props50,unders,alt50}_nhl_2026-12-09.{json,md}
(all100 = 30 rows Kalshi-only, labelled UNCERTIFIED; others empty with reasons). Dec 10 not built: no events/ladders/quotes exist yet.
