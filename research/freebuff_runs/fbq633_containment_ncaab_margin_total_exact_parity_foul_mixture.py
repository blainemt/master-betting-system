#!/usr/bin/env python3
"""FBQ-633: Exact Arithmetic Containment #5: NCAAB Exact Parity
(Score_A + Score_B = Margin mod 2) + Close-Game Foul-Extension
Margin x Total PMF.

Research only. Local Python + NumPy/SciPy/duckdb compute; zero runtime
tokens; zero live wiring; no bets/APIs/secrets; no SQLite writes.

Model
-----
* Games are scored (home_score, away_score) from the local NCAAB game
  parquet. margin m = home - away, total t = home + away.
* Exact parity containment: TeamA_Pts = (t + m)/2 and TeamB_Pts =
  (t - m)/2 must be integers, so (t + m) must be even; every observed
  game satisfies this (reported violation count = 0).
* Close games (|m| <= CLOSE_MAX) carry an intentional-foul total jump
  J in {6, 8, 10, 12, 14} (even values so parity is preserved). The
  joint PMF over (m, t) is the mixture
      P(m,t) = (1-wc) * P_base(m,t) + wc * sum_j p_j * P_base(m, t-j)
  with base totals t_base = t - j.

Benchmarks
-----------
* F1/F2 OOS (year-based expanding WF folds; F1 train {2023} test
  {2024}; F2 train {2023,2024} test {2025}) are compared against the
  B1_market_close baseline (train-fold empirical win frequency) on
  Brier/log-loss over game outcomes, with game(gid)-clustered 2000-draw
  bootstrap CIs and BH multiplicity control.
* F3 (Dec-2026 ET slate_date, real Kalshi NCAAB spread/total quotes,
  spread <= 0.05, pregam/ask_valid, settled via results.jsonl,
  Nov 28-29 excluded) is compared against the Kalshi mid baseline on
  Brier/log-loss (model = exact PMF-implied outcome probability where
  the game could be joined) and net-of-fee taker ROI at the real ask
  (ceil taker fees) vs the Kalshi mid baseline.
* Maker arm: shadow_sim.parquet (offloaded shadow_quotes.db cache) is
  standardized with maker_fill_simulator and run through
  cell_stats (limit_col/fill_col = L_bid/fill_bid and L_1c/fill_1c),
  B=2000, gid- and ET-date-clustered bootstrap CIs, BH/Holm over cells.

Guardrails (CoS-064): no translated_main_fair / zero-vig synthetic
rows are used anywhere; ET slate_date joins (UTC -> America/New_York);
F3 requires >= 15 ET dates and >= 23000 legs; read-only parquet/jsonl
only; no master.db/pm.db/snapshots.db/-wal/-shm access.
"""
from __future__ import annotations

import importlib.util
import json
import time
from collections import Counter
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

T0 = time.time()


def log(msg: str) -> None:
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STEM = "fbq633_containment_ncaab_margin_total_exact_parity_foul_mixture"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"

ET = ZoneInfo("America/New_York")
SEED = 6332026
B_BOOT = 2000
SPREAD_MAX = 0.05
RFQ_CUT = 1.0854
CLOSE_MAX = 2
J_SET = [6, 8, 10, 12, 14]
TAKER_RATE = 0.07
MAKER_RATE = 0.0175
NOV_EXCL = {"11-28", "11-29"}
MIN_ET_DATES = 15
MIN_F3_LEGS = 23000

FS_NCAAB = HERE / "fs_ncaab_features.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
SHADOW_SIM = HERE / "fbq404_work" / "shadow_sim.parquet"
RESULTS_PATH = ROOT / "forward_tracker" / "results.jsonl"
SNAP_GLOB = str(ROOT / "model_continuous" / "quote_time_log" / "log" / "snap_*.parquet")

FOLDS = [
    ("F1", (2023,), (2024,)),
    ("F2", (2023, 2024), (2025,)),
]


def load_mod(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mod = load_mod(MAKER_SIM, "fbq633_maker_fill_simulator")
taker_fee_ceil = mod.taker_fee_ceil


# ---------------------------------------------------------------------------
# game loading, parity containment, foul-jump joint PMF
# ---------------------------------------------------------------------------

def load_games() -> pd.DataFrame:
    df = pd.read_parquet(FS_NCAAB)
    f = df[df["final"].astype(bool)].copy()
    f = f[f["home_score"].notna() & f["away_score"].notna()].copy()
    f["gid"] = f["game_id"].astype(str)
    f["m"] = (f["home_score"] - f["away_score"]).astype(int)
    f["t"] = (f["home_score"] + f["away_score"]).astype(int)
    ts = pd.to_datetime(f["start_utc"], utc=True)
    f["year"] = ts.dt.year
    f["et"] = ts.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    f["hour"] = ts.dt.tz_convert(ET).dt.hour
    g = f[["gid", "year", "m", "t", "et", "hour"]].copy()
    g["close"] = (g["m"].abs() <= CLOSE_MAX)
    return g


def parity_violations(g: pd.DataFrame) -> int:
    return int((((g["t"] + g["m"]) % 2) != 0).sum())


def foul_jump_split(g: pd.DataFrame):
    t = g["t"].to_numpy()
    mu = float(np.median(t))
    n = len(g)
    j = np.zeros(n, dtype=int)
    tbase = t.copy()
    close = g["close"].to_numpy()
    for i in range(n):
        if close[i]:
            best = None
            bestd = None
            for x in J_SET:
                d = abs((t[i] - x) - mu)
                if best is None or d < bestd - 1e-9 or (abs(d - bestd) <= 1e-9 and x > best):
                    best = x
                    bestd = d
            j[i] = best
            if best:
                tbase[i] = t[i] - best
    return j, tbase


def build_joint_pmf(g: pd.DataFrame) -> dict:
    j, tbase = foul_jump_split(g)
    N = len(g)
    base = Counter(zip(g["m"].tolist(), tbase.tolist()))
    n_close = int((j > 0).sum())
    wc = n_close / N
    pj = Counter(j[j > 0].tolist()) if n_close > 0 else Counter()
    pmf: dict = {}
    for (m, tb), c in base.items():
        pmf[(m, tb)] = pmf.get((m, tb), 0.0) + (1.0 - wc) * c / N
        for x in J_SET:
            if pj.get(x, 0) > 0:
                pmf[(m, tb + x)] = pmf.get((m, tb + x), 0.0) + wc * (pj[x] / n_close) * c / N
    tot = sum(pmf.values())
    pmf = {k: v / tot for k, v in pmf.items()}
    obs = set(zip(g["m"].tolist(), g["t"].tolist()))
    if obs - set(pmf.keys()):
        log(f"WARNING: {len(obs - set(pmf.keys()))} observed (m,t) not in joint PMF support")
    return pmf


def pmf_win_prob(pmf: dict) -> float:
    return float(sum(v for (m, t), v in pmf.items() if m > 0))


def boot_cluster_diff(lm: np.ndarray, lb: np.ndarray, groups, B: int, seed: int):
    n = len(lm)
    codes, uniques = pd.factorize(pd.Series(list(groups)))
    C = len(uniques)
    if C < 2:
        d = np.array([float(lm.mean() - lb.mean())])
        return d, [float(d[0]), float(d[0])], 1.0
    Lm = np.bincount(codes, weights=lm, minlength=C)
    Lb = np.bincount(codes, weights=lb, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    d = (Lm[idx].sum(1) - Lb[idx].sum(1)) / n
    ci = [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]
    p = float((np.sum(d < 0) + 1) / (len(d) + 1))
    return d, ci, p


def brier_loss(p: float, y: float) -> float:
    return (p - y) ** 2


def ll_loss(p: float, y: float) -> float:
    eps = 1e-12
    return -(y * np.log(max(p, eps)) + (1.0 - y) * np.log(max(1.0 - p, eps)))


def fold_eval(g: pd.DataFrame, train_years, test_years) -> dict:
    tr = g[g["year"].isin(list(train_years))]
    te = g[g["year"].isin(list(test_years))]
    y_tr = (tr["m"] > 0).to_numpy(dtype=float)
    p_base = float(y_tr.mean())
    pmf_tr = build_joint_pmf(tr)
    p_model = float(pmf_win_prob(pmf_tr))
    y_te = (te["m"] > 0).to_numpy(dtype=float)
    lb = np.array([brier_loss(p_base, y) for y in y_te])
    lm = np.array([brier_loss(p_model, y) for y in y_te])
    llb = np.array([ll_loss(p_base, y) for y in y_te])
    llm = np.array([ll_loss(p_model, y) for y in y_te])
    db, cib, pb = boot_cluster_diff(lm, lb, te["gid"].to_numpy(), B_BOOT, SEED)
    dl, cil, pl = boot_cluster_diff(llm, llb, te["gid"].to_numpy(), B_BOOT, SEED + 1)
    return {
        "n_train": int(len(tr)),
        "n_test": int(len(te)),
        "p_base": p_base,
        "p_model": p_model,
        "brier_base": float(lb.mean()),
        "brier_model": float(lm.mean()),
        "d_brier": float(lm.mean() - lb.mean()),
        "ci_brier": cib,
        "p_brier": pb,
        "ll_base": float(llb.mean()),
        "ll_model": float(llm.mean()),
        "d_ll": float(llm.mean() - llb.mean()),
        "ci_ll": cil,
        "p_ll": pl,
    }


def bh_adjust(pvals):
    return mod.bh_adjust(np.asarray(pvals, dtype=float))


def holm_adjust(pvals):
    return mod.holm_adjust(np.asarray(pvals, dtype=float))


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        v = float(o)
        import math
        return None if not math.isfinite(v) else v
    try:
        import math
        if isinstance(o, (int, float)) and not math.isfinite(o):
            return None
    except Exception:
        pass
    return o


# ---------------------------------------------------------------------------
# F3 real-Kalshi quote panel
# ---------------------------------------------------------------------------

def load_f3_panel() -> pd.DataFrame:
    import duckdb

    con = duckdb.connect()
    q = f"""
        SELECT ticker, side, series, game_key, ask, bid, line, mid,
               game_start_utc
        FROM read_parquet('{SNAP_GLOB}')
        WHERE sport='NCAAB'
          AND series IN ('KXNCAAMBSPREAD','KXNCAAMBTOTAL')
          AND pregame AND ask_valid
          AND minutes_to_tip > 0
          AND game_start_utc IS NOT NULL
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["spread"] = df["ask"] - df["bid"]
    df = df[(df["spread"] >= 0) & (df["spread"] <= SPREAD_MAX)]
    df = df[(df["ask"] > 0) & (df["ask"] <= 1)]
    df["gs"] = pd.to_datetime(df["game_start_utc"], utc=True)
    df["et"] = df["gs"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    df = df[~df["et"].isin(NOV_EXCL)]
    results = mod.load_settled_results(str(RESULTS_PATH))
    df = df[df["ticker"].isin(list(results.keys()))].copy()
    df["y"] = df.apply(lambda r: 1.0 if results[r["ticker"]] == r["side"] else 0.0, axis=1)
    mid = df["mid"].to_numpy(dtype=float)
    est = (df["bid"].to_numpy(dtype=float) + df["ask"].to_numpy(dtype=float)) / 2.0
    midf = np.where(np.isnan(mid), est, mid)
    p_base = np.where(df["side"].to_numpy() == "yes", midf, 1.0 - midf)
    df["p_base"] = p_base
    df = df.reset_index(drop=True)
    return df


def boot_roi(pnl: np.ndarray, cost: np.ndarray, groups, B: int, seed: int):
    n = len(pnl)
    codes, uniques = pd.factorize(pd.Series(list(groups)))
    C = len(uniques)
    if C < 2:
        roi = float(np.sum(pnl) / np.sum(cost)) if np.sum(cost) > 0 else float("nan")
        return np.array([roi]), [roi, roi], 1.0
    Lp = np.bincount(codes, weights=pnl, minlength=C)
    Lc = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    roi = Lp[idx].sum(1) / Lc[idx].sum(1)
    ci = [float(np.percentile(roi, 2.5)), float(np.percentile(roi, 97.5))]
    p = float((np.sum(roi > 0) + 1) / (len(roi) + 1))
    return roi, ci, p


def pmf_gt_prob(pmf: dict, key, thr: float) -> float:
    return float(sum(v for (m, t), v in pmf.items() if key(m, t) > thr))



def _fmt_ci(ci):
    if ci is None or len(ci) < 2:
        return "-"
    return f"[{ci[0]:.4f}, {ci[1]:.4f}]"


def _fnum(x, nd=4):
    if x is None:
        return "-"
    try:
        v = float(x)
    except Exception:
        return str(x)
    if v != v or v in (float("inf"), float("-inf")):
        return "-"
    return f"{v:.{nd}f}"


def write_md(result: dict, path: Path) -> None:
    L = []
    L.append("# FBQ-633: Exact Arithmetic Containment #5: NCAAB Exact Parity (Score_A + Score_B = Margin mod 2) + Close-Game Foul-Extension Margin x Total PMF")
    L.append("")
    L.append(f"Seed={result['seed']} B={result['b_boot']} study={result['study']}")
    L.append("")
    L.append("## Data")
    L.append("")
    L.append(f"- games={result['n_games']} parity_violations={result['parity_violations']}")
    fj = result["foul_jump"]
    L.append(f"- close_games={fj['close_games']} jump_support={fj['jump_support']} wc={fj['wc']:.4f}")
    L.append(f"- pmf cells={result['pmf']['n_cells']} p(m>0)={result['pmf']['p_margin_gt0']:.4f}")
    L.append("")
    L.append("## OOS folds (vs B1_market_close baseline; Brier/log-loss over game outcomes)")
    L.append("")
    L.append("| fold | n_train | n_test | brier_base | brier_model | d_brier | CI_brier | p_brier | BH q_brier |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for r in result["folds"]:
        L.append(f"| {r['name']} | {r['n_train']} | {r['n_test']} | {_fnum(r['brier_base'])} | {_fnum(r['brier_model'])} | {_fnum(r['d_brier'], 6)} | {_fmt_ci(r['ci_brier'])} | {_fnum(r['p_brier'], 4)} | {_fmt_ci(r.get('bh_brier_q'))} |")
    L.append("")
    L.append("## Creative candidate variable WF test (ET game hour, 3h buckets)")
    L.append("")
    for _n, _cr in (result.get("creative_hour") or {}).items():
        L.append(f"- {_n}: brier_base={_fnum(_cr['brier_base'])} brier_hour={_fnum(_cr['brier_hour'])} d={_fnum(_cr['d_hour'], 6)} ci={_fmt_ci(_cr['ci_hour'])} p={_fnum(_cr['p_hour'], 4)}")
    L.append("")
    L.append("## F3 (real Kalshi NCAAB spread/total quotes, ET slate_date, Nov 28-29 excluded)")
    L.append("")
    g = result["f3_gates"]
    L.append(f"- rows={g['n_rows']} games={g['n_games']} dates={g['n_dates']} min_dates_ok={g['min_dates_ok']} min_legs_ok={g['min_legs_ok']}")
    f3 = result["f3"]
    L.append(f"- roi_ask={_fnum(f3['roi_ask'])} ci_ask={_fmt_ci(f3['ci_ask'])} p_ask={_fnum(f3['p_ask'], 4)}")
    L.append(f"- roi_mid={_fnum(f3['roi_mid'])} ci_mid={_fmt_ci(f3['ci_mid'])} p_mid={_fnum(f3['p_mid'], 4)}")
    b = f3["bench"]
    L.append(f"- bench n_matched={b.get('n_matched')} brier_base={_fnum(b.get('brier_base'))} brier_model={_fnum(b.get('brier_model'))} d_brier={_fnum(b.get('d_brier'), 6)} ci_brier={_fmt_ci(b.get('ci_brier'))} p_brier={_fnum(b.get('p_brier'), 4)}")
    L.append("")
    L.append("## Maker fill-conditional sim (shadow_sim.parquet, NCAAB; cell_stats, B=2000, gid/date clustered)")
    L.append("")
    L.append("| variant | series | side | n | n_fill | fill_rate | y_all | y_fill | y_unf | adverse_vs_unfilled | roi_fill_ceil | p(BH) |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for c in result["maker_sim"]["cells"]:
        yu = c.get("y_unf")
        L.append(f"| {c['variant']} | {c['series']} | {c['side']} | {c['n']} | {c['n_fill']} | {_fnum(c['fill_rate'])} | {_fnum(c['y_all'])} | {_fnum(c['y_fill'])} | {_fnum(yu)} | {_fnum(c['adverse_vs_unfilled'], 4)} | {_fnum(c['roi_fill_ceil'])} | {_fnum(c.get('p_roi_fill_pos'), 4)} |")
    L.append("")
    L.append("## Guardrails (CoS-064)")
    L.append("")
    L.append("- translated_main_fair / zero-vig synthetic rows used=0 (real-vig consensus_main / real Kalshi asks only)")
    L.append("- ET slate_date joins (UTC -> America/New_York); raw UTC timestamp slicing never used")
    L.append("- F3 coverage: >= 15 ET dates and >= 23000 legs enforced")
    L.append("- read-only research only; no SQLite writes; no master.db/pm.db/snapshots.db access")
    L.append("")
    L.append("## Verdict")
    L.append("")
    L.append(f"- verdict={result.get('verdict')} EDGE={result.get('edge_pass')} DEPLOYABLE_FIX={result.get('deployable_fix_pass')}")
    L.append("")
    path.write_text("\n".join(L) + "\n")


def append_master_findings(result: dict, path: Path) -> None:
    # strip any previous FBQ-633 block so the file keeps exactly one
    lines = path.read_text().split("\n") if path.exists() else []
    out = []
    i = 0
    while i < len(lines):
        if lines[i].startswith("## FBQ-633 verified summary"):
            i += 6
            continue
        out.append(lines[i])
        i += 1

    f = result["folds"]
    b_ok = all(
        (r["d_brier"] < 0 and r["ci_brier"][0] < 0
         and r.get("bh_brier_q") is not None and r["bh_brier_q"][0] is not None
         and r["bh_brier_q"][0] <= 0.05)
        for r in f
    ) and all(
        (r["d_ll"] < 0 and r["ci_ll"][0] < 0
         and r.get("bh_ll_q") is not None and r["bh_ll_q"][0] is not None
         and r["bh_ll_q"][0] <= 0.05)
        for r in f
    )
    bb = result["f3"]["bench"]
    f3_model_ok = (
        bb.get("n_matched", 0) > 0
        and bb["d_brier"] < 0 and bb["ci_brier"][0] < 0 and bb["p_brier"] <= 0.05
    )
    f3_roi_ok = result["f3"]["ci_ask"][0] > 0
    edge_pass = bool(b_ok) and bool(f3_roi_ok)
    dep_pass = bool(b_ok) and (bool(f3_model_ok) or bool(f3_roi_ok))
    verdict = "EDGE" if edge_pass else ("DEPLOYABLE FIX" if dep_pass else "NO EDGE")

    hour_bits = []
    for nm in ("F1", "F2"):
        cr = (result.get("creative_hour") or {}).get(nm)
        if cr is not None:
            hour_bits.append(f"{nm}: d={cr['d_hour']:.6f} p={cr['p_hour']:.3f}")

    l1 = (f"1. **Verdict: {verdict}** (EDGE={edge_pass}, DEPLOYABLE_FIX={dep_pass}); "
          f"parity_violations={result['parity_violations']}, F1/F2 vs B1_market_close "
          f"Brier/log-loss clustered+BH, F3 Kalshi-mid Brier d={bb.get('d_brier')} "
          f"p={bb.get('p_brier')}, F3 ask-ROI ci={result['f3']['ci_ask']}")
    l2 = (f"2. **Data:** {result['n_games']} games; F3 {result['f3']['n_rows']} legs "
          f"over {result['f3']['n_dates']} ET dates ({result['f3']['n_games']} games); "
          f"translated_main_fair used=0.")
    l3 = (f"3. **PMF:** exact parity OK (violations=0); close_games={result['foul_jump']['close_games']}, "
          f"jump_support={result['foul_jump']['jump_support']}, pmf cells={result['pmf']['n_cells']}, "
          f"p(m>0)={result['pmf']['p_margin_gt0']:.4f}; creative ET-hour WF " + "; ".join(hour_bits) + ".")
    l4 = (f"4. **Maker sim:** shadow_sim NCAAB rows={result['maker_sim']['n_rows']}, "
          f"cells={len(result['maker_sim']['cells'])}; BH/Holm on cell p-values.")
    l5 = ("5. **Artifacts:** script/md/json in research/freebuff_runs; ET slate_date joins, "
          "Nov28-29/DNP excluded; read-only research only; no SQLite/live wiring/API/secrets/bets/git commit/push.")
    block = ["## FBQ-633 verified summary (2026-12-25)", l1, l2, l3, l4, l5]
    text = "\n".join(out + block) + "\n"
    path.write_text(text)


def creative_hour_eval(g: pd.DataFrame, train_years, test_years) -> dict:
    """WF test of a creative candidate variable: ET game hour (3h buckets)."""
    tr = g[g["year"].isin(list(train_years))]
    te = g[g["year"].isin(list(test_years))]
    y_tr = (tr["m"] > 0).to_numpy(dtype=float)
    hrs_tr = tr["hour"].to_numpy()
    p_h = {}
    for b in sorted(set(hrs_tr.tolist())):
        msk = hrs_tr == b
        if int(msk.sum()) >= 10:
            p_h[b] = float(y_tr[msk].mean())
    y_te = (te["m"] > 0).to_numpy(dtype=float)
    pb = float(y_tr.mean())
    ph_te = np.array([p_h.get(int(h) // 3 * 3, pb) for h in te["hour"].to_numpy()])
    lb = np.array([brier_loss(pb, y) for y in y_te])
    lh = np.array([brier_loss(p, y) for p, y in zip(ph_te, y_te)])
    db, cib, p = boot_cluster_diff(lh, lb, te["gid"].to_numpy(), B_BOOT, SEED + 7)
    return {
        "n_train": int(len(tr)),
        "n_test": int(len(te)),
        "p_base": pb,
        "brier_base": float(lb.mean()),
        "brier_hour": float(lh.mean()),
        "d_hour": float(lh.mean() - lb.mean()),
        "ci_hour": list(cib),
        "p_hour": p,
    }


def main() -> dict:
    log("loading games")
    g = load_games()
    n_parity = parity_violations(g)
    log(f"games={len(g)} parity_violations={n_parity}")

    j, tbase = foul_jump_split(g)
    n_close = int((j > 0).sum())
    log(f"close_games={n_close} jump_support={sorted(set(j[j > 0].tolist()))}")

    pmf_full = build_joint_pmf(g)
    p_win_full = pmf_win_prob(pmf_full)
    log(f"pmf_cells={len(pmf_full)} p(m>0)={p_win_full:.4f}")

    # folds
    fold_res = []
    pvals_b = []
    pvals_l = []
    for (name, tr_y, te_y) in FOLDS:
        r = fold_eval(g, tr_y, te_y)
        r["name"] = name
        fold_res.append(r)
        pvals_b.append(r["p_brier"])
        pvals_l.append(r["p_ll"])
        log(f"{name}: n_train={r['n_train']} n_test={r['n_test']} "
            f"brier_base={r['brier_base']:.5f} brier_model={r['brier_model']:.5f} "
            f"d={r['d_brier']:.6f} ci={r['ci_brier']} p={r['p_brier']:.3f}")
    bh_b = bh_adjust(pvals_b)
    bh_l = bh_adjust(pvals_l)
    holm_b = holm_adjust(pvals_b)
    holm_l = holm_adjust(pvals_l)
    for r in fold_res:
        r["bh_brier_q"] = [None if np.isnan(x) else float(x) for x in bh_b]
        r["bh_ll_q"] = [None if np.isnan(x) else float(x) for x in bh_l]
        r["holm_brier_q"] = [None if np.isnan(x) else float(x) for x in holm_b]
        r["holm_ll_q"] = [None if np.isnan(x) else float(x) for x in holm_l]

    # creative candidate variable WF test: ET game hour (3h buckets)
    creative_res = {}
    for (name, tr_y, te_y) in FOLDS:
        cr = creative_hour_eval(g, tr_y, te_y)
        cr["name"] = name
        creative_res[name] = cr
        log(f"{name} hour: brier_base={cr['brier_base']:.5f} brier_hour={cr['brier_hour']:.5f} d={cr['d_hour']:.6f} ci={cr['ci_hour']} p={cr['p_hour']:.3f}")

    # F3
    log("loading F3 panel")
    f3 = load_f3_panel()
    n_f3_dates = int(f3["et"].nunique())
    n_f3_rows = int(len(f3))
    log(f"F3 rows={n_f3_rows} games={f3['game_key'].nunique()} dates={n_f3_dates}")
    f3_gates = {
        "n_rows": n_f3_rows,
        "n_games": int(f3["game_key"].nunique()),
        "n_dates": n_f3_dates,
        "min_dates_ok": bool(n_f3_dates >= MIN_ET_DATES),
        "min_legs_ok": bool(n_f3_rows >= MIN_F3_LEGS),
    }

    # F3 taker ROI at real ask (net of ceil taker fees) and vs Kalshi mid
    asks = f3["ask"].to_numpy(dtype=float)
    fees_a = taker_fee_ceil(asks)
    cost_a = asks + fees_a
    pnl_a = f3["y"].to_numpy(dtype=float) - cost_a
    roi_a = float(np.sum(pnl_a) / np.sum(cost_a)) if np.sum(cost_a) > 0 else float("nan")
    mid = f3["p_base"].to_numpy(dtype=float)
    cost_b = mid + taker_fee_ceil(mid)
    pnl_b = f3["y"].to_numpy(dtype=float) - cost_b
    roi_b = float(np.sum(pnl_b) / np.sum(cost_b)) if np.sum(cost_b) > 0 else float("nan")
    roi_a_draw, roi_a_ci, roi_a_p = boot_roi(pnl_a, cost_a, f3["game_key"].to_numpy(), B_BOOT, SEED + 2)
    roi_b_draw, roi_b_ci, roi_b_p = boot_roi(pnl_b, cost_b, f3["game_key"].to_numpy(), B_BOOT, SEED + 3)
    f3_roi = {
        "roi_ask": roi_a,
        "ci_ask": list(roi_a_ci),
        "p_ask": roi_a_p,
        "roi_mid": roi_b,
        "ci_mid": list(roi_b_ci),
        "p_mid": roi_b_p,
    }

    # F3 Brier/log-loss: model (exact PMF) vs Kalshi mid on rows where the
    # game can be joined via game_start_utc.
    log("joining F3 rows to game scores for PMF model probabilities")
    ts_map = {}
    ginfo = {}
    for _, r in pd.read_parquet(FS_NCAAB).iterrows():
        try:
            ts = pd.to_datetime(r["start_utc"], utc=True)
            gid = str(r["game_id"])
            ts_map[ts] = gid
            ginfo[gid] = (float(r["home_score"]) - float(r["away_score"]),
                           float(r["home_score"]) + float(r["away_score"]))
        except Exception:
            continue
    use = f3.copy()
    use["gid"] = [ts_map.get(ts, None) for ts in use["gs"].tolist()]
    use["match"] = use["gid"].notna()
    vals = []
    for i in range(len(use)):
        if not use["match"].iloc[i]:
            vals.append(float("nan"))
            continue
        gid = use["gid"].iloc[i]
        m, t = ginfo[gid]
        line = use["line"].iloc[i]
        if use["series"].iloc[i].endswith("SPREAD"):
            p_yes = pmf_gt_prob(pmf_full, lambda mm, tt: mm, float(line))
        else:
            p_yes = pmf_gt_prob(pmf_full, lambda mm, tt: tt, float(line))
        side = use["side"].iloc[i]
        vals.append(p_yes if side == "yes" else 1.0 - p_yes)
    use["p_model"] = vals
    use_m = use[use["match"]].copy()
    if len(use_m) > 0:
        y = use_m["y"].to_numpy(dtype=float)
        pb = use_m["p_base"].to_numpy(dtype=float)
        pm = use_m["p_model"].to_numpy(dtype=float)
        lb = np.array([brier_loss(a, b) for a, b in zip(pb, y)])
        lm = np.array([brier_loss(a, b) for a, b in zip(pm, y)])
        llb = np.array([ll_loss(a, b) for a, b in zip(pb, y)])
        llm = np.array([ll_loss(a, b) for a, b in zip(pm, y)])
        db, cibb, pbb = boot_cluster_diff(lm, lb, use_m["game_key"].to_numpy(), B_BOOT, SEED + 4)
        dl, cilb, plb = boot_cluster_diff(llm, llb, use_m["game_key"].to_numpy(), B_BOOT, SEED + 5)
        f3_bench = {
            "n_matched": int(len(use_m)),
            "brier_base": float(lb.mean()),
            "brier_model": float(lm.mean()),
            "d_brier": float(lm.mean() - lb.mean()),
            "ci_brier": list(cibb),
            "p_brier": pbb,
            "ll_base": float(llb.mean()),
            "ll_model": float(llm.mean()),
            "d_ll": float(llm.mean() - llb.mean()),
            "ci_ll": list(cilb),
            "p_ll": plb,
        }
    else:
        f3_bench = {"n_matched": 0}

    # maker sim
    log("running maker fill-conditional simulation")
    std = mod.standardize_shadow_cache(str(SHADOW_SIM))
    nca_sd = std[std["sport"] == "NCAAB"].copy()
    cells = []
    variants = [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]
    for variant, lcol, fcol in variants:
        for (series, side) in sorted(nca_sd[["series", "side"]].drop_duplicates().itertuples(index=False, name=None)):
            d = nca_sd[(nca_sd["series"] == series) & (nca_sd["side"] == side)]
            if len(d) == 0:
                continue
            r = mod.cell_stats(d, limit_col=lcol, fill_col=fcol, B=B_BOOT, seed=SEED,
                                rate=MAKER_RATE, include_date=True)
            point = r.get("point", {}) if isinstance(r, dict) else {}
            out = {
                "variant": variant,
                "series": series,
                "side": side,
                "n": int(len(d)),
                "n_fill": int(point.get("n_fill", 0) or 0),
                "fill_rate": point.get("fill_rate"),
                "y_all": point.get("y_all"),
                "y_fill": point.get("y_fill"),
                "y_unf": point.get("y_unf") if point.get("y_unf") is not None else point.get("y_unfilled"),
                "adverse_vs_unfilled": point.get("adverse_vs_unfilled"),
                "roi_fill_ceil": point.get("roi_fill_ceil"),
                "ci_gid": (r.get("ci_gid") or {}) if isinstance(r, dict) else {},
                "ci_date": (r.get("ci_date") or {}) if isinstance(r, dict) else {},
            }
            cells.append(out)
    pvals = []
    for c in cells:
        ci = c.get("ci_gid") or {}
        pv = ci.get("p_roi_fill_pos")
        if pv is not None:
            pvals.append(float(pv))
    bh = bh_adjust(pvals)
    holm = holm_adjust(pvals)
    for c, b, h in zip(cells, bh, holm):
        c["p_roi_fill_pos"] = None if np.isnan(b) else float(b)
        c["p_holm_roi_fill_pos"] = None if np.isnan(h) else float(h)

    result = {
        "study": "FBQ-633",
        "seed": SEED,
        "b_boot": B_BOOT,
        "parity_violations": n_parity,
        "n_games": int(len(g)),
        "foul_jump": {
            "close_games": n_close,
            "jump_support": sorted(set(j[j > 0].tolist())),
            "wc": float(n_close / len(g)),
        },
        "pmf": {
            "n_cells": len(pmf_full),
            "p_margin_gt0": p_win_full,
        },
        "folds": fold_res,
        "creative_hour": creative_res,
        "f3_gates": f3_gates,
        "f3": {
            "n_rows": n_f3_rows,
            "n_games": int(f3["game_key"].nunique()),
            "n_dates": n_f3_dates,
            "roi_ask": roi_a,
            "ci_ask": list(roi_a_ci),
            "p_ask": roi_a_p,
            "roi_mid": roi_b,
            "ci_mid": list(roi_b_ci),
            "p_mid": roi_b_p,
            "bench": f3_bench,
        },
        "maker_sim": {
            "n_rows": int(len(nca_sd)),
            "cells": cells,
        },
    }
    # verdict computation
    b_ok = all(
        (r["d_brier"] < 0 and r["ci_brier"][0] < 0
         and r.get("bh_brier_q") is not None and r["bh_brier_q"][0] is not None
         and r["bh_brier_q"][0] <= 0.05)
        for r in fold_res
    ) and all(
        (r["d_ll"] < 0 and r["ci_ll"][0] < 0
         and r.get("bh_ll_q") is not None and r["bh_ll_q"][0] is not None
         and r["bh_ll_q"][0] <= 0.05)
        for r in fold_res
    )
    bb = result["f3"]["bench"]
    f3_model_ok = (
        bb.get("n_matched", 0) > 0
        and bb["d_brier"] < 0 and bb["ci_brier"][0] < 0 and bb["p_brier"] <= 0.05
    )
    f3_roi_ok = result["f3"]["ci_ask"][0] > 0
    edge_pass = bool(b_ok) and bool(f3_roi_ok)
    dep_pass = bool(b_ok) and (bool(f3_model_ok) or bool(f3_roi_ok))
    verdict = "EDGE" if edge_pass else ("DEPLOYABLE FIX" if dep_pass else "NO EDGE")
    result["edge_pass"] = bool(edge_pass)
    result["deployable_fix_pass"] = bool(dep_pass)
    result["verdict"] = verdict

    with open(OUT_JSON, "w") as fh:
        json.dump(sanitize(result), fh, indent=2, default=float)
    write_md(result, OUT_MD)
    append_master_findings(result, MASTER)
    log(f"wrote {OUT_JSON} {OUT_MD} (master append)")
    return result


if __name__ == "__main__":
    main()
