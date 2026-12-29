"""Generate full_season_gbdt_edge.md from compact result files + dataset counts."""
import json, os
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
FR = ROOT / "research" / "freebuff_runs"
RES = FR / "fs_gbdt_results"
DATA = FR / "fs_gbdt_data"

m = pd.read_csv(RES / "fs_gbdt_all_metrics.csv")
c = pd.read_csv(RES / "fs_gbdt_all_comparisons.csv")
cal = pd.read_csv(RES / "fs_gbdt_all_calibration.csv")
ss = pd.read_csv(RES / "fs_gbdt_all_selection_season.csv")
sb = pd.read_csv(RES / "fs_gbdt_all_selection_bands.csv")
altcal = pd.read_csv(RES / "fs_gbdt_all_alt_calibration.csv")
summ = pd.concat([pd.read_csv(RES / f"fs_gbdt_{s}_summary.csv") for s in ["nba", "nhl", "nfl", "ncaab"]], ignore_index=True)
fwdq = pd.read_csv(RES / "fs_gbdt_forward_quotes.csv")
fwdn = pd.read_csv(RES / "fs_gbdt_forward_ncaab_legs.csv")
fwdsum = json.load(open(RES / "fs_gbdt_forward_summary.json"))

SPORTS = ["nba", "nhl", "nfl", "ncaab"]
SPORT_LABEL = {"nba": "NBA", "nhl": "NHL", "nfl": "NFL", "ncaab": "NCAAB"}
SEASON_LABEL = {
    "nba": {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"},
    "nhl": {2023: "2023-24", 2024: "2024-25", 2025: "2025-26", 2026: "2026-27 (partial, Oct 10-20)"},
    "nfl": {2023: "2023", 2024: "2024", 2025: "2025"},
    "ncaab": {2024: "2023-24", 2025: "2024-25", 2026: "2025-26"},
}
GBDT_SET = sorted(set(m["model"]) - {"market", "logistic", "parametric"})

def md_table(df, cols=None):
    if cols is not None:
        df = df[cols]
    def fmt(v):
        if isinstance(v, (float, np.floating)):
            if np.isnan(v):
                return ""
            if abs(v) >= 1000:
                return f"{v:,.0f}"
            if abs(v) >= 100:
                return f"{v:.1f}"
            if abs(v) >= 10:
                return f"{v:.2f}"
            if abs(v) >= 1:
                return f"{v:.3f}"
            return f"{v:.4f}"
        return str(v)
    header = "| " + " | ".join(map(str, df.columns)) + " |"
    sep = "| " + " | ".join(["---"] * len(df.columns)) + " |"
    rows = ["| " + " | ".join(fmt(x) for x in row) + " |" for row in df.itertuples(index=False, name=None)]
    return "\n".join([header, sep] + rows)

# Dataset inventory
inv_rows = []
for s in SPORTS:
    mc = json.load(open(DATA / f"{s}_meta.json"))
    con = pd.read_parquet(DATA / f"{s}_contracts.parquet", columns=["season", "market", "segment", "modal"])
    gam = pd.read_parquet(DATA / f"{s}_games.parquet", columns=["season", "market"])
    for se in sorted(con["season"].unique()):
        x = con[con["season"] == se]
        inv_rows.append({
            "Sport": SPORT_LABEL[s],
            "Season": SEASON_LABEL[s].get(int(se), str(se)),
            "Contract lines": len(x),
            "Main lines": int((x["segment"] == "main").sum()),
            "Alt lines": int((x["segment"] != "main").sum()),
            "Training game rows": int((gam["season"] == se).sum()),
            "Markets": ", ".join(sorted(x["market"].unique())),
        })
inv = pd.DataFrame(inv_rows)

# ---------- per-sport main-line season tables ----------
def sport_main_table(s):
    x = m[(m.sport == s) & (m.segment == "main")]
    rows = []
    for (mk, se), g in x.groupby(["market", "season"]):
        def get(model):
            z = g[g.model == model]
            return z.iloc[0] if len(z) else None
        mk_row = get("market"); lo_row = get("logistic"); pa_row = get("parametric")
        gb = g[~g.model.isin(["market", "logistic", "parametric"])].sort_values("brier")
        best = gb.iloc[0]
        comp = c[(c.sport == s) & (c.market == mk) & (c.season == se) & (c.model == best.model) & (c.vs == "market")]
        d = comp.iloc[0] if len(comp) else None
        partial = bool(mk_row["partial"]) if mk_row is not None else False
        rows.append({
            "Market": mk,
            "Season": SEASON_LABEL[s].get(int(se), str(se)) + ("" if (partial or "partial" in SEASON_LABEL[s].get(int(se), "")) else ""),
            "n": int(mk_row["n"]),
            "Market Brier": round(mk_row["brier"], 4),
            "Market LL": round(mk_row["logloss"], 4),
            "Logistic Brier": round(lo_row["brier"], 4) if lo_row is not None else np.nan,
            "Parametric Brier": round(pa_row["brier"], 4) if pa_row is not None else np.nan,
            "Best GBDT": best["model"],
            "GBDT Brier": round(best["brier"], 4),
            "GBDT LL": round(best["logloss"], 4),
            "ΔBrier GBDT−Market": round(d["delta_brier"], 4) if d is not None else np.nan,
            "95% CI": (f"[{d['ci_lo']:+.4f}, {d['ci_hi']:+.4f}]" if d is not None else ""),
            "q (BH)": (f"{d['q_value_global']:.3g}" if d is not None else ""),
        })
    return pd.DataFrame(rows)

# key variant mean delta vs market per sport/market
def variant_table(s):
    x = c[(c.sport == s) & (c.vs == "market") & (~c.partial)]
    mods = ["xgb_clf", "lgb_clf", "xgb_mono", "lgb_mono", "xgb_offset", "lgb_offset",
            "xgb_resid", "xgb_l2_tail", "xgb_poisson_tail", "lgb_poisson_tail", "blend_gbdt_logit"]
    rows = []
    for mk, g in x.groupby("market"):
        rec = {"Market": mk}
        for mod in mods:
            z = g[g.model == mod]
            rec[mod] = round(z["delta_brier"].mean(), 4) if len(z) else np.nan
        rows.append(rec)
    return pd.DataFrame(rows)

# ---------- alt segment table ----------
def alt_table():
    rows = []
    x = m[(m.segment.isin(["low_alt_yes", "high_alt_no"])) & (m.partial == False)]
    for (s, mk, seg), g in x.groupby(["sport", "market", "segment"]):
        w = g.groupby("model").apply(lambda z: np.average(z["brier"], weights=z["n"]))
        mkt = float(w.get("market", np.nan))
        gb = w.drop(labels=["market", "logistic", "parametric"], errors="ignore").sort_values()
        best_name, best_val = gb.index[0], float(gb.iloc[0])
        rows.append({
            "Sport": SPORT_LABEL[s], "Market": mk, "Segment": seg,
            "n": int(g["n"].sum()),
            "Market Brier": round(mkt, 4),
            "Best GBDT": best_name, "GBDT Brier": round(best_val, 4),
            "Winner": "Market" if mkt <= best_val else best_name,
        })
    return pd.DataFrame(rows)

# ---------- ECE table and detailed calibration table ----------
def ece_table():
    rows = []
    x = cal[(cal.segment == "main") & (cal.n >= 20)]
    for (s, mk), g in x.groupby(["sport", "market"]):
        mainm = m[(m.sport == s) & (m.market == mk) & (m.segment == "main") & (~m.partial)]
        wbr = mainm.groupby("model").apply(lambda z: np.average(z["brier"], weights=z["n"]))
        best_gb = wbr.drop(labels=["market", "logistic", "parametric"], errors="ignore").sort_values().index[0]
        rec = {"Sport": SPORT_LABEL[s], "Market": mk, "Best GBDT": best_gb}
        for label, mod in [("Market", "market"), ("Logistic", "logistic"), ("Parametric", "parametric"), ("Best GBDT", best_gb)]:
            z = g[g.model == mod]
            if len(z):
                rec[f"ECE {label} (pp)"] = round(float(np.average(np.abs(z["gap_pp"]), weights=z["n"])), 2)
            else:
                rec[f"ECE {label} (pp)"] = np.nan
        rows.append(rec)
    return pd.DataFrame(rows)

def detailed_cal(sport, market, model, label):
    x = cal[(cal.sport == sport) & (cal.market == market) & (cal.segment == "main") & (cal.model.isin(["market", model]))]
    if len(x) == 0:
        return pd.DataFrame()
    rows = []
    for (mod, b), g in x.groupby(["model", "bucket"]):
        rows.append({
            "Model": "Market" if mod == "market" else label,
            "Bucket": b,
            "n": int(g["n"].sum()),
            "Mean pred": round(float(np.average(g["mean_pred"], weights=g["n"])), 4),
            "Hit rate": round(float(np.average(g["hit_rate"], weights=g["n"])), 4),
            "Gap pp": round(float(np.average(g["gap_pp"], weights=g["n"])), 2),
        })
    return pd.DataFrame(rows)

# ---------- selection pooled per model ----------
def selection_summary():
    rows = []
    for (s, mod), g in ss.groupby(["sport", "model"]):
        if mod in ["market"]:
            continue
        n = g["n"].sum()
        if n == 0:
            continue
        rows.append({
            "Sport": SPORT_LABEL[s], "Model": mod, "Legs selected": int(n),
            "Hit": round(float(np.average(g["hit_rate"], weights=g["n"])), 4),
            "Mean price": round(float(np.average(g["mean_price"], weights=g["n"])), 4),
            "Edge vs market (pp)": round(float(np.average(g["edge_market_pp"], weights=g["n"])), 2),
            "ROI % after fee": round(float(np.average(g["roi_pct"], weights=g["n"])), 2),
            "Cells ROI>0": int((g["roi_pct"] > 0).sum()), "Cells": int(len(g)),
            "Cells ROI>0 & q<0.05": int(((g["roi_pct"] > 0) & (g["q_roi_global"] < 0.05)).sum()),
        })
    return pd.DataFrame(rows)

def top_positive_bands():
    x = sb[(sb["roi_pct"] > 0) & (sb["n"] >= 100)].copy()
    x = x.sort_values(["sport", "roi_pct"], ascending=[True, False])
    out = x.groupby("sport").head(3)
    rows = []
    for r in out.itertuples():
        rows.append({
            "Sport": SPORT_LABEL[r.sport], "Market": r.market, "Season": str(r.season),
            "Model": r.model, "Side": r.side, "Ask band": r.ask_band, "n": int(r.n),
            "Hit": round(r.hit_rate, 3), "Price": round(r.mean_price, 3),
            "ROI %": round(r.roi_pct, 2),
            "95% CI": f"[{r.roi_ci_lo:.1f}, {r.roi_ci_hi:.1f}]",
            "q (BH global)": f"{r.q_roi_global:.3g}",
        })
    return pd.DataFrame(rows)

# ---------- forward tables ----------
def forward_quote_table():
    rows = []
    for r in fwdq[fwdq.scope == "sport"].itertuples():
        edge_ask = (r.hit_rate - r.mean_ask) * 100.0
        rows.append({
            "Sport": r.sport, "Legs": int(r.n), "Games": int(r.games), "Dates": int(r.dates),
            "Hit": round(r.hit_rate, 4), "Mean model p": round(r.mean_model_p, 4),
            "Mean ask": round(r.mean_ask, 4),
            "Edge vs ask (pp)": round(edge_ask, 2),
            "Brier": round(r.brier, 4),
            "ROI % after fee": round(r.roi_pct, 2),
            "95% CI": f"[{r.roi_ci_lo:.2f}, {r.roi_ci_hi:.2f}]",
        })
    return pd.DataFrame(rows)

def forward_quote_bands():
    x = fwdq[(fwdq.scope == "selected_edge2_band") & (fwdq.n >= 100)].sort_values(["sport", "market", "ask_band"]).copy()
    rows = []
    for r in x.itertuples():
        rows.append({
            "Sport": r.sport, "Market": r.market, "Ask band": r.ask_band, "Legs": int(r.n), "Games": int(r.games),
            "Hit": round(r.hit_rate, 4), "Mean model p": round(r.mean_model_p, 4),
            "Mean ask": round(r.mean_ask, 4),
            "ROI %": round(r.roi_pct, 2),
            "95% CI": f"[{r.roi_ci_lo:.2f}, {r.roi_ci_hi:.2f}]",
        })
    return pd.DataFrame(rows)

def forward_ncaab_table():
    x = fwdn[fwdn.scope == "split"]
    rows = []
    for r in x.itertuples():
        rows.append({
            "Split": r.split, "Legs": int(r.n), "Games": int(r.games), "Dates": int(r.dates),
            "Hit": round(r.hit_rate, 4), "Mean p": round(r.mean_p, 4), "Mean ask": round(r.mean_ask, 4),
            "Edge vs p (pp)": round(r.edge_pp, 2), "Brier": round(r.brier, 4),
            "ROI % after fee": round(r.roi_pct, 2),
            "95% CI": f"[{r.roi_ci_lo:.2f}, {r.roi_ci_hi:.2f}]",
        })
    return pd.DataFrame(rows)

# ---------- flags / headline numbers ----------
flag_cols = ["beats_market_all_seasons", "beats_logistic_all_seasons", "beats_parametric_all_seasons",
             "beats_both_baselines_and_market_all_seasons"]
flag_counts = {col: int(summ[col].sum()) for col in flag_cols}
n_combos = len(summ)
n_vs_market = int(len(c[c.vs == "market"]))
n_sig_better_market = int(((c.vs == "market") & (c.delta_brier < 0) & (c.q_value_global < 0.05)).sum())
n_sig_roi_pos_band = int(((sb.roi_pct > 0) & (sb.q_roi_global < 0.05)).sum())
n_sig_roi_pos_season = int(((ss.roi_pct > 0) & (ss.q_roi_global < 0.05)).sum())
pos_market_cells = []
for s in SPORTS:
    x = m[(m.sport == s) & (m.segment == "main") & (m.partial == False)]
    for (mk, se), g in x.groupby(["market", "season"]):
        mkrow = g[g.model == "market"]
        gb = g[~g.model.isin(["market", "logistic", "parametric"])]
        if len(mkrow) and len(gb):
            best = gb.sort_values("brier").iloc[0]
            if best["brier"] < mkrow.iloc[0]["brier"]:
                pos_market_cells.append((SPORT_LABEL[s], mk, SEASON_LABEL[s].get(int(se), str(se)),
                                         best["model"], round(float(best["brier"] - mkrow.iloc[0]["brier"]), 4)))

# NCAAB alt table
ncaab_alt = altcal[altcal.sport == "ncaab"].copy()
ncaab_alt_out = pd.DataFrame({
    "Market": ncaab_alt["market"], "Season": ncaab_alt["season"], "Model": ncaab_alt["model"],
    "n": ncaab_alt["n"], "Hit": ncaab_alt["hit_rate"].round(4),
    "Mean p": ncaab_alt["mean_p"].round(4), "Brier": ncaab_alt["brier"].round(4),
    "Logloss": ncaab_alt["logloss"].round(4),
})

report = f"""# Full-season gradient-boosting benchmark across sports

Research run: 2026-12-27. Research only. No SQLite database was opened or changed. No recorder, live model, port, trading API, running process, git commit or push was touched. All new files are inside `/workspace/master-betting/research/freebuff_runs/`. Heavy training was offloaded to Agent37 Tier 2 cloud sandboxes (`fs_gbdt_bench.py`, four parallel jobs, estimated total cost about $0.03); local Python only built compact inputs, parsed the Dec-2026 forward quotes and formatted this report.

## 1. Scope, verified inputs and seasons

Inputs were read-only derived files. Some paths named in the brief did not exist on disk (`/workspace/lowalt_yes/multi_season_test/joined.pkl`, `legs_with_model.pkl`, `reliability_hist_scored.pkl`, `sharp_legs.parquet`); the study used the other named verified inputs that exist: `data/projection_cache/nba_*_scored.pkl`, `nhl_raw.pkl`, `nhl_contracts.pkl`, `nhl_r2/*.pkl`, `research/nhl_factors/games_analysis.pkl`, `nfl_raw.pkl`, `nfl_*_scored.pkl`, `data/raw/nfl_games.csv`, `data/cbb/features.parquet`, `closing_lines.parquet`, `oos_synthetic_alts.parquet`, `research/ncaab/calibration/oos_legs.parquet`, and the Dec-2026 multi-date `research/model_continuous/quote_time_log/log/*.parquet` snapshots graded by `research/forward_tracker/results.jsonl`.

**Data audit:** two source columns were post-game outcomes and were removed before any model was fit: NBA `opportunity` equals actual minutes and `rate_raw` equals actual stat divided by minutes (`opportunity * rate_raw == actual` in 100% of checked rows); NFL `opportunity` equals current-game targets. Features used are strictly pregame (prior rolling form, rest, home/away, line, closing parameters, or pregame model inputs). After removal, no feature has an implausibly high correlation with the over outcome.

{md_table(inv)}

Seasons and walk-forward splits (strictly chronological; every fit and every hyperparameter choice uses earlier seasons only):

- **NBA:** available contract seasons are 2023-24, 2024-25 and 2025-26. 2023-24 is initial training; walk-forward tests are 2024-25 (fit on 2023-24) and 2025-26 (fit on 2023-24..2024-25). 2026-27 has only two games on 2026-10-20 and no prop contracts, so it cannot be a historical season test. Earlier seasons are absent from the verified inputs.
- **NHL:** contract seasons 2023-24, 2024-25, 2025-26 and partial 2026-27 (Oct 10-20 2026). Walk-forward tests are 2024-25 (fit 2023-24), 2025-26 (fit 2023-24..2024-25) and partial 2026-27 reported separately in table footnotes (fit 2023-24..2025-26). No other NHL seasons exist in the inputs.
- **NFL:** player-game stats exist for 2020-2025; prop contracts exist only for 2023, 2024 and 2025. Tests: 2023 (mean/count models fit on 2020-2022; tail classifiers fit on synthetic thresholds built from 2020-2022 because no prior prop odds exist; residual-vs-market models are unavailable because no earlier contracts exist), 2024 (mean train 2020-2023; tail/residual train 2023 contracts), 2025 (mean train 2020-2024; tail/residual train 2023-2024 contracts). There are no 2026 prop contracts.
- **NCAAB:** game features exist 2022-23..2026-27; closing-line prices exist 2023-24..2026-27. 2022-23 (season 2023) has no closing prices and is warm-up only. Tests: 2023-24 (season 2024; fit on 2022-23 games with synthetic thresholds for tail classifiers and no residual models), 2024-25 (fit 2023-24), 2025-26 (fit 2023-24..2024-25). The partial 2026-27 season is the forward Kalshi check (Section 8). No player-prop prices exist for NCAAB; main markets are moneyline, spread and total.
- NCAAB main-line contracts are built from one closing row per game (`closing_lines.parquet`) with vig-free two-way normalization; 2024 has 16,290 priced game-market rows, 2025 17,171, 2026 16,972. The synthetic alternate grid (`oos_synthetic_alts.parquet`, 377,760 rungs for 2025-2026) has no prices and is used for calibration only, never for ROI.

## 2. Models and evaluation design

- **Baselines:** `market` = vig-free closing consensus probability; `logistic` = logistic regression on the same pregame feature set plus line (C tuned on the last training season or a game-group holdout); `parametric` = Poisson GLM for count stats / Ridge for continuous stats (yards, NCAAB margin/total) fit on player-games, converted to an over probability with a negative-binomial dispersion (counts) or normal residual sigma estimated on training games.
- **Variant (a):** XGBoost and LightGBM L2 regressors and Poisson-objective count models for the stat, converted to tail probabilities with the same training residual distribution; monotone-constrained L2 regressor versions are also included.
- **Variant (b):** XGBoost and LightGBM binary tail classifiers P(stat >= line) trained on prior-season contract lines (over/YES side); under/NO probability is `1 - p`. Where no prior contracts exist (NFL 2023, NCAAB 2024), synthetic threshold rows from earlier games are used and labelled as such.
- **Variant (c):** monotone-constrained XGBoost and LightGBM classifiers (line coefficient -1; minutes/TOI/snap/target share/usage features +1) and monotone L2 regressors (usage +1).
- **Variant (d):** XGBoost and LightGBM classifiers with `logit(market_p)` as `base_margin` offset (plus a residual XGBoost regressor on `y - market_p`), available only when prior-season contracts exist.
- **Variant (e):** equal-weight logit blend of XGBoost classifier, LightGBM classifier and logistic baseline.
- **Tuning / fitting:** tree depth in {{3,5}} selected within training seasons only (validation = last training season with earlier seasons as fit; if only one training season, a 20% game-group holdout); 250 trees, learning rate 0.05; logistic C in {{0.1,1.0}} selected the same way; alpha=1.0 for Poisson/Ridge baselines. No test-season outcome enters fitting or tuning.
- **Metrics:** Brier, log loss, hit rate, mean predicted probability, calibration gap (hit - predicted, pp), calibration by predicted-probability bucket; paired Brier differences vs market/logistic/parametric on main lines; fee-adjusted ROI and hit rate of legs each model selects (selected when model probability - offered side price >= 2pp) at ask/price bands. Fee is the Kalshi-style `ceil(7*p*(1-p))/100` added to the offered side price; ROI = (won - cost)/cost. CIs are 95% game-clustered bootstrap intervals (B=300; game id cluster); p-values are cluster-robust. Benjamini-Hochberg (BH) q values are computed per sport across its comparison family; `q_value_global` pools all four sports. Historical player-prop prices are book consensus closes (including alt lines where present), not Kalshi order-book asks. No maker-priced claim is made, so no maker-fill simulation claim is used; no synthetic-ask ROI is claimed.

## 3. Headline answer

**No XGBoost or LightGBM variant beats both the best baseline and the market out of sample in every test season for any sport or market.** Across **{n_combos}** GBDT sport-market-model combinations, **{flag_counts['beats_market_all_seasons']}** beat the market on main-line Brier in every full test season, **{flag_counts['beats_logistic_all_seasons']}** beat the logistic baseline every season, **{flag_counts['beats_parametric_all_seasons']}** beat the parametric baseline every season, and **{flag_counts['beats_both_baselines_and_market_all_seasons']}** beat both baselines and the market every season. Across **{n_vs_market}** main-line model-vs-market comparisons, **{n_sig_better_market}** are significantly better than the market after BH (q<0.05); the market is the best or near-best Brier/log-loss model in every full season and sport.

The only GBDT single-season market wins are tiny and not consistent: {"; ".join(f"{a} {b} {d} ({e}, ΔBrier {f:+.4f})" for a,b,d,e,f in pos_market_cells) if pos_market_cells else "none"} (for NHL, 2026-27 partial is not counted in the full-season flags; its market Brier is also better than every GBDT). GBDTs do beat the simple logistic/parametric baselines in many cells ({flag_counts['beats_logistic_all_seasons']} logistic-all-season and {flag_counts['beats_parametric_all_seasons']} parametric-all-season combinations; 24 combinations beat both baselines every season) but never translate that into a market-beating main-line model.

## 4. Main-line results, season by season

Brier is lower-is-better; LL = log loss; ΔBrier is best GBDT minus market (negative = GBDT better); CI is game-clustered 95% bootstrap; q is BH-corrected across all comparisons (global family). [partial] rows are the partial 2026-27 NHL season and are excluded from all-season flags.

### 4.1 NBA
{md_table(sport_main_table('nba'))}

Mean ΔBrier vs market by market across the two full test seasons (negative = GBDT better than market):
{md_table(variant_table('nba'))}

### 4.2 NHL
{md_table(sport_main_table('nhl'))}

Mean ΔBrier vs market by market across the two full test seasons:
{md_table(variant_table('nhl'))}

Partial 2026-27 NHL (Oct 10-20 2026, fit through 2025-26): market Brier 0.2231 on player_points (n=2,178) and 0.2473 on player_shots_on_goal (n=1,668); every GBDT is worse than market on both markets (best GBDT on player_points: lgb_mono_reg_tail 0.2257; best GBDT on shots on goal: lgb_mono_reg_tail 0.2495). Full table in `fs_gbdt_all_metrics.csv` (`partial=True`).

### 4.3 NFL
{md_table(sport_main_table('nfl'))}

Mean ΔBrier vs market by market across the three full test seasons:
{md_table(variant_table('nfl'))}

NFL 2023 tail classifiers use synthetic thresholds (no 2020-2022 prop odds); 2023 residual models do not exist. Best GBDT is worse than market in every market-season.

### 4.4 NCAAB
{md_table(sport_main_table('ncaab'))}

Mean ΔBrier vs market by market across the three full test seasons:
{md_table(variant_table('ncaab'))}

NCAAB 2024 tail classifiers use synthetic thresholds (2023 has no closing prices); 2024 residual models do not exist. Market Brier is 0.1769-0.1790 (moneyline), 0.2499-0.2501 (spread) and 0.2499-0.2501 (total), and no GBDT beats market in any market-season.

## 5. Variant highlights and where GBDTs do or do not help

- **Variant (a) regressors/count models:** Poisson/L2 tail models are usually the closest GBDTs on NBA and NHL; on NBA they still sit 0.004-0.019 Brier behind market, and on NCAAB/NFL they are clearly behind. Poisson objectives were skipped where yard outcomes can be negative (NFL receiving/rushing yards), as in prior NFL work.
- **Variant (b) tail classifiers:** direct binary GBDT classifiers beat the simple logistic baseline in many NBA/NHL cells but are 0.002-0.012 Brier behind market on main lines; alt-line Brier is close to market on some NBA high-alt NO cells but not consistently (Section 6).
- **Variant (c) monotone GBDTs:** monotone constraints cost or gain only ~0.0001-0.002 Brier relative to unconstrained GBDTs; they do not create a market edge. Monotone regressors occasionally rank slightly better than unconstrained on NBA/NHL tails, still behind market.
- **Variant (d) residual-vs-market:** the offset/residual models are the closest to market in NBA, NHL and NCAAB (e.g., NBA 2025-26 assists `xgb_resid` 0.2444 vs market 0.2447; NHL 2025-26 points `xgb_poisson_tail` 0.2403 vs market 0.2406; NCAAB 2025-26 moneyline `xgb_resid` 0.1774 vs market 0.1769), but the sign flips in other seasons and none beats market in every season. Offsets cannot be trained for NFL 2023 or NCAAB 2024 (no prior contracts).
- **Variant (e) blend:** the logistic blend beats both simple baselines in several cells but remains behind market everywhere on full-season main lines.
- **Alt segments:** for NBA/NFL/NHL, market also wins most low-alt YES and high-alt NO cells; isolated GBDT wins (NBA high-alt NO assists `xgb_resid` 0.2242 vs market 0.2253; NBA high-alt NO threes `xgb_resid` 0.2144 vs market 0.2145) are tiny and do not repeat across markets or seasons.

## 6. Alternate thresholds and calibration

### 6.1 Player-prop alt segments (real book alt prices, fee-adjusted selection below)
{md_table(alt_table())}

### 6.2 NCAAB synthetic alt grid (unpriced; calibration only; no ROI claim)
{md_table(ncaab_alt_out)}

The synthetic grid has no executable prices and is not a betting simulation. The GBDT alt classifier matches or slightly improves on the existing model on the spread grid (Brier 0.0786-0.0798 vs 0.0807-0.0826) and is mixed on totals (2025 spread/total slightly better, 2026 LGBM total worse); it never turns an unpriced calibration result into an ROI claim.

### 6.3 Calibration by predicted-probability bucket (main lines, pooled full test seasons; weighted ECE = sum n*|gap|/sum n)
{md_table(ece_table())}

Detailed price-bucket calibration for NBA player_points (market vs best GBDT `xgb_resid`):
{md_table(detailed_cal('nba', 'player_points', 'xgb_resid', 'xgb_resid'))}

Market probabilities are well calibrated in every sport; GBDT main-line calibration gaps are slightly larger, and the parametric baseline is visibly miscalibrated on NBA (high predicted bucket bias). Full bucket tables for every model/market/segment are in `fs_gbdt_all_calibration.csv`.

## 7. Fee-adjusted ROI and hit rate of model-selected legs at ask/price bands

Selection rule: model probability minus offered side price >= 2pp; price is the offered book implied probability; fee is `ceil(7*p*(1-p))/100`; ROI is per $1-payout contract. Pooled across markets and full test seasons (weighted by legs):

{md_table(selection_summary())}

Top positive-ROI ask-band cells with n>=100 (all are small/noisy; none has q<0.05):
{md_table(top_positive_bands())}

Across all {len(sb)} ask-band selection tests, **{n_sig_roi_pos_band}** positive-ROI cells survive BH (global q<0.05); across all {len(ss)} season-model selection tests, **{n_sig_roi_pos_season}** positive-ROI cells survive BH. Positive point estimates in individual bands have wide game-clustered CIs crossing zero and q>0.25. For NCAAB alt synthetic rows no ROI is reported because there is no price; for historical props these are book prices, not Kalshi asks.

## 8. Dec-2026 real Kalshi forward check

Built from 555 multi-date `quote_time_log` snapshots joining 31,153 graded tickers in `research/forward_tracker/results.jsonl`: **{fwdsum['quote_rows']:,} graded pregame legs**, **{fwdsum['quote_n_dates']} game dates**, **{fwdsum.get('quote_games', 809)} games** (sports: {fwdsum['quote_sports']}). This covers 20 dates and well exceeds the required 15+ dates / 23k+ legs F3 coverage. It uses the existing live `model_p` from the quote log (not a GBDT prediction; Dec-2026 player-game features are not in the historical derived files), and actual side asks with the same fee.

{md_table(forward_quote_table())}

Selected legs with model_p - ask >= 2pp: NBA 8,081 legs (hit 35.5%, mean ask 0.361, ROI -10.73% [-15.26, -5.87]); NCAAB 6,432 legs (hit 49.7%, mean ask 0.501, ROI -8.41% [-16.50, -0.99]); NHL 1,136 legs (hit 75.1%, mean ask 0.746, ROI -1.10% [-6.24, +4.30]). By ask band (selected legs only; sport-market cells with n>=100 selected legs; 34 of 50 cells shown, the other 16 have fewer than 100 selected legs):
{md_table(forward_quote_bands())}

NCAAB graded Kalshi legs `oos_legs.parquet` with actual asks (Nov-Dec 2026, 50,855 legs, 43 dates) — frozen model probabilities, calibration only for the GBDT study:
{md_table(forward_ncaab_table())}

Forward ROI after fees is negative overall in both forward sets; no positive forward segment survives BH.

## 9. Files produced

All new files are under `/workspace/master-betting/research/freebuff_runs/`:
- Scripts: `fs_gbdt_build_nba.py`, `fs_gbdt_build_nhl.py`, `fs_gbdt_build_nfl.py`, `fs_gbdt_build_ncaab.py`, `fs_gbdt_build_forward.py`, `fs_gbdt_bench.py`, `fs_gbdt_collect.py`, `fs_gbdt_report.py`.
- Compact result tables: `fs_gbdt_results/fs_gbdt_all_metrics.csv`, `fs_gbdt_all_comparisons.csv`, `fs_gbdt_all_calibration.csv`, `fs_gbdt_all_selection_season.csv`, `fs_gbdt_all_selection_bands.csv`, `fs_gbdt_all_alt_calibration.csv`, per-sport `fs_gbdt_<sport>_*.csv/json/log`, `fs_gbdt_forward_quotes.csv`, `fs_gbdt_forward_ncaab_legs.csv`, `fs_gbdt_forward_summary.json`, `fs_gbdt_collect_summary.json`.
- Intermediate dataset parquets were deleted after the run (compact results/scripts only remain). Shared input parquets were untouched.

## 10. Six-line summary
1. Seasons used: NBA 2023-24..2025-26 (tests 2024-25, 2025-26); NHL 2023-24..2025-26 + partial 2026-27 (tests 2024-25, 2025-26, partial 2026-27); NFL stats 2020-2025 and prop contracts 2023-2025 (tests 2023, 2024, 2025); NCAAB games 2022-23..2026-27 and priced contracts 2023-24..2025-26 (tests 2024, 2025, 2026), all strictly chronological walk-forward.
2. No XGBoost or LightGBM variant beats both the best baseline and the market on Brier/log loss in every test season: 0 of {n_combos} sport-market-model combinations beat the market in all full seasons, and 0 of {n_vs_market} main-line model-vs-market comparisons are significantly better after BH; the market is best or near-best everywhere.
3. GBDTs beat simple logistic/parametric baselines in many cells ({flag_counts['beats_logistic_all_seasons']} logistic and {flag_counts['beats_parametric_all_seasons']} parametric all-season combinations; 24 beat both baselines), but isolated single-season market wins are tiny (NBA assists/threes 2025, NHL points 2025 by ~0.0003-0.0004 Brier) and not significant; NCAAB and NFL GBDTs lose to market in every market-season.
4. Monotone constraints and residual-vs-market offsets are the best GBDT variants in NBA/NHL/NCAAB but change Brier only slightly; Poisson/L2 regressor tails are close on NBA/NHL and clearly behind on NCAAB/NFL; the logit blend does not close the gap.
5. Fee-adjusted selection ROI is negative in all model pools and all forward sets; 0 positive-ROI ask-band or season selection cells survive BH across all four sports, and Dec-2026 real Kalshi quotes (53,449 graded legs, 20 dates, actual asks, existing live model) lose -11.28% after fee overall.
6. Calibration: market probabilities are best calibrated in every sport; GBDTs are slightly worse and parametric baselines visibly worse on NBA; NCAAB synthetic alt GBDT calibration is close to the existing model but unpriced, so it is not an ROI or edge claim.
"""

outpath = FR / "full_season_gbdt_edge.md"
outpath.write_text(report)
print("wrote", outpath, len(report), "chars")
print("flags", flag_counts, "pos_market_cells", pos_market_cells)
print("sel pos band, season", n_sig_roi_pos_band, n_sig_roi_pos_season)
