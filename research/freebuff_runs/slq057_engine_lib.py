import math
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
SEED = 470

B_BOOT = 2000

TAKER = 0.07

def kalshi_fee(price, rate=TAKER):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0

def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return out

def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    adj = np.empty(m)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * pv[idx]))
        adj[idx] = run
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out

def _codes(clusters):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str).to_numpy(), sort=False)
    return codes, len(uniq)

def boot_delta(delta, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(delta, float)
    codes, C = _codes(clusters)
    if C < 2 or len(d) == 0:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=None)
    vals = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    vb = vals[idx].sum(1)
    cb = cnts[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        mb = np.where(cb > 0, vb / cb, np.nan)
    mb = mb[np.isfinite(mb)]
    if len(mb) < 2:
        return dict(ci=[None, None], p_two=1.0, n_clusters=int(C), point=float(np.mean(d)))
    p_lo = (np.sum(mb <= 0) + 1) / (len(mb) + 1)
    p_hi = (np.sum(mb >= 0) + 1) / (len(mb) + 1)
    return dict(ci=[float(np.percentile(mb, 2.5)), float(np.percentile(mb, 97.5))],
                p_two=float(min(1.0, 2 * min(p_lo, p_hi))), n_clusters=int(C),
                point=float(np.mean(d)))

BANK_F_GRID = (0.001, 0.005, 0.01, 0.02, 0.05)

BANK_B = 500

BANK_HORIZON_BLOCKS = 300

def boot_roi_p(profit, cost, clusters, B=B_BOOT, seed=SEED):
    """Cluster-bootstrap ROI with one-sided p(ROI<=0) and two-sided p."""
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    codes, C = m470._codes(clusters)
    if C < 2 or len(profit) == 0:
        return dict(ci=[None, None], p_two=1.0, p_le0=1.0, point=None, n_clusters=int(C))
    P = np.bincount(codes, weights=profit, minlength=C)
    K = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    pb = P[idx].sum(1)
    kb = K[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        rb = np.where(kb > 0, pb / kb, np.nan)
    rb = rb[np.isfinite(rb)]
    point = float(profit.sum() / cost.sum()) if cost.sum() > 0 else None
    if len(rb) < 2:
        return dict(ci=[None, None], p_two=1.0, p_le0=1.0, point=point, n_clusters=int(C))
    p_lo = float((np.sum(rb <= 0) + 1) / (len(rb) + 1))
    p_hi = float((np.sum(rb >= 0) + 1) / (len(rb) + 1))
    return dict(ci=[float(np.percentile(rb, 2.5)), float(np.percentile(rb, 97.5))],
                p_two=float(min(1.0, 2.0 * min(p_lo, p_hi))), p_le0=p_lo,
                point=point, n_clusters=int(C))

def boot_roi_diff(profit_p, cost_p, profit_h, cost_h, clusters, B=B_BOOT, seed=SEED):
    """Paired cluster-bootstrap difference in ROI (policy - hold)."""
    pp = np.asarray(profit_p, float); cp = np.asarray(cost_p, float)
    ph = np.asarray(profit_h, float); ch = np.asarray(cost_h, float)
    codes, C = m470._codes(clusters)
    if C < 2 or len(pp) == 0:
        return dict(ci=[None, None], p_two=1.0, p_le0=1.0, point=None, n_clusters=int(C))
    Pp = np.bincount(codes, weights=pp, minlength=C)
    Kp = np.bincount(codes, weights=cp, minlength=C)
    Ph = np.bincount(codes, weights=ph, minlength=C)
    Kh = np.bincount(codes, weights=ch, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C), dtype=np.int32)
    with np.errstate(divide="ignore", invalid="ignore"):
        rp = np.where(Kp[idx].sum(1) > 0, Pp[idx].sum(1) / Kp[idx].sum(1), np.nan)
        rh = np.where(Kh[idx].sum(1) > 0, Ph[idx].sum(1) / Kh[idx].sum(1), np.nan)
    dr = (rp - rh)
    dr = dr[np.isfinite(dr)]
    point = float(pp.sum() / cp.sum() - ph.sum() / ch.sum()) if cp.sum() > 0 and ch.sum() > 0 else None
    if len(dr) < 10:
        return dict(ci=[None, None], p_two=1.0, p_le0=1.0, point=point, n_clusters=int(C))
    p_lo = float((np.sum(dr <= 0) + 1) / (len(dr) + 1))
    p_hi = float((np.sum(dr >= 0) + 1) / (len(dr) + 1))
    return dict(ci=[float(np.percentile(dr, 2.5)), float(np.percentile(dr, 97.5))],
                p_two=float(min(1.0, 2.0 * min(p_lo, p_hi))), p_le0=p_lo,
                point=point, n_clusters=int(C))

def bankroll_metrics_batch(arms_profit_cost, date_labels, f_grid=BANK_F_GRID,
                           B=BANK_B, horizon=BANK_HORIZON_BLOCKS, seed=SEED):
    """Deterministic chronological + ET-date-block bootstrap bankroll metrics.

    arms_profit_cost: dict arm -> (profit array, cost array)
    r_k = profit_k / cost_k; bankroll return per position at fixed fraction f:
        dlog_k = log(1 + f * r_k)
    Escape target: $10 -> $1,000,000 (log gain ln(1e5)).
    Ruin threshold: equity <= $0.01 (log relative <= ln(0.001)).
    Bootstrap horizon: `horizon` ET-date blocks drawn with replacement.
    """
    date_labels = pd.Series(np.asarray(date_labels).astype(str))
    blocks = sorted(date_labels.unique().tolist())
    nblocks = len(blocks)
    out = {}
    for arm, (profit, cost) in arms_profit_cost.items():
        profit = np.asarray(profit, float); cost = np.asarray(cost, float)
        r = np.where(cost > 0, profit / cost, 0.0)
        # ensure 1+f*r > 0
        arms_out = {}
        for f in f_grid:
            lr = np.log(np.maximum(1.0 + f * r, 1e-12))
            eq = 10.0 * np.exp(np.cumsum(lr))
            peak = np.maximum.accumulate(np.concatenate([[10.0], eq]))[1:]
            with np.errstate(divide="ignore", invalid="ignore"):
                dd = 1.0 - eq / np.where(peak > 0, peak, np.nan)
            maxdd = float(np.nanmax(dd)) if len(dd) else None
            # date-block sums
            dfb = pd.DataFrame({"d": date_labels.to_numpy(), "lr": lr})
            L = dfb.groupby("d")["lr"].sum().reindex(blocks).fillna(0.0).to_numpy(float)
            rng = np.random.default_rng(seed + 17)
            idx = rng.integers(0, nblocks, size=(B, horizon), dtype=np.int32)
            cum = np.cumsum(L[idx], axis=1)
            esc = cum >= math.log(1e6 / 10.0)
            ruin = cum <= math.log(0.01 / 10.0)
            any_esc = esc.any(1); any_ruin = ruin.any(1)
            first_esc = np.where(any_esc, esc.argmax(1), horizon + 1)
            first_ruin = np.where(any_ruin, ruin.argmax(1), horizon + 1)
            escaped = any_esc & (first_esc < first_ruin)
            ruined = any_ruin & ~escaped
            arms_out[str(f)] = dict(
                e_log_wealth=fmt(float(np.mean(lr)), 6),
                final_equity=fmt(float(eq[-1]) if len(eq) else 10.0, 4),
                max_drawdown=fmt(maxdd, 5),
                escape_prob_1e6=fmt(float(escaped.mean()), 5),
                ruin_prob=fmt(float(ruined.mean()), 5),
                survival_prob=fmt(float(1.0 - ruined.mean()), 5),
            )
        out[arm] = arms_out
    return out, dict(bank_f_grid=[str(x) for x in f_grid], B=int(B),
                     horizon_blocks=int(horizon), date_blocks=int(nblocks),
                     note=("fixed-fraction bankroll: log(1+f*profit/cost) per position; "
                           "chronological max drawdown over full panel; escape/ruin via "
                           "ET-date-block bootstrap paths (target $1M from $10, ruin <=$0.01)."))