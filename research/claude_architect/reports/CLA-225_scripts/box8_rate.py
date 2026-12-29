#!/usr/bin/env python3
"""CLA-225 prototype (catalog item NFL-09): as-of 8+ defender box rate.

STATUS: NOT EXECUTED. python3 was refused in the CLA-225 runner. The executed
reference is the single-line jq program in README.md (section P-A); its output
on tests/fixture_runs.jsonl is tests/expected_shadow_fixture.jsonl. This file
is a line-for-line port of that program and must reproduce those rows (run
test_box8_rate.py first). Until that has passed once, treat it as a spec.

Research only. Reads JSONL / CSV files, writes one JSONL file. Opens no
database, calls no API, places nothing, changes no leg, rung or stake.

Input rows (one JSONL stream, routed on `src`):
  run    one designed run: g, t (season*100+week), off, def, pid, box
         (n_defense_box or null), yds, down, togo, yl (yardline_100), sd
  ngs    one NGS weekly row: pid, t, att, pct8 (percent, 0-100); week 0 rows
         are season totals and are dropped
  sched  one target game: g, s, w, t, away, home, gameday, kickoff_utc,
         optional espn_event_id, spread_line (positive = home favoured)
  cand   one candidate rusher: pid, nm, tm, pos

Usage:
  python3 box8_rate.py --inputs runs.jsonl sched.jsonl cand.jsonl --out shadow.jsonl
  python3 box8_rate.py --pbp play_by_play_2026.csv.gz --ftn ftn_charting_2026.csv \
      --inputs sched.jsonl cand.jsonl --out shadow.jsonl
"""
import argparse
import csv
import gzip
import json
import math
import re
import time

SCHEMA_VERSION = "cla225.nfl09.v1"
K_PLAYER = 40.0      # shrinkage, charted carries
K_DEF = 30.0         # shrinkage, charted carries faced
WIN_PLAYER = 8       # prior games with a designed run
WIN_DEF = 6          # prior games
MIN_LEAGUE = 200     # charted runs needed before the league share is measured
MU0 = 0.20           # league share used below MIN_LEAGUE (unmeasured default)
MU_LO, MU_HI = 0.02, 0.60
MIN_BOX, MAX_BOX = 4, 11   # outside this range the count is uncharted
HIGH_CUT, LOW_CUT = 0.30, 0.12   # provisional, carry no evidence (report 6.3)
CHART_GAP = 0.05     # uncharted share above which the window is flagged
APPLIES_TO = ["rb_rushing_yards", "rb_rushing_attempts", "rb_longest_rush"]
NOTE = "shadow only; never changes a leg, a rung or a stake"


def logit(p):
    return math.log(p / (1.0 - p))


def expit(x):
    return 1.0 / (1.0 + math.exp(-x))


def r6(x):
    """jq: (. * 1000000 | round) / 1000000, half away from zero."""
    if x is None:
        return None
    v = x * 1000000.0
    return (math.floor(v + 0.5) if v >= 0 else -math.floor(-v + 0.5)) / 1000000.0


def player_key(name):
    return re.sub("[^a-z]", "", name.lower())


def classify_run(row):
    """Add ch (charted), b8 (charted and 8+), neu (neutral situation)."""
    box = row.get("box")
    ch = 1 if (box is not None and MIN_BOX <= box <= MAX_BOX) else 0
    out = dict(row)
    out["ch"] = ch
    out["b8"] = 1 if (ch == 1 and box >= 8) else 0
    down, togo, yl, sd = row.get("down"), row.get("togo"), row.get("yl"), row.get("sd")
    out["neu"] = 1 if (down in (1, 2) and togo is not None and togo >= 5
                       and yl is not None and yl > 10
                       and sd is not None and abs(sd) <= 8) else 0
    return out


def window(rows, n):
    """Rows of the last n games (by t) among `rows`."""
    by_game = {}
    for r in rows:
        by_game.setdefault(r["g"], []).append(r)
    games = sorted(by_game.values(), key=lambda g: g[0]["t"])[-n:]
    return [r for g in games for r in g]


def stats(rows, mu, mu_n, k):
    ch = sum(r["ch"] for r in rows)
    b8 = sum(r["b8"] for r in rows)
    chn = sum(r["ch"] * r["neu"] for r in rows)
    b8n = sum(r["b8"] * r["neu"] for r in rows)
    return {
        "runs": len(rows), "ch": ch, "b8": b8, "chn": chn, "b8n": b8n,
        "y8": sum(r["yds"] * r["b8"] for r in rows),
        "y7": sum(r["yds"] * (r["ch"] - r["b8"]) for r in rows),
        "games": len({r["g"] for r in rows}),
        "rate": (b8 + k * mu) / (ch + k),
        "rate_n": (b8n + k * mu_n) / (chn + k),
        "raw": (b8 / ch) if ch > 0 else None,
        "unch": (1.0 - ch / len(rows)) if rows else None,
    }


def clamp_mu(x):
    return min(MU_HI, max(MU_LO, x))


def shadow_rows(rows, generated_at_utc=None):
    """All shadow rows for every sched x cand pair in `rows`."""
    runs = [classify_run(r) for r in rows if r.get("src") == "run"]
    ngs = [r for r in rows if r.get("src") == "ngs" and r["t"] % 100 > 0
           and r.get("att") is not None and r.get("pct8") is not None]
    sched = [r for r in rows if r.get("src") == "sched"]
    cands = [r for r in rows if r.get("src") == "cand"]
    stamp = generated_at_utc or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    out = []
    for gm in sched:
        prior = [r for r in runs if r["t"] < gm["t"]]      # strictly earlier weeks
        has = len(prior) > 0
        lch = sum(r["ch"] for r in prior)
        lchn = sum(r["ch"] * r["neu"] for r in prior)
        mu = clamp_mu(sum(r["b8"] for r in prior) / lch) if lch >= MIN_LEAGUE else MU0
        mu_n = (clamp_mu(sum(r["b8"] * r["neu"] for r in prior) / lchn)
                if lchn >= MIN_LEAGUE else mu)
        for c in cands:
            if c["tm"] not in (gm["away"], gm["home"]):
                continue
            opp = gm["home"] if c["tm"] == gm["away"] else gm["away"]
            p = stats(window([r for r in prior if r["pid"] == c["pid"]], WIN_PLAYER), mu, mu_n, K_PLAYER)
            d = stats(window([r for r in prior if r["def"] == opp], WIN_DEF), mu, mu_n, K_DEF)
            o = stats(window([r for r in prior if r["off"] == c["tm"]], WIN_DEF), mu, mu_n, K_DEF)
            ng = sorted([r for r in ngs if r["pid"] == c["pid"] and r["t"] < gm["t"]],
                        key=lambda r: r["t"])[-WIN_PLAYER:]
            ng_att = sum(r["att"] for r in ng)
            bx = expit(logit(p["rate"]) + logit(d["rate"]) - logit(mu)) if has else None
            if not has:
                status = "NO_BOX_SOURCE"
            elif d["ch"] == 0:
                status = "NO_DEF_HISTORY"
            elif p["ch"] == 0:
                status = "NO_PLAYER_HISTORY"
            elif p["ch"] < 20 or d["ch"] < 60:
                status = "THIN"
            else:
                status = "OK"
            flags = []
            if status == "OK" and bx >= HIGH_CUT:
                flags.append("BOX8_HIGH")
            if status == "OK" and bx <= LOW_CUT:
                flags.append("BOX8_LOW")
            if status in ("THIN", "NO_PLAYER_HISTORY"):
                flags.append("BOX8_THIN")
            if has and ((p["unch"] or 0) > CHART_GAP or (d["unch"] or 0) > CHART_GAP):
                flags.append("BOX8_CHART_GAP")
            spread = gm.get("spread_line")
            ypc_ok = p["b8"] >= 10 and (p["ch"] - p["b8"]) >= 20
            out.append({
                "schema_version": SCHEMA_VERSION,
                "feature_set": "nfl09_box8_rate",
                "mode": "shadow",
                "generated_at_utc": stamp,
                "sport": "NFL",
                "game_id": gm["g"], "season": gm["s"], "week": gm["w"],
                "gameday": gm.get("gameday"), "kickoff_utc": gm.get("kickoff_utc"),
                "espn_event_id": gm.get("espn_event_id"),
                "kalshi_teams": gm["away"] + gm["home"],
                "team": c["tm"], "opponent": opp,
                "home_away": "home" if c["tm"] == gm["home"] else "away",
                "team_fav_pts": (None if spread is None
                                 else spread if c["tm"] == gm["home"] else -spread),
                "player_id": c["pid"], "player_name": c["nm"],
                "player_key": player_key(c["nm"]), "position": c.get("pos"),
                "status": status,
                "box_tier": "charted" if has else "none",
                "asof_through_week_code": max((r["t"] for r in prior), default=None),
                "features": {
                    "mu": r6(mu) if has else None,
                    "mu_neutral": r6(mu_n) if has else None,
                    "league_charted_asof": lch,
                    "p_box8_rate_asof": r6(p["rate"]) if has else None,
                    "p_box8_raw_asof": r6(p["raw"]),
                    "p_box8_carries_asof": p["ch"],
                    "p_window_games": p["games"],
                    "p_uncharted_share": r6(p["unch"]),
                    "p_ypc_box8_delta_asof": (r6(p["y8"] / p["b8"] - p["y7"] / (p["ch"] - p["b8"]))
                                              if ypc_ok else None),
                    "p_ngs8_rate_asof": (r6(sum(r["att"] * r["pct8"] / 100.0 for r in ng) / ng_att)
                                         if ng_att > 0 else None),
                    "p_ngs8_weeks": len(ng),
                    "d_box8_rate_asof": r6(d["rate"]) if has else None,
                    "d_box8_neutral_asof": r6(d["rate_n"]) if has else None,
                    "d_box8_charted_asof": d["ch"],
                    "d_window_games": d["games"],
                    "d_uncharted_share": r6(d["unch"]),
                    "o_box8_rate_asof": r6(o["rate"]) if has else None,
                    "box8_exp": r6(bx),
                },
                "flags": flags,
                "applies_to": list(APPLIES_TO),
                "promoted": False, "action": "NONE",
                "leg_adjust_pp": 0, "max_stake_change_usd": 0,
                "notes": NOTE,
            })
    return out


MIN_WEEK_DEFENCES = 8          # defences needed before a week z-score is formed
Z_LIGHT, Z_HEAVY = -0.45, 0.35  # single untuned choice, in-sample (report 6.3)
MIN_DEF_CHARTED = 60


def add_week_z(rows, min_defences=MIN_WEEK_DEFENCES):
    """Program P-B: centre the defence rate within each season-week slate.

    Adds features.d_box8_z_week (population z across the distinct opponents of
    that week) and features.d_week_defences, and appends BOX8_DEF_LIGHT /
    BOX8_DEF_HEAVY. Uses only as-of values of games in the same week, so it is
    known before kickoff. Returns rows grouped by (season, week), input order
    kept inside a group, as the jq program does.
    """
    groups = {}
    for r in rows:
        groups.setdefault((r["season"], r["week"]), []).append(r)
    out = []
    for key in sorted(groups):
        grp = groups[key]
        seen, vals = set(), []
        for r in sorted(grp, key=lambda x: x["opponent"]):   # jq unique_by keeps one row per opponent
            f = r["features"]
            if r["opponent"] in seen:
                continue
            seen.add(r["opponent"])
            if f["d_box8_rate_asof"] is not None and f["d_box8_charted_asof"] > 0:
                vals.append(f["d_box8_rate_asof"])
        n = len(vals)
        m = sum(vals) / n if n else None
        sd = math.sqrt(sum((v - m) ** 2 for v in vals) / n) if n else None
        for r in grp:
            r = copy_row(r)
            f = r["features"]
            z = None
            if (n >= min_defences and sd and f["d_box8_rate_asof"] is not None
                    and f["d_box8_charted_asof"] > 0):
                z = r6((f["d_box8_rate_asof"] - m) / sd)
            f["d_box8_z_week"] = z
            f["d_week_defences"] = n
            if z is not None and f["d_box8_charted_asof"] >= MIN_DEF_CHARTED:
                if z <= Z_LIGHT:
                    r["flags"].append("BOX8_DEF_LIGHT")
                if z >= Z_HEAVY:
                    r["flags"].append("BOX8_DEF_HEAVY")
            out.append(r)
    return out


def copy_row(r):
    c = dict(r)
    c["features"] = dict(r["features"])
    c["flags"] = list(r["flags"])
    return c


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def runs_from_nflverse(pbp_path, ftn_path):
    """Adapter: nflverse play-by-play + FTN charting -> `run` rows.

    A designed run is rush_attempt = 1 with qb_kneel = 0, qb_scramble = 0,
    two_point_attempt = 0 and a rusher id. FTN joins on
    (nflverse_game_id, nflverse_play_id). A run with no FTN row keeps box = None
    and so stays out of both numerator and denominator.
    """
    box = {}
    with open(ftn_path, newline="") as fh:
        for r in csv.DictReader(fh):
            box[(r["nflverse_game_id"], str(int(float(r["nflverse_play_id"]))))] = _num(r.get("n_defense_box"))
    opener = gzip.open if pbp_path.endswith(".gz") else open
    out = []
    with opener(pbp_path, "rt", newline="") as fh:
        for r in csv.DictReader(fh):
            if _num(r.get("rush_attempt")) != 1 or _num(r.get("qb_kneel")) == 1:
                continue
            if _num(r.get("qb_scramble")) == 1 or _num(r.get("two_point_attempt")) == 1:
                continue
            if not r.get("rusher_player_id"):
                continue
            pid = str(int(float(r["play_id"])))
            out.append({
                "src": "run", "g": r["game_id"],
                "t": int(r["season"]) * 100 + int(r["week"]),
                "off": r["posteam"], "def": r["defteam"],
                "pid": r["rusher_player_id"],
                "box": box.get((r["game_id"], pid)),
                "yds": _num(r.get("rushing_yards")) or 0.0,
                "down": _num(r.get("down")), "togo": _num(r.get("ydstogo")),
                "yl": _num(r.get("yardline_100")),
                "sd": _num(r.get("score_differential")),
            })
    return out


def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", nargs="+", required=True, help="JSONL files with run/ngs/sched/cand rows")
    ap.add_argument("--pbp", nargs="*", default=[], help="nflverse play_by_play_{season}.csv(.gz)")
    ap.add_argument("--ftn", nargs="*", default=[], help="ftn_charting_{season}.csv, same order as --pbp")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = []
    for path in a.inputs:
        rows.extend(read_jsonl(path))
    for pbp, ftn in zip(a.pbp, a.ftn):
        rows.extend(runs_from_nflverse(pbp, ftn))
    with open(a.out, "w") as fh:
        for row in add_week_z(shadow_rows(rows)):
            fh.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
