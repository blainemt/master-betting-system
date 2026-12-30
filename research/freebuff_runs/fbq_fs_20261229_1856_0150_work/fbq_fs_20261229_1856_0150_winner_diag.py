#!/usr/bin/env python3
"""FBQ-FS-20261229-1856-0150 winner diagnostics (Agent37).

Robustness checks for the predeclared gate-passing cell
NBA 1H TEAMTOTAL 85-90 YES | hist1hshare_low:
  - team / date concentration
  - leave-one-team-out, leave-one-date-out, leave-one-game-out ROI ranges
  - feature-definition stability (mean-ratio share vs sum-ratio share)
  - persistence check: correlation of 2025-26 1H share with 2023-26 Q1 share
Also writes the 89-row canonical OOS prediction file (winner_oos_preds.parquet)
for frozen_evaluator / blind_recompute. No new trading variants are selected.
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

IN_DIR = Path(os.environ.get(
    "AGENT37_INPUT_DIR",
    str(Path(__file__).resolve().parent / "inputs"),
))
OUT_DIR = Path(os.environ.get(
    "AGENT37_OUTPUT_DIR",
    str(Path(__file__).resolve().parent / "agent37_out_diag"),
))
OUT_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(IN_DIR))
import period_loader as PL  # noqa: E402

PL.PERIOD_DIR = str(IN_DIR / "periods")
HIST_TEAM = IN_DIR / "hist_team_1h.parquet"
MAX_DATE = "2026-12-26"
TRAIN_END = "2026-11-30"
FOLDS = [
    ("F1", "2026-11-30", "2026-12-01", "2026-12-10"),
    ("F2", "2026-12-10", "2026-12-11", "2026-12-18"),
    ("F3", "2026-12-18", "2026-12-19", "2026-12-26"),
]


def fee1(p):
    p = np.asarray(p, float)
    return np.ceil(np.round(0.07 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def cluster_t(net, cost, groups):
    d = pd.DataFrame({"g": np.asarray(groups), "net": np.asarray(net, float),
                      "cost": np.asarray(cost, float)})
    dg = d.groupby("g").agg(net=("net", "sum"), cost=("cost", "sum"))
    r = (dg["net"] / dg["cost"]).to_numpy(float)
    k = len(r)
    if k < 3 or np.std(r, ddof=1) <= 1e-12:
        return 0.0, 1.0, k
    t = float(np.mean(r) / (np.std(r, ddof=1) / math.sqrt(k)))
    pv = float(stats.t.sf(t, df=k - 1))
    return t, pv, k


def met(g):
    p = g["price"].to_numpy(float)
    y = g["y"].to_numpy(float)
    f = fee1(p)
    net = y - p - f
    cost = p + f
    t, pv, D = cluster_t(net, cost, g["et_date"].to_numpy())
    gt, _, G = cluster_t(net, cost, g["game_key"].to_numpy())
    return dict(
        n=int(len(g)), dates=int(D), games=int(G),
        mean_price=float(p.mean()), hit=float(y.mean()),
        hit_minus_price_pp=float((y.mean() - p.mean()) * 100),
        roi_post_fee=float(net.sum() / cost.sum()),
        t_date=t, p_date=pv, t_game=gt,
        net_sum=float(net.sum()),
    )


def main():
    data_all = PL.load_period_panel()
    assert data_all["et_date"].max() <= MAX_DATE
    df = data_all[data_all["spread"] <= 0.05].copy()
    df["et_date"] = (pd.to_datetime(df["tip_ts"], unit="s", utc=True)
                     .dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d"))
    d = df[(df["sport"] == "NBA") & (df["period"] == "1H")
           & (df["mtype"] == "TEAMTOTAL")].copy()
    legs = d[["ticker", "game_key", "team", "strike", "ask", "bid", "y",
              "et_date", "quote_ts", "tip_ts"]].copy()
    legs["price"] = legs["ask"].astype(float)
    legs["y"] = legs["y"].astype(float)
    legs = legs[(legs["price"] >= 0.85) & (legs["price"] < 0.90)].copy()
    legs["fold"] = ""
    for fid, _, ts, te in FOLDS:
        legs.loc[(legs["et_date"] >= ts) & (legs["et_date"] <= te), "fold"] = fid

    hist = pd.read_parquet(HIST_TEAM)
    legs = legs.merge(hist[["team", "hist_1h_share", "hist_1h_share_sum",
                            "hist_1h_off", "hist_q1_share"]], on="team", how="left")
    legs = legs.dropna(subset=["hist_1h_share"]).copy()

    train = legs[legs["et_date"] <= TRAIN_END]
    thr = float(train["hist_1h_share"].median())
    thr_sum = float(train["hist_1h_share_sum"].median())
    low = legs[legs["hist_1h_share"] < thr].copy()
    low_sum = legs[legs["hist_1h_share_sum"] < thr_sum].copy()
    oos = low[low["fold"] != ""].copy()
    oos_sum = low_sum[low_sum["fold"] != ""].copy()
    tr_low = low[low["et_date"] <= TRAIN_END].copy()

    out = dict(
        threshold_mean_ratio=thr,
        threshold_sum_ratio=thr_sum,
        train_low_n=int(len(tr_low)),
        train_low_hit=float(tr_low["y"].mean()),
        train_low_roi=met(tr_low)["roi_post_fee"] if len(tr_low) else None,
        oos_low=met(oos),
        oos_low_sum_ratio=met(oos_sum),
        fold_rois={},
    )
    for fid, _, ts, te in FOLDS:
        sub = oos[(oos["et_date"] >= ts) & (oos["et_date"] <= te)]
        out["fold_rois"][fid] = met(sub) if len(sub) else None

    # team breakdown (OOS low group)
    tb = []
    for tm, g in oos.groupby("team"):
        m = met(g)
        tb.append(dict(team=tm, n=m["n"], hit=m["hit"], mean_price=m["mean_price"],
                       roi=m["roi_post_fee"], net=m["net_sum"],
                       hist_share=float(g["hist_1h_share"].iloc[0])))
    tb = sorted(tb, key=lambda x: x["net"], reverse=True)
    out["team_breakdown"] = tb
    out["n_teams_low_oos"] = len(tb)
    net_by_team = np.array([x["net"] for x in tb], float)
    tot_net = float(net_by_team.sum())
    out["top1_team_net_share"] = float(net_by_team[0] / tot_net) if tot_net != 0 else None
    out["top3_team_net_share"] = float(net_by_team[:3].sum() / tot_net) if tot_net != 0 else None
    out["n_teams_positive"] = int(sum(1 for x in tb if x["net"] > 0))

    # leave-one-team-out
    lto = []
    for tm in oos["team"].unique():
        sub = oos[oos["team"] != tm]
        m = met(sub)
        lto.append(dict(excluded=tm, n=m["n"], roi=m["roi_post_fee"], t=m["t_date"]))
    lto_sorted = sorted(lto, key=lambda x: x["roi"])
    out["leave_one_team_out_min"] = lto_sorted[0]
    out["leave_one_team_out_max"] = lto_sorted[-1]

    # leave-one-date-out
    ldo = []
    for dt in sorted(oos["et_date"].unique()):
        sub = oos[oos["et_date"] != dt]
        if len(sub) < 30:
            continue
        m = met(sub)
        ldo.append(dict(excluded_date=dt, n=m["n"], roi=m["roi_post_fee"], t=m["t_date"]))
    ldo_sorted = sorted(ldo, key=lambda x: x["roi"])
    out["leave_one_date_out_min"] = ldo_sorted[0] if ldo_sorted else None
    out["leave_one_date_out_max"] = ldo_sorted[-1] if ldo_sorted else None

    # leave-one-game-out (top 5 by net removed? do single exclusion min/max)
    lgo = []
    for gk in oos["game_key"].unique():
        sub = oos[oos["game_key"] != gk]
        if len(sub) < 30:
            continue
        m = met(sub)
        lgo.append(dict(excluded_game=gk, n=m["n"], roi=m["roi_post_fee"]))
    lgo_sorted = sorted(lgo, key=lambda x: x["roi"])
    out["leave_one_game_out_min"] = lgo_sorted[0] if lgo_sorted else None
    out["leave_one_game_out_max"] = lgo_sorted[-1] if lgo_sorted else None

    # feature persistence across teams
    hh = hist.dropna(subset=["hist_1h_share", "hist_q1_share"])
    out["team_feature_persist_spearman"] = float(
        stats.spearmanr(hh["hist_1h_share"], hh["hist_q1_share"]).statistic)
    out["application_n_teams_hist"] = int(len(hist))

    # canonical OOS prediction table for frozen_evaluator / blind_recompute
    p_model = float(tr_low["y"].mean())
    canon = pd.DataFrame({
        "outcome": oos["y"].astype(int).to_numpy(),
        "date": oos["et_date"].astype(str).to_numpy(),
        "p_market": oos["price"].astype(float).to_numpy(),
        "p_model": p_model,
        "price": oos["price"].astype(float).to_numpy(),
        "side_fee_type": "taker",
        "fee_series": "standard",
        "group": oos["game_key"].astype(str).to_numpy(),
        "team": oos["team"].astype(str).to_numpy(),
        "hist_1h_share": oos["hist_1h_share"].astype(float).to_numpy(),
    })
    canon.to_parquet(OUT_DIR / "winner_oos_preds.parquet", index=False)
    out["canonical_rows"] = int(len(canon))
    out["canonical_date_min"] = str(canon["date"].min())
    out["canonical_date_max"] = str(canon["date"].max())
    out["p_model_train_hit"] = p_model

    (OUT_DIR / "winner_diag.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps({k: v for k, v in out.items()
                      if k not in ("team_breakdown",)}, indent=1, default=str))
    print("TEAM_BREAKDOWN:")
    for x in tb:
        print(x)


if __name__ == "__main__":
    main()
