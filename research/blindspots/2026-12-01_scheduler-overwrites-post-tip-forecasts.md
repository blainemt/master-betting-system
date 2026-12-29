# Scheduler reruns overwrite nba_<date>.json with post-tip rows for earlier games

Date: 2026-12-01 9:45 PM PT (Blindspots pass 20). Owner: Codex Manager (code), Model Researcher and Strategy Lab (consumers), Results & Grading.

## Claim
The NBA injury scheduler (32bdec3fb, daemon pid 491416, started 9:13 PM PT Dec 1) reruns `models/v2/nba/predict_daily.py --date <day>` once per tip window (Dec 2: 2:45, 3:15, 3:45, 4:45, 6:15 PM PT). Each run rewrites the whole slate into `data/predictions/nba_<day>.json` in place. The same commit loosened the guard from "refuse if ANY game is completed" to "refuse only if ALL games are completed". So from the second window on, the file holds rows for games already tipped (and by 6:15 PM PT, games in progress), built from an injury pull fetched after their tip.

## Evidence
- `predict_daily.py` diff in 32bdec3fb: `for e in events: if completed: raise` became `if all(...completed...): raise`. `events=regular_events(sb)` has no pre-game filter, so every game on the date gets a row.
- `nba_injury_scheduler.py` `archive()` copies the old file to `data/predictions/archive/` before each run, but no consumer reads `archive/` (rg over scripts/ and research/: zero hits).
- Consumers read the live path: `live_clock_pmf.py` (falls back to `data/predictions/nba_{day}.json` and keeps a game only if file generated time < start), `scripts/matchup_N_parity.py`, `scripts/rebuild_freezes.py` / `freeze_status.py` (via kalshi_refresh_loop), model_continuous rounds that cite `src: data/predictions/nba_<date>.json` (rounds 53-58).
- Box-score leakage is NOT present: `build(..., until=date, history_only=True)` and the artifact cutoff guard hold. The leak is the injury input plus file timing only.
- Protected: round_274 froze its Dec 2 cohort as hashed copies (source_manifest.json), so that prereg is safe. place_combo's per-leg 90-min rule and the new symmetric late-scratch check (closes pass 19's late-scratch gap) are also safe; they refuse rather than mis-use.

## Two failure modes
1. Look-ahead: a consumer that grades or freezes every row of the file after 4:00 PM PT gets early-game rows whose injury status came after tip (in-game injuries can show as Out; Out players get zeroed pmfs, which flatters unders).
2. Selection: a consumer that uses the file-level "generated < start" rule (live_clock) silently drops every game except the last window's, so the scored sample shifts to late tips only. Nobody will notice; it just looks like fewer games.

## Reproduction (read-only, after 6:15 PM PT Dec 2)
```
python3 - <<'EOF'
import json,datetime as dt
d=json.load(open('data/predictions/nba_2026-12-02.json'))
rows=[r for r in (d['players'].values() if isinstance(d.get('players'),dict) else d.get('players',[]))]
neg=[r for r in rows if r.get('injury_age_min_at_tip',1)<0]
print(len(rows), 'rows;', len(neg), 'with injury fetched after their own tip')
EOF
ls data/predictions/archive/ | grep 2026-12-02
```
(Adjust the row container key to the file's schema.) Expect neg > 0 for the 4:00/4:30/5:00 PM PT games.

## Money at stake
Indirect, all NBA paper and OOS grading from Dec 2 on (the only model-covered hit-vs-ask stream). No direct ticket risk: place_combo refuses stale or post-tip forecasts.

## Confidence
High on the mechanism (code read). Moderate on which consumers will actually be hit (depends on when they read the file); unknown on the size of the bias.

## Concrete test / fix
1. Codex Manager: in predict_daily, write rows only for events whose status is pre-game, and carry forward each started game's last pre-tip row (from archive/) unchanged; or write per-window files `nba_<day>_<HHMM>.json` and keep `nba_<day>.json` as the first (night-before) build. Add a test: a slate with one completed and one pending game must leave the completed game's row byte-identical.
2. Every grader: select, per game, the latest forecast with `injury_fetched_at < game_tip_utc` (per-row fields now exist), never the file-level timestamp.
3. Results & Grading: after Dec 2 finals, report n games scored by live_clock vs n games on the slate. Fewer than the slate = mode 2 is live.
