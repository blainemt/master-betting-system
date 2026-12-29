#!/usr/bin/env python3
"""mlb03_pull_air_wind.py -- CLA-257 prototype for catalog item MLB-03
(barrel % and pull-air-ball % against park and wind).

STATUS: this file is a line-for-line port of the inline jq stages recorded in
README.md.  The jq stages were executed on 2026-12-27; THIS PYTHON FILE WAS NOT
(python is refused in the research runner).  Run test_mlb03_pull_air_wind.py
before trusting it: the tests assert the jq outputs saved beside this file.

Shadow only.  Reads JSONL files passed on the command line, writes JSONL.
No database, no network, no production import.  Every emitted row carries
action "none", p_adjust 0 and stake_impact_usd 0.

Stages
  A  batter_game_counts   pitch rows            -> batter-game batted-ball counts
  B  build_state          counts, slate date    -> as-of shrunk batter rates
  C  game_wind            wind speed/direction  -> centre-field, lateral, pull-side mph
  D  feed_rows            state + slate + wind  -> shadow feed rows (schema cla257.mlb03.v1)
  E  annotate_*_leg       leg + feed row        -> flags for the builders and the audit
"""
import argparse
import json
import math
import sys

SCHEMA = "cla257.mlb03.v1"
FEATURE_VERSION = "cla257_v1"

K = {
    "seed_barrel": 0.085,        # league barrels per batted ball; ASSUMED seed, replaced by data as it accrues
    "seed_pull_air": 0.168,      # league pulled air balls per batted ball; ASSUMED seed
    "m_league": 2000.0,          # batted balls of weight on the seeds
    "m_barrel": 100.0,           # shrink constant, batted balls (CLA-167 section 3.1)
    "m_pull_air": 120.0,         # shrink constant, batted balls with coordinates
    "qual_bbe": 60,              # batted balls needed to enter the tercile cut
    "min_qual": 150,             # qualified hitters needed before the cut is used
    "cut_fallback_mult": 1.15,   # cut = 1.15 x league rate until then
    "low_bbe": 40,
    "spray_pull_deg": 15.0,
    "pull_line_deg": 30.0,
    "w_flag_mph": 8.0,
    "wind_in_floor_mph": 10.0,
    "wind_out_ceil_mph": 10.0,
    "tilt_cap_mph": 15.0,
    "gamma_in_floor": 0.126,     # walk-forward fit on 2023-2024 (report section 7.3); not promoted
    "floor_gap_max": -4.5,
    "ceil_gap_min": 6.0,
}

TB = {"single": 1, "double": 2, "triple": 3, "home_run": 4}
ROOF_CONDS = ("Dome", "Roof Closed")
# Direction the wind TRAVELS, in degrees clockwise from the home-plate-to-centre-field line
# (negative = toward left field).
LABEL_TRAVEL = {
    "Out To CF": 0.0, "Out To RF": 45.0, "L To R": 90.0, "In From LF": 135.0,
    "In From CF": 180.0, "In From RF": -135.0, "R To L": -90.0, "Out To LF": -45.0,
}
SECTORS = ["Out To CF", "Out To RF", "L To R", "In From LF",
           "In From CF", "In From RF", "R To L", "Out To LF"]


def r3(x):
    return None if x is None else round(x, 3)


def r4(x):
    return None if x is None else round(x, 4)


def _num(x):
    if x is None or x == "":
        return None
    return float(x)


def shr(num, den, mu, m):
    """Shrunk rate: (num + m*mu) / (den + m)."""
    return (num + m * mu) / (den + m)


def logit(p):
    return math.log(p / (1.0 - p))


def inv_logit(z):
    return 1.0 / (1.0 + math.exp(-z))


# ----------------------------------------------------------------- stage A
def spray_deg(hc_x, hc_y):
    """Spray angle in degrees; negative = left field, 0 = centre."""
    return math.degrees(math.atan2(hc_x - 125.42, 198.27 - hc_y))


def is_pull(stand, spray):
    if spray is None:
        return False
    if stand == "R":
        return spray < -K["spray_pull_deg"]
    return spray > K["spray_pull_deg"]


def batter_game_counts(pitch_rows):
    """pitch_rows: dicts with the CLA-070 slim field names (gp, dt, bat, st, pth, home, away,
    tb, ab, ty, ev, lsa, hcx, hcy, bbt).  One output row per game, batter and batting side."""
    acc = {}
    for r in pitch_rows:
        key = (int(r["gp"]), int(r["bat"]), r["st"])
        a = acc.get(key)
        if a is None:
            top = r["tb"] == "Top"
            a = acc[key] = {
                "pk": key[0], "d": r["dt"], "bat": key[1], "stand": key[2], "pth": r["pth"],
                "team": r["away"] if top else r["home"],
                "opp": r["home"] if top else r["away"],
                "home": r["home"], "_ab": set(),
                "bbe": 0, "bbe_xy": 0, "brl": 0, "air": 0, "pull_air": 0, "hr": 0, "tb": 0,
            }
        a["_ab"].add(r["ab"])
        ev = r.get("ev") or ""
        if ev == "home_run":
            a["hr"] += 1
        a["tb"] += TB.get(ev, 0)
        if r.get("ty") != "X":
            continue
        a["bbe"] += 1
        if r.get("lsa") == "6":
            a["brl"] += 1
        x, y = _num(r.get("hcx")), _num(r.get("hcy"))
        if x is None or y is None:
            continue
        a["bbe_xy"] += 1
        if r.get("bbt") in ("fly_ball", "line_drive"):
            a["air"] += 1
            if is_pull(key[2], spray_deg(x, y)):
                a["pull_air"] += 1
    out = []
    for key in sorted(acc):
        a = acc[key]
        a["pa"] = len(a.pop("_ab"))
        out.append(a)
    return out


# ----------------------------------------------------------------- stage C
def wrap180(a):
    """Wrap to [-180, 180)."""
    return (a + 180.0) % 360.0 - 180.0


def travel_from_met(wind_from_deg, park_azimuth_deg):
    """Meteorological 'from' bearing and the park's home-to-centre compass bearing ->
    travel direction relative to the centre-field line."""
    return wrap180(wind_from_deg + 180.0 - park_azimuth_deg)


def label_from_travel(travel_deg):
    """Nearest of the eight field-relative labels the Stats API uses."""
    return SECTORS[int(round(wrap180(travel_deg) / 45.0)) % 8]


def project_wind(speed_mph, travel_deg, roof_closed):
    if roof_closed or travel_deg is None or not speed_mph:
        return {"w_cf": 0.0, "w_lat": 0.0, "w_pull_R": 0.0, "w_pull_L": 0.0}
    q = math.radians(travel_deg)
    p = math.radians(K["pull_line_deg"])
    return {
        "w_cf": speed_mph * math.cos(q),          # toward centre field
        "w_lat": speed_mph * math.sin(q),         # toward the right-field side
        "w_pull_R": speed_mph * math.cos(q + p),  # along a line 30 degrees left of centre
        "w_pull_L": speed_mph * math.cos(q - p),  # along a line 30 degrees right of centre
    }


def so_class(speed_mph, label, roof_closed):
    """CLA-167 signed wind: +speed for any Out label, -speed for any In label, else 0."""
    if roof_closed or not label:
        return 0.0
    if label.startswith("Out To"):
        return float(speed_mph)
    if label.startswith("In From"):
        return -float(speed_mph)
    return 0.0


def wind_class(label, roof_closed):
    if roof_closed:
        return "roof"
    if label not in LABEL_TRAVEL:
        return "calm_none_varies"
    if label.startswith("Out To"):
        return "out"
    if label.startswith("In From"):
        return "in"
    return "cross"


def game_wind(pk, date, speed_mph, cond=None, label=None, wind_from_deg=None,
              park_azimuth_deg=None, roof_closed=None, source=None, venue_id=None, venue=None):
    """Label mode (first-pitch string; grading only) or forecast mode (bearing + park azimuth)."""
    roof = bool(roof_closed) if roof_closed is not None else (cond in ROOF_CONDS)
    speed = float(speed_mph or 0.0)
    if wind_from_deg is not None and park_azimuth_deg is not None:
        travel = travel_from_met(wind_from_deg, park_azimuth_deg)
        label = label_from_travel(travel)
        source = source or "forecast"
    else:
        travel = LABEL_TRAVEL.get(label)
        source = source or "observed_first_pitch_label"
    w = project_wind(speed, travel, roof)
    return {
        "pk": pk, "d": date, "v": venue_id, "vn": venue, "roof": roof, "ws": speed_mph or 0,
        "wd": label, "travel_deg": None if roof else travel,
        "w_cf": r3(w["w_cf"]), "w_lat": r3(w["w_lat"]),
        "w_pull_R": r3(w["w_pull_R"]), "w_pull_L": r3(w["w_pull_L"]),
        "so_class": so_class(speed, label, roof), "wclass": wind_class(label, roof),
        "wx_source": source,
    }


def fit_park_azimuth(samples, min_n=30, min_r=0.85, min_speed=5.0):
    """Estimate a park's home-to-centre compass bearing from games that have BOTH a
    meteorological wind bearing and the field-relative first-pitch label.
    samples: iterable of (wind_from_deg, speed_mph, label).  Circular mean of
    (from + 180 - travel(label)); R is the mean resultant length."""
    est = [(f + 180.0 - LABEL_TRAVEL[lab]) % 360.0
           for f, s, lab in samples if lab in LABEL_TRAVEL and s >= min_speed]
    n = len(est)
    if n == 0:
        return {"n": 0, "azimuth_deg": None, "R": None, "ok": False}
    sn = sum(math.sin(math.radians(e)) for e in est)
    cs = sum(math.cos(math.radians(e)) for e in est)
    res = math.hypot(sn, cs) / n
    return {"n": n, "azimuth_deg": math.degrees(math.atan2(sn, cs)) % 360.0, "R": res,
            "ok": n >= min_n and res >= min_r}


# ----------------------------------------------------------------- stage B
def build_state(bg_rows, slate_date):
    """As-of state from batter-game rows dated STRICTLY before slate_date."""
    hist = [r for r in bg_rows if r["d"] < slate_date]
    mu_brl = shr(sum(r["brl"] for r in hist), sum(r["bbe"] for r in hist),
                 K["seed_barrel"], K["m_league"])
    mu_pa = {}
    for s in ("L", "R"):
        rows = [r for r in hist if r["stand"] == s]
        mu_pa[s] = shr(sum(r["pull_air"] for r in rows), sum(r["bbe_xy"] for r in rows),
                       K["seed_pull_air"], K["m_league"])
    batters = {}
    for r in hist:
        b = batters.setdefault(r["bat"], {"bat": r["bat"], "team": r["team"],
                                          "last_d": r["d"], "stands": {}})
        if r["d"] >= b["last_d"]:
            b["last_d"], b["team"] = r["d"], r["team"]
        s = b["stands"].setdefault(r["stand"], {"stand": r["stand"], "pa": 0, "bbe": 0,
                                                "bbe_xy": 0, "brl": 0, "pull_air": 0})
        for k in ("pa", "bbe", "bbe_xy", "brl", "pull_air"):
            s[k] += r[k]
    qual = sorted(shr(s["pull_air"], s["bbe_xy"], mu_pa[s["stand"]], K["m_pull_air"])
                  for b in batters.values() for s in b["stands"].values()
                  if s["bbe_xy"] >= K["qual_bbe"])
    cut = qual[(len(qual) * 2) // 3] if len(qual) >= K["min_qual"] else None
    return {"slate_date": slate_date, "mu_barrel": mu_brl, "mu_pull_air": mu_pa,
            "batters": batters, "pull_air_cut": cut, "n_hist_rows": len(hist),
            "asof_max_game_date": max((r["d"] for r in hist), default=None)}


# ----------------------------------------------------------------- stage D
def _consumer():
    return {
        "parlay_builder": {"use": "log_only", "veto": False, "prot_required_on_yes": True,
                           "protected_picks_required": True},
        "dabble_16": {"use": "log_only", "leg_count_required": 16},
        "prebet_audit": {"use": "log_only", "veto": False},
    }


def feed_rows(state, slate_games, team_ids, wind_by_pk, pf_hr_log=None):
    """slate_games: [{pk, t, hid, aid}]; team_ids: {team abbreviation: team id};
    wind_by_pk: {pk: game_wind row}; pf_hr_log: optional {(venue_id, stand): log HR park factor}."""
    d = state["slate_date"]
    mub = state["mu_barrel"]
    out = []
    for bat in sorted(state["batters"]):
        b = state["batters"][bat]
        tid = team_ids.get(b["team"])
        stands = list(b["stands"].values())
        s = max(stands, key=lambda z: (z["pa"], z["stand"]))
        mp = state["mu_pull_air"][s["stand"]]
        n_bbe = sum(z["bbe"] for z in stands)
        bb = shr(sum(z["brl"] for z in stands), n_bbe, mub, K["m_barrel"])
        pb = shr(s["pull_air"], s["bbe_xy"], mp, K["m_pull_air"])
        cut = state["pull_air_cut"]
        thr = cut if cut is not None else K["cut_fallback_mult"] * mp
        for g in slate_games:
            if tid is None or tid not in (g["hid"], g["aid"]):
                continue
            w = wind_by_pk.get(g["pk"])
            wp = None if w is None else (w["w_pull_R"] if s["stand"] == "R" else w["w_pull_L"])
            wcf = None if w is None else w["w_cf"]
            pf = None
            if pf_hr_log is not None and w is not None:
                pf = pf_hr_log.get((w.get("v"), s["stand"]))
            flags = []
            if wp is not None and pb >= thr and wp >= K["w_flag_mph"]:
                flags.append("MLB03_PULLAIR_WIND_OUT")
            if wp is not None and pb >= thr and wp <= -K["w_flag_mph"]:
                flags.append("MLB03_PULLAIR_WIND_IN")
            aflags = []
            if n_bbe < K["low_bbe"]:
                aflags.append("LOW_BBE_UNDER_40")
            if len(stands) > 1:
                aflags.append("SWITCH_HITTER_STAND_ASSUMED")
            src = None if w is None else w.get("wx_source", "observed_first_pitch_label")
            if w is None:
                aflags.append("WX_MISSING")
            elif src != "forecast":
                aflags.append("WX_OBSERVED_NOT_FORECAST")
            if pf is None:
                aflags.append("PARK_HR_FACTOR_MISSING")
            if cut is None:
                aflags.append("PULL_AIR_CUT_FALLBACK")
            out.append({
                "schema": SCHEMA, "row_type": "batter", "sport": "mlb", "slate_date": d,
                "game_pk": g["pk"], "first_pitch_utc": g.get("t"), "batter_id": bat,
                "team": b["team"], "is_home": g["hid"] == tid, "stand_used": s["stand"],
                "asof_max_game_date": b["last_d"], "n_bbe": n_bbe,
                "n_bbe_xy_stand": s["bbe_xy"], "barrel_b": r4(bb), "pull_air_b": r4(pb),
                "lg_barrel": r4(mub), "lg_pull_air": r4(mp),
                "pull_air_idx": r4(pb / mp), "barrel_idx": r4(bb / mub),
                "pull_air_cut": r4(thr),
                "pull_air_cut_source": "asof_tercile" if cut is not None else "fallback_1.15x_league",
                "roof": None if w is None else w["roof"], "wx_source": src,
                "w_cf_mph": wcf, "w_lat_mph": None if w is None else w["w_lat"],
                "w_pull_mph": wp,
                "x_pa_pull": None if wp is None else r4((pb / mp - 1.0) * wp / 10.0),
                "x_brl_cf": None if wcf is None else r4((bb / mub - 1.0) * wcf / 10.0),
                "pf_hr_log": pf,
                "x_brl_park": None if pf is None else r4((bb / mub - 1.0) * pf),
                "flags": flags,
                "audit": {"asof_ok": b["last_d"] < d, "flags": aflags},
                "consumer": _consumer(), "shadow_only": True, "p_adjust": 0,
                "stake_impact_usd": 0, "action": "none", "graded": None,
            })
    return out


# ----------------------------------------------------------------- stage E
def annotate_total_leg(leg, gw, gamma=None):
    """leg: {leg_id, game_pk, side 'YES_OVER'|'NO_OVER', rung, close_total, p_market_fail}.
    gw: a game_wind row.  Returns a shadow row; never changes the leg."""
    gamma = K["gamma_in_floor"] if gamma is None else gamma
    gap = leg["rung"] - leg["close_total"]
    so = gw["so_class"]
    flags, p = [], leg["p_market_fail"]
    if leg["side"] == "YES_OVER" and gap <= K["floor_gap_max"] and so <= -K["wind_in_floor_mph"]:
        flags.append("MLB03_WIND_IN_FLOOR")
        p = inv_logit(logit(p) + gamma * min(-so, K["tilt_cap_mph"]) / 10.0)
    if leg["side"] == "NO_OVER" and gap >= K["ceil_gap_min"] and so >= K["wind_out_ceil_mph"]:
        flags.append("MLB03_WIND_OUT_CEIL")          # annotation only, no tilt
    return {
        "schema": SCHEMA, "row_type": "total_leg", "sport": "mlb", "leg_id": leg["leg_id"],
        "game_pk": leg["game_pk"], "side": leg["side"], "rung": leg["rung"],
        "close_total": leg["close_total"], "gap": gap, "roof": gw["roof"],
        "wx_source": gw.get("wx_source"), "wind_label": gw["wd"], "wind_speed_mph": gw["ws"],
        "so_class_mph": so, "w_cf_mph": gw["w_cf"], "w_lat_mph": gw["w_lat"],
        "p_market_fail": leg["p_market_fail"], "p_shadow_fail": p, "flags": flags,
        "consumer": _consumer(), "shadow_only": True, "p_adjust": 0, "stake_impact_usd": 0,
        "action": "none",
    }


def annotate_batter_leg(leg, row):
    """leg: {leg_id, game_pk, batter_id, market 'HR'|'TB'|'HIT'|'HRR', rung, side 'YES'|'NO'}.
    row: the batter feed row for the same game and batter."""
    ceiling_leg = leg["side"] == "NO" and (leg["market"] == "HR" or
                                           (leg["market"] == "TB" and leg["rung"] >= 4))
    leg_flags = [f for f in row["flags"] if ceiling_leg]
    return {
        "schema": SCHEMA, "row_type": "batter_leg", "sport": "mlb", "leg_id": leg["leg_id"],
        "game_pk": leg["game_pk"], "batter_id": leg["batter_id"], "market": leg["market"],
        "rung": leg["rung"], "side": leg["side"],
        "prot_required": leg["side"] == "YES",        # *PROT on every YES player prop
        "protected_picks_required": True,
        "yes_floor_eligible": False,                  # no MLB batter YES leg reaches 90%
        "replacement_rule": "DIFFERENT_PLAYER_NOT_TIGHTER_RUNG",
        "pull_air_b": row["pull_air_b"], "barrel_b": row["barrel_b"],
        "pull_air_idx": row["pull_air_idx"], "w_pull_mph": row["w_pull_mph"],
        "x_pa_pull": row["x_pa_pull"], "flags": leg_flags,
        "audit_status": "UNVERIFIED" if (not row["audit"]["asof_ok"] or
                                         "WX_MISSING" in row["audit"]["flags"]) else "PASS",
        "audit_flags": row["audit"]["flags"],
        "consumer": _consumer(), "shadow_only": True, "p_adjust": 0, "stake_impact_usd": 0,
        "action": "none",
    }


def postmortem_row(feed_row, bg_row, observed_gw):
    """Grade one batter feed row after the game.  bg_row: the stage A row for that batter-game
    (None if he did not bat).  observed_gw: game_wind built from the first-pitch label."""
    wp_obs = None
    if observed_gw is not None:
        wp_obs = observed_gw["w_pull_R"] if feed_row["stand_used"] == "R" else observed_gw["w_pull_L"]
    hr = None if bg_row is None else bg_row["hr"]
    tags = []
    if hr and bg_row["pull_air"] >= 1:
        tags.append("HR_GAME_WITH_PULLED_AIR_BALL")
    if (feed_row["w_pull_mph"] is not None and wp_obs is not None
            and abs(feed_row["w_pull_mph"] - wp_obs) >= 5.0):
        tags.append("WIND_FORECAST_MISS_5MPH")
    return {
        "schema": "cla257.mlb03.pm.v1", "game_pk": feed_row["game_pk"],
        "batter_id": feed_row["batter_id"], "flags": feed_row["flags"],
        "w_pull_mph_feed": feed_row["w_pull_mph"], "w_pull_mph_observed": wp_obs,
        "pa": None if bg_row is None else bg_row["pa"],
        "bbe": None if bg_row is None else bg_row["bbe"],
        "pull_air": None if bg_row is None else bg_row["pull_air"],
        "brl": None if bg_row is None else bg_row["brl"],
        "hr": hr, "tb": None if bg_row is None else bg_row["tb"],
        "no_hr_leg_hit": None if hr is None else hr == 0, "tags": tags,
    }


# ----------------------------------------------------------------- CLI
def _read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _write_jsonl(rows, path):
    with open(path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-257 MLB-03 shadow feed (prototype)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("bg"); a.add_argument("--pitches", required=True); a.add_argument("--out", required=True)
    c = sub.add_parser("gw"); c.add_argument("--wx", required=True); c.add_argument("--out", required=True)
    f = sub.add_parser("feed")
    for name in ("--bg", "--gw", "--games", "--date", "--out"):
        f.add_argument(name, required=True)
    f.add_argument("--map-date", default=None,
                   help="date whose games map team abbreviations to ids (default: day before --date)")
    args = ap.parse_args(argv)
    if args.cmd == "bg":
        _write_jsonl(batter_game_counts(_read_jsonl(args.pitches)), args.out)
    elif args.cmd == "gw":
        last = {}
        for r in _read_jsonl(args.wx):          # keep the last row per game, as the jq stage does
            last[r["pk"]] = r
        _write_jsonl([game_wind(r["pk"], r["d"], r.get("ws"), cond=r.get("cond"), label=r.get("wd"),
                                venue_id=r.get("v"), venue=r.get("vn"))
                      for _, r in sorted(last.items())], args.out)
    else:
        bg = _read_jsonl(args.bg)
        games = _read_jsonl(args.games)
        gpk = {g["pk"]: g for g in games}
        team_ids = {}
        for r in bg:
            if r["d"] < args.date and r["pk"] in gpk:
                g = gpk[r["pk"]]
                team_ids[r["team"]] = g["hid"] if r["team"] == r["home"] else g["aid"]
        wind = {r["pk"]: r for r in _read_jsonl(args.gw)}
        slate = [g for g in games if g["d"] == args.date]
        _write_jsonl(feed_rows(build_state(bg, args.date), slate, team_ids, wind), args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
