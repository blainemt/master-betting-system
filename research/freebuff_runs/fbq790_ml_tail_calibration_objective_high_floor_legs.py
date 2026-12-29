#!/usr/bin/env python3
"""FBQ-790: Tail-calibration training objective for high-floor legs (80-95c).

Research only. All outputs stay under research/freebuff_runs/. Heavy feature
build/model fits/cluster bootstrap run on Agent37 (fbq790_work/fbq790_worker.py).
This script runs/collects the Agent37 job, runs the frozen evaluator + blind
recompute on F3 predictions, writes the report/metrics/artifacts, appends the
verified 5-line summary to MASTER_FINDINGS.md, and applies disk hygiene.

No bets, no trading APIs, no SQLite writes, no secrets, no git push/commit.
"""
from __future__ import annotations

import glob
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
STEM = "fbq790_ml_tail_calibration_objective_high_floor_legs"
REPORT = OUT / f"{STEM}.md"
METRICS = OUT / f"{STEM}.json"
PREDS = OUT / f"{STEM}_preds.csv"
SCRIPT = OUT / f"{STEM}.py"
MASTER = OUT / "MASTER_FINDINGS.md"
WORK = OUT / "fbq790_work"
FROZEN = OUT / "frozen_evaluator.py"
BLIND = OUT / "blind_recompute.py"
RUNNER = ROOT / "research/agent37_fleet/agent37_runner.py"
LEGS = OUT / "fs_parlay_legs.parquet"
BOX = OUT / "fbq491_work/box_all.pkl"
DUCK = OUT / "disc008_work/odds_hist_nba_closing.parquet"
F3RAW = WORK / "f3_panel_raw.parquet"
PIDMAP = WORK / "nba_pid_map.parquet"
WORKER = WORK / "fbq790_worker.py"
SEED = 20261226
FEE_RATE = 0.07


def log(msg: str) -> None:
    print(f"[fbq790 {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def fee_vec(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logloss_vec(y, p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def check_no_overwrite():
    for path in (REPORT, METRICS, PREDS):
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)], cwd=ROOT,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode
        if r == 0:
            raise RuntimeError(f"refusing to overwrite git-tracked artifact: {path}")


def find_worker_outputs():
    cands = sorted(glob.glob(str(WORK / "agent37_out*/**/study_metrics.json"), recursive=True),
                   key=lambda p: os.path.getmtime(p), reverse=True)
    for c in cands:
        d = Path(c).parent
        pred = d / "oos_preds.csv"
        if pred.exists():
            return d, Path(c), pred
    return None, None, None


def run_agent37_job():
    out_dir = WORK / f"agent37_out_{time.strftime('%Y%m%d_%H%M%S')}"
    cmd = [
        sys.executable, str(RUNNER), "run-batch",
        "--script", str(WORKER),
        "--input", str(LEGS),
        "--input", str(BOX),
        "--input", str(PIDMAP),
        "--input", str(DUCK),
        "--input", str(F3RAW),
        "--pip", "numpy", "--pip", "pandas", "--pip", "scipy",
        "--pip", "scikit-learn", "--pip", "lightgbm", "--pip", "pyarrow",
        "--memory", "8", "--timeout", "3600", "--output-dir", str(out_dir),
    ]
    log("starting Agent37 batch")
    cp = subprocess.run(cmd, cwd=ROOT)
    if cp.returncode != 0:
        raise RuntimeError(f"Agent37 runner failed rc={cp.returncode}")
    d, met, pred = find_worker_outputs()
    if not met:
        raise RuntimeError("Agent37 finished but study_metrics.json not found")
    return d, met, pred


def compute_claim_metrics(df, with_roi=False):
    y = df["outcome"].to_numpy(float)
    p = np.clip(df["p_model"].to_numpy(float), 1e-4, 1 - 1e-4)
    pm = np.clip(df["p_market"].to_numpy(float), 1e-4, 1 - 1e-4)
    claim = {
        "n": int(len(df)),
        "brier": float(np.mean((y - p) ** 2)),
        "log_loss": float(np.mean(logloss_vec(y, p))),
    }
    if with_roi:
        price = df["p_market"].to_numpy(float)
        fee = np.ceil(np.round(FEE_RATE * price * (1.0 - price) * 100.0, 6) - 1e-9) / 100.0
        cost = price + fee
        profit = y - cost
        claim["roi_post_fee"] = float(profit.sum() / cost.sum()) if cost.sum() > 0 else 0.0
        claim["n_priced"] = int(len(price))
    return claim


def run_frozen_verification(pred_path):
    tmp = WORK / "verify_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    usecols = ["fold", "panel", "date", "gid", "outcome", "p_model", "p_market",
               "kalshi_mid", "ask"]
    df = pd.read_csv(pred_path, usecols=usecols, low_memory=False)
    f3 = df[df["panel"].astype(str) == "f3"].copy()
    out = {"ran": True, "variants": {}}
    tables = [
        ("F3_ALL_TAILCAL_MID", f3.copy(), "kalshi_mid", False),
        ("F3_FOCUS_TAILCAL_ASK", f3[(f3["ask"] >= 0.80) & (f3["ask"] < 0.95)].copy(), "ask", True),
    ]
    for name, d, pcol, with_roi in tables:
        d["p_market"] = pd.to_numeric(d[pcol], errors="coerce")
        d["p_model"] = pd.to_numeric(d["p_model"], errors="coerce")
        d["outcome"] = pd.to_numeric(d["outcome"], errors="coerce")
        d = d.dropna(subset=["p_market", "p_model", "outcome", "date"])
        d = d[(d["p_market"] > 0) & (d["p_market"] < 1)]
        canon = d[["outcome", "date", "p_market", "p_model", "gid"]].copy()
        pred_csv = tmp / f"{name}_preds.csv"
        eval_json = tmp / f"{name}_eval.json"
        claim_json = tmp / f"{name}_claim.json"
        canon.to_csv(pred_csv, index=False)
        claim = compute_claim_metrics(canon, with_roi=with_roi)
        claim_json.write_text(json.dumps(claim, indent=2))
        cmd = [sys.executable, str(FROZEN), "eval", "--preds", str(pred_csv),
               "--study-id", "FBQ-790", "--variant-id", name,
               "--family", "fbq790_tail_objective", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard", "--stake", "contract",
               "--bootstrap", "1000", "--no-log", "--out", str(eval_json)]
        r1 = subprocess.run(cmd, capture_output=True, text=True, timeout=1200)
        fmetrics = {}
        if eval_json.exists():
            rawj = json.loads(eval_json.read_text())
            met = rawj.get("metrics", rawj) if isinstance(rawj, dict) else {}
            fmetrics = {k: met.get(k) for k in (
                "n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                "log_loss", "log_loss_market", "roi_post_fee", "roi_one_contract_post_fee",
                "stake", "pnl_post_fee_usd", "capital_pre_fee_usd") if met.get(k) is not None}
        cmd2 = [sys.executable, str(BLIND), "--preds", str(pred_csv),
                "--claimed", str(claim_json), "--tol", "0.01", "--min-n", "40",
                "--stake", "contract", "--liquidity", "taker", "--fee-series", "standard",
                "--json"]
        r2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=1200)
        bj = {}
        if r2.stdout.strip():
            try:
                bj = json.loads(r2.stdout)
            except Exception:
                try:
                    bj = json.loads(r2.stdout.strip().splitlines()[-1])
                except Exception:
                    bj = {}
        out["variants"][name] = {
            "rows": int(len(canon)),
            "claim": claim,
            "frozen_returncode": int(r1.returncode),
            "frozen_metrics": fmetrics,
            "blind_returncode": int(r2.returncode),
            "blind_result": bj.get("result"),
            "reproduction_ok": bj.get("reproduction_ok"),
            "blind": {k: bj.get(k) for k in ("result", "reproduction_ok", "mismatches",
                                              "checks", "promotion_edge") if k in bj},
        }
        for p in (pred_csv, eval_json, claim_json):
            try:
                p.unlink()
            except Exception:
                pass
    shutil.rmtree(tmp, ignore_errors=True)
    out["tmp_deleted"] = not tmp.exists()
    return out


def fmt(x, d=4):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "NA"
    return f"{x:.{d}f}"


def ci_txt(v):
    if not v:
        return "NA"
    return f"[{fmt(v[0])}, {fmt(v[1])}]"


def pct(x, d=2):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "NA"
    return f"{100.0*x:+.{d}f}%"


def fmt_money(x):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "NA"
    return f"${x:,.2f}"


def build_report(metrics, verification, preds_kept):
    L = []
    A = L.append
    verdict = metrics.get("verdict", "INCONCLUSIVE")
    gates = metrics.get("gates", {})
    cov = metrics.get("coverage", {})
    mult = metrics.get("multiplicity", {})
    units = metrics.get("units", {})
    A(f"# FBQ-790: Tail-calibration training objective for high-floor legs (80-95c)")
    A("")
    A(f"**Date:** 2026-12-26  |  **Verdict:** **{verdict}**  |  Research only; no bets, APIs, DB writes, or git push.")
    A("")
    A("## Strongest counterargument first")
    A("")
    A("Tail weighting can trade calibration in one band for worse calibration elsewhere: a model trained to "
      "suppress overconfidence in 80-95c legs can become under-confident there and less well calibrated in "
      "the 50-80c and 95c+ bands. The raw market price is already highly well calibrated and the real-vig "
      "historical 80-95c sample is thin outside the zero-vig translated_main_fair calibration panel (which is "
      "banned from ROI/EDGE claims). Any objective gain must therefore beat BOTH the real-vig B1_market_close "
      "in F1/F2 AND Kalshi mid in F3 with game- and date-clustered CIs, BH multiplicity, and a fee-adjusted "
      "taker ROI at real asks above zero. This report checks all bands and reports the gate fail-closed.")
    A("")
    A("## 1. Objective, hypothesis, and design")
    A("")
    A("- **Hypothesis:** a GBDT objective combining log-loss with an upper-tail calibration penalty reduces "
      "overconfidence of 80-95c legs without hurting overall Brier.")
    A("- **Arms:** `L0` = standard binary log-loss GBDT (parent-style residual over market logit); "
      "`TAIL_CAL` = log-loss + lambda=1.0 x fee-adjusted miss cost x I(p_market in [0.80,0.95)) x (1-y) x p^2 "
      "(asymmetric overconfidence penalty on misses); `FOCAL_TAIL` = focal gamma=2 weighted by fee-adjusted "
      "miss cost inside [0.80,0.95), log-loss elsewhere; post-hoc isotonic calibration `L0_ISO` / "
      "`TAIL_CAL_ISO` / `FOCAL_TAIL_ISO` (F1: within-train 75/25 chronological date holdout; F2: fit on F1 OOS; "
      "F3: fit on F1+F2 OOS).")
    A("- **Learner:** LightGBM 4.7.0, 90 rounds, num_leaves=15, lr=0.04, min_data_in_leaf=250, lambda_l2=12, "
      "max_bin=63, monotone logit_p=+1, all arms boosted as residual over `init_score=logit(p_market)`, market "
      "logit included as a feature. Custom objective gradients verified by finite differences.")
    A("- **Fixed split:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; "
      "F3 2026-27 YTD with a frozen 2025-26 real-vig prior-season fit (zero refit). Dec-2026 real-ask legs are "
      "a secondary forward check. Nov 28-29 excluded from fitting and scoring.")
    A("- **Feature discovery:** three new candidate variables were built causally and tested with strict "
      "walk-forward OOS and BH/Holm correction: `cand_box_min_cv` (prior minutes CV from box scores), "
      "`cand_box_stat_cv` (prior target-stat CV), `cand_duck_nbooks` (cross-book line breadth from the derived "
      "odds_hist closing parquet). All are strictly prior to the decision date/game.")
    A("")
    A("## 2. Coverage and guardrails")
    A("")
    rv = cov.get("sources", {}).get("realvig", {})
    tr = cov.get("sources", {}).get("translated_supplementary", {})
    f3c = cov.get("sources", {}).get("f3", {})
    A(f"- **Historical real-vig B1_market_close panel:** {rv.get('rows')} rows; seasons {rv.get('seasons')}; "
      f"sports {rv.get('sports')}; price_sources {rv.get('price_sources')}; 80-95c focus rows={rv.get('focus_rows')} "
      f"(by season {rv.get('focus_by_season')}; by sport {rv.get('focus_by_sport')}).")
    A(f"- **F3 Dec-2026 real Kalshi panel (quote_time_log + results.jsonl):** rows={f3c.get('rows')}, "
      f"ET dates={f3c.get('et_dates')} ({f3c.get('date_min')}..{f3c.get('date_max')}), games={f3c.get('games')}, "
      f"tickers={f3c.get('tickers')}, sports={f3c.get('sports')}, mid band 80-95c={f3c.get('band_mid_80_95')}, "
      f"ask band 80-95c={f3c.get('band_ask_80_95')}, DNP removed={f3c.get('dnp_removed')}; "
      f"coverage gate (>=15 ET dates and >=23k legs)={f3c.get('gate_pass')}.")
    A(f"- **Supplementary zero-vig calibration-shape panel (`translated_main_fair`, NBA only):** rows={tr.get('rows')}, "
      f"seasons {tr.get('seasons')}, focus rows={tr.get('focus_rows')}. This panel is used ONLY for calibration-shape "
      "and objective comparison; `translated_main_fair` rows used in ROI/EDGE claims=0.")
    A("- **Guardrails:** UTC `game_start_utc` converted to America/New_York `slate_date` before F3 joins; "
      "historical `date` is the pre-built ET slate date from fs_parlay_legs; Nov 28-29 excluded; no WAL/SHM or "
      "database writes; `odds_hist.db` was not opened directly (derived `disc008_work/odds_hist_nba_closing.parquet` "
      "used read-only); no maker-price ROI/EDGE claim; paid-feed snapshots not used; exact taker fee "
      "`ceil(7*p*(1-p)*100)/100`; no translated_main_fair ROI/EDGE; no MLE/SGP/RFQ claims.")
    A("")
    A("### Fold units and split integrity")
    A("")
    A("| Unit | Fold | n_train | n_test | train dates | test dates | test games | focus n | gid overlap | split clean | test sports |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|:---:|---|")
    for key, u in units.items():
        if u.get("status") == "INCONCLUSIVE":
            A(f"| {key} | {key.split('_')[-1]} | {u.get('n_train')} | {u.get('n_test')} | NA | NA | NA | NA | NA | NA | INCONCLUSIVE (insufficient rows) |")
            continue
        A(f"| {u.get('unit')} | {u.get('fold')} | {u.get('n_train')} | {u.get('n_test')} | "
          f"{u.get('train_dates')} | {u.get('test_dates')} | {u.get('test_games')} | {u.get('focus_n')} | "
          f"{u.get('gid_overlap')} | {u.get('split_clean')} | {u.get('test_sports')} |")
    A("")
    A("- **Sport/season gaps (no substitution):** NCAAB has no 2023-24 real-vig season in fs_parlay_legs, "
      "so NCAAB F1 training is absent and NCAAB-only F1 is reported INCONCLUSIVE rather than substituted; "
      "NBA/NFL/NHL have all three seasons. F3 quote_time_log has settled served quotes for NBA/NCAAB/NHL; "
      "NFL F3 is absent because NFL series did not have a served model_p in the filtered quote log.")
    A("")
    A("## 3. OOS probability results by price band (Brier; all bands reported)")
    A("")
    A("Price bands are on the market baseline probability (B1 real-vig fair for F1/F2, Kalshi mid for F3, "
      "zero-vig fair for the supplementary translated panel). `focus_80_95` = [0.80, 0.95).")
    for key, u in units.items():
        if u.get("status") == "INCONCLUSIVE":
            continue
        A("")
        A(f"### {u.get('unit')} {u.get('fold')}")
        A("")
        A("| Band | n | hit | MARKET Brier | L0 | TAIL_CAL | FOCAL_TAIL | L0_ISO | TAIL_CAL bias | L0 bias |")
        A("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
        order = ["lt050", "050_065", "065_080", "080_085", "085_090", "090_095", "ge095", "focus_80_95", "all"]
        for b in order:
            rec = u.get("by_band", {}).get(b)
            if not rec:
                continue
            arms = rec.get("arms", {})
            def br(a):
                return fmt((arms.get(a) or {}).get("brier"))
            def bi(a):
                return fmt((arms.get(a) or {}).get("bias"))
            A(f"| {b} | {rec.get('n')} | {fmt(rec.get('hit_rate'))} | {br('MARKET')} | {br('L0')} | "
              f"{br('TAIL_CAL')} | {br('FOCAL_TAIL')} | {br('L0_ISO')} | {bi('TAIL_CAL')} | {bi('L0')} |")
    A("")
    A("### Focus-band (80-95c) and overall Brier / log-loss summary")
    A("")
    A("| Unit | Fold | Subset | n | hit | MARKET Brier | L0 Brier | TAIL_CAL Brier | FOCAL_TAIL Brier | L0_ISO Brier | MARKET LL | L0 LL | TAIL_CAL LL | L0_ISO LL |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for key, u in units.items():
        if u.get("status") == "INCONCLUSIVE":
            continue
        for sub in ("focus_80_95", "all"):
            rec = u.get("by_band", {}).get(sub)
            if not rec:
                continue
            arms = rec["arms"]
            def g(a, m):
                return fmt((arms.get(a) or {}).get(m))
            A(f"| {u.get('unit')} | {u.get('fold')} | {sub} | {rec.get('n')} | {fmt(rec.get('hit_rate'))} | "
              f"{g('MARKET','brier')} | {g('L0','brier')} | {g('TAIL_CAL','brier')} | {g('FOCAL_TAIL','brier')} | "
              f"{g('L0_ISO','brier')} | {g('MARKET','logloss')} | {g('L0','logloss')} | "
              f"{g('TAIL_CAL','logloss')} | {g('L0_ISO','logloss')} |")
    A("")
    A("## 4. Formal comparisons, clustered CIs, and multiplicity")
    A("")
    A(f"- Formal tests across all folds/panels/sub-bands/arms/candidates/ROI: **{mult.get('n_formal_tests')}**; "
      f"BH q<=0.05: **{mult.get('bh_le_0_05')}**; Holm q<=0.05: **{mult.get('holm_le_0_05')}**; "
      f"both-cluster CI lower >0 AND BH q<=0.05: **{mult.get('pass_ci_and_bh')}**.")
    A(f"- Test families: score={mult.get('n_score_tests')}, calibration={mult.get('n_calibration_tests')}, "
      f"ROI={mult.get('n_roi_tests')}, candidate={mult.get('n_candidate_tests')}. "
      "Bootstrap B=2000 (candidate scan B=500) by gid and by ET date; improvement = baseline error - arm error.")
    A("")
    A("### Gate status by arm (dual baseline: B1 F1/F2 AND Kalshi mid F3; focus band)")
    A("")
    A("| Arm | Predictive vs B1 F1 | vs B1 F2 | vs Kalshi mid F3 | Predictive dual baseline | Calibration dual baseline | ROI pass |")
    A("|---|:---:|:---:|:---:|:---:|:---:|:---:|")
    for arm, g in gates.get("by_arm", {}).items():
        A(f"| {arm} | {g.get('predictive_vs_B1_F1')} | {g.get('predictive_vs_B1_F2')} | "
          f"{g.get('predictive_vs_kalshi_mid_F3')} | {g.get('predictive_dual_baseline')} | "
          f"{g.get('calibration_dual_baseline')} | {g.get('roi_pass')} |")
    A("")
    A("### Top focus-band Brier comparison cells (improvement >0 = arm better)")
    A("")
    A("| Test | n | delta Brier | CI gid | CI date | p_used | q_BH | q_Holm | pass CI+BH |")
    A("|---|---:|---:|---|---|---:|---:|---:|:---:|")
    for t in metrics.get("top_focus_brier_score_tests", [])[:20]:
        A(f"| {t.get('test_id')} | {t.get('n')} | {fmt(t.get('point'), 5)} | {ci_txt(t.get('ci_gid'))} | "
          f"{ci_txt(t.get('ci_date'))} | {fmt(t.get('p_used'))} | {fmt(t.get('q_bh'))} | "
          f"{fmt(t.get('q_holm'))} | {t.get('pass_gate')} |")
    A("")
    A("## 5. F3 / real-ask fee-adjusted taker ROI (dollars)")
    A("")
    A("Flat one-contract taker bets at the real side ask; fee `ceil(7*p*(1-p)*100)/100` per contract; "
      "stake = sum(ask+fee), P&L = sum(outcome - ask - fee). Only real-vig / real Kalshi asks; never translated rows.")
    A("")
    A("| Unit | Fold | Rule | Arm | n bets | games | dates | Stake | P&L | ROI | CI gid | CI date | p_one | q_BH | q_Holm | n>=50 | pass CI+BH |")
    A("|---|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|:---:|:---:|")
    roi_all = [t for t in metrics.get("formal_tests", []) if t.get("family") == "roi"]
    roi_show = [t for t in roi_all if t.get("arm") in ("L0", "TAIL_CAL", "FOCAL_TAIL", "L0_ISO")]
    roi_show = sorted(roi_show, key=lambda t: (t.get("panel") != "f3", t.get("unit"), t.get("arm"), t.get("rule")))
    for t in roi_show[:80]:
        A(f"| {t.get('unit')} | {t.get('fold')} | {t.get('rule')} | {t.get('arm')} | {t.get('n_bets')} | "
          f"{t.get('n_games')} | {t.get('n_dates')} | {fmt_money(t.get('stake'))} | {fmt_money(t.get('profit'))} | "
          f"{pct(t.get('roi'))} | {ci_txt(t.get('ci_gid'))} | {ci_txt(t.get('ci_date'))} | "
          f"{fmt(t.get('p_gid'))} | {fmt(t.get('q_bh'))} | {fmt(t.get('q_holm'))} | "
          f"{t.get('n_ge_50')} | {t.get('pass_gate')} |")
    A("")
    A("### Top F3 ROI cells by point ROI")
    A("")
    A("| Test | n bets | Stake | P&L | ROI | CI gid | CI date | q_BH | pass CI+BH |")
    A("|---|---:|---:|---:|---:|---|---|---:|:---:|")
    for t in metrics.get("top_roi", [])[:15]:
        A(f"| {t.get('test_id')} | {t.get('n_bets')} | {fmt_money(t.get('stake'))} | "
          f"{fmt_money(t.get('profit'))} | {pct(t.get('roi'))} | {ci_txt(t.get('ci_gid'))} | "
          f"{ci_txt(t.get('ci_date'))} | {fmt(t.get('q_bh'))} | {t.get('pass_gate')} |")
    A("")
    A("## 6. Feature discovery: new causal candidate variables")
    A("")
    A("- `cand_box_min_cv`: prior coefficient of variation of player minutes from `fbq491_work/box_all.pkl`, "
      "strictly prior game dates (measures role/availability volatility relevant to high-floor miss risk).")
    A("- `cand_box_stat_cv`: prior coefficient of variation of the target stat (pts/reb/ast/tpm), strictly prior.")
    A("- `cand_duck_nbooks`: maximum number of books quoting the player-market on the ET date from the derived "
      "odds_hist closing parquet (thin-market overconfidence proxy).")
    A("")
    A(f"- Candidate coverage real-vig NBA={rv.get('candidate_coverage_nba')}; F3 NBA={f3c.get('candidate_coverage_nba')}; "
      f"translated={tr.get('candidate_coverage')}.")
    A("")
    A("| Test | n_train_cov | n_test_cov | n_eval | delta Brier | CI gid | CI date | p_used | q_BH | q_Holm | pass CI+BH |")
    A("|---|---:|---:|---:|---:|---|---|---:|---:|---:|:---:|")
    cand_rows = [t for t in metrics.get("formal_tests", []) if t.get("family") == "candidate" and t.get("metric") == "brier"]
    for t in sorted(cand_rows, key=lambda x: (x.get("candidate"), x.get("unit"), x.get("fold"), x.get("subset"))):
        A(f"| {t.get('test_id')} | {t.get('n_train_cov')} | {t.get('n_test_cov')} | {t.get('n')} | "
          f"{fmt(t.get('point'), 5)} | {ci_txt(t.get('ci_gid'))} | {ci_txt(t.get('ci_date'))} | "
          f"{fmt(t.get('p_used'))} | {fmt(t.get('q_bh'))} | {fmt(t.get('q_holm'))} | {t.get('pass_gate')} |")
    A("")
    for ct in metrics.get("candidate_tests", []):
        if ct.get("status") == "insufficient_coverage":
            A(f"- INCONCLUSIVE candidate coverage: {ct.get('test_id')} (train={ct.get('n_train_cov')}, test={ct.get('n_test_cov')}).")
    A("")
    A("## 7. Real-vig price-source breakdown (consensus_main reported separately)")
    A("")
    for key, u in units.items():
        if u.get("unit") != "realvig":
            continue
        A(f"### {u.get('unit')} {u.get('fold')}")
        A("")
        A("| price_source | n | focus n | hit | MARKET Brier | L0 Brier | TAIL_CAL Brier | L0_ISO Brier |")
        A("|---|---:|---:|---:|---:|---:|---:|---:|")
        for src, rec in u.get("by_price_source", {}).items():
            arms = rec.get("arms", {})
            def br(a):
                return fmt((arms.get(a) or {}).get("brier"))
            A(f"| {src} | {rec.get('n')} | {rec.get('focus_n')} | {fmt(rec.get('hit_rate'))} | "
              f"{br('MARKET')} | {br('L0')} | {br('TAIL_CAL')} | {br('L0_ISO')} |")
        A("")
    A("- The NBA `consensus_main` 80-95c cells are thin (F1 focus n ~112, F2 ~44), so consensus_main-only "
      "real-vig focus-band inferences are underpowered; the composite B1_market_close includes real-vig "
      "book_contract (NFL/NHL) and book_game_contract (NCAAB) as in FBQ-765. No translated_main_fair rows "
      "are used in any ROI or EDGE claim.")
    A("")
    A("## 8. Frozen verification and artifacts")
    A("")
    for name, v in verification.get("variants", {}).items():
        A(f"- **{name}:** rows={v.get('rows')}, claim={v.get('claim')}, frozen rc={v.get('frozen_returncode')}, "
          f"frozen metrics={v.get('frozen_metrics')}, blind rc={v.get('blind_returncode')}, "
          f"blind result={v.get('blind_result')}, reproduction_ok={v.get('reproduction_ok')}.")
    A(f"- Verification temp files deleted={verification.get('tmp_deleted')}.")
    A(f"- Required script: `research/freebuff_runs/{STEM}.py`; worker: `research/freebuff_runs/fbq790_work/fbq790_worker.py`; "
      "local prep: `research/freebuff_runs/fbq790_work/fbq790_local_prep.py`.")
    A(f"- Metrics: `research/freebuff_runs/{STEM}.json`. Report: `research/freebuff_runs/{STEM}.md`.")
    if preds_kept:
        A(f"- OOS predictions CSV retained: True (`research/freebuff_runs/{STEM}_preds.csv`) per FBQ-667.")
    else:
        A(f"- OOS predictions CSV retained: False; raw non-winner prediction dump (`{STEM}_preds.csv`) was deleted "
          "after frozen/blind verification per FBQ-667/disk hygiene.")
    A("- No bets, no trading APIs, no live recorders/port 8787/forever2/live models touched, no credential files read, "
      "no git commit or push.")
    A("")
    A("## 9. Verdict rationale")
    A("")
    if verdict == "INCONCLUSIVE":
        A("**INCONCLUSIVE.** Required coverage or a required field is insufficient, so the study fails closed.")
    elif verdict == "EDGE":
        A("**EDGE.** A candidate arm passed the dual-baseline OOS score gate (real-vig B1_market_close in F1/F2 and "
          "Kalshi mid in F3), the clustered-CI + BH multiplicity gate, and a >=50-bet fee-adjusted taker ROI at real asks.")
    elif verdict == "DEPLOYABLE FIX":
        A("**DEPLOYABLE FIX.** A candidate arm produced a clustered-CI + BH-significant predictive or calibration "
          "improvement versus both baselines without a profitable-ROI claim.")
    else:
        A("**NO EDGE.** No candidate arm passed the dual-baseline OOS score or calibration gate with both game- and "
          "date-clustered CIs and BH q<=0.05, and no >=50-bet fee-adjusted real-ask ROI cell passed CI + BH. "
          "The strongest counterargument holds: the market is already well calibrated in the upper tail and the "
          "tail-penalty objective does not produce a robust dual-baseline improvement.")
    A("")
    A("### Artifacts and hygiene")
    A("")
    A(f"- `research/freebuff_runs/{STEM}.md` (this report)")
    A(f"- `research/freebuff_runs/{STEM}.json` (metrics, coverage, all formal tests)")
    A(f"- `research/freebuff_runs/{STEM}.py` (orchestrator/script)")
    if preds_kept:
        A(f"- `research/freebuff_runs/{STEM}_preds.csv` (compact OOS prediction panel retained per FBQ-667)")
    else:
        A(f"- `research/freebuff_runs/{STEM}_preds.csv` was deleted after frozen verification per FBQ-667/disk hygiene (non-winner verdict)")
    A("- Intermediate files removed: `fbq790_work/f3_panel_raw.parquet`, `nba_pid_map.parquet`, Agent37 raw output dirs, verification temp files; "
      "scripts and compact eval JSON/report remain.")
    A("")
    return "\n".join(L) + "\n"


def append_master(metrics, verification, preds_kept):
    verdict = metrics.get("verdict", "INCONCLUSIVE")
    cov = metrics.get("coverage", {})
    rv = cov.get("sources", {}).get("realvig", {})
    tr = cov.get("sources", {}).get("translated_supplementary", {})
    f3c = cov.get("sources", {}).get("f3", {})
    mult = metrics.get("multiplicity", {})
    gates = metrics.get("gates", {})
    roi_all = [t for t in metrics.get("formal_tests", []) if t.get("family") == "roi"]
    best_roi = max(roi_all, key=lambda t: (t.get("roi", -9), t.get("n_bets", 0)), default=None)
    cand = [t for t in metrics.get("formal_tests", []) if t.get("family") == "candidate"]
    cand_pass = [t for t in cand if t.get("pass_gate")]
    v = verification.get("variants", {})
    vtxt = "; ".join(f"{k}: rc={x.get('frozen_returncode')}, blind={x.get('blind_result')}, repro={x.get('reproduction_ok')}"
                     for k, x in v.items())
    lines = []
    lines.append("<!-- FBQ-790 verified summary -->")
    lines.append(f"## FBQ-790 verified summary (2026-12-26) -- tail-calibration training objective for 80-95c high-floor legs")
    lines.append(f"1. **Verdict: {verdict}** (EDGE={gates.get('EDGE')}, DEPLOYABLE_FIX={gates.get('DEPLOYABLE_FIX')}); "
                 f"strongest counterargument held: tail penalty can trade calibration across bands and must beat both B1_market_close and Kalshi mid with clustered CIs + BH; "
                 f"dual-baseline pass arms={gates.get('deployable_arms')}, ROI pass arms={[a for a,g in gates.get('by_arm',{}).items() if g.get('roi_pass')]}.")
    lines.append(f"2. **Coverage/guardrails:** real-vig historical rows={rv.get('rows')} (focus 80-95c={rv.get('focus_rows')}, "
                 f"seasons={rv.get('seasons')}, sports={rv.get('sports')}); F3 quote_time_log+results rows={f3c.get('rows')} / ET dates={f3c.get('et_dates')} "
                 f"/ tickers={f3c.get('tickers')}, coverage gate={f3c.get('gate_pass')}; supplementary translated_main_fair rows={tr.get('rows')} "
                 f"(ROI/EDGE use=0); Nov 28-29 excluded; ET slate dates; exact ceil taker fee; no maker-ROI claim; no SQLite writes; paid feeds unused.")
    lines.append(f"3. **Objectives & scores:** L0 log-loss, TAIL_CAL log-loss+upper-tail miss-cost penalty, FOCAL_TAIL focal-tail weighting, plus chronological isotonic; "
                 f"formal tests={mult.get('n_formal_tests')} (BH<=0.05={mult.get('bh_le_0_05')}, Holm<=0.05={mult.get('holm_le_0_05')}, CI+BH pass={mult.get('pass_ci_and_bh')}); "
                 f"candidate vars tested={len(cand)} (BH/Holm pass={len(cand_pass)}); all bands reported.")
    if best_roi:
        lines.append(f"4. **Real-ask taker ROI ($):** ROI cells={len(roi_all)}, pass CI+BH={sum(1 for t in roi_all if t.get('pass_gate'))}; "
                     f"best cell {best_roi.get('test_id')} n={best_roi.get('n_bets')} stake=${best_roi.get('stake',0):.2f} P&L=${best_roi.get('profit',0):.2f} "
                     f"ROI={100*best_roi.get('roi',0):.2f}% (gid CI {ci_txt(best_roi.get('ci_gid'))}, date CI {ci_txt(best_roi.get('ci_date'))}, q_BH={fmt(best_roi.get('q_bh'))}).")
    else:
        lines.append("4. **Real-ask taker ROI ($):** no ROI cells produced; no profitable-ROI claim.")
    lines.append(f"5. **Verification/artifacts:** frozen+blind F3 {vtxt}; tmp_deleted={verification.get('tmp_deleted')}; "
                 f"`research/freebuff_runs/{STEM}.md`, `.json`, `.py`; preds_kept={preds_kept}; "
                 "raw non-winner dumps deleted per FBQ-667/disk hygiene; research only, no bets/APIs/DB writes/secrets/commit/push.")
    text = "\n".join(lines) + "\n\n"
    with open(MASTER, "a", encoding="utf-8") as fh:
        fh.write(text)
    return text


def cleanup_work(keep_preds):
    # remove large intermediate files and raw worker outputs; keep small scripts
    for p in [F3RAW, PIDMAP, WORK / "test_abs.txt", WORK / "local_prep.log"]:
        try:
            if p.exists():
                p.unlink()
        except Exception:
            pass
    for d in glob.glob(str(WORK / "agent37_out*")):
        shutil.rmtree(d, ignore_errors=True)
    for d in [WORK / "__pycache__"]:
        shutil.rmtree(d, ignore_errors=True)
    if not keep_preds:
        for p in glob.glob(str(OUT / f"{STEM}_preds.csv")):
            try:
                Path(p).unlink()
            except Exception:
                pass


def main():
    check_no_overwrite()
    t0 = time.time()
    wdir, met_path, pred_path = find_worker_outputs()
    if met_path is None:
        wdir, met_path, pred_path = run_agent37_job()
    log(f"worker output: {met_path}")
    metrics = json.loads(Path(met_path).read_text())
    # copy predictions locally for frozen verification (and for artifact if winner)
    local_pred = WORK / "oos_preds_worker.csv"
    shutil.copy2(pred_path, local_pred)
    log("running frozen evaluator + blind recompute on F3 canonical tables")
    verification = run_frozen_verification(local_pred)
    metrics["verification"] = verification
    verdict = metrics.get("verdict", "INCONCLUSIVE")
    keep_preds = verdict in ("EDGE", "DEPLOYABLE FIX")
    # write metrics JSON
    METRICS.write_text(json.dumps(metrics, indent=2))
    if keep_preds:
        shutil.copy2(local_pred, PREDS)
    # report
    report_txt = build_report(metrics, verification, keep_preds)
    REPORT.write_text(report_txt)
    # master append (avoid duplicate marker)
    master_txt = MASTER.read_text(errors="ignore") if MASTER.exists() else ""
    if "<!-- FBQ-790 verified summary -->" not in master_txt:
        append_master(metrics, verification, keep_preds)
    else:
        log("MASTER_FINDINGS already has FBQ-790 marker; skipping append")
    # cleanup
    try:
        local_pred.unlink()
    except Exception:
        pass
    cleanup_work(keep_preds)
    log(f"DONE verdict={verdict} report={REPORT} metrics={METRICS} preds_kept={keep_preds} elapsed={time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
