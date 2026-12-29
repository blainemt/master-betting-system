"""cla807.wave_gate -- research prototype (stdlib only; NOT EXECUTED in the authoring runner,
where python3 was refused. The jq twin `stage_audit_v3.jq` WAS executed; the fixtures in
`fixtures/` hold its inputs and outputs and `test_cla807_wave_gate.py` asserts parity).

Pass 3 on CLA-765 (follow-through on CLA-738 / CLA-708 / CLA-674 / CLA-650).

What changed versus CLA-765 `cla765_live_wave_gate.py`:
  * W3 UNSTACK is retired as an action. Same-player same-side YES pairs co-miss more often than
    independence predicts, but by the same token they co-HIT more often (+3.6 pp per pair,
    CLA-807 section 3), so for an all-legs-must-hit ticket priced at the product of asks a
    stack RAISES the ticket hit probability. The open question is whether the RFQ maker
    charges for it (fill-efficiency regression, CLA-807 section 4). Stacks now only produce the
    note STACK_PRICED_check_rfq.
  * Opposite-side same-player pairs (YES floor + NO ceiling) produce TOPP_opposite_side_same_player.
  * Ticket probability: p_ticket_hc applies a walk-forward per-class haircut that can only LOWER
    a leg price (max(shift, 0)); a signed shift overstated 12+ leg ticket wins 3x on history.
  * live_leg_checks_v2 fixes the CLA-765 precedence defects (see DESKCHECK_cla765.md).

Nothing here raises p, a rung or a stake. Nothing places orders, sends RFQs or reads a database.
"""
from __future__ import annotations

import math
import re
from collections import OrderedDict, defaultdict
from typing import Any, Iterable

SCHEMA_LEG = "cla807.live_leg.v2"
SCHEMA_WAVE = "cla807.wave_audit.v3"

YES_PROP = ("PROT_FLOOR_YES", "STD_PROP_YES")
FEED_MAX_AGE_MIN = {"nba": 10, "nhl": 10, "nfl": 15}   # L1
NEWS_HOLD_MIN = 20                                   # L2 (CLA-114: Kalshi lags ESPN 10-20 min)
LIVE_BLOCK_MIN = 20                                  # L3
PM_EPS = 1e-4                                        # L4 price-memory cut threshold
R96_FLOOR = 0.96                                     # R96
STEAM_MAX_AGE_MIN = 10                               # L5
STEAM_AGAINST = -0.03                                # L5
TRACKER_BLIND = ("PROT_FLOOR_YES", "TAIL_TOTAL_NO", "ALT_SPREAD_NO", "TOTAL_FLOOR_YES")
WF_SHRINK = 50                                       # walk-forward class shift shrink
KAPPA_YY = 1.0515    # diagnostic only: pair both-hit lift, same player same side (612/582, in-sample)
KAPPA_OPP = 0.990    # diagnostic only: opposite sides (880/888.8, in-sample)
DECISION_RANK = {"BLOCK": 3, "REPLACE": 2, "REQUOTE": 1, "PASS": 0}


# ----------------------------------------------------------------------------- helpers
def jq_alt(*vals):
    """jq `a // b // c`: first value that is neither None nor False (0 counts as present)."""
    for v in vals:
        if v is not None and v is not False:
            return v
    return vals[-1] if vals else None


def clip(x: float) -> float:
    if x < 0.001:
        return 0.001
    if x > 0.999:
        return 0.999
    return x


def pv_of(row: dict):
    return jq_alt(row.get("p2"), row.get("mid"), row.get("a"))


def _strip_trailing_digits(s: str) -> str:
    return re.sub(r"[0-9]+$", "", s)


def entity(row: dict) -> str:
    """game|player for player-prop classes (any cls containing PROP or PROT), ticker otherwise.
    Ticker = SERIES-GAME-TEAMPLAYERnn-rung."""
    tk = row.get("tk") or row.get("ticker")
    cls = row.get("cls") or ""
    if re.search("PROP|PROT", cls):
        p = tk.split("-")
        return p[1] + "|" + _strip_trailing_digits(p[2])
    return tk


def family(ticker: str) -> str:
    """Series with ONE trailing PROT removed. Only the series (segment 0) is used, so a
    player named Protas in segment 2 cannot be mistaken for the PROT suffix."""
    return re.sub(r"PROT$", "", ticker.split("-")[0])


def side(cls: str) -> str:
    if cls in YES_PROP:
        return "Y"
    if cls == "PROP_CEILING_NO":
        return "N"
    return "X"


def _prod(xs: Iterable[float]) -> float:
    p = 1
    for x in xs:
        p = p * x
    return p


# ----------------------------------------------------------------------------- wave audit v3
def prepare_legs(legs: list[dict]) -> list[dict]:
    """Stage steps 1-4 of stage_audit_v3.jq: pv, slate, ent/fam/side, price memory pm.
    Returns rows in the jq order after `group_by(.slate+"|"+.tk) | flatten`."""
    rows = [dict(r, pv=pv_of(r)) for r in legs]
    by_ticket: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_ticket[r["ticket"]].append(r)
    with_slate = []
    for t in sorted(by_ticket):                     # group_by(.ticket) sorts by ticket
        grp = by_ticket[t]
        s = min(r["d"] for r in grp)
        with_slate.extend(dict(r, slate=s) for r in grp)
    for r in with_slate:
        tk = r["tk"]
        p = tk.split("-")
        cls = r.get("cls") or ""
        r["ent"] = (p[1] + "|" + _strip_trailing_digits(p[2])) if re.search("PROP|PROT", cls) else tk
        r["fam"] = re.sub(r"PROT$", "", p[0])
        r["side"] = side(cls)
    # group_by(slate|tk), stable within groups
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in with_slate:
        groups[r["slate"] + "|" + r["tk"]].append(r)
    out = []
    for k in sorted(groups):
        g = groups[k]
        cands = [r for r in g if r.get("T") is not None and r.get("pv") is not None]
        f = None
        if cands:
            f = cands[0]
            for r in cands[1:]:
                if r["T"] < f["T"]:                 # min_by keeps the first minimum
                    f = r
        for r in g:
            if f is not None and r.get("pv") is not None and r.get("T") is not None and r["T"] > f["T"]:
                pm = min(r["pv"], f["pv"])
            else:
                pm = r.get("pv")
            out.append(dict(r, pm=pm))
    return out


def wf_class_shift(prepared: list[dict]) -> dict[str, dict[str, float]]:
    """$WF[slate][cls] = sum(pv - y) / (n + 50) over contract-first legs with d < slate.
    Contract-first = first row per ticker in the prepared order (jq group_by(.tk)|map(.[0]))."""
    first: "OrderedDict[str, dict]" = OrderedDict()
    for r in prepared:
        if r.get("pv") is None or r.get("y") is None:
            continue
        if r["tk"] not in first:
            first[r["tk"]] = r
    cf = list(first.values())
    table: dict[str, dict[str, float]] = {}
    for dd in sorted({r["slate"] for r in prepared}):
        acc: dict[str, list[float]] = defaultdict(list)
        for r in cf:
            if r["d"] < dd:
                acc[r["cls"]].append(r["pv"] - r["y"])
        table[dd] = {c: sum(v) / (len(v) + WF_SHRINK) for c, v in acc.items()}
    return table


def _entity_pairs(ticket_legs: list[dict]) -> dict[str, int]:
    """Per-ticket same-player counts over Y and N legs (stage $P)."""
    by_ent: dict[str, list[dict]] = defaultdict(list)
    for r in ticket_legs:
        if r["side"] in ("Y", "N"):
            by_ent[r["ent"]].append(r)
    yy = nested = opp = band = 0
    for ls in by_ent.values():
        yf = {r["fam"] for r in ls if r["side"] == "Y"}
        nf = {r["fam"] for r in ls if r["side"] == "N"}
        ny, nn = len(yf), len(nf)
        yl = sum(1 for r in ls if r["side"] == "Y")
        yy += ny * (ny - 1) // 2 if ny > 1 else 0
        nested += yl - ny
        opp += ny * nn
        band += len(yf & nf)
    return {"n_yy_pairs": yy, "n_nested": nested, "n_opp_pairs": opp, "n_band": band}


def wave_audit_v3(legs: list[dict]) -> list[dict]:
    """legs: placed (or proposed) ticket-legs with ticket, tag, d, tk, cls, p2/mid/a, T, y.
    Mirrors stage_audit_v3.jq field for field; row order = slate, then ticket."""
    prep = prepare_legs(legs)
    wf = wf_class_shift(prep)
    by_slate: dict[str, list[dict]] = defaultdict(list)
    for r in prep:
        by_slate[r["slate"]].append(r)
    rows = []
    for sl in sorted(by_slate):
        day = by_slate[sl]
        r_tk: dict[str, set] = defaultdict(set)
        r_ent: dict[str, set] = defaultdict(set)
        for r in day:
            r_tk[r["tk"]].add(r["ticket"])
            r_ent[r["ent"]].add(r["ticket"])
        nt = len({r["ticket"] for r in day})
        by_t: dict[str, list[dict]] = defaultdict(list)
        for r in day:
            by_t[r["ticket"]].append(r)
        for t in sorted(by_t):
            ls = by_t[t]
            ereuse = [len(r_ent[r["ent"]]) for r in ls]
            mx = max(ereuse)
            top = [r["ent"] for r, e in zip(ls, ereuse) if e == mx][-1]   # jq max_by keeps the last
            pairs = _entity_pairs(ls)
            any_pv_null = any(r.get("pv") is None for r in ls)
            any_pm_null = any(r.get("pm") is None for r in ls)
            shift = wf.get(sl, {})
            row = OrderedDict()
            row["schema"] = SCHEMA_WAVE
            row["slate"] = sl
            row["ticket"] = t
            row["tag"] = ls[0].get("tag")
            row["n_legs"] = len(ls)
            row["n_tickets_slate"] = nt
            row["n_r96"] = sum(1 for r in ls if r["cls"] == "PROT_FLOOR_YES" and (r.get("pm") is None or r["pm"] < R96_FLOOR))
            row["n_r96_mid"] = sum(1 for r in ls if r["cls"] == "PROT_FLOOR_YES" and (r.get("pv") is None or r["pv"] < R96_FLOOR))
            row["max_reuse"] = max(len(r_tk[r["tk"]]) for r in ls)
            row["max_reuse_ent"] = mx
            row["top_ent"] = top
            row.update(pairs)
            row["n_pm_cut"] = sum(1 for r in ls if r.get("pv") is not None and r.get("pm") is not None and r["pm"] < r["pv"] - PM_EPS)
            row["p_ticket_mid"] = None if any_pv_null else _prod(r["pv"] for r in ls)
            row["p_ticket_pm"] = None if any_pm_null else _prod(r["pm"] for r in ls)
            row["p_ticket_hc"] = None if any_pm_null else _prod(clip(r["pm"] - max(jq_alt(shift.get(r["cls"]), 0), 0)) for r in ls)
            row["y_ticket"] = 1 if all(r.get("y") == 1 for r in ls) else 0
            row["misses"] = sum(1 for r in ls if r.get("y") == 0)
            row["p_ticket_pair_diag"] = None if row["p_ticket_hc"] is None else (
                row["p_ticket_hc"] * KAPPA_YY ** row["n_yy_pairs"] * KAPPA_OPP ** row["n_opp_pairs"])
            row["r96"] = row["n_r96"] > 0
            row["w1e"] = nt > 2 and mx >= max(3, math.ceil(nt / 2))
            row["topp"] = row["n_opp_pairs"] > 0
            row["decision"] = "REBUILD_R96" if row["r96"] else "DIVERSIFY_W1E" if row["w1e"] else "OK"
            notes = []
            if row["topp"]:
                notes.append("TOPP_opposite_side_same_player")
            if row["n_band"] > 0:
                notes.append("BAND_same_stat_yes_and_no")
            if row["n_yy_pairs"] > 0:
                notes.append("STACK_PRICED_check_rfq")
            if row["n_nested"] > 0:
                notes.append("NESTED_same_stat_rungs")
            if row["n_pm_cut"] > 0:
                notes.append("L4_price_memory_cut")
            row["notes"] = notes
            rows.append(dict(row))
    return rows


# ----------------------------------------------------------------------------- live leg checks v2
def _stricter(cur: str, new: str) -> str:
    return new if DECISION_RANK[new] > DECISION_RANK[cur] else cur


def live_leg_checks_v2(row: dict, ctx: dict) -> dict:
    """row: v3.1 leg row (ticker, cls, sport, team, mid, p_leg, decision, minutes_to_start_corrected).
    ctx: {injury_feed_age_min: {team: float}, teammate_news_first_seen_min: float|None,
          first_wave_mid: float|None, steam: {age_min, move_60},
          ticket_legs: [rows already on the same ticket] (optional, for STACK/TOPP notes)}.
    Precedence BLOCK > REPLACE > REQUOTE > PASS; the decision can only get stricter."""
    out = dict(row)
    blocks, holds, notes = [], [], []
    sport = (row.get("sport") or "").lower()
    cls = row.get("cls") or ""
    mid = row.get("mid")

    # L1 injury feed freshness
    if cls in YES_PROP and sport in FEED_MAX_AGE_MIN:
        age = (ctx.get("injury_feed_age_min") or {}).get(row.get("team"))
        if age is None:
            holds.append("L1_injury_feed_missing")
        elif age > FEED_MAX_AGE_MIN[sport]:
            holds.append("L1_injury_feed_stale")

    # L2 news in flight
    seen = ctx.get("teammate_news_first_seen_min")
    if cls == "PROT_FLOOR_YES" and seen is not None and seen < NEWS_HOLD_MIN:
        holds.append("L2_news_in_flight_hold")

    # L3 first 20 live minutes: minutes_live = -minutes_to_start_corrected, block 0 <= live < 20
    mts = row.get("minutes_to_start_corrected")
    minutes_live = None if mts is None else -mts
    if minutes_live is not None and 0 <= minutes_live < LIVE_BLOCK_MIN and cls in ("PROT_FLOOR_YES", "ALT_SPREAD_NO"):
        blocks.append("L3_first20_live_block")
    if minutes_live is not None and minutes_live >= 0 and cls == "PROT_FLOOR_YES" and mid is not None and mid >= R96_FLOOR:
        notes.append("L3_inplay_prot96_shadow_only")

    # L4 price memory
    p_leg = row.get("p_leg") if row.get("p_leg") is not None else mid
    fw = ctx.get("first_wave_mid")
    p_leg_pm = p_leg
    if p_leg is not None and fw is not None and fw < p_leg - PM_EPS:
        notes.append("L4_price_memory_cut")
        p_leg_pm = fw

    # L5 steam evidence
    st = ctx.get("steam") or {}
    if cls in TRACKER_BLIND and st.get("age_min") is None:
        notes.append("L5_steam_unobserved_class")
    elif st.get("age_min") is not None and st["age_min"] > STEAM_MAX_AGE_MIN:
        notes.append("L5_steam_stale")
    elif st.get("move_60") is not None and st["move_60"] <= STEAM_AGAINST:
        notes.append("L5_steamed_against_use_current_mid")

    # same-player notes (W3 retired as an action)
    tl = ctx.get("ticket_legs") or []
    if cls in YES_PROP or cls == "PROP_CEILING_NO":
        me_ent, me_fam, me_side = entity(row), family(row.get("ticker") or row.get("tk")), side(cls)
        for o in tl:
            ocls = o.get("cls") or ""
            if not (ocls in YES_PROP or ocls == "PROP_CEILING_NO"):
                continue
            if entity(o) != me_ent:
                continue
            ofam, oside = family(o.get("ticker") or o.get("tk")), side(ocls)
            if oside == me_side == "Y" and ofam != me_fam and "STACK_PRICED_check_rfq" not in notes:
                notes.append("STACK_PRICED_check_rfq")
            if oside != me_side and "TOPP_opposite_side_same_player" not in notes:
                notes.append("TOPP_opposite_side_same_player")

    decision = row.get("decision") or "PASS"
    if blocks:
        decision = _stricter(decision, "BLOCK")
    if holds:
        decision = _stricter(decision, "REQUOTE")
    if cls == "PROT_FLOOR_YES" and p_leg_pm is not None and p_leg_pm < R96_FLOOR and decision != "BLOCK":
        if decision != "REPLACE":
            notes.append("R96_after_price_memory")
        decision = _stricter(decision, "REPLACE")
    out.update({
        "decision": decision,
        "p_leg": p_leg_pm,
        "live807": {"schema": SCHEMA_LEG, "minutes_live": minutes_live, "first_wave_mid": fw,
                    "p_leg_pm": p_leg_pm, "blocks": blocks, "holds": holds, "notes": notes},
    })
    return out


# ----------------------------------------------------------------------------- pair coupling
def _stat_name(fam: str) -> str:
    return re.sub(r"^KX(NBA|NFL|NHL)", "", fam)


def pair_coupling(player_games: list[dict]) -> dict[str, Any]:
    """Pairs of distinct families within a graded player-game (rows like pg807.jsonl).
    Mirrors the CLA-807 pair pass (all: pairs 828, O 52, Ewf 19.8, z_wf 2.81)."""
    legs = [dict(l, d=pg["d"]) for pg in player_games for l in pg["legs"]]
    dates = sorted({pg["d"] for pg in player_games})
    wf: dict[str, dict[str, float]] = {}
    for dd in dates:
        acc: dict[str, list[float]] = defaultdict(list)
        for l in legs:
            if l["d"] < dd:
                acc[l["cls"]].append(l["pv"] - l["y"])
        wf[dd] = {c: sum(v) / (len(v) + WF_SHRINK) for c, v in acc.items()}
    cg = sum(l["pv"] - l["y"] for l in legs) / len(legs)
    pairs = []
    for pg in player_games:
        u = pg["fams"]
        if len(u) < 2:
            continue
        sh = wf[pg["d"]]
        for i in range(len(u)):
            for j in range(i + 1, len(u)):
                a, b = u[i], u[j]
                pairs.append({
                    "game": pg["game"], "d": pg["d"], "sport": pg["sport"],
                    "pt": "+".join(sorted([_stat_name(a["fam"]), _stat_name(b["fam"])])),
                    "both_prot": a["cls"] == "PROT_FLOOR_YES" and b["cls"] == "PROT_FLOOR_YES",
                    "o": 1 if a["y"] == 0 and b["y"] == 0 else 0,
                    "hh": 1 if a["y"] == 1 and b["y"] == 1 else 0,
                    "e_wf": (1 - clip(a["pv"] - sh.get(a["cls"], 0))) * (1 - clip(b["pv"] - sh.get(b["cls"], 0))),
                    "h_wf": clip(a["pv"] - sh.get(a["cls"], 0)) * clip(b["pv"] - sh.get(b["cls"], 0)),
                    "e_g": (1 - clip(a["pv"] - cg)) * (1 - clip(b["pv"] - cg)),
                    "e_p": (1 - a["pv"]) * (1 - b["pv"]),
                })

    def agg(rs: list[dict]) -> dict[str, Any]:
        if not rs:
            return {"pairs": 0}
        g: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
        for r in rs:
            g[r["game"]][0] += r["o"]
            g[r["game"]][1] += r["e_wf"]
        O = sum(r["o"] for r in rs)
        E = sum(r["e_wf"] for r in rs)
        den = math.sqrt(sum((o - e) ** 2 for o, e in g.values()))
        return {"pairs": len(rs), "games": len(g), "O": O, "Ewf": E,
                "Eg": sum(r["e_g"] for r in rs), "Ep": sum(r["e_p"] for r in rs),
                "ratio_wf": O / E if E else None, "z_wf": (O - E) / den if den else None,
                "both_hit": sum(r["hh"] for r in rs), "both_hit_exp_wf": sum(r["h_wf"] for r in rs)}

    by_pt: dict[str, list[dict]] = defaultdict(list)
    for p in pairs:
        by_pt[p["pt"]].append(p)
    return {
        "all": agg(pairs),
        "early": agg([p for p in pairs if p["d"] < "2026-12-16"]),
        "late": agg([p for p in pairs if p["d"] >= "2026-12-16"]),
        "both_prot": agg([p for p in pairs if p["both_prot"]]),
        "mixed": agg([p for p in pairs if not p["both_prot"]]),
        "by_pt": {k: agg(v) for k, v in sorted(by_pt.items()) if len(v) > 14},
    }


def build_player_games(legs: list[dict]) -> list[dict]:
    """pg807 build: YES props, NCAAB excluded, graded, priced; contract-first per ticker by
    sort_by(T // 0); one row per player-game with safest rung per family (jq max_by: last max)."""
    rows = [dict(r, pv=pv_of(r)) for r in legs
            if r.get("cls") in YES_PROP and r.get("sport") != "ncaab" and r.get("y") is not None]
    rows = [r for r in rows if r["pv"] is not None]
    by_tk: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by_tk[r["tk"]].append(r)
    cf = []
    for tk in sorted(by_tk):
        g = by_tk[tk]
        f = sorted(g, key=lambda r: jq_alt(r.get("T"), 0))[0]
        p = tk.split("-")
        rung = None
        try:
            rung = float(p[3]) if len(p) > 3 else None
        except ValueError:
            rung = None
        cf.append(dict(f, nt=len({r["ticket"] for r in g}),
                       ent=p[1] + "|" + _strip_trailing_digits(p[2]), ser=p[0],
                       fam=re.sub(r"PROT$", "", p[0]), rung=rung))
    by_ent: dict[str, list[dict]] = defaultdict(list)
    for r in cf:
        by_ent[r["ent"]].append(r)
    out = []
    for e in sorted(by_ent):
        g = by_ent[e]
        fams_g: dict[str, list[dict]] = defaultdict(list)
        for r in g:
            fams_g[r["fam"]].append(r)
        fams = []
        for fam in sorted(fams_g):
            best = None
            for r in fams_g[fam]:
                if best is None or r["pv"] >= best["pv"]:
                    best = r
            fams.append({k: best[k] for k in ("fam", "ser", "cls", "pv", "y", "nt", "tk")})
        out.append({"ent": e, "game": g[0]["game"], "sport": g[0]["sport"], "d": g[0]["d"],
                    "legs": [{k: r[k] for k in ("tk", "ser", "fam", "cls", "pv", "y", "nt", "rung")} for r in g],
                    "fams": fams})
    return out


if __name__ == "__main__":
    import json
    import sys
    if len(sys.argv) == 2:
        with open(sys.argv[1]) as fh:
            legs = [json.loads(l) for l in fh if l.strip()]
        for r in wave_audit_v3(legs):
            print(json.dumps(r, separators=(",", ":")))
