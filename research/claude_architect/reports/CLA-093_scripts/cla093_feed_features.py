#!/usr/bin/env python3
"""CLA-093 prototype: Basketball Index + Cleaning the Glass feature extraction,
rebound-ceiling ladder, star-floor context flags and shadow-row writer.

STATUS: NOT EXECUTED in the authoring session (the research runner refuses
Python). Run `python3 cla093_feed_features.py --selftest` first; the golden
values in selftest() come from jq passes that were executed (report section 8.3).

Research prototype only. Reads CSV/JSONL, writes one JSONL file. Opens no
database, places nothing, changes no production value.

Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path

SCHEMA = "cla093.v1"

# All-data ridge-logistic weights (13,686 rung rows through 2026-12-25).
W_SHAPE = [-0.315, -1.312, -0.007, -0.414]
W_BLEND = [-0.470, -1.325, -0.018, -0.607, 0.542]
W_MAX = [-0.736, -1.168, -0.065, -0.602, 0.485]
P_CAP = 0.30  # every arm over-predicts above this (report section 6.2)

BIG_ROLES = {"Anchor Big", "Mobile Big"}
VID_RE = re.compile(r"/player/(P[A-Z0-9]{5})")


# ----------------------------------------------------------------- parsing
def num(s):
    """Vendor number -> float or None. '-', '' and None are missing, never 0."""
    if s is None:
        return None
    s = s.strip()
    if s in ("", "-"):
        return None
    try:
        return float(s.replace("%", "").replace("+", "").replace(",", ""))
    except ValueError:
        return None


def read_csv(path):
    # newline="" copes with the vendor CRLF endings; utf-8-sig drops a BOM.
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def load_vendor(repo, snap):
    """Return {athlete_id: {"bbi": {...} | None, "ctg": {...} | None}}.

    snap is the snapshot date 'YYYY-MM-DD'. A vendor row may only be used for
    slates strictly after snap (as-of rule, report section 5).
    """
    repo = Path(repo)
    y, m, d = snap.split("-")
    bdir = repo / "data/_guardian_paid_feeds/bball_index" / snap
    cdir = repo / "data/_guardian_paid_feeds/cleaning_the_glass" / snap
    xw_path = (repo / "research/matchup_features/cos100_paid_feeds/normalized"
               / snap / ("crosswalk_players_%s.csv" % snap))

    bbi_id, ctg_id = {}, {}
    for r in read_csv(xw_path):
        if r.get("league") != "NBA" or r.get("mapping_status") != "mapped":
            continue
        if r["source"] == "bball_index":
            bbi_id[r["vendor_entity_id"]] = r["canonical_id"]
        elif r["source"] == "cleaning_the_glass":
            ctg_id[(r["vendor_name"], r["vendor_team"])] = r["canonical_id"]

    out = {}

    def slot(aid):
        return out.setdefault(aid, {"bbi": None, "ctg": None})

    off = {r["player_url"]: r for r in read_csv(bdir / ("offensive_grades_%s.csv" % snap))}
    leb = {r["player_url"]: r for r in read_csv(bdir / ("lebron_%s.csv" % snap))}
    for r in read_csv(bdir / ("defensive_grades_%s.csv" % snap)):
        mt = VID_RE.search(r["player_url"])
        aid = bbi_id.get(mt.group(1)) if mt else None
        if aid is None:
            continue  # unmapped: never guess (CLA-047 section 2)
        o = off.get(r["player_url"], {})
        lb = leb.get(r["player_url"], {})
        roles = r["role_line"].split(" • ")
        slot(aid)["bbi"] = {
            "team": r["team"],
            "arch": r["off_archetype"],
            "role_off": roles[0],
            "role_def": roles[1] if len(roles) > 1 else None,
            "min": num(r["min"]),
            "d_lebron": num(lb.get("D-LEBRON")),
            "o_lebron": num(lb.get("O-LEBRON")),
            "shot_creation": num(o.get("Overall Shot Creation")),
            "rim_creation": num(o.get("Rim Shot Creation")),
            "passing_creation": num(o.get("Passing Creation Volume")),
            "matchup_difficulty": num(r.get("Matchup Difficulty")),
            "rim_protection_pct": num(r.get("Rim Protection pct")),
        }

    tag = "%s_%s_%s" % (m, d, y)
    onoff = {(r["Player"], r["Team"]): r
             for r in read_csv(cdir / ("players_onoff_efficiency_%s.csv" % tag))}
    for r in read_csv(cdir / ("players_offensive_overview_%s.csv" % tag)):
        key = (r["Player"], r["Team"])
        aid = ctg_id.get(key)
        if aid is None:
            continue
        f = onoff.get(key, {})
        row = {
            "team": r["Team"],
            "pos": r["Pos"],
            "min": num(r["MIN"]),
            "mpg": num(r["MPG"]),
            "usg": num(r["Usage"]),
            "psa": num(r["PSA"]),
            "astp": num(r["AST%"]),
            "astusg": num(r["AST:Usg"]),
            "onoff_orb_o": num(f.get("OFFENSE: ORB%")),
            "onoff_orb_d": num(f.get("DEFENSE: ORB%")),
        }
        cur = slot(aid)["ctg"]
        # Two team stints: keep the larger-minutes stint for rates.
        if cur is None or (row["min"] or 0) > (cur["min"] or 0):
            slot(aid)["ctg"] = row
    return out


def team_d_lebron(vendor):
    """Opponent defence, vendor version: 5 x minutes-weighted D-LEBRON per team.
    Multi-team labels such as 'LAC/DEN' are skipped."""
    acc = {}
    for v in vendor.values():
        b = v["bbi"]
        if not b or "/" in b["team"] or b["min"] is None or b["d_lebron"] is None:
            continue
        s = acc.setdefault(b["team"], [0.0, 0.0])
        s[0] += b["d_lebron"] * b["min"]
        s[1] += b["min"]
    return {t: 5.0 * s[0] / s[1] for t, s in acc.items() if s[1] > 0}


# ------------------------------------------------------------------- twins
def twins(window):
    """window: prior games only, oldest first, dicts with min, reb, pts.
    Uses the last 20; needs at least 8. Returns None when not computable."""
    w = [g for g in window if g.get("min", 0) > 0][-20:]
    if len(w) < 8:
        return None
    tot_min = sum(g["min"] for g in w)
    if tot_min <= 0:
        return None
    pmin = tot_min / len(w)
    last3 = w[-3:]
    l3 = sum(g["min"] for g in last3) / len(last3)
    return {
        "n": len(w),
        "mu_reb": sum(g["reb"] for g in w) / len(w),
        "mu_pts": sum(g["pts"] for g in w) / len(w),
        "r36": 36.0 * sum(g["reb"] for g in w) / tot_min,
        "pmin": pmin,
        "l3": l3,
        "ratio": l3 / pmin,
    }


# ------------------------------------------------------------------ ladder
def sigmoid(x):
    return 1.0 / (1.0 + math.exp(-x))


def shape(k, m):
    z = (k - 0.5 - m) / math.sqrt(m + 1.0)
    return [1.0, z, z * z, math.log(m + 1.0) - 1.8]


def dot(w, x):
    return sum(a * b for a, b in zip(w, x))


def reb_ladder(k, tw, is_c):
    """P(rebounds >= k) under three arms. Returns None outside the fitted
    region (rungs between mean + 2 and mean + 9)."""
    mu = tw["mu_reb"]
    if not (mu + 2 <= k <= mu + 9):
        return None
    c = [1.0 if is_c else 0.0]
    m_blend = tw["r36"] * (tw["l3"] + tw["pmin"]) / 72.0
    m_max = tw["r36"] * max(tw["l3"], tw["pmin"]) / 36.0
    return {
        "p_shape": min(P_CAP, sigmoid(dot(W_SHAPE, shape(k, mu)))),
        "p_blend": min(P_CAP, sigmoid(dot(W_BLEND, shape(k, m_blend) + c))),
        "p_max": min(P_CAP, sigmoid(dot(W_MAX, shape(k, m_max) + c))),
    }


# ------------------------------------------------------------------- flags
def reb_no_flags(ask, lad, tw, is_big, prod_proj_min):
    """Flags for a rebounds NO leg. Thresholds are fixed (report section 8.3)."""
    flags = []
    if lad is None or ask is None:
        return flags
    q_max = 1.0 - lad["p_max"]
    q_feat = 1.0 - max(lad["p_blend"], lad["p_max"])
    if tw["ratio"] >= 1.40 and is_big and q_max <= ask - 0.05:
        flags.append("RC_ROLE")
    if q_feat <= ask - 0.05:
        flags.append("RC_OVER5")
    if prod_proj_min is not None and tw["l3"] - prod_proj_min >= 8.0:
        flags.append("RC_STALE")
    if q_max >= ask + 0.03:
        flags.append("RC_UNDER")  # log only; never act on it (section 6.4)
    return flags


def star_floor_flags(tw, opp_pts_allowed, spread, tpd):
    """Context flags for a points YES leg on a star. Stratifiers only."""
    flags = []
    if tw["mu_pts"] < 20 or tw["pmin"] < 28:
        return flags
    if opp_pts_allowed is not None:
        z = (opp_pts_allowed - 113.4) / 5.0
        if z <= -0.5:
            flags.append("SF_STRONG_D")
        elif z >= 0.5:
            flags.append("SF_WEAK_D")
    if spread is not None and abs(spread) >= 9.5:
        flags.append("SF_BLOWOUT")
    if tpd is not None and tpd >= 0.36:
        flags.append("SF_3PT_DEP")
    return flags


# -------------------------------------------------------------- shadow row
def shadow_row(leg, tw, vendor, snap, team_dleb, is_c, bp87_pass=None):
    """leg: dict with ticker, series, side, rung, athlete_id, player, team, opp,
    event_id, tip_utc, slate_date, ask, bid, quote_ts and optional prod_model_p,
    prod_cal_p, prod_proj_min, opp_pts_allowed_asof, spread, tpd."""
    v = vendor.get(leg["athlete_id"], {"bbi": None, "ctg": None})
    bbi, ctg = v["bbi"], v["ctg"]
    vendor_ok = snap < leg["slate_date"]  # as-of rule
    if not vendor_ok:
        bbi, ctg = None, None
    is_big = bool(is_c) or bool(bbi and bbi["role_def"] in BIG_ROLES)
    series = leg["series"]
    is_prot = "PROT" in series.upper() or "PROT" in leg["ticker"].upper()

    lad, flags = None, []
    if series.startswith("KXNBAREB") and leg["side"] == "no":
        lad = reb_ladder(leg["rung"], tw, is_c)
        flags = reb_no_flags(leg.get("ask"), lad, tw, is_big, leg.get("prod_proj_min"))
    elif series.startswith("KXNBAPTS") and leg["side"] == "yes":
        flags = star_floor_flags(tw, leg.get("opp_pts_allowed_asof"),
                                 leg.get("spread"), leg.get("tpd"))

    valid = bool(leg.get("quote_ts")) and leg["quote_ts"] < leg["tip_utc"]
    opp_z = None
    if leg.get("opp_pts_allowed_asof") is not None:
        opp_z = (leg["opp_pts_allowed_asof"] - 113.4) / 5.0
    row = {
        "schema": SCHEMA,
        "slate_date": leg["slate_date"],
        "written_at_pt": datetime.now().astimezone().isoformat(),
        "ticker": leg["ticker"], "series": series, "side": leg["side"],
        "rung": leg["rung"], "is_prot": is_prot,
        "athlete_id": leg["athlete_id"], "player": leg.get("player"),
        "team": leg.get("team"), "opp": leg.get("opp"),
        "event_id": leg.get("event_id"), "tip_utc": leg["tip_utc"],
        "ask": leg.get("ask"), "bid": leg.get("bid"), "quote_ts": leg.get("quote_ts"),
        "prod_model_p": leg.get("prod_model_p"), "prod_cal_p": leg.get("prod_cal_p"),
        "prod_proj_min": leg.get("prod_proj_min"),
        "mu": tw["mu_reb"] if series.startswith("KXNBAREB") else tw["mu_pts"],
        "r36": tw["r36"], "pmin": tw["pmin"], "l3": tw["l3"], "ratio": tw["ratio"],
        "is_c": bool(is_c),
        "p_shape": lad["p_shape"] if lad else None,
        "p_blend": lad["p_blend"] if lad else None,
        "p_max": lad["p_max"] if lad else None,
        "opp_def_z": opp_z, "spread": leg.get("spread"), "tpd": leg.get("tpd"),
        "vendor_snapshot_date": snap if vendor_ok else None,
        "bbi_absent": bbi is None, "ctg_absent": ctg is None,
        "bbi_role_def": bbi["role_def"] if bbi else None,
        "bbi_arch": bbi["arch"] if bbi else None,
        "bbi_min": bbi["min"] if bbi else None,
        "ctg_mpg": ctg["mpg"] if ctg else None,
        "ctg_usg": ctg["usg"] if ctg else None,
        "ctg_astp": ctg["astp"] if ctg else None,
        "opp_dleb": team_dleb.get(leg.get("opp_vendor_team")) if vendor_ok else None,
        "flags": flags,
        "bp87_pass": bp87_pass,
        "valid": valid,
        "result": None, "actual": None, "graded_at_pt": None,
    }
    return row


# ---------------------------------------------------------------- selftest
def selftest():
    """Golden values from the executed jq passes (report section 8.3)."""
    cases = [
        ("Vucevic", {"mu_reb": 4.1, "r36": 10.774, "pmin": 13.7, "l3": 30.0},
         (0.010, 0.075, 0.179)),
        ("Carter", {"mu_reb": 8.85, "r36": 10.261, "pmin": 31.05, "l3": 27.333},
         (0.164, 0.169, 0.171)),
    ]
    ok = True
    for name, tw, want in cases:
        tw = dict(tw, ratio=tw["l3"] / tw["pmin"], mu_pts=0.0)
        lad = reb_ladder(12, tw, True)
        got = (lad["p_shape"], lad["p_blend"], lad["p_max"])
        for g, w in zip(got, want):
            if abs(g - w) > 0.002:
                ok = False
        print(name, [round(x, 4) for x in got], "want", want)
    tw = {"mu_reb": 4.1, "r36": 10.774, "pmin": 13.7, "l3": 30.0,
          "ratio": 30.0 / 13.7, "mu_pts": 0.0}
    fl = reb_no_flags(0.89, reb_ladder(12, tw, True), tw, True, 18.58)
    print("Vucevic flags at ask 0.89:", fl)
    ok = ok and fl == ["RC_ROLE", "RC_OVER5", "RC_STALE"]
    assert num("-") is None and num("") is None
    assert num('1,035') == 1035.0 and num("+8.7") == 8.7 and num("16.9%") == 16.9
    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--repo", default=".")
    ap.add_argument("--snapshot", help="vendor snapshot date YYYY-MM-DD")
    ap.add_argument("--legs", help="JSONL of pre-tip legs (see shadow_row docstring)")
    ap.add_argument("--windows", help="JSONL: athlete_id, pos, window[{min,reb,pts}] oldest first")
    ap.add_argument("--out", help="shadow JSONL to append to")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not (a.snapshot and a.legs and a.windows and a.out):
        ap.error("--snapshot, --legs, --windows and --out are required")
    vendor = load_vendor(a.repo, a.snapshot)
    dleb = team_d_lebron(vendor)
    win = {}
    with open(a.windows, encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                r = json.loads(line)
                win[r["athlete_id"]] = r
    n = 0
    with open(a.legs, encoding="utf-8") as fh, open(a.out, "a", encoding="utf-8") as out:
        for line in fh:
            if not line.strip():
                continue
            leg = json.loads(line)
            w = win.get(leg["athlete_id"])
            tw = twins(w["window"]) if w else None
            if tw is None:
                continue  # fewer than 8 prior games: no row, no flag
            row = shadow_row(leg, tw, vendor, a.snapshot, dleb, w.get("pos") == "C")
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            n += 1
    print("wrote", n, "shadow rows to", a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
