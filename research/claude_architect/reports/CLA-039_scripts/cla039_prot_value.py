#!/usr/bin/env python3
"""CLA-039 reference implementation (research only, not wired into production).

prot_exit_rate()   -> actuarial P(enters in first half, never appears after halftime) for one leg
prot_leg_value()   -> fair *PROT premium, leg value and log-edge versus the STD sibling
rank_prot_boosters -> sort candidate legs by log-edge of *PROT over STD (or by fair premium if no quotes)
ticket_summary()   -> survival / expected-payout effect for an N-leg ticket

Rates come from cla039_lookup.json (built by q40_build_lookup.py). NHL cells are proxies, see report section 5.
"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_LK = None

# modifier -> (multiplier key in lookup, applied by default?)  Weak ones are off unless use_weak=True.
MODS = {
    ("NBA", "missed_1_2"): ("NBA|missed_1_2_prev_team_games", True),
    ("NBA", "b2b"): ("NBA|b2b_second_night", False),
    ("NFL", "questionable"): ("NFL|questionable_played", True),
    ("NFL", "short_week"): ("NFL|short_week", False),
}
NFL_CLEARED_DEFAULT = 0.15   # assumption, not measured
NHL_CLEARED_DEFAULT = 0.10   # assumption, not measured


def lookup():
    global _LK
    if _LK is None:
        _LK = json.load(open(os.path.join(HERE, "cla039_lookup.json")))
    return _LK


def _label(x, cuts):
    for lo, lab in cuts:
        if x >= lo:
            return lab
    return cuts[-1][1]


def cell_key(sport, starter=None, prior_min=None, pos=None, prior_share=None, week=None, prior_toi_min=None, nhl_variant="P1-only proxy"):
    sport = sport.upper()
    if sport == "NBA":
        tier = "no_prior" if prior_min is None else _label(prior_min, [(32, "32+"), (28, "28-32"), (24, "24-28"), (18, "18-24"), (10, "10-18"), (-1, "<10")])
        return "NBA|%s|%s" % ("starter" if starter else "bench", tier)
    if sport == "NFL":
        if prior_share is not None and prior_share >= 0.6:
            return "NFL|%s|regular|%s" % (pos, "wk17-18" if (week or 0) >= 17 else "wk1-16")
        tier = "no_prior" if prior_share is None else _label(prior_share, [(0.8, ">=80%"), (0.6, "60-80%"), (0.4, "40-60%"), (0.2, "20-40%"), (-1, "<20%")])
        return "NFL|%s|tier %s|all weeks" % (pos, tier)
    if sport == "NHL":
        if pos == "G":
            return "NHL|goalie|starter|ev_first_half_only"
        if pos == "D":
            tier = _label(prior_toi_min or 0, [(22, "D 22+ min"), (18, "D 18-22"), (-1, "D <18")])
        else:
            tier = _label(prior_toi_min or 0, [(18, "F 18+ min"), (15, "F 15-18"), (12, "F 12-15"), (-1, "F <12")])
        return "NHL|skater|%s|%s" % (tier, nhl_variant)
    raise ValueError("unsupported sport %r" % sport)


def prot_exit_rate(sport, flags=(), use_weak=False, bound="mid", **ctx):
    """Return dict(e, lo, hi, cell, quality, mult). bound in {'mid','lo','hi'} picks shrunk mean or Wilson bound."""
    lk = lookup()
    key = cell_key(sport, **ctx)
    c = lk["cells"][key]
    e = {"mid": c["e"], "lo": c["lo"], "hi": c["hi"]}[bound]
    mult = 1.0
    for f in flags:
        m = MODS.get((sport.upper(), f))
        if m and (m[1] or use_weak):
            mult *= lk["modifiers"][m[0]]["mult_shrunk"]
    return {"e": min(0.5, e * mult), "lo": c["lo"] * mult, "hi": c["hi"] * mult, "cell": key, "quality": c["quality"], "mult": mult, "n": c["n"], "k": c["k"]}


def cleared_share(sport, stat="pts", line_to_mean=0.5):
    """P(line already reached | first-half-only exit). NBA measured (n=195 exits); NFL/NHL are assumptions."""
    sport = sport.upper()
    if sport == "NFL":
        return NFL_CLEARED_DEFAULT
    if sport == "NHL":
        return NHL_CLEARED_DEFAULT
    cs = lookup()["cleared_share"]["NBA"]
    s = stat if stat in ("pts", "reb", "ast") else "pts"
    pts = [(0.40, cs["%s>=0.40x" % s]["share"]), (0.50, cs["%s>=0.50x" % s]["share"]), (0.60, cs["%s>=0.60x" % s]["share"]), (0.75, cs["%s>=0.75x" % s]["share"])]
    x = min(max(line_to_mean, 0.40), 0.75)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return pts[-1][1]


def prot_leg_value(q, e, c=0.0, ask_std=None, ask_prot=None):
    """q = P(YES wins | player takes the court) = fair STD value. e = exit rate, c = cleared share.
    Covered-and-uncleared probability e_u = e*(1-c). *PROT pays its own pre-tip fair price F in that event, so
    v_prot = q + e_u*F with F = v_prot  =>  v_prot = q/(1-e_u); fair premium = q*e_u/(1-e_u)."""
    e_u = e * (1.0 - c)
    v_prot = q / (1.0 - e_u)
    out = {"e_u": e_u, "v_std": q, "v_prot": v_prot, "fair_premium": v_prot - q,
           "survival_std": q, "survival_prot": q + e_u}
    if ask_std is not None and ask_prot is not None:
        out["premium_paid"] = ask_prot - ask_std
        out["net_edge"] = out["fair_premium"] - out["premium_paid"]
        # log EV-multiple advantage of routing this leg to *PROT instead of STD
        out["log_edge"] = math.log(v_prot / ask_prot) - math.log(q / ask_std)
        out["breakeven_e_u"] = 1.0 - ask_std / ask_prot
    return out


def rank_prot_boosters(legs, use_weak=False, bound="mid"):
    """legs: list of dicts with sport, q, and context keys (starter, prior_min | pos, prior_share, week | pos, prior_toi_min),
    optional stat, line_to_mean, flags, ask_std, ask_prot. Returns legs + value fields, best *PROT booster first."""
    out = []
    for leg in legs:
        ctx = {k: leg[k] for k in ("starter", "prior_min", "pos", "prior_share", "week", "prior_toi_min", "nhl_variant") if k in leg}
        r = prot_exit_rate(leg["sport"], flags=leg.get("flags", ()), use_weak=use_weak, bound=bound, **ctx)
        c = cleared_share(leg["sport"], leg.get("stat", "pts"), leg.get("line_to_mean", 0.5))
        v = prot_leg_value(leg["q"], r["e"], c, leg.get("ask_std"), leg.get("ask_prot"))
        d = dict(leg)
        d.update(v)
        d.update({"e": r["e"], "cell": r["cell"], "quality": r["quality"], "cleared": c})
        d["rank_key"] = v.get("log_edge", math.log(v["v_prot"] / v["v_std"]))
        out.append(d)
    return sorted(out, key=lambda d: -d["rank_key"])


def ticket_summary(valued_legs):
    """Independent-legs approximation. A fair-price leg multiplies the ticket payout by F (repo note SCH-P15)."""
    s_std = s_prot = ev = mult = 1.0
    exp_voids = 0.0
    for d in valued_legs:
        s_std *= d["survival_std"]
        s_prot *= d["survival_prot"]
        ev *= d["v_prot"] / d["v_std"]
        if "premium_paid" in d:
            mult *= d["ask_std"] / d["ask_prot"]
        exp_voids += d["e_u"]
    return {"n": len(valued_legs), "p_alive_std": s_std, "p_alive_prot": s_prot, "survival_uplift": s_prot / s_std,
            "p_full_payout": s_std, "p_reduced_payout": s_prot - s_std, "ev_ratio_same_multiple": ev,
            "multiple_ratio_from_premiums": mult, "ev_ratio_net": ev * mult, "expected_voided_legs": exp_voids}


if __name__ == "__main__":
    demo = [
        {"name": "NBA star pts floor", "sport": "NBA", "q": 0.90, "starter": True, "prior_min": 34, "stat": "pts", "line_to_mean": 0.5, "ask_std": 0.90, "ask_prot": 0.9319},
        {"name": "NBA starter reb, back from 1-2 missed", "sport": "NBA", "q": 0.88, "starter": True, "prior_min": 30, "stat": "reb", "line_to_mean": 0.5, "flags": ("missed_1_2",), "ask_std": 0.88, "ask_prot": 0.90},
        {"name": "NBA bench 20 min", "sport": "NBA", "q": 0.85, "starter": False, "prior_min": 20, "stat": "pts", "line_to_mean": 0.6, "ask_std": 0.85, "ask_prot": 0.88},
        {"name": "NFL WR1 rec", "sport": "NFL", "q": 0.90, "pos": "WR", "prior_share": 0.85, "week": 12, "ask_std": 0.90, "ask_prot": 0.9167},
        {"name": "NFL QB wk18", "sport": "NFL", "q": 0.88, "pos": "QB", "prior_share": 0.95, "week": 18, "ask_std": 0.88, "ask_prot": 0.90},
        {"name": "NFL RB Questionable", "sport": "NFL", "q": 0.86, "pos": "RB", "prior_share": 0.65, "week": 10, "flags": ("questionable",), "ask_std": 0.86, "ask_prot": 0.875},
        {"name": "NHL F 19 min (proxy)", "sport": "NHL", "q": 0.85, "pos": "C", "prior_toi_min": 19.5},
    ]
    ranked = rank_prot_boosters(demo)
    for d in ranked:
        print("%-40s cell=%-34s e=%.2f%% c=%.2f e_u=%.2f%% fair_prem=%.2fc paid=%s net=%s log_edge=%s" % (
            d["name"], d["cell"], 100 * d["e"], d["cleared"], 100 * d["e_u"], 100 * d["fair_premium"],
            ("%.2fc" % (100 * d["premium_paid"])) if "premium_paid" in d else "n/a",
            ("%+.2fc" % (100 * d["net_edge"])) if "net_edge" in d else "n/a",
            ("%+.4f" % d["log_edge"]) if "log_edge" in d else "n/a"))
    print(ticket_summary([d for d in ranked if "premium_paid" in d]))
    same = rank_prot_boosters([{"sport": "NBA", "q": 0.90, "starter": True, "prior_min": 34, "stat": "pts", "line_to_mean": 0.5}] * 16)
    print("16 identical NBA star legs, no premium:", ticket_summary(same))
    same = rank_prot_boosters([{"sport": "NBA", "q": 0.90, "starter": True, "prior_min": 34, "stat": "pts", "line_to_mean": 0.5}] * 32)
    print("32 identical NBA star legs, no premium:", ticket_summary(same))
    for b in ("lo", "mid", "hi"):
        r = prot_exit_rate("NBA", starter=True, prior_min=34, bound=b)
        print("NBA starter 32+ bound", b, round(100 * r["e"], 3))
