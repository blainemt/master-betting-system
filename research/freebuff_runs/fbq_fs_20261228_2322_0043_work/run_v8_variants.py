#!/usr/bin/env python3
"""FBQ-FS-20261228-2322-0043 v8 refill - game_lines_spread_total (sport ALL).

Research only. Reads the existing read-only derived entry panel (31,015 rows,
real Kalshi yes/no bid/ask only, ET slate dates <= 2026-12-26; no DB access).
Adds 33 NEW pre-declared variants V186-V218 continuing V01-V185 (all NO EDGE).

New angles (thresholds fixed on train-window features only BEFORE any ROI was
computed; only row counts/distributions inspected in mask_counts_v8.json):
  1. Cross-market main-line conditioning (new):
       near spread x high/low main total (train median split by sport)
       near total x large/small main spread (train median split by sport)
     both YES and inverse NO side.
  2. Ladder distance of near rung from the game's main line (new):
       near spread line_dist <= vs > sport train median line_dist, YES/NO.
  3. Spread near rung above vs below the GAME main spread line (new; prior
     v6 tested above/below the team's own depth==0 anchor).
  4. Entry-time extremes (near & minutes_to_tip <=35 / >=65, NO) and
     tight-width x mid-price interaction (near & width<=1c & mid in 0.40-0.60,
     YES/NO) (new combinations).
  5. Near-specific static model YES edge on spread (model_p_hist - yes_ask
     >= 0.02; prior static model edges were total-only or pooled depth>=1).
  6. Walk-forward (expanding window, prior-ROI gate) versions of new masks and
     remaining per-sport near spread/total NO combinations.
  7. Rolling-window walk-forward engine (new; trailing 5 prior ET dates
     prior-ROI gate) on near spread+total NO and near spread NO.

Reuses run_variants.py conventions verbatim:
  fee(p) = ceil(0.07*p*(1-p)*100 - 1e-12)/100 ; leg ROI = (hit-ask-fee)/ask
  cluster-robust t by ET slate date; 1500x date-cluster bootstrap.
Promotion bar: ROI>0 AND cluster_t_date>=3.0 AND global BH q<0.05.
Global BH/Holm recombined over ALL V01-V218 prior p-values from v1-v7 ledgers.
"""
from __future__ import annotations

import json
import os
import sys
import math

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
FR = os.path.join(ROOT, "research/freebuff_runs")
EXIST_WORK = os.path.join(FR, "fbq_fs_20261228_1733_0019_work")
sys.path.insert(0, EXIST_WORK)
import run_variants as R  # noqa: E402

WORK = os.path.dirname(os.path.abspath(__file__))
PANEL = os.path.join(EXIST_WORK, "entry_panel.parquet")
META = os.path.join(EXIST_WORK, "panel_meta.json")
STUDY = "FBQ-FS-20261228-2322-0043"
FAMILY = "game_lines_spread_total"
LATE_CUT = "2026-12-13"
TRAIN_CUT = "2026-12-13"
LEDGER_NEW = os.path.join(FR, "FBQ-FS-20261228-2322-0043_variant_ledger_v8.csv")
LEDGER_FULL = os.path.join(FR, "FBQ-FS-20261228-2322-0043_variant_ledger_v8_full.csv")
RESULTS = os.path.join(WORK, "variant_results_v8.json")
DIAG = os.path.join(WORK, "diag_v8.json")

GLOBAL_LEDGERS = [
    os.path.join(FR, "FBQ-FS-20261228-1733-0019_variant_ledger.csv"),
    os.path.join(FR, "FBQ-FS-20261228-1733-0019_variant_ledger_v2.csv"),
    os.path.join(EXIST_WORK, "refill/variant_ledger_v3.csv"),
    os.path.join(FR, "FBQ-FS-20261228-1733-0019_variant_ledger_v4.csv"),
    os.path.join(FR, "FBQ-FS-20261228-1733-0019_refill_v5_tightwidth_entrytime_midedge.csv"),
    os.path.join(FR, "FBQ-FS-20261228-1733-0019_refill_v6_direction_fav_magnitude.csv"),
    os.path.join(FR, "FBQ-FS-20261228-1733-0019_refill_v7_ladder_structure.csv"),
]


def build_features():
    df = pd.read_parquet(PANEL)
    for c in ["yes_ask", "no_ask", "yes_bid", "no_bid", "y", "depth", "sigma_ratio",
              "model_p_hist", "main_line_rank", "line", "line_num",
              "minutes_to_tip", "spread"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    assert "translated_main_fair" not in df.columns, "synthetic ask column present"
    assert str(df["sd"].max()) <= "2026-12-26", "holdout breach"
    assert str(df["sd"].min()) >= "2026-12-03"
    n0 = len(df)
    m_tot = (df[(df["market_type"] == "total") & df["is_main"]]
             .groupby("game_key")["line"].min().rename("main_total").reset_index())
    m_spr = (df[(df["market_type"] == "spread") & df["is_main"]]
             .groupby("game_key")["line"].min().rename("main_spread").reset_index())
    df = df.merge(m_tot, on="game_key", how="left").merge(m_spr, on="game_key", how="left")
    assert len(df) == n0, "row duplication"
    df["line_dist"] = np.where(
        df["market_type"] == "total", (df["line"] - df["main_total"]).abs(),
        np.where(df["market_type"] == "spread", (df["line"] - df["main_spread"]).abs(), np.nan))
    tr = df[df["sd"] < TRAIN_CUT]
    mtot = tr[(tr["market_type"] == "total") & tr["is_main"]][["game_key", "sport", "line"]].drop_duplicates("game_key")
    med_tot = mtot.groupby("sport")["line"].median().to_dict()
    mspr = tr[(tr["market_type"] == "spread") & tr["is_main"]][["game_key", "sport", "line"]].drop_duplicates("game_key")
    med_spr = mspr.groupby("sport")["line"].median().to_dict()
    ld_med = {}
    trnear = tr[tr["bucket"] == "near"]
    for mt in ["spread", "total"]:
        ld_med[mt] = trnear[trnear["market_type"] == mt].groupby("sport")["line_dist"].median().to_dict()
    df["med_tot"] = df["sport"].map(med_tot)
    df["med_spr"] = df["sport"].map(med_spr)
    df["high_main_total"] = df["main_total"].notna() & (df["main_total"] >= df["med_tot"])
    df["low_main_total"] = df["main_total"].notna() & (df["main_total"] < df["med_tot"])
    df["large_main_spread"] = df["main_spread"].notna() & (df["main_spread"] >= df["med_spr"])
    df["small_main_spread"] = df["main_spread"].notna() & (df["main_spread"] < df["med_spr"])
    df["ld_le_med"] = False
    for mt in ["spread", "total"]:
        m = (df["market_type"] == mt) & df["line_dist"].notna()
        med = df["sport"].map(ld_med[mt])
        df.loc[m, "ld_le_med"] = (df.loc[m, "line_dist"] <= med[m])
    df["yes_mid"] = (df["yes_ask"] + df["yes_bid"]) / 2.0
    df["width"] = df["yes_ask"] - df["yes_bid"]
    return df, dict(med_tot={k: float(v) for k, v in med_tot.items()},
                    med_spr={k: float(v) for k, v in med_spr.items()},
                    ld_med={mt: {k: float(v) for k, v in d.items()} for mt, d in ld_med.items()})


def near(d): return d["bucket"] == "near"
def near_spread(d): return near(d) & (d["market_type"] == "spread")
def near_total(d): return near(d) & (d["market_type"] == "total")


def mask_fns():
    return {
        "near_spread_high_total": lambda d: near_spread(d) & d["high_main_total"].eq(True),
        "near_spread_low_total": lambda d: near_spread(d) & d["low_main_total"].eq(True),
        "near_total_large_spread": lambda d: near_total(d) & d["large_main_spread"].eq(True),
        "near_total_small_spread": lambda d: near_total(d) & d["small_main_spread"].eq(True),
        "near_spread_ld_le": lambda d: near_spread(d) & d["ld_le_med"].eq(True),
        "near_spread_ld_gt": lambda d: near_spread(d) & d["line_dist"].notna() & d["ld_le_med"].eq(False),
        "near_spread_above_main": lambda d: near_spread(d) & d["main_spread"].notna() & (d["line"] > d["main_spread"]),
        "near_spread_below_main": lambda d: near_spread(d) & d["main_spread"].notna() & (d["line"] < d["main_spread"]),
        "near_minutes_le35": lambda d: near(d) & (d["minutes_to_tip"] <= 35),
        "near_minutes_ge65": lambda d: near(d) & (d["minutes_to_tip"] >= 65),
        "near_tight_mid40_60": lambda d: near(d) & (d["width"] <= 0.01 + 1e-9) & d["yes_mid"].between(0.40, 0.60),
        "near_spread_modelYES_002": lambda d: (near_spread(d) & d["model_p_hist"].notna()
                                               & ((d["model_p_hist"] - d["yes_ask"]) >= 0.02)),
        "near_spread_NBA": lambda d: near_spread(d) & (d["sport"] == "NBA"),
        "near_spread_NHL": lambda d: near_spread(d) & (d["sport"] == "NHL"),
        "near_total_NCAAB": lambda d: near_total(d) & (d["sport"] == "NCAAB"),
        "near_total_NHL": lambda d: near_total(d) & (d["sport"] == "NHL"),
        "near_total_NBA": lambda d: near_total(d) & (d["sport"] == "NBA"),
        "near_spread_all": lambda d: near_spread(d),
        "near_all": lambda d: near(d),
    }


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


def build_specs():
    M = mask_fns()
    specs = []
    def add(vid, kind, side, rule, mkey):
        specs.append((vid, kind, side, rule, M[mkey] if isinstance(mkey, str) else mkey))
    # 1 cross-market conditioning
    add("V186", "static", "yes", "near & spread & high main-total game (train median split)", "near_spread_high_total")
    add("V187", "static", "no", "near & spread & high main-total game (inverse)", "near_spread_high_total")
    add("V188", "static", "yes", "near & spread & low main-total game (train median split)", "near_spread_low_total")
    add("V189", "static", "no", "near & spread & low main-total game (inverse)", "near_spread_low_total")
    add("V190", "static", "yes", "near & total & large main-spread game (train median split)", "near_total_large_spread")
    add("V191", "static", "no", "near & total & large main-spread game (inverse)", "near_total_large_spread")
    add("V192", "static", "yes", "near & total & small main-spread game (train median split)", "near_total_small_spread")
    add("V193", "static", "no", "near & total & small main-spread game (inverse)", "near_total_small_spread")
    # 2 ladder distance from game main line
    add("V194", "static", "yes", "near & spread & line_dist<=sport train median", "near_spread_ld_le")
    add("V195", "static", "no", "near & spread & line_dist<=sport train median (inverse)", "near_spread_ld_le")
    add("V196", "static", "yes", "near & spread & line_dist>sport train median", "near_spread_ld_gt")
    add("V197", "static", "no", "near & spread & line_dist>sport train median (inverse)", "near_spread_ld_gt")
    # 3 above/below GAME main spread line
    add("V198", "static", "yes", "near & spread & line>game main spread line", "near_spread_above_main")
    add("V199", "static", "no", "near & spread & line>game main spread line (inverse)", "near_spread_above_main")
    add("V200", "static", "yes", "near & spread & line<game main spread line", "near_spread_below_main")
    add("V201", "static", "no", "near & spread & line<game main spread line (inverse)", "near_spread_below_main")
    # 4 timing/width-mid
    add("V202", "static", "no", "near & minutes_to_tip<=35 (very late entry)", "near_minutes_le35")
    add("V203", "static", "no", "near & minutes_to_tip>=65 (early entry)", "near_minutes_ge65")
    add("V204", "static", "no", "near & width<=1c & yes_mid in [0.40,0.60]", "near_tight_mid40_60")
    add("V205", "static", "yes", "near & width<=1c & yes_mid in [0.40,0.60] (inverse)", "near_tight_mid40_60")
    # 5 near spread model YES edge
    add("V206", "static", "yes", "near & spread & model_p_hist-yes_ask>=0.02", "near_spread_modelYES_002")
    # 6 walk-forward expanding versions
    add("V207", "walk_forward", "no", "WF: near & spread & high main-total game", "near_spread_high_total")
    add("V208", "walk_forward", "no", "WF: near & spread & low main-total game", "near_spread_low_total")
    add("V209", "walk_forward", "no", "WF: near & total & large main-spread game", "near_total_large_spread")
    add("V210", "walk_forward", "no", "WF: near & minutes_to_tip<=35", "near_minutes_le35")
    add("V211", "walk_forward", "no", "WF: near & width<=1c & yes_mid in [0.40,0.60]", "near_tight_mid40_60")
    add("V212", "walk_forward", "no", "WF: NBA & near & spread", "near_spread_NBA")
    add("V213", "walk_forward", "no", "WF: NHL & near & spread", "near_spread_NHL")
    add("V214", "walk_forward", "no", "WF: NCAAB & near & total", "near_total_NCAAB")
    add("V215", "walk_forward", "no", "WF: NHL & near & total", "near_total_NHL")
    add("V216", "walk_forward", "no", "WF: NBA & near & total (inverse of V185 YES)", "near_total_NBA")
    # 7 rolling-window gate engine
    add("V217", "walk_forward", "no", "WF rolling-5 prior dates: near & spread+total", "near_all")
    add("V218", "walk_forward", "no", "WF rolling-5 prior dates: near & spread", "near_spread_all")
    return specs


def load_prior():
    seen, rows, ids, ps = set(), [], [], []
    for path in GLOBAL_LEDGERS:
        d = pd.read_csv(path)
        for _, r in d.iterrows():
            vid = str(r["variant_id"])
            if vid in seen:
                continue
            seen.add(vid)
            ids.append(vid)
            p = r.get("p_value")
            ps.append(None if pd.isna(p) else float(p))
            ask = r.get("ask", r.get("ask_mean"))
            fee = r.get("fee", r.get("fee_mean"))
            roi = r.get("roi", r.get("roi_net"))
            rows.append(dict(
                variant_id=vid, family=FAMILY,
                study=r.get("study", STUDY),
                kind=r.get("kind"), side=r.get("side"),
                rule=r.get("rule"), n=r.get("n"), games=r.get("games"),
                dates=r.get("dates"),
                ask=ask if pd.notna(ask) else None,
                hit=r.get("hit") if pd.notna(r.get("hit")) else None,
                overpricing=r.get("overpricing") if pd.notna(r.get("overpricing")) else None,
                fee=fee if pd.notna(fee) else None,
                roi=roi if pd.notna(roi) else None,
                cluster_t_date=r.get("cluster_t_date") if pd.notna(r.get("cluster_t_date")) else None,
                p_value=p, verdict=r.get("verdict"),
            ))
    return ids, ps, rows


def verdict(r):
    roi, t, q = r.get("roi"), r.get("cluster_t_date"), r.get("q_global_bh")
    if roi is None or not np.isfinite(roi):
        return "NO BETS"
    if (r.get("n") or 0) < 30 or (r.get("dates") or 0) < 6:
        return "INSUFFICIENT SAMPLE"
    if roi > 0 and t is not None and t >= 3.0 and q is not None and q < 0.05:
        return "CANDIDATE (promotion bar met)"
    if roi > 0:
        return "POSITIVE but not significant"
    return "NO EDGE"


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
    # ECE deciles
    p = np.clip(mm["model_p_hist"].to_numpy(float), 0, 1)
    bins = pd.cut(p, np.linspace(0, 1, 11), include_lowest=True)
    tmp = pd.DataFrame({"p": p, "y": y, "b": bins})
    ece = 0.0
    for _, grp in tmp.groupby("b", observed=True):
        ece += len(grp) / len(tmp) * abs(grp["y"].mean() - grp["p"].mean())
    out["ece_model_decile"] = float(ece)
    # market x bucket x side calibration on all graded rows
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


def main():
    for target in [LEDGER_NEW, LEDGER_FULL, RESULTS, DIAG]:
        if os.path.exists(target):
            raise SystemExit(f"NO-OVERWRITE guard: refusing existing target {target}")
    df, fits = build_features()
    M = mask_fns()
    fit_meta = dict(train_cut=TRAIN_CUT, **fits,
                    anchor="depth==0 line per (game_key,market_type,team) (from v6)",
                    favorite="higher pre-tip ML yes_ask per game (from v6)",
                    counts_source="fbq_fs_20261228_2322_0043_work/mask_counts_v8.json")
    specs = build_specs()
    results = []
    for vid, kind, side, rule, fn in specs:
        sl = side.lower()
        if kind == "static":
            sub = df[fn(df) & df["y"].notna()]
            trades = sub
        elif vid in ("V217", "V218"):
            trades = wf_rolling_mask_rule(df, fn, sl, window=5)
        else:
            trades = R.wf_mask_rule(df, fn, sl)
        results.append(make_row(vid, kind, side, rule, trades,
                                fit_params=fit_meta if kind == "static" else
                                {"train_cut": TRAIN_CUT,
                                 "gate": "prior mean roi>0, min6 prior dates, >=30 prior legs"
                                         + (" (rolling 5 prior dates)" if vid in ("V217", "V218") else " (expanding)")}))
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

    os.makedirs(WORK, exist_ok=True)
    cols = ["variant_id", "family", "study", "kind", "side", "rule", "fit_params",
            "sample", "note", "n", "games", "dates", "ask", "hit", "overpricing",
            "fee", "roi", "cluster_t_date", "cluster_t_game", "roi_boot95_date",
            "p_value", "q_value_bh", "p_value_holm", "n_late", "dates_late",
            "roi_late", "cluster_t_date_late", "verdict", "q_global_bh"]
    out = pd.DataFrame([{c: r.get(c) for c in cols} for r in results])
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
    diag = dict(calibration=cal, new_cells=diag_new(df, M),
                fits=fit_meta,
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
                ))
    with open(DIAG, "w") as f:
        json.dump(diag, f, indent=1, default=str)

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
        outputs=[LEDGER_NEW, LEDGER_FULL, RESULTS, DIAG])
    print(json.dumps(summary, indent=1))
    for r in results:
        print(r["variant_id"], r["kind"], r["side"], "n=", r["n"], "dates=", r["dates"],
              "roi=", None if r["roi"] is None else round(r["roi"], 4),
              "t=", None if r["cluster_t_date"] is None else round(r["cluster_t_date"], 2),
              "q_glob=", None if r["q_global_bh"] is None else round(r["q_global_bh"], 4),
              r["verdict"])


if __name__ == "__main__":
    main()
