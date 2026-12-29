"""CLA-293 repo-selection audit: stdlib-only Python port of the jq stages s1-s7.

Research and shadow only. Nothing here places orders, sends or accepts RFQs,
loads credentials, opens a database or touches the network. Every output row
carries ``shadow_only``/``selection_effect: none`` where it is a leg row.

STATUS: written by desk-check against the saved ``.jq`` programs in this
folder. Python was refused in the session that wrote it, so neither this file
nor ``test_cla293_repo_selection_audit.py`` has been executed. The fixture
expected outputs under ``tests/`` are real jq outputs.

jq semantics mirrored (see README.md):
  * ``round`` is C ``round``: half away from zero.
  * ``group_by``/``unique_by``/``sort`` are stable sorts by key; ``add`` is a
    left fold starting from the first element (``add`` of [] is null).
  * ``max_by`` returns the LAST maximal element on ties; ``min_by`` the first.
  * ``unique_by(.leg)`` keeps the first element of each key and returns the
    keys in sorted order.
  * ``x[0:k] | last`` of an empty slice is null; any string compares greater
    than null, so ``.d <= null`` is false and ``.d > null`` is true.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from typing import Any, Dict, Iterable, List, Optional

LIVE_SPORTS = ["nba", "nfl", "nhl", "ncaaf", "mlb"]
RULES = ("R1_POS_RECORD", "R2_MODEL_MID_AGREE", "R3_NEG_RECORD")
TWO32 = 4294967296


# ---------------------------------------------------------------- helpers
def jround(x: float) -> float:
    """C round(): half away from zero (jq ``round``)."""
    ax = abs(x)
    r = math.floor(ax)
    if ax - r >= 0.5:
        r += 1
    return float(math.copysign(r, x)) if x != 0 else 0.0


def r2(x: float) -> float:
    return jround(x * 100) / 100


def r3(x: float) -> float:
    return jround(x * 1000) / 1000


def r4(x: float) -> float:
    return jround(x * 10000) / 10000


def r5(x: float) -> float:
    return jround(x * 100000) / 100000


def jadd(xs: Iterable[Any]) -> Any:
    """jq ``add``: left fold from the first element; null for an empty list."""
    out = None
    for x in xs:
        out = x if out is None else out + x
    return out


def group_by(rows: List[dict], key) -> List[List[dict]]:
    """Stable sort by key, then split into runs of equal key (jq group_by)."""
    srt = sorted(rows, key=key)
    out: List[List[dict]] = []
    last = object()
    for r in srt:
        k = key(r)
        if not out or k != last:
            out.append([r])
            last = k
        else:
            out[-1].append(r)
    return out


def band(a: float) -> str:
    if a < 0.925:
        return "90.0-92.4"
    if a < 0.95:
        return "92.5-94.9"
    if a < 0.975:
        return "95.0-97.4"
    return "97.5+"


def lcg_next(x: int) -> int:
    return (1664525 * x + 1013904223) % TWO32


def cl(rows: List[dict], p: str) -> dict:
    """Date-clustered (CR1) gap summary, exactly as the jq ``cl``."""
    if len(rows) == 0:
        return {"n": 0}
    n = len(rows)
    v = [r["y"] - r[p] for r in rows]
    mu = jadd(v) / n
    s = []
    for g in group_by(rows, lambda r: r["d"]):
        s.append(jadd([r["y"] - r[p] for r in g]) - (mu * len(g)))
    k = len(s)
    se = None
    if k > 1:
        ss = jadd([x * x for x in s])
        se = r2((100 * (math.sqrt(ss) / n)) * math.sqrt(k / (k - 1)))
    return {
        "n": n,
        "hit": r2(100 * jadd([r["y"] for r in rows]) / n),
        "price": r2(100 * jadd([r[p] for r in rows]) / n),
        "gap_pp": r2(100 * mu),
        "se_pp": se,
        "dates": k,
    }


def brier(rows: List[dict]) -> Optional[float]:
    if len(rows) == 0:
        return None
    return r5(jadd([(r["m"] - r["y"]) * (r["m"] - r["y"]) for r in rows]) / len(rows))


def _st(cum: dict, b: str) -> dict:
    return cum.get(b) or {"sy": 0, "n": 0, "sa": 0}


def _gp(s: dict) -> Optional[float]:
    return ((s["sy"] - s["sa"]) / s["n"]) if s["n"] > 0 else None


def _upd(cum: dict, b: str, y, a) -> None:
    s = dict(_st(cum, b))
    s["sy"] = s["sy"] + y
    s["n"] = s["n"] + 1
    s["sa"] = s["sa"] + a
    cum[b] = s


def _gt(x, t) -> bool:
    return x is not None and x > t


# ---------------------------------------------------------------- s1
def s1_wf_legs(rows: List[dict]) -> List[dict]:
    """Walk-forward bin record per tracked leg (s1_wf_legs.jq)."""
    kept = [r for r in rows if r.get("a") is not None and r.get("m") is not None
            and (r["a"] - r["m"]) <= 0.0251]
    dates = sorted(set(r["d"] for r in kept))
    first7 = dates[0:7]
    trl = first7[-1] if first7 else None
    hi = []
    for r in kept:
        if r["a"] >= 0.90:
            x = dict(r)
            x["bin"] = r["sp"] + "|" + r["fam"] + "|" + r["sd"] + "|" + band(r["a"])
            hi.append(x)
    cum: Dict[str, dict] = {}
    out: List[dict] = []
    for g in group_by(hi, lambda r: r["d"]):
        c2 = dict(cum)
        for r in g:
            _upd(c2, r["bin"], r["y"], r["a"])
        for r in g:
            s = _st(cum, r["bin"])
            s2 = _st(c2, r["bin"])
            o = {
                "d": r.get("d"), "sp": r.get("sp"), "fam": r.get("fam"), "sd": r.get("sd"),
                "a": r.get("a"), "m": r.get("m"), "c": r.get("c"), "y": r.get("y"),
                "g": r.get("g"), "bin": r["bin"],
                "train": (trl is not None and r["d"] <= trl),
                "rec_n": s["n"], "rec_gap": _gp(s), "lk_n": s2["n"], "lk_gap": _gp(s2),
            }
            o["r1"] = o["rec_n"] >= 50 and _gt(o["rec_gap"], 0.01)
            o["r3"] = o["rec_n"] >= 50 and o["rec_gap"] is not None and o["rec_gap"] < -0.01
            o["r2"] = o["c"] is not None and o["c"] >= 0.90 and o["m"] >= 0.90
            o["r1_leak"] = o["lk_n"] >= 50 and _gt(o["lk_gap"], 0.01)
            out.append(o)
        cum = c2
    return out


# ---------------------------------------------------------------- s2
def s2_audit_tracked(s1_rows: List[dict]) -> dict:
    T = [r for r in s1_rows if not r["train"]]
    hb = []
    for g in group_by(T, lambda r: r["bin"]):
        if len(g) >= 50 and (jadd([r["y"] - r["a"] for r in g]) / len(g)) > 0.01:
            hb.append(g[0]["bin"])
    td = sorted(set(r["d"] for r in T))
    half = td[0:len(td) // 2]
    h1 = half[-1] if half else None

    def le_h1(d):
        return h1 is not None and d <= h1

    def gt_h1(d):
        return h1 is None or d > h1

    sel = lambda f: [r for r in T if f(r)]
    return {
        "all_ask": cl(T, "a"),
        "all_mid": cl(T, "m"),
        "R1_hindsight_ask": cl(sel(lambda r: r["bin"] in hb), "a"),
        "R1_hind_bins": len(hb),
        "R1_wf_sel_ask": cl(sel(lambda r: r["r1"]), "a"),
        "R1_wf_rest_ask": cl(sel(lambda r: not r["r1"]), "a"),
        "R1_wf_sel_mid": cl(sel(lambda r: r["r1"]), "m"),
        "R1_wf_rest_mid": cl(sel(lambda r: not r["r1"]), "m"),
        "R1_leak_sel_ask": cl(sel(lambda r: r["r1_leak"]), "a"),
        "R1_wf_sel_h1_ask": cl(sel(lambda r: r["r1"] and le_h1(r["d"])), "a"),
        "R1_wf_sel_h2_ask": cl(sel(lambda r: r["r1"] and gt_h1(r["d"])), "a"),
        "R3_wf_sel_ask": cl(sel(lambda r: r["r3"]), "a"),
        "R3_wf_rest_ask": cl(sel(lambda r: not r["r3"]), "a"),
        "R3_wf_sel_mid": cl(sel(lambda r: r["r3"]), "m"),
        "R3_wf_rest_mid": cl(sel(lambda r: not r["r3"]), "m"),
        "R2_sel_mid": cl(sel(lambda r: r["r2"]), "m"),
        "R2_rest_mid": cl(sel(lambda r: not r["r2"]), "m"),
        "R2_sel_brier_mid": brier(sel(lambda r: r["r2"])),
        "all_brier_mid": brier(T),
        "h1_last": h1,
    }


# ---------------------------------------------------------------- s3
def s3_null_sim(s1_rows: List[dict], draws: int = 400, seed: int = 203,
                observed: float = 0.0221, raw: bool = False) -> dict:
    """Calibrated-null simulation (s3_null_sim.jq). Outcomes drawn from the mid."""
    T = [r for r in s1_rows if not r["train"]]
    B = [{"n": len(g), "sa": jadd([r["a"] for r in g]), "ms": [r["m"] for r in g]}
         for g in group_by(T, lambda r: r["bin"])]
    N = jadd([b["n"] for b in B])
    tg = (jadd([jadd(b["ms"]) for b in B]) - jadd([b["sa"] for b in B])) / N
    st = seed
    gaps: List[float] = []
    ns: List[int] = []
    for _ in range(draws):
        ssel = 0
        nsel = 0
        for b in B:
            y = 0
            for m in b["ms"]:
                st = lcg_next(st)
                if (st / TWO32) < m:
                    y += 1
            if b["n"] >= 50 and ((y - b["sa"]) / b["n"]) > 0.01:
                ssel += (y - b["sa"])
                nsel += b["n"]
        gaps.append(ssel / nsel if nsel > 0 else 0)
        ns.append(nsel)
    idx = draws * 95 // 100
    out = {
        "draws": draws, "seed": seed, "rng": "LCG 1664525/1013904223 mod 2^32",
        "true_gap_mid_minus_ask_pp": r2(100 * tg),
        "mean_selected_gap_pp": r2(100 * (jadd(gaps) / len(gaps))),
        "p95_selected_gap_pp": r2(100 * sorted(gaps)[idx]),
        "mean_selected_legs": jround(jadd(ns) / len(ns)),
        "share_draws_ge_observed_2p21": len([g for g in gaps if g >= observed]) / draws,
    }
    if raw:
        out["gaps_raw"] = gaps
        out["final_state"] = st
    return out


# ---------------------------------------------------------------- s4
def _wf_placed(rows: List[dict], min_n: int = 30) -> List[dict]:
    rows = [dict(r, bin=r["sp"] + "|" + r["cls"] + "|" + band(r["a"])) for r in rows]
    cum: Dict[str, dict] = {}
    out = []
    for g in group_by(rows, lambda r: r["d"]):
        for r in g:
            s = _st(cum, r["bin"])
            o = dict(r)
            o["rec_n"] = s["n"]
            o["r1"] = s["n"] >= min_n and ((s["sy"] - s["sa"]) / max(s["n"], 1)) > 0.01
            out.append(o)
        for r in g:
            _upd(cum, r["bin"], r["y"], r["a"])
    return out


def _diff(x: dict, z: dict) -> dict:
    """jq diff: errors (here: raises) when a side is empty or se is 0/null."""
    d = r2(x["gap_pp"] - z["gap_pp"])
    se = r2(math.sqrt((x["se_pp"] * x["se_pp"]) + (z["se_pp"] * z["se_pp"])))
    return {"diff_pp": d, "se_pp": se, "z": r2(d / se)}


def ticket_rows(tickets: List[dict]) -> List[dict]:
    return [{"d": t["slate"], "t": t["ticket_id"], "leg": l.get("leg"), "sp": l.get("sport"),
             "cls": l.get("cls"), "a": l.get("ask"), "y": l.get("y")}
            for t in tickets for l in t["legs"]]


def unique_legs(R: List[dict]) -> List[dict]:
    """Collapse ticket-leg rows to one row per slate and exact leg id (``nt`` = ticket rows)."""
    return [dict(g[0], nt=len(g)) for g in group_by(R, lambda r: r["d"] + r["leg"])]


def s4_dup_placed(tickets: List[dict], train_cutoff: str = "2026-11-05") -> dict:
    R = ticket_rows(tickets)
    U = unique_legs(R)
    # jq: null >= 0.90 is false, so a null ask drops out
    hi = lambda xs: [r for r in xs if r["a"] is not None and r["a"] >= 0.90 and r["a"] < 1]
    Rw = [r for r in _wf_placed(hi(R)) if r["d"] > train_cutoff]
    Uw = [r for r in _wf_placed(hi(U)) if r["d"] > train_cutoff]
    rs = cl([r for r in Rw if r["r1"]], "a")
    rr = cl([r for r in Rw if not r["r1"]], "a")
    us = cl([r for r in Uw if r["r1"]], "a")
    ur = cl([r for r in Uw if not r["r1"]], "a")
    Ut = [r for r in U if r["d"] > train_cutoff]
    return {
        "rows_all": len(R), "uniq_all": len(U),
        "rows_test_ge90": len(Rw), "uniq_test_ge90": len(Uw),
        "R1_rows_sel": rs, "R1_rows_rest": rr, "R1_rows_diff": _diff(rs, rr),
        "R1_uniq_sel": us, "R1_uniq_rest": ur, "R1_uniq_diff": _diff(us, ur),
        "PROT_YES_rows_ge90": cl([r for r in Rw if r["cls"] == "PROT_YES"], "a"),
        "PROT_YES_uniq_ge90": cl([r for r in Uw if r["cls"] == "PROT_YES"], "a"),
        "dup": {
            "test_slates": len(set(r["d"] for r in Ut)),
            "uniq_legs": len(Ut),
            "uniq_on_2plus": len([r for r in Ut if r["nt"] >= 2]),
            "missed_uniq": len([r for r in Ut if r["y"] == 0]),
            "missed_uniq_on_2plus": len([r for r in Ut if r["y"] == 0 and r["nt"] >= 2]),
            "miss_rows": jadd([r["nt"] for r in Ut if r["y"] == 0]),
            "miss_rows_from_dup": jadd([r["nt"] for r in Ut if r["y"] == 0 and r["nt"] >= 2]),
            "max_nt": max([r["nt"] for r in Ut]) if Ut else None,
        },
    }


# ---------------------------------------------------------------- s5
def s5_shadow_writer(state_rows: List[dict], candidates: List[dict],
                     asof: str = "2026-12-27", state_through: str = "2026-12-26") -> List[dict]:
    """Per-leg shadow rows (s5_shadow_writer.jq). State rows are s1 rows (have ``bin``)."""
    S: Dict[str, dict] = {}
    for r in state_rows:
        if r["d"] < asof:
            _upd(S, r["bin"], r["y"], r["a"])
    out = []
    for c in candidates:
        ask, mid, w = c.get("ask"), c.get("mid"), c.get("width_c")
        tight = (w is not None) and (w <= 5)
        b = (c["sport"] + "|" + c["market"] + "|" + c["side"] + "|" + band(ask)) \
            if (ask is not None and ask >= 0.90) else None
        s = _st(S, b) if b is not None else {"sy": 0, "n": 0, "sa": 0}
        gp = _gp(s)
        cal = c.get("cal_p")
        out.append({
            "schema": "cla293.repo_audit.leg.v1", "shadow_only": True, "selection_effect": "none",
            "asof_date": asof, "state_through": state_through,
            "leg_id": c.get("leg_id"), "ticker": c.get("ticker"), "side": c.get("side"),
            "sport": c.get("sport"), "family": c.get("market"), "player": c.get("player"),
            "game_id": c.get("game_id"), "class5": c.get("class5"), "is_prot": c.get("is_prot"),
            "ask": ask, "mid": mid, "width_c": w, "cal_p": cal,
            "tight_quote": tight,
            "p_leg": mid if tight else None,
            "p_leg_src": "mid_tight_quote" if tight else None,
            "bin": b,
            "bin_prior_n": s["n"],
            "bin_prior_hit": r4(s["sy"] / s["n"]) if s["n"] > 0 else None,
            "bin_prior_gap_ask_pp": r2(100 * gp) if gp is not None else None,
            "R1_POS_RECORD": s["n"] >= 50 and gp is not None and gp > 0.01,
            "R3_NEG_RECORD": s["n"] >= 50 and gp is not None and gp < -0.01,
            "R2_MODEL_MID_AGREE": cal is not None and mid is not None and cal >= 0.90 and mid >= 0.90,
            "rule_cert": {k: "FAIL" for k in RULES},
            "NEEDS_PROT_TWIN": c.get("class5") == "YES_PROP",
            "PROT_FLOOR_OK": (ask is not None and ask >= 0.96) if c.get("class5") == "PROT_YES" else None,
            "LIVE_EXCLUDED_SPORT": c.get("sport") not in LIVE_SPORTS,
        })
    return out


# ---------------------------------------------------------------- s6
def _last_max(keys: List[str], val) -> str:
    """jq max_by: the LAST element with the maximal value, keys already sorted."""
    best = None
    for k in keys:
        if best is None or val(k) >= val(best):
            best = k
    return best


def s6_wave_dup_replay(tickets: List[dict]) -> dict:
    waves = []
    for w in group_by(tickets, lambda t: t["slate"]):
        T = len(w)
        nt: Dict[str, int] = {}
        for t in w:
            for l in t["legs"]:
                nt[l["leg"]] = nt.get(l["leg"], 0) + 1
        first_y: Dict[str, Any] = {}
        for t in w:
            for l in t["legs"]:
                first_y.setdefault(l["leg"], l["y"])
        U = sorted(first_y)  # unique_by(.leg): sorted keys, first occurrence kept
        top = _last_max(U, lambda k: nt[k])
        top_missed = first_y[top] == 0
        miss = lambda t: any(l["y"] == 0 for l in t["legs"])
        waves.append({
            "s": w[0]["slate"], "T": T,
            "won": len([t for t in w if all(l["y"] == 1 for l in t["legs"])]),
            "top_n": nt[top], "top_share": r3(nt[top] / T), "top_missed": top_missed,
            "lost_with_top": nt[top] if top_missed else 0,
            "lost": len([t for t in w if miss(t)]),
            "lost_any_dup_miss": len([t for t in w if any(l["y"] == 0 and nt[l["leg"]] >= 2 for l in t["legs"])]),
            "lost_only_solo_miss": len([t for t in w if miss(t) and all(l["y"] == 1 or nt[l["leg"]] == 1 for l in t["legs"])]),
        })
    f4 = [x for x in waves if x["T"] >= 4 and x["top_share"] >= 0.5]
    return {
        "slates": len(waves),
        "tickets": jadd([x["T"] for x in waves]),
        "won": jadd([x["won"] for x in waves]),
        "lost": jadd([x["lost"] for x in waves]),
        "lost_any_dup_miss": jadd([x["lost_any_dup_miss"] for x in waves]),
        "lost_only_solo_miss": jadd([x["lost_only_solo_miss"] for x in waves]),
        "waves_ge4": len([x for x in waves if x["T"] >= 4]),
        "waves_ge4_top_share_ge_half": len(f4),
        "waves_ge4_top_share_ge_half_top_missed": len([x for x in f4 if x["top_missed"]]),
        "tickets_lost_with_top_when_share_ge_half": jadd([x["lost_with_top"] for x in f4]),
        "per_slate": [[x["s"], x["T"], x["won"], x["top_n"], x["top_missed"]] for x in waves],
    }


# ---------------------------------------------------------------- s7 (pre-bet wave audit)
_RUNG = re.compile(r"^(.+)-[0-9]+([.][0-9]+)?$")


def player_key(leg_id: str) -> Optional[str]:
    """Ticker part before ':', with the trailing ``-<number>`` rung removed.

    ``KXNBAPTS-26NOV10DALSAC-DALLDONCIC77-30:no`` -> ``KXNBAPTS-26NOV10DALSAC-DALLDONCIC77``.
    The key keeps the series prefix, so it groups rungs of one player within one
    stat family (points 20 and points 30), not across families. Returns None
    when the ticker does not end in a numeric rung (e.g. ``...-T180``).
    """
    tk = leg_id.split(":")[0]
    m = _RUNG.match(tk)
    return m.group(1) if m else None


def wave_dup_audit(tickets: List[dict], warn_min_tickets: int = 4,
                   warn_share: float = 0.50) -> List[dict]:
    """One ``cla293.wave_dup.v1`` row per wave (wave = slate), s7_wave_dup_audit.jq.

    Ticket shape: CLA-277 ticket_inputs_replay rows (ticket_id, slate, stake_usd,
    legs[{leg, y, ask, cls}]). Outcomes are not used, so it runs pre-bet.
    Tie on the top leg: jq ``max_by`` returns the LAST maximal leg in sorted
    leg-id order; this port does the same.
    """
    out = []
    for w in group_by(tickets, lambda t: t["slate"]):
        T = len(w)
        nt: Dict[str, int] = {}
        rows = 0
        for t in w:
            for l in t["legs"]:
                nt[l["leg"]] = nt.get(l["leg"], 0) + 1
                rows += 1
        U = sorted(nt)
        top = _last_max(U, lambda k: nt[k])
        pairs = set()
        for t in w:
            for l in t["legs"]:
                p = player_key(l["leg"])
                if p is not None:
                    pairs.add((p, t["ticket_id"]))
        per_p: Dict[str, int] = {}
        for p, _t in pairs:
            per_p[p] = per_p.get(p, 0) + 1
        stake = lambda t: t.get("stake_usd") or 0
        share = nt[top] / T
        out.append({
            "schema": "cla293.wave_dup.v1", "wave_id": w[0]["slate"], "slate": w[0]["slate"],
            "n_tickets": T,
            "stake_usd_total": r4(jadd([stake(t) for t in w])),
            "legs_unique": len(U), "legs_rows": rows,
            "top_leg_id": top, "top_leg_nt": nt[top],
            "top_leg_share": r4(share),
            "top_leg_stake_usd": r4(jadd([stake(t) for t in w if any(l["leg"] == top for l in t["legs"])])),
            "share_rows_on_shared_legs": r4(len([1 for t in w for l in t["legs"] if nt[l["leg"]] >= 2]) / rows),
            "max_same_player_nt": max(per_p.values()) if per_p else None,
            "p_wave_all_lose_given_top_miss": r4(share),
            "DUP_CONCENTRATION": T >= warn_min_tickets and share >= warn_share,
        })
    return out


# ---------------------------------------------------------------- certificate
def selection_audit(rule_id: str, unique_rows: List[dict], sel_key: str,
                    hindsight_gap_pp: Optional[float], null_p95_pp: Optional[float],
                    min_diff_pp: float = 1.5, min_z: float = 2.5, min_dates: int = 30,
                    min_unique: int = 1000) -> dict:
    """Rule certificate (schema cla293.rule_cert.v1).

    ``unique_rows``: one row per unique leg with ``d`` (date), ``y`` (0/1), ``m``
    (mid) and a boolean ``sel_key`` flag computed walk-forward. PASS only if all:
    selected-minus-rest gap vs mid >= +1.5 pp at z >= 2.5, >= 30 dates, >= 1000
    unique legs, positive in both date halves, hindsight gap above the null p95.
    Not a jq mirror: a zero or undefined SE yields z = None and a FAIL.
    """
    sel = [r for r in unique_rows if r[sel_key]]
    rest = [r for r in unique_rows if not r[sel_key]]
    cs, cr = cl(sel, "m"), cl(rest, "m")

    def safe_diff(a, b):
        if a.get("n", 0) == 0 or b.get("n", 0) == 0:
            return {"diff_pp": None, "se_pp": None, "z": None}
        d = r2(a["gap_pp"] - b["gap_pp"])
        if a["se_pp"] is None or b["se_pp"] is None:
            return {"diff_pp": d, "se_pp": None, "z": None}
        se = r2(math.sqrt(a["se_pp"] ** 2 + b["se_pp"] ** 2))
        return {"diff_pp": d, "se_pp": se, "z": (r2(d / se) if se > 0 else None)}

    dd = safe_diff(cs, cr)
    dates = sorted(set(r["d"] for r in unique_rows))
    h = dates[0:len(dates) // 2]
    h1 = h[-1] if h else None
    halves = []
    for part in ([r for r in unique_rows if h1 is not None and r["d"] <= h1],
                 [r for r in unique_rows if h1 is None or r["d"] > h1]):
        halves.append(safe_diff(cl([r for r in part if r[sel_key]], "m"),
                                cl([r for r in part if not r[sel_key]], "m"))["diff_pp"])
    checks = {
        "diff_ge_min": dd["diff_pp"] is not None and dd["diff_pp"] >= min_diff_pp,
        "z_ge_min": dd["z"] is not None and dd["z"] >= min_z,
        "dates_ge_min": len(dates) >= min_dates,
        "unique_ge_min": len(unique_rows) >= min_unique,
        "same_sign_halves": all(x is not None and x > 0 for x in halves),
        "hindsight_above_null_p95": (hindsight_gap_pp is not None and null_p95_pp is not None
                                     and hindsight_gap_pp > null_p95_pp),
    }
    return {
        "schema": "cla293.rule_cert.v1", "rule_id": rule_id,
        "n_unique": len(unique_rows), "n_dates": len(dates),
        "sel_vs_mid": cs, "rest_vs_mid": cr, "diff": dd, "half_diffs_pp": halves,
        "hindsight_gap_pp": hindsight_gap_pp, "null_p95_pp": null_p95_pp,
        "checks": checks,
        "verdict": "PASS" if all(checks.values()) else "FAIL",
        "failed": [k for k, v in checks.items() if not v],
    }


# ---------------------------------------------------------------- CLI
def _read_jsonl(path: str) -> List[dict]:
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]


def _dump(obj) -> None:
    if isinstance(obj, list):
        for r in obj:
            sys.stdout.write(json.dumps(r, separators=(",", ":")) + "\n")
    else:
        sys.stdout.write(json.dumps(obj, separators=(",", ":")) + "\n")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="CLA-293 repo-selection audit (shadow only)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("s1").add_argument("tracked")
    sub.add_parser("s2").add_argument("s1_rows")
    p3 = sub.add_parser("s3")
    p3.add_argument("s1_rows")
    p3.add_argument("--draws", type=int, default=400)
    p3.add_argument("--seed", type=int, default=203)
    p3.add_argument("--raw", action="store_true")
    p4 = sub.add_parser("s4")
    p4.add_argument("tickets")
    p4.add_argument("--train-cutoff", default="2026-11-05")
    p5 = sub.add_parser("s5")
    p5.add_argument("s1_rows")
    p5.add_argument("candidates")
    p5.add_argument("--asof", default="2026-12-27")
    sub.add_parser("s6").add_argument("tickets")
    p7 = sub.add_parser("s7")
    p7.add_argument("tickets")
    p7.add_argument("--warn-min-tickets", type=int, default=4)
    p7.add_argument("--warn-share", type=float, default=0.50)
    a = ap.parse_args(argv)
    if a.cmd == "s1":
        _dump(s1_wf_legs(_read_jsonl(a.tracked)))
    elif a.cmd == "s2":
        _dump(s2_audit_tracked(_read_jsonl(a.s1_rows)))
    elif a.cmd == "s3":
        _dump(s3_null_sim(_read_jsonl(a.s1_rows), draws=a.draws, seed=a.seed, raw=a.raw))
    elif a.cmd == "s4":
        _dump(s4_dup_placed(_read_jsonl(a.tickets), a.train_cutoff))
    elif a.cmd == "s5":
        _dump(s5_shadow_writer(_read_jsonl(a.s1_rows), _read_jsonl(a.candidates), asof=a.asof))
    elif a.cmd == "s6":
        _dump(s6_wave_dup_replay(_read_jsonl(a.tickets)))
    elif a.cmd == "s7":
        _dump(wave_dup_audit(_read_jsonl(a.tickets), a.warn_min_tickets, a.warn_share))
    return 0


if __name__ == "__main__":
    sys.exit(main())
