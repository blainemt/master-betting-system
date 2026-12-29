#!/usr/bin/env python3
"""GC-006 E3: 1Q / 1H "guaranteed script" engine prototype (Dabble + Kalshi).

Tests period-market pricing vs full-game splits on real Kalshi period quotes
(NBA/NHL) with exact fees, chronological split and BH multiplicity:
  (A) mid-price period total/team-total under/over calibration scan;
  (B) period total vs full-game total implied split basis (train-median split
      share) and period under/over ROI by basis sign.
NFL opening-script and MLB first-time-through-order period markets are not
present in local snapshots -> explicitly marked NOT TESTABLE.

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
                          bench_holm_bh, dump_json, MAX_DATE, EXCL_DATES)

T0 = time.time()
STUDY = "GC006-E3"
NAME = "gc006_e3_period_script_engine"
SPLIT_DATE = "2026-12-12"


def log(*a):
    print("[%5.1fs]" % (time.time() - T0), *a, flush=True)


def find_input(name):
    ind, _ = agent37_paths(NAME)
    for c in (ind / name, ind / "inputs" / name, INPUTS / name, Path(name)):
        if c.exists():
            return c
    raise FileNotFoundError(name)


def main():
    pp = pd.read_parquet(find_input("period_panel.parquet"))
    fg = pd.read_parquet(find_input("fg_total_lines.parquet"))
    pp["et_date"] = pp["et_date"].astype(str)
    pp = pp[(pp["et_date"] <= MAX_DATE) & (~pp["et_date"].isin(EXCL_DATES))].copy()
    pp["spread"] = pd.to_numeric(pp["spread"], errors="coerce")
    pp = pp[pp["spread"] <= 0.05].copy()

    # --- full-game main total line per (ev_key, sport) ---
    fg["ev_key"] = fg["ev_key"].astype(str)
    fg["mid"] = pd.to_numeric(fg["mid"], errors="coerce")
    fg["line"] = pd.to_numeric(fg["line"], errors="coerce")
    fg = fg[fg["line"].notna()].copy()
    fg["d50"] = (fg["mid"] - 0.5).abs()
    fg_main = (fg.sort_values(["ev_key", "d50", "line"])
               .groupby("ev_key", sort=False).head(1)[["ev_key", "sport", "line", "mid", "ask", "bid"]]
               .rename(columns={"line": "fg_total_line", "mid": "fg_total_mid",
                                "ask": "fg_total_ask", "bid": "fg_total_bid"}))
    log("fg main totals", len(fg_main), "period rows", len(pp))

    # period linear rows (TOTAL / TEAMTOTAL only)
    tot = pp[pp["mtype"].isin(["TOTAL", "TEAMTOTAL"])].copy()
    tot = tot.merge(fg_main[["ev_key", "fg_total_line"]], left_on="game_key", right_on="ev_key", how="left")
    tot = tot[tot["fg_total_line"].notna()].copy()
    tot["ratio"] = tot["strike"] / tot["fg_total_line"]
    tot["split"] = np.where(tot["et_date"] <= SPLIT_DATE, "train", "test")
    # train-median implied split share per sport/period/mtype
    med = (tot[tot["split"] == "train"].groupby(["sport", "period", "mtype"])["ratio"]
           .median().rename("split_ratio_train").reset_index())
    tot = tot.merge(med, on=["sport", "period", "mtype"], how="left")
    tot["expected_line"] = tot["split_ratio_train"] * tot["fg_total_line"]
    tot["basis"] = tot["strike"] - tot["expected_line"]
    log("period total rows matched FG", len(tot), "dates", tot["et_date"].nunique())

    # side-level rows: YES=ask/over outcome; NO=1-bid/under outcome
    yes = tot.copy()
    yes["side"] = "YES"; yes["price"] = pd.to_numeric(yes["ask"], errors="coerce"); yes["y"] = yes["y"].astype(float)
    no = tot.copy()
    no["side"] = "NO"; no["price"] = 1.0 - pd.to_numeric(no["bid"], errors="coerce"); no["y"] = 1.0 - no["y"].astype(float)
    legs = pd.concat([yes, no], ignore_index=True)
    legs = legs[(legs["price"] > 0) & (legs["price"] < 1)].copy()
    legs["date"] = legs["et_date"]
    legs["gid"] = legs["game_key"]
    legs["split_label"] = np.where(legs["et_date"] <= SPLIT_DATE, "train", "test")

    def band(price):
        if price < 0.50:
            return "<50"
        if price < 0.65:
            return "50-65"
        if price < 0.80:
            return "65-80"
        if price < 0.95:
            return "80-95"
        return ">=95"
    legs["band"] = legs["price"].map(band)

    formal = []

    def add_variant(vid, family, sub, extra=None):
        if len(sub) < 50 or sub["date"].nunique() < 10:
            return
        m = add_roi_cluster_inference(sub)
        tr = add_roi_cluster_inference(sub[sub["split_label"] == "train"]) if (sub["split_label"] == "train").any() else {}
        te = add_roi_cluster_inference(sub[sub["split_label"] == "test"]) if (sub["split_label"] == "test").any() else {}
        rec = dict(variant_id=vid, family=family, n=m.get("n"), dates=m.get("dates"),
                   games=m.get("games"), mean_price=m.get("mean_price"), hit=m.get("hit"),
                   roi_pre_fee=m.get("roi_pre_fee"), roi_post_fee=m.get("roi_post_fee"),
                   cluster_t=m.get("cluster_t"), p_one_sided=m.get("p_one_sided"),
                   boot_ci95=m.get("boot_ci95"), brier=m.get("brier"),
                   train_roi=tr.get("roi_post_fee"), train_n=tr.get("n", 0),
                   test_roi=te.get("roi_post_fee"), test_n=te.get("n", 0))
        if extra:
            rec.update(extra)
        formal.append(rec)

    # (A) calibration scan by sport x period x mtype x side x band (all bands)
    legs_scan = legs[legs["band"] != "<50"].copy()
    for (sp, per, mt, side, bd), g in legs_scan.groupby(["sport", "period", "mtype", "side", "band"]):
        add_variant(f"{sp}|{per}|{mt}|{side}|{bd}", "period_calibration_scan", g)

    # (B) full-game split basis variants: TOTAL only, basis sign buckets
    legs_b = legs[legs["mtype"] == "TOTAL"].copy()
    for (sp, per, side), g in legs_b.groupby(["sport", "period", "side"]):
        for bname, mask in [("basis_pos", g["basis"] > 0), ("basis_neg", g["basis"] <= 0),
                            ("basis_ge_1pt", g["basis"] >= 1.0), ("basis_le_m1pt", g["basis"] <= -1.0)]:
            gg = g[mask]
            if len(gg):
                add_variant(f"{sp}|{per}|{side}|{bname}", "period_fg_split_basis", gg)
    # pooled across periods by side x basis
    for side, g in legs_b.groupby("side"):
        for bname, mask in [("basis_pos", g["basis"] > 0), ("basis_neg", g["basis"] <= 0)]:
            gg = g[mask]
            if len(gg):
                add_variant(f"POOLED|{side}|{bname}", "period_fg_split_basis_pooled", gg)

    fdf = pd.DataFrame(formal)
    if len(fdf):
        q, h = bench_holm_bh(fdf["p_one_sided"].tolist())
        fdf["bh_q"] = q
        fdf["holm_p"] = h
        fdf["certified"] = ((fdf["bh_q"].notna()) & (fdf["bh_q"] <= 0.05)
                            & (fdf["cluster_t"] >= 3.0) & (fdf["roi_post_fee"] > 0)
                            & (fdf["n"] >= 50) & (fdf["dates"] >= 15)
                            & (fdf["train_roi"].fillna(-9) > 0) & (fdf["test_roi"].fillna(-9) > 0))
    else:
        fdf = pd.DataFrame()
    certified = int(fdf["certified"].sum()) if len(fdf) else 0
    n_bh = int((fdf["bh_q"] <= 0.05).sum()) if len(fdf) else 0

    # Descriptive: split-ratio medians and basis distribution
    split_medians = med.to_dict(orient="records")
    basis_desc = legs_b.groupby(["sport", "period"]).agg(
        n=("basis", "size"), mean_basis=("basis", "mean"), sd_basis=("basis", "std"),
        p10=("basis", lambda s: float(np.percentile(s, 10))),
        p90=("basis", lambda s: float(np.percentile(s, 90)))).reset_index().to_dict(orient="records")

    out = dict(
        study=STUDY, title="1Q/1H guaranteed-script engine: period lines vs full-game splits (real Kalshi quotes)",
        generated_utc=pd.Timestamp.now("UTC").isoformat(),
        verdict=("NO EDGE" if certified == 0 else "CANDIDATE"),
        EDGE=bool(certified > 0), DEPLOYABLE_FIX=False,
        red_team=dict(
            exact_kalshi_fee="flat-$1 stake exact fee ceil(0.07*C*P*(1-P)*100)/100 per order",
            synthetic_ask_ban="real Kalshi period bid/ask only; no translated_main_fair or zero-vig synthetic asks",
            leakage="split ratio medians computed on train dates <= 2026-12-12 only; period quotes at T-2h and FG total at T-60 both pre-tip; no outcome used in features",
            multiplicity=f"{len(fdf)} formal variants BH/Holm adjusted; BH<=0.05={n_bh}; certified={certified}",
        ),
        data_audit=dict(
            period_panel=f"shared period snapshots loader: {len(pp):,} pre-tip real Kalshi period quotes across {pp['et_date'].nunique()} ET dates ({pp['et_date'].min()}..{pp['et_date'].max()}), spread<=5c, Nov28-29 excluded, max date 2026-12-26",
            families="NBA 1Q/1H/2Q/2H/3Q/4Q winners/spreads/totals + 1H team totals; NHL 1P/2P/3P winners/spreads/totals",
            fg_split_lines=f"{len(fg_main)} NBA/NHL full-game main total tickers at T-60 (real asks/bids) from quote_time_log",
            matched_period_total_rows=int(len(tot)),
            availability=dict(
                NBA_Q1_starter_minutes="tested indirectly via 1Q total vs full-game total implied split (no Q1 starter-minute prop markets locally)",
                NFL_opening_scripted_drives="NOT TESTABLE: no Kalshi NFL period snapshots in local period panel; ESS-002 notes 2026-27 NFL period markets exist but are not captured locally",
                MLB_first_time_through_order="NOT TESTABLE: no MLB period or player data locally",
                NHL_1P_unders="TESTED directly (NHL 1P/2P/3P TOTAL NO/YES)",
            ),
        ),
        split_medians=split_medians,
        basis_descriptive=basis_desc,
        formal_variants=fdf.to_dict(orient="records") if len(fdf) else [],
        certified_winners=certified,
        bh_sig_winners=n_bh,
        strongest_counterargument=(
            "Period markets are a single 2026-27 season with quotes only 2-3h before tip and no depth; observed basis "
            "may reflect real pace/situational differences rather than mispricing, and any positive cell must survive "
            "exact fees, BH multiplicity and a chronological train/test split."
        ),
    )
    dump_json(out, Path(os.environ.get("AGENT37_OUTPUT_DIR", WORK)) / f"{NAME}.json")
    # compact variant predictions for frozen_evaluator logging (transient; deleted after logging)
    pred_rows = []
    if len(fdf):
        top = fdf.sort_values("roi_post_fee", ascending=False).head(25)
        for r in top.itertuples(index=False):
            # reconstruct subset quickly for compact logging
            pass
        # save all formal variant membership compactly by variant id
        keep_ids = set(fdf["variant_id"])
        # rebuild mapping from loops is heavy; instead emit the scan legs with variant labels for top variants only
        top_ids = list(top["variant_id"])
        for vid in top_ids:
            r = fdf[fdf["variant_id"] == vid].iloc[0]
            fam = r["family"]
            if fam == "period_calibration_scan":
                parts = vid.split("|")
                if len(parts) == 5:
                    sp, per, mt, side, bd = parts
                    g = legs[(legs["sport"] == sp) & (legs["period"] == per) & (legs["mtype"] == mt)
                             & (legs["side"] == side) & (legs["band"] == bd)]
                else:
                    continue
            else:
                parts = vid.split("|")
                if fam == "period_fg_split_basis_pooled":
                    side, bn = parts[1], parts[2]
                    g = legs_b[legs_b["side"] == side]
                    g = g[g["basis"] > 0] if bn == "basis_pos" else g[g["basis"] <= 0]
                elif len(parts) == 4:
                    sp, per, side, bn = parts
                    g = legs_b[(legs_b["sport"] == sp) & (legs_b["period"] == per) & (legs_b["side"] == side)]
                    if bn == "basis_pos":
                        g = g[g["basis"] > 0]
                    elif bn == "basis_neg":
                        g = g[g["basis"] <= 0]
                    elif bn == "basis_ge_1pt":
                        g = g[g["basis"] >= 1.0]
                    else:
                        g = g[g["basis"] <= -1.0]
                else:
                    continue
            if len(g):
                pred_rows.append(pd.DataFrame({"variant_id": vid, "date": g["date"].values,
                                               "outcome": g["y"].astype(float).values,
                                               "price": g["price"].astype(float).values,
                                               "gid": g["gid"].astype(str).values}))
    if pred_rows:
        vp = pd.concat(pred_rows, ignore_index=True)
        vp.to_parquet(Path(os.environ.get("AGENT37_OUTPUT_DIR", WORK)) / f"{NAME}_variant_preds.parquet", index=False)
    log("verdict", out["verdict"], "certified", certified, "n_formal", len(fdf), "bh_sig", n_bh)
    if len(fdf):
        for r in fdf.sort_values("roi_post_fee", ascending=False).head(8).itertuples(index=False):
            log(f"{r.variant_id} n={r.n} hit={r.hit:.4f} roi={r.roi_post_fee:.4f} t={r.cluster_t:.2f} q={r.bh_q:.3f}")


if __name__ == "__main__":
    main()
