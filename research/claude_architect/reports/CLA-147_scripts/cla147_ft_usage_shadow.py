#!/usr/bin/env python3
"""CLA-147 shadow logger: opponent free-throw allowance, player foul rate and usage twins.

PROTOTYPE. Never executed in the worker session (Python was refused there); run
`python3 cla147_ft_usage_shadow.py --selftest` before any other use.

Research only. Reads ESPN NBA summary JSON files (box scores) and a list of
candidate legs; writes one JSONL shadow row per leg. It opens no SQLite file,
places nothing, and changes no production gate. Every feature uses games with a
slate date strictly before the leg's slate date.

Input legs JSONL, one object per line:
  {"ticker": str, "player": str, "team": "POR", "opp": "UTAH", "date": "2026-12-27",
   "market": "player_points", "side": "yes", "thr": 20, "ask": 0.93, "bid": 0.91}
Team codes are ESPN abbreviations (GS, NO, NY, SA, UTAH, WSH).
"""
from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import math
import re
import sys
from collections import defaultdict

MIN_PLAYER_GAMES = 8      # prior games played before a feature row exists
MIN_TEAM_GAMES = 8        # prior opponent games
WINDOW = 20               # last games played
STINGY_ID = 0.95          # opponent free-throw allowance index below this = "stingy"
SOFT_ID = 1.10            # index at or above this = "soft"
FT_DEP_HIGH = 1.3         # free-throw share of points / 0.17
PF36_HIGH = 4.0
MAX_WIDTH = 0.05          # quotes 5c+ wide are not scored against the ask
LEAGUE_PSA = 1.149        # points per shot attempt (FGA + 0.44 FTA), 2026-27 to Dec 25
PSA_PRIOR = 100.0         # shot attempts of shrinkage toward the league value


def norm(name: str) -> str:
    return re.sub(r"[^a-z]", "", name.lower())


def slate_date(iso_utc: str) -> str:
    """Tip time (UTC, minute resolution) minus 10 hours, as a date string."""
    t = dt.datetime.strptime(iso_utc[:16], "%Y-%m-%dT%H:%M")
    return (t - dt.timedelta(hours=10)).strftime("%Y-%m-%d")


def _num(x, default=0.0):
    try:
        return float(x)
    except (TypeError, ValueError):
        return default


def load_games(summary_glob: str):
    """Return (team_games, player_games) from ESPN summary files.

    team_games[team]   -> list of {sd, o: own box sums, d: opponent box sums}
    player_games[key]  -> list of {sd, team, min, pts, fga, fta, ftm, tov, pf, pu, ud}
    """
    team_games = defaultdict(list)
    player_games = defaultdict(list)
    for path in sorted(glob.glob(summary_glob)):
        if path.endswith(".receipt.json"):
            continue
        try:
            with open(path, "r", encoding="utf-8") as fh:
                doc = json.load(fh)
        except (OSError, ValueError):
            continue
        try:
            comp = doc["header"]["competitions"][0]
            sd = slate_date(comp["date"])
            groups = doc["boxscore"]["players"]
        except (KeyError, IndexError, TypeError, ValueError):
            continue
        per_team = {}
        for grp in groups:
            team = grp["team"]["abbreviation"]
            stats = grp["statistics"][0]
            names = stats["names"]
            ix = {n: i for i, n in enumerate(names)}
            rows = []
            for a in stats.get("athletes", []):
                st = a.get("stats") or []
                if not st:
                    continue

                def g(k):
                    return st[ix[k]] if k in ix and ix[k] < len(st) else "0"

                def split(k, j):
                    parts = str(g(k)).split("-")
                    return _num(parts[j]) if len(parts) == 2 else 0.0

                row = {
                    "name": a["athlete"]["displayName"], "id": a["athlete"]["id"],
                    "min": _num(g("MIN")), "pts": _num(g("PTS")), "tov": _num(g("TO")),
                    "pf": _num(g("PF")), "fga": split("FG", 1), "ftm": split("FT", 0),
                    "fta": split("FT", 1),
                }
                rows.append(row)
            tot = {k: sum(r[k] for r in rows) for k in ("fga", "fta", "ftm", "tov", "pf", "min")}
            per_team[team] = (rows, tot)
        if len(per_team) != 2:
            continue
        (ta, (ra, oa)), (tb, (rb, ob)) = per_team.items()
        team_games[ta].append({"sd": sd, "o": oa, "d": ob})
        team_games[tb].append({"sd": sd, "o": ob, "d": oa})
        for team, rows, tot in ((ta, ra, oa), (tb, rb, ob)):
            tpu = tot["fga"] + 0.44 * tot["fta"] + tot["tov"]
            for r in rows:
                if r["min"] <= 0 or tot["min"] <= 0:
                    continue
                player_games[norm(r["name"])].append({
                    "sd": sd, "team": team, "id": r["id"], "min": r["min"], "pts": r["pts"],
                    "fga": r["fga"], "fta": r["fta"], "ftm": r["ftm"], "tov": r["tov"],
                    "pf": r["pf"], "pu": r["fga"] + 0.44 * r["fta"] + r["tov"],
                    "ud": r["min"] * tpu / (tot["min"] / 5.0),
                })
    for v in team_games.values():
        v.sort(key=lambda r: r["sd"])
    for v in player_games.values():
        v.sort(key=lambda r: r["sd"])
    return team_games, player_games


def league_fta_rate(team_games, date: str):
    fta = fga = 0.0
    for rows in team_games.values():
        for r in rows:
            if r["sd"] < date:
                fta += r["o"]["fta"]
                fga += r["o"]["fga"]
    return fta / fga if fga > 0 else None


def features(team_games, player_games, player: str, opp: str, date: str):
    """As-of features for one player-date, or None when history is too thin."""
    hist = [r for r in player_games.get(norm(player), []) if r["sd"] < date]
    opp_hist = [r for r in team_games.get(opp, []) if r["sd"] < date]
    la = league_fta_rate(team_games, date)
    if len(hist) < MIN_PLAYER_GAMES or len(opp_hist) < MIN_TEAM_GAMES or not la:
        return None
    w = hist[-WINDOW:]

    def s(rows, k):
        return sum(r[k] for r in rows)

    d_fga = sum(r["d"]["fga"] for r in opp_hist)
    o_fga = sum(r["o"]["fga"] for r in opp_hist)
    if d_fga <= 0 or o_fga <= 0:
        return None
    i_d = (sum(r["d"]["fta"] for r in opp_hist) / d_fga) / la   # opponent allows
    i_o = (sum(r["o"]["fta"] for r in opp_hist) / o_fga) / la   # opponent draws
    pts_w = s(w, "pts")
    mu = pts_w / len(w)
    usg_games = [r["pu"] / r["ud"] for r in w if r["ud"] > 0]
    usg = s(w, "pu") / max(s(w, "ud"), 1.0)
    ucv = None
    if len(usg_games) > 2:
        m = sum(usg_games) / len(usg_games)
        if m > 0:
            var = sum((x - m) ** 2 for x in usg_games) / (len(usg_games) - 1)
            ucv = math.sqrt(var) / m
    psa = (s(hist, "pts") + LEAGUE_PSA * PSA_PRIOR) / (s(hist, "fga") + 0.44 * s(hist, "fta") + PSA_PRIOR)
    mu_usage = (s(w, "fga") + 0.44 * s(w, "fta")) / len(w) * psa
    return {
        "n_player_games": len(hist), "n_opp_games": len(opp_hist),
        "opp_ft_allow_idx": round(i_d, 4), "opp_ft_draw_idx": round(i_o, 4),
        "ft_dep": round((s(w, "ftm") / max(pts_w, 1.0)) / 0.17, 4),
        "pf36": round(s(w, "pf") * 36.0 / max(s(w, "min"), 1.0), 3),
        "usage_twin": round(usg, 4), "usage_cv": None if ucv is None else round(ucv, 4),
        "mean_pts_l20": round(mu, 3), "mean_pts_usage": round(mu_usage, 3),
        "mean_min_l20": round(s(w, "min") / len(w), 2),
    }


def flags(f: dict, market: str, side: str) -> dict:
    pts = market == "player_points"
    return {
        "F1_stingy_ft_floor": bool(pts and side == "yes" and f["opp_ft_allow_idx"] < STINGY_ID),
        "F2_soft_ft_ceiling": bool(pts and side == "no" and f["opp_ft_allow_idx"] >= SOFT_ID
                                   and f["ft_dep"] >= FT_DEP_HIGH),
        "F3_high_foul_points": bool(pts and f["pf36"] >= PF36_HIGH),
        "F4_foul_trouble_matchup": bool(side == "yes" and f["pf36"] >= PF36_HIGH
                                        and f["opp_ft_draw_idx"] >= 1.05),
    }


def shadow_row(leg: dict, f, now_iso: str) -> dict:
    width = None
    if leg.get("ask") is not None and leg.get("bid") is not None:
        width = round(leg["ask"] - leg["bid"], 4)
    row = {
        "schema": "cla147.shadow.v1", "logged_at": now_iso, "ticker": leg.get("ticker"),
        "date": leg["date"], "player": leg["player"], "team": leg.get("team"), "opp": leg["opp"],
        "market": leg["market"], "side": leg["side"], "thr": leg.get("thr"),
        "ask": leg.get("ask"), "bid": leg.get("bid"), "width": width,
        "scoreable": bool(width is not None and width < MAX_WIDTH),
        "is_prot": bool(leg.get("ticker") and "PROT" in leg["ticker"]),
        "features": f, "flags": None, "action": "log_only", "result": None,
    }
    if f is not None:
        row["flags"] = flags(f, leg["market"], leg["side"])
    return row


def selftest() -> int:
    tg = defaultdict(list)
    pg = defaultdict(list)
    for i in range(10):
        sd = "2026-11-%02d" % (i + 1)
        tg["AAA"].append({"sd": sd, "o": {"fga": 88, "fta": 22, "ftm": 17, "tov": 14, "pf": 20, "min": 240},
                          "d": {"fga": 90, "fta": 18, "ftm": 14, "tov": 13, "pf": 22, "min": 240}})
        tg["BBB"].append({"sd": sd, "o": {"fga": 90, "fta": 30, "ftm": 23, "tov": 13, "pf": 22, "min": 240},
                          "d": {"fga": 88, "fta": 30, "ftm": 23, "tov": 14, "pf": 20, "min": 240}})
        pg[norm("Test Player")].append({"sd": sd, "team": "BBB", "id": "1", "min": 34, "pts": 24, "fga": 17,
                                        "fta": 7, "ftm": 6, "tov": 3, "pf": 2, "pu": 17 + 0.44 * 7 + 3,
                                        "ud": 34 * (90 + 0.44 * 30 + 13) / 48.0})
    f = features(tg, pg, "Test Player", "AAA", "2026-11-11")
    assert f is not None
    # league rate = (22+30)/(88+90); AAA allows 18/90
    la = 52.0 / 178.0
    assert abs(f["opp_ft_allow_idx"] - (18.0 / 90.0) / la) < 1e-3, f
    assert f["opp_ft_allow_idx"] < STINGY_ID
    assert abs(f["pf36"] - 2 * 36.0 / 34.0) < 1e-3
    assert abs(f["usage_twin"] - (17 + 0.44 * 7 + 3) / (34 * (90 + 0.44 * 30 + 13) / 48.0)) < 1e-3
    # point-in-time guard: a leg dated on the last game day must not see that game
    f_same_day = features(tg, pg, "Test Player", "AAA", "2026-11-10")
    assert f_same_day["n_player_games"] == 9 and f_same_day["n_opp_games"] == 9
    assert features(tg, pg, "Test Player", "AAA", "2026-11-05") is None  # under 8 games
    fl = flags(f, "player_points", "yes")
    assert fl["F1_stingy_ft_floor"] and not fl["F3_high_foul_points"]
    row = shadow_row({"ticker": "KXNBAPTSPROT-X", "player": "Test Player", "team": "BBB", "opp": "AAA",
                      "date": "2026-11-11", "market": "player_points", "side": "yes", "thr": 15,
                      "ask": 0.93, "bid": 0.91}, f, "2026-11-11T10:00:00-08:00")
    assert row["scoreable"] and row["is_prot"] and row["action"] == "log_only"
    print("selftest ok")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--summaries", default="data/raw/nba_v2/summary/*.json")
    ap.add_argument("--legs", help="JSONL of candidate legs")
    ap.add_argument("--out", help="shadow JSONL to append to (default stdout)")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if not args.legs:
        ap.error("--legs is required unless --selftest")
    team_games, player_games = load_games(args.summaries)
    now_iso = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    out = open(args.out, "a", encoding="utf-8") if args.out else sys.stdout
    try:
        with open(args.legs, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                leg = json.loads(line)
                f = features(team_games, player_games, leg["player"], leg["opp"], leg["date"])
                out.write(json.dumps(shadow_row(leg, f, now_iso), sort_keys=True) + "\n")
    finally:
        if args.out:
            out.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
