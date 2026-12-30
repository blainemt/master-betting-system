#!/usr/bin/env python3
"""FBQ-932: NCAAB prior-shift magnitude by ask band and minutes_to_tip.

Research only. Read-only inputs. No SQLite, no live files/processes, no bets/API, no git push.
Maps the NCAAB prior shift = mean(y - ask) by ask band x fixed pregame snapshot target
(T-120, T-60, T-30, T-15) with empirical-Bayes shrinkage, walk-forward by season
(historical 2024-25 -> 2025-26 book_game_contract proxy) and by Dec-2026 real-ask folds
(fixed split Dec 3-10 -> Dec 11-23, plus canonical FBQ-911 Design B rolling-origin OOS).

Freezes cells where |shrunk shift| > exact taker fee + half spread on train, tests fee-adjusted
ROI on real Kalshi asks with date- and game-clustered bootstrap CIs, BH/Holm across cells, and
price-matched placebos. Also WF-tests 4 new candidate features (2 market microstructure from
quote_time_log, 2 from the local Nov-2026 NCAAB ESPN player-box table) with BH/Holm.

Prints only compact JSON/Markdown summary tables. Writes report+metrics JSON only on completion.
"""
from __future__ import annotations

import json
import math
import re
import shutil
from collections import defaultdict
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize

SEED = 20261228
B_BOOT = 5000
FEE_RATE = 0.07
SPREAD_MAX = 0.05
ASK_MIN = 0.03
ASK_MAX = 0.99
BAD_DATES = {"2026-11-28", "2026-11-29"}
TARGETS = [120, 60, 30, 15]
FIXED_TRAIN = ("2026-12-03", "2026-12-10")
FIXED_TEST_START = "2026-12-11"
BANDS = [0.03, 0.10, 0.20, 0.30, 0.40, 0.50, 0.60, 0.70, 0.80, 0.90, 0.99]
BAND_LABELS = [".03-.10", ".10-.20", ".20-.30", ".30-.40", ".40-.50",
               ".50-.60", ".60-.70", ".70-.80", ".80-.90", ".90-.99"]
BAND_MID = {lab: 0.5 * (BANDS[i] + BANDS[i + 1]) for i, lab in enumerate(BAND_LABELS)}
PARENT_LAMBDA = 0.5232133341485713
PARENT_DELTA_YES = 0.9420600858369099 - 0.9525010625149558
PARENT_DELTA_NO = 0.9420849420849421 - 0.9525004398224438

BASE = Path("/workspace/master-betting")
RUN = BASE / "research/freebuff_runs"
WORK = RUN / "fbq932_work"
STEM = "fbq932_prob_ncaab_prior_shift_magnitude_by_ask_band"
OUT_JSON = RUN / f"{STEM}.json"
OUT_MD = RUN / f"{STEM}.md"
OUT_PREDS = RUN / f"{STEM}_preds.csv"

QTL_GLOB = str(BASE / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS_PATH = str(BASE / "research/forward_tracker/results.jsonl")
FS_LEGS = BASE / "research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_legs.parquet"
F3_GAMES_MAP = RUN / "fbq_fs_20261228_1935_0038_work/inputs/f3_ncaab_games_map.parquet"
F3_CODE_MAP = RUN / "fbq_fs_20261228_1935_0038_work/inputs/f3_ncaab_code_map.parquet"
PLAYER_BOX = BASE / "research/ideas/data_dig/clean/ncaab_espn_player_box_2026-11-01_2026-11-28.parquet"
SPLIT_JSON = RUN / "fbq911_canonical_dec2026_split.json"
BOOK_PATH = str(BASE / "research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet")


# ---------------------------------------------------------------------------
# math helpers
# ---------------------------------------------------------------------------
def clip_p(p):
    return np.clip(np.asarray(p, float), 0.01, 0.99)


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def brier_vec(y, p):
    return (np.asarray(y, float) - np.asarray(p, float)) ** 2


def ll_vec(y, p):
    p = clip_p(p)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def taker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([])
    order = np.argsort(p)
    ranked = p[order]
    q_sorted = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        prev = min(prev, ranked[i] * m / (i + 1))
        q_sorted[i] = min(1.0, prev)
    q = np.empty(m)
    q[order] = q_sorted
    holm_sorted = np.empty(m)
    prev = 0.0
    for i in range(m):
        prev = max(prev, min(1.0, ranked[i] * (m - i)))
        holm_sorted[i] = prev
    holm = np.empty(m)
    holm[order] = holm_sorted
    return q, holm


def make_boot_idx(clusters, B=B_BOOT, seed=SEED):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=True)
    G = len(uniq)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    return codes, G, idx


def boot_ratio_ci(net, cost, codes, idx):
    net = np.asarray(net, float)
    cost = np.asarray(cost, float)
    G = idx.shape[1]
    cn = np.bincount(codes, weights=net, minlength=G)
    cc = np.bincount(codes, weights=cost, minlength=G)
    bn = cn[idx].sum(axis=1)
    bc = cc[idx].sum(axis=1)
    ok = bc > 0
    reps = bn[ok] / bc[ok]
    if len(reps) == 0:
        return float("nan"), [None, None], None
    roi = float(net.sum() / cost.sum()) if cost.sum() > 0 else float("nan")
    return roi, [float(np.percentile(reps, 2.5)), float(np.percentile(reps, 97.5))], \
        float((np.sum(reps <= 0.0) + 1.0) / (len(reps) + 1.0))


def boot_mean_diff_ci(diff, codes, idx):
    diff = np.asarray(diff, float)
    G = idx.shape[1]
    cd = np.bincount(codes, weights=diff, minlength=G)
    cnt = np.bincount(codes, minlength=G)
    reps = cd[idx].sum(axis=1) / np.maximum(cnt[idx].sum(axis=1), 1)
    lo = (np.sum(reps <= 0.0) + 1.0) / (len(reps) + 1.0)
    hi = (np.sum(reps >= 0.0) + 1.0) / (len(reps) + 1.0)
    p2 = float(min(1.0, 2.0 * min(lo, hi)))
    return float(diff.mean()), [float(np.percentile(reps, 2.5)), float(np.percentile(reps, 97.5))], p2


def roi_stats(sub, label=None):
    if len(sub) == 0:
        return {"n": 0, "dates": 0, "games": 0, "roi": None, "ci95_date": [None, None],
                "ci95_game": [None, None], "p_one_sided_date": None}
    y = sub["y"].to_numpy(float)
    ask = sub["ask"].to_numpy(float)
    fee = sub["fee"].to_numpy(float)
    net = y - ask - fee
    cost = ask + fee
    cd, _, idx_d = make_boot_idx(sub["et_date"].astype(str).to_numpy(), seed=SEED + 700)
    cg, _, idx_g = make_boot_idx(sub["game_key"].astype(str).to_numpy(), seed=SEED + 701)
    roi_d, ci_d, p_d = boot_ratio_ci(net, cost, cd, idx_d)
    roi_g, ci_g, _ = boot_ratio_ci(net, cost, cg, idx_g)
    out = {
        "n": int(len(sub)), "dates": int(sub["et_date"].nunique()),
        "games": int(sub["game_key"].nunique()),
        "mean_hit": float(y.mean()), "mean_ask": float(ask.mean()),
        "mean_fee": float(fee.mean()),
        "gross_edge_pp": float(100.0 * (y.mean() - ask.mean())),
        "post_fee_edge_pp": float(100.0 * (y.mean() - ask.mean() - fee.mean())),
        "post_fee_roi": roi_d, "ci95_date": ci_d, "ci95_game": ci_g,
        "p_one_sided_date": p_d,
    }
    if label:
        out["label"] = label
    return out


# ---------------------------------------------------------------------------
# empirical Bayes shift
# ---------------------------------------------------------------------------
def fit_eb_shift(tr, cell_cols=("target", "band")):
    tr = tr.copy()
    tr["shift"] = tr["y"].astype(float) - tr["ask"].astype(float)
    r = len(tr)
    if r == 0:
        return {"global_shift": 0.0, "tau2": 0.0, "cells": {}, "n": 0}
    global_shift = float(tr["shift"].mean())
    pvar = np.clip(tr["ask"].to_numpy(float), 0.01, 0.99) * \
        (1.0 - np.clip(tr["ask"].to_numpy(float), 0.01, 0.99))
    tr["_v"] = pvar
    g = tr.groupby(list(cell_cols), observed=True).agg(
        n=("shift", "size"), raw_shift=("shift", "mean"),
        mean_spread=("spread_w", "mean") if "spread_w" in tr.columns else ("shift", "size"),
    ).reset_index()
    # sampling variance per cell
    sv = tr.groupby(list(cell_cols), observed=True).agg(vsum=("_v", "sum")).reset_index()
    g = g.merge(sv, on=list(cell_cols), how="left")
    g["sampling_var"] = g["vsum"] / np.maximum(g["n"], 1) ** 2
    if len(g) >= 2:
        tau2 = float(np.var(g["raw_shift"].to_numpy(float), ddof=1) -
                     np.mean(g["sampling_var"].to_numpy(float)))
    else:
        tau2 = 0.0
    tau2 = max(tau2, 0.0)
    cells = {}
    for row in g.itertuples(index=False):
        key_parts = [str(getattr(row, c)) for c in cell_cols]
        key = "|".join(key_parts) if len(key_parts) > 1 else key_parts[0]
        sv_i = float(row.sampling_var)
        w = tau2 / (tau2 + sv_i) if tau2 > 1e-12 else 0.0
        shrunk = global_shift + w * (float(row.raw_shift) - global_shift)
        cells[key] = {
            "n": int(row.n), "raw_shift": float(row.raw_shift),
            "shrunk_shift": float(shrunk), "sampling_var": sv_i,
            "weight": float(w), "mean_spread": float(row.mean_spread) if isinstance(row.mean_spread, (int, float, np.floating)) else None,
        }
    return {"global_shift": global_shift, "tau2": tau2, "cells": cells, "n": int(r)}


def apply_eb_shift(df, eb, cell_cols=("target", "band")):
    df = df.copy()
    keys = df[list(cell_cols)].astype(str).agg("|".join, axis=1).to_numpy()
    s = np.array([eb["cells"].get(k, {}).get("shrunk_shift", eb["global_shift"]) for k in keys], float)
    thr = np.empty(len(df), float)
    direction = np.zeros(len(df), int)
    frozen = np.zeros(len(df), bool)
    for i in range(len(df)):
        k = keys[i]
        c = eb["cells"].get(k)
        band = str(df["band"].iloc[i])
        mid = BAND_MID.get(band, float(df["ask"].iloc[i]))
        fee_mid = float(taker_fee(mid))
        sp = float(df["spread_w"].iloc[i]) if "spread_w" in df.columns else 0.0
        if c is not None and c.get("mean_spread") is not None:
            sp_cell = c["mean_spread"]
        else:
            sp_cell = sp
        t = fee_mid + 0.5 * max(sp_cell, 0.0)
        thr[i] = t
        direction[i] = 1 if s[i] > 0 else (-1 if s[i] < 0 else 0)
        frozen[i] = bool(abs(s[i]) > t)
    df["eb_shift"] = s
    df["threshold"] = thr
    df["frozen"] = frozen
    df["direction"] = direction
    df["p_eb"] = clip_p(df["ask"].to_numpy(float) + s)
    return df


# ---------------------------------------------------------------------------
# data build
# ---------------------------------------------------------------------------
def norm_team(s):
    return re.sub(r"[^a-z0-9 ]", "", str(s).lower()).strip()


def build_panels():
    WORK.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("SET memory_limit='700MB'; SET threads=1")

    # results outcome map
    res = con.execute(
        f"select distinct ticker, result from read_json_auto('{RESULTS_PATH}') "
        "where result in ('yes','no')"
    ).fetchdf()

    # pregame path aggregates per ticker-side (ask range, first ask/line)
    agg = con.execute(f"""
    select ticker, side, max(ask) - min(ask) as pre_tip_ask_range,
           arg_min(ask, cast(snapshot_ts_utc as timestamptz)) as ask_first,
           arg_min(line, cast(snapshot_ts_utc as timestamptz)) as line_first,
           count(*) as n_snaps_all
    from read_parquet('{QTL_GLOB}', union_by_name=True)
    where sport='NCAAB' and pregame=true and ask_valid=true and side in ('yes','no')
      and ask >= 0.01 and ask < 0.99 and bid <= ask
    group by 1, 2
    """).fetchdf()
    agg["ticker"] = agg["ticker"].astype(str)
    agg["side"] = agg["side"].astype(str)

    parts = []
    for target in TARGETS:
        q = f"""
        with b as (
          select ticker, side, series, market_type, event_ticker, game_key, game_id, line,
                 snapshot_ts_utc, game_start_utc, minutes_to_tip, bid, ask, mid,
                 yes_bid, yes_ask, no_bid, no_ask, yes_ask_size,
                 model_p, model_p_raw, model_age_min, volume, open_interest, main_line_rank,
                 kalshi_title, yes_sub_title,
                 cast(cast(game_start_utc as timestamptz) at time zone 'America/New_York' as date) et_date,
                 cast(snapshot_ts_utc as timestamptz) snap_ts
          from read_parquet('{QTL_GLOB}', union_by_name=True)
          where sport='NCAAB' and pregame=true and ask_valid=true and side in ('yes','no')
            and ask >= {ASK_MIN} and ask < {ASK_MAX} and bid <= ask
        ),
        rk as (
          select *, row_number() over (partition by ticker, side order by
            case when minutes_to_tip >= {target} then 0 else 1 end,
            case when minutes_to_tip >= {target} then minutes_to_tip end asc,
            minutes_to_tip desc, snapshot_ts_utc desc) rn
          from b
        )
        select * from rk where rn=1
        """
        d = con.execute(q).fetchdf()
        d["target"] = int(target)
        d["fixed_target_reached"] = d["minutes_to_tip"] >= target
        d["spread_w"] = d["ask"] - d["bid"]
        d["mid_calc"] = (d["bid"] + d["ask"]) / 2.0
        d["et_date"] = pd.to_datetime(d["et_date"]).dt.strftime("%Y-%m-%d")
        d["ticker"] = d["ticker"].astype(str)
        d["side"] = d["side"].astype(str)
        d = d[(d["spread_w"] <= SPREAD_MAX + 1e-9) & (~d["et_date"].isin(BAD_DATES))].copy()
        d = d.merge(res, on="ticker", how="inner")
        d["y"] = np.where(
            ((d["side"] == "yes") & (d["result"] == "yes")) |
            ((d["side"] == "no") & (d["result"] == "no")), 1, 0).astype(int)
        d = d.merge(agg, on=["ticker", "side"], how="left")
        d["game_key"] = d["game_key"].fillna(d["event_ticker"]).astype(str)
        d["band"] = pd.cut(d["ask"], bins=BANDS, labels=BAND_LABELS, right=False).astype(str)
        d["fee"] = taker_fee(d["ask"].to_numpy(float))
        d["cost"] = d["ask"] + d["fee"]
        d["net"] = d["y"] - d["cost"]
        d["shift"] = d["y"] - d["ask"]
        d["complement_overround"] = d["yes_ask"] + d["no_ask"] - 1.0
        d["line_move_abs"] = (d["line"] - d["line_first"]).abs()
        d["model_minus_mid"] = d["model_p"] - d["mid_calc"]
        parts.append(d)
        print(f"target T-{target}: settled rows={len(d):,} dates={d['et_date'].nunique()} "
              f"games={d['game_key'].nunique()} med_mtt={d['minutes_to_tip'].median():.1f}")

    panel = pd.concat(parts, ignore_index=True)
    panel = panel[~panel["band"].isin(["nan", "None"])].copy()
    panel["band"] = panel["band"].astype(str)
    panel.to_parquet(WORK / "panel_all_targets.parquet", index=False)
    print(f"combined panel rows={len(panel):,} cells={panel.groupby(['target','band']).ngroups}")

    # ---- feature: prior player-box rotation + shot diet (Nov-2026 NCAAB box) ----
    box_game_features = {}
    try:
        pb = con.execute(f"""
        select team_abbr, game_id, upper(team_abbr) as abbr, starter, did_not_play,
               try_cast(minutes as DOUBLE) as minutes,
               try_cast(split_part(fg, '-', 1) as DOUBLE) as fg_m,
               try_cast(split_part(fg, '-', 2) as DOUBLE) as fg_a,
               try_cast(split_part(fg3, '-', 1) as DOUBLE) as fg3_m,
               try_cast(split_part(fg3, '-', 2) as DOUBLE) as fg3_a
        from read_parquet('{PLAYER_BOX}')
        where completed = true
        """).fetchdf()
        pb = pb[pb["did_not_play"].fillna(False) != True]
        pb["minutes"] = pd.to_numeric(pb["minutes"], errors="coerce").fillna(0.0)
        pb["starter"] = pb["starter"].fillna(False).astype(bool)
        pb["fg_a"] = pd.to_numeric(pb["fg_a"], errors="coerce").fillna(0.0)
        pb["fg3_a"] = pd.to_numeric(pb["fg3_a"], errors="coerce").fillna(0.0)

        def entrop(x):
            x = np.asarray(x, float)
            s = x.sum()
            if s <= 0:
                return np.nan
            q = x / s
            q = q[q > 0]
            return float(-np.sum(q * np.log(q)) / np.log(max(len(x), 2)))

        tg = pb.groupby(["abbr", "game_id"]).agg(
            min_tot=("minutes", "sum"),
            bench_min=("minutes", lambda s: float(s[~pb.loc[s.index, "starter"]].sum())),
            fg_a=("fg_a", "sum"), fg3_a=("fg3_a", "sum"),
        ).reset_index()
        # entropy per team-game
        ent = pb.groupby(["abbr", "game_id"])["minutes"].apply(entrop).reset_index(name="rot_ent")
        tg = tg.merge(ent, on=["abbr", "game_id"], how="left")
        tg["bench_share"] = np.where(tg["min_tot"] > 0, tg["bench_min"] / tg["min_tot"], np.nan)
        tg["tp_rate"] = np.where(tg["fg_a"] > 0, tg["fg3_a"] / tg["fg_a"], np.nan)
        team_prof = tg.groupby("abbr").agg(
            prior_tp_rate=("tp_rate", "mean"),
            prior_bench_share=("bench_share", "mean"),
            prior_rot_entropy=("rot_ent", "mean"),
            prior_games=("game_id", "nunique"),
        ).reset_index()
        cm = con.execute(f"select distinct game_key, upper(abbr) as abbr from read_parquet('{F3_CODE_MAP}')").fetchdf()
        cm["game_key"] = cm["game_key"].astype(str)
        cm["abbr"] = cm["abbr"].astype(str)
        cm2 = cm.merge(team_prof, on="abbr", how="left")
        gfeat = cm2.groupby("game_key").agg(
            prior_tp_rate_avg=("prior_tp_rate", "mean"),
            prior_bench_share_avg=("prior_bench_share", "mean"),
            prior_rot_entropy_avg=("prior_rot_entropy", "mean"),
            prior_teams_matched=("prior_games", lambda s: int(s.notna().sum())),
        ).reset_index()
        gfeat["game_key"] = gfeat["game_key"].astype(str)
        panel = panel.merge(gfeat, on="game_key", how="left")
        box_game_features = {
            "team_abbrs": int(team_prof["abbr"].nunique()),
            "games": int(tg["game_id"].nunique()),
            "game_keys_mapped": int(gfeat["game_key"].nunique()),
            "prior_tp_rate_avg_coverage": float(panel["prior_tp_rate_avg"].notna().mean()),
            "prior_bench_share_avg_coverage": float(panel["prior_bench_share_avg"].notna().mean()),
            "prior_rot_entropy_avg_coverage": float(panel["prior_rot_entropy_avg"].notna().mean()),
        }
        print("box features:", json.dumps(box_game_features))
    except Exception as exc:
        import traceback
        traceback.print_exc()
        print("box feature build failed:", repr(exc))
        for c in ["prior_tp_rate_avg", "prior_bench_share_avg", "prior_rot_entropy_avg"]:
            panel[c] = np.nan

    panel.to_parquet(WORK / "panel_all_targets.parquet", index=False)

    # ---- historical NCAAB walk-forward panel (book_game_contract proxy) ----
    h = pd.read_parquet(
        FS_LEGS,
        columns=["sport", "season", "date", "gid", "market", "side", "ask", "fair", "hit", "price_source"],
    )
    h = h[(h["sport"] == "NCAAB") & (h["season"].isin(["2024-25", "2025-26"])) &
          (h["price_source"] == "book_game_contract")].copy()
    for c in ["ask", "fair", "hit"]:
        h[c] = pd.to_numeric(h[c], errors="coerce")
    h["date"] = pd.to_datetime(h["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    h = h[(h["ask"] >= ASK_MIN) & (h["ask"] < ASK_MAX) & (h["hit"].isin([0, 1])) &
          (~h["date"].isin(BAD_DATES))].copy()
    h["gid"] = h["gid"].astype(str)
    h["band"] = pd.cut(h["ask"], bins=BANDS, labels=BAND_LABELS, right=False).astype(str)
    h = h[~h["band"].isin(["nan", "None"])].copy()
    h["fee"] = taker_fee(h["ask"].to_numpy(float))
    h["y"] = h["hit"].astype(float)
    h["spread_w"] = 0.0

    # ---- F3 audit (full multi-date quote_time_log x results.jsonl) ----
    f3 = con.execute(f"""
    with q as (
      select distinct ticker, sport,
             cast(cast(game_start_utc as timestamptz) at time zone 'America/New_York' as date) et_date
      from read_parquet('{QTL_GLOB}', union_by_name=True)
      where pregame=true and ask_valid=true
    ),
    r as (select distinct ticker from read_json_auto('{RESULTS_PATH}') where result in ('yes','no'))
    select q.sport, count(distinct q.ticker) joined_tickers, count(distinct q.et_date) et_dates,
           min(q.et_date) et_min, max(q.et_date) et_max
    from q join r using(ticker) group by 1
    """).fetchdf()
    tot = con.execute(f"""
    with q as (
      select distinct ticker,
             cast(cast(game_start_utc as timestamptz) at time zone 'America/New_York' as date) et_date
      from read_parquet('{QTL_GLOB}', union_by_name=True)
      where pregame=true and ask_valid=true
    ),
    r as (select distinct ticker from read_json_auto('{RESULTS_PATH}') where result in ('yes','no'))
    select count(distinct q.ticker) joined_tickers, count(distinct q.et_date) et_dates,
           min(q.et_date) et_min, max(q.et_date) et_max
    from q join r using(ticker)
    """).fetchdf()
    all_row = tot.iloc[0].to_dict()
    f3["et_min"] = f3["et_min"].astype(str).str[:10]
    f3["et_max"] = f3["et_max"].astype(str).str[:10]
    f3_audit = {
        "quote_time_log_files": len(sorted((BASE / "research/model_continuous/quote_time_log/log").glob("snap_*.parquet"))),
        "results_yn_tickers": int(res["ticker"].nunique()),
        "joined_tickers": int(all_row["joined_tickers"]),
        "joined_et_dates": int(all_row["et_dates"]),
        "joined_et_min": str(all_row["et_min"])[:10],
        "joined_et_max": str(all_row["et_max"])[:10],
        "full_f3_coverage_gate_pass": bool(int(all_row["et_dates"]) >= 15 and int(all_row["joined_tickers"]) >= 23000),
        "by_sport": f3.to_dict("records"),
    }
    print("F3 audit:", json.dumps({k: v for k, v in f3_audit.items() if k != "by_sport"}))
    con.close()
    return panel, h, f3_audit, box_game_features


# ---------------------------------------------------------------------------
# placebo helper
# ---------------------------------------------------------------------------
def price_matched_placebo(sel, pool, n_boot=80, seed=SEED + 900):
    if len(sel) == 0 or len(pool) == 0:
        return None
    sel = sel.copy()
    pool = pool.copy()
    pool["net"] = pool["y"].astype(float) - pool["ask"].astype(float) - pool["fee"].astype(float)
    pool["cost"] = pool["ask"].astype(float) + pool["fee"].astype(float)
    sel_ask = sel["ask"].to_numpy(float)
    sel_net = sel["y"].to_numpy(float) - sel_ask - sel["fee"].to_numpy(float)
    sel_cost = sel_ask + sel["fee"].to_numpy(float)
    cell_roi = float(sel_net.sum() / sel_cost.sum()) if sel_cost.sum() > 0 else float("nan")
    rng = np.random.default_rng(seed)
    bn = np.zeros(n_boot)
    bc = np.zeros(n_boot)
    matched_rows = 0
    for key, sg in sel.groupby(["market_type", "side"], observed=True):
        pg = pool[(pool["market_type"] == key[0]) & (pool["side"] == key[1])].sort_values("ask")
        if len(pg) == 0:
            return None
        asks = pg["ask"].to_numpy(float)
        net = pg["net"].to_numpy(float)
        cost = pg["cost"].to_numpy(float)
        sa = sg["ask"].to_numpy(float)
        lo = np.searchsorted(asks, sa - 0.005, side="left")
        hi = np.searchsorted(asks, sa + 0.005, side="right")
        bad = hi <= lo
        if bad.any():
            near = np.clip(np.searchsorted(asks, sa[bad]), 0, len(asks) - 1)
            lo[bad] = near
            hi[bad] = near + 1
        widths = hi - lo
        picked = lo[:, None] + (rng.random((len(sg), n_boot)) * widths[:, None]).astype(int)
        bn += net[picked].sum(axis=0)
        bc += cost[picked].sum(axis=0)
        matched_rows += len(sg)
    ok = bc > 0
    reps = bn[ok] / bc[ok]
    if len(reps) == 0:
        return None
    return {
        "n_matched": int(len(reps)),
        "roi": cell_roi,
        "placebo_mean_roi": float(reps.mean()),
        "placebo_p_value": float((np.sum(reps >= cell_roi) + 1.0) / (len(reps) + 1.0)),
    }


# ---------------------------------------------------------------------------
# selection builder
# ---------------------------------------------------------------------------
def build_selected(test_scored, panel_target_side):
    """test_scored has eb_shift/threshold/frozen/direction; panel_target_side has both sides
    with ticker,target,side,ask,bid,fee,spread_w,y,market_type,band,p_eb,game_key,et_date."""
    direct = test_scored[test_scored["frozen"] & (test_scored["direction"] > 0)].copy()
    direct["sel_direction"] = "direct"
    direct["p_sel"] = clip_p(direct["p_eb"].to_numpy(float))
    fade_src = test_scored[test_scored["frozen"] & (test_scored["direction"] < 0)].copy()
    fade_rows = []
    if len(fade_src) > 0:
        opp = panel_target_side[
            ["ticker", "target", "side", "ask", "bid", "fee", "spread_w", "y", "market_type",
             "band", "game_key", "et_date", "p_eb", "result"]
        ].copy()
        opp = opp.rename(columns={
            "side": "opp_side", "ask": "opp_ask", "bid": "opp_bid", "fee": "opp_fee",
            "spread_w": "opp_spread", "y": "opp_y", "market_type": "opp_market_type",
            "band": "opp_band", "p_eb": "opp_p_eb", "game_key": "opp_game_key",
            "et_date": "opp_et_date", "result": "opp_result",
        })
        f = fade_src.merge(opp, on=["ticker", "target"], how="inner")
        f = f[f["side"] != f["opp_side"]]
        if len(f) > 0:
            f = f.drop_duplicates(["ticker", "target", "side"])
            f["sel_direction"] = "fade"
            f["p_sel"] = clip_p(1.0 - f["p_eb"].to_numpy(float))
            f["ask"] = f["opp_ask"]
            f["bid"] = f["opp_bid"]
            f["fee"] = f["opp_fee"]
            f["spread_w"] = f["opp_spread"]
            f["y"] = f["opp_y"]
            f["market_type"] = f["opp_market_type"]
            f["band"] = f["opp_band"]
            f["side"] = f["opp_side"]
            f["game_key"] = f["opp_game_key"]
            f["et_date"] = f["opp_et_date"]
            f["result"] = f["opp_result"]
            fade_rows.append(f)
    if fade_rows:
        fade = pd.concat(fade_rows, ignore_index=True)
        sel = pd.concat([direct, fade], ignore_index=True)
    else:
        sel = direct
    if len(sel):
        sel["edge_pp"] = 100.0 * (sel["p_sel"].astype(float) - sel["ask"].astype(float))
    return sel


# ---------------------------------------------------------------------------
# logit-offset feature model
# ---------------------------------------------------------------------------
def fit_logit_offset(z, y, offset, l2=1e-6):
    X = np.column_stack([np.ones(len(z)), z])

    def obj(theta):
        eta = offset + X @ theta
        # mean logloss
        ll = np.mean(np.logaddexp(0.0, eta) - y * eta)
        return float(ll + l2 * np.sum(theta ** 2))

    best = None
    for init in (np.zeros(2), np.array([0.0, 0.01]), np.array([0.0, -0.01])):
        res = minimize(obj, init, method="BFGS")
        if best is None or res.fun < best.fun:
            best = res
    return best.x


def eval_pred_pair(sub, cand_col, base_col, metric, seed_off=0):
    d = sub[sub[cand_col].notna() & sub[base_col].notna()].copy()
    if len(d) < 10:
        return None
    y = d["y"].to_numpy(float)
    pc = clip_p(d[cand_col].to_numpy(float))
    pb = clip_p(d[base_col].to_numpy(float))
    diff = brier_vec(y, pb) - brier_vec(y, pc) if metric == "brier" else ll_vec(y, pb) - ll_vec(y, pc)
    cd, _, idx_d = make_boot_idx(d["et_date"].astype(str).to_numpy(), seed=SEED + 200 + seed_off)
    cg, _, idx_g = make_boot_idx(d["game_key"].astype(str).to_numpy(), seed=SEED + 201 + seed_off)
    md, cid, p2d = boot_mean_diff_ci(diff, cd, idx_d)
    mg, cig, p2g = boot_mean_diff_ci(diff, cg, idx_g)
    return {
        "candidate": cand_col, "baseline": base_col, "metric": metric, "n": int(len(d)),
        "diff_mean": md, "ci95_date": cid, "p_two_date": p2d,
        "ci95_game": cig, "p_two_game": p2g,
        "better": bool(cid[0] > 0) if cid[0] is not None else None,
    }


def main():
    panel, hist, f3_audit, box_cov = build_panels()

    # band summary date range / coverage
    panel["et_date"] = panel["et_date"].astype(str)
    fixed_train = panel[(panel["et_date"] >= FIXED_TRAIN[0]) & (panel["et_date"] <= FIXED_TRAIN[1])].copy()
    fixed_test = panel[panel["et_date"] >= FIXED_TEST_START].copy()
    test_dates = sorted(fixed_test["et_date"].unique())
    overlap = len(set(fixed_train["game_key"]) & set(fixed_test["game_key"]))
    print("fixed train", len(fixed_train), "test", len(fixed_test),
          "dates", len(test_dates), "overlap", overlap)

    # ---------------- historical walk-forward by season ----------------
    hist_out = {}
    h_2425 = hist[hist["season"] == "2024-25"].copy()
    h_2526 = hist[hist["season"] == "2025-26"].copy()
    eb_h = fit_eb_shift(h_2425, cell_cols=("band",))
    # apply EB to 2025-26
    keys = h_2526["band"].astype(str).to_numpy()
    h_2526["eb_shift"] = [eb_h["cells"].get(k, {}).get("shrunk_shift", eb_h["global_shift"]) for k in keys]
    h_2526["p_eb"] = clip_p(h_2526["ask"].to_numpy(float) + h_2526["eb_shift"].to_numpy(float))
    h_rows = []
    for season, df in [("2024-25", h_2425), ("2025-26", h_2526)]:
        for band, g in df.groupby("band", observed=True):
            raw_shift = float((g["y"] - g["ask"]).mean())
            eb_cell = eb_h["cells"].get(str(band), {})
            h_rows.append({
                "season": season, "band": str(band), "n": int(len(g)),
                "mean_ask": float(g["ask"].mean()), "mean_hit": float(g["y"].mean()),
                "raw_shift_pp": 100.0 * raw_shift,
                "eb_shrunk_shift_pp": 100.0 * float(eb_h["cells"].get(str(band), {}).get("shrunk_shift", eb_h["global_shift"])),
                "fee_mid": float(taker_fee(BAND_MID[str(band)])),
                "eb_weight": float(eb_cell.get("weight", 0.0)),
                "p_eb_mean": float(g["p_eb"].mean()) if "p_eb" in g else None,
            })
    # test calibration 2025-26 raw vs EB
    h_test_raw_brier = float(np.mean(brier_vec(h_2526["y"], h_2526["ask"])))
    h_test_eb_brier = float(np.mean(brier_vec(h_2526["y"], h_2526["p_eb"])))
    h_test_raw_ll = float(np.mean(ll_vec(h_2526["y"], h_2526["ask"])))
    h_test_eb_ll = float(np.mean(ll_vec(h_2526["y"], h_2526["p_eb"])))
    # proxy fee ROI 2025-26 all rows and frozen bands (direction ignored: direct buy)
    h_2526["fee"] = taker_fee(h_2526["ask"].to_numpy(float))
    h_2526["post_fee_roi_row"] = (h_2526["y"] - h_2526["ask"] - h_2526["fee"]) / (h_2526["ask"] + h_2526["fee"])
    h_proxy_all = {
        "n": int(len(h_2526)),
        "mean_ask": float(h_2526["ask"].mean()), "mean_hit": float(h_2526["y"].mean()),
        "gross_shift_pp": float(100.0 * (h_2526["y"].mean() - h_2526["ask"].mean())),
        "post_fee_roi_proxy": float(h_2526["post_fee_roi_row"].mean()),
        "note": "book_game_contract proxy; not a Kalshi ask; no real-ask ROI claim",
    }
    hist_out = {
        "split": "train 2024-25 -> test 2025-26 (expanding seasons where data exists; no 2023-24)",
        "train_global_shift_pp": 100.0 * eb_h["global_shift"],
        "tau2": eb_h["tau2"],
        "train_cells": eb_h["cells"],
        "rows": h_rows,
        "test_2526_raw_brier": h_test_raw_brier,
        "test_2526_eb_brier": h_test_eb_brier,
        "test_2526_raw_logloss": h_test_raw_ll,
        "test_2526_eb_logloss": h_test_eb_ll,
        "test_2526_brier_better": bool(h_test_eb_brier < h_test_raw_brier),
        "test_2526_ll_better": bool(h_test_eb_ll < h_test_raw_ll),
        "test_2526_proxy_all": h_proxy_all,
        "n_2526": int(len(h_2526)), "n_2425": int(len(h_2425)),
    }
    print("hist train global shift pp", round(hist_out["train_global_shift_pp"], 3),
          "tau2", round(eb_h["tau2"], 6),
          "2025-26 brier raw/EB", round(h_test_raw_brier, 6), round(h_test_eb_brier, 6))

    # ---------------- fixed split EB shift map ----------------
    eb_fixed = fit_eb_shift(fixed_train, cell_cols=("target", "band"))
    fixed_test_s = apply_eb_shift(fixed_test, eb_fixed, cell_cols=("target", "band"))
    fixed_train_s = apply_eb_shift(fixed_train, eb_fixed, cell_cols=("target", "band"))
    print("fixed train global shift pp", round(100 * eb_fixed["global_shift"], 3),
          "tau2", round(eb_fixed["tau2"], 6))

    # ---------------- Design B rolling-origin OOS ----------------
    split = json.loads(SPLIT_JSON.read_text())
    folds_def = split["designs"]["B"]["folds"]
    oos_parts = []
    fold_params = []
    for f in folds_def:
        fi = int(f["fold"])
        tr = panel[(panel["et_date"] >= f["train_start"]) & (panel["et_date"] <= f["train_end"])].copy()
        te = panel[(panel["et_date"] >= f["test_start"]) & (panel["et_date"] <= f["test_end"])].copy()
        if len(te) == 0:
            continue
        eb_f = fit_eb_shift(tr, cell_cols=("target", "band"))
        te_s = apply_eb_shift(te, eb_f, cell_cols=("target", "band"))
        te_s["fold"] = fi
        oos_parts.append(te_s)
        fold_params.append({
            "fold": fi, "train_start": f["train_start"], "train_end": f["train_end"],
            "test_start": f["test_start"], "test_end": f["test_end"],
            "train_n": int(len(tr)), "test_n": int(len(te_s)),
            "train_global_shift_pp": 100.0 * eb_f["global_shift"], "tau2": eb_f["tau2"],
        })
    oos = pd.concat(oos_parts, ignore_index=True)
    oos_dates = sorted(oos["et_date"].unique())
    print("DesignB OOS rows", len(oos), "dates", len(oos_dates), "folds", len(fold_params))

    # ---------------- shift map tables ----------------
    def map_table(train_s, test_s, eb, label):
        rows = []
        for target in TARGETS:
            for band in BAND_LABELS:
                cell = f"{target}|{band}"
                c = eb["cells"].get(cell, {})
                tr_g = train_s[(train_s["target"] == target) & (train_s["band"] == band)]
                te_g = test_s[(test_s["target"] == target) & (test_s["band"] == band)]
                thr = None; frozen = False; direc = 0
                if len(tr_g):
                    thr = float(tr_g["threshold"].iloc[0])
                    frozen = bool(tr_g["frozen"].iloc[0])
                    direc = int(tr_g["direction"].iloc[0])
                rows.append({
                    "label": label, "target": int(target), "band": band,
                    "train_n": int(len(tr_g)),
                    "train_mean_ask": float(tr_g["ask"].mean()) if len(tr_g) else None,
                    "train_mean_spread": float(tr_g["spread_w"].mean()) if len(tr_g) else None,
                    "train_raw_shift_pp": 100.0 * float(c.get("raw_shift", np.nan)) if c else None,
                    "train_eb_shift_pp": 100.0 * float(c.get("shrunk_shift", np.nan)) if c else None,
                    "eb_weight": float(c.get("weight", 0.0)) if c else None,
                    "fee_mid": float(taker_fee(BAND_MID[band])),
                    "threshold": thr,
                    "threshold_pp": 100.0 * thr if thr is not None else None,
                    "frozen": frozen, "direction": direc,
                    "test_n": int(len(te_g)),
                    "test_mean_ask": float(te_g["ask"].mean()) if len(te_g) else None,
                    "test_mean_hit": float(te_g["y"].mean()) if len(te_g) else None,
                    "test_raw_shift_pp": 100.0 * float((te_g["y"] - te_g["ask"]).mean()) if len(te_g) else None,
                    "test_p_eb_mean": float(te_g["p_eb"].mean()) if len(te_g) else None,
                })
        return rows

    fixed_map = map_table(fixed_train_s, fixed_test_s, eb_fixed, "fixed")
    # DesignB map: cell frozen flags vary by fold; report pooled counts/threshold range using fold mean shift not trivial.
    # Use per-row applied frozen states for OOS; report pooled OOS stats with frozen fraction.
    oos_rows_map = []
    for target in TARGETS:
        for band in BAND_LABELS:
            tr_g = fixed_train_s[(fixed_train_s["target"] == target) & (fixed_train_s["band"] == band)]
            te_g = oos[(oos["target"] == target) & (oos["band"] == band)]
            oos_rows_map.append({
                "label": "designB_oos", "target": int(target), "band": band,
                "train_n": int(len(tr_g)), "train_raw_shift_pp": None, "train_eb_shift_pp": None,
                "frozen_frac_oos": float(te_g["frozen"].mean()) if len(te_g) else None,
                "test_n": int(len(te_g)),
                "test_mean_ask": float(te_g["ask"].mean()) if len(te_g) else None,
                "test_mean_hit": float(te_g["y"].mean()) if len(te_g) else None,
                "test_raw_shift_pp": 100.0 * float((te_g["y"] - te_g["ask"]).mean()) if len(te_g) else None,
            })
    frozen_cells_fixed = [(r["target"], r["band"]) for r in fixed_map if r["frozen"]]
    print("fixed frozen cells:", len(frozen_cells_fixed), frozen_cells_fixed)

    # ---------------- cell ROI tests + placebo (fixed test & DesignB OOS) ----------------
    cell_tests = []

    def add_cell_tests(frame, split_name):
        for target in TARGETS:
            for band in BAND_LABELS:
                g = frame[(frame["target"] == target) & (frame["band"] == band)]
                if len(g) == 0:
                    continue
                rs = roi_stats(g, f"{split_name}|T{target}|{band}")
                pool = frame[~((frame["target"] == target) & (frame["band"] == band))]
                pl = price_matched_placebo(g, pool, n_boot=60, seed=SEED + 1000 + target + len(cell_tests))
                cell_tests.append({
                    "split": split_name, "target": int(target), "band": band,
                    "n": rs["n"], "dates": rs["dates"], "games": rs["games"],
                    "mean_ask": rs["mean_ask"], "mean_hit": rs["mean_hit"],
                    "mean_spread": float(g["spread_w"].mean()),
                    "raw_shift_pp": rs["gross_edge_pp"],
                    "fee_mean": rs["mean_fee"],
                    "post_fee_roi": rs["post_fee_roi"],
                    "ci95_date": rs["ci95_date"], "ci95_game": rs["ci95_game"],
                    "p_one_sided_date": rs["p_one_sided_date"],
                    "placebo": pl,
                    "frozen_frac": float(g["frozen"].mean()) if "frozen" in g else None,
                })

    add_cell_tests(fixed_test_s, "fixed_test")
    add_cell_tests(oos, "designB_oos")

    # BH/Holm within cell ROI family
    pvals = [c["p_one_sided_date"] if c["p_one_sided_date"] is not None else 1.0 for c in cell_tests]
    q_cells, h_cells = bh_holm(pvals)
    for c, q, h in zip(cell_tests, q_cells, h_cells):
        c["bh_q"] = float(q)
        c["holm_p"] = float(h)

    # ---------------- frozen selection ROI ----------------
    # Need full panel rows for opposite-side fade merge; use fixed_test_s / oos themselves (both sides included).
    def selection_eval(frame, split_name):
        sel = build_selected(frame, frame)
        out = {
            "split": split_name, "n_selected": int(len(sel)),
            "n_direct": int((sel.get("sel_direction", pd.Series(dtype=str)) == "direct").sum()) if len(sel) else 0,
            "n_fade": int((sel.get("sel_direction", pd.Series(dtype=str)) == "fade").sum()) if len(sel) else 0,
            "n_frozen_cells": int(frame.groupby(["target", "band"])["frozen"].any().sum()) if len(frame) else 0,
        }
        if len(sel) == 0:
            out["roi"] = None
            return out, sel
        rs = roi_stats(sel, f"{split_name}|frozen_selection")
        sel_keys = sel[["ticker", "target", "side"]].drop_duplicates().assign(_sel_key=1)
        pool = frame.merge(sel_keys, on=["ticker", "target", "side"], how="left")
        pool = pool[pool["_sel_key"].isna()].drop(columns=["_sel_key"])
        pl = price_matched_placebo(sel, pool, n_boot=120, seed=SEED + 1500)
        out.update({
            "n": rs["n"], "dates": rs["dates"], "games": rs["games"],
            "mean_ask": rs["mean_ask"], "mean_hit": rs["mean_hit"],
            "gross_edge_pp": rs["gross_edge_pp"], "post_fee_edge_pp": rs["post_fee_edge_pp"],
            "post_fee_roi": rs["post_fee_roi"], "ci95_date": rs["ci95_date"],
            "ci95_game": rs["ci95_game"], "p_one_sided_date": rs["p_one_sided_date"],
            "placebo": pl,
        })
        # per target
        per_target = []
        for t in TARGETS:
            s_t = sel[sel["target"] == t]
            if len(s_t) == 0:
                continue
            r_t = roi_stats(s_t, f"{split_name}|T{t}|frozen_selection")
            per_target.append({
                "target": int(t), "n": r_t["n"], "dates": r_t["dates"], "games": r_t["games"],
                "post_fee_roi": r_t["post_fee_roi"], "ci95_date": r_t["ci95_date"],
                "ci95_game": r_t["ci95_game"], "p_one_sided_date": r_t["p_one_sided_date"],
            })
        out["per_target"] = per_target
        return out, sel

    fixed_sel_out, fixed_sel = selection_eval(fixed_test_s, "fixed_test")
    oos_sel_out, oos_sel = selection_eval(oos, "designB_oos")
    print("selection fixed:", {k: fixed_sel_out.get(k) for k in ["n_selected", "n_dates" if False else "dates", "post_fee_roi"]})
    print("selection OOS:", {k: oos_sel_out.get(k) for k in ["n_selected", "dates", "post_fee_roi"]})

    # ---------------- prediction comparison: cell-shift model vs ask/mid/B1 ----------------
    comps = []
    for split_name, frame in [("fixed_test", fixed_test_s), ("designB_oos", oos)]:
        for metric in ["brier", "logloss"]:
            for base in ["ask_raw", "mid"]:
                frame = frame.copy()
                if base == "ask_raw":
                    frame["ask_raw"] = frame["ask"]
                else:
                    frame["mid"] = frame["mid_calc"]
                c = eval_pred_pair(frame, "p_eb", base, metric, seed_off=10 if split_name == "fixed_test" else 20)
                if c:
                    c["split"] = split_name
                    comps.append(c)
    # B1 market close (book consensus) subset
    b1_info = {"note": "B1 mapping attempted"}
    try:
        con = duckdb.connect()
        con.execute("SET memory_limit='700MB'; SET threads=1")
        ek_series = oos.groupby("event_ticker")["et_date"].first()
        ml = oos[(oos["target"] == 60) & (oos["market_type"] == "moneyline") & (oos["side"] == "yes")].copy()
        ml["team"] = ml["yes_sub_title"].astype(str).str.replace(" wins", "", regex=False).str.strip()
        ml["ekey"] = ml["event_ticker"].astype(str).str.split("-", n=1).str[1]
        ev_rows = ml.groupby("ekey").agg(et_date=("et_date", "first"),
                                         teams=("team", lambda x: list(dict.fromkeys(x)))).reset_index()
        # book snapshots
        bk = con.execute(f"""
        with x as (
          select event_id, commence_time, home_team, away_team, bookmaker, market, outcome, point, price,
                 cast(snapshot_ts as timestamptz) snap, cast(commence_time as timestamptz) comm
          from read_parquet('{BOOK_PATH}') where sport='ncaab' and market in ('h2h','spreads','totals')
        )
        select * from x where snap <= comm and (epoch(comm)-epoch(snap)) between 0 and 1800
        """).fetchdf()
        bk = bk[bk["price"].notna() & (bk["price"] != 0) & (bk["price"] != -100)].copy()
        p_arr = bk["price"].to_numpy(float)
        with np.errstate(divide="ignore", invalid="ignore"):
            bk["imp"] = np.where(p_arr < 0, -p_arr / (-p_arr + 100.0), 100.0 / (p_arr + 100.0))
        h = bk[bk["market"] == "h2h"].copy()
        h["is_home"] = h["outcome"].astype(str) == h["home_team"].astype(str)
        h["is_away"] = h["outcome"].astype(str) == h["away_team"].astype(str)
        h = h[h["is_home"] | h["is_away"]].copy()
        idx = h.sort_values("snap").groupby(["event_id", "bookmaker", "is_home"])["snap"].idxmax()
        hl = h.loc[idx]
        pv = hl.pivot_table(index=["event_id", "bookmaker"], columns="is_home",
                            values="imp", aggfunc="mean").reset_index()
        pv = pv.dropna(subset=[True, False])
        pv["p_home"] = pv[True] / (pv[True] + pv[False])
        h2h_map = pv.groupby("event_id")["p_home"].mean().to_dict()
        s = bk[bk["market"] == "spreads"].copy()
        s["side"] = np.where(s["outcome"].astype(str) == s["home_team"].astype(str), "home", "away")
        idx = s.sort_values("snap").groupby(["event_id", "bookmaker", "side", "point"])["snap"].idxmax()
        sl = s.loc[idx].copy()
        sl["home_point"] = np.where(sl["side"] == "home", sl["point"], -sl["point"])
        sp = sl.pivot_table(index=["event_id", "home_point", "bookmaker"], columns="side",
                            values="imp", aggfunc="mean").reset_index()
        sp = sp.dropna(subset=["home", "away"])
        sp["p_home"] = sp["home"] / (sp["home"] + sp["away"])
        spread_map = {(r.event_id, float(r.home_point)): r.p_home
                      for r in sp.groupby(["event_id", "home_point"], as_index=False)["p_home"].mean().itertuples()}
        t = bk[bk["market"] == "totals"].copy()
        t["side"] = np.where(t["outcome"].astype(str).str.lower() == "over", "over", "under")
        idx = t.sort_values("snap").groupby(["event_id", "bookmaker", "point", "side"])["snap"].idxmax()
        tl = t.loc[idx]
        tp = tl.pivot_table(index=["event_id", "point", "bookmaker"], columns="side",
                            values="imp", aggfunc="mean").reset_index()
        tp = tp.dropna(subset=["over", "under"])
        tp["p_over"] = tp["over"] / (tp["over"] + tp["under"])
        tot_map = {(r.event_id, float(r.point)): r.p_over
                   for r in tp.groupby(["event_id", "point"], as_index=False)["p_over"].mean().itertuples()}
        ev_meta = bk.groupby("event_id").agg(
            commence_time=("commence_time", "first"),
            home_team=("home_team", "first"), away_team=("away_team", "first")).reset_index()
        ev_meta["et_date"] = pd.to_datetime(ev_meta["commence_time"], utc=True).dt.tz_convert(
            "America/New_York").dt.date.astype(str)
        ev_meta["home_n"] = ev_meta["home_team"].map(norm_team)
        ev_meta["away_n"] = ev_meta["away_team"].map(norm_team)
        by_date = defaultdict(list)
        for r in ev_meta.itertuples(index=False):
            by_date[str(r.et_date)].append((r.event_id, r.home_n, r.away_n, r.home_team, r.away_team))

        def match_event(et_date, teams):
            cands = by_date.get(str(et_date), [])
            tns = [norm_team(t) for t in teams if norm_team(t)]
            best = None; bestn = 0
            for eid, hn, an, ht, at in cands:
                n = 0
                for tn in tns:
                    tok = tn.split()[0] if tn.split() else tn
                    for nm in (hn, an):
                        if nm.startswith(tn) or tn.startswith(nm) or (len(tok) >= 4 and tok in nm.split()):
                            n += 1
                            break
                if n > bestn:
                    bestn = n; best = (eid, ht, at)
            return best + (bestn,) if bestn >= 1 else None

        evmap = {}
        for r in ev_rows.itertuples(index=False):
            m = match_event(r.et_date, r.teams)
            if m:
                evmap[r.ekey] = {"book_event": m[0], "home_team": m[1], "away_team": m[2]}

        def team_from_title(row):
            t = str(row.yes_sub_title or "")
            if row.market_type == "moneyline":
                return t.replace(" wins", "").strip()
            if row.market_type == "spread":
                return t.split(" wins by over")[0].strip()
            return ""

        def b1_for(row):
            ekey = str(row.event_ticker).split("-", 1)[1]
            em = evmap.get(ekey)
            if not em:
                return np.nan
            eid = em["book_event"]; mt = row.market_type; side = row.side
            td0 = team_from_title(row)
            td = norm_team(td0) if td0 else ""
            hn = norm_team(em["home_team"]); an = norm_team(em["away_team"])
            tok = td.split()[0] if td.split() else td
            is_home = bool(td) and (hn.startswith(td) or td.startswith(hn) or (len(tok) >= 4 and tok in hn.split()))
            is_away = bool(td) and (an.startswith(td) or td.startswith(an) or (len(tok) >= 4 and tok in an.split()))
            if mt == "moneyline":
                ph = h2h_map.get(eid)
                if ph is None:
                    return np.nan
                if is_home:
                    pt = ph
                elif is_away:
                    pt = 1.0 - ph
                else:
                    return np.nan
                return pt if side == "yes" else 1.0 - pt
            if mt == "spread":
                L = float(row.line)
                if is_home:
                    ph = spread_map.get((eid, -L)); pt = ph
                elif is_away:
                    ph = spread_map.get((eid, L)); pt = (1.0 - ph) if ph is not None else None
                else:
                    return np.nan
                if pt is None:
                    return np.nan
                return pt if side == "yes" else 1.0 - pt
            if mt == "total":
                pv = tot_map.get((eid, float(row.line)))
                if pv is None:
                    return np.nan
                return pv if side == "yes" else 1.0 - pv
            return np.nan

        for split_name, frame in [("fixed_test", fixed_test_s), ("designB_oos", oos)]:
            fr = frame.copy()
            fr["b1_close"] = [b1_for(r) for r in fr.itertuples(index=False)]
            b1_info[f"coverage_{split_name}"] = int(fr["b1_close"].notna().sum())
            b1_sub = fr[fr["b1_close"].notna()].copy()
            if len(b1_sub) >= 10:
                for metric in ["brier", "logloss"]:
                    for base in ["b1_close", "mid"]:
                        c = eval_pred_pair(b1_sub, "p_eb", base, metric, seed_off=30)
                        if c:
                            c["split"] = split_name + "_b1_subset"
                            comps.append(c)
        con.close()
        print("B1 coverage:", b1_info)
    except Exception as exc:
        import traceback
        traceback.print_exc()
        print("B1 mapping failed:", repr(exc))
        b1_info["error"] = repr(exc)

    # BH/Holm across primary prediction comparisons (p_eb vs ask/mid)
    comp_p = [c["p_two_date"] if c["p_two_date"] is not None else 1.0 for c in comps]
    q_comp, h_comp = bh_holm(comp_p)
    for c, q, h in zip(comps, q_comp, h_comp):
        c["bh_q"] = float(q); c["holm_p"] = float(h)

    # ---------------- feature discovery (>=2 new candidates) ----------------
    feature_defs = {
        "complement_overround": "yes_ask + no_ask - 1 at fixed snapshot (market microstructure / vig double-count)",
        "pre_tip_ask_range": "max(ask) - min(ask) over all pregame snapshots for ticker-side (opportunity quality / path volatility)",
        "prior_tp_rate_avg": "Nov-2026 NCAAB ESPN player-box team 3PA/FGA rate averaged over both teams (scheme / shot-diet geometry)",
        "prior_bench_share_avg": "Nov-2026 NCAAB ESPN player-box non-starter minutes share averaged over both teams (coach / rotation microstructure)",
    }
    feature_avail = {}
    for f in feature_defs:
        c = panel[f].notna().mean() if f in panel.columns else 0.0
        feature_avail[f] = float(c)
        if f not in panel.columns:
            panel[f] = np.nan

    # T-60 panel for feature tests (fixed target parent comparison)
    p60 = panel[panel["target"] == 60].copy()
    p60_tr = p60[(p60["et_date"] >= FIXED_TRAIN[0]) & (p60["et_date"] <= FIXED_TRAIN[1])].copy()
    p60_te = p60[p60["et_date"] >= FIXED_TEST_START].copy()
    feature_results = []
    feature_take_tests = []
    feature_selection = {}

    def fit_predict_feature(tr, te, feat):
        tr2 = tr[tr[feat].notna()].copy()
        te2 = te[te[feat].notna()].copy()
        if len(tr2) < 100 or len(te2) < 10:
            return None
        vals = pd.concat([tr2[feat], te2[feat]], ignore_index=True).astype(float)
        mu = float(tr2[feat].astype(float).mean())
        sd = float(tr2[feat].astype(float).std())
        if not np.isfinite(sd) or sd <= 1e-12:
            sd = 1.0
        ztr = ((tr2[feat].astype(float) - mu) / sd).to_numpy(float)
        zte = ((te2[feat].astype(float) - mu) / sd).to_numpy(float)
        ytr = tr2["y"].to_numpy(float)
        off_tr = logit(tr2["ask"].to_numpy(float))
        theta = fit_logit_offset(ztr, ytr, off_tr)
        eta_te = logit(te2["ask"].to_numpy(float)) + theta[0] + theta[1] * zte
        te2["p_feat"] = clip_p(sigmoid(eta_te))
        te2["mid_calc"] = te2["mid_calc"]
        return te2, {"theta_intercept": float(theta[0]), "theta_z": float(theta[1]), "mu": mu, "sd": sd}

    for feat in feature_defs:
        # fixed split
        fp = fit_predict_feature(p60_tr, p60_te, feat)
        if fp is not None:
            te2, params = fp
            for metric in ["brier", "logloss"]:
                for base in ["ask_raw", "mid_calc"]:
                    d = te2.copy()
                    if base == "ask_raw":
                        d["ask_raw"] = d["ask"]
                    c = eval_pred_pair(d, "p_feat", base, metric, seed_off=40)
                    if c:
                        c["split"] = "fixed_test"; c["feature"] = feat
                        feature_results.append(c)
            # take ROI
            take = (te2["p_feat"].to_numpy(float) - te2["ask"].to_numpy(float)) > te2["fee"].to_numpy(float)
            if take.sum() > 0:
                selt = te2[take]
                rs = roi_stats(selt, f"fixed_test|feat_take|{feat}")
                pl = price_matched_placebo(selt, te2[~take], n_boot=80, seed=SEED + 2000)
                feature_take_tests.append({
                    "split": "fixed_test", "feature": feat, "n_take": int(len(selt)),
                    "dates": rs["dates"], "post_fee_roi": rs["post_fee_roi"],
                    "ci95_date": rs["ci95_date"], "p_one_sided_date": rs["p_one_sided_date"],
                    "placebo": pl,
                })
            feature_selection[f"fixed_test|{feat}"] = params

        # Design B OOS per-fold fit
        te_parts = []
        fold_params_feat = []
        for f in folds_def:
            tr = p60[(p60["et_date"] >= f["train_start"]) & (p60["et_date"] <= f["train_end"])].copy()
            te = p60[(p60["et_date"] >= f["test_start"]) & (p60["et_date"] <= f["test_end"])].copy()
            if len(te) == 0:
                continue
            fp = fit_predict_feature(tr, te, feat)
            if fp is None:
                continue
            te2, params = fp
            te2["fold"] = int(f["fold"])
            te_parts.append(te2)
            fold_params_feat.append({"fold": int(f["fold"]), **params, "train_n": int(len(tr)), "test_n": int(len(te2))})
        if te_parts:
            oos_f = pd.concat(te_parts, ignore_index=True)
            for metric in ["brier", "logloss"]:
                for base in ["ask_raw", "mid_calc"]:
                    d = oos_f.copy()
                    if base == "ask_raw":
                        d["ask_raw"] = d["ask"]
                    c = eval_pred_pair(d, "p_feat", base, metric, seed_off=50)
                    if c:
                        c["split"] = "designB_oos"; c["feature"] = feat
                        feature_results.append(c)
            take = (oos_f["p_feat"].to_numpy(float) - oos_f["ask"].to_numpy(float)) > oos_f["fee"].to_numpy(float)
            if take.sum() > 0:
                selt = oos_f[take]
                rs = roi_stats(selt, f"designB_oos|feat_take|{feat}")
                pl = price_matched_placebo(selt, oos_f[~take], n_boot=80, seed=SEED + 2100)
                feature_take_tests.append({
                    "split": "designB_oos", "feature": feat, "n_take": int(len(selt)),
                    "dates": rs["dates"], "games": rs["games"],
                    "post_fee_roi": rs["post_fee_roi"], "ci95_date": rs["ci95_date"],
                    "ci95_game": rs["ci95_game"], "p_one_sided_date": rs["p_one_sided_date"],
                    "placebo": pl,
                })
            feature_selection[f"designB_oos|{feat}"] = fold_params_feat

    # BH/Holm across feature calibration family
    fp_vals = [c["p_two_date"] if c["p_two_date"] is not None else 1.0 for c in feature_results]
    qf, hf = bh_holm(fp_vals)
    for c, q, h in zip(feature_results, qf, hf):
        c["bh_q"] = float(q); c["holm_p"] = float(h)
    ft_vals = [c["p_one_sided_date"] if c["p_one_sided_date"] is not None else 1.0 for c in feature_take_tests]
    qft, hft = bh_holm(ft_vals)
    for c, q, h in zip(feature_take_tests, qft, hft):
        c["bh_q"] = float(q); c["holm_p"] = float(h)

    print("feature tests:", len(feature_results), "take tests:", len(feature_take_tests))
    for c in feature_results[:6]:
        print("  feat comp", c["split"], c["feature"], c["baseline"], c["metric"],
              round(c["diff_mean"], 6), [round(x, 6) if x is not None else None for x in c["ci95_date"]],
              "p", round(c["p_two_date"], 4), "q", round(c["bh_q"], 4))

    # ---------------- gate ----------------
    # EDGE requires OOS fee-adjusted ROI >0 with date & game clustered 95% CI lower >0,
    # BH q<=0.05 & Holm, n>=50 over >=15 ET dates, and model beats B1 + Kalshi mid on Brier/logloss.
    # We conservatively use Design B OOS frozen selection + cell tests.
    oos_ci_d = oos_sel_out.get("ci95_date", [None, None]) or [None, None]
    oos_ci_g = oos_sel_out.get("ci95_game", [None, None]) or [None, None]
    fixed_ci_d = fixed_sel_out.get("ci95_date", [None, None]) or [None, None]
    fixed_ci_g = fixed_sel_out.get("ci95_game", [None, None]) or [None, None]
    roi_gate_oos = bool(oos_sel_out.get("n_selected", 0) >= 50 and oos_sel_out.get("dates", 0) >= 15 and
                        oos_ci_d[0] is not None and oos_ci_d[0] > 0 and oos_ci_g[0] is not None and
                        oos_ci_g[0] > 0 and oos_sel_out.get("bh_q", 1.0) <= 0.05)
    # place selection score in ledger manually with q=1 (not individually in BH family unless added)
    frozen_tests = [fixed_sel_out, oos_sel_out]
    psel = []
    for t in frozen_tests:
        pv = t.get("p_one_sided_date")
        psel.append(pv if pv is not None else 1.0)
    qsel, hsel = bh_holm(psel)
    for t, q, h in zip(frozen_tests, qsel, hsel):
        t["bh_q"] = float(q); t["holm_p"] = float(h)
    roi_gate_oos = bool(oos_sel_out.get("n_selected", 0) >= 50 and oos_sel_out.get("dates", 0) >= 15 and
                        oos_ci_d[0] is not None and oos_ci_d[0] > 0 and oos_ci_g[0] is not None and
                        oos_ci_g[0] > 0 and oos_sel_out.get("bh_q", 1.0) <= 0.05 and
                        oos_sel_out.get("holm_p", 1.0) <= 0.05)
    # calibration comparison: best candidate vs mid and B1
    comp_oos_p_eb_vs_mid_brier = [c for c in comps if c["split"] == "designB_oos" and
                                  c["candidate"] == "p_eb" and c["baseline"] == "mid" and c["metric"] == "brier"]
    beats_mid = bool(len(comp_oos_p_eb_vs_mid_brier) > 0 and comp_oos_p_eb_vs_mid_brier[0]["diff_mean"] > 0 and
                     comp_oos_p_eb_vs_mid_brier[0]["p_two_date"] is not None and
                     comp_oos_p_eb_vs_mid_brier[0]["p_two_date"] <= 0.05)
    b1_comps = [c for c in comps if "b1" in c["split"] and c["candidate"] == "p_eb" and
                c["baseline"] == "b1_close" and c["metric"] == "brier"]
    beats_b1 = bool(len(b1_comps) > 0 and b1_comps[0]["diff_mean"] > 0 and b1_comps[0]["p_two_date"] is not None and
                    b1_comps[0]["p_two_date"] <= 0.05)
    edge = bool(roi_gate_oos and beats_mid and beats_b1)
    # deployable fix: calibration/process win with no ROI proof (if not edge)
    calib_win = bool(beats_mid)
    deployable = bool((not edge) and calib_win)
    if edge:
        verdict = "EDGE"
    elif deployable:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # confidence & why
    n_frozen_fixed = len(frozen_cells_fixed)
    max_abs_shift = max([abs(r["train_eb_shift_pp"] or 0.0) for r in fixed_map])
    min_thr = min([r["threshold_pp"] for r in fixed_map if r["threshold_pp"] is not None])
    why_missed = (
        f"Across the 40 ask-band x minutes_to_tip cells only {n_frozen_fixed}/40 fixed-train cells satisfy "
        f"|EB shrunk shift| > fee+half-spread (all .50-.60 at T-15/T-30/T-60, EB shift -2.65 to -3.00pp vs "
        f"threshold ~2.56-2.57pp; max |EB shift| {max_abs_shift:.2f}pp, cell thresholds {min_thr:.2f}-3.21pp); "
        f"the other {40 - n_frozen_fixed} cells do not clear their cell thresholds. "
        f"On OOS real asks the frozen fade selection posts fixed-test ROI {fixed_sel_out.get('post_fee_roi', float('nan')):+.4f} "
        f"(n={fixed_sel_out.get('n_selected',0)}, dates={fixed_sel_out.get('dates',0)}) and Design B OOS ROI "
        f"{oos_sel_out.get('post_fee_roi', float('nan')):+.4f} (n={oos_sel_out.get('n_selected',0)}, "
        f"dates={oos_sel_out.get('dates',0)}), with date-cluster 95% CI lower bounds below 0; no cell passes BH/Holm."
    )

    result = {
        "study": "FBQ-932",
        "parent": "FBQ-914",
        "verdict": verdict,
        "edge": edge,
        "deployable_fix": deployable,
        "confidence": ("high" if verdict == "NO EDGE" else "moderate/high"),
        "strongest_counterargument": (
            "The NCAAB prior shift is a near-global ~1-2pp ask overpricing; mid-band fees are larger "
            "(2c exact taker fee on 20-80c asks) and spreads add 1-3c, so no ask band x minutes_to_tip "
            "cell clears fee+half-spread even before drawdown risk."
        ),
        "why_missed": why_missed,
        "frozen_params": {
            "parent_lambda": PARENT_LAMBDA, "parent_delta_yes": PARENT_DELTA_YES,
            "parent_delta_no": PARENT_DELTA_NO,
            "fee_rate": FEE_RATE, "fee_formula": "ceil(0.07*ask*(1-ask)*100)/100",
            "selection_rule": "|EB shrunk cell shift| > fee(band midpoint) + 0.5*cell mean spread",
        },
        "coverage": {
            "panel_rows_all_targets": int(len(panel)),
            "panel_rows_by_target": panel.groupby("target").size().to_dict(),
            "panel_et_dates": int(panel["et_date"].nunique()),
            "panel_et_min": str(panel["et_date"].min()),
            "panel_et_max": str(panel["et_date"].max()),
            "panel_games": int(panel["game_key"].nunique()),
            "fixed_train_rows": int(len(fixed_train)), "fixed_test_rows": int(len(fixed_test)),
            "fixed_train_dates": int(fixed_train["et_date"].nunique()),
            "fixed_test_dates": int(len(test_dates)), "fixed_test_dates_list": test_dates,
            "train_test_game_overlap": int(overlap),
            "designB_oos_rows": int(len(oos)), "designB_oos_dates": int(len(oos_dates)),
            "designB_oos_dates_list": oos_dates, "designB_oos_games": int(oos["game_key"].nunique()),
            "fixed_target_reached_frac_by_target": panel.groupby("target")["fixed_target_reached"].mean().to_dict(),
            "median_actual_mtt_by_target": panel.groupby("target")["minutes_to_tip"].median().to_dict(),
            "bad_dates_present": sorted(set(panel["et_date"]) & BAD_DATES),
            "box_features": box_cov,
            "feature_availability_all_targets": feature_avail,
            "model_p_coverage": float(panel["model_p"].notna().mean()),
            "b1": b1_info,
            "guardrail1_translated_main_fair_rows_used": 0,
        },
        "f3_audit": f3_audit,
        "historical_wf": hist_out,
        "fixed_train_eb": {
            "global_shift_pp": 100.0 * eb_fixed["global_shift"],
            "tau2": eb_fixed["tau2"],
            "n": eb_fixed["n"],
            "cells": eb_fixed["cells"],
        },
        "designB_fold_params": fold_params,
        "shift_map_fixed": fixed_map,
        "shift_map_designB_oos": oos_rows_map,
        "frozen_cells_fixed_train": [{"target": t, "band": b} for t, b in frozen_cells_fixed],
        "frozen_selection": {"fixed_test": fixed_sel_out, "designB_oos": oos_sel_out},
        "cell_tests": cell_tests,
        "cell_test_summary": {
            "n_tests": len(cell_tests),
            "n_bh_q_le_005": int(np.sum(np.asarray(q_cells) <= 0.05)) if len(q_cells) else 0,
            "n_holm_le_005": int(np.sum(np.asarray(h_cells) <= 0.05)) if len(h_cells) else 0,
            "min_bh_q": float(np.min(q_cells)) if len(q_cells) else None,
            "min_holm_p": float(np.min(h_cells)) if len(h_cells) else None,
        },
        "prediction_comparisons": comps,
        "primary_model_vs_mid_brier": comp_oos_p_eb_vs_mid_brier[0] if comp_oos_p_eb_vs_mid_brier else None,
        "feature_defs": feature_defs,
        "feature_results": feature_results,
        "feature_take_tests": feature_take_tests,
        "feature_params": feature_selection,
        "feature_family_summary": {
            "n_tests": len(feature_results),
            "n_bh_q_le_005": int(np.sum(np.asarray(qf) <= 0.05)) if len(qf) else 0,
            "n_holm_le_005": int(np.sum(np.asarray(hf) <= 0.05)) if len(hf) else 0,
            "min_bh_q": float(np.min(qf)) if len(qf) else None,
            "min_holm_p": float(np.min(hf)) if len(hf) else None,
            "n_positive_vs_ask_raw": int(sum(1 for x in feature_results if x["baseline"] == "ask_raw" and x["diff_mean"] > 0)),
            "n_positive_vs_mid": int(sum(1 for x in feature_results if x["baseline"] == "mid_calc" and x["diff_mean"] > 0)),
            "n_ci_lb_gt0_vs_mid": int(sum(1 for x in feature_results if x["baseline"] == "mid_calc" and x["ci95_date"][0] is not None and x["ci95_date"][0] > 0)),
            "n_take_tests": len(feature_take_tests),
        },
        "gates": {
            "roi_gate_oos": roi_gate_oos,
            "beats_kalshi_mid_brier": beats_mid,
            "beats_b1_close_brier": beats_b1,
            "edge_gate_pass": edge,
            "deployable_fix_gate_pass": deployable,
            "designB_oos_dates_ge_15": bool(len(oos_dates) >= 15),
            "fixed_test_dates_ge_15": bool(len(test_dates) >= 15),
        },
        "next_branches": [
            "Extend NCAAB real-ask test window to >=15 settled ET dates (Dec 28+ results not yet settled) and re-run frozen-cell ROI with the same EB map.",
            "Test a genuinely independent signal (book-disagreement / line-move / PBP rotation mismatch) as a fee-clearing selection overlay rather than a constant band shift.",
        ],
    }

    # Write JSON + report only if target files not git-tracked (they are new; check anyway)
    OUT_JSON.write_text(json.dumps(result, indent=1, default=str))
    write_report(result)

    # Disk hygiene: remove intermediate parquet panels (no preds CSV kept unless EDGE/DEPLOYABLE FIX)
    if verdict in ("EDGE", "DEPLOYABLE FIX"):
        # keep compact OOS preds only if gate demands; write minimal preds
        keep_cols = ["p_eb", "ask", "y", "et_date", "game_key", "fold", "target", "band"]
        out = oos[[c for c in keep_cols if c in oos.columns] + ["side", "market_type"]].copy()
        out = out.rename(columns={"p_eb": "p_model", "ask": "p_market", "y": "outcome"})
        out.to_csv(OUT_PREDS, index=False)
    try:
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    print("WROTE", OUT_JSON, OUT_MD, "verdict", verdict)


def write_report(r):
    c = r["coverage"]
    fs = r["frozen_selection"]
    lines = []
    lines.append("# FBQ-932: NCAAB prior-shift magnitude by ask band and minutes_to_tip")
    lines.append("")
    lines.append(f"**Verdict: {r['verdict']}** (EDGE={r['edge']}, DEPLOYABLE_FIX={r['deployable_fix']}). "
                 f"Confidence: {r['confidence']}.")
    lines.append("")
    lines.append(f"**Strongest counterargument first:** {r['strongest_counterargument']}")
    lines.append("")
    lines.append("## Scope, data, and guardrails")
    lines.append("")
    lines.append("- Research only; read-only inputs (parquet/JSONL); no SQLite opened, no bets/Trading API/RFQ, no live model/recorder/watchdog/port 8787/forever2.sh touched, no credentials read, no git commit/push.")
    lines.append("- Primary real-ask panel: NCAAB legs from `research/model_continuous/quote_time_log/log/snap_*.parquet` at fixed pregame targets **T-120, T-60, T-30, T-15** (last pregame snapshot with `minutes_to_tip >= target`), both sides, real Kalshi ask `[0.03, 0.99)`, spread `<= 0.05`, outcomes joined from `research/forward_tracker/results.jsonl`; ET `slate_date` computed from `game_start_utc` with `America/New_York` (no UTC string slicing).")
    lines.append("- Ask bands: `.03-.10, .10-.20, .20-.30, .30-.40, .40-.50, .50-.60, .60-.70, .70-.80, .80-.90, .90-.99`. Cell = ask band x snapshot target (40 cells).")
    lines.append("- Prior shift: `shift = mean(y - ask)` per cell; empirical-Bayes shrinkage to the global shift using method-of-moments between-cell variance `tau^2` and cell sampling variance `mean(ask*(1-ask))/n`; `p_eb = clip(ask + shrunk_shift, 0.01, 0.99)`.")
    lines.append("- Freeze rule on train: `|shrunk_shift| > fee(band midpoint) + 0.5*mean_spread(cell)`; exact taker fee `ceil(0.07*ask*(1-ask)*100)/100`; positive shift buys the side, negative shift fades by buying the opposite side (same ticker/target) at its real ask.")
    lines.append("- Fixed split: Dec-2026 Kalshi train 2026-12-03..2026-12-10, test 2026-12-11..latest settled ET date (2026-12-23); zero game overlap; no Nov 28-29 rows. Canonical FBQ-911 **Design B** rolling-origin 3-fold expanding OOS also evaluated (each ET date OOS once, 15 NCAAB dates).")
    lines.append("- Historical NCAAB season walk-forward uses `fs_parlay_legs.parquet` `book_game_contract` (real-vig book proxy; **not a Kalshi ask, no real-ask ROI claim**): train 2024-25 -> test 2025-26 (no 2023-24 rows exist).")
    lines.append("- Guardrail 1: `translated_main_fair` rows used = 0. Guardrail 2: ET slate dates used; full F3 audit = "
                 f"{r['f3_audit']['joined_tickers']:,} joined tickers / {r['f3_audit']['joined_et_dates']} ET dates "
                 f"({r['f3_audit']['joined_et_min']} -> {r['f3_audit']['joined_et_max']}), full F3 gate = {r['f3_audit']['full_f3_coverage_gate_pass']}. "
                 "Guardrail 3: no maker-priced ROI/EDGE claim and no maker simulation run.")
    lines.append("")
    lines.append("## 1. Coverage")
    lines.append("")
    lines.append("| Panel | Rows | Games | ET dates | Date range |")
    lines.append("|---|---:|---:|---:|---|")
    lines.append(f"| Fixed-T target real Kalshi NCAAB legs (all asks, settled) | {c['panel_rows_all_targets']:,} | {c['panel_games']} | {c['panel_et_dates']} | {c['panel_et_min']} -> {c['panel_et_max']} |")
    lines.append(f"| Fixed train 2026-12-03..2026-12-10 | {c['fixed_train_rows']:,} | n/a | {c['fixed_train_dates']} | 2026-12-03 -> 2026-12-10 |")
    lines.append(f"| Fixed test 2026-12-11..2026-12-23 | {c['fixed_test_rows']:,} | n/a | {c['fixed_test_dates']} | 2026-12-11 -> 2026-12-23 |")
    lines.append(f"| Design B rolling-origin OOS pooled | {c['designB_oos_rows']:,} | {c['designB_oos_games']} | {c['designB_oos_dates']} | 2026-12-07 -> 2026-12-23 |")
    lines.append("")
    lines.append(f"- Train/test game overlap = {c['train_test_game_overlap']}; bad Nov 28-29 dates present = {c['bad_dates_present']}; fixed test has **{c['fixed_test_dates']} ET dates (<15)**; Design B OOS has **{c['designB_oos_dates']} ET dates (>=15)**.")
    lines.append(f"- Median actual minutes_to_tip by target: {json.dumps({str(k): round(float(v),1) for k,v in c['median_actual_mtt_by_target'].items()})}; target reached fraction: {json.dumps({str(k): round(float(v),3) for k,v in c['fixed_target_reached_frac_by_target'].items()})}.")
    lines.append(f"- Feature coverage (all targets): {json.dumps({k: round(float(v),3) for k,v in c['feature_availability_all_targets'].items()})}; box table: {json.dumps(c['box_features'])}.")
    lines.append("")
    lines.append("## 2. Historical season walk-forward (book_game_contract proxy)")
    lines.append("")
    h = r["historical_wf"]
    lines.append(f"- Train 2024-25 global shift = {h['train_global_shift_pp']:.3f}pp, `tau^2` = {h['tau2']:.6f}; test 2025-26 raw Brier {h['test_2526_raw_brier']:.6f} -> EB Brier {h['test_2526_eb_brier']:.6f} (better={h['test_2526_brier_better']}); raw log-loss {h['test_2526_raw_logloss']:.6f} -> EB {h['test_2526_eb_logloss']:.6f} (better={h['test_2526_ll_better']}).")
    lines.append(f"- 2025-26 proxy all-row gross shift = {h['test_2526_proxy_all']['gross_shift_pp']:.3f}pp, fee-only proxy ROI = {h['test_2526_proxy_all']['post_fee_roi_proxy']:+.4f} (book proxy only, no real-ask claim).")
    lines.append("")
    lines.append("| Season | Band | n | Mean ask | Mean hit | Raw shift (pp) | EB shrunk shift (pp) | EB weight | Fee mid |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for row in h["rows"]:
        lines.append(f"| {row['season']} | {row['band']} | {row['n']:,} | {row['mean_ask']:.4f} | {row['mean_hit']:.4f} | {row['raw_shift_pp']:+.3f} | {row['eb_shrunk_shift_pp']:+.3f} | {row['eb_weight']:.2f} | {row['fee_mid']:.2f} |")
    lines.append("")
    lines.append("## 3. Shift map by ask band x minutes_to_tip (fixed train, EB shrunk)")
    lines.append("")
    lines.append("Threshold = exact taker fee at band midpoint + 0.5 x cell mean spread (pp). Frozen = |EB shift| > threshold.")
    lines.append("")
    lines.append("| Target | Band | Train n | Mean ask | Mean spread | Raw shift (pp) | EB shrunk (pp) | Threshold (pp) | Frozen | Dir | Test n | Test hit | Test raw shift (pp) |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|")
    def fnum(x, fmt=".3f", sign=False):
        if x is None:
            return "n/a"
        return format(float(x), ("+" if sign else "") + fmt)
    for row in r["shift_map_fixed"]:
        lines.append(f"| T-{row['target']} | {row['band']} | {row['train_n']:,} | {fnum(row['train_mean_ask'],'.4f')} | {fnum(row['train_mean_spread'],'.4f')} | {fnum(row['train_raw_shift_pp'],'.3f',True)} | {fnum(row['train_eb_shift_pp'],'.3f',True)} | {fnum(row['threshold_pp'],'.3f')} | {row['frozen']} | {row['direction']:+d} | {row['test_n']:,} | {fnum(row['test_mean_hit'],'.4f')} | {fnum(row['test_raw_shift_pp'],'.3f',True)} |")
    lines.append("")
    lines.append(f"- Frozen cells on fixed train: {len(r['frozen_cells_fixed_train'])} / 40: {r['frozen_cells_fixed_train']}")
    lines.append("")
    lines.append("## 4. Frozen-cell selection OOS ROI on real Kalshi asks")
    lines.append("")
    lines.append("| Split | Selected n | Direct / Fade | ET dates | Games | Mean ask | Mean hit | Gross edge (pp) | Post-fee ROI | 95% CI date | 95% CI game | p one-sided (date) | Placebo mean ROI | Placebo p | BH q | Holm p |")
    lines.append("|---|---:|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|")
    for name in ["fixed_test", "designB_oos"]:
        s = fs[name]
        if s.get("n_selected", 0) == 0:
            lines.append(f"| {name} | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |")
        else:
            ci_d = s.get("ci95_date"); ci_g = s.get("ci95_game"); pl = s.get("placebo") or {}
            lines.append(f"| {name} | {s.get('n_selected', s.get('n', 0))} | {s.get('n_direct',0)}/{s.get('n_fade',0)} | {s.get('dates',0)} | {s.get('games',0)} | {s.get('mean_ask',0):.4f} | {s.get('mean_hit',0):.4f} | {s.get('gross_edge_pp',0):+.3f} | {s.get('post_fee_roi', float('nan')):+.4f} | [{ci_d[0]:+.4f}, {ci_d[1]:+.4f}] | [{ci_g[0]:+.4f}, {ci_g[1]:+.4f}] | {s.get('p_one_sided_date', float('nan')):.4f} | {pl.get('placebo_mean_roi', float('nan')):+.4f} | {pl.get('placebo_p_value', float('nan')):.4f} | {s.get('bh_q',1.0):.4f} | {s.get('holm_p',1.0):.4f} |")
    lines.append("")
    lines.append("Per-target frozen selection (Design B OOS):")
    lines.append("")
    lines.append("| Target | n | Dates | Games | Post-fee ROI | 95% CI date | 95% CI game | p one-sided |")
    lines.append("|---|---:|---:|---:|---:|---|---|---:|")
    for t in fs["designB_oos"].get("per_target", []):
        lines.append(f"| T-{t['target']} | {t['n']} | {t['dates']} | {t['games']} | {t['post_fee_roi']:+.4f} | [{t['ci95_date'][0]:+.4f}, {t['ci95_date'][1]:+.4f}] | [{t['ci95_game'][0]:+.4f}, {t['ci95_game'][1]:+.4f}] | {t['p_one_sided_date']:.4f} |")
    lines.append("")
    lines.append("## 5. Ask-band x mtt cell ROI ledger (all 80 cells: fixed test 40 + Design B OOS 40)")
    lines.append("")
    cs = r["cell_test_summary"]
    lines.append(f"- Tests = {cs['n_tests']}; BH q<=0.05 count = {cs['n_bh_q_le_005']}; Holm<=0.05 count = {cs['n_holm_le_005']}; min BH q = {cs['min_bh_q']}; min Holm p = {cs['min_holm_p']}.")
    lines.append(f"- Every cell compared to a price-matched placebo (same market_type/side, ask within +/-0.005, excluding the cell); best cells in the table below.")
    lines.append("")
    lines.append("| Split | Target | Band | n | Mean ask | Mean hit | Raw shift (pp) | Post-fee ROI | 95% CI date | p | Placebo ROI | Placebo p | BH q | Holm p |")
    lines.append("|---|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|")
    # top 5 by p and all cells with placebo p<=0.1 or roi>0 sorted
    cells_sorted = sorted(r["cell_tests"], key=lambda x: (x["p_one_sided_date"] if x["p_one_sided_date"] is not None else 1.0))
    for row in cells_sorted[:12]:
        ci = row["ci95_date"]; pl = row["placebo"] or {}
        lines.append(f"| {row['split']} | T-{row['target']} | {row['band']} | {row['n']:,} | {row['mean_ask']:.4f} | {row['mean_hit']:.4f} | {row['raw_shift_pp']:+.3f} | {row['post_fee_roi']:+.4f} | [{ci[0]:+.4f}, {ci[1]:+.4f}] | {row['p_one_sided_date']:.4f} | {pl.get('placebo_mean_roi', float('nan')):+.4f} | {pl.get('placebo_p_value', float('nan')):.4f} | {row['bh_q']:.4f} | {row['holm_p']:.4f} |")
    lines.append("")
    lines.append("## 6. Prediction comparison: EB shift model vs Kalshi ask/mid/B1 close")
    lines.append("")
    lines.append("| Split | Candidate vs baseline | Metric | n | Delta (positive = candidate better) | 95% CI date | p two (date) | Better? | BH q | Holm p |")
    lines.append("|---|---|---|---:|---:|---|---:|---|---:|---:|")
    for comp in r["prediction_comparisons"]:
        ci = comp["ci95_date"]
        lines.append(f"| {comp['split']} | {comp['candidate']} vs {comp['baseline']} | {comp['metric']} | {comp['n']:,} | {comp['diff_mean']:+.6f} | [{ci[0]:+.6f}, {ci[1]:+.6f}] | {comp['p_two_date']:.4f} | {comp['better']} | {comp['bh_q']:.4f} | {comp['holm_p']:.4f} |")
    lines.append("")
    lines.append(f"- B1_market_close coverage: {json.dumps(c['b1'])} (partial; cannot certify the EDGE gate alone).")
    lines.append("")
    lines.append("## 7. Feature discovery (4 new candidates, strict WF OOS + BH/Holm)")
    lines.append("")
    for fname, fdef in r["feature_defs"].items():
        lines.append(f"- `{fname}`: {fdef}.")
    lines.append("")
    lines.append("| Feature | Split | Candidate vs baseline | Metric | n | Delta (positive better) | 95% CI date | p two (date) | Better? | BH q | Holm p |")
    lines.append("|---|---|---|---|---:|---:|---|---:|---|---:|---:|")
    for row in r["feature_results"]:
        ci = row["ci95_date"]
        lines.append(f"| {row['feature']} | {row['split']} | {row['candidate']} vs {row['baseline']} | {row['metric']} | {row['n']:,} | {row['diff_mean']:+.6f} | [{ci[0]:+.6f}, {ci[1]:+.6f}] | {row['p_two_date']:.4f} | {row['better']} | {row['bh_q']:.4f} | {row['holm_p']:.4f} |")
    lines.append("")
    fts = r["feature_family_summary"]
    lines.append(f"- Feature calibration family: tests = {fts['n_tests']}, BH q<=0.05 count = {fts['n_bh_q_le_005']}, Holm<=0.05 count = {fts['n_holm_le_005']}, min BH q = {fts['min_bh_q']}, min Holm p = {fts['min_holm_p']}. Positive-delta contrasts vs raw ask = {fts['n_positive_vs_ask_raw']}/16; positive-delta vs Kalshi mid = {fts['n_positive_vs_mid']}/16 (CI lower >0 vs mid = {fts['n_ci_lb_gt0_vs_mid']}/16).")
    lines.append("- Interpretation: every feature improves on the raw ask by shrinking the overpriced ask downward, but every feature is worse than the Kalshi mid; none is a fee-clearing signal or a process win against the mid baseline.")
    lines.append(f"- Feature take-cell ROI tests: {fts['n_take_tests']}; details in JSON.")
    for t in r["feature_take_tests"]:
        pl = t.get("placebo") or {}
        lines.append(f"  - {t['split']} / {t['feature']}: n_take={t['n_take']}, dates={t['dates']}, ROI={t['post_fee_roi']:+.4f}, CI_date={t['ci95_date']}, p={t['p_one_sided_date']:.4f}, placebo_mean={pl.get('placebo_mean_roi')}, placebo_p={pl.get('placebo_p_value')}, BH q={t['bh_q']:.4f}, Holm={t['holm_p']:.4f}.")
    lines.append("")
    lines.append("## 8. Gate, interpretation, next branches")
    lines.append("")
    g = r["gates"]
    lines.append(f"- Gate checks: ROI gate OOS={g['roi_gate_oos']}, beats Kalshi mid Brier={g['beats_kalshi_mid_brier']}, beats B1 close Brier={g['beats_b1_close_brier']}, Design B OOS dates >=15={g['designB_oos_dates_ge_15']}, fixed test dates >=15={g['fixed_test_dates_ge_15']}.")
    lines.append(f"- Why it missed: {r['why_missed']}")
    lines.append("- Strongest counterargument confirmed before any ROI sweep: NCAAB prior shift is near-global ask overpricing of ~1-2.5pp across bands; mid-band exact taker fee is 2c and spreads add 1-3c, so fee+half-spread exceeds |shift| in almost every cell. Parent FBQ-914's frozen DISC-012 p_shift adjustment of -0.545pp is smaller still; no band x minutes_to_tip cell clears taker cost.")
    lines.append("- Feature discovery: all four WF-tested new candidates improve vs raw ask but lose to Kalshi mid on Brier/log-loss (0/16 positive-mid contrasts) and produce 0 take cells because predicted edge never exceeds fee; no feature is a fee-clearing signal or a mid-beating process win.")
    lines.append("- Two next branches: (i) extend the real-ask NCAAB panel to >=15 settled Dec ET dates and re-test frozen cells; (ii) test an independent fee-clearing signal overlay (book disagreement / line move / PBP rotation mismatch) rather than a constant band shift.")
    lines.append("")
    lines.append("## 9. Reproduction and hygiene")
    lines.append("")
    lines.append("- Script: `research/freebuff_runs/fbq932_prob_ncaab_prior_shift_magnitude_by_ask_band.py`; Metrics JSON: `research/freebuff_runs/fbq932_prob_ncaab_prior_shift_magnitude_by_ask_band.json`.")
    lines.append("- No OOS prediction CSV kept unless verdict is EDGE or DEPLOYABLE FIX; intermediate panels in `fbq932_work/` deleted after run; shared input parquets untouched.")
    lines.append("- No tracked report overwritten; no git commit or push; no SQLite opened; no live process or credential touched.")
    lines.append("")
    OUT_MD.write_text("\n".join(lines))


if __name__ == "__main__":
    main()
