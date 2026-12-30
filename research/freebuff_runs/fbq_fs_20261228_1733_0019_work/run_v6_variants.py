#!/usr/bin/env python3
"""FBQ-FS-20261228-1733-0019 v6 refill - game_lines_spread_total (sport ALL).

Research only. Reads the existing read-only entry panel (31,015 rows, ET slate
dates <= 2026-12-26, real Kalshi yes/no bid/ask only; no synthetic ask column).
Adds 28 NEW variants V120-V147 continuing V01-V119 (v1-v5, all NO EDGE).

New pre-declared angles (thresholds fixed before any ROI was computed; only
row counts and conditioning distributions were inspected):
  1. Directional ladder asymmetry on near rungs: line above vs below the
     team/game depth==0 anchor, both YES and NO (inverse) sides, spread+total.
  2. Spread near rungs classified by moneyline favorite vs underdog (team with
     the higher pre-tip ML yes_ask), both YES and NO.
  3. Total near rungs in high- vs low-main-total games (main total >= vs <
     within-sport median of training dates < 2026-12-13), both sides.
  4. Near TOTAL model-vs-ask edge (model_p_hist - yes_ask >= 0.03 YES;
     (1-model_p_hist) - no_ask >= 0.03 NO) - spread-only model edge was tested
     in v3, pooled near in v1; totals are new.
  5. Near TOTAL ladder shape: sigma_ratio >= 1.00 -> NO; <= 0.95 -> YES
     (natural round bounds around the total-ladder median 0.975).
  6. Walk-forward (expanding window, prior-ROI gate, min 6 prior dates / 200
     prior rows / >=30 prior selected legs) versions of the directional,
     favorite/underdog, total model-edge and high-total-rung masks.

Reuses run_variants.py / run_v5_variants.py conventions verbatim:
  fee(p) = ceil(0.07*p*(1-p)*100 - 1e-12)/100 ; leg roi = (hit-ask-fee)/ask
  t clustered by ET slate date; 1500x date-cluster bootstrap
  Promotion bar: roi>0 AND cluster_t_date>=3.0 AND BH q<0.05 globally
  (V01-V147; prior p-values recombined from v1-v5 ledgers).

Outputs (new files only; refuses to overwrite):
  - research/freebuff_runs/FBQ-FS-20261228-1733-0019_refill_v6_direction_fav_magnitude.csv
  - .../fbq_fs_20261228_1733_0019_work/v6/variant_results_v6.json
  - .../fbq_fs_20261228_1733_0019_work/v6/diag_v6.json
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

WORK = os.path.dirname(os.path.abspath(__file__))
if WORK not in sys.path:
    sys.path.insert(0, WORK)
import run_variants as R  # noqa: E402

FR = R.FR
PANEL = os.path.join(WORK, "entry_panel.parquet")
STUDY = "FBQ-FS-20261228-1733-0019"
FAMILY = "game_lines_spread_total"
LATE_CUT = "2026-12-13"
TRAIN_CUT = "2026-12-13"   # within-sport total medians fit on sd < TRAIN_CUT
LEDGER = FR / "FBQ-FS-20261228-1733-0019_refill_v6_direction_fav_magnitude.csv"
V6DIR = os.path.join(WORK, "v6")

NUMCOLS = ["yes_ask", "no_ask", "yes_bid", "no_bid", "y", "depth", "sigma_ratio",
           "model_p_hist", "main_line_rank", "line", "line_num",
           "minutes_to_tip", "spread"]

GLOBAL_LEDGERS = [
    FR / "FBQ-FS-20261228-1733-0019_variant_ledger.csv",          # V01-V53
    FR / "FBQ-FS-20261228-1733-0019_variant_ledger_v2.csv",       # V54-V59
    FR / "fbq_fs_20261228_1733_0019_work/refill/variant_ledger_v3.csv",  # V60-V80
    FR / "FBQ-FS-20261228-1733-0019_variant_ledger_v4.csv",       # V81-V101
    FR / "FBQ-FS-20261228-1733-0019_refill_v5_tightwidth_entrytime_midedge.csv",  # V102-V119
]


# ------------------------------------------------------------------ masks
def near(d):
    return d["bucket"] == "near"


def near_spread(d):
    return near(d) & (d["market_type"] == "spread")


def near_total(d):
    return near(d) & (d["market_type"] == "total")


def above(d):
    return pd.to_numeric(d["line"], errors="coerce") > pd.to_numeric(d["anchor"], errors="coerce")


def below(d):
    return pd.to_numeric(d["line"], errors="coerce") < pd.to_numeric(d["anchor"], errors="coerce")


def spread_above(d):
    return near_spread(d) & above(d)


def spread_below(d):
    return near_spread(d) & below(d)


def total_above(d):
    return near_total(d) & above(d)


def total_below(d):
    return near_total(d) & below(d)


def spread_fav(d):
    return near_spread(d) & d["is_fav"].eq(True)


def spread_dog(d):
    return near_spread(d) & d["is_fav"].eq(False)


def total_high(d):
    return near_total(d) & (d["high_total"] == True)  # noqa: E712


def total_low(d):
    return near_total(d) & (d["high_total"] == False)  # noqa: E712


def total_model_yes(d):
    return (near_total(d) & d["model_p_hist"].notna() &
            ((d["model_p_hist"] - pd.to_numeric(d["yes_ask"], errors="coerce")) >= 0.03))


def total_model_no(d):
    return (near_total(d) & d["model_p_hist"].notna() &
            (((1.0 - d["model_p_hist"]) - pd.to_numeric(d["no_ask"], errors="coerce")) >= 0.03))


def total_sigma_hi(d):
    sr = pd.to_numeric(d["sigma_ratio"], errors="coerce")
    return near_total(d) & sr.notna() & (sr >= 1.00)


def total_sigma_lo(d):
    sr = pd.to_numeric(d["sigma_ratio"], errors="coerce")
    return near_total(d) & sr.notna() & (sr <= 0.95)


SPECS = [
    ("V120", "static", "yes", "near & spread & line above depth0 anchor", spread_above),
    ("V121", "static", "no", "near & spread & line above anchor (inverse)", spread_above),
    ("V122", "static", "yes", "near & spread & line below depth0 anchor", spread_below),
    ("V123", "static", "no", "near & spread & line below anchor (inverse)", spread_below),
    ("V124", "static", "yes", "near & total & line above depth0 anchor", total_above),
    ("V125", "static", "no", "near & total & line above anchor (inverse)", total_above),
    ("V126", "static", "yes", "near & total & line below depth0 anchor", total_below),
    ("V127", "static", "no", "near & total & line below anchor (inverse)", total_below),
    ("V128", "static", "yes", "near & spread & ML favorite team", spread_fav),
    ("V129", "static", "no", "near & spread & ML favorite team (inverse)", spread_fav),
    ("V130", "static", "yes", "near & spread & ML underdog team", spread_dog),
    ("V131", "static", "no", "near & spread & ML underdog team (inverse)", spread_dog),
    ("V132", "static", "yes", "near & total & high main-total game (train median split)", total_high),
    ("V133", "static", "no", "near & total & high main-total game (inverse)", total_high),
    ("V134", "static", "yes", "near & total & low main-total game (train median split)", total_low),
    ("V135", "static", "no", "near & total & low main-total game (inverse)", total_low),
    ("V136", "static", "yes", "near & total & model_p_hist-yes_ask>=0.03", total_model_yes),
    ("V137", "static", "no", "near & total & (1-model_p_hist)-no_ask>=0.03 (inverse)", total_model_no),
    ("V138", "static", "no", "near & total & sigma_ratio>=1.00", total_sigma_hi),
    ("V139", "static", "yes", "near & total & sigma_ratio<=0.95", total_sigma_lo),
    ("V140", "walk_forward", "no", "WF: near & spread & line above anchor", spread_above),
    ("V141", "walk_forward", "no", "WF: near & spread & line below anchor", spread_below),
    ("V142", "walk_forward", "no", "WF: near & total & line above anchor", total_above),
    ("V143", "walk_forward", "no", "WF: near & total & line below anchor", total_below),
    ("V144", "walk_forward", "no", "WF: near & spread & ML favorite (inverse)", spread_fav),
    ("V145", "walk_forward", "no", "WF: near & spread & ML underdog (inverse)", spread_dog),
    ("V146", "walk_forward", "yes", "WF: near & total & model YES edge>=0.03", total_model_yes),
    ("V147", "walk_forward", "no", "WF: near & total & high main-total game (inverse)", total_high),
]


def load_panel():
    raw = pd.read_parquet(PANEL)
    n0 = len(raw)
    df = raw.copy()
    for c in NUMCOLS:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    assert "translated_main_fair" not in df.columns, "synthetic ask column present"
    assert str(df["sd"].max()) <= "2026-12-26", "holdout breach by ET slate date"
    g = df[df["y"].notna()]
    for c in ["yes_ask", "no_ask", "yes_bid", "no_bid"]:
        assert g[c].notna().all() and (g[c] > 0).all() and (g[c] < 1).all(), c
    wdiff = float((g["spread"] - (g["yes_ask"] - g["yes_bid"])).abs().max())

    # --- anchor: depth==0 line per (game_key, market_type, team) ---
    lad = df[df["market_type"].isin(["spread", "total"])].copy()
    lad["teamk"] = lad["team"].fillna("")
    anch = (lad[lad["depth"] == 0]
            .groupby(["game_key", "market_type", "teamk"])["line"]
            .min().rename("anchor").reset_index())
    df["teamk"] = df["team"].fillna("")
    df = df.merge(anch, on=["game_key", "market_type", "teamk"], how="left")

    # --- main total per game-market, within-sport training median split ---
    main_tot = (df[(df["market_type"] == "total") & (df["depth"] == 0)]
                .groupby("game_key")["line"].min().rename("main_total").reset_index())
    df = df.merge(main_tot, on="game_key", how="left")
    train_tot = df[(df["market_type"] == "total") & (df["depth"] == 0) &
                   (df["sd"] < TRAIN_CUT)][["sport", "line"]]
    med = train_tot.groupby("sport")["line"].median().to_dict()
    df["sport_total_med"] = df["sport"].map(med)
    df["high_total"] = df["main_total"] >= df["sport_total_med"]

    # --- moneyline favorite per game (higher pre-tip ML yes_ask) ---
    ml = df[df["market_type"] == "moneyline"]
    fav_ask = ml.groupby("game_key")["yes_ask"].transform("max")
    fr = ml[ml["yes_ask"] == fav_ask]
    fav = (fr.groupby("game_key")["team"]
           .agg(lambda s: s.iloc[0] if s.nunique(dropna=True) == 1 else None)
           .rename("fav_team").reset_index())
    df = df.merge(fav, on="game_key", how="left")
    df["is_fav"] = [None if pd.isna(ft) else (t == ft)
                    for t, ft in zip(df["team"], df["fav_team"])]
    assert len(df) == n0, f"row duplication in conditioning merge: {len(df)} != {n0}"
    return df, wdiff, med


def eval_trades(trades):
    mres = R.leg_metrics(trades)
    late = trades[trades["sd"] >= LATE_CUT] if len(trades) else trades
    mlate = R.leg_metrics(late)
    return mres, mlate


def make_row(vid, kind, side, rule, trades, note="", fit_params=None):
    mres, mlate = eval_trades(trades)
    return dict(
        variant_id=vid, family=FAMILY, study=STUDY, kind=kind, side=side,
        rule=rule, fit_params=fit_params or {}, sample="entry_panel.parquet",
        note=note or rule, n=mres["n"], games=mres["games"], dates=mres["dates"],
        ask=mres["ask"], hit=mres["hit"], overpricing=mres["overpricing"],
        fee=mres["fee"], roi=mres["roi"],
        cluster_t_date=mres["cluster_t_date"], cluster_t_game=mres["cluster_t_game"],
        roi_boot95_date=mres["roi_boot95_date"], p_value=mres["p_value"],
        n_late=mlate["n"], dates_late=mlate["dates"], roi_late=mlate["roi"],
        cluster_t_date_late=mlate["cluster_t_date"])


def add_verdicts(results, pvals_all_for_global):
    q_batt, h_batt = R.adjust([r["p_value"] for r in results])
    q_glob, _ = R.adjust(pvals_all_for_global)
    n_prior = len(pvals_all_for_global) - len(results)
    for j, r in enumerate(results):
        r["q_value_bh"] = q_batt[j]
        r["p_value_holm"] = h_batt[j]
        r["q_global_bh"] = q_glob[n_prior + j]
        roi, t = r["roi"], r["cluster_t_date"]
        if roi is None or not np.isfinite(roi):
            r["verdict"] = "NO BETS"
        elif r["n"] < 30 or (r["dates"] or 0) < 6:
            r["verdict"] = "INSUFFICIENT SAMPLE"
        elif roi > 0 and t is not None and t >= 3.0 and r["q_global_bh"] is not None and r["q_global_bh"] < 0.05:
            r["verdict"] = "CANDIDATE (promotion bar met)"
        elif roi > 0:
            r["verdict"] = "POSITIVE but not significant"
        else:
            r["verdict"] = "NO EDGE"


def load_prior_pvals():
    seen, ps, ids = set(), [], []
    for path in GLOBAL_LEDGERS:
        t = pd.read_csv(path)
        for vid, p in zip(t["variant_id"], t["p_value"]):
            if vid in seen:
                continue
            seen.add(vid)
            ids.append(vid)
            ps.append(None if pd.isna(p) else float(p))
    return ids, ps


def diag_v6(df, med):
    """Calibration diagnostics for each new conditioning cell (real-ask taker)."""
    rows = []
    base = df[df["y"].notna() & near(df)]
    group_masks = {
        "near_spread|above": spread_above,
        "near_spread|below": spread_below,
        "near_total|above": total_above,
        "near_total|below": total_below,
        "near_spread|fav": spread_fav,
        "near_spread|dog": spread_dog,
        "near_total|high": total_high,
        "near_total|low": total_low,
        "near_total|sigma>=1.00": total_sigma_hi,
        "near_total|sigma<=0.95": total_sigma_lo,
        "near_total|modelYES>=0.03": total_model_yes,
        "near_total|modelNO>=0.03": total_model_no,
    }
    for label, mask_fn in group_masks.items():
        sub = base[mask_fn(base)]
        for side in ("yes", "no"):
            if not len(sub):
                rows.append(dict(cell=label, side=side, n=0))
                continue
            mm = R.leg_metrics(R.apply_side(sub, side))
            rows.append(dict(cell=label, side=side, n=mm["n"], ask=mm["ask"],
                             hit=mm["hit"], overpricing=mm["overpricing"],
                             fee=mm["fee"], roi=mm["roi"],
                             t=mm["cluster_t_date"], dates=mm["dates"]))
    return dict(sport_total_train_medians={k: float(v) for k, v in med.items()},
                cells=rows)


def main():
    for target in [LEDGER, os.path.join(V6DIR, "variant_results_v6.json"),
                   os.path.join(V6DIR, "diag_v6.json")]:
        if os.path.exists(target):
            raise SystemExit(f"NO-OVERWRITE guard: refusing existing target {target}")
    df, wmax, med = load_panel()
    fit_meta = dict(train_cut=TRAIN_CUT,
                    sport_total_train_medians={k: float(v) for k, v in med.items()},
                    anchor="depth==0 line per (game_key,market_type,team)",
                    favorite="higher pre-tip ML yes_ask per game")
    results = []
    for vid, kind, side, rule, mask in SPECS:
        sl = side.lower()
        if kind == "static":
            sub = df[mask(df) & df["y"].notna()]
            trades = R.apply_side(sub, sl) if len(sub) else sub
        else:
            trades = R.wf_mask_rule(df, mask, sl)
            trades = R.apply_side(trades, sl) if len(trades) else trades
        results.append(make_row(vid, kind, side, rule, trades,
                                fit_params=fit_meta if kind == "static" else
                                {"train_cut": TRAIN_CUT, "gate": "prior mean roi>0, min6 prior dates, >=30 prior legs"}))
    results.sort(key=lambda r: int(r["variant_id"][1:]))

    prior_ids, prior_ps = load_prior_pvals()
    add_verdicts(results, prior_ps + [r["p_value"] for r in results])

    os.makedirs(V6DIR, exist_ok=True)
    cols = ["variant_id", "family", "study", "kind", "side", "rule", "fit_params",
            "sample", "note", "n", "games", "dates", "ask", "hit", "overpricing",
            "fee", "roi", "cluster_t_date", "cluster_t_game", "roi_boot95_date",
            "p_value", "q_value_bh", "p_value_holm", "n_late", "dates_late",
            "roi_late", "cluster_t_date_late", "verdict", "q_global_bh"]
    out = pd.DataFrame([{c: r.get(c) for c in cols} for r in results])
    out.to_csv(LEDGER, index=False)
    with open(os.path.join(V6DIR, "variant_results_v6.json"), "w") as f:
        json.dump(results, f, indent=1, default=str)
    diag = diag_v6(df, med)
    diag["width_identity_max_abs_diff"] = wmax
    with open(os.path.join(V6DIR, "diag_v6.json"), "w") as f:
        json.dump(diag, f, indent=1, default=str)

    summary = dict(
        study=STUDY, family=FAMILY, variants=len(results),
        prior_variants=len(prior_ids), prior_ids_range=[prior_ids[0], prior_ids[-1]],
        by_verdict={v: sum(1 for r in results if r["verdict"] == v)
                    for v in sorted({r["verdict"] for r in results})},
        n_positive=sum(1 for r in results if r["roi"] is not None and np.isfinite(r["roi"]) and r["roi"] > 0),
        n_bh_sig_global=sum(1 for r in results if r["q_global_bh"] is not None and r["q_global_bh"] < 0.05),
        n_bh_sig_battery=sum(1 for r in results if r["q_value_bh"] is not None and r["q_value_bh"] < 0.05),
        n_candidates=sum(1 for r in results if r["verdict"] == "CANDIDATE (promotion bar met)"),
        panel_rows=int(len(df)), panel_games=int(df["game_key"].nunique()),
        panel_dates=int(df["sd"].nunique()), max_sd=str(df["sd"].max()),
        graded=int(df["y"].notna().sum()),
        width_identity_max_abs_diff=wmax,
        synthetic_ask_used=False,
        outputs=[str(LEDGER), os.path.join(V6DIR, "variant_results_v6.json"),
                 os.path.join(V6DIR, "diag_v6.json")])
    print(json.dumps(summary, indent=1))
    for r in results:
        print(r["variant_id"], r["kind"], r["side"], "n=", r["n"], "dates=", r["dates"],
              "roi=", None if r["roi"] is None else round(r["roi"], 4),
              "t=", None if r["cluster_t_date"] is None else round(r["cluster_t_date"], 2),
              "q_batt=", None if r["q_value_bh"] is None else round(r["q_value_bh"], 4),
              "q_glob=", None if r["q_global_bh"] is None else round(r["q_global_bh"], 4),
              r["verdict"])


if __name__ == "__main__":
    main()
