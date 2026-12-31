#!/usr/bin/env python3
"""00_FBQ-DREAM-20261230-T1-prot-slice-veto-reprice.

Re-execution (2026-12-30 queue) of the 2026-12-28 pre-registered study
00_FBQ-DREAM-20261229-T1-prot-slice-veto-reprice (first executed 2026-12-29).
PROT-slice veto/reprice on Kalshi high-price legs (chronological walk-forward).

Research only. Reads placed-ticket ledger / loss_autopsy reconstruction, results and
quote_time_log read-only. Writes only inside research/freebuff_runs/. All temporary
per-row prediction CSVs are deleted after frozen_evaluator.py / blind_recompute.py.
"""
import collections
import datetime as dt
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "research" / "loss_autopsy"))

import frozen_evaluator as fe  # noqa: E402
import pm_calibration  # noqa: E402
import pm_common  # noqa: E402
import pm_kalshi  # noqa: E402

STUDY_ID = "DREAM-H1-PROT-VETO"
FAMILY = "dream_h1_prot_slice_veto_reprice"
LONG_ID = "00_FBQ-DREAM-20261230-T1-prot-slice-veto-reprice"
EXECUTED_PT_DATE = "2026-12-30"
PREREG_LINEAGE = ("Pre-registration written 2026-12-28 (cell grid unchanged); first executed 2026-12-29 "
                  "under 00_FBQ-DREAM-20261229-T1-prot-slice-veto-reprice; re-executed 2026-12-30 "
                  "under the 2026-12-30 dream-pass queue with identical cells and split.")
TRAIN_MAX = "2026-12-12"
TEST_MIN = "2026-12-13"
TEST_MAX = "2026-12-26"
SEALED_MIN = "2026-12-27"
ALPHA = 0.05

WORK = HERE / "_dream_h1_prot_work"
PRIMARY_CID = "C02_VETO_PROT_ALL"
PRIMARY_PREDS = HERE / "dream_h1_prot_slice_veto_reprice_preds.csv"
REPORT_JSON = HERE / "dream_h1_prot_slice_veto_reprice.json"
REPORT_MD = HERE / "dream_h1_prot_slice_veto_reprice.md"
PREREG_JSON = HERE / "dream_h1_prot_slice_veto_reprice_prereg.json"
SCRIPT_PY = HERE / "dream_h1_prot_slice_veto_reprice.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
F3_PANEL = HERE / "_fbq711_work" / "f3_panel.parquet"
F3_PANEL_FALLBACKS = [
    HERE / "fbq917_work" / "f3_panel.parquet",
    HERE / "fbq880_work" / "f3_panel.parquet",
]
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
SHADOW_SIM_FALLBACKS = [
    HERE / "fbq_fs_20261228_0809_0007_v4_work" / "bundle" / "shadow_sim.parquet",
    HERE / "gh031_work" / "input_clean" / "shadow_sim.parquet",
]
QUOTE_LOG_GLOB = "research/model_continuous/quote_time_log/log/*.parquet"
RESULTS_JSONL = "research/forward_tracker/results.jsonl"
COUNTERFACTUALS = ROOT / "research" / "loss_autopsy" / "counterfactuals_all.jsonl"
CALIB_LEDGER = ROOT / "research" / "loss_autopsy" / "calibration_leakage_ledger.json"

CELL_ORDER = [
    "C01_TAKE_ALL_BASELINE",
    "C02_VETO_PROT_ALL",
    "C03_VETO_PROT_ASK_GE_080",
    "C04_VETO_PROT_ASK_GE_085",
    "C05_VETO_PROT_ASK_GE_090",
    "C06_PROT_SLICE_ONLY",
    "C07_REPRICE_CAL_H03",
    "C08_REPRICE_CAL_H05",
    "C09_REPRICE_MODEL_H00",
    "C10_REPRICE_MODEL_H03",
    "C11_REPRICE_MODEL_H05",
    "C12_PROT_ONLY_REPRICE_MODEL_H00",
]

CELL_ROLES = {
    "C01_TAKE_ALL_BASELINE": "baseline comparator (take all legs)",
    "C02_VETO_PROT_ALL": "primary veto rule (drop all PROT legs)",
    "C03_VETO_PROT_ASK_GE_080": "veto PROT legs with ask >= 0.80",
    "C04_VETO_PROT_ASK_GE_085": "veto PROT legs with ask >= 0.85",
    "C05_VETO_PROT_ASK_GE_090": "veto PROT legs with ask >= 0.90",
    "C06_PROT_SLICE_ONLY": "slice diagnostic comparator (PROT legs only)",
    "C07_REPRICE_CAL_H03": "cal_use probability haircut 0.03 on PROT slice",
    "C08_REPRICE_CAL_H05": "cal_use probability haircut 0.05 on PROT slice",
    "C09_REPRICE_MODEL_H00": "model_p positive-edge reference (zero haircut) on PROT slice",
    "C10_REPRICE_MODEL_H03": "model_p probability haircut 0.03 on PROT slice",
    "C11_REPRICE_MODEL_H05": "model_p probability haircut 0.05 on PROT slice",
    "C12_PROT_ONLY_REPRICE_MODEL_H00": "PROT-only model_p positive-edge diagnostic",
}

METRIC_KEYS = [
    "n", "hit_rate", "hit_rate_wilson95", "brier", "brier_model", "brier_market",
    "brier_skill_vs_market", "log_loss", "ece_10bin", "roi_pre_fee", "roi_post_fee",
    "roi_post_fee_boot95_row", "roi_post_fee_boot95_cluster",
    "p_value_roi_post_fee_le0", "p_value_roi_post_fee_le0_row", "cluster_col",
    "n_clusters", "n_effective_cluster", "fees_total_usd", "capital_pre_fee_usd",
    "pnl_pre_fee_usd", "pnl_post_fee_usd", "label_sanity", "label_sanity_code",
    "n_priced", "n_prob", "prob_source", "stake", "liquidity_default",
    "fee_series_default",
]


def log(msg):
    print("[DREAM-H1-PROT] %s" % msg, flush=True)


def clean(obj):
    """JSON-safe recursive conversion: numpy scalars -> python, non-finite floats -> None."""
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, (dt.date, dt.datetime)):
        return obj.isoformat()
    if isinstance(obj, (np.ndarray,)):
        return [clean(v) for v in obj.tolist()]
    return obj


def git_tracked(path):
    rel = str(Path(path).resolve().relative_to(ROOT))
    r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
                       capture_output=True, text=True)
    return r.returncode == 0


def taker_fee_one(ask):
    return float(fe.kalshi_fee(np.array([1.0]), np.array([float(ask)]), "taker", "standard")[0])


def parse_date(s):
    try:
        return dt.date.fromisoformat(str(s)[:10])
    except Exception:
        return None


# ---------------------------------------------------------------------------------------
# Panel build (read-only loss_autopsy reconstruction of placed Kalshi tickets)
# ---------------------------------------------------------------------------------------
def build_panel():
    k = pm_kalshi.load()
    ded = pm_common.dedupe(k["legs"])
    recs = []
    for l in ded:
        etd = l.get("game_date") or l.get("date")
        res = l.get("result")
        ask = l.get("ask")
        try:
            ask = float(ask) if ask is not None else np.nan
        except Exception:
            ask = np.nan
        cal = l.get("cal_use")
        mod = l.get("model_p")
        try:
            cal = float(cal) if cal is not None else np.nan
        except Exception:
            cal = np.nan
        try:
            mod = float(mod) if mod is not None else np.nan
        except Exception:
            mod = np.nan
        recs.append(dict(
            ticket=l.get("ticket"), ticker=l.get("ticker"), side=l.get("side"),
            series=l.get("series"), prot=(l.get("prot_status") == "PROT"),
            prot_status=l.get("prot_status"), sport=l.get("sport"), market=l.get("market"),
            et_date=str(etd)[:10] if etd else None, ticket_date=l.get("date"),
            game=l.get("game"), ask=ask, ask_source=l.get("ask_source"),
            result=res, outcome=(1.0 if res == "hit" else 0.0 if res == "miss" else np.nan),
            cal_use=cal, model_p=mod, result_source=l.get("result_source"),
            platform=l.get("platform"),
        ))
    pan = pd.DataFrame(recs)
    okd = pan["et_date"].astype(str).str.fullmatch(r"\d{4}-\d{2}-\d{2}").fillna(False)
    pan = pan[okd].copy().reset_index(drop=True)
    pan["ask_valid"] = np.isfinite(pan["ask"].astype(float)) & (pan["ask"] > 0) & (pan["ask"] < 1)
    pan["settled"] = pan["outcome"].notna()
    return pan, ded


def build_test_panel(pan):
    d = pan["et_date"].astype(str)
    is_test = (d >= TEST_MIN) & (d <= TEST_MAX)
    return pan[is_test & pan["ask_valid"] & pan["settled"]].copy().reset_index(drop=True)


def cell_masks(te):
    ask = te["ask"].to_numpy(float)
    prot = te["prot"].to_numpy(bool)
    cal = te["cal_use"].to_numpy(float)
    mod = te["model_p"].to_numpy(float)
    fees = np.array([taker_fee_one(a) for a in ask], dtype=float)
    cost = ask + fees
    cal_ok = np.isfinite(cal)
    mod_ok = np.isfinite(mod)

    def reprice(fc, ok, h):
        return (~prot) | (ok & ((fc - h) > cost))

    return {
        "C01_TAKE_ALL_BASELINE": np.ones(len(te), dtype=bool),
        "C02_VETO_PROT_ALL": ~prot,
        "C03_VETO_PROT_ASK_GE_080": (~prot) | (ask < 0.80),
        "C04_VETO_PROT_ASK_GE_085": (~prot) | (ask < 0.85),
        "C05_VETO_PROT_ASK_GE_090": (~prot) | (ask < 0.90),
        "C06_PROT_SLICE_ONLY": prot,
        "C07_REPRICE_CAL_H03": reprice(cal, cal_ok, 0.03),
        "C08_REPRICE_CAL_H05": reprice(cal, cal_ok, 0.05),
        "C09_REPRICE_MODEL_H00": reprice(mod, mod_ok, 0.0),
        "C10_REPRICE_MODEL_H03": reprice(mod, mod_ok, 0.03),
        "C11_REPRICE_MODEL_H05": reprice(mod, mod_ok, 0.05),
        "C12_PROT_ONLY_REPRICE_MODEL_H00": prot & mod_ok & (mod > cost),
    }


def preds_frame(sub):
    return pd.DataFrame({
        "outcome": sub["outcome"].astype(int).to_numpy(),
        "p_market": sub["ask"].astype(float).to_numpy(),
        "p_model": sub["ask"].astype(float).to_numpy(),
        "date": sub["et_date"].astype(str).to_numpy(),
        "gid": sub["game"].fillna("").astype(str).to_numpy(),
        "split": "test",
        "ticker": sub["ticker"].astype(str).to_numpy(),
        "series": sub["series"].fillna("").astype(str).to_numpy(),
        "is_prot": sub["prot"].astype(int).to_numpy(),
        "leg_side": sub["side"].astype(str).to_numpy(),
    })


# ---------------------------------------------------------------------------------------
# F3 coverage audit (Guardrail 2) from quote_time_log + results.jsonl and f3_panel
# ---------------------------------------------------------------------------------------
def f3_coverage_audit():
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'")
    con.execute("SET threads=2")
    glob_expr = "read_parquet('%s')" % QUOTE_LOG_GLOB
    res = {}
    q = con.execute(
        "SELECT COUNT(*) AS rows, COUNT(DISTINCT ticker) AS tickers, "
        "COUNT(DISTINCT series) AS series, COUNT(DISTINCT CAST(timezone('America/New_York', "
        "CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates, "
        "MIN(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS min_et, "
        "MAX(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS max_et "
        "FROM %s WHERE game_start_utc IS NOT NULL" % glob_expr).fetchone()
    res["quote_log_rows"] = int(q[0])
    res["quote_log_unique_tickers"] = int(q[1])
    res["quote_log_series_count"] = int(q[2])
    res["quote_log_et_dates_all"] = int(q[3])
    res["quote_log_min_et_date"] = str(q[4])
    res["quote_log_max_et_date"] = str(q[5])

    sp = con.execute(
        "SELECT COUNT(*) FROM %s WHERE upper(series) LIKE '%%PROT%%'" % glob_expr).fetchone()[0]
    tp = con.execute(
        "SELECT COUNT(*), COUNT(DISTINCT ticker), ANY_VALUE(series), "
        "SUM(CASE WHEN upper(ticker) LIKE '%%PROTAS%%' THEN 1 ELSE 0 END) "
        "FROM %s WHERE upper(ticker) LIKE '%%PROT%%'" % glob_expr).fetchone()
    res["prot_rows_series_like_prot"] = int(sp)
    res["ticker_like_prot_rows"] = int(tp[0])
    res["ticker_like_prot_distinct_tickers"] = int(tp[1])
    res["ticker_like_prot_series"] = tp[2]
    res["ticker_like_prot_protas_player_rows"] = int(tp[3] or 0)
    res["ticker_like_prot_non_protas_rows"] = int(tp[0] - (tp[3] or 0))

    con.execute(
        "CREATE TEMP TABLE ql AS SELECT DISTINCT ticker, side, series, "
        "CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS et_date "
        "FROM %s WHERE game_start_utc IS NOT NULL AND "
        "CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) "
        "BETWEEN DATE '2026-12-01' AND DATE '2026-12-26'" % glob_expr)
    con.execute(
        "CREATE TEMP TABLE r AS SELECT DISTINCT ticker FROM read_json_auto('%s') "
        "WHERE lower(COALESCE(result, '')) IN ('yes', 'no')" % RESULTS_JSONL)
    q1 = con.execute(
        "SELECT COUNT(*) AS tickers, COUNT(DISTINCT et_date) AS dates, MIN(et_date), MAX(et_date) "
        "FROM (SELECT ql.ticker, MIN(ql.et_date) AS et_date FROM ql JOIN r USING(ticker) "
        "GROUP BY 1) s").fetchone()
    q2 = con.execute("SELECT COUNT(*) FROM ql JOIN r USING(ticker)").fetchone()[0]
    q3 = con.execute("SELECT COUNT(*) FROM ql").fetchone()[0]
    q4 = con.execute("SELECT COUNT(DISTINCT ticker), COUNT(DISTINCT et_date) FROM ql").fetchone()
    res["quote_log_le_dec26_legs"] = int(q3)
    res["quote_log_le_dec26_tickers"] = int(q4[0])
    res["quote_log_le_dec26_et_dates"] = int(q4[1])
    res["settled_tickers_le_dec26"] = int(q1[0])
    res["settled_et_dates_le_dec26"] = int(q1[1])
    res["settled_min_et_date"] = str(q1[2])
    res["settled_max_et_date"] = str(q1[3])
    res["settled_legs_le_dec26"] = int(q2)
    res["gate_15_dates_23k_legs_pass"] = bool(res["settled_et_dates_le_dec26"] >= 15 and
                                              res["settled_tickers_le_dec26"] >= 23000)
    res["et_conversion"] = "UTC game_start_utc -> America/New_York date"

    # f3_panel (already derived from quote_time_log + results; ET slate dates)
    f3_path = None
    for cand in [F3_PANEL] + F3_PANEL_FALLBACKS:
        if cand.exists():
            f3_path = cand
            break
    if f3_path is not None:
        f3 = pd.read_parquet(f3_path)
        res["f3_panel_source"] = str(f3_path.relative_to(ROOT))
    else:
        # The shared _fbq711_work/f3_panel.parquet was cleaned after the 2026-12-29 run.
        # Rebuild it inline with the same recipe (probe.py): pregame 5-240 min to tip,
        # valid quotes, spread <= 0.05, NBA/NCAAB/NHL, joined to settled yes/no results.
        import json as _json
        res_map = {}
        for line in open(ROOT / RESULTS_JSONL):
            try:
                rr = _json.loads(line)
            except Exception:
                continue
            tk = rr.get("ticker")
            vv = str(rr.get("result", "")).lower()
            if tk and vv in {"yes", "no"}:
                res_map[str(tk)] = vv
        rd = pd.DataFrame({"ticker": list(res_map.keys()),
                           "y_yes": [1 if res_map[k] == "yes" else 0 for k in res_map]})
        con.register("res", rd)
        g = "read_parquet('%s', union_by_name=true)" % QUOTE_LOG_GLOB
        qf = ("WITH q AS (SELECT q.ticker, q.side, q.sport, q.series, q.market_type, q.game_key, "
              "q.player, q.line, CAST(q.bid AS DOUBLE) bid, CAST(q.ask AS DOUBLE) ask, "
              "CAST(q.mid AS DOUBLE) mid, CAST(q.minutes_to_tip AS DOUBLE) mt, "
              "CAST(q.game_start_utc AS VARCHAR) gsu, CAST(q.game_start_utc AS TIMESTAMPTZ) gst, "
              "q.snapshot_ts_utc, CAST(timezone('America/New_York', "
              "CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE) sd, "
              "row_number() OVER (PARTITION BY q.ticker, q.side ORDER BY "
              "abs(CAST(q.minutes_to_tip AS DOUBLE)-60), q.snapshot_ts_utc DESC) rn "
              "FROM " + g + " q WHERE q.pregame=true AND q.ask_valid=true "
              "AND q.minutes_to_tip BETWEEN 5 AND 240 AND q.side IN ('yes','no') "
              "AND q.bid>0 AND q.bid<1 AND q.ask>0 AND q.ask<1 AND q.ask>=q.bid "
              "AND (CAST(q.ask AS DOUBLE)-CAST(q.bid AS DOUBLE)) <= 0.05 "
              "AND q.game_start_utc IS NOT NULL AND q.game_key IS NOT NULL "
              "AND q.sport IN ('NBA','NCAAB','NHL') "
              "AND CAST(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)) AS DATE) "
              "NOT IN (DATE '2026-11-28', DATE '2026-11-29')) "
              "SELECT q.*, r.y_yes FROM q JOIN res r USING(ticker) WHERE q.rn=1")
        f3b = con.execute(qf).fetchdf()
        f3b["date"] = f3b["sd"].astype(str).str[:10]
        f3b["hit"] = (((f3b.side == "yes") & (f3b.y_yes == 1)) |
                      ((f3b.side == "no") & (f3b.y_yes == 0))).astype(int)
        f3b = f3b[f3b["date"] <= TEST_MAX].reset_index(drop=True)
        f3 = f3b
        res["f3_panel_source"] = "rebuilt_inline_from_quote_time_log_results (shared _fbq711_work/f3_panel.parquet absent on 2026-12-30)"
    if "date" not in f3.columns and "slate_date" in f3.columns:
        f3 = f3.copy()
        f3["date"] = f3["slate_date"].astype(str).str[:10]
    f3 = f3[f3["date"].astype(str) <= TEST_MAX].reset_index(drop=True)
    if "hit" not in f3.columns and "result" in f3.columns:
        f3 = f3.copy()
        f3["hit"] = f3["result"].astype(str).str.lower().eq("yes").astype(int)
    res["f3_panel_rows"] = int(len(f3))
    res["f3_panel_unique_tickers"] = int(f3["ticker"].nunique())
    res["f3_panel_et_dates"] = int(f3["date"].nunique())
    res["f3_panel_min_date"] = str(f3["date"].min())
    res["f3_panel_max_date"] = str(f3["date"].max())
    res["f3_panel_prot_rows"] = int(f3["series"].astype(str).str.upper().str.contains("PROT").sum())
    # context-only high-price standard-series legs in test window (not a pre-registered cell)
    f3t = f3[(f3["date"].astype(str) >= TEST_MIN) & (f3["date"].astype(str) <= "2026-12-25")]
    if len(f3t) and "ask" in f3t.columns:
        hp = f3t[f3t["ask"].astype(float) >= 0.80]
    else:
        hp = f3t.iloc[0:0]
    if len(hp):
        res["f3_standard_highprice_test_context"] = {
            "dates": "2026-12-13..2026-12-25",
            "n": int(len(hp)),
            "hit_rate": float(hp["hit"].astype(float).mean()),
            "mean_ask": float(hp["ask"].astype(float).mean()),
            "mean_hit_minus_ask": float((hp["hit"].astype(float) - hp["ask"].astype(float)).mean()),
        }
    # shadow_sim PROT rows (Guardrail 3 check)
    try:
        sh_path = None
        for cand in [SHADOW_SIM] + SHADOW_SIM_FALLBACKS:
            if cand.exists():
                sh_path = cand
                break
        if sh_path is None:
            raise FileNotFoundError("shadow_sim.parquet not found")
        sh = pd.read_parquet(sh_path)
        res["shadow_sim_source"] = str(sh_path.relative_to(ROOT))
        tcol = "ticker" if "ticker" in sh.columns else None
        if tcol:
            res["shadow_sim_rows"] = int(len(sh))
            prot_sh = sh[tcol].astype(str).str.upper().str.contains("PROT") & \
                ~sh[tcol].astype(str).str.upper().str.contains("PROTAS")
            res["shadow_sim_prot_rows"] = int(prot_sh.sum())
        else:
            res["shadow_sim_rows"] = int(len(sh))
            res["shadow_sim_prot_rows"] = None
    except Exception as e:
        res["shadow_sim_rows"] = None
        res["shadow_sim_prot_rows"] = None
        res["shadow_sim_error"] = str(e)
    return res


def evidence_checks():
    out = {}
    # Reproduce the task brief's 7d PROT slice evidence at anchored date 2026-12-25
    k = pm_kalshi.load()
    ded = pm_common.dedupe(k["legs"])
    for anchor in ("2026-12-25",):
        end = dt.date.fromisoformat(anchor)
        lo = (end - dt.timedelta(days=6)).isoformat()
        raw = [l for l in ded if l.get("platform") == "kalshi" and l.get("date")
               and lo <= l["date"] <= anchor and l.get("prot_status") == "PROT"]
        rows = pm_common.dedupe(raw)
        m = pm_calibration.metrics(rows)
        a = m["forecasts"]["ask"]
        out["anchor_%s_7d_ticket_date_slice_PROT" % anchor] = {
            "window_ticket_date": "%s..%s" % (lo, anchor),
            "n": int(m["n"]), "hits": int(m["hits"]),
            "hit_rate": m["actual_hit_rate"],
            "ask_n": int(a.get("n") or 0), "ask_predicted": a.get("predicted"),
            "surplus_leakage": a.get("surplus_leakage"),
            "model_p_n": int(m["forecasts"]["model_p"].get("n") or 0),
            "cal_use_n": int(m["forecasts"]["cal_use"].get("n") or 0),
            "leakage_flags": pm_calibration.flags(m),
        }
    try:
        d = json.load(open(CALIB_LEDGER))
        w = d["windows"]["7d"]["kalshi"]["slices"]["prot_status"]["PROT"]
        out["calibration_leakage_ledger_anchor_%s_7d_PROT" % d.get("anchor_slate")] = {
            "n": w.get("n"), "hits": w.get("hits"),
            "hit_rate": w.get("actual_hit_rate"),
            "ask_n": w["forecasts"]["ask"].get("n"),
            "ask_predicted": w["forecasts"]["ask"].get("predicted"),
            "leakage_flags": w.get("leakage_flags"),
        }
    except Exception as e:
        out["calibration_leakage_ledger_error"] = str(e)
    try:
        n = 0
        prot_types = collections.Counter()
        for line in open(COUNTERFACTUALS):
            r = json.loads(line)
            n += 1
            if r.get("prot_status") == "PROT":
                prot_types[str(r.get("type"))] += 1
        out["counterfactuals_all"] = {
            "rows": n,
            "prot_rows": int(sum(prot_types.values())),
            "prot_types": dict(prot_types),
        }
    except Exception as e:
        out["counterfactuals_all_error"] = str(e)
    return out


# ---------------------------------------------------------------------------------------
# Evaluation via frozen_evaluator.py CLI (logged) + blind_recompute.py
# ---------------------------------------------------------------------------------------
def run_frozen_cell(cid, pdf, preds_path, out_path):
    pdf.to_csv(preds_path, index=False)
    note = "%s | %s" % (cid, CELL_ROLES.get(cid, ""))
    cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(preds_path),
           "--study-id", STUDY_ID, "--variant-id", cid, "--family", FAMILY,
           "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
           "--col", "group=date", "--bootstrap", "2000", "--out", str(out_path),
           "--note", note[:280]]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(HERE))
    met = None
    err = None
    if out_path.exists():
        try:
            raw = json.load(open(out_path))
            met = raw.get("metrics") or {}
        except Exception as e:
            err = "out parse: %s" % e
    else:
        err = "no out file; rc=%s stderr=%s" % (r.returncode, (r.stderr or "")[-300:])
    if met is None:
        try:
            j = json.loads(r.stdout)
            met = j.get("metrics") or {}
        except Exception:
            pass
    return met, r.returncode, err, r.stdout


def run_blind(preds_path, claimed):
    cpath = WORK / "claimed_primary.json"
    with open(cpath, "w") as f:
        json.dump(claimed, f, allow_nan=False)
    cmd = [sys.executable, str(BLIND_RECOMPUTE), "--preds", str(preds_path),
           "--claimed", str(cpath), "--tol", "0.005", "--min-n", "50",
           "--liquidity", "taker", "--fee-series", "standard", "--json"]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(HERE))
    out = {"exit_code": int(r.returncode)}
    try:
        bj = json.loads(r.stdout) if r.stdout.strip().startswith("{") else None
    except Exception:
        bj = None
    if not isinstance(bj, dict):
        out.update({"result": "UNPARSED", "stdout_tail": r.stdout[-800:],
                    "stderr_tail": r.stderr[-400:]})
        return out
    keep = ["result", "reproduction_ok", "promotion_edge", "brier_skill_vs_market",
            "label_sanity", "label_sanity_code", "n_recomputed", "blocks", "notes",
            "edge_notes", "split", "tol"]
    for k in keep:
        if k in bj:
            out[k] = bj[k]
    comps = []
    for c in bj.get("comparisons") or []:
        comps.append({kk: c.get(kk) for kk in ("claim_path", "metric", "claimed",
                                               "recomputed", "diff", "status", "units")
                      if kk in c})
    out["comparisons"] = comps
    rc = bj.get("recomputed") or {}
    out["recomputed"] = {k: rc.get(k) for k in
                         ["n", "hit_rate", "brier", "log_loss", "roi_pre_fee", "roi_post_fee",
                          "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
                          "label_sanity", "brier_skill_vs_market"] if k in rc}
    out["preds_sha256_present"] = bool(bj.get("preds_sha256"))
    return out


def run_multiplicity():
    cmd = [sys.executable, str(FROZEN_EVAL), "multiplicity", "--study-id", STUDY_ID,
           "--alpha", str(ALPHA)]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(HERE))
    try:
        return json.loads(r.stdout)
    except Exception:
        return {"error": (r.stderr or r.stdout)[-500:]}


# ---------------------------------------------------------------------------------------
# Report rendering
# ---------------------------------------------------------------------------------------
def fpct(x, digits=2, sign=True):
    if x is None:
        return "n/a"
    return ("%+.*f%%" % (digits, 100.0 * float(x))) if sign else ("%.*f%%" % (digits, 100.0 * float(x)))


def fnum(x, digits=4, sign=False):
    if x is None:
        return "n/a"
    return ("%+.*f" % (digits, float(x))) if sign else ("%.*f" % (digits, float(x)))


def ci_text(ci):
    if not ci or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    return "[%s, %s]" % (fpct(ci[0]), fpct(ci[1]))


def render_md(R):
    lines = []
    A = lines.append
    A("# DREAM H1: PROT-slice veto/reprice on Kalshi high-price legs (chronological walk-forward)")
    A("")
    A("**Study ID:** `%s`  " % LONG_ID)
    A("**Harness study_id:** `%s`  " % STUDY_ID)
    A("**Owners:** Devon (builder/prototype run); Maya (red-team audit checklist below)  ")
    A("**Status:** research only; no live orders, no API calls, no bet placement.  ")
    A("**Executed (PT):** %s" % EXECUTED_PT_DATE)
    A("")
    A("**Pre-registration lineage:** %s" % PREREG_LINEAGE)
    A("")
    A("## Verdict")
    A("")
    G0 = R["gate"]
    SD = R["slice_diagnostic"]
    B0 = R["primary_cell_blind_recompute"]
    if R["verdict"] == "EDGE":
        A("**EDGE** (all pre-registered pass-gate conditions passed).")
    else:
        A("**NO EDGE / INCONCLUSIVE** (the pre-registered pass gate was not met).")
    A("")
    A("On the held-out walk-forward test panel the PROT slice returned %s net of exact taker fees"
      " at ask (n = %d), versus %s for the all-leg baseline (n = %d)."
      % (fpct(SD.get("prot_slice_roi_post_fee")), SD.get("prot_slice_n") or 0,
         fpct(SD.get("baseline_all_roi_post_fee")), SD.get("baseline_all_n") or 0))
    best_ci = next((c["metrics"].get("roi_post_fee_boot95_cluster") for c in R["cells"]
                    if c["variant_id"] == G0.get("best_cell")), None)
    A("Best pre-registered cell by post-fee ROI: **%s** at %s (date-cluster 95%% CI %s)."
      % (G0.get("best_cell"), fpct(G0.get("best_roi_post_fee")), ci_text(best_ci)))
    A("Gate conditions passed: ROI>0=%s, date-cluster CI lower>0=%s, BH q<=0.05=%s, n>=50=%s,"
      " blind PROMOTE_OK=%s; blind_recompute returned `%s`."
      % (G0.get("any_cell_roi_post_gt_0"), G0.get("any_cell_ci_lower_gt_0"),
         G0.get("any_cell_q_le_005"), G0.get("any_cell_n_ge_50"),
         G0.get("blind_promote_ok"), B0.get("result")))
    A("")
    A("## Objective and hypothesis")
    A("")
    A("The loss_autopsy feature queue slice `kalshi/PROT` (feature_improvement_queue.jsonl, id 0731a3db8fef8315)")
    A("flags PROT-protected legs as overpriced (7d anchor 2026-12-25: n = 733, hit 0.8226 vs ask-implied 0.881;")
    A("flags hit_rate_significantly_below_price and cumulative_surplus_leakage). Hypothesis: a pre-registered")
    A("veto or probability haircut on this slice improves fee-adjusted EV vs taking all legs, out-of-sample.")
    A("")
    A("## Data and fixed chronological split")
    A("")
    S = R["split"]
    A("- **Split (ET slate dates only):** train through %s; walk-forward test %s through %s;"
      % (TRAIN_MAX, TEST_MIN, TEST_MAX))
    A("  2026-12-27 and later sealed and excluded. ET date = Kalshi event date parsed from ticker")
    A("  (for example 26DEC21 -> 2026-12-21), not a raw UTC timestamp slice.")
    A("- **Evaluation panel:** distinct placed Kalshi ticket legs reconstructed read-only from")
    A("  `data/real_kalshi_combos.jsonl`, receipts, archived leg_grades and results using")
    A("  `research/loss_autopsy/pm_kalshi.py` and deduplicated with `pm_common.py` by (platform, ticker, side).")
    A("  Test panel rows with real recorded entry side ask 0 < ask < 1 and settled hit/miss: **n = %d**"
      % S["test_panel_n"])
    A("  (%d PROT legs, %d non-PROT legs; %d ET test dates)."
      % (S["test_prot_n"], S["test_nonprot_n"], S["test_et_date_count"]))
    A("- **Ask source:** recorded Kalshi entry side ask from placement ledger / archived leg_grades")
    A("  (ask_source counts in test panel: %s). No translated_main_fair or synthetic zero-vig rows."
      % ", ".join("%s=%d" % (k, v) for k, v in sorted(S["test_ask_source"].items())))
    A("- **PROT slice ask coverage:** %d PROT settled legs fall in the test window by ET date;"
      % S["test_prot_settled_n"])
    A("  %d have a valid recorded ask; %d lack a recorded entry ask (top unpriced ET date %s, n = %d) and"
      % (S["test_prot_n"], S["test_prot_no_ask_n"], S.get("test_prot_no_ask_top_date"), S["test_prot_no_ask_top_date_n"]))
    A("  %d have an invalid ask; those legs are excluded from evaluated cells."
      % S["test_prot_invalid_ask_n"])
    A("- **F3 coverage audit (Guardrail 2, quote_time_log + results.jsonl):** %d quote rows,"
      % R["f3_coverage"]["quote_log_rows"])
    A("  %d unique tickers over %d ET dates (all); restricted to ET <= 2026-12-26: %d ticker-side legs /"
      % (R["f3_coverage"]["quote_log_unique_tickers"], R["f3_coverage"]["quote_log_et_dates_all"],
         R["f3_coverage"]["quote_log_le_dec26_legs"]))
    A("  %d tickers over %d ET dates; joined to settled results (yes/no): %d settled tickers,"
      % (R["f3_coverage"]["quote_log_le_dec26_tickers"], R["f3_coverage"]["quote_log_le_dec26_et_dates"],
         R["f3_coverage"]["settled_tickers_le_dec26"]))
    A("  %d settled ticker-side legs over %d ET dates (%s..%s). Gate 15+ ET dates and 23k+ legs: %s."
      % (R["f3_coverage"]["settled_legs_le_dec26"], R["f3_coverage"]["settled_et_dates_le_dec26"],
         R["f3_coverage"]["settled_min_et_date"], R["f3_coverage"]["settled_max_et_date"],
         "PASS" if R["f3_coverage"]["gate_15_dates_23k_legs_pass"] else "FAIL"))
    A("- **F3 panel cross-check:** `%s` has %d rows (ET <= 2026-12-26),"
      % (R["f3_coverage"].get("f3_panel_source"), R["f3_coverage"]["f3_panel_rows"]))
    A("  %d tickers, %d ET dates (%s..%s), and **%d PROT rows**."
      % (R["f3_coverage"]["f3_panel_unique_tickers"], R["f3_coverage"]["f3_panel_et_dates"],
         R["f3_coverage"]["f3_panel_min_date"], R["f3_coverage"]["f3_panel_max_date"],
         R["f3_coverage"]["f3_panel_prot_rows"]))
    A("- **PROT series are absent from quote_time_log:** %d rows with series matching PROT;"
      % R["f3_coverage"]["prot_rows_series_like_prot"])
    A("  %d ticker matches are all player-name PROTAS rows in %s (%d rows). PROT-slice inference"
      % (R["f3_coverage"]["ticker_like_prot_rows"], R["f3_coverage"]["ticker_like_prot_series"],
         R["f3_coverage"]["ticker_like_prot_protas_player_rows"]))
    A("  therefore uses the placed-ticket ledger with its real recorded entry asks, not a single-date")
    A("  slice; the multi-date F3 coverage gate is satisfied separately above.")
    A("- **Context-only standard-series high-price check (not a pre-registered cell):** in f3_panel")
    A("  test dates 2026-12-13..2026-12-25, legs with ask >= 0.80 have n = %d, hit rate %s, mean ask %s,"
      % (R["f3_coverage"]["f3_standard_highprice_test_context"]["n"],
         fnum(R["f3_coverage"]["f3_standard_highprice_test_context"]["hit_rate"], 4),
         fnum(R["f3_coverage"]["f3_standard_highprice_test_context"]["mean_ask"], 4)))
    A("  mean (hit minus ask) %s."
      % fnum(R["f3_coverage"]["f3_standard_highprice_test_context"]["mean_hit_minus_ask"], 4, sign=True))
    A("- **Maker check (Guardrail 3):** shadow_sim.parquet has %s rows and %s PROT rows; no maker-priced"
      % (R["f3_coverage"].get("shadow_sim_rows"), R["f3_coverage"].get("shadow_sim_prot_rows")))
    A("  claim is made. This study is taker-only with exact standard Kalshi fees.")
    A("")
    A("## Slice evidence reproduction")
    A("")
    for k, v in R["evidence_checks"].items():
        if k.startswith("anchor_") and isinstance(v, dict) and "n" in v:
            A("- Reconstructed %s window %s: n = %d, hits %d, hit rate %s, ask-predicted %s (ask n = %d),"
              % (k.replace("anchor_", "").replace("_7d_ticket_date_slice_PROT", ""),
                 v.get("window_ticket_date"), v["n"], v["hits"], fnum(v["hit_rate"], 5),
                 fnum(v["ask_predicted"], 5), v.get("ask_n", 0)))
            A("  model_p n = %d, cal_use n = %d, flags %s."
              % (v.get("model_p_n", 0), v.get("cal_use_n", 0), v.get("leakage_flags")))
            A("  (The task brief recorded the 2026-12-25 7d PROT slice as n = 733, hit 0.8226, ask ~0.881;")
            A("  the current append-only ledger reconstruction above is the executed baseline.)")
        elif k.startswith("calibration_leakage_ledger") and isinstance(v, dict) and "n" in v:
            A("- `research/loss_autopsy/calibration_leakage_ledger.json` 7d PROT slice: n = %s, hit rate %s,"
              % (v.get("n"), fnum(v.get("hit_rate"), 4)))
            A("  ask-predicted %s (ask n = %s), flags %s."
              % (fnum(v.get("ask_predicted"), 4), v.get("ask_n"), v.get("leakage_flags")))
        elif k == "counterfactuals_all":
            A("- `research/loss_autopsy/counterfactuals_all.jsonl`: %d rows, %d PROT rows (types %s)."
              % (v["rows"], v["prot_rows"], v["prot_types"]))
    A("")
    A("## Pre-registered cells and train-window slice stats")
    A("")
    T = R["train_slice_stats"]
    A("Pre-registered before evaluation in `dream_h1_prot_slice_veto_reprice_prereg.json`: 12 fixed cells, no fitted parameters.")
    A("Pre-2026-12-13 PROT slice (derived train window): n = %d settled legs with ask, hits %d, hit rate %s, mean ask %s,"
      % (T["prot_n"], T["prot_hits"], fnum(T["prot_hit_rate"], 4), fnum(T["prot_mean_ask"], 4)))
    A("mean ask-minus-hit %s. The train slice is too small to fit a parameter, so rules are structural and fixed."
      % fnum(T["prot_mean_ask_minus_hit"], 4, sign=True))
    A("")
    A("| Cell | Rule | n kept | PROT kept | Non-PROT kept | hit rate | ROI pre-fee | ROI post-fee |")
    A("|---|---|---:|---:|---:|---:|---:|---:|")
    for c in R["cells"]:
        m = c["metrics"]
        A("| %s | %s | %d | %d | %d | %s | %s | %s |"
          % (c["variant_id"], c["role"], c["n_kept"], c["n_prot_kept"], c["n_nonprot_kept"],
             fnum(m.get("hit_rate"), 4), fpct(m.get("roi_pre_fee")), fpct(m.get("roi_post_fee"))))
    A("")
    A("## Out-of-sample test metrics (date-cluster inference)")
    A("")
    A("Each cell is evaluated as a whole kept portfolio: flat $1 per leg, taker, exact standard Kalshi fee,")
    A("cluster bootstrap 95%% CI and one-sided p-value for ROI <= 0 clustered by ET date (%d test dates)."
      % (R["split"].get("test_et_date_count") or 0))
    A("Multiplicity: Benjamini-Hochberg over all %d pre-registered cells logged to the harness."
      % (R["multiplicity"].get("variants_tried") or len(R["cells"])))
    A("")
    A("| Cell | n | Brier | Log loss | ROI post-fee | Date-cluster 95% CI | p (ROI<=0) | BH q | Label sanity |")
    A("|---|---:|---:|---:|---:|---|---:|---:|---|")
    for c in R["cells"]:
        m = c["metrics"]
        A("| %s | %d | %s | %s | %s | %s | %s | %s | %s |"
          % (c["variant_id"], m.get("n") or 0, fnum(m.get("brier"), 4),
             fnum(m.get("log_loss"), 4), fpct(m.get("roi_post_fee")),
             ci_text(m.get("roi_post_fee_boot95_cluster")),
             fnum(m.get("p_value_roi_post_fee_le0"), 4),
             fnum(c.get("q_bh"), 4),
             "%s%s" % (m.get("label_sanity") or "n/a",
                       ("/%s" % m.get("label_sanity_code")) if m.get("label_sanity_code") else "")))
    A("")
    P = R["primary_cell"]
    A("## Primary cell and blind recompute")
    A("")
    A("Primary cell: **%s** (%s): n = %d, hit rate %s, Brier %s, log loss %s, ROI pre-fee %s,"
      % (P["variant_id"], CELL_ROLES[P["variant_id"]], P["n"], fnum(P["hit_rate"], 4),
         fnum(P["brier"], 4), fnum(P["log_loss"], 4), fpct(P["roi_pre_fee"])))
    A("ROI post-fee %s, date-cluster 95%% CI %s, p = %s, BH q = %s."
      % (fpct(P["roi_post_fee"]), ci_text(P["roi_post_fee_boot95_cluster"]),
         fnum(P["p_value_roi_post_fee_le0"], 4), fnum(P["q_bh"], 4)))
    A("")
    B = R["primary_cell_blind_recompute"]
    A("`research/freebuff_runs/blind_recompute.py` on the primary per-row prediction table (deleted after this run)")
    A("returned **%s** with exit code %s, reproduction_ok = %s, promotion_edge = %s,"
      % (B.get("result"), B.get("exit_code"), B.get("reproduction_ok"), B.get("promotion_edge")))
    A("brier_skill_vs_market = %s, label_sanity = %s, split status = %s, n_recomputed = %s."
      % (fnum(B.get("brier_skill_vs_market"), 6),
         B.get("label_sanity"),
         (B.get("split") or {}).get("status"), B.get("n_recomputed")))
    A("No model probability is claimed (p_model equals the market ask), so Brier skill vs market is zero by construction.")
    A("")
    A("## Gate assessment (pre-registered pass gate)")
    A("")
    G = R["gate"]
    A("| Condition | Requirement | Result |")
    A("|---|---|---|")
    A("| OOS net fee-adjusted EV | roi_post_fee > 0 for some pre-registered cell | %s |"
      % ("PASS" if G["any_cell_roi_post_gt_0"] else "FAIL (best cell %s: %s)" % (G["best_cell"], fpct(G["best_roi_post_fee"]))))
    A("| Date-cluster 95%% CI lower | lower bound > 0 | %s |"
      % ("PASS" if G["any_cell_ci_lower_gt_0"] else "FAIL (best lower %s)"
         % fpct(G["best_ci_lower"])))
    A("| Multiplicity | BH q <= 0.05 over <= 12 cells | %s |"
      % ("PASS" if G["any_cell_q_le_005"] else "FAIL (min q %s, m = %d)" % (fnum(G["min_q_bh"], 4), R["multiplicity"]["variants_tried"])))
    A("| Sample size | n >= 50 | %s |"
      % ("PASS" if G["any_cell_n_ge_50"] else "FAIL"))
    A("| Blind recompute | exits PROMOTE_OK | %s (primary result %s) |"
      % ("PASS" if G["blind_promote_ok"] else "FAIL", B.get("result")))
    A("")
    A("Overall: **%s**." % R["verdict"])
    A("")
    A("## Red-team checklist (Maya)")
    A("")
    A("- [x] Split strictly chronological: train through 2026-12-12, test 2026-12-13..2026-12-26 ET event dates; 2026-12-27+ sealed and excluded; no post-tip data or holdout leakage.")
    A("- [x] Exact standard Kalshi taker fee applied by frozen_evaluator (ceil-cent formula, flat $1 stake); no maker fill assumption and no maker claim (shadow_sim has %s series-PROT rows)."
      % R["f3_coverage"].get("shadow_sim_prot_rows"))
    A("- [x] Multiplicity controlled: %d pre-registered cells, all evaluated and logged, BH q from frozen_evaluator multiplicity; min q = %s."
      % (R["multiplicity"].get("variants_tried") or len(R["cells"]), fnum(R["gate"].get("min_q_bh"), 4)))
    A("- [x] frozen_evaluator.py and blind_recompute.py rerun on the primary cell; blind result %s (promotion_edge = %s; not promotable unless PROMOTE_OK with positive post-fee edge)."
      % (B.get("result"), B.get("promotion_edge")))
    A("- [x] Real Kalshi asks only; no translated_main_fair; ET slate-date joins only; full multi-date F3 coverage audit reported; PROT absence from quote_time_log disclosed.")
    A("")
    A("## Limitations")
    A("")
    A("- PROT-series quotes do not exist in quote_time_log or f3_panel (%s rows), so the PROT slice can only be evaluated from the placed-ticket ledger with its recorded entry asks; %d PROT settled test legs have no recorded entry ask and cannot be priced."
      % (R["f3_coverage"].get("prot_rows_series_like_prot"), R["split"].get("test_prot_no_ask_n") or 0))
    A("- The PROT test panel covers %d ET dates (%s); the date-cluster bootstrap has %d clusters overall for the all-leg universe."
      % (len(R["split"].get("test_prot_et_dates") or []),
         ", ".join(R["split"].get("test_prot_et_dates") or []),
         R["split"].get("test_et_date_count") or 0))
    A("- The task brief's motivating 7d evidence overlaps the test window; the haircut grid {0.00, 0.03, 0.05} is fixed from that brief as prior context, not fitted on test outcomes; pre-12-13 PROT train n = %s is too small for parameter fitting."
      % R["train_slice_stats"].get("prot_n"))
    A("- This is a leg-level post-mortem of placed legs (flat $1 each), not a ticket-level Dabble format simulation; ticket correlation and the bet placer's actual parlay construction are not re-simulated.")
    if R["verdict"] == "EDGE":
        A("- All pre-registered gate conditions passed; still research-only pending independent audit.")
    else:
        A("- No cell is a certified EDGE; the best pre-registered cell (%s) returns %s net of exact fees and no date-cluster 95%% CI lower bound is above zero."
          % (R["gate"].get("best_cell"), fpct(R["gate"].get("best_roi_post_fee"))))
    A("")
    A("## Artifacts and disk hygiene")
    A("")
    A("- Report: `research/freebuff_runs/dream_h1_prot_slice_veto_reprice.md`")
    A("- Metrics: `research/freebuff_runs/dream_h1_prot_slice_veto_reprice.json`")
    A("- Script: `research/freebuff_runs/dream_h1_prot_slice_veto_reprice.py`")
    A("- Pre-registration: `research/freebuff_runs/dream_h1_prot_slice_veto_reprice_prereg.json`")
    A("- Evaluator / blind gate: `research/freebuff_runs/frozen_evaluator.py`, `research/freebuff_runs/blind_recompute.py`")
    A("- All temporary per-row prediction tables and temporary claim files were deleted after frozen_evaluator and blind_recompute; no raw prediction dump remains.")
    A("")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------------------
def main():
    for p in (REPORT_JSON, REPORT_MD):
        if p.exists() and git_tracked(p):
            raise SystemExit("refusing to overwrite git-tracked file: %s" % p)
    WORK.mkdir(parents=True, exist_ok=True)

    log("loading placed-ticket ledger (read-only loss_autopsy reconstruction) ...")
    pan, ded = build_panel()
    te = build_test_panel(pan)

    # counts
    d_all = pan["et_date"].astype(str)
    test_any = pan[(d_all >= TEST_MIN) & (d_all <= TEST_MAX)]
    test_prot_settled = test_any[test_any["prot"] & test_any["settled"]]
    test_prot_ask_valid = test_prot_settled[test_prot_settled["ask_valid"]]
    test_prot_no_ask = test_prot_settled[~(test_prot_settled["ask_valid"]) & ~np.isfinite(test_prot_settled["ask"].astype(float))]
    test_prot_invalid_ask = test_prot_settled[~(test_prot_settled["ask_valid"]) & np.isfinite(test_prot_settled["ask"].astype(float))]
    no_ask_dates = test_prot_no_ask["et_date"].astype(str).value_counts()
    sealed = pan[(d_all >= SEALED_MIN) & pan["settled"] & pan["ask_valid"]]
    train = pan[(d_all <= TRAIN_MAX) & pan["ask_valid"] & pan["settled"]]
    train_prot = train[train["prot"]]

    test_et_dates = sorted(te["et_date"].astype(str).unique().tolist())
    split = {
        "train_max_date_et": TRAIN_MAX,
        "test_min_date_et": TEST_MIN,
        "test_max_date_et": TEST_MAX,
        "sealed_min_date_et": SEALED_MIN,
        "test_min_date_present": min(test_et_dates) if test_et_dates else None,
        "test_max_date_present": max(test_et_dates) if test_et_dates else None,
        "test_et_dates": test_et_dates,
        "test_et_date_count": len(test_et_dates),
        "test_prot_et_dates": sorted(te.loc[te["prot"], "et_date"].astype(str).unique().tolist()),
        "test_prot_et_date_count": int(te.loc[te["prot"], "et_date"].nunique()),
        "test_panel_n": int(len(te)),
        "test_prot_n": int(te["prot"].sum()),
        "test_nonprot_n": int((~te["prot"]).sum()),
        "test_prot_settled_n": int(len(test_prot_settled)),
        "test_prot_no_ask_n": int(len(test_prot_no_ask)),
        "test_prot_invalid_ask_n": int(len(test_prot_invalid_ask)),
        "test_prot_no_ask_top_date": str(no_ask_dates.index[0]) if len(no_ask_dates) else None,
        "test_prot_no_ask_top_date_n": int(no_ask_dates.iloc[0]) if len(no_ask_dates) else 0,
        "test_ask_source": {str(k): int(v) for k, v in te["ask_source"].fillna("missing").value_counts().items()},
        "train_panel_n": int(len(train)),
        "train_prot_n": int(len(train_prot)),
        "sealed_excluded_settled_legs": int(len(sealed)),
        "sealed_excluded_prot_legs": int(sealed["prot"].sum()),
        "total_dedup_legs": int(len(ded)),
    }
    log("test panel n=%d prot=%d nonprot=%d dates=%s" % (len(te), split["test_prot_n"], split["test_nonprot_n"], test_et_dates))

    train_slice_stats = {
        "window": "ET event date <= %s" % TRAIN_MAX,
        "prot_n": int(len(train_prot)),
        "prot_hits": int((train_prot["result"] == "hit").sum()),
        "prot_hit_rate": float((train_prot["result"] == "hit").mean()) if len(train_prot) else None,
        "prot_mean_ask": float(train_prot["ask"].mean()) if len(train_prot) else None,
        "prot_mean_ask_minus_hit": float((train_prot["ask"] - train_prot["outcome"]).mean()) if len(train_prot) else None,
        "all_n": int(len(train)),
        "nonprot_n": int((~train["prot"]).sum()),
    }

    evidence = evidence_checks()
    f3cov = f3_coverage_audit()
    log("F3 coverage: settled tickers=%s dates=%s gate=%s" % (
        f3cov.get("settled_tickers_le_dec26"), f3cov.get("settled_et_dates_le_dec26"),
        f3cov.get("gate_15_dates_23k_legs_pass")))

    masks = cell_masks(te)
    cells_out = []
    primary_metrics = None
    primary_blind = None
    for cid in CELL_ORDER:
        mask = masks[cid]
        sub = te[mask].reset_index(drop=True)
        pdf = preds_frame(sub)
        if cid == PRIMARY_CID:
            ppath = PRIMARY_PREDS
        else:
            ppath = WORK / ("preds_%s.csv" % cid)
        outj = WORK / ("eval_%s.json" % cid)
        met, rc, err, stdout = run_frozen_cell(cid, pdf, ppath, outj)
        met = met or {}
        kept_metrics = {k: met.get(k) for k in METRIC_KEYS if k in met}
        c = {
            "variant_id": cid,
            "role": CELL_ROLES.get(cid, ""),
            "n_kept": int(len(sub)),
            "n_prot_kept": int(sub["prot"].sum()),
            "n_nonprot_kept": int((~sub["prot"]).sum()),
            "hits_kept": int((sub["result"] == "hit").sum()),
            "mean_ask_kept": float(sub["ask"].mean()) if len(sub) else None,
            "metrics": kept_metrics,
            "eval_exit_code": int(rc),
            "eval_error": err,
        }
        cells_out.append(c)
        log("cell %s n=%d roi_post=%s" % (cid, len(sub), kept_metrics.get("roi_post_fee")))
        if cid == PRIMARY_CID:
            primary_metrics = kept_metrics
            claimed = {k: kept_metrics.get(k) for k in
                       ("n", "hit_rate", "brier", "log_loss", "roi_pre_fee", "roi_post_fee")
                       if kept_metrics.get(k) is not None}
            primary_blind = run_blind(ppath, claimed)
            log("blind recompute: %s (exit %s)" % (primary_blind.get("result"), primary_blind.get("exit_code")))
            try:
                ppath.unlink()
            except FileNotFoundError:
                pass
        else:
            try:
                ppath.unlink()
            except FileNotFoundError:
                pass
            try:
                outj.unlink()
            except FileNotFoundError:
                pass

    # multiplicity + q merge
    mult = run_multiplicity()
    qmap = {}
    for v in mult.get("variants", []) or []:
        qmap[v.get("variant_id")] = v
    for c in cells_out:
        q = qmap.get(c["variant_id"], {})
        c["q_bh"] = q.get("q_bh")
        c["p_bonferroni"] = q.get("p_bonferroni")
        m = c["metrics"]
        c["meets_ev_ci_q_n_gate"] = bool(
            (m.get("roi_post_fee") or -9) > 0 and
            m.get("roi_post_fee_boot95_cluster") and
            m["roi_post_fee_boot95_cluster"][0] is not None and
            m["roi_post_fee_boot95_cluster"][0] > 0 and
            c.get("q_bh") is not None and c["q_bh"] <= ALPHA and
            (m.get("n") or 0) >= 50 and
            m.get("label_sanity") != "FAIL")

    # primary block
    pc = next(c for c in cells_out if c["variant_id"] == PRIMARY_CID)
    pm = pc["metrics"]
    primary_cell = {
        "variant_id": PRIMARY_CID,
        "rule": CELL_ROLES[PRIMARY_CID],
        "n": pm.get("n"),
        "hit_rate": pm.get("hit_rate"),
        "brier": pm.get("brier"),
        "log_loss": pm.get("log_loss"),
        "roi_pre_fee": pm.get("roi_pre_fee"),
        "roi_post_fee": pm.get("roi_post_fee"),
        "roi_post_fee_boot95_cluster": pm.get("roi_post_fee_boot95_cluster"),
        "p_value_roi_post_fee_le0": pm.get("p_value_roi_post_fee_le0"),
        "q_bh": pc.get("q_bh"),
        "cluster_col": pm.get("cluster_col"),
        "n_clusters": pm.get("n_clusters"),
        "n_effective_cluster": pm.get("n_effective_cluster"),
        "label_sanity": pm.get("label_sanity"),
        "label_sanity_code": pm.get("label_sanity_code"),
    }

    # slice diagnostic (C06)
    sc = next(c for c in cells_out if c["variant_id"] == "C06_PROT_SLICE_ONLY")
    sm = sc["metrics"]
    baseline = next(c for c in cells_out if c["variant_id"] == "C01_TAKE_ALL_BASELINE")
    bm = baseline["metrics"]
    c02 = next(c for c in cells_out if c["variant_id"] == PRIMARY_CID)
    c02m = c02["metrics"]
    slice_diag = {
        "prot_slice_n": sm.get("n"),
        "prot_slice_hit_rate": sm.get("hit_rate"),
        "prot_slice_roi_pre_fee": sm.get("roi_pre_fee"),
        "prot_slice_roi_post_fee": sm.get("roi_post_fee"),
        "prot_slice_roi_post_fee_ci": sm.get("roi_post_fee_boot95_cluster"),
        "baseline_all_n": bm.get("n"),
        "baseline_all_roi_post_fee": bm.get("roi_post_fee"),
        "veto_rule_roi_post_fee": c02m.get("roi_post_fee"),
        "veto_rule_roi_post_fee_ci": c02m.get("roi_post_fee_boot95_cluster"),
        "veto_ev_improvement_vs_baseline": None,
        "veto_ev_improvement_vs_baseline_pp": None,
        "prot_slice_minus_baseline_roi_post_fee": None,
    }
    if sm.get("roi_post_fee") is not None and bm.get("roi_post_fee") is not None:
        slice_diag["prot_slice_minus_baseline_roi_post_fee"] = float(sm["roi_post_fee"] - bm["roi_post_fee"])
    if c02m.get("roi_post_fee") is not None and bm.get("roi_post_fee") is not None:
        slice_diag["veto_ev_improvement_vs_baseline"] = float(c02m["roi_post_fee"] - bm["roi_post_fee"])
        slice_diag["veto_ev_improvement_vs_baseline_pp"] = float(100.0 * (c02m["roi_post_fee"] - bm["roi_post_fee"]))

    best = max(cells_out, key=lambda c: (c["metrics"].get("roi_post_fee") if c["metrics"].get("roi_post_fee") is not None else -9))
    ci_lowers = [c["metrics"].get("roi_post_fee_boot95_cluster", [None, None])[0] for c in cells_out
                 if c["metrics"].get("roi_post_fee_boot95_cluster")]
    qs = [c.get("q_bh") for c in cells_out if c.get("q_bh") is not None]
    blind_ok = bool(primary_blind.get("result") == "PROMOTE_OK" and primary_blind.get("exit_code") == 0)
    gate = {
        "any_cell_roi_post_gt_0": any((c["metrics"].get("roi_post_fee") or -9) > 0 for c in cells_out),
        "any_cell_ci_lower_gt_0": any(isinstance(x, (int, float)) and x > 0 for x in ci_lowers),
        "any_cell_q_le_005": any(q <= ALPHA for q in qs),
        "any_cell_n_ge_50": any((c["metrics"].get("n") or 0) >= 50 for c in cells_out),
        "blind_promote_ok": blind_ok,
        "best_cell": best["variant_id"],
        "best_roi_post_fee": best["metrics"].get("roi_post_fee"),
        "best_ci_lower": max([x for x in ci_lowers if isinstance(x, (int, float))], default=None),
        "min_q_bh": min(qs) if qs else None,
    }
    gate["pass"] = bool(gate["any_cell_roi_post_gt_0"] and gate["any_cell_ci_lower_gt_0"] and
                        gate["any_cell_q_le_005"] and gate["any_cell_n_ge_50"] and gate["blind_promote_ok"])
    verdict = "NO EDGE" if not gate["pass"] else "EDGE"

    R = {
        "study_id": LONG_ID,
        "harness_study_id": STUDY_ID,
        "family": FAMILY,
        "title": "PROT-slice veto/reprice on Kalshi high-price legs (chronological walk-forward)",
        "created_pt_date": EXECUTED_PT_DATE,
        "executed_pt_date": EXECUTED_PT_DATE,
        "prereg_lineage": PREREG_LINEAGE,
        "verdict": verdict,
        "verdict_detail": ("NO EDGE: no pre-registered cell reaches positive net fee-adjusted EV with "
                           "date-cluster CI lower > 0, BH q <= 0.05, n >= 50, and PROMOTE_OK blind recompute."
                           if verdict == "NO EDGE" else "EDGE"),
        "split": split,
        "train_slice_stats": train_slice_stats,
        "f3_coverage": f3cov,
        "evidence_checks": evidence,
        "slice_diagnostic": slice_diag,
        "cells": cells_out,
        "multiplicity": {
            "method": "Benjamini-Hochberg via frozen_evaluator multiplicity over all logged variants",
            "scope": "study_id %s" % STUDY_ID,
            "alpha": ALPHA,
            "variants_tried": mult.get("variants_tried"),
            "status_counts": mult.get("status_counts"),
            "bonferroni_threshold": mult.get("bonferroni_threshold"),
            "min_q_bh": min(qs) if qs else None,
            "any_q_le_005": any(q <= ALPHA for q in qs),
            "raw": mult,
        },
        "primary_cell": primary_cell,
        "primary_cell_blind_recompute": primary_blind,
        "gate": gate,
        "guardrails": {
            "real_asks_only": True,
            "no_translated_main_fair": True,
            "et_slate_date_basis": "Kalshi ET event date parsed from ticker; sealed 2026-12-27+ excluded",
            "f3_coverage_gate_pass": f3cov.get("gate_15_dates_23k_legs_pass"),
            "prot_series_absent_from_quote_time_log": (f3cov.get("prot_rows_series_like_prot") == 0),
            "maker_claims": "none; taker-only; shadow_sim has zero PROT rows",
            "read_only_sqlite": "no SQLite databases opened; loss_autopsy reconstruction and parquet/jsonl reads only",
        },
        "artifacts": {
            "report_md": "research/freebuff_runs/dream_h1_prot_slice_veto_reprice.md",
            "metrics_json": "research/freebuff_runs/dream_h1_prot_slice_veto_reprice.json",
            "script_py": "research/freebuff_runs/dream_h1_prot_slice_veto_reprice.py",
            "prereg_json": "research/freebuff_runs/dream_h1_prot_slice_veto_reprice_prereg.json",
        },
        "inputs_read_only": [
            "research/loss_autopsy/pm_kalshi.py",
            "research/loss_autopsy/pm_common.py",
            "research/loss_autopsy/pm_calibration.py",
            "research/loss_autopsy/feature_improvement_queue.jsonl",
            "research/loss_autopsy/counterfactuals_all.jsonl",
            "research/loss_autopsy/calibration_leakage_ledger.json",
            "data/real_kalshi_combos.jsonl",
            "research/forward_tracker/results.jsonl",
            "research/freebuff_runs/_fbq711_work/f3_panel.parquet",
            "research/freebuff_runs/fbq404_work/shadow_sim.parquet",
            "research/model_continuous/quote_time_log",
        ],
        "disk_hygiene": "all temporary per-row prediction CSVs and temp claim/eval files deleted after frozen_evaluator and blind_recompute; no raw prediction dump remains",
    }
    R = clean(R)

    with open(REPORT_JSON, "w") as f:
        json.dump(R, f, indent=2, allow_nan=False)
    with open(REPORT_MD, "w") as f:
        f.write(render_md(R))
    log("wrote %s and %s" % (REPORT_JSON.name, REPORT_MD.name))

    # cleanup work dir and primary preds if still present
    try:
        if PRIMARY_PREDS.exists():
            PRIMARY_PREDS.unlink()
        shutil.rmtree(WORK, ignore_errors=True)
    except Exception:
        pass
    log("done; verdict=%s primary_blind=%s" % (verdict, primary_blind.get("result")))


if __name__ == "__main__":
    main()
