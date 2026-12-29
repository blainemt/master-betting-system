#!/usr/bin/env python3
"""FBQ-508: Live Halftime Conditional Cash-Out & Partial-Hedge Policy on
Pregame NCAAB/NBA Positions (log-wealth, drawdown, survival/escape).

Research only. Read-only derived inputs; zero live wiring, zero API calls, zero bets.
Builds on FBQ-470 / FBQ-469 / FBQ-461 reusable builders + FBQ-400 maker_fill_simulator.

Method
------
We hold a pregame total position (NCAAB historical F1/F2; NBA Dec-2026 real Kalshi
pregame tickers joined to real live start-of-2H bid/ask). At halftime the
HALF_REGIME_FULL (NCAAB) / HALF_BOX (NBA) model gives p_2H for each side.
The fee-adjusted certainty-equivalent exit edge is
    edge_opp = p_2H(opposite) - live_ask(opposite) - fee_taker(live_ask(opposite))
             = live_bid(held) - fee_taker(live_bid(held)) - p_2H(held)
(a sell at live bid is economically the opposite-side buy at live ask).
Policies triggered when edge_opp >= tau:
  * HOLD                  : hold to settlement.
  * CASH_FULL(tau)        : sell entire position at live bid (taker fee).
  * HEDGE_KELLY(tau,kap)  : buy h = clip(kappa*f_kelly/c_opp, 0, 1) opposite contracts.
  * HEDGE_FIX50(tau)      : buy 0.5 opposite contracts.
A literal-sign sensitivity (sell when p_2H(held) - live_bid > tau) is also logged.

CoS-064 guardrails:
  G1: translated_main_fair rows are never used for ROI/EDGE/FIX claims; NCAAB
      historical input is real-vig book_game_contract; F3 ROI uses real Kalshi asks.
  G2: UTC -> America/New_York ET slate_date joins everywhere; Nov 28-29 excluded;
      full 15+ ET-date / 23k+ leg Dec-2026 quote_time_log + results.jsonl gate.
  G3: maker simulation runs maker_fill_simulator.py on fbq404_work/shadow_sim.parquet
      (strict min ask <= L crossing; diagnostic only because <15 shadow ET dates).
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import shutil
import subprocess
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import t as tdist

STUDY = "FBQ-508"
STEM = "fbq508_fbq470_c2_halftime_conditional_cashout_hedge_log_wealth"
T0 = time.time()
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
WORK = HERE / "fbq508_work"
WORK.mkdir(exist_ok=True)
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
NCAAB_QUOTES = REPO / "research/ncaab/capture/quotes.jsonl"
NCAAB_EVENT_MAP = REPO / "research/ncaab/capture/event_game_map.json"
NCAAB_CAPTURE_GLOB = str(REPO / "research/live_game/capture/*.jsonl")
NCAAB_FWD_ROWS = REPO / "research/live_game/ncaab_forward/forward_score_rows.jsonl.gz"
ET = ZoneInfo("America/New_York")

SEED = 508
B_BOOT = 2000
TAKER = 0.07
MAKER = 0.0175
SPREAD_MAX = 0.05
MIN_CELL_N = 20
NOV_EXCL = ["2026-11-28", "2026-11-29"]
BANK_F_GRID = (0.001, 0.005, 0.01, 0.02, 0.05)
BANK_F_MAIN = 0.02
BANK_B = 500
BANK_HORIZON_BLOCKS = 300

TESTS = []
_SEED_CTR = [0]


def log(msg):
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def next_seed():
    _SEED_CTR[0] += 1
    return SEED * 1000 + _SEED_CTR[0]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


log("loading reusable FBQ-470 builder module (FBQ-469 NCAAB, FBQ-461 NBA, maker sim) ...")
m470 = load_module("fbq508_m470", HERE / "fbq470_strat_live_halftime_total_variance_hedge_frontier.py")
m469 = m470.m469
m461 = m470.m461
ms = m470.ms

fmt = m470.fmt
fnum = m470.fnum
ci_str = m470.ci_str
md_table = m470.md_table
sanitize = m470.sanitize
kalshi_fee = m470.kalshi_fee
ll_vec = m470.ll_vec
ols_slope = m470.ols_slope
bh_adjust = m470.bh_adjust
holm_adjust = m470.holm_adjust
boot_delta = m470.boot_delta
boot_roi = m470.boot_roi
boot_bust_diff = m470.boot_bust_diff

NC_PRIMARY = "HALF_REGIME_FULL"
NBA_PRIMARY = getattr(m470, "NBA_PRIMARY", "HALF_BOX")
if NBA_PRIMARY not in getattr(m470, "NBA_SPECS", {}):
    NBA_PRIMARY = "HALF_BOX"


def add_test(**rec):
    TESTS.append(rec)
    return rec


def utc_to_et_date(s):
    try:
        t = pd.Timestamp(s)
        if t.tzinfo is None:
            t = t.tz_localize("UTC")
        return t.tz_convert("America/New_York").strftime("%Y-%m-%d")
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Bootstrap helpers (ET-date-block and gid clustered)
# ---------------------------------------------------------------------------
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


# ---------------------------------------------------------------------------
# Policy engine
# ---------------------------------------------------------------------------
POLICY_ARMS = [
    ("cash_full_tau02", "cash", 0.02),
    ("cash_full_tau03", "cash", 0.03),
    ("cash_full_tau05", "cash", 0.05),
    ("hedge_kelly_tau02", "hedge_kelly", 0.02),
    ("hedge_kelly_tau03", "hedge_kelly", 0.03),
    ("hedge_kelly_tau05", "hedge_kelly", 0.05),
    ("hedge_fix50_tau03", "hedge_fix50", 0.03),
]
SENS_ARMS = [
    ("cash_literal_tau05", "literal", 0.05),
    ("cash_literal_tau10", "literal", 0.10),
    ("cash_literal_tau20", "literal", 0.20),
]


def apply_policies(pos):
    """Add per-arm profit/cost/trigger columns to a long positions table.

    Required columns: y_s, p_s, p_opp, y_opp, ask_pre, mid_pre, cost_pre,
    hold_profit, bid_s_live, ask_opp_live.
    """
    pos = pos.copy()
    ask_pre = pos["ask_pre"].to_numpy(float)
    fee_pre = kalshi_fee(ask_pre, TAKER)
    cost_pre = ask_pre + fee_pre
    pos["fee_pre"] = fee_pre
    pos["cost_pre"] = cost_pre
    pos["hold_profit"] = pos["y_s"].to_numpy(float) - cost_pre
    ask_opp = pos["ask_opp_live"].to_numpy(float)
    bid_s = pos["bid_s_live"].to_numpy(float)
    fee_opp = kalshi_fee(ask_opp, TAKER)
    fee_bid = kalshi_fee(bid_s, TAKER)
    c_opp = ask_opp + fee_opp
    p_opp = pos["p_opp"].to_numpy(float)
    p_s = pos["p_s"].to_numpy(float)
    y_opp = pos["y_opp"].to_numpy(float)
    y_s = pos["y_s"].to_numpy(float)
    pos["c_opp"] = c_opp
    pos["edge_opp"] = p_opp - c_opp
    pos["sell_proceeds"] = bid_s - fee_bid
    # fractional Kelly hedge size (fraction of 1-contract position notional)
    fk = np.clip((p_opp - c_opp) / np.where((1.0 - c_opp) > 1e-6, 1.0 - c_opp, 1e-6), 0.0, 1.0)
    h_kelly = np.clip(0.5 * fk / np.where(c_opp > 1e-6, c_opp, 1e-6), 0.0, 1.0)
    for arm, kind, tau in POLICY_ARMS + SENS_ARMS:
        if kind == "cash":
            trig = pos["edge_opp"].to_numpy(float) >= tau
            prof = np.where(trig, pos["sell_proceeds"].to_numpy(float) - cost_pre, pos["hold_profit"].to_numpy(float))
            cost = cost_pre.copy()
        elif kind == "hedge_kelly":
            trig = pos["edge_opp"].to_numpy(float) >= tau
            h = np.where(trig, h_kelly, 0.0)
            prof = pos["hold_profit"].to_numpy(float) + h * (y_opp - c_opp)
            cost = cost_pre + h * c_opp
        elif kind == "hedge_fix50":
            trig = pos["edge_opp"].to_numpy(float) >= tau
            h = np.where(trig, 0.5, 0.0)
            prof = pos["hold_profit"].to_numpy(float) + h * (y_opp - c_opp)
            cost = cost_pre + h * c_opp
        elif kind == "literal":
            # literal hypothesis sign: sell when p_2H(held) - live_bid(held) > tau
            trig = (p_s - bid_s - fee_bid) >= tau
            prof = np.where(trig, pos["sell_proceeds"].to_numpy(float) - cost_pre, pos["hold_profit"].to_numpy(float))
            cost = cost_pre.copy()
        else:
            raise ValueError(kind)
        pos[f"trig_{arm}"] = trig.astype(bool)
        pos[f"profit_{arm}"] = prof
        pos[f"cost_{arm}"] = cost
    pos["h_hedge_kelly"] = h_kelly
    return pos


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


def eval_policy_panel(pos, date_col, gid_col, tag, fold, part, family_prefix,
                      subsets_override=None):
    log(f"evaluating policy panel {tag}: n={len(pos)} dates={pos[date_col].nunique()}")
    arms_list = POLICY_ARMS + SENS_ARMS
    subsets = subsets_override if subsets_override is not None else [
        ("all", pos),
        ("alt", pos[pos["alt"].astype(bool)]),
        ("main", pos[~pos["alt"].astype(bool)]),
        ("favorite", pos[pos["is_fav"].astype(bool)]),
        ("underdog", pos[~pos["is_fav"].astype(bool)]),
    ]
    table = []
    for sname, z in subsets:
        if len(z) == 0:
            continue
        hold_profit = z["hold_profit"].to_numpy(float)
        hold_cost = z["cost_pre"].to_numpy(float)
        hold_roi = float(hold_profit.sum() / hold_cost.sum()) if hold_cost.sum() > 0 else None
        row = dict(subset=sname, arm="HOLD", n=int(len(z)),
                   n_games=int(z[gid_col].nunique()), n_dates=int(z[date_col].nunique()),
                   trigger_rate=0.0, n_trigger=0, roi=fmt(hold_roi, 5),
                   delta_profit_vs_hold=0.0,
                   ci_gid=[None, None], ci_date=[None, None], p_gid=None, p_date=None,
                   roi_ci_gid=[None, None], roi_ci_date=[None, None],
                   roi_p_gid=None, roi_p_date=None, e_log_wealth_f02=None,
                   delta_log_wealth_f02=0.0)
        table.append(row)
        for arm, kind, tau in arms_list:
            pcol = f"profit_{arm}"; ccol = f"cost_{arm}"; tcol = f"trig_{arm}"
            prof = z[pcol].to_numpy(float); cost = z[ccol].to_numpy(float)
            trig = z[tcol].to_numpy(bool)
            roi = float(prof.sum() / cost.sum()) if cost.sum() > 0 else None
            d_prof = prof - hold_profit
            # paired delta bootstrap
            bdg = boot_delta(d_prof, z[gid_col].astype(str).to_numpy(), B=B_BOOT, seed=next_seed())
            bdd = boot_delta(d_prof, z[date_col].astype(str).to_numpy(), B=B_BOOT, seed=next_seed())
            # absolute ROI cluster bootstrap (gate-relevant)
            rg = boot_roi_p(prof, cost, z[gid_col].astype(str).to_numpy(), B=B_BOOT, seed=next_seed())
            rd = boot_roi_p(prof, cost, z[date_col].astype(str).to_numpy(), B=B_BOOT, seed=next_seed())
            # paired ROI difference
            rdig = boot_roi_diff(prof, cost, hold_profit, hold_cost,
                                 z[gid_col].astype(str).to_numpy(), B=B_BOOT, seed=next_seed())
            rdid = boot_roi_diff(prof, cost, hold_profit, hold_cost,
                                 z[date_col].astype(str).to_numpy(), B=B_BOOT, seed=next_seed())
            # log-wealth delta at f=0.02
            f0 = BANK_F_MAIN
            lw_p = np.log(np.maximum(1.0 + f0 * np.where(cost > 0, prof / cost, 0.0), 1e-12))
            lw_h = np.log(np.maximum(1.0 + f0 * np.where(hold_cost > 0, hold_profit / hold_cost, 0.0), 1e-12))
            lw_diff = lw_p - lw_h
            lwg = boot_delta(lw_diff, z[gid_col].astype(str).to_numpy(), B=B_BOOT, seed=next_seed())
            lwd = boot_delta(lw_diff, z[date_col].astype(str).to_numpy(), B=B_BOOT, seed=next_seed())
            row = dict(subset=sname, arm=arm, n=int(len(z)),
                       n_games=int(z[gid_col].nunique()), n_dates=int(z[date_col].nunique()),
                       trigger_rate=fmt(float(trig.mean()), 4), n_trigger=int(trig.sum()),
                       roi=fmt(roi, 5), delta_profit_vs_hold=fmt(float(d_prof.mean()), 5),
                       ci_gid=[fmt(x, 5) for x in bdg["ci"]],
                       ci_date=[fmt(x, 5) for x in bdd["ci"]],
                       p_gid=fmt(bdg["p_two"], 5), p_date=fmt(bdd["p_two"], 5),
                       roi_ci_gid=[fmt(x, 5) for x in rg["ci"]],
                       roi_ci_date=[fmt(x, 5) for x in rd["ci"]],
                       roi_p_gid=fmt(rg["p_le0"], 5), roi_p_date=fmt(rd["p_le0"], 5),
                       roi_delta_ci_gid=[fmt(x, 5) for x in rdig["ci"]],
                       roi_delta_ci_date=[fmt(x, 5) for x in rdid["ci"]],
                       e_log_wealth_f02=fmt(float(lw_p.mean()), 6),
                       delta_log_wealth_f02=fmt(float(lw_diff.mean()), 6))
            table.append(row)
            if sname == "all":
                fam_roi = f"{family_prefix}_roi"
                fam_delta = f"{family_prefix}_delta"
                fam_lw = f"{family_prefix}_lw"
                for cl_name, clv, rgx, rdx, lwx, bdx in (
                    ("gid", z[gid_col].astype(str), rg, rdig, lwg, bdg),
                    ("date", z[date_col].astype(str), rd, rdid, lwd, bdd),
                ):
                    add_test(id=f"{tag}|{arm}|roi|{cl_name}", part=part,
                             family=fam_roi, kind="roi", fold=fold, group=arm, arm=arm,
                             sport="NBA" if part == "f3" else "NCAAB",
                             market="total_live", metric="roi_post_fee", cluster=cl_name,
                             n=int(len(z)), n_games=int(z[gid_col].nunique()),
                             n_dates=int(z[date_col].nunique()),
                             n_trigger=int(trig.sum()),
                             trigger_rate=fmt(float(trig.mean()), 4),
                             roi=fmt(roi, 5), ci=[fmt(x, 5) for x in rgx["ci"]],
                             p_value=fmt(rgx["p_le0"], 5), status="ok")
                    add_test(id=f"{tag}|{arm}|delta|{cl_name}", part=part,
                             family=fam_delta, kind="policy_pair", fold=fold, group=arm, arm=arm,
                             sport="NBA" if part == "f3" else "NCAAB",
                             market="total_live", metric="delta_profit", cluster=cl_name,
                             n=int(len(z)), n_games=int(z[gid_col].nunique()),
                             n_dates=int(z[date_col].nunique()),
                             n_trigger=int(trig.sum()),
                             delta=fmt(float(d_prof.mean()), 5),
                             ci=[fmt(x, 5) for x in bdx["ci"]],
                             roi_delta=fmt(rdig["point"], 5) if cl_name == "gid" else fmt(rdid["point"], 5),
                             roi_delta_ci=[fmt(x, 5) for x in (rdig["ci"] if cl_name == "gid" else rdid["ci"])],
                             p_value=fmt(bdx["p_two"], 5), status="ok")
                    add_test(id=f"{tag}|{arm}|lw|{cl_name}", part=part,
                             family=fam_lw, kind="policy_lw", fold=fold, group=arm, arm=arm,
                             sport="NBA" if part == "f3" else "NCAAB",
                             market="total_live", metric="delta_log_wealth", cluster=cl_name,
                             n=int(len(z)), n_games=int(z[gid_col].nunique()),
                             n_dates=int(z[date_col].nunique()),
                             dlog_wealth=fmt(float(lw_diff.mean()), 6),
                             delta=fmt(float(lw_diff.mean()), 6),
                             ci=[fmt(x, 6) for x in lwx["ci"]],
                             p_value=fmt(lwx["p_two"], 5), status="ok")
    # bankroll metrics on full "all" panel for all arms
    arms_pc = {"HOLD": (pos["hold_profit"].to_numpy(float), pos["cost_pre"].to_numpy(float))}
    for arm, kind, tau in arms_list:
        arms_pc[arm] = (pos[f"profit_{arm}"].to_numpy(float), pos[f"cost_{arm}"].to_numpy(float))
    bank, bank_meta = bankroll_metrics_batch(arms_pc, pos[date_col].astype(str).to_numpy())
    return dict(n=int(len(pos)), n_games=int(pos[gid_col].nunique()),
                n_dates=int(pos[date_col].nunique()), table=table,
                bankroll=bank, bankroll_meta=bank_meta)


# ---------------------------------------------------------------------------
# Historical F1/F2 policy analysis (simulated live market = B1_NAIVE + 2c spread)
# ---------------------------------------------------------------------------
def build_hist_policies(gm, ncaab_res):
    log("=== historical F1/F2 cash-out/hedge policy (simulated live market B1_NAIVE, 2c spread) ===")
    deltas = np.arange(-12.0, 12.01, 4.0)
    fold_outs = []
    all_pos = []
    fold_defs = [("F1", ["2023-24"], "2024-25"),
                 ("F2", ["2023-24", "2024-25"], "2025-26")]
    for fname, trs, tes in fold_defs:
        tr = gm[gm["season_label"].isin(trs)].copy()
        te = gm[gm["season_label"] == tes].copy()
        assert set(tr["gid"]).isdisjoint(set(te["gid"])), f"gid overlap NCAAB {fname}"
        fit_full = m470.fit_ncaab_spec(tr, NC_PRIMARY, l2=2.0)
        mu_mod, sig_mod, df_mod = m470.predict_ncaab_spec(fit_full, te)
        b1 = m470.fit_static_t(tr["y_tot"].to_numpy(float))
        bn = m470.fit_static_t((tr["y_tot"] - tr["h1_shock"]).to_numpy(float))
        n = len(te); nd = len(deltas)
        yrep = np.repeat(te["y_tot"].to_numpy(float), nd)
        h1sh = np.repeat(te["h1_shock"].to_numpy(float), nd)
        dl = np.tile(deltas, n)
        mu_r = np.repeat(mu_mod, nd); sig_r = np.repeat(sig_mod, nd)
        gid_r = np.repeat(te["gid"].astype(str).to_numpy(), nd)
        date_r = np.repeat(te["date"].astype(str).to_numpy(), nd)
        p_pre_over = tdist.sf((dl - 0.0) / float(b1["sigma"]), float(b1["df"]))
        p_live_over = tdist.sf((dl - h1sh) / float(bn["sigma"]), float(bn["df"]))
        p_mod_over = tdist.sf((dl - mu_r) / sig_r, float(df_mod))
        y_over = (yrep > dl).astype(float)
        rows = []
        for side in ("OVER", "UNDER"):
            p_pre_side = p_pre_over if side == "OVER" else 1.0 - p_pre_over
            p_live_side = p_live_over if side == "OVER" else 1.0 - p_live_over
            p_s = p_mod_over if side == "OVER" else 1.0 - p_mod_over
            y_s = y_over if side == "OVER" else 1.0 - y_over
            ask_pre = np.clip(p_pre_side + 0.01, 0.01, 0.99)
            bid_s = np.clip(p_live_side - 0.01, 0.01, 0.99)
            ask_opp = 1.0 - bid_s
            z = pd.DataFrame({
                "gid": gid_r, "date": date_r, "fold": fname, "side": side,
                "delta_line": dl, "ask_pre": ask_pre, "mid_pre": p_pre_side,
                "bid_s_live": bid_s, "ask_opp_live": ask_opp,
                "p_s": p_s, "p_opp": 1.0 - p_s,
                "y_s": y_s, "y_opp": 1.0 - y_s,
            })
            z["alt"] = np.abs(z["delta_line"]) >= 4.0
            z["is_fav"] = z["mid_pre"] >= 0.5
            z = z[(z["ask_pre"] >= 0.10) & (z["ask_pre"] <= 0.90)
                  & (z["mid_pre"] >= 0.10) & (z["mid_pre"] <= 0.90)
                  & (z["bid_s_live"] > 0.01) & (z["bid_s_live"] < 0.99)
                  & (z["ask_opp_live"] > 0.01) & (z["ask_opp_live"] < 0.99)].copy()
            rows.append(z)
        pos = pd.concat(rows, ignore_index=True)
        pos = apply_policies(pos)
        out = eval_policy_panel(pos, "date", "gid", f"HIST|{fname}", fname, "hist", "hist_policy",
                                subsets_override=[("all", pos)])
        out["fold"] = fname
        fold_outs.append(out)
        all_pos.append(pos)
        log(f"hist policy {fname}: positions={len(pos)} games={pos['gid'].nunique()} dates={pos['date'].nunique()} "
            f"hold_roi={fmt(float(pos['hold_profit'].sum()/pos['cost_pre'].sum()), 4)} "
            f"cash03_roi={fmt(float(pos['profit_cash_full_tau03'].sum()/pos['cost_cash_full_tau03'].sum()), 4)}")
    return dict(folds=fold_outs, n_positions_total=int(sum(len(x) for x in all_pos)),
                live_market_proxy="B1_NAIVE (mu = 1H shock) Student-t + 2c fixed spread; exact Kalshi ceil taker fee",
                pregame_proxy="B1_CLOSING_STATIC Student-t + 2c fixed spread",
                note=("Historical F1/F2 policy log-wealth/drawdown uses a simulated live market "
                      "(B1_NAIVE + 2c spread) because no real historical in-game Kalshi quotes "
                      "exist; formal F1/F2 gate uses the score tests, not simulated ROI."))


# ---------------------------------------------------------------------------
# F3 real-ask live panel (NBA pregame positions + real start-2H quotes)
# ---------------------------------------------------------------------------
def build_f3_live_positions(legs, live_panel, qdf, gmap, spec=NBA_PRIMARY):
    log("=== F3 real-ask live policy panel: pregame NBA totals + real start-2H quotes ===")
    inv = {v: k for k, v in gmap.items()}
    qt = qdf[qdf["series"] == "KXNBATOTAL"].copy()
    qt["event_id"] = qt["gid"].astype(str).map(inv)
    qt = qt[qt["event_id"].notna()].copy()
    qt["event_id"] = qt["event_id"].astype(str)
    qt["line"] = pd.to_numeric(qt["line"], errors="coerce")
    qt = qt.drop_duplicates(["event_id", "line"])
    live_lines = legs[["event_id", "line", "slate_date"]].drop_duplicates()
    live_lines["event_id"] = live_lines["event_id"].astype(str)
    m = live_lines.merge(qt[["event_id", "line", "yb", "ya", "nb", "na", "mid_yes", "mtt"]],
                         on=["event_id", "line"], how="left")
    m = m[m["ya"].notna() & m["na"].notna() & (m["ya"] > 0) & (m["ya"] < 1)
          & (m["na"] > 0) & (m["na"] < 1)].copy()
    # live quotes (both sides) at start of 2H
    lv = legs[["event_id", "line", "side", "ask", "y", "alt_live", "T_main",
               f"mu_{spec}", f"sig_{spec}", f"df_{spec}"]].copy()
    lv["event_id"] = lv["event_id"].astype(str)
    piv = lv.pivot_table(index=["event_id", "line"], columns="side",
                         values=["ask", "y"], aggfunc="first").reset_index()
    piv.columns = ["_".join(c).strip("_") for c in piv.columns]
    feat = lv[["event_id", "line", "alt_live", "T_main", f"mu_{spec}", f"sig_{spec}", f"df_{spec}"]].drop_duplicates(["event_id", "line"])
    feat = feat.rename(columns={f"mu_{spec}": "mu_half", f"sig_{spec}": "sig_half", f"df_{spec}": "df_half"})
    p = m.merge(piv, on=["event_id", "line"], how="inner").merge(feat, on=["event_id", "line"], how="left")
    p["spread_live"] = p["ask_YES"].astype(float) + p["ask_NO"].astype(float) - 1.0
    p = p[(p["spread_live"] >= -1e-9) & (p["spread_live"] <= SPREAD_MAX + 1e-9)
          & (p["ask_YES"].astype(float) > 0) & (p["ask_YES"].astype(float) < 1)
          & (p["ask_NO"].astype(float) > 0) & (p["ask_NO"].astype(float) < 1)].copy()
    p["p_yes_half"] = tdist.sf(
        (p["line"].to_numpy(float) - p["T_main"].to_numpy(float) - p["mu_half"].to_numpy(float))
        / p["sig_half"].to_numpy(float), p["df_half"].to_numpy(float))
    p["mid_yes"] = p["mid_yes"].astype(float)
    rows = []
    for side in ("YES", "NO"):
        z = p.copy()
        z["side"] = side
        z["ask_pre"] = np.where(side == "YES", z["ya"], z["na"]).astype(float)
        z["mid_pre"] = np.where(side == "YES", z["mid_yes"], 1.0 - z["mid_yes"]).astype(float)
        z["y_s"] = np.where(side == "YES", z["y_YES"], z["y_NO"]).astype(float)
        z["y_opp"] = 1.0 - z["y_s"]
        z["p_s"] = np.where(side == "YES", z["p_yes_half"], 1.0 - z["p_yes_half"]).astype(float)
        z["p_opp"] = 1.0 - z["p_s"]
        ask_yes_l = z["ask_YES"].astype(float).to_numpy()
        ask_no_l = z["ask_NO"].astype(float).to_numpy()
        z["ask_s_live"] = ask_yes_l if side == "YES" else ask_no_l
        z["ask_opp_live"] = ask_no_l if side == "YES" else ask_yes_l
        z["bid_s_live"] = 1.0 - z["ask_opp_live"]
        rows.append(z)
    pos = pd.concat(rows, ignore_index=True)
    pos["alt"] = (pos["line"].astype(float) - pos["T_main"].astype(float)).abs() >= 1.5
    pos["is_fav"] = pos["mid_pre"] >= 0.5
    pos = pos[(pos["ask_pre"] >= 0.10) & (pos["ask_pre"] <= 0.90)
              & (pos["mid_pre"] >= 0.10) & (pos["mid_pre"] <= 0.90)].copy()
    pos["event_id"] = pos["event_id"].astype(str)
    pos["slate_date"] = pos["slate_date"].astype(str)
    pos["gid"] = pos["event_id"] + "|" + pos["line"].astype(str) + "|" + pos["side"].astype(str)
    pos = apply_policies(pos)
    meta = dict(
        n_positions=int(len(pos)), n_events=int(pos["event_id"].nunique()),
        n_dates=int(pos["slate_date"].nunique()),
        n_lines=int(pos[["event_id", "line"]].drop_duplicates().shape[0]),
        n_alt_positions=int(pos["alt"].sum()),
        dates=sorted(pos["slate_date"].unique().tolist()),
        live_spread_mean=fmt(float(pos["spread_live"].mean()), 5),
        live_spread_median=fmt(float(pos["spread_live"].median()), 5),
        pregame_spread_mean=fmt(float((pos["ya"] - pos["yb"]).mean()), 5),
        trigger_rates={arm: fmt(float(pos[f"trig_{arm}"].mean()), 4) for arm, _, _ in POLICY_ARMS + SENS_ARMS},
        n_trigger={arm: int(pos[f"trig_{arm}"].sum()) for arm, _, _ in POLICY_ARMS + SENS_ARMS},
        model_spec=spec,
        pregame_source="quote_time_log real Kalshi pregame asks (both sides matched on event_id,line)",
        live_source="research/live_game/forward start-2H (earliest period==3) real Kalshi both-side asks; bid=1-opposite_ask",
        note="spread_live = ask_YES + ask_NO - 1; both-side asks imply exact complementary bids.",
    )
    log(f"F3 live positions={len(pos)} events={meta['n_events']} dates={meta['n_dates']} lines={meta['n_lines']}")
    return pos, meta


# ---------------------------------------------------------------------------
# NCAAB live quote coverage audit (diagnostic; <15 ET dates)
# ---------------------------------------------------------------------------
def audit_ncaab_live_coverage():
    try:
        d = pd.read_json(NCAAB_FWD_ROWS, lines=True, compression="gzip")
        t = d[(d["series"] == "KXNCAAMBTOTAL") & (d["period"] == 3)]
        fwd = dict(n_rows_total=int(len(d)), p3_total_rows=int(len(t)),
                   p3_games=int(t["espn_id"].nunique()),
                   p3_pt_dates=sorted(t["pt_date"].astype(str).unique().tolist()))
    except Exception as e:
        fwd = dict(error=str(e))
    # 2H quote window match from capture + quotes.jsonl
    try:
        h2 = {}
        for f in sorted(glob.glob(NCAAB_CAPTURE_GLOB)):
            with open(f) as fh:
                for line in fh:
                    try:
                        o = json.loads(line)
                    except Exception:
                        continue
                    if str(o.get("league", "")).lower() != "ncaab":
                        continue
                    eid = str(o.get("event_id"))
                    if eid in h2:
                        continue
                    det = str(o.get("status_detail", ""))
                    per = str(o.get("period", ""))
                    if det == "Halftime" or per == "2":
                        h2[eid] = pd.Timestamp(o.get("fetched_at"))
        em = json.load(open(NCAAB_EVENT_MAP)) if NCAAB_EVENT_MAP.exists() else {}
        qobs = {}
        nq = 0
        with open(NCAAB_QUOTES) as fh:
            for line in fh:
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                if o.get("series") != "KXNCAAMBTOTAL":
                    continue
                nq += 1
                et = o.get("event_ticker")
                qobs.setdefault(et, []).append(
                    (pd.Timestamp(o.get("observed_at")), o.get("yb"), o.get("ya")))
        hit_games = set(); hit_dates = set(); hit_rows = 0
        for et, arr in qobs.items():
            tok = str(et).split("-", 1)[1] if et and "-" in str(et) else et
            info = em.get(tok)
            if not info:
                continue
            eid = str(info.get("game_id"))
            if eid not in h2:
                continue
            t2 = h2[eid]
            for r in arr:
                if t2 <= r[0] <= t2 + pd.Timedelta(minutes=20) and r[1] is not None and r[2] is not None:
                    try:
                        if 0 < float(r[1]) < 1 and 0 < float(r[2]) < 1:
                            hit_games.add(eid); hit_rows += 1
                            hit_dates.add(t2.tz_convert("America/New_York").strftime("%Y-%m-%d"))
                    except Exception:
                        pass
        quotes = dict(rows_total=nq, unique_total_tickers=len(qobs),
                      matched_games=len(hit_games), matched_obs_rows=hit_rows,
                      matched_et_dates=len(hit_dates), dates=sorted(hit_dates),
                      note=("30-min NCAAB capture quotes aligned to first capture halftime/2H state "
                            "within 20 min; <15 ET dates so NCAAB live policy is diagnostic only."))
    except Exception as e:
        quotes = dict(error=str(e))
    return dict(ncaab_forward_period3_total=fwd, capture_quotes_2h_match=quotes)


# ---------------------------------------------------------------------------
# Frozen evaluation + blind recompute on primary F3 policy action legs
# ---------------------------------------------------------------------------
def run_frozen_eval_508(pos):
    log("=== frozen_evaluator + blind_recompute on primary F3 policy action legs ===")
    out = dict(frozen=None, blind=None, status="not_run")
    try:
        arm = "cash_full_tau03"
        z = pos[pos[f"trig_{arm}"].astype(bool)].copy()
        # action leg = buy the opposite side at live ask (equivalent to selling held side at bid)
        pred = pd.DataFrame({
            "outcome": z["y_opp"].astype(int).to_numpy(),
            "p_market": z["ask_opp_live"].to_numpy(float),
            "p_model": z["p_opp"].to_numpy(float),
            "date": z["slate_date"].astype(str).to_numpy(),
            "gid": z["event_id"].astype(str).to_numpy(),
            "split": "F3",
            "line": z["line"].astype(str).to_numpy(),
            "side": np.where(z["side"].astype(str) == "YES", "NO", "YES"),
            "ticker": z["event_id"].astype(str).to_numpy(),
            "series": "KXNBATOTAL",
        })
        out["preds_rows"] = int(len(pred))
        pp = WORK / "fbq508_f3_primary_preds.csv"
        pred.to_csv(pp, index=False)
        fj = WORK / "fbq508_frozen_eval.json"
        cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(pp),
               "--study-id", STUDY, "--variant-id", f"{NBA_PRIMARY}_CASH_TAU03_HEDGE_LEG",
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--no-log", "--out", str(fj)]
        cp = subprocess.run(cmd, capture_output=True, text=True)
        out["frozen_cmd_exit"] = int(cp.returncode)
        if cp.returncode != 0:
            out["frozen_stderr"] = (cp.stderr or cp.stdout)[-1500:]
            out["status"] = "frozen_failed"
        else:
            fo = json.loads(Path(fj).read_text())
            met = fo.get("metrics", fo)
            out["frozen"] = {"metrics": met}
            keys = ["n", "hit_rate", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "roi_post_fee", "roi_one_contract_post_fee"]
            claims = {k: met[k] for k in keys if k in met and isinstance(met[k], (int, float))}
            cj = WORK / "fbq508_f3_claims.json"
            claims_full = dict(claims)
            claims_full["split_meta"] = {"train_seasons": ["2023-24", "2024-25", "2025-26"],
                                         "test_season": "2026-27", "n_test": int(len(pred))}
            cj.write_text(json.dumps(sanitize(claims_full), indent=2))
            cmd2 = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(pp),
                    "--claimed", str(cj), "--tol", "0.01", "--min-n", "40", "--json"]
            cp2 = subprocess.run(cmd2, capture_output=True, text=True)
            out["blind_cmd_exit"] = int(cp2.returncode)
            try:
                bj = json.loads(cp2.stdout)

                def _strip_paths(o):
                    if isinstance(o, dict):
                        return {k: _strip_paths(v) for k, v in o.items()
                                if str(k).lower() not in ("preds", "claimed", "train",
                                                          "preds_path", "claimed_path")}
                    if isinstance(o, list):
                        return [_strip_paths(v) for v in o]
                    if isinstance(o, str) and ("fbq508_work" in o or o.endswith(".csv")):
                        return "[temp file deleted]"
                    return o
                out["blind"] = _strip_paths(bj)
            except Exception:
                out["blind"] = {"raw_stdout_tail": cp2.stdout[-1500:],
                                "stderr_tail": cp2.stderr[-800:]}
            out["status"] = "ok" if out["frozen_cmd_exit"] == 0 else "frozen_failed"
            out["claims_used"] = claims_full
        for p_ in (pp, WORK / "fbq508_f3_claims.json", fj):
            if Path(p_).exists():
                Path(p_).unlink()
    except Exception as e:
        out["error"] = str(e)
        out["status"] = "error"
    log(f"frozen status={out['status']} frozen_exit={out.get('frozen_cmd_exit')} "
        f"blind_exit={out.get('blind_cmd_exit')}")
    return out


# ---------------------------------------------------------------------------
# Multiplicity + gates
# ---------------------------------------------------------------------------
def apply_multiplicity():
    df = pd.DataFrame(TESTS)
    if not len(df):
        return dict(n_tests=0, n_formal=0, n_families=0, n_bh_sig=0, n_holm_sig=0)
    q_bh = np.full(len(df), np.nan)
    q_holm = np.full(len(df), np.nan)
    for fam, idx in df.groupby("family", sort=False).groups.items():
        ii = np.asarray(list(idx), dtype=int)
        pv = pd.to_numeric(df.loc[ii, "p_value"], errors="coerce").to_numpy(float)
        q_bh[ii] = bh_adjust(pv)
        q_holm[ii] = holm_adjust(pv)
    df["q_bh"] = q_bh
    df["q_holm"] = q_holm
    df["formal_cell"] = df["family"].astype(str).str.startswith(
        ("hist_", "f3_", "shadow_maker", "as_reduction"))
    for k in range(len(TESTS)):
        TESTS[k]["q_bh"] = fmt(q_bh[k], 6) if np.isfinite(q_bh[k]) else None
        TESTS[k]["q_holm"] = fmt(q_holm[k], 6) if np.isfinite(q_holm[k]) else None
        TESTS[k]["formal_cell"] = bool(df.loc[k, "formal_cell"])
    return dict(n_tests=int(len(df)), n_formal=int(df["formal_cell"].sum()),
                n_families=int(df["family"].nunique()),
                families={str(k): int(v) for k, v in df["family"].value_counts().items()},
                n_bh_sig=int(pd.to_numeric(df["q_bh"], errors="coerce").le(0.05).sum()),
                n_holm_sig=int(pd.to_numeric(df["q_holm"], errors="coerce").le(0.05).sum()),
                method="BH + Holm within each metric family across formal cells")


def compute_gates_508(mult, maker_out):
    df = pd.DataFrame(TESTS)

    def qok(t):
        q = t.get("q_bh")
        return q is not None and np.isfinite(q) and q <= 0.05

    def ci_hi_neg(t):
        ci = t.get("ci")
        return ci is not None and len(ci) == 2 and ci[1] is not None and ci[1] < 0

    def ci_lo_pos(t):
        ci = t.get("ci")
        return ci is not None and len(ci) == 2 and ci[0] is not None and ci[0] > 0

    hist_pass = {}
    f1_pass = False; f2_pass = False
    if len(df):
        hs = df[(df["kind"] == "score") & (df["group"] == NC_PRIMARY)
                & (df["baseline"] == "B1_CLOSING_STATIC") & (df["fold"].isin(["F1", "F2"]))]
        for metric in ("brier", "logloss"):
            for cluster in ("gid", "date"):
                t1 = hs[(hs["fold"] == "F1") & (hs["metric"] == metric) & (hs["cluster"] == cluster)]
                t2 = hs[(hs["fold"] == "F2") & (hs["metric"] == metric) & (hs["cluster"] == cluster)]
                ok1 = len(t1) and any(r.get("delta") is not None and r["delta"] < 0 and qok(r)
                                      and ci_hi_neg(r) for r in t1.to_dict("records"))
                ok2 = len(t2) and any(r.get("delta") is not None and r["delta"] < 0 and qok(r)
                                      and ci_hi_neg(r) for r in t2.to_dict("records"))
                hist_pass[f"{metric}|{cluster}"] = bool(ok1 and ok2)
                f1_pass = f1_pass or bool(ok1)
                f2_pass = f2_pass or bool(ok2)
    score_pass = bool(any(hist_pass.values()))
    tail_pass = False
    tail_detail = []
    if len(df):
        tb = df[(df["kind"] == "tail_bust") & (df["group"] == NC_PRIMARY)]
        for cluster in ("gid", "date"):
            z = tb[tb["cluster"] == cluster]
            ok1 = any((r.get("fold") == "F1" and r.get("delta") is not None and r["delta"] < 0
                       and qok(r) and ci_hi_neg(r)) for r in z.to_dict("records"))
            ok2 = any((r.get("fold") == "F2" and r.get("delta") is not None and r["delta"] < 0
                       and qok(r) and ci_hi_neg(r)) for r in z.to_dict("records"))
            if ok1 and ok2:
                tail_pass = True
                tail_detail.append(cluster)
    # F3 taker policy pass: any arm ROI>0, both clusters ci>0, q<=0.05, n_dates>=15
    taker_pass = False
    taker_detail = []
    if len(df):
        lt = df[(df["kind"] == "roi") & (df["family"] == "f3_policy_roi")
                & (df["metric"] == "roi_post_fee")]
        for arm, z in lt.groupby("arm", sort=False):
            cl = {str(r["cluster"]): r.to_dict() for _, r in z.iterrows()}
            ok = True
            for c in ("gid", "date"):
                r = cl.get(c)
                if r is None or (r.get("roi") or 0) <= 0 or (r.get("n_dates") or 0) < 15 \
                        or not qok(r) or not ci_lo_pos(r):
                    ok = False
            if ok:
                taker_pass = True
                taker_detail.append(str(arm))
    # F3 maker pass: shadow family with >=15 dates
    mk = df[df["family"] == "shadow_maker"] if len(df) else pd.DataFrame()
    maker_pass = False
    maker_detail = []
    if len(mk):
        for arm, z in mk.groupby("arm", sort=False):
            cl = {str(r["cluster"]): r.to_dict() for _, r in z.iterrows()}
            ok = True
            for c in ("gid", "date"):
                r = cl.get(c)
                if r is None or (r.get("n_dates") or 0) < 15 or (r.get("roi_fill") or 0) <= 0 \
                        or not qok(r) or not ci_lo_pos(r):
                    ok = False
            if ok:
                maker_pass = True
                maker_detail.append(str(arm))
    # AS reduction pass (fill-conditional, n_fill >= 20; diagnostic if shadow dates < 15)
    as_pass = False
    as_detail = []
    if len(df):
        az = df[(df["kind"] == "as") & (df["family"] == "as_reduction")].copy()
        if len(az):
            az["n_fill"] = pd.to_numeric(az.get("n_fill"), errors="coerce")
            ag = {}
            for _, r in az.iterrows():
                if (r.get("delta") is not None and r["delta"] < 0 and qok(r) and ci_hi_neg(r)
                        and (r.get("n_fill") is None or pd.isna(r.get("n_fill"))
                             or float(r.get("n_fill", 0)) >= 20)):
                    base = str(r["id"]).rsplit("|", 1)[0]
                    ag.setdefault(base, set()).add(str(r["cluster"]))
            for base, clset in ag.items():
                if clset >= {"gid", "date"}:
                    as_detail.append(base)
            if as_detail and (maker_out.get("n_dates") or 0) >= 15:
                as_pass = True
    # F3 policy paired deltas / log-wealth significance (report only, not gate)
    edge = bool(score_pass and (taker_pass or maker_pass))
    deployable = bool(score_pass or as_pass)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    return dict(
        EDGE=edge, DEPLOYABLE_FIX=deployable, verdict=verdict,
        score_pass_both_folds=score_pass,
        hist_cells_pass=hist_pass, hist_f1_any=bool(f1_pass), hist_f2_any=bool(f2_pass),
        f3_taker_pass=taker_pass, f3_taker_pass_arms=taker_detail,
        f3_maker_pass=maker_pass, f3_maker_pass_arms=maker_detail,
        f3_maker_note=("shadow_sim.parquet has 10 NCAAB dates (<15 ET-date gate), so maker arm "
                       "cannot certify; shadow cells are diagnostic only."),
        tail_bust_pass=tail_pass, tail_bust_clusters=tail_detail,
        adverse_sel_reduction_pass=as_pass, as_reduction_cells=as_detail,
        as_note=("|Delta_AS| requires fill-conditional maker sim with >=15 ET shadow dates "
                 "to certify; shadow has 10 dates so any cell is diagnostic only."),
        note=("EDGE = beats B1 on F1&F2 OOS Brier/logloss (BH q<=0.05, clustered CI) AND positive "
              "net-of-fee real-ask taker or fill-conditional maker ROI on 15+ ET-date F3. "
              "DEPLOYABLE_FIX = strictly beats B1 on F1&F2 Brier/logloss OR reduces fill-conditional "
              "|Delta_AS| (n_fill>=20) with BH q<=0.05."),
    )


# ---------------------------------------------------------------------------
# Report + MASTER append + cleanup
# ---------------------------------------------------------------------------
def ensure_not_tracked(path):
    try:
        cp = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)],
                            cwd=str(REPO), capture_output=True, text=True)
        if cp.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {path} is git-tracked; refusing to overwrite")
    except FileNotFoundError:
        pass


def build_report_json(result):
    r = sanitize(result)
    OUT_JSON.write_text(json.dumps(r, indent=2, allow_nan=False), encoding="utf-8")
    log(f"wrote {OUT_JSON.name}")


def write_report(r):
    g = r["gates"]
    cov = r["f3_coverage"]
    ncaab = r["ncaab_hist"]
    lp = r["live_panel"]
    fp = r["f3_policy_panel"]
    L = []
    L.append("# FBQ-508: Live Halftime Conditional Cash-Out & Partial-Hedge Policy on Pregame NCAAB/NBA Positions")
    L.append("")
    L.append(f"- **Verdict:** `{r['verdict']}` | EDGE={g['EDGE']} | DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']} "
             f"| F3 coverage gate={cov['full_f3_coverage_gate']}")
    L.append(f"- **Gates:** hist F1={g['hist_f1_any']} F2={g['hist_f2_any']} matched={g['score_pass_both_folds']} "
             f"({sum(1 for v in g['hist_cells_pass'].values() if v)}/4 matched cells); "
             f"F3 taker policy pass={g['f3_taker_pass']} (arms={g['f3_taker_pass_arms']}); "
             f"F3 shadow maker pass={g['f3_maker_pass']}; tail-bust pass={g['tail_bust_pass']}; "
             f"|Delta_AS| pass={g['adverse_sel_reduction_pass']} ({len(g['as_reduction_cells'])} cells)")
    L.append(f"- **Multiplicity:** tests={r['multiplicity']['n_tests']} formal={r['multiplicity']['n_formal']} "
             f"families={r['multiplicity']['n_families']}; BH q<=0.05={r['multiplicity']['n_bh_sig']}; "
             f"Holm q<=0.05={r['multiplicity']['n_holm_sig']}")
    L.append(f"- **F3 coverage:** quote_time_log rows={cov['quote_time_log']['rows']:,}, "
             f"unique legs={cov['quote_time_log']['unique_legs']:,}, ET dates={cov['quote_time_log']['et_dates']} "
             f"({cov['quote_time_log']['date_min']}..{cov['quote_time_log']['date_max']}); "
             f"results.jsonl rows={cov['results_jsonl']['n_rows']:,}, "
             f"settled ET dates={cov['results_jsonl']['unique_settled_dates']}; "
             f"full 15+ date / 23k+ leg gate={cov['full_f3_coverage_gate']}.")
    L.append(f"- **Guardrails:** fs_parlay_legs NCAAB price_source={r['realvig_audit']['price_source_counts']}; "
             f"translated_main_fair NCAAB rows={r['realvig_audit']['ncaab_translated_main_fair_rows']}; "
             f"maker sim run via maker_fill_simulator.py on fbq404_work/shadow_sim.parquet "
             f"(rows={r['shadow_maker']['shadow_rows_ncaab_total']:,}, "
             f"mapped={r['shadow_maker']['mapped_rows']:,}, dates={r['shadow_maker']['n_dates']}); "
             f"read-only inputs; no live wiring/API/secrets/bets/git push.")
    L.append("")
    L.append("## 1. Data & Fixed Split")
    L.append(f"- NCAAB historical dataset: {r['data_audit']['ncaab_games_total']:,} games with real-vig "
             f"closing lines {r['data_audit']['ncaab_games_by_season']}; first-half scores merged for all rows.")
    L.append("- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks "
             "(ET slate dates), Nov 28-29 excluded; zero gid overlap in walk-forward folds.")
    L.append(f"- NBA 2025-26 PBP training panel: {r['data_audit']['nba_train_rows']:,} games; "
             f"NBA `nba_espn_2023_2026.csv` historical closing totals used by the reusable FBQ-461 builder.")
    L.append(f"- F3 NCAAB totals mapped: {r['f3_ncaab']['n_legs']:,} legs, {r['f3_ncaab']['n_games']} games, "
             f"{r['f3_ncaab']['n_dates']} ET dates, outcome agreement={r['f3_ncaab']['outcome_agreement_total']}; "
             f"F3 NBA totals mapped: {r['f3_nba_score']['n']:,} tickers, {r['f3_nba_score']['games']} games, "
             f"{r['f3_nba_score']['dates']} ET dates.")
    L.append(f"- F3 real-ask live policy panel: {fp['n_positions']:,} pregame positions "
             f"({fp['n_lines']} event-lines, {fp['n_alt_positions']:,} alt) across "
             f"{fp['n_events']} events and {fp['n_dates']} ET slate dates; live start-2H quotes "
             f"spread mean={fp['live_spread_mean']}, median={fp['live_spread_median']}; "
             f"pregame spread mean={fp['pregame_spread_mean']}.")
    L.append(f"- NCAAB live quote coverage (diagnostic): forward period-3 TOTAL rows="
             f"{r['data_audit']['ncaab_live_coverage']['ncaab_forward_period3_total']}; "
             f"30-min capture 2H match={r['data_audit']['ncaab_live_coverage']['capture_quotes_2h_match']}. "
             "Only 11 ET dates matched, below the 15-date gate, so the formal F3 live policy gate "
             "uses the NBA real-ask panel (15 ET dates).")
    L.append("")
    L.append("## 2. Historical Out-of-Sample F1/F2 (NCAAB totals vs B1 closing static Student-t)")
    rows = []
    for s in ncaab["summaries"]:
        rows.append([s["spec"], s["fold"], s["n_train"], s["n_test"], fnum(s["df"], 2),
                     fnum(s["mu_sd"], 3), fnum(s["sig_mean"], 3),
                     fnum(s["brier"], 6), fnum(s["logloss"], 6)])
    L.append(md_table(["spec", "fold", "n_train", "n_test", "df", "mu_sd", "sigma_mean",
                       "Brier", "logloss"], rows))
    sig_hist = [t for t in r["tests"] if t.get("family") in ("hist_brier", "hist_logloss")
                and t.get("q_bh") is not None and t["q_bh"] <= 0.05]
    L.append(f"- OOS score tests with BH q<=0.05: {len(sig_hist)}; primary spec `{ncaab['primary_spec']}` "
             f"beats B1 in matched F1&F2 cells={g['score_pass_both_folds']} "
             f"(cells={g['hist_cells_pass']}).")
    L.append("")
    L.append("## 3. Historical F1/F2 Cash-Out / Partial-Hedge Policy (simulated live market diagnostic)")
    L.append("- No real historical in-game Kalshi quotes exist, so F1/F2 policy economics use a "
             "simulated live market: pregame B1_CLOSING_STATIC fair and halftime B1_NAIVE (mu = 1H shock) "
             "fair, each with a fixed 2c spread, exact Kalshi ceil taker fee. This is diagnostic only; "
             "the formal F1/F2 gate is the Brier/log-loss comparison above.")
    for fo in r["ncaab_policy_hist"]["folds"]:
        L.append(f"### {fo['fold']} (n={fo['n']}, games={fo['n_games']}, dates={fo['n_dates']})")
        prow = []
        for row in fo["table"]:
            if row["subset"] != "all":
                continue
            bm = fo["bankroll"].get(row["arm"], {}).get(str(BANK_F_MAIN), {})
            prow.append([row["arm"], row["n"], row["n_trigger"], fnum(row["trigger_rate"], 3),
                         fnum(row["roi"], 4), fnum(row["delta_profit_vs_hold"], 4),
                         ci_str(row["ci_date"], 4), fnum(row["p_date"], 4),
                         fnum(row["roi_ci_date"], 4), fnum(bm.get("e_log_wealth"), 5),
                         fnum(bm.get("max_drawdown"), 4), fnum(bm.get("escape_prob_1e6"), 4)])
        L.append(md_table(["arm", "n", "n_trig", "trig_rate", "ROI", "dProfit", "CI_date",
                           "p_date", "ROI_CI_date", "ElogW_f02", "maxDD", "escape_prob"], prow))
    L.append("- Bankroll metrics use fixed-fraction staking (f=0.02 of bankroll per position): "
             "E[log(1+r)], chronological max drawdown, and $10->$1M escape probability via "
             "ET-date-block bootstrap paths (ruin <= $0.01; target $1M).")
    L.append("")
    L.append("## 4. F3 Real-Ask Live Policy Panel (NBA pregame positions + real start-2H bid/ask)")
    L.append(f"- Trigger counts (all {fp['n_positions']} positions): {fp['n_trigger']}.")
    for sname in ("all", "alt", "main", "favorite", "underdog"):
        rows = [row for row in fp["table"] if row["subset"] == sname]
        if not rows:
            continue
        L.append(f"### subset `{sname}`")
        prow = []
        for row in rows:
            bm = fp["bankroll"].get(row["arm"], {}).get(str(BANK_F_MAIN), {})
            prow.append([row["arm"], row["n"], row["n_trigger"], fnum(row["trigger_rate"], 3),
                         fnum(row["roi"], 4), ci_str(row.get("roi_ci_gid"), 4),
                         ci_str(row.get("roi_ci_date"), 4),
                         fnum(row.get("roi_p_gid"), 4), fnum(row.get("roi_p_date"), 4),
                         fnum(row.get("delta_profit_vs_hold"), 4), fnum(row.get("p_date"), 4),
                         fnum(row.get("delta_log_wealth_f02"), 5),
                         fnum(bm.get("e_log_wealth"), 5), fnum(bm.get("max_drawdown"), 4),
                         fnum(bm.get("escape_prob_1e6"), 4)])
        L.append(md_table(["arm", "n", "n_trig", "trig_rate", "ROI", "ROI_CI_gid", "ROI_CI_date",
                           "p_gid", "p_date", "dProfit", "dProfit_p_date", "dLogW_f02",
                           "ElogW_f02", "maxDD", "escape_prob"], prow))
    L.append("- Policy trigger: fee-adjusted certainty-equivalent edge on the opposite side "
             "`p_2H(opp) - live_ask(opp) - fee_taker(live_ask(opp)) >= tau`, equivalent to "
             "`live_bid(held) - fee_taker(live_bid(held)) - p_2H(held) >= tau`. "
             "`cash_literal_*` is the opposite-sign sensitivity variant.")
    L.append("- ROI denominator: entry capital for HOLD/CASH; entry + hedge capital for HEDGE. "
             "CIs are paired ET-date-block / gid cluster bootstrap (B=2000).")
    L.append("")
    L.append("## 5. Maker Fill-Conditional Simulation & Adverse Selection (shadow_sim.parquet; diagnostic only)")
    mrows = []
    for a in r["shadow_maker"].get("arms", []):
        mrows.append([a["sel"], a["policy"], a["n"], a["n_fill"], a["n_games"], a["n_dates"],
                      fnum(a["fill_rate"], 4), fnum(a["y_all"], 4), fnum(a["y_fill"], 4),
                      fnum(a["adverse_vs_all"], 4), fnum(a["roi_fill"], 4),
                      ci_str(a.get("ci_date"), 4), fnum(a.get("p_date"), 4)])
    L.append(md_table(["sel", "policy", "n", "n_fill", "games", "dates", "fill_rate", "y_all",
                       "y_fill", "adv_vs_all", "roi_fill", "CI_date", "p_date"], mrows))
    L.append(f"- Shadow ET dates={r['shadow_maker']['n_dates']} (<15), so maker cells are diagnostic only; "
             "strict min ask <= L crossing prices `E[y | ask_crosses_bid_pretip]` adverse selection.")
    L.append("")
    L.append("## 6. Frozen Evaluation, Blind Recompute & Verification")
    fz = r["frozen_eval"]
    fm = (fz.get("frozen") or {}).get("metrics", {}) if isinstance(fz.get("frozen"), dict) else {}
    L.append(f"- frozen_evaluator exit={fz.get('frozen_cmd_exit')}; status={fz.get('status')}; "
             f"preds_rows={fz.get('preds_rows')}; blind_recompute exit={fz.get('blind_cmd_exit')}; "
             f"result={(fz.get('blind') or {}).get('result')}.")
    if fm:
        L.append(f"- Frozen metrics (primary F3 cash_full_tau03 action legs): n={fm.get('n')}, "
                 f"hit_rate={fnum(fm.get('hit_rate'), 5)}, "
                 f"brier_model={fnum(fm.get('brier_model'), 5)}, "
                 f"brier_market={fnum(fm.get('brier_market'), 5)}, "
                 f"log_loss={fnum(fm.get('log_loss'), 5)}, "
                 f"roi_post_fee={fnum(fm.get('roi_post_fee'), 5)}, "
                 f"roi_one_contract_post_fee={fnum(fm.get('roi_one_contract_post_fee'), 5)}.")
    L.append(f"- verify_study_evidence exit={r.get('verify_exit')} result={r.get('verify_result')}.")
    L.append("")
    L.append("## 7. Limitations & Next Testable Mechanism")
    L.append("- The formal F3 live policy panel is NBA totals at the earliest period-3 snapshot "
             "(start of 2H, 1H box complete), 89 events over 15 ET dates; NCAAB live quotes "
             "cover only 11 ET dates at 30-min cadence and period-3 forward rows cover 3 PT dates, "
             "so NCAAB live cash-out economics are not gate-eligible yet.")
    L.append("- Historical F1/F2 policy economics use a simulated live market proxy (B1_NAIVE + 2c spread); "
             "real in-game Kalshi quotes exist only for Dec-2026 F3.")
    L.append("- Next testable mechanism: build a 15+ ET-date NCAAB 2H live quote panel by aligning the "
             "30-min NCAAB capture quotes to capture state transitions (halftime/2H start), then test "
             "whether HALF_REGIME_FULL exit edges beat the live ask on NCAAB alt totals.")
    L.append("")
    L.append("## 8. Artifacts")
    L.append(f"- Script: `research/freebuff_runs/{OUT_MD.stem}.py`")
    L.append(f"- JSON: `research/freebuff_runs/{OUT_JSON.name}`")
    L.append(f"- Report: `research/freebuff_runs/{OUT_MD.name}`")
    L.append("- Temp prediction dumps deleted after frozen/blind; only compact JSON/MD/script remain.")
    OUT_MD.write_text("\n".join(L) + "\n", encoding="utf-8")
    log(f"wrote {OUT_MD.name}")


def append_master(result):
    g = result["gates"]
    cov = result["f3_coverage"]
    fz = result["frozen_eval"]
    vok = (fz.get("status") == "ok" and fz.get("frozen_cmd_exit") == 0
           and fz.get("blind_cmd_exit") == 0 and result.get("verify_exit") == 0)
    already = MASTER.exists() and ("- FBQ-508 (" in MASTER.read_text(encoding="utf-8", errors="ignore")
                                   or "## FBQ-508 verified summary" in MASTER.read_text(encoding="utf-8", errors="ignore"))
    if not vok or already:
        log(f"MASTER append skipped: verified={vok} already={already}")
        return False
    fp = result["f3_policy_panel"]
    bank_hold = fp["bankroll"].get("HOLD", {}).get(str(BANK_F_MAIN), {})
    bank_cash = fp["bankroll"].get("cash_full_tau03", {}).get(str(BANK_F_MAIN), {})
    bank_hedge = fp["bankroll"].get("hedge_kelly_tau03", {}).get(str(BANK_F_MAIN), {})
    best_roi = max([float(x.get("roi") or -9) for x in fp["table"] if x["subset"] == "all"], default=None)
    lines = [
        f"## FBQ-508 verified summary ({time.strftime('%Y-%m-%d')})",
        f"- FBQ-508 (C2 halftime conditional cash-out & partial-hedge on pregame NCAAB/NBA positions): "
        f"verdict **{g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}; frozen+blind verified); "
        f"formal tests={result['multiplicity']['n_formal']}, BH q<=0.05={result['multiplicity']['n_bh_sig']}.",
        f"- F1/F2 NCAAB OOS score vs B1_market_close: primary HALF_REGIME_FULL pass={g['score_pass_both_folds']} "
        f"(F1={g['hist_f1_any']}, F2={g['hist_f2_any']}, cells={g['hist_cells_pass']}); "
        f"F3 coverage gate={cov['full_f3_coverage_gate']} ({cov['quote_time_log']['et_dates']} ET dates, "
        f"{cov['quote_time_log']['unique_legs']:,} legs; results={cov['results_jsonl']['n_rows']:,}); "
        f"zero translated_main_fair rows.",
        f"- F3 real-ask live panel: {fp['n_positions']} positions/{fp['n_events']} events/{fp['n_dates']} ET dates "
        f"(NBA start-2H both-side asks); HOLD ROI={fmt(next((x['roi'] for x in fp['table'] if x['subset']=='all' and x['arm']=='HOLD'), None), 4)}, "
        f"cash_full_tau03 ROI={fmt(next((x['roi'] for x in fp['table'] if x['subset']=='all' and x['arm']=='cash_full_tau03'), None), 4)}, "
        f"hedge_kelly_tau03 ROI={fmt(next((x['roi'] for x in fp['table'] if x['subset']=='all' and x['arm']=='hedge_kelly_tau03'), None), 4)}; "
        f"best arm ROI={fmt(best_roi, 4)}; F3 taker pass={g['f3_taker_pass']} arms={g['f3_taker_pass_arms']}.",
        f"- Log-wealth (f=0.02 fixed-fraction): HOLD E[log(1+r)]={bank_hold.get('e_log_wealth')}, maxDD={bank_hold.get('max_drawdown')}, "
        f"escape={bank_hold.get('escape_prob_1e6')}; cash_full_tau03 E={bank_cash.get('e_log_wealth')}, maxDD={bank_cash.get('max_drawdown')}, "
        f"escape={bank_cash.get('escape_prob_1e6')}; hedge_kelly_tau03 E={bank_hedge.get('e_log_wealth')}, maxDD={bank_hedge.get('max_drawdown')}, "
        f"escape={bank_hedge.get('escape_prob_1e6')}; shadow maker dates={result['shadow_maker']['n_dates']}<15 diagnostic; "
        f"frozen exit={fz.get('frozen_cmd_exit')}, blind exit={fz.get('blind_cmd_exit')}.",
    ]
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write("\n" + "\n".join(lines) + "\n\n")
    log("appended 5-line verified summary to MASTER_FINDINGS.md")
    return True


def main():
    log(f"{STUDY} start")
    ensure_not_tracked(OUT_MD)
    ensure_not_tracked(OUT_JSON)
    realvig = m470.run_realvig_audit()
    coverage, res_map = m470.run_f3_coverage()

    # --- NCAAB historical ---
    gm, _ = m469.build_ncaab_dataset()
    games = pd.read_parquet(REPO / "data/cbb/games.parquet",
                            columns=["game_id", "home_h1", "away_h1"])
    games["game_id"] = games["game_id"].astype(str)
    gm["game_id"] = gm["game_id"].astype(str)
    # gm already carries home_score/away_score; merge only the first-half splits.
    gm = gm.merge(games[["game_id", "home_h1", "away_h1"]], on="game_id", how="left")
    gm = gm[gm["home_h1"].notna() & gm["away_h1"].notna()].copy()
    gm = m470.add_ncaab_h1_feats(gm)
    m470.TESTS = []
    ncaab_res = m470.run_ncaab_hist(gm)
    for t in list(m470.TESTS):
        add_test(**t)
    ncaab_hist_tests = len(m470.TESTS)
    log(f"harvested NCAAB hist tests={ncaab_hist_tests}")

    # --- historical policy (simulated live market) ---
    ncaab_policy_hist = build_hist_policies(gm, ncaab_res)

    # --- F3 NCAAB mapping + score ---
    z_ncaab, f3map = m470.load_f3_ncaab(gm, res_map)
    m470.TESTS = []
    ncaab_score = m470.score_f3_ncaab(z_ncaab, ncaab_res["final_fits"])
    for t in list(m470.TESTS):
        add_test(**t)
    log(f"harvested F3 NCAAB score tests={len(m470.TESTS)}")

    # --- NBA training + F3 features + score ---
    tr_nba, nba_fits, nba_mech = m470.build_nba_train()
    hr = m470.parse_nba_raw_all()
    qdf = m470.query_nba_qdf()
    f3n, gmap, qlog_t = m470.build_nba_f3_features(nba_fits, hr, qdf)
    m470.TESTS = []
    tot_nba, nba_score = m470.score_f3_nba(f3n, qdf, hr, gmap)
    for t in list(m470.TESTS):
        add_test(**t)
    log(f"harvested F3 NBA score tests={len(m470.TESTS)}")

    # --- F3 live real-ask policy panel ---
    legs, live_panel = m470.load_live_nba_p3(f3n, qdf)
    pos_f3, live_pos_meta = build_f3_live_positions(legs, live_panel, qdf, gmap, spec=NBA_PRIMARY)
    f3_policy_panel = eval_policy_panel(pos_f3, "slate_date", "event_id", "F3LIVE", "F3", "f3", "f3_policy")
    f3_policy_panel.update(live_pos_meta)
    f3_policy_panel["primary_arm"] = "cash_full_tau03"
    log(f"F3 policy panel done: hold_roi={fmt(next((x['roi'] for x in f3_policy_panel['table'] if x['subset']=='all' and x['arm']=='HOLD'), None), 4)}")

    # --- shadow maker diagnostic ---
    m470.TESTS = []
    maker_out = m470.run_maker_shadow(z_ncaab)
    for t in list(m470.TESTS):
        add_test(**t)
    log(f"harvested shadow maker tests={len(m470.TESTS)}, shadow dates={maker_out.get('n_dates')}")

    # --- frozen + blind on primary F3 policy action legs ---
    frozen = run_frozen_eval_508(pos_f3)

    # --- multiplicity + gates ---
    mult = apply_multiplicity()
    gates = compute_gates_508(mult, maker_out)
    log(f"gates: verdict={gates['verdict']} EDGE={gates['EDGE']} DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} "
        f"score_pass={gates['score_pass_both_folds']} taker={gates['f3_taker_pass']} "
        f"maker={gates['f3_maker_pass']} tail={gates['tail_bust_pass']} as={gates['adverse_sel_reduction_pass']}")

    ncaab_live_cov = audit_ncaab_live_coverage()
    result = dict(
        study=STUDY, timestamp_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        verdict=gates["verdict"], gates=gates,
        data_audit=dict(
            ncaab_games_total=int(len(gm)),
            ncaab_games_by_season={str(k): int(v) for k, v in gm["season_label"].value_counts().sort_index().items()},
            nba_train_rows=int(len(tr_nba)),
            nba_f3_feature_rows=int(len(f3n)),
            nba_f3_feature_dates=int(f3n["date"].nunique()),
            ncaab_f1_test_rows=int(len(gm[gm["season_label"] == "2024-25"])),
            ncaab_f2_test_rows=int(len(gm[gm["season_label"] == "2025-26"])),
            nba_espn_csv="research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv (via FBQ-461 builder)",
            ncaab_live_coverage=ncaab_live_cov,
        ),
        realvig_audit=realvig, f3_coverage=coverage,
        ncaab_hist=dict(primary_spec=NC_PRIMARY, summaries=ncaab_res["summaries"],
                        mechanism=ncaab_res["mechanism"], n_total=int(ncaab_res["n_total"])),
        ncaab_policy_hist=ncaab_policy_hist,
        nba_hist=dict(primary_spec=NBA_PRIMARY, train_rows=int(len(tr_nba)),
                      mechanism=nba_mech,
                      nba_specs={k: dict(df=fmt(v["df"], 2), kind=v["kind"]) for k, v in nba_fits.items()}),
        f3_ncaab=dict(n_legs=int(len(z_ncaab)), n_games=int(z_ncaab["game_id"].nunique()),
                      n_dates=int(z_ncaab["sd"].nunique()),
                      outcome_agreement_total=fmt(f3map.get("outcome_agreement_total"), 6),
                      mapping=f3map),
        f3_ncaab_score={k: v for k, v in (ncaab_score or {}).items() if k in ("n", "rows")},
        f3_nba_score=nba_score,
        live_panel=live_panel, live_positions=live_pos_meta,
        f3_policy_panel=f3_policy_panel,
        shadow_maker=maker_out,
        frozen_eval=frozen,
        multiplicity=mult,
        tests=TESTS,
        artifacts=dict(script=f"research/freebuff_runs/{OUT_MD.stem}.py",
                       json=f"research/freebuff_runs/{OUT_JSON.name}",
                       md=f"research/freebuff_runs/{OUT_MD.name}"),
    )
    build_report_json(result)
    write_report(sanitize(result))

    cp = subprocess.run([sys.executable, str(VERIFY), str(OUT_MD), "--min-n", "50", "--json"],
                        capture_output=True, text=True)
    result["verify_exit"] = int(cp.returncode)
    try:
        vj = json.loads(cp.stdout)
        result["verify_result"] = vj.get("result")
        result["verify_failures"] = vj.get("failures", [])
    except Exception:
        result["verify_result"] = "unparsed"
        result["verify_failures"] = [(cp.stdout or cp.stderr)[-1000:]]
    log(f"verifier exit={result['verify_exit']} result={result.get('verify_result')} "
        f"failures={result.get('verify_failures')}")
    build_report_json(result)
    write_report(sanitize(result))
    append_master(sanitize(result))

    # disk hygiene
    try:
        if WORK.exists():
            for fp in list(WORK.glob("*")):
                if fp.is_file():
                    fp.unlink()
                elif fp.is_dir():
                    shutil.rmtree(fp, ignore_errors=True)
        for pat in ("*_preds.csv", "*_predictions.csv", "*_predictions.parquet",
                    "*_oos_predictions.parquet"):
            for fp in HERE.glob(pat):
                if fp.name.startswith("fbq508"):
                    fp.unlink()
        for fp in list(HERE.glob("fbq508_proto*")):
            if fp.is_file():
                fp.unlink()
    except Exception as e:
        log(f"cleanup warning: {e}")
    log("FBQ-508 done")


if __name__ == "__main__":
    main()
