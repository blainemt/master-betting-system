#!/usr/bin/env python3
"""CLA-141 prototype: wide-open 3PA twin (play-by-play) shadow features.

STATUS: PROTOTYPE. NEVER EXECUTED in the CLA-141 session (Python was refused in the
runner; every number in the report came from the jq programs in README.md).
Run `python3 cla141_wide_open_twin_shadow.py --selftest` before any other use.

What it does
------------
1. Reads ESPN NBA summaries (data/raw/nba_v2/summary/*.json), read-only.
2. Classifies every three-point attempt:
     set     : type.text in {"Jump Shot", "Jump Shot Bank"}      (catch-and-shoot twin)
     pullup  : type.text matches Pullup | Step Back
     heave   : type.text matches Heave | No Shot                  (dropped everywhere)
     corner  : coordinate.y <= 10
     trans   : previous play is a defensive rebound by the shooting team, or a turnover
               by the other team, same period, <= 7 game-clock seconds earlier
     kick    : previous play is an offensive rebound by the shooting team, <= 5 s earlier
     strict  : set and (corner or trans or kick)
3. Builds strictly-prior (date < slate date) features per player and per opponent.
4. Writes one shadow row per (slate_date, player) to JSONL. It never writes a
   probability, never talks to a gate, never opens a database, never touches the network.

This is NOT tracking data. The true field (NBA Stats leaguedashplayerptshot,
CloseDefDistRange = "6+ Feet - Wide Open") is not on disk. See report section 2.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone

SUMMARY_GLOB = "data/raw/nba_v2/summary/*.json"
SCHEMA_VERSION = "cla141.wo3_twin.v1"

# Shrinkage constants (report section 3.2)
K_SHARE_ATT = 10.0     # pseudo 3PA at the league share
K_RATE_MIN = 100.0     # pseudo minutes at the league per-minute rate
K_TEAM_GAMES = 5.0     # pseudo team-games at the league per-game mean
K_TEAM_SHARE_ATT = 100.0

RE_PULL = re.compile(r"Pullup|Step Back")
RE_DROP = re.compile(r"Heave|No Shot")
SET_TYPES = {"Jump Shot", "Jump Shot Bank"}


def clock_seconds(play: dict) -> float:
    v = (play.get("clock") or {}).get("displayValue") or "0"
    if ":" in v:
        m, s = v.split(":", 1)
        return float(m) * 60.0 + float(s)
    try:
        return float(v)
    except ValueError:
        return 0.0


def et_date(iso_utc: str) -> str:
    """ESPN header date (UTC) -> US Eastern calendar date, fixed -5h like CLA-067."""
    dt = datetime.strptime(iso_utc[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
    return (dt - timedelta(hours=5)).strftime("%Y-%m-%d")


def classify_shots(summary: dict) -> list[dict]:
    plays = summary.get("plays") or []
    out = []
    for i, p in enumerate(plays):
        if not p.get("shootingPlay") or p.get("pointsAttempted") != 3:
            continue
        parts = p.get("participants") or []
        pid = ((parts[0].get("athlete") or {}).get("id")) if parts else None
        if pid is None:
            continue
        ttxt = (p.get("type") or {}).get("text") or ""
        if RE_DROP.search(ttxt):
            continue
        tm = (p.get("team") or {}).get("id")
        prev = plays[i - 1] if i > 0 else None
        trans = kick = False
        if prev is not None and (prev.get("period") or {}).get("number") == (p.get("period") or {}).get("number"):
            dt = clock_seconds(prev) - clock_seconds(p)
            ptxt = (prev.get("type") or {}).get("text") or ""
            ptm = (prev.get("team") or {}).get("id")
            if "Defensive Rebound" in ptxt and ptm == tm and dt <= 7:
                trans = True
            elif "Turnover" in ptxt and ptm != tm and dt <= 7:
                trans = True
            if "Offensive Rebound" in ptxt and ptm == tm and dt <= 5:
                kick = True
        y = (p.get("coordinate") or {}).get("y")
        is_set = ttxt in SET_TYPES
        corner = y is not None and y <= 10
        out.append({
            "pid": str(pid), "tid": str(tm), "made": bool(p.get("scoringPlay")),
            "set": is_set, "pull": bool(RE_PULL.search(ttxt)),
            "strict": is_set and (corner or trans or kick),
        })
    return out


def box_minutes(summary: dict) -> dict[str, tuple[str, float, str]]:
    """athlete id -> (team abbreviation, minutes, display name) for players who logged minutes."""
    res = {}
    for team in (summary.get("boxscore") or {}).get("players") or []:
        abbr = (team.get("team") or {}).get("abbreviation")
        stats = (team.get("statistics") or [{}])[0]
        names = stats.get("names") or []
        if "MIN" not in names:
            continue
        mi = names.index("MIN")
        for a in stats.get("athletes") or []:
            st = a.get("stats") or []
            if not st:
                continue
            try:
                mins = float(st[mi])
            except (ValueError, IndexError):
                mins = 0.0
            if mins > 0:
                ath = a.get("athlete") or {}
                res[str(ath.get("id"))] = (abbr, mins, ath.get("displayName") or "")
    return res


def load_games(pattern: str = SUMMARY_GLOB) -> list[dict]:
    games = []
    for path in sorted(glob.glob(pattern)):
        if path.endswith(".receipt.json"):
            continue
        try:
            with open(path, "r", encoding="utf-8") as fh:
                s = json.load(fh)
        except (OSError, json.JSONDecodeError):
            continue  # corrupt snapshot: skip, never repair in place
        comp = ((s.get("header") or {}).get("competitions") or [{}])[0]
        if ((comp.get("status") or {}).get("type") or {}).get("name") != "STATUS_FINAL":
            continue
        teams = {str((c.get("team") or {}).get("id")): (c.get("team") or {}).get("abbreviation")
                 for c in comp.get("competitors") or []}
        if len(teams) != 2:
            continue
        games.append({
            "gid": str((s.get("header") or {}).get("id")),
            "date": et_date(comp.get("date")),
            "teams": teams,
            "shots": classify_shots(s),
            "mins": box_minutes(s),
        })
    return games


def build_tables(games: list[dict]):
    """Per-player game rows and per-team (allowed) game rows."""
    prow = defaultdict(list)   # pid -> [{date, min, t3, s3, o3, pu3, m3, team, name}]
    trow = defaultdict(list)   # team abbr -> [{date, a_t3, a_s3, a_o3}]
    for g in games:
        per_p = defaultdict(lambda: dict(t3=0, s3=0, o3=0, pu3=0, m3=0))
        per_t = defaultdict(lambda: dict(t3=0, s3=0, o3=0))
        for sh in g["shots"]:
            a = per_p[sh["pid"]]
            a["t3"] += 1; a["s3"] += sh["set"]; a["o3"] += sh["strict"]
            a["pu3"] += sh["pull"]; a["m3"] += sh["made"]
            b = per_t[g["teams"].get(sh["tid"])]
            b["t3"] += 1; b["s3"] += sh["set"]; b["o3"] += sh["strict"]
        for pid, (abbr, mins, name) in g["mins"].items():
            c = per_p.get(pid, dict(t3=0, s3=0, o3=0, pu3=0, m3=0))
            prow[pid].append(dict(date=g["date"], min=mins, team=abbr, name=name, **c))
        abbrs = list(g["teams"].values())
        for t in abbrs:
            o = abbrs[1] if abbrs[0] == t else abbrs[0]
            ao = per_t.get(o, dict(t3=0, s3=0, o3=0))
            trow[t].append(dict(date=g["date"], a_t3=ao["t3"], a_s3=ao["s3"], a_o3=ao["o3"]))
    return prow, trow


def features_asof(prow, trow, slate_date: str, player_id: str, opp_abbr: str | None) -> dict | None:
    """Strictly prior features. Every input row must satisfy row.date < slate_date."""
    lg = dict(min=0.0, t3=0, s3=0, o3=0, pu3=0)
    for rows in prow.values():
        for r in rows:
            if r["date"] < slate_date:
                lg["min"] += r["min"]
                for k in ("t3", "s3", "o3", "pu3"):
                    lg[k] += r[k]
    if lg["t3"] == 0 or lg["min"] == 0:
        return None
    lt = dict(g=0, a_t3=0, a_s3=0, a_o3=0)
    for rows in trow.values():
        for r in rows:
            if r["date"] < slate_date:
                lt["g"] += 1
                for k in ("a_t3", "a_s3", "a_o3"):
                    lt[k] += r[k]
    pr = [r for r in prow.get(player_id, []) if r["date"] < slate_date]
    assert all(r["date"] < slate_date for r in pr), "as-of violation"
    m = sum(r["min"] for r in pr); t = sum(r["t3"] for r in pr)
    s = sum(r["s3"] for r in pr); o = sum(r["o3"] for r in pr); pu = sum(r["pu3"] for r in pr)
    lsh, lst = lg["s3"] / lg["t3"], lg["o3"] / lg["t3"]
    out = {
        "prior_games": len(pr), "prior_min": m, "prior_3pa": t,
        "wo_share": (s + K_SHARE_ATT * lsh) / (t + K_SHARE_ATT),
        "wo_strict_share": (o + K_SHARE_ATT * lst) / (t + K_SHARE_ATT),
        "pullup_share": (pu + K_SHARE_ATT * lg["pu3"] / lg["t3"]) / (t + K_SHARE_ATT),
        "wo36": 36.0 * (s + K_RATE_MIN * lg["s3"] / lg["min"]) / (m + K_RATE_MIN),
        "wo_strict36": 36.0 * (o + K_RATE_MIN * lg["o3"] / lg["min"]) / (m + K_RATE_MIN),
        "tpa36": 36.0 * (t + K_RATE_MIN * lg["t3"] / lg["min"]) / (m + K_RATE_MIN),
        "opp_prior_games": 0, "opp_wo_allowed": None, "opp_3pa_allowed": None,
        "opp_wo_share_allowed": None, "xwo": None,
    }
    if opp_abbr and lt["g"] > 0:
        og = [r for r in trow.get(opp_abbr, []) if r["date"] < slate_date]
        n = len(og)
        ls, l3 = lt["a_s3"] / lt["g"], lt["a_t3"] / lt["g"]
        lsh_t = lt["a_s3"] / lt["a_t3"]
        a_s = sum(r["a_s3"] for r in og); a_t = sum(r["a_t3"] for r in og)
        out["opp_prior_games"] = n
        out["opp_wo_allowed"] = (a_s + K_TEAM_GAMES * ls) / (n + K_TEAM_GAMES) / ls - 1.0
        out["opp_3pa_allowed"] = (a_t + K_TEAM_GAMES * l3) / (n + K_TEAM_GAMES) / l3 - 1.0
        out["opp_wo_share_allowed"] = (a_s + K_TEAM_SHARE_ATT * lsh_t) / (a_t + K_TEAM_SHARE_ATT) - lsh_t
        out["xwo"] = out["wo36"] * out["opp_wo_allowed"]
    return out


def shadow_row(slate_date, pid, name, team, opp, feats, source_max_date) -> dict:
    """Schema in report section 8. Shadow only: no probability, no gate decision."""
    return {
        "schema": SCHEMA_VERSION,
        "slate_date": slate_date,
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sport": "NBA",
        "athlete_id": pid, "player": name, "team": team, "opp": opp,
        "source": "espn_pbp_twin", "is_true_tracking": False,
        "source_max_game_date": source_max_date,
        **feats,
        "eligible": bool(feats["prior_games"] >= 5 and feats["opp_prior_games"] >= 5),
        "flag_open_volume_vs_leaky": bool(
            feats["xwo"] is not None and feats["opp_wo_allowed"] is not None
            and feats["opp_wo_allowed"] > 0.034 and feats["wo36"] > 4.37),
        "action": "SHADOW_ONLY",
    }


def run(slate_date: str, out_path: str, matchups: dict[str, str]) -> int:
    """matchups: team abbreviation -> opponent abbreviation for the slate."""
    games = load_games()
    prow, trow = build_tables(games)
    max_date = max((g["date"] for g in games if g["date"] < slate_date), default=None)
    n = 0
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        for pid, rows in prow.items():
            prior = [r for r in rows if r["date"] < slate_date]
            if not prior:
                continue
            last = max(prior, key=lambda r: r["date"])
            opp = matchups.get(last["team"])
            if opp is None:
                continue
            feats = features_asof(prow, trow, slate_date, pid, opp)
            if feats is None:
                continue
            fh.write(json.dumps(shadow_row(slate_date, pid, last["name"], last["team"], opp, feats, max_date)) + "\n")
            n += 1
    return n


def selftest() -> None:
    prow = {"1": [dict(date="2026-11-01", min=30.0, team="AAA", name="A", t3=8, s3=6, o3=2, pu3=2, m3=3),
                  dict(date="2026-11-03", min=30.0, team="AAA", name="A", t3=6, s3=3, o3=1, pu3=3, m3=2),
                  dict(date="2026-11-05", min=30.0, team="AAA", name="A", t3=20, s3=20, o3=20, pu3=0, m3=20)]}
    trow = {"BBB": [dict(date="2026-11-01", a_t3=40, a_s3=30, a_o3=10),
                    dict(date="2026-11-03", a_t3=30, a_s3=20, a_o3=8),
                    dict(date="2026-11-05", a_t3=99, a_s3=99, a_o3=99)]}
    f = features_asof(prow, trow, "2026-11-05", "1", "BBB")
    assert f is not None and f["prior_games"] == 2 and f["prior_3pa"] == 14, f
    # league share = 9/14; player share = (9 + 10*9/14)/(14+10)
    exp = (9 + 10 * 9 / 14) / 24
    assert abs(f["wo_share"] - exp) < 1e-12, (f["wo_share"], exp)
    # the Nov 5 row (same date as the slate) must not leak
    assert f["opp_prior_games"] == 2
    # opponent equals the league here (only team), so the relative allowance is exactly 0
    assert abs(f["opp_wo_allowed"]) < 1e-12 and abs(f["xwo"]) < 1e-12
    f2 = features_asof(prow, trow, "2026-11-01", "1", "BBB")
    assert f2 is None  # nothing before the first date
    row = shadow_row("2026-11-05", "1", "A", "AAA", "BBB", f, "2026-11-03")
    assert row["action"] == "SHADOW_ONLY" and row["is_true_tracking"] is False and row["eligible"] is False
    print("selftest ok")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--slate-date", help="YYYY-MM-DD (US Eastern); only games before this date are read")
    ap.add_argument("--matchups", help='JSON object, team abbr -> opponent abbr, e.g. {"BOS":"DET","DET":"BOS"}')
    ap.add_argument("--out", default="research/claude_architect/reports/CLA-141_scripts/shadow/wo3_twin_SLATE.jsonl")
    a = ap.parse_args(argv)
    if a.selftest:
        selftest()
        return 0
    if not a.slate_date or not a.matchups:
        ap.error("--slate-date and --matchups are required (or use --selftest)")
    n = run(a.slate_date, a.out.replace("SLATE", a.slate_date), json.loads(a.matchups))
    print(f"wrote {n} shadow rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
