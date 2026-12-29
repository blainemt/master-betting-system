#!/usr/bin/env python3
"""CLA-307 gate monitor and consumer leg view for the MLB velocity shadow feed.

Python port of two jq stages that ran on 2026-12-27:

  stage_e_gate_monitor.jq  -> gate_status(rows, params)
  stage_f_legview.jq       -> leg_view(rows, params)

STATE: this file has NEVER been executed (the runner that wrote it refuses
python3). The jq stages are the reference; test_velo_gate_monitor.py asserts
equality with their saved outputs in tests/.

Input rows are graded shadow rows of schema cla259.mlb05.velo_spin.shadow.v1.
Research and shadow output only: every output row carries
action "none_shadow_only" and stake_usd 0. Nothing here places a bet, changes
a ticket or reads a database. Standard library only.

To stay bit-compatible with jq this port
  * adds floats strictly left to right (jadd; never sum() or math.fsum),
  * rounds half away from zero (jround), as jq's round does,
  * uses jq truthiness (only null and false are falsy; 0 is truthy),
  * orders null below every number in comparisons (jlt, jle, jge, jgt),
  * decides every status on the rounded values the jq program prints.
"""

import argparse
import json
import math
import sys

GATE_SCHEMA = "cla307.mlb05.velo.gate_status.v1"
LEGVIEW_SCHEMA = "cla307.mlb05.velo.legview.v1"

NOTES = {
    "LOCK_FLOOR_VELO_DOWN": "K floor at 85c+ on a starter down 0.5+ mph: 2026 legs hit 86.6% against a 90.4c ask (531 legs); shadow only",
    "LOCK_CEILING_VELO_UP": "NO K ceiling at 85c+ on a starter up 0.5+ mph: 2026 legs hit 88.9% against a 92.2c ask (1,193 legs); shadow only",
    "NO_VELO_READ": "no velocity read: rate off the market mid; 2026 YES legs at 85c+ hit 85.6% against a 90.2c ask (188 legs)",
    "FLOOR_RISK": "v1 tag: flagged decline on a 90%+ floor (CLA-259 gate P3)",
    "CEILING_RISK": "v1 tag: flagged gain on a 90%+ NO ceiling (CLA-259 gate P2)",
    "FLOOR_WATCH": "v1 tag: spin down on a 90%+ floor (untested)",
    "PROT_MISSING_ON_YES_PROP": "rule breach: Kalshi YES player prop without *PROT",
    "LATE_CAPTURE": "row built under 60 minutes before first pitch: not scored",
    "WIDE_QUOTE": "quote wider than 5c: not scored",
}
SWAP_CODES = ("LOCK_FLOOR_VELO_DOWN", "LOCK_CEILING_VELO_UP", "FLOOR_RISK", "CEILING_RISK")
RULES = {"protected_picks": True, "prot_on_every_yes_prop": True,
         "dabble_slip_legs": 16, "capped_ceiling_rung": "switch_player"}


# ----------------------------------------------------------------- jq helpers

def jadd(values):
    """jq add: plain left-to-right addition; None for an empty list."""
    total = None
    for v in values:
        total = v if total is None else total + v
    return total


def mean(values):
    values = list(values)
    if len(values) == 0:
        return None
    return jadd(values) / len(values)


def jround(x):
    """jq round (C round): nearest integer, halves away from zero."""
    if x >= 0:
        f = math.floor(x)
        return f + 1 if (x - f) >= 0.5 else f
    c = math.ceil(x)
    return c - 1 if (c - x) >= 0.5 else c


def r4(x):
    return None if x is None else jround(x * 10000) / 10000


def r5(x):
    return None if x is None else jround(x * 100000) / 100000


def clip(p):
    if p < 0.005:
        return 0.005
    if p > 0.995:
        return 0.995
    return p


def sgm(z):
    return 1 / (1 + math.exp(0 - z))


def lo(p):
    """Log-odds."""
    return math.log(p / (1 - p))


def jtruthy(v):
    return v is not None and v is not False


def _jkey(v):
    """jq sort order: null < false < true < numbers < strings < arrays."""
    if v is None:
        return (0, 0)
    if v is False:
        return (1, 0)
    if v is True:
        return (2, 0)
    if isinstance(v, (int, float)):
        return (3, v)
    if isinstance(v, str):
        return (4, v)
    return (5, json.dumps(v, sort_keys=True))


def jlt(a, b):
    return _jkey(a) < _jkey(b)


def jle(a, b):
    return _jkey(a) <= _jkey(b)


def jgt(a, b):
    return _jkey(a) > _jkey(b)


def jge(a, b):
    return _jkey(a) >= _jkey(b)


def group_by(rows, key):
    """jq group_by: groups in key order, input order kept inside a group."""
    groups = {}
    for r in rows:
        k = key(r)
        hk = json.dumps(k, sort_keys=True)
        if hk not in groups:
            groups[hk] = (k, [])
        groups[hk][1].append(r)
    return [g for _, g in sorted(groups.values(), key=lambda kv: _jkey(kv[0]))]


def unique_count(values):
    return len({json.dumps(v, sort_keys=True) for v in values})


# ------------------------------------------------------------ stage E pieces

def cz(rows, f, k):
    """Mean of f with a cluster-robust standard error (clusters = k)."""
    if len(rows) == 0:
        return {"m": None, "se": None, "z": None}
    m = mean([f(r) for r in rows])
    sums = [jadd([f(r) - m for r in g]) for g in group_by(rows, k)]
    se = math.sqrt(jadd([s * s for s in sums])) / len(rows)
    return {"m": r5(m), "se": r5(se), "z": (None if se < 0.000000001 else r5(m / se))}


def dz(a, b):
    """Difference of two cz cells, from their rounded values as in the jq."""
    if a["m"] is None or b["m"] is None:
        return {"diff": None, "z": None}
    if a["se"] == 0 and b["se"] == 0:
        z = None
    else:
        z = r5((a["m"] - b["m"]) / math.sqrt((a["se"] * a["se"]) + (b["se"] * b["se"])))
    return {"diff": r5(a["m"] - b["m"]), "z": z}


def _sg(r, a, b):
    return 1 / (1 + math.exp(0 - (lo(r["pm"]) + a + b * r["x"])))


def newton(rows):
    """Two-parameter offset fit: log-odds(hit) = log-odds(pm) + a + b*x."""
    a, b = 0, 0
    for _ in range(8):
        g0 = g1 = h00 = h01 = h11 = 0
        for r in rows:
            q = _sg(r, a, b)
            g0 += (r["y"] - q)
            g1 += (r["y"] - q) * r["x"]
            h00 += q * (1 - q)
            h01 += q * (1 - q) * r["x"]
            h11 += q * (1 - q) * r["x"] * r["x"]
        det = h00 * h11 - h01 * h01
        a, b = (a + (h11 * g0 - h01 * g1) / det), (b + (h00 * g1 - h01 * g0) / det)
    return a, b


def slope(rows, min_n):
    """Refit slope with a pitcher-clustered sandwich standard error."""
    if jlt(len(rows), min_n):
        return {"n": len(rows), "b": None, "se_p": None, "lo95": None}
    a, b = newton(rows)
    us = []
    for r in rows:
        q = _sg(r, a, b)
        us.append({"p": r["p"], "u0": (r["y"] - q), "u1": ((r["y"] - q) * r["x"]),
                   "w": (q * (1 - q)), "x": r["x"]})
    h00 = jadd([u["w"] for u in us])
    h01 = jadd([u["w"] * u["x"] for u in us])
    h11 = jadd([u["w"] * u["x"] * u["x"] for u in us])
    det = h00 * h11 - h01 * h01
    cl = [{"u0": jadd([u["u0"] for u in g]), "u1": jadd([u["u1"] for u in g])}
          for g in group_by(us, lambda u: u["p"])]
    s00 = jadd([c["u0"] * c["u0"] for c in cl])
    s01 = jadd([c["u0"] * c["u1"] for c in cl])
    s11 = jadd([c["u1"] * c["u1"] for c in cl])
    se = math.sqrt((h01 * h01 * s00 - 2 * h01 * h00 * s01 + h00 * h00 * s11) / (det * det))
    return {"n": len(rows), "b": r5(b), "se_p": r5(se), "lo95": r5(b - 1.96 * se)}


def _bs(y, f):
    return (y - f) * (y - f)


def _lls(y, f):
    return (0 - math.log(f)) if y == 1 else (0 - math.log(1 - f))


def sc(rows, v):
    """Score one tilt variant against the market mid on the given quotes."""
    if len(rows) == 0:
        return {"n": 0, "d_brier": {"m": None, "se": None, "z": None},
                "d_logloss": {"m": None, "se": None, "z": None},
                "d_brier_h1": None, "d_brier_h2": None}
    rs = [dict(r, q=r["pt"][v]) for r in rows]

    def pk(r):
        return r["p"]

    def db(r):
        return _bs(r["y"], r["q"]) - _bs(r["y"], r["pm"])

    def dl(r):
        return _lls(r["y"], r["q"]) - _lls(r["y"], r["pm"])

    return {
        "n": len(rs),
        "pitchers": unique_count([r["p"] for r in rs]),
        "brier_base": r5(mean([_bs(r["y"], r["pm"]) for r in rs])),
        "brier_shadow": r5(mean([_bs(r["y"], r["q"]) for r in rs])),
        "d_brier": cz(rs, db, pk),
        "d_logloss": cz(rs, dl, pk),
        "d_brier_h1": cz([r for r in rs if r["h"] == 1], db, pk)["m"],
        "d_brier_h2": cz([r for r in rs if r["h"] == 2], db, pk)["m"],
    }


def _row_scored(r, replay):
    cap = r.get("capture_ok")
    return (replay and cap is None) or cap is True


def gate_status(rows, params):
    """Stage E. rows: shadow rows (dicts); params: the inner params object."""
    P = params
    T = P["thr"]
    rp = (P.get("mode") == "replay")
    rows = [r for r in rows if "schema" in r]

    A = []
    for r in rows:
        if not _row_scored(r, rp):
            continue
        feats = r.get("features")
        for l in r["legs"]:
            if not (l.get("hit") is not None and l.get("venue") == "kalshi"
                    and l.get("market") == "K" and l.get("p_base") is not None):
                continue
            A.append({"d": r.get("slate_date"), "p": r.get("pitcher_id"), "g": r.get("game_pk"),
                      "flag": r.get("flag"),
                      "d3": (None if feats is None else feats.get("d_l3")),
                      "side": l.get("side"), "rung": l.get("rung"),
                      "bid": l.get("yes_bid"), "ask": l.get("yes_ask"), "w": l.get("width"),
                      "qok": (l.get("quote_ok") is True), "pb": l.get("p_base"),
                      "cls": l.get("leg_class"), "tag": l.get("shadow_tag"),
                      "y": (1 if jtruthy(l.get("hit")) else 0)})

    Y = []
    for l in A:
        if not (l["side"] == "YES" and l["qok"] and l["d3"] is not None
                and l["bid"] is not None and l["ask"] is not None):
            continue
        pm = clip(l["pb"])
        dc = max(min(l["d3"], P["d_cap"]), (0 - P["d_cap"]))
        pt = {}
        for vv in P["variants"]:
            x = min(dc, 0) if vv.get("form") == "neg" else dc
            pt[vv["name"]] = clip(sgm(lo(pm) + vv["b"] * x))
        Y.append(dict(l, pm=pm, x=l["d3"],
                      yfl=(l["ask"] >= P["lock_ask"]),
                      ncl=((1 - l["bid"]) >= P["lock_ask"]),
                      ladder=(pm >= 0.1 and pm <= 0.9),
                      h=(1 if l["d"][5:7] < "07" else 2), pt=pt))

    LD = [r for r in Y if r["ladder"]]
    LK = [r for r in Y if r["yfl"] or r["ncl"]]
    s1 = slope(LD, T["slope_min_n"])
    s6 = slope(LK, T["slope_min_n"])

    def pk(r):
        return r["p"]

    NC = [dict(l, val=(l["y"] - (1 - l["bid"]))) for l in A
          if l["side"] == "NO" and l["cls"] == "NO_CEILING" and l["qok"] and l["bid"] is not None]
    NT = [l for l in NC if l["tag"] == "CEILING_RISK"]
    NU = [l for l in NC if l["tag"] != "CEILING_RISK"]
    nt = len(NT)
    pgt = unique_count([[l["g"], l["p"]] for l in NT])
    ct = cz(NT, lambda l: l["val"], pk)
    cu = cz(NU, lambda l: l["val"], pk)
    d2 = dz(ct, cu)

    FR = [l for l in A if l["side"] == "YES" and l["tag"] == "FLOOR_RISK"
          and l["w"] is not None and l["w"] <= 0.05 and l["ask"] is not None]
    c3 = cz(FR, lambda l: l["y"] - l["ask"], pk)

    bm = P["bucket_mph"]
    f_dn = [r for r in Y if r["yfl"] and r["d3"] <= (0 - bm)]
    f_rs = [r for r in Y if r["yfl"] and r["d3"] > (0 - bm)]
    c_up = [r for r in Y if r["ncl"] and r["d3"] >= bm]
    c_rs = [r for r in Y if r["ncl"] and r["d3"] < bm]
    fd = cz(f_dn, lambda r: r["y"] - r["ask"], pk)
    fr = cz(f_rs, lambda r: r["y"] - r["ask"], pk)
    cg = cz(c_up, lambda r: r["bid"] - r["y"], pk)
    cr = cz(c_rs, lambda r: r["bid"] - r["y"], pk)

    def st(passed, killed):
        if rp:
            return "REPLAY_ONLY"
        if passed:
            return "PASS"
        if killed:
            return "KILL"
        return "PENDING"

    ok2 = bool(jge(nt, T["p2_n"]) and jge(pgt, T["p2_pg"])
               and ct["m"] is not None and jle(ct["m"], T["p2_m"])
               and d2["diff"] is not None and jle(d2["diff"], T["p2_diff"])
               and d2["z"] is not None and jle(d2["z"], T["p2_z"]))
    kill2 = bool(jge(nt, T["p2_n"]) and d2["diff"] is not None and d2["diff"] >= 0)
    ok3 = bool(jge(len(FR), T["p3_n"]) and c3["m"] is not None and jle(c3["m"], T["p3_m"]))

    p1_variants = []
    for vv in P["variants"]:
        v = vv["name"]
        s = sc(LD, v)
        ok = bool(jge(s["n"], T["p1_n"]) and jlt(s["d_brier"]["m"], 0)
                  and jlt(s["d_logloss"]["m"], 0)
                  and s["d_brier"]["z"] is not None and jle(s["d_brier"]["z"], T["p1_z"])
                  and s["d_brier_h1"] is not None and s["d_brier_h1"] < 0
                  and s["d_brier_h2"] is not None and s["d_brier_h2"] < 0
                  and s1["lo95"] is not None and jgt(s1["lo95"], T["p1_lo95"]))
        kill = bool(jge(s["n"], T["p1_kill_n"]) and jge(s["d_brier"]["m"], 0))
        row = {"variant": v, "b": vv.get("b"), "form": vv.get("form")}
        row.update(s)
        row.update({"criteria_met": ok, "status": st(ok, kill)})
        p1_variants.append(row)

    p6_variants = []
    for vv in P["variants"]:
        v = vv["name"]
        s = sc(LK, v)
        my = sc([r for r in LK if r["yfl"]], v)["d_brier"]["m"]
        mn = sc([r for r in LK if r["ncl"]], v)["d_brier"]["m"]
        ok = bool(jge(s["n"], T["p6_n"])
                  and s["d_brier"]["z"] is not None and jle(s["d_brier"]["z"], T["p6_z"])
                  and s["d_brier_h1"] is not None and s["d_brier_h1"] < 0
                  and s["d_brier_h2"] is not None and s["d_brier_h2"] < 0
                  and my is not None and my < 0 and mn is not None and mn < 0)
        kill = bool(jge(s["n"], T["p6_n"]) and jge(s["d_brier"]["m"], 0))
        row = {"variant": v, "b": vv.get("b"), "form": vv.get("form")}
        row.update(s)
        row.update({"d_brier_yes_floor": my, "d_brier_no_ceiling": mn,
                    "criteria_met": ok, "status": st(ok, kill)})
        p6_variants.append(row)

    dates = [r.get("slate_date") for r in rows]
    n_scored = len([r for r in rows if _row_scored(r, rp)])
    return {
        "schema": GATE_SCHEMA, "sport": "MLB", "mode": P.get("mode"),
        "valid_for_promotion": (not rp),
        "as_of": (max(dates, key=_jkey) if dates else None),
        "primary_p1": P.get("primary_p1"), "primary_p6": P.get("primary_p6"),
        "thresholds": T,
        "P0": {"rows_total": len(rows), "rows_scored": n_scored,
               "rows_excluded_capture": len(rows) - n_scored,
               "k_legs_graded": len(A), "yes_quotes_scored": len(Y)},
        "P1_tilt_ladder": {"slope_refit": s1, "variants": p1_variants},
        "P2_ceiling_risk": {"n_tagged": nt, "pg_tagged": pgt, "tagged": ct,
                            "n_untagged": len(NU), "untagged": cu,
                            "tagged_minus_untagged": d2,
                            "criteria_met": ok2, "status": st(ok2, kill2)},
        "P3_floor_risk": {"n": len(FR), "hit_minus_ask": c3,
                          "criteria_met": ok3, "status": st(ok3, False)},
        "P6_lock_zone": {
            "slope_refit": s6,
            "yes_floor": {"n_down": len(f_dn), "down": fd, "n_rest": len(f_rs), "rest": fr,
                          "down_minus_rest": dz(fd, fr)},
            "no_ceiling": {"n_up": len(c_up), "up": cg, "n_rest": len(c_rs), "rest": cr,
                           "up_minus_rest": dz(cg, cr)},
            "variants": p6_variants},
        "action": "none_shadow_only", "stake_usd": 0,
    }


# -------------------------------------------------------------------- stage F

def leg_view(rows, params):
    """Stage F. One flat row per leg for the parlay builder, the Dabble
    16-leg builder and the pre-bet audit. Shadow only."""
    P = params
    out = []
    for r in rows:
        if "schema" not in r:
            continue
        feats = r.get("features")
        d3 = None if feats is None else feats.get("d_l3")
        dc = None if d3 is None else max(min(d3, P["d_cap"]), (0 - P["d_cap"]))
        if d3 is None:
            bk = "NO_READ"
        elif d3 <= (0 - P["bucket_mph"]):
            bk = "DOWN_05"
        elif d3 >= P["bucket_mph"]:
            bk = "UP_05"
        else:
            bk = "FLAT"
        for l in r["legs"]:
            side = l.get("side")
            pb = l.get("p_base")
            if side == "YES":
                la = l.get("yes_ask")
            elif l.get("yes_bid") is None:
                la = None
            else:
                la = r4(1 - l["yes_bid"])
            bb = la if la is not None else pb
            if bb is None:
                band = None
            elif bb >= 0.95:
                band = "95P"
            elif bb >= 0.9:
                band = "90_95"
            elif bb >= 0.85:
                band = "85_90"
            else:
                band = "LT85"
            lock = (bb is not None and bb >= P["lock_ask"])
            if l.get("market") == "K" and pb is not None and dc is not None:
                sign_b = P["b_frozen"] if side == "YES" else (0 - P["b_frozen"])
                pf = r4(sgm(lo(clip(pb)) + sign_b * dc))
            else:
                pf = pb
            w = []
            if l.get("market") == "K" and side == "YES" and lock and bk == "DOWN_05":
                w.append("LOCK_FLOOR_VELO_DOWN")
            if l.get("market") == "K" and side == "NO" and lock and bk == "UP_05":
                w.append("LOCK_CEILING_VELO_UP")
            if side == "YES" and lock and r.get("flag") == "MISSING":
                w.append("NO_VELO_READ")
            if l.get("shadow_tag") is not None:
                w.append(l["shadow_tag"])
            if l.get("prot_ok") is False:
                w.append("PROT_MISSING_ON_YES_PROP")
            if r.get("capture_ok") is False:
                w.append("LATE_CAPTURE")
            if l.get("quote_ok") is False:
                w.append("WIDE_QUOTE")
            notes = [NOTES.get(c) if isinstance(c, str) else None for c in w]
            out.append({
                "schema": LEGVIEW_SCHEMA, "sport": "MLB",
                "slate_date": r.get("slate_date"), "game_pk": r.get("game_pk"),
                "pitcher_id": r.get("pitcher_id"), "player_norm": r.get("player_norm"),
                "venue": l.get("venue"), "market": l.get("market"), "rung": l.get("rung"),
                "side": side, "ticker": l.get("ticker"), "prot": l.get("prot"),
                "prot_ok": l.get("prot_ok"), "yes_bid": l.get("yes_bid"),
                "yes_ask": l.get("yes_ask"), "leg_ask": la, "band": band,
                "band_basis": ("ask" if la is not None else ("p_base" if pb is not None else None)),
                "lock_zone": lock, "leg_class": l.get("leg_class"), "flag": r.get("flag"),
                "d_l3": d3, "d_bucket": bk, "p_mid": pb, "p_shadow_v1": l.get("p_shadow"),
                "p_frozen": pf, "rating_today": pb, "rating_source": "market_mid",
                "dabble_rank_p": (pf if l.get("venue") == "dabble" else None),
                "watch": w, "audit_level": ("info" if len(w) == 0 else "watch"),
                "audit_note": "; ".join("" if n is None else n for n in notes),
                "would_swap_if_promoted": any(c in SWAP_CODES for c in w),
                "swap_rule": "different_player_never_tighter_rung",
                "capture_ok": r.get("capture_ok"), "quote_ok": l.get("quote_ok"),
                "action": "none_shadow_only", "stake_usd": 0, "rules": dict(RULES),
                "hit": l.get("hit"),
            })
    return out


# ------------------------------------------------------------------------ CLI

def load_params(path):
    with open(path, "r", encoding="utf-8") as fh:
        obj = json.load(fh)
    return obj["params"] if isinstance(obj, dict) and "params" in obj else obj


def load_jsonl(path):
    rows = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description="CLA-307 velocity shadow gate monitor and leg view (shadow only).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, text in (("gate", "score gates P0-P3 and P6 on graded shadow rows"),
                       ("legview", "flatten shadow rows to one consumer row per leg")):
        sp = sub.add_parser(name, help=text)
        sp.add_argument("params", help="params JSON ({\"params\": {...}} or the bare object)")
        sp.add_argument("shadow", help="shadow rows, JSON lines")
        sp.add_argument("--out", default=None, help="output path (default: stdout)")
    args = ap.parse_args(argv)
    params = load_params(args.params)
    rows = load_jsonl(args.shadow)
    if args.cmd == "gate":
        text = json.dumps(gate_status(rows, params), separators=(",", ":")) + "\n"
    else:
        text = "".join(json.dumps(x, separators=(",", ":")) + "\n" for x in leg_view(rows, params))
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
