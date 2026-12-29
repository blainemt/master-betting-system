#!/usr/bin/env python3
"""RFC-DREAM-20261227-01 isolated prototype: Unified Real-Fill Cost Envelope.

Research only.  Read-only inputs.  No live wiring, no orders, no trading APIs.

What this module provides
-------------------------
1. Exact Kalshi fee schedule, rounded UP to the next cent per order:
       fee = ceil(rate * C * p * (1 - p) * 100) / 100   dollars
   taker rate = 0.07, maker rate = 0.0175.
   Flat-$1 stake helper uses C = 1 / p (matches frozen_evaluator.py dollar stake).
2. ``rfq_premium(...)`` / ``rfq_multiplier_vector(...)``:
   empirical RFQ combo price premium fitted from the FBQ-853 fill panel
   (M1_primary regression: log(p_fill / prod(leg asks)) on log_n_legs,
   modal_game_share, mean_leg_ask, max_age_min) plus a conservative empirical
   haircut floor from W4/DISC-002 (h = 0.834 stress, h = 0.862 optimistic).
   Product-priced combos use the larger of the M1 prediction and the floor.
   Synthetic sum-cost overlays (not product-priced) use the haircut anchor only.
   Single-leg trades (n_legs <= 1) carry no RFQ combo premium.
3. ``maker_adverse_selection(...)``:
   wraps the reusable FBQ-400 ``maker_fill_simulator.py`` against
   ``fbq404_work/shadow_sim.parquet`` (strict crossing rule: min ask <= L at
   bid and bid+1c) and returns fill-conditional E[y | fill], E[y], adverse
   selection (E[y|fill] - E[y]), and fill-conditional maker ROI.
"""
from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

TAKER_RATE = 0.07
MAKER_RATE = 0.0175

# FBQ-853 M1_primary (n=98 quote-matched RFQ fills, 10 ET dates, R2=0.2599).
# Target: y = log(p_fill / prod(real leg asks)); positive y = fill price above
# the product of real leg asks (RFQ haircut / drag).
FBQ853_M1 = dict(
    const=2.4617,
    log_n_legs=0.35698,
    modal_game_share=0.84999,
    mean_leg_ask=-4.10021,
    max_age_min=-0.00109,
)

# Empirical RFQ payout-retention haircut anchors (W4-D27 / DISC-002, also used
# by GC-006 E1/E6 and MA-03): payout retained h => effective price = price / h.
RFQ_HAIRCUT_STRESS_H = 0.834      # W4-D27 actual median / stress anchor
RFQ_HAIRCUT_OPTIMISTIC_H = 0.862  # DISC-002 empirical anchor
MAX_RFQ_MULTIPLIER = 5.0

# Mean leg-ask band centers used when a caller passes price_band only.
PRICE_BAND_MEAN_ASK = {
    "35-65": 0.50,
    "50-65": 0.575,
    "65-80": 0.725,
    "80-95": 0.88,
    "85-95": 0.90,
    "ALL": 0.85,
}


# ---------------------------------------------------------------------------
# Exact Kalshi fee schedule
# ---------------------------------------------------------------------------
def ceil_cent(x):
    """Round a dollar amount UP to the next cent, robust to float noise."""
    arr = np.asarray(x, dtype=float)
    cents = arr * 100.0
    r = np.round(cents, 6)
    out = np.ceil(r - 1e-9) / 100.0
    return float(out) if out.ndim == 0 else out


def kalshi_fee(contracts, price, rate=TAKER_RATE):
    """Exact per-order Kalshi ceil fee in dollars."""
    c = np.asarray(contracts, dtype=float)
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return ceil_cent(rate * c * p * (1.0 - p))


def kalshi_taker_fee_flat1(price):
    """Exact flat-$1 stake taker fee per order (C = 1 / price)."""
    p = np.clip(np.asarray(price, dtype=float), 1e-9, 1.0)
    return kalshi_fee(1.0 / p, p, TAKER_RATE)


def kalshi_maker_fee_flat1(price):
    """Exact flat-$1 stake maker-fee-series fee per order (C = 1 / price)."""
    p = np.clip(np.asarray(price, dtype=float), 1e-9, 1.0)
    return kalshi_fee(1.0 / p, p, MAKER_RATE)


def kalshi_fee_per_contract(price, rate=TAKER_RATE):
    """Exact per-contract fee in dollars (C = 1)."""
    return kalshi_fee(1.0, price, rate)


# ---------------------------------------------------------------------------
# Empirical RFQ premium / haircut (FBQ-853 + W4/DISC-002 anchors)
# ---------------------------------------------------------------------------
def rfq_multiplier_vector(n_legs, mean_leg_ask, modal_game_share,
                          max_age_min=60.0, stress_h=RFQ_HAIRCUT_STRESS_H,
                          product_priced=True, cap=MAX_RFQ_MULTIPLIER):
    """Vectorised RFQ effective-price multiplier (p_eff = p * multiplier).

    Product-priced combos: multiplier = max(exp(y_M1), empirical floor), where
      empirical floor = (1 / stress_h) * exp(b_log_n_legs * max(0, log(K/2))).
    Synthetic sum-cost overlays: multiplier = 1 / stress_h (no M1 extrapolation).
    Single-leg trades: multiplier = 1.0.
    """
    n = np.asarray(n_legs, dtype=float)
    ask = np.asarray(mean_leg_ask, dtype=float)
    share = np.asarray(modal_game_share, dtype=float)
    age = np.asarray(max_age_min, dtype=float)
    n_safe = np.maximum(n, 2.0)
    y_m1 = (FBQ853_M1["const"]
            + FBQ853_M1["log_n_legs"] * np.log(n_safe)
            + FBQ853_M1["modal_game_share"] * share
            + FBQ853_M1["mean_leg_ask"] * ask
            + FBQ853_M1["max_age_min"] * age)
    m1 = np.exp(np.clip(y_m1, -20.0, 20.0))
    if product_priced:
        floor = (1.0 / stress_h) * np.exp(
            FBQ853_M1["log_n_legs"] * np.maximum(0.0, np.log(n_safe / 2.0))
        )
        mult = np.maximum(m1, floor)
    else:
        # Synthetic sum-cost overlays are not product-priced; M1 regression is
        # fit on log(p_fill / prod(leg asks)), so use the haircut anchor only.
        floor = np.ones_like(n_safe) / stress_h
        mult = floor
    mult = np.where(n <= 1.0, 1.0, mult)
    mult = np.clip(mult, 1.0, cap)
    return mult


def rfq_premium(n_legs, price_band=None, corr_class=None, mean_leg_ask=None,
                modal_game_share=None, max_age_min=60.0,
                stress_h=RFQ_HAIRCUT_STRESS_H, product_priced=True,
                cap=MAX_RFQ_MULTIPLIER):
    """Scalar RFQ premium lookup returning multiplier and audit details."""
    n = float(n_legs)
    if mean_leg_ask is None:
        mean_leg_ask = PRICE_BAND_MEAN_ASK.get(str(price_band), 0.88)
    if modal_game_share is None:
        if corr_class in ("same_game", "same_game_overlay_sum_cost", "same_player"):
            modal_game_share = 1.0
        elif corr_class in ("cross_game", "cross_sport", "multi_leg_ticket"):
            modal_game_share = 1.0 / max(n, 1.0)
        else:
            modal_game_share = 1.0
    n_safe = max(n, 2.0)
    y_m1 = (FBQ853_M1["const"]
            + FBQ853_M1["log_n_legs"] * math.log(n_safe)
            + FBQ853_M1["modal_game_share"] * float(modal_game_share)
            + FBQ853_M1["mean_leg_ask"] * float(mean_leg_ask)
            + FBQ853_M1["max_age_min"] * float(max_age_min))
    m1 = float(math.exp(max(-20.0, min(20.0, y_m1))))
    if product_priced:
        floor = float((1.0 / stress_h) * math.exp(
            FBQ853_M1["log_n_legs"] * max(0.0, math.log(n_safe / 2.0))
        ))
        chosen = max(m1, floor)
    else:
        floor = float(1.0 / stress_h)
        chosen = floor
    mult = 1.0 if n <= 1.0 else float(min(cap, max(1.0, chosen)))
    return dict(
        n_legs=n,
        price_band=price_band,
        corr_class=corr_class,
        mean_leg_ask=float(mean_leg_ask),
        modal_game_share=float(modal_game_share),
        max_age_min=float(max_age_min),
        product_priced=bool(product_priced),
        stress_h=float(stress_h),
        m1_log_ratio=float(y_m1),
        m1_multiplier=m1,
        empirical_floor_multiplier=floor,
        multiplier=mult,
        effective_haircut_h=float(1.0 / mult) if mult > 0 else 1.0,
    )


# ---------------------------------------------------------------------------
# Maker adverse-selection layer (FBQ-400 / AP-1615 / CoS-064 guardrail 3)
# ---------------------------------------------------------------------------
def _find_existing(paths):
    for p in paths:
        if p is None:
            continue
        q = Path(p)
        if q.exists():
            return q
    return None


def _load_maker_module(module_path=None):
    candidates = [
        module_path,
        Path(__file__).resolve().parent / "input" / "maker_fill_simulator.py",
        Path("/workspace/master-betting/research/freebuff_runs/maker_fill_simulator.py"),
        Path("/workspace/master-betting/research/freebuff_runs/fbq667_work/maker_fill_simulator.py"),
        Path("/workspace/master-betting/research/freebuff_runs/fbq732_work/maker_fill_simulator.py"),
    ]
    found = _find_existing(candidates)
    if found is None:
        raise FileNotFoundError(
            "maker_fill_simulator.py not found; pass module_path or stage it under input/"
        )
    spec = importlib.util.spec_from_file_location("maker_fill_simulator_rfc", str(found))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, str(found)


def _num_or_none(v):
    if v is None:
        return None
    try:
        f = float(v)
    except Exception:
        return None
    if not np.isfinite(f):
        return None
    return f


def _ci_pair(pair):
    if pair is None:
        return None
    vals = [_num_or_none(x) for x in pair]
    return vals if all(v is not None for v in vals) else None


def maker_adverse_selection(shadow_sim_path, B=1000, band_B=500, seed=404,
                            module_path=None, bands=None):
    """Run FBQ-400 fill-conditional maker simulation on shadow_sim.parquet.

    Returns compact point estimates and date/game clustered CIs for:
      - bid (strict min ask <= L at bid)
      - bid+1c passive capped (L = min(bid+1c, ask-1c))
      - bid+1c raw (L = bid+1c; sensitivity only)
    and the same metrics in ask-price bands.
    """
    mfs, mod_path = _load_maker_module(module_path)
    df = mfs.standardize_shadow_cache(str(shadow_sim_path))
    if bands is None:
        bands = [
            ("ALL", 0.0, 1.0001),
            ("35-65", 0.35, 0.65),
            ("65-80", 0.65, 0.80),
            ("80-95", 0.80, 0.95),
            ("80-85", 0.80, 0.85),
            ("85-95", 0.85, 0.95),
        ]
    modes = [
        ("L_bid", "L_bid", "fill_bid", "bid"),
        ("L_1c_passive_capped", "L_1c", "fill_1c", "bid1c"),
        ("L_1c_raw", "L_1c_raw", "fill_1c_raw", "bid1c_raw"),
    ]

    def cell_to_json(res):
        if res is None:
            return None
        p = res.get("point", {})
        ci_d = res.get("ci_date", {}) or {}
        ci_g = res.get("ci_gid", {}) or {}
        return dict(
            n=int(p.get("n", 0)) if p.get("n") is not None else 0,
            n_fill=int(p.get("n_fill", 0)) if p.get("n_fill") is not None else 0,
            fill_rate=_num_or_none(p.get("fill_rate")),
            y_all=_num_or_none(p.get("y_all")),
            y_fill=_num_or_none(p.get("y_fill")),
            y_unfilled=_num_or_none(p.get("y_unfilled")),
            adverse_vs_all=_num_or_none(p.get("adverse_vs_all")),
            adverse_vs_unfilled=_num_or_none(p.get("adverse_vs_unfilled")),
            mean_ask=_num_or_none(p.get("mean_ask")),
            roi_uncond_ceil=_num_or_none(p.get("roi_uncond_ceil")),
            roi_fill_ceil=_num_or_none(p.get("roi_fill_ceil")),
            roi_fill_ceil_taker07=_num_or_none(p.get("roi_fill_ceil_07")),
            n_dates=p.get("n_dates"),
            n_games=p.get("n_games"),
            ci_date=dict(
                fill_rate=_ci_pair(ci_d.get("fill_rate")),
                y_fill=_ci_pair(ci_d.get("y_fill")),
                adverse_vs_all=_ci_pair(ci_d.get("adverse_vs_all")),
                roi_fill_ceil=_ci_pair(ci_d.get("roi_fill_ceil")),
            ),
            ci_gid=dict(
                fill_rate=_ci_pair(ci_g.get("fill_rate")),
                y_fill=_ci_pair(ci_g.get("y_fill")),
                adverse_vs_all=_ci_pair(ci_g.get("adverse_vs_all")),
                roi_fill_ceil=_ci_pair(ci_g.get("roi_fill_ceil")),
            ),
        )

    out_modes = {}
    for name, limit_col, fill_col, label in modes:
        entry = dict(
            limit_col=limit_col,
            fill_col=fill_col,
            label=label,
            overall=cell_to_json(mfs.cell_stats(
                df, limit_col, fill_col, B=B, seed=seed, rate=mfs.FEE_MAKER_RATE
            )),
            bands={},
        )
        for bname, lo, hi in bands:
            if bname == "ALL":
                continue
            sub = df[(df["ask"] > lo) & (df["ask"] <= hi)]
            if len(sub) < 100:
                continue
            entry["bands"][bname] = cell_to_json(mfs.cell_stats(
                sub, limit_col, fill_col, B=band_B, seed=seed + 7,
                rate=mfs.FEE_MAKER_RATE
            ))
        out_modes[name] = entry

    # Summarise measured adverse selection range (band negative deltas).
    neg_deltas = []
    for m in out_modes.values():
        for bname, cell in m["bands"].items():
            if cell and cell.get("adverse_vs_all") is not None:
                neg_deltas.append(cell["adverse_vs_all"])
    overall_adv = {
        k: out_modes[k]["overall"]["adverse_vs_all"]
        for k in out_modes
        if out_modes[k]["overall"]
    }
    return dict(
        source=str(shadow_sim_path),
        simulator_module=mod_path,
        n_rows=int(len(df)),
        n_dates=int(df["slate_date"].nunique()),
        date_min=str(df["slate_date"].min()),
        date_max=str(df["slate_date"].max()),
        strict_crossing_rule="fill iff future/pretip min ask <= L (strict min ask <= L at bid and bid+1c)",
        maker_fee_rate=mfs.FEE_MAKER_RATE,
        taker_stress_rate=mfs.FEE_TAKER_RATE,
        B_overall=int(B),
        B_bands=int(band_B),
        seed=int(seed),
        modes=out_modes,
        overall_adverse_vs_all=overall_adv,
        band_adverse_vs_all_min=_num_or_none(min(neg_deltas)) if neg_deltas else None,
        band_adverse_vs_all_max=_num_or_none(max(neg_deltas)) if neg_deltas else None,
        note=(
            "Raw shadow_quotes.db was offloaded by Backup Bot; this runs "
            "maker_fill_simulator.py on fbq404_work/shadow_sim.parquet as required. "
            "Adverse selection is priced into maker execution; the 10 benchmark "
            "candidate panels are taker/combo execution class, so no maker-priced "
            "ROI is claimed for them."
        ),
    )


def json_safe(obj):
    """Recursively make numpy/pandas scalars JSON safe."""
    if isinstance(obj, dict):
        return {str(k): json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [json_safe(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return None if not np.isfinite(float(obj)) else float(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, float):
        return None if not math.isfinite(obj) else obj
    if isinstance(obj, (pd.Timestamp,)):
        return str(obj)
    return obj


def dump_json(obj, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as fh:
        json.dump(json_safe(obj), fh, indent=2)
    return str(path)


if __name__ == "__main__":
    # Tiny self-check of fee schedule and RFQ premium (no files written).
    print("taker_flat1(0.70) =", kalshi_taker_fee_flat1(0.70))
    print("rfq pair same-game 0.85 =", rfq_premium(2, mean_leg_ask=0.85, corr_class="same_game"))
    print("rfq 12-leg 0.90 cross-game =", rfq_premium(12, mean_leg_ask=0.90, corr_class="cross_game"))
