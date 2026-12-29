#!/usr/bin/env python3
"""CLA-287 implementation prototype: candidate X handles for the "AI & Betting Alpha" list.

STATUS: NOT EXECUTED. Python is refused in the Claude Architect parallel runner, so this
port was written against the jq stage programs saved beside it (s1_*.jq ... s7_*.jq), which
are the executed reference. tests/test_cla287.py asserts row-for-row parity with the jq
outputs; run it once on a box where Python is allowed before anyone relies on this file.

Research / shadow only. Reads JSON, JSONL and CSV files. Writes only under --out.
No network, no database, no orders, no RFQs, no production imports.

Outputs (schemas documented in the CLA-287 report, section 7):
  nhl_no_pts_low_ixg_shadow_<date>.jsonl  schema cla287.nhl_no_pts_low_ixg.v1
  handle_claims_shadow.jsonl              schema cla287.handle_claim.v1
  handle_registry.jsonl                   schema cla287.handle_registry.v1
  evaluation.json                         walk-forward Brier / calibration summary

The flag never changes a leg probability: p_leg is the Kalshi mid. builder_hint "prefer"
is a ranking preference among NO 2+ NHL points ceilings that already pass every gate.
"""
import argparse
import csv
import datetime as _dt
import json
import math
import re
import sys
from pathlib import Path

SCHEMA_SHADOW = "cla287.nhl_no_pts_low_ixg.v1"
SCHEMA_CLAIM = "cla287.handle_claim.v1"
SCHEMA_REGISTRY = "cla287.handle_registry.v1"
FLAG_ID = "NHL_NO_PTS_LOW_IXG"
IXG60_CUT = 0.591          # prior-season individual xG per 60, all situations; frozen (set on Dec 3-6, 2026)
MIN_GP = 20
PRIOR_SEASON = 2025        # finished 2025-26 MoneyPuck file; leak-free for 2026-27 legs
MIN_ASK = 0.90
MAX_WIDTH_C = 4            # integer cents; 5c or wider is excluded
SNOWFLAKE_EPOCH_MS = 1288834974657
MIN_CLAIMS_FOR_TRIAGE = 10
MIN_CLAIMS_FOR_PROMOTION_TEST = 200

AUDIT_PREFER = "shadow: low prior-season ixG skater; NO 2+ ranking preference only; leg probability stays the mid"
AUDIT_UNKNOWN = "shadow: no unique prior-season MoneyPuck row"
AUDIT_NEUTRAL = "shadow: not flagged"

CANDIDATES = [
    {"brand": "MoneyPuck", "handle": "moneypuckdotcom", "token": "moneypuck", "verified": True, "sport": "nhl",
     "publishes": "xG, GSAx, starting-goalie probability (season tables on X; model data on website/CSV)"},
    {"brand": "Evolving-Hockey", "handle": "evolvinghockey", "token": "evolvinghockey", "verified": True, "sport": "nhl",
     "publishes": "xG, GAR/RAPM, deployment"},
    {"brand": "Unabated", "handle": None, "token": "unabated", "verified": False, "sport": "multi",
     "publishes": "market-based prop projections"},
    {"brand": "Dunks & Threes", "handle": None, "token": "dunksandthrees", "verified": False, "sport": "nba",
     "publishes": "NBA impact metric and projections"},
    {"brand": "Outlier", "handle": None, "token": "outlier", "verified": False, "sport": "multi",
     "publishes": "historical hit-rate lights"},
    {"brand": "Props.cash", "handle": None, "token": "propscash", "verified": False, "sport": "multi",
     "publishes": "historical hit-rate lights"},
    {"brand": "Dimers", "handle": None, "token": "dimers", "verified": False, "sport": "multi",
     "publishes": "team-total anchored projections"},
    {"brand": "Pikkit", "handle": None, "token": "pikkit", "verified": False, "sport": "multi",
     "publishes": "bet tracking and copy-bet links"},
]

TEAM_MAP = {"MIN": "MIN", "WAS": "WSH", "Minnesota Vikings": "MIN"}


# ---------------------------------------------------------------- helpers
def jround(x):
    """jq round(): half away from zero (C round), not Python's banker's rounding."""
    if x is None:
        return None
    r = math.floor(abs(x) + 0.5)
    return int(r if x >= 0 else -r)


def r4(x):
    return None if x is None else jround(x * 10000) / 10000


def num(s):
    """jq tonumber on a string; integral values come back as int so JSON matches jq output."""
    v = float(s)
    return int(v) if v.is_integer() else v


def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as fh:
        for row in rows:
            fh.write(json.dumps(row) + "\n")


def norm_name(name):
    """jq: ascii_downcase | gsub("\\(.*\\)"; "") | gsub("[^a-z]"; "")  (greedy parenthesis strip)."""
    s = (name or "").lower()
    s = re.sub(r"\(.*\)", "", s)
    return re.sub(r"[^a-z]", "", s)


# ---------------------------------------------------------------- S1: prior-season ixG table
def mp_rows_from_csv(path):
    """MoneyPuck skater CSV -> rows shaped like CLA-197 mp_feat.jsonl (fields used here only)."""
    m = re.search(r"moneypuck_skaters_(\d+)\.csv", str(path))
    yr = int(m.group(1)) if m else None
    out = []
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            if row.get("situation") not in ("all", "5on5"):
                continue
            out.append({
                "yr": yr,
                "nm": re.sub(r"[^a-z]", "", row["name"].lower()),
                "tm": row["team"], "pos": row["position"], "sit": row["situation"],
                "gp": num(row["games_played"]), "toi": num(row["icetime"]),
                "ixg": num(row["I_F_xGoals"]),
            })
    return out


def build_ixg_prior(mp_rows):
    """Mirror of s1_ixg_prior.jq. Returns rows sorted by name key."""
    keep = []
    for r in mp_rows:
        if r.get("yr") == PRIOR_SEASON and r.get("sit") == "all" and r.get("gp", 0) >= MIN_GP and r.get("toi", 0) > 0:
            keep.append({"nm": r["nm"], "pos": "D" if r.get("pos") == "D" else "F", "tm": r.get("tm"),
                         "gp": r["gp"], "ixg60": r["ixg"] / r["toi"] * 3600})
    groups = {}
    for r in keep:
        groups.setdefault(r["nm"], []).append(r)
    out = []
    for nm in sorted(groups):
        g = groups[nm]
        one = len(g) == 1
        by_pos = {}
        for pos in sorted({x["pos"] for x in g}):
            gp_rows = [x for x in g if x["pos"] == pos]
            by_pos[pos] = gp_rows[0]["ixg60"] if len(gp_rows) == 1 else None
        out.append({"nm": nm, "n": len(g), "amb": len(g) > 1,
                    "ixg60": g[0]["ixg60"] if one else None,
                    "pos": g[0]["pos"] if one else None,
                    "gp": g[0]["gp"] if one else None,
                    "tm": g[0]["tm"] if one else None,
                    "by_pos": by_pos})
    return out


# ---------------------------------------------------------------- S2: normalised leg rows
def normalize_hist(r):
    """s2a_hist.jq on CLA-197 nhl_legs.jsonl (pp_ixg60 is signed by s, so pp_ixg60 * s is the raw value)."""
    return {"src": "hist", "slate_date": r["d"], "leg": r["k"] + ":" + r["sd"], "ticker": r["k"],
            "player_key": r["nm"], "th": r["th"], "sd": r["sd"], "ask": r["ask"], "bid": r["bid"],
            "logged_at": None, "tip": None,
            "ixg60": None if r.get("pp_ixg60") is None else r["pp_ixg60"] * r["s"],
            "amb": False, "y": r.get("y"), "cp": r.get("cp")}


def normalize_dec26(r):
    """s2b_dec26.jq on CLA-197 nhl_dec26.jsonl."""
    return {"src": "dec26", "slate_date": "2026-12-26", "leg": r["leg"], "ticker": r["leg"].split(":")[0],
            "player_key": r["nm"], "th": r["th"], "sd": r["sd"], "ask": r["ask"], "bid": r["bid"],
            "logged_at": r.get("logged"), "tip": None, "ixg60": r.get("ixg60"), "amb": r.get("amb"),
            "y": r.get("y"), "cp": r.get("cp")}


def last_pregame(tracker_rows):
    """Latest row per leg with logged_at < tip. Ties keep the later input row (jq max_by)."""
    best = {}
    for row in tracker_rows:
        la, tip = row.get("logged_at"), row.get("tip")
        if la is None or tip is None or not la < tip:
            continue
        cur = best.get(row["leg"])
        if cur is None or la >= cur["logged_at"]:
            best[row["leg"]] = row
    return [best[k] for k in sorted(best)]


def normalize_tracker(rows, prior, src, slate_date):
    """s2c_dec27.jq: last pre-game quote per leg, name-only lookup into the S1 table."""
    by_nm = {p["nm"]: p for p in prior}
    out = []
    for r in last_pregame(rows):
        nm = norm_name(r.get("player"))
        p = by_nm.get(nm)
        out.append({"src": src, "slate_date": slate_date, "leg": r["leg"], "ticker": r["ticker"],
                    "player_key": nm, "th": r.get("threshold"), "sd": r.get("side"),
                    "ask": r.get("ask"), "bid": r.get("bid"), "logged_at": r["logged_at"], "tip": r["tip"],
                    "ixg60": None if p is None else p["ixg60"],
                    "amb": False if p is None else p["amb"], "y": None, "cp": r.get("cal_p")})
    return out


# ---------------------------------------------------------------- S3: shadow rows
def exclusion_reason(l):
    if l.get("sd") != "no":
        return "side_not_no"
    if l.get("th") not in (2, 3):
        return "threshold_not_2_or_3"
    if l.get("ask") is None or l.get("bid") is None:
        return "no_quote"
    if l["ask"] < MIN_ASK:
        return "ask_below_90c"
    if jround((l["ask"] - l["bid"]) * 100) > MAX_WIDTH_C:
        return "quote_width_5c_plus"
    if l.get("logged_at") is not None and l.get("tip") is not None and l["logged_at"] >= l["tip"]:
        return "quote_not_pregame"
    return None


def shadow_row(l):
    x = exclusion_reason(l)
    st = "ambiguous_name" if l.get("amb") else ("no_prior_row" if l.get("ixg60") is None else "ok")
    u = x is None
    f = (l["ixg60"] < IXG60_CUT) if (u and st == "ok") else None
    quoted = l.get("ask") is not None and l.get("bid") is not None
    mid = r4((l["ask"] + l["bid"]) / 2) if quoted else None
    th = l.get("th")
    if not u:
        hint = "n/a"
    elif f is None:
        hint = "unknown"
    elif f and th == 2:
        hint = "prefer"
    else:
        hint = "neutral"
    return {
        "schema": SCHEMA_SHADOW, "flag_id": FLAG_ID, "src": l.get("src"), "slate_date": l.get("slate_date"),
        "leg": l.get("leg"), "ticker": l.get("ticker"), "player_key": l.get("player_key"),
        "threshold": th, "side": l.get("sd"), "logged_at": l.get("logged_at"), "tip": l.get("tip"),
        "ask": l.get("ask"), "bid": l.get("bid"), "mid": mid,
        "width_c": jround((l["ask"] - l["bid"]) * 100) if quoted else None,
        "in_universe": u, "exclusion_reason": x,
        "ixg60_prior": r4(l.get("ixg60")), "ixg_status": st, "cut": IXG60_CUT, "flag": f,
        "tier": "A_rank_pref" if th == 2 else ("B_log_only" if th == 3 else None),
        "builder_hint": hint, "p_leg": mid, "p_leg_source": "kalshi_mid", "y": l.get("y"),
    }


def _event_token(ticker):
    return ticker.split("-")[1]


def add_alt_players(rows):
    """Per slate: for each "prefer" row, up to 3 other "prefer" legs on a different player AND a
    different game, highest ask first. This is the exposure-cap switch list: when the flagged
    player's safer rung is capped, switch player; never move to a tighter rung."""
    slates = {}
    for r in rows:
        slates.setdefault(r["slate_date"], []).append(r)
    out = []
    for sd in sorted(slates):
        S = slates[sd]
        for r in S:
            if r["builder_hint"] == "prefer":
                cand = [s for s in S if s["builder_hint"] == "prefer" and s["player_key"] != r["player_key"]
                        and _event_token(s["ticker"]) != _event_token(r["ticker"])]
                cand = sorted(cand, key=lambda s: 0 - s["ask"])[:3]
                alt = [s["leg"] for s in cand]
            else:
                alt = []
            row = dict(r)
            row["alt_players"] = alt
            h = row["builder_hint"]
            row["audit_note"] = (AUDIT_PREFER if h == "prefer" else AUDIT_UNKNOWN if h == "unknown"
                                 else AUDIT_NEUTRAL if h == "neutral" else None)
            out.append(row)
    return out


def build_shadow(legs):
    return add_alt_players([shadow_row(l) for l in legs])


# ---------------------------------------------------------------- S5: placed-ticket join
def placed_flag_rows(placed_raw, prior):
    """s5_placed.jq: name + F/D lookup through by_pos (no quote width in legs_all, so ask only)."""
    by_nm = {p["nm"]: p for p in prior}
    out = []
    for r in placed_raw:
        nm = norm_name(r.get("player") or "")
        pk = "D" if r.get("pos") == "D" else "F"
        p = by_nm.get(nm)
        v = None if p is None else p["by_pos"].get(pk)
        row = dict(r)
        row.update({"nm": nm, "ixg60": v, "flag": None if v is None else v < IXG60_CUT,
                    "y": 1 if r.get("result") == "hit" else (0 if r.get("result") == "miss" else None),
                    "univ": (r.get("sd") == "no" and r.get("thr") in (2, 3) and r.get("ask") is not None
                             and r["ask"] >= 0.9)})
        out.append(row)
    return out


# ---------------------------------------------------------------- S6: claims ledger
def box_extract(summary, name_re=r"Diggs|Jayden Daniels|Croskey-Merritt|Kirk Cousins", game="WAS@MIN"):
    """s6_box_extract.jq on an ESPN NFL summary JSON."""
    comp = summary["header"]["competitions"][0]
    stats = []
    for team in summary["boxscore"]["players"]:
        for cat in team["statistics"]:
            keys = cat["keys"]
            for a in cat["athletes"]:
                vals = a["stats"]
                n = max(len(keys), len(vals))
                pairs = [(keys[i] if i < len(keys) else None, vals[i] if i < len(vals) else None) for i in range(n)]
                stats.append({"n": a["athlete"]["displayName"], "cat": cat["name"], "v": {k: v for k, v in pairs}})
    return {"game": game, "event_id": summary["header"]["id"], "start_utc": comp["date"],
            "winner": [c["team"]["abbreviation"] for c in comp["competitors"] if c.get("winner")][0],
            "final": " ".join(c["team"]["abbreviation"] + " " + c["score"] for c in comp["competitors"]),
            "stats": [s for s in stats if re.search(name_re, s["n"])]}


def snowflake_created_at(post_id):
    q = math.floor(float(post_id) / 4194304)
    secs = math.floor((q + SNOWFLAKE_EPOCH_MS) / 1000)
    return _dt.datetime.fromtimestamp(secs, _dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


CSV_HEAD_RE = re.compile(r"^(?P<f>([^,]*,){15})(?P<note>.*)")


def parse_claims_csv(text):
    rows = []
    for line in text.split("\n"):
        if not line or line.startswith("{") or line.startswith("date,"):
            continue
        m = CSV_HEAD_RE.match(line)
        if not m:
            continue
        c = m.group("f").split(",")
        rows.append({"date": c[0], "player": c[1], "market": c[2], "line": None if c[3] == "" else num(c[3]),
                     "claim_p": num(c[4]), "market_p_post": None if c[5] == "" else num(c[5]),
                     "side": c[6], "claim_type": c[7], "game": c[8], "source_url": c[13], "post_id": c[14]})
    return rows


def grade_claims(claims, box):
    S = {s["n"] + "|" + s["cat"]: s["v"] for s in box["stats"]}
    out = []
    for i, c in enumerate(claims):
        h = re.search(r"x.com/(?P<h>[^/]+)/status", c["source_url"]).group("h").lower()
        ct = snowflake_created_at(c["post_id"])
        mk, p = c["market"], c["player"]
        if mk == "receiving_yards":
            act = num(S[p + "|receiving"]["receivingYards"])
        elif mk == "completions":
            act = num(S[p + "|passing"]["completions/passingAttempts"].split("/")[0])
        elif mk == "rush_yards_ge_60_conditional_team_win":
            act = num(S[p + "|rushing"]["rushingYards"])
        elif mk == "interceptions_ge_2_conditional_team_win":
            act = num(S[p + "|passing"]["interceptions"])
        else:
            act = None
        if c["claim_type"] == "prop":
            hit = (1 if act > c["line"] else 0) if c["side"] == "OVER" else (1 if act < c["line"] else 0)
        elif c["claim_type"] == "team_ml":
            hit = 1 if box["winner"] == TEAM_MAP.get(c["side"]) else 0
        elif c["claim_type"] == "conditional":
            hit = (1 if box["winner"] == TEAM_MAP.get(c["side"]) else 0) if act >= c["line"] else None
        else:
            hit = None
        start = box["start_utc"]
        start_cmp = re.sub(r"Z$", ":00Z", start)
        out.append({
            "schema": SCHEMA_CLAIM, "claim_id": c["post_id"] + "-" + str(i), "handle": h, "post_id": c["post_id"],
            "created_at": ct, "sport": "nfl", "core_sport": True, "game": c["game"], "event_id": box["event_id"],
            "start_time": start, "pre_game": ct < start_cmp, "player": p, "market": mk, "line": c["line"],
            "side": c["side"], "claim_type": c["claim_type"], "claim_p": c["claim_p"],
            "market_p_post": c["market_p_post"], "actual": act,
            "status": "void_condition_false" if hit is None else "graded", "hit": hit,
            "handle_prior_claims": 0, "gate_pass": False, "gate_fail": "handle_has_fewer_than_10_prior_claims",
        })
    return out


def claim_gate(claim, prior_claims_by_handle):
    """Claims gate (list hygiene): core sport, a probability, posted before start, and an account
    with >= 10 earlier claims. Everything else is logged, not triaged."""
    ok = (claim.get("core_sport") is True and claim.get("claim_p") is not None and claim.get("pre_game") is True
          and prior_claims_by_handle >= MIN_CLAIMS_FOR_TRIAGE)
    return ok


# ---------------------------------------------------------------- S7: handle registry
def handle_registry(tracked, posts, claims):
    T = {a["handle"].lower(): {"tier": a.get("tier"), "poi": len(a.get("posts_of_interest") or [])}
         for a in tracked["authors"]}
    P = []
    for r in posts:
        h = (r.get("user") or r.get("handle") or r.get("author") or "").lower()
        dt = r.get("first_seen") or r.get("seen_date") or str(r.get("added_pt"))[:10]
        P.append({"h": h, "dt": dt})
    out = []
    for c in CANDIDATES:
        pm = [p for p in P if p["h"] != "" and c["token"] in p["h"]]
        cg = [x for x in claims if x.get("handle") == c["handle"] and x.get("status") == "graded"]
        tracked_in = c["handle"] is not None and c["handle"] in T
        if not c["verified"]:
            status = "blocked_unverified"
        elif len(cg) >= MIN_CLAIMS_FOR_TRIAGE:
            status = "claims_triage_eligible"
        elif pm:
            status = "data_source_reference"
        else:
            status = "data_source_reference_no_posts"
        if not c["verified"]:
            action = "do_not_add_until_verified_by_hand"
        elif c["handle"] == "moneypuckdotcom":
            action = "record_tier_data_source; no spec queueing unless claims gate passes"
        else:
            action = "optional_data_source_entry; expect near-zero yield"
        dts = [p["dt"] for p in pm if p["dt"] is not None]
        out.append({
            "schema": SCHEMA_REGISTRY, "brand": c["brand"], "handle": c["handle"], "handle_verified": c["verified"],
            "sport": c["sport"], "publishes": c["publishes"], "in_tracked_authors": tracked_in,
            "posts_logged": len(pm), "matched_usernames": sorted({p["h"] for p in pm}),
            "last_seen": max(dts) if dts else None,
            "posts_of_interest": T[c["handle"]]["poi"] if tracked_in else 0,
            "claims_graded": len(cg), "registry_status": status,
            "probability_source_status": ("eligible_for_promotion_test" if len(cg) >= MIN_CLAIMS_FOR_PROMOTION_TEST
                                          else "reference_only"),
            "list_action": action,
        })
    return out


# ---------------------------------------------------------------- evaluation (e1 / e3 / e3b)
def _lg(p):
    return math.log(p / (1 - p))


def _sg(x):
    return 1 / (1 + math.exp(0 - x))


def _cl(p):
    return 0.005 if p < 0.005 else (0.995 if p > 0.995 else p)


def fit(R, useb):
    """12 Newton steps with ridge 1 on logit(p) = o + a + b*z (b fixed at 0 when useb is False)."""
    w = [0.0, 0.0]
    for _ in range(12):
        g0 = g1 = h00 = h01 = h11 = 0.0
        for r in R:
            p = _sg(r["o"] + w[0] + w[1] * r["z"])
            v = p * (1 - p)
            g0 += r["y"] - p
            g1 += (r["y"] - p) * r["z"]
            h00 += v
            h01 += v * r["z"]
            h11 += v * r["z"] * r["z"]
        if useb:
            det = (h00 + 1) * (h11 + 1) - h01 * h01
            w = [w[0] + ((h11 + 1) * g0 - h01 * g1) / det, w[1] + ((h00 + 1) * g1 - h01 * g0) / det]
        else:
            w = [w[0] + g0 / (h00 + 1), 0]
    return w


def cse(rows, f, key="d", scale=100000, div=100000):
    """Date-clustered mean and SE of f(row). scale/div reproduce the jq rounding of each pass."""
    groups = {}
    for r in rows:
        groups.setdefault(r[key], []).append(r)
    c = [{"n": len(g), "s": sum(f(r) for r in g)} for _, g in sorted(groups.items())]
    N = sum(x["n"] for x in c)
    m = sum(x["s"] for x in c) / N
    G = len(c)
    se = math.sqrt(sum((x["s"] - x["n"] * m) ** 2 for x in c) * G / (G - 1)) / N
    return {"m": jround(m * scale) / div, "se": jround(se * scale) / div, "dates": G}


def _st(rows):
    return {"n": len(rows), "miss": sum(1 for r in rows if r["y"] == 0),
            "hit": jround(sum(r["y"] for r in rows) / len(rows) * 1000) / 10,
            "ask": jround(sum(r["ask"] for r in rows) / len(rows) * 1000) / 10}


def walk_forward(shadow_rows, burn_in=4):
    """Mirror of e3_walkforward.jq."""
    G = [{"d": r["slate_date"], "y": r["y"], "q": r["mid"], "ask": r["ask"], "z": 1 if r["flag"] is True else 0,
          "x": r["ixg60_prior"], "th": r["threshold"]}
         for r in shadow_rows if r["in_universe"] and r["y"] is not None]
    D = sorted({g["d"] for g in G})
    P = []
    for t in range(burn_in, len(D)):
        d = D[t]
        tr = [g for g in G if g["d"] < d]
        R = [{"y": g["y"], "o": _lg(_cl(g["q"])), "z": g["z"]} for g in tr]
        w1, w2 = fit(R, False), fit(R, True)
        xs = sorted(g["x"] for g in tr if g["x"] is not None)
        cut = xs[math.floor(len(xs) / 3)]
        for g in G:
            if g["d"] != d:
                continue
            o = _lg(_cl(g["q"]))
            row = dict(g)
            row.update({"p1": _sg(o + w1[0]), "p2": _sg(o + w2[0] + w2[1] * g["z"]), "b": w2[1], "cut_t": cut,
                        "ft": None if g["x"] is None else g["x"] < cut})
            P.append(row)
    n = len(P)

    def brier(k):
        return jround(sum((r[k] - r["y"]) ** 2 for r in P) / n * 100000) / 100000

    def binidx(p):
        return 0 if p < 0.9 else (1 if p < 0.93 else (2 if p < 0.96 else 3))

    names = ["<90", "90-93", "93-96", "96+"]
    cal = []
    for b in sorted({binidx(r["p2"]) for r in P}):
        rs = [r for r in P if binidx(r["p2"]) == b]
        cal.append({"bin": names[b], "n": len(rs), "mean_p": jround(sum(r["p2"] for r in rs) / len(rs) * 1000) / 10,
                    "hit": jround(sum(r["y"] for r in rs) / len(rs) * 1000) / 10,
                    "mean_mid": jround(sum(r["q"] for r in rs) / len(rs) * 1000) / 10})
    bpath = []
    for d in sorted({r["d"] for r in P}):
        first = [r for r in P if r["d"] == d][0]
        bpath.append({"d": d, "b": jround(first["b"] * 1000) / 1000, "cut": jround(first["cut_t"] * 1000) / 1000})
    return {
        "n": n, "dates": len({r["d"] for r in P}),
        "brier_mid": brier("q"), "brier_int": brier("p1"), "brier_flag": brier("p2"),
        "d_int_vs_mid": cse(P, lambda r: (r["p1"] - r["y"]) ** 2 - (r["q"] - r["y"]) ** 2),
        "d_flag_vs_int": cse(P, lambda r: (r["p2"] - r["y"]) ** 2 - (r["p1"] - r["y"]) ** 2),
        "d_flag_vs_mid": cse(P, lambda r: (r["p2"] - r["y"]) ** 2 - (r["q"] - r["y"]) ** 2),
        "b_path": bpath, "cal": cal,
        "wf_cut_flag": _st([r for r in P if r["ft"] is True]),
        "wf_cut_other": _st([r for r in P if r["ft"] is False]),
        "wf_cut_flag_th2": _st([r for r in P if r["ft"] is True and r["th"] == 2]),
    }


def post_cut_groups(shadow_rows, after="2026-12-06"):
    """Counts behind e1_blocks.jq post_cut: graded in-universe legs after the cut-setting block."""
    G = [r for r in shadow_rows if r["in_universe"] and r["y"] is not None and r["slate_date"] > after]
    out = {}
    for name, sel in (("flag", lambda r: r["flag"] is True), ("other", lambda r: r["flag"] is False),
                      ("unknown", lambda r: r["flag"] is None)):
        rs = [r for r in G if sel(r)]
        out[name] = {"n": len(rs), "miss": sum(1 for r in rs if r["y"] == 0)}
    return out


def vs_ask(shadow_rows, after="2026-12-06"):
    """Mirror of e3b_vs_ask.jq headline fields (points, date-clustered)."""
    G = [dict(r, d=r["slate_date"]) for r in shadow_rows
         if r["in_universe"] and r["y"] is not None and r["slate_date"] > after]

    def pts(rows, f):
        c = cse(rows, f, scale=1000, div=10)
        return {"n": len(rows), "dates": c["dates"], "m": c["m"], "se": c["se"]}

    return {"flag_vs_ask": pts([r for r in G if r["flag"] is True], lambda r: r["y"] - r["ask"]),
            "other_vs_ask": pts([r for r in G if r["flag"] is False], lambda r: r["y"] - r["ask"]),
            "unknown_vs_ask": pts([r for r in G if r["flag"] is None], lambda r: r["y"] - r["ask"]),
            "flag_th2_vs_ask": pts([r for r in G if r["flag"] is True and r["threshold"] == 2],
                                   lambda r: r["y"] - r["ask"])}


# ---------------------------------------------------------------- CLI
def date_token(slate_date):
    d = _dt.date.fromisoformat(slate_date)
    return d.strftime("%y") + d.strftime("%b").upper() + d.strftime("%d")


def selftest():
    prior = build_ixg_prior([
        {"yr": 2025, "nm": "lowshot", "pos": "D", "tm": "AAA", "sit": "all", "gp": 60, "toi": 3600 * 20, "ixg": 8.0},
        {"yr": 2025, "nm": "sniper", "pos": "C", "tm": "BBB", "sit": "all", "gp": 80, "toi": 3600 * 20, "ixg": 22.0},
        {"yr": 2025, "nm": "twin", "pos": "C", "tm": "CCC", "sit": "all", "gp": 80, "toi": 3600, "ixg": 1.0},
        {"yr": 2025, "nm": "twin", "pos": "D", "tm": "DDD", "sit": "all", "gp": 80, "toi": 3600, "ixg": 0.2},
        {"yr": 2025, "nm": "short", "pos": "C", "tm": "EEE", "sit": "all", "gp": 10, "toi": 3600, "ixg": 0.1},
    ])
    by = {p["nm"]: p for p in prior}
    assert set(by) == {"lowshot", "sniper", "twin"}
    assert by["twin"]["amb"] and by["twin"]["ixg60"] is None and by["twin"]["by_pos"] == {"D": 0.2, "F": 1.0}
    assert abs(by["lowshot"]["ixg60"] - 0.4) < 1e-12
    assert jround(2.5) == 3 and jround(-2.5) == -3 and jround(0.5) == 1
    base = {"src": "t", "slate_date": "2026-12-28", "th": 2, "sd": "no", "ask": 0.93, "bid": 0.91,
            "logged_at": "2026-12-28T10:00:00-08:00", "tip": "2026-12-28T16:00:00-08:00", "amb": False, "y": None}
    r = shadow_row(dict(base, leg="K-26DEC28AB-X-2:no", ticker="K-26DEC28AB-X-2", player_key="lowshot", ixg60=0.4))
    assert r["flag"] is True and r["builder_hint"] == "prefer" and r["p_leg"] == 0.92
    assert shadow_row(dict(base, ask=0.95, bid=0.90, ixg60=0.4))["exclusion_reason"] == "quote_width_5c_plus"
    assert shadow_row(dict(base, ixg60=0.591))["flag"] is False
    assert shadow_row(dict(base, ixg60=None))["builder_hint"] == "unknown"
    assert norm_name("Elias Pettersson (D)") == "eliaspettersson"
    assert snowflake_created_at("2136944352773779512") == "2026-12-26T21:56:50Z"
    print("selftest ok")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("shadow")
    s.add_argument("--mp-feat", help="CLA-197 mp_feat.jsonl")
    s.add_argument("--moneypuck-csv", help="finished prior-season moneypuck_skaters_YYYY.csv")
    s.add_argument("--tracker-log", required=True, help="forward-tracker JSONL (full log or a grep of it)")
    s.add_argument("--slate-date", required=True)
    s.add_argument("--out", required=True)
    c = sub.add_parser("claims")
    c.add_argument("--csv", required=True)
    c.add_argument("--box", required=True, help="ESPN NFL summary JSON")
    c.add_argument("--out", required=True)
    g = sub.add_parser("registry")
    g.add_argument("--tracked", required=True)
    g.add_argument("--posts", required=True, help="CLA-197 posts.jsonl")
    g.add_argument("--claims", required=True)
    g.add_argument("--out", required=True)
    e = sub.add_parser("evaluate")
    e.add_argument("--shadow-rows", required=True)
    e.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.selftest:
        selftest()
        return 0
    if a.cmd == "shadow":
        if a.mp_feat:
            mp = read_jsonl(a.mp_feat)
        elif a.moneypuck_csv:
            mp = mp_rows_from_csv(a.moneypuck_csv)
        else:
            ap.error("need --mp-feat or --moneypuck-csv")
        prior = build_ixg_prior(mp)
        tok = "KXNHLPTS-" + date_token(a.slate_date)
        rows = []
        with open(a.tracker_log) as fh:
            for line in fh:
                if tok in line:
                    rows.append(json.loads(line))
        legs = normalize_tracker(rows, prior, "tracker", a.slate_date)
        out = build_shadow(legs)
        write_jsonl(Path(a.out) / f"nhl_no_pts_low_ixg_shadow_{a.slate_date}.jsonl", out)
        print(f"wrote {len(out)} rows, {sum(1 for r in out if r['builder_hint'] == 'prefer')} prefer")
    elif a.cmd == "claims":
        box = box_extract(json.loads(Path(a.box).read_text()))
        out = grade_claims(parse_claims_csv(Path(a.csv).read_text()), box)
        write_jsonl(Path(a.out) / "handle_claims_shadow.jsonl", out)
        print(f"wrote {len(out)} claims")
    elif a.cmd == "registry":
        out = handle_registry(json.loads(Path(a.tracked).read_text()), read_jsonl(a.posts), read_jsonl(a.claims))
        write_jsonl(Path(a.out) / "handle_registry.jsonl", out)
        print(f"wrote {len(out)} registry rows")
    elif a.cmd == "evaluate":
        rows = read_jsonl(a.shadow_rows)
        res = {"walk_forward": walk_forward(rows), "post_cut": post_cut_groups(rows), "vs_ask": vs_ask(rows)}
        p = Path(a.out) / "evaluation.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(res, indent=1))
        print(json.dumps(res["walk_forward"]["d_flag_vs_int"]))
    else:
        ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
