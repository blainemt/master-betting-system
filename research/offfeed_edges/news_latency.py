"""Shared-feed errors, part A: how fast do prices move after injury/lineup/goalie news? (read-only on data/snapshots.db)
Uses the recorder's own news_event / news_lag tables (written by the recorder; we only READ them).
Output: data/news_lag_slice.parquet (small extract) + results/news_latency.json (descriptive; no betting claims)."""
import sqlite3, json, os, pandas as pd, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); DB = '/workspace/master-betting/data/snapshots.db'
sl = os.path.join(HERE, 'data', 'news_lag_slice.parquet')
if not os.path.exists(sl):
    c = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
    ev = pd.read_sql("select id news_event_id, sport, kind, team, player ev_player, old_status, new_status, source ev_source, first_seen_at from news_event", c)
    rows = []
    for ch in pd.read_sql("select news_event_id, book, player, market, selection, pre_quote_at, first_move_at, seconds, line_move, prob_move, json_extract(payload,'$.commenced') commenced, json_extract(payload,'$.moved') moved from news_lag", c, chunksize=200000):
        rows.append(ch)
    lag = pd.concat(rows).merge(ev, on='news_event_id', how='left')
    lag.to_parquet(sl, index=False)
lag = pd.read_parquet(sl)
lag['is_out'] = lag.new_status.fillna('').str.lower().str.contains('out|scratch|inactive|doubtful')
pre = lag[(lag.commenced != 1)]
out = {}
for (sport, book), g in pre.groupby(['sport', 'book']):
    mv = g[g.moved == 1]; s = mv.seconds.dropna()
    out[f'{sport}|{book}'] = dict(pairs=int(len(g)), events=int(g.news_event_id.nunique()), moved_share=round(float((g.moved == 1).mean()), 3),
        moved_n=int(len(mv)), med_s=None if s.empty else round(float(s.median()), 1), p25_s=None if s.empty else round(float(s.quantile(.25)), 1),
        p75_s=None if s.empty else round(float(s.quantile(.75)), 1), never_moved_share_out_news=round(float((g[g.is_out].moved != 1).mean()), 3) if g.is_out.any() else None)
json.dump(out, open(os.path.join(HERE, 'results', 'news_latency.json'), 'w'), indent=1)
print(pd.DataFrame(out).T.to_string())
