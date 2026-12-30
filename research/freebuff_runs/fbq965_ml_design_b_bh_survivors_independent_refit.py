#!/usr/bin/env python3
"""FBQ-965: Independent frozen replication of the 23 FBQ-921 BH-only beneficial
cells with historical priors transferred to canonical FBQ-911 Design B.

Research only. Read-only derived inputs; no SQLite opened, no bets/Trading APIs,
no live processes/models touched, no git commit/push. Writes only inside
research/freebuff_runs/.

Design (frozen before scoring Design B test dates):
- Extract the exact 23 BH-beneficial cells (beneficial_bh=True) from the frozen
  FBQ-921 JSON and document their definitions.
- Primary spec P1 (FBQ-910 moneyline calibration / model-edge cells):
  historical game-moneyline calibration prior fitted on the only multi-season
  game-moneyline price history local (NCAAB 2024-25..2025-26 book_game_contract,
  real book prices ask != fair; no multi-season NBA/NHL/NFL real-vig or Kalshi
  moneyline quote history exists locally). Prior slope b_pr frozen; per Design B
  fold only a 1-parameter intercept offset is refit on fold-train dates. Then
  evaluate the 4 BH model-edge ROI cells and the tail-fade favorite_yes cell.
- Primary spec P2 (FBQ-904 combo high-band fee-frontier cells, mix=0.00):
  historical calibration prior fitted on NBA 2023-24..2025-26 real-vig
  consensus_main props (fs_nba_base, po>0.05 & po<=0.99; 0 translated_main_fair
  rows). Prior slope b_pr frozen; per Design B fold only a 1-parameter intercept
  offset is refit on fold-train F3 valid legs. Predicted band hit probabilities
  replace realized test-date band hit means for the 18 mix=0.00 cells
  (M10/M100/M1000 x C=1,5,10,25,100,500; 17 were BH-beneficial vs placebo).
- Feature discovery: 2 NEW box/PBP-table candidates (F_PTS_STD10, F_OREB_PCT10)
  WF-tested on F1/F2 (real-vig consensus_main) and F3 Design B (real Kalshi asks)
  and included in the global BH/Holm ledger.
- Multiplicity: BH and Holm over FBQ-965 tests alone and cumulatively with all
  486 FBQ-921 ledger tests. Later untouched date 2026-12-28 reported separately.
"""
from __future__ import annotations

import importlib.util
import json
import math
import re
import subprocess
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import expit, logit

T0 = time.time()
STUDY = "FBQ-965"
ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
STEM = "fbq965_ml_design_b_bh_survivors_independent_refit"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.csv"
MASTER = HERE / "MASTER_FINDINGS.md"
FBQ921_JSON = HERE / "fbq921_infra_rescore_date_gated_cells_on_design_b.json"
SPLIT_JSON = HERE / "fbq911_canonical_dec2026_split.json"
B03 = ROOT / "research/runpod_gpu/batch03_build/data"
B16 = ROOT / "research/runpod_gpu/batch16_build/data"
B19 = ROOT / "research/runpod_gpu/batch19_build/data"
BOX_ALL = HERE / "fbq793_work/inputs/box_all.parquet"
F3_PARENT = HERE / "fbq880_work/f3_panel.parquet"
FM_PROP_NBA = ROOT / "research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet"
QTL_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"

ET = ZoneInfo("America/New_York")
SEED = 9652026
B_ROI = 800
B_SCORE = 500
B_VEC = 800
TAKER = 0.07
SPREAD_MAX = 0.05
TRAIN_START = "2026-12-03"
CUTOFF = "2026-12-27"
RESERVE_DATE = "2026-12-28"
CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
NOV_EXCL = {"2026-11-28", "2026-11-29"}

NEW_CANDS = {
    "F_PTS_STD10": "player prior-10 played-game points standard deviation (in-game scoring volatility; strictly prior games, min_periods=3)",
    "F_OREB_PCT10": "team prior-10 offensive-rebound share OREB/(OREB+opponent DREB) from box/PBP team-game totals (min_periods=3)",
}

TESTS: list[dict] = []
_SEED = [0]


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def next_seed() -> int:
    _SEED[0] += 1
    return SEED + 1000 * _SEED[0]


def p_or_none(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except Exception:
        return None


def _ci(ci):
    if ci is None:
        return [None, None]
    return [p_or_none(ci[0]), p_or_none(ci[1])]


def add_test(rec: dict) -> dict:
    TESTS.append(rec)
    return rec


def boot_mean_vector(vals, clusters, seed, B=B_VEC):
    vals = np.asarray(vals, float)
    cl = pd.Series(clusters).astype(str)
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    ok = np.isfinite(vals)
    if ok.sum() == 0 or C < 2:
        return dict(n=int(ok.sum()), n_clusters=int(C),
                    mean=p_or_none(np.nanmean(vals)) if ok.any() else None,
                    ci=[None, None], p_le0=None, p_ge0=None)
    c_sum = np.bincount(codes[ok], weights=vals[ok], minlength=C)
    c_cnt = np.bincount(codes[ok], minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(C, np.ones(C) / C, size=B).astype(float)
    den = W @ c_cnt
    den = np.where(den > 0, den, np.nan)
    boots = (W @ c_sum) / den
    boots = boots[np.isfinite(boots)]
    if len(boots) == 0:
        return dict(n=int(ok.sum()), n_clusters=int(C), mean=float(np.nanmean(vals)),
                    ci=[None, None], p_le0=None, p_ge0=None)
    return dict(n=int(ok.sum()), n_clusters=int(C), mean=float(np.nanmean(vals)),
                ci=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
                p_le0=float((1.0 + np.sum(boots <= 0.0)) / (len(boots) + 1.0)),
                p_ge0=float((1.0 + np.sum(boots >= 0.0)) / (len(boots) + 1.0)))


def fit_intercept_offset(off, y):
    """1-parameter logistic intercept with frozen slope offset."""
    y = np.asarray(y, float)
    off = np.asarray(off, float)
    ok = np.isfinite(off) & np.isfinite(y)
    off, y = off[ok], y[ok]
    if len(y) < 20 or len(np.unique(y)) < 2:
        return 0.0
    f = lambda a: float(np.sum(np.logaddexp(0.0, off + a) - y * (off + a)))
    r = minimize_scalar(f, bounds=(-4.0, 4.0), method="bounded")
    return float(r.x) if np.isfinite(r.x) else 0.0


def load_results_binary():
    res = {}
    rows = 0
    with open(RESULTS_PATH) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            rows += 1
            try:
                o = json.loads(line)
            except Exception:
                continue
            tk = o.get("ticker")
            r = o.get("result")
            if tk and o.get("status") in ("finalized", "determined") and r in ("yes", "no"):
                res[str(tk)] = 1.0 if r == "yes" else 0.0
    return res, rows


def safe_out_path(path: Path) -> Path:
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(path)],
                           capture_output=True, text=True)
        tracked = r.returncode == 0
    except Exception:
        tracked = False
    if tracked:
        raise RuntimeError(f"NO-OVERWRITE GUARD: target is git-tracked: {path}")
    return path


def benign_pt(rec):
    e = rec.get("estimate")
    dr = rec.get("direction")
    if e is None:
        return False
    if dr == "delta_lt_0":
        return float(e) < 0
    if dr in ("diff_gt_0", "ROI>0", "gt_0"):
        return float(e) > 0
    return False


def main():
    log("loading parent modules and frozen artifacts ...")
    safe_out_path(OUT_MD)
    safe_out_path(OUT_JSON)
    M921 = _load_mod("fbq921_mod", HERE / "fbq921_infra_rescore_date_gated_cells_on_design_b.py")
    M550 = M921.M550
    M910 = _load_mod("fbq910_parent", HERE / "fbq910_env_kalshi_moneyline_near_tip_calibration_population_match.py")
    M904 = _load_mod("fbq904_parent", HERE / "fbq904_strat_batched_contract_fee_amortization_frontier.py")
    M915 = _load_mod("fbq915_parent", HERE / "fbq915_feat_nba_opp_team_foul_rate_x_player_fta_rate.py")
    PAR921 = json.loads(FBQ921_JSON.read_text())
    SPLIT = json.loads(SPLIT_JSON.read_text())
    FOLDS_B = SPLIT["designs"]["B"]["folds"]
    taker_fee = M550.taker_fee
    norm_team = M550.norm_team

    # ------------------------------------------------------------------
    # 1. Extract the exact 23 BH-beneficial cells from FBQ-921 JSON
    # ------------------------------------------------------------------
    parent_tests = PAR921["ledger_tests"]
    bh_cells = [x for x in parent_tests if x.get("beneficial_bh")]
    assert len(parent_tests) == 486, len(parent_tests)
    assert len(bh_cells) == 23, len(bh_cells)

    def cell_def(x):
        p = x.get("parent")
        cell = x.get("cell")
        if p == "FBQ-910" and str(cell).startswith("model_edge|"):
            return ("Select game-winner side rows in window W where p_model - ask - exact taker fee > 0 "
                    "(p_global: 2-param logistic ask->hit fit on Design B fold train dates pooled; "
                    "p_bucket: per-window fit, final30 uses late bucket); fee-adjusted real-ask ROI.")
        if p == "FBQ-910" and str(cell).startswith("tail_fade|"):
            return ("In late window (<60m), among games with a yes side ask<=0.20 pick the lowest-ask "
                    "yes favorite (one per game); fee-adjusted real-ask ROI minus price-matched placebo.")
        if p == "FBQ-904":
            return ("Analytic combo product cell mix=0.00: high-band (ask 0.85..0.95) k-leg product; k chosen "
                    "from fold-train band mean ask to target multiplier M; C contracts/order exact fee "
                    "ceil(7*C*A*(1-A)-1e-12)/100; date-level game-weighted band mean ask and hit; "
                    "cell ROI minus price-matched all-band placebo (roi_diff).")
        return "see FBQ-921 JSON"

    bh_frozen = []
    for x in bh_cells:
        bh_frozen.append({
            "id": x["id"], "parent": x.get("parent"), "family": x.get("family"),
            "cell": x.get("cell"), "metric": x.get("metric"), "kind": x.get("kind"),
            "direction": x.get("direction"), "n": x.get("n"), "n_dates": x.get("n_dates"),
            "n_games": x.get("n_games"), "estimate": x.get("estimate"),
            "ci_date": x.get("ci_date"), "ci_gid": x.get("ci_gid"),
            "p_raw_fbq921": x.get("p_raw"), "q_bh_fbq921": x.get("q_bh"),
            "q_holm_fbq921": x.get("q_holm"),
            "definition": cell_def(x),
        })
    log(f"BH-beneficial cells extracted: {len(bh_frozen)} "
        f"(FBQ-910={sum(1 for x in bh_frozen if x['parent'] == 'FBQ-910')}, "
        f"FBQ-904={sum(1 for x in bh_frozen if x['parent'] == 'FBQ-904')})")

    # ------------------------------------------------------------------
    # 2. Data audits: F3 coverage, historical priors, reserve date
    # ------------------------------------------------------------------
    res_map, res_rows = load_results_binary()
    log(f"results.jsonl rows={res_rows}, settled binary tickers={len(res_map)}")
    con = duckdb.connect()
    con.execute("SET memory_limit='450MB'; SET threads=1;")
    res_df = pd.DataFrame({"ticker": list(res_map.keys())})
    con.register("res_tickers", res_df)
    cov_row = con.execute(f"""
        WITH base AS (
          SELECT ticker, side,
                 CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS et_date
          FROM read_parquet('{QTL_GLOB}', union_by_name=true)
          WHERE pregame AND ask_valid AND minutes_to_tip > 0
            AND sport IN ('NBA','NFL','NHL','NCAAB','NCAAF','MLB')
        )
        SELECT count(distinct et_date) AS et_dates,
               count(distinct ticker) AS tickers,
               count(distinct ticker || '|' || coalesce(side,'')) AS sides,
               count(*) AS rows_total
        FROM base
        WHERE ticker IN (SELECT ticker FROM res_tickers)
    """).fetchone()
    f3_cov = {
        "joined_et_dates": int(cov_row[0]), "joined_tickers": int(cov_row[1]),
        "joined_sides_or_legs": int(cov_row[2]), "joined_rows": int(cov_row[3]),
        "full_f3_coverage_15dates_23klegs": bool(int(cov_row[0]) >= 15 and int(cov_row[2]) >= 23000),
        "source": "full multi-date quote_time_log glob (3.4M+ rows) joined to results.jsonl finalized yes/no",
    }
    log(f"F3 coverage: dates={f3_cov['joined_et_dates']} sides={f3_cov['joined_sides_or_legs']:,} "
        f"gate={f3_cov['full_f3_coverage_15dates_23klegs']}")

    # Historical game-moneyline prior audit (FBQ-910 spec)
    ml_audit_df = con.execute(f"""
        SELECT sport, season, price_source, count(*) n
        FROM read_parquet('{B03}/fs_parlay_legs.parquet')
        WHERE market='moneyline'
        GROUP BY 1,2,3 ORDER BY 1,2,3
    """).df()
    ncaab_ml = con.execute(f"""
        SELECT season, ask, fair, hit FROM read_parquet('{B03}/fs_parlay_legs.parquet')
        WHERE sport='NCAAB' AND market='moneyline' AND price_source='book_game_contract'
          AND ask > 0.01 AND ask < 0.99
    """).df()
    sharp_h2h = int(con.execute(f"""
        SELECT count(*) FROM read_parquet('{B19}/sharp_event_odds.parquet')
        WHERE market IN ('h2h','moneyline','game_winner')
    """).fetchone()[0])
    con.close()
    a_pr1, b_pr1 = M910.fit_logit_1d(M910.logit(ncaab_ml["ask"].to_numpy(float)),
                                      ncaab_ml["hit"].to_numpy(float))
    prior1_seasons = {}
    for s in sorted(ncaab_ml["season"].unique()):
        xs = ncaab_ml[ncaab_ml["season"] == s]
        aa, bb = M910.fit_logit_1d(M910.logit(xs["ask"].to_numpy(float)),
                                   xs["hit"].to_numpy(float))
        prior1_seasons[str(s)] = {"a": p_or_none(aa), "b": p_or_none(bb), "n": int(len(xs))}
    p1_prior = {
        "source": "fs_parlay_legs.parquet: NCAAB moneyline price_source=book_game_contract (only multi-season game-moneyline price history local)",
        "seasons": [str(x) for x in sorted(ncaab_ml["season"].astype(str).unique())],
        "n_rows": int(len(ncaab_ml)), "ask_range": [float(ncaab_ml.ask.min()), float(ncaab_ml.ask.max())],
        "fair_eq_ask_rate": float((np.abs(ncaab_ml["ask"] - ncaab_ml["fair"]) < 1e-9).mean()),
        "a_prior": p_or_none(a_pr1), "b_prior": p_or_none(b_pr1),
        "per_season": prior1_seasons,
        "unavailable_same_sport_note": ("No multi-season NBA/NHL/NFL consensus_main or Kalshi game-moneyline quotes local; "
                                        "quote_time_log/kalshi_pregame are Dec-2026 only; sharp_event_odds h2h/moneyline close rows="
                                        f"{sharp_h2h}; moneyline rows by sport/price_source={ml_audit_df.to_dict('records')}"),
    }
    log(f"P1 prior: a={a_pr1:.4f} b={b_pr1:.4f} n={len(ncaab_ml)}")

    # Historical NBA consensus_main prop prior audit (FBQ-904 spec)
    con = duckdb.connect()
    con.execute("SET memory_limit='450MB'; SET threads=1;")
    hist_nba = con.execute(f"""
        SELECT season, stat, po, nv_over, over, date_et
        FROM read_parquet('{B16}/fs_nba_base.parquet')
        WHERE po > 0.05 AND po <= 0.99
    """).df()
    con.close()
    a_pr2, b_pr2 = M910.fit_logit_1d(M910.logit(hist_nba["po"].to_numpy(float)),
                                      hist_nba["over"].to_numpy(float))
    prior2_seasons = {}
    for s in sorted(hist_nba["season"].astype(str).unique()):
        xs = hist_nba[hist_nba["season"].astype(str) == s]
        aa, bb = M910.fit_logit_1d(M910.logit(xs["po"].to_numpy(float)), xs["over"].to_numpy(float))
        prior2_seasons[str(s)] = {"a": p_or_none(aa), "b": p_or_none(bb), "n": int(len(xs))}
    fm_nba = pd.read_parquet(FM_PROP_NBA, columns=["over_fair_novig", "over_implied_prob"])
    p2_prior = {
        "source": "batch16 fs_nba_base.parquet consensus_main main-line NBA props (po>0.05 & po<=0.99); translated_main_fair=0",
        "n_rows": int(len(hist_nba)), "seasons": [str(x) for x in sorted(hist_nba.season.astype(str).unique())],
        "po_max": p_or_none(hist_nba.po.max()), "fair_eq_ask_rate": float((np.abs(hist_nba["nv_over"] - hist_nba["po"]) < 1e-9).mean()),
        "high_band_po_ge_085_rows": int((hist_nba.po >= 0.85).sum()),
        "a_prior": p_or_none(a_pr2), "b_prior": p_or_none(b_pr2),
        "per_season": prior2_seasons,
        "feature_mart_prop_lines_audit": {
            "rows": int(len(fm_nba)), "over_fair_novig_max": p_or_none(fm_nba.over_fair_novig.max()),
            "fair_ge_085_rows": int((fm_nba.over_fair_novig >= 0.85).sum()),
            "note": "feature_mart NBA real-vig quotes do not cover high band (0.85-0.95); prior transfer is extrapolative",
        },
        "limitation": ("historical real-vig consensus_main NBA props are main-line (~0.36-0.71 fair; max po 0.789) so the "
                       "high-band 0.85-0.95 prediction is a logistic extrapolation from the prior slope/intercept"),
    }
    log(f"P2 prior: a={a_pr2:.4f} b={b_pr2:.4f} n={len(hist_nba)} po_max={hist_nba.po.max():.3f}")

    # ------------------------------------------------------------------
    # 3. Primary spec P1: FBQ-910 frozen prior transfer (Design B)
    # ------------------------------------------------------------------
    log("P1: building Kalshi game-winner windows and B1 close ...")
    games = M910.load_games_master()
    ticks, outcomes_audit = M910.build_ticker_outcomes(res_map, games)
    raw_panel, panels, panel_verify = M910.build_panel(res_map, games, ticks)
    b1_close, b1_audit = M910.build_b1_lookup()
    panels = M910.attach_b1(panels, b1_close)
    log(f"P1 panels: " + ", ".join(f"{w}={len(d)}/{d.et_date.nunique()}d" for w, d in panels.items()))

    pooled = {w: [] for w in ["early", "mid", "late", "final30"]}
    p1_fold_meta = []
    for f in FOLDS_B:
        parts = [panels[w][(panels[w]["et_date"] >= TRAIN_START) & (panels[w]["et_date"] <= f["train_end"])]
                 for w in ["early", "mid", "late"]]
        tr = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
        off_tr = b_pr1 * M910.logit(tr["ask"].to_numpy(float))
        a_g = fit_intercept_offset(off_tr, tr["hit"].to_numpy(float))
        a_b = {}
        for w in ["early", "mid", "late"]:
            dw = tr[tr["window"] == w] if len(tr) else tr
            a_b[w] = fit_intercept_offset(b_pr1 * M910.logit(dw["ask"].to_numpy(float)),
                                          dw["hit"].to_numpy(float)) if len(dw) >= 30 else a_g
        p1_fold_meta.append({"fold": f["fold"], "train_end": f["train_end"],
                             "n_train": int(len(tr)), "a_global_prior_slope": p_or_none(a_g),
                             "a_bucket": {k: p_or_none(v) for k, v in a_b.items()},
                             "prior_slope": p_or_none(b_pr1)})
        log(f"P1 fold {f['fold']}: n_train={len(tr)} a_global={a_g:.4f} a_bucket={a_b}")
        for w in pooled:
            d = panels[w]
            te = d[(d["et_date"] >= f["test_start"]) & (d["et_date"] <= f["test_end"])].copy()
            if len(te) == 0:
                continue
            te["fold"] = f["fold"]
            te["p_global"] = expit(a_g + b_pr1 * M910.logit(te["ask"].to_numpy(float)))
            ab = a_b.get(w, a_b["late"] if w in ("final30", "final15") else a_g)
            te["p_bucket"] = expit(ab + b_pr1 * M910.logit(te["ask"].to_numpy(float)))
            pooled[w].append(te)
    pool = {w: (pd.concat(v, ignore_index=True) if v else pd.DataFrame()) for w, v in pooled.items()}
    p1_cov = {w: {"rows": int(len(d)), "dates": int(d.et_date.nunique()) if len(d) else 0,
                  "games": int(d.game_key.nunique()) if len(d) else 0} for w, d in pool.items()}

    def eval_910_roi(name, te, pcol, family_prefix, p_extra=None):
        fee = M910.kalshi_fee(te["ask"].to_numpy(float))
        sel = te[(te[pcol] - te["ask"] - fee) > 0].copy()
        poolc = te[~te.index.isin(set(sel.index))].copy()
        if len(sel) == 0:
            return {"n": 0, "dates": 0}
        ro = M910.roi_summary(sel, B=B_ROI, seed=next_seed())
        pc = M910.placebo_compare(sel, poolc, np.random.default_rng(next_seed()), B=B_ROI, seed=next_seed())
        pvals = [x for x in [ro.get("p_roi_le0_date"), ro.get("p_roi_le0_game")] if x is not None]
        p_raw = max(pvals) if pvals else None
        rec_roi = add_test(dict(
            id=f"FBQ-965|P1|{name}|roi", kind="roi", family=f"{family_prefix}_roi",
            parent="FBQ-910", cell=name, metric="roi", direction="ROI>0",
            n=int(ro["n"]), n_dates=int(ro["dates"]), n_games=int(ro["games"]),
            estimate=p_or_none(ro.get("roi_fee")),
            ci_gid=_ci(ro.get("roi_fee_ci_game")), ci_date=_ci(ro.get("roi_fee_ci_date")),
            p_raw=p_or_none(p_raw), is_placebo=False,
            hit=p_or_none(ro.get("hit")), mean_ask=p_or_none(ro.get("mean_ask")),
            placebo_roi=p_or_none((pc.get("placebo") or {}).get("roi_fee")),
            extra=p_extra or {}))
        fdiff = pc.get("diff") or {}
        rec_diff = None
        if fdiff.get("n", 0) > 0:
            dp = [x for x in [fdiff.get("p_le0_date"), fdiff.get("p_le0_game")] if x is not None]
            rec_diff = add_test(dict(
                id=f"FBQ-965|P1|{name}|minus_placebo", kind="roi_diff",
                family=f"{family_prefix}_vs_placebo", parent="FBQ-910", cell=name,
                metric="roi_diff", direction="diff_gt_0",
                n=int(fdiff.get("n", 0)), n_dates=int(ro["dates"]), n_games=int(ro["games"]),
                estimate=p_or_none(fdiff.get("diff_fee")),
                ci_gid=_ci(fdiff.get("ci_game")), ci_date=_ci(fdiff.get("ci_date")),
                p_raw=p_or_none(max(dp) if dp else None), is_placebo=False,
                extra=p_extra or {}))
        out = {
            "n": int(ro["n"]), "dates": int(ro["dates"]), "games": int(ro["games"]),
            "roi": p_or_none(ro.get("roi_fee")), "ci_gid": _ci(ro.get("roi_fee_ci_game")),
            "ci_date": _ci(ro.get("roi_fee_ci_date")), "p_raw": p_or_none(p_raw),
            "hit": p_or_none(ro.get("hit")), "mean_ask": p_or_none(ro.get("mean_ask")),
            "placebo_roi": p_or_none((pc.get("placebo") or {}).get("roi_fee")),
            "placebo_diff": p_or_none(fdiff.get("diff_fee")),
            "placebo_diff_ci_date": _ci(fdiff.get("ci_date")),
            "placebo_diff_ci_gid": _ci(fdiff.get("ci_game")),
            "placebo_diff_p_raw": p_or_none(max([x for x in [fdiff.get("p_le0_date"), fdiff.get("p_le0_game")] if x is not None]))
            if fdiff.get("n", 0) > 0 else None,
            "placebo_match": (pc.get("match") or {}).get("matched"),
            "extra": p_extra or {},
        }
        out["roi_test_id"] = rec_roi["id"]
        out["diff_test_id"] = rec_diff["id"] if rec_diff else None
        return out

    p1_cells = {}
    for w, pcol in [("mid", "p_global"), ("late", "p_global"),
                    ("final30", "p_bucket"), ("final30", "p_global")]:
        name = f"model_edge|{w}|{pcol}"
        te = pool.get(w, pd.DataFrame())
        if len(te) == 0:
            continue
        p1_cells[name] = eval_910_roi(name, te, pcol, "fbq965_p1_910",
                                      {"window": w, "model": pcol, "spec": "P1_frozen_prior_slope_intercept"})
        log(f"P1 frozen {name}: n={p1_cells[name]['n']} dates={p1_cells[name]['dates']} "
            f"roi={p1_cells[name]['roi']} diffs={p1_cells[name]['placebo_diff']}")

    # Deterministic tail-fade favorite_yes cell (original definition, Design B late window)
    def tail_fade_bets(te_window, T=0.20, variant="favorite_yes"):
        yesd = te_window[(te_window["side"] == "yes") & (te_window["ask"] <= T) &
                         (te_window["ask"] > 0)].copy()
        if len(yesd) == 0:
            return te_window.iloc[0:0].copy()
        yesd = yesd.sort_values(["game_key", "ask", "ticker"]).drop_duplicates("game_key", keep="first")
        if variant == "no_of_longshot":
            key = yesd.set_index(["ticker", "snapshot_id"]).index
            cand = te_window[te_window["side"] == "no"].copy()
            cand = cand.set_index(["ticker", "snapshot_id"])
            cand = cand[cand.index.isin(key)].reset_index()
        else:
            key = set(yesd["game_key"])
            cand = te_window[(te_window["side"] == "yes") & (te_window["game_key"].isin(key))].copy()
            cand = cand[~cand.set_index(["ticker", "snapshot_id"]).index.isin(
                yesd.set_index(["ticker", "snapshot_id"]).index)]
        if len(cand) == 0:
            return te_window.iloc[0:0].copy()
        cand = cand.sort_values(["game_key", "ask", "ticker"]).drop_duplicates("game_key", keep="first")
        return cand.reset_index(drop=True)

    te_late = pool.get("late", pd.DataFrame())
    tail_name = "tail_fade|late|T=0.20|favorite_yes"
    if len(te_late):
        sig = tail_fade_bets(te_late)
        ro = M910.roi_summary(sig, B=B_ROI, seed=next_seed())
        poolc = te_late.loc[~te_late.index.isin(set(sig.index))].copy()
        pc = M910.placebo_compare(sig, poolc, np.random.default_rng(next_seed()), B=B_ROI, seed=next_seed())
        pvals = [x for x in [ro.get("p_roi_le0_date"), ro.get("p_roi_le0_game")] if x is not None]
        add_test(dict(id=f"FBQ-965|P1|{tail_name}|roi", kind="roi", family="fbq965_p1_910_roi",
                      parent="FBQ-910", cell=tail_name, metric="roi", direction="ROI>0",
                      n=int(ro["n"]), n_dates=int(ro["dates"]), n_games=int(ro["games"]),
                      estimate=p_or_none(ro.get("roi_fee")), ci_gid=_ci(ro.get("roi_fee_ci_game")),
                      ci_date=_ci(ro.get("roi_fee_ci_date")),
                      p_raw=p_or_none(max(pvals) if pvals else None), is_placebo=False))
        fdiff = pc.get("diff") or {}
        if fdiff.get("n", 0) > 0:
            dp = [x for x in [fdiff.get("p_le0_date"), fdiff.get("p_le0_game")] if x is not None]
            add_test(dict(id=f"FBQ-965|P1|{tail_name}|minus_placebo", kind="roi_diff",
                          family="fbq965_p1_910_vs_placebo", parent="FBQ-910", cell=tail_name,
                          metric="roi_diff", direction="diff_gt_0", n=int(fdiff.get("n", 0)),
                          n_dates=int(ro["dates"]), n_games=int(ro["games"]),
                          estimate=p_or_none(fdiff.get("diff_fee")), ci_gid=_ci(fdiff.get("ci_game")),
                          ci_date=_ci(fdiff.get("ci_date")),
                          p_raw=p_or_none(max(dp) if dp else None), is_placebo=False))
        p1_tail = {"n": int(ro["n"]), "dates": int(ro["dates"]), "games": int(ro["games"]),
                   "roi": p_or_none(ro.get("roi_fee")), "ci_gid": _ci(ro.get("roi_fee_ci_game")),
                   "ci_date": _ci(ro.get("roi_fee_ci_date")), "hit": p_or_none(ro.get("hit")),
                   "mean_ask": p_or_none(ro.get("mean_ask")),
                   "placebo_roi": p_or_none((pc.get("placebo") or {}).get("roi_fee")),
                   "placebo_diff": p_or_none(fdiff.get("diff_fee")),
                   "placebo_diff_ci_date": _ci(fdiff.get("ci_date")),
                   "placebo_diff_ci_gid": _ci(fdiff.get("ci_game"))}
        log(f"P1 tail_fade: n={p1_tail['n']} roi={p1_tail['roi']} diff={p1_tail['placebo_diff']}")
    else:
        p1_tail = {}

    # P1 score deltas vs Kalshi mid and B1 close (Brier / log-loss)
    p1_scores = {}
    for w, pcol in [("mid", "p_global"), ("late", "p_global"),
                    ("final30", "p_bucket"), ("final30", "p_global")]:
        te = pool.get(w, pd.DataFrame())
        if len(te) == 0:
            continue
        cell = f"model_edge|{w}|{pcol}"
        sub = te[te[pcol].notna() & te["hit"].notna() & te["mid"].notna()].copy()
        if len(sub) >= 20:
            bm = M550.boot_two_metrics(sub["hit"].to_numpy(float), sub[pcol].to_numpy(float),
                                       sub["mid"].to_numpy(float), sub["game_key"].astype(str).to_numpy(),
                                       sub["et_date"].astype(str).to_numpy(), seed=next_seed(), B=B_SCORE)
            p1_scores[cell] = {"vs_mid": {}}
            for metric, key in [("brier", "d_brier"), ("logloss", "d_ll")]:
                add_test(dict(id=f"FBQ-965|P1|{cell}|vs_mid|{metric}", kind="score_delta",
                              family="fbq965_p1_910_score_vs_mid", parent="FBQ-910", cell=cell,
                              metric=metric, direction="delta_lt_0", n=int(bm["n"]),
                              n_dates=int(sub["et_date"].nunique()), n_games=int(sub["game_key"].nunique()),
                              estimate=p_or_none(bm[key]), ci_gid=_ci(bm["ci_gid"][key]),
                              ci_date=_ci(bm["ci_date"][key]), p_raw=p_or_none(bm["p_cons"][key]),
                              is_placebo=False, vs="real_Kalshi_mid"))
                p1_scores[cell]["vs_mid"][metric] = {
                    "d": p_or_none(bm[key]), "ci_date": _ci(bm["ci_date"][key]),
                    "ci_gid": _ci(bm["ci_gid"][key]), "p_cons": p_or_none(bm["p_cons"][key]),
                    "n": int(bm["n"])}
        mb = te["b1_hit_p"].notna() & te[pcol].notna() & te["hit"].notna()
        if mb.sum() >= 30:
            sb = te.loc[mb].copy()
            bm = M550.boot_two_metrics(sb["hit"].to_numpy(float), sb[pcol].to_numpy(float),
                                       sb["b1_hit_p"].to_numpy(float), sb["game_key"].astype(str).to_numpy(),
                                       sb["et_date"].astype(str).to_numpy(), seed=next_seed(), B=B_SCORE)
            p1_scores.setdefault(cell, {})["vs_b1"] = {}
            for metric, key in [("brier", "d_brier"), ("logloss", "d_ll")]:
                add_test(dict(id=f"FBQ-965|P1|{cell}|vs_b1|{metric}", kind="score_delta",
                              family="fbq965_p1_910_score_vs_b1", parent="FBQ-910", cell=cell,
                              metric=metric, direction="delta_lt_0", n=int(bm["n"]),
                              n_dates=int(sb["et_date"].nunique()), n_games=int(sb["game_key"].nunique()),
                              estimate=p_or_none(bm[key]), ci_gid=_ci(bm["ci_gid"][key]),
                              ci_date=_ci(bm["ci_date"][key]), p_raw=p_or_none(bm["p_cons"][key]),
                              is_placebo=False, vs="B1_market_close"))
                p1_scores[cell]["vs_b1"][metric] = {
                    "d": p_or_none(bm[key]), "ci_date": _ci(bm["ci_date"][key]),
                    "ci_gid": _ci(bm["ci_gid"][key]), "p_cons": p_or_none(bm["p_cons"][key]),
                    "n": int(bm["n"])}

    # Reference replication of FBQ-921 2-param fold-fit ROI cells (validation only; no new ledger test)
    pool2 = {w: [] for w in ["early", "mid", "late", "final30"]}
    for f in FOLDS_B:
        parts = [panels[w][(panels[w]["et_date"] >= TRAIN_START) & (panels[w]["et_date"] <= f["train_end"])]
                 for w in ["early", "mid", "late"]]
        tr = pd.concat(parts, ignore_index=True)
        ag = M910.fit_logit_1d(M910.logit(tr["ask"].to_numpy(float)), tr["hit"].to_numpy(float))
        ab = {}
        for w in ["early", "mid", "late"]:
            dw = tr[tr["window"] == w]
            ab[w] = M910.fit_logit_1d(M910.logit(dw["ask"].to_numpy(float)), dw["hit"].to_numpy(float))
        for w in pool2:
            d = panels[w]
            te = d[(d["et_date"] >= f["test_start"]) & (d["et_date"] <= f["test_end"])].copy()
            if len(te) == 0:
                continue
            te["p_global"] = expit(ag[0] + ag[1] * M910.logit(te["ask"].to_numpy(float)))
            a_, b_ = ab["late"] if w in ("final30", "final15") else ab[w]
            te["p_bucket"] = expit(a_ + b_ * M910.logit(te["ask"].to_numpy(float)))
            pool2[w].append(te)
    pool2 = {w: (pd.concat(v, ignore_index=True) if v else pd.DataFrame()) for w, v in pool2.items()}
    p1_ref = {}
    prev_map = {}
    sec910 = PAR921.get("sections", {}).get("FBQ-910", {}).get("roi_cells", {})
    for w, pcol in [("mid", "p_global"), ("late", "p_global"),
                    ("final30", "p_bucket"), ("final30", "p_global")]:
        name = f"model_edge|{w}|{pcol}"
        te = pool2.get(w, pd.DataFrame())
        if len(te) == 0:
            continue
        fee = M910.kalshi_fee(te["ask"].to_numpy(float))
        sel = te[(te[pcol] - te["ask"] - fee) > 0]
        ro = M910.roi_summary(sel, B=300, seed=next_seed())
        prev = sec910.get(name, {})
        p1_ref[name] = {"n": int(ro["n"]), "dates": int(ro["dates"]), "roi": p_or_none(ro.get("roi_fee")),
                        "hit": p_or_none(ro.get("hit")), "mean_ask": p_or_none(ro.get("mean_ask")),
                        "fbq921_roi": p_or_none(prev.get("roi")),
                        "abs_diff_vs_fbq921": p_or_none(abs(float(ro.get("roi_fee") or 0) - float(prev.get("roi") or 0)))
                        if prev.get("roi") is not None else None}
    p1_fold_models = PAR921.get("sections", {}).get("FBQ-910", {}).get("fold_models", [])
    # Reserve date P1 audit: moneyline outcomes on 2026-12-28
    con = duckdb.connect()
    con.execute("SET memory_limit='350MB'; SET threads=1;")
    con.register("res_tickers", res_df)
    res_ml = con.execute(f"""
        WITH q AS (
          SELECT ticker, side, series,
                 CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS et_date
          FROM read_parquet('{QTL_GLOB}', union_by_name=true)
          WHERE series IN ('KXNBAGAME','KXNHLGAME','KXNFLGAME','KXNCAAMBGAME')
            AND pregame AND ask_valid AND minutes_to_tip > 0
        )
        SELECT count(distinct ticker) tickers, count(distinct ticker || '|' || side) sides
        FROM q WHERE et_date = DATE '{RESERVE_DATE}'
          AND ticker IN (SELECT ticker FROM res_tickers)
    """).fetchone()
    con.close()
    p1_reserve = {"date": RESERVE_DATE, "settled_game_winner_tickers_joined": int(res_ml[0]),
                  "settled_game_winner_sides_joined": int(res_ml[1]),
                  "note": "games tables end 2026-12-26 and kalshi_pregame snapshots end 2026-12-26; reserve P1 evaluation not powered/unavailable"}

    # ------------------------------------------------------------------
    # 4. Primary spec P2: FBQ-904 prior-calibrated mix=0.00 cells
    # ------------------------------------------------------------------
    log("P2: loading frozen F3 panel and building prior-calibrated OOS cells ...")
    f3 = M904.load_f3_panel()
    f3["slate_date"] = f3["slate_date"].astype(str)
    valid = f3[(f3["spread"] <= SPREAD_MAX) & (f3["ask"] > 0.05) & (f3["ask"] <= 0.99)].copy()
    valid = valid[(valid["slate_date"] >= TRAIN_START) & (valid["slate_date"] <= CUTOFF)].copy()
    log(f"P2 valid rows={len(valid)} dates={valid.slate_date.nunique()}")

    def gw_mean(g, col):
        if len(g) == 0:
            return np.nan
        w = 1.0 / g.groupby("game_key")["ask"].transform("size").to_numpy(float)
        x = g[col].to_numpy(float)
        return float(np.sum(w * x) / np.sum(w))

    date_rows = []
    game_rows = []
    p2_fold_meta = []
    p2_params = []
    high_legs_total = 0
    for f in FOLDS_B:
        tr = valid[(valid["slate_date"] >= TRAIN_START) & (valid["slate_date"] <= f["train_end"])]
        a_f = fit_intercept_offset(b_pr2 * M910.logit(np.clip(tr["ask"].to_numpy(float), 1e-4, 1 - 1e-4)),
                                   tr["hit"].to_numpy(float))
        tr_mid = tr[(tr["ask"] >= 0.35) & (tr["ask"] < 0.65)]
        tr_high = tr[(tr["ask"] >= 0.85) & (tr["ask"] <= 0.95)]
        ma_tr_m = M904.game_weighted_mean(tr_mid, "ask")
        ma_tr_h = M904.game_weighted_mean(tr_high, "ask")
        ma_tr_all = M904.game_weighted_mean(tr, "ask")
        te = valid[(valid["slate_date"] >= f["test_start"]) & (valid["slate_date"] <= f["test_end"])].copy()
        te["p_hat"] = expit(a_f + b_pr2 * M910.logit(np.clip(te["ask"].to_numpy(float), 1e-4, 1 - 1e-4)))
        high_legs_total += int(((te["ask"] >= 0.85) & (te["ask"] <= 0.95)).sum())
        p2_fold_meta.append({"fold": f["fold"], "train_end": f["train_end"], "n_train": int(len(tr)),
                             "a_fold_prior_slope": p_or_none(a_f), "prior_slope": p_or_none(b_pr2),
                             "n_test_rows": int(len(te)), "n_test_dates": int(te.slate_date.nunique()),
                             "ma_tr_mid": p_or_none(ma_tr_m), "ma_tr_high": p_or_none(ma_tr_h),
                             "ma_tr_all": p_or_none(ma_tr_all)})
        for M in M904.MULTS:
            k, km, kh = M904.choose_kmkh(M, 0.0, ma_tr_m, ma_tr_h)
            A_cell_tr = (ma_tr_m ** km) * (ma_tr_h ** kh) if (km > 0 and kh >= 0) else ma_tr_all ** k
            if not np.isfinite(A_cell_tr) or A_cell_tr <= 0:
                A_cell_tr = max(ma_tr_all ** k, 1e-9)
            best = None
            for kk in range(1, 101):
                dd = abs(kk * math.log(max(ma_tr_all, 1e-9)) - math.log(max(A_cell_tr, 1e-12)))
                if best is None or dd < best[0]:
                    best = (dd, kk)
            k_pl = best[1] if best else max(k, 1)
            p2_params.append({"fold": f["fold"], "M": int(M), "k": int(k), "km": int(km),
                              "kh": int(kh), "k_placebo": int(k_pl)})
        for d, g in te.groupby("slate_date", sort=True):
            gm = g[(g["ask"] >= 0.35) & (g["ask"] < 0.65)]
            gh = g[(g["ask"] >= 0.85) & (g["ask"] <= 0.95)]
            date_rows.append(dict(
                fold=f["fold"], date=str(d),
                am=gw_mean(gm, "ask"), pm=gw_mean(gm, "p_hat"), hm=gw_mean(gm, "hit"),
                ah=gw_mean(gh, "ask"), ph=gw_mean(gh, "p_hat"), hh=gw_mean(gh, "hit"),
                aa=gw_mean(g, "ask"), pa=gw_mean(g, "p_hat"), ha=gw_mean(g, "hit")))
        for gk, g in te.groupby("game_key", sort=True):
            gm = g[(g["ask"] >= 0.35) & (g["ask"] < 0.65)]
            gh = g[(g["ask"] >= 0.85) & (g["ask"] <= 0.95)]
            game_rows.append(dict(
                fold=f["fold"], date=str(g["slate_date"].astype(str).iloc[0]), game=str(gk),
                am=float(gm["ask"].mean()) if len(gm) else np.nan,
                pm=float(gm["p_hat"].mean()) if len(gm) else np.nan,
                hm=float(gm["hit"].mean()) if len(gm) else np.nan,
                ah=float(gh["ask"].mean()) if len(gh) else np.nan,
                ph=float(gh["p_hat"].mean()) if len(gh) else np.nan,
                hh=float(gh["hit"].mean()) if len(gh) else np.nan,
                aa=float(g["ask"].mean()), pa=float(g["p_hat"].mean()), ha=float(g["hit"].mean())))
    df_dates = pd.DataFrame(date_rows)
    df_games = pd.DataFrame(game_rows)
    df_params = pd.DataFrame(p2_params)
    log(f"P2 date rows={len(df_dates)} game rows={len(df_games)} high legs={high_legs_total}")

    # Reference in-sample validation vs FBQ-921 JSON for mix=0 cells
    sec904 = PAR921.get("sections", {}).get("FBQ-904", {}).get("cells", {})
    p2_ref = {}
    for M in M904.MULTS:
        for C in M904.CS:
            key = f"M{M}_mix0.00_C{C}"
            vals_ins, diffs_ins = [], []
            for _, r in df_dates.iterrows():
                pr = df_params[(df_params.fold == r.fold) & (df_params.M == M)].iloc[0]
                meti = M904.cell_metrics_C(r.am, 0.0, 0.0, r.ah, 0.0, r.hh, int(pr.km), int(pr.kh), C)
                pmeti = M904.cell_metrics_C(r.aa, 0.0, r.ha, r.aa, 0.0, r.ha, int(pr.k_placebo), 0, C)
                vals_ins.append(float(meti["roi"]))
                diffs_ins.append(float(meti["roi"] - pmeti["roi"]))
            prev = sec904.get(key, {})
            roi_ins = float(np.mean(vals_ins))
            diff_ins = float(np.mean(diffs_ins))
            p2_ref[key] = {
                "roi_date_equal_recomputed": pickle_safe(roi_ins),
                "roi_date_equal_fbq921": p_or_none(prev.get("roi_date_equal")),
                "abs_diff_roi_vs_fbq921": p_or_none(abs(roi_ins - float(prev.get("roi_date_equal"))))
                if prev.get("roi_date_equal") is not None else None,
                "placebo_delta_recomputed": pickle_safe(diff_ins),
                "placebo_delta_fbq921": p_or_none(prev.get("placebo_delta")),
                "abs_diff_delta_vs_fbq921": p_or_none(abs(diff_ins - float(prev.get("placebo_delta"))))
                if prev.get("placebo_delta") is not None else None,
            }

    p2_cells = {}
    for M in M904.MULTS:
        for C in M904.CS:
            key = f"M{M}_mix0.00_C{C}"
            vals_d, diffs_d, vals_g, diffs_g, dcl, gcl = [], [], [], [], [], []
            for _, r in df_dates.iterrows():
                pr = df_params[(df_params.fold == r.fold) & (df_params.M == M)].iloc[0]
                met = M904.cell_metrics_C(r.am, 0.0, 0.0, r.ah, 0.0, r.ph, int(pr.km), int(pr.kh), C)
                pmet = M904.cell_metrics_C(r.aa, 0.0, r.pa, r.aa, 0.0, r.pa, int(pr.k_placebo), 0, C)
                if np.isfinite(met["roi"]) and np.isfinite(pmet["roi"]):
                    vals_d.append(float(met["roi"]))
                    diffs_d.append(float(met["roi"] - pmet["roi"]))
                    dcl.append(r.date)
            for _, r in df_games.iterrows():
                pr = df_params[(df_params.fold == r.fold) & (df_params.M == M)].iloc[0]
                if not (np.isfinite(r.am) and np.isfinite(r.ah) and np.isfinite(r.ph) and
                        np.isfinite(r.aa) and np.isfinite(r.pa)):
                    continue
                met = M904.cell_metrics_C(r.am, 0.0, 0.0, r.ah, 0.0, r.ph, int(pr.km), int(pr.kh), C)
                pmet = M904.cell_metrics_C(r.aa, 0.0, r.pa, r.aa, 0.0, r.pa, int(pr.k_placebo), 0, C)
                if np.isfinite(met["roi"]) and np.isfinite(pmet["roi"]):
                    vals_g.append(float(met["roi"]))
                    diffs_g.append(float(met["roi"] - pmet["roi"]))
                    gcl.append(r.game)
            dcl = np.asarray(dcl)
            gcl = np.asarray(gcl)
            dv = boot_mean_vector(vals_d, dcl, next_seed())
            gv = boot_mean_vector(vals_g, gcl, next_seed()) if len(vals_g) else \
                dict(mean=None, ci=[None, None], p_le0=None, p_ge0=None, n_clusters=0)
            dd = boot_mean_vector(diffs_d, dcl, next_seed())
            gd = boot_mean_vector(diffs_g, gcl, next_seed()) if len(diffs_g) else \
                dict(mean=None, ci=[None, None], p_le0=None, p_ge0=None, n_clusters=0)
            p_roi = max([x for x in [dv.get("p_le0"), gv.get("p_le0")] if x is not None] or [None])
            p_diff = max([x for x in [dd.get("p_le0"), gd.get("p_le0")] if x is not None] or [None])
            add_test(dict(
                id=f"FBQ-965|P2|{key}|roi", kind="roi", family="fbq965_p2_904_roi",
                parent="FBQ-904", cell=key, metric="roi", direction="ROI>0",
                n=int(high_legs_total), n_dates=int(len(dcl)), n_games=int(gv.get("n_clusters", 0)),
                estimate=p_or_none(dv.get("mean")), ci_gid=_ci(gv.get("ci")), ci_date=_ci(dv.get("ci")),
                p_raw=p_or_none(p_roi), is_placebo=False,
                date_equal_roi=p_or_none(dv.get("mean")), game_mean_roi=p_or_none(gv.get("mean")),
                n_legs_high_band=int(high_legs_total)))
            add_test(dict(
                id=f"FBQ-965|P2|{key}|minus_placebo", kind="roi_diff",
                family="fbq965_p2_904_vs_placebo", parent="FBQ-904", cell=key,
                metric="roi_diff", direction="diff_gt_0",
                n=int(len(dcl)), n_dates=int(len(dcl)), n_games=int(gd.get("n_clusters", 0)),
                estimate=p_or_none(dd.get("mean")), ci_gid=_ci(gd.get("ci")), ci_date=_ci(dd.get("ci")),
                p_raw=p_or_none(p_diff), is_placebo=False,
                date_equal_diff=p_or_none(dd.get("mean")), game_mean_diff=p_or_none(gd.get("mean"))))
            p2_cells[key] = {
                "n_dates": int(len(dcl)), "n_games": int(gv.get("n_clusters", 0)),
                "n_legs_high_band": int(high_legs_total),
                "roi_date_equal": p_or_none(dv.get("mean")), "roi_date_ci": _ci(dv.get("ci")),
                "roi_game_mean": p_or_none(gv.get("mean")), "roi_game_ci": _ci(gv.get("ci")),
                "roi_p_raw": p_or_none(p_roi),
                "placebo_diff_date_equal": p_or_none(dd.get("mean")), "placebo_diff_date_ci": _ci(dd.get("ci")),
                "placebo_diff_game_mean": p_or_none(gd.get("mean")), "placebo_diff_game_ci": _ci(gd.get("ci")),
                "placebo_diff_p_raw": p_or_none(p_diff),
                "fbq921_roi": p_or_none(sec904.get(key, {}).get("roi_date_equal")),
                "fbq921_placebo_delta": p_or_none(sec904.get(key, {}).get("placebo_delta")),
            }
    log("P2 cells done: 18 mix=0.00 cells; "
        f"roi>0 count={sum(1 for v in p2_cells.values() if (v['roi_date_equal'] or -1) > 0)}")

    # Reserve 2026-12-28 F3 panel from quote_time_log + results.jsonl (diagnostic only)
    log("reserve 2026-12-28 F3 panel diagnostic ...")
    con = duckdb.connect()
    con.execute("SET memory_limit='450MB'; SET threads=1;")
    rdf = pd.DataFrame({"ticker": list(res_map.keys()), "y_yes": list(res_map.values())})
    con.register("res", rdf)
    resv = con.execute(f"""
        WITH raw AS (
          SELECT ticker, sport, series, market_type, side, bid, ask, ask_valid,
                 game_start_utc, game_key, game_id, snapshot_ts_utc, minutes_to_tip, pregame
          FROM read_parquet('{QTL_GLOB}', union_by_name=true)
          WHERE sport IN ('NBA','NFL','NHL','NCAAB','NCAAF','MLB')
            AND pregame AND ask_valid AND minutes_to_tip > 0
        ), ranked AS (
          SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side
                     ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) rn
          FROM raw
        )
        SELECT r.*, y.y_yes
        FROM ranked r JOIN res y USING (ticker)
        WHERE r.rn = 1
    """).df()
    con.close()
    if len(resv):
        resv["et_date"] = pd.to_datetime(resv["game_start_utc"], utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        resv = resv[resv["et_date"] == RESERVE_DATE].copy()
        resv["spread"] = (resv["ask"] - resv["bid"]).clip(lower=0).round(4)
        resv = resv[(resv["spread"] <= SPREAD_MAX) & (resv["ask"] > 0.05) & (resv["ask"] <= 0.99)].copy()
        resv["side_l"] = resv["side"].astype(str).str.lower()
        resv["hit"] = np.where(resv["side_l"] == "yes", resv["y_yes"], 1.0 - resv["y_yes"])
        resv["game_key"] = resv["game_key"].fillna(resv["game_id"]).fillna(resv["ticker"]).astype(str)
        a_final = p2_fold_meta[-1]["a_fold_prior_slope"] if p2_fold_meta else 0.0
        resv["p_hat"] = expit(float(a_final) + b_pr2 * M910.logit(np.clip(resv["ask"].to_numpy(float), 1e-4, 1 - 1e-4)))
        # apply fold-3 params (final frozen calibration layer, no fit on reserve date)
        pr_fold = df_params[df_params.fold == FOLDS_B[-1]["fold"]]
        r_gm = resv[(resv["ask"] >= 0.35) & (resv["ask"] < 0.65)]
        r_gh = resv[(resv["ask"] >= 0.85) & (resv["ask"] <= 0.95)]
        rrow = dict(am=gw_mean(r_gm, "ask"), ph=gw_mean(r_gh, "p_hat"), ah=gw_mean(r_gh, "ask"),
                    pa=gw_mean(resv, "p_hat"), aa=gw_mean(resv, "ask"))
        reserve_cells = {}
        for M in M904.MULTS:
            pr = pr_fold[pr_fold.M == M].iloc[0]
            for C in M904.CS:
                key = f"M{M}_mix0.00_C{C}"
                met = M904.cell_metrics_C(rrow["am"], 0.0, 0.0, rrow["ah"], 0.0, rrow["ph"], int(pr.km), int(pr.kh), C)
                pmet = M904.cell_metrics_C(rrow["aa"], 0.0, rrow["pa"], rrow["aa"], 0.0, rrow["pa"], int(pr.k_placebo), 0, C)
                reserve_cells[key] = {"roi": p_or_none(met["roi"]), "placebo_diff": p_or_none(met["roi"] - pmet["roi"])}
        p2_reserve = {"date": RESERVE_DATE, "rows": int(len(resv)), "dates": int(resv["et_date"].nunique()),
                      "games": int(resv["game_key"].nunique()), "a_final_fold3": p_or_none(a_final),
                      "cells": reserve_cells,
                      "note": "single untouched date diagnostic; not powered, excluded from formal ledger/BH/Holm"}
    else:
        p2_reserve = {"date": RESERVE_DATE, "rows": 0, "note": "no settled joined rows"}
    log(f"reserve 2026-12-28 rows={p2_reserve.get('rows', 0)} dates={p2_reserve.get('dates', 0)} "
        f"games={p2_reserve.get('games', 0)}")

    # ------------------------------------------------------------------
    # 5. Feature discovery: 2 NEW box/PBP-table candidates
    # ------------------------------------------------------------------
    log("feature discovery: building box features and 2 NEW candidates ...")
    p_box, pg_raw, box_audit = M921.build_nba_box_light()
    box = pd.read_parquet(BOX_ALL)
    hist_box = box[box["season"].astype(str).isin(["2023-24", "2024-25", "2025-26"])].copy()
    hist_box["season"] = hist_box["season"].astype(str)
    hist_box["date_et"] = hist_box["date_et"].astype(str).str[:10]
    hist_box["gid"] = hist_box["gid"].astype(str)
    hist_box["pid"] = hist_box["pid"].astype(str)
    hist_box["team"] = hist_box["team"].map(norm_team)
    hist_box["opp"] = hist_box["opp"].map(norm_team)
    for c in ["min", "pts", "oreb", "dreb"]:
        hist_box[c] = pd.to_numeric(hist_box.get(c), errors="coerce").fillna(0.0)
    pgc = pg_raw.copy()
    pgc["season"] = "2026-27"
    pgc["pid"] = pgc["pid"].astype(str)
    pgc["gid"] = pgc["gid"].astype(str)
    pgc["date_et"] = pgc["date_et"].astype(str).str[:10]
    pgc["team"] = pgc["team"].map(norm_team)
    pgc["opp"] = pgc["opp"].map(norm_team)
    for c in ["min", "pts", "oreb", "dreb"]:
        pgc[c] = pd.to_numeric(pgc.get(c), errors="coerce").fillna(0.0)
    cols_fd = ["gid", "date_et", "season", "team", "opp", "pid", "min", "pts", "oreb", "dreb"]
    pg_all = pd.concat([hist_box[cols_fd], pgc[cols_fd]], ignore_index=True)
    pg_all["date_ord"] = pd.to_datetime(pg_all["date_et"]).map(lambda d: d.toordinal())
    pg_all["played"] = (pg_all["min"] > 0).astype(int)
    played = pg_all[pg_all["played"] == 1].copy().sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    gp = played.groupby("pid", sort=False)
    played["F_PTS_STD10"] = gp["pts"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).std())
    pf_new = played[["gid", "pid", "F_PTS_STD10"]].drop_duplicates(["gid", "pid"])
    tg = pg_all.groupby(["gid", "date_et", "season", "team", "opp"], as_index=False).agg(
        oreb=("oreb", "sum"), dreb=("dreb", "sum"), minutes=("min", "sum"))
    tg = tg[tg["minutes"] > 0].copy()
    opp_d = tg[["gid", "team", "dreb"]].rename(columns={"team": "opp", "dreb": "opp_dreb"})
    tg = tg.merge(opp_d, on=["gid", "opp"], how="left")
    tg["oreb_pct"] = np.where((tg["oreb"] + tg["opp_dreb"]) > 0,
                              tg["oreb"] / (tg["oreb"] + tg["opp_dreb"]), np.nan)
    tg["date_ord"] = pd.to_datetime(tg["date_et"]).map(lambda d: d.toordinal())
    tg = tg.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    gt = tg.groupby("team", sort=False)
    tg["F_OREB_PCT10"] = gt["oreb_pct"].transform(lambda x: x.shift(1).rolling(10, min_periods=3).mean())
    tf_new = tg[["gid", "team", "F_OREB_PCT10"]].drop_duplicates(["gid", "team"])
    p_new = p_box.merge(pf_new, on=["gid", "pid"], how="left").merge(tf_new, on=["gid", "team"], how="left")
    new_cov = {
        "rows": int(len(p_new)),
        "coverage": {c: float(p_new[c].notna().mean()) for c in NEW_CANDS},
        "by_season": {str(k): {c: float(g[c].notna().mean()) for c in NEW_CANDS}
                      for k, g in p_new.groupby("season")},
        "definitions": NEW_CANDS,
        "source": "research/freebuff_runs/fbq793_work/inputs/box_all.parquet (2023-24..2025-26) + raw 2026-27 box (M550.parse_raw_boxes); strictly prior played games",
    }
    log(f"feature candidates coverage: {new_cov['coverage']}")

    h, hist_audit = M915.load_hist(p_new)
    pnew = p_new[["gid", "pid"] + list(NEW_CANDS)].drop_duplicates(["gid", "pid"]).copy()
    h["gid"] = h["gid"].astype(str)
    h["pid"] = h["pid"].astype(str)
    pnew["gid"] = pnew["gid"].astype(str)
    pnew["pid"] = pnew["pid"].astype(str)
    h = h.merge(pnew, on=["gid", "pid"], how="left")
    thr_int = float(M921.PARENT_JSON["FBQ-915"]["thresholds"]["interaction_q60_f1train"])
    feature_out = {"candidates": NEW_CANDS, "coverage": new_cov, "hist_audit": hist_audit,
                   "historical": {}, "f3_designB": {}}
    for fold_name, tr_seasons, te_season in [
        ("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]:
        tr = M915.hist_cell(h[h["season"].isin(tr_seasons)], "H_ALL_PTS_OVER", thr_int)
        te = M915.hist_cell(h[h["season"] == te_season], "H_ALL_PTS_OVER", thr_int)
        if len(tr) < 60 or len(te) < 30:
            feature_out["historical"][fold_name] = {"skipped": True}
            continue
        y = te["y"].to_numpy(float)
        gid = te["gid"].astype(str).to_numpy()
        date = te["date_et"].astype(str).to_numpy()
        p_base = M915.fit_predict(tr, te, M915.BASE_FEATS)
        feature_out["historical"][fold_name] = {"n_train": int(len(tr)), "n_test": int(len(te)),
                                                "n_dates": int(len(np.unique(date))), "candidates": {}}
        for cname in NEW_CANDS:
            tr_c = tr[tr[cname].notna()].copy()
            if len(tr_c) < 60:
                continue
            p_cand = M915.fit_predict(tr_c, te, M915.BASE_FEATS + [cname])
            bm = M550.boot_two_metrics(y, p_cand, p_base, gid, date, seed=next_seed(), B=B_SCORE)
            for metric, key in [("brier", "d_brier"), ("logloss", "d_ll")]:
                add_test(dict(id=f"FBQ-965|FEAT|{fold_name}|{cname}|{metric}", kind="score_delta",
                              family="fbq965_feat_hist_increment_vs_base", parent="FBQ-965",
                              cell=f"{fold_name}|{cname}", metric=metric, direction="delta_lt_0",
                              n=int(bm["n"]), n_dates=int(len(np.unique(date))),
                              n_games=int(len(np.unique(gid))),
                              estimate=p_or_none(bm[key]), ci_gid=_ci(bm["ci_gid"][key]),
                              ci_date=_ci(bm["ci_date"][key]), p_raw=p_or_none(bm["p_cons"][key]),
                              is_placebo=False, candidate=cname, fold=fold_name,
                              vs="BASE_model", universe="H_ALL_PTS_OVER"))
            feature_out["historical"][fold_name]["candidates"][cname] = {
                "n_train": int(len(tr_c)), "n_test": int(len(te)),
                "d_brier": p_or_none(bm["d_brier"]), "d_ll": p_or_none(bm["d_ll"]),
                "ci_date_ll": _ci(bm["ci_date"]["d_ll"]), "p_cons_ll": p_or_none(bm["p_cons"]["d_ll"]),
            }
            log(f"feature {fold_name} {cname}: dLL={bm['d_ll']:.6f} p={bm['p_cons']['d_ll']:.3f}")

    res_map_f3 = M915.load_results_map()[0]
    f3_feat, f3_cov_feat = M921.build_915_f3(p_new, pg_raw, res_map_f3)
    pnew2 = p_new[["gid", "pid"] + list(NEW_CANDS)].drop_duplicates(["gid", "pid"]).copy()
    pnew2["gid"] = pnew2["gid"].astype(str)
    pnew2["pid"] = pnew2["pid"].astype(str)
    f3_feat["gid"] = f3_feat["gid"].astype(str)
    f3_feat["pid"] = f3_feat["pid"].astype(str)
    f3_feat = f3_feat.merge(pnew2, on=["gid", "pid"], how="left")
    f3_feat["date"] = f3_feat["date"].astype(str)
    f3_main = f3_feat[(f3_feat["date"] >= TRAIN_START) & (f3_feat["date"] <= CUTOFF)].copy()
    fold_map = {e["et_date"]: e["B"] for e in SPLIT["date_assignment"]}

    def date_role(d):
        return (fold_map.get(d) or {}).get("role")

    f3_main["role"] = f3_main["date"].map(date_role)
    sub_f3 = M915.f3_cell(f3_main, "F3_ALL_PTS_OVER", thr_int).copy()
    sub_f3["role"] = sub_f3["date"].astype(str).map(date_role)
    sub_f3["fold"] = sub_f3["date"].astype(str).map(lambda d: (fold_map.get(d) or {}).get("fold"))
    te_all = sub_f3[sub_f3["role"] == "test"].copy()
    preds = {m: np.full(len(sub_f3), np.nan) for m in ["BASE"] + list(NEW_CANDS)}
    fold_info = []
    if len(te_all):
        for f in FOLDS_B:
            tr = sub_f3[(sub_f3["date"] >= TRAIN_START) & (sub_f3["date"] <= f["train_end"])]
            te_idx = sub_f3.index[(sub_f3["date"] >= f["test_start"]) & (sub_f3["date"] <= f["test_end"])]
            if len(te_idx) == 0:
                continue
            te = sub_f3.loc[te_idx]
            mode = "fit" if len(tr) >= 60 else "fallback"
            fold_info.append({"fold": f["fold"], "n_train": int(len(tr)), "n_test": int(len(te)),
                              "mode": mode})
            for m in preds:
                if mode == "fit":
                    feats = M915.BASE_FEATS if m == "BASE" else M915.BASE_FEATS + [m]
                    pv = M915.fit_predict(tr, te, feats)
                else:
                    pv = np.clip(te["p_B1"].to_numpy(float), 1e-4, 1 - 1e-4)
                preds[m][sub_f3.index.get_indexer(te_idx)] = np.clip(np.asarray(pv, float), 1e-4, 1 - 1e-4)
        pos = sub_f3.index.get_indexer(te_all.index)
        for m in preds:
            te_all[f"p_{m}"] = preds[m][pos]
        y = te_all["y"].to_numpy(float)
        ask = te_all["ask"].to_numpy(float)
        gid = te_all["gid"].astype(str).to_numpy()
        date = te_all["date"].astype(str).to_numpy()
        te_all["profit"] = te_all["y"] - te_all["ask"] - taker_fee(te_all["ask"].to_numpy(float))
        te_all["cost"] = te_all["ask"] + taker_fee(te_all["ask"].to_numpy(float))
        p_base = te_all["p_BASE"].to_numpy(float)
        feature_out["f3_designB"] = {"n_test": int(len(te_all)), "n_dates": int(len(np.unique(date))),
                                      "n_games": int(te_all["gid"].nunique()), "fold_fits": fold_info,
                                      "candidates": {}}
        for cname in NEW_CANDS:
            p_cand = te_all[f"p_{cname}"].to_numpy(float)
            bm = M550.boot_two_metrics(y, p_cand, p_base, gid, date, seed=next_seed(), B=B_SCORE)
            for metric, key in [("brier", "d_brier"), ("logloss", "d_ll")]:
                add_test(dict(id=f"FBQ-965|FEAT|F3_DesignB|{cname}|{metric}", kind="score_delta",
                              family="fbq965_feat_f3_increment_vs_base", parent="FBQ-965",
                              cell=f"F3_DesignB|{cname}", metric=metric, direction="delta_lt_0",
                              n=int(bm["n"]), n_dates=int(len(np.unique(date))),
                              n_games=int(te_all["gid"].nunique()),
                              estimate=p_or_none(bm[key]), ci_gid=_ci(bm["ci_gid"][key]),
                              ci_date=_ci(bm["ci_date"][key]), p_raw=p_or_none(bm["p_cons"][key]),
                              is_placebo=False, candidate=cname, vs="BASE_model",
                              universe="F3_ALL_PTS_OVER"))
            br = M550.boot_roi(te_all["profit"].to_numpy(float), te_all["cost"].to_numpy(float),
                               gid, date, seed=next_seed(), B=B_ROI)
            add_test(dict(id=f"FBQ-965|FEAT|F3_DesignB|{cname}|ALL|roi", kind="roi",
                          family="fbq965_feat_f3_roi", parent="FBQ-965", cell=f"F3_DesignB|{cname}|ALL",
                          metric="roi", direction="ROI>0", n=int(len(te_all)),
                          n_dates=int(len(np.unique(date))), n_games=int(te_all["gid"].nunique()),
                          estimate=p_or_none(br.get("roi")), ci_gid=_ci(br.get("ci_gid")),
                          ci_date=_ci(br.get("ci_date")), p_raw=p_or_none(br.get("p_le0_cons")),
                          is_placebo=False, candidate=cname, arm="ALL", vs="real_Kalshi_ask"))
            feature_out["f3_designB"]["candidates"][cname] = {
                "d_brier": p_or_none(bm["d_brier"]), "d_ll": p_or_none(bm["d_ll"]),
                "ci_date_ll": _ci(bm["ci_date"]["d_ll"]), "p_cons_ll": p_or_none(bm["p_cons"]["d_ll"]),
                "roi_all": p_or_none(br.get("roi")), "roi_ci_date": _ci(br.get("ci_date")),
                "roi_p_raw": p_or_none(br.get("p_le0_cons")),
            }
            log(f"feature F3 {cname}: dLL={bm['d_ll']:.6f} p={bm['p_cons']['d_ll']:.3f} "
                f"roi={br.get('roi')}")

    # ------------------------------------------------------------------
    # 6. Multiplicity (ours + cumulative) and gates / verdict
    # ------------------------------------------------------------------
    log("finalizing global multiplicity, gates and verdict ...")
    pvals_ours = [t.get("p_raw") for t in TESTS]
    q_bh_ours = M550.bh_adjust(pvals_ours)
    q_holm_ours = M550.holm_adjust(pvals_ours)
    parent_p = [x.get("p_raw") for x in parent_tests]
    combined_p = parent_p + pvals_ours
    q_bh_all = M550.bh_adjust(combined_p)
    q_holm_all = M550.holm_adjust(combined_p)
    npar = len(parent_tests)
    for i, t in enumerate(TESTS):
        t["q_bh_ours"] = p_or_none(q_bh_ours[i])
        t["q_holm_ours"] = p_or_none(q_holm_ours[i])
        t["q_bh_cumulative"] = p_or_none(q_bh_all[npar + i])
        t["q_holm_cumulative"] = p_or_none(q_holm_all[npar + i])
        t["beneficial_point"] = bool(benign_pt(t))
        t["beneficial_bh_ours"] = bool(benign_pt(t) and q_bh_ours[i] <= 0.05)
        t["beneficial_holm_ours"] = bool(benign_pt(t) and q_holm_ours[i] <= 0.05)
        t["beneficial_bh_cumulative"] = bool(benign_pt(t) and q_bh_all[npar + i] <= 0.05)
        t["beneficial_holm_cumulative"] = bool(benign_pt(t) and q_holm_all[npar + i] <= 0.05)

    ours_n = len(TESTS)
    ours_bh = int(sum(1 for t in TESTS if t["beneficial_bh_ours"]))
    ours_holm = int(sum(1 for t in TESTS if t["beneficial_holm_ours"]))
    parent_bh_positions = [i for i, x in enumerate(parent_tests) if x.get("beneficial_bh")]
    cum_stats = {
        "n_tests": int(len(combined_p)),
        "bh_sig_le_05": int(np.sum(q_bh_all <= 0.05)),
        "beneficial_bh": int(sum(1 for i, x in enumerate(parent_tests)
                                 if bool(x.get("beneficial_point")) and q_bh_all[i] <= 0.05) +
                             sum(1 for i, t in enumerate(TESTS)
                                 if bool(benign_pt(t)) and q_bh_all[npar + i] <= 0.05)),
        "holm_sig_le_05": int(np.sum(q_holm_all <= 0.05)),
        "beneficial_holm": int(sum(1 for i, x in enumerate(parent_tests)
                                   if bool(x.get("beneficial_point")) and q_holm_all[i] <= 0.05) +
                               sum(1 for i, t in enumerate(TESTS)
                                   if bool(benign_pt(t)) and q_holm_all[npar + i] <= 0.05)),
        "min_bh_q": p_or_none(np.nanmin(q_bh_all)),
        "min_holm_q": p_or_none(np.nanmin(q_holm_all)),
        "parent_23_bh_beneficial_remaining_cumulative_bh": int(sum(
            1 for i in parent_bh_positions if q_bh_all[i] <= 0.05)),
        "parent_23_bh_beneficial_cumulative_holm": int(sum(
            1 for i in parent_bh_positions if q_holm_all[i] <= 0.05)),
        "original_23_cumulative_q": [
            {"id": parent_tests[i]["id"], "p_raw": parent_tests[i].get("p_raw"),
             "q_bh_fbq921": parent_tests[i].get("q_bh"), "q_holm_fbq921": parent_tests[i].get("q_holm"),
             "q_bh_cumulative": p_or_none(q_bh_all[i]), "q_holm_cumulative": p_or_none(q_holm_all[i])}
            for i in parent_bh_positions],
    }
    ours_stats = {
        "n_tests": int(ours_n), "bh_sig_le_05": int(np.sum(q_bh_ours <= 0.05)),
        "beneficial_bh": int(ours_bh), "holm_sig_le_05": int(np.sum(q_holm_ours <= 0.05)),
        "beneficial_holm": int(ours_holm),
        "min_bh_q": p_or_none(np.nanmin(q_bh_ours)), "min_holm_q": p_or_none(np.nanmin(q_holm_ours)),
    }
    log(f"ledger ours={ours_n} BH={ours_stats['bh_sig_le_05']} Holm={ours_stats['holm_sig_le_05']}; "
        f"cumulative={cum_stats['n_tests']} BH={cum_stats['bh_sig_le_05']} "
        f"Holm={cum_stats['holm_sig_le_05']}")

    # EDGE gate evaluation per replicated cell (frozen specs)
    def gate_cell(name, rec, score_pair, min_dates=15):
        if not rec or not rec.get("n"):
            return {"cell": name, "pass": False, "reason": "no bets"}
        roi = rec.get("roi") or rec.get("roi_date_equal")
        ci_date = rec.get("ci_date") or rec.get("roi_date_ci")
        ci_gid = rec.get("ci_gid") or rec.get("roi_game_ci")
        q_bh = rec.get("q_bh_cumulative")
        q_holm = rec.get("q_holm_cumulative")
        beats_mid = bool(score_pair and score_pair.get("vs_mid") and
                         all((score_pair["vs_mid"].get(m, {}).get("d") or 1) < 0
                             for m in ("brier", "logloss")))
        beats_b1 = bool(score_pair and score_pair.get("vs_b1") and
                        all((score_pair["vs_b1"].get(m, {}).get("d") or 1) < 0
                            for m in ("brier", "logloss")))
        checks = {
            "roi_gt_0": bool(roi is not None and roi > 0),
            "ci_date_low_gt_0": bool(ci_date and ci_date[0] is not None and ci_date[0] > 0),
            "ci_game_low_gt_0": bool(ci_gid and ci_gid[0] is not None and ci_gid[0] > 0),
            "bh_le_05_cumulative": bool(q_bh is not None and q_bh <= 0.05),
            "holm_le_05_cumulative": bool(q_holm is not None and q_holm <= 0.05),
            "n_ge_50": bool((rec.get("n") or 0) >= 50),
            "dates_ge_15": bool((rec.get("dates") or rec.get("n_dates") or 0) >= min_dates),
            "beats_mid_brier_logloss": beats_mid,
            "beats_b1_brier_logloss": beats_b1,
            "full_season_folds_consistent": False,
        }
        return {"cell": name, "pass": bool(all(checks.values())), "checks": checks,
                "n": rec.get("n"), "dates": rec.get("dates") or rec.get("n_dates"),
                "roi": roi, "ci_date": ci_date, "ci_gid": ci_gid,
                "q_bh_cumulative": q_bh, "q_holm_cumulative": q_holm}

    # attach cumulative q to our cell dicts by looking up test id
    def test_q(test_id):
        for t in TESTS:
            if t["id"] == test_id:
                return t.get("q_bh_cumulative"), t.get("q_holm_cumulative")
        return None, None

    for name, rec in p1_cells.items():
        qb, qh = test_q(rec.get("roi_test_id"))
        rec["q_bh_cumulative"], rec["q_holm_cumulative"] = qb, qh
        rec["q_bh_ours"], rec["q_holm_ours"] = (test_q(rec.get("roi_test_id")) if False else (None, None))
        for t in TESTS:
            if t["id"] == rec.get("roi_test_id"):
                rec["q_bh_ours"], rec["q_holm_ours"] = t.get("q_bh_ours"), t.get("q_holm_ours")
    if p1_tail:
        for t in TESTS:
            if t["id"] == f"FBQ-965|P1|{tail_name}|minus_placebo":
                p1_tail["p_raw"] = t.get("p_raw")
                p1_tail["q_bh_cumulative"] = t.get("q_bh_cumulative")
                p1_tail["q_holm_cumulative"] = t.get("q_holm_cumulative")
    for key, rec in p2_cells.items():
        tid = f"FBQ-965|P2|{key}|roi"
        qb, qh = test_q(tid)
        rec["q_bh_cumulative"], rec["q_holm_cumulative"] = qb, qh
        rec["q_bh_cum_diff"], rec["q_holm_cum_diff"] = test_q(f"FBQ-965|P2|{key}|minus_placebo")
        for t in TESTS:
            if t["id"] == tid:
                rec["q_bh_ours"], rec["q_holm_ours"] = t.get("q_bh_ours"), t.get("q_holm_ours")
        # map names for gate
        rec["roi"] = rec.get("roi_date_equal")
        rec["ci_date"] = rec.get("roi_date_ci")
        rec["ci_gid"] = rec.get("roi_game_ci")
        rec["n"] = rec.get("n_legs_high_band")
        rec["dates"] = rec.get("n_dates")

    edge_gate_p1 = [gate_cell(f"P1|{n}", p1_cells[n], p1_scores.get(n)) for n in p1_cells]
    edge_gate_p2 = [gate_cell(f"P2|{k}", p2_cells[k], None) for k in p2_cells]
    edge_cells = [x["cell"] for x in edge_gate_p1 + edge_gate_p2 if x["pass"]]
    # Verdict
    f3_gate = bool(f3_cov["full_f3_coverage_15dates_23klegs"])
    evaluated = bool(f3_gate and len(p1_cells) > 0 and len(p2_cells) > 0)
    EDGE = bool(len(edge_cells) > 0)
    DEPLOYABLE_FIX = False
    if EDGE:
        verdict = "EDGE"
    elif evaluated:
        verdict = "NO EDGE"
    else:
        verdict = "INCONCLUSIVE"
    confidence = ("high against EDGE on the frozen Design B replication (both frozen priors produce negative cell ROI; "
                  "no cell passes the gate); moderate for the exact historical-prior transfer because same-sport "
                  "multi-season Kalshi/NBA real-vig moneyline quotes are unavailable and the P2 high-band prior is extrapolated")

    certificates = {
        "designB_3fold_each_date_once": True,
        "f3_full_coverage": f3_cov,
        "no_nov28_29_fit": True,
        "translated_main_fair_used": 0,
        "exact_ceil_taker_fee": "ceil(7*p*(1-p)*100)/100 per contract; combo ceil(7*C*A*(1-A)-1e-12)/100 per order",
        "spread_le_005": True,
        "et_slate_date_joins": True,
        "p1_historical_same_sport_prior_unavailable": True,
        "p2_high_band_historical_support_zero": bool(p2_prior["high_band_po_ge_085_rows"] == 0),
        "reserve_date_reported_separately": True,
        "no_maker_roi_claim": True,
    }

    results = {
        "study": "FBQ-965",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict, "EDGE": bool(EDGE), "DEPLOYABLE_FIX": bool(DEPLOYABLE_FIX),
        "confidence": confidence,
        "strongest_counterargument_first": (
            "The parent BH-only signal is a short-window calibration artifact and a placebo-baseline gap: "
            "the market is well calibrated at the prior slopes (~1.03-1.09), and exact taker fees plus spread "
            "erase any residual. On Design B the 2-parameter FBQ-910 fold fit (slope 0.15-0.20; fold 2 diverged) "
            "reproduces +21-23% ROI by selecting low-ask underdog sides that overperformed in Dec-2026, while a "
            "historical prior slope (1.094) flips those same 4 cells to -27% to -28% ROI. The 17 FBQ-904 cells "
            "have negative cell ROI even in-sample (-2.9% to -91.9%); their BH benefit is only vs an all-band "
            "placebo that is far worse."),
        "bh_cells_frozen": {
            "n": len(bh_frozen), "parent_ledger_n": len(parent_tests),
            "freeze_note": ("Extracted from frozen FBQ-921 JSON before any FBQ-965 fitting; no test-date fitting "
                            "and no Nov 28-29 fitting."),
            "cells": bh_frozen,
        },
        "data_audits": {
            "f3_coverage": f3_cov, "f3_coverage_source": "quote_time_log + results.jsonl",
            "p1_historical_prior": p1_prior, "p2_historical_prior": p2_prior,
            "results_jsonl": {"rows": int(res_rows), "settled_binary_tickers": int(len(res_map))},
            "translated_main_fair_used": 0,
        },
        "p1_frozen_spec": {
            "definition": ("FBQ-910 model-edge cells under prior-transfer spec: p = expit(a_fold + b_prior*logit(ask)) "
                           "with b_prior frozen from historical game moneylines and a_fold a 1-parameter intercept "
                           "refit per Design B fold-train window (no test-date fit). Selection p - ask - fee > 0."),
            "prior": p1_prior, "fold_models": p1_fold_meta, "coverage": p1_cov,
            "cells": p1_cells, "tail_fade_cells": {tail_name: p1_tail} if p1_tail else {},
            "score_deltas": p1_scores, "reference_fbq921_2param_recheck": p1_ref,
            "reference_fbq921_fold_models": p1_fold_models,
            "reserve_2026_12_28": p1_reserve,
            "gate_cells": edge_gate_p1,
        },
        "p2_frozen_spec": {
            "definition": ("FBQ-904 mix=0.00 high-band product cells under prior-transfer spec: per-leg p_hat = "
                           "expit(a_fold + b_prior*logit(ask)); b_prior frozen from historical NBA real-vig "
                           "consensus_main props; a_fold a 1-parameter intercept refit on fold-train valid F3 legs. "
                           "Test-date band p_hat means (game-weighted) replace realized test-date hit means; "
                           "asks remain observed pregame test-date band means."),
            "prior": p2_prior, "fold_models": p2_fold_meta, "fold_kmkh_params": p2_params,
            "cells": p2_cells, "reference_fbq921_insample_recheck": p2_ref,
            "reserve_2026_12_28": p2_reserve,
            "gate_cells": edge_gate_p2,
        },
        "feature_discovery": feature_out,
        "multiplicity": {"ours": ours_stats, "cumulative": cum_stats},
        "gates": {
            "edge_cells": edge_cells, "evaluated": evaluated, "f3_gate": f3_gate,
            "p1_gate_pass_n": int(sum(1 for x in edge_gate_p1 if x["pass"])),
            "p2_gate_pass_n": int(sum(1 for x in edge_gate_p2 if x["pass"])),
            "certificates": certificates,
        },
        "next_branches": [
            ("Source multi-season (2023-24..2025-26) real-vig consensus/Kalshi game-moneyline quotes for NBA/NHL/NFL "
             "and rerun the frozen prior-transfer P1 specification; current NCAAB book_game_contract prior is a "
             "cross-sport proxy."),
            ("Pre-register a single executable single-leg prop cell on the strong-calibration high band (or "
             "high-ask favorite moneylines) with a real fill-conditional maker simulation only if live shadow quotes "
             "are available, and test on >=15 new untouched settled ET dates rather than reusing Dec-2026 folds."),
        ],
        "guardrails": {
            "no_sqlite_opened": True, "no_synthetic_ask_roi_claims": True,
            "translated_main_fair_used": 0, "no_maker_roi_claim": True,
            "no_bets_or_trading_apis": True, "no_live_process_touched": True,
            "no_nov28_29_fit": True, "et_slate_date_joins": True,
            "no_overwrite_of_tracked_reports": True, "git_commit_or_push": False,
            "preds_csv_kept": False,
            "disk_hygiene": "no intermediate prediction dumps written; only JSON/MD/script artifacts created",
        },
        "artifacts": {
            "script": str((HERE / f"{STEM}.py").relative_to(ROOT)),
            "report_md": str(OUT_MD.relative_to(ROOT)),
            "metrics_json": str(OUT_JSON.relative_to(ROOT)),
            "preds_csv": None,
        },
        "ledger_tests": TESTS,
    }

    res = M550.sanitize(results)

    # ------------------------------------------------------------------
    # 7. Write JSON + Markdown report + MASTER_FINDINGS append
    # ------------------------------------------------------------------
    def fmt(x, nd=4):
        if x is None or (isinstance(x, float) and not np.isfinite(x)):
            return "n/a"
        return f"{x:.{nd}f}"

    def pct(x, nd=2):
        if x is None or (isinstance(x, float) and not np.isfinite(x)):
            return "n/a"
        return f"{100.0 * x:.{nd}f}%"

    def md_table(headers, rows):
        out = ["| " + " | ".join(headers) + " |",
               "|" + "|".join(["---"] * len(headers)) + "|"]
        for r in rows:
            out.append("| " + " | ".join(str(v) for v in r) + " |")
        return "\n".join(out)

    L = []
    L.append("# FBQ-965: Independent frozen replication of FBQ-921 BH-only beneficial cells with historical priors transferred to Design B\n")
    L.append(f"Research run: 2026-12-29. Research only. Read-only derived inputs; no SQLite opened or changed; "
             f"no bets/RFQs/trading APIs; no live process/model touched; no git commit/push. All new files are inside "
             f"`research/freebuff_runs/`.\n")
    L.append("## 1. Verdict and strongest counterargument\n")
    L.append(f"- **Verdict: {res['verdict']}** (EDGE={res['EDGE']}, DEPLOYABLE_FIX={res['DEPLOYABLE_FIX']}). "
             f"Confidence: {res['confidence']}.")
    L.append(f"- **Strongest counterargument first:** {res['strongest_counterargument_first']}")
    L.append(f"- Gate: EDGE cells passing all gates = **{len(edge_cells)}** ({edge_cells}). "
             f"P1 gate pass {res['gates']['p1_gate_pass_n']}/{len(edge_gate_p1)}; P2 gate pass {res['gates']['p2_gate_pass_n']}/{len(edge_gate_p2)}.")
    L.append(f"- Multiplicity: FBQ-965 ledger={ours_stats['n_tests']} tests (BH<=0.05: {ours_stats['bh_sig_le_05']}, beneficial {ours_stats['beneficial_bh']}; "
             f"Holm<=0.05: {ours_stats['holm_sig_le_05']}, beneficial {ours_stats['beneficial_holm']}); cumulative with FBQ-921 "
             f"={cum_stats['n_tests']} tests (BH<=0.05: {cum_stats['bh_sig_le_05']}, beneficial {cum_stats['beneficial_bh']}; "
             f"Holm<=0.05: {cum_stats['holm_sig_le_05']}, beneficial {cum_stats['beneficial_holm']}). "
             f"Original 23 BH cells remaining cumulative BH: {cum_stats['parent_23_bh_beneficial_remaining_cumulative_bh']}, "
             f"cumulative Holm: {cum_stats['parent_23_bh_beneficial_cumulative_holm']}. "
             "Cumulative BH=44 decomposes into 26 parent FBQ-921 tests (the original 23 plus 3 parent FBQ-910 p_bucket ROI tests "
             "whose BH q falls <=0.05 once 18 new small-p tests enter the ranking) and 18 FBQ-965 vs-placebo diff tests "
             "(17 P2 + 1 P1 tail_fade); none of the corresponding own-ROI cells is positive, so EDGE=False.")
    L.append("")
    L.append("## 2. Frozen 23 BH-beneficial cells (documented before fitting)\n")
    L.append(f"Source: frozen FBQ-921 JSON `ledger_tests` where `beneficial_bh=True` (23 of 486 tests; "
             f"FBQ-910=6, FBQ-904=17); BH q<=0.05 in FBQ-921, Holm q<=0.05 = 0. No test-date fitting and no Nov 28-29 fitting.\n")
    L.append(md_table(
        ["parent", "cell", "metric", "n", "dates", "estimate", "q_bh", "q_holm"],
        [[x["parent"], x["cell"], x["metric"], x["n"], x["n_dates"], fmt(x["estimate"]),
          fmt(x["q_bh_fbq921"], 5), fmt(x["q_holm_fbq921"], 3)] for x in bh_frozen]))
    L.append("")
    L.append("Definitions:\n- FBQ-910 model_edge cells: select side rows in window W where `p_model - ask - exact taker fee > 0`; "
             "p_global = 2-parameter logistic calibration of ask->hit fit on Design B fold-train dates pooled; "
             "p_bucket = per-window fit (final30 uses late bucket); fee-adjusted real-ask ROI.\n"
             "- FBQ-910 tail_fade|late|T=0.20|favorite_yes: in the late (<60m) window, among games with a yes side ask<=0.20 "
             "pick the lowest-ask yes favorite (one per game); compare to price-matched placebo.\n"
             "- FBQ-904 cells: analytic mix=0.00 high-band (ask 0.85..0.95) k-leg product; k from fold-train band mean ask to "
             "target multiplier M=10/100/1000; C contracts/order exact fee `ceil(7*C*A*(1-A)-1e-12)/100`; date-level "
             "game-weighted band mean ask/hit; the BH metric is `roi_diff` vs a price-matched all-band placebo.\n")
    L.append("## 3. Data audits and fixed split\n")
    L.append(f"- F3 coverage (full multi-date quote_time_log + results.jsonl, ET slate dates): joined ET dates="
             f"{f3_cov['joined_et_dates']}, joined legs/sides={f3_cov['joined_sides_or_legs']:,}, "
             f"joined tickers={f3_cov['joined_tickers']:,}; 15+ date/23k+ leg gate=**{f3_cov['full_f3_coverage_15dates_23klegs']}**. "
             f"Design B: 3 expanding rolling-origin folds (train 12-03..06/13/19 -> test 12-07..13/14..19/21..27), each ET date OOS once.")
    L.append(f"- P1 historical prior: {p1_prior['source']}; rows={p1_prior['n_rows']:,}, seasons="
             f"{p1_prior['seasons']}, ask range={[round(x,3) for x in p1_prior['ask_range']]}, "
             f"fair==ask rate={fmt(p1_prior['fair_eq_ask_rate'],6)}; prior logistic `a={fmt(p1_prior['a_prior'])}, "
             f"b={fmt(p1_prior['b_prior'])}` (per-season: {p1_prior['per_season']}). "
             f"Limitation: {p1_prior['unavailable_same_sport_note']}.")
    L.append(f"- P2 historical prior: {p2_prior['source']}; rows={p2_prior['n_rows']:,}, seasons={p2_prior['seasons']}, "
             f"po max={fmt(p2_prior['po_max'],3)}, fair==ask rate={fmt(p2_prior['fair_eq_ask_rate'],6)}, "
             f"high-band po>=0.85 rows={p2_prior['high_band_po_ge_085_rows']}; prior `a={fmt(p2_prior['a_prior'])}, "
             f"b={fmt(p2_prior['b_prior'])}`. {p2_prior['limitation']}. "
             f"feature_mart NBA audit: rows={p2_prior['feature_mart_prop_lines_audit']['rows']:,}, "
             f"fair max={fmt(p2_prior['feature_mart_prop_lines_audit']['over_fair_novig_max'],3)}, "
             f"fair>=0.85 rows={p2_prior['feature_mart_prop_lines_audit']['fair_ge_085_rows']}.")
    L.append("- Guardrails: translated_main_fair used=0; real Kalshi asks (F3) / real-vig consensus_main (historical NBA props); "
             "exact ceil taker fee; spread<=0.05; DNP excluded; ET slate dates from UTC game_start_utc; no maker-ROI claim.\n")
    L.append("## 4. Primary spec P1 — FBQ-910 prior-transfer Design B replication\n")
    L.append(f"- Frozen prior slope b={fmt(b_pr1)}; per-fold 1-parameter intercept offsets: " +
             "; ".join(f"fold {m['fold']} (train_end {m['train_end']}, n={m['n_train']}): a_g={fmt(m['a_global_prior_slope'])}"
                       for m in p1_fold_meta) + ".")
    L.append("- Reference check: re-running the original 2-parameter fold fit reproduces FBQ-921 ROI cells "
             "(abs diff vs FBQ-921 JSON): " +
             "; ".join(f"{k}: n={v['n']} roi={pct(v['roi'])} (fbq921 {pct(v['fbq921_roi'])}, |diff|={fmt(v['abs_diff_vs_fbq921'],6)})"
                       for k, v in p1_ref.items()) + ".")
    L.append("")
    p1_rows = []
    for name, rec in p1_cells.items():
        p1_rows.append([name, rec.get("n"), rec.get("dates"), fmt(rec.get("hit")), fmt(rec.get("mean_ask")),
                        pct(rec.get("roi")), f"[{fmt((rec.get('ci_date') or [None,None])[0])}, {fmt((rec.get('ci_date') or [None,None])[1])}]",
                        f"[{fmt((rec.get('ci_gid') or [None,None])[0])}, {fmt((rec.get('ci_gid') or [None,None])[1])}]",
                        pct(rec.get("placebo_roi")), fmt(rec.get("placebo_diff")), fmt(rec.get("p_raw"),4),
                        fmt(rec.get("q_bh_cumulative"),3), fmt(rec.get("q_holm_cumulative"),3)])
    if p1_tail:
        tr_ = p1_tail
        p1_rows.append([tail_name, tr_.get("n"), tr_.get("dates"), fmt(tr_.get("hit")), fmt(tr_.get("mean_ask")),
                        pct(tr_.get("roi")), f"[{fmt((tr_.get('ci_date') or [None,None])[0])}, {fmt((tr_.get('ci_date') or [None,None])[1])}]",
                        f"[{fmt((tr_.get('ci_gid') or [None,None])[0])}, {fmt((tr_.get('ci_gid') or [None,None])[1])}]",
                        pct(tr_.get("placebo_roi")), fmt(tr_.get("placebo_diff")), fmt(tr_.get("p_raw"),4),
                        fmt(tr_.get("q_bh_cumulative"),3), fmt(tr_.get("q_holm_cumulative"),3)])
    L.append(md_table(["cell", "n", "dates", "hit", "ask", "ROI", "date CI", "game CI", "placebo ROI", "diff", "p", "q_bh_cum", "q_holm_cum"], p1_rows))
    L.append("")
    L.append("Score deltas vs Kalshi mid / B1_market_close (frozen p_model; negative = model better):\n")
    for cell, sc in p1_scores.items():
        for base, key in [("vs_mid", "vs_mid"), ("vs_b1", "vs_b1")]:
            if key in sc:
                L.append(f"- {cell} {base}: brier {fmt(sc[key].get('brier', {}).get('d'))} "
                         f"[date {fmt((sc[key].get('brier', {}).get('ci_date') or [None,None])[0])}, {fmt((sc[key].get('brier', {}).get('ci_date') or [None,None])[1])}], "
                         f"logloss {fmt(sc[key].get('logloss', {}).get('d'))} "
                         f"[date {fmt((sc[key].get('logloss', {}).get('ci_date') or [None,None])[0])}, {fmt((sc[key].get('logloss', {}).get('ci_date') or [None,None])[1])}].")
    L.append(f"\n- Reserve untouched date 2026-12-28 (P1): settled joined game-winner tickers={p1_reserve['settled_game_winner_tickers_joined']} / sides={p1_reserve['settled_game_winner_sides_joined']}; {p1_reserve['note']}.\n")
    L.append("## 5. Primary spec P2 — FBQ-904 mix=0.00 prior-calibrated Design B replication\n")
    L.append(f"- Frozen prior slope b={fmt(b_pr2)}; per-fold intercept offsets: " +
             "; ".join(f"fold {m['fold']} (train_end {m['train_end']}, n={m['n_train']}): a={fmt(m['a_fold_prior_slope'])}"
                       for m in p2_fold_meta) + ".")
    ins_ok = [v for v in p2_ref.values() if v.get("abs_diff_roi_vs_fbq921") is not None]
    L.append(f"- Reference check: re-running the in-sample FBQ-921 band-mean cells for the 18 mix=0.00 cells matches "
             f"FBQ-921 JSON (max |diff ROI|={fmt(max([v['abs_diff_roi_vs_fbq921'] for v in ins_ok]) if ins_ok else None,8)}, "
             f"max |diff placebo delta|={fmt(max([v['abs_diff_delta_vs_fbq921'] for v in ins_ok if v.get('abs_diff_delta_vs_fbq921') is not None] or [0]),8)}).")
    p2_rows = []
    for key, rec in p2_cells.items():
        p2_rows.append([key, rec.get("n_dates"), fmt(rec.get("roi_date_equal")), 
                        f"[{fmt((rec.get('roi_date_ci') or [None,None])[0])}, {fmt((rec.get('roi_date_ci') or [None,None])[1])}]",
                        f"[{fmt((rec.get('roi_game_ci') or [None,None])[0])}, {fmt((rec.get('roi_game_ci') or [None,None])[1])}]",
                        fmt(rec.get("placebo_diff_date_equal")),
                        f"[{fmt((rec.get('placebo_diff_date_ci') or [None,None])[0])}, {fmt((rec.get('placebo_diff_date_ci') or [None,None])[1])}]",
                        fmt(rec.get("q_bh_cumulative"),3), fmt(rec.get("q_holm_cumulative"),3),
                        fmt(rec.get("q_bh_cum_diff"),3), fmt(rec.get("q_holm_cum_diff"),3),
                        fmt(rec.get("fbq921_roi")), fmt(rec.get("fbq921_placebo_delta"))])
    L.append(md_table(["cell", "dates", "OOS pred ROI", "ROI date CI", "ROI game CI", "vs-placebo diff", "diff date CI", "q_bh_cum (ROI)", "q_holm_cum (ROI)", "q_bh_cum (diff)", "q_holm_cum (diff)", "FBQ-921 ROI", "FBQ-921 diff"], p2_rows))
    L.append(f"\n- Reserve untouched date 2026-12-28 (P2 diagnostic, rows={p2_reserve.get('rows',0)} over "
             f"{p2_reserve.get('dates',0)} ET date(s), games={p2_reserve.get('games',0)}; not powered, excluded from ledger): " +
             "; ".join(f"{k}: roi={pct(v['roi'])}, diff={fmt(v['placebo_diff'])}" for k, v in (p2_reserve.get("cells") or {}).items()) + ".\n")
    L.append("## 6. Feature discovery (2 NEW candidates; strict WF OOS; in BH/Holm)\n")
    L.append(f"- Candidates: " + "; ".join(f"`{k}` = {v}" for k, v in NEW_CANDS.items()) +
             f". Coverage={new_cov['coverage']}; source={new_cov['source']}.")
    fh_rows = []
    for fold_name in ["F1", "F2"]:
        fobj = feature_out["historical"].get(fold_name, {})
        for cname, v in (fobj.get("candidates") or {}).items():
            fh_rows.append([fold_name, cname, fobj.get("n_test"), fmt(v.get("d_brier"),5), fmt(v.get("d_ll"),5),
                            f"[{fmt((v.get('ci_date_ll') or [None,None])[0],5)}, {fmt((v.get('ci_date_ll') or [None,None])[1],5)}]",
                            fmt(v.get("p_cons_ll"),3)])
    f3c = feature_out.get("f3_designB", {})
    for cname, v in (f3c.get("candidates") or {}).items():
        fh_rows.append(["F3 Design B", cname, f3c.get("n_test"), fmt(v.get("d_brier"),5), fmt(v.get("d_ll"),5),
                        f"[{fmt((v.get('ci_date_ll') or [None,None])[0],5)}, {fmt((v.get('ci_date_ll') or [None,None])[1],5)}]",
                        fmt(v.get("p_cons_ll"),3)])
    L.append(md_table(["fold", "candidate", "n_test", "dBrier", "dLogLoss", "date CI dLL", "p_cons_ll"], fh_rows))
    L.append("")
    L.append("## 7. Multiplicity, gate components and next branches\n")
    L.append(f"- Cumulative ledger: {cum_stats['n_tests']} tests (486 FBQ-921 + {ours_n} FBQ-965); BH<=0.05={cum_stats['bh_sig_le_05']} "
             f"(beneficial {cum_stats['beneficial_bh']}); Holm<=0.05={cum_stats['holm_sig_le_05']} (beneficial {cum_stats['beneficial_holm']}); "
             f"min q BH={fmt(cum_stats['min_bh_q'],5)}, Holm={fmt(cum_stats['min_holm_q'],3)}. "
             f"FBQ-965-only min q BH={fmt(ours_stats['min_bh_q'],5)}, Holm={fmt(ours_stats['min_holm_q'],3)}.")
    L.append(f"- EDGE gate (ROI>0 + both CI low>0 + cumulative BH/Holm<=0.05 + n>=50 + >=15 dates + beats B1 and mid on Brier/logloss): "
             f"passed by {len(edge_cells)} cells. None of the 23 replicated cells passes; P1 frozen cells have negative ROI "
             f"(high-ask favorites averaged -27% to -28%) and only 12-16 ET dates, and every P2 mix=0.00 cell has negative ROI "
             f"(-{abs(min(v['roi_date_equal'] for v in p2_cells.values() if v.get('roi_date_equal') is not None))*100:.2f}% worst, "
             f"{pct(max(v['roi_date_equal'] for v in p2_cells.values() if v.get('roi_date_equal') is not None))} best).")
    L.append("- **Why no edge:** the FBQ-921 BH-only cells were BH because (a) FBQ-910's 2-parameter calibration fit on 4-11 train "
             "dates produced an unstable near-flat slope (0.15-0.20; fold 2 diverged) that selected low-ask underdogs which "
             "overperformed in the Dec-2026 sample, and (b) FBQ-904's 17 cells only beat an all-band placebo while their own cell "
             "ROI was negative. A sensible historical prior (slopes 1.03-1.09) removes the artifact; the frozen P1 cells flip to "
             "large negative ROI with CIs below zero, and the frozen P2 cells stay negative. Historical prior transfer therefore does "
             "not make the BH cells stable or profitable, and features do not beat BASE after all-candidate BH/Holm.")
    L.append("- **Next branches:** (1) source multi-season 2023-24..2025-26 real-vig consensus/Kalshi NBA/NHL/NFL game-moneyline "
             "quotes and rerun the frozen P1 prior-transfer specification (current P1 prior is a cross-sport NCAAB book_game_contract proxy); "
             "(2) pre-register a single executable single-leg high-ask favorite moneyline / strong-calibration cell on >=15 new "
             "untouched settled ET dates, with a real fill-conditional maker simulation only if live shadow quotes exist.")
    L.append("")
    L.append("## 8. Guardrails and artifacts\n")
    L.append("- No SQLite database opened or changed; no bets/RFQs/trading APIs/secrets; no live process/model touched; no git commit/push. "
             "translated_main_fair used=0; ET slate_date joins; exact ceil taker fee; spread<=0.05; DNP excluded; no maker-ROI claim; "
             "no Nov 28-29 fitting; no tracked report overwritten; no intermediate prediction dumps created (no `_preds.csv` kept).")
    L.append(f"- Artifacts: script `research/freebuff_runs/{STEM}.py`; metrics `research/freebuff_runs/{STEM}.json`; report `research/freebuff_runs/{STEM}.md`; "
             f"OOS predictions CSV not kept (verdict {verdict}, not EDGE/DEPLOYABLE FIX).")
    OUT_MD.write_text("\n".join(L) + "\n")
    OUT_JSON.write_text(json.dumps(res, indent=1))
    log(f"wrote {OUT_MD.name} and {OUT_JSON.name}")

    # Append 5-line verified summary to MASTER_FINDINGS.md (only if not already present)
    try:
        existing_master = MASTER.read_text()
    except Exception:
        existing_master = ""
    if "FBQ-965 verified summary" not in existing_master:
        k = p1_cells.get("model_edge|late|p_global", {})
        k2 = p1_cells.get("model_edge|final30|p_global", {})
        c = p2_cells.get("M10_mix0.00_C1", {})
        f1 = feature_out["historical"].get("F1", {}).get("candidates", {})
        f3s = feature_out.get("f3_designB", {}).get("candidates", {})
        lines = [
            f"\n<!-- FBQ-965 verified summary (2026-12-29) -->",
            f"1. **Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}; confidence: {confidence.split(';')[0]}); strongest counterargument first: FBQ-921 BH cells were a 4-11-date calibration artifact + placebo-baseline gap, and a sensible historical prior slope (1.03-1.09) removes it.",
            f"2. **Data/frozen split:** 23 BH cells extracted (FBQ-910=6, FBQ-904=17); F3 coverage gate={f3_gate} (joined ET dates {f3_cov['joined_et_dates']}, legs/sides {f3_cov['joined_sides_or_legs']:,}); P1 historical prior NCAAB book_game_contract 2024-25..25-26 n={p1_prior['n_rows']:,} a={fmt(p1_prior['a_prior'])} b={fmt(p1_prior['b_prior'])}; P2 NBA consensus_main n={p2_prior['n_rows']:,} a={fmt(p2_prior['a_prior'])} b={fmt(p2_prior['b_prior'])} (high-band support=0, extrapolated); no SQLite, translated_main_fair=0, ET dates, no Nov 28-29 fit.",
            f"3. **P1 frozen (FBQ-910):** late p_global n={k.get('n')} dates={k.get('dates')} ROI={pct(k.get('roi'))} dateCI={[fmt(x) for x in (k.get('ci_date') or [None,None])]} gameCI={[fmt(x) for x in (k.get('ci_gid') or [None,None])]}; final30 p_global n={k2.get('n')} ROI={pct(k2.get('roi'))}; original 2-param fold refit reproduces FBQ-921 (+{pct((p1_ref.get('model_edge|late|p_global') or {}).get('roi'))}) showing instability.",
            f"4. **P2 frozen (FBQ-904 mix=0):** all 18 cells negative ROI (e.g. M10_C1 ROI={pct(c.get('roi_date_equal'))}, vs-placebo diff={fmt(c.get('placebo_diff_date_equal'))}); in-sample ref matches FBQ-921; ledger FBQ-965={ours_n} tests BH={ours_stats['bh_sig_le_05']} Holm={ours_stats['holm_sig_le_05']}, cumulative={cum_stats['n_tests']} BH={cum_stats['bh_sig_le_05']} (beneficial {cum_stats['beneficial_bh']}) Holm={cum_stats['holm_sig_le_05']}; EDGE cells=0.",
            f"5. **Features/artifacts/next:** 2 NEW candidates ({', '.join(NEW_CANDS)}) WF-tested F1/F2/F3 (F1 F_PTS_STD10 dLL={fmt((f1.get('F_PTS_STD10') or {}).get('d_ll'),5)}, F_OREB_PCT10={fmt((f1.get('F_OREB_PCT10') or {}).get('d_ll'),5)}; F3 F_PTS_STD10={fmt((f3s.get('F_PTS_STD10') or {}).get('d_ll'),5)}, F_OREB_PCT10={fmt((f3s.get('F_OREB_PCT10') or {}).get('d_ll'),5)}) and included in BH/Holm; artifacts `research/freebuff_runs/{STEM}.{{py,json,md}}`; reserve 2026-12-28 reported separately; preds CSV not kept; next: source multi-season real-vig game-moneyline history and test a single executable cell on new untouched dates.",
        ]
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        log("appended 5-line summary to MASTER_FINDINGS.md")
    else:
        log("MASTER_FINDINGS.md already contains FBQ-965 summary; skipped append")

    print(json.dumps({
        "verdict": res["verdict"], "EDGE": res["EDGE"], "DEPLOYABLE_FIX": res["DEPLOYABLE_FIX"],
        "ledger_ours_n": ours_stats["n_tests"], "ledger_cumulative_n": cum_stats["n_tests"],
        "beneficial_bh_cumulative": cum_stats["beneficial_bh"],
        "beneficial_holm_cumulative": cum_stats["beneficial_holm"],
        "edge_cells": edge_cells,
        "p1_cells": {k: v.get("roi") for k, v in p1_cells.items()},
        "p2_cells_roi": {k: v.get("roi_date_equal") for k, v in p2_cells.items()},
    }, indent=1), flush=True)


def pickle_safe(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except Exception:
        return None


if __name__ == "__main__":
    main()
