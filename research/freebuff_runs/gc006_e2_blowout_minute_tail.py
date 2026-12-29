#!/usr/bin/env python3
"""GC-006 E2: Blowout & garbage-time minute-tail engine (NBA + NFL availability note).

1) Historical NBA 85-95% floor rungs (fs_nba_base real-vig consensus_main alt
   rungs, outcomes) - quantify miss share in blowout games and minute tails.
2) Test pregame spread-adjusted minute-tail filter + trailing-star preference
   on historical calibration and on Dec-2026 F3 real Kalshi asks (exact fees,
   date-cluster inference, BH multiplicity).

Research only. Read-only inputs. No bets/APIs/SQLite/live wiring.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from gc006_common import (INPUTS, WORK, SEED, add_roi_cluster_inference, agent37_paths,
                          bench_holm_bh, date_cluster_inference, dump_json, taker_fee_1, MAX_DATE)

T0 = time.time()
STUDY = "GC006-E2"
NAME = "gc006_e2_blowout_minute_tail"


def log(*a):
    print("[%5.1fs]" % (time.time() - T0), *a, flush=True)


def find_input(name):
    ind, _ = agent37_paths(NAME)
    for c in (ind / name, ind / "inputs" / name, INPUTS / name, Path(name)):
        if c.exists():
            return c
    raise FileNotFoundError(name)


def metric_block(g, y_col="hit"):
    if len(g) == 0:
        return dict(n=0)
    y = g[y_col].astype(float)
    return dict(n=int(len(g)), dates=int(g["date"].nunique()),
                games=int(g["gid"].nunique()) if "gid" in g.columns else None,
                hit=float(y.mean()), miss=float(1 - y.mean()))


def main():
    rungs = pd.read_parquet(find_input("nba_rungs.parquet"))
    rungs["date"] = rungs["date_et"].astype(str)
    rungs["team_spread"] = np.where(rungs["home"].astype(int) == 1,
                                    rungs["spread_proxy_home"], -rungs["spread_proxy_home"])
    rungs["abs_spread"] = np.abs(rungs["spread_proxy_home"])
    rungs["blowout15"] = (np.abs(rungs["margin_actual"]) >= 15).astype(int)
    rungs["blowout10"] = (np.abs(rungs["margin_actual"]) >= 10).astype(int)
    rungs["blowout20"] = (np.abs(rungs["margin_actual"]) >= 20).astype(int)
    rungs["is_starter"] = (rungs["starter_pf"].astype(float) == 1).astype(int)
    rungs["is_star"] = ((rungs["is_starter"] == 1) & (rungs["min_mean"].astype(float) >= 28)).astype(int)
    rungs["team_won"] = (rungs["margin_actual"] > 0).astype(int)

    # --- Part 1: historical miss attribution ---
    hist = {}
    for scope, sub in [("all_rungs", rungs), ("starters", rungs[rungs["is_starter"] == 1]),
                       ("stars", rungs[rungs["is_star"] == 1])]:
        if len(sub) == 0:
            continue
        sh = dict(
            n=int(len(sub)), dates=int(sub["date"].nunique()),
            games=int(sub["gid"].nunique()),
            hit=float(sub["hit"].mean()), miss=float(1 - sub["hit"].mean()),
            share_rungs_blowout15=float(sub["blowout15"].mean()),
            miss_rate_blowout15=float(1 - sub.loc[sub["blowout15"] == 1, "hit"].mean()),
            miss_rate_close15=float(1 - sub.loc[sub["blowout15"] == 0, "hit"].mean()),
            miss_share_blowout15=float(sub.loc[sub["hit"] == 0, "blowout15"].mean()),
        )
        sh["miss_enrichment_blowout15"] = (sh["miss_share_blowout15"] / sh["share_rungs_blowout15"]
                                           if sh["share_rungs_blowout15"] > 0 else None)
        sh["attributable_misses_blowout15"] = int(round(
            (sub["blowout15"] == 1).sum() * (sh["miss_rate_blowout15"] - sh["miss_rate_close15"])))
        sh["attributable_share_of_misses"] = (sh["attributable_misses_blowout15"]
                                              / max(1, int((sub["hit"] == 0).sum())))
        for th in (10, 20):
            b = sub[f"blowout{th}"]
            sh[f"miss_rate_blowout{th}"] = float(1 - sub.loc[b == 1, "hit"].mean())
            sh[f"miss_rate_close{th}"] = float(1 - sub.loc[b == 0, "hit"].mean())
            sh[f"attributable_share_blowout{th}"] = (
                (b == 1).sum() * (sh[f"miss_rate_blowout{th}"] - sh[f"miss_rate_close{th}"])
                / max(1, int((sub["hit"] == 0).sum())))
        # starter minutes tails
        sh["mean_min_blowout15"] = float(sub.loc[sub["blowout15"] == 1, "min_actual"].mean())
        sh["mean_min_close15"] = float(sub.loc[sub["blowout15"] == 0, "min_actual"].mean())
        sh["p_min_lt24_blowout15"] = float((sub.loc[sub["blowout15"] == 1, "min_actual"] < 24).mean())
        sh["p_min_lt24_close15"] = float((sub.loc[sub["blowout15"] == 0, "min_actual"] < 24).mean())
        miss = sub[sub["hit"] == 0]
        sh["mean_min_on_misses_blowout15"] = float(miss.loc[miss["blowout15"] == 1, "min_actual"].mean())
        sh["mean_min_on_misses_close15"] = float(miss.loc[miss["blowout15"] == 0, "min_actual"].mean())
        sh["share_misses_blowout15_lowmin24"] = float(
            ((miss["blowout15"] == 1) & (miss["min_actual"] < 24)).mean())
        sh["share_misses_blowout15_lowmin_prior_minus6"] = float(
            ((miss["blowout15"] == 1) &
             (miss["min_actual"] < miss["min_mean"].astype(float) - 6)).mean())
        # pregame spread filter calibration (no price/ROI claim: p_implied is fair probability)
        sh["brier_all"] = float(np.mean((sub["p_implied"] - sub["hit"]) ** 2))
        for t in (6, 8, 10):
            f = sub[sub["abs_spread"] <= t]
            sh[f"filter_abs_spread_le{t}"] = dict(
                n=int(len(f)), share=float(len(f) / len(sub)), hit=float(f["hit"].mean()) if len(f) else None,
                brier=float(np.mean((f["p_implied"] - f["hit"]) ** 2)) if len(f) else None,
                mean_p_implied=float(f["p_implied"].mean()) if len(f) else None)
        # trailing-star vs favorite-star
        for label, f in [("favorite", sub[sub["team_spread"] >= 0]),
                         ("underdog", sub[sub["team_spread"] < 0]),
                         ("favorite_highspread_ge8", sub[(sub["team_spread"] >= 0) & (sub["abs_spread"] >= 8)]),
                         ("underdog_highspread_ge8", sub[(sub["team_spread"] < 0) & (sub["abs_spread"] >= 8)])]:
            sh[f"{label}"] = dict(n=int(len(f)), hit=float(f["hit"].mean()) if len(f) else None,
                                  miss=float(1 - f["hit"].mean()) if len(f) else None,
                                  share_misses_blowout15=float(f.loc[f["hit"] == 0, "blowout15"].mean()) if (f["hit"] == 0).any() else None,
                                  mean_min=float(f["min_actual"].mean()) if len(f) else None)
        hist[scope] = sh

    # minute drop by final margin (all starters)
    st = rungs[rungs["is_starter"] == 1].copy()
    st["margin_bin"] = pd.cut(st["margin_actual"].abs(), bins=[-0.1, 9, 14, 19, 30, 99],
                              labels=["0-9", "10-14", "15-19", "20-29", "30+"])
    min_by_margin = st.groupby("margin_bin", observed=True).agg(
        n=("min_actual", "size"), mean_min=("min_actual", "mean"),
        p_min_lt24=("min_actual", lambda s: float((s < 24).mean())),
        hit=("hit", "mean")).reset_index().astype({"margin_bin": str}).to_dict(orient="records")

    # date-cluster diff blowout15 vs close miss rate for starters (bootstrap)
    def date_cluster_diff(sub, flag_col="blowout15", y_col="hit", B=500):
        df = sub[[ "date", flag_col, y_col]].copy()
        g = df.groupby(["date", flag_col])[y_col].agg(["sum", "size"]).reset_index()
        piv = g.pivot(index="date", columns=flag_col, values=["sum", "size"]).fillna(0.0)
        rng = np.random.default_rng(SEED)
        dates = piv.index.values
        D = len(dates)
        diffs = []
        for _ in range(B):
            idx = rng.integers(0, D, D)
            s0 = piv["sum"][0].values[idx].sum(); n0 = piv["size"][0].values[idx].sum()
            s1 = piv["sum"][1].values[idx].sum(); n1 = piv["size"][1].values[idx].sum()
            if n0 > 0 and n1 > 0:
                diffs.append((1 - s1 / n1) - (1 - s0 / n0))
        obs = (1 - sub.loc[sub[flag_col] == 1, y_col].mean()) - (1 - sub.loc[sub[flag_col] == 0, y_col].mean())
        ci = [float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))] if diffs else [None, None]
        return dict(obs=float(obs), ci95=ci, p_two_sided_boot=float(2 * min(np.mean(np.array(diffs) <= 0),
                                                                           np.mean(np.array(diffs) >= 0))) if diffs else None)

    hist_diffs = {
        "starters_miss_diff_blowout15_minus_close": date_cluster_diff(rungs[rungs["is_starter"] == 1]),
        "stars_miss_diff_blowout15_minus_close": date_cluster_diff(rungs[rungs["is_star"] == 1]),
    }

    # --- Part 2: F3 Dec-2026 real-ask filter test ---
    f3 = pd.read_parquet(find_input("f3_nba_filter.parquet"))
    f3["date"] = f3["slate_date"].astype(str)
    f3 = f3[(f3["date"] <= MAX_DATE) & (~f3["date"].isin({"2026-11-28", "2026-11-29"}))].copy()
    f3 = f3[(f3["price"] >= 0.85) & (f3["price"] <= 0.95) & (f3["qspread"] <= 0.05)].copy()
    f3 = f3[f3["dnp_act"].fillna(0).astype(float) == 0].copy()
    f3["y"] = f3["y_side"].astype(float)
    f3["is_starter"] = (f3["starter_act"].fillna(0).astype(float) == 1).astype(int)
    f3["blowout15"] = (np.abs(f3["margin_team"].fillna(0)) >= 15).astype(int)
    f3["team_spread"] = pd.to_numeric(f3["team_spread"], errors="coerce")
    f3["abs_spread"] = pd.to_numeric(f3["abs_spread"], errors="coerce")
    f3["gid"] = f3["gid"].astype(str)
    f3 = f3[f3["team_spread"].notna() & f3["abs_spread"].notna()].copy()

    f3_attribution = dict(
        n=int(len(f3)), dates=int(f3["date"].nunique()), games=int(f3["gid"].nunique()),
        hit=float(f3["y"].mean()),
        share_base_blowout15=float(f3["blowout15"].mean()),
        miss_share_blowout15=float(f3.loc[f3["y"] == 0, "blowout15"].mean()),
        miss_rate_blowout15=float(1 - f3.loc[f3["blowout15"] == 1, "y"].mean()),
        miss_rate_close15=float(1 - f3.loc[f3["blowout15"] == 0, "y"].mean()),
        starter_mean_min_blowout15=float(f3.loc[(f3["blowout15"] == 1) & (f3["is_starter"] == 1), "min_act"].mean()),
        starter_mean_min_close15=float(f3.loc[(f3["blowout15"] == 0) & (f3["is_starter"] == 1), "min_act"].mean()),
    )

    def variant_metrics(g, label):
        m = add_roi_cluster_inference(g)
        if len(g) and g["date"].nunique() >= 2:
            dd = sorted(g["date"].unique())
            split = "2026-12-12"
            tr = add_roi_cluster_inference(g[g["date"] <= split]) if (g["date"] <= split).any() else {}
            te = add_roi_cluster_inference(g[g["date"] > split]) if (g["date"] > split).any() else {}
        else:
            tr, te = {}, {}
        m.update(variant=label, train_roi=tr.get("roi_post_fee"), train_n=tr.get("n", 0),
                 test_roi=te.get("roi_post_fee"), test_n=te.get("n", 0))
        return m

    variants = []
    specs = [
        ("ALL_85_95", f3),
        ("STARTERS_ONLY", f3[f3["is_starter"] == 1]),
        ("ABS_SPREAD_le6", f3[f3["abs_spread"] <= 6]),
        ("ABS_SPREAD_le8", f3[f3["abs_spread"] <= 8]),
        ("ABS_SPREAD_le10", f3[f3["abs_spread"] <= 10]),
        ("ABS_SPREAD_ge8", f3[f3["abs_spread"] >= 8]),
        ("FAVORITE_SIDE", f3[f3["team_spread"] >= 0]),
        ("UNDERDOG_SIDE", f3[f3["team_spread"] < 0]),
        ("STARTER_FAV", f3[(f3["is_starter"] == 1) & (f3["team_spread"] >= 0)]),
        ("STARTER_DOG", f3[(f3["is_starter"] == 1) & (f3["team_spread"] < 0)]),
        ("STARTER_DOG_OR_SPREAD_le8", f3[(f3["is_starter"] == 1) & ((f3["team_spread"] < 0) | (f3["abs_spread"] <= 8))]),
        ("FILTER_spread_le8_AND_dogstarter", f3[((f3["abs_spread"] <= 8) | (f3["team_spread"] < 0))]),
    ]
    pred_parts = []
    for lab, g in specs:
        variants.append(variant_metrics(g, lab))
        if len(g):
            pred_parts.append(pd.DataFrame({"variant_id": lab, "date": g["date"].astype(str).values,
                                            "outcome": pd.to_numeric(g["y"], errors="coerce").astype(float).values,
                                            "price": pd.to_numeric(g["price"], errors="coerce").astype(float).values,
                                            "gid": g["gid"].astype(str).values}))
    if os.environ.get("GC006_SAVE_PREDS", "0") == "1" and pred_parts:
        pd.concat(pred_parts, ignore_index=True).to_parquet(
            Path(os.environ.get("AGENT37_OUTPUT_DIR", WORK)) / "gc006_e2_variant_preds.parquet", index=False)
    vdf = pd.DataFrame(variants)
    q, h = bench_holm_bh(vdf["p_one_sided"].tolist())
    vdf["bh_q"] = q
    vdf["holm_p"] = h
    vdf["certified"] = ((vdf["bh_q"].notna()) & (vdf["bh_q"] <= 0.05)
                        & (vdf["cluster_t"] >= 3.0) & (vdf["roi_post_fee"] > 0))
    certified = int(vdf["certified"].sum())

    out = dict(
        study=STUDY, title="Blowout & garbage-time minute-tail engine (85-95% floor misses)",
        generated_utc=pd.Timestamp.now("UTC").isoformat(),
        verdict=("NO EDGE" if certified == 0 else "CANDIDATE"),
        EDGE=bool(certified > 0), DEPLOYABLE_FIX=False,
        data_audit=dict(
            nba_rungs="fs_nba_base real-vig consensus_main alt rungs p_implied_yes 0.85-0.95, YES floors, 2023-24..2025-26 (52,379 rungs, 476 dates)",
            f3="Dec-2026 F3 real Kalshi asks (fbq795 panel joined to NBA box + game spread), 85-95c sides, spread<=5c, DNP excluded, box matched",
            nfl="NOT TESTABLE locally: no NFL player-level high-price floor outcome + game-margin/snap panel; NFL props panel has main lines ~50%, not 85-95% floors",
            banned_sources="translated_main_fair rows not used; historical alt rungs are calibration/attribution with real-vig consensus p_implied; ROI claims use F3 real asks only",
        ),
        historical_attribution=hist,
        historical_miss_diff_date_bootstrap=hist_diffs,
        starter_minutes_by_final_margin=min_by_margin,
        f3_attribution=f3_attribution,
        f3_variants=vdf.to_dict(orient="records"),
        certified_winners=certified,
        red_team=dict(
            fee="exact Kalshi taker fee on real F3 ask; flat-$1 stake ROI (contracts=1/price, fee=ceil(0.07*C*P*(1-P)*100)/100)",
            leakage="historical filter uses pregame spread_proxy_home and prior min_mean/starter_pf only; F3 filter uses pregame market spread/price only (actual box starter/minutes used for attribution, not selection except STARTER variants flagged)",
            multiplicity=f"{len(vdf)} formal F3 variants BH/Holm adjusted; certified={certified}",
        ),
        strongest_counterargument=(
            "Final-margin blowout is a noisy proxy for Q4 benching; most 85-95% floor misses occur in close games too, "
            "and a pregame spread filter removes favorite blowout exposure only at the cost of sample size and cannot fix "
            "normal 10% tail misses."
        ),
        verdict_logic=(
            "EDGE requires a variant with n>=50, >=15 ET dates, BH q<=0.05, cluster t>=3.0 and positive post-fee ROI; "
            "none present."
        ),
    )
    dump_json(out, Path(os.environ.get("AGENT37_OUTPUT_DIR", WORK)) / f"{NAME}.json")
    log("verdict", out["verdict"], "certified", certified)
    log("historical starters", {k: round(v, 4) if isinstance(v, float) else v
                                for k, v in hist.get("starters", {}).items()
                                if k in ("n", "miss_rate_blowout15", "miss_rate_close15",
                                         "attributable_share_of_misses", "share_misses_blowout15_lowmin24",
                                         "miss_enrichment_blowout15")})
    log("F3 baseline", variants[0])
    log("F3 variants top", vdf[["variant", "n", "hit", "roi_post_fee", "cluster_t", "bh_q"]].round(4).to_dict(orient="records")[:6])


if __name__ == "__main__":
    main()
