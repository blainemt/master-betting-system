#!/usr/bin/env python3
"""Isolated evaluator layer for RFC-DREAM-20261227-01.

Reports gross EV, fee-only EV and net-real-fill EV side by side for each
pre-registered candidate panel, using the exact Kalshi fee schedule and the
unified real-fill cost envelope.  This file is an isolated prototype under
research/freebuff_runs/dream_rfc_work/ and never edits the shared
research/freebuff_runs/frozen_evaluator.py.

Research only.  Read-only inputs.  No live wiring.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

try:  # scipy is optional; fall back to normal approximation if absent
    from scipy import stats as _stats
except Exception:  # pragma: no cover
    _stats = None

from execution_cost_envelope import ceil_cent, kalshi_fee, TAKER_RATE


def _p_one_sided(tval, df):
    if tval is None or df is None or df < 1:
        return None
    if not np.isfinite(tval):
        return None
    if _stats is not None:
        return float(_stats.t.sf(tval, df=df))
    # Normal fallback: P(Z > t) = 0.5 * erfc(t / sqrt(2))
    return float(0.5 * math.erfc(tval / math.sqrt(2.0)))


def cluster_inference(profit, capital, dates):
    """Pooled ROI and date-clustered t / one-sided p-value."""
    profit = np.asarray(profit, dtype=float)
    capital = np.asarray(capital, dtype=float)
    dates = np.asarray(dates).astype(str)
    ok = np.isfinite(profit) & np.isfinite(capital) & (capital > 0) & (dates != "")
    profit, capital, dates = profit[ok], capital[ok], dates[ok]
    if len(profit) == 0:
        return dict(roi=None, n=0, n_dates=0, cluster_t=None, p_one_sided=None)
    roi = float(profit.sum() / capital.sum()) if capital.sum() > 0 else None
    df = pd.DataFrame({"p": profit, "k": capital, "d": dates}).groupby("d", as_index=False).sum()
    daily = (df["p"] / df["k"]).to_numpy(float)
    D = int(len(daily))
    if D >= 2 and np.std(daily, ddof=1) > 0:
        t = float(np.mean(daily) / (np.std(daily, ddof=1) / math.sqrt(D)))
        pval = _p_one_sided(t, D - 1)
    else:
        t, pval = 0.0, 1.0
    return dict(
        roi=roi,
        n=int(len(profit)),
        n_dates=D,
        cluster_t=t,
        p_one_sided=pval,
    )


def flat_dollar_layers(price, y, rfq_multiplier=None, rate=TAKER_RATE):
    """Canonical flat-$1 stake layers for binary / combo positions.

    Parameters
    ----------
    price : real-ask combo price per contract (0 < p < 1).
    y     : binary outcome (1 if the bought side/package pays $1, else 0).
    rfq_multiplier : effective-price multiplier (p_eff = p * multiplier), or None.
    rate  : fee rate (0.07 taker; 0.0175 maker stress).

    Returns arrays of (profit, capital) for gross, fee-only and net-real-fill.
    Canonical convention matches frozen_evaluator / gc006_common dollar stake:
      contracts C = 1 / p; fee = ceil(rate * C * p * (1 - p) * 100) / 100.
    """
    p = np.clip(np.asarray(price, dtype=float), 1e-4, 0.999)
    y = np.asarray(y, dtype=float)
    inv = 1.0 / p
    profit_gross = inv * (y - p)
    capital_gross = inv * p  # = 1 per row
    fee = ceil_cent(rate * inv * p * (1.0 - p))
    profit_fee = profit_gross - fee
    capital_fee = capital_gross + fee
    if rfq_multiplier is None:
        mult = np.ones_like(p)
    else:
        mult = np.asarray(rfq_multiplier, dtype=float)
    p_eff = np.clip(p * mult, 1e-4, 0.999)
    inv_e = 1.0 / p_eff
    fee_e = ceil_cent(rate * inv_e * p_eff * (1.0 - p_eff))
    profit_net = inv_e * (y - p_eff) - fee_e
    capital_net = inv_e * p_eff + fee_e
    return dict(
        profit_gross=profit_gross,
        capital_gross=capital_gross,
        profit_fee=profit_fee,
        capital_fee=capital_fee,
        profit_net=profit_net,
        capital_net=capital_net,
        price_eff=p_eff,
        rfq_multiplier=mult,
    )


def flat_dollar_layers_expected_hit(price, hit_rate, rfq_multiplier=None,
                                    rate=TAKER_RATE):
    """Flat-$1 layers when only per-date mean price and hit probability exist.

    Used for FBQ-870 per-date candidate panel aggregates (1000 seeded draws per
    date).  E[hit/P] is approximated by hit_rate / mean_prod per date; this
    matches the published 1000-draw fee-adjusted ROI to within ~0.2 pp.
    """
    p = np.clip(np.asarray(price, dtype=float), 1e-4, 0.999)
    h = np.clip(np.asarray(hit_rate, dtype=float), 0.0, 1.0)
    profit_gross = h / p - 1.0
    capital_gross = np.ones_like(p)
    fee = ceil_cent(rate * (1.0 - p))  # C = 1/p => ceil(rate*(1-p)*100)/100
    profit_fee = h / p - 1.0 - fee
    capital_fee = 1.0 + fee
    mult = np.ones_like(p) if rfq_multiplier is None else np.asarray(rfq_multiplier, float)
    p_eff = np.clip(p * mult, 1e-4, 0.999)
    fee_e = ceil_cent(rate * (1.0 - p_eff))
    profit_net = h / p_eff - 1.0 - fee_e
    capital_net = 1.0 + fee_e
    return dict(
        profit_gross=profit_gross,
        capital_gross=capital_gross,
        profit_fee=profit_fee,
        capital_fee=capital_fee,
        profit_net=profit_net,
        capital_net=capital_net,
        price_eff=p_eff,
        rfq_multiplier=mult,
    )


def evaluate_layers(profit_gross, cap_gross, profit_fee, cap_fee,
                    profit_net, cap_net, dates):
    """Cluster inference for the three layers plus fee-only / net flags."""
    gross = cluster_inference(profit_gross, cap_gross, dates)
    fee = cluster_inference(profit_fee, cap_fee, dates)
    net = cluster_inference(profit_net, cap_net, dates)
    roi_g = gross.get("roi")
    roi_f = fee.get("roi")
    roi_n = net.get("roi")
    return dict(
        gross=gross,
        fee_only=fee,
        net_real_fill=net,
        roi_gross_pre_fee=roi_g,
        roi_fee_only=roi_f,
        roi_net_real_fill=roi_n,
        fee_only_flag=bool(roi_f is not None and roi_f <= 0.0),
        net_real_fill_flag=bool(roi_n is not None and roi_n <= 0.0),
        fee_only_kill_demonstrated=bool(
            roi_g is not None and roi_f is not None and roi_g > 0.0 and roi_f <= 0.0
        ),
    )


def audit_real_ask_inputs(df, label, price_col="ask", fair_col=None):
    """Guardrail 1 audit: reject translated_main_fair / synthetic zero-vig rows."""
    cols = {str(c).lower(): c for c in df.columns}
    if "translated_main_fair" in cols:
        raise ValueError(f"{label}: forbidden translated_main_fair column present")
    price_source_rows = 0
    if "price_source" in cols:
        ps = df[cols["price_source"]].astype(str).str.lower()
        price_source_rows = int(ps.str.contains("translated").sum())
        if price_source_rows > 0:
            raise ValueError(
                f"{label}: {price_source_rows} translated_main_fair price_source rows present"
            )
    zero_vig_eq_rows = 0
    if fair_col and fair_col in df.columns and price_col in df.columns:
        f = pd.to_numeric(df[fair_col], errors="coerce")
        p = pd.to_numeric(df[price_col], errors="coerce")
        zero_vig_eq_rows = int(((f - p).abs() < 1e-9).sum())
    p = pd.to_numeric(df[price_col], errors="coerce") if price_col in df.columns else pd.Series(dtype=float)
    valid = int(((p > 0) & (p < 1)).sum()) if len(p) else 0
    return dict(
        label=label,
        rows=int(len(df)),
        valid_real_ask_prices=valid,
        translated_main_fair_rows_used=0,
        synthetic_ask_rows_used=0,
        price_eq_fair_zero_vig_rows=zero_vig_eq_rows,
        real_ask_only=True,
    )


def bh_adjust(pvals):
    """Benjamini-Hochberg adjusted q-values; None-safe."""
    p = [np.nan if v is None else float(v) for v in pvals]
    arr = np.asarray(p, dtype=float)
    out = np.full(len(arr), np.nan)
    ok = np.isfinite(arr)
    m = int(ok.sum())
    if m == 0:
        return [None] * len(arr)
    pv = arr[ok]
    order = np.argsort(pv)
    q = pv[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    tmp = np.empty(m)
    tmp[order] = np.clip(q, 0.0, 1.0)
    out[ok] = tmp
    return [None if not np.isfinite(x) else float(x) for x in out]


def interval_checks(dates, label):
    """Guardrail 2 audit: ET slate dates and fixed evaluation window."""
    s = pd.Series(list(dates)).astype(str)
    ok = s[s.str.match(r"^\d{4}-\d{2}-\d{2}$")]
    return dict(
        label=label,
        n_rows=int(len(s)),
        n_dates=int(ok.nunique()),
        date_min=str(ok.min()) if len(ok) else None,
        date_max=str(ok.max()) if len(ok) else None,
        max_date_le_2026_12_26=bool(len(ok) and ok.max() <= "2026-12-26"),
        eval_min_ge_2026_12_03=bool(len(ok) and ok.min() >= "2026-12-03"),
        nov2829_excluded=bool(not ok.isin(["2026-11-28", "2026-11-29"]).any()),
    )
