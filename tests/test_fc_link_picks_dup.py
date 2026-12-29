"""Bugs Dec 9 2026: collect_video.link_picks must not crash when linking a pick duplicates an already-linked one."""
import sqlite3, sys, types
from pathlib import Path

D = Path(__file__).resolve().parents[1] / 'research/firecrawl_sources'


def test_link_picks_dup_does_not_raise(monkeypatch):
    sys.path.insert(0, str(D))
    import collect_video as cv
    fake = types.SimpleNamespace(index=lambda c, s: ({'lal': 'LAL'}, {}, None, None), fold=lambda x: x,
                                 games_for=lambda c, s, t, k: [('G1', '2026-12-08T03:00:00Z')], to_dt=lambda x: x)
    monkeypatch.setattr(cv, 'mapper', fake)
    c = sqlite3.connect(':memory:')
    c.execute('''CREATE TABLE picks(doc_id text, sport text, game_key text, source text, picker text, market text, selection text, line real,
      publish_time text, scrape_time text, tip_time text, published_before_tip int, raw text,
      primary key(doc_id, game_key, market, selection, picker))''')
    row = ('d1', 'nba', None, 's', 'p', 'ml', 'LAL|win', None, '2026-12-07T20:00:00Z', 'x', None, None, '{}')
    c.execute('insert into picks values(?,?,?,?,?,?,?,?,?,?,?,?,?)', row[:2] + ('G1',) + row[3:])  # already linked
    c.execute('insert into picks values(?,?,?,?,?,?,?,?,?,?,?,?,?)', row)                         # same pick, unlinked
    c.execute('insert into picks values(?,?,?,?,?,?,?,?,?,?,?,?,?)', ('d2',) + row[1:])            # new pick, unlinked
    cv.link_picks(c)
    got = dict(((d, gk), 1) for d, gk in c.execute('select doc_id, game_key from picks'))
    assert ('d2', 'G1') in got  # linked and committed despite the duplicate
