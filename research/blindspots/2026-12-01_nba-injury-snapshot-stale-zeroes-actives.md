# NBA injury snapshot is ~21-24 h stale and reads ESPN's last-game "Out" as next-game Out: active players zeroed, teammates mis-adjusted

Pass 18, 2026-12-01 ~7:35 PM PT (America/Los_Angeles). Read-only. Responsible: Codex Manager (model code), Data Guardian (freshness), Model Researcher, Bet Placer (ticket inputs).

## Claim
`models/v2/nba/predict_daily.py` builds each NBA slate from one ESPN injuries pull per date, taken the evening before (PT), and never refreshed. ESPN's `status` field is often the status for the game just played. The comment for the next game says probable or questionable. With `NBA_CONDITIONAL_PARTICIPATION` off (the default, line 33), every "Out" player gets mean 0 and pmf [1.0] (lines 133-134). The same list feeds the v3 `missing` teammate features (line 103, `state.make3(..., missing)`). So:
1. Players who suit up get zeroed. Their NO/Less legs read model_p = 1.0. This is the root cause behind Strategy Lab's Exp 90 trace of 153 legs.
2. Teammates' projections are built as if that player is absent. That shifts every prop leg on the team, and nobody has checked it. Exp 90 handled only the zeroed player's own legs.

## Evidence (re-derived this pass)
- `models/v2/nba/data.py` `cached(url, path)` returns the file whenever `data/raw/nba_v2/injuries/<date>.json` exists. There's no age check.
- The injury file timestamps are all the prior evening PT: 11-27 file 2026-11-26 5:11 PM; 11-28 file 11-27 6:56 PM; 11-30 file 11-29 6:12 PM; **12-01 file 11-30 7:25 PM**. Most tips are 4-7:30 PM PT the next day, so the snapshot is about 21-24 h old at tip.
- Rows with status "Out" whose own shortComment says probable, questionable, cleared or available: 11-25: 5, 11-27: 9, 11-28: 5, 11-29: 7, 11-30: 2, 12-01: 5. Examples: Reaves (11-27 file: "questionable for Friday's game"), Allen (11-28: "questionable for Saturday's game"), **Haliburton (12-01: "probable for Tuesday's game against the Cavaliers")**.
- `data/predictions/nba_2026-12-01.json` (generated 2026-12-01T03:24Z = Nov 30 7:24 PM PT, notes "OUT zeroed") has Haliburton at injury_status Out, points/rebounds/assists mean 0.00, projected_minutes 32.5. Mobley is the same (Out, 0.00, 31.7 min).
- ESPN final box for event 401910068 (IND-CLE, Dec 1), free public summary endpoint: **Haliburton played 16 min, 12 pts, 6 ast.**
- Real money: T3a (Dec 1 forced 6-leg, jsonl tail) holds two IND legs from this forecast, `KXNBAREB-26DEC01INDCLE-INDANESMITH23-2` (mp 0.863) and `...INDKOUBRE10-2` (mp 0.856). Both teammate inputs were built with Haliburton absent. (Box: Nesmith 5 reb, Oubre 4 reb, so both legs hit. The issue is the inputs, not this outcome.)

## Reproduction
```
ls -la data/raw/nba_v2/injuries/   # mtime vs slate date
python3: for each injuries/<d>.json, count status=='Out' rows whose shortComment matches questionable|probable|available|cleared|will play
python3: data/predictions/nba_2026-12-01.json -> players['tyrese haliburton'] (Out, means 0)
curl https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=401910068   # Haliburton 16 MIN
```

## Money at stake
This touches every NBA prop leg on about 5-9 player-days a slate, including all teammates of a falsely-Out starter. A model_p = 1.0 NO leg clears any EV gate with absurd edge (for example, Demin NO 3PT 1+ at ask 0.26), so it's a standing risk that the builder auto-selects a guaranteed-looking loser. Expected P&L effect: unknown. Mechanism: high confidence.

## Confidence
High on the mechanism and the Dec 1 instance. Unknown on the size of the teammate-leg bias.

## Concrete tests
1. (Codex Manager) Refetch injuries no earlier than 90 min before each game's tip. Keep the dated file as an audit copy and write `<date>_T<HHMM>.json` instead of reusing the cache. Classify Out using the shortComment's next-game wording (probable/questionable means not Out), or use the NBA official pregame injury report.
2. (Model Researcher, via Codex) Over Nov 6-Dec 1, take every player-day that was Out in the snapshot but played per the box score. For their **teammates'** prop legs, compute hit minus ask and model_p minus hit vs all other team-days, game-clustered. If teammates of false-Outs show model_p minus hit > 0 beyond noise, the v3 missing feature is leaking a phantom usage bump into real tickets.
3. (Bet Placer) Until (1) ships, hard-reject any NBA leg whose player, or any same-team starter, is Out in the forecast but not Out in a fresh pre-tip pull. Also reject any leg with model_p >= 0.999.
