#!/usr/bin/env python3
"""CLA-111 prototype: Dabble sharp-anchor leg probability engine and exact-16 slip distribution.

Research prototype only. It places nothing, opens no SQLite database, makes no network call
and reads no secret. Inputs are files (slip JSON, graded leg JSONL, Odds API parquet).

NOT EXECUTED in the authoring session: the runner refused Python. Every golden value in
selftest() was produced by the reference jq programs in README.md. Run first:

    python3 cla111_sharp_anchor_engine.py --selftest        # expect PASS
    python3 cla111_sharp_anchor_engine.py --score-slip research/dabble_tracking/slips/<slip>.json

Standing rules encoded here: six core sports only; a Dabble slip is exactly 16 legs; when a
leg is exposure-capped the selector moves to a different player (never a tighter rung of the
same player); ranking is by hit probability, not by quoted payout.
"""
import argparse
import json
import math
import statistics
import sys

CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
SHARP_BOOKS = ("pinnacle", "circasports", "betonlineag")
MAJOR_BOOKS = ("fanduel", "draftkings", "betmgm", "williamhill_us", "betrivers",
               "fanatics", "espnbet", "bovada")
MAX_BOOK_AGE_S = 20 * 60        # [P] CLA-088 6.2
MAX_DABBLE_AGE_S = 30 * 60      # [P] CLA-088 6.2
DISPERSION_FLAG = 0.06          # [M] exceeded on 3 of 58 keys in the NBA probe
SHARP_DABBLE_GAP = 0.08         # v2.1 value
MIN_BOOKS_FULL = 3              # fewer books at the line => THIN_CONSENSUS flag
W_MODEL = 0.0                   # [M] fitted weight negative in 18 of 18 refits
W_MODEL_CAP = 0.15
MODEL_ONLY_AB = (0.092, 0.549)  # [M] shrunk (alpha, beta) at the Dec 25 refit, n = 700
MODEL_ONLY_PRIOR = (0.0, 0.5)   # [P]
K_MODEL = 150                   # [P] shrink count toward the prior
K_ANCHOR = 300                  # [P] shrink count toward identity (shadow calibrator only)
TAU = {"S": 0.25, "D": 0.25, "M": 0.55, "N": 0.55}   # slip factor loading by tier
HEDGE = (10000.0, 250.0, 20.0, 8.0, 3.0, 1.0, 0.5)   # standard 16-pick table by misses [Q]
GH_X = (0.0, 1.1544053947, -1.1544053947, 2.3667594107, -2.3667594107,
        3.7504397177, -3.7504397177)
GH_W = (0.4571428571, 0.2401231786, 0.2401231786, 0.030757124, 0.030757124,
        0.0005482689, 0.0005482689)


def clip(p, lo=0.01, hi=0.99):
    return lo if p < lo else hi if p > hi else p


def logit(p):
    p = clip(p)
    return math.log(p / (1.0 - p))


def sigmoid(x):
    return 1.0 / (1.0 + math.exp(-x))


# ---------------------------------------------------------------- de-vig and consensus
def american_to_decimal(price):
    """Odds API prices in data/odds_api_historical are American; decimals pass through."""
    if price >= 100:
        return 1.0 + price / 100.0
    if price <= -100:
        return 1.0 + 100.0 / (-price)
    return float(price)


def devig_two_way(price_sel, price_opp):
    """Return proportional and power fair probability of the selected side, and the hold."""
    io = 1.0 / american_to_decimal(price_sel)
    iu = 1.0 / american_to_decimal(price_opp)
    lo, hi = 0.5, 3.0
    for _ in range(60):
        k = (lo + hi) / 2.0
        if io ** k + iu ** k > 1.0:
            lo = k
        else:
            hi = k
    k = (lo + hi) / 2.0
    return {"prop": io / (io + iu), "power": io ** k, "hold": io + iu - 1.0}


def consensus(quotes, now_ts):
    """quotes: [{book, price_sel, price_opp, last_update_ts, alternate(bool)}] at the exact
    Dabble line. Returns None when no tier is met. Tier names follow CLA-088 section 6.2."""
    rows = []
    for q in quotes:
        if now_ts - q["last_update_ts"] > MAX_BOOK_AGE_S:
            continue
        d = devig_two_way(q["price_sel"], q["price_opp"])
        rows.append(dict(q, **d))
    sharp = [r for r in rows if r["book"] in SHARP_BOOKS and not r.get("alternate")]
    major = [r for r in rows if r["book"] in MAJOR_BOOKS]
    if any(r["book"] == "pinnacle" for r in sharp):
        tier, use = "T1", sharp
    elif sharp and len(rows) >= 2:
        tier, use = "T2", sharp
    elif len(major) >= 3:
        tier, use = "T3", major
    else:
        return None
    props = [r["prop"] for r in rows]
    out = {
        "anchor_tier": tier,
        "sharp_p": statistics.median(r["prop"] for r in use),
        "sharp_p_power": statistics.median(r["power"] for r in use),
        "n_books": len(rows),
        "books_used": sorted(r["book"] for r in use),
        "book_range": max(props) - min(props),
        "mean_hold": sum(r["hold"] for r in rows) / len(rows),
        "max_age_s": max(now_ts - r["last_update_ts"] for r in use),
        "flags": [],
    }
    if out["book_range"] > DISPERSION_FLAG:
        out["flags"].append("ANCHOR_DISPERSED")
    if out["n_books"] < MIN_BOOKS_FULL:
        out["flags"].append("THIN_CONSENSUS")
    return out


# ---------------------------------------------------------------- leg probability
def leg_probability(sharp_p=None, dabble_novig_p=None, model_p=None, cell_rate=None,
                    w=W_MODEL, model_ab=MODEL_ONLY_AB):
    """Return (p_engine, tier). Tier S: book consensus. D: Dabble no-vig. M: model only.
    N: neither (cell rate, never eligible for a slip)."""
    anchor, tier = (sharp_p, "S") if sharp_p is not None else (dabble_novig_p, "D")
    if anchor is not None:
        p = anchor
        if model_p is not None and w > 0.0:
            p = sigmoid(logit(anchor) + min(w, W_MODEL_CAP) * (logit(model_p) - logit(anchor)))
            p = min(anchor + 0.02, max(anchor - 0.05, p))
        return p, tier
    if model_p is not None:
        return sigmoid(model_ab[0] + model_ab[1] * logit(model_p)), "M"
    return cell_rate, "N"


def fit_logistic(rows, x_of, offset_of=None, iters=15):
    """Newton fit of y ~ sigmoid(offset + a + b*x). rows carry key 'y' (0/1)."""
    a = b = 0.0
    for _ in range(iters):
        g0 = g1 = h00 = h01 = h11 = 0.0
        for r in rows:
            x = x_of(r)
            off = offset_of(r) if offset_of else 0.0
            p = sigmoid(off + a + b * x)
            g0 += r["y"] - p
            g1 += (r["y"] - p) * x
            v = p * (1.0 - p)
            h00 += v
            h01 += v * x
            h11 += v * x * x
        det = h00 * h11 - h01 * h01
        if det == 0.0:
            break
        a += (h11 * g0 - h01 * g1) / det
        b += (h00 * g1 - h01 * g0) / det
    return a, b


def refit(history):
    """history: graded legs dated strictly before the slate, keys y, anchor, model (None ok).
    Returns the model-only map (used) and the anchor calibrator (shadow only)."""
    hm = [r for r in history if r.get("model") is not None]
    ha = [r for r in history if r.get("anchor") is not None]
    am, bm = fit_logistic(hm, lambda r: logit(r["model"])) if len(hm) >= 40 else MODEL_ONLY_PRIOR
    km = len(hm) / (len(hm) + K_MODEL)
    aa, ba = fit_logistic(ha, lambda r: logit(r["anchor"])) if len(ha) >= 40 else (0.0, 1.0)
    ka = len(ha) / (len(ha) + K_ANCHOR)
    return {
        "model_only_ab": (am * km, MODEL_ONLY_PRIOR[1] + (bm - MODEL_ONLY_PRIOR[1]) * km),
        "anchor_platt_shadow": (aa * ka, 1.0 + (ba - 1.0) * ka),
        "n_model": len(hm), "n_anchor": len(ha),
    }


# ---------------------------------------------------------------- slip distribution
def poisson_binomial(ps):
    f = [1.0]
    for p in ps:
        g = [0.0] * (len(f) + 1)
        for k, v in enumerate(f):
            g[k] += v * (1.0 - p)
            g[k + 1] += v * p
        f = g
    return f


def _marginal(theta, tau):
    return sum(w * sigmoid(theta + tau * x) for x, w in zip(GH_X, GH_W))


def solve_theta(p, tau):
    lo, hi = -12.0, 12.0
    for _ in range(60):
        mid = (lo + hi) / 2.0
        if _marginal(mid, tau) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def slip_pmf(legs, independent=False):
    """legs: exactly 16 (p, tau) pairs. Returns pmf over hits 0..16. One shared slip factor
    u ~ N(0, 1); logit(p_i | u) = theta_i + tau_i * u, theta_i solved so the marginal is p_i."""
    if len(legs) != 16:
        raise ValueError("a Dabble slip is exactly 16 legs, got %d" % len(legs))
    if independent:
        return poisson_binomial([p for p, _ in legs])
    th = [(solve_theta(p, t), t) for p, t in legs]
    out = [0.0] * 17
    for x, w in zip(GH_X, GH_W):
        f = poisson_binomial([sigmoid(a + t * x) for a, t in th])
        for k in range(17):
            out[k] += w * f[k]
    return out


def slip_metrics(pmf):
    mean = sum(k * v for k, v in enumerate(pmf))
    var = sum(k * k * v for k, v in enumerate(pmf)) - mean * mean
    return {
        "exp_hits": mean, "exp_misses": 16.0 - mean, "sd_hits": math.sqrt(max(var, 0.0)),
        "p_16": pmf[16], "p_ge15": sum(pmf[15:]), "p_ge14": sum(pmf[14:]),
        "p_ge13": sum(pmf[13:]), "p_ge12": sum(pmf[12:]), "p_le9": sum(pmf[:10]),
    }


def expected_payout_dollars(pmf, stake_dollars, slip_multiplier):
    """Estimate only: standard table scaled by multiplier/10000. The app betslip controls."""
    scale = slip_multiplier / 10000.0
    return stake_dollars * scale * sum(HEDGE[m] * pmf[16 - m] for m in range(7))


# ---------------------------------------------------------------- selection helper
def pick_sixteen(cands, exposure_capped):
    """cands: dicts with player, key, sport, p_engine, tier. exposure_capped: set of leg keys
    at their exposure cap. A capped leg removes that PLAYER from this slip; the next pick is
    a different player, never a tighter rung of the same player. Returns 16 legs or None."""
    blocked = {c["player"] for c in cands if c["key"] in exposure_capped}
    chosen, seen = [], set()
    for c in sorted(cands, key=lambda c: -c["p_engine"]):
        if c["sport"] not in CORE_SPORTS or c["tier"] in ("M", "N"):
            continue
        if c["player"] in blocked or c["player"] in seen:
            continue
        chosen.append(c)
        seen.add(c["player"])
        if len(chosen) == 16:
            return chosen
    return None     # never return a short slip


# ---------------------------------------------------------------- shadow rows
def score_slip_file(path, refit_params=None):
    slip = json.load(open(path))
    ab = (refit_params or {}).get("model_only_ab", MODEL_ONLY_AB)
    legs, rows = [], []
    for lg in slip["legs"]:
        sport = lg.get("league") or lg.get("lg")
        if sport not in CORE_SPORTS:
            raise ValueError("non-core sport on slip: %r" % sport)
        nv = lg.get("dabble_novig_p", lg.get("market_novig_p"))
        p, tier = leg_probability(lg.get("sharp_p"), nv, lg.get("model_p"), model_ab=ab)
        if p is None:
            raise ValueError("leg has no probability source: %s" % lg.get("player"))
        legs.append((p, TAU[tier]))
        rows.append({"player": lg.get("player"), "stat": lg.get("stat"), "line": lg.get("line"),
                     "side": lg.get("side"), "sport": sport, "tier": tier, "p_engine": round(p, 4),
                     "sharp_p": lg.get("sharp_p"), "dabble_novig_p": nv, "model_p": lg.get("model_p")})
    out = {"slip_id": slip.get("slip_id"), "n_legs": len(legs), "legs": rows,
           "independent": slip_metrics(slip_pmf(legs, independent=True)),
           "engine_v0": slip_metrics(slip_pmf(legs))}
    return out


def load_close_rows(root, sport, kind="close"):
    """Read-only loader for data/odds_api_historical/event_odds (untested here). Columns:
    sport, phase, kind, snapshot_ts, requested_date, event_id, commence_time, home_team,
    away_team, bookmaker, book_last_update, market, market_last_update, outcome, player,
    point, price."""
    import pyarrow.dataset as ds   # imported lazily; not needed for --selftest
    return ds.dataset("%s/event_odds/sport=%s/kind=%s" % (root, sport, kind),
                      format="parquet").to_table().to_pylist()


# ---------------------------------------------------------------- self test
def selftest():
    def near(a, b, tol=2e-5):
        if abs(a - b) > tol:
            raise AssertionError("%r != %r" % (a, b))
    near(american_to_decimal(-300), 1.333333)
    near(american_to_decimal(220), 3.2)
    d = devig_two_way(-300, 220)
    near(d["prop"], 0.705882); near(d["power"], 0.726002); near(d["hold"], 0.0625)
    near(solve_theta(0.70, 0.25), 0.859639); near(solve_theta(0.70, 0.55), 0.904448)
    m = slip_metrics(slip_pmf([(0.70, 0.25)] * 16, independent=True))
    near(m["p_16"], 0.003323); near(m["p_ge15"], 0.026112); near(m["p_ge13"], 0.245856)
    m = slip_metrics(slip_pmf([(0.70, 0.25)] * 16))
    near(m["p_16"], 0.005832); near(m["p_ge15"], 0.037408); near(m["p_ge13"], 0.269940)
    m = slip_metrics(slip_pmf([(0.70, 0.55)] * 16))
    near(m["p_16"], 0.018757); near(m["p_ge15"], 0.079130); near(m["p_ge13"], 0.332044)
    mixed = [(0.60 + 0.02 * i, 0.25 if i < 8 else 0.55) for i in range(16)]
    m = slip_metrics(slip_pmf(mixed))
    near(m["p_16"], 0.017266); near(m["p_ge13"], 0.429873); near(m["exp_hits"], 12.0, 1e-4)
    p, tier = leg_probability(model_p=0.75)
    near(p, 0.667109); assert tier == "M"
    p, tier = leg_probability(sharp_p=0.71, dabble_novig_p=0.68, model_p=0.80)
    near(p, 0.71); assert tier == "S"
    try:
        slip_pmf([(0.7, 0.25)] * 15)
        raise AssertionError("15-leg slip accepted")
    except ValueError:
        pass
    c = [{"player": "P%d" % i, "key": "k%d" % i, "sport": "nba", "p_engine": 0.9 - 0.01 * i,
          "tier": "S"} for i in range(18)]
    c.append({"player": "P0", "key": "k0_tighter", "sport": "nba", "p_engine": 0.95, "tier": "S"})
    got = pick_sixteen(c, exposure_capped={"k0"})
    assert got is not None and len(got) == 16 and all(x["player"] != "P0" for x in got)
    print("PASS")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--score-slip")
    a = ap.parse_args()
    if a.selftest:
        selftest()
    elif a.score_slip:
        json.dump(score_slip_file(a.score_slip), sys.stdout, indent=1)
    else:
        ap.print_help()
