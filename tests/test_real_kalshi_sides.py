import sqlite3, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from models import real_kalshi as rk


def db():
    c = sqlite3.connect(':memory:'); c.row_factory = sqlite3.Row
    c.execute('CREATE TABLE events(event_id, league, home_abbr, away_abbr, start_utc)')
    c.execute("INSERT INTO events VALUES('n1','nhl','NSH','WSH','2026-10-30T00:00:00+00:00')")
    c.execute("INSERT INTO events VALUES('f1','nfl','GB','CAR','2026-10-30T00:15:00+00:00')")
    return c


def test_no_side_goal_prop_is_under():
    r = rk.normalized_leg(db(), dict(ticker='KXNHLGOAL-26OCT29WSHNSH-NSHMWOOD71-1', side='no', who='Matthew Wood', strike='1+', yes_ask=.86))
    assert (r['market'], r['selection'], r['line'], r['event_id']) == ('PROP:player_goals', 'under', .5, 'n1')


def test_wsh_raw_abbr_and_no_spread():
    r = rk.normalized_leg(db(), dict(ticker='KXNHLSPREAD-26OCT29WSHNSH-WSH3', side='no', yes_ask=.81))
    assert (r['market'], r['selection'], r['line']) == ('SPREAD', 'home', 2.5)


def test_nfl_receptions():
    r = rk.normalized_leg(db(), dict(ticker='KXNFLREC-26OCT29CARGB-GBCWATSON9-2', who='Christian Watson', strike='2+', yes_ask=.93))
    assert (r['market'], r['selection'], r['line']) == ('PROP:player_receptions', 'over', 1.5)
