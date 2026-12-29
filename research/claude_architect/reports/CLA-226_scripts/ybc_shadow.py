#!/usr/bin/env python3
"""CLA-226 / catalog NFL-10: yards before contact, shadow prototype.

STATUS: this module was NOT executed in the session that wrote it (the runner refused every
python3 form). It is a line-for-line port of the jq programs in README.md, which did run.
`test_ybc_shadow.py` asserts equality with the jq outputs saved in tests/expected_*.jsonl
and with the shipped shadow feed. Run the tests once before relying on anything here.

Research only. Reads CSV / JSON / JSONL files. Opens no database, places nothing, writes one
JSONL file when asked. Standard library only.

Tiers (best available wins, recorded in `tier` / `ybc_src`):
  exact_ybc        PFR weekly advanced rushing (yards before / after contact). Not in the repo.
  playlevel_twin   stuff rate and line yards from carry-level rows (nflverse play-by-play, or
                   ESPN play text for games the play-by-play file does not cover yet).
  none             under 30 carries this season.
"""
import argparse
import calendar
import csv
import gzip
import json
import math
import re
import time
import unicodedata

SCHEMA = "cla226.nfl10.v1"
MIN_CARRIES = 30          # CLA-136 section 2.2
VETO_CUT = 0.20           # stuff rate at or above: STUFF_VETO (shadow)
CLEAN_CUT = 0.15          # stuff rate below: STUFF_CLEAN
SHRINK_K = 40             # pseudo-carries at the league rate
SHRUNK_HIGH = 0.19
WINDOW = 8                # games, exact tier and weekly twins
FLOOR_REF = {             # 2026 F87 legs (CLA-081 rating 0.87+), report section 5.1
    "veto": {"hit": 0.8485, "rated": 0.9105, "n": 33},
    "mid": {"hit": 0.9186, "rated": 0.9089, "n": 86},
    "clean": {"hit": 0.9813, "rated": 0.9168, "n": 107},
    "thin": {"hit": 0.9667, "rated": 0.9071, "n": 30},
}
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def r4(x):
    """Round like jq: half away from zero, four places. None passes through."""
    if x is None:
        return None
    return math.copysign(math.floor(abs(x) * 10000 + 0.5), x) / 10000


# ----------------------------------------------------------------------------- carry level

def line_yards(y):
    """Football Outsiders weights: losses x1.2, 0-4 x1.0, 5-10 x0.5, beyond 10 x0."""
    if y < 0:
        return 1.2 * y
    if y <= 4:
        return float(y)
    if y <= 10:
        return 4 + 0.5 * (y - 4)
    return 7.0


_NAME = re.compile(r"^([A-Z][A-Za-z]*\.(?:St\. )?[A-Za-z'\-]+)")
_YARDS = re.compile(r"for (no gain|-?[0-9]+(?= yard))")


def parse_espn_rush(text):
    """Rusher, yards and flags from one ESPN gamebook rush description (README program P1)."""
    x0 = (text or "").lstrip()
    x1 = re.sub(r"^.*REVERSED\.?\s*", "", x0, count=1, flags=re.S) if "REVERSED" in x0 else x0
    x = re.sub(r"^.*reported in as eligible\.\s*", "", x1, count=1, flags=re.S)
    x = re.sub(r"^(\([^)]*\)\s*)*", "", x, count=1)
    x = re.sub(r"^Direct snap to [A-Z][A-Za-z]*\.[A-Za-z'\-]+\.\s*", "", x, count=1)
    m = _NAME.match(x)
    y = _YARDS.search(x)
    yards = None if y is None else (0 if y.group(1) == "no gain" else int(y.group(1)))
    return {
        "n": m.group(1) if m else None,
        "y": yards,
        "kneel": "kneels" in x,
        "scr": "scrambles" in x,
        "pen": "PENALTY" in x0,
        "rev": "REVERSED" in x0,
        "fum": "FUMBLES" in x0,
        "ab": "Aborted" in x0,
    }


def _fx(ab):
    return {"WSH": "WAS", "LAR": "LA"}.get(ab, ab)


def carries_from_espn_summary(doc, season=2026):
    """One row per rush play of an ESPN NFL summary document."""
    comp = doc["header"]["competitions"][0]["competitors"]
    teams = {c["team"]["id"]: _fx(c["team"]["abbreviation"]) for c in comp}
    home = _fx([c for c in comp if c["homeAway"] == "home"][0]["team"]["abbreviation"])
    away = _fx([c for c in comp if c["homeAway"] == "away"][0]["team"]["abbreviation"])
    wk = doc["header"]["week"]
    g = "%d_%02d_%s_%s" % (season, wk, away, home)
    out = []
    for drive in (doc.get("drives") or {}).get("previous") or []:
        for p in drive.get("plays") or []:
            kind = (p.get("type") or {}).get("text")
            if kind not in ("Rush", "Rushing Touchdown"):
                continue
            tid = ((p.get("start") or {}).get("team") or {}).get("id")
            if tid is None:
                continue
            row = parse_espn_rush(p.get("text"))
            tm = teams[tid]
            row.update(eid=doc["header"]["id"], play=p.get("id"), g=g, w=wk,
                       st=doc["header"]["season"]["type"], tm=tm,
                       opp=away if tm == home else home, sy=p.get("statYardage"),
                       td=1 if "Touchdown" in kind else 0,
                       dn=p["start"].get("down"), dist=p["start"].get("distance"),
                       yte=p["start"].get("yardsToEndzone"))
            out.append(row)
    return out


def aggregate_player_games(carries):
    """README program P2: de-duplicate plays, drop kneel-downs and scrambles, keep penalty plays
    at their text yards (that rule matched the play-by-play reference best), one row per
    game, team and rusher."""
    seen, groups = set(), {}
    for c in carries:
        key = (c["eid"], c["play"])
        if key in seen:
            continue
        seen.add(key)
        if c["n"] is None or c["y"] is None or c["kneel"] or c["scr"]:
            continue
        groups.setdefault((c["g"], c["tm"], c["n"]), []).append(c)
    out = []
    for (g, tm, n) in sorted(groups):
        a = groups[(g, tm, n)]
        ys = [c["y"] for c in a]
        out.append({"g": g, "w": a[0]["w"], "tm": tm, "opp": a[0]["opp"], "sn": n,
                    "car": len(ys), "yds": sum(ys),
                    "stuff": sum(1 for y in ys if y <= 0), "tfl": sum(1 for y in ys if y < 0),
                    "p4": sum(1 for y in ys if y >= 4), "x10": sum(1 for y in ys if y >= 10),
                    "ly": math.floor(sum(line_yards(y) for y in ys) * 100 + 0.5) / 100,
                    "pen": sum(1 for c in a if c["pen"])})
    return out


def player_games_from_pbp(path, rb_ids, season):
    """Carry aggregates from an nflverse play_by_play_{season}.csv(.gz): the CLA-136 filter
    (rush_attempt=1, no kneel, no scramble, no two-point try, rusher is an RB or FB)."""
    opener = gzip.open if str(path).endswith(".gz") else open
    acc = {}
    with opener(path, "rt", newline="") as fh:
        for r in csv.DictReader(fh):
            if r.get("rush_attempt") not in ("1", "1.0"):
                continue
            if r.get("qb_kneel") in ("1", "1.0") or r.get("qb_scramble") in ("1", "1.0"):
                continue
            if r.get("two_point_attempt") in ("1", "1.0"):
                continue
            pid = r.get("rusher_player_id")
            if pid not in rb_ids or not r.get("yards_gained"):
                continue
            y = float(r["yards_gained"])
            a = acc.setdefault((pid, r["game_id"]), {
                "src": "pgc", "tier": "pbp", "pid": pid, "g": r["game_id"], "s": season,
                "w": int(float(r["week"])), "tm": r.get("posteam"), "opp": r.get("defteam"),
                "pos": "RB", "car": 0, "yds": 0.0, "stuff": 0, "ly": 0.0, "ybc": None, "yac": None})
            a["car"] += 1
            a["yds"] += y
            a["stuff"] += 1 if y <= 0 else 0
            a["ly"] += line_yards(y)
    return list(acc.values())


def attach_pfr(pg_rows, pfr_rows, key=lambda r: (r["g"], r["pid"])):
    """Exact tier. `pfr_rows`: dicts with the same key fields plus `ybc`, `yac` (PFR weekly
    `rushing_yards_before_contact`, `rushing_yards_after_contact`). The PFR file keys players by
    PFR id; map to GSIS ids with the nflverse players crosswalk before calling. Column names are
    taken from the catalog entry and were not checked against a file (none is on disk)."""
    look = {key(r): r for r in pfr_rows}
    for r in pg_rows:
        x = look.get(key(r))
        if x is not None:
            r["ybc"], r["yac"] = x["ybc"], x["yac"]
    return pg_rows


# ----------------------------------------------------------------------------- as-of features

def bucket(stuff_rate):
    if stuff_rate is None:
        return "thin"
    if stuff_rate >= VETO_CUT:
        return "veto"
    if stuff_rate < CLEAN_CUT:
        return "clean"
    return "mid"


def asof_features(pg_rows, pid, season, week):
    """README program F3. Uses only rows of `season` with week < `week` (strictly prior)."""
    prior = [r for r in pg_rows if r["s"] == season and r["w"] < week]
    lc = sum(r["car"] for r in prior)
    lg = (sum(r["stuff"] for r in prior) / lc) if lc > 0 else None
    h = sorted((r for r in prior if r.get("pid") == pid), key=lambda r: r["w"])
    car = sum(r["car"] for r in h)
    st = sum(r["stuff"] for r in h)
    ly = sum(r["ly"] for r in h)
    yd = sum(r["yds"] for r in h)
    h8 = h[-WINDOW:]
    c8 = sum(r["car"] for r in h8)
    full = all(r.get("ybc") is not None and r.get("yac") is not None for r in h8)
    x = None
    if c8 >= MIN_CARRIES and full and h8:
        x = (sum(r["ybc"] for r in h8), sum(r["yac"] for r in h8))
    sr = (st / car) if car >= MIN_CARRIES else None
    sh = ((st + SHRINK_K * lg) / (car + SHRINK_K)) if (car > 0 and lg is not None) else None
    return {
        "pid": pid, "s": season, "w": week,
        "games_prior": len(h), "last_week": max((r["w"] for r in h), default=None),
        "carries_std": car, "stuff_rate": r4(sr), "stuff_rate_shrunk": r4(sh),
        "league_stuff_rate": r4(lg),
        "line_yards_att": r4(ly / car) if car >= MIN_CARRIES else None,
        "open_field_yards_att": r4((yd - ly) / car) if car >= MIN_CARRIES else None,
        "window8_carries": c8,
        "ybc_att8": r4(x[0] / c8) if x else None,
        "yac_att8": r4(x[1] / c8) if x else None,
        "ybc_share8": r4(x[0] / (x[0] + x[1])) if (x and x[0] + x[1] > 0) else None,
        "ybc_src": "pfr_weekly" if x else "none",
        "bucket": bucket(sr),
        "tier": "exact_ybc" if x else ("playlevel_twin" if sr is not None else "none"),
        "_raw": {"stuff_rate": sr, "shrunk": sh},
    }


def weekly_twin(week_rows, pid, season, week):
    """grind8 and nx8 from the weekly player file (carries, yards, first downs, runs of 10+ and
    20+), last 8 same-season games before `week`, 30+ carries. Multi-season stand-in."""
    h = sorted((r for r in week_rows if r["pid"] == pid and r["s"] == season and r["w"] < week),
               key=lambda r: r["w"])[-WINDOW:]
    car = sum(r["car"] for r in h)
    if car < MIN_CARRIES:
        return None
    r10, r20 = sum(r["r10"] for r in h), sum(r["r20"] for r in h)
    ry, fd = sum(r["ry"] for r in h), sum(r["fd"] for r in h)
    return {"car": car, "grind": (fd - r10) / car,
            "nx": (ry - 10 * (r10 - r20) - 20 * r20) / max(car - r10, 1)}


def team_window(team_games):
    """Last 8 team-games (at least 3): stuff rate and line yards per carry."""
    h = sorted(team_games, key=lambda r: r["w"])[-WINDOW:]
    if len(h) < 3:
        return {"n": len(h), "stuff": None, "ly": None}
    c = sum(r["car"] for r in h)
    return {"n": len(h), "stuff": r4(sum(r["stuff"] for r in h) / c), "ly": r4(sum(r["ly"] for r in h) / c)}


# ----------------------------------------------------------------------------- consumer keys

def dabble_norm(name):
    """Same normalisation as research/dabble_tracking/build_dabble16_v2.py norm()."""
    s = "".join(c for c in unicodedata.normalize("NFKD", name or "") if not unicodedata.combining(c))
    s = re.sub(r"[.'’]", "", s.lower()).replace("-", " ")
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return " ".join(s.split())


def kalshi_team(tm):
    return {"JAX": "JAC", "LA": "LAR"}.get(tm, tm)


def kalshi_code(name, team):
    """Team + first initial + surname letters, as in KXNFLRSHYDS tickers without the jersey number."""
    p = dabble_norm(name).split(" ")
    return kalshi_team(team) + p[0][:1].upper() + re.sub(r"[^A-Z]", "", "".join(p[1:]).upper())


def kalshi_event(gameday, away, home):
    return gameday[2:4] + MONTHS[int(gameday[5:7]) - 1] + gameday[8:10] + kalshi_team(away) + kalshi_team(home)


# ----------------------------------------------------------------------------- shadow rows

def shadow_row(cand, sched, espn_event_id, pg_rows, week_rows, cuts, ladder=None, now=None):
    """One row per running back per game not yet kicked off. Never changes a leg: promoted is
    false, action is NONE, stake change is $0. Returns None when the game has kicked off."""
    now = int(now if now is not None else time.time())
    # Eastern Standard Time only (UTC-5): right from November to early March, an hour late before that.
    ko = calendar.timegm(time.strptime(sched["gameday"] + "T" + sched["gametime_et"] + ":00",
                                       "%Y-%m-%dT%H:%M:%S")) + 5 * 3600
    if ko <= now:
        return None
    wk, season = cand["w"], cand["s"]
    rb = [r for r in pg_rows if r.get("pos") in ("RB", "FB") and r["s"] == season and r["w"] < wk]
    f = asof_features(rb, cand["pid"], season, wk)
    w8 = weekly_twin(week_rows, cand["pid"], season, wk)
    tg = {}
    for r in rb:
        a = tg.setdefault((r["g"], r["tm"]), {"w": r["w"], "tm": r["tm"], "opp": r["opp"], "car": 0, "stuff": 0, "ly": 0.0})
        a["car"] += r["car"]; a["stuff"] += r["stuff"]; a["ly"] += r["ly"]
    o8 = team_window([a for a in tg.values() if a["tm"] == cand["tm"]])
    d8 = team_window([a for a in tg.values() if a["opp"] == cand["opp"]])
    b = f["bucket"]
    lastw = cand.get("lastw") or 0
    fav = cand.get("fav") or 0
    flags = ["NO_EXACT_YBC"] if f["ybc_src"] == "none" else []
    flags += {"veto": ["STUFF_VETO"], "clean": ["STUFF_CLEAN"], "thin": ["THIN_CARRIES"]}.get(b, [])
    if f["_raw"]["shrunk"] is not None and f["carries_std"] >= MIN_CARRIES and f["_raw"]["shrunk"] >= SHRUNK_HIGH:
        flags.append("STUFF_SHRUNK_HIGH")
    if w8 and w8["nx"] < cuts["nx"]:
        flags.append("NX_LOW")
    if w8 and w8["grind"] < cuts["grind"]:
        flags.append("GRIND_LOW")
    if lastw < wk - 1:
        flags.append("STALE_WINDOW")
    if fav < 0:
        flags.append("UNDERDOG")
    lad = sorted((ladder or {}).get("rows", []), key=lambda r: r["rung"])
    norm = dabble_norm(cand["nm"])
    audit = {"veto": ("FLAG", "stuff rate at or above 0.20 on 30+ carries; shadow only"),
             "thin": ("UNVERIFIED", "under 30 carries this season")}.get(b, ("PASS", "no stuff-rate note"))
    feats = {k: f[k] for k in ("carries_std", "stuff_rate", "stuff_rate_shrunk", "line_yards_att",
                               "open_field_yards_att")}
    yd = sum(r["yds"] for r in rb if r.get("pid") == cand["pid"])
    feats.update(ypc_std=r4(yd / f["carries_std"]) if f["carries_std"] > 0 else None,
                 league_stuff_rate=f["league_stuff_rate"], off_stuff8=o8["stuff"], off_ly8=o8["ly"],
                 def_stuff8=d8["stuff"], def_ly8=d8["ly"],
                 grind8=r4(w8["grind"]) if w8 else None, nx8=r4(w8["nx"]) if w8 else None,
                 nx_cut=r4(cuts["nx"]), grind_cut=r4(cuts["grind"]),
                 ybc_att8=f["ybc_att8"], yac_att8=f["yac_att8"], ybc_share8=f["ybc_share8"], ybc_src=f["ybc_src"])
    return {
        "schema_version": SCHEMA,
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
        "sport": "NFL", "catalog_id": "NFL-10", "game_id": cand["g"], "season": season, "week": wk,
        "team": cand["tm"], "opponent": cand["opp"], "away_team": sched["away"], "home_team": sched["home"],
        "espn_event_id": espn_event_id,
        "kalshi_event": (ladder or {}).get("ev") or kalshi_event(sched["gameday"], sched["away"], sched["home"]),
        "gameday": sched["gameday"], "gametime_et": sched["gametime_et"],
        "kickoff_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ko)),
        "player_id": cand["pid"], "player_name": cand["nm"], "player_norm": norm, "position": "RB",
        "tier": "exact_ybc" if f["ybc_src"] != "none" else "playlevel_twin",
        "status": "THIN_SAMPLE" if b == "thin" else ("OK_TWIN_STALE" if lastw < wk - 1 else "OK_TWIN"),
        "asof_through_week": max((r["w"] for r in rb), default=None), "last_played_week": cand.get("lastw"),
        "features": feats,
        "context": {"team_spread_fav": cand.get("fav"), "total": cand.get("tot"), "carries_l4": cand.get("vol4"),
                    "carry_share_l4": r4(cand.get("sh4")), "median_yds_l8": cand.get("md8")},
        "bucket": b, "flags": flags,
        "floor_ref": dict(FLOOR_REF[b], **{"class": "F87", "season": 2026}),
        "market": {"series_yes_prot": "KXNFLRSHYDSPROT", "series_std": "KXNFLRSHYDS",
                   "player_code": (ladder or {}).get("pc"), "ladder_std": lad,
                   "lowest_rung": lad[0]["rung"] if lad else None,
                   "lowest_rung_mid": r4((lad[0]["yes_bid"] + lad[0]["yes_ask"]) / 2) if lad else None,
                   "quote_snapshot": (ladder or {}).get("snapshot") if lad else None},
        "consumers": {
            "parlay_builder": {"applies_to": ["rush_yards_floor_yes_prot"],
                               "shadow_action": "SWITCH_PLAYER" if b == "veto" else "NONE"},
            "dabble16": {"event_id": espn_event_id, "player_norm": norm, "market": "rushing_yards",
                         "shadow_rank_delta": {"veto": -1, "clean": 1}.get(b, 0)},
            "prebet_audit": {"pillar": "availability_context", "check": "nfl10_stuff_rate",
                             "status": audit[0], "detail": audit[1]}},
        "promoted": False, "action": "NONE", "leg_adjust_pp": 0.0, "max_stake_change_usd": 0,
    }


def audit_note(leg, rows_by_key):
    """Pre-bet / post-mortem helper. `leg`: dict with game_id, player_id, market, side, series.
    Returns the shadow note for a YES rushing-yards floor, else None. Never returns BLOCK."""
    if leg.get("sport", "NFL") != "NFL" or "RSHYDS" not in leg.get("series", "") or leg.get("side") != "yes":
        return None
    row = rows_by_key.get((leg["game_id"], leg["player_id"]))
    if row is None:
        return {"pillar": "availability_context", "check": "nfl10_stuff_rate", "status": "UNVERIFIED",
                "detail": "no shadow row for this back"}
    note = dict(row["consumers"]["prebet_audit"])
    if not leg["series"].endswith("PROT"):
        note["standing_rule"] = "YES player prop is not on a *PROT series"
    return note


def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main():
    ap = argparse.ArgumentParser(description="Write cla226.nfl10.v1 shadow rows (research only).")
    ap.add_argument("--pgc", required=True, help="per player-game carry aggregates (pg_carry.jsonl)")
    ap.add_argument("--weekly", required=True, help="wk_rb_2020_2026.jsonl")
    ap.add_argument("--candidates", required=True, help="one row per back per upcoming game (feat16.jsonl layout)")
    ap.add_argument("--sched", required=True)
    ap.add_argument("--games", required=True, help="games_2026.jsonl (game id to ESPN event id)")
    ap.add_argument("--nx-cut", type=float, required=True)
    ap.add_argument("--grind-cut", type=float, required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    pg, wk = read_jsonl(a.pgc), read_jsonl(a.weekly)
    sched = {r["g"]: r for r in read_jsonl(a.sched)}
    espn = {r["g"]: r["espn"] for r in read_jsonl(a.games)}
    n = 0
    with open(a.out, "w") as fh:
        for c in read_jsonl(a.candidates):
            if c["g"] not in sched:
                continue
            row = shadow_row(c, sched[c["g"]], espn.get(c["g"]), pg, wk, {"nx": a.nx_cut, "grind": a.grind_cut})
            if row is not None:
                fh.write(json.dumps(row) + "\n")
                n += 1
    print("wrote %d rows to %s" % (n, a.out))


if __name__ == "__main__":
    main()
