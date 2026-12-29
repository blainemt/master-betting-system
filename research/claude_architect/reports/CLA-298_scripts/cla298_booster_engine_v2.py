#!/usr/bin/env python3
"""CLA-298 prototype: booster engine v2 (follow-through on CLA-269, GB-145 section 4).

SHADOW / RESEARCH ONLY. Pure functions over quote dicts and JSONL extracts.
No network, no database, no orders, no RFQs. Nothing is written unless the caller
redirects stdout.

STATUS: NOT EXECUTED. In the CLA-298 session (2026-12-27, about 2:05 PM PT) the runner
refused `python3 -c "print(1)"`. Every number in the report came from the inline jq
stages saved beside this file (stage0_asof_select.jq, stage1_rescore_v2.jq,
stage2_build_v2.jq, stage4_audit_v2.jq, stage4b_exposure.jq). This file is a port of
those stages written by reading them; it and tests/test_cla298_booster_engine_v2.py
still need one run on a machine where Python is allowed. Until then the jq stages are
the reference implementation.

What v2 adds to CLA-269
  asof_select(rows)          stage 0: one quote per leg as of ONE slate build time
                             (first tip of the slate minus a lead, 30 and 180 minutes)
  rescore(panel_row, quote)  stage 1: CLA-269 leg scoring redone at the build-time quote;
                             adds live_leg_unmodeled (block) and stale_quote_120m (monitor)
                             schema cla298.booster_engine.leg.v2
  pool / assemble / build    stage 2: as CLA-269, plus an optional quote-age rule and a
                             dollar cap per unit that counts exposure already held;
                             a capped player is skipped, never swapped for a tighter rung
                             schema cla298.booster_engine.ticket.v2
  exposure_ledger(legs)      stage 4b: dollars and tickets riding on each unit per slate
                             schema cla298.booster_engine.exposure.v2 (rows carry exposure: 1)
  audit(rows)                stage 4: pre-bet audit that reads ledger legs or engine ticket
                             rows, uses the assembler budget tolerance, and hard-blocks a
                             ticket that holds a leg whose game has started
                             schema cla298.booster_engine.audit.v2

Holdout: rows dated 2026-12-27 are ungraded (y is null) and must stay so until the owner
opens the holdout. build() only uses ungraded configs on that date.

Usage
  python3 cla298_booster_engine_v2.py --selftest
"""
from __future__ import annotations

import calendar
import json
import math
import os
import sys
import time
from collections import defaultdict
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence

HERE = os.path.dirname(os.path.abspath(__file__))

# ---- constants (tolerances are the jq literals; keep them identical) ----
PROT_HAIRCUT = 0.06       # protected YES floor under 96c: ask minus 6c (CLA-269 section 7.6)
PROT_CORE_ASK = 0.9599
CORE_ASK_LO = 0.8999
CORE_ASK_HI = 0.9701
WATCH_ASK_HI = 0.9801
BAND_LO = 0.7999
MAX_WIDTH = 0.0501
MAKER_DROPOUT_ASK = 0.9899
STALE_MAX_MIN = 120       # quote older than this at build time: monitor stale_quote_120m
LEADS = (30, 180)         # minutes before the first tip of the slate
TOL = 0.000001            # budget tolerance shared by the assembler and the audit
MISS_BUDGET = 0.69
FORWARD_DATE = "2026-12-27"   # first ungraded slate; graded configs stop before it
CARRY_BLOCKS = ("non_core_sport", "yes_prop_needs_prot", "class_not_listed",
                "no_side_on_yes_only_event", "size_under_5")

_BASE = dict(T=8, L=16, C=1, minlegs=4, stake=5, unit_cap=None)
CONFIGS: Dict[str, dict] = {
    "A1": dict(_BASE, id="A1", rank="kappa", B=0.69, graded=True, max_age=None),
    "A1S": dict(_BASE, id="A1S", rank="kappa", B=0.69, graded=True, max_age=120),
    "A2S": dict(_BASE, id="A2S", rank="p", B=0.69, graded=True, max_age=120),
    "A5S": dict(_BASE, id="A5S", rank="kappa", B=0.357, graded=True, max_age=120),
    "LIVE2_K1": dict(_BASE, id="LIVE2_K1", rank="kappa", B=0.69, graded=False, max_age=120),
    "LIVE2_K5": dict(_BASE, id="LIVE2_K5", rank="kappa", B=0.357, graded=False, max_age=120),
    "AX10": dict(_BASE, id="AX10", rank="kappa", B=0.69, graded=True, max_age=120, unit_cap=10),
    "AX5": dict(_BASE, id="AX5", rank="kappa", B=0.69, graded=True, max_age=120, unit_cap=5),
    "U0": dict(_BASE, id="U0", rank="kappa", B=0.69, graded=False, max_age=120, T=2, minlegs=1),
    "U1": dict(_BASE, id="U1", rank="kappa", B=0.69, graded=False, max_age=120, T=2, minlegs=1, unit_cap=10),
    "U2": dict(_BASE, id="U2", rank="kappa", B=0.69, graded=False, max_age=120, T=2, minlegs=1, unit_cap=15),
}
MAIN_ORDER = ("A1", "A1S", "A2S", "A5S", "LIVE2_K1", "LIVE2_K5")   # order of the jq config list
EXPOSURE_ORDER = ("AX10", "AX5")
FIXTURE_ORDER = ("U0", "U1", "U2")


# ---- jq-compatible helpers (same conventions as CLA-269_scripts/cla269_booster_engine.py) ----
def jq_round(x: float) -> float:
    """jq round(): nearest integer, halves away from zero (C round)."""
    if x < 0:
        return -jq_round(-x)
    f = math.floor(x)
    return float(f + 1) if (x - f) >= 0.5 else float(f)


def r2(x: float) -> float:
    return jq_round(x * 100) / 100


def r3(x: float) -> float:
    return jq_round(x * 1000) / 1000


def r4(x: float) -> float:
    return jq_round(x * 10000) / 10000


def alt(v: Any, default: Any = None) -> Any:
    """jq `v // default`: only null and false count as missing, so 0 stays 0."""
    return default if (v is None or v is False) else v


def jq_add(xs: Sequence[Any]) -> Any:
    """jq add: null for an empty list, otherwise a left-to-right sum."""
    acc = None
    for x in xs:
        acc = x if acc is None else acc + x
    return acc


def _sk(k: Any) -> Any:
    """Sort key with the jq type order null < false < true < number < string, through tuples."""
    if isinstance(k, tuple):
        return tuple(_sk(x) for x in k)
    if k is None:
        return (0, 0)
    if k is False:
        return (1, 0)
    if k is True:
        return (2, 0)
    if isinstance(k, (int, float)):
        return (3, k)
    return (4, str(k))


def group_by(rows: Iterable[Any], key: Callable[[Any], Any]) -> List[List[Any]]:
    """jq group_by: groups sorted by key, members in input order."""
    g = defaultdict(list)
    for r in rows:
        g[key(r)].append(r)
    return [g[k] for k in sorted(g, key=_sk)]


def sort_by(rows: Iterable[Any], key: Callable[[Any], Any]) -> List[Any]:
    """jq sort_by: stable, keys compared element-wise."""
    return sorted(rows, key=lambda r: _sk(key(r)))


def max_by_last(rows: Sequence[Any], key: Callable[[Any], Any]) -> Any:
    """jq max_by: on a tie the LATER element wins (min_by keeps the first)."""
    best = rows[0]
    bk = _sk(key(best))
    for r in rows[1:]:
        k = _sk(key(r))
        if k >= bk:
            best, bk = r, k
    return best


def ep(stamp: str) -> int:
    """jq `(.[0:19] + "Z") | fromdateiso8601`: the PT wall clock read as if it were UTC."""
    return calendar.timegm(time.strptime(stamp[0:19], "%Y-%m-%dT%H:%M:%S"))


def iso19(epoch: float) -> str:
    """jq `todateiso8601 | .[0:19]`."""
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(epoch))


def fold_of(d: str) -> str:
    if d < "2026-12-11":
        return "F1"
    if d < "2026-12-19":
        return "F2"
    if d < "2026-12-26":
        return "F3"
    if d < "2026-12-27":
        return "F4"
    return "FWD"


def read_jsonl(path: str) -> List[dict]:
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


# ---- stage 0: one quote per leg as of one slate build time ----
def asof_select(rows: Iterable[dict], leads: Sequence[int] = LEADS) -> List[dict]:
    """rows: slim quote rows {l, tk, sd, a, b, t, tip, sp}, all logged before their own tip.

    The slate is the PT date of the tip. Build time = first tip of the slate minus `lead`
    minutes. Each leg keeps its last quote logged at or before the build time; a leg first
    quoted after it is absent. `tb` is a PT clock string without offset.
    """
    ext = []
    for r in rows:
        e = dict(r)
        e["d"] = r["tip"][0:10]
        e["te"] = ep(r["t"])
        e["tipe"] = ep(r["tip"])
        ext.append(e)
    out = []
    for day in group_by(ext, lambda r: r["d"]):
        ft = min(r["tipe"] for r in day)
        for lead in leads:
            tb = ft - lead * 60
            keep = [r for r in day if r["te"] <= tb]
            for g in group_by(keep, lambda r: r.get("l")):
                q = max_by_last(g, lambda r: r["te"])
                out.append({"asof": 1, "lead": lead, "tk": q.get("tk"), "sd": q.get("sd"), "d": q["d"],
                            "a": q.get("a"), "b": q.get("b"), "t": q.get("t"), "tip": q.get("tip"),
                            "tb": iso19(tb), "age_min": math.floor((tb - q["te"]) / 60),
                            "own_lead_min": math.floor((q["tipe"] - q["te"]) / 60), "sp": q.get("sp")})
    return out


# ---- stage 1: score a CLA-269 leg row at its build-time quote ----
def rescore(r: dict, q: dict, prot_haircut: float = PROT_HAIRCUT, stale_max: int = STALE_MAX_MIN) -> dict:
    """r: a cla269.booster_engine.leg.v1 row (keys, class, module, last-quote score).
    q: the stage-0 row for the same ticker and side."""
    a = q.get("a")
    b = q.get("b")
    m = r.get("mod")
    prot = (m == "M6_prot_floor")
    w = (a - b) if (a is not None and b is not None and b > 0) else None
    if a is None:
        p = None
    elif prot and a < PROT_CORE_ASK:
        p = max(a - prot_haircut, 0.01)
    elif w is not None:
        p = (a + b) / 2
    elif prot:
        p = a - 0.01
    else:
        p = None
    blk = [x for x in (r.get("block") or []) if x in CARRY_BLOCKS]
    if a is None:
        blk.append("no_ask")
    elif w is None and not prot:
        blk.append("no_two_sided_quote")
    elif w is not None and w > MAX_WIDTH:
        blk.append("wide_quote")
    if a is not None:
        if a < BAND_LO:
            blk.append("ask_below_80c")
        elif (not prot) and a > WATCH_ASK_HI:
            blk.append("ask_above_98c")
    if q["tip"][0:19] <= q["tb"]:
        blk.append("live_leg_unmodeled")
    if blk:
        tier = "out"
    elif prot:
        tier = "core" if a >= PROT_CORE_ASK else "filler"
    elif a > CORE_ASK_HI:
        tier = "watch"
    elif a >= CORE_ASK_LO:
        tier = "core"
    else:
        tier = "filler"
    mon = []
    if m in ("M2_no_ceiling", "M1_team_tail") and a is not None and a > CORE_ASK_HI and a <= WATCH_ASK_HI:
        mon.append("tail_98c_watch")
    if prot and a is not None and a < PROT_CORE_ASK:
        mon.append("prot_below_96")
    if a is not None and a >= MAKER_DROPOUT_ASK:
        mon.append("maker_dropout_99c")
    if q["age_min"] > stale_max:
        mon.append("stale_quote_120m")
    mon.append("size_not_checked")
    if a is None:
        p_rule = None
    elif prot and a < PROT_CORE_ASK:
        p_rule = "ask_minus_prot_haircut"
    elif w is not None:
        p_rule = "mid"
    elif prot:
        p_rule = "ask_minus_1c"
    else:
        p_rule = None
    kappa = None
    if p is not None and 0 < p < 1 and a < 1:
        kappa = r4(math.log(a) / math.log(p))
    ncaab = (r.get("sport") == "ncaab")
    return {"schema": "cla298.booster_engine.leg.v2", "lead": q.get("lead"), "d": r.get("d"), "tk": r.get("tk"),
            "sd": r.get("sd"), "sport": r.get("sport"), "series": r.get("series"), "cls": r.get("cls"), "mod": m,
            "game": r.get("game"), "ukey": r.get("ukey"), "ladder": r.get("ladder"), "pl": r.get("pl"),
            "th": r.get("th"), "a": a, "b": b, "w": (r4(w) if w is not None else None),
            "p_engine": (r4(p) if p is not None else None), "p_rule": p_rule, "kappa": kappa, "tier": tier,
            "kalshi_ok": (tier in ("core", "filler") and not ncaab), "block": blk,
            "kalshi_block": (["ncaab_on_kalshi"] if ncaab else []), "monitors": mon, "y": r.get("y"),
            "t": q.get("t"), "tip": q.get("tip"), "tb": q.get("tb"), "age_min": q.get("age_min"),
            "own_lead_min": q.get("own_lead_min"), "a_last": r.get("a"), "b_last": r.get("b"),
            "p_last": r.get("p_engine"), "tier_last": r.get("tier")}


def rescore_join(rows: Sequence[dict], leads: Sequence[int] = LEADS) -> List[dict]:
    """rows: stage-0 rows (they carry `asof`) and CLA-269 leg rows in one list, as in the jq slurp.
    Output order: leg rows in input order, lead 30 before lead 180. NCAAB rows are dropped."""
    m = {}
    for q in rows:
        if "asof" in q:
            m["%s|%s|%s" % (q["lead"], q["tk"], q["sd"])] = q
    out = []
    for r in rows:
        if "asof" in r or r.get("sport") == "ncaab":
            continue
        for lead in leads:
            q = m.get("%s|%s|%s" % (lead, r["tk"], r["sd"]))
            if q is not None:
                out.append(rescore(r, q))
    return out


# ---- stage 2: pool, assembly with held exposure, ticket rows ----
def _safest(g: Sequence[dict]) -> dict:
    return sort_by(g, lambda l: (0 - l["p_engine"], 0 - l["kappa"], l["tk"]))[0]


def pool(legs: Iterable[dict], cfg: dict) -> List[dict]:
    """Core-tier legs allowed on Kalshi; safest rung per ladder; one leg per unit; ranked.
    Because only the safest rung of a player is ever in the pool, a capped player can only
    be replaced by a different player."""
    keep = [l for l in legs
            if l.get("tier") == "core" and l.get("kalshi_ok")
            and ((not cfg["graded"]) or l.get("y") is not None)
            and (cfg.get("max_age") is None or alt(l.get("age_min"), 0) <= cfg["max_age"])]
    one = [_safest(g) for g in group_by(keep, lambda l: l.get("ladder"))]
    one = [_safest(g) for g in group_by(one, lambda l: l.get("ukey"))]
    if cfg["rank"] == "kappa":
        return sort_by(one, lambda l: (0 - l["kappa"], 0 - l["p_engine"], l["tk"]))
    return sort_by(one, lambda l: (0 - l["p_engine"], 0 - l["kappa"], l["tk"]))


def assemble(pool_legs: Sequence[dict], cfg: dict, held: Optional[Dict[str, float]] = None) -> dict:
    """Least-loaded assignment under a miss budget, one leg per game per ticket.
    held: dollars already riding on each unit for this slate. With unit_cap set, a leg may go
    to at most floor((unit_cap - held) / stake) tickets; at zero the unit is logged in `capped`
    and skipped."""
    held = held or {}
    T = cfg["T"]
    t = [{"legs": [], "q": 0, "games": {}} for _ in range(T)]
    capped = []
    for l in pool_legs:
        if cfg.get("unit_cap") is None:
            c = cfg["C"]
        else:
            room = math.floor((cfg["unit_cap"] - alt(held.get(l["ukey"]), 0)) / cfg["stake"] + 0.000001)
            c = min(cfg["C"], room)
        if c <= 0:
            capped.append(l["ukey"])
            continue
        ok = [i for i in range(T)
              if (not alt(t[i]["games"].get(l["game"]), False))
              and (t[i]["q"] + (1 - l["p_engine"])) <= (cfg["B"] + TOL)
              and len(t[i]["legs"]) < cfg["L"]]
        ok = sort_by(ok, lambda i: (t[i]["q"], i))
        for i in ok[0:c]:
            t[i]["legs"].append(l)
            t[i]["q"] += (1 - l["p_engine"])
            t[i]["games"][l["game"]] = True
    return {"t": t, "capped": capped}


_LEG_KEYS = ("tk", "sd", "mod", "sport", "cls", "game", "ukey", "ladder", "pl", "th", "a", "b")


def ticket_row(slot: dict, d: str, cfg: dict, i: int, lead: Any, tb: str, ncap: int) -> Optional[dict]:
    L = slot["legs"]
    n = len(L)
    if n < cfg["minlegs"]:
        return None
    pc = 1
    for l in L:
        pc = pc * l["p_engine"]
    s = jq_add([(1 - l["p_engine"]) / l["p_engine"] for l in L])
    mult = 1
    for l in L:
        mult = mult / l["a"]
    miss = jq_add([1 - l["y"] for l in L]) if all(l.get("y") is not None for l in L) else None
    legs = []
    for l in L:
        row = {k: l.get(k) for k in _LEG_KEYS}
        row.update({"p": l["p_engine"], "kappa": l.get("kappa"), "tier": l.get("tier"),
                    "age_min": l.get("age_min"), "tip": l.get("tip"), "y": l.get("y")})
        legs.append(row)
    return {"schema": "cla298.booster_engine.ticket.v2",
            "ticket_id": "%s-%s-L%s-%s" % (d, cfg["id"], lead, i),
            "cfg": cfg["id"], "lead": lead, "d": d, "tb": tb, "fold": fold_of(d), "n": n,
            "exp_miss": r4(slot["q"]), "p_clean": r4(pc), "p_le1": r4(pc * (1 + s)),
            "mult_posted": r4(mult), "mult_est": r4(math.exp(math.log(mult) * 0.97)),
            "stake": cfg["stake"], "payout_if_clean": jq_round(cfg["stake"] * mult * 100) / 100,
            "checks": {"protected_picks": True,
                       "prot_on_every_yes_prop": all(l.get("cls") != "STD_PROP_YES" for l in L),
                       "no_ncaab": all(l.get("sport") != "ncaab" for l in L),
                       "one_leg_per_game": len(set(l.get("game") for l in L)) == n,
                       "one_build_time": True,
                       "no_live_leg": all(l["tip"][0:19] > tb for l in L),
                       "copy_cap": cfg["C"], "miss_budget": cfg["B"],
                       "max_age_min": cfg.get("max_age"), "unit_cap_dollars": cfg.get("unit_cap")},
            "capped_units_skipped": ncap, "miss": miss,
            "clean": (None if miss is None else (1 if miss == 0 else 0)),
            "le1": (None if miss is None else (1 if miss <= 1 else 0)),
            "legs": legs}


def build(rows: Sequence[dict], cfgs: Sequence[dict]) -> List[dict]:
    """rows: v2 leg rows, optionally mixed with exposure rows ({exposure: 1, d, ukey, dollars}).
    One group per (lead, slate). Graded configs run on slates before FORWARD_DATE; ungraded
    configs run on FORWARD_DATE only."""
    H: Dict[str, Dict[str, float]] = defaultdict(dict)
    for e in rows:
        if "exposure" in e:
            H[e["d"]][e["ukey"]] = alt(H[e["d"]].get(e["ukey"]), 0) + e["dollars"]
    legs = [r for r in rows if "exposure" not in r]
    out = []
    for day in group_by(legs, lambda r: (r.get("lead"), r.get("d"))):
        d, lead, tb = day[0]["d"], day[0]["lead"], day[0]["tb"]
        for cfg in cfgs:
            if not ((cfg["graded"] and d < FORWARD_DATE) or ((not cfg["graded"]) and d == FORWARD_DATE)):
                continue
            st = assemble(pool(day, cfg), cfg, H.get(d, {}))
            for i, slot in enumerate(st["t"]):
                row = ticket_row(slot, d, cfg, i, lead, tb, len(st["capped"]))
                if row is not None:
                    out.append(row)
    return out


# ---- stage 4b: exposure ledger from the legs of placed tickets ----
def unit_key(r: dict) -> str:
    u = alt(r.get("unit"), r.get("game"))
    if u.endswith("|spread") or u.endswith("|moneyline"):
        return r["game"] + "|margin"
    return u


def exposure_ledger(rows: Iterable[dict]) -> List[dict]:
    """rows: CLA-269 stage-3 audit legs (ticket, unit, game, ld or d, stake, y).
    dollars = sum of the stakes of the tickets that hold the unit on that slate."""
    ext = []
    for r in rows:
        if r.get("sport") is None:
            continue
        e = dict(r)
        e["ukey"] = unit_key(r)
        e["sl"] = alt(r.get("ld"), r.get("d"))
        ext.append(e)
    per = []
    for g in group_by(ext, lambda r: (r.get("ticket"), r["sl"], r["ukey"])):
        per.append({"d": g[0]["sl"], "ticket": g[0].get("ticket"), "ukey": g[0]["ukey"], "sport": g[0]["sport"],
                    "stake": g[0].get("stake"), "graded": all(x.get("y") is not None for x in g),
                    "miss": (1 if any(x.get("y") == 0 for x in g) else 0)})
    out = []
    for g in group_by(per, lambda r: (r["d"], r["ukey"])):
        out.append({"exposure": 1, "d": g[0]["d"], "ukey": g[0]["ukey"], "sport": g[0]["sport"],
                    "dollars": r2(jq_add([x["stake"] for x in g])), "tickets": len(g),
                    "missed": (max(x["miss"] for x in g) if all(x["graded"] for x in g) else None)})
    return out


# ---- stage 4: pre-bet audit v2 ----
def audit_norm(row: dict) -> List[dict]:
    """An engine ticket row becomes one audit leg per leg; a ledger leg passes through."""
    if "legs" in row:
        out = []
        for l in row["legs"]:
            out.append({"ticket": row["ticket_id"], "d": row["d"], "tk": l.get("tk"), "sd": l.get("sd"),
                        "sport": l.get("sport"), "cls": l.get("cls"), "mod": l.get("mod"), "game": l.get("game"),
                        "ladder": l.get("ladder"), "a": l.get("a"), "p_engine": l.get("p"), "tier": l.get("tier"),
                        "block": [],
                        "prot_below_96": (l.get("mod") == "M6_prot_floor" and l.get("a") is not None
                                          and l["a"] < PROT_CORE_ASK),
                        "y": l.get("y"), "stake": row.get("stake"), "contracts": row.get("payout_if_clean"),
                        "tb": row.get("tb"), "tip": l.get("tip"), "age_min": l.get("age_min"),
                        "src": "engine", "cfg": "%s-L%s" % (row["cfg"], row["lead"])})
        return out
    e = dict(row)
    e["src"] = "ledger"
    e["cfg"] = "real"
    return [e]


def audit_ticket(L: Sequence[dict], miss_budget: float = MISS_BUDGET, tol: float = TOL) -> dict:
    n = len(L)
    has_yes = lambda l: "yes_prop_needs_prot" in (l.get("block") or [])
    npriced = len([l for l in L if l.get("p_engine") is not None])
    nyes = len([l for l in L if has_yes(l)])
    nnc = len([l for l in L if l.get("sport") == "ncaab"])
    nnon = len([l for l in L if l.get("sport") is None])
    nlive = len([l for l in L if l.get("tip") is not None and l.get("tb") is not None
                 and l["tip"][0:19] <= l["tb"]])
    nout = len([l for l in L if l.get("tier") == "out" and l.get("a") is not None
                and l.get("sport") is not None and not has_yes(l)])
    nwatch = len([l for l in L if l.get("tier") == "watch"])
    np96 = len([l for l in L if l.get("prot_below_96")])
    nstale = len([l for l in L if alt(l.get("age_min"), 0) > STALE_MAX_MIN])
    sg = n - len(set(l.get("game") for l in L))
    ld = len([g for g in group_by(L, lambda l: l.get("ladder")) if len(g) > 1])
    em = jq_add([1 - l["p_engine"] for l in L]) if npriced == n else None
    pc = None
    if npriced == n:
        pc = 1
        for l in L:
            pc = pc * l["p_engine"]
    hard = []
    if nyes > 0:
        hard.append("yes_prop_without_prot")
    if nnc > 0:
        hard.append("ncaab_on_kalshi")
    if nnon > 0:
        hard.append("non_core_sport")
    if nlive > 0:
        hard.append("live_leg_unmodeled")
    warn = []
    if npriced < n:
        warn.append("unpriced_legs")
    if em is not None and em > (miss_budget + tol):
        warn.append("miss_budget_exceeded")
    if nout > 0:
        warn.append("legs_outside_engine_tiers")
    if nwatch > 0:
        warn.append("tail_98c_legs")
    if sg > 0:
        warn.append("same_game_legs")
    if ld > 0:
        warn.append("two_rungs_one_ladder")
    if np96 > 0:
        warn.append("prot_floor_below_96c")
    if nstale > 0:
        warn.append("stale_quote_legs")
    miss = jq_add([1 - l["y"] for l in L]) if all(l.get("y") is not None for l in L) else None
    return {"schema": "cla298.booster_engine.audit.v2", "ticket": L[0].get("ticket"), "src": L[0].get("src"),
            "cfg": L[0].get("cfg"), "d": sorted((l.get("d") for l in L), key=_sk)[0], "n": n,
            "stake": L[0].get("stake"), "contracts": L[0].get("contracts"),
            "exp_miss": (r3(em) if em is not None else None), "exp_miss_raw": em,
            "p_clean": (jq_round(pc * 1000000) / 1000000 if pc is not None else None),
            "verdict": ("BLOCK" if hard else ("WARN" if warn else "PASS")), "hard": hard, "warn": warn,
            "counts": {"yes_std": nyes, "ncaab": nnc, "non_core": nnon, "live": nlive, "out": nout,
                       "watch": nwatch, "prot_lt96": np96, "same_game_extra": sg, "ladder_dups": ld,
                       "unpriced": n - npriced, "stale": nstale},
            "miss": miss, "clean": (None if miss is None else (1 if miss == 0 else 0)),
            "returned": (None if miss is None else (L[0].get("contracts") if miss == 0 else 0))}


def audit(rows: Iterable[dict]) -> List[dict]:
    """rows: ledger legs and engine ticket rows in any mix. One audit row per ticket."""
    flat = []
    for r in rows:
        flat.extend(audit_norm(r))
    return [audit_ticket(g) for g in group_by(flat, lambda l: l.get("ticket"))]


# ---- self-test (hand-checkable; mirrors tests/fixture_switch_player_*.jsonl) ----
def _fx_leg(tk: str, game: str, pl: str, stat: str, th: int, a: float, b: float) -> dict:
    p = (a + b) / 2
    return {"schema": "cla298.booster_engine.leg.v2", "lead": 30, "d": FORWARD_DATE, "tk": tk, "sd": "no",
            "sport": "nba", "cls": "PROP_CEILING_NO", "mod": "M2_no_ceiling", "game": game,
            "ukey": game + "|" + pl, "ladder": game + "|" + pl + "|" + stat + "|no", "pl": pl, "th": th,
            "a": a, "b": b, "w": 0.01, "p_engine": r4(p), "kappa": r4(math.log(a) / math.log(p)),
            "tier": "core", "kalshi_ok": True, "block": [], "y": None,
            "t": "2026-12-27T11:10:00-08:00", "tip": "2026-12-27T16:00:00-08:00",
            "tb": "2026-12-27T11:30:00", "age_min": 20}


def selftest() -> int:
    legs = [_fx_leg("KXNBAPTS-G1-AAA1-30", "G1", "AAA1", "PTS", 30, 0.95, 0.94),
            _fx_leg("KXNBAPTS-G1-AAA1-25", "G1", "AAA1", "PTS", 25, 0.91, 0.90),
            _fx_leg("KXNBAREB-G1-AAA1-12", "G1", "AAA1", "REB", 12, 0.93, 0.92),
            _fx_leg("KXNBAPTS-G2-BBB2-30", "G2", "BBB2", "PTS", 30, 0.94, 0.93),
            _fx_leg("KXNBAPTS-G3-CCC3-25", "G3", "CCC3", "PTS", 25, 0.93, 0.92),
            _fx_leg("KXNBAAST-G4-DDD4-10", "G4", "DDD4", "AST", 10, 0.92, 0.91),
            _fx_leg("KXNBAREB-G1-EEE5-12", "G1", "EEE5", "REB", 12, 0.92, 0.91)]
    held = [{"exposure": 1, "d": FORWARD_DATE, "ukey": "G1|AAA1", "dollars": 10}]
    rows = build(legs + held, [CONFIGS[k] for k in FIXTURE_ORDER])
    by = {r["ticket_id"]: [l["tk"] for l in r["legs"]] for r in rows}
    assert by["2026-12-27-U0-L30-0"] == ["KXNBAAST-G4-DDD4-10", "KXNBAPTS-G3-CCC3-25", "KXNBAPTS-G1-AAA1-30"], by
    assert by["2026-12-27-U1-L30-0"] == ["KXNBAAST-G4-DDD4-10", "KXNBAPTS-G3-CCC3-25"], by
    assert by["2026-12-27-U1-L30-1"] == ["KXNBAREB-G1-EEE5-12", "KXNBAPTS-G2-BBB2-30"], by
    assert not any("AAA1" in tk for k, v in by.items() if "-U1-" in k for tk in v)
    assert [r["capped_units_skipped"] for r in rows if r["cfg"] == "U1"] == [1, 1]
    assert by["2026-12-27-U2-L30-0"] == by["2026-12-27-U0-L30-0"]
    quotes = [{"l": "X:no", "tk": "X", "sd": "no", "a": 0.92, "b": 0.91, "t": "2026-12-16T12:30:00-08:00",
               "tip": "2026-12-16T16:00:00-08:00", "sp": "nba"},
              {"l": "X:no", "tk": "X", "sd": "no", "a": 0.93, "b": 0.92, "t": "2026-12-16T14:45:00-08:00",
               "tip": "2026-12-16T16:00:00-08:00", "sp": "nba"},
              {"l": "X:no", "tk": "X", "sd": "no", "a": 0.95, "b": 0.94, "t": "2026-12-16T15:45:00-08:00",
               "tip": "2026-12-16T16:00:00-08:00", "sp": "nba"}]
    aq = asof_select(quotes)
    assert [(q["lead"], q["a"], q["tb"], q["age_min"]) for q in aq] == \
        [(30, 0.93, "2026-12-16T15:30:00", 45), (180, 0.92, "2026-12-16T13:00:00", 30)], aq
    panel = {"d": "2026-12-16", "tk": "X", "sd": "no", "sport": "nba", "cls": "PROP_CEILING_NO",
             "mod": "M2_no_ceiling", "game": "G", "ukey": "G|P", "ladder": "G|P|PTS|no", "block": [],
             "a": 0.95, "b": 0.94, "p_engine": 0.945, "tier": "core", "y": 1}
    row = rescore(panel, aq[0])
    assert row["tier"] == "core" and row["p_engine"] == 0.925 and row["p_rule"] == "mid", row
    assert row["kappa"] == r4(math.log(0.93) / math.log(0.925)) and row["tier_last"] == "core", row
    tix = [{"ticket": "T", "d": "2026-12-26", "sport": "nba", "game": "G%d" % i, "ladder": "L%d" % i, "a": 0.94,
            "p_engine": 0.931, "tier": "core", "block": [], "y": 1} for i in range(10)]
    em = jq_add([1 - l["p_engine"] for l in tix])
    verdict = audit_ticket(tix)["verdict"]
    assert (em > 0.69 + TOL and verdict == "WARN") or (em <= 0.69 + TOL and verdict == "PASS"), (em, verdict)
    print("selftest ok")
    return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    print(__doc__)
