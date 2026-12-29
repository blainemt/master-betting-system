#!/usr/bin/env python3
"""Three-tier close selector (read-only).

Per game and market:
  (a) recorder near-tip row from snapshots.db: latest Pinnacle (else FanDuel)
      fetch at or before tip and within 30 minutes;
  (b) else the latest ESPN post-tip close-tagged row in game_lines.db, but only
      if that sport passed the pairing test (post-tip close ≈ within-30 pregame,
      mean |de-vigged ML diff| <= 0.01);
  (c) else close_select (last close-tagged fetch at or before tip), flagged stale,
      with minutes-before-tip in lead_min.

DBs are opened mode=ro&immutable=1. Nothing is written to them.
Output: research/data_guardian/close_three_tier_<sport>_2026-27.csv

Usage: python3 research/data_guardian/close_three_tier.py
"""
import csv, json, sqlite3, sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from close_select import select_pregame_close, _ts, DB as GAME_LINES
from close_pairing import SPORTS, pair_sport, report as report_pairing, latest_posttip

ROOT = Path(__file__).resolve().parents[2]
SNAP = ROOT / "data" / "snapshots.db"
OUT_DIR = Path(__file__).resolve().parent
MARKETS = ("moneyline", "spread", "total")
SNAP_MARKET = {"ML": "moneyline", "SPREAD": "spread", "TOTAL": "total"}


def _juice_score(price):
    return abs((price if price is not None else 0) - (-110))


def pick_main(rows, market):
    """rows: list of (selection, line, price) at one snapshot. Return dict or None."""
    if market == "moneyline":
        hp = next((p for s, _, p in rows if s == "home"), None)
        ap = next((p for s, _, p in rows if s == "away"), None)
        if hp is None and ap is None:
            return None
        return dict(line=None, home_price=hp, away_price=ap, over_price=None, under_price=None)
    want_a, want_b = ("home", "away") if market == "spread" else ("over", "under")
    side_a = [(ln, pr) for s, ln, pr in rows if s == want_a and ln is not None]
    side_b = {ln: pr for s, ln, pr in rows if s == want_b and ln is not None}
    if not side_a:
        return None

    def key(item):
        ln, pr = item
        other = side_b.get(-ln, side_b.get(ln))
        return (_juice_score(pr) + _juice_score(other), abs(ln))

    ln, pr = min(side_a, key=key)
    other = side_b.get(-ln, side_b.get(ln))
    if market == "spread":
        return dict(line=ln, home_price=pr, away_price=other, over_price=None, under_price=None)
    return dict(line=ln, home_price=None, away_price=None, over_price=pr, under_price=other)


def load_events(sport, season):
    con = sqlite3.connect(f"file:{GAME_LINES}?mode=ro&immutable=1", uri=True)
    ev = {}
    for ek, gd, home, away, eid, completed in con.execute(
        "select event_key,game_date,home,away,source_event_id,completed from game_events "
        "where sport=? and season=?", (sport, season)
    ):
        ev[ek] = dict(event_key=ek, sport=sport, season=season, game_date=gd,
                      home=home, away=away, event_id=eid, completed=completed, tip=None)
    # tip from any close-tagged (or any) notes.start_utc
    for ek, notes, fa in con.execute(
        "select event_key,notes,fetched_at from game_lines where sport=? and season=?",
        (sport, season),
    ):
        if ek not in ev:
            continue
        try:
            n = json.loads(notes or "{}")
        except Exception:
            continue
        if n.get("start_utc"):
            ev[ek]["tip"] = _ts(n["start_utc"])
    con.close()
    return ev


def load_recorder(league):
    """{(event_id, source, market): [(fetched_dt, selection, line, price), ...]}"""
    con = sqlite3.connect(f"file:{SNAP}?mode=ro&immutable=1", uri=True)
    # confirm league exists without a full scan of other tables
    leagues = {r[0] for r in con.execute("select distinct league from event_snapshot")}
    index = defaultdict(list)
    tips = {}
    if league not in leagues:
        con.close()
        return index, tips, False
    for eid, st in con.execute(
        "select event_id,start_utc from event_snapshot where league=?", (league,)
    ):
        tips[eid] = _ts(st)
    for eid, source, market, selection, line, price, fa in con.execute(
        "select event_id,source,market,selection,line,price,fetched_at "
        "from line_snapshot where league=? and source in ('Pinnacle','FanDuel') and player=''",
        (league,),
    ):
        mk = SNAP_MARKET.get(market)
        if not mk:
            continue
        index[(eid, source, mk)].append((_ts(fa), selection, line, price))
    con.close()
    return index, tips, True


def best_recorder(index, event_id, market, tip):
    """Return (source, fetched, lead_min, prices) or None. Pinnacle preferred over FanDuel."""
    if tip is None or not event_id:
        return None
    best = None  # prefer Pinnacle; for a source, latest fetch within the window
    for source in ("Pinnacle", "FanDuel"):
        rows = index.get((event_id, source, market))
        if not rows:
            continue
        # latest fetched_at <= tip
        pre = [r for r in rows if r[0] <= tip]
        if not pre:
            continue
        latest = max(r[0] for r in pre)
        lead = (tip - latest).total_seconds() / 60
        if lead > 30:
            continue
        at = [(s, ln, pr) for fa, s, ln, pr in pre if fa == latest]
        picked = pick_main(at, market)
        if not picked:
            continue
        cand = (source, latest, lead, picked)
        return cand  # Pinnacle tried first; return as soon as one qualifies
    return best


def row_out(meta, market, tier, source, stale, lead_min, fetched, tip, book, prices):
    def iso(d):
        return d.strftime("%Y-%m-%dT%H:%M:%SZ") if d else ""

    return dict(
        event_key=meta["event_key"], sport=meta["sport"], season=meta["season"],
        game_date=meta["game_date"], home=meta["home"], away=meta["away"],
        event_id=meta.get("event_id") or "", market=market, tier=tier, source=source,
        stale=int(bool(stale)),
        lead_min=("" if lead_min is None else round(lead_min, 2)),
        fetched_at=iso(fetched), tip_utc=iso(tip), book=book or "",
        line=prices.get("line") if prices else None,
        home_price=prices.get("home_price") if prices else None,
        away_price=prices.get("away_price") if prices else None,
        over_price=prices.get("over_price") if prices else None,
        under_price=prices.get("under_price") if prices else None,
    )


def build_sport(sport, season, slug, passed, pre, post, events_close):
    ev = load_events(sport, season)
    index, snap_tips, has_league = load_recorder(slug)
    # fill missing tips from snapshots
    for meta in ev.values():
        if meta["tip"] is None and meta.get("event_id") in snap_tips:
            meta["tip"] = snap_tips[meta["event_id"]]
    # also add snapshot-only events? stay with game_events universe (the 2026-27 slate in game_lines)
    rows = []
    counts = defaultdict(int)
    for ek, meta in ev.items():
        tip = meta["tip"]
        for mk in MARKETS:
            rec = best_recorder(index, meta.get("event_id"), mk, tip) if has_league else None
            if rec:
                source, fetched, lead, prices = rec
                rows.append(row_out(meta, mk, "a", f"recorder_{source.lower()}", False, lead, fetched, tip, source, prices))
                counts["a"] += 1
                continue
            q = post.get((ek, mk)) if passed else None
            if q:
                lead = -q["minutes_after_tip"]  # negative = fetched after tip (frozen close)
                prices = dict(line=q["line"], home_price=q["home_price"], away_price=q["away_price"],
                              over_price=q["over_price"], under_price=q["under_price"])
                rows.append(row_out(meta, mk, "b", "espn_posttip_close", False, lead, q["fetched"], q["tip"], q.get("book"), prices))
                counts["b"] += 1
                continue
            p = pre.get((ek, mk))
            if p:
                prices = dict(line=p["line"], home_price=p["home_price"], away_price=p["away_price"],
                              over_price=p["over_price"], under_price=p["under_price"])
                rows.append(row_out(meta, mk, "c", "close_select_stale", True, p["minutes_before_tip"], p["fetched"], p["tip"], p.get("book"), prices))
                counts["c"] += 1
                continue
            rows.append(row_out(meta, mk, "none", "", False, None, None, tip, "", None))
            counts["none"] += 1
    return rows, counts, ev, has_league


COLS = ["event_key", "sport", "season", "game_date", "home", "away", "event_id", "market",
        "tier", "source", "stale", "lead_min", "fetched_at", "tip_utc", "book",
        "line", "home_price", "away_price", "over_price", "under_price"]


def tier_report(sport, season, slug, rows, counts, ev, has_league, passed, n30, mean30, med30):
    n_games = len(ev)
    n_rows = len(rows)
    print(f"\n----- three-tier {sport} {season} ({slug})  games={n_games} rows={n_rows} -----")
    print(f"  pairing passed={passed}  within-30 ML n={n30} mean={mean30} median={med30}")
    print(f"  recorder league present in snapshots.db: {has_league}")
    print(f"  row counts: a={counts['a']}  b={counts['b']}  c={counts['c']}  none={counts['none']}")
    # per-market and per-game
    by_mk = defaultdict(lambda: defaultdict(int))
    by_game = defaultdict(set)
    leads_a, leads_c = [], []
    for r in rows:
        by_mk[r["market"]][r["tier"]] += 1
        if r["tier"] != "none":
            by_game[r["event_key"]].add(r["tier"])
        if r["tier"] == "a" and r["lead_min"] != "":
            leads_a.append(float(r["lead_min"]))
        if r["tier"] == "c" and r["lead_min"] != "":
            leads_c.append(float(r["lead_min"]))
    for mk in MARKETS:
        c = by_mk[mk]
        print(f"    {mk}: a={c['a']} b={c['b']} c={c['c']} none={c['none']}")
    # game-level: all 3 markets same tier
    all_a = all_b = all_c = mixed = no_close = 0
    for ek in ev:
        tiers = by_game.get(ek, set())
        if not tiers:
            no_close += 1
        elif tiers == {"a"}:
            all_a += 1
        elif tiers == {"b"}:
            all_b += 1
        elif tiers == {"c"}:
            all_c += 1
        else:
            mixed += 1
    print(f"  games (all markets same tier): a={all_a} b={all_b} c={all_c} mixed={mixed} none={no_close}")
    if leads_a:
        leads_a.sort()
        print(f"  tier-a lead_min (min before tip): n={len(leads_a)} median={leads_a[len(leads_a)//2]:.1f} max={leads_a[-1]:.1f}")
    if leads_c:
        leads_c.sort()
        print(f"  tier-c lead_min (min before tip, stale): n={len(leads_c)} median={leads_c[len(leads_c)//2]:.1f} max={leads_c[-1]:.1f}")
    return dict(games=n_games, rows=n_rows, counts=dict(counts),
                games_all_a=all_a, games_all_b=all_b, games_all_c=all_c,
                games_mixed=mixed, games_none=no_close, passed=passed)


def main():
    summaries = {}
    for sport, season, slug in SPORTS:
        result, pre, post, _events = pair_sport(sport, season)
        report_pairing(result)
        rows, counts, ev, has_league = build_sport(
            sport, season, slug, result["passed"], pre, post, _events
        )
        path = OUT_DIR / f"close_three_tier_{slug}_2026-27.csv"
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=COLS)
            w.writeheader()
            for r in sorted(rows, key=lambda x: (x["game_date"] or "", x["event_key"], x["market"])):
                w.writerow(r)
        print(f"  wrote {path} ({len(rows)} rows)")
        summaries[slug] = tier_report(
            sport, season, slug, rows, counts, ev, has_league,
            result["passed"], result["n_within30_ml"], result["mean_within30_ml"], result["median_within30_ml"],
        )
    return summaries


if __name__ == "__main__":
    main()
