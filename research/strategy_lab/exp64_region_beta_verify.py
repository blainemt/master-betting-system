#!/usr/bin/env python3
"""Exp 64: independent re-count (NOT Ideas Bot's analyze_pbp.py) of the 2021-25 nflverse numbers quoted in
research/ideas/region_beta_2026-12-01/PREREG_SL.md, plus a read-only feasibility scan of stamped Kalshi NFL alt / live asks.
PAPER / READ-ONLY. No fitting, no Kalshi scoring, no outcomes of 2026 games read. nflverse PBP CC BY 4.0.
Definitions (mine, written before running): REG season only; final margin = |home_score - away_score| at the game's last play
(columns home_score/away_score, constant within game). Late = (qtr == 4 and game_seconds_remaining <= 480) or qtr == 5.
Trailing 4th down: down == 4, score_differential (posteam) in [-3,-1] / [-6,-4] / [-8,-7]; decision go = play_type in {pass, run},
fg = field_goal, punt = punt; anything else (no_play, kneel, spike, penalty-only) excluded.
Kalshi scan: data/master.db table quotes (mode=ro, PRAGMA query_only=ON), book 'Kalshi', league nfl; counts and stamp timing only.
"""
import os, json, sqlite3, collections, datetime as dt, statistics as st
import pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
RB = os.path.join(R, 'research/ideas/region_beta_2026-12-01'); DC = os.path.join(R, 'research/ideas/data_dig/clean')
paths = {y: os.path.join(RB, f'data/play_by_play_{y}.parquet') for y in (2021, 2022, 2023, 2024)}; paths[2025] = os.path.join(DC, 'nfl_play_by_play_2025.parquet')
cols = ['game_id', 'season_type', 'qtr', 'game_seconds_remaining', 'down', 'play_type', 'score_differential', 'home_score', 'away_score']
D = pd.concat([pd.read_parquet(p, columns=cols).assign(season=y) for y, p in paths.items()]); D = D[D.season_type == 'REG']
G = D.groupby('game_id')[['home_score', 'away_score']].last(); m = (G.home_score - G.away_score).abs(); n = len(G)
quoted = {3: (199, .1464), 4: (69, .0508), 6: (93, .0684), 7: (105, .0773), 8: (59, .0434), 1: (67, .0493), 2: (72, .0530), 5: (59, .0434)}
margins = {k: dict(mine=int((m == k).sum()), quoted=v[0], match=int((m == k).sum()) == v[0]) for k, v in quoted.items()}
L = D[((D.qtr == 4) & (D.game_seconds_remaining <= 480)) | (D.qtr == 5)]; F = L[L.down == 4].copy()
F['dec'] = F.play_type.map({'pass': 'go', 'run': 'go', 'field_goal': 'fg', 'punt': 'punt'}); F = F[F.dec.notna()]
def bucket(d):
    d = -d
    return '1-3' if 1 <= d <= 3 else ('4-6' if 4 <= d <= 6 else ('7-8' if 7 <= d <= 8 else None))
F['b'] = F.score_differential.map(bucket); T = F[F.b.notna()]
q102 = {'1-3': (120, 340), '4-6': (163, 225), '7-8': (159, 233)}
go = {b: dict(mine=f"{int((T[T.b == b].dec == 'go').sum())}/{int((T.b == b).sum())}", quoted=f'{q102[b][0]}/{q102[b][1]}',
              mine_rate=round(float((T[T.b == b].dec == 'go').mean()), 3)) for b in q102}
# Kalshi scan (read-only)
c = sqlite3.connect(f"file:{os.path.join(R, 'data/master.db')}?mode=ro", uri=True); c.execute('PRAGMA query_only=ON')
P = lambda s: dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
summ = c.execute("select market, count(*), sum(pregame), min(fetched_at), max(fetched_at), count(distinct event_id) from quotes where league in ('nfl','NFL') and book='Kalshi' and market in ('ML','SPREAD','TOTAL') group by market").fetchall()
evs = c.execute("select event_id, start_utc from events where event_id in (select distinct event_id from quotes where league in ('nfl','NFL') and book='Kalshi' and market='SPREAD')").fetchall()
pre = []
for ev, su in evs:
    S = P(su); st_ = [P(fa) for (fa,) in c.execute("select distinct fetched_at from quotes where event_id=? and book='Kalshi' and market='SPREAD' and pregame=1", (ev,))]
    ok = [t for t in st_ if t <= S - dt.timedelta(minutes=15)]
    if not ok: continue
    last = max(ok).isoformat(); fa = [x for (x,) in c.execute("select distinct fetched_at from quotes where event_id=? and book='Kalshi' and market='SPREAD' and pregame=1", (ev,)) if P(x) == max(ok)][0]
    rows = c.execute("select line, ask from quotes where event_id=? and book='Kalshi' and market='SPREAD' and fetched_at=?", (ev, fa)).fetchall()
    pre.append(dict(event=ev, start=su, gap_min=round((S - max(ok)).total_seconds() / 60, 1), n_rungs=len(rows), n_core_with_ask=sum(1 for l, a in rows if a and abs(l) in (1.5, 2.5, 3.5, 4.5, 5.5, 6.5, 7.5, 8.5)),
                    ask_field=any(a for _, a in rows)))
live = collections.Counter(); lev = collections.defaultdict(set)
for ev, mk, fa in c.execute("select distinct event_id, market, fetched_at from quotes where league in ('nfl','NFL') and book='Kalshi' and market in ('ML','SPREAD','TOTAL') and pregame=0"):
    lev[(ev, mk)].add(fa)
withask = [p for p in pre if p['ask_field'] and p['n_core_with_ask'] >= 16 and p['gap_min'] <= 120]
OUT = dict(n_games_2021_25_REG=n, margins=margins, trailing_4th_go_late8=go,
           kalshi=dict(summary=[dict(market=a, rows=b, pregame_rows=cnt, first=f, last=l, events=e) for a, b, cnt, f, l, e in summ],
                       pregame_events=len(pre), events_with_ask_field=sum(p['ask_field'] for p in pre),
                       events_ask_field_core16_within120m=len(withask), slate_dates_of_those=len({p['start'][:10] for p in withask}),
                       those_start_after_2026_12_01_0306PT=sum(P(p['start']) > P('2026-12-01T11:06:00+00:00') for p in withask),
                       median_gap_min=st.median([p['gap_min'] for p in withask]) if withask else None,
                       live_events={mk: sum(1 for (e, m_) in lev if m_ == mk) for mk in ('ML', 'SPREAD', 'TOTAL')},
                       live_max_stamps_per_event_market=max((len(v) for v in lev.values()), default=0),
                       live_total_stamps={mk: sum(len(v) for (e, m_), v in lev.items() if m_ == mk) for mk in ('ML', 'SPREAD', 'TOTAL')}),
           pregame_events=pre)
json.dump(OUT, open(os.path.join(H, 'exp64_region_beta_verify.json'), 'w'), indent=1, default=str)
print(json.dumps({k: v for k, v in OUT.items() if k != 'pregame_events'}, indent=1, default=str))
