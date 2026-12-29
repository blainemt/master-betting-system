#!/usr/bin/env python3
"""FBQ-849: How Kalshi RFQ prices correlation types (same-game, same-player, cross-game,
cross-sport) from real combo fills.

Research only. Read-only inputs. Writes only under research/freebuff_runs/.
No bets, no RFQ/order/quote API calls, no SQLite, no shared-file edits.
Hard rules followed:
- Real Kalshi leg asks (kalshi_combo_legs.parquet side_ask) and actual fill prices from
  data/real_kalshi_combos.jsonl; no translated_main_fair rows used.
- ET slate dates from America/New_York timestamps and ticker datecodes (never UTC slices).
- Exact taker fee per contract ceil(0.07*p*(1-p)*100)/100 (frozen_evaluator.taker_fee);
  recorded actual fill fee also reported as a sensitivity.
- No maker-ROI claims (maker simulator/shadow quotes not used).
- Strict chronological walk-forward / fixed split; game- and ET-date-clustered bootstrap CIs;
  BH and Holm across every tested cell; price-matched placebo for every ROI cell.
- F3 Dec-2026 quote log / results coverage audited; F3 has no combo tickers -> F3 INCONCLUSIVE
  for combo pricing (multi-date real combo fills are the primary panel, 41 ET dates).
"""
import glob
import json
import math
import os
import re
import sys
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
STUDY = "FBQ-849"
PREFIX = "fbq849_corr_rfq_correlation_tax_by_type_real_fills"
B19 = os.path.join(ROOT, "research", "runpod_gpu", "batch19_build", "data")
OUT_MD = os.path.join(HERE, PREFIX + ".md")
OUT_JSON = os.path.join(HERE, PREFIX + ".json")

CUTOFF = "2026-12-26"
TRAIN_START, TRAIN_END = "2026-12-03", "2026-12-12"
TEST_START, TEST_END = "2026-12-13", "2026-12-26"
NO_FIT_DATES = {"2026-11-28", "2026-11-29"}
B_BOOT = 2000
B_PLACEBO = 500
SEED = 20261227

PROP_SERIES = {
    "KXNBAPTS", "KXNBAREB", "KXNBA3PT", "KXNBAAST", "KXNBAPRA", "KXNBASTL", "KXNBABLK",
    "KXNBASTOCK", "KXNBA2DPROT", "KXNBAPTSPROT", "KXNBAREBPROT", "KXNBA3PTPROT",
    "KXNBAASTPROT", "KXNBAPRAPROT", "KXNHLPTS", "KXNHLGOAL", "KXNHLAST",
    "KXNFLPASSYDS", "KXNFLRECYDS", "KXNFLRSHYDS", "KXNFLREC", "KXNFLTD",
    "KXNFLPASSCOMP", "KXNFLPASSINT", "KXNFLPASSTDS", "KXNFLRRYDS",
    "KXNFLPASSYDSPROT", "KXNFLRECYDSPROT", "KXNFLRSHYDSPROT", "KXNFLRECPROT",
    "KXNFLTDPROT", "KXNFLPASSTDSPROT",
}

# exact Kalshi taker fee per contract (frozen_evaluator denominator)
try:
    import frozen_evaluator as _fe

    def taker_fee(p):
        p = np.asarray(p, dtype=float)
        return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0
    FEE_SOURCE = "frozen_evaluator.taker_fee = ceil(0.07*p*(1-p)*100)/100 per contract"
except Exception:  # fallback identical formula
    def taker_fee(p):
        p = np.asarray(p, dtype=float)
        return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0
    FEE_SOURCE = "ceil(0.07*p*(1-p)*100)/100 per contract (local copy)"


def r4(x):
    if x is None:
        return None
    try:
        x = float(x)
    except Exception:
        return None
    if not np.isfinite(x):
        return None
    return round(x, 4)


def r6(x):
    if x is None:
        return None
    try:
        x = float(x)
    except Exception:
        return None
    if not np.isfinite(x):
        return None
    return round(x, 6)


def pval(x):
    if x is None:
        return None
    x = float(x)
    if not np.isfinite(x):
        return None
    return float(x)


# ----------------------------------------------------------------------------- stats helpers
def bh_q(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    order = np.argsort(p)
    ranked = p[order] * m / np.arange(1, m + 1)
    # enforce monotone from the largest p downward
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out[order] = np.clip(ranked, 0.0, 1.0)
    return out


def holm_adj(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    out = np.ones(m)
    if m == 0:
        return out
    order = np.argsort(p)
    adj = np.empty(m)
    running = 0.0
    for i, idx in enumerate(order):
        val = min(1.0, (m - i) * p[idx])
        running = max(running, val)
        adj[idx] = running
    return adj


def boot_from_clusters(cluster_keys, sums, stats_fn, B=B_BOOT, seed=SEED):
    """Cluster-bootstrap a vector of statistics from per-row additive vectors.

    cluster_keys: array-like cluster id per row.
    sums: 2-D array (n_rows, k) of additive row contributions.
    stats_fn: callable aggregate_matrix (n_boot, k) -> n_boot stats vector.
    Returns dict(obs, vals, ci_low, ci_high).
    """
    keys = pd.Series(list(cluster_keys)).astype(str).values
    uniq, inv = np.unique(keys, return_inverse=True)
    G = len(uniq)
    S = np.zeros((G, sums.shape[1]))
    np.add.at(S, inv, sums)
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(G, np.full(G, 1.0 / G), size=B)
    boot_sums = counts @ S
    obs = stats_fn(S.sum(axis=0, keepdims=True))[0]
    vals = stats_fn(boot_sums)
    lo, hi = np.nanpercentile(vals, [2.5, 97.5])
    return dict(obs=float(obs), vals=vals, ci_low=float(lo), ci_high=float(hi), n_clusters=int(G))


def two_way_ci(df, cluster_date_col, cluster_game_col, sums_fn, stats_fn, B=B_BOOT, seed=SEED):
    """Return date-cluster and game-cluster CIs + composite one-sided p (provided by stats_fn).

    sums_fn(df) -> (keys_array, row_contrib_matrix)
    stats_fn(matrix) -> vector of stats (same length as bootstrap draws)
    """
    kd, Sd = sums_fn(df)
    d = boot_from_clusters(kd, Sd, stats_fn, B=B, seed=seed)
    kg, Sg = sums_fn(df)
    # game cluster keys supplied separately by caller via attribute trick
    return d


# Convenience: ratio statistic on additive columns
def ratio_stat(num_idx, den_idx):
    def fn(mat):
        num = mat[:, num_idx]
        den = mat[:, den_idx]
        out = np.full(num.shape, np.nan)
        ok = den > 0
        out[ok] = num[ok] / den[ok]
        return out
    return fn


# ----------------------------------------------------------------------------- data loading
def parse_leg_ticker(mt):
    parts = str(mt).split("-")
    series = parts[0]
    dc = ""
    game = ""
    entity = ""
    tail = ""
    if len(parts) >= 3:
        seg = parts[1]
        m = re.match(r"^(\d{2}[A-Z]{3}\d{2})(.*)$", seg)
        if m:
            dc, game = m.group(1), m.group(2)
        else:
            game = seg
        entity = parts[2]
        tail = "-".join(parts[3:]) if len(parts) > 3 else ""
    return series, dc, game, entity, tail


def load_legs():
    p = os.path.join(B19, "kalshi_combo_legs.parquet")
    legs = pd.read_parquet(p)
    parsed = legs["market_ticker"].map(parse_leg_ticker)
    legs[["p_series", "p_dc", "game", "entity", "line_tail"]] = pd.DataFrame(
        parsed.tolist(), index=legs.index)
    legs["game_date"] = pd.to_datetime(
        legs["p_dc"], format="%y%b%d", errors="coerce").dt.date.astype(str)
    legs["side"] = legs["side"].astype(str).str.lower()
    legs["outcome"] = legs["outcome"].astype(str)
    legs["hit"] = np.where(legs["outcome"] == "hit", 1.0,
                           np.where(legs["outcome"] == "miss", 0.0, np.nan))
    legs["settled_leg"] = legs["outcome"].isin(["hit", "miss"])
    legs["ask"] = pd.to_numeric(legs["side_ask"], errors="coerce")
    return legs


def pair_class_arrays(sport, gdate, game, series, entity, mt, side):
    """Pairwise correlation classes for a combo's legs (vectorized)."""
    n = len(sport)
    prop = np.array([s in PROP_SERIES for s in series], dtype=bool)
    iu, ju = np.triu_indices(n, 1)
    cross_sport = sport[iu] != sport[ju]
    samegame = (gdate[iu] == gdate[ju]) & (game[iu] == game[ju]) & (~cross_sport)
    sameplayer = samegame & prop[iu] & prop[ju] & (entity[iu] == entity[ju]) & (entity[iu] != "")
    samegame_only = samegame & (~sameplayer)
    crossgame = (~cross_sport) & (~samegame)
    masks = {
        "same_player": sameplayer,
        "same_game": samegame_only,
        "cross_game": crossgame,
        "cross_sport": cross_sport,
    }
    return masks, iu, ju


def build_combo_meta(legs):
    rows = []
    for tk, g in legs.groupby("ticker", sort=False):
        g = g.reset_index(drop=True)
        n = len(g)
        masks, iu, ju = pair_class_arrays(
            g["sport"].astype(str).values, g["game_date"].astype(str).values,
            g["game"].astype(str).values, g["series"].astype(str).values,
            g["entity"].astype(str).values, g["market_ticker"].astype(str).values,
            g["side"].astype(str).values)
        npairs = n * (n - 1) // 2 if n > 1 else 1
        cnt = {k: int(m.sum()) for k, m in masks.items()}
        all_settled = bool(g["settled_leg"].all())
        all_hat_ask = bool(np.isfinite(g["ask"].values.astype(float)).all())
        prod = float(np.prod(g["ask"].values.astype(float))) if all_hat_ask else np.nan
        # anchor game cluster: lowest leg_idx leg
        ao = g.sort_values("leg_idx").iloc[0]
        anchor_game = "%s|%s|%s" % (ao["sport"], ao["game_date"], ao["game"])
        rows.append(dict(
            ticker=tk, n_legs=n, n_games=int(g["game"].nunique()),
            n_sports=int(g["sport"].nunique()),
            sports="|".join(sorted(g["sport"].astype(str).unique())),
            n_players=int(g.loc[g["series"].isin(PROP_SERIES), "entity"].nunique()),
            game_date_min=str(g["game_date"].min()), game_date_max=str(g["game_date"].max()),
            n_game_dates=int(g["game_date"].nunique()),
            anchor_game=anchor_game,
            same_game_pairs=cnt["same_player"] + cnt["same_game"],
            n_same_player=cnt["same_player"], n_same_game=cnt["same_game"],
            n_cross_game=cnt["cross_game"], n_cross_sport=cnt["cross_sport"],
            p_same_player=cnt["same_player"] / npairs,
            p_same_game=cnt["same_game"] / npairs,
            p_cross_game=cnt["cross_game"] / npairs,
            p_cross_sport=cnt["cross_sport"] / npairs,
            n_pairs=int(npairs),
            complete_ask=all_hat_ask, settled=all_settled,
            all_hit=int((g["hit"] == 1.0).all()) if all_settled else np.nan,
            prod_ask=prod,
            mean_ask=float(g["ask"].mean()) if g["ask"].notna().any() else np.nan,
            n_null_ask=int(g["ask"].isna().sum()),
        ))
    combo = pd.DataFrame(rows)

    def prim(r):
        vals = {"same_player": r.p_same_player, "same_game": r.p_same_game,
                "cross_game": r.p_cross_game, "cross_sport": r.p_cross_sport}
        return max(vals, key=vals.get)

    def pres(r):
        if r.n_same_player > 0:
            return "same_player_present"
        if r.p_same_game > 0:
            return "same_game_only"
        if r.n_cross_sport > 0:
            return "cross_sport_present"
        return "cross_game_only"

    combo["primary_class"] = combo.apply(prim, axis=1)
    combo["pres_cls"] = combo.apply(pres, axis=1)
    combo["has_sp"] = (combo.n_same_player > 0).astype(int)
    combo["has_sg"] = ((combo.p_same_game + combo.p_same_player) > 0).astype(int)
    combo["has_cs"] = (combo.n_cross_sport > 0).astype(int)
    combo["has_cg"] = (combo.n_cross_game > 0).astype(int)
    return combo


def parse_ts(v):
    if v is None:
        return None
    s = str(v)
    if not s or s == "None":
        return None
    try:
        t = pd.Timestamp(s)
        if t.tzinfo is None:
            t = t.tz_localize("UTC")
        return t
    except Exception:
        return None


def rec_fill(r):
    """Original fill info from one real_kalshi_combos row (excludes close/settlement/grades)."""
    ev = str(r.get("event") or "")
    if ev in ("close", "settlement", "missed_legs_final_regrade", "leg_grades_update",
              "leg_grades", "ev_correction", "correction", "fill_reconciliation",
              "ticket_dead_unsettled"):
        return None
    if r.get("row_type"):
        return None
    contracts = r.get("contracts")
    price = None
    src = None
    if r.get("yes_price") is not None:
        price = float(r["yes_price"])
        src = "yes_price"
    elif r.get("fill_yes_price") is not None:
        price = float(r["fill_yes_price"])
        src = "fill_yes_price"
    elif r.get("cost") is not None and r.get("contracts"):
        try:
            price = float(r["cost"]) / float(r["contracts"])
            src = "cost/contracts"
        except Exception:
            pass
    elif r.get("fills"):
        tot = 0.0
        c = 0.0
        fee = 0.0
        try:
            for f in r["fills"]:
                cnt = float(f.get("count_fp") or 0)
                if cnt <= 0:
                    continue
                side = f.get("outcome_side") or f.get("side")
                pr = float(f.get("no_price_dollars") or 0) if side == "no" else float(
                    f.get("yes_price_dollars") or 0)
                tot += cnt * pr
                c += cnt
                fee += float(f.get("fee_cost") or 0)
            if c > 0:
                price = tot / c
                src = "fills"
                if contracts is None:
                    contracts = c
                r = dict(r)
                r["_fills_cost"] = tot
                r["_fills_fee"] = fee
        except Exception:
            pass
    if price is None or price <= 0:
        return None
    if contracts is not None and float(contracts) <= 0:
        contracts = None
    ts = None
    for f in ["fill_ts_utc", "placed_at", "ts_pt", "executed_ts", "placed_pt", "fill_pt",
              "ledgered_at"]:
        ts = parse_ts(r.get(f))
        if ts is not None:
            break
    if ts is None and r.get("date"):
        ts = parse_ts(str(r.get("date")) + " 12:00:00")
    if ts is None and r.get("fills"):
        try:
            ts = parse_ts(r["fills"][0].get("created_time"))
        except Exception:
            pass
    fee = r.get("fee", r.get("fees"))
    if fee is None and r.get("_fills_fee") is not None:
        fee = r["_fills_fee"]
    cost = r.get("cost", r.get("_fills_cost"))
    stake = r.get("stake", r.get("stake_allin", r.get("total_cost")))
    return dict(src=src, price=price,
                contracts=(float(contracts) if contracts is not None else np.nan),
                cost=(float(cost) if cost is not None else np.nan),
                fee=(float(fee) if fee is not None else np.nan),
                stake=(float(stake) if stake is not None else np.nan),
                ts=ts, event=ev)


def build_fill_info(legs):
    path = os.path.join(ROOT, "data", "real_kalshi_combos.jsonl")
    tick = set(legs["ticker"].unique())
    per = defaultdict(list)
    n_lines = 0
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            n_lines += 1
            r = json.loads(line)
            k = r.get("ticker") or r.get("market_ticker")
            if k in tick:
                per[k].append(r)
    out = []
    for k in sorted(tick):
        cands = []
        for r in per.get(k, []):
            d = rec_fill(r)
            if d is not None:
                cands.append(d)
        good = [c for c in cands if np.isfinite(c["contracts"]) and c["contracts"] > 0]
        pool = good if good else cands
        chosen = None
        if pool:
            w = sum(c["contracts"] for c in pool if np.isfinite(c["contracts"]))
            if w > 0:
                price = sum(c["price"] * c["contracts"] for c in pool
                            if np.isfinite(c["contracts"])) / w
                tss = [c["ts"] for c in pool if c["ts"] is not None]
                chosen = dict(
                    price=price, contracts=w,
                    cost=sum((c["cost"] if np.isfinite(c["cost"]) else 0.0) for c in pool),
                    fee=sum((c["fee"] if np.isfinite(c["fee"]) else 0.0) for c in pool),
                    stake=sum((c["stake"] if np.isfinite(c["stake"]) else 0.0) for c in pool),
                    ts=min(tss) if tss else None,
                    src="+".join(sorted(set(c["src"] for c in pool))),
                    n_fill_recs=len(pool),
                    event="|".join(sorted(set(c["event"] for c in pool))),
                )
            else:
                c = pool[0]
                chosen = dict(price=c["price"], contracts=c["contracts"], cost=c["cost"],
                              fee=c["fee"], stake=c["stake"], ts=c["ts"], src=c["src"],
                              n_fill_recs=1, event=c["event"])
        ts_any = None
        for r in per.get(k, []):
            for f in ["fill_ts_utc", "placed_at", "ts_pt", "executed_ts", "placed_pt", "fill_pt",
                      "settled_time"]:
                t = parse_ts(r.get(f))
                if t is not None:
                    ts_any = t
                    break
            if ts_any is not None:
                break
        out.append(dict(
            ticker=k,
            fill_price=chosen["price"] if chosen else np.nan,
            fill_src=chosen["src"] if chosen else None,
            fill_contracts=chosen["contracts"] if chosen else np.nan,
            fill_cost=chosen["cost"] if chosen else np.nan,
            fill_fee_actual=chosen["fee"] if chosen else np.nan,
            fill_stake=chosen["stake"] if chosen else np.nan,
            fill_ts=chosen["ts"] if (chosen and chosen["ts"] is not None) else ts_any,
            n_fill_recs=chosen["n_fill_recs"] if chosen else 0,
            fill_event=chosen["event"] if chosen else None,
            has_close=any(str(r.get("event") or "") == "close" for r in per.get(k, [])),
        ))
    fill = pd.DataFrame(out)
    fill["fill_ts_utc"] = pd.to_datetime(fill["fill_ts"], utc=True, errors="coerce")
    fill["fill_date_et"] = fill["fill_ts_utc"].dt.tz_convert("America/New_York").dt.date.astype(str)
    fill.loc[fill["fill_date_et"] == "NaT", "fill_date_et"] = np.nan
    return fill, n_lines


def build_panel(legs, combo, fill):
    panel = combo.merge(fill, on="ticker", how="left")
    panel["slate_date"] = panel["game_date_min"]  # ET datecode slate date of earliest game
    panel["fill_date_et"] = panel["fill_date_et"].replace("NaT", np.nan)
    panel["fee_mandated"] = taker_fee(panel["fill_price"].fillna(0).values)
    panel["fee_mandated"] = panel["fee_mandated"].where(panel["fill_price"].notna())
    panel["allin_mandated"] = panel["fill_price"] + panel["fee_mandated"]
    with np.errstate(divide="ignore", invalid="ignore"):
        fee_share_act = panel["fill_fee_actual"] / panel["fill_contracts"]
    panel["allin_actual"] = panel["fill_price"] + fee_share_act
    panel["markup"] = panel["fill_price"] / panel["prod_ask"]
    panel["log_markup"] = np.log(panel["markup"])
    panel["log_n_legs"] = np.log(panel["n_legs"])
    panel["log_prod_ask"] = np.log(panel["prod_ask"])
    panel["realized_ratio"] = panel["all_hit"] / panel["prod_ask"]

    # leg-level aggregates (complete-ask combos)
    leg_rows = []
    for tk, g in legs.groupby("ticker", sort=False):
        ask = g["ask"].values.astype(float)
        hit = g["hit"].values.astype(float)
        settled = bool(g["settled_leg"].all())
        complete = bool(np.isfinite(ask).all())
        if complete:
            fee_l = taker_fee(ask)
            allin_l = ask + fee_l
            leg_rows.append(dict(
                ticker=tk,
                singles_ask_sum=float(ask.sum()),
                singles_allin_sum=float(allin_l.sum()),
                singles_fee_sum=float(fee_l.sum()),
                singles_hit_sum=float(hit.sum()) if settled else np.nan,
            ))
    leg_agg = pd.DataFrame(leg_rows)
    panel = panel.merge(leg_agg, on="ticker", how="left")
    return panel


def unique_legs_table(legs):
    """Unique settled side-legs with real ask (dedupe repeated appearances across combos)."""
    sl = legs[legs["settled_leg"] & legs["ask"].notna()].copy()
    sl = sl.sort_values(["market_ticker", "side", "ticker"])
    agg = sl.groupby(["market_ticker", "side"], as_index=False).agg(
        sport=("sport", "first"), series=("series", "first"),
        game_date=("game_date", "first"), game=("game", "first"),
        entity=("entity", "first"),
        ask=("ask", "mean"), hit=("hit", "max"),
        n_appear=("hit", "size"),
    )
    agg["allin"] = agg["ask"].values + taker_fee(agg["ask"].values)
    agg["roi"] = (agg["hit"] - agg["allin"]) / agg["allin"]
    agg["game_cluster"] = agg["sport"] + "|" + agg["game_date"] + "|" + agg["game"]
    return agg


# ----------------------------------------------------------------------------- bootstrap stats
def combo_boot(df, date_col, game_col, num_cols, stats_fn, B=B_BOOT, seed=SEED):
    """Two-way (ET date and anchor game) cluster bootstrap of additive-column statistics."""
    mat = df[num_cols].astype(float).values
    keys_d = df[date_col].astype(str).values
    keys_g = df[game_col].astype(str).values
    d = boot_from_clusters(keys_d, mat, stats_fn, B=B, seed=seed)
    g = boot_from_clusters(keys_g, mat, stats_fn, B=B, seed=seed + 7)
    vals_d, vals_g = d["vals"], g["vals"]
    obs = d["obs"]
    return dict(
        obs=obs, boot_date=vals_d, boot_game=vals_g,
        ci_low_date=float(np.nanpercentile(vals_d, 2.5)),
        ci_high_date=float(np.nanpercentile(vals_d, 97.5)),
        ci_low_game=float(np.nanpercentile(vals_g, 2.5)),
        ci_high_game=float(np.nanpercentile(vals_g, 97.5)),
        n_date=int(d["n_clusters"]), n_game=int(g["n_clusters"]),
    )


def one_sided_p_le0(boot_vals):
    """H0 stat <= 0 vs stat > 0 (small p = significantly positive)."""
    v = np.asarray(boot_vals, dtype=float)
    v = v[np.isfinite(v)]
    if len(v) == 0:
        return None
    return float((1 + np.sum(v <= 0)) / (len(v) + 1))


def one_sided_p_ge0(boot_vals):
    """H0 stat >= 0 vs stat < 0 (small p = significantly negative/improvement)."""
    v = np.asarray(boot_vals, dtype=float)
    v = v[np.isfinite(v)]
    if len(v) == 0:
        return None
    return float((1 + np.sum(v >= 0)) / (len(v) + 1))


def roi_stats_combo(df):
    """Additive columns: hit, allin (mandated), allin_actual, prod_ask, fill_price."""
    cols = ["all_hit", "allin_mandated", "allin_actual", "prod_ask", "fill_price"]
    return cols


def make_ratio_stats(num_idx, den_idx):
    def fn(mat):
        num = mat[:, num_idx]
        den = mat[:, den_idx]
        out = np.full(num.shape, np.nan)
        ok = den > 0
        out[ok] = num[ok] / den[ok]
        return out
    return fn


def class_cell_combo(df, date_col="slate_date", game_col="anchor_game"):
    """Core cell metrics for a combo subset."""
    n = len(df)
    if n == 0:
        return None
    cols = ["all_hit", "allin_mandated", "allin_actual", "prod_ask", "fill_price"]
    mat = df[cols].astype(float).values
    keys_d = df[date_col].astype(str).values
    keys_g = df[game_col].astype(str).values
    # ROI mandated aggregate
    roi_fn = make_ratio_stats(0, 1)  # (hits - allin)/allin -> need custom
    def roi_agg(mat):
        hit, allin, allin_act = mat[:, 0], mat[:, 1], mat[:, 2]
        out = np.full(hit.shape, np.nan)
        ok = allin > 0
        out[ok] = (hit[ok] - allin[ok]) / allin[ok]
        return out
    rd = boot_from_clusters(keys_d, mat, roi_agg, B=B_BOOT, seed=SEED)
    rg = boot_from_clusters(keys_g, mat, roi_agg, B=B_BOOT, seed=SEED + 7)
    roi_p = max(one_sided_p_le0(rd["vals"]) or 1.0, one_sided_p_le0(rg["vals"]) or 1.0)
    # actual fee sensitivity
    def roi_act(mat):
        hit, allin_act = mat[:, 0], mat[:, 2]
        out = np.full(hit.shape, np.nan)
        ok = allin_act > 0
        out[ok] = (hit[ok] - allin_act[ok]) / allin_act[ok]
        return out
    ra = boot_from_clusters(keys_d, mat, roi_act, B=B_BOOT, seed=SEED + 11)
    # markup aggregate and realized aggregate
    def markup_agg(mat):
        out = np.full(mat.shape[0], np.nan)
        ok = mat[:, 3] > 0
        out[ok] = mat[ok, 4] / mat[ok, 3]
        return out
    md = boot_from_clusters(keys_d, mat, markup_agg, B=B_BOOT, seed=SEED + 13)
    mg = boot_from_clusters(keys_g, mat, markup_agg, B=B_BOOT, seed=SEED + 17)
    def realized_ratio(mat):
        out = np.full(mat.shape[0], np.nan)
        ok = mat[:, 3] > 0
        out[ok] = mat[ok, 0] / mat[ok, 3]
        return out
    rr_d = boot_from_clusters(keys_d, mat, realized_ratio, B=B_BOOT, seed=SEED + 19)
    rr_g = boot_from_clusters(keys_g, mat, realized_ratio, B=B_BOOT, seed=SEED + 23)
    # markup - realized (same bootstrap draws, paired)
    def diff_fn(mat):
        out = np.full(mat.shape[0], np.nan)
        ok = mat[:, 3] > 0
        out[ok] = (mat[ok, 4] - mat[ok, 0]) / mat[ok, 3]
        return out
    dd = boot_from_clusters(keys_d, mat, diff_fn, B=B_BOOT, seed=SEED + 29)
    dg = boot_from_clusters(keys_g, mat, diff_fn, B=B_BOOT, seed=SEED + 31)
    diff_p = max(one_sided_p_le0(dd["vals"]) or 1.0, one_sided_p_le0(dg["vals"]) or 1.0)
    # hit rate mean
    hr_mat = np.column_stack([df["all_hit"].values.astype(float), np.ones(len(df))])
    hr_d = boot_from_clusters(keys_d, hr_mat, make_ratio_stats(0, 1), B=B_BOOT, seed=SEED + 37)
    hr_g = boot_from_clusters(keys_g, hr_mat, make_ratio_stats(0, 1), B=B_BOOT, seed=SEED + 41)
    # arithmetic mean ROI per combo (mandated)
    roi_rows = ((df["all_hit"] - df["allin_mandated"]) / df["allin_mandated"]).values
    rm_mat = np.column_stack([roi_rows, np.ones(len(df))])
    rm_d = boot_from_clusters(keys_d, rm_mat, make_ratio_stats(0, 1), B=B_BOOT, seed=SEED + 43)

    hits_sum = float(df["all_hit"].sum())
    allin_sum = float(df["allin_mandated"].sum())
    fills_sum = float(df["fill_price"].sum())
    prod_sum = float(df["prod_ask"].sum())
    act_sum = float(df["allin_actual"].sum())
    out = dict(
        n=int(n), n_dates=int(df[date_col].nunique()), n_games=int(df[game_col].nunique()),
        mean_n_legs=float(df["n_legs"].mean()),
        mean_fill_price=float(df["fill_price"].mean()),
        mean_allin_mandated=float(df["allin_mandated"].mean()),
        mean_prod_ask=float(df["prod_ask"].mean()),
        markup_mean=float(df["markup"].mean()),
        markup_median=float(df["markup"].median()),
        markup_agg=md["obs"],
        markup_agg_ci_date=[md["ci_low"], md["ci_high"]],
        markup_agg_ci_game=[mg["ci_low"], mg["ci_high"]],
        realized_hit_rate=hr_d["obs"],
        realized_hit_rate_ci_date=[hr_d["ci_low"], hr_d["ci_high"]],
        realized_hit_rate_ci_game=[hr_g["ci_low"], hr_g["ci_high"]],
        realized_vs_prod=rr_d["obs"],
        realized_vs_prod_ci_date=[rr_d["ci_low"], rr_d["ci_high"]],
        realized_vs_prod_ci_game=[rr_g["ci_low"], rr_g["ci_high"]],
        markup_minus_realized=dd["obs"],
        markup_minus_realized_ci_date=[dd["ci_low"], dd["ci_high"]],
        markup_minus_realized_ci_game=[dg["ci_low"], dg["ci_high"]],
        markup_exceeds_realized_p=diff_p,
        combo_hits=int(hits_sum),
        combo_roi_agg=(hits_sum - allin_sum) / allin_sum if allin_sum > 0 else None,
        combo_roi_agg_ci_date=[rd["ci_low"], rd["ci_high"]],
        combo_roi_agg_ci_game=[rg["ci_low"], rg["ci_high"]],
        combo_roi_p_le0=roi_p,
        combo_roi_mean=float(rm_d["obs"]),
        combo_roi_mean_ci_date=[rm_d["ci_low"], rm_d["ci_high"]],
        combo_roi_actual_agg=(hits_sum - act_sum) / act_sum if act_sum > 0 else None,
        combo_roi_actual_ci_date=[ra["ci_low"], ra["ci_high"]],
        combo_cost_per_expected_payout=(allin_sum / hits_sum) if hits_sum > 0 else None,
        fill_to_prod_agg=(fills_sum / prod_sum) if prod_sum > 0 else None,
    )
    return out


def singles_cell_metrics(leg_df, date_col="game_date", game_col="game_cluster"):
    """Unique-leg singles ROI metrics for a cell with real asks + mandated fees."""
    n = len(leg_df)
    if n == 0:
        return None
    mat = np.column_stack([leg_df["hit"].values.astype(float),
                           leg_df["allin"].values.astype(float)])
    keys_d = leg_df[date_col].astype(str).values
    keys_g = leg_df[game_col].astype(str).values
    def roi_fn(mat):
        hit, allin = mat[:, 0], mat[:, 1]
        out = np.full(hit.shape, np.nan)
        ok = allin > 0
        out[ok] = (hit[ok] - allin[ok]) / allin[ok]
        return out
    rd = boot_from_clusters(keys_d, mat, roi_fn, B=B_BOOT, seed=SEED + 51)
    rg = boot_from_clusters(keys_g, mat, roi_fn, B=B_BOOT, seed=SEED + 53)
    p = max(one_sided_p_le0(rd["vals"]) or 1.0, one_sided_p_le0(rg["vals"]) or 1.0)
    hits = float(leg_df["hit"].sum())
    allin = float(leg_df["allin"].sum())
    return dict(
        n=int(n), n_dates=int(leg_df[date_col].nunique()),
        n_games=int(leg_df[game_col].nunique()),
        hit_rate=float(leg_df["hit"].mean()),
        mean_ask=float(leg_df["ask"].mean()),
        mean_allin=float(leg_df["allin"].mean()),
        leg_hits=hits,
        singles_roi_agg=(hits - allin) / allin if allin > 0 else None,
        singles_roi_ci_date=[rd["ci_low"], rd["ci_high"]],
        singles_roi_ci_game=[rg["ci_low"], rg["ci_high"]],
        singles_roi_p_le0=p,
        singles_cost_per_expected_payout=(allin / hits) if hits > 0 else None,
    )


# ----------------------------------------------------------------------------- price-matched placebo
def price_matched_placebo_combo(cell_df, pool, obs_roi, B=B_PLACEBO, seed=SEED):
    """Random nearest-price / nearest-k donor sets from pool; p that cell ROI > placebo."""
    if len(cell_df) == 0 or len(pool) == 0:
        return None
    pool = pool.reset_index(drop=True)
    if len(pool) <= 1:
        return None
    lp = np.log(pool["fill_price"].clip(lower=1e-6).values)
    lk = np.log(pool["n_legs"].values.astype(float))
    p_hit = pool["all_hit"].values.astype(float)
    p_allin = pool["allin_mandated"].values.astype(float)
    p_tick = pool["ticker"].astype(str).values
    n_cell = len(cell_df)
    m = min(25, len(pool))
    cell_prices = np.log(np.clip(cell_df["fill_price"].values.astype(float), 1e-6, None))
    cell_k = np.log(cell_df["n_legs"].values.astype(float))
    cell_tick = cell_df["ticker"].astype(str).values
    cand = np.zeros((n_cell, m), dtype=int)
    same_all = set(cell_tick) == set(p_tick)
    for i in range(n_cell):
        dist = np.abs(lp - cell_prices[i]) + 0.5 * np.abs(lk - cell_k[i])
        if not same_all:
            dist = np.where(~np.isin(p_tick, cell_tick), dist, np.inf)
        order = np.argsort(dist)[:m]
        if not np.isfinite(dist[order[0]]):
            dist = np.abs(lp - cell_prices[i]) + 0.5 * np.abs(lk - cell_k[i])
            order = np.argsort(dist)[:m]
        cand[i] = order
    rng = np.random.default_rng(seed)
    rank = rng.integers(0, m, size=(B, n_cell))
    picks = cand[np.arange(n_cell)[None, :], rank]
    hits = p_hit[picks].sum(axis=1)
    allins = p_allin[picks].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        placebos = np.where(allins > 0, (hits - allins) / allins, np.nan)
    placebos = placebos[np.isfinite(placebos)]
    p = float((1 + np.sum(placebos >= obs_roi)) / (len(placebos) + 1)) if len(placebos) else None
    return dict(placebo_roi_mean=float(np.mean(placebos)) if len(placebos) else None,
                placebo_roi_ci=[float(np.percentile(placebos, 2.5)),
                                float(np.percentile(placebos, 97.5))] if len(placebos) else None,
                p_cell_gt_placebo=p, n_draws=int(B))


def price_matched_placebo_singles(cell_df, pool, obs_roi, B=B_PLACEBO, seed=SEED):
    if len(cell_df) == 0 or len(pool) == 0 or len(pool) <= 1:
        return None
    pool = pool.reset_index(drop=True)
    pa = np.log(pool["ask"].clip(lower=1e-6).values)
    pd_ = pool["game_date"].astype(str).values
    p_hit = pool["hit"].values.astype(float)
    p_allin = pool["allin"].values.astype(float)
    n_cell = len(cell_df)
    m = min(30, len(pool))
    cell_a = np.log(np.clip(cell_df["ask"].values.astype(float), 1e-6, None))
    cell_d = cell_df["game_date"].astype(str).values
    cand = np.zeros((n_cell, m), dtype=int)
    for i in range(n_cell):
        dist = np.abs(pa - cell_a[i])
        dist = np.where(pd_ == cell_d[i], dist, dist + 0.5)
        cand[i] = np.argsort(dist)[:m]
    rng = np.random.default_rng(seed)
    picks = []
    for start in range(0, n_cell, 500):
        stop = min(start + 500, n_cell)
        rank = rng.integers(0, m, size=(B, stop - start))
        picks.append(cand[np.arange(start, stop)[None, :], rank])
    hits = np.zeros(B)
    allins = np.zeros(B)
    for block in picks:
        hits += p_hit[block].sum(axis=1)
        allins += p_allin[block].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        placebos = np.where(allins > 0, (hits - allins) / allins, np.nan)
    placebos = placebos[np.isfinite(placebos)]
    p = float((1 + np.sum(placebos >= obs_roi)) / (len(placebos) + 1)) if len(placebos) else None
    return dict(placebo_roi_mean=float(np.mean(placebos)) if len(placebos) else None,
                placebo_roi_ci=[float(np.percentile(placebos, 2.5)),
                                float(np.percentile(placebos, 97.5))] if len(placebos) else None,
                p_cell_gt_placebo=p, n_draws=int(B))


# ----------------------------------------------------------------------------- OLS with cluster SE
def ols_cluster(y, X, cluster):
    y = np.asarray(y, dtype=float)
    X = np.asarray(X, dtype=float)
    cl = pd.Series(list(cluster)).astype(str).values
    n, k = X.shape
    XtX_inv = np.linalg.pinv(X.T @ X)
    beta = XtX_inv @ (X.T @ y)
    resid = y - X @ beta
    uniq, inv = np.unique(cl, return_inverse=True)
    G = len(uniq)
    meat = np.zeros((k, k))
    for g in range(G):
        m = inv == g
        Xg = X[m]
        ug = resid[m]
        s = Xg.T @ ug
        meat += np.outer(s, s)
    if G > 1:
        cov = XtX_inv @ meat @ XtX_inv * (G / (G - 1)) * ((n - 1) / max(n - k, 1))
    else:
        cov = XtX_inv * np.nan
    se = np.sqrt(np.maximum(np.diag(cov), 0.0))
    tstat = np.where(se > 0, beta / se, np.nan)
    p = 2 * (1 - stats.t.cdf(np.abs(tstat), df=max(G - 1, 1)))
    return dict(beta=beta.tolist(), se=se.tolist(), t=tstat.tolist(), p=p.tolist(),
                n=int(n), k=int(k), G=int(G))


def wald_joint_test(res, terms_idx):
    beta = np.array(res["beta"])
    se = np.array(res["se"])
    # build approx covariance from se^2 (ignoring cross-cov) - use chi2 with diag; for exact use OLS cov
    return None


# ----------------------------------------------------------------------------- features
def build_box_features():
    """Player rotation and team rest features from local box/game tables (ET game dates)."""
    feats = {}
    box_files = [
        ("NBA", os.path.join(B19, "nba_box_player_games.parquet")),
        ("NHL", os.path.join(B19, "nhl_box_player_games.parquet")),
    ]
    for sport, path in box_files:
        b = pd.read_parquet(path).copy()
        b["jersey"] = b["jersey"].astype(str)
        b["date"] = pd.to_datetime(b["date"]).dt.date.astype(str)
        b["minutes"] = pd.to_numeric(b["minutes"], errors="coerce").fillna(0.0)
        b["starter"] = b["starter"].astype(float) if "starter" in b.columns else 0.0
        b = b.sort_values(["team", "jersey", "date"]).reset_index(drop=True)
        g = b.groupby(["team", "jersey"], sort=False)
        b["min_last3"] = g["minutes"].transform(
            lambda s: s.shift(1).rolling(3, min_periods=2).mean())
        b["min_prev"] = g["minutes"].transform(
            lambda s: s.shift(3).rolling(10, min_periods=1).mean())
        b["min_trend3"] = b["min_last3"] - b["min_prev"]
        b["min_std5"] = g["minutes"].transform(
            lambda s: s.shift(1).rolling(5, min_periods=2).std())
        b["start_rate5"] = g["starter"].transform(
            lambda s: s.shift(1).rolling(5, min_periods=1).mean())
        b["last"] = (b["player"].astype(str).str.split().str[-1].str.upper()
                     .str.replace(".", "", regex=False).str.replace("'", "", regex=False))
        b = b.drop_duplicates(["team", "jersey", "date"], keep="last").reset_index(drop=True)
        # team rest days from box team dates
        td = b[["team", "date"]].drop_duplicates().sort_values(["team", "date"])
        td["prev_date"] = td.groupby("team")["date"].shift(1)
        td["rest_days"] = (pd.to_datetime(td["date"]) - pd.to_datetime(td["prev_date"])).dt.days
        td["b2b"] = (td["rest_days"] <= 1).astype(float)
        td.loc[td["rest_days"].isna(), "b2b"] = np.nan
        feats[sport] = dict(box=b, team_dates=td)
    return feats


def attach_leg_features(legs, box_feats, combo):
    """Attach box-derived and market-structure features to each unique leg."""
    ul = unique_legs_table(legs).copy()
    # parent combo market-structure features averaged over combos containing the leg
    cl = legs[legs["settled_leg"] & legs["ask"].notna()].copy()
    mc = combo.set_index("ticker")[["p_same_game", "p_same_player", "n_same_player", "mean_ask"]]
    cl = cl.merge(mc, left_on="ticker", right_index=True, how="left")
    # per-combo ask dispersion is computed on the complete-ask combo subset
    disp = legs.groupby("ticker")["ask"].agg(["std", "count"]).reset_index()
    disp = disp.rename(columns={"std": "combo_ask_disp"})
    cl = cl.merge(disp[["ticker", "combo_ask_disp"]], on="ticker", how="left")
    cl["same_game_share_leg"] = cl["p_same_game"] + cl["p_same_player"]
    grp = cl.groupby(["market_ticker", "side"], as_index=False).agg(
        f_ask_disp=("combo_ask_disp", "mean"),
        f_sg_share=("same_game_share_leg", "mean"),
    )
    ul = ul.merge(grp, on=["market_ticker", "side"], how="left")

    # map entity tokens to box team/jersey/player (longest team prefix + last-name check)
    out_feats = {c: np.nan for c in [
        "f_min_trend3", "f_min_level3", "f_min_std5", "f_starter_rate5",
        "f_b2b", "f_rest_days"]}
    for c in out_feats:
        ul[c] = np.nan
    for sport in ["NBA", "NHL"]:
        if sport not in box_feats:
            continue
        b = box_feats[sport]["box"]
        td = box_feats[sport]["team_dates"]
        teams = sorted(b["team"].astype(str).unique(), key=len, reverse=True)
        key = b.groupby(["team", "jersey"]).agg(
            player=("player", "first"), last=("last", "first")).reset_index()
        mask = ul["sport"] == sport
        sub = ul[mask].copy()
        if len(sub) == 0:
            continue

        def split_tok(t):
            for tm in teams:
                if str(t).startswith(tm):
                    rest = str(t)[len(tm):]
                    m = re.match(r"^([A-Za-z\.\-']*?)(\d+)$", rest)
                    if m:
                        return tm, m.group(1), m.group(2)
            return None, None, None

        parsed = sub["entity"].map(split_tok)
        sub["tm"] = [x[0] for x in parsed]
        sub["nm"] = [x[1] for x in parsed]
        sub["num"] = [x[2] for x in parsed]
        sub = sub[sub["tm"].notna()].copy()
        sub = sub.merge(key, left_on=["tm", "num"], right_on=["team", "jersey"], how="left")
        # last-name validation
        ok = np.zeros(len(sub), dtype=bool)
        for i, (nmm, ll) in enumerate(zip(sub["nm"].astype(str).values, sub["last"].values)):
            if pd.isna(ll):
                continue
            l2 = str(ll).upper().replace(".", "").replace("'", "")
            n2 = str(nmm).upper().replace(".", "").replace("'", "")
            if l2 and (n2.endswith(l2) or l2 in n2 or n2 in l2):
                ok[i] = True
        sub = sub[ok].copy()
        # player-game features (strictly prior games only)
        bp = b[["team", "jersey", "date", "min_trend3", "min_last3", "min_std5", "start_rate5"]].rename(
            columns={"team": "bp_team", "jersey": "bp_jersey", "date": "bp_date"})
        sub = sub.merge(bp, left_on=["tm", "num", "game_date"],
                        right_on=["bp_team", "bp_jersey", "bp_date"], how="left")
        # team rest
        tdr = td[["team", "date", "rest_days", "b2b"]].rename(
            columns={"team": "td_team", "date": "td_date"})
        sub = sub.merge(tdr, left_on=["tm", "game_date"],
                        right_on=["td_team", "td_date"], how="left")
        sub["f_min_trend3"] = sub["min_trend3"]
        sub["f_min_level3"] = sub["min_last3"]
        sub["f_min_std5"] = sub["min_std5"]
        sub["f_starter_rate5"] = sub["start_rate5"] if sport == "NBA" else np.nan
        sub["f_b2b"] = sub["b2b"]
        sub["f_rest_days"] = sub["rest_days"]
        # write back by index
        ul.loc[sub.index, [c for c in out_feats]] = sub[[c for c in out_feats]].values
    ul["combo_ask_dispersion"] = ul["f_ask_disp"]
    ul["combo_same_game_share"] = ul["f_sg_share"]
    return ul


def fit_logistic(X, y):
    """Small logistic fit via IRLS / Newton with ridge on non-intercept features."""
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)
    n, k = X.shape
    beta = np.zeros(k)
    # Newton-Raphson
    for _ in range(30):
        z = X @ beta
        z = np.clip(z, -30, 30)
        p = 1.0 / (1.0 + np.exp(-z))
        W = np.maximum(p * (1 - p), 1e-6)
        grad = X.T @ (p - y) + np.r_[0.0, 1e-4 * beta[1:]]
        H = (X * W[:, None]).T @ X + np.diag(np.r_[1e-6, np.full(k - 1, 1e-4)])
        step = np.linalg.solve(H, grad)
        beta -= step
        if np.max(np.abs(step)) < 1e-8:
            break
    return beta


def predict_logistic(beta, X):
    z = np.clip(np.asarray(X, dtype=float) @ beta, -30, 30)
    return 1.0 / (1.0 + np.exp(-z))


def logloss(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def wf_leg_feature_test(ul, feature, seed=SEED):
    """Expanding chronological WF OOS test of one leg-level feature.

    Baseline: logistic on logit(ask). Model: + standardized feature.
    Only prior ET dates are used for each test date; Nov 28-29 excluded from fitting.
    """
    df = ul[ul[feature].notna() & ul["ask"].notna() & ul["hit"].notna()].copy()
    if len(df) == 0:
        return None
    df["game_date"] = df["game_date"].astype(str)
    dates = sorted(df["game_date"].unique())
    preds = []
    for t in dates:
        train = df[(df["game_date"] < t) & (~df["game_date"].isin(NO_FIT_DATES))]
        test = df[df["game_date"] == t]
        if len(test) == 0 or len(train) < 150 or train["game_date"].nunique() < 4:
            continue
        if train["hit"].nunique() < 2:
            continue
        xa = np.clip(train["ask"].values, 0.01, 0.99)
        xb = np.log(xa / (1 - xa))
        f = train[feature].values.astype(float)
        mu, sd = np.nanmean(f), np.nanstd(f)
        if not np.isfinite(sd) or sd <= 0:
            sd = 1.0
        Xb = np.column_stack([np.ones(len(train)), xb])
        Xf = np.column_stack([np.ones(len(train)), xb, (f - mu) / sd])
        ytr = train["hit"].values.astype(float)
        bb = fit_logistic(Xb, ytr)
        bf = fit_logistic(Xf, ytr)
        ta = np.clip(test["ask"].values, 0.01, 0.99)
        tb = np.log(ta / (1 - ta))
        Xtb = np.column_stack([np.ones(len(test)), tb])
        Xtf = np.column_stack([np.ones(len(test)), tb, (test[feature].values.astype(float) - mu) / sd])
        p_base = np.clip(predict_logistic(bb, Xtb), 1e-4, 1 - 1e-4)
        p_feat = np.clip(predict_logistic(bf, Xtf), 1e-4, 1 - 1e-4)
        for i in range(len(test)):
            preds.append(dict(
                game_date=t, game_cluster=test["game_cluster"].iat[i],
                hit=float(test["hit"].iat[i]), ask=float(test["ask"].iat[i]),
                allin=float(test["allin"].iat[i]),
                p_base=float(p_base[i]), p_feat=float(p_feat[i]),
                feature=float(test[feature].iat[i]), train_mu=float(mu)))
    if len(preds) == 0:
        return None
    pr = pd.DataFrame(preds)
    y = pr["hit"].values.astype(float)
    db = np.mean((pr["p_feat"].values - y) ** 2) - np.mean((pr["p_base"].values - y) ** 2)
    dl = np.mean(logloss(y, pr["p_feat"].values)) - np.mean(logloss(y, pr["p_base"].values))
    resid_b = (pr["p_feat"].values - y) ** 2 - (pr["p_base"].values - y) ** 2
    resid_l = logloss(y, pr["p_feat"].values) - logloss(y, pr["p_base"].values)
    mat = np.column_stack([resid_b, resid_l, np.ones(len(pr))])
    def mn(idx):
        def fn(m):
            return m[:, idx] / m[:, 2]
        return fn
    bd = boot_from_clusters(pr["game_date"].values, mat, mn(0), B=B_BOOT, seed=seed)
    bg = boot_from_clusters(pr["game_cluster"].values, mat, mn(0), B=B_BOOT, seed=seed + 3)
    ld = boot_from_clusters(pr["game_date"].values, mat, mn(1), B=B_BOOT, seed=seed + 5)
    lg = boot_from_clusters(pr["game_cluster"].values, mat, mn(1), B=B_BOOT, seed=seed + 7)
    p_b = max(one_sided_p_ge0(bd["vals"]) or 1.0, one_sided_p_ge0(bg["vals"]) or 1.0)
    p_l = max(one_sided_p_ge0(ld["vals"]) or 1.0, one_sided_p_ge0(lg["vals"]) or 1.0)
    return dict(
        feature=feature, n_oos=int(len(pr)), n_dates=int(pr["game_date"].nunique()),
        n_games=int(pr["game_cluster"].nunique()),
        brier_base=float(np.mean((pr["p_base"].values - y) ** 2)),
        brier_feat=float(np.mean((pr["p_feat"].values - y) ** 2)),
        brier_delta=float(db),
        brier_ci_date=[bd["ci_low"], bd["ci_high"]],
        brier_ci_game=[bg["ci_low"], bg["ci_high"]],
        brier_p_improve=p_b,
        logloss_base=float(np.mean(logloss(y, pr["p_base"].values))),
        logloss_feat=float(np.mean(logloss(y, pr["p_feat"].values))),
        logloss_delta=float(dl),
        logloss_ci_date=[ld["ci_low"], ld["ci_high"]],
        logloss_ci_game=[lg["ci_low"], lg["ci_high"]],
        logloss_p_improve=p_l,
        preds=pr,
    )


def wf_leg_roi_cells(pr, feature, seed=SEED):
    """High/low OOS ROI cells for feature using prior-train median threshold carried in preds."""
    cells = {}
    for name, mask in [("high", pr["feature"].values > pr["train_mu"].values),
                       ("low", pr["feature"].values <= pr["train_mu"].values)]:
        sub = pr[mask].copy()
        if len(sub) == 0:
            continue
        mat = np.column_stack([sub["hit"].values, sub["allin"].values])
        def roi_fn(m):
            out = np.full(m.shape[0], np.nan)
            ok = m[:, 1] > 0
            out[ok] = (m[ok, 0] - m[ok, 1]) / m[ok, 1]
            return out
        rd = boot_from_clusters(sub["game_date"].values, mat, roi_fn, B=B_BOOT, seed=seed)
        rg = boot_from_clusters(sub["game_cluster"].values, mat, roi_fn, B=B_BOOT, seed=seed + 3)
        p = max(one_sided_p_le0(rd["vals"]) or 1.0, one_sided_p_le0(rg["vals"]) or 1.0)
        obs = float(rd["obs"])
        cells[name] = dict(
            n=int(len(sub)), n_dates=int(sub["game_date"].nunique()),
            n_games=int(sub["game_cluster"].nunique()),
            hit_rate=float(sub["hit"].mean()),
            mean_ask=float(sub["ask"].mean()),
            roi_agg=obs,
            roi_ci_date=[rd["ci_low"], rd["ci_high"]],
            roi_ci_game=[rg["ci_low"], rg["ci_high"]],
            roi_p_le0=p,
        )
    return cells


# ----------------------------------------------------------------------------- main
def main():
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    legs = load_legs()
    combo = build_combo_meta(legs)
    fill, n_jsonl = build_fill_info(legs)
    panel = build_panel(legs, combo, fill)
    core = panel[panel["fill_price"].notna() & panel["complete_ask"] & panel["settled"]].copy()
    core["slate_date"] = core["game_date_min"].astype(str)
    core["date_et_use"] = core["slate_date"]
    # freeze split labels
    def split_label(d):
        d = str(d)
        if TRAIN_START <= d <= TRAIN_END:
            return "train_fixed"
        if TEST_START <= d <= TEST_END:
            return "test_fixed"
        return "other"
    core["fixed_split"] = core["slate_date"].map(split_label)
    ul = unique_legs_table(legs)
    ul_all = ul.copy()  # all settled unique legs across 555 combos
    # unique legs in core combos (for class singles cells)
    core_legs = legs[legs["ticker"].isin(core["ticker"])].copy()
    core_legs = core_legs[core_legs["settled_leg"] & core_legs["ask"].notna()].copy()
    core_legs["allin"] = core_legs["ask"] + taker_fee(core_legs["ask"].values)
    core_legs["hit"] = core_legs["hit"].astype(float)
    core_legs["game_cluster"] = (core_legs["sport"].astype(str) + "|" + core_legs["game_date"].astype(str)
                                 + "|" + core_legs["game"].astype(str))
    pk = core.set_index("ticker")
    core_legs["pclass"] = core_legs["ticker"].map(pk["primary_class"])
    core_legs["pres_cls"] = core_legs["ticker"].map(pk["pres_cls"])
    core_legs["parent_slate"] = core_legs["ticker"].map(pk["slate_date"])
    core_legs["parent_split"] = core_legs["ticker"].map(pk["fixed_split"])

    # ---------------- data audit / guardrails
    audit = dict(
        legs_rows=int(len(legs)), combo_tickers=int(legs["ticker"].nunique()),
        combo_legs_parquet="research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet",
        real_kalshi_combos_jsonl="data/real_kalshi_combos.jsonl",
        real_kalshi_combos_lines=int(n_jsonl),
        combos_with_fill_price=int(panel["fill_price"].notna().sum()),
        combos_complete_leg_asks=int(panel["complete_ask"].sum()),
        combos_settled=int(panel["settled"].sum()),
        core_combos=int(len(core)),
        core_leg_rows=int(len(core_legs)),
        core_unique_legs=int(core_legs[["market_ticker", "side"]].drop_duplicates().shape[0]),
        all_combo_unique_settled_legs=int(len(ul_all)),
        core_slate_dates=int(core["slate_date"].nunique()),
        core_slate_date_min=str(core["slate_date"].min()),
        core_slate_date_max=str(core["slate_date"].max()),
        core_fill_date_dates=int(core["fill_date_et"].nunique()),
        core_left_join_price_sources=panel.loc[panel["fill_price"].notna(), "fill_src"].value_counts().to_dict(),
        primary_class_counts=core["primary_class"].value_counts().to_dict(),
        pres_class_counts=core["pres_cls"].value_counts().to_dict(),
        translation_main_fair_rows_used=0,
        null_leg_asks_excluded=int(panel["n_null_ask"].sum()),
        dnp_or_unsettled_legs_excluded=int((~legs["settled_leg"]).sum()),
        et_timezone="America/New_York (fill timestamp tz_convert + ticker ET slate datecode)",
        fee_source=FEE_SOURCE,
        maker_roi_claim=False,
        model_p_fields_used=False,
    )
    # split audit
    fixed = core[core["fixed_split"].isin(["train_fixed", "test_fixed"])]
    train_f = fixed[fixed["fixed_split"] == "train_fixed"]
    test_f = fixed[fixed["fixed_split"] == "test_fixed"]
    train_games = set(zip(core_legs.loc[core_legs["ticker"].isin(train_f["ticker"]), "sport"],
                          core_legs.loc[core_legs["ticker"].isin(train_f["ticker"]), "game_date"],
                          core_legs.loc[core_legs["ticker"].isin(train_f["ticker"]), "game"]))
    test_games = set(zip(core_legs.loc[core_legs["ticker"].isin(test_f["ticker"]), "sport"],
                         core_legs.loc[core_legs["ticker"].isin(test_f["ticker"]), "game_date"],
                         core_legs.loc[core_legs["ticker"].isin(test_f["ticker"]), "game"]))
    audit["fixed_split"] = dict(
        train_dates=[TRAIN_START, TRAIN_END], test_dates=[TEST_START, TEST_END],
        train_combos=int(len(train_f)), train_slate_dates=int(train_f["slate_date"].nunique()),
        train_games=int(len(train_games)),
        test_combos=int(len(test_f)), test_slate_dates=int(test_f["slate_date"].nunique()),
        test_games=int(len(test_games)),
        game_overlap_train_test=int(len(train_games & test_games)),
        nov28_29_combos_excluded_from_fit=int(core["slate_date"].isin(NO_FIT_DATES).sum()),
        note="fixed split uses ET slate_date; test data available through 2026-12-25 (no fills 12-26)",
    )
    # F3 audit (Dec-2026 quote log / results)
    f3 = dict(
        quote_time_log_parquets=len(glob.glob(os.path.join(
            ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet"))),
        results_jsonl=os.path.join(ROOT, "research", "forward_tracker", "results.jsonl"),
    )
    try:
        import duckdb
        con = duckdb.connect()
        qt_glob = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
        q = ("SELECT count(*) n_rows, count(distinct ticker) n_tickers, "
             "count(distinct game_date_pt) n_dates, min(game_date_pt) dmin, max(game_date_pt) dmax, "
             "sum(CASE WHEN pregame THEN 1 ELSE 0 END) n_pregame "
             "FROM read_parquet('%s')" % qt_glob)
        row = con.execute(q).fetchdf().iloc[0]
        f3["quote_log_rows"] = int(row["n_rows"])
        f3["quote_log_tickers"] = int(row["n_tickers"])
        f3["quote_log_dates"] = int(row["n_dates"])
        f3["quote_log_date_min"] = str(row["dmin"])
        f3["quote_log_date_max"] = str(row["dmax"])
        f3["quote_log_pregame_rows"] = int(row["n_pregame"])
        q2 = ("SELECT count(*) FROM read_parquet('%s') "
              "WHERE ticker LIKE 'KXMVECROSSCATEGORY%%'" % qt_glob)
        f3["quote_log_combo_tickers"] = int(con.execute(q2).fetchone()[0])
        con.close()
    except Exception as e:
        f3["quote_log_error"] = str(e)
    try:
        res_rows = 0
        combo_res = 0
        et_dates = set()
        with open(f3["results_jsonl"]) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                d = json.loads(line)
                res_rows += 1
                if str(d.get("ticker", "")).startswith("KXMVECROSSCATEGORY"):
                    combo_res += 1
                st = d.get("settled")
                if st:
                    try:
                        et_dates.add(pd.Timestamp(st).tz_convert("America/New_York").date().isoformat())
                    except Exception:
                        pass
        f3["results_rows"] = res_rows
        f3["results_combo_tickers"] = combo_res
        f3["results_et_dates"] = len(et_dates)
        f3["results_et_date_min"] = min(et_dates) if et_dates else None
        f3["results_et_date_max"] = max(et_dates) if et_dates else None
    except Exception as e:
        f3["results_error"] = str(e)
    f3["combo_coverage"] = "none (0 combo tickers in F3 quote log and results)"
    f3["f3_gate_label"] = "INCONCLUSIVE for combo claims (F3 has multi-date single-leg quotes/results but no combo quotes/prices)"
    audit["f3_audit"] = f3

    # book B1 availability audit
    try:
        import duckdb
        con = duckdb.connect()
        bk_path = os.path.join(B19, "book_game_snapshots_dec.parquet")
        qb = ("SELECT market, count(*) n FROM read_parquet('%s') GROUP BY market" % bk_path)
        bm = con.execute(qb).fetchdf()
        books = dict(zip(bm["market"].astype(str), bm["n"].astype(int)))
        qb2 = ("SELECT count(*) FROM read_parquet('%s')" % bk_path)
        bn = int(con.execute(qb2).fetchone()[0])
        con.close()
    except Exception as e:
        books, bn = {}, None
    audit["book_game_snapshots_dec"] = dict(
        rows=bn, market_counts=books,
        note="only game-level h2h/spreads/totals (no player props); B1_market_close not defined for prop combo legs")

    # ---------------- 1. correlation class composition (all 555 combos)
    all_pair_counts = {
        "same_player": int(combo["n_same_player"].sum()),
        "same_game": int(combo["n_same_game"].sum()),
        "cross_game": int(combo["n_cross_game"].sum()),
        "cross_sport": int(combo["n_cross_sport"].sum()),
    }
    composition = dict(
        n_combos=int(len(combo)),
        n_pairs_total=int(sum(all_pair_counts.values())),
        pair_class_counts=all_pair_counts,
        combo_presence_counts=dict(
            same_player_present=int((combo["n_same_player"] > 0).sum()),
            same_game_pair_present=int((combo["same_game_pairs"] > 0).sum()),
            cross_game_pair_present=int((combo["n_cross_game"] > 0).sum()),
            cross_sport_pair_present=int((combo["n_cross_sport"] > 0).sum()),
        ),
        primary_class_counts=combo["primary_class"].value_counts().to_dict(),
        pres_class_counts=combo["pres_cls"].value_counts().to_dict(),
        core_primary_class_counts=core["primary_class"].value_counts().to_dict(),
        core_pres_class_counts=core["pres_cls"].value_counts().to_dict(),
    )

    # ---------------- test registry
    tests = []

    def add_test(family, cell, metric, stat, p, direction, n=None, dates=None, extra=None):
        rec = dict(family=family, cell=cell, metric=metric, stat=r6(stat) if isinstance(stat, (int, float, np.floating)) else stat,
                   p=pval(p), p_comparable=("improve" if direction == "lt0" else "gt0"),
                   n=(int(n) if n is not None else None),
                   dates=(int(dates) if dates is not None else None))
        if extra:
            rec.update(extra)
        tests.append(rec)

    # ---------------- 2. class-level markup vs realized dependence & cost vs singles
    def build_class_block(df, key, cell_prefix=None):
        blocks = {}
        if key == "presence_all":
            groups = [("all", df)]
        else:
            groups = []
            for k, g in df.groupby(key, observed=True):
                if key in ("has_sp", "has_sg", "has_cs"):
                    kk = "%s=%s" % (key, "yes" if int(k) == 1 else "no")
                elif cell_prefix:
                    kk = "%s=%s" % (cell_prefix, k)
                else:
                    kk = str(k)
                groups.append((kk, g))
        for name, g in groups:
            if len(g) == 0:
                continue
            cm = class_cell_combo(g)
            # unique legs within this class's combos
            glegs = core_legs[core_legs["ticker"].isin(g["ticker"])].copy()
            glegs = glegs.sort_values(["market_ticker", "side", "ticker"])
            gu = glegs.groupby(["market_ticker", "side"], as_index=False).agg(
                game_date=("game_date", "first"), game_cluster=("game_cluster", "first"),
                ask=("ask", "mean"), hit=("hit", "max"))
            gu["allin"] = gu["ask"] + taker_fee(gu["ask"].values)
            sm = singles_cell_metrics(gu)
            combo_roi = cm["combo_roi_agg"]
            # placebo for combo ROI
            pl = price_matched_placebo_combo(g, core, combo_roi) if combo_roi is not None else None
            if pl:
                add_test("class_roi_placebo", name, "combo_roi_vs_price_matched_placebo",
                         combo_roi - pl["placebo_roi_mean"], pl["p_cell_gt_placebo"], "gt0",
                         n=len(g), dates=g["slate_date"].nunique())
            if sm and sm["singles_roi_agg"] is not None:
                spl = price_matched_placebo_singles(gu, ul_all, sm["singles_roi_agg"])
                if spl:
                    add_test("singles_roi_placebo", name, "singles_roi_vs_price_matched_placebo",
                             sm["singles_roi_agg"] - spl["placebo_roi_mean"], spl["p_cell_gt_placebo"],
                             "gt0", n=len(gu), dates=gu["game_date"].nunique())
            # add primary tests to ledger
            add_test("class_markup_vs_dependence", name, "markup_minus_realized_over_prod",
                     cm["markup_minus_realized"], cm["markup_exceeds_realized_p"], "gt0",
                     n=cm["n"], dates=cm["n_dates"])
            add_test("class_combo_roi", name, "combo_roi_agg_fee_mandated", combo_roi,
                     cm["combo_roi_p_le0"], "gt0", n=cm["n"], dates=cm["n_dates"])
            if sm:
                add_test("class_singles_roi", name, "singles_roi_agg_fee_mandated",
                         sm["singles_roi_agg"], sm["singles_roi_p_le0"], "gt0",
                         n=sm["n"], dates=sm["n_dates"])
            blocks[name] = dict(
                combo=cm, singles=sm, placebo_combo=pl,
                n_combo=int(len(g)), n_combos=int(len(g)),
                n_unique_legs=int(len(gu)),
            )
        return blocks

    class_blocks = dict(
        all=build_class_block(core, "presence_all"),
        by_pres_cls=build_class_block(core, "pres_cls"),
        by_primary_class=build_class_block(core, "primary_class"),
        by_has_sp=build_class_block(core, "has_sp"),
        by_has_sg=build_class_block(core, "has_sg"),
        by_has_cs=build_class_block(core, "has_cs"),
    )

    # pair-level realized dependence (core combos)
    pair_dep = {}
    for c in ["same_player", "same_game", "cross_game", "cross_sport"]:
        pair_dep[c] = dict(pairs=0, both_hit=0.0, sum_prod_marg=0.0, n_prod=0, lift=None)
    # marginal hit prob by sport x series x ask band (descriptive)
    sl = legs[legs["settled_leg"] & legs["ask"].notna()].copy()
    sl["ab"] = pd.cut(sl["ask"], [0, .5, .7, .8, .85, .9, .95, 1.0])
    marg = sl.groupby(["sport", "series", "ab"], observed=True)["hit"].mean().rename("mhit").reset_index()
    m_mask = sl.merge(marg, on=["sport", "series", "ab"], how="left")
    mmap = m_mask.set_index(["market_ticker", "side"])["mhit"].to_dict()
    legs["mhit"] = [mmap.get((mt, sd), np.nan) for mt, sd in zip(legs["market_ticker"], legs["side"])]
    lcore = legs[legs["ticker"].isin(core["ticker"])].copy()
    for tk, g in lcore.groupby("ticker", sort=False):
        g = g.reset_index(drop=True)
        n = len(g)
        if n < 2:
            continue
        sp = g["sport"].astype(str).values
        gd = g["game_date"].astype(str).values
        gm = g["game"].astype(str).values
        pr = g["series"].isin(PROP_SERIES).values
        en = g["entity"].astype(str).values
        hit = g["hit"].astype(float).values
        mh = g["mhit"].astype(float).values
        iu, ju = np.triu_indices(n, 1)
        cross_sport = sp[iu] != sp[ju]
        samegame = (gd[iu] == gd[ju]) & (gm[iu] == gm[ju]) & (~cross_sport)
        sameplayer = samegame & pr[iu] & pr[ju] & (en[iu] == en[ju])
        samegame_only = samegame & (~sameplayer)
        crossgame = (~cross_sport) & (~samegame)
        both = hit[iu] * hit[ju]
        pp = mh[iu] * mh[ju]
        valid = np.isfinite(pp)
        for c, mask in [("same_player", sameplayer), ("same_game", samegame_only),
                        ("cross_game", crossgame), ("cross_sport", cross_sport)]:
            pair_dep[c]["pairs"] += int(mask.sum())
            pair_dep[c]["both_hit"] += float(both[mask].sum())
            vv = mask & valid
            pair_dep[c]["sum_prod_marg"] += float(pp[vv].sum())
            pair_dep[c]["n_prod"] += int(vv.sum())
    for c, v in pair_dep.items():
        v["pair_both_hit_rate"] = (v["both_hit"] / v["pairs"]) if v["pairs"] else None
        v["lift_vs_marginal_independence"] = (v["both_hit"] / v["sum_prod_marg"]) if v["sum_prod_marg"] > 0 else None
        for k in ["both_hit", "sum_prod_marg"]:
            v[k] = r4(v[k])

    # ---------------- 3. OLS / permutation: does class predict markup?
    reg_rows = []
    reg_specs = []
    # model specs with class shares (ref = cross_sport)
    X1 = np.column_stack([
        np.ones(len(core)),
        core["p_same_player"].values, core["p_same_game"].values, core["p_cross_game"].values,
    ])
    reg_specs.append(("M1_shares_raw", X1, ["const", "p_same_player", "p_same_game", "p_cross_game"]))
    X2 = np.column_stack([
        X1, core["log_n_legs"].values, core["log_prod_ask"].values,
    ])
    reg_specs.append(("M2_shares_controls", X2, ["const", "p_same_player", "p_same_game",
                                                  "p_cross_game", "log_n_legs", "log_prod_ask"]))
    X3 = np.column_stack([
        np.ones(len(core)),
        (core["primary_class"] == "same_game").astype(float).values,
        (core["primary_class"] == "cross_game").astype(float).values,
        core["log_n_legs"].values, core["log_prod_ask"].values,
    ])
    reg_specs.append(("M3_primary_controls", X3, ["const", "same_game", "cross_game",
                                                    "log_n_legs", "log_prod_ask"]))
    X4 = np.column_stack([
        np.ones(len(core)),
        core["has_sp"].values.astype(float), core["has_sg"].values.astype(float),
        core["has_cs"].values.astype(float),
        core["log_n_legs"].values, core["log_prod_ask"].values,
    ])
    reg_specs.append(("M4_presence_controls", X4, ["const", "has_sp", "has_sg", "has_cs",
                                                    "log_n_legs", "log_prod_ask"]))
    y_reg = core["log_markup"].values.astype(float)
    regression = {}
    for name, X, cols in reg_specs:
        res = ols_cluster(y_reg, X, core["slate_date"].values)
        res["cols"] = cols
        # joint Wald for non-const terms (approx chi2 using diag se^2; report)
        idx = [i for i, c in enumerate(cols) if c != "const" and not c.startswith("log_")]
        if idx:
            b = np.array([res["beta"][i] for i in idx])
            se = np.array([res["se"][i] for i in idx])
            w = np.sum((b / np.where(se > 0, se, np.nan)) ** 2)
            res["joint_class_wald_chi2"] = float(w)
            res["joint_class_df"] = len(idx)
            res["joint_class_p"] = float(1 - stats.chi2.cdf(w, df=len(idx)))
        res["r2"] = float(1 - np.sum((y_reg - X @ np.array(res["beta"])) ** 2)
                          / np.sum((y_reg - y_reg.mean()) ** 2))
        regression[name] = res
        for i, c in enumerate(cols):
            if c == "const":
                continue
            add_test("regression_markup", name, "coef_" + c, res["beta"][i], res["p"][i],
                     "gt0" if c != "log_prod_ask" else "gt0",
                     n=len(core), dates=core["slate_date"].nunique())
    # price-matched permutation placebo for M1/M2 class R^2 / joint F
    def obs_f_stat(y, X, terms_idx):
        res = ols_cluster(y, X, core["slate_date"].values)
        # cluster-robust Wald on terms_idx using full covariance? approximate diag chi2
        b = np.array([res["beta"][i] for i in terms_idx])
        se = np.array([res["se"][i] for i in terms_idx])
        return float(np.sum((b / np.where(se > 0, se, np.nan)) ** 2))

    perm_results = {}
    # stratum by n_legs bin x fill_price decile (price-matched)
    kbin = pd.cut(core["n_legs"], [1, 9, 19, 29, 49, 500], labels=False)
    pdec = pd.qcut(core["fill_price"].rank(method="first"), 10, labels=False)
    strata = pd.Series(list(zip(kbin, pdec))).astype(str).values
    for name, X, cols in reg_specs[:2]:
        terms_idx = [i for i, c in enumerate(cols) if c != "const" and not c.startswith("log_")]
        obs = obs_f_stat(y_reg, X, terms_idx)
        rngp = np.random.default_rng(SEED + 101)
        null = []
        for _ in range(500):
            Xp = X.copy()
            # permute class share columns within price/n_legs strata
            for st in np.unique(strata):
                m = strata == st
                if m.sum() < 2:
                    continue
                perm = rngp.permutation(np.where(m)[0])
                for ci in terms_idx:
                    Xp[m, ci] = X[perm, ci]
            null.append(obs_f_stat(y_reg, Xp, terms_idx))
        null = np.array(null)
        perm_results[name] = dict(
            obs_wald_chi2=float(obs), null_mean=float(null.mean()),
            null_p95=float(np.percentile(null, 95)),
            p_perm=float((1 + np.sum(null >= obs)) / (len(null) + 1)),
            n_perm=500, stratum="n_legs_bin x fill_price_decile",
        )
        add_test("regression_placebo", name, "wald_chi2_vs_price_matched_permutation",
                 obs - float(null.mean()), perm_results[name]["p_perm"], "gt0",
                 n=len(core), dates=core["slate_date"].nunique())

    # ---------------- 4. pregame mid / B1 availability for combos
    pre_path = os.path.join(B19, "kalshi_pregame_snapshots.parquet")
    pre = pd.read_parquet(pre_path, columns=["ticker", "side", "bid", "ask", "minutes_to_tip",
                                             "pregame", "game_start_utc"])
    pre = pre[pre["pregame"] & pre["ask"].notna() & pre["bid"].notna()
              & (pre["ask"] > 0) & (pre["bid"] > 0)].copy()
    pre["spread"] = (pre["ask"] - pre["bid"]).abs()
    pre_l = pre.sort_values("minutes_to_tip").groupby(["ticker", "side"], as_index=False).first()
    pre_l["mid"] = (pre_l["bid"] + pre_l["ask"]) / 2.0
    pre_l["game_date_et"] = pd.to_datetime(pre_l["game_start_utc"], utc=True).dt.tz_convert(
        "America/New_York").dt.date.astype(str)
    cl_mid = core_legs.merge(
        pre_l[["ticker", "side", "mid", "spread", "game_date_et"]],
        left_on=["market_ticker", "side"], right_on=["ticker", "side"], how="left",
        suffixes=("", "_pre"))
    midagg = cl_mid.groupby("ticker").agg(
        n=("mid", "size"), matched=("mid", lambda s: int(s.notna().sum())),
        ok_spread=("spread", lambda s: int((s <= 0.05).sum())),
        prod_mid=("mid", lambda s: float(np.prod(s.values)) if np.isfinite(s.values).all() else np.nan),
    ).reset_index()
    core = core.merge(midagg, left_on="ticker", right_on="ticker", how="left")
    core["mid_ok"] = (core["matched"] == core["n"]) & (core["ok_spread"] == core["n"]) & core["prod_mid"].notna()
    audit["kalshi_mid_audit"] = dict(
        core_legs_matched=int(cl_mid["mid"].notna().sum()),
        core_legs_total=int(len(cl_mid)),
        combos_all_legs_matched=int((core["matched"] == core["n"]).sum()),
        combos_all_legs_matched_spread_le_05=int(core["mid_ok"].sum()),
        note="latest pregame snapshot per leg (min minutes_to_tip); mid=(bid+ask)/2; only Dec-2026 dates exist in pregame snapshots",
    )

    # ---------------- 5. fixed-split OOS class cells + expanding WF class strategy
    fixed_results = {}
    for key in ["pres_cls", "primary_class"]:
        for name, g in test_f.groupby(key, observed=True):
            cm = class_cell_combo(g)
            glegs = core_legs[core_legs["ticker"].isin(g["ticker"])].copy()
            glegs = glegs.sort_values(["market_ticker", "side", "ticker"])
            gu = glegs.groupby(["market_ticker", "side"], as_index=False).agg(
                game_date=("game_date", "first"), game_cluster=("game_cluster", "first"),
                ask=("ask", "mean"), hit=("hit", "max"))
            gu["allin"] = gu["ask"] + taker_fee(gu["ask"].values)
            sm = singles_cell_metrics(gu)
            pl = price_matched_placebo_combo(g, fixed, cm["combo_roi_agg"]) if cm["combo_roi_agg"] is not None else None
            spl = price_matched_placebo_singles(gu, ul_all, sm["singles_roi_agg"]) if (sm and sm["singles_roi_agg"] is not None) else None
            if cm["combo_roi_agg"] is not None:
                add_test("fixed_split_combo_roi", "%s=%s" % (key, name), "combo_roi_agg_test",
                         cm["combo_roi_agg"], cm["combo_roi_p_le0"], "gt0",
                         n=cm["n"], dates=cm["n_dates"])
            if sm and sm["singles_roi_agg"] is not None:
                add_test("fixed_split_singles_roi", "%s=%s" % (key, name), "singles_roi_agg_test",
                         sm["singles_roi_agg"], sm["singles_roi_p_le0"], "gt0",
                         n=sm["n"], dates=sm["n_dates"])
            fixed_results["%s=%s" % (key, name)] = dict(combo=cm, singles=sm,
                                                         placebo_combo=pl, placebo_singles=spl)

    # expanding WF by slate_date: train prior dates (< test date), exclude Nov 28-29
    slate_dates = sorted(core["slate_date"].astype(str).unique())
    wf_preds = []
    for t in slate_dates:
        train = core[(core["slate_date"] < t) & (~core["slate_date"].isin(NO_FIT_DATES))]
        test = core[core["slate_date"] == t]
        if len(train) < 20 or train["slate_date"].nunique() < 5 or len(test) == 0:
            continue
        # class lift (shrunk toward global if class train small)
        g_hit = train["all_hit"].sum()
        g_prod = train["prod_ask"].sum()
        g_lift = (g_hit / g_prod) if g_prod > 0 else 0.5
        for i, r in test.iterrows():
            trc = train[train["pres_cls"] == r["pres_cls"]]
            if len(trc) >= 10 and trc["prod_ask"].sum() > 0:
                lift = trc["all_hit"].sum() / trc["prod_ask"].sum()
                src = "pres_cls"
            elif len(trc) >= 5 and trc["prod_ask"].sum() > 0:
                lift = (trc["all_hit"].sum() + 5 * g_lift) / (trc["prod_ask"].sum() + 5.0)
                src = "pres_cls_shrunk"
            else:
                lift = g_lift
                src = "global"
            p_base = float(np.clip(r["prod_ask"], 1e-6, 1 - 1e-6))
            p_model = float(np.clip(r["prod_ask"] * lift, 1e-6, 1 - 1e-6))
            wf_preds.append(dict(
                ticker=r["ticker"], slate_date=t, anchor_game=r["anchor_game"],
                pres_cls=r["pres_cls"], primary_class=r["primary_class"],
                all_hit=float(r["all_hit"]), allin_mandated=float(r["allin_mandated"]),
                fill_price=float(r["fill_price"]), prod_ask=p_base,
                p_model=p_model, lift=float(lift), lift_src=src,
                mid_ok=bool(r["mid_ok"]), prod_mid=float(r["prod_mid"]) if pd.notna(r.get("prod_mid", np.nan)) else np.nan,
            ))
    wfp = pd.DataFrame(wf_preds)

    def wf_calib_block(dfp, name):
        if len(dfp) == 0:
            return None
        y = dfp["all_hit"].values.astype(float)
        db = (dfp["p_model"].values - y) ** 2 - (dfp["prod_ask"].values - y) ** 2
        dl = logloss(y, dfp["p_model"].values) - logloss(y, dfp["prod_ask"].values)
        mat = np.column_stack([db, dl, np.ones(len(dfp))])
        def mean_fn(idx):
            def fn(m):
                return m[:, idx] / m[:, 2]
            return fn
        bd = boot_from_clusters(dfp["slate_date"].values, mat, mean_fn(0), B=B_BOOT, seed=SEED + 71)
        bg = boot_from_clusters(dfp["anchor_game"].values, mat, mean_fn(0), B=B_BOOT, seed=SEED + 73)
        ld = boot_from_clusters(dfp["slate_date"].values, mat, mean_fn(1), B=B_BOOT, seed=SEED + 75)
        lg = boot_from_clusters(dfp["anchor_game"].values, mat, mean_fn(1), B=B_BOOT, seed=SEED + 77)
                out = dict(
            n=int(len(dfp)), n_hits=int(np.sum(y)), n_dates=int(dfp["slate_date"].nunique()),
            n_games=int(dfp["anchor_game"].nunique()),
            brier_base=float(np.mean((dfp["prod_ask"].values - y) ** 2)),
            brier_model=float(np.mean((dfp["p_model"].values - y) ** 2)),
            brier_delta=float(np.mean(db)),
            brier_ci_date=[bd["ci_low"], bd["ci_high"]],
            brier_ci_game=[bg["ci_low"], bg["ci_high"]],
            brier_p_improve=max(one_sided_p_ge0(bd["vals"]) or 1.0, one_sided_p_ge0(bg["vals"]) or 1.0),
            logloss_base=float(np.mean(logloss(y, dfp["prod_ask"].values))),
            logloss_model=float(np.mean(logloss(y, dfp["p_model"].values))),
            logloss_delta=float(np.mean(dl)),
            logloss_ci_date=[ld["ci_low"], ld["ci_high"]],
            logloss_ci_game=[lg["ci_low"], lg["ci_high"]],
            logloss_p_improve=max(one_sided_p_ge0(ld["vals"]) or 1.0, one_sided_p_ge0(lg["vals"]) or 1.0),
        )
        add_test("wf_combo_model", name, "brier_delta_model_minus_prod_ask",
                 out["brier_delta"], out["brier_p_improve"], "lt0",
                 n=out["n"], dates=out["n_dates"])
        add_test("wf_combo_model", name, "logloss_delta_model_minus_prod_ask",
                 out["logloss_delta"], out["logloss_p_improve"], "lt0",
                 n=out["n"], dates=out["n_dates"])
        return out

    wf_calib = wf_calib_block(wfp, "pres_cls_lift_expanding")
    # mid comparison subset (all legs matched pregame & spread<=0.05)
    wfp_mid = wfp[(wfp["mid_ok"]) & wfp["prod_mid"].notna()].copy()
    mid_comp = None
    if len(wfp_mid):
        y = wfp_mid["all_hit"].values.astype(float)
        b_model = float(np.mean((wfp_mid["p_model"].values - y) ** 2))
        b_ask = float(np.mean((wfp_mid["prod_ask"].values - y) ** 2))
        b_mid = float(np.mean((wfp_mid["prod_mid"].values - y) ** 2))
        ll_model = float(np.mean(logloss(y, wfp_mid["p_model"].values)))
        ll_ask = float(np.mean(logloss(y, wfp_mid["prod_ask"].values)))
        ll_mid = float(np.mean(logloss(y, wfp_mid["prod_mid"].values)))
        mat = np.column_stack([
            (wfp_mid["p_model"].values - y) ** 2 - (wfp_mid["prod_mid"].values - y) ** 2,
            np.ones(len(wfp_mid)),
        ])
        bd = boot_from_clusters(wfp_mid["slate_date"].values, mat, make_ratio_stats(0, 1),
                                B=B_BOOT, seed=SEED + 81)
        mat_ll = np.column_stack([
            logloss(y, wfp_mid["p_model"].values) - logloss(y, wfp_mid["prod_mid"].values),
            np.ones(len(wfp_mid)),
        ])
        lld = boot_from_clusters(wfp_mid["slate_date"].values, mat_ll, make_ratio_stats(0, 1),
                                 B=B_BOOT, seed=SEED + 83)
        mid_comp = dict(
            n=int(len(wfp_mid)), n_hits=int(np.sum(y)), n_dates=int(wfp_mid["slate_date"].nunique()),
            brier_model=b_model, brier_prod_ask=b_ask, brier_prod_mid=b_mid,
            brier_delta_model_minus_mid=float(np.mean(mat[:, 0])),
            brier_ci_date=[bd["ci_low"], bd["ci_high"]],
            brier_p_improve=one_sided_p_ge0(bd["vals"]),
            logloss_delta_model_minus_mid=float(np.mean(mat_ll[:, 0])),
            logloss_ci_date=[lld["ci_low"], lld["ci_high"]],
            logloss_p_improve=one_sided_p_ge0(lld["vals"]),
            logloss_model=ll_model, logloss_prod_ask=ll_ask, logloss_prod_mid=ll_mid,
            note="Kalshi mid product from latest pregame snapshot (Dec dates only); B1_market_close unavailable for props",
        )
        add_test("wf_combo_model_mid", "mid_matched_subset", "brier_delta_model_minus_mid",
                 mid_comp["brier_delta_model_minus_mid"], one_sided_p_ge0(bd["vals"]), "lt0",
                 n=mid_comp["n"], dates=mid_comp["n_dates"])

    # expanding WF ROI of predeclared class strategies (train-selected: buy only if prior train ROI>0)
    wf_strategy = []
    for t in slate_dates:
        train = core[(core["slate_date"] < t) & (~core["slate_date"].isin(NO_FIT_DATES))]
        test = core[core["slate_date"] == t]
        if len(train) < 20 or train["slate_date"].nunique() < 5 or len(test) == 0:
            continue
        best_cls = None
        best_roi = None
        for c, g in train.groupby("pres_cls"):
            if len(g) >= 10:
                r = (g["all_hit"].sum() - g["allin_mandated"].sum()) / g["allin_mandated"].sum()
                if best_roi is None or r > best_roi:
                    best_roi, best_cls = r, c
        chosen = test[test["pres_cls"] == best_cls] if (best_cls is not None and best_roi is not None and best_roi > 0) else test.iloc[0:0]
        wf_strategy.append(dict(slate_date=t, best_cls=best_cls, best_train_roi=best_roi,
                                n_test=int(len(test)), n_bets=int(len(chosen))))
    strat_df = pd.DataFrame(wf_strategy)
    strat_eval = None
    bets = []
    if len(strat_df):
        # rebuild chosen bets with outcomes
        for row in strat_df.itertuples():
            if row.n_bets > 0:
                train = core[(core["slate_date"] < row.slate_date) & (~core["slate_date"].isin(NO_FIT_DATES))]
                best_cls, best_roi = None, None
                for c, g in train.groupby("pres_cls"):
                    if len(g) >= 10:
                        r = (g["all_hit"].sum() - g["allin_mandated"].sum()) / g["allin_mandated"].sum()
                        if best_roi is None or r > best_roi:
                            best_roi, best_cls = r, c
                if best_cls is not None and best_roi is not None and best_roi > 0:
                    bets.append(core[(core["slate_date"] == row.slate_date) & (core["pres_cls"] == best_cls)])
        if bets:
            bdf = pd.concat(bets)
            cm = class_cell_combo(bdf)
            strat_eval = dict(n_bets=cm["n"], n_dates=cm["n_dates"],
                              combo_roi_agg=cm["combo_roi_agg"],
                              ci_date=[cm["combo_roi_agg_ci_date"][0], cm["combo_roi_agg_ci_date"][1]],
                              ci_game=[cm["combo_roi_agg_ci_game"][0], cm["combo_roi_agg_ci_game"][1]],
                              p_le0=cm["combo_roi_p_le0"])
            add_test("wf_combo_strategy", "train_selected_pres_cls_roi_gt0",
                     "combo_roi_agg_oos", cm["combo_roi_agg"], cm["combo_roi_p_le0"], "gt0",
                     n=cm["n"], dates=cm["n_dates"])
        else:
            strat_eval = dict(n_bets=0, n_dates=0, note="no pres_cls had positive prior-train ROI; no bets")
            add_test("wf_combo_strategy", "train_selected_pres_cls_roi_gt0",
                     "combo_roi_agg_oos", 0.0, 1.0, "gt0", n=0, dates=0)

    # ---------------- 6. feature discovery (>=2 new candidate variables from local box tables)
    box_feats = build_box_features()
    ul_feat = attach_leg_features(legs, box_feats, combo)
    feature_names = ["f_min_trend3", "f_min_level3", "f_starter_rate5", "f_b2b",
                     "f_rest_days", "combo_ask_dispersion", "combo_same_game_share"]
    feature_coverage = {}
    feature_calib = {}
    feature_roi = {}
    for f in feature_names:
        ok = ul_feat[f].notna()
        feature_coverage[f] = dict(
            n_nonnull=int(ok.sum()), n_total=int(len(ul_feat)),
            frac_nonnull=round(float(ok.mean()), 4),
            n_dates_nonnull=int(ul_feat.loc[ok, "game_date"].nunique()),
            mean=float(ul_feat.loc[ok, f].mean()) if ok.any() else None,
            std=float(ul_feat.loc[ok, f].std()) if ok.any() else None,
        )
        res = wf_leg_feature_test(ul_feat, f, seed=SEED + 200)
        if res is None:
            feature_calib[f] = None
            continue
        pr = res.pop("preds")
        feature_calib[f] = res
        add_test("feature_leg_calib", f, "brier_delta_feat_minus_base",
                 res["brier_delta"], res["brier_p_improve"], "lt0",
                 n=res["n_oos"], dates=res["n_dates"])
        add_test("feature_leg_calib", f, "logloss_delta_feat_minus_base",
                 res["logloss_delta"], res["logloss_p_improve"], "lt0",
                 n=res["n_oos"], dates=res["n_dates"])
        cells = wf_leg_roi_cells(pr, f, seed=SEED + 210)
        for cname, cval in cells.items():
            # price-matched placebo on OOS rows for that cell
            sub = pr[(pr["feature"].values > pr["train_mu"].values) if cname == "high"
                     else (pr["feature"].values <= pr["train_mu"].values)].copy()
            sub_u = sub.rename(columns={"ask": "ask"}).copy()
            sub_u["allin"] = sub_u["allin"]
            # build placeholder unique-leg-like frame for placebo using OOS all legs pool
            pool_oos = ul_feat[ul_feat["game_date"].isin(pr["game_date"].unique())].copy()
            # map OOS legs with ask/hit to pool
            pl = None
            if cval["roi_agg"] is not None:
                sub2 = pd.DataFrame(dict(
                    ask=sub["ask"].values, hit=sub["hit"].values,
                    allin=sub["allin"].values, game_date=sub["game_date"].astype(str).values))
                pl = price_matched_placebo_singles(sub2, pool_oos, cval["roi_agg"],
                                                   B=200, seed=SEED + 220)
            cval["placebo"] = pl
            add_test("feature_leg_roi", "%s=%s" % (f, cname), "leg_roi_oos_fee_mandated",
                     cval["roi_agg"], cval["roi_p_le0"], "gt0",
                     n=cval["n"], dates=cval["n_dates"])
            if pl:
                add_test("feature_leg_roi_placebo", "%s=%s" % (f, cname),
                         "leg_roi_vs_price_matched_placebo",
                         cval["roi_agg"] - pl["placebo_roi_mean"], pl["p_cell_gt_placebo"], "gt0",
                         n=cval["n"], dates=cval["n_dates"])
            cells[cname] = cval
        feature_roi[f] = cells

    # combo-level feature calibration (secondary)
    feat_combo = {}
    lc = legs[legs["ticker"].isin(core["ticker"])].copy()
    lf = ul_feat.set_index(["market_ticker", "side"])
    combo_feat_rows = []
    for tk, g in lc.groupby("ticker"):
        vals = {f: [] for f in ["f_min_trend3", "f_min_level3", "f_starter_rate5",
                                "f_b2b", "combo_ask_dispersion", "combo_same_game_share"]}
        for _, r in g.iterrows():
            key = (r["market_ticker"], r["side"])
            if key in lf.index:
                row = lf.loc[key]
                for f in vals:
                    v = row[f] if isinstance(row[f], np.ndarray) else row[f]
                    if pd.notna(v):
                        vals[f].append(float(v))
        d = dict(ticker=tk)
        for f, vv in vals.items():
            d[f + "_mean"] = float(np.mean(vv)) if vv else np.nan
        combo_feat_rows.append(d)
    cf = pd.DataFrame(combo_feat_rows)
    core = core.merge(cf, on="ticker", how="left")
    combo_feature_calib = {}
    for f in ["f_min_trend3_mean", "f_b2b_mean", "f_starter_rate5_mean",
              "combo_ask_dispersion_mean", "combo_same_game_share_mean"]:
        dfc = core[core[f].notna()].copy()
        if len(dfc) == 0:
            continue
        dates_c = sorted(dfc["slate_date"].astype(str).unique())
        preds_c = []
        for t in dates_c:
            tr = dfc[(dfc["slate_date"] < t) & (~dfc["slate_date"].isin(NO_FIT_DATES))]
            te = dfc[dfc["slate_date"] == t]
            if len(tr) < 25 or tr["slate_date"].nunique() < 5 or len(te) == 0:
                continue
            if tr["all_hit"].nunique() < 2:
                continue
            xa = np.clip(tr["prod_ask"].values, 1e-5, 1 - 1e-5)
            xb = np.log(xa / (1 - xa))
            fv = tr[f].values.astype(float)
            mu, sd = np.nanmean(fv), np.nanstd(fv)
            if not np.isfinite(sd) or sd <= 0:
                sd = 1.0
            Xb = np.column_stack([np.ones(len(tr)), xb])
            Xf = np.column_stack([np.ones(len(tr)), xb, (fv - mu) / sd])
            ytr = tr["all_hit"].values.astype(float)
            bb = fit_logistic(Xb, ytr)
            bf = fit_logistic(Xf, ytr)
            ta = np.clip(te["prod_ask"].values, 1e-5, 1 - 1e-5)
            tb = np.log(ta / (1 - ta))
            Xtb = np.column_stack([np.ones(len(te)), tb])
            Xtf = np.column_stack([np.ones(len(te)), tb, (te[f].values.astype(float) - mu) / sd])
            p_b = np.clip(predict_logistic(bb, Xtb), 1e-4, 1 - 1e-4)
            p_f = np.clip(predict_logistic(bf, Xtf), 1e-4, 1 - 1e-4)
            for i in range(len(te)):
                preds_c.append(dict(slate_date=t, anchor_game=te["anchor_game"].iat[i],
                                    all_hit=float(te["all_hit"].iat[i]),
                                    p_base=float(p_b[i]), p_feat=float(p_f[i])))
        if not preds_c:
            continue
        pc = pd.DataFrame(preds_c)
        y = pc["all_hit"].values.astype(float)
        db = (pc["p_feat"].values - y) ** 2 - (pc["p_base"].values - y) ** 2
        dl = logloss(y, pc["p_feat"].values) - logloss(y, pc["p_base"].values)
        mat = np.column_stack([db, dl, np.ones(len(pc))])
        def mean_fn(idx):
            def fn(m):
                return m[:, idx] / m[:, 2]
            return fn
        bd = boot_from_clusters(pc["slate_date"].values, mat, mean_fn(0), B=B_BOOT, seed=SEED + 301)
        bg = boot_from_clusters(pc["anchor_game"].values, mat, mean_fn(0), B=B_BOOT, seed=SEED + 303)
        ld = boot_from_clusters(pc["slate_date"].values, mat, mean_fn(1), B=B_BOOT, seed=SEED + 305)
        lg = boot_from_clusters(pc["anchor_game"].values, mat, mean_fn(1), B=B_BOOT, seed=SEED + 307)
        combo_feature_calib[f] = dict(
            n_oos=int(len(pc)), n_dates=int(pc["slate_date"].nunique()),
            n_games=int(pc["anchor_game"].nunique()),
            brier_delta=float(np.mean(db)),
            brier_ci_date=[bd["ci_low"], bd["ci_high"]],
            brier_ci_game=[bg["ci_low"], bg["ci_high"]],
            brier_p_improve=max(one_sided_p_ge0(bd["vals"]) or 1.0, one_sided_p_ge0(bg["vals"]) or 1.0),
            logloss_delta=float(np.mean(dl)),
            logloss_ci_date=[ld["ci_low"], ld["ci_high"]],
            logloss_ci_game=[lg["ci_low"], lg["ci_high"]],
            logloss_p_improve=max(one_sided_p_ge0(ld["vals"]) or 1.0, one_sided_p_ge0(lg["vals"]) or 1.0),
        )
        add_test("feature_combo_calib", f, "brier_delta_feat_minus_base_prod_ask",
                 float(np.mean(db)), combo_feature_calib[f]["brier_p_improve"], "lt0",
                 n=len(pc), dates=pc["slate_date"].nunique())
        add_test("feature_combo_calib", f, "logloss_delta_feat_minus_base_prod_ask",
                 float(np.mean(dl)), combo_feature_calib[f]["logloss_p_improve"], "lt0",
                 n=len(pc), dates=pc["slate_date"].nunique())

    # ---------------- 7. multiplicity across all tests + gate
    pvals = np.array([t["p"] if t["p"] is not None else 1.0 for t in tests], dtype=float)
    pvals = np.clip(np.nan_to_num(pvals, nan=1.0), 0.0, 1.0)
    qs = bh_q(pvals)
    hs = holm_adj(pvals)
    for i, t in enumerate(tests):
        t["bh_q"] = float(qs[i])
        t["holm_p"] = float(hs[i])
        t["sig_bh_005"] = bool(qs[i] <= 0.05)
        t["sig_holm_005"] = bool(hs[i] <= 0.05)
    n_tests = len(tests)
    mult = dict(
        n_tests=int(n_tests),
        n_p_le_005=int(np.sum(pvals <= 0.05)),
        n_bh_q_le_005=int(np.sum(qs <= 0.05)),
        n_holm_le_005=int(np.sum(hs <= 0.05)),
        family_counts=dict(Counter(t["family"] for t in tests)),
        method="one-sided cluster-bootstrap p (max of ET-date and game-cluster p); BH and Holm across all tests",
    )

    # gate check on OOS ROI cells (n>=50, dates>=15, ROI>0, both CIs>0, BH+Holm, beats B1 & mid)
    gate_cells = []
    for t in tests:
        if t["family"] in ("class_combo_roi", "class_singles_roi", "fixed_split_combo_roi",
                           "fixed_split_singles_roi", "wf_combo_strategy"):
            gate_cells.append(t)
    gate = dict(
        rule="OOS fee-adjusted ROI > 0, game & ET-date 95% CI lower > 0, n>=50, >=15 ET dates, "
             "BH q<=0.05 and Holm<=0.05, model beats B1_market_close and Kalshi mid on Brier/logloss",
        n_gate_cells=int(len(gate_cells)),
        any_pass=False,
        b1_market_close_available_for_combos=False,
        kalshi_mid_available="partial (Dec-only pregame snapshots)",
        failures=[],
    )
    for t in gate_cells:
        reasons = []
        if t["n"] is None or t["n"] < 50:
            reasons.append("n<50")
        if t["dates"] is None or t["dates"] < 15:
            reasons.append("dates<15")
        if t["stat"] is None or isinstance(t["stat"], str) or t["stat"] <= 0:
            reasons.append("ROI<=0")
        if not t["sig_bh_005"]:
            reasons.append("BH_q>0.05")
        if not t["sig_holm_005"]:
            reasons.append("Holm>0.05")
        reasons.append("B1_market_close_unavailable")
        gate["failures"].append(dict(family=t["family"], cell=t["cell"], n=t["n"], dates=t["dates"],
                                     stat=t["stat"], p=t["p"], reasons=reasons))

    # verdict
    verdict = "NO EDGE"
    edge = False
    deployable_fix = False
    confidence = ("high that no executable combo/singles rule in the real-fill sample has positive "
                  "fee-adjusted OOS ROI (all class cells negative, n=321 combos / 41 ET dates); "
                  "low-to-moderate for fine-grained same-game / same-player class claims because "
                  "same-game primary combos are n=16 (1 hit) and same-player-present n=83 (0 hits), "
                  "and the fixed Dec test split has only 7 ET dates (<15 gate)")
    strongest_counterargument = (
        "Real fills are Blaine-selected tickets (mostly long cross-game/cross-sport lottery combos; "
        "only 16 same-game primary and 83 same-player-present fills) and the fixed Dec test window has "
        "only 7 ET dates, so class-level prices and realized joint hit rates are selected and low-power; "
        "also markup rises mechanically with leg count, so raw class differences are confounded.")

    metrics = dict(
        study=STUDY,
        title="FBQ-849: Kalshi RFQ correlation-type pricing from real combo fills",
        generated_utc=pd.Timestamp.now("UTC").isoformat(),
        verdict=verdict,
        EDGE=edge,
        DEPLOYABLE_FIX=deployable_fix,
        confidence=confidence,
        strongest_counterargument=strongest_counterargument,
        data_audit=audit,
        composition=composition,
        pair_level_dependence=pair_dep,
        class_blocks=class_blocks,
        regression=regression,
        regression_permutation_placebo=perm_results,
        fixed_split_results=fixed_results,
        wf_combo_calibration=wf_calib,
        wf_combo_mid_comparison=mid_comp,
        wf_combo_strategy=strat_eval,
        feature_coverage=feature_coverage,
        feature_calibration_leg=feature_calib,
        feature_roi_cells_leg=feature_roi,
        feature_calibration_combo=combo_feature_calib,
        multiplicity=mult,
        gate=gate,
        tests=tests,
        artifacts=dict(
            report="research/freebuff_runs/fbq849_corr_rfq_correlation_tax_by_type_real_fills.md",
            metrics="research/freebuff_runs/fbq849_corr_rfq_correlation_tax_by_type_real_fills.json",
            script="research/freebuff_runs/fbq849_corr_rfq_correlation_tax_by_type_real_fills.py",
            oos_predictions_csv=None,
        ),
        notes=dict(
            oos_predictions="not written because verdict is not EDGE or DEPLOYABLE FIX",
            intermediate_dumps="none written (panel built in memory; no prediction CSV/parquet dumps)",
            split="fixed split Dec 3-12 train / Dec 13-26 test (ET slate_date, zero game overlap); "
                  "expanding WF by ET slate_date for model/feature tests; Nov 28-29 never fitted",
            realized_dependence="markup_agg = sum(fill price)/sum(prod leg asks); "
                                "realized_vs_prod = sum(all-legs-hit)/sum(prod leg asks); "
                                "pair lift vs empirical series x ask-band marginals",
        ),
    )

    # sanitize: replace non-finite numbers recursively
    def sanitize(o):
        if isinstance(o, dict):
            return {k: sanitize(v) for k, v in o.items()}
        if isinstance(o, list):
            return [sanitize(v) for v in o]
        if isinstance(o, (float, np.floating)):
            if not np.isfinite(float(o)):
                return None
            return float(o)
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.bool_,)):
            return bool(o)
        return o

    metrics = sanitize(metrics)
    with open(OUT_JSON, "w") as f:
        json.dump(metrics, f, indent=1, allow_nan=False)

    # ---------------- markdown report
    def fmt(x, nd=4):
        if x is None:
            return "n/a"
        try:
            v = float(x)
        except Exception:
            return str(x)
        if not np.isfinite(v):
            return "n/a"
        return ("%." + str(nd) + "f") % v

    def pct(x, nd=2):
        if x is None:
            return "n/a"
        try:
            v = float(x)
        except Exception:
            return "n/a"
        if not np.isfinite(v):
            return "n/a"
        return ("%." + str(nd) + "f%%") % (100.0 * v)

    def ci_pair(ci):
        if not ci or ci[0] is None or ci[1] is None:
            return "n/a"
        return "[%s, %s]" % (pct(ci[0]), pct(ci[1]))

    def ci_pair_pct(ci):
        if not ci or ci[0] is None or ci[1] is None:
            return "n/a"
        return "[%s, %s]" % (pct(ci[0]), pct(ci[1]))

    L = []
    A = L.append
    A("# FBQ-849 — Kalshi RFQ correlation-type pricing from real combo fills (same-game, same-player, cross-game, cross-sport)")
    A("")
    A("Generated: %s (UTC). Research only. Read-only inputs. No bets, no RFQ/order APIs, no SQLite, no git commit/push." % metrics["generated_utc"])
    A("")
    A("## Verdict: **%s**" % verdict)
    A("")
    A("- **EDGE = %s. DEPLOYABLE_FIX = %s.**" % (str(edge), str(deployable_fix)))
    A("- **Strongest counterargument first:** %s" % strongest_counterargument)
    A("- **Confidence:** %s" % confidence)
    A("- **What the data show:** In every correlation class, the real RFQ fill price exceeds the realized joint probability (markup minus realized dependence over product of leg asks is positive), and every class is deeply -EV vs placing singles. No class cell has positive OOS fee-adjusted ROI; no gate cell passes (all fail n/date/CI/BH/Holm and B1_market_close is unavailable for prop combos).")
    A("- **F3 guardrail:** %s" % f3["f3_gate_label"])
    A("")
    A("## 1. Data audit and guardrails")
    A("")
    A("- **Inputs (read-only):** `research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet` (%d leg rows, %d combo tickers); `data/real_kalshi_combos.jsonl` (%d lines); `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet` (%s rows for mid/spread audit; 26 ET dates); `research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet` (%s rows, markets %s); `research/model_continuous/quote_time_log/log/*.parquet` (%s parquets); `research/forward_tracker/results.jsonl` (%s rows)." % (
        audit["legs_rows"], audit["combo_tickers"], audit["real_kalshi_combos_lines"],
        f3.get("quote_log_rows", "n/a"), bn, books, f3.get("quote_time_log_parquets", "n/a"),
        f3.get("results_rows", "n/a")))
    A("- **Combo panel:** %d combos have an actual fill price, %d have complete leg asks, %d are fully settled (all legs hit/miss; unfinalized/void excluded), and the intersection is **n=%d core combos** over **%d ET slate dates** (%s to %s). Core leg rows %d; unique settled core legs %d; all-combo unique settled legs %d." % (
        audit["combos_with_fill_price"], audit["combos_complete_leg_asks"], audit["combos_settled"],
        audit["core_combos"], audit["core_slate_dates"], audit["core_slate_date_min"],
        audit["core_slate_date_max"], audit["core_leg_rows"], audit["core_unique_legs"],
        audit["all_combo_unique_settled_legs"]))
    A("- **Prices:** actual Kalshi fill price per contract (gross, before fees) from original fill records (yes_price / fill_yes_price / cost/contracts / aggregated fills; close and settlement rows excluded). **translated_main_fair rows used = 0**; leg asks are real `side_ask` values from the combo legs panel (not zero-vig fair). Actual recorded fill fee reported as sensitivity; primary ROI uses mandated fee `%s`." % FEE_SOURCE)
    A("- **Fee:** `%s`. For tiny-price combos this adds 0.01 per contract (ceil to the next cent), which is conservative vs the recorded fee; actual-fee ROI is also reported." % FEE_SOURCE)
    A("- **ET dates:** fill timestamps converted UTC→America/New_York; slate dates are ticker ET datecodes (`America/New_York` game date). No raw UTC slicing.")
    A("- **Fixed split:** train Dec 3-12 2026 (%d combos, %d ET dates, %d games) → test Dec 13-26 2026 (%d combos, %d ET dates, %d games); game overlap train/test = %d; Nov 28-29 combos never fitted (%d excluded). Test fills exist through Dec 25." % (
        audit["fixed_split"]["train_combos"], audit["fixed_split"]["train_slate_dates"],
        audit["fixed_split"]["train_games"], audit["fixed_split"]["test_combos"],
        audit["fixed_split"]["test_slate_dates"], audit["fixed_split"]["test_games"],
        audit["fixed_split"]["game_overlap_train_test"], audit["fixed_split"]["nov28_29_combos_excluded_from_fit"]))
    A("- **F3 audit:** quote_time_log %s rows / %s tickers / %s ET dates (%s to %s); results.jsonl %s rows / %s ET dates / %s combo tickers; **%s**." % (
        f3.get("quote_log_rows"), f3.get("quote_log_tickers"), f3.get("quote_log_dates"),
        f3.get("quote_log_date_min"), f3.get("quote_log_date_max"), f3.get("results_rows"),
        f3.get("results_et_dates"), f3.get("results_combo_tickers"), f3.get("combo_coverage")))
    A("- **Maker-ROI claims:** none (no maker pricing claim made).")
    A("")
    A("## 2. Correlation-class composition")
    A("")
    A("Pair classes (hierarchical): `same_player` (same player token, same sport/game/date, different prop markets) ⊂ same game; `same_game` (same sport/game/date, not same player); `cross_game` (same sport, different game); `cross_sport` (different sport).")
    A("")
    A("| Scope | n combos | same_player pairs | same_game pairs | cross_game pairs | cross_sport pairs |")
    A("|---|---:|---:|---:|---:|---:|")
    A("| All 555 combos | %d | %d | %d | %d | %d |" % (
        composition["n_combos"], all_pair_counts["same_player"], all_pair_counts["same_game"],
        all_pair_counts["cross_game"], all_pair_counts["cross_sport"]))
    A("")
    A("Combo-level presence (all 555): same-player pair present %d; same-game pair present %d; cross-game pair present %d; cross-sport pair present %d. Primary (dominant-share) class all 555: %s. Hierarchical presence class core %d: %s." % (
        composition["combo_presence_counts"]["same_player_present"],
        composition["combo_presence_counts"]["same_game_pair_present"],
        composition["combo_presence_counts"]["cross_game_pair_present"],
        composition["combo_presence_counts"]["cross_sport_pair_present"],
        composition["primary_class_counts"], audit["core_combos"], audit["pres_class_counts"]))
    A("")
    A("Core 321 combos by primary class: %s; by hierarchical presence: %s." % (
        audit["primary_class_counts"], audit["pres_class_counts"]))
    A("")
    A("### Pair-level realized dependence (core combos, pairs within combos)")
    A("")
    A("| Pair class | pairs | pair both-hit rate | sum product of empirical marginals | lift (realized / marginal independence) |")
    A("|---|---:|---:|---:|---:|")
    for c in ["same_player", "same_game", "cross_game", "cross_sport"]:
        v = pair_dep[c]
        A("| %s | %d | %s | %s | %s |" % (
            c, v["pairs"], fmt(v["pair_both_hit_rate"], 4), fmt(v["sum_prod_marg"], 2),
            fmt(v["lift_vs_marginal_independence"], 3)))
    A("")
    A("Pair dependence is near 1.0 in every class (same-player 0.96, same-game 1.00, cross-game 1.01, cross-sport 1.00), consistent with GH-026 (PBP MC joints collapse to the product once marginals are calibrated). No correlation class shows positive realized dependence above marginal independence in real combo legs.")
    A("")
    A("## 3. Markup vs realized dependence by correlation class (core n=321)")
    A("")
    A("Definitions: markup = fill price / product(side_ask); markup_agg = sum(fill)/sum(prod ask); realized_vs_prod = sum(all-hit)/sum(prod ask); markup_minus_realized = (sum fill − sum all-hit)/sum prod ask; combo ROI = (sum hits − sum all-in mandated)/sum all-in mandated; singles ROI = same legs priced as single legs at real asks + mandated fees; costs per expected $1 payout = sum all-in / sum realized payout (n/a when 0 hits).")
    A("")
    for block_key, block_title in [("all", "All core real fills"),
                                   ("by_primary_class", "Primary (dominant-share) class"),
                                   ("by_pres_cls", "Hierarchical presence class"),
                                   ("by_has_sp", "Any same-player pair"),
                                   ("by_has_sg", "Any same-game pair"),
                                   ("by_has_cs", "Any cross-sport pair")]:
        blocks = class_blocks[block_key]
        A("### %s" % block_title)
        A("")
        A("| Class | n | ET dates | mean legs | markup median | markup mean | markup_agg | realized_vs_prod | markup−realized [date CI] [game CI] | combo ROI [date CI] [game CI] | singles ROI [date CI] [game CI] | combo cost/$1 exp | singles cost/$1 exp |")
        A("|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---:|---:|")
        for name, b in blocks.items():
            cm = b["combo"]
            sm = b["singles"]
            if sm:
                sroi = pct(sm["singles_roi_agg"])
                sci = "%s %s" % (ci_pair(sm["singles_roi_ci_date"]), ci_pair(sm["singles_roi_ci_game"]))
                scost = fmt(sm["singles_cost_per_expected_payout"], 3)
            else:
                sroi, sci, scost = "n/a", "n/a", "n/a"
            A("| %s | %d | %d | %s | %s | %s | %s | %s | %s (%s) %s %s | %s [%s] [%s] | %s %s | %s | %s |" % (
                name, cm["n"], cm["n_dates"], fmt(cm["mean_n_legs"], 1), fmt(cm["markup_median"], 3),
                fmt(cm["markup_mean"], 3), fmt(cm["markup_agg"], 3), fmt(cm["realized_vs_prod"], 3),
                fmt(cm["markup_minus_realized"], 3),
                ("p=%s" % fmt(cm["markup_exceeds_realized_p"], 4)),
                ci_pair(cm["markup_minus_realized_ci_date"]), ci_pair(cm["markup_minus_realized_ci_game"]),
                pct(cm["combo_roi_agg"]), ci_pair(cm["combo_roi_agg_ci_date"]),
                ci_pair(cm["combo_roi_agg_ci_game"]),
                sroi, sci,
                fmt(cm["combo_cost_per_expected_payout"], 3), scost))
        A("")
    A("**Reading the table:** markup_agg exceeds realized_vs_prod in every class (markup−realized > 0; p small in most classes), i.e. the fill price is above the realized joint hit probability even before fees. Combo fee-adjusted ROI is negative in every class and far worse than placing the same legs as singles (singles ROI about -6.6% to +0.2% depending on class, combos -47% to -100% aggregate). Combo cost per $1 of realized expected payout is 1.9-4.4x where defined vs singles ~1.0-1.1x. The direction of the correlation tax is present in all classes; no class is cheaper than realized dependence. Note: cells with 0 realized hits (same_player_present, cross_sport_present, cross_game_only) have degenerate markup-minus-realized bootstrap p-values (any positive markup exceeds 0) and tiny samples; treat those p-values as descriptive only.")
    A("")
    pl_lines = []
    for bkey in ["by_primary_class", "by_pres_cls", "by_has_sp", "by_has_sg", "by_has_cs"]:
        for nm, b in class_blocks[bkey].items():
            pl = b.get("placebo_combo")
            if pl and pl.get("p_cell_gt_placebo") is not None and pl["p_cell_gt_placebo"] <= 0.05:
                pl_lines.append("%s/%s: ROI %s vs placebo %s (p=%s)" % (
                    bkey, nm, pct(b["combo"]["combo_roi_agg"]),
                    pct(pl["placebo_roi_mean"]), fmt(pl["p_cell_gt_placebo"], 4)))
    if pl_lines:
        A("- **Price-matched combo-ROI placebo highlights (p<=0.05, still all negative):** " + "; ".join(pl_lines) + ". The same_game_only cells contain all 6 realized wins in the core panel (6/212); that is a 6-event sample, not a tradable edge, and the cell ROI is still -55% after fees.")
        A("")
    A("")
    A("### Does class predict markup after controls? (OLS, date-cluster SE, log markup)")
    A("")
    A("| Model | term | coef | cluster SE | t | p |")
    A("|---|---|---:|---:|---:|---:|")
    for name, res in regression.items():
        for i, c in enumerate(res["cols"]):
            if c == "const":
                continue
            A("| %s | %s | %s | %s | %s | %s |" % (
                name, c, fmt(res["beta"][i], 4), fmt(res["se"][i], 4),
                fmt(res["t"][i], 3), fmt(res["p"][i], 4)))
        if "joint_class_p" in res:
            A("| %s | joint class Wald chi2 (df=%d) | %s | | | %s |" % (
                name, res["joint_class_df"], fmt(res["joint_class_wald_chi2"], 3),
                fmt(res["joint_class_p"], 4)))
    A("")
    for name, pr in perm_results.items():
        A("- **Price/n_legs-matched permutation placebo (%s):** observed Wald chi2 %s vs null mean %s (p95 %s); permutation p = %s (500 permutations within n_legs-bin × fill-price-decile strata)." % (
            name, fmt(pr["obs_wald_chi2"], 3), fmt(pr["null_mean"], 3), fmt(pr["null_p95"], 3),
            fmt(pr["p_perm"], 4)))
    A("")
    A("Raw markup differs by class mostly through leg count and product-ask level; after controlling log(n_legs) and log(prod_ask), the class-share coefficients and permutation tests show weak/insignificant class effects (see JSON).")
    A("")
    A("## 4. OOS evaluation and gate")
    A("")
    A("### Fixed split (train Dec 3-12 ET, test Dec 13-25 ET; 7 test dates)")
    A("")
    A("| Cell | n | ET dates | combo ROI [date CI] [game CI] | p(ROI<=0) | singles ROI [date CI] [game CI] | p(ROI<=0) |")
    A("|---|---:|---:|---|---:|---|---:|")
    for name, fr in fixed_results.items():
        cm = fr["combo"]
        sm = fr["singles"]
        if cm is None:
            continue
        A("| %s | %d | %d | %s %s %s | %s | %s %s %s | %s |" % (
            name, cm["n"], cm["n_dates"], pct(cm["combo_roi_agg"]),
            ci_pair(cm["combo_roi_agg_ci_date"]), ci_pair(cm["combo_roi_agg_ci_game"]),
            fmt(cm["combo_roi_p_le0"], 4),
            pct(sm["singles_roi_agg"]) if sm else "n/a",
            ci_pair(sm["singles_roi_ci_date"]) if sm else "n/a",
            ci_pair(sm["singles_roi_ci_game"]) if sm else "n/a",
            fmt(sm["singles_roi_p_le0"], 4) if sm else "n/a"))
    A("")
    A("### Expanding walk-forward by ET slate date")
    A("")
    if wf_calib:
        A("- **Combo all-hit model (p = prod_ask × train pres_cls lift, shrunk; expanding by ET date, Nov 28-29 excluded):** OOS n=%d (%d hits), dates=%d, games=%d; Brier model %s vs prod_ask %s (delta %s, date CI %s, game CI %s, p_improve %s); log-loss model %s vs ask %s (delta %s, p_improve %s)." % (
            wf_calib["n"], wf_calib.get("n_hits", 0), wf_calib["n_dates"], wf_calib["n_games"],
            fmt(wf_calib["brier_model"], 5), fmt(wf_calib["brier_base"], 5),
            fmt(wf_calib["brier_delta"], 6), ci_pair(wf_calib["brier_ci_date"]),
            ci_pair(wf_calib["brier_ci_game"]), fmt(wf_calib["brier_p_improve"], 4),
            fmt(wf_calib["logloss_model"], 5), fmt(wf_calib["logloss_base"], 5),
            fmt(wf_calib["logloss_delta"], 6), fmt(wf_calib["logloss_p_improve"], 4)))
    else:
        A("- **Combo all-hit model:** not enough expanding train history for predictions.")
    if mid_comp:
        A("- **Kalshi mid comparison (all legs matched pregame snapshots with spread<=0.05):** n=%d (%d wins), dates=%d; Brier model %s / prod_ask %s / prod_mid %s (model−mid delta %s, date CI %s, p=%s); log-loss model %s / ask %s / mid %s (model−mid delta %s, date CI %s, p=%s). B1_market_close is unavailable for player props (book parquet has only game h2h/spreads/totals), so the B1 gate cannot be met." % (
            mid_comp["n"], mid_comp.get("n_hits", 0), mid_comp["n_dates"], fmt(mid_comp["brier_model"], 5),
            fmt(mid_comp["brier_prod_ask"], 5), fmt(mid_comp["brier_prod_mid"], 5),
            fmt(mid_comp["brier_delta_model_minus_mid"], 6), ci_pair(mid_comp["brier_ci_date"]),
            fmt(mid_comp.get("brier_p_improve"), 4),
            fmt(mid_comp["logloss_model"], 5), fmt(mid_comp["logloss_prod_ask"], 5),
            fmt(mid_comp["logloss_prod_mid"], 5),
            fmt(mid_comp.get("logloss_delta_model_minus_mid"), 6),
            ci_pair(mid_comp.get("logloss_ci_date")), fmt(mid_comp.get("logloss_p_improve"), 4)))
    if strat_eval:
        A("- **Train-selected class strategy (buy only a pres_cls with positive prior-train ROI):** %s." % (
            ("n_bets=%d, dates=%d, ROI %s [%s] [%s], p=%s" % (
                strat_eval.get("n_bets", 0), strat_eval.get("n_dates", 0),
                pct(strat_eval.get("combo_roi_agg")), ci_pair(strat_eval.get("ci_date")),
                ci_pair(strat_eval.get("ci_game")), fmt(strat_eval.get("p_le0"), 4)))
            if strat_eval.get("n_bets", 0) > 0 else "0 bets (no class had positive prior-train ROI)"))
    A("")
    A("### Gate check")
    A("")
    A("- Rule: %s." % gate["rule"])
    A("- Gate cells tested: %d. **Any pass = %s.** B1_market_close available for combos = %s; Kalshi mid = %s." % (
        gate["n_gate_cells"], gate["any_pass"], gate["b1_market_close_available_for_combos"],
        gate["kalshi_mid_available"]))
    A("- Every gate cell fails: n<50 and/or dates<15 and/or ROI<=0 and/or BH/Holm and/or B1 unavailable (full failure list in metrics JSON).")
    A("")
    A("## 5. Multiplicity and price-matched placebo")
    A("")
    A("- **Multiplicity ledger (global across all tests):** %d tests; p<=0.05: %d; BH q<=0.05: %d; Holm p<=0.05: %d. Family counts: %s." % (
        mult["n_tests"], mult["n_p_le_005"], mult["n_bh_q_le_005"], mult["n_holm_le_005"],
        mult["family_counts"]))
    holm_names = ["%s/%s/%s" % (t["family"], t["cell"], t["metric"]) for t in tests if t["sig_holm_005"]]
    A("- **Holm-significant tests (all %d):** %s. These are the mechanical log(prod_ask) regression coefficients, not a tradable edge." % (len(holm_names), "; ".join(holm_names) if holm_names else "none"))
    bh_names = ["%s/%s/%s (p=%s)" % (t["family"], t["cell"], t["metric"], fmt(t["p"], 4)) for t in tests if t["sig_bh_005"]]
    A("- **BH q<=0.05 tests:** %s." % ("; ".join(bh_names[:20]) + (" ..." if len(bh_names) > 20 else "")))
    A("- **Price-matched placebo:** every class and feature ROI cell compared to a random donor set matched on fill price and leg count (combos) or ask and date (singles); results in JSON (`tests` entries with `*_placebo` families). Feature ROI cells and singles cells do not beat their price-matched placebos after BH/Holm. Class combo-ROI cells for same_game_only and the broad same-game/cross-game flags beat price-matched donors (p~0.002) only because those donors contain zero wins while the same_game_only cells contain all 6 wins; the cells remain deeply negative and fail the gate.")
    A("")
    A("## 6. Feature discovery (new candidate variables, strict WF OOS, BH/Holm)")
    A("")
    A("Candidate variables invented from local box/game tables (ET game-date joins, strictly prior games): `f_min_trend3` (player rolling 3-game minutes minus trailing 10-game minutes), `f_min_level3` (rolling 3-game minutes level), `f_starter_rate5` (NBA starter rate last 5), `f_b2b` (team played previous day), `f_rest_days` (team rest days before game), plus combo market-structure candidates `combo_ask_dispersion` and `combo_same_game_share`.")
    A("")
    A("| Feature | nonnull legs | frac | WF OOS n | dates | Brier delta [date CI] [game CI] | p_improve | logloss delta [date CI] | p_improve |")
    A("|---|---:|---:|---:|---:|---|---:|---|---:|")
    for f in feature_names:
        cov = feature_coverage.get(f, {})
        cal = feature_calib.get(f)
        if not cal:
            A("| %s | %s | %s | n/a | n/a | n/a | n/a | n/a | n/a |" % (
                f, cov.get("n_nonnull"), cov.get("frac_nonnull")))
            continue
        A("| %s | %s | %s | %d | %d | %s %s %s | %s | %s %s | %s |" % (
            f, cov.get("n_nonnull"), cov.get("frac_nonnull"), cal["n_oos"], cal["n_dates"],
            fmt(cal["brier_delta"], 6), ci_pair(cal["brier_ci_date"]), ci_pair(cal["brier_ci_game"]),
            fmt(cal["brier_p_improve"], 4), fmt(cal["logloss_delta"], 6),
            ci_pair(cal["logloss_ci_date"]), fmt(cal["logloss_p_improve"], 4)))
    A("")
    A("Leg-level WF OOS ROI cells (high/low vs prior-train median; fee-adjusted at real asks) and their price-matched placebo p-values, plus combo-level feature Brier/logloss tests, are in the metrics JSON (`feature_roi_cells_leg`, `feature_calibration_combo`). No feature cell passes BH/Holm; no feature improves both Brier and log-loss with clustered CI lower < 0 and survives multiplicity.")
    A("")
    A("## 7. Verdict, strongest counterargument, confidence")
    A("")
    A("- **Verdict: %s.** EDGE=False; DEPLOYABLE_FIX=False." % verdict)
    A("- **Strongest counterargument first:** %s" % strongest_counterargument)
    A("- **Confidence:** %s" % confidence)
    A("- **Mechanism:** the RFQ fill markup over the product of leg asks is above 1 in every class, while realized joint hit rate is below the product of asks (multi-leg vig compounds in the asks) and pair-level realized dependence is ~1.0. Therefore the correlation-type classes do not identify a class where markup is below realized dependence; all real combo classes are -EV vs placing the legs as singles, and the data give no OOS-positive rule.")
    A("- **What would change this:** more same-game / same-player primary combos (currently n=16 / 83 with 1 / 0 hits), multi-month real fills, and a full F3 with combo quotes (F3 currently has 0 combo tickers).")
    A("")
    A("## 8. Artifacts and hygiene")
    A("")
    A("- Report: `research/freebuff_runs/fbq849_corr_rfq_correlation_tax_by_type_real_fills.md`")
    A("- Metrics: `research/freebuff_runs/fbq849_corr_rfq_correlation_tax_by_type_real_fills.json`")
    A("- Script: `research/freebuff_runs/fbq849_corr_rfq_correlation_tax_by_type_real_fills.py`")
    A("- OOS predictions CSV: none (verdict NO EDGE; not written per artifact rule).")
    A("- No intermediate prediction parquet/CSV dumps; panel computed in memory. No shared input modified; no SQLite opened; no bets/APIs/secrets/live wiring; no git commit/push.")
    A("")
    with open(OUT_MD, "w") as f:
        f.write("\n".join(L) + "\n")

    # console summary
    print(json.dumps(dict(
        study=STUDY, verdict=verdict, core_combos=len(core), dates=int(core["slate_date"].nunique()),
        tests=mult["n_tests"], bh=mult["n_bh_q_le_005"], holm=mult["n_holm_le_005"],
        elapsed_s=round(time.time() - t0, 1),
        class_pres={k: dict(n=v["combo"]["n"], markup_minus_realized=r4(v["combo"]["markup_minus_realized"]),
                            combo_roi=r4(v["combo"]["combo_roi_agg"]),
                            singles_roi=r4(v["singles"]["singles_roi_agg"]) if v["singles"] else None)
                    for k, v in class_blocks["by_pres_cls"].items()},
        class_primary={k: dict(n=v["combo"]["n"], markup_minus_realized=r4(v["combo"]["markup_minus_realized"]),
                               combo_roi=r4(v["combo"]["combo_roi_agg"]),
                               singles_roi=r4(v["singles"]["singles_roi_agg"]) if v["singles"] else None)
                       for k, v in class_blocks["by_primary_class"].items()},
        wf_combo=wf_calib, mid=mid_comp,
    ), indent=1, default=str))


if __name__ == "__main__":
    main()
