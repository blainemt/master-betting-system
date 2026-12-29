#!/usr/bin/env python3
"""RFC-DREAM-20261227-01 isolated benchmark: re-evaluate 10 candidate panels
from GC-006 E1/E6, MA-02/03 and FBQ-870 with the unified real-fill cost envelope.

Research only.  Read-only inputs.  No live wiring, no orders, no APIs.
Runs on Agent37 Tier 2 (or locally in smoke mode).  Writes only a compact JSON
result (no raw prediction dumps).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

# --- locate modules / inputs (local or Agent37 sandbox) ---------------------
HERE = Path(__file__).resolve().parent
SEARCH_DIRS = [HERE]
if os.environ.get("AGENT37_INPUT_DIR"):
    SEARCH_DIRS += [Path(os.environ["AGENT37_INPUT_DIR"]),
                    Path(os.environ["AGENT37_INPUT_DIR"]) / "input"]
SEARCH_DIRS += [HERE / "input", HERE,
                Path("/workspace/master-betting/research/freebuff_runs/dream_rfc_work/input")]
for d in SEARCH_DIRS:
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))

from execution_cost_envelope import (  # noqa: E402
    TAKER_RATE, kalshi_fee, rfq_multiplier_vector, rfq_premium,
    maker_adverse_selection, json_safe, dump_json,
)
from envelope_evaluator import (  # noqa: E402
    flat_dollar_layers, flat_dollar_layers_expected_hit,
    evaluate_layers, audit_real_ask_inputs, bh_adjust, interval_checks,
)

EVAL_MIN = "2026-12-03"
EVAL_MAX = "2026-12-26"
EXCL_DATES = {"2026-11-28", "2026-11-29"}
SEED = 20261228
E6_TARGETS = [50, 100, 250, 500, 1000]

WINNER_OF_SPREAD = {
    "KXNBA1QSPREAD": "KXNBA1Q", "KXNBA2QSPREAD": "KXNBA2Q",
    "KXNBA3QSPREAD": "KXNBA3Q", "KXNBA4QSPREAD": "KXNBA4Q",
    "KXNBA1HSPREAD": "KXNBA1H", "KXNBA2HSPREAD": "KXNBA2H",
    "KXNHL1PSPREAD": "KXNHL1P", "KXNHL2PSPREAD": "KXNHL2P",
    "KXNHL3PSPREAD": "KXNHL3P",
}


def log(*a):
    print("[%5.1fs]" % (time.time() - T0), *a, flush=True)


def find_input(name):
    for d in SEARCH_DIRS:
        p = d / name
        if p.exists():
            return p
    raise FileNotFoundError(f"input {name} not found in {SEARCH_DIRS}")


def clip_price(p):
    return np.clip(np.asarray(p, dtype=float), 1e-4, 0.999)


def summarize_extra(sub_dates, extra=None):
    out = dict(interval_checks(sub_dates, "panel_dates"))
    if extra:
        out.update(extra)
    return out


# ---------------------------------------------------------------------------
# GC-006 E1: same-player NBA F3 pairs (real asks)
# ---------------------------------------------------------------------------
def build_e1_pairs(f3):
    d = f3[(f3["sport"] == "NBA") & (f3["side"].astype(str).str.lower() == "yes")].copy()
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["spread"] = pd.to_numeric(d["spread"], errors="coerce")
    d = d[(d["ask"] >= 0.65) & (d["ask"] <= 0.95) & (d["spread"] <= 0.05)
          & (d["date"] <= EVAL_MAX) & (d["date"] >= EVAL_MIN)].copy()
    d["player"] = d["player"].astype(str)
    d["d85"] = (d["ask"] - 0.85).abs()
    d = d.sort_values(["date", "game_key", "player", "series", "d85", "ticker"])
    floor = d.groupby(["date", "game_key", "player", "series"], sort=False).head(1).copy()
    combos = [("KXNBAPTS", "KXNBAAST"), ("KXNBAPTS", "KXNBAREB"),
              ("KXNBAPTS", "KXNBA3PT"), ("KXNBAAST", "KXNBAREB")]
    parts = []
    for sa, sb in combos:
        a = floor[floor["series"] == sa][["date", "game_key", "player", "ticker", "line",
                                          "ask", "hit", "bid"]]
        b = floor[floor["series"] == sb][["date", "game_key", "player", "ticker", "line",
                                          "ask", "hit", "bid"]]
        m = a.merge(b, on=["date", "game_key", "player"], suffixes=("_a", "_b"))
        if len(m) == 0:
            continue
        m["pair_type"] = f"NBA|{sa}+{sb}"
        parts.append(m)
    pairs = pd.concat(parts, ignore_index=True)
    pairs["y"] = pairs["hit_a"].astype(float) * pairs["hit_b"].astype(float)
    pairs["p_ask"] = pairs["ask_a"].astype(float) * pairs["ask_b"].astype(float)
    pairs["mean_leg_ask"] = (pairs["ask_a"].astype(float) + pairs["ask_b"].astype(float)) / 2.0
    pairs["gid"] = pairs["game_key"].astype(str)
    pairs["date"] = pairs["date"].astype(str)
    return pairs


def eval_e1_panel(pairs, panel_meta):
    p = clip_price(pairs["p_ask"].values)
    y = pairs["y"].values.astype(float)
    dates = pairs["date"].values
    mean_ask = pairs["mean_leg_ask"].values.astype(float)
    mult = rfq_multiplier_vector(2, mean_ask, 1.0, max_age_min=60.0,
                                 product_priced=True)
    layers = flat_dollar_layers(p, y, rfq_multiplier=mult, rate=TAKER_RATE)
    ev = evaluate_layers(layers["profit_gross"], layers["capital_gross"],
                         layers["profit_fee"], layers["capital_fee"],
                         layers["profit_net"], layers["capital_net"], dates)
    extra = dict(
        n_rows=int(len(p)),
        n_dates=int(pd.Series(dates).nunique()),
        n_games=int(pairs["gid"].nunique()),
        mean_prod_ask=float(np.mean(p)),
        joint_hit_rate=float(np.mean(y)),
        mean_leg_ask=float(np.mean(mean_ask)),
        rfq_multiplier_mean=float(np.mean(mult)),
        price_eff_mean=float(np.mean(layers["price_eff"])),
    )
    ev.update(summarize_extra(dates, extra))
    ev.update(panel_meta)
    return ev


# ---------------------------------------------------------------------------
# GC-006 E6: 5-ticket daily ladder portfolio (shared_anchor vs diversified)
# ---------------------------------------------------------------------------
def e6_simulate_tickets(f3, n_seeds=100):
    legs = f3.copy()
    legs["date"] = pd.to_datetime(legs["date"]).dt.strftime("%Y-%m-%d")
    legs = legs[(legs["date"] <= EVAL_MAX) & (~legs["date"].isin(EXCL_DATES))].copy()
    legs = legs[pd.to_numeric(legs["hit"], errors="coerce").notna()].copy()
    legs = legs[(legs["ask"] >= 0.85) & (legs["ask"] <= 0.95)].copy()
    dates = sorted(legs["date"].unique())
    day_dfs = {dt: g.reset_index(drop=True) for dt, g in legs.groupby("date")}
    rows = []
    for dt in dates:
        df_day = day_dfs[dt]
        for seed in range(n_seeds):
            sd = SEED + seed * 17 + int(dt.replace("-", "")) % 10000
            rng = np.random.default_rng(sd)
            d = df_day[(df_day["ask"] > 0.01) & (df_day["ask"] < 0.999)
                       & (pd.to_numeric(df_day["hit"], errors="coerce").notna())]
            arr = list(zip(
                d["ticker"].astype(str).tolist(),
                d["game_key"].astype(str).tolist(),
                d["ask"].astype(float).tolist(),
                pd.to_numeric(d["hit"], errors="coerce").fillna(0).astype(int).tolist(),
            ))
            order = rng.permutation(len(arr))
            seq = [arr[i] for i in order]
            # shared_anchor: nested prefixes of one anchor sequence
            prod = 1.0
            chosen = []
            chosen_tickers = set()
            i = 0
            for M in E6_TARGETS:
                tgt = 1.0 / M
                while i < len(seq) and prod > tgt:
                    r = seq[i]
                    i += 1
                    if r[0] in chosen_tickers:
                        continue
                    chosen_tickers.add(r[0])
                    chosen.append(r)
                    prod *= r[2]
                if chosen:
                    gk = pd.Series([x[1] for x in chosen]).value_counts()
                    share = float(gk.iloc[0]) / len(chosen)
                    mean_ask = float(np.mean([x[2] for x in chosen]))
                    hit = int(all(x[3] == 1 for x in chosen))
                else:
                    share, mean_ask, hit = 1.0, 0.90, 1
                rows.append(dict(date=dt, seed=seed, strategy="shared_anchor", target=M,
                                 p=float(prod), hit=hit, n_legs=len(chosen),
                                 mean_ask=mean_ask, modal_game_share=share))
            # diversified: disjoint tickets
            used_tickers = set()
            cursor = 0
            for M in E6_TARGETS:
                tgt = 1.0 / M
                p = 1.0
                hit = 1
                local = []
                local_tickers = set()
                while cursor < len(seq) and p > tgt:
                    r = seq[cursor]
                    cursor += 1
                    if r[0] in used_tickers or r[0] in local_tickers:
                        continue
                    local_tickers.add(r[0])
                    local.append(r)
                    p *= r[2]
                    if r[3] == 0:
                        hit = 0
                used_tickers |= local_tickers
                if local:
                    gk = pd.Series([x[1] for x in local]).value_counts()
                    share = float(gk.iloc[0]) / len(local)
                    mean_ask = float(np.mean([x[2] for x in local]))
                else:
                    share, mean_ask = 1.0, 0.90
                rows.append(dict(date=dt, seed=seed, strategy="diversified", target=M,
                                 p=float(p), hit=int(hit), n_legs=len(local),
                                 mean_ask=mean_ask, modal_game_share=share))
    df = pd.DataFrame(rows)
    return df, dict(legs_rows=int(len(legs)), f3_dates=len(dates),
                    date_min=dates[0], date_max=dates[-1], n_seeds=int(n_seeds))


def eval_e6_panel(tix, strategy, panel_meta, sim_meta):
    sub = tix[tix["strategy"] == strategy].copy()
    p = np.clip(sub["p"].values.astype(float), 5e-4, 0.999)
    y = sub["hit"].values.astype(float)
    dates = sub["date"].values
    n_legs = sub["n_legs"].values.astype(float)
    mean_ask = sub["mean_ask"].values.astype(float)
    share = sub["modal_game_share"].values.astype(float)
    mult = rfq_multiplier_vector(n_legs, mean_ask, share, max_age_min=60.0,
                                 product_priced=True)
    layers = flat_dollar_layers(p, y, rfq_multiplier=mult, rate=TAKER_RATE)
    ev = evaluate_layers(layers["profit_gross"], layers["capital_gross"],
                         layers["profit_fee"], layers["capital_fee"],
                         layers["profit_net"], layers["capital_net"], dates)
    extra = dict(
        n_rows=int(len(p)),
        n_ticket_draws=int(len(p)),
        n_dates=int(pd.Series(dates).nunique()),
        n_seeds=sim_meta["n_seeds"],
        mean_combo_price=float(np.mean(p)),
        hit_rate_ticket=float(np.mean(y)),
        mean_legs_per_ticket=float(np.mean(n_legs)),
        mean_leg_ask=float(np.mean(mean_ask)),
        rfq_multiplier_mean=float(np.mean(mult)),
        price_eff_mean=float(np.mean(layers["price_eff"])),
        f3_legs_rows=sim_meta["legs_rows"],
        f3_dates=sim_meta["f3_dates"],
    )
    ev.update(summarize_extra(dates, extra))
    ev.update(panel_meta)
    return ev


# ---------------------------------------------------------------------------
# MA-02: period-market short-middle overlay + cross-period total basis
# ---------------------------------------------------------------------------
def period_filter(pp):
    d = pp.copy()
    d["spread"] = pd.to_numeric(d["spread"], errors="coerce")
    d["bid"] = pd.to_numeric(d["bid"], errors="coerce")
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["et_date"] = d["et_date"].astype(str)
    d = d[(d["spread"] <= 0.05) & (d["et_date"] <= EVAL_MAX)
          & (~d["et_date"].isin(EXCL_DATES))].copy()
    return d


def build_ma02_overlay(pp):
    df = period_filter(pp)
    df = df[df["et_date"] >= EVAL_MIN].copy()
    sp = df[df["mtype"] == "SPREAD"].copy()
    wi = df[df["mtype"] == "WINNER"].copy()
    wmap = {}
    for r in wi.itertuples():
        wmap[(str(r.family).split("-")[0], str(r.game_key), str(r.team))] = r
    rows = []
    for r in sp.itertuples():
        wf = WINNER_OF_SPREAD.get(str(r.family))
        if not wf:
            continue
        w = wmap.get((wf, str(r.game_key), str(r.team)))
        if w is None:
            continue
        if abs(float(r.quote_ts) - float(w.quote_ts)) > 300:
            continue
        sp_y = int(r.y)
        w_y = int(w.y)
        if sp_y == 1 and w_y == 0:
            continue
        payoff = 1.0 if (sp_y == 1 or w_y == 0) else 0.0
        no_ask = 1.0 - float(w.bid)
        if not (0 < no_ask < 1):
            continue
        rows.append(dict(
            et_date=str(r.et_date), game_key=str(r.game_key), sport=str(r.sport),
            period=str(r.period), family=str(r.family), strike=float(r.strike),
            sp_ask=float(r.ask), no_ask=float(no_ask),
            cost=float(r.ask) + float(no_ask), payoff=payoff,
        ))
    return pd.DataFrame(rows)


def eval_overlay_panel(ov, panel_meta):
    sp = ov["sp_ask"].values.astype(float)
    no = ov["no_ask"].values.astype(float)
    y = ov["payoff"].values.astype(float)
    dates = ov["et_date"].values
    cost = np.clip(sp + no, 1e-4, 0.999)
    inv = 1.0 / cost
    profit_gross = inv * (y - cost)
    cap_gross = inv * cost
    fee1 = kalshi_fee(inv, sp, TAKER_RATE)
    fee2 = kalshi_fee(inv, no, TAKER_RATE)
    profit_fee = profit_gross - fee1 - fee2
    cap_fee = cap_gross + fee1 + fee2
    # synthetic 2-leg overlay: empirical RFQ payout haircut anchor, no M1 extrapolation
    mult = rfq_multiplier_vector(2, (sp + no) / 2.0, 1.0, max_age_min=60.0,
                                 product_priced=False)
    p_eff = np.clip(cost * mult, 1e-4, 0.999)
    scale = p_eff / cost
    sp_eff = np.clip(sp * scale, 1e-4, 0.999)
    no_eff = np.clip(no * scale, 1e-4, 0.999)
    inv_e = 1.0 / p_eff
    fee1e = kalshi_fee(inv_e, sp_eff, TAKER_RATE)
    fee2e = kalshi_fee(inv_e, no_eff, TAKER_RATE)
    profit_net = inv_e * (y - p_eff) - fee1e - fee2e
    cap_net = inv_e * p_eff + fee1e + fee2e
    ev = evaluate_layers(profit_gross, cap_gross, profit_fee, cap_fee,
                         profit_net, cap_net, dates)
    extra = dict(
        n_rows=int(len(ov)),
        n_dates=int(pd.Series(dates).nunique()),
        n_games=int(ov["game_key"].nunique()),
        mean_cost_real_ask=float(np.mean(cost)),
        mean_payoff=float(np.mean(y)),
        gross_edge_no_fee=float(np.mean(y - cost)),
        mean_leg_ask=float(np.mean((sp + no) / 2.0)),
        rfq_multiplier_mean=float(np.mean(mult)),
        price_eff_mean=float(np.mean(p_eff)),
        cost_lt_1_share=float(np.mean(cost < 1)),
    )
    ev.update(summarize_extra(dates, extra))
    ev.update(panel_meta)
    return ev


def implied_median(g):
    g = g.dropna(subset=["strike"]).sort_values("strike").drop_duplicates("strike")
    if len(g) < 4:
        return np.nan
    s = g["strike"].values
    m = (g["bid"].values + g["ask"].values) / 2.0
    for i in range(len(s) - 1):
        if m[i] >= 0.5 >= m[i + 1] and s[i + 1] > s[i]:
            return float(s[i] + (m[i] - 0.5) / max(1e-9, (m[i] - m[i + 1]))
                         * (s[i + 1] - s[i]))
    return np.nan


def build_ma02_basis(pp):
    df = period_filter(pp)
    tot = df[df["mtype"].isin(["TOTAL", "TEAMTOTAL"])].copy()
    med = {}
    for (gk, fam), g in tot[tot["mtype"] == "TOTAL"].groupby(["game_key", "family"]):
        if g["quote_ts"].max() - g["quote_ts"].min() > 600:
            continue
        v = implied_median(g)
        if np.isfinite(v):
            med[(gk, fam)] = v
    team_med = {}
    for (gk, team), g in tot[tot["mtype"] == "TEAMTOTAL"].groupby(["game_key", "team"]):
        if g["quote_ts"].max() - g["quote_ts"].min() > 600:
            continue
        v = implied_median(g)
        if np.isfinite(v):
            team_med[(gk, team)] = v
    evd = {}
    for (gk, fam), v in med.items():
        evd.setdefault(gk, {})[fam] = v
    team_by_game = {}
    for (gk, tm), v in team_med.items():
        team_by_game.setdefault(gk, []).append(v)
    gk_date = df.groupby("game_key")["et_date"].first().to_dict()
    gk_sport = df.groupby("game_key")["sport"].first().to_dict()
    rows = []
    for gk, d in evd.items():
        if gk_sport.get(gk) != "NBA":
            continue
        et_date = gk_date.get(gk)
        if not et_date:
            continue
        specs = []
        if all(k in d for k in ["KXNBA1HTOTAL", "KXNBA1QTOTAL", "KXNBA2QTOTAL"]):
            specs.append(("1H_vs_Q12", "KXNBA1HTOTAL",
                          d["KXNBA1HTOTAL"] - (d["KXNBA1QTOTAL"] + d["KXNBA2QTOTAL"])))
        if all(k in d for k in ["KXNBA2HTOTAL", "KXNBA3QTOTAL", "KXNBA4QTOTAL"]):
            specs.append(("2H_vs_Q34", "KXNBA2HTOTAL",
                          d["KXNBA2HTOTAL"] - (d["KXNBA3QTOTAL"] + d["KXNBA4QTOTAL"])))
        tm = team_by_game.get(gk, [])
        if len(tm) == 2 and "KXNBA1HTOTAL" in d:
            specs.append(("team_sum_vs_1H", "KXNBA1HTOTAL", sum(tm) - d["KXNBA1HTOTAL"]))
        for cname, target_fam, basis in specs:
            tgt = df[(df["game_key"] == gk) & (df["family"] == target_fam)].copy()
            if len(tgt) == 0:
                continue
            tgt["mid"] = (tgt["bid"] + tgt["ask"]) / 2.0
            tgt["dist"] = (tgt["mid"] - 0.5).abs()
            row = tgt.sort_values("dist").iloc[0]
            for delta in [0.10, 0.25, 0.50, 0.75, 1.00]:
                if abs(basis) < delta:
                    continue
                if basis <= -delta:
                    price = float(row["ask"])
                    outcome = int(row["y"])
                else:
                    price = 1.0 - float(row["bid"])
                    outcome = 1 - int(row["y"])
                if not (0 < price < 1):
                    continue
                rows.append(dict(et_date=str(et_date), game_key=str(gk),
                                 construct=cname, delta=float(delta),
                                 price=float(price), y=float(outcome)))
    bdf = pd.DataFrame(rows)
    if len(bdf):
        bdf = bdf[(bdf["et_date"] >= EVAL_MIN) & (bdf["et_date"] <= EVAL_MAX)].copy()
    return bdf


def eval_basis_panel(bdf, panel_meta):
    p = clip_price(bdf["price"].values)
    y = bdf["y"].values.astype(float)
    dates = bdf["et_date"].values
    layers = flat_dollar_layers(p, y, rfq_multiplier=None, rate=TAKER_RATE)
    ev = evaluate_layers(layers["profit_gross"], layers["capital_gross"],
                         layers["profit_fee"], layers["capital_fee"],
                         layers["profit_net"], layers["capital_net"], dates)
    extra = dict(
        n_rows=int(len(p)),
        n_dates=int(pd.Series(dates).nunique()),
        n_games=int(bdf["game_key"].nunique()),
        mean_price=float(np.mean(p)),
        hit_rate=float(np.mean(y)),
        execution_note="single-leg taker trade; no RFQ combo premium",
        rfq_multiplier_mean=1.0,
        price_eff_mean=float(np.mean(layers["price_eff"])),
    )
    ev.update(summarize_extra(dates, extra))
    ev.update(panel_meta)
    return ev


# ---------------------------------------------------------------------------
# MA-03: period-market same-game positive-correlation stacks
# ---------------------------------------------------------------------------
def ma03_build_legs(df, lo=0.85, hi=0.95):
    rows = []
    for side, price, y in [("YES", df["ask"].values, df["y"].values),
                           ("NO", 1.0 - df["bid"].values, 1 - df["y"].values)]:
        t = df.copy()
        t["side"] = side
        t["price"] = price
        t["y"] = y
        t = t[(t["price"] >= lo) & (t["price"] < hi)]
        rows.append(t)
    legs = pd.concat(rows, ignore_index=True)
    legs["dist"] = (legs["price"] - 0.88).abs()
    legs = legs.sort_values(["dist", "ticker"]).drop_duplicates(
        ["game_key", "family", "team", "side"]
    )
    return legs


def ma03_make_pairs(legs, la, lb, same_team=False, same_side=True,
                    team_none_any=False, dedupe_unordered=False):
    A = legs[legs["family"].isin(la)].copy()
    B = legs[legs["family"].isin(lb)].copy()
    if team_none_any:
        A["team"] = "any"
        B["team"] = "any"
    keys = ["game_key", "et_date"]
    if same_team:
        keys.append("team")
    if same_side:
        keys.append("side")
    m = A.merge(B, on=keys, suffixes=("_a", "_b"))
    m = m[m["ticker_a"] != m["ticker_b"]].copy()
    if dedupe_unordered:
        m["pair_key"] = [tuple(sorted([a, b])) for a, b in
                         zip(m["ticker_a"], m["ticker_b"])]
        m = m.drop_duplicates("pair_key")
    return m


def eval_ma03_panel(m, panel_meta):
    p = clip_price(m["price_a"].values.astype(float) * m["price_b"].values.astype(float))
    y = (m["y_a"].values.astype(float) * m["y_b"].values.astype(float))
    dates = m["et_date"].astype(str).values
    mean_ask = (m["price_a"].values.astype(float) + m["price_b"].values.astype(float)) / 2.0
    mult = rfq_multiplier_vector(2, mean_ask, 1.0, max_age_min=60.0,
                                 product_priced=True)
    layers = flat_dollar_layers(p, y, rfq_multiplier=mult, rate=TAKER_RATE)
    ev = evaluate_layers(layers["profit_gross"], layers["capital_gross"],
                         layers["profit_fee"], layers["capital_fee"],
                         layers["profit_net"], layers["capital_net"], dates)
    extra = dict(
        n_rows=int(len(p)),
        n_dates=int(pd.Series(dates).nunique()),
        n_games=int(m["game_key"].nunique()),
        mean_pa=float(np.mean(m["price_a"].values.astype(float))),
        mean_pb=float(np.mean(m["price_b"].values.astype(float))),
        mean_product=float(np.mean(p)),
        joint_hit=float(np.mean(y)),
        mean_leg_ask=float(np.mean(mean_ask)),
        rfq_multiplier_mean=float(np.mean(mult)),
        price_eff_mean=float(np.mean(layers["price_eff"])),
    )
    ev.update(summarize_extra(dates, extra))
    ev.update(panel_meta)
    return ev


# ---------------------------------------------------------------------------
# FBQ-870: anti-correlated 12/16-leg tickets (per-date real-ask panel)
# ---------------------------------------------------------------------------
def eval_fbq870_panel(per_date, k, panel_meta):
    d = per_date[(per_date["pool"] == "all") & (per_date["cons"] == "anti")
                 & (per_date["k"].astype(float) == float(k))
                 & (per_date["split"] == "holdout")].copy()
    d["date"] = pd.to_datetime(d["date"]).dt.strftime("%Y-%m-%d")
    d = d[(d["date"] >= EVAL_MIN) & (d["date"] <= EVAL_MAX)].copy()
    P = pd.to_numeric(d["mean_prod"], errors="coerce")
    H = pd.to_numeric(d["hit_rate"], errors="coerce")
    ok = P.notna() & H.notna() & (P > 0) & (P < 1) & (H >= 0) & (H <= 1)
    d, P, H = d[ok].copy(), P[ok].copy(), H[ok].copy()
    p = np.clip(P.values.astype(float), 1e-4, 0.999)
    h = np.clip(H.values.astype(float), 0.0, 1.0)
    dates = d["date"].values
    mean_leg_ask = 0.9035  # audited mean real ask in 0.85-0.95 export (50,022 rows)
    share = 1.0 / float(k)  # anti: one leg per game
    mult = rfq_multiplier_vector(k, mean_leg_ask, share, max_age_min=60.0,
                                 product_priced=True)
    layers = flat_dollar_layers_expected_hit(p, h, rfq_multiplier=mult,
                                             rate=TAKER_RATE)
    ev = evaluate_layers(layers["profit_gross"], layers["capital_gross"],
                         layers["profit_fee"], layers["capital_fee"],
                         layers["profit_net"], layers["capital_net"], dates)
    extra = dict(
        n_rows=int(len(p)),
        n_dates=int(pd.Series(dates).nunique()),
        n_draws_per_date=int(pd.to_numeric(d["n_draws"], errors="coerce").fillna(0).iloc[0])
        if len(d) else 0,
        n_ticket_draws_proxy=int(len(p) * float(pd.to_numeric(d["n_draws"], errors="coerce").fillna(0).mean()))
        if len(d) else 0,
        k=int(k),
        mean_prod_ask=float(np.mean(p)),
        hit_rate=float(np.mean(h)),
        mean_leg_ask=float(mean_leg_ask),
        rfq_multiplier_mean=float(np.mean(mult)),
        price_eff_mean=float(np.mean(layers["price_eff"])),
        aggregation_note=(
            "per-date 1000-draw candidate panel aggregates from FBQ-870 v5 real-ask "
            "export; E[hit/P] approximated by hit_rate/mean_prod per date"
        ),
    )
    ev.update(summarize_extra(dates, extra))
    ev.update(panel_meta)
    return ev


# ---------------------------------------------------------------------------
def main():
    global T0
    T0 = time.time()
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    n_seeds = 2 if args.smoke else 100
    maker_B = 50 if args.smoke else 1000
    maker_band_B = 20 if args.smoke else 500

    f3 = pd.read_parquet(find_input("f3_panel.parquet"))
    pp = pd.read_parquet(find_input("period_panel.parquet"))
    shadow_sim_path = find_input("shadow_sim.parquet")
    fbq870 = pd.read_csv(find_input("fbqx870_per_date.csv"))
    maker_mod_path = find_input("maker_fill_simulator.py")

    log("loaded inputs", "f3", f3.shape, "period", pp.shape,
        "fbq870", fbq870.shape, "shadow", shadow_sim_path.name)

    # ---------------- guardrail audits ----------------
    audit_f3 = audit_real_ask_inputs(f3, "f3_panel_when_real_ask", price_col="ask",
                                     fair_col="fair")
    pp_audit = pp.copy()
    # period_bid_ask audit uses ask as the price column; no fair column exists
    audit_pp = audit_real_ask_inputs(pp_audit, "period_panel_real_ask", price_col="ask")
    f3_dates = sorted(f3["date"].astype(str).unique())
    f3_coverage = dict(
        rows=int(len(f3)),
        n_dates=int(len(f3_dates)),
        date_min=f3_dates[0],
        date_max=f3_dates[-1],
        et_dates_ge_15=bool(len(f3_dates) >= 15),
        legs_ge_23k=bool(len(f3) >= 23000),
        max_date_le_2026_12_26=bool(f3_dates[-1] <= EVAL_MAX),
        gate_15_dates_23k_legs_pass=bool(len(f3_dates) >= 15 and len(f3) >= 23000
                                         and f3_dates[-1] <= EVAL_MAX),
    )
    pp_dates = sorted(pp["et_date"].astype(str).unique())
    pp_eval_dates = [d for d in pp_dates if EVAL_MIN <= d <= EVAL_MAX]
    pp_coverage = dict(
        rows=int(len(pp)),
        n_dates=int(len(pp_dates)),
        date_min=pp_dates[0],
        date_max=pp_dates[-1],
        eval_dates_dec03_26=int(len(pp_eval_dates)),
        max_date_le_2026_12_26=bool(pp_dates[-1] <= EVAL_MAX),
        nov2829_excluded=bool(not any(d in EXCL_DATES for d in pp_eval_dates)),
    )
    fb_dates = pd.to_datetime(fbq870["date"].astype(str)).dt.strftime("%Y-%m-%d")
    fbq870_coverage = dict(
        rows=int(len(fbq870)),
        n_dates=int(fb_dates.nunique()),
        date_min=str(fb_dates.min()),
        date_max=str(fb_dates.max()),
        max_date_le_2026_12_26=bool(str(fb_dates.max()) <= EVAL_MAX),
        holdout_dec03_26_dates=int(fb_dates[(fb_dates >= EVAL_MIN) & (fb_dates <= EVAL_MAX)].nunique()),
        note="v5 source export: 49,981 legs / 234 dates real Kalshi asks 0.85-0.95; candidate panel held out Dec-2026",
    )
    log("audits", "f3 gate", f3_coverage["gate_15_dates_23k_legs_pass"],
        "period eval dates", pp_coverage["eval_dates_dec03_26"])

    panels = []

    # ---------------- P01/P02 GC-006 E1 ----------------
    pairs = build_e1_pairs(f3)
    log("E1 pairs", len(pairs), pairs["pair_type"].value_counts().to_dict())
    p01 = pairs.copy()
    panels.append(eval_e1_panel(p01, dict(
        panel_id="P01_GC006_E1_pooled_same_player",
        study="GC-006 E1",
        description="Pooled NBA same-player F3 pair combos (4 market pairs, real asks)",
        execution_class="taker_combo_product_of_asks",
    )))
    p02_pairs = pairs[pairs["pair_type"] == "NBA|KXNBAPTS+KXNBAREB"].copy()
    panels.append(eval_e1_panel(p02_pairs, dict(
        panel_id="P02_GC006_E1_PTS_REB_pair",
        study="GC-006 E1",
        description="NBA PTS+REB same-player F3 pair combos (fee-only flagging case)",
        execution_class="taker_combo_product_of_asks",
    )))

    # ---------------- P03/P04 GC-006 E6 ----------------
    tix, sim_meta = e6_simulate_tickets(f3, n_seeds=n_seeds)
    log("E6 tickets", len(tix), "legs_rows", sim_meta["legs_rows"],
        "dates", sim_meta["f3_dates"])
    for strategy, pid in [("shared_anchor", "P03_GC006_E6_shared_anchor"),
                          ("diversified", "P04_GC006_E6_diversified")]:
        panels.append(eval_e6_panel(tix, strategy, dict(
            panel_id=pid,
            study="GC-006 E6",
            description=f"5-ticket daily ladder portfolio ({strategy}), real F3 85-95c asks",
            execution_class="taker_multi_leg_rfq",
        ), sim_meta))

    # ---------------- P05/P06 MA-02 ----------------
    ov = build_ma02_overlay(pp)
    cell = ov[(ov["sport"] == "NBA") & (ov["period"] == "1Q")
              & ((ov["strike"] - 12.5).abs() < 1e-6)].copy()
    log("MA02 overlay cell NBA|1Q|12.5", len(cell), cell["et_date"].nunique() if len(cell) else 0)
    panels.append(eval_overlay_panel(cell, dict(
        panel_id="P05_MA02_overlay_NBA_1Q_12.5",
        study="MA-02",
        description="Short-middle overlay NBA 1Q spread YES 12.5 + winner NO (real asks)",
        execution_class="taker_two_leg_synthetic_rfq",
    )))
    bdf = build_ma02_basis(pp)
    bcell = bdf[(bdf["construct"] == "1H_vs_Q12")
                & ((bdf["delta"] - 0.25).abs() < 1e-9)].copy()
    log("MA02 basis 1H_vs_Q12 d=0.25", len(bcell), bcell["et_date"].nunique() if len(bcell) else 0)
    panels.append(eval_basis_panel(bcell, dict(
        panel_id="P06_MA02_basis_1H_vs_Q12_delta0.25",
        study="MA-02",
        description="Cross-period total basis 1H vs Q1+Q2, delta=0.25, ~50c main rung",
        execution_class="taker_single_leg",
    )))

    # ---------------- P07/P08 MA-03 ----------------
    pp_ma = period_filter(pp)
    pp_ma = pp_ma[pp_ma["et_date"] >= EVAL_MIN].copy()
    legs85 = ma03_build_legs(pp_ma, 0.85, 0.95)
    m7 = ma03_make_pairs(legs85, ["KXNBA1HTOTAL"], ["KXNBA1QTOTAL"],
                         same_team=False, same_side=True, team_none_any=False,
                         dedupe_unordered=False)
    m7 = m7[m7["side"] == "NO"].copy()
    log("MA03 1Htot+1Qtot NO 85-95", len(m7), m7["et_date"].nunique() if len(m7) else 0)
    panels.append(eval_ma03_panel(m7, dict(
        panel_id="P07_MA03_1Htot_1Qtot_NO_85_95",
        study="MA-03",
        description="Same-game period pair stack 1H total + 1Q total NO, 85-95c legs",
        execution_class="taker_combo_product_of_asks",
    )))
    legs80 = ma03_build_legs(pp_ma, 0.80, 0.95)
    m8 = ma03_make_pairs(legs80, ["KXNBA1HTOTAL"], ["KXNBA2HTOTAL"],
                         same_team=False, same_side=True, team_none_any=False,
                         dedupe_unordered=False)
    m8 = m8[m8["side"] == "YES"].copy()
    log("MA03 1Htot+2Htot YES 80-95", len(m8), m8["et_date"].nunique() if len(m8) else 0)
    panels.append(eval_ma03_panel(m8, dict(
        panel_id="P08_MA03_1Htot_2Htot_YES_80_95",
        study="MA-03",
        description="Same-game period pair stack 1H total + 2H total YES, 80-95c sensitivity (fee-only flagging case)",
        execution_class="taker_combo_product_of_asks",
    )))

    # ---------------- P09/P10 FBQ-870 ----------------
    for k, pid in [(12, "P09_FBQ870_anti_k12_holdout"),
                   (16, "P10_FBQ870_anti_k16_holdout")]:
        panels.append(eval_fbq870_panel(fbq870, k, dict(
            panel_id=pid,
            study="FBQ-870",
            description=f"Anti-correlated {k}-leg tickets, all pool, Dec-2026 holdout (real asks 0.85-0.95)",
            execution_class="taker_multi_leg_rfq",
        )))

    # ---------------- multiplicity ----------------
    net_p = [p["net_real_fill"].get("p_one_sided") for p in panels]
    fee_p = [p["fee_only"].get("p_one_sided") for p in panels]
    net_q = bh_adjust(net_p)
    fee_q = bh_adjust(fee_p)
    certified = []
    for p, q in zip(panels, net_q):
        p["net_real_fill"]["bh_q"] = q
        p["fee_only"]["bh_q"] = None
        p["certified_winner"] = bool(
            q is not None and q <= 0.05
            and p["roi_net_real_fill"] is not None and p["roi_net_real_fill"] > 0
            and p["net_real_fill"].get("cluster_t") is not None
            and p["net_real_fill"]["cluster_t"] >= 3.0
        )
        if p["certified_winner"]:
            certified.append(p["panel_id"])
    for p, qf in zip(panels, fee_q):
        p["fee_only"]["bh_q"] = qf

    # ---------------- maker adverse selection layer ----------------
    log("running maker_adverse_selection", "B", maker_B, "band_B", maker_band_B)
    maker = maker_adverse_selection(
        shadow_sim_path, B=maker_B, band_B=maker_band_B, seed=404,
        module_path=maker_mod_path,
    )

    # ---------------- gate / verdict ----------------
    all_net_nonpos = all(
        p["roi_net_real_fill"] is not None and p["roi_net_real_fill"] <= 0.0
        for p in panels
    )
    fee_only_flag_panels = [
        p["panel_id"] for p in panels if p.get("fee_only_kill_demonstrated")
    ]
    translated_used = (audit_f3["translated_main_fair_rows_used"]
                       + audit_pp["translated_main_fair_rows_used"])
    gate = dict(
        all_previously_failing_panels_net_real_fill_le_0=bool(all_net_nonpos),
        at_least_one_study_fee_only_flagging=bool(len(fee_only_flag_panels) > 0),
        fee_only_flag_panels=fee_only_flag_panels,
        translated_main_fair_rows_used=int(translated_used),
        synthetic_ask_roi_claims=False,
        protected_live_files_touched=False,
        passed=bool(all_net_nonpos and len(fee_only_flag_panels) > 0
                    and translated_used == 0),
    )
    verdict = "PASS" if gate["passed"] else "FAIL"

    results = dict(
        study="RFC-DREAM-20261227-01 prototype benchmark",
        title="Unified Real-Fill Cost Envelope (exact fee + RFQ premium + maker adverse selection)",
        generated_utc=pd.Timestamp.utcnow().isoformat(),
        mode="smoke" if args.smoke else "full",
        verdict=verdict,
        gate=gate,
        fixed_split=dict(
            calibrate_through="2026-12-02",
            evaluate_min=EVAL_MIN,
            evaluate_max=EVAL_MAX,
            max_slate_date=EVAL_MAX,
            note=("Envelope cost parameters are deterministic/external (exact fee formula, "
                  "FBQ-853 RFQ regression + empirical haircut anchor, FBQ-400 shadow sim); "
                  "no panel outcomes are fit. Evaluation restricted to ET slate_date "
                  "2026-12-03..2026-12-26."),
        ),
        guardrails=dict(
            research_only=True,
            sqlite_opened=False,
            live_models_recorders_8787_touched=False,
            trading_apis_called=False,
            credentials_read_or_printed=False,
            real_ask_only=True,
            translated_main_fair_rows_used=int(translated_used),
            synthetic_ask_roi_claims=False,
            et_slate_date_conversion=(
                "f3_panel date is ET slate_date derived from game_start_utc -> America/New_York; "
                "period_panel et_date is close_time UTC -> America/New_York; FBQ-870 dates are "
                "snapshot-aligned ET dates from source v5 export"
            ),
            f3_coverage=f3_coverage,
            period_coverage=pp_coverage,
            fbq870_coverage=fbq870_coverage,
            audits=[audit_f3, audit_pp],
            maker_adverse_selection=dict(
                run=True,
                source=str(shadow_sim_path.name),
                n_rows=maker["n_rows"],
                n_dates=maker["n_dates"],
                overall_adverse_vs_all=maker["overall_adverse_vs_all"],
                band_adverse_vs_all_min=maker["band_adverse_vs_all_min"],
                band_adverse_vs_all_max=maker["band_adverse_vs_all_max"],
                note=maker["note"],
            ),
        ),
        panels=panels,
        multiplicity=dict(
            n_pre_registered_panels=len(panels),
            bh_q_net_real_fill=[p["net_real_fill"].get("bh_q") for p in panels],
            bh_q_fee_only=[p["fee_only"].get("bh_q") for p in panels],
            certified_winners=certified,
            n_certified=len(certified),
        ),
        maker_adverse_selection=maker,
        artifacts=dict(
            script="research/freebuff_runs/dream_rfc_work/dream_rfc_benchmark.py",
            module="research/freebuff_runs/dream_rfc_work/execution_cost_envelope.py",
            evaluator="research/freebuff_runs/dream_rfc_work/envelope_evaluator.py",
            results="research/freebuff_runs/dream_rfc_prototype_results.json",
            report="research/freebuff_runs/dream_rfc_prototype_report.md",
        ),
        limitations=[
            "FBQ-870 candidate panels are re-priced from published per-date 1000-draw aggregates "
            "(mean_prod, hit_rate) because raw draw matrices were not stored; hit_rate/mean_prod "
            "matches published 1000-draw fee-adjusted ROI within ~0.2 pp.",
            "RFQ M1 regression was fit on 98 quote-matched Dec-2026 fills (mostly selected long-shot "
            "combos, 3 fills with 2-8 legs); for high-price multi-leg products the envelope uses the "
            "larger of M1 and the empirical W4/DISC-002 haircut floor h=0.834, which is conservative.",
            "shadow_sim covers 10 ET dates (below the 15-date F3 gate) and is the FBQ-400 maker "
            "adverse-selection anchor, not an F3 strategy panel.",
            "MA-02 overlay trades are 2-leg synthetic positions; the envelope applies the empirical "
            "2-leg RFQ haircut anchor to their combined real-ask cost.",
        ],
    )

    out_dir = Path(os.environ.get("AGENT37_OUTPUT_DIR", HERE))
    if args.out:
        out_path = Path(args.out)
    else:
        out_path = out_dir / ("dream_rfc_prototype_results_smoke.json" if args.smoke
                              else "dream_rfc_prototype_results.json")
    json_safe(results)
    dump_json(results, out_path)
    log("wrote", str(out_path), "verdict", verdict)

    # concise stdout table
    print("\npanel_id | study | n | dates | gross | fee_only | net_real_fill | mult | t_net | q_net")
    for p in panels:
        print("%s | %s | %d | %d | %+.4f | %+.4f | %+.4f | %.3f | %+.2f | %s" % (
            p["panel_id"], p["study"], p.get("n_rows", 0), p.get("n_dates", 0),
            p.get("roi_gross_pre_fee") or 0.0,
            p.get("roi_fee_only") or 0.0,
            p.get("roi_net_real_fill") or 0.0,
            p.get("rfq_multiplier_mean", 1.0) or 1.0,
            p["net_real_fill"].get("cluster_t") or 0.0,
            p["net_real_fill"].get("bh_q"),
        ))
    print("\nGATE:", json.dumps(gate, default=str))
    print("MAKER overall adverse:", maker["overall_adverse_vs_all"],
          "band min/max:", maker["band_adverse_vs_all_min"], maker["band_adverse_vs_all_max"])


if __name__ == "__main__":
    main()
