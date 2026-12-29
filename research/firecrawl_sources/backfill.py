"""Backfill past game days (newest first) so tests can run on games already in our Kalshi/odds data.
Per day: video/podcast picks (cdr-dated search + transcript scrape + JSON picks), news (cdr-dated news search + article scrape
for exact publish meta), social snippets. Skips days already marked done in backfill_done. Respects DAILY_BUDGET.
Usage: python3 backfill.py --sport nba --start 2026-10-21 --end 2026-11-23 [--videos 10 --articles 30]"""
import argparse, datetime as dt, sys
import fc_common as f, collect_video, collect_news, collect_social
ap = argparse.ArgumentParser(); ap.add_argument('--sport', default='nba'); ap.add_argument('--start', required=True); ap.add_argument('--end', required=True)
ap.add_argument('--videos', type=int, default=10); ap.add_argument('--articles', type=int, default=30); ap.add_argument('--parts', default='video,news,social')
a = ap.parse_args(); c = f.db()
c.execute('create table if not exists backfill_done(sport text, day text, part text, done_at text, primary key(sport, day, part))'); c.commit()
d = dt.date.fromisoformat(a.end); s = dt.date.fromisoformat(a.start)
while d >= s:
    for part in a.parts.split(','):
        if c.execute('select 1 from backfill_done where sport=? and day=? and part=?', (a.sport, d.isoformat(), part)).fetchone(): continue
        if f.spent_today() > f.budget() - 150: print('budget reached; stopping', f.spent_today()); sys.exit(0)
        try:
            if part == 'video': collect_video.collect(a.sport, d.isoformat(), a.videos)
            elif part == 'news': collect_news.collect(a.sport, d.isoformat(), a.articles)
            elif part == 'social': collect_social.collect(a.sport, d.isoformat())
        except f.BudgetExceeded as e: print('budget', e); sys.exit(0)
        c.execute('insert or replace into backfill_done values(?,?,?,?)', (a.sport, d.isoformat(), part, f.now_utc())); c.commit()
    d -= dt.timedelta(days=1)
print('backfill complete', a.sport, a.start, a.end)
