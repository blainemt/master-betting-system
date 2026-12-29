# Unmask fix re-opens the Out-player hole: saturated today → falls back to yesterday's forecast

Date: 2026-12-02 (Pass 32, about 9:35 AM PT America/Los_Angeles). Owner: Codex Manager (code); Bet Placer and Data Guardian to note. Confidence: **high** on the mechanism, reproduced on the live prediction files (read-only). **Moderate** on dollars: no Dec 2 tickets yet, and the :8787 app only picks the change up on reload.

## Claim
80c0080bc (7:33 AM PT) made `models/v2/runtime.probabilities()` return **None** when either side is saturated (<=0.05 or >=0.95). Every caller loops over prediction days and treats None as "no forecast for this day, try the previous one":
- `top_lists.model_prob` (lines 266-267): `for day in (date, date-1)`.
- `models/capture_probabilities.py:39` and `models/capture_alias.py:80`: `for day in _dates(event)[1:]`.

A player listed Out in today's forecast has pmf [1.0], which is saturated, so today now returns None. The loop then serves **yesterday's** probability. The Out guard in top_lists (`injury_gate.blocked(...)` or `pmf[0] >= .999` → `skip='player listed Out'`) only checks the *day that returned a probability*, which is yesterday. It passes.

## Evidence (data/predictions/nba_2026-12-02.json vs nba_2026-12-01.json, read-only, repo code)
- 3 players listed Out in the Dec 2 file but Day-To-Day in the Dec 1 file: Jordan Clarkson, Josh Hart, Yanic Konan Niederhauser. On a 5-line grid (0.5/1.5/2.5/4.5/9.5), **50 of 50** player-market-lines return None for Dec 2, get a Dec 1 probability, and **pass** the Out guard. Example: Clarkson points 0.5+ is served at **0.934** off the Dec 1 file. Before 7:33 AM this returned `prob=None, skip='player listed Out'`.
- Non-Out lines: 40 grid lines that are saturated today also fall back to stale Dec 1 numbers. Example: Taylor Hendricks PRA 4.5 is ~0.995 today and served as Dec 1's 0.94. Jaylen Wells REB 0.5 is ~0.95 today and served as 0.95 from Dec 1.
- Side issue: `app_picks.model_over` keeps its own inline pmf path (`1.0 if k<=0`, no unmask), so the app and the lists now disagree on the same line.

## Reproduction
```
python3 -c "import sys;sys.path.insert(0,'.');from models.v2 import runtime as r;print(r.probabilities('nba','2026-12-02','Jordan Clarkson','player_points',0.5), r.probabilities('nba','2026-12-01','Jordan Clarkson','player_points',0.5))"
# -> None {'over': 0.934..., ...}   top_lists.model_prob loops to the second value
```

## Money at stake
Any ticket built from top lists or captures can now carry a player the model itself lists as Out, ranked on yesterday's numbers. That's the same failure class as the Dec 1 stale-injury finding, reintroduced by the fix for pass 30. Today's NBA slate tips this evening. The live :8787 app gets the change when it reloads; scripts and cron jobs that import top_lists or captures get it immediately.

## Concrete test / fix (Codex Manager)
1. Saturated isn't missing. `runtime.probabilities` should return the dict with `saturated=True` (or raise a distinct sentinel). Callers then **stop** the day loop on a saturated result and serve `prob=None` with a skip reason, with no fallback to an earlier day. Run the Out check on today's file before any fallback.
2. Unit test: Dec 2 file, Jordan Clarkson player_points 0.5 → `top_lists.model_prob` returns `prob=None` with the Out skip, not 0.934. Same for capture_probabilities and capture_alias.
3. Bring app_picks.model_over onto the same rule.
