#!/usr/bin/env python3
"""Read-only 'last close-tagged fetch at or before tip' selector for data/game_lines.db.

Rule (proposed replacement for 'latest espn_field==close row'):
  for each (event_key, market) keep the close-tagged row (notes.espn_field == 'close')
  with the greatest fetched_at that is <= tip (notes.start_utc).  Games with no such
  row have NO pregame close (they must not fall back to a post-tip retrospective row).

The DB is opened with sqlite3 URI mode=ro&immutable=1; nothing is written.
Usage:  python3 research/data_guardian/close_select.py [--sport NBA] [--season 2026] [--json out.json]
Import: from close_select import select_pregame_close
"""
import argparse, json, sqlite3, statistics
from datetime import datetime, timezone
from pathlib import Path

DB = Path(__file__).resolve().parents[2] / "data" / "game_lines.db"


def _ts(s):
    s = s.replace("Z", "+00:00")
    d = datetime.fromisoformat(s)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def select_pregame_close(sport="NBA", season=2026, db=DB):
    """Return (events, picks). events: {event_key: {tip, n_close_rows}}.
    picks: {(event_key, market): dict(row..., minutes_before_tip)} for pregame closes only."""
    con = sqlite3.connect(f"file:{db}?mode=ro&immutable=1", uri=True)
    q = ("select event_key,market,line,home_price,away_price,over_price,under_price,book_or_source,"
         "fetched_at,source,notes from game_lines where sport=? and season=?")
    events, picks = {}, {}
    for (ek, mk, line, hp, ap, op, up, book, fa, src, notes) in con.execute(q, (sport, season)):
        try:
            n = json.loads(notes or "{}")
        except Exception:
            continue
        if n.get("espn_field") != "close" or not n.get("start_utc"):
            continue
        tip, fetched = _ts(n["start_utc"]), _ts(fa)
        ev = events.setdefault(ek, {"tip": tip, "n_close_rows": 0})
        ev["n_close_rows"] += 1
        if fetched > tip:
            continue
        mins = (tip - fetched).total_seconds() / 60
        cur = picks.get((ek, mk))
        if cur is None or fetched > cur["fetched"]:
            picks[(ek, mk)] = dict(event_key=ek, market=mk, line=line, home_price=hp, away_price=ap,
                                   over_price=op, under_price=up, book=book, fetched=fetched,
                                   tip=tip, minutes_before_tip=mins, source=src)
    con.close()
    return events, picks


def _dist(v):
    if not v:
        return "n=0"
    v = sorted(v)
    q = lambda p: v[min(len(v) - 1, int(p * len(v)))]
    return (f"n={len(v)} min={v[0]:.1f} p25={q(.25):.1f} median={statistics.median(v):.1f} "
            f"p75={q(.75):.1f} p90={q(.9):.1f} max={v[-1]:.1f}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sport", default="NBA")
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--json")
    a = ap.parse_args()
    events, picks = select_pregame_close(a.sport, a.season)
    N = len(events)
    print(f"{a.sport} season {a.season}: {N} games with an ESPN close-tagged row")
    per_game = {}
    for (ek, mk), p in picks.items():
        per_game.setdefault(ek, {})[mk] = p
    have_any = len(per_game)
    have_all = sum(1 for g in per_game.values() if {"spread", "total", "moneyline"} <= set(g))
    print(f"games with a pregame close (any market): {have_any}/{N}; all 3 markets: {have_all}/{N}; none: {N-have_any}")
    for mk in ("spread", "total", "moneyline"):
        m = [p["minutes_before_tip"] for (e, k), p in picks.items() if k == mk]
        print(f"  {mk:9s} pregame close {len(m)}/{N}; minutes before tip: {_dist(m)}")
    game_min = [min(p["minutes_before_tip"] for p in g.values()) for g in per_game.values()]
    print(f"  game-level (worst market) minutes before tip: {_dist(game_min)}")
    for thr in (15, 30, 60, 120, 360):
        print(f"  games with all selected rows within {thr:>3d} min of tip: {sum(1 for x in game_min if x <= thr)}/{N}")
    if a.json:
        out = {f"{ek}|{mk}": {**{k: v for k, v in p.items() if k not in ('fetched', 'tip')},
                              "fetched_at": p["fetched"].isoformat(), "tip": p["tip"].isoformat()}
               for (ek, mk), p in picks.items()}
        Path(a.json).write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
