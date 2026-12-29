#!/usr/bin/env python3
"""FBQ-FS-20261228-1733-0021: 1Q/1H early-period mispricing walk-forward study.

Read-only real Kalshi period panel; exact taker fees; ET slate dates <= 2026-12-26.
New predeclared variants: fine price bands, tight-book / quote-lag conditional
microstructure, and near-miss lines with their exact inverse side.
Run on Agent37 Tier 2. No bets, no live code, no protected DBs.
"""
import os
import sys
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

IN_DIR = Path(os.environ["AGENT37_INPUT_DIR"])
OUT_DIR = Path(os.environ["AGENT37_OUTPUT_DIR"])
OUT_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(IN_DIR))
import period_loader as PL  # noqa: E402

PL.PERIOD_DIR = str(IN_DIR / "periods")
STUDY = "FBQ-FS-20261228-1733-0021"

FOLDS = [
    ("F1", "2026-11-30", "2026-12-01", "2026-12-10"),
    ("F2", "2026-12-10", "2026-12-11", "2026-12-18"),
    ("F3", "2026-12-18", "2026-12-19", "2026-12-26"),
]
BANDS = [(0.85, 0.87, "85-87"), (0.87, 0.90, "87-90"),
         (0.90, 0.93, "90-93"), (0.93, 0.95, "93-95")]
EARLY_PERIODS = {"1Q", "1H", "1P"}
SENS_BAND = (0.95, 0.97, "95-97")


def bh(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    if n == 0:
        return []
    order = np.argsort(p)
    ranked = p[order]
    q = np.empty(n)
    running = 1.0
    for i in range(n - 1, -1, -1):
        running = min(running, ranked[i] * n / (i + 1))
        q[i] = min(1.0, running)
    out = np.empty(n)
    out[order] = q
    return out.tolist()


def agg(sub):
    n = int(len(sub))
    if n == 0:
        return None
    p = sub["price"].to_numpy(float)
    y = sub["y"].to_numpy(float)
    fee = PL.kalshi_fee_1(p)
    post = y - p - fee
    cap = p + fee
    roi = float(post.sum() / cap.sum())
    d = pd.DataFrame({"date": sub["et_date"].to_numpy(), "post": post, "cap": cap})
    dg = d.groupby("date").agg(post=("post", "sum"), cap=("cap", "sum"))
    droi = (dg["post"] / dg["cap"]).to_numpy(float)
    D = len(droi)
    if D >= 3 and np.std(droi, ddof=1) > 1e-12:
        t = float(np.mean(droi) / (np.std(droi, ddof=1) / math.sqrt(D)))
        pval = float(stats.t.sf(t, df=D - 1))
        se = float(np.std(droi, ddof=1) / math.sqrt(D))
    else:
        t, pval, se = 0.0, 1.0, float("nan")
    gap = float(np.mean(y - p))
    if D >= 3 and np.std(y - p) > 1e-12:
        gap_se = float(np.std(y - p, ddof=1) / math.sqrt(n))
        gap_z = gap / gap_se if gap_se > 0 else 0.0
    else:
        gap_se, gap_z = float("nan"), 0.0
    return dict(
        n=n, dates=D, games=int(sub["game_key"].nunique()),
        mean_price=float(p.mean()), hit=float(y.mean()),
        hit_minus_price_pp=gap * 100.0, gap_z=gap_z,
        roi_post_fee=roi, cluster_t_date=t, p_one_sided=pval,
        cluster_se=se, brier=float(np.mean((p - y) ** 2)),
        mean_fee=float(fee.mean()),
    )


def band_of(price):
    for lo, hi, lab in BANDS:
        if lo <= price < hi:
            return lab
    if SENS_BAND[0] <= price < SENS_BAND[1]:
        return SENS_BAND[2]
    return None


def main():
    df = PL.load_period_panel()
    checks = dict(
        raw_rows=int(len(df)),
        raw_dates=int(df["et_date"].nunique()),
        date_min=str(df["et_date"].min()),
        date_max=str(df["et_date"].max()),
        max_date_ok=bool(df["et_date"].max() <= "2026-12-26"),
        nov28_29_excluded=bool(not df["et_date"].isin(["2026-11-28", "2026-11-29"]).any()),
        quote_before_tip=bool((df["quote_ts"] < df["tip_ts"]).all()),
        real_book_ok=bool(((df["bid"] > 0) & (df["bid"] <= df["ask"]) & (df["ask"] < 1)).all()),
        unique_tickers=int(df["ticker"].nunique()),
    )
    assert checks["max_date_ok"] and checks["nov28_29_excluded"]
    assert checks["quote_before_tip"] and checks["real_book_ok"]

    df = df[df["spread"] <= 0.05].copy()
    df["spread_tier"] = np.where(df["spread"] <= 0.02, "tight_le2c", "mid_2to5c")
    df["lag_tier"] = np.where(df["lag_min"] <= 180, "near_le180m", "far_gt180m")
    df["is_early"] = df["period"].isin(EARLY_PERIODS)

    frames = []
    for side, price, y in [("YES", df["ask"].to_numpy(float), df["y"].to_numpy(float)),
                           ("NO", 1.0 - df["bid"].to_numpy(float), 1 - df["y"].to_numpy(float))]:
        t = df.copy()
        t["side"] = side
        t["price"] = price
        t["y"] = y
        frames.append(t)
    legs = pd.concat(frames, ignore_index=True)
    legs["band"] = [band_of(x) for x in legs["price"]]
    legs = legs[legs["band"].notna()].copy()
    legs["inverse_side"] = np.where(legs["side"] == "YES", "NO", "YES")
    legs["fold"] = ""
    for fid, _, ts, te in FOLDS:
        legs.loc[(legs["et_date"] >= ts) & (legs["et_date"] <= te), "fold"] = fid
    checks["band_legs"] = int(len(legs))
    checks["band_dates"] = int(legs["et_date"].nunique())
    checks["band_rows_in_folds"] = int((legs["fold"] != "").sum())
    checks["unassigned_before_f1"] = int((legs["fold"] == "").sum())

    # Primary grid: sport x period x mtype x band x side (85-95c)
    prim = legs[legs["band"] != "95-97"].copy()
    grid_specs = [
        ("base", ["sport", "period", "mtype", "band", "side"]),
        ("spread_cond", ["sport", "period", "mtype", "band", "side", "spread_tier"]),
        ("lag_cond", ["sport", "period", "mtype", "band", "side", "lag_tier"]),
    ]
    variants = []
    for fam, keys in grid_specs:
        for gval, g in prim.groupby(keys, dropna=False):
            gv = gval if isinstance(gval, tuple) else (gval,)
            if fam in ("spread_cond", "lag_cond") and not bool(g["is_early"].iloc[0]):
                continue
            name = fam + "|" + "|".join(str(x) for x in gv)
            variants.append((name, fam, list(keys), gv, g))

    def fold_stats(g):
        out = {}
        for fid, tr_end, ts, te in FOLDS:
            tr = agg(g[g["et_date"] <= tr_end])
            te_s = agg(g[(g["et_date"] >= ts) & (g["et_date"] <= te)])
            out[fid] = dict(train_roi=tr["roi_post_fee"] if tr else None,
                            train_t=tr["cluster_t_date"] if tr else None,
                            train_n=tr["n"] if tr else 0,
                            test_roi=te_s["roi_post_fee"] if te_s else None,
                            test_t=te_s["cluster_t_date"] if te_s else None,
                            test_n=te_s["n"] if te_s else 0)
        return out

    records = []
    for name, fam, keys, gv, g in variants:
        if len(g) < 45 or g["et_date"].nunique() < 6:
            continue
        oos = g[g["fold"] != ""]
        if len(oos) < 30 or oos["et_date"].nunique() < 6:
            continue
        full = agg(g)
        te_agg = agg(oos)
        fs = fold_stats(g)
        pos_test_folds = sum(1 for fid, *_ in FOLDS
                             if (fs[fid]["test_roi"] or -1) > 0 and fs[fid]["test_n"] >= 10)
        train_agg = agg(g[g["et_date"] <= FOLDS[-1][1]])
        # train-only near-miss label: positive train ROI, not certified (t<3.0), enough train n
        near_miss = bool(train_agg and train_agg["n"] >= 30 and train_agg["roi_post_fee"] > 0
                         and train_agg["cluster_t_date"] < 3.0)
        rec = dict(variant=name, family=fam, keys=keys,
                   sport=gv[0], period=gv[1], mtype=gv[2], band=gv[3], side=gv[4],
                   spread_tier=(gv[5] if fam == "spread_cond" else ""),
                   lag_tier=(gv[5] if fam == "lag_cond" else ""),
                   is_early=bool(g["is_early"].iloc[0]),
                   full=full, oos=te_agg, train_all=train_agg,
                   folds=fs, pos_test_folds=pos_test_folds,
                   near_miss_train=near_miss)
        records.append(rec)

    # BH over all formal primary variants (OOS date-cluster p-values)
    qs = bh([r["oos"]["p_one_sided"] for r in records])
    for r, q in zip(records, qs):
        r["bh_q_oos"] = float(q)
        r["certified_winner"] = bool(
            q <= 0.05 and r["oos"]["cluster_t_date"] >= 3.0 and r["oos"]["n"] >= 50
            and r["oos"]["dates"] >= 10 and r["oos"]["roi_post_fee"] > 0
            and r["pos_test_folds"] >= 2
            and r["train_all"] and r["train_all"]["roi_post_fee"] > 0
        )
    records.sort(key=lambda r: r["oos"]["roi_post_fee"], reverse=True)

    # Near-miss + exact inverse-side paired evaluation on pooled OOS test rows
    base_idx = {(r["sport"], r["period"], r["mtype"], r["band"], r["side"]): r
                for r in records if r["family"] == "base"}
    near_pairs = []
    for key, r in base_idx.items():
        if not r["near_miss_train"]:
            continue
        inv_key = (key[0], key[1], key[2], key[3], "NO" if key[4] == "YES" else "YES")
        inv = base_idx.get(inv_key)
        if inv is None:
            continue
        sub = legs[(legs["sport"] == key[0]) & (legs["period"] == key[1]) &
                   (legs["mtype"] == key[2]) & (legs["band"] == key[3]) & (legs["fold"] != "")]
        side_a = sub[sub["side"] == key[4]][["et_date", "game_key", "price", "y"]].rename(
            columns={"price": "pa", "y": "ya"})
        side_b = sub[sub["side"] == inv_key[4]][["ticker", "price", "y"]].rename(
            columns={"price": "pb", "y": "yb"})
        a = sub[sub["side"] == key[4]][["ticker", "et_date", "game_key", "price", "y"]].rename(
            columns={"price": "pa", "y": "ya"})
        paired = a.merge(side_b, on="ticker", how="inner")
        fa = PL.kalshi_fee_1(paired["pa"].to_numpy(float))
        fb = PL.kalshi_fee_1(paired["pb"].to_numpy(float))
        diff = ((paired["ya"] - paired["pa"] - fa) / (paired["pa"] + fa)).to_numpy(float) - \
               ((paired["yb"] - paired["pb"] - fb) / (paired["pb"] + fb)).to_numpy(float)
        ddf = pd.DataFrame({"date": paired["et_date"].to_numpy(), "diff": diff})
        dg = ddf.groupby("date")["diff"].mean().to_numpy(float)
        tdiff = float(np.mean(dg) / (np.std(dg, ddof=1) / math.sqrt(len(dg)))) if len(dg) >= 3 and np.std(dg, ddof=1) > 0 else 0.0
        near_pairs.append(dict(
            cell="|".join(map(str, key)), inverse_cell="|".join(map(str, inv_key)),
            near_miss_oos_roi=r["oos"]["roi_post_fee"], near_miss_oos_t=r["oos"]["cluster_t_date"],
            inverse_oos_roi=inv["oos"]["roi_post_fee"], inverse_oos_t=inv["oos"]["cluster_t_date"],
            paired_n=int(len(paired)), paired_roi_diff=float(np.mean(diff)),
            paired_date_t=tdiff, paired_p_one_sided=float(stats.t.sf(tdiff, df=len(dg) - 1)) if len(dg) >= 3 else 1.0,
            early=bool(r["is_early"]),
        ))
    near_pairs.sort(key=lambda x: x["near_miss_oos_roi"], reverse=True)
    if near_pairs:
        nq = bh([x["paired_p_one_sided"] for x in near_pairs])
        for x, q in zip(near_pairs, nq):
            x["paired_bh_q"] = float(q)

    # Calibration reliability on OOS rows
    oos = legs[legs["fold"] != ""].copy()
    cal_rows = []
    for (early, band), g in oos.groupby(["is_early", "band"]):
        m = agg(g)
        if m and m["n"] >= 30:
            cal_rows.append(dict(early=bool(early), band=band, **m))
    cal_by_mtype = []
    for (early, mtype, band), g in oos.groupby(["is_early", "mtype", "band"]):
        m = agg(g)
        if m and m["n"] >= 40:
            cal_by_mtype.append(dict(early=bool(early), mtype=mtype, band=band, **m))

    # MA-01 benchmark reproduction on same walk-forward folds
    bench = legs[(legs["sport"] == "NBA") & (legs["period"] == "1H") &
                 (legs["mtype"] == "TEAMTOTAL") & (legs["side"] == "YES") &
                 (legs["price"] >= 0.85) & (legs["price"] < 0.90)]
    bench_out = dict(all_dates=agg(bench), oos=agg(bench[bench["fold"] != ""]),
                     folds={fid: agg(bench[bench["fold"] == fid]) for fid, *_ in FOLDS})

    # Ledger flat CSV
    ledger_rows = []
    for r in records:
        o, f, t = r["oos"], r["full"], r["train_all"]
        ledger_rows.append(dict(
            study=STUDY, variant=r["variant"], family=r["family"],
            sport=r["sport"], period=r["period"], mtype=r["mtype"],
            band=r["band"], side=r["side"], is_early=r["is_early"],
            n_full=f["n"], dates_full=f["dates"], roi_full=f["roi_post_fee"],
            t_full=f["cluster_t_date"], n_oos=o["n"], dates_oos=o["dates"],
            mean_price_oos=o["mean_price"], hit_oos=o["hit"],
            hit_minus_price_pp_oos=o["hit_minus_price_pp"],
            roi_oos=o["roi_post_fee"], t_oos=o["cluster_t_date"],
            p_oos=o["p_one_sided"], bh_q_oos=r["bh_q_oos"],
            roi_train_all=t["roi_post_fee"] if t else None,
            t_train_all=t["cluster_t_date"] if t else None,
            near_miss_train=r["near_miss_train"],
            pos_test_folds=r["pos_test_folds"],
            certified_winner=r["certified_winner"],
            f1_test_roi=r["folds"]["F1"]["test_roi"], f2_test_roi=r["folds"]["F2"]["test_roi"],
            f3_test_roi=r["folds"]["F3"]["test_roi"],
        ))
    led = pd.DataFrame(ledger_rows)
    led.to_csv(OUT_DIR / "variant_ledger.csv", index=False)

    # Sensitivity 95-97c (outside primary BH)
    sens = []
    for gval, g in legs[legs["band"] == "95-97"].groupby(["sport", "period", "mtype", "side"]):
        if len(g) >= 40:
            m = agg(g[g["fold"] != ""])
            if m:
                sens.append(dict(cell="|".join(map(str, gval)), **m))
    sens.sort(key=lambda x: x["roi_post_fee"], reverse=True)

    out = dict(
        study=STUDY, generated_utc=pd.Timestamp.now(tz="UTC").isoformat(),
        verdict="NO EDGE", edge=False, deployable_fix=False,
        guardrails=dict(
            source="research/strategy_lab/leg_selection_grid_data/periods/snapshots.json + mk_*.json",
            real_asks_only=True, synthetic_ask_used=False, maker_roi_claim=False,
            fee="exact Kalshi taker ceil(0.07*p*(1-p)*100)/100 per contract",
            et_slate_date="close_time UTC -> America/New_York",
            max_date="2026-12-26", excluded_dates=["2026-11-28", "2026-11-29"],
            spread_filter="bid-ask <= 0.05",
            folds=[dict(id=f, train_end=tr, test_start=ts, test_end=te) for f, tr, ts, te in FOLDS],
            primary_bh_family="all base + spread_cond + lag_cond cells (85-95c), OOS date-cluster p-values",
            certification_rule="BH q<=0.05, OOS t>=3, n>=50, dates>=10, OOS ROI>0, >=2 positive folds, positive train ROI",
        ),
        data_checks=checks,
        n_formal_variants=len(records),
        bh_certified_winners=int(sum(1 for r in records if r["certified_winner"])),
        early_variants=int(sum(1 for r in records if r["is_early"])),
        near_miss_train_cells=int(sum(1 for r in records if r["near_miss_train"])),
        top_oos=records[:25],
        top_early_oos=[r for r in records if r["is_early"]][:20],
        top_full=[],
        near_miss_inverse_pairs=near_pairs[:30],
        n_near_miss_inverse_pairs=len(near_pairs),
        calibration_by_band=cal_rows,
        calibration_by_mtype_band=sorted(cal_by_mtype, key=lambda x: x["hit_minus_price_pp"], reverse=True)[:25],
        ma01_benchmark_walkforward=bench_out,
        sensitivity_95_97c=sens[:15],
    )
    out["top_full"] = sorted(records, key=lambda r: r["full"]["roi_post_fee"], reverse=True)[:10]
    if out["bh_certified_winners"] > 0:
        out["verdict"] = "CANDIDATE_EDGE_NEEDS_FORWARD_SHADOW"
        out["edge"] = True
    (OUT_DIR / "result.json").write_text(json.dumps(out, indent=2, default=str))

    lines = ["# Agent37 result summary", "",
             f"Formal variants: {len(records)} | early: {out['early_variants']} | BH winners: {out['bh_certified_winners']}",
             f"Near-miss train cells: {out['near_miss_train_cells']} | inverse pairs: {len(near_pairs)}", "",
             "## Top OOS variants", "| variant | n_oos | dates | price | hit | gap_pp | roi_oos | t | q | pos_folds |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in records[:15]:
        o = r["oos"]
        lines.append(f"| {r['variant']} | {o['n']} | {o['dates']} | {o['mean_price']:.3f} | {o['hit']:.4f} | {o['hit_minus_price_pp']:+.2f} | {o['roi_post_fee']*100:+.2f}% | {o['cluster_t_date']:.2f} | {r['bh_q_oos']:.3g} | {r['pos_test_folds']}/3 |")
    lines += ["", "## Calibration by band (OOS)", "| early | band | n | mean_p | hit | gap_pp | roi | brier |",
              "|---|---|---:|---:|---:|---:|---:|---:|"]
    for c in sorted(cal_rows, key=lambda x: (not x["early"], x["band"])):
        lines.append(f"| {c['early']} | {c['band']} | {c['n']} | {c['mean_price']:.3f} | {c['hit']:.4f} | {c['hit_minus_price_pp']:+.2f} | {c['roi_post_fee']*100:+.2f}% | {c['brier']:.4f} |")
    (OUT_DIR / "summary.md").write_text("\n".join(lines) + "\n")
    print("DONE", out["verdict"], "variants", len(records), "winners", out["bh_certified_winners"],
          "near_miss_pairs", len(near_pairs))
    for r in records[:8]:
        o = r["oos"]
        print(f"  {r['variant']} n={o['n']} roi={o['roi_post_fee']*100:+.2f}% t={o['cluster_t_date']:.2f} q={r['bh_q_oos']:.3g}")


if __name__ == "__main__":
    main()
