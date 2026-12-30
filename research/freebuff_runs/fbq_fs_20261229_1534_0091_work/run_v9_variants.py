#!/usr/bin/env python3
"""FBQ-FS-20261229-1534-0091 v9 refill - game_lines_spread_total (sport ALL).

Research only. Reads the existing read-only derived entry panel (31,015 rows,
real Kalshi yes/no bid/ask only, ET slate dates <= 2026-12-26; no DB access).
Adds NEW pre-declared variants V219-V263 continuing V01-V218 (all NO EDGE).

New feature-only angles (thresholds fit on ET dates < 2026-12-13 only; only
row counts inspected before any ROI, mask_counts_v9.json):
  1. Calendar/slate: near & weekend (ET Sat/Sun); near & large slate
     (games per ET date >= train median 41.5).
  2. Ladder symmetry: near & spread & both teams have a near spread rung vs
     single-team near spread; near & spread & rung line == game main spread.
  3. Cross-market ratio: main_spread/main_total high/low (train median 0.0544)
     on near spread and near total.
  4. Entry time-of-day: near & game start hour ET < 17 (day games).
  5. Live-vs-historical model disagreement: near & live model - hist model
     >= +0.03 or <= -0.03 (live model valid only NCAAB).
  6. Tight width YES-side per market: near & spread/total & width <= 1c.
  7. Team back-to-back (played previous ET date), near & spread.
Each static mask is tested on both the YES side and its inverse NO side.
Walk-forward (expanding prior-ROI gate) versions are added for these masks,
plus two rolling-5 prior ET-date walk-forward variants.

Reuses run_variants.py conventions verbatim:
  fee(p) = ceil(0.07*p*(1-p)*100 - 1e-12)/100 ; leg ROI = (hit-ask-fee)/ask
  cluster-robust t by ET slate date; 1500x date-cluster bootstrap.
Promotion bar: ROI>0 AND cluster_t_date>=3.0 AND global BH q<0.05.
Global BH recombined over ALL V01-V263 prior p-values (v8 full ledger V01-V218).
Every variant is also logged once to frozen_evaluator's append-only experiment_log.
Raw prediction CSVs are temporary and deleted immediately after logging.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
FR = os.path.join(ROOT, "research/freebuff_runs")
EXIST_WORK = os.path.join(FR, "fbq_fs_20261228_1733_0019_work")
WORK = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, EXIST_WORK)
sys.path.insert(0, WORK)
import run_variants as R  # noqa: E402
import counts_final_v9 as C  # noqa: E402

STUDY = "FBQ-FS-20261229-1534-0091"
FAMILY = "game_lines_spread_total"
TRAIN_CUT = "2026-12-13"
LATE_CUT = "2026-12-13"
LEDGER_NEW = os.path.join(FR, "FBQ-FS-20261229-1534-0091_variant_ledger_v9.csv")
LEDGER_FULL = os.path.join(FR, "FBQ-FS-20261229-1534-0091_variant_ledger_v9_full.csv")
RESULTS = os.path.join(WORK, "variant_results_v9.json")
DIAG = os.path.join(WORK, "diag_v9.json")
EVALS = os.path.join(WORK, "evals")
PRIOR_FULL = os.path.join(FR, "FBQ-FS-20261228-2322-0043_variant_ledger_v8_full.csv")
FROZEN_EVAL = os.path.join(FR, "frozen_evaluator.py")
np.random.seed(R.SEED)


def build_features():
    return C.build_features()


def mask_fns():
    near = lambda d: d["bucket"] == "near"
    ns = lambda d: near(d) & (d["market_type"] == "spread")
    nt = lambda d: near(d) & (d["market_type"] == "total")
    return {
        "near_weekend": lambda d: near(d) & d["weekend"].eq(True),
        "near_large_slate": lambda d: near(d) & d["large_slate"].eq(True),
        "near_spread_both_near": lambda d: ns(d) & d["both_near_spread"].eq(True),
        "near_spread_single_near": lambda d: ns(d) & d["single_near_spread"].eq(True),
        "near_spread_line_eq_main": lambda d: ns(d) & d["spread_line_eq_main"].eq(True),
        "near_spread_ratio_high": lambda d: ns(d) & d["ratio_high"].eq(True),
        "near_total_ratio_high": lambda d: nt(d) & d["ratio_high"].eq(True),
        "near_spread_ratio_low": lambda d: ns(d) & d["ratio_low"].eq(True),
        "near_total_ratio_low": lambda d: nt(d) & d["ratio_low"].eq(True),
        "near_start_day": lambda d: near(d) & d["start_day_et"].eq(True),
        "near_model_disagree_up": lambda d: near(d) & d["mdl_disagree_up"].eq(True),
        "near_model_disagree_dn": lambda d: near(d) & d["mdl_disagree_dn"].eq(True),
        "near_spread_tight": lambda d: ns(d) & d["tight_1c"].eq(True),
        "near_total_tight": lambda d: nt(d) & d["tight_1c"].eq(True),
        "near_spread_b2b": lambda d: ns(d) & d["b2b_spread"].eq(True),
    }


def build_specs():
    M = mask_fns()
    specs = []

    def add(vid, kind, side, rule, mkey):
        specs.append((vid, kind, side, rule, M[mkey]))

    static_pairs = [
        ("near_weekend", "near & weekend (ET Sat/Sun)"),
        ("near_large_slate", "near & large slate (games/ET date >= train median)"),
        ("near_spread_both_near", "near & spread & both teams have a near rung"),
        ("near_spread_single_near", "near & spread & single-team near rung"),
        ("near_spread_line_eq_main", "near & spread & rung line == game main spread"),
        ("near_spread_ratio_high", "near & spread & spr/tot ratio >= train median"),
        ("near_total_ratio_high", "near & total & spr/tot ratio >= train median"),
        ("near_spread_ratio_low", "near & spread & spr/tot ratio < train median"),
        ("near_total_ratio_low", "near & total & spr/tot ratio < train median"),
        ("near_start_day", "near & day game (start hour ET < 17)"),
        ("near_model_disagree_up", "near & live-hist model >= +0.03"),
        ("near_model_disagree_dn", "near & live-hist model <= -0.03"),
        ("near_spread_tight", "near & spread & width <= 1c"),
        ("near_total_tight", "near & total & width <= 1c"),
        ("near_spread_b2b", "near & spread & team played previous ET date"),
    ]
    vid = 219
    for mkey, rule in static_pairs:
        add(f"V{vid}", "static", "yes", rule, mkey)
        vid += 1
        add(f"V{vid}", "static", "no", rule + " (inverse)", mkey)
        vid += 1
    wf = [
        ("near_weekend", "no", "WF: near & weekend"),
        ("near_large_slate", "no", "WF: near & large slate"),
        ("near_spread_both_near", "no", "WF: near & spread & both-team near rung"),
        ("near_spread_single_near", "no", "WF: near & spread & single-team near rung"),
        ("near_spread_line_eq_main", "no", "WF: near & spread & line == main spread"),
        ("near_spread_ratio_high", "no", "WF: near & spread & spr/tot ratio high"),
        ("near_total_ratio_high", "no", "WF: near & total & spr/tot ratio high"),
        ("near_start_day", "no", "WF: near & day game (start hour ET < 17)"),
        ("near_model_disagree_up", "yes", "WF: near & live-hist model >= +0.03"),
        ("near_model_disagree_dn", "no", "WF: near & live-hist model <= -0.03"),
        ("near_spread_tight", "no", "WF: near & spread & width <= 1c"),
        ("near_total_tight", "no", "WF: near & total & width <= 1c"),
        ("near_spread_b2b", "no", "WF: near & spread & team back-to-back"),
    ]
    for mkey, side, rule in wf:
        add(f"V{vid}", "walk_forward", side, rule, mkey)
        vid += 1
    # rolling-5 prior ET dates walk-forward engine (new masks)
    add(f"V{vid}", "walk_forward", "no", "WF rolling-5 prior dates: near & spread & both-team near rung",
        "near_spread_both_near"); vid += 1
    add(f"V{vid}", "walk_forward", "no", "WF rolling-5 prior dates: near & total & spr/tot ratio high",
        "near_total_ratio_high"); vid += 1
    return specs


def load_prior():
    d = pd.read_csv(PRIOR_FULL)
    seen, rows, ids, ps = set(), [], [], []
    for _, r in d.iterrows():
        vid = str(r["variant_id"])
        if vid in seen:
            continue
        seen.add(vid)
        ids.append(vid)
        p = r.get("p_value")
        ps.append(None if pd.isna(p) else float(p))
        def g(k):
            v = r.get(k)
            return None if (v is None or pd.isna(v)) else v
        rows.append(dict(
            variant_id=vid, family=FAMILY, study=r.get("study", STUDY),
            kind=r.get("kind"), side=r.get("side"), rule=r.get("rule"),
            n=g("n"), games=g("games"), dates=g("dates"), ask=g("ask"),
            hit=g("hit"), overpricing=g("overpricing"), fee=g("fee"), roi=g("roi"),
            cluster_t_date=g("cluster_t_date"), p_value=p, verdict=r.get("verdict"),
        ))
    return ids, ps, rows


def verdict(r):
    roi, t, q = r.get("roi"), r.get("cluster_t_date"), r.get("q_global_bh")
    if roi is None or not np.isfinite(roi):
        return "NO BETS"
    if (r.get("n") or 0) < 30 or (r.get("dates") or 0) < 6:
        return "INSUFFICIENT SAMPLE"
    if roi > 0 and t is not None and np.isfinite(t) and t >= 3.0 and q is not None and np.isfinite(q) and q < 0.05:
        return "CANDIDATE (promotion bar met)"
    if roi > 0:
        return "POSITIVE but not significant"
    return "NO EDGE"


def make_row(vid, kind, side, rule, trades, fit_params=None):
    if len(trades):
        mres = R.leg_metrics(R.apply_side(trades, side))
        late = trades[trades["sd"] >= LATE_CUT]
        mlate = R.leg_metrics(R.apply_side(late, side)) if len(late) else R.leg_metrics(late)
    else:
        mres = R.leg_metrics(trades)
        mlate = R.leg_metrics(trades)
    return dict(variant_id=vid, family=FAMILY, study=STUDY, kind=kind, side=side,
                rule=rule, fit_params=fit_params or {},
                sample="entry_panel.parquet", note=rule,
                n=mres["n"], games=mres["games"], dates=mres["dates"],
                ask=mres["ask"], hit=mres["hit"], overpricing=mres["overpricing"],
                fee=mres["fee"], roi=mres["roi"],
                cluster_t_date=mres["cluster_t_date"], cluster_t_game=mres["cluster_t_game"],
                roi_boot95_date=mres["roi_boot95_date"], p_value=mres["p_value"],
                n_late=mlate["n"], dates_late=mlate["dates"], roi_late=mlate["roi"],
                cluster_t_date_late=mlate["cluster_t_date"])


def wf_rolling_mask_rule(df, mask_fn, side, window=5):
    dates = sorted(df["sd"].unique())
    picked = []
    for i, d in enumerate(dates):
        if i < R.MIN_PRIOR_DATES:
            continue
        prev_dates = dates[max(0, i - window):i]
        prior = df[df["sd"].isin(prev_dates)]
        if len(prior) < R.MIN_PRIOR_ROWS:
            continue
        psel = prior[mask_fn(prior) & prior["y"].notna()]
        if len(psel) < 30:
            continue
        if not (R.roi_col(psel, side).mean() > 0):
            continue
        cur = df[df["sd"] == d]
        csel = cur[mask_fn(cur) & cur["y"].notna()]
        if len(csel):
            picked.append(csel)
    if not picked:
        return df.iloc[0:0].copy()
    return pd.concat(picked, ignore_index=True)


def calibration(df):
    g = df[df["y"].notna()].copy()
    g["mid"] = (g["yes_bid"] + g["yes_ask"]) / 2.0
    mm = g[g["model_p_hist"].notna()].copy()
    y = mm["y"].to_numpy(float)
    def brier(p): return float(np.mean((p - y) ** 2))
    def logloss(p):
        p = np.clip(p, 1e-6, 1 - 1e-6)
        return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    out = dict(n_model_rows=int(len(mm)),
               brier_mid=brier(mm["mid"].to_numpy(float)),
               brier_ask=brier(mm["yes_ask"].to_numpy(float)),
               brier_model=brier(mm["model_p_hist"].to_numpy(float)),
               logloss_mid=logloss(mm["mid"].to_numpy(float)),
               logloss_ask=logloss(mm["yes_ask"].to_numpy(float)),
               logloss_model=logloss(mm["model_p_hist"].to_numpy(float)),
               brier_base=brier(np.full(len(y), y.mean())),
               mean_ask=float(mm["yes_ask"].mean()),
               mean_mid=float(mm["mid"].mean()),
               mean_y=float(mm["y"].mean()),
               mean_model=float(mm["model_p_hist"].mean()))
    p = np.clip(mm["model_p_hist"].to_numpy(float), 0, 1)
    bins = pd.cut(p, np.linspace(0, 1, 11), include_lowest=True)
    tmp = pd.DataFrame({"p": p, "y": y, "b": bins})
    ece = 0.0
    for _, grp in tmp.groupby("b", observed=True):
        ece += len(grp) / len(tmp) * abs(grp["y"].mean() - grp["p"].mean())
    out["ece_model_decile"] = float(ece)
    cells = []
    for (mt, bucket), sub in g.groupby(["market_type", "bucket"]):
        for side in ("yes", "no"):
            tr = R.apply_side(sub, side)
            m = R.leg_metrics(tr)
            cells.append(dict(cell=f"{mt}|{bucket}", side=side, n=m["n"], dates=m["dates"],
                              ask=m["ask"], hit=m["hit"], overpricing=m["overpricing"],
                              fee=m["fee"], roi=m["roi"], t=m["cluster_t_date"]))
    out["cells"] = cells
    return out


def diag_new(df, masks):
    g = df[df["y"].notna()]
    rows = []
    for name, fn in masks.items():
        sub = g[fn(g)]
        for side in ("yes", "no"):
            if not len(sub):
                rows.append(dict(cell=name, side=side, n=0)); continue
            m = R.leg_metrics(R.apply_side(sub, side))
            rows.append(dict(cell=name, side=side, n=m["n"], dates=m["dates"],
                             games=m["games"], ask=m["ask"], hit=m["hit"],
                             overpricing=m["overpricing"], fee=m["fee"],
                             roi=m["roi"], t=m["cluster_t_date"]))
    return rows


def log_frozen(trades, side, vid, status="discard"):
    """Log one variant to frozen_evaluator experiment_log; delete temp CSV after."""
    os.makedirs(EVALS, exist_ok=True)
    tmp_dir = os.path.join(WORK, "_tmp_preds")
    os.makedirs(tmp_dir, exist_ok=True)
    tmp_csv = os.path.join(tmp_dir, f"{vid}_preds.csv")
    spec = importlib.util.spec_from_file_location("frozen_evaluator", FROZEN_EVAL)
    fe = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fe)
    if len(trades):
        tr = R.apply_side(trades, side)
        pred = pd.DataFrame({
            "date": tr["sd"].astype(str).to_numpy(),
            "gid": tr["game_key"].astype(str).to_numpy(),
            "outcome": tr["hit"].to_numpy(float),
            "p_market": tr["ask"].to_numpy(float),
        })
    else:
        pred = pd.DataFrame(columns=["date", "gid", "outcome", "p_market"])
    pred.to_csv(tmp_csv, index=False)
    try:
        metrics, row = fe.log_evaluation(
            tmp_csv, STUDY, vid, status=status, family=FAMILY,
            liquidity="taker", fee_series="standard", stake="dollar", B=1000,
            note="game_lines_spread_total v9 refill; real Kalshi ask; taker fee")
        out = {"variant": vid, "logged": True, "status": row.get("status"),
               "n": row.get("n"), "brier": row.get("brier"),
               "roi_post_fee": row.get("roi_post_fee"), "p_value": row.get("p_value"),
               "label_sanity": row.get("label_sanity")}
    except Exception as e:
        out = {"variant": vid, "logged": False, "error": repr(e)}
    finally:
        try:
            os.remove(tmp_csv)
        except Exception:
            pass
    with open(os.path.join(EVALS, f"eval_{vid}.json"), "w") as fh:
        json.dump(out, fh, indent=1, default=str)
    return out


def main():
    for target in [LEDGER_NEW, LEDGER_FULL, RESULTS, DIAG]:
        if os.path.exists(target):
            raise SystemExit(f"NO-OVERWRITE guard: refusing existing target {target}")
    df, fits = build_features()
    M = mask_fns()
    fit_meta = dict(**fits,
                    counts_source="fbq_fs_20261229_1534_0091_work/mask_counts_v9.json")
    specs = build_specs()
    results = []
    for vid, kind, side, rule, fn in specs:
        sl = side.lower()
        if kind == "static":
            trades = df[fn(df) & df["y"].notna()]
        elif vid in ("V262", "V263"):
            trades = wf_rolling_mask_rule(df, fn, sl, window=5)
        else:
            trades = R.wf_mask_rule(df, fn, sl)
        r = make_row(vid, kind, side, rule, trades,
                     fit_params=fit_meta if kind == "static" else
                     {"train_cut": TRAIN_CUT,
                      "gate": "prior mean roi>0, min6 prior dates, >=30 prior legs"
                              + (" (rolling 5 prior dates)" if vid in ("V262", "V263") else " (expanding)")})
        results.append(r)
    results.sort(key=lambda r: int(r["variant_id"][1:]))

    prior_ids, prior_ps, prior_rows = load_prior()
    all_ps = prior_ps + [r["p_value"] for r in results]
    q_glob, h_glob = R.adjust(all_ps)
    rng = R.adjust([r["p_value"] for r in results])
    n_prior = len(prior_ids)
    for j, r in enumerate(results):
        r["q_value_bh"] = rng[0][j]
        r["p_value_holm"] = rng[1][j]
        r["q_global_bh"] = q_glob[n_prior + j]
        r["verdict"] = verdict(r)
    for j, pr in enumerate(prior_rows):
        pr["q_global_bh"] = q_glob[j]

    out = pd.DataFrame([{c: r.get(c) for c in
                         ["variant_id", "family", "study", "kind", "side", "rule", "fit_params",
                          "sample", "note", "n", "games", "dates", "ask", "hit", "overpricing",
                          "fee", "roi", "cluster_t_date", "cluster_t_game", "roi_boot95_date",
                          "p_value", "q_value_bh", "p_value_holm", "n_late", "dates_late",
                          "roi_late", "cluster_t_date_late", "verdict", "q_global_bh"]}
                        for r in results])
    out.to_csv(LEDGER_NEW, index=False)
    full_cols = ["variant_id", "family", "study", "kind", "side", "rule", "n", "games",
                 "dates", "ask", "hit", "overpricing", "fee", "roi", "cluster_t_date",
                 "p_value", "q_global_bh", "verdict"]
    full_rows = []
    for pr in prior_rows:
        full_rows.append({c: pr.get(c) for c in full_cols})
    for r in results:
        full_rows.append({c: r.get(c) for c in full_cols})
    pd.DataFrame(full_rows).to_csv(LEDGER_FULL, index=False)

    with open(RESULTS, "w") as f:
        json.dump(results, f, indent=1, default=str)

    cal = calibration(df)
    diag = dict(calibration=cal, new_cells=diag_new(df, M), fits=fit_meta,
                leakage=dict(
                    panel_rows=int(len(df)), panel_games=int(df["game_key"].nunique()),
                    panel_dates=int(df["sd"].nunique()),
                    sd_min=str(df["sd"].min()), sd_max=str(df["sd"].max()),
                    graded=int(df["y"].notna().sum()),
                    synthetic_ask_used=False,
                    translated_main_fair_present=False,
                    width_identity_max_abs_diff=float((df["spread"] - (df["yes_ask"] - df["yes_bid"])).abs().max()),
                    live_model_ok=int(df["live_model_ok"].sum()),
                    sigma_fit_cutoff="2026-12-01",
                    y_source_counts=df["y_source"].value_counts().to_dict(),
                    et_conversion="snapshot_ts_utc + minutes_to_tip -> America/New_York hour",
                ))
    with open(DIAG, "w") as f:
        json.dump(diag, f, indent=1, default=str)

    # log every variant to frozen_evaluator once; temp CSVs deleted after each
    eval_summary = []
    for r in results:
        # reconstruct trades for logging
        vid = r["variant_id"]
        spec = next(s for s in specs if s[0] == vid)
        _, kind, side, _, fn = spec
        sl = side.lower()
        if kind == "static":
            trades = df[fn(df) & df["y"].notna()]
        elif vid in ("V262", "V263"):
            trades = wf_rolling_mask_rule(df, fn, sl, window=5)
        else:
            trades = R.wf_mask_rule(df, fn, sl)
        eval_summary.append(log_frozen(trades, sl, vid, status="discard"))
    with open(os.path.join(WORK, "frozen_logging_v9.json"), "w") as f:
        json.dump(eval_summary, f, indent=1, default=str)
    d = os.path.join(WORK, "_tmp_preds")
    if os.path.isdir(d) and not os.listdir(d):
        os.rmdir(d)

    summary = dict(
        study=STUDY, family=FAMILY, variants_new=len(results),
        prior_variants=len(prior_ids), total_variants=len(prior_ids) + len(results),
        prior_p_nonnull=int(sum(p is not None for p in prior_ps)),
        global_p_nonnull=int(sum(p is not None for p in all_ps)),
        by_verdict={v: sum(1 for r in results if r["verdict"] == v)
                    for v in sorted({r["verdict"] for r in results})},
        n_positive=sum(1 for r in results if r["roi"] is not None and np.isfinite(r["roi"]) and r["roi"] > 0),
        n_bh_sig_global=sum(1 for r in results if r["q_global_bh"] is not None and np.isfinite(r["q_global_bh"]) and r["q_global_bh"] < 0.05),
        n_candidates=sum(1 for r in results if r["verdict"] == "CANDIDATE (promotion bar met)"),
        panel_rows=int(len(df)), panel_dates=int(df["sd"].nunique()),
        graded=int(df["y"].notna().sum()), max_sd=str(df["sd"].max()),
        calibration={k: v for k, v in cal.items() if k != "cells"},
        frozen_logged=sum(1 for e in eval_summary if e.get("logged")),
        frozen_unlogged=sum(1 for e in eval_summary if not e.get("logged")),
        outputs=[LEDGER_NEW, LEDGER_FULL, RESULTS, DIAG])
    with open(os.path.join(WORK, "summary_v9.json"), "w") as f:
        json.dump(summary, f, indent=1, default=str)
    print(json.dumps(summary, indent=1, default=str))
    for r in results:
        print(r["variant_id"], r["kind"], r["side"], "n=", r["n"], "dates=", r["dates"],
              "roi=", None if r["roi"] is None else round(r["roi"], 4),
              "t=", None if r["cluster_t_date"] is None else round(r["cluster_t_date"], 2),
              "q_glob=", None if r["q_global_bh"] is None else round(r["q_global_bh"], 4),
              r["verdict"])


if __name__ == "__main__":
    main()
