#!/usr/bin/env python3
"""Read-only pairing test: close_select pregame pick vs the latest post-tip ESPN close-tagged row.

Pass condition (Blindspots, Dec 4): for pairs whose pregame pick is within 30 min of tip,
mean |de-vigged moneyline home p difference| <= 0.01.

game_lines.db is opened mode=ro&immutable=1. Nothing is written.

Usage: python3 research/data_guardian/close_pairing.py
"""
import json, sqlite3, statistics, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from close_select import select_pregame_close, _ts, DB

SPORTS = (("NBA", 2026, "nba"), ("NHL", 2026, "nhl"), ("CBB", 2027, "ncaab"))


def implied(o):
    if o is None:
        return None
    o = float(o)
    if o == 0:
        return None
    return 100.0 / (o + 100.0) if o > 0 else abs(o) / (abs(o) + 100.0)


def devig_home(hp, ap):
    ih, ia = implied(hp), implied(ap)
    if ih is None or ia is None or ih + ia <= 0:
        return None
    return ih / (ih + ia)


def latest_posttip(sport, season, db=DB):
    con = sqlite3.connect(f"file:{db}?mode=ro&immutable=1", uri=True)
    q = ("select event_key,market,line,home_price,away_price,over_price,under_price,"
         "book_or_source,fetched_at,source,notes from game_lines where sport=? and season=?")
    out = {}
    for ek, mk, line, hp, ap, op, up, book, fa, src, notes in con.execute(q, (sport, season)):
        try:
            n = json.loads(notes or "{}")
        except Exception:
            continue
        if n.get("espn_field") != "close" or not n.get("start_utc"):
            continue
        tip, fetched = _ts(n["start_utc"]), _ts(fa)
        if fetched <= tip:
            continue
        cur = out.get((ek, mk))
        if cur is None or fetched > cur["fetched"]:
            out[(ek, mk)] = dict(
                event_key=ek, market=mk, line=line, home_price=hp, away_price=ap,
                over_price=op, under_price=up, book=book, source=src,
                fetched=fetched, tip=tip,
                minutes_after_tip=(fetched - tip).total_seconds() / 60,
            )
    con.close()
    return out


def _fmt(vals, nd=4):
    if not vals:
        return "n=0"
    v = sorted(vals)
    return (f"n={len(v)} mean={sum(v)/len(v):.{nd}f} median={statistics.median(v):.{nd}f} "
            f"p90={v[min(len(v)-1, int(0.9*len(v)))]:.{nd}f} max={v[-1]:.{nd}f} "
            f">0.05={sum(x > 0.05 for x in v)} zero={sum(x == 0 for x in v)}")


def pair_sport(sport, season):
    events, pre = select_pregame_close(sport, season)
    post = latest_posttip(sport, season)
    result = {"sport": sport, "season": season, "n_games": len(events), "markets": {}}
    for mk in ("moneyline", "spread", "total"):
        diffs, diffs30, afters = [], [], []
        n_pre = n_post = n_pair = identical = 0
        for ek in events:
            p, q = pre.get((ek, mk)), post.get((ek, mk))
            if p:
                n_pre += 1
            if q:
                n_post += 1
            if not (p and q):
                continue
            n_pair += 1
            afters.append(q["minutes_after_tip"])
            same = (p["line"] == q["line"] and p["home_price"] == q["home_price"]
                    and p["away_price"] == q["away_price"] and p["over_price"] == q["over_price"]
                    and p["under_price"] == q["under_price"])
            if same:
                identical += 1
            if mk == "moneyline":
                dp = devig_home(p["home_price"], p["away_price"])
                dq = devig_home(q["home_price"], q["away_price"])
                if dp is None or dq is None:
                    continue
                d = abs(dp - dq)
            else:
                if p["line"] is None or q["line"] is None:
                    continue
                d = abs(float(p["line"]) - float(q["line"]))
            diffs.append(d)
            if p["minutes_before_tip"] <= 30:
                diffs30.append(d)
        mean30 = (sum(diffs30) / len(diffs30)) if diffs30 else None
        passed = mean30 is not None and mean30 <= 0.01 if mk == "moneyline" else None
        result["markets"][mk] = dict(
            n_pregame=n_pre, n_posttip=n_post, n_pairs=n_pair, n_identical=identical,
            n_within30=len(diffs30), mean_within30=mean30, median_within30=(statistics.median(diffs30) if diffs30 else None),
            mean_all=(sum(diffs) / len(diffs) if diffs else None),
            median_all=(statistics.median(diffs) if diffs else None),
            median_hours_after=(statistics.median(afters) / 60 if afters else None),
            pass_ml=passed, diffs30=diffs30, diffs=diffs,
        )
    ml = result["markets"]["moneyline"]
    result["passed"] = bool(ml["n_within30"] and ml["mean_within30"] is not None and ml["mean_within30"] <= 0.01)
    result["n_within30_ml"] = ml["n_within30"]
    result["mean_within30_ml"] = ml["mean_within30"]
    result["median_within30_ml"] = ml["median_within30"]
    return result, pre, post, events


def report(result):
    print(f"\n===== {result['sport']} season {result['season']}: {result['n_games']} games with a close-tagged row =====")
    for mk, m in result["markets"].items():
        print(f"  {mk}: pregame={m['n_pregame']} posttip={m['n_posttip']} pairs={m['n_pairs']} identical(all fields)={m['n_identical']}")
        if m["median_hours_after"] is not None:
            print(f"    post-tip fetch median hours after tip: {m['median_hours_after']:.1f}")
        if mk == "moneyline":
            print(f"    |devig home p| all pairs: {_fmt(m['diffs'])}")
            print(f"    |devig home p| pregame within 30 min: {_fmt(m['diffs30'])}")
            print(f"    PASS (mean<=0.01)? {result['passed']}  (mean={m['mean_within30']}, n={m['n_within30']})")
        else:
            print(f"    |line diff| all pairs: {_fmt(m['diffs'], 2)}")
            print(f"    |line diff| pregame within 30 min: {_fmt(m['diffs30'], 2)}")


def main():
    out = {}
    for sport, season, _slug in SPORTS:
        result, _, _, _ = pair_sport(sport, season)
        report(result)
        out[sport] = result
        # drop raw diffs from the returned summary
        for m in result["markets"].values():
            m.pop("diffs", None)
            m.pop("diffs30", None)
    return out


if __name__ == "__main__":
    main()
