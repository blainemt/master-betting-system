#!/usr/bin/env python3
"""CLA-292 thread-rules prototype: pure-stdlib port of the jq stages in this folder.

Research / shadow only. This module opens no database, places no order, sends no
RFQ and reads no environment variable. It reads JSONL / markdown paths given on
the command line and writes JSONL to stdout.

NOT EXECUTED: the Claude Architect parallel runner refuses python3, so this port
was desk-checked against the jq programs (stage*.jq) but never run. The goldens in
tests/ were produced by the jq programs; test_cla292_thread_rules.py asserts parity.

Stages (jq file -> function):
  stage1_thread_ledger.jq       -> thread_ledger(catalog_md_lines, labels, posts)
  stage2_leg_annotate.jq        -> annotate_leg(row)          (schema cla292.thread_leg.v1)
  stage3_clv_postmortem.jq      -> clv_record(row)            (schema cla292.clv_leg.v1)
  stage3b_walkforward_flags.jq  -> walkforward_flags(clv_rows, test_dates)
  gate_input_build.jq           -> gate_inputs(rows_with_line_numbers)
  stage4_evidence_gate.jq       -> evidence_gate(rows)        (schema cla292.evidence_gate.v1)
"""
import argparse
import datetime as _dt
import json
import math
import re
import sys

# ----------------------------------------------------------------------------
# jq semantic helpers
# ----------------------------------------------------------------------------

def jround(x):
    """jq round(): C round(), half away from zero."""
    if x is None:
        return None
    if x >= 0:
        return float(math.floor(x + 0.5))
    return -float(math.floor(-x + 0.5))


def r2(x):
    return None if x is None else jround(x * 100) / 100


def r4(x):
    return None if x is None else jround(x * 10000) / 10000


def alt(*vals):
    """jq `a // b // c`: first value that is neither null nor false."""
    for v in vals:
        if v is not None and v is not False:
            return v
    return vals[-1]


def ascii_lower(s):
    """jq ascii_downcase lowercases A-Z only."""
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s)


_TYPE_RANK = {type(None): 0, bool: 1, int: 3, float: 3, str: 4, list: 5, dict: 6}


def jq_key(v):
    """Sort key reproducing jq ordering: null < false < true < numbers < strings < arrays < objects."""
    if v is None:
        return (0,)
    if v is False:
        return (1,)
    if v is True:
        return (2,)
    if isinstance(v, (int, float)):
        return (3, v)
    if isinstance(v, str):
        return (4, v)
    if isinstance(v, list):
        return (5, tuple(jq_key(x) for x in v))
    if isinstance(v, dict):
        return (6, tuple(sorted((k, jq_key(x)) for k, x in v.items())))
    raise TypeError(type(v))


def group_by(rows, kf):
    """jq group_by: stable sort by key, then split into runs of equal keys."""
    srt = sorted(rows, key=lambda r: jq_key(kf(r)))
    out, cur, ck = [], [], object()
    for r in srt:
        k = jq_key(kf(r))
        if cur and k != ck:
            out.append(cur)
            cur = []
        cur.append(r)
        ck = k
    if cur:
        out.append(cur)
    return out


def unique_by(rows, kf):
    return [g[0] for g in group_by(rows, kf)]


def jsum(vals):
    """jq add: left-to-right sum (null for an empty list)."""
    tot = None
    for v in vals:
        tot = v if tot is None else tot + v
    return tot


def cse(rows, kf, vf):
    """Cluster-robust SE of a mean, exactly as the jq def cse(k; f)."""
    g = [{"n": len(grp), "s": jsum(vf(r) for r in grp)} for grp in group_by(rows, kf)]
    n = jsum(x["n"] for x in g)
    mu = jsum(x["s"] for x in g) / n
    D = len(g)
    if D > 1:
        return math.sqrt(jsum((x["s"] - x["n"] * mu) ** 2 for x in g) * D / (D - 1)) / n
    return None


def ts(s):
    """jq: .[0:19] + "Z" | fromdateiso8601 (the offset is dropped, as in the jq)."""
    d = _dt.datetime.strptime(s[0:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=_dt.timezone.utc)
    return int(d.timestamp())


def daynum(d):
    return math.floor(ts(d + "T00:00:00") / 86400)


def band(a):
    if a < 0.85:
        return "lt85"
    if a < 0.90:
        return "85-89"
    if a < 0.95:
        return "90-94"
    return "95+"


def _join(vals):
    return "/".join("" if v is None else str(v) for v in vals)


# ----------------------------------------------------------------------------
# Stage 1: thread ledger (cla292.thread_rule.v1)
# ----------------------------------------------------------------------------

XRE = (r"\b(soccer|tennis|ufc|mma|world cup|liga pro|kbo|1x2|european football|premier league|"
       r"epl|bundesliga|serie a|la liga|table tennis|college baseball|cricket|esports)\b")
RE_SAMPLE = r"[0-9][0-9,]{2,} ?(picks|bets|games|matches|legs|props|pitches|signals|lines)|n ?= ?[0-9]{2,}"
RE_BENCH = r"closing line|\bclv\b|pinnacle|brier|log loss|calibrat|breakeven|\bvig\b"
RE_VALID = r"walk.?forward|out of sample|holdout|\boos\b|backtest|\bleak"
RE_MARKET = r"prop|parlay|over.?under|total|spread|strikeout|rebound|assists|kalshi"
RE_TOOL = r"\b(app|site|tool|extension|package|release|database|toolbox|dashboard|feedback|testers|simulator|repo)s?\b|scrap"

THREAD_RULES = {
    "1": ["R_ANCHOR", "R_AGREE_DIAG"], "3": ["R_ANCHOR"], "5": ["R_UNIQUE_LEG", "X_RECORD_CONF"],
    "8": ["R_ANCHOR"], "10": ["L_UMP_INDEX"], "12": ["R_ANCHOR"], "14": ["R_CLV_FIRST"],
    "22": ["R_LEAK"], "23": ["R_ANCHOR"], "27": ["R_FRESH"], "38": ["R_LEAK"], "39": ["R_CLV_FIRST"],
    "42": ["R_ANCHOR", "R_NCAAB_CAP"], "56": ["R_ANCHOR"], "69": ["R_CLV_FIRST"], "95": ["R_CLV_FIRST"],
    "103": ["R_CLV_FIRST", "R_UNIQUE_LEG"], "108": ["R_CLV_FIRST"],
}


def thread_status(oc, r):
    if oc == "RULE":
        return "IN_FORCE"
    if oc == "LEAD":
        return "SHADOW"
    if oc == "NULL":
        return "REJECTED"
    if oc == "NEW":
        return "REJECTED_GATE_KEEP_METHOD" if r == 5 else "SHADOW"
    if oc == "NODATA":
        return "PARKED_NO_DATA"
    if oc == "NOLEG":
        return "INDEX_ONLY"
    if oc == "EXCL":
        return "EXCLUDED"
    return "UNLABELLED"


def _tonumber(s):
    s = s.strip()
    try:
        return int(s)
    except ValueError:
        return float(s)


def thread_ledger(catalog_md_lines, labels, posts):
    """catalog_md_lines: lines of the 'Top 120 scored threads' table; labels: CLA-202 label
    dicts {r,id,sc,ty,oc,ref}; posts: reddit_alpha posts dicts. Labels and posts are keyed by id,
    last one wins (jq reduce)."""
    LB = {}
    for x in labels:
        if "oc" in x:
            LB[x["id"]] = x
    P = {}
    for x in posts:
        if "alpha_score" in x:
            P[x["id"]] = x
    out = []
    for line in catalog_md_lines:
        if not re.search(r"^[|] [0-9]+ [|]", line):
            continue
        f = line.split(" | ")
        rk = _tonumber(f[0][2:] if f[0].startswith("| ") else f[0])
        mid = re.search(r"/comments/(?P<id>[a-z0-9]+)/", line)
        if not mid:
            continue  # jq capture() yields nothing, so the row is dropped
        tid = mid.group("id")
        p = P.get(tid, {})
        lb = LB.get(tid, {})
        ti = ascii_lower(alt(p.get("title"), ""))
        tx = ascii_lower(alt(p.get("title"), "") + " " + alt(p.get("selftext"), ""))
        xw = sorted(set(m.group(1) for m in re.finditer(XRE, tx)))
        xt = re.search(XRE, ti + " " + ascii_lower(f[2])) is not None
        sport = alt(p.get("sport"), "none")
        pt = {
            "sp6": 3 if sport in ["nba", "nfl", "nhl", "mlb", "ncaab", "ncaaf", "betting"] else 0,
            "sample": 2 if re.search(RE_SAMPLE, tx) else 0,
            "bench": 2 if re.search(RE_BENCH, tx) else 0,
            "valid": 2 if re.search(RE_VALID, tx) else 0,
            "market": 1 if re.search(RE_MARKET, tx) else 0,
            "tool": -3 if re.search(RE_TOOL, ti) else 0,
        }
        lr = sum(pt.values())
        hx = xt or len(xw) >= 2
        r = alt(lb.get("r"), 0)
        ru = THREAD_RULES.get(str(r), [])
        ty = lb.get("ty")
        out.append({
            "schema": "cla292.thread_rule.v1", "rank": rk, "rank_cla202": alt(lb.get("r"), None),
            "id": tid, "sub": f[2], "date": f[3], "alpha_score": _tonumber(f[1]),
            "sport_tag": alt(p.get("sport"), None), "lr_parts": pt, "lr_score": lr,
            "excl_words": xw, "hard_excluded": hx, "scope": alt(lb.get("sc"), None),
            "type": alt(ty, None), "outcome": alt(lb.get("oc"), None),
            "status": thread_status(alt(lb.get("oc"), ""), r), "rules": ru,
            "triage_send": (not hx) and lr >= 5 and (alt(ty, "x") in ["CLAIM", "METHOD"]),
        })
    return out


# ----------------------------------------------------------------------------
# Stage 2: leg annotation (cla292.thread_leg.v1)
# ----------------------------------------------------------------------------

CORE6 = ["nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"]
RULE_REFS = {
    "R_ANCHOR": ["1r21vru", "1ubletl", "1upss5h", "1yf7jy5", "1i65n8a", "1ylswcs", "1yoy7r6"],
    "R_AGREE_DIAG": ["1r21vru"], "R_NCAAB_CAP": ["1ylswcs"], "R_FRESH": ["1ymk169"],
    "R_UNIQUE_LEG": ["1tc3o7h", "1yri958"],
    "R_CLV_FIRST": ["1r2hqhh", "1yil9sj", "1yio09t", "1yrg6bw", "1yri958", "1yndpk0"],
}
RE_PROP_SERIES = r"PTS|REB|AST|3PT|PRA|SOG|GOAL|REC|RUSH|PASS|KS|HITS|TB"
EXCLUDE_FLAGS = ("OUT_OF_SCOPE", "NCAAB_LIVE_EXCLUDED", "YES_PROP_NOT_PROT")


def panel_adapter(r):
    """Pre-mapping used for the panel replay: annotate at the last pre-game quote."""
    keys = ["l", "sp", "d", "g", "fam", "sd"]
    o = {k: r.get(k) for k in keys}
    o.update({"a": r.get("la"), "m": r.get("lm"), "c": r.get("c"), "y": r.get("y"), "win": r.get("win"),
              "fa": r.get("fa"), "fm": r.get("fm"), "lm": r.get("lm"), "lt": r.get("lt"), "tip": r.get("tip")})
    return o


def prot_haircut(prot, side, a):
    if prot and side == "yes" and a < 0.96:
        if a < 0.85:
            return 0.09
        if a < 0.90:
            return 0.04
        return 0.07
    return 0


def agree_cell(c, m):
    if c is None or m is None:
        return "unknown"
    if c >= 0.9 and m >= 0.9:
        return "both"
    if c >= 0.9:
        return "model_only"
    if m >= 0.9:
        return "mid_only"
    return "neither"


def annotate_leg(row):
    sp = alt(row.get("sp"), "x")
    a = row["a"]
    m_in, b_in, c = row.get("m"), row.get("b"), row.get("c")
    side = row.get("sd")
    if m_in is not None:
        m = m_in
    elif b_in is not None:
        m = (a + b_in) / 2
    else:
        m = None
    if b_in is not None:
        b = b_in
    elif m_in is not None:
        b = 2 * m_in - a
    else:
        b = None
    tick = alt(row.get("l"), row.get("tk"), "")
    ser = tick.split("-")[0]
    prot = ser.endswith("PROT") or (row.get("prot") is True)
    prop = alt(row.get("fam"), "").startswith("player_") or (re.search(RE_PROP_SERIES, ser) is not None)
    spc = jround((a - b) * 100) if b is not None else None
    if m is None:
        anp, ans = a - 0.015, "ASK_MINUS_HALFSPREAD"
    else:
        anp, ans = m, "MID"
    hc = prot_haircut(prot, side, a)
    pa = anp - hc
    fl = []
    if sp not in CORE6:
        fl.append("OUT_OF_SCOPE")
    if sp == "ncaab":
        fl.append("NCAAB_LIVE_EXCLUDED")
    if prop and side == "yes" and not prot:
        fl.append("YES_PROP_NOT_PROT")
    if prot and side == "yes" and a < 0.96:
        fl.append("PROT_YES_UNDER_96")
    if c is not None and m is not None and c >= 0.90 and m < 0.90:
        fl.append("MODEL_ONLY_90")
    if c is not None and m is not None and (c - m) >= 0.03:
        fl.append("MODEL_ABOVE_MID_3PP")
    if spc is not None and spc > 5:
        fl.append("WIDE_QUOTE")
    if m is None:
        fl.append("NO_BID")
    if any(f in fl for f in EXCLUDE_FLAGS):
        ka = "EXCLUDE"
    elif fl:
        ka = "WARN"
    else:
        ka = "OK"
    ru = ["R_ANCHOR", "R_AGREE_DIAG", "R_FRESH", "R_UNIQUE_LEG", "R_CLV_FIRST"] + (["R_NCAAB_CAP"] if sp == "ncaab" else [])
    refs = sorted(set(x for r in ru for x in RULE_REFS.get(r, [])))
    if row.get("l") is not None and row.get("l") is not False:
        leg_key = row["l"]
    else:
        leg_key = alt(row.get("tk"), "") + ":" + ("" if side is None else side)
    return {
        "schema": "cla292.thread_leg.v1", "leg_key": leg_key, "sport": row.get("sp"), "date": row.get("d"),
        "game": row.get("g"), "family": row.get("fam"), "side": side, "is_prop": prop, "prot": prot,
        "entry_ask": a, "entry_bid": b, "entry_mid": m, "spread_c": spc, "cal_p": c,
        "p_anchor": r4(anp), "anchor_src": ans, "prot_haircut": hc, "p_audit": r4(pa), "band": band(a),
        "cell": _join([row.get("sp"), row.get("fam"), side, band(a)]), "agree_cell": agree_cell(c, m),
        "tier": "T90" if pa >= 0.90 else ("T85" if pa >= 0.85 else "BELOW85"), "flags": fl,
        "kalshi_action": ka, "dabble_rank_key": r4(anp), "rules_applied": ru, "thread_refs": refs,
        "y": row.get("y"), "win": row.get("win"), "fa": row.get("fa"), "fm": row.get("fm"),
        "lm": row.get("lm"), "lt": row.get("lt"), "tip": row.get("tip"),
    }


# ----------------------------------------------------------------------------
# Stage 3: closing-line-value-first post-mortem (cla292.clv_leg.v1)
# ----------------------------------------------------------------------------

def move_bucket(mv):
    if mv is None:
        return None
    if mv <= -3:
        return "down3"
    if mv <= -1:
        return "down1"
    if mv < 1:
        return "flat"
    if mv < 3:
        return "up1"
    return "up3"


def clv_record(row):
    """Input: a stage 2 output row (needs fa, fm, lm, lt, tip, y). Returns None when jq selects it out."""
    fa, fm = row.get("fa"), row.get("fm")
    if fa is None or fm is None:
        return None
    lt, tip, lm = row.get("lt"), row.get("tip"), row.get("lm")
    lead = (ts(tip) - ts(lt)) / 60 if (lt is not None and tip is not None) else None
    cm = lm if (lm is not None and lead is not None and lead <= 60) else None
    mv = (cm - fm) * 100 if cm is not None else None
    y = row.get("y")
    return {
        "schema": "cla292.clv_leg.v1", "leg_key": row.get("leg_key"), "sport": row.get("sport"),
        "date": row.get("date"), "game": row.get("game"), "family": row.get("family"), "side": row.get("side"),
        "prot": row.get("prot"), "entry_ask": fa, "entry_mid": fm, "close_mid": cm,
        "close_lead_min": None if lead is None else jround(lead), "close_stale": cm is None,
        "clv_pp": r2((cm - fa) * 100) if cm is not None else None,
        "move_pp": r2(mv) if mv is not None else None, "move_bucket": move_bucket(mv),
        "entry_band": band(fa), "cell": _join([row.get("sport"), row.get("family"), row.get("side"), band(fa)]),
        "copies": 1, "y": y, "rec_pp": r2((y - fa) * 100),
        "close_res_pp": r2((y - cm) * 100) if cm is not None else None, "win": row.get("win"),
    }


DEFAULT_TEST_DATES = ["2026-12-%d" % d for d in range(17, 27)]


def walkforward_flags(clv_rows, test_dates=None, trail_days=14, min_cell=100, neg_pp=-2.5):
    """Stage 3b: cell flags from the trailing 14 slates, scored on each test date."""
    test_dates = test_dates or DEFAULT_TEST_DATES
    rows = list(clv_rows)
    cnt = {"all": len(rows), "stale": sum(1 for r in rows if r["close_stale"]),
           "stale85": sum(1 for r in rows if r["entry_ask"] >= 0.85 and r["close_stale"]),
           "n85": sum(1 for r in rows if r["entry_ask"] >= 0.85)}
    R = [dict(r, dn=daynum(r["date"])) for r in rows if r["entry_ask"] >= 0.85 and r["close_mid"] is not None]
    T = []
    for D in test_dates:
        t = daynum(D)
        train = [r for r in R if (t - trail_days) <= r["dn"] < t]
        C = {}
        for g in group_by(train, lambda r: r["cell"]):
            if len(g) >= min_cell:
                C[g[0]["cell"]] = {"n": len(g), "clv": jsum(r["clv_pp"] for r in g) / len(g),
                                   "rec": jsum(r["rec_pp"] for r in g) / len(g)}
        for r in R:
            if r["dn"] != t:
                continue
            c = C.get(r["cell"])
            if c is None:
                continue
            T.append(dict(r, fclv="CLV_NEG" if c["clv"] < neg_pp else "CLV_OK",
                          frec="REC_NEG" if c["rec"] < neg_pp else "REC_OK", test=D))
    by = []
    for w in ("fclv", "frec"):
        for g in group_by(T, lambda r: r[w]):
            n = len(g)
            by.append({"w": w, "flag": g[0][w], "n": n, "G": len(set(r["game"] for r in g)),
                       "cells": len(set(r["cell"] for r in g)), "hit": r2(jsum(r["y"] for r in g) / n * 100),
                       "rec_pp": r2(jsum(r["rec_pp"] for r in g) / n), "clv_pp": r2(jsum(r["clv_pp"] for r in g) / n),
                       "close_res_pp": r2(jsum(r["close_res_pp"] for r in g) / n),
                       "se_rec": r2(cse(g, lambda r: r["game"], lambda r: r["rec_pp"])),
                       "se_close_res": r2(cse(g, lambda r: r["game"], lambda r: r["close_res_pp"]))})
    return {"cnt": cnt, "test_rows": len(T), "test_dates": len(set(r["test"] for r in T)), "by": by}


# ----------------------------------------------------------------------------
# Stage 4: evidence gate (cla292.evidence_gate.v1)
# ----------------------------------------------------------------------------

def gate_inputs(numbered_rows):
    """numbered_rows: (line_number, row) over the concatenated stream of stage 2 output followed by
    CLA-103 panel_plc.jsonl; line_number is 1-based across the whole stream (jq input_line_number)."""
    out = []
    for ln, x in numbered_rows:
        if x.get("schema") == "cla292.thread_leg.v1":
            base = {"key": x["leg_key"], "g": x["game"], "d": x["date"], "y": x["y"], "window": x["win"]}
            claims = []
            if x["p_anchor"] >= 0.90:
                claims.append(("C5_T90_mid_calibration", x["p_anchor"]))
            if x["agree_cell"] == "both":
                claims.append(("C1_agree_both_vs_mid", x["p_anchor"]))
            if x["agree_cell"] == "model_only":
                claims.append(("C2_model_only_vs_mid", x["p_anchor"]))
            if x["agree_cell"] == "model_only":
                claims.append(("C2b_model_only_vs_model", x["cal_p"]))
            if x["agree_cell"] == "both":
                claims.append(("C1b_agree_both_vs_model", x["cal_p"]))
            for cl, p in claims:
                out.append(dict({"claim": cl, "p": p}, **base))
        elif (x.get("src") == "plc" and x.get("a") is not None and 0.90 <= x["a"] < 0.96
              and x.get("prot") is True and x.get("sd") == "yes"):
            out.append({"claim": "C4_prot_yes_90_95_vs_ask", "p": x["a"], "key": "plc_row_%d" % ln,
                        "g": x["g"], "d": x["d"], "y": x["y"],
                        "window": "dev" if x["d"] <= "2026-12-25" else "fwd26"})
    return out


def _gate_one(rows):
    n = len(rows)
    mu = jsum(r["y"] - r["p"] for r in rows) / n
    sb = math.sqrt((jsum(r["p"] * (1 - r["p"]) for r in rows) / n) / n)
    sg = cse(rows, lambda r: r["g"], lambda r: r["y"] - r["p"])
    sg = 0 if sg is None else sg
    se = max(sg, sb)
    nd = len(set(r["d"] for r in rows))
    md = sorted((r["d"] for r in rows), key=jq_key)[n // 2]
    h1 = h2 = None
    if nd >= 2:
        a1 = [r for r in rows if r["d"] < md]
        a2 = [r for r in rows if r["d"] >= md]
        h1 = jsum(r["y"] - r["p"] for r in a1) / len(a1) if a1 else None
        h2 = jsum(r["y"] - r["p"] for r in a2) / len(a2) if a2 else None
    ha = None if (h1 is None or h2 is None) else ((h1 > 0) == (h2 > 0))
    G = len(set(r["g"] for r in rows))
    z = mu / se if se > 0 else 0
    var = jsum((r["y"] - r["p"]) ** 2 for r in rows) / n - mu * mu
    # jq sqrt of a (rounding-error) negative is nan, and ceil(nan) prints as null: mirror that.
    sd = math.sqrt(var) if var >= 0 else float("nan")
    if mu != 0:
        v = ((3 * sd / abs(mu)) ** 2) * (((se / sb) ** 2) if sb > 0 else 1)
        nreq = None if math.isnan(v) else math.ceil(v)
    else:
        nreq = None
    window = rows[0]["window"]
    if G < 10:
        verdict = "NOT_ESTIMABLE"
    elif abs(z) >= 3 and ha is True:
        verdict = "DEV_ONLY_NEEDS_FORWARD" if window == "dev" else "PASS_FORWARD_T3"
    elif abs(z) >= 2:
        verdict = "SUGGESTIVE"
    else:
        verdict = "NULL"
    return {
        "schema": "cla292.evidence_gate.v1", "claim": rows[0]["claim"], "window": window,
        "n_unique": n, "n_games": G, "n_dates": nd,
        "hit_pct": r2(jsum(r["y"] for r in rows) / n * 100), "ref_pct": r2(jsum(r["p"] for r in rows) / n * 100),
        "gap_pp": r2(mu * 100), "se_pp": r2(se * 100), "se_kind": "game_cluster" if sg >= sb else "binomial_floor",
        "z": r2(z), "half1_pp": None if h1 is None else r2(h1 * 100), "half2_pp": None if h2 is None else r2(h2 * 100),
        "halves_agree": ha, "n_required_t3": nreq, "verdict": verdict,
    }


def evidence_gate(rows):
    """rows: {claim, window, key, g, d, y, p}. Dedupe on key within claim x window, then gate."""
    out = []
    for grp in group_by(list(rows), lambda r: [r["claim"], r["window"]]):
        out.append(_gate_one(unique_by(grp, lambda r: r["key"])))
    return out


# ----------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------

def _read_jsonl(path):
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


def _emit(objs):
    for o in objs:
        if o is not None:
            sys.stdout.write(json.dumps(o, separators=(",", ":")) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-292 thread-rules shadow prototype (research only)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s1 = sub.add_parser("ledger")
    s1.add_argument("catalog_snapshot")
    s1.add_argument("labels")
    s1.add_argument("posts")
    s2 = sub.add_parser("annotate")
    s2.add_argument("legs")
    s2.add_argument("--panel-adapter", action="store_true",
                    help="map tracker rows (la, lm) to the stage 2 input before annotating")
    s3 = sub.add_parser("clv")
    s3.add_argument("stage2_out")
    s3b = sub.add_parser("walkforward")
    s3b.add_argument("clv_out")
    s4 = sub.add_parser("gate")
    s4.add_argument("gate_input")
    s4b = sub.add_parser("gate-input")
    s4b.add_argument("paths", nargs="+")
    a = ap.parse_args(argv)
    if a.cmd == "ledger":
        with open(a.catalog_snapshot, encoding="utf-8") as fh:
            lines = fh.read().split("\n")
        _emit(thread_ledger(lines, list(_read_jsonl(a.labels)), list(_read_jsonl(a.posts))))
    elif a.cmd == "annotate":
        _emit(annotate_leg(panel_adapter(r) if a.panel_adapter else r) for r in _read_jsonl(a.legs))
    elif a.cmd == "clv":
        _emit(clv_record(r) for r in _read_jsonl(a.stage2_out))
    elif a.cmd == "walkforward":
        _emit([walkforward_flags(_read_jsonl(a.clv_out))])
    elif a.cmd == "gate":
        _emit(evidence_gate(_read_jsonl(a.gate_input)))
    elif a.cmd == "gate-input":
        def numbered():
            ln = 0
            for p in a.paths:
                with open(p, encoding="utf-8") as fh:
                    for line in fh:
                        ln += 1
                        if line.strip():
                            yield ln, json.loads(line)
        _emit(gate_inputs(numbered()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
