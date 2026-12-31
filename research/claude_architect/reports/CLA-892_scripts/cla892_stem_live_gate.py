"""CLA-892 stem live gate: Python port of two jq stages.

UNEXECUTED. python3 is not runnable in the Claude Architect parallel runner,
so this module and its tests were never run. The executed reference is the
jq in this folder:

  stage_a892_asof_tagger.jq  -> a892.jsonl                    (asof_wave_tag)
  stage_g892_pool.jq         -> shadow892_pool_d29_2353.jsonl (gate_pool)

Research / shadow only. Standard library only. No network, no database,
no order placement. It reads nothing by itself: callers pass rows in.

Known behaviour kept for parity with the jq (see README desk-check):
  * 3-segment tickers are parsed as game lines, so a strike-less prop such as
    KXNBA2DPROT-<event>-NYKKTOWNS32 gets entity NYKKTOWNS and rung 32.
  * inj == "Active" is treated as listed and blocks (BLOCK_INJ_LISTED).
  * the string "null" for inj passes the injury gate.
  * waves are built inside one leg date d; a ticket with legs on two dates is
    split into two fragments.
"""

import calendar
import math
import re
import time

SCHEMA = "cla892.stem_live_leg.v1"


def _jq_round(x):
    """jq round(): half away from zero (Python round() is half-even)."""
    if x >= 0:
        return math.floor(x + 0.5)
    return -math.floor(-x + 0.5)


def _num(s):
    v = float(s)
    return int(v) if v.is_integer() else v


def parse_stem(ticker_side):
    """Port of pstem. Input 'SERIES-EVENT-ENTITY-STRIKE:side' (props) or
    'SERIES-EVENT-LAST:side' (game lines)."""
    tk, _, side = ticker_side.partition(":")
    p = tk.split("-")
    if len(p) < 3:
        raise ValueError("ticker needs at least 3 segments: %r" % ticker_side)
    if len(p) > 3:
        ent, last = p[2], p[3]
    else:
        ent, last = None, p[2]
    dg = re.sub(r"[^0-9.]", "", last)
    lt = re.sub(r"[0-9.]", "", last)
    series = p[0]
    if ent is not None:
        ent2 = ent
    elif lt == "":
        ent2 = "GAME"
    else:
        ent2 = lt
    return {
        "event": p[1],
        "base2": series.replace("PROT", "", 1),   # jq sub() strips the first match only
        "isprot": series.endswith("PROT"),        # series suffix, never a substring test
        "ent2": ent2,
        "k2": (None if dg == "" else _num(dg)),
        "sd2": side,
    }


def _pg(ph):
    if ph is not None and ph.startswith("P_"):
        return "PRE"
    if ph is not None and ph.startswith("L_"):
        return "LIVE"
    return "UNK"


def _safer_exists(rows, k2, sd2):
    if k2 is None:
        return False
    for r in rows:
        if r["k"] is None:
            continue
        if sd2 == "no":
            if r["k"] > k2:
                return True
        elif k2 > r["k"]:
            return True
    return False


def _cap(n):
    return max(1, n // 2)


def asof_wave_tag(rows, wave_gap_s=1800):
    """Port of stage_a892_asof_tagger.jq.

    rows: dicts with ticket, d, leg, game, ph, T, a (other keys pass through).
    Returns one dict per input row with a non-null T, in date order, adding:
    stem, k, sd, isprot, pg, w, nw, nc, nd, sw, sc, sdn, sprev, r1w, r1c, r1d,
    r2w, r2c, r2d, reent, fpg, a0.
    """
    prepped = []
    for r in rows:
        if r.get("T") is None:
            continue
        s = parse_stem(r["leg"])
        x = dict(r)
        x.update({
            "stem": "|".join([r["d"], r["game"], s["ent2"], s["base2"], s["sd2"]]),
            "k": s["k2"], "sd": s["sd2"], "isprot": s["isprot"], "pg": _pg(r.get("ph")),
        })
        prepped.append(x)

    by_d = {}
    for x in prepped:
        by_d.setdefault(x["d"], []).append(x)

    out = []
    for d in sorted(by_d):
        D = by_d[d]
        # jq: map({ticket, T}) | unique | sort_by(.T)  -> ordered by (T, ticket)
        tk = sorted(set((x["T"], x["ticket"]) for x in D))
        W, w, last = {}, 0, None
        for T, ticket in tk:
            if last is not None and (T - last) > wave_gap_s:
                w += 1
            last = T
            W[ticket] = w
        for x in D:
            x["w"] = W[x["ticket"]]
        n_waves = max(x["w"] for x in D) + 1
        NW = [len(set(x["ticket"] for x in D if x["w"] == i)) for i in range(n_waves)]
        nd = sum(NW)
        S = {}
        for x in D:
            S.setdefault(x["stem"], []).append(x)
        for x in D:
            g = S[x["stem"]]
            wv = [r for r in g if r["w"] == x["w"]]
            cum = [r for r in g if r["w"] <= x["w"]]
            prev = [r for r in g if r["w"] < x["w"]]
            nw = NW[x["w"]]
            nc = sum(NW[0:x["w"] + 1])
            sw = len(set(r["ticket"] for r in wv))
            sc = len(set(r["ticket"] for r in cum))
            sdn = len(set(r["ticket"] for r in g))
            same = sorted([r for r in prev if r["leg"] == x["leg"]], key=lambda r: r["T"])
            first = min(g, key=lambda r: r["T"])   # first minimal element, as jq min_by
            y = dict(x)
            y.update({
                "nw": nw, "nc": nc, "nd": nd, "sw": sw, "sc": sc, "sdn": sdn,
                "sprev": len(set(r["ticket"] for r in prev)),
                "r1w": _safer_exists(wv, x["k"], x["sd"]),
                "r1c": _safer_exists(cum, x["k"], x["sd"]),
                "r1d": _safer_exists(g, x["k"], x["sd"]),
                "r2w": nw > 1 and sw > _cap(nw),
                "r2c": nc > 1 and sc > _cap(nc),
                "r2d": nd > 1 and sdn > _cap(nd),
                "reent": len(prev) > 0,
                "fpg": first["pg"],
                "a0": (same[0].get("a") if same else None),
            })
            out.append(y)
    return out


def _iso_epoch(s):
    return calendar.timegm(time.strptime(s[0:19], "%Y-%m-%dT%H:%M:%S"))


def gate_pool(build):
    """Port of stage_g892_pool.jq.

    build: {"T": epoch, "gen": str, "L": [legs]} where each leg has
    t, k, sp, gk, pk, a, b, m, w, inj, st, ph, shp, sam, ifa
    (the compact keys of CLA-883 s1_pool_legs215.jsonl).
    Returns cla892.stem_live_leg.v1 rows in pool order.
    """
    T = build["T"]
    L = build["L"]
    GF = set(l["gk"] for l in L if l.get("shp") and l.get("sam") is not None and 10.01 > l["sam"])
    GA = set(l["gk"] for l in L if l.get("shp"))
    rows = []
    for l in L:
        s = parse_stem(l["t"])
        side = s["sd2"]
        lead = None if l.get("st") is None else int(math.floor((l["st"] - T) / 60.0))
        injage = None
        if l.get("ifa") is not None:
            injage = int(math.floor((T - _iso_epoch(l["ifa"])) / 60.0))
        if l["k"] == "prot_prop":
            cls = "PROT_YES" if side == "yes" else "PROT_NO"
        else:
            cls = l["k"] + "_" + side
        b = l.get("b")
        one_sided = (b is None or b == 0)
        rs = []
        # G0 sport
        if l.get("sp") == "NCAAB":
            rs.append("BLOCK_NCAAB")
        # G1 phase / start clock
        if l.get("ph") != "pregame":
            rs.append("BLOCK_INPLAY")
        elif lead is None:
            rs.append("BLOCK_START_UNKNOWN")
        elif 10 > lead:
            rs.append("BLOCK_TOO_CLOSE")
        # G2 class / price
        if cls == "PROT_YES":
            if one_sided:
                rs.append("BLOCK_ONE_SIDED")
            elif 0.9599 > l["a"]:
                rs.append("BLOCK_PROT_LT96")
            elif l["a"] > 0.9901:
                rs.append("BLOCK_ASK99")
            elif l["w"] > 0.0401:
                rs.append("HOLD_WIDTH_REREAD")
        elif cls == "PROT_NO":
            rs.append("BLOCK_CLASS")
        elif one_sided:
            rs.append("BLOCK_ONE_SIDED")
        elif 0.8999 > l["m"] or l["m"] > 0.9701:
            rs.append("OUT_OF_BAND")
        # G3 sharp freshness (props borrow the game's lines)
        if l["k"] == "prot_prop":
            if l["gk"] in GF:
                pass
            elif l["gk"] in GA:
                rs.append("HOLD_GAME_SHARP_STALE")
            else:
                rs.append("SHARP_NOT_EVALUATED")
        else:
            if not l.get("shp"):
                rs.append("SHARP_NOT_EVALUATED")
            elif l.get("sam") is None or l["sam"] > 10.01:
                rs.append("HOLD_SHARP_STALE")
        # G4 injury (props only)
        if l["k"] == "prot_prop":
            if l.get("inj") != "Not listed" and l.get("inj") != "null":
                rs.append("BLOCK_INJ_LISTED")
            elif injage is None or injage > 15:
                rs.append("INJ_FETCH_AT_SUBMIT")
        if any(r.startswith("BLOCK") or r == "OUT_OF_BAND" for r in rs):
            verdict = "BLOCK"
        elif any(r.startswith("HOLD") for r in rs):
            verdict = "HOLD"
        elif any(r in ("SHARP_NOT_EVALUATED", "INJ_FETCH_AT_SUBMIT") for r in rs):
            verdict = "ELIGIBLE_PENDING_SUBMIT_CHECKS"
        else:
            verdict = "ELIGIBLE"
        a, m = l["a"], l["m"]
        kap = None
        if m > 0 and 1 > m and a > 0 and 1 > a:
            kap = _jq_round((math.log(a) / math.log(m)) * 1000) / 1000.0
        rows.append({
            "schema": SCHEMA, "build_T": T, "build": build.get("gen"), "t": l["t"],
            "stem": "|".join([l["gk"], s["ent2"], s["base2"], side]),
            "cls": cls, "sport": l.get("sp"), "rung": s["k2"], "lead_min": lead,
            "a": a, "b": b, "m": m, "w": _jq_round(l["w"] * 100) / 100.0,
            "band": int(math.floor(m * 50 + 0.000001)), "kap": kap,
            "sharp_own": l.get("shp"), "sharp_age": l.get("sam"),
            "inj": l.get("inj"), "inj_age_min": injage,
            "reasons": rs, "verdict": verdict,
        })
    # R785-2 anchor order: mid band desc, kappa desc, width asc; one leg per player.
    cand = [r for r in rows if r["cls"] == "PROT_YES" and not r["verdict"].startswith("BLOCK")]
    cand.sort(key=lambda r: (-r["band"], -(r["kap"] or 0), r["w"]))   # stable, as jq sort_by
    seen, rank = {}, {}
    for r in cand:
        player = r["stem"].split("|")[1]
        if player in seen:
            continue
        seen[player] = 1
        rank[r["t"]] = len(seen)
    for r in rows:
        r["anchor_rank"] = rank.get(r["t"])
        r["stem_tickets_prior"] = 0          # empty ledger in the shadow run
        r["kill_share_if_added"] = None
    return rows
