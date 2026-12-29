"""CLA-803 prototype: team-script factor model for parlay tickets, waves and Dabble 16-leg slips.

Shadow / research only. No I/O to trading APIs, never changes selection, never raises p_use.

Model (per game, core 6 sports only)
-----------------------------------
* Two team factors T_a, T_h ~ N(0, 1) with corr(T_a, T_h) = rho_ot.
* A player leg i on team t with direction s_i (+1 = over / YES floor, -1 = under / NO ceiling) has latent
  Z_i = lam * s_i * T_t + sqrt(1 - lam^2) * e_i and HITS iff Z_i > c_i, c_i = Phi^-1(1 - p_i).
  Hence the marginal hit probability is exactly p_i (the mid; the model never moves a leg's probability).
* Implied latent correlations: same team same direction (SS) +lam^2; same team opposite direction (SO)
  -lam^2; opposite teams lam^2 * rho_ot * s_i * s_j.
* Game-level legs (spread, total, moneyline) and legs whose team cannot be resolved are independent (v1).
* Different games are independent (CLA-087).

lam and rho_ot per sport are solved from the double-miss ratios r = P(both miss) / m^2 measured by the
calibration-free permutation tests (CLA-762 pass 2b and CLA-803 pass 3); see LAMBDA_TABLE.

Replaces pass 2b's pairwise product `ticket_p_coupled`, which overshoots when a ticket carries many
same-unit pairs (pass 2b p99 factor 2.34; flagged approx_reliable = false). Here P(ticket) is an exact
integral of the factor model (2-D quadrature per game), so it stays a probability for any ticket.
"""
import math
import random
from collections import defaultdict
from typing import Dict, List, Optional, Sequence, Tuple

SCHEMA_TICKET = "cla803.ticket_factor_audit.v1"
SCHEMA_WAVE = "cla803.wave_exposure_audit.v1"
SCHEMA_DABBLE = "cla803.dabble16_factor.v1"
CORE = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
PLAYER_FAMS = {"PROT_FLOOR_YES", "STD_PROP_YES", "PROP_CEILING_NO"}

# Shrunk factor loadings per sport (filled from p3_fit.json; values below are the pass-3 fit, see report §3).
# lam = team-script loading, rho_ot = correlation of the two team factors in one game.
# Shrink rule: lam_s = lam_fit * sqrt(G / (G + 20)), rho_s = rho_fit * G / (G + 20), G = games in the fit.
# NBA is 0: its walk-forward failed in both directions (tracker h1 fit rejected on h2 at the 0.7th pct;
# placed h1 fit rejected on h2 at the 98.7th pct), so no stable loading exists. Sensitivity value: 0.3.
LAMBDA_PROVENANCE = {
    "nba": "walk-forward failed (p3_fit.json); 0 by rule; sensitivity 0.3",
    "nhl": "tracker_nhl_all lam 0.6 rho -0.25 G 109 (p3_fit_nhl_ext.json); h1 fit passes h2; mostly NO ceilings",
    "nfl": "placed_nfl_all lam 0.7 rho -0.75 G 12 (p3_fit_nhl_ext.json); no h1 data; provisional",
}
LAMBDA_TABLE: Dict[str, Dict[str, float]] = {
    "nba": {"lam": 0.0, "rho_ot": 0.0},
    "nfl": {"lam": 0.43, "rho_ot": -0.28},
    "nhl": {"lam": 0.55, "rho_ot": -0.21},
    # no measured coupling yet: independent until data exists (NCAAB research only; NCAAF/MLB untested)
    "ncaab": {"lam": 0.0, "rho_ot": 0.0},
    "ncaaf": {"lam": 0.0, "rho_ot": 0.0},
    "mlb": {"lam": 0.0, "rho_ot": 0.0},
}

# ---------------------------------------------------------------- normal helpers (pure python)
SQRT2 = math.sqrt(2.0)


def phi_cdf(x: float) -> float:
    return 0.5 * math.erfc(-x / SQRT2)


def phi_inv(p: float) -> float:
    """Acklam's inverse normal CDF with one Newton step (abs err < 1e-12 on (1e-12, 1 - 1e-12))."""
    if p <= 0.0:
        return -1e9
    if p >= 1.0:
        return 1e9
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02,
         -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01,
         -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00,
         4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00]
    pl = 0.02425
    if p < pl:
        q = math.sqrt(-2 * math.log(p))
        x = (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
            ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    elif p <= 1 - pl:
        q = p - 0.5
        r = q * q
        x = (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
            (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)
    else:
        q = math.sqrt(-2 * math.log(1 - p))
        x = -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
            ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    e = phi_cdf(x) - p
    u = e * math.sqrt(2 * math.pi) * math.exp(x * x / 2)
    return x - u / (1 + x * u / 2)


def _grid(n: int = 41, lo: float = -6.0, hi: float = 6.0) -> List[Tuple[float, float]]:
    """Normalised midpoint grid for N(0,1); 41 nodes integrate the smooth integrands here to ~1e-6."""
    h = (hi - lo) / n
    xs = [lo + h * (k + 0.5) for k in range(n)]
    ws = [math.exp(-x * x / 2) for x in xs]
    s = sum(ws)
    return [(x, w / s) for x, w in zip(xs, ws)]


GRID = _grid()


def both_miss(m1: float, m2: float, rho: float) -> float:
    """P(Z1 < Phi^-1(m1), Z2 < Phi^-1(m2)) for a standard bivariate normal with correlation rho."""
    c1, c2 = phi_inv(m1), phi_inv(m2)
    if abs(rho) < 1e-12:
        return m1 * m2
    a = math.sqrt(abs(rho))
    b = math.sqrt(1 - abs(rho))
    sgn = 1.0 if rho > 0 else -1.0
    return sum(w * phi_cdf((c1 - a * x) / b) * phi_cdf((c2 - sgn * a * x) / b) for x, w in GRID)


def solve_rho(r: float, m: float) -> float:
    """Latent correlation rho such that both_miss(m, m, rho) / m^2 = r (bisection on [-0.95, 0.95])."""
    target = r * m * m
    lo, hi = -0.95, 0.95
    if target <= both_miss(m, m, lo):
        return lo
    if target >= both_miss(m, m, hi):
        return hi
    for _ in range(60):
        mid = (lo + hi) / 2
        if both_miss(m, m, mid) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def fit_sport(r_ss: float, r_ot: Optional[float], m: float = 0.10) -> Dict[str, float]:
    """lam^2 = rho(SS); rho_ot = rho(OT) / lam^2 (clipped to [-0.9, 0.9]); r_ss <= 1 gives lam = 0."""
    rho_ss = max(0.0, solve_rho(r_ss, m))
    lam = math.sqrt(rho_ss)
    if r_ot is None or rho_ss < 1e-6:
        return {"lam": round(lam, 4), "rho_ot": 0.0}
    rho_ot = max(-0.9, min(0.9, solve_rho(r_ot, m) / rho_ss))
    return {"lam": round(lam, 4), "rho_ot": round(rho_ot, 4)}


# ---------------------------------------------------------------- leg units (team, direction)
def leg_unit(leg: Dict, split_game=None, team_of=None) -> Optional[Tuple[str, str, int]]:
    """(game, team, direction sign) for a player leg; None for game-level legs or unresolved teams.
    A leg may carry a precomputed `team`; otherwise split_game/team_of (CLA-762 helpers) resolve it."""
    if leg.get("fam") not in PLAYER_FAMS:
        return None
    t = leg.get("team")
    if t is None and split_game is not None:
        a, h = split_game(leg["g"], [leg["e"]] + list(leg.get("_game_entities", [])))
        t = team_of(leg["e"], a, h)
    if t is None:
        return None
    return (leg["g"], t, 1 if leg.get("side", "yes") == "yes" else -1)


def attach_teams(legs: Sequence[Dict], split_game, team_of) -> None:
    """Resolve `team` for every player leg using all entities of its game across the given legs."""
    ents = defaultdict(set)
    for l in legs:
        ents[l["g"]].add(l["e"])
    for l in legs:
        if l.get("fam") in PLAYER_FAMS and l.get("team") is None:
            a, h = split_game(l["g"], sorted(ents[l["g"]]))
            l["team"] = team_of(l["e"], a, h)


def _params(sport: str, table=None) -> Tuple[float, float]:
    t = (table or LAMBDA_TABLE).get(sport, {"lam": 0.0, "rho_ot": 0.0})
    return t["lam"], t["rho_ot"]


def _game_groups(legs: Sequence[Dict]):
    """Split legs into {game: {team: [(p, s)]}} for coupled legs and a list of independent p."""
    games: Dict[str, Dict[str, List[Tuple[float, int]]]] = defaultdict(lambda: defaultdict(list))
    sport_of: Dict[str, str] = {}
    indep: List[float] = []
    for l in legs:
        u = leg_unit(l)
        if u is None:
            indep.append(l["p"])
            continue
        games[u[0]][u[1]].append((l["p"], u[2]))
        sport_of[u[0]] = l["sp"]
    return games, sport_of, indep


def _cond_hit(p: float, s: int, t: float, lam: float) -> float:
    if lam <= 0:
        return p
    c = phi_inv(1 - p)
    return phi_cdf((lam * s * t - c) / math.sqrt(1 - lam * lam))


_GAME_CACHE: Dict[tuple, float] = {}


def game_p_all(teams: Dict[str, List[Tuple[float, int]]], lam: float, rho_ot: float) -> float:
    """Exact (quadrature) P(every listed leg in one game hits) under the two-factor model (memoised)."""
    tl = [sorted(v) for _, v in sorted(teams.items())]
    if lam <= 0:
        return math.prod(p for legs in tl for p, _ in legs)
    key = (tuple(tuple(x) for x in tl), round(lam, 6), round(rho_ot, 6))
    if key in _GAME_CACHE:
        return _GAME_CACHE[key]
    b = math.sqrt(1 - lam * lam)
    pre = [[(phi_inv(1 - p), lam * s / b) for p, s in legs] for legs in tl]

    def f(legs, t):
        v = 1.0
        for c, k in legs:
            v *= phi_cdf(k * t - c / b)
        return v

    if len(pre) == 1:
        tot = sum(w * f(pre[0], x) for x, w in GRID)
    else:
        q = math.sqrt(max(0.0, 1 - rho_ot * rho_ot))
        tot = 0.0
        for x, wx in GRID:
            fa = f(pre[0], x)
            if fa < 1e-15:
                continue
            tot += wx * fa * sum(wy * f(pre[1], rho_ot * x + q * y) for y, wy in GRID)
    _GAME_CACHE[key] = tot
    return tot


def ticket_p_factor(legs: Sequence[Dict], table=None) -> Dict:
    """Pre-bet audit display: P(ticket) under independence and under the team-script factor model.
    Each leg: {leg, sp, fam, g, e, side, p, team?}. Teams must already be attached (attach_teams)."""
    p_ind = math.prod(l["p"] for l in legs)
    games, sport_of, indep = _game_groups(legs)
    p_f = math.prod(indep) if indep else 1.0
    n_ss = n_so = 0
    for g, teams in games.items():
        lam, rho = _params(sport_of[g], table)
        p_f *= game_p_all(teams, lam, rho)
        for legs_t in teams.values():
            ov = sum(1 for _, s in legs_t if s > 0)
            un = len(legs_t) - ov
            n_ss += ov * (ov - 1) // 2 + un * (un - 1) // 2
            n_so += ov * un
    return {"schema": SCHEMA_TICKET, "n_legs": len(legs), "p_indep": round(p_ind, 6), "p_factor": round(p_f, 6),
            "factor_ratio": round(p_f / p_ind, 5) if p_ind > 0 else None,
            "same_team_same_dir_pairs": n_ss, "same_team_opp_dir_pairs": n_so,
            "use": "AUDIT_DISPLAY_ONLY", "selection_effect": "none"}


def leg_var_cov(l1: Dict, l2: Dict, table=None) -> float:
    """Cov(miss_1, miss_2) under the model (0 for different games or game-level legs)."""
    u1, u2 = leg_unit(l1), leg_unit(l2)
    if u1 is None or u2 is None or u1[0] != u2[0]:
        return 0.0
    lam, rho_ot = _params(l1["sp"], table)
    rho = lam * lam * u1[2] * u2[2] * (1.0 if u1[1] == u2[1] else rho_ot)
    m1, m2 = 1 - l1["p"], 1 - l2["p"]
    return both_miss(m1, m2, rho) - m1 * m2


# ---------------------------------------------------------------- wave simulation and S803 cap
def simulate_wave(tickets: Sequence[Sequence[Dict]], n_sims: int = 2000, seed: int = 803, table=None) -> Dict:
    """Monte Carlo of a wave. A leg ticker shared by several tickets is ONE event (same draw).
    Returns E[wins], sd(wins), P(>= 1 win), mean worst-unit wipe share and per-ticket hit rates.
    Worst-unit wipe share = max over missed units of (tickets carrying that unit / wave tickets)."""
    rng = random.Random(seed)
    legmap: Dict[str, Dict] = {}
    for t in tickets:
        for l in t:
            legmap.setdefault(l["leg"], l)
    keys = list(legmap)
    kidx = {k: i for i, k in enumerate(keys)}
    units = [leg_unit(legmap[k]) for k in keys]
    games = sorted({u[0] for u in units if u})
    gidx = {g: i for i, g in enumerate(games)}
    teams_in = defaultdict(set)
    for u in units:
        if u:
            teams_in[u[0]].add(u[1])
    tix = {(g, t): min(i, 1) for g, ts in teams_in.items() for i, t in enumerate(sorted(ts))}
    gpar = []
    for g in games:
        sp = next(legmap[k]["sp"] for k, u in zip(keys, units) if u and u[0] == g)
        lam, rho = _params(sp, table)
        gpar.append((lam, rho, math.sqrt(max(0.0, 1 - rho * rho)), math.sqrt(max(1e-12, 1 - lam * lam))))
    # per leg: (p, game index or -1, team index, sign, threshold c)
    spec = []
    for k, u in zip(keys, units):
        p = legmap[k]["p"]
        if u is None:
            spec.append((p, -1, 0, 0, 0.0, False))
        elif gpar[gidx[u[0]]][0] <= 0:
            spec.append((p, -1, 0, 0, 0.0, True))       # independent draw, but its unit miss still counts
        else:
            spec.append((p, gidx[u[0]], tix[(u[0], u[1])], u[2], phi_inv(1 - p), True))
    tk = [sorted({kidx[l["leg"]] for l in t}) for t in tickets]
    n = len(tickets)
    unit_tickets = defaultdict(set)
    for ti, t in enumerate(tickets):
        for l in t:
            u = units[kidx[l["leg"]]]
            if u:
                unit_tickets[u].add(ti)
    unit_share = {u: len(v) / n for u, v in unit_tickets.items()} if n else {}
    wins_hist = []
    wipe_sum = 0.0
    tk_hits = [0] * n
    gauss, rnd = rng.gauss, rng.random
    for _ in range(n_sims):
        tf = []
        for lam, rho, q, _ in gpar:
            x = gauss(0, 1)
            tf.append((x, rho * x + q * gauss(0, 1)))
        hit = [True] * len(keys)
        worst = 0.0
        for i, (p, gi, ti_, s, c, has_u) in enumerate(spec):
            if gi < 0:
                h = rnd() < p
            else:
                lam, _, _, b = gpar[gi]
                h = rnd() < phi_cdf((lam * s * tf[gi][ti_] - c) / b)
            if not h and has_u:
                sh = unit_share[units[i]]
                if sh > worst:
                    worst = sh
            hit[i] = h
        w = 0
        for ti, tl in enumerate(tk):
            ok = True
            for k in tl:
                if not hit[k]:
                    ok = False
                    break
            if ok:
                w += 1
                tk_hits[ti] += 1
        wins_hist.append(w)
        wipe_sum += worst
    mu = sum(wins_hist) / n_sims
    sd = math.sqrt(sum((w - mu) ** 2 for w in wins_hist) / max(1, n_sims - 1))
    return {"n_tickets": n, "e_wins": round(mu, 4), "sd_wins": round(sd, 4),
            "p_any_win": round(sum(1 for w in wins_hist if w > 0) / n_sims, 4),
            "worst_unit_wipe_share": round(wipe_sum / n_sims, 4),
            "ticket_hit": [round(h / n_sims, 4) for h in tk_hits]}


def exposure_cap(tickets: Sequence[Sequence[Dict]], cap_share: float, cap_min: int) -> Dict:
    """S803-5 (S762-5 v2): process tickets in build order; a unit (game, team, direction) may be carried
    by at most cap = max(cap_min, ceil(cap_share * n_tickets)) tickets. For each later ticket that would
    exceed the cap, every leg of that unit on the ticket is marked SWAP (switch to a player from another
    team or direction whose SAFER rung is not capped; never a tighter rung of the same player).
    Returns the swap list; selection_effect stays none in shadow mode."""
    n = len(tickets)
    cap = max(cap_min, math.ceil(cap_share * n)) if cap_share < 1 else n
    carriers = defaultdict(list)
    swaps = []
    for ti, t in enumerate(tickets):
        units_here = {}
        for l in t:
            u = leg_unit(l)
            if u:
                units_here.setdefault(u, []).append(l["leg"])
        for u, lg in units_here.items():
            if len(carriers[u]) >= cap:
                swaps.append({"ticket": ti, "unit": f"{u[0]}|{u[1]}|{'over' if u[2] > 0 else 'under'}",
                              "legs": lg})
            else:
                carriers[u].append(ti)
    return {"schema": SCHEMA_WAVE, "n_tickets": n, "cap_tickets_per_unit": cap, "cap_share": cap_share,
            "cap_min": cap_min, "swaps": swaps, "n_swap_legs": sum(len(s["legs"]) for s in swaps),
            "tickets_touched": sorted({s["ticket"] for s in swaps}),
            "action": "SHADOW_SWAP_PROPOSAL", "selection_effect": "none"}


def apply_swaps_synthetic(tickets: Sequence[Sequence[Dict]], cap_out: Dict, p_cost: float = 0.0):
    """Research counterfactual: replace each swapped leg by an independent synthetic leg of p - p_cost
    (an ideal switch-player swap on another game). Used only to price the cap in simulation."""
    out = [list(t) for t in tickets]
    for s in cap_out["swaps"]:
        t = out[s["ticket"]]
        for k, lg in enumerate(t):
            if lg["leg"] in s["legs"]:
                t[k] = {"leg": f"SYN|{s['ticket']}|{lg['leg']}", "sp": lg["sp"], "fam": "SYNTHETIC_INDEP",
                        "g": "SYN", "e": "SYN", "side": "yes", "p": max(0.01, lg["p"] - p_cost)}
    return out


# ---------------------------------------------------------------- Dabble 16 with the factor model
def dabble16_factor(rows: Sequence[Dict], max_per_game: int = 2, table=None) -> Dict:
    """S762-6 builder (no same-team opposite-direction pair, <= max_per_game per game, one leg per player,
    NCAAB excluded, core sports only) with exact P(16/16) under the factor model. Exactly 16 or NOT_BUILDABLE.
    rows: {leg, sport, game, entity, team, direction ('over'|'under'), p_use, action}."""
    cand = [r for r in rows if r.get("action", "OK") == "OK" and r["sport"].lower() in CORE
            and r["sport"].lower() != "ncaab"]
    cand.sort(key=lambda r: (-r["p_use"], r["leg"]))
    picked: List[Dict] = []
    seen = set()
    per_game: Dict[str, List[Dict]] = defaultdict(list)
    rej_so = 0
    for r in cand:
        if len(picked) == 16:
            break
        if r["entity"] in seen or len(per_game[r["game"]]) >= max_per_game:
            continue
        if any(o["team"] == r["team"] and o["direction"] != r["direction"] for o in per_game[r["game"]]):
            rej_so += 1
            continue
        picked.append(r)
        seen.add(r["entity"])
        per_game[r["game"]].append(r)
    base = {"schema": SCHEMA_DABBLE, "rejected_same_team_opp_dir": rej_so, "promotion_status": "SHADOW_ONLY"}
    if len(picked) != 16:
        return dict(base, status="NOT_BUILDABLE", n_legs=0, legs=[])
    legs = [{"leg": r["leg"], "sp": r["sport"].lower(), "fam": "STD_PROP_YES" if r["direction"] == "over"
             else "PROP_CEILING_NO", "g": r["game"], "e": r["entity"], "team": r["team"],
             "side": "yes" if r["direction"] == "over" else "no", "p": r["p_use"]} for r in picked]
    a = ticket_p_factor(legs, table)
    return dict(base, status="BUILT", n_legs=16, legs=[r["leg"] for r in picked],
                expected_hits=round(sum(r["p_use"] for r in picked), 3),
                p_all16_indep=a["p_indep"], p_all16_factor=a["p_factor"])
