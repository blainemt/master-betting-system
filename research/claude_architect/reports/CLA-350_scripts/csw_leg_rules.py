# NEVER EXECUTED in this session: python3 is refused in the research runner.
# This file is a desk-written port of the jq programs that did run:
#   stage_rules_leg.jq      -> leg_rules(rows, version=1)
#   stage_rules_leg_v2.jq   -> leg_rules(rows, version=2)   (default)
#   stage_ticket_lint.jq    -> lint_wave(obj)
# Standard library only. Research and shadow use only: nothing here places,
# prices or changes a live ticket.
"""CLA-350 CSW % leg-selection rules: leg stage and ticket lint (pure functions)."""

import json
import math

SW_CUTS = (0.107911, 0.12555)      # as-of swinging-strike thirds, 2023-2025 starters
CSW_CUTS = (0.273721, 0.289983)    # as-of CSW thirds, 2023-2025 starters
DEFAULT_PARAMS = {"p_floor": 0.90, "max_width_c": 3, "prot_listed": False}
LEG_SCHEMA = "cla350.mlb01.csw_rules.leg.v1"
TICKET_SCHEMA = "cla350.mlb01.csw_rules.ticket.v1"
WAVE_SCHEMA = "cla350.mlb01.csw_rules.wave.v1"


def jq_round(x):
    """C round(): half away from zero, as jq does. Python round() is half-to-even."""
    if x >= 0:
        return int(math.floor(x + 0.5))
    return -int(math.floor(-x + 0.5))


def tier(v, cuts):
    if v is None:
        return None
    if v < cuts[0]:
        return "L"
    if v < cuts[1]:
        return "M"
    return "H"


def _js(v):
    """Text jq string interpolation would give for a scalar."""
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def _nk(v):
    """Sort key placing None first, as jq orders null before numbers and strings."""
    return (0, 0) if v is None else (1, v)


def leg_rules(rows, params=None, version=2):
    """One shadow row per input leg, in the order the jq stage emits them.

    Input rows use the legs350 shape: d, gp, pid, r, y, mid, bid, ask, m and,
    when m is true, csw, cs, sw, ks, bf, tr. version=1 reproduces the first
    stage including its known defects (float mid in the rank sort, null trend
    tagged as a decline, an exception on a missing quote); version=2 is the
    corrected stage.
    """
    P = dict(DEFAULT_PARAMS)
    if params:
        P.update(params)
    pfm = jq_round(P["p_floor"] * 1000)
    work = []
    for r in rows:
        x = dict(r)
        m = bool(x.get("m"))
        bid, ask, mid = x.get("bid"), x.get("ask"), x.get("mid")
        ks, bf = x.get("ks"), x.get("bf")
        if version == 1:
            wc = jq_round((ask - bid) * 100)   # TypeError on a missing quote, as the v1 jq errors
            mm = None
            if ask >= 0.85:
                cls = "YES_FLOOR"
            elif bid <= 0.15:
                cls = "YES_TAIL_NO_CEILING"
            else:
                cls = "MID_LADDER"
            below = mid < P["p_floor"]
            lam = jq_round((ks * bf) * 100) / 100 if m else None
        else:
            if bid is None or ask is None or mid is None:
                wc, mm, cls, below = None, None, "NO_QUOTE", False
            else:
                wc = jq_round(ask * 100) - jq_round(bid * 100)
                mm = jq_round(mid * 1000)
                if jq_round(ask * 100) >= 85:
                    cls = "YES_FLOOR"
                elif jq_round(bid * 100) <= 15:
                    cls = "YES_TAIL_NO_CEILING"
                else:
                    cls = "MID_LADDER"
                below = mm < pfm
            lam = (jq_round((ks * bf) * 100) / 100
                   if (m and ks is not None and bf is not None) else None)
        sw_tier = tier(x.get("sw"), SW_CUTS)
        csw_tier = tier(x.get("csw"), CSW_CUTS)

        reasons = []
        if cls == "NO_QUOTE":
            reasons.append("NO_QUOTE")
        elif cls != "YES_FLOOR":
            reasons.append("NOT_A_FLOOR")
        if cls == "YES_FLOOR" and not m:
            reasons.append("VETO_NO_READING")
        if cls == "YES_FLOOR" and below:
            reasons.append("BELOW_PROB_FLOOR")
        if cls == "YES_FLOOR" and wc > P["max_width_c"]:
            reasons.append("WIDE_QUOTE")

        tags = []
        d = x.get("d")
        if d is not None and d[5:7] >= "09":
            tags.append("SEPT_WATCH")
        rung = x.get("r")
        if rung is not None and rung >= 4:
            tags.append("RUNG_4_PLUS")
        tr = x.get("tr")
        if version == 1:
            trend_down = m and (tr is None or tr <= -0.01)   # v1 defect kept: jq orders null below numbers
        else:
            trend_down = m and tr is not None and tr <= -0.01
        if trend_down:
            tags.append("CSW_TREND_DOWN")
        if sw_tier == "H":
            tags.append("SWSTR_HIGH")
        elif sw_tier == "L":
            tags.append("SWSTR_LOW")

        work.append({"x": x, "wc": wc, "mm": mm, "cls": cls, "lam": lam,
                     "sw_tier": sw_tier, "csw_tier": csw_tier,
                     "reasons": reasons, "tags": tags, "passed": len(reasons) == 0,
                     "pick": False, "rank": None,
                     "gkey": "%s_%s_%s" % (_js(d), _js(x.get("gp")), _js(x.get("pid")))})

    # group_by pitcher start (stable, keys compared as strings), pick the safest passing rung
    work.sort(key=lambda w: w["gkey"])
    i, n = 0, len(work)
    while i < n:
        j = i
        while j < n and work[j]["gkey"] == work[i]["gkey"]:
            j += 1
        grp = work[i:j]
        passers = [w for w in grp if w["passed"]]
        best = min(passers, key=lambda w: w["x"].get("r")) if passers else None
        wide = [w["x"].get("r") for w in grp
                if w["cls"] == "YES_FLOOR" and "WIDE_QUOTE" in w["reasons"]]
        for w in grp:
            same = best is not None and w["x"].get("r") == best["x"].get("r")
            w["pick"] = bool(w["passed"] and same)
            if w["passed"] and best is not None and not same:
                w["reasons"] = ["SAFER_RUNG_PICKED"]
        if version != 1:
            for w in grp:
                if w["pick"] and any(v < w["x"].get("r") for v in wide):
                    w["tags"] = w["tags"] + ["SAFER_RUNG_WIDE"]
        i = j

    # group_by slate (stable), rank the picks
    work.sort(key=lambda w: _nk(w["x"].get("d")))
    out = []
    i = 0
    while i < n:
        j = i
        while j < n and work[j]["x"].get("d") == work[i]["x"].get("d"):
            j += 1
        slate = work[i:j]
        picks = [w for w in slate if w["pick"]]
        if version == 1:
            picks.sort(key=lambda w: (-w["x"]["mid"], w["wc"], w["x"]["gp"], w["x"]["pid"]))
        else:
            picks.sort(key=lambda w: (-w["mm"], w["wc"], w["x"]["gp"], w["x"]["pid"]))
        rk = {}
        for pos, w in enumerate(picks):
            rk["%s_%s" % (_js(w["x"]["gp"]), _js(w["x"]["pid"]))] = pos + 1
        for w in slate:
            x = w["x"]
            if w["pick"]:
                verdict = "ELIGIBLE_SHADOW"
            elif w["passed"]:
                verdict = "SAFER_RUNG_PICKED"
            elif w["cls"] != "YES_FLOOR":
                verdict = "LOG_ONLY"
            else:
                verdict = w["reasons"][0]
            row = {"schema": LEG_SCHEMA}
            if version != 1:
                row["stage"] = "v2"
            row.update({
                "slate": x.get("d"), "game_pk": x.get("gp"), "pitcher": x.get("pid"),
                "rung": x.get("r"), "cls": w["cls"], "booked_p": x.get("mid"),
                "yes_bid": x.get("bid"), "yes_ask": x.get("ask"), "width_c": w["wc"],
                "asof_ok": x.get("m"), "csw_s": x.get("csw"), "sw_s": x.get("sw"),
                "cs_s": x.get("cs"), "k_s": x.get("ks"), "bf_exp": x.get("bf"),
                "lam": w["lam"], "sw_tier": w["sw_tier"], "csw_tier": w["csw_tier"],
                "tags": w["tags"], "reasons": w["reasons"], "shadow_verdict": verdict,
                "pick": w["pick"],
                "rank": (rk["%s_%s" % (_js(x.get("gp")), _js(x.get("pid")))] if w["pick"] else None),
                "live_ok": bool(w["pick"] and P["prot_listed"]),
                "result_y": x.get("y"),
            })
            out.append(row)
        i = j
    return out


# ---------------------------------------------------------------- ticket lint

def _low_score(leg):
    return ((leg.get("side") == "no" and leg.get("direction") == "over")
            or (leg.get("side") == "yes" and leg.get("direction") == "under"))


def _high_score(leg):
    return ((leg.get("side") == "yes" and leg.get("direction") == "over")
            or (leg.get("side") == "no" and leg.get("direction") == "under"))


def _budget(ladder):
    if ladder == 100:
        return 2
    if ladder == 1000:
        return 4
    return 3


def lint_ticket(t):
    L = t.get("legs") or []
    K = [l for l in L if l.get("kind") == "k_floor"]
    F = []
    for k in K:
        if k.get("side") == "yes" and "PROT" not in (k.get("series") or ""):
            F.append({"level": "BLOCK", "code": "K_YES_NOT_PROT",
                      "game_pk": k.get("game_pk"), "pitcher": k.get("pitcher")})
    for k in K:
        if k.get("side") == "no":
            F.append({"level": "BLOCK", "code": "K_NO_SIDE",
                      "game_pk": k.get("game_pk"), "pitcher": k.get("pitcher")})
    for p in sorted(set(k.get("pitcher") for k in K if k.get("pitcher") is not None)):
        grp = [k for k in K if k.get("pitcher") == p]
        if len(grp) > 1:
            F.append({"level": "BLOCK", "code": "TWO_RUNGS_ONE_PITCHER",
                      "game_pk": grp[0].get("game_pk"), "pitcher": p})
    for k in K:
        if k.get("asof_ok") is False:
            F.append({"level": "BLOCK", "code": "K_FLOOR_NO_READING",
                      "game_pk": k.get("game_pk"), "pitcher": k.get("pitcher")})
    for k in K:
        for l in L:
            if (l.get("game_pk") == k.get("game_pk") and l.get("kind") == "game_total"
                    and _high_score(l)):
                F.append({"level": "BLOCK", "code": "K_FLOOR_WITH_YES_OVER_SAME_GAME",
                          "game_pk": k.get("game_pk"), "pitcher": k.get("pitcher")})
    for k in K:
        ps = k.get("pitcher_side")
        for l in L:
            if l.get("game_pk") != k.get("game_pk"):
                continue
            kind = l.get("kind")
            own_side = (kind in ("moneyline", "spread") and l.get("side") == "yes"
                        and ps is not None and l.get("team_side") == ps)
            low_total = kind == "game_total" and _low_score(l)
            opp_team_low = kind == "team_total" and l.get("team_side") != ps and _low_score(l)
            if own_side or low_total or opp_team_low:
                F.append({"level": "WARN", "code": "K_FLOOR_SAME_GAME_DEPENDENT",
                          "game_pk": k.get("game_pk"), "pitcher": k.get("pitcher"),
                          "with_kind": kind, "exposure": "ONE_UNIT_NOT_INDEPENDENT_BOOSTER"})
    for g in sorted(set(k.get("game_pk") for k in K), key=_nk):
        sides = set(k.get("pitcher_side") for k in K if k.get("game_pk") == g)
        if len(sides) > 1:
            F.append({"level": "INFO", "code": "OPPOSING_STARTERS", "game_pk": g})
    if len(K) > _budget(t.get("ladder")):
        F.append({"level": "WARN", "code": "K_FLOOR_BUDGET",
                  "k_floor_count": len(K), "ladder": t.get("ladder")})
    for l in L:
        bp, mid = l.get("booked_p"), l.get("mid")
        if bp is not None and mid is not None and abs(jq_round(bp * 1000) - jq_round(mid * 1000)) > 5:
            F.append({"level": "WARN", "code": "BOOKED_P_NOT_MID",
                      "game_pk": l.get("game_pk"), "kind": l.get("kind")})

    levels = [f["level"] for f in F]
    verdict = "BLOCK" if "BLOCK" in levels else ("WARN" if "WARN" in levels else "PASS")
    if any(l.get("mid") is None for l in L):
        booked = None
    else:
        prod = 1
        for l in L:
            prod = prod * l["mid"]
        booked = jq_round(prod * 1000000) / 1000000
    return {"schema": TICKET_SCHEMA, "ticket_id": t.get("ticket_id"), "verdict": verdict,
            "findings": F, "k_floor_count": len(K),
            "exposure_units": len(set(l.get("game_pk") for l in L)),
            "booked_ticket_p": booked}


def _shares(pairs, name, tot):
    acc = {}
    for key, usd in pairs:
        acc[key] = acc.get(key, 0) + usd
    out = []
    for key in sorted(acc, key=_nk):
        share = jq_round(acc[key] / tot * 10000) / 10000 if tot > 0 else 0
        out.append({name: key, "usd": acc[key], "share": share})
    return out


def lint_wave(obj):
    """Ticket rows followed by one wave row, as stage_ticket_lint.jq emits them."""
    W = obj.get("wave") or []
    tot = 0
    for t in W:
        tot = tot + t.get("stake_usd", 0)
    pit_pairs, game_pairs = [], []
    for t in W:
        legs = t.get("legs") or []
        for p in set(l.get("pitcher") for l in legs if l.get("kind") == "k_floor"):
            pit_pairs.append((p, t.get("stake_usd", 0)))
        for g in set(l.get("game_pk") for l in legs):
            game_pairs.append((g, t.get("stake_usd", 0)))
    PS = _shares(pit_pairs, "pitcher", tot)
    GS = _shares(game_pairs, "game_pk", tot)
    findings = []
    for s in PS:
        if s["usd"] * 4 > tot:
            findings.append({"level": "WARN", "code": "PITCHER_OVER_CAP", "pitcher": s["pitcher"],
                             "share": s["share"], "action": "SWITCH_PITCHER_NOT_RUNG"})
    for s in GS:
        if s["usd"] * 4 > tot:
            findings.append({"level": "WARN", "code": "GAME_OVER_CAP", "game_pk": s["game_pk"],
                             "share": s["share"]})
    rows = [lint_ticket(t) for t in W]
    rows.append({"schema": WAVE_SCHEMA, "tickets": len(W), "wave_usd": tot,
                 "pitcher_shares": PS, "game_shares": GS, "findings": findings})
    return rows


def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]
