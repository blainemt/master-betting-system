#!/usr/bin/env python3
"""FBQ-866 Agent37 simulation: tight-quote 85-95c leg parlays at ask/mid/maker/AS."""
import json
import math
import os
import sys
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

IN = Path(os.environ.get("AGENT37_INPUT_DIR", str(Path(__file__).resolve().parent / "inputs")))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(Path(__file__).resolve().parent / "local_smoke_out")))
DATA = IN / "inputs" if (IN / "inputs").is_dir() else IN
OUT.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)

SEED = 20261227
SMOKE = os.environ.get("FBQX866_SMOKE", "0") == "1"
TICKETS_PER_DATE = 50 if SMOKE else 2000
B_BOOT = 50 if SMOKE else 1000
B_MFS = 100 if SMOKE else 1000
LEG_COUNTS = [3, 5, 8]
SPLITS = ["train", "test", "holdout"]
FEE_TAKER = 0.07
FEE_MAKER = 0.0175
AS_BID = 0.0219
AS_BID1C = 0.0081
WIDTH_FILTERS = {"all": None, "w1": 0.0101, "w2": 0.0201}


def fee_cont(p, rate):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return rate * p * (1.0 - p)


def fee_ceil(p, rate):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def split_for_date(d):
    if d <= "2026-09-30":
        return "train"
    if d <= "2026-11-30":
        return "test"
    return "holdout"


def seed_of(text):
    return (SEED + int(zlib.crc32(text.encode("utf-8")) % 100000000)) % (2**31 - 1)


def cluster_se_t(x, groups):
    x = np.asarray(x, dtype=float)
    n = len(x)
    if n < 2:
        return float("nan"), float("nan"), 0
    codes, uniq = pd.factorize(pd.Series(groups), sort=False)
    G = len(uniq)
    if G < 2:
        return float("nan"), float("nan"), G
    m = float(x.mean())
    sums = np.bincount(codes, weights=x, minlength=G)
    counts = np.bincount(codes, minlength=G).astype(float)
    T = sums - counts * m
    var = (G / (G - 1.0)) * float(np.sum(T * T)) / (n * n)
    se = math.sqrt(max(var, 1e-24))
    t = m / se if se > 0 else float("nan")
    return float(se), float(t), int(G)


def bootstrap_date(roi, dates, seed, B=B_BOOT):
    codes, uniq = pd.factorize(pd.Series(dates), sort=False)
    D = len(uniq)
    if D < 2:
        return None, None, None
    sums = np.bincount(codes, weights=roi, minlength=D).astype(float)
    counts = np.bincount(codes, minlength=D).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, D, size=(B, D))
    bsum = sums[idx].sum(axis=1)
    bcnt = counts[idx].sum(axis=1)
    means = bsum / bcnt
    lo = float(np.percentile(means, 2.5))
    hi = float(np.percentile(means, 97.5))
    p_two = 2.0 * min((np.sum(means <= 0.0) + 1.0) / (B + 1.0), (np.sum(means >= 0.0) + 1.0) / (B + 1.0))
    return lo, hi, float(min(1.0, p_two))


def p_from_t(t, df):
    if t is None or not np.isfinite(t) or df is None or df < 1:
        return None
    return float(2.0 * stats.t.sf(abs(t), df=int(df)))


def summarize_roi(roi, dates, anchors, base, pricing, split, meta, seed_text):
    roi = np.asarray(roi, dtype=float)
    n = int(len(roi))
    if n == 0:
        return None
    mean_roi = float(roi.mean())
    se_d, t_d, G_d = cluster_se_t(roi, dates)
    se_g, t_g, G_g = cluster_se_t(roi, anchors)
    if np.isfinite(se_d) and np.isfinite(se_g):
        larger_cluster = "date" if se_d >= se_g else "game"
        larger_se = max(se_d, se_g)
        G_larger = G_d if larger_cluster == "date" else G_g
        t_larger = mean_roi / larger_se if larger_se > 0 else float("nan")
    elif np.isfinite(se_d):
        larger_cluster, larger_se, G_larger, t_larger = "date", se_d, G_d, t_d
    elif np.isfinite(se_g):
        larger_cluster, larger_se, G_larger, t_larger = "game", se_g, G_g, t_g
    else:
        larger_cluster, larger_se, G_larger, t_larger = None, None, None, None
    bl, bh, bp = bootstrap_date(roi, dates, seed_of(seed_text))
    p_larger = p_from_t(t_larger, (G_larger - 1) if G_larger else None)
    row = dict(meta)
    row.update(
        variant_type="ticket",
        split=split,
        pricing=pricing,
        n_tickets=n,
        n_dates=int(G_d),
        n_anchor_games=int(G_g),
        avg_prod_price=float(np.mean(base["P"])),
        avg_cost=float(np.mean(base["cost"])),
        ticket_hit_rate=float(np.mean(base["win"])),
        mean_roi=mean_roi,
        se_date=se_d,
        t_date=t_d,
        n_date_clusters=int(G_d),
        se_game=se_g,
        t_game=t_g,
        n_game_clusters=int(G_g),
        larger_cluster=larger_cluster,
        larger_se=larger_se,
        t_larger=t_larger,
        p_larger=p_larger,
        boot_lo=bl,
        boot_hi=bh,
        boot_p=bp,
        mean_pnl_per_contract=float(np.mean(base["payoff"] - base["cost"])),
    )
    return row


def build_date_payloads(sub, game_to_id):
    sub = sub.sort_values(["date", "game", "kalshi_ticker"], kind="mergesort").reset_index(drop=True)
    payload = {}
    for d, g in sub.groupby("date", sort=True):
        games, starts, counts = np.unique(g["game"].to_numpy(), return_index=True, return_counts=True)
        gids = np.array([game_to_id[x] for x in games], dtype=np.int64)
        ask = g["ask"].to_numpy(float)
        mid = g["mid"].to_numpy(float)
        fem = g["floor_mid"].to_numpy(float)
        hit = g["hit"].to_numpy(int)
        delta = g["delta_as"].to_numpy(float)
        fac_w = (mid - delta) / mid
        fac_lo = (mid - AS_BID1C) / mid
        fac_hi = (mid - AS_BID) / mid
        safest_pos = np.empty(len(games), dtype=np.int64)
        best_ask = np.empty(len(games), dtype=float)
        for i, (s, c) in enumerate(zip(starts, counts)):
            seg = ask[s:s + c]
            j = int(np.argmax(seg))
            safest_pos[i] = s + j
            best_ask[i] = seg[j]
        payload[d] = dict(
            ask=ask, mid=mid, fem=fem, hit=hit,
            fac_w=fac_w, fac_lo=fac_lo, fac_hi=fac_hi,
            starts=starts.astype(np.int64), counts=counts.astype(np.int64),
            gids=gids, safest_pos=safest_pos, best_ask=best_ask,
            n_games=len(games),
        )
    return payload


def gen_random(payload, k, rng, draw_count):
    rows = {}
    parts = {c: [] for c in ["date", "anchor", "ask", "mid", "fem", "win", "rw", "rlo", "rhi"]}
    for d, pg in payload.items():
        n_games = pg["n_games"]
        if n_games < k:
            continue
        keys = rng.random((draw_count, n_games))
        gsel = np.argpartition(keys, kth=k - 1, axis=1)[:, :k]
        gsel.sort(axis=1)
        u = rng.random((draw_count, k))
        leg_idx = pg["starts"][gsel] + (u * pg["counts"][gsel]).astype(np.int64)
        ask_g = pg["ask"][leg_idx]
        mid_g = pg["mid"][leg_idx]
        fem_g = pg["fem"][leg_idx]
        hit_g = pg["hit"][leg_idx]
        fw = pg["fac_w"][leg_idx]
        flo = pg["fac_lo"][leg_idx]
        fhi = pg["fac_hi"][leg_idx]
        parts["date"].append(np.full(draw_count, d, dtype=object))
        parts["anchor"].append(pg["gids"][gsel[:, 0]])
        parts["ask"].append(np.prod(ask_g, axis=1))
        parts["mid"].append(np.prod(mid_g, axis=1))
        parts["fem"].append(np.prod(fem_g, axis=1))
        parts["win"].append(np.prod(hit_g, axis=1).astype(float))
        parts["rw"].append(np.prod(fw, axis=1))
        parts["rlo"].append(np.prod(flo, axis=1))
        parts["rhi"].append(np.prod(fhi, axis=1))
    if not parts["date"]:
        return None
    for c in parts:
        parts[c] = np.concatenate(parts[c])
    return parts


def gen_safest(payload, k):
    parts = {c: [] for c in ["date", "anchor", "ask", "mid", "fem", "win", "rw", "rlo", "rhi"]}
    for d, pg in payload.items():
        n_games = pg["n_games"]
        if n_games < k:
            continue
        order = np.lexsort((np.arange(n_games), -pg["best_ask"]))
        sel_g = order[:k]
        pos = pg["safest_pos"][sel_g]
        parts["date"].append(np.array([d], dtype=object))
        parts["anchor"].append(np.array([pg["gids"][sel_g[0]]], dtype=np.int64))
        parts["ask"].append(np.array([np.prod(pg["ask"][pos])], dtype=float))
        parts["mid"].append(np.array([np.prod(pg["mid"][pos])], dtype=float))
        parts["fem"].append(np.array([np.prod(pg["fem"][pos])], dtype=float))
        parts["win"].append(np.array([float(np.prod(pg["hit"][pos]))], dtype=float))
        parts["rw"].append(np.array([np.prod(pg["fac_w"][pos])], dtype=float))
        parts["rlo"].append(np.array([np.prod(pg["fac_lo"][pos])], dtype=float))
        parts["rhi"].append(np.array([np.prod(pg["fac_hi"][pos])], dtype=float))
    if not parts["date"]:
        return None
    for c in parts:
        parts[c] = np.concatenate(parts[c])
    return parts


def pricing_rois(parts, width_name, is_random):
    P_ask = parts["ask"]
    P_mid = parts["mid"]
    P_fem = parts["fem"]
    win = parts["win"]
    out = {}
    fee = fee_cont(P_ask, FEE_TAKER)
    out["ask_taker"] = (win, P_ask + fee, P_ask, P_ask + fee)
    fee = fee_cont(P_mid, FEE_MAKER)
    out["mid_maker"] = (win, P_mid + fee, P_mid, P_mid + fee)
    out["mid"] = (win, P_mid, P_mid, P_mid)
    if width_name in ("w1", "w2"):
        out["mid_maker_AS"] = (win * parts["rw"], P_mid + fee, P_mid, P_mid + fee)
        fee_f = fee_cont(P_fem, FEE_MAKER)
        out["mid_exec_maker"] = (win, P_fem + fee_f, P_fem, P_fem + fee_f)
        out["mid_exec_maker_AS"] = (win * parts["rw"], P_fem + fee_f, P_fem, P_fem + fee_f)
        if is_random:
            fc_ask = fee_ceil(P_ask, FEE_TAKER)
            out["ask_taker_ceil"] = (win, P_ask + fc_ask, P_ask, P_ask + fc_ask)
            fc_mid = fee_ceil(P_mid, FEE_MAKER)
            out["mid_maker_ceil"] = (win, P_mid + fc_mid, P_mid, P_mid + fc_mid)
            out["mid_maker_AS_lo081"] = (win * parts["rlo"], P_mid + fee, P_mid, P_mid + fee)
            out["mid_maker_AS_hi219"] = (win * parts["rhi"], P_mid + fee, P_mid, P_mid + fee)
    return out


def run_tickets(legs):
    ticket_rows = []
    for width_name, wmax in WIDTH_FILTERS.items():
        sub = legs if wmax is None else legs[legs["width"] <= wmax]
        sub = sub.copy()
        games = pd.unique(sub["game"])
        game_to_id = {g: i for i, g in enumerate(games)}
        payload = build_date_payloads(sub, game_to_id)
        for construction in ["random", "safest"]:
            for k in LEG_COUNTS:
                if SMOKE:
                    rng = np.random.default_rng(seed_of(f"{SEED}|{width_name}|{construction}|{k}"))
                    if construction == "random":
                        parts = gen_random(payload, k, rng, TICKETS_PER_DATE)
                    else:
                        parts = gen_safest(payload, k)
                else:
                    rng = np.random.default_rng(seed_of(f"{SEED}|{width_name}|{construction}|{k}"))
                    if construction == "random":
                        parts = gen_random(payload, k, rng, TICKETS_PER_DATE)
                    else:
                        parts = gen_safest(payload, k)
                if parts is None:
                    continue
                dates_all = parts["date"]
                split_all = np.array([split_for_date(d) for d in dates_all], dtype=object)
                for split in SPLITS:
                    if SMOKE and split != "holdout":
                        continue
                    m = split_all == split
                    if not np.any(m):
                        continue
                    dates_s = dates_all[m]
                    anchors_s = parts["anchor"][m]
                    base_m = {k2: parts[k2][m] for k2 in ["ask", "mid", "fem", "win", "rw", "rlo", "rhi"]}
                    rois = pricing_rois(base_m, width_name, construction == "random")
                    for pricing, (payoff, cost, P, cost_again) in rois.items():
                        if pricing in ("mid_maker_AS_lo081", "mid_maker_AS_hi219", "ask_taker_ceil", "mid_maker_ceil"):
                            if not ((SMOKE and split == "holdout") or (not SMOKE and split in ("test", "holdout"))):
                                continue
                        roi = payoff / cost - 1.0
                        meta = dict(width=width_name, construction=construction, k=int(k))
                        base = dict(P=P, cost=cost, win=base_m["win"], payoff=payoff)
                        seed_text = f"{width_name}|{construction}|{k}|{pricing}|{split}"
                        row = summarize_roi(roi, dates_s, anchors_s, base, pricing, split, meta, seed_text)
                        if row is not None:
                            ticket_rows.append(row)
        print(f"tickets {width_name} done rows={len(ticket_rows)}", flush=True)
    return ticket_rows


def run_leg_calibration(legs):
    rows = []
    for width_name, wmax in WIDTH_FILTERS.items():
        sub = legs if wmax is None else legs[legs["width"] <= wmax]
        for split in SPLITS:
            if SMOKE and split != "holdout":
                continue
            x = sub[sub["split"] == split]
            if len(x) == 0:
                continue
            P_ask = x["ask"].to_numpy(float)
            P_mid = x["mid"].to_numpy(float)
            P_fem = x["floor_mid"].to_numpy(float)
            win = x["outcome_hit"].to_numpy(float)
            r_as = (P_mid - x["delta_as"].to_numpy(float)) / P_mid
            dates = x["date"].to_numpy()
            anchors = x["game"].to_numpy()
            variants = {
                "ask_taker": (win, P_ask + fee_cont(P_ask, FEE_TAKER), P_ask),
                "mid": (win, P_mid, P_mid),
                "mid_maker": (win, P_mid + fee_cont(P_mid, FEE_MAKER), P_mid),
                "mid_maker_AS": (win * r_as, P_mid + fee_cont(P_mid, FEE_MAKER), P_mid),
                "mid_exec_maker_AS": (win * r_as, P_fem + fee_cont(P_fem, FEE_MAKER), P_fem),
            }
            for pricing, (payoff, cost, P) in variants.items():
                roi = payoff / cost - 1.0
                seed_text = f"leg|{width_name}|{pricing}|{split}"
                row = summarize_roi(
                    roi, dates, anchors, dict(P=P, cost=cost, win=win, payoff=payoff),
                    pricing, split,
                    dict(width=width_name, construction="single_leg", k=1),
                    seed_text,
                )
                if row is not None:
                    row["variant_type"] = "single_leg"
                    rows.append(row)
    return rows


def run_maker_sim():
    sys.path.insert(0, str(DATA))
    import maker_fill_simulator as mfs
    shadow = mfs.standardize_shadow_cache(DATA / "shadow_sim.parquet")
    bands = [
        ("ALL", None),
        ("35-65", (0.35, 0.65)),
        ("65-80", (0.65, 0.80)),
        ("80-95", (0.80, 0.95)),
        ("85-95", (0.85, 0.95)),
        ("85-95_spr_le2c", (0.85, 0.95)),
    ]
    variant_specs = [
        ("bid", "L_bid", "fill_bid"),
        ("bid1c_passive", "L_1c", "fill_1c"),
        ("bid1c_raw", "L_1c_raw", "fill_1c_raw"),
        ("mid_exec", "L_mid", "fill_mid"),
    ]
    out_cells = []
    tmp = shadow.copy()
    tmp["_ask_cross_bid"] = tmp["ask_crosses_bid_pretip"].astype(int)
    for band_name, band in bands:
        if band is None:
            s = shadow
        else:
            lo, hi = band
            s = shadow[(shadow["ask"] >= lo) & (shadow["ask"] < hi)]
            if band_name == "85-95_spr_le2c":
                s = s[s["spread"] <= 0.0201]
        for vname, lcol, fcol in variant_specs:
            if len(s) == 0:
                continue
            cs = mfs.cell_stats(s, lcol, fcol, B=B_MFS, seed=seed_of(f"mfs|{band_name}|{vname}"), rate=FEE_MAKER)
            if cs is None:
                continue
            pt = cs["point"]
            ci_d = cs.get("ci_date", {})
            cross = s["ask_crosses_bid_pretip"].astype(int).to_numpy()
            y = s["hit"].to_numpy(float)
            n1 = int(cross.sum())
            n0 = int(len(cross) - n1)
            y1 = float(y[cross == 1].mean()) if n1 > 0 else None
            y0 = float(y[cross == 0].mean()) if n0 > 0 else None
            out_cells.append(dict(
                band=band_name,
                variant=vname,
                limit_col=lcol,
                fill_col=fcol,
                n=int(pt["n"]),
                n_fill=int(pt["n_fill"]),
                fill_rate=float(pt["fill_rate"]),
                y_all=float(pt["y_all"]),
                y_fill=float(pt["y_fill"]) if pt["y_fill"] is not None else None,
                y_unfilled=float(pt["y_unfilled"]) if pt["y_unfilled"] is not None else None,
                adverse_vs_all_pp=(float(pt["adverse_vs_all"]) * 100.0) if pt["adverse_vs_all"] is not None else None,
                adverse_vs_unfilled_pp=(float(pt["adverse_vs_unfilled"]) * 100.0) if pt["adverse_vs_unfilled"] is not None else None,
                y_fill_ci_date=ci_d.get("y_fill"),
                adverse_vs_all_ci_date=([x * 100.0 for x in ci_d["adverse_vs_all"]] if ci_d.get("adverse_vs_all") else None),
                n_games=int(pt.get("n_games") or 0),
                n_dates=int(pt.get("n_dates") or 0),
                ask_cross_bid_n=int(n1),
                ask_cross_bid_y=float(y1) if y1 is not None else None,
                ask_cross_nocross_n=int(n0),
                ask_cross_nocross_y=float(y0) if y0 is not None else None,
                ask_cross_diff_pp=((y1 - y0) * 100.0) if (y1 is not None and y0 is not None) else None,
                p_roi_fill_pos=pt.get("p_roi_fill_pos"),
            ))
    return dict(shadow_rows=int(len(shadow)), shadow_dates=sorted(map(str, shadow["slate_date"].unique())), cells=out_cells)


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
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


def jsonable(obj):
    if isinstance(obj, dict):
        return {k: jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [jsonable(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return None if not np.isfinite(float(obj)) else float(obj)
    if isinstance(obj, float):
        return None if not np.isfinite(obj) else obj
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj


def main():
    legs = pd.read_parquet(DATA / "legs.parquet")
    required = {"date", "sport", "game", "kalshi_ticker", "side", "bid", "ask", "quote_minutes_before_start", "outcome_hit"}
    missing = required - set(legs.columns)
    if missing:
        raise RuntimeError(f"missing cols: {missing}")
    legs["date"] = legs["date"].astype(str)
    legs = legs[legs["date"] <= "2026-12-26"].copy()
    legs["width"] = (legs["ask"] - legs["bid"]).round(4)
    legs["mid"] = (legs["bid"] + legs["ask"]) / 2.0
    floor_mid = np.floor((legs["mid"].to_numpy(float)) * 100.0 + 1e-9) / 100.0
    fmin = np.maximum(floor_mid, legs["bid"].to_numpy(float))
    fmin = np.minimum(fmin, legs["ask"].to_numpy(float) - 0.01)
    legs["floor_mid"] = fmin
    legs["split"] = [split_for_date(d) for d in legs["date"]]
    legs["hit"] = legs["outcome_hit"].astype(int)
    legs["delta_as"] = np.where(legs["width"] <= 0.0101, AS_BID, AS_BID1C)
    print("legs", len(legs), "dates", legs["date"].nunique(), "splits", legs["split"].value_counts().to_dict(), flush=True)

    ticket_rows = run_tickets(legs)
    leg_rows = run_leg_calibration(legs)
    maker = run_maker_sim()

    all_rows = ticket_rows + leg_rows
    for i, r in enumerate(all_rows):
        r["variant_id"] = f"V{i + 1:03d}"
    pvals = [r.get("p_larger") for r in all_rows]
    qs = bh_adjust(pvals)
    for r, q in zip(all_rows, qs):
        r["q_bh_global"] = None if not np.isfinite(q) else float(q)

    meta = dict(
        seed=SEED,
        smoke=SMOKE,
        tickets_per_date=TICKETS_PER_DATE,
        B_boot=B_BOOT,
        B_mfs=B_MFS,
        leg_counts=LEG_COUNTS,
        width_filters=WIDTH_FILTERS,
        fee_taker=FEE_TAKER,
        fee_maker=FEE_MAKER,
        as_bid=AS_BID,
        as_bid1c=AS_BID1C,
        input_rows=int(len(legs)),
        input_dates=int(legs["date"].nunique()),
        input_splits=legs["split"].value_counts().to_dict(),
        split_rule="train<=2026-09-30; test 2026-10-01..2026-11-30; holdout 2026-12-01..2026-12-26",
        pricing_defs=dict(
            ask_taker="P=prod(ask); fee=0.07*P*(1-P)",
            mid="P=prod(mid); fee=0",
            mid_maker="P=prod(mid); fee=0.0175*P*(1-P)",
            mid_maker_AS="mid_maker cost; payoff=y*prod((mid-delta)/mid); delta=2.19pp if width<=1c else 0.81pp",
            mid_exec_maker="P=prod(floor_cent_mid); fee=0.0175*P*(1-P)",
            mid_exec_maker_AS="mid_exec_maker cost; payoff=y*prod((mid-delta)/mid)",
            ask_taker_ceil="P=prod(ask); fee=ceil(0.07*P*(1-P)*100)/100",
            mid_maker_ceil="P=prod(mid); fee=ceil(0.0175*P*(1-P)*100)/100",
            mid_maker_AS_lo081="mid_maker cost; payoff=y*prod((mid-0.0081)/mid)",
            mid_maker_AS_hi219="mid_maker cost; payoff=y*prod((mid-0.0219)/mid)",
        ),
    )

    sel = {}
    for target in ["ask_taker", "mid", "mid_maker", "mid_maker_AS"]:
        cand = [r for r in ticket_rows if r["split"] == "train" and r["width"] in ("w1", "w2") and r["pricing"] == target and r["variant_type"] == "ticket"]
        if not cand:
            continue
        best = max(cand, key=lambda r: (r["mean_roi"], r["t_larger"] if r["t_larger"] is not None else -1e9))
        key = (best["width"], best["construction"], best["k"])
        follow = [r for r in ticket_rows if (r["width"], r["construction"], r["k"]) == key and r["pricing"] == target and r["variant_type"] == "ticket"]
        sel[target] = dict(
            selected_variant_id=best["variant_id"],
            width=best["width"],
            construction=best["construction"],
            k=best["k"],
            train_mean_roi=best["mean_roi"],
            train_t_larger=best["t_larger"],
            by_split={r["split"]: dict(variant_id=r["variant_id"], n=r["n_tickets"], mean_roi=r["mean_roi"], t_larger=r["t_larger"], q_bh_global=r["q_bh_global"]) for r in follow},
        )

    fill_feasibility = {}
    for cell in maker["cells"]:
        if cell["band"] in ("85-95", "80-95") and cell["variant"] in ("bid", "bid1c_passive"):
            fill_feasibility[f"{cell['band']}|{cell['variant']}"] = {
                f"k{k}": float(cell["fill_rate"] ** k) for k in LEG_COUNTS
            }

    out = dict(meta=meta, ledger=all_rows, maker_fill_sim=maker, train_selected=sel, fill_feasibility=fill_feasibility)
    out = jsonable(out)
    (OUT / "fbqx866_results.json").write_text(json.dumps(out, indent=1))
    pd.DataFrame(all_rows).to_csv(OUT / "fbqx866_ledger.csv", index=False)
    print("wrote", OUT / "fbqx866_results.json", "rows", len(all_rows), "tickets", len(ticket_rows), "legs", len(leg_rows), flush=True)


if __name__ == "__main__":
    main()
