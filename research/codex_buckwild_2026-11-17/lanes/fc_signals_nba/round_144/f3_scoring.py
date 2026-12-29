"""Arithmetic aid for existing F3 protocol; only call with independently vetted rows.

No file, network, database, provenance, eligibility or settlement authentication.
One row per game. Synthetic tests do not establish predictive/economic evidence.
"""
import math
import numpy as np


def fee(p):
    return 0.07 * p * (1 - p)


def by_adjust(p_values):
    """BY step-up adjusted p-values in input order, counting supplied tests."""
    p = np.asarray(p_values, dtype=float)
    if len(p) == 0 or not np.all(np.isfinite(p)) or np.any((p < 0) | (p > 1)):
        raise ValueError("provide finite p-values in [0, 1]")
    m = len(p)
    order = np.argsort(p, kind="stable")
    adjusted_sorted = p[order] * m * sum(1 / i for i in range(1, m + 1)) / np.arange(1, m + 1)
    adjusted_sorted = np.minimum.accumulate(adjusted_sorted[::-1])[::-1]
    result = np.empty(m)
    result[order] = np.minimum(1, adjusted_sorted)
    return result


def sign_flip_p(values, rng, draws=10000):
    x = np.asarray(values, dtype=float)
    observed = abs(x.mean())
    extreme = 0
    for start in range(0, draws, 256):
        count = min(256, draws - start)
        signs = rng.integers(0, 2, size=(count, len(x))) * 2 - 1
        extreme += int(np.sum(np.abs((signs * x).mean(axis=1)) >= observed - 1e-14))
    return (extreme + 1) / (draws + 1)


def ll(y, p):
    return -(y * np.log(p) + (1 - y) * np.log1p(-p))


def score(rows, seed=139, bootstrap_draws=2000, sign_draws=10000):
    """Score F3, assumes one independently authenticated binary game per row.

    Fields: game_id, outcome (money side 0/1), bid, ask, opposite_ask.
    Decimal prices; caller is responsible for ALL original eligibility gates.
    """
    if len(rows) < 2:
        raise ValueError("at least two games required for arithmetic intervals")
    ids = [r["game_id"] for r in rows]
    if any(not isinstance(x, str) or not x.strip() for x in ids) or len(set(ids)) != len(ids):
        raise ValueError("game IDs must be unique nonempty strings")
    values = np.array([[r["outcome"], r["bid"], r["ask"], r["opposite_ask"]] for r in rows], dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("non-finite data")
    y, bid, ask, opposite = values.T
    if not np.isin(y, [0, 1]).all() or np.any(bid < 0) or np.any(bid > ask):
        raise ValueError("invalid outcome or bid")
    if np.any((ask <= 0) | (ask >= 1) | (opposite <= 0) | (opposite >= 1)):
        raise ValueError("both observed asks must be strictly between 0 and 1")
    if bootstrap_draws < 1 or sign_draws < 1:
        raise ValueError("draw counts must be positive")
    mid = (bid + ask) / 2
    if np.any((mid <= 0) | (mid >= 1)):
        raise ValueError("midpoint must be strictly between 0 and 1")
    rng_boot = np.random.default_rng(seed)
    rng_sign = np.random.default_rng(seed)
    # Whole games are the units: row selection resamples the outcome, cost, and score together.
    draws = rng_boot.integers(0, len(rows), size=(bootstrap_draws, len(rows)))
    results = {}
    pvalues = []
    names = []
    for direction, forecast, side_y, cost in (
        ("follow", np.clip(mid + .03, .001, .999), y, ask),
        ("fade", np.clip(mid - .03, .001, .999), 1 - y, opposite),
    ):
        gain = ll(y, mid) - ll(y, forecast)
        net = side_y - cost - fee(cost)
        stress_mask = cost + .01 <= 1 + 1e-12
        stress_cost = np.minimum(cost[stress_mask] + .01, 1)
        stress_net = side_y[stress_mask] - stress_cost - fee(stress_cost)
        # For stress, sample all original games and omit invalid price entries from
        # each replicate; a replicate with no valid rows is undefined and excluded.
        boot_valid = stress_mask[draws]
        stress_all_cost = np.where(stress_mask, np.minimum(cost + .01, 1), 0)
        stress_all_net = np.where(stress_mask, side_y - stress_all_cost - fee(stress_all_cost), 0)
        stress_nets = stress_all_net[draws].sum(axis=1)
        stress_costs = stress_all_cost[draws].sum(axis=1)
        stress_counts = boot_valid.sum(axis=1)
        valid_reps = stress_counts > 0

        def interval(x):
            return [float(v) for v in np.percentile(x, [2.5, 97.5])] if len(x) else None

        res = {
            "n_games": len(rows), "mean_mid": float(mid.mean()), "mean_yes_ask": float(ask.mean()),
            "hit_money_side": float(y.mean()), "mean_prediction": float(forecast.mean()),
            "ll_mid": float(ll(y, mid).mean()), "ll_yes_ask": float(ll(y, ask).mean()),
            "ll_model": float(ll(y, forecast).mean()), "ll_gain_vs_mid": float(gain.mean()),
            "ll_gain_vs_ask": float((ll(y, ask) - ll(y, forecast)).mean()),
            "brier_mid": float(np.mean((y - mid) ** 2)), "brier_yes_ask": float(np.mean((y - ask) ** 2)),
            "brier_model": float(np.mean((y - forecast) ** 2)),
            "net_per_contract": float(net.mean()), "roi_on_ask": float(net.sum() / cost.sum()),
            "ll_gain_ci": interval(gain[draws].mean(axis=1)),
            "net_ci": interval(net[draws].mean(axis=1)),
            "roi_ci": interval(net[draws].sum(axis=1) / cost[draws].sum(axis=1)),
            "stress_n": int(stress_mask.sum()), "stress_excluded": int((~stress_mask).sum()),
            "stress_net_per_contract": float(stress_net.mean()) if len(stress_net) else None,
            "stress_roi": float(stress_net.sum() / stress_cost.sum()) if len(stress_net) else None,
            "stress_net_ci": interval(stress_nets[valid_reps] / stress_counts[valid_reps]),
            "stress_roi_ci": interval(stress_nets[valid_reps] / stress_costs[valid_reps]),
            "stress_bootstrap_replicates_excluded": int((~valid_reps).sum()),
        }
        for metric, x in (("ll_gain", gain), ("net", net)):
            name = f"{direction}_{metric}"
            names.append(name)
            pvalues.append(sign_flip_p(x, rng_sign, sign_draws))
        results[direction] = res
    corrected = by_adjust(pvalues)
    return {"directions": results, "tests_run": len(names), "planned_tests": 4,
            "p_values": dict(zip(names, map(float, pvalues))),
            "by_q_values": dict(zip(names, map(float, corrected))),
            "bootstrap_draws": bootstrap_draws, "sign_flip_draws": sign_draws,
            "seed": seed, "global_family_size": None}
