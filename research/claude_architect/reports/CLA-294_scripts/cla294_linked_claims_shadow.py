#!/usr/bin/env python3
"""CLA-294 linked-claims shadow prototype: stdlib-only port of the jq stages in this folder.

STATUS
  Research / shadow only. NEVER EXECUTED in the runner that wrote it (every python3 form was
  refused there). Desk-checked line by line against the .jq files beside it; the expected
  fixture outputs under tests/ are real jq outputs. Run the unittest file before trusting
  any number that comes out of this port.

SAFETY
  Reads the JSONL files named on the command line and writes JSONL to stdout. Opens no
  database and no network connection, reads no credential, imports only the standard
  library, places nothing, sends no RFQ. Every shadow row and slip carries stake_usd 0.

STAGES (same names as the .jq files)
  A   labels           leg labels from the last tight quote and the production cal_p
  B   rank             per-slate ranks and top-16 slips (rules: mid, model, edge)
  B2  shadow-rows      cla294.linked_claims.leg.v1 rows
  B3  slip16           cla294.linked_claims.slip16.v1 (one slate per call)
  C   wind-wf          NFL line-relative tail legs, tables from earlier seasons only
  C1  wind-state       sorted residual lists the builder reads (as-of seasons 2026, 2027)
  C2  wind-fields      wind fields for NFL total legs given a forecast issued before ts_eval
  D   market-baseline  closing-favourite win rate by sport and confidence floor
  D2  claim-audit      "X% at Y%+ over N picks" claims against that baseline
  G   ticket-audit     cla294.linked_claims.ticket.v1 from a placed-leg ledger

jq semantics mirrored on purpose: round is half away from zero (jq_round, never the
built-in round); `//` treats null and false as missing (alt); sorts are stable on
(-key, seq); group_by sorts groups in jq order and keeps input order inside a group;
float sums fold left to right in that order.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone

LIVE_SPORTS = ("nba", "nfl", "nhl", "ncaaf", "mlb")   # NCAAB is research-only
MAX_WIDTH = 0.05           # ask - bid above 5c is not a usable probability
ALERT_MODEL_FLOOR = 0.9
ALERT_MID_CEIL = 0.85
GAP_BAND = 0.05
SLIP_N = 16                # Dabble slips are always exactly 16 legs
CAP_LADDER = (1, 2, 3, 4)  # legs allowed per game, tried in this order
WIND_MPH = 15
WIND_MIN_GAMES = 200
WIND_NO_OVER_MIN_K = 17.5
WF_KS = (10.5, 14.5, 17.5, 21.5)
BASELINE_GRID = (0.5, 0.55, 0.58, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9)
BASELINE_MIN_N = 200


# ----------------------------------------------------------------------------- jq helpers

def jq_round(x):
    """jq round: nearest integer, halves away from zero (C round). Returns an int."""
    ax = abs(x)
    f = math.floor(ax)
    if ax - f >= 0.5:
        f += 1
    return -f if x < 0 else f


def r4(x):
    """jq: (. * 10000 | round) / 10000"""
    return jq_round(x * 10000) / 10000


def alt(x, y):
    """jq `x // y`: null and false both count as missing; 0 is kept."""
    return y if (x is None or x is False) else x


def truthy(x):
    """jq truthiness: everything except null and false."""
    return not (x is None or x is False)


def jq_tostring(x):
    """jq tostring for the key values used here (integers, short decimals, null, strings)."""
    if x is None:
        return "null"
    if x is True:
        return "true"
    if x is False:
        return "false"
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return str(x)


def sadd(*parts):
    """jq `+` on strings, where null is the identity."""
    out = None
    for p in parts:
        if p is None:
            continue
        out = p if out is None else out + p
    return out


def _ord(x):
    """jq sort order for the scalar keys used here: null < false < true < numbers < strings."""
    if x is None:
        return (0, 0)
    if x is False:
        return (1, 0)
    if x is True:
        return (2, 0)
    if isinstance(x, (int, float)):
        return (3, x)
    return (4, x)


def group_by(rows, keyf):
    """jq group_by: groups sorted by key, input order kept inside each group."""
    groups = {}
    for r in rows:
        groups.setdefault(keyf(r), []).append(r)
    return [groups[k] for k in sorted(groups, key=_ord)]


def lt_num(a, b):
    """jq `a < b` when b is a number: null sorts below every number."""
    return a is None or a < b


def _skey(x, what):
    """jq object keys must be strings; `.g[null]` or `.g[123]` is an error there."""
    if not isinstance(x, str):
        raise TypeError("%s must be a string, got %r" % (what, x))
    return x


# ----------------------------------------------------------------------------- stage A

def _norm(row):
    if "fa" in row:                               # Dec 26 tracked shape (first / last quote)
        tk = row.get("tk")
        parts = tk.split("-")                     # jq errors on a null ticker; so does this
        return {"src": "trk26", "d": row.get("d"), "sp": row.get("sp"), "g": row.get("g"), "tk": tk,
                "sd": row.get("sd"), "ty": row.get("fam"), "a": row.get("la"),
                "b": r4(2 * row["lm"] - row["la"]), "c": row.get("c1"), "y": row.get("y"),
                "player": parts[2] if len(parts) > 2 else None, "is_prot": "PROT" in tk,
                "tip": None, "quote_t": None}
    if "schema" in row:                           # candidate shape (explicit bid and ask)
        return {"src": "cand", "d": row.get("asof_date"), "sp": row.get("sport"), "g": row.get("game_id"),
                "tk": row.get("ticker"), "sd": row.get("side"), "ty": row.get("market"),
                "a": row.get("ask"), "b": row.get("bid"), "c": row.get("cal_p"), "y": None,
                "player": row.get("player"), "is_prot": row.get("is_prot"),
                "tip": row.get("tip"), "quote_t": row.get("quote_t")}
    return {"src": "trk", "d": row.get("d"), "sp": row.get("sp"), "g": row.get("g"), "tk": None,
            "sd": row.get("sd"), "ty": row.get("ty"), "a": row.get("a"),
            "b": r4(2 * row["m"] - row["a"]), "c": row.get("c"), "y": row.get("y"),
            "player": None, "is_prot": None, "tip": None, "quote_t": None}


def _lab(r):
    a, b, c = r["a"], r["b"], r["c"]
    if a is None or b is None:
        return {"tight": False, "width_c": None, "mid": None, "gap": None,
                "label": "NO_TIGHT_QUOTE", "p_shadow": None}
    w = r4(a - b)
    m = r4((a + b) / 2)
    if w > MAX_WIDTH:
        return {"tight": False, "width_c": jq_round(w * 100), "mid": m, "gap": None,
                "label": "NO_TIGHT_QUOTE", "p_shadow": None}
    g = None if c is None else r4(c - m)
    if g is None:
        label = "NO_MODEL"
    elif c >= ALERT_MODEL_FLOOR and m < ALERT_MID_CEIL:
        label = "MODEL_ALERT"
    elif g >= GAP_BAND:
        label = "MODEL_HIGH"
    elif g <= (0 - GAP_BAND):
        label = "MODEL_LOW"
    else:
        label = "AGREE"
    return {"tight": True, "width_c": jq_round(w * 100), "mid": m, "gap": g,
            "label": label, "p_shadow": m}       # the mid is never shaded


def _cls(r):
    if r["ty"].startswith("player_"):            # jq errors on a null market type; so does this
        if r["sd"] == "yes":
            if r["is_prot"] is True:
                return "PROT_YES"
            if r["is_prot"] is False:
                return "STD_YES"
            return "YES_PROP"
        return "NO_PROP"
    return sadd("LINE_", r["sd"])


def label_row(row):
    r = _norm(row)
    r.update(_lab(r))
    r["cls"] = _cls(r)
    r["NEEDS_PROT_TWIN"] = (r["cls"] == "STD_YES")
    r["LIVE_EXCLUDED_SPORT"] = r["sp"] not in LIVE_SPORTS
    return r


def labels(rows):
    return [label_row(r) for r in rows]


# ----------------------------------------------------------------------------- stage B

def _pick(order, n, caps):
    """First cap in the ladder whose greedy pass fills exactly n legs; else no slip."""
    for cap in caps:
        g, pl, out = {}, {}, []
        for r in order:
            gk = _skey(r.get("g"), "g")
            p = r.get("player")
            if p is not None:
                _skey(p, "player")
            if len(out) < n and alt(g.get(gk), 0) < cap and (p is None or alt(pl.get(p), 0) < 1):
                g[gk] = alt(g.get(gk), 0) + 1
                if p is not None:
                    pl[p] = 1
                out.append(r["seq"])
        if len(out) == n:
            return {"cap": cap, "ids": out}
    return {"cap": None, "ids": []}


def rank(rows, n=SLIP_N, caps=CAP_LADDER):
    seqd = []
    for i, r in enumerate(rows):
        x = dict(r)
        x["seq"] = i
        seqd.append(x)
    out = []
    for day in group_by(seqd, lambda r: r.get("d")):
        pool = [r for r in day if truthy(r.get("tight"))]
        om = sorted(pool, key=lambda r: (0 - r["mid"], r["seq"]))
        oc = sorted([r for r in pool if r.get("c") is not None],
                    key=lambda r: (0 - r["c"], r["seq"]))
        oe = sorted([r for r in pool if r.get("c") is not None and r["c"] >= 0.9],
                    key=lambda r: (0 - r4(r["c"] - r["a"]), r["seq"]))
        pm, pc, pe = _pick(om, n, caps), _pick(oc, n, caps), _pick(oe, n, caps)
        pm1, pc1, pe1 = _pick(om, n, (1,)), _pick(oc, n, (1,)), _pick(oe, n, (1,))
        rm = {r["seq"]: i + 1 for i, r in enumerate(om)}
        rc = {r["seq"]: i + 1 for i, r in enumerate(oc)}
        re_ = {r["seq"]: i + 1 for i, r in enumerate(oe)}
        lm, lc, le = set(pm["ids"]), set(pc["ids"]), set(pe["ids"])
        lm1, lc1, le1 = set(pm1["ids"]), set(pc1["ids"]), set(pe1["ids"])
        for r in day:
            k = r["seq"]
            x = dict(r)
            x.update({
                "rank_mid": rm.get(k), "rank_model": rc.get(k), "rank_edge": re_.get(k),
                "in_top16_mid": k in lm, "in_top16_model": k in lc, "in_top16_edge": k in le,
                "cap1_mid": k in lm1, "cap1_model": k in lc1, "cap1_edge": k in le1,
                "slip_cap_mid": pm["cap"], "slip_cap_model": pc["cap"], "slip_cap_edge": pe["cap"],
                "slip_status_mid": "SHORT_SLATE" if pm["cap"] is None else "OK",
            })
            out.append(x)
    return out


# ----------------------------------------------------------------------------- stage B2 / B3

def iso(t):
    """jq todate: epoch seconds to an ISO-8601 UTC string; null stays null."""
    if t is None:
        return None
    return datetime.fromtimestamp(math.floor(t), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def shadow_row(r):
    return {
        "schema": "cla294.linked_claims.leg.v1", "shadow_only": True, "stake_usd": 0,
        "slate_date": r.get("d"), "ts_eval": iso(r.get("quote_t")), "sport": r.get("sp"),
        "event_id": r.get("g"), "ticker": r.get("tk"), "side": r.get("sd"),
        "leg_id": sadd(r.get("tk"), ":", r.get("sd")), "player": r.get("player"),
        "market": r.get("ty"), "leg_class": r.get("cls"), "is_prot": r.get("is_prot"),
        "bid": r.get("b"), "ask": r.get("a"), "mid": r.get("mid"), "width_c": r.get("width_c"),
        "tight_quote": r.get("tight"), "quote_ts": iso(r.get("quote_t")), "tip_ts": iso(r.get("tip")),
        "cal_p": r.get("c"), "gap_model_mid": r.get("gap"), "alert_label": r.get("label"),
        "p_shadow": r.get("p_shadow"),
        "p_shadow_src": None if r.get("p_shadow") is None else "mid",
        "rank_mid": r.get("rank_mid"), "rank_model": r.get("rank_model"), "rank_edge": r.get("rank_edge"),
        "in_top16_mid": r.get("in_top16_mid"), "in_top16_model": r.get("in_top16_model"),
        "in_top16_edge": r.get("in_top16_edge"),
        "slip_cap_mid": r.get("slip_cap_mid"), "slip_status_mid": r.get("slip_status_mid"),
        "NEEDS_PROT_TWIN": r.get("NEEDS_PROT_TWIN"), "LIVE_EXCLUDED_SPORT": r.get("LIVE_EXCLUDED_SPORT"),
        "nfl_wind15": None, "wind_mph_forecast": None, "wind_forecast_ts": None, "wind_source": None,
        "tail_K": None, "p_tail_pooled": None, "p_tail_wind": None, "wind_flag": None,
        "consumers": {"parlay_builder": "log_only", "dabble16": "log_only", "prebet_audit": "label_only"},
        "result": None, "graded_ts": None,
    }


def shadow_rows(rows):
    return [shadow_row(r) for r in rows]


def slip16(rows):
    """One slate of shadow rows in, one slip object out. An empty selection is an error, as in jq."""
    sel = sorted([r for r in rows if truthy(r.get("in_top16_mid"))], key=lambda r: _ord(r.get("rank_mid")))
    if not sel:
        raise ValueError("no slip: the slate is SHORT_SLATE (the jq stage also errors here)")
    ts = [r.get("ts_eval") for r in sel if r.get("ts_eval") is not None]
    return {
        "schema": "cla294.linked_claims.slip16.v1", "shadow_only": True, "stake_usd": 0,
        "slate_date": sel[0].get("slate_date"), "rule": "mid", "n": len(sel),
        "cap_used": sel[0].get("slip_cap_mid"), "status": sel[0].get("slip_status_mid"),
        "p_all_mid": r4(math.exp(sum(math.log(r["mid"]) for r in sel))),
        "exp_miss_mid": r4(sum(1 - r["mid"] for r in sel)),
        "n_needs_prot_twin": len([r for r in sel if truthy(r.get("NEEDS_PROT_TWIN"))]),
        "ts_eval_max": max(ts) if ts else None,
        "legs": [{"leg_id": r.get("leg_id"), "sport": r.get("sport"), "player": r.get("player"),
                  "market": r.get("market"), "leg_class": r.get("leg_class"), "ask": r.get("ask"),
                  "mid": r.get("mid"), "rank_mid": r.get("rank_mid")} for r in sel],
    }


# ----------------------------------------------------------------------------- stage C / C1 / C2

def _wind_rows(games):
    """Outdoor or open-roof games with a score, a closing total and a recorded wind."""
    out = []
    for r in games:
        if (r.get("hs") is not None and r.get("as") is not None and r.get("tl") is not None
                and r.get("wind") is not None and r.get("roof") in ("outdoors", "open")):
            out.append({"g": r.get("g"), "s": r.get("s"),
                        "w": 1 if r["wind"] >= WIND_MPH else 0,
                        "tr": r["hs"] + r["as"] - r["tl"]})
    return out


def _pr(res, sd, k, rounded):
    """Share of residuals that keep the leg alive; null under WIND_MIN_GAMES games."""
    if len(res) < WIND_MIN_GAMES:
        return None
    if sd == "no_over":
        v = len([x for x in res if x < k]) / len(res)
    else:
        v = len([x for x in res if x > (0 - k)]) / len(res)
    return r4(v) if rounded else v


def wind_wf(games, first=2006, last=2026, ks=WF_KS):
    R = _wind_rows(games)
    out = []
    for S in range(first, last + 1):
        tr = [x for x in R if lt_num(x["s"], S)]
        P = [x["tr"] for x in tr]
        W = [x["tr"] for x in tr if x["w"] == 1]
        C = [x["tr"] for x in tr if x["w"] == 0]
        TB = [{"K": K,
               "pn": _pr(P, "no_over", K, False), "py": _pr(P, "yes_over", K, False),
               "wn": _pr(W, "no_over", K, False), "wy": _pr(W, "yes_over", K, False),
               "cn": _pr(C, "no_over", K, False), "cy": _pr(C, "yes_over", K, False)} for K in ks]
        for r in [x for x in R if x["s"] == S]:
            for t in TB:
                legs = (
                    ("no_over", 1 if r["tr"] < t["K"] else 0, t["pn"], t["wn"] if r["w"] == 1 else t["cn"]),
                    ("yes_over", 1 if r["tr"] > (0 - t["K"]) else 0, t["py"], t["wy"] if r["w"] == 1 else t["cy"]),
                )
                for sd, y, pp, pw in legs:
                    if r["w"] == 1 and sd == "yes_over":
                        flag = "WIND_VETO_YES_OVER"
                    elif r["w"] == 1 and sd == "no_over" and t["K"] >= WIND_NO_OVER_MIN_K:
                        flag = "WIND_PREFER_NO_OVER"
                    else:
                        flag = None
                    out.append({"sd": sd, "y": y, "pp": pp, "pw": pw, "g": r["g"], "s": r["s"],
                                "w": r["w"], "K": t["K"], "nw_train": len(W), "flag": flag})
    return out


def wind_state(games, seasons=(2026, 2027)):
    R = _wind_rows(games)
    out = []
    for S in seasons:
        tr = [x for x in R if lt_num(x["s"], S)]
        ss = [x["s"] for x in tr if x["s"] is not None]
        out.append({
            "schema": "cla294.linked_claims.wind_state.v1", "asof_season": S,
            "wind_cut_mph": WIND_MPH, "min_games": WIND_MIN_GAMES,
            "n_pooled": len(tr),
            "n_windy": len([x for x in tr if x["w"] == 1]),
            "n_calm": len([x for x in tr if x["w"] == 0]),
            "last_train_season": max(ss) if ss else None,
            "res_pooled": sorted(x["tr"] for x in tr),
            "res_windy": sorted(x["tr"] for x in tr if x["w"] == 1),
            "res_calm": sorted(x["tr"] for x in tr if x["w"] == 0),
        })
    return out


def wind_fields_stream(rows):
    """Mirrors `cat state legs | jq -n 'reduce inputs ...'`: a state row must precede the legs that use it."""
    st = {}
    out = []
    for r in rows:
        if "res_pooled" in r:
            st[jq_tostring(r.get("asof_season"))] = r
            continue
        S = st.get(jq_tostring(r.get("season")))
        if r.get("side") == "yes":
            K = r["anchor_total"] - r["threshold"]       # YES Over floor: rung below the anchor
            sd = "yes_over"
        else:
            K = r["threshold"] - r["anchor_total"]       # NO Over ceiling: rung above the anchor
            sd = "no_over"
        outdoor = r.get("roof") in ("outdoors", "open")
        wf_ts, ev_ts, wind = r.get("wind_forecast_ts"), r.get("ts_eval"), r.get("wind_mph_forecast")
        fresh = (wf_ts is not None) and (ev_ts is not None) and (wf_ts < ev_ts)
        if (not outdoor) or wind is None or (not fresh):
            w = None
        elif wind >= WIND_MPH:
            w = 1
        else:
            w = 0
        if K <= 0:
            note = "NOT_TAIL"
        elif S is None:
            note = "NO_STATE"
        elif not outdoor:
            note = "INDOOR"
        elif wind is None:
            note = "NO_FORECAST"
        elif not fresh:
            note = "FORECAST_NOT_BEFORE_EVAL"
        else:
            note = None
        if S is None or K <= 0:
            pp = None
        else:
            pp = _pr(S["res_pooled"], sd, K, True)
        if S is None or K <= 0 or w is None:
            pw = None                                     # logged only, never used to price a leg
        elif w == 1:
            pw = _pr(S["res_windy"], sd, K, True)
        else:
            pw = _pr(S["res_calm"], sd, K, True)
        if K <= 0 or S is None:
            flag = None
        elif w == 1 and sd == "yes_over":
            flag = "WIND_VETO_YES_OVER"
        elif w == 1 and sd == "no_over" and K >= WIND_NO_OVER_MIN_K:
            flag = "WIND_PREFER_NO_OVER"
        else:
            flag = None
        out.append({"leg_id": r.get("leg_id"), "tail_side": sd, "tail_K": K, "nfl_wind15": w,
                    "wind_note": note, "p_tail_pooled": pp, "p_tail_wind": pw, "wind_flag": flag})
    return out


def wind_fields(states, legs):
    return wind_fields_stream(list(states) + list(legs))


# ----------------------------------------------------------------------------- stage D / D2

def market_baseline(games, grid=BASELINE_GRID):
    R = []
    for g in games:
        pc, hw = g.get("pc"), g.get("hw")
        if pc is None or hw is None:
            continue
        fav_home = pc >= 0.5
        R.append({"sp": g.get("sp"), "fk": g.get("fk"),
                  "pf": pc if fav_home else (1 - pc),
                  "w": hw if fav_home else (1 - hw)})
    out = []
    for G in group_by(R, lambda r: r["sp"]):
        for T in grid:
            X = [x for x in G if x["pf"] >= T]
            if not X:
                continue
            h = sum(x["w"] for x in X) / len(X)
            out.append({"sp": G[0]["sp"], "thr": T, "n": len(X),
                        "clusters": len(set(x["fk"] for x in X)),
                        "fav_win": r4(h),
                        "mean_close": r4(sum(x["pf"] for x in X) / len(X)),
                        "se": r4(math.sqrt(h * (1 - h) / len(X)))})
    return out


def claim_audit_stream(rows):
    """Mirrors `cat baseline claims | jq -n 'reduce inputs ...'`: baseline rows must come first.

    The threshold key is round(thr * 1000) as text ("na" for a missing threshold), the same as
    `def tk` in stage_d2_claim_audit.jq, so 0.70 and 0.7 find the same baseline row.
    """
    def tk(t):
        return "na" if t is None else jq_tostring(jq_round(t * 1000))

    b = {}
    out = []
    for r in rows:
        if "fav_win" in r:
            b[sadd(r.get("sp"), "|", tk(r.get("thr")))] = r
            continue
        B = b.get(sadd(r.get("sport"), "|", tk(r.get("thr"))))
        x = dict(r)
        if B is None or lt_num(B.get("n"), BASELINE_MIN_N):
            x.update({"baseline": None, "baseline_n": None if B is None else B.get("n"),
                      "z": None, "verdict": "NO_BASELINE"})
        elif r.get("n") is None:
            x.update({"baseline": B["fav_win"], "baseline_n": B["n"], "z": None,
                      "verdict": "NO_SAMPLE_SIZE"})
        else:
            f = B["fav_win"]
            z = r4((r["rate"] - f) / math.sqrt((f * (1 - f) / r["n"]) + (B["se"] * B["se"])))
            if z >= 2:
                verdict = "ABOVE_MARKET_UNVERIFIED"
            elif z <= (0 - 2):
                verdict = "BELOW_MARKET"
            else:
                verdict = "MARKET_EQUIVALENT"
            x.update({"baseline": f, "baseline_n": B["n"], "z": z, "verdict": verdict})
        out.append(x)
    return out


def claim_audit(baseline_rows, claims):
    return claim_audit_stream(list(baseline_rows) + list(claims))


# ----------------------------------------------------------------------------- stage G

def _g_label(p, ask):
    if p is None:
        return "NO_MODEL"
    if p >= ALERT_MODEL_FLOOR and ask < ALERT_MID_CEIL:
        return "MODEL_ALERT"
    d = r4(p - ask)
    if d >= GAP_BAND:
        return "MODEL_HIGH"
    if d <= (0 - GAP_BAND):
        return "MODEL_LOW"
    return "AGREE"


def _g_cls(r):
    if r.get("player") is not None:
        if r.get("side") == "yes":
            return "PROT_YES" if "PROT" in r["market"] else "STD_YES"   # null market errors, as in jq
        return "NO_PROP"
    return sadd("LINE_", r.get("side"))


def ticket_audit(rows):
    """Placed-leg ledger rows in, one audit row per fully graded ticket out (price = entry ask)."""
    legs = []
    for r in rows:
        if r.get("result") not in ("hit", "miss") or r.get("ask") is None or r.get("combo") is None:
            continue
        p = alt(r.get("cal_p"), r.get("model_p"))
        legs.append({"t": r.get("combo"), "tag": r.get("tag"), "d": r.get("slate_date"),
                     "sp": r.get("sport"), "tk": r.get("ticker"), "sd": r.get("side"),
                     "a": r["ask"], "c": p, "y": 1 if r["result"] == "hit" else 0,
                     "nl": r.get("ticket_n_legs"), "cls": _g_cls(r), "label": _g_label(p, r["ask"])})
    out = []
    for L in group_by(legs, lambda x: x["t"]):
        nl = L[0]["nl"]
        if nl is None or isinstance(nl, bool) or len(L) != nl:
            continue                                   # partly graded or miscounted ticket
        n_alert = len([x for x in L if x["label"] == "MODEL_ALERT"])
        n_high = len([x for x in L if x["label"] == "MODEL_HIGH"])
        out.append({
            "schema": "cla294.linked_claims.ticket.v1", "ticket_id": L[0]["t"], "tag": L[0]["tag"],
            "slate_date": L[0]["d"], "n_legs": len(L),
            "n_alert": n_alert, "n_model_high": n_high,
            "n_model_low": len([x for x in L if x["label"] == "MODEL_LOW"]),
            "n_no_model": len([x for x in L if x["label"] == "NO_MODEL"]),
            "n_std_yes": len([x for x in L if x["cls"] == "STD_YES"]),
            "n_prot_yes": len([x for x in L if x["cls"] == "PROT_YES"]),
            "n_excluded_sport": len([x for x in L if x["sp"] not in LIVE_SPORTS]),
            "min_ask": min(x["a"] for x in L),
            "exp_miss_ask": r4(sum(1 - x["a"] for x in L)),
            "p_all_ask": r4(math.exp(sum(math.log(x["a"]) for x in L))),
            "misses": sum(1 - x["y"] for x in L),
            "flagged": (n_alert + n_high) > 0,
        })
    return out


# ----------------------------------------------------------------------------- CLI

def read_jsonl(paths):
    rows = []
    for p in paths:
        with open(p, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    rows.append(json.loads(line))
    return rows


def _emit(rows):
    for r in rows:
        sys.stdout.write(json.dumps(r, separators=(",", ":"), ensure_ascii=False) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-294 linked-claims shadow stages (research only, stake $0)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, helptext in (
        ("labels", "stage A: tracked / Dec 26 / candidate JSONL files, concatenated in the order given"),
        ("rank", "stage B: stage A output"),
        ("shadow-rows", "stage B2: stage B output"),
        ("slip16", "stage B3: stage B2 output for ONE slate"),
        ("wind-wf", "stage C: NFL game table (CLA-086 nfl_feat.jsonl)"),
        ("wind-state", "stage C1: NFL game table"),
        ("wind-fields", "stage C2: wind state file first, then the NFL total legs"),
        ("market-baseline", "stage D: closing moneyline game tables"),
        ("claim-audit", "stage D2: baseline file first, then the claims file"),
        ("ticket-audit", "stage G: placed-leg ledger"),
    ):
        sp = sub.add_parser(name, help=helptext)
        sp.add_argument("files", nargs="+")
    args = ap.parse_args(argv)
    rows = read_jsonl(args.files)
    if args.cmd == "labels":
        _emit(labels(rows))
    elif args.cmd == "rank":
        _emit(rank(rows))
    elif args.cmd == "shadow-rows":
        _emit(shadow_rows(rows))
    elif args.cmd == "slip16":
        _emit([slip16(rows)])
    elif args.cmd == "wind-wf":
        _emit(wind_wf(rows))
    elif args.cmd == "wind-state":
        _emit(wind_state(rows))
    elif args.cmd == "wind-fields":
        _emit(wind_fields_stream(rows))
    elif args.cmd == "market-baseline":
        _emit(market_baseline(rows))
    elif args.cmd == "claim-audit":
        _emit(claim_audit_stream(rows))
    elif args.cmd == "ticket-audit":
        _emit(ticket_audit(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main())
