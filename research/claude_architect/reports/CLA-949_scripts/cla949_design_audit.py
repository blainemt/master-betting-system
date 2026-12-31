"""CLA-949 shadow prototype: validation-design guard and booster-set joint-claim audit.

UNEXECUTED. The parallel runner refused python3 on 2026-12-30, so nothing in this
file has been run. The numbers in the report come from the jq programs in README.md.

Research and shadow use only. This module reads no database, places no order,
sends no RFQ and imports nothing outside the standard library.

Schema written: cla949.design_audit.v1 (one JSON line per audited ticket).
"""
import json
import math
import sys

SCHEMA = "cla949.design_audit.v1"
CORE_SPORTS = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
OVERCLAIM_FLAG = 1.15       # S949-1, judgment, not fitted
MIN_BOOSTER_LEGS = 8        # S949-1
DESIGN_GAP_FLAG = 0.0002    # S949-2, judgment, not fitted
TWIN_FLOOR = 0.90           # CLA-171 twin-mid check
WIDTH_CAP = 0.05            # a mid is trusted only on a quote this tight
ARMS = ("N", "E", "Ec", "Es", "B")


def hit_up(r, k):
    return r < k


def hit_dn(r, k):
    return r > -k


def _hit(side):
    if side not in ("up", "dn"):
        raise ValueError("side must be 'up' or 'dn'")
    return hit_up if side == "up" else hit_dn


def emp_p(train, k, side):
    """Half-count-smoothed empirical share of training residuals that hit."""
    f = _hit(side)
    n = len(train)
    c = sum(1 for r in train if f(r, k))
    return (c + 0.5) / (n + 1)


def norm_p(k, sd):
    """Normal(0, sd) claim for a strike k points from the close (either side)."""
    return 0.5 * (1.0 + math.erf(k / (sd * math.sqrt(2.0))))


def sample_sd(xs):
    n = len(xs)
    mu = sum(xs) / n
    return math.sqrt(sum((x - mu) ** 2 for x in xs) / (n - 1))


def arm_p(arm, p_emp, p_norm):
    if arm == "N":
        return p_norm
    if arm == "E":
        return p_emp
    if arm == "Ec":
        return min(p_emp, 0.95)
    if arm == "Es":
        return 0.999 if p_emp >= 0.97 else p_emp
    if arm == "B":
        return 0.8 * p_emp + 0.2 * p_norm
    raise ValueError("unknown arm " + str(arm))


def brier_cell(p, hit_rate):
    """Mean (p - y)^2 over events that share one claim p."""
    return p * p - 2.0 * p * hit_rate + hit_rate


def _cells(by_season, train_seasons, test_season, k, side):
    f = _hit(side)
    test = by_season[test_season]
    train = [r for s in train_seasons for r in by_season[s]]
    h = sum(1 for r in test if f(r, k)) / len(test)
    return len(test), h, emp_p(train, k, side), norm_p(k, sample_sd(train))


def design_scores(by_season, k, side, arm="E", burn_in=7):
    """Brier of one arm under walk-forward and under leave-one-season-out.

    by_season: {season: [residual, ...]}. Returns (wf, loso, loso - wf).
    """
    seasons = sorted(by_season)
    tot = wf = lo = 0.0
    for s in seasons[burn_in:]:
        n, h, pe, pn = _cells(by_season, [t for t in seasons if t < s], s, k, side)
        wf += n * brier_cell(arm_p(arm, pe, pn), h)
        n, h, pe, pn = _cells(by_season, [t for t in seasons if t != s], s, k, side)
        lo += n * brier_cell(arm_p(arm, pe, pn), h)
        tot += n
    return wf / tot, lo / tot, (lo - wf) / tot


def proposal_check(proposal_id, brier_grouped, brier_walk_forward):
    """S949-2: flag a proposal whose two validation scores disagree."""
    gap = brier_grouped - brier_walk_forward
    return {
        "proposal_id": proposal_id,
        "design_gap": gap,
        "flag_leak_suspect": abs(gap) > DESIGN_GAP_FLAG,
    }


def mid_of(ask, bid):
    if ask is None or bid is None or not (0.0 < ask < 1.0) or bid <= 0.0:
        return None
    if ask - bid > WIDTH_CAP + 1e-9:
        return None
    return (ask + bid) / 2.0


def leg_row(leg):
    """leg: dict with sport, ticker, leg_class, side, p_norm, p_emp, optional quotes."""
    if leg.get("sport") not in CORE_SPORTS:
        raise ValueError("out-of-scope sport: " + str(leg.get("sport")))
    is_prot = "PROT" in str(leg.get("ticker", "")).split("-")[0]
    if str(leg.get("leg_class") or "").endswith("YES_FLOOR") and leg.get("is_player_prop") and not is_prot:
        raise ValueError("YES player prop must be a *PROT market")
    mid = mid_of(leg.get("ask"), leg.get("bid"))
    twin_mid = mid_of(leg.get("twin_ask"), leg.get("twin_bid"))
    return {
        "ticker": leg.get("ticker"), "sport": leg["sport"],
        "leg_class": leg.get("leg_class"), "side": leg.get("side"),
        "strike": leg.get("strike"), "close_line": leg.get("close_line"),
        "distance": leg.get("distance"),
        "p_norm": leg.get("p_norm"), "p_emp": leg.get("p_emp"), "cal_p": leg.get("cal_p"),
        "d_shape": (None if leg.get("p_norm") is None or leg.get("p_emp") is None
                    else leg["p_norm"] - leg["p_emp"]),
        "n_train": leg.get("n_train"),
        "ask": leg.get("ask"), "bid": leg.get("bid"), "mid": mid,
        "twin_mid": twin_mid,
        "flag_prot_twin_lt90": bool(is_prot and twin_mid is not None and twin_mid < TWIN_FLOOR),
        "quote_ts_utc": leg.get("quote_ts_utc"),
        "minutes_to_start": leg.get("minutes_to_start"),
        "result": None, "graded_ts_utc": None,
    }


def ticket_audit(ticket_id, venue, legs, stake_usd, claim_src="p_norm",
                 protected_picks=True, ts_utc=None, proposal_checks=None):
    """S949-1: compare the claim a ticket was built on with a reference product."""
    if venue == "dabble" and len(legs) != 16:
        raise ValueError("Dabble slips are always exactly 16 legs")
    if venue == "kalshi" and not protected_picks:
        raise ValueError("Protected Picks must be enabled on every Kalshi parlay")
    rows = [leg_row(l) for l in legs]
    if any(r[claim_src] is None for r in rows):
        raise ValueError("every leg needs " + claim_src)
    claim = math.prod(r[claim_src] for r in rows)
    use_mid = all(r["mid"] is not None for r in rows)
    if not use_mid and any(r["p_emp"] is None for r in rows):
        ref, ref_src, ratio = None, "none", None
    else:
        ref = math.prod(r["mid"] if use_mid else r["p_emp"] for r in rows)
        ref_src = "mid" if use_mid else "emp"
        ratio = claim / ref
    return {
        "schema": SCHEMA, "ts_utc": ts_utc, "ticket_id": ticket_id, "venue": venue,
        "stake_usd": stake_usd, "n_legs": len(rows), "protected_picks": protected_picks,
        "joint_claim": claim, "claim_src": claim_src,
        "joint_ref": ref, "ref_src": ref_src, "joint_overclaim": ratio,
        "breakeven_payout_usd": None if not ref else stake_usd / ref,
        "flag_booster_joint_overclaim": bool(
            ratio is not None and len(rows) >= MIN_BOOSTER_LEGS and ratio > OVERCLAIM_FLAG),
        "n_prot_twin_lt90": sum(r["flag_prot_twin_lt90"] for r in rows),
        "legs": rows,
        "proposal_checks": proposal_checks or [],
    }


def _selftest():
    # 1. Normal claim at 1.96 SD is 97.5%.
    assert abs(norm_p(1.96 * 13.5, 13.5) - 0.975) < 1e-3
    # 2. Empirical share with half-count smoothing.
    assert abs(emp_p([-1.0, 0.0, 1.0, 30.0], 21.25, "up") - 3.5 / 5.0) < 1e-12
    assert abs(emp_p([-30.0, 0.0, 1.0, 2.0], 21.25, "dn") - 3.5 / 5.0) < 1e-12
    # 3. Cell Brier equals the event-level mean.
    p, ys = 0.9, [1, 1, 1, 0]
    assert abs(brier_cell(p, sum(ys) / 4.0) - sum((p - y) ** 2 for y in ys) / 4.0) < 1e-12
    # 4. A 15-leg slate at the report's middle rung: Normal 96.31%, empirical 94.77%.
    legs = [{"sport": "nfl", "ticker": "KXNFLTOTAL-X-%d" % i, "leg_class": "TAIL_TOTAL_NO",
             "side": "no", "p_norm": 0.9631, "p_emp": 0.9477} for i in range(15)]
    t = ticket_audit("t1", "kalshi", legs, 10.0)
    assert t["ref_src"] == "emp" and t["flag_booster_joint_overclaim"]
    assert abs(t["joint_overclaim"] - (0.9631 / 0.9477) ** 15) < 1e-9
    # 5. Fewer than 8 legs never flags.
    assert not ticket_audit("t2", "kalshi", legs[:7], 10.0)["flag_booster_joint_overclaim"]
    # 6. Tight mids on every leg switch the reference to the mid.
    q = [dict(l, ask=0.96, bid=0.94) for l in legs]
    assert ticket_audit("t3", "kalshi", q, 10.0)["ref_src"] == "mid"
    # 7. Design guard.
    assert not proposal_check("p", 0.060965, 0.060970)["flag_leak_suspect"]
    assert proposal_check("p", 0.0600, 0.0610)["flag_leak_suspect"]
    # 8. Scope and standing rules.
    for bad in ({"sport": "soccer", "p_norm": 0.9, "p_emp": 0.9},):
        try:
            leg_row(bad)
            raise AssertionError("scope check failed")
        except ValueError:
            pass
    try:
        ticket_audit("d", "dabble", legs, 10.0)
        raise AssertionError("16-leg check failed")
    except ValueError:
        pass
    print("selftest ok")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--selftest":
        _selftest()
    else:
        for line in sys.stdin:
            line = line.strip()
            if line:
                t = json.loads(line)
                print(json.dumps(ticket_audit(
                    t["ticket_id"], t["venue"], t["legs"], t.get("stake_usd", 0.0),
                    claim_src=t.get("claim_src", "p_norm"),
                    protected_picks=t.get("protected_picks", True),
                    ts_utc=t.get("ts_utc"))))
