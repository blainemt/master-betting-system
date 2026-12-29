"""CLA-410 post-mortem prototype: opponent blitz rate and QB response (NFL-05).

NOT EXECUTED. python3 was refused in the research runner on 2026-12-27, so every number in the
report came from the jq programs in README.md. This module is a standard-library port of those
programs; test_cla410_postmortem.py holds the jq outputs as expected values, and its first run is
the parity check. Research only: nothing here places orders, sends RFQs, or touches a database.

Contents
- flag definitions (T1), unique-leg statistics with game-clustered SE (L1/L2)
- miss-category attribution (A1)
- rescue counterfactual (T2)
- cluster permutation test (P1), Park-Miller generator, multiplier 16807, seed 12345, 4,000 draws
- proposed rules R1-R6 (all shadow; PROMOTED is a constant False)
- shadow row builder, schema cla410.nfl05.postmortem.v1 (S1)

Usage (when Python is allowed):
    python3 cla410_postmortem.py shadow  --legs legs410.jsonl --tickets tk410.jsonl --qbx qbx.jsonl --out shadow.jsonl
    python3 cla410_postmortem.py summary --legs legs410.jsonl --tickets tk410.jsonl --qbx qbx.jsonl
"""
from __future__ import annotations

import argparse
import json
import math
from collections import OrderedDict, defaultdict
from typing import Dict, Iterable, List, Optional, Sequence

PROMOTED = False
SCHEMA = "cla410.nfl05.postmortem.v1"
HI_CUT = 0.6667          # bucket "hi" when rank >= 0.6667
LO_CUT = 0.3334          # bucket "lo" when rank < 0.3334
BAD_RESP = -0.342        # QB response tercile cut (CLA-221, 2023 only)
S1_RANK = 0.90           # S1 on the box twin
QB_BUST_RATIO = 0.60     # post-mortem label only
QB_CAP = 3               # R5
REUSE_SHARE = 0.40       # R3
TEAMGAME_SHARE = 0.50    # R4
PM_A = 16807
PM_M = 2147483647

YES_CLASSES = ("prot_floor_yes", "std_prop_yes")
SHORT_TO_LONG = OrderedDict([
    ("HIB", "HI_BLITZ"), ("HIBBAD", "HI_BLITZ_BAD_RESPONSE"), ("S1", "S1_RB_TOP_BLITZ"),
    ("HIP", "HI_PRESSURE"), ("INGAME", "IN_GAME"), ("PFFHI", "PFF_HI_BLITZ"),
    ("QBCAP3", "QB_CLUSTER_OVER_CAP3"),
])
LOG_ONLY_FLAGS = ("HI_BLITZ", "HI_BLITZ_BAD_RESPONSE", "HI_PRESSURE", "PFF_HI_BLITZ")  # R1


# ----------------------------------------------------------------- helpers
def jround(x: float, nd: int = 0) -> float:
    """jq-style rounding: half away from zero (Python round() is half-to-even)."""
    f = 10 ** nd
    v = abs(x) * f
    r = math.floor(v + 0.5)
    return math.copysign(r / f, x) if nd else math.copysign(r, x)


def r1(x: float) -> float:
    """The jq idiom  x*1000|round/10  (a share printed in points, one decimal)."""
    return jround(x * 1000) / 10


def bucket(rank: Optional[float]) -> Optional[str]:
    if rank is None:
        return None
    if rank < LO_CUT:
        return "lo"
    if rank < HI_CUT:
        return "mid"
    return "hi"


def read_jsonl(path: str) -> List[dict]:
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def is_yes_prop(leg: dict) -> bool:
    return leg.get("sd") == "yes" and leg.get("cls") in YES_CLASSES


def is_passing(leg: dict) -> bool:
    return leg.get("fam") in ("qb", "recv")


# ----------------------------------------------------------------- flags (T1)
def leg_flags(leg: dict) -> List[str]:
    """Short flag codes in the T1 order. `leg` is a legs410 row."""
    yp, pg = is_yes_prop(leg), is_passing(leg)
    bb, pb, pffb = leg.get("bb"), leg.get("pb"), leg.get("pffb")
    resp, br = leg.get("resp"), leg.get("br")
    out = []
    if yp and pg and bb == "hi":
        out.append("HIB")
    if yp and pg and bb == "hi" and resp is not None and resp <= BAD_RESP:
        out.append("HIBBAD")
    if yp and leg.get("fam") == "rush" and br is not None and br >= S1_RANK:
        out.append("S1")
    if yp and leg.get("fam") == "rush" and bb == "hi":
        out.append("S1T")
    if yp and leg.get("fam") in ("qb", "recv", "rush") and pffb == "hi":
        out.append("PFFHI")
    if yp and pg and pb == "hi":
        out.append("HIP")
    if yp and leg.get("fam") == "recv" and bb == "hi" and leg.get("cls") == "prot_floor_yes":
        out.append("HIBPROT")
    if leg.get("timing") == "in_game":
        out.append("INGAME")
    if leg.get("sd") == "no" and leg.get("cls") == "prop_no_ceiling" and bb == "lo":
        out.append("LOBNOC")
    return out


def qbcap_cut(ticket_legs: Sequence[dict], cap: int = QB_CAP, null_ask_as_zero: bool = True) -> set:
    """Keys (ticker|side) of YES passing legs beyond `cap` behind one offence on one ticket.

    T1 ranks by ask with a null ask treated as 0 (so unpriced legs are cut first);
    pass null_ask_as_zero=False to rank only priced legs (C1 priced variant)."""
    groups: Dict[str, List[dict]] = defaultdict(list)
    for l in ticket_legs:
        if l.get("sp") == "nfl" and l.get("sd") == "yes" and l.get("fam") in ("qb", "recv") \
                and l.get("cls") in YES_CLASSES:
            if not null_ask_as_zero and l.get("a") is None:
                continue
            groups[f"{l.get('g')}|{l.get('team')}"].append(l)
    cut = set()
    for _, legs in groups.items():
        ranked = sorted(legs, key=lambda l: -(l.get("a") or 0))  # stable, like jq sort_by
        for l in ranked[cap:]:
            cut.add(f"{l['t']}|{l['sd']}")
    return cut


# ----------------------------------------------------------------- unique-leg stats (L1/L2)
def unique_pregame_priced(legs: Iterable[dict]) -> List[dict]:
    """One row per ticker|side among pre-game priced graded legs; ask = mean over copies.
    Order follows sorted keys, as jq group_by does."""
    groups: Dict[str, List[dict]] = defaultdict(list)
    for l in legs:
        if l.get("timing") == "pre_game" and l.get("y") is not None and l.get("a") is not None:
            groups[f"{l['t']}|{l['sd']}"].append(l)
    out = []
    for k in sorted(groups):
        g = groups[k]
        row = dict(g[0])
        row["a"] = sum(x["a"] for x in g) / len(g)
        out.append(row)
    return out


def clustered_stats(rows: Sequence[dict]) -> dict:
    """hit, ask, gap (points) and SE clustered on game, as the jq `st` def."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    h = sum(r["y"] for r in rows)
    sa = sum(r["a"] for r in rows)
    gap = (h - sa) / n
    by_g: Dict[str, List[dict]] = defaultdict(list)
    for r in rows:
        by_g[str(r.get("g"))].append(r)
    resid = [sum(r["y"] - r["a"] for r in g) - len(g) * gap for g in by_g.values()]
    c = len(resid)
    se = None
    if c > 1:
        se = r1(math.sqrt(sum(x * x for x in resid) * c / (c - 1)) / n)
    return {"n": n, "g": c, "hit": r1(h / n), "ask": r1(sa / n), "gap": r1(gap), "se": se}


# ----------------------------------------------------------------- attribution (A1)
def miss_category(leg: dict, qb_ratio: Optional[float]) -> str:
    yp, pg = is_yes_prop(leg), is_passing(leg)
    if leg.get("timing") == "in_game":
        return "1_in_game"
    if leg.get("timing") == "unknown":
        return "2_unknown_time"
    if yp and pg and qb_ratio is not None and qb_ratio < QB_BUST_RATIO:
        return "3_pass_yes_qb_bust"
    if yp and pg and leg.get("bb") == "hi":
        return "4_pass_yes_hiblitz"
    if yp and pg:
        return "5_pass_yes_other"
    if yp and leg.get("fam") == "rush":
        return "6_rush_yes"
    if yp and leg.get("fam") == "td":
        return "7_td_yes"
    if leg.get("cls") == "prop_no_ceiling":
        return "8_no_ceiling"
    return "9_game_line"


def qb_ratio_lookup(qbx_rows: Iterable[dict]) -> Dict[str, Optional[float]]:
    return {r["k"]: r.get("ratio") for r in qbx_rows}


def attribution(legs: Iterable[dict], qbr: Dict[str, Optional[float]]) -> List[dict]:
    groups: Dict[str, List[dict]] = defaultdict(list)
    for l in legs:
        if l.get("y") is None:
            continue
        ratio = qbr.get(f"{l.get('g')}|{l.get('team')}") if l.get("g") and l.get("team") else None
        groups[miss_category(l, ratio)].append(l)
    out = []
    for cat in sorted(groups):
        g = groups[cat]
        priced = [x for x in g if x.get("a") is not None]
        mp = sum(1 for x in priced if x["y"] == 0)
        exp = jround(sum(1 - x["a"] for x in priced) * 10) / 10
        out.append({
            "cat": cat, "tlegs": len(g), "miss": sum(1 for x in g if x["y"] == 0),
            "priced": len(priced), "miss_priced": mp, "exp_miss_priced": exp,
            "excess": jround((mp - exp) * 10) / 10,
            "tickets_hit": len({x["tk"] for x in g if x["y"] == 0}),
        })
    return out


# ----------------------------------------------------------------- rescue counterfactual (T2)
def rescue(tickets: Iterable[dict], flag: str) -> dict:
    """A ticket is rescued when it has no ungraded leg and every miss carries `flag`."""
    n_t = n_f = n_m = n_h = lost_m = rescued = 0
    for t in tickets:
        legs = t["legs"]
        nm = sum(1 for l in legs if l.get("o") == "miss")
        nn = sum(1 for l in legs if l.get("o") is None)
        fl = [l for l in legs if flag in (l.get("f") or [])]
        if not fl:
            continue
        fm = sum(1 for l in fl if l.get("o") == "miss")
        n_t += 1
        n_f += len(fl)
        n_m += fm
        n_h += sum(1 for l in fl if l.get("o") == "hit")
        if t.get("res") == "no" and fm > 0:
            lost_m += 1
        if nn == 0 and nm > 0 and nm == fm:
            rescued += 1
    return {"flag": flag, "tickets_with_flag": n_t, "flagged_ticketlegs": n_f, "flagged_miss": n_m,
            "flagged_hit": n_h, "lost_tickets_where_flag_missed": lost_m, "rescued": rescued}


# ----------------------------------------------------------------- permutation test (P1)
def pass_clusters(legs: Iterable[dict]) -> List[dict]:
    """Team-game clusters of unique pre-game priced YES passing props, sorted by key (jq group_by)."""
    rows = [l for l in unique_pregame_priced(legs) if is_yes_prop(l) and is_passing(l)]
    groups: Dict[str, List[dict]] = defaultdict(list)
    for r in rows:
        groups[f"{r['g']}|{r['team']}"].append(r)
    out = []
    for k in sorted(groups):
        g = groups[k]
        f = g[0]
        out.append({
            "k": k, "mo": f["d"][0:7], "hib": f.get("bb") == "hi", "hip": f.get("pb") == "hi",
            "pff": f.get("pffb") == "hi",
            "bad": f.get("bb") == "hi" and (f.get("resp") or 0) <= BAD_RESP,
            "n": len(g), "ex": sum(1 for x in g if x["y"] == 0) - sum(1 - x["a"] for x in g),
        })
    return out


def permutation_test(clusters: Sequence[dict], flags=("hib", "hip", "pff", "bad"),
                     draws: int = 4000, seed: int = 12345) -> List[dict]:
    n = len(clusters)
    s = seed
    dist = {f: [] for f in flags}
    ks = {f: sum(1 for c in clusters if c[f]) for f in flags}
    for _ in range(draws):
        u = []
        for _ in range(n):
            s = (s * PM_A) % PM_M
            u.append(s)
        order = sorted(range(n), key=lambda i: u[i])
        for f in flags:
            dist[f].append(sum(clusters[i]["ex"] for i in order[:ks[f]]))
    out = []
    for f in flags:
        obs = sum(c["ex"] for c in clusters if c[f])
        out.append({
            "flag": f, "clusters": ks[f], "of": n, "obs_excess": jround(obs * 10) / 10,
            "perm_mean": jround(sum(dist[f]) / draws * 10) / 10,
            "p_one_sided": sum(1 for x in dist[f] if x >= obs) / draws,
        })
    return out


# ----------------------------------------------------------------- proposed rules R1-R6 (shadow)
def r1_blitz_weight(flags: Sequence[str]) -> float:
    """R1: blitz, pressure and QB-response flags are logged only; probability shift 0."""
    return 0.0


def r2_pregame_ok(placed_utc: float, kickoff_utc: float) -> bool:
    """R2: a leg bought at or after kickoff is excluded from a pre-game ticket."""
    return placed_utc < kickoff_utc


def r3_reuse_limit(n_tickets_in_wave: int) -> int:
    """R3: one leg on at most ceil(0.40 * wave_tickets) tickets.

    wave_tickets = ALL NFL tickets in the placement window, not only those carrying the leg."""
    return math.ceil(REUSE_SHARE * n_tickets_in_wave)


def r4_teamgame_limit(n_tickets_in_wave: int) -> int:
    """R4: one offence passing cluster on at most max(1, floor(0.50 * wave_tickets)) tickets.

    wave_tickets = ALL NFL tickets in the placement window, not only those carrying the cluster."""
    return max(1, math.floor(TEAMGAME_SHARE * n_tickets_in_wave))


def r5_ticket_ok(ticket_legs: Sequence[dict], cap: int = QB_CAP) -> bool:
    """R5: at most `cap` YES passing legs behind one QB on one ticket."""
    return not qbcap_cut(ticket_legs, cap=cap, null_ask_as_zero=True)


def r6_tiebreak(cand_a: dict, cand_b: dict) -> dict:
    """R6: S1 is a tie-break only. Probabilities that round to the same whole point tie;
    then prefer the candidate without S1. Otherwise the higher probability wins."""
    pa, pb = jround(cand_a["p"] * 100), jround(cand_b["p"] * 100)
    if pa != pb:
        return cand_a if pa > pb else cand_b
    fa = "S1" in (cand_a.get("flags") or []) or "S1_RB_TOP_BLITZ" in (cand_a.get("flags") or [])
    fb = "S1" in (cand_b.get("flags") or []) or "S1_RB_TOP_BLITZ" in (cand_b.get("flags") or [])
    if fa and not fb:
        return cand_b
    return cand_a


def wave_check(wave: Sequence[Sequence[dict]]) -> dict:
    """R3/R4 on a wave. `wave` must be ALL NFL tickets in the placement window (each a list of
    legs with t, sd, g, team, fam, cls), including tickets that carry neither the leg nor the
    cluster: both limits are computed from len(wave). Returns the legs and team-games over their
    limit; the builder must switch player (never tighten a rung on the same player) until both
    lists are empty."""
    n = len(wave)
    leg_count: Dict[str, int] = defaultdict(int)
    tg_count: Dict[str, int] = defaultdict(int)
    for ticket in wave:
        seen_l, seen_tg = set(), set()
        for l in ticket:
            seen_l.add(f"{l['t']}|{l['sd']}")
            if is_yes_prop(l) and is_passing(l):
                seen_tg.add(f"{l.get('g')}|{l.get('team')}")
        for k in seen_l:
            leg_count[k] += 1
        for k in seen_tg:
            tg_count[k] += 1
    lim_l, lim_tg = r3_reuse_limit(n), r4_teamgame_limit(n)
    return {
        "tickets": n, "leg_limit": lim_l, "teamgame_limit": lim_tg,
        "legs_over": sorted(k for k, v in leg_count.items() if v > lim_l),
        "teamgames_over": sorted(k for k, v in tg_count.items() if v > lim_tg),
    }


# ----------------------------------------------------------------- shadow rows (S1)
def build_shadow(legs: List[dict], tickets: List[dict], qbr: Dict[str, Optional[float]],
                 generated_at: str = "2026-12-28T05:45:00Z") -> List[dict]:
    fmap = {}
    for t in tickets:
        for l in t["legs"]:
            fmap[f"{t['tk']}|{l['t']}|{l['sd']}"] = l.get("f") or []
    pt: Dict[str, int] = defaultdict(int)
    tg: Dict[str, set] = defaultdict(set)
    ru: Dict[str, set] = defaultdict(set)
    for l in legs:
        ru[f"{l['t']}|{l['sd']}"].add(l["tk"])
        if is_yes_prop(l) and is_passing(l) and l.get("g") is not None:
            pt[f"{l['tk']}|{l['g']}|{l['team']}"] += 1
            tg[f"{l['g']}|{l['team']}"].add(l["tk"])
    out = []
    for l in legs:
        has_tg = l.get("g") is not None and l.get("team") is not None
        key_tg = f"{l['g']}|{l['team']}" if has_tg else None
        ratio = qbr.get(key_tg) if key_tg else None
        yp, pg = is_yes_prop(l), is_passing(l)
        short = fmap.get(f"{l['tk']}|{l['t']}|{l['sd']}", [])
        out.append({
            "schema_version": SCHEMA, "generated_at_utc": generated_at,
            "ticket": l["tk"], "leg_ticker": l["t"], "side": l["sd"], "leg_class": l["cls"],
            "stat_family": l["fam"], "game_id": l.get("g"), "team": l.get("team"), "opponent": l.get("opp"),
            "timing": l["timing"], "mins_before_kick": l.get("mbk"), "ask": l.get("a"), "outcome": l.get("o"),
            "features": {"def_blitz_rank_twin": l.get("br"), "def_pressure_rank_twin": l.get("pr"),
                         "qb_resp_ypd": l.get("resp"), "pff_nondl_rush_rank": l.get("pff_r"),
                         "pff_asof_ok": (l.get("d") or "") >= "2026-12-26"},
            "buckets": {"blitz": l.get("bb"), "pressure": l.get("pb"), "pff_blitz": l.get("pffb")},
            "flags": [SHORT_TO_LONG[f] for f in short if f in SHORT_TO_LONG],
            "cluster": {"team_game_key": key_tg,
                        "same_qb_yes_pass_legs_on_ticket": (pt[f"{l['tk']}|{l['g']}|{l['team']}"]
                                                            if (yp and pg and l.get("g") is not None) else 0),
                        "tickets_carrying_team_game_pass_legs": len(tg[key_tg]) if key_tg else 0},
            "reuse": {"tickets_carrying_this_leg": len(ru[f"{l['t']}|{l['sd']}"])},
            "postmortem": {"qb_yards_ratio": ratio,
                           "qb_bust": None if ratio is None else ratio < QB_BUST_RATIO,
                           "miss_category": miss_category(l, ratio)},
            "promoted": PROMOTED, "action": "NONE", "leg_adjust_pp": 0, "max_stake_change_usd": 0,
        })
    return out


def contract_check(rows: Sequence[dict]) -> dict:
    flags: Dict[str, int] = defaultdict(int)
    for r in rows:
        for f in r["flags"]:
            flags[f] += 1
    return {
        "rows": len(rows),
        "promoted_false": sum(1 for r in rows if r["promoted"] is False and r["action"] == "NONE"
                              and r["leg_adjust_pp"] == 0 and r["max_stake_change_usd"] == 0),
        "flags": dict(sorted(flags.items())),
    }


# ----------------------------------------------------------------- CLI
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["shadow", "summary"])
    ap.add_argument("--legs", required=True)
    ap.add_argument("--tickets", required=True)
    ap.add_argument("--qbx", required=True)
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    legs, tickets = read_jsonl(a.legs), read_jsonl(a.tickets)
    qbr = qb_ratio_lookup(read_jsonl(a.qbx))
    if a.cmd == "shadow":
        rows = build_shadow(legs, tickets, qbr)
        with open(a.out, "w") as fh:
            for r in rows:
                fh.write(json.dumps(r, separators=(",", ":")) + "\n")
        print(json.dumps(contract_check(rows)))
    else:
        print(json.dumps({"attribution": attribution(legs, qbr),
                          "rescue": [rescue(tickets, f) for f in ("HIB", "HIBBAD", "S1", "INGAME", "QBCAP3")],
                          "permutation": permutation_test(pass_clusters(legs))}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
