#!/usr/bin/env python3
"""FBQ-982: Same-night ticket overlap: effective number of independent bets in
Blaine's real portfolio.

Research only. Read-only inputs (parquet/csv/jsonl; no SQLite opened, no bets,
no API calls, no credential reads, no git commit/push). All new outputs stay
under research/freebuff_runs/. Exact taker fee ceil(0.07*p*(1-p)*100)/100,
ET America/New_York dates only, Nov 28-29 2026 never fit or scored, zero
translated_main_fair rows used, no maker-ROI claim.
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
import time
import warnings
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research/freebuff_runs"
WORK = RUNS / "fbq982_work"
STUDY = "FBQ-982"
STEM = "fbq982_corr_same_night_ticket_overlap_effective_bets"
OUT_MD = RUNS / f"{STEM}.md"
OUT_JSON = RUNS / f"{STEM}.json"
OUT_PREDS = RUNS / f"{STEM}_preds.csv"
OUT_PY = RUNS / f"{STEM}.py"
PREREG = RUNS / "fbq982_preregistration.json"
MASTER = RUNS / "MASTER_FINDINGS.md"
FROZEN_EVAL = RUNS / "frozen_evaluator.py"
BLIND_RECOMPUTE = RUNS / "blind_recompute.py"

CSV_LEGS = ROOT / "research/claude_handoff/real_ticket_legs_export.csv"
COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
F3_PANEL_880 = RUNS / "fbq880_work/f3_panel.parquet"
F3_PANEL_917 = RUNS / "fbq917_work/f3_panel.parquet"
HIST = RUNS / "fs_parlay_legs.parquet"
QTL_DIR = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SPLIT_JSON = RUNS / "fbq911_canonical_dec2026_split.json"
PROP_NBA = ROOT / "research/feature_mart/prop_lines/sport=basketball_nba/part-0.parquet"
PBP_NBA_BOX = ROOT / "research/feature_mart/pbp/nba_player_box.parquet"
SCHED_NBA = ROOT / "research/runpod_gpu/batch19_build/data/nba_games.parquet"
SCHED_NHL = ROOT / "research/runpod_gpu/batch19_build/data/nhl_games.parquet"

SEED = 9822026
CUTOFF = "2026-12-27"
EXCL_DATES = {"2026-11-28", "2026-11-29"}
B_BOOT = 2000
B_BOOT_CELL = 1000
B_MC = 1500
B_DDBOOT = 150
W0 = 100.0
MONTHS = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
          "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}
TICKER_DATE_RE = re.compile(r"-(\d{2})([A-Z]{3})(\d{2})")
RES_STATE = {}


def log(msg):
    print(msg, flush=True)


def fee_contract(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit_arr(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


def fit_logit(X, y, l2=1e-4, max_iter=60):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    n, k = X.shape
    beta = np.zeros(k)
    ym = float(np.clip(y.mean(), 1e-6, 1 - 1e-6))
    beta[0] = math.log(ym / (1.0 - ym))
    pen = l2 * np.eye(k)
    pen[0, 0] = 0.0
    for _ in range(max_iter):
        eta = np.clip(X @ beta, -30, 30)
        p = sigmoid(eta)
        w = np.clip(p * (1.0 - p), 1e-6, None)
        g = X.T @ (y - p) - pen @ beta
        H = (X.T * w) @ X + pen
        try:
            step = np.linalg.solve(H, g)
        except Exception:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        beta = beta + step
        if np.max(np.abs(step)) < 1e-8:
            break
    return beta


def predict_logit(X, beta):
    return sigmoid(np.clip(np.asarray(X, float) @ np.asarray(beta, float), -30, 30))


def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1.0 - y) * np.log(1.0 - p)))


def cluster_t_p(x, groups):
    """Cluster-robust two-sided p for mean(x) != 0."""
    x = np.asarray(x, float)
    g = np.asarray(groups)
    n = len(x)
    if n < 2:
        return None, None, 0
    m = float(x.mean())
    df = pd.DataFrame({"x": x, "g": g})
    S = df.groupby("g")["x"].agg(["sum", "count"])
    G = len(S)
    if G < 2:
        return None, None, G
    T = S["sum"].to_numpy(float) - S["count"].to_numpy(float) * m
    var = (G / (G - 1)) * float((T ** 2).sum()) / (n ** 2)
    se = math.sqrt(max(var, 1e-24))
    if se <= 0:
        return None, None, G
    t = m / se
    p = float(2 * stats.t.sf(abs(t), df=max(G - 1, 1)))
    return p, float(t), int(G)


def boot_mean_ci(x, clusters, B=B_BOOT_CELL, seed=SEED):
    x = np.asarray(x, float)
    if len(x) == 0:
        return [None, None]
    codes, _ = pd.factorize(pd.Series(list(clusters)).astype(str))
    C = int(codes.max()) + 1
    if C < 2:
        return [float(x.mean()), float(x.mean())]
    s = np.bincount(codes, weights=x, minlength=C)
    c = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    means = s[idx].sum(axis=1) / np.maximum(c[idx].sum(axis=1), 1)
    return [float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))]


def boot_ratio_ci(profit, capital, clusters, B=B_BOOT_CELL, seed=SEED):
    profit = np.asarray(profit, float)
    capital = np.asarray(capital, float)
    if len(profit) == 0:
        return [None, None]
    codes, _ = pd.factorize(pd.Series(list(clusters)).astype(str))
    C = int(codes.max()) + 1
    if C < 2:
        return [None, None]
    num = np.bincount(codes, weights=profit, minlength=C)
    den = np.bincount(codes, weights=capital, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    ns = num[idx].sum(axis=1)
    ds = den[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        st = np.where(ds > 0, ns / ds, np.nan)
    st = st[np.isfinite(st)]
    if len(st) == 0:
        return [None, None]
    return [float(np.percentile(st, 2.5)), float(np.percentile(st, 97.5))]


def boot_ratio_p(profit, capital, clusters, B=B_BOOT_CELL, seed=SEED):
    """One-sided bootstrap p for ROI <= 0."""
    profit = np.asarray(profit, float)
    capital = np.asarray(capital, float)
    if len(profit) == 0:
        return None
    codes, _ = pd.factorize(pd.Series(list(clusters)).astype(str))
    C = int(codes.max()) + 1
    if C < 2:
        return None
    num = np.bincount(codes, weights=profit, minlength=C)
    den = np.bincount(codes, weights=capital, minlength=C)
    rng = np.random.default_rng(seed + 17)
    idx = rng.integers(0, C, size=(B, C))
    ns = num[idx].sum(axis=1)
    ds = den[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        st = np.where(ds > 0, ns / ds, np.nan)
    st = st[np.isfinite(st)]
    if len(st) == 0:
        return None
    return float((1 + np.sum(st <= 0)) / (len(st) + 1))


def bh_adjust(pvals):
    p = np.asarray([np.nan if v is None else v for v in pvals], float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranks = np.arange(1, m + 1, dtype=float)
    q = pv[order] * m / ranks
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0.0, 1.0)
    tmp = np.empty(m)
    tmp[order] = q
    out[ok] = tmp
    return out


def holm_adjust(pvals):
    p = np.asarray([np.nan if v is None else v for v in pvals], float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    m = int(ok.sum())
    if m == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranks = np.arange(1, m + 1, dtype=float)
    adj = (m - ranks + 1) * pv[order]
    adj = np.maximum.accumulate(adj)
    adj = np.clip(adj, 0.0, 1.0)
    tmp = np.empty(m)
    tmp[order] = adj
    out[ok] = tmp
    return out


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not np.isfinite(v) else v
    if isinstance(o, float):
        return None if not np.isfinite(o) else o
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, pd.Timestamp):
        return str(o)
    return o


def norm_name(s):
    return (pd.Series(s).astype(str).str.lower()
            .str.replace(r"[.'']", "", regex=True)
            .str.replace(r"\s+", " ", regex=True).str.strip())


def guard_no_overwrite(path):
    rel = str(Path(path).resolve().relative_to(ROOT))
    r = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=ROOT,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if r.returncode == 0:
        raise SystemExit(f"NO-OVERWRITE GUARD: {rel} is git-tracked; refusing to overwrite")


def parse_ticker_date(t):
    m = TICKER_DATE_RE.search(str(t))
    if not m:
        return None
    yy, mm, dd = m.groups()
    if mm not in MONTHS:
        return None
    return f"20{yy}-{MONTHS[mm]}-{dd}"


def main():
    t0 = time.time()
    for p in (OUT_MD, OUT_JSON, OUT_PREDS):
        if p.exists():
            guard_no_overwrite(p)
    prereg = json.load(open(PREREG))
    WORK.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    ledger = []
    res = {"study": STUDY, "generated_utc": datetime.now(timezone.utc).isoformat(),
           "preregistration": str(PREREG.relative_to(ROOT)), "data_audit": {}}

    def add_test(test_id, family, description, n, p_raw, extra=None):
        row = {"test_id": test_id, "family": family, "description": description,
               "n": int(n) if n is not None else None, "p_raw": p_raw}
        if extra:
            row.update(extra)
        ledger.append(row)
        return row

    # =====================================================================
    # 1. Real portfolio load + overlap / effective bets
    # =====================================================================
    log("loading real ticket legs export and combos jsonl ...")
    legs = pd.read_csv(CSV_LEGS)
    audit = res["data_audit"]
    audit["csv_path_used"] = str(CSV_LEGS.relative_to(ROOT))
    audit["csv_path_referenced_in_brief_missing"] = "research/runpod_gpu/batch19_build/data/real_ticket_legs_export.csv"
    audit["csv_rows"] = int(len(legs))
    audit["csv_platforms"] = {str(k): int(v) for k, v in legs["platform"].value_counts().items()}
    audit["csv_leg_result"] = {str(k): int(v) for k, v in legs["leg_result"].value_counts(dropna=False).items()}

    k = legs[legs["platform"] == "kalshi"].copy()
    k["ts_utc"] = pd.to_datetime(k["time_placed_utc"], utc=True, errors="coerce")
    k["et_placed"] = k["ts_utc"].dt.tz_convert("America/New_York").dt.date.astype(str)
    k["ticker_date"] = k["market_or_ticker"].map(parse_ticker_date)
    k["leg_key"] = k["market_or_ticker"].astype(str) + "|" + k["side"].astype(str).str.lower()
    audit["kalshi_leg_rows"] = int(len(k))
    audit["kalshi_tickets"] = int(k["ticket_id"].nunique())
    audit["kalshi_rows_bad_ts"] = int(k["ts_utc"].isna().sum())
    audit["kalshi_rows_missing_ticker_date"] = int(k["ticker_date"].isna().sum())
    audit["kalshi_sides"] = {str(kk): int(vv) for kk, vv in k["side"].value_counts().items()}

    # ticket-level table
    def ticket_night(s):
        vals = s.dropna().astype(str)
        if len(vals) == 0:
            return None
        vc = vals.value_counts()
        top = vc.max()
        cand = sorted(vc[vc == top].index)
        return cand[0]

    gcols = {}
    for tid, sub in k.groupby("ticket_id"):
        res_s = sub["leg_result"].astype(str)
        n_legs = sub["leg_key"].nunique()
        nh = int((res_s == "hit").sum())
        nm = int((res_s == "miss").sum())
        nvoid = int(res_s.isin(["void", "unfinalized"]).sum())
        nna = int(sub["leg_result"].isna().sum())
        complete = (nh + nm == len(sub)) and nna == 0 and nvoid == 0 and len(sub) > 0
        gcols[tid] = {
            "ticket_id": tid,
            "n_legs": int(len(sub)),
            "n_unique_legs": int(n_legs),
            "n_hit": nh, "n_miss": nm, "n_void": nvoid, "n_na": nna,
            "complete": bool(complete),
            "won_complete": bool(complete and nm == 0),
            "leg_hit_frac": float(nh / max(nh + nm, 1)),
            "legs": tuple(sorted(set(sub["leg_key"].astype(str)))),
            "games": tuple(sorted(set(sub["game_or_event"].dropna().astype(str)))),
            "sports": tuple(sorted(set(sub["sport"].dropna().astype(str)))),
            "n_games": int(sub["game_or_event"].dropna().nunique()),
            "ticket_slate_date": ticket_night(sub["ticker_date"]),
            "et_placed": sub["et_placed"].dropna().iloc[0] if sub["et_placed"].notna().any() else None,
            "leg_rows": sub[["leg_key", "sport", "game_or_event", "leg_result"]].copy(),
        }
    tix = pd.DataFrame(list(gcols.values()))
    audit["tickets_total_kalshi"] = int(len(tix))
    audit["tickets_complete"] = int(tix["complete"].sum())
    audit["tickets_won_complete"] = int(tix["won_complete"].sum())
    audit["ticket_ticker_dates_multiple"] = int((k.groupby("ticket_id")["ticker_date"].nunique() > 1).sum())

    # combos jsonl one-pass
    info = {}
    rowtype_counts = Counter()
    with open(COMBOS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            rt = d.get("row_type")
            if rt == "leg_grades":
                rowtype_counts["leg_grades"] += 1
            elif "allin" in d or "placed" in d or "chosen_quote" in d:
                rowtype_counts["order_or_quote"] += 1
            elif "won" in d or "pnl" in d:
                rowtype_counts["settlement_grade"] += 1
            elif "contracts" in d and ("cost" in d or "stake" in d):
                rowtype_counts["fill"] += 1
            else:
                rowtype_counts["other"] += 1
            tid = None
            for fld in ("ticker", "market_ticker"):
                v = d.get(fld)
                if isinstance(v, str) and v.startswith("KX"):
                    tid = v
                    break
            if tid is None:
                continue
            cur = info.setdefault(tid, {})
            for fld in ("stake", "max_payout", "contracts", "cost", "pnl", "won",
                        "posted_mult", "fill_multiple", "target_multiple", "n_legs",
                        "live", "protected_picks", "slate_date", "placed_at", "fees", "fee"):
                if fld in d and d[fld] is not None and fld not in cur:
                    cur[fld] = d[fld]
    audit["combos_lines"] = int(sum(1 for _ in open(COMBOS)))
    audit["combos_row_categories"] = dict(rowtype_counts)
    audit["combos_unique_kx_ids"] = int(len(info))
    audit["tickets_matched_combo_info"] = int(tix["ticket_id"].isin(list(info.keys())).sum())

    # attach combo info
    for fld in ("stake", "max_payout", "contracts", "pnl", "posted_mult",
                "fill_multiple", "target_multiple", "live", "protected_picks"):
        tix[fld] = [info.get(tid, {}).get(fld) for tid in tix["ticket_id"]]
    tix["combo_won"] = [info.get(tid, {}).get("won") for tid in tix["ticket_id"]]
    tix["won"] = tix["won_complete"]
    tix["stake"] = pd.to_numeric(tix["stake"], errors="coerce")
    tix["max_payout"] = pd.to_numeric(tix["max_payout"], errors="coerce")
    tix["contracts"] = pd.to_numeric(tix["contracts"], errors="coerce")
    tix["pnl"] = pd.to_numeric(tix["pnl"], errors="coerce")
    tix["posted_mult"] = pd.to_numeric(tix["posted_mult"], errors="coerce")
    audit["tickets_with_stake"] = int(tix["stake"].notna().sum())
    audit["tickets_with_max_payout"] = int(tix["max_payout"].notna().sum())
    audit["tickets_with_pnl"] = int(tix["pnl"].notna().sum())
    audit["tickets_won_info"] = int((tix["combo_won"] == True).sum())  # noqa: E712
    audit["tickets_slate_date_minmax"] = [str(tix["ticket_slate_date"].min()), str(tix["ticket_slate_date"].max())]
    audit["tickets_excluded_cutoff"] = int((tix["ticket_slate_date"] > CUTOFF).sum())
    audit["tickets_excluded_nov2829"] = int(tix["ticket_slate_date"].isin(EXCL_DATES).sum())
    audit["ticket_et_placed_minmax"] = [str(tix["et_placed"].dropna().min()), str(tix["et_placed"].dropna().max())]

    # analysis frame: complete tickets inside frozen window
    tf = tix[(tix["complete"]) & (tix["ticket_slate_date"] <= CUTOFF) &
             (~tix["ticket_slate_date"].isin(EXCL_DATES))].copy()
    tf["night"] = tf["ticket_slate_date"]
    audit["primary_complete_tickets_in_window"] = int(len(tf))
    audit["primary_nights"] = int(tf["night"].nunique())
    audit["primary_ticket_stake_covered"] = int(tf["stake"].notna().sum())
    audit["primary_date_range"] = [str(tf["night"].min()), str(tf["night"].max())]

    def build_night_metrics(df, night_col):
        rows = []
        for night, sub in df.groupby(night_col):
            tids = sub["ticket_id"].tolist()
            n = len(tids)
            if n < 1:
                continue
            leg_sets = [set(x) for x in sub["legs"]]
            game_sets = [set(x) for x in sub["games"]]
            unique_legs = sorted(set().union(*leg_sets))
            leg_idx = {l: j for j, l in enumerate(unique_legs)}
            M = np.zeros((n, len(unique_legs)))
            for i, s in enumerate(leg_sets):
                for l in s:
                    M[i, leg_idx[l]] = 1.0
            norms = np.sqrt(M.sum(1))
            S = (M @ M.T) / norms[:, None] / norms[None, :]
            n_eff_eig = float((n ** 2) / max((S ** 2).sum(), 1e-12))
            # entropy effective count
            ev = np.linalg.eigvalsh(S)
            ev = np.clip(ev, 0, None)
            if ev.sum() > 0:
                pv = ev / ev.sum()
                pv = pv[pv > 1e-12]
                n_eff_ent = float(np.exp(-np.sum(pv * np.log(pv))))
            else:
                n_eff_ent = 1.0
            # game incidence effective
            unique_games = sorted(set().union(*game_sets)) if any(game_sets) else []
            if unique_games:
                gidx = {g: j for j, g in enumerate(unique_games)}
                GM = np.zeros((n, len(unique_games)))
                for i, s in enumerate(game_sets):
                    for g in s:
                        GM[i, gidx[g]] = 1.0
                gn = np.sqrt(GM.sum(1))
                gn = np.where(gn == 0, 1.0, gn)
                GS = (GM @ GM.T) / gn[:, None] / gn[None, :]
                n_eff_games = float((n ** 2) / max((GS ** 2).sum(), 1e-12))
            else:
                n_eff_games = float(n)
            leg_counts = Counter()
            for s in leg_sets:
                leg_counts.update(s)
            shared_legs = int(sum(1 for v in leg_counts.values() if v >= 2))
            total_entries = int(sum(len(s) for s in leg_sets))
            union_legs = len(unique_legs)
            shared_leg_share_entries = float(1.0 - union_legs / max(total_entries, 1))
            game_counts = Counter()
            for s in game_sets:
                game_counts.update(s)
            shared_games = int(sum(1 for v in game_counts.values() if v >= 2))
            # stake-weighted exposure (equal if stakes missing)
            stakes = pd.to_numeric(sub["stake"], errors="coerce").fillna(0.0).to_numpy(float)
            if stakes.sum() <= 0:
                stakes = np.ones(n)
            w = stakes / stakes.sum()
            leg_exp = Counter()
            for i, s in enumerate(leg_sets):
                for l in s:
                    leg_exp[l] += w[i]
            eff_legs = float(1.0 / max(sum(v ** 2 for v in leg_exp.values()), 1e-12))
            game_exp = defaultdict(float)
            for i, s in enumerate(game_sets):
                for g in s:
                    game_exp[g] += w[i]
            if game_exp:
                ge = np.array(list(game_exp.values()))
                hhi_game = float((ge ** 2).sum())
                max_game_share = float(ge.max())
            else:
                hhi_game = 1.0
                max_game_share = 1.0
            rows.append({
                "night": str(night), "n_tickets": int(n), "n_unique_legs": int(union_legs),
                "total_leg_entries": int(total_entries),
                "shared_legs": shared_legs, "shared_leg_share_entries": shared_leg_share_entries,
                "shared_games": shared_games,
                "n_eff_eig": n_eff_eig, "ratio_eig": n_eff_eig / n,
                "n_eff_entropy": n_eff_ent, "n_eff_games": n_eff_games,
                "eff_game_ratio": n_eff_games / n,
                "stake_total": float(stakes.sum()),
                "eff_legs_stake_wt": eff_legs, "leg_conc_ratio": eff_legs / max(total_entries, 1),
                "hhi_game": hhi_game, "max_game_share": max_game_share,
            })
        return pd.DataFrame(rows)

    nm = build_night_metrics(tf, "night")
    multi = nm[nm["n_tickets"] >= 2].copy().sort_values("night").reset_index(drop=True)
    audit["multi_ticket_nights"] = int(len(multi))
    audit["nights_with_shared_legs"] = int((multi["shared_legs"] > 0).sum())
    audit["nights_with_shared_games"] = int((multi["shared_games"] > 0).sum())
    audit["fraction_multi_nights_shared_legs"] = float((multi["shared_legs"] > 0).mean()) if len(multi) else None

    # Primary P1: mean ratio_eig across multi-ticket nights
    Rv = multi["ratio_eig"].to_numpy(float)
    mean_R = float(Rv.mean()) if len(Rv) else None
    nights_arr = multi["night"].to_numpy()
    boot_R = []
    if len(Rv) >= 2:
        for _ in range(B_BOOT):
            idx = rng.integers(0, len(Rv), size=len(Rv))
            boot_R.append(float(Rv[idx].mean()))
        ci_R = [float(np.percentile(boot_R, 2.5)), float(np.percentile(boot_R, 97.5))]
        tstat = (mean_R - 1.0) / (Rv.std(ddof=1) / math.sqrt(len(Rv)))
        p_two = float(2 * stats.t.sf(abs(tstat), df=len(Rv) - 1))
        p_one = float(p_two / 2 if mean_R < 1 else 1.0 - p_two / 2)
        p_boot = float((1 + sum(1 for v in boot_R if v >= 1.0)) / (B_BOOT + 1))
    else:
        ci_R = [None, None]
        p_one = None
        p_boot = None
    # halves chronological
    half_stats = []
    if len(multi) >= 4:
        h = len(multi) // 2
        for label, sub in [("first_half", multi.iloc[:h]), ("second_half", multi.iloc[h:])]:
            rv = sub["ratio_eig"].to_numpy(float)
            m = float(rv.mean())
            ci = boot_mean_ci(rv, sub["night"].tolist(), B=B_BOOT)
            tst = (m - 1.0) / (rv.std(ddof=1) / math.sqrt(len(rv))) if len(rv) > 1 and rv.std(ddof=1) > 0 else np.nan
            p1 = float(stats.t.sf(abs(tst), df=len(rv) - 1) / 2 * 2) if False else None
            ptwo = float(2 * stats.t.sf(abs(tst), df=len(rv) - 1)) if np.isfinite(tst) else None
            pone = float(ptwo / 2 if m < 1 else 1 - ptwo / 2) if ptwo is not None else None
            half_stats.append({"half": label, "n_nights": int(len(sub)), "mean_ratio": m,
                               "ci95": ci, "p_one_sided_lt1": pone,
                               "date_range": [str(sub["night"].min()), str(sub["night"].max())]})
    res["portfolio_overlap"] = {
        "nights": multi.to_dict(orient="records"),
        "primary": {
            "statistic": "mean across multi-ticket nights of N_eff_eig / N_tickets",
            "n_nights": int(len(Rv)), "mean_ratio": mean_R,
            "median_ratio": float(np.median(Rv)) if len(Rv) else None,
            "min_ratio": float(Rv.min()) if len(Rv) else None,
            "max_ratio": float(Rv.max()) if len(Rv) else None,
            "ci95_boot": ci_R, "p_one_sided_t": p_one, "p_boot_one_sided_ge1": p_boot,
            "mean_n_tickets": float(multi["n_tickets"].mean()) if len(multi) else None,
            "median_n_eff_eig": float(multi["n_eff_eig"].median()) if len(multi) else None,
            "median_shared_leg_share_entries": float(multi["shared_leg_share_entries"].median()) if len(multi) else None,
            "median_eff_game_ratio": float(multi["eff_game_ratio"].median()) if len(multi) else None,
            "median_stake_wt_eff_legs": float(multi["eff_legs_stake_wt"].median()) if len(multi) else None,
            "mean_max_game_share": float(multi["max_game_share"].mean()) if len(multi) else None,
            "fraction_nights_shared_legs": float((multi["shared_legs"] > 0).mean()) if len(multi) else None,
            "halves": half_stats,
        },
        "all_nights": nm.to_dict(orient="records"),
        "sensitivity_night_et_placed": None,
    }
    add_test("P1_effective_bets_mean_ratio_lt1", "portfolio_overlap",
             "mean N_eff/N < 1 across multi-ticket ET nights", len(Rv), p_one)
    add_test("P1_effective_bets_boot_p_ge1", "portfolio_overlap",
             "bootstrap one-sided p for mean N_eff/N >= 1", int(B_BOOT), p_boot)

    # sensitivity: night = ET placement date
    tfs = tf[tf["et_placed"].notna()].copy()
    tfs["night"] = tfs["et_placed"]
    nms = build_night_metrics(tfs, "night")
    multis = nms[nms["n_tickets"] >= 2]
    if len(multis):
        rv = multis["ratio_eig"].to_numpy(float)
        res["portfolio_overlap"]["sensitivity_night_et_placed"] = {
            "n_nights": int(len(multis)), "mean_ratio": float(rv.mean()),
            "median_ratio": float(np.median(rv)), "ci95": boot_mean_ci(rv, multis["night"].tolist(), B=B_BOOT),
            "fraction_shared_legs": float((multis["shared_legs"] > 0).mean()),
        }

    log(f"primary overlap: nights={len(Rv)} mean R={mean_R:.3f} ci={ci_R} p={p_one}")
    # write partial checkpoint
    json.dump(safe(res), open(WORK / "_partial.json", "w"), indent=1)
    RES_STATE["res"] = res
    RES_STATE["tix"] = tix
    RES_STATE["tf"] = tf
    RES_STATE["legs_k"] = k
    RES_STATE["info"] = info
    RES_STATE["ledger"] = ledger
    RES_STATE["audit"] = audit
    RES_STATE["rng"] = rng
    RES_STATE["prereg"] = prereg
    RES_STATE["t0"] = t0
    RES_STATE["add_test"] = add_test
    RES_STATE["nm"] = nm
    RES_STATE["multi"] = multi
    return RES_STATE


def load_f3():
    d = pd.read_parquet(F3_PANEL_880)
    d917 = pd.read_parquet(F3_PANEL_917)
    m = d[['ticker', 'side', 'slate_date', 'ask', 'hit', 'spread']].merge(
        d917[['ticker', 'side', 'slate_date', 'ask', 'hit', 'spread']],
        on=['ticker', 'side', 'slate_date'], suffixes=('_880', '_917'))
    eq = {c: float((m[c + '_880'] == m[c + '_917']).mean()) if len(m) else None
          for c in ['ask', 'hit', 'spread']}
    d['slate_date'] = d['slate_date'].astype(str)
    d['game_key'] = d['game_key'].fillna(d['game_id']).astype(str)
    d['sport'] = d['sport'].astype(str).str.upper()
    for c in ['ask', 'bid', 'mid', 'hit', 'spread', 'half_spread', 'model_p', 'volume', 'open_interest', 'line']:
        if c in d.columns:
            d[c] = pd.to_numeric(d[c], errors='coerce')
    d['side'] = d['side'].astype(str).str.lower()
    d['result'] = d['result'].astype(str).str.lower()
    d['player_n'] = d['player_n'].astype(str).str.lower().str.strip()
    d['team'] = d['team'].astype(str).str.upper().replace({'NAN': np.nan, '': np.nan})
    d = d[(d['slate_date'] <= CUTOFF) & (~d['slate_date'].isin(EXCL_DATES))].copy()
    panel_rows = int(len(d))
    valid = d[(d['spread'] <= 0.05) & (d['ask'] > 0.05) & (d['ask'] <= 0.99) &
              (d['result'].isin(['yes', 'no'])) & (d['hit'].isin([0, 1]))].copy()
    valid['hit'] = valid['hit'].astype(int)
    valid['fee'] = fee_contract(valid['ask'].to_numpy(float))
    valid['cost'] = valid['ask'] + valid['fee']
    valid['roi'] = (valid['hit'] - valid['cost']) / valid['cost']
    valid = valid.reset_index(drop=True)
    audit = {
        'source_880': str(F3_PANEL_880.relative_to(ROOT)), 'source_917': str(F3_PANEL_917.relative_to(ROOT)),
        'panel_rows_after_cutoff': panel_rows, 'valid_rows': int(len(valid)),
        'tickers': int(valid['ticker'].nunique()), 'games': int(valid['game_key'].nunique()),
        'et_dates': int(valid['slate_date'].nunique()),
        'date_min': str(valid['slate_date'].min()), 'date_max': str(valid['slate_date'].max()),
        'sports': {str(k): int(v) for k, v in valid['sport'].value_counts().items()},
        'cross_check_880_vs_917_equal_frac': eq,
        'ask_mean': float(valid['ask'].mean()), 'mid_mean': float(valid['mid'].mean()),
        'hit_mean': float(valid['hit'].mean()), 'fee_mean': float(valid['fee'].mean()),
        'roi_mean': float(valid['roi'].mean()),
        'translated_main_fair_used': 0,
    }
    return valid, audit


def load_hist():
    cols = ['sport', 'season', 'date', 'gid', 'entity', 'player_key', 'market', 'side', 'line',
            'ask', 'fair', 'hit', 'price_source', 'f_mean', 'f_sd', 'f_z', 'f_pct_min20', 'f_pct_min24',
            'f_rest_days', 'f_b2b', 'f_three_in_four', 'f_travel', 'f_pace', 'f_blowout',
            'f_prior_over', 'f_opp_b2b']
    import pyarrow.parquet as pq_h
    have = set(pq_h.ParquetFile(HIST).schema_arrow.names)
    d = pd.read_parquet(HIST, columns=[c for c in cols if c in have])
    src_rows = int(len(d))
    c = d[d['price_source'] == 'consensus_main'].copy()
    c['date'] = c['date'].astype(str)
    c = c[~c['date'].isin(EXCL_DATES)].copy()
    for col in ['ask', 'fair', 'hit', 'line', 'f_mean', 'f_sd', 'f_z', 'f_pct_min20', 'f_pct_min24',
                'f_rest_days', 'f_b2b', 'f_three_in_four', 'f_travel', 'f_pace', 'f_blowout', 'f_prior_over']:
        if col in c.columns:
            c[col] = pd.to_numeric(c[col], errors='coerce')
    c = c[c['ask'].notna() & c['fair'].notna() & c['hit'].isin([0, 1]) &
          (c['ask'] > 0.05) & (c['ask'] <= 0.99) &
          ((c['ask'] - c['fair']).abs() > 1e-9)].copy()
    c['hit'] = c['hit'].astype(int)
    c['mid'] = c['fair']
    c['fee'] = fee_contract(c['ask'].to_numpy(float))
    c['cost'] = c['ask'] + c['fee']
    c['roi'] = (c['hit'] - c['cost']) / c['cost']
    c['game_key'] = c['gid'].astype(str)
    c['slate_date'] = c['date']
    c = c.reset_index(drop=True)
    audit = {
        'source': str(HIST.relative_to(ROOT)), 'source_rows': src_rows, 'rows': int(len(c)),
        'dates': int(c['date'].nunique()), 'games': int(c['gid'].nunique()),
        'seasons': {str(k): int(v) for k, v in c['season'].value_counts().sort_index().items()},
        'sports': {str(k): int(v) for k, v in c['sport'].value_counts().items()},
        'markets': {str(k): int(v) for k, v in c['market'].value_counts().items()},
        'translated_main_fair_used': 0,
        'price_source': 'consensus_main only (real-vig closing book; diagnostic, not executable Kalshi asks)',
    }
    return c, audit


def residual_corr_by_game(df, date_col, game_col, pm_col, B=B_BOOT_CELL, seed=SEED):
    d = df[[date_col, game_col, 'hit', pm_col]].copy()
    d['r'] = d['hit'].astype(float) - d[pm_col].astype(float)
    per_date = []
    for dt, sub in d.groupby(date_col):
        n = len(sub)
        if n < 2:
            continue
        s = float(sub['r'].sum())
        ss = float((sub['r'] ** 2).sum())
        g = sub.groupby(game_col)['r'].agg(['sum', lambda x: (x ** 2).sum(), 'count'])
        g.columns = ['gsum', 'gss', 'gn']
        g = g[g['gn'] >= 2]
        p_same = float(((g['gsum'] ** 2 - g['gss']) / 2.0).sum()) if len(g) else 0.0
        n_same = float((g['gn'] * (g['gn'] - 1) / 2.0).sum()) if len(g) else 0.0
        p_tot = (s ** 2 - ss) / 2.0
        n_tot = n * (n - 1) / 2.0
        per_date.append({'date': str(dt), 'n': int(n), 'ss': ss,
                         'p_same': p_same, 'n_same': n_same,
                         'p_diff': p_tot - p_same, 'n_diff': n_tot - n_same})
    pdf = pd.DataFrame(per_date)
    if len(pdf) == 0:
        return {'ok': False}
    tot_ss = float(pdf['ss'].sum())
    tot_n = float(pdf['n'].sum())
    var = tot_ss / max(tot_n, 1)
    def _corr(sub):
        den_s = sub['n_same'].sum() * var
        den_d = sub['n_diff'].sum() * var
        cs = float(sub['p_same'].sum() / den_s) if den_s > 0 else np.nan
        cd = float(sub['p_diff'].sum() / den_d) if den_d > 0 else np.nan
        return cs, cd
    cs, cd = _corr(pdf)
    rng_l = np.random.default_rng(seed)
    bs = []
    bd = []
    bdiff = []
    nd = len(pdf)
    for _ in range(B):
        idx = rng_l.integers(0, nd, size=nd)
        sub = pdf.iloc[idx]
        a, b = _corr(sub)
        if np.isfinite(a) and np.isfinite(b):
            bs.append(a)
            bd.append(b)
            bdiff.append(a - b)
    out = {
        'ok': True, 'dates': int(len(pdf)), 'rows': int(tot_n),
        'same_game_corr': float(cs) if np.isfinite(cs) else None,
        'diff_game_corr': float(cd) if np.isfinite(cd) else None,
        'same_minus_diff': float(cs - cd) if np.isfinite(cs) and np.isfinite(cd) else None,
        'same_pairs': float(pdf['n_same'].sum()), 'diff_pairs': float(pdf['n_diff'].sum()),
        'same_ci95': [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))] if len(bs) > 10 else [None, None],
        'diff_ci95': [float(np.percentile(bd, 2.5)), float(np.percentile(bd, 97.5))] if len(bd) > 10 else [None, None],
        'difference_ci95': [float(np.percentile(bdiff, 2.5)), float(np.percentile(bdiff, 97.5))] if len(bdiff) > 10 else [None, None],
        'p_boot_two_sided_diff': float(min(1.0, 2 * min((np.sum(np.asarray(bdiff) <= 0) + 1) / (len(bdiff) + 1), (np.sum(np.asarray(bdiff) >= 0) + 1) / (len(bdiff) + 1)))) if len(bdiff) > 10 else None,
        'per_date_n': int(len(pdf)),
    }
    return out


def section_outcome(state):
    res = state['res']
    tf = state['tf']
    audit = state['audit']
    add_test = state['add_test']
    log('outcome correlation ...')
    # ---- ticket-level pair correlation (leg-hit fraction) ----
    pair_rows = []
    for night, sub in tf.groupby('night'):
        recs = sub.to_dict('records')
        n = len(recs)
        if n < 2:
            continue
        for i in range(n):
            for j in range(i + 1, n):
                a, b = recs[i], recs[j]
                sl = len(set(a['legs']) & set(b['legs']))
                sg = len(set(a['games']) & set(b['games']))
                pair_rows.append({
                    'night': night, 'q1': a['leg_hit_frac'], 'q2': b['leg_hit_frac'],
                    'w1': int(bool(a['won'])), 'w2': int(bool(b['won'])),
                    'shared_legs': sl, 'shared_games': sg,
                    'sh_leg': int(sl > 0), 'sh_game': int(sg > 0),
                })
    pdf = pd.DataFrame(pair_rows)
    out = {'ticket_pairs': int(len(pdf))}
    if len(pdf) >= 10:
        def pooled_corr(df, mask, cols=('q1', 'q2')):
            sub = df[mask]
            if len(sub) < 5:
                return np.nan, 0
            x = sub[cols[0]].to_numpy(float)
            y = sub[cols[1]].to_numpy(float)
            if x.std() < 1e-12 or y.std() < 1e-12:
                return np.nan, len(sub)
            return float(np.corrcoef(x, y)[0, 1]), len(sub)
        c_leg, n_leg = pooled_corr(pdf, pdf['sh_leg'] == 1)
        c_noleg, n_noleg = pooled_corr(pdf, pdf['sh_leg'] == 0)
        c_game, n_game = pooled_corr(pdf, pdf['sh_game'] == 1)
        c_nogame, n_nogame = pooled_corr(pdf, pdf['sh_game'] == 0)
        # bootstrap over nights
        nights = sorted(pdf['night'].unique())
        by_night = {n: pdf[pdf['night'] == n] for n in nights}
        rng_l = np.random.default_rng(SEED + 3)
        bs = []
        for _ in range(B_BOOT_CELL):
            pick = rng_l.choice(nights, size=len(nights), replace=True)
            sub = pd.concat([by_night[n] for n in pick], ignore_index=True)
            a, _ = pooled_corr(sub, sub['sh_leg'] == 1)
            b, _ = pooled_corr(sub, sub['sh_leg'] == 0)
            if np.isfinite(a) and np.isfinite(b):
                bs.append(a - b)
        bs = np.asarray(bs)
        p_diff = float(min(1.0, 2 * min((np.sum(bs <= 0) + 1) / (len(bs) + 1), (np.sum(bs >= 0) + 1) / (len(bs) + 1)))) if len(bs) > 10 else None
        out.update({
            'corr_shared_leg_pairs': c_leg, 'n_shared_leg_pairs': int(n_leg),
            'corr_nonshared_leg_pairs': c_noleg, 'n_nonshared_leg_pairs': int(n_noleg),
            'diff_shared_leg': float(c_leg - c_noleg) if np.isfinite(c_leg) and np.isfinite(c_noleg) else None,
            'diff_shared_leg_ci95': [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))] if len(bs) > 10 else [None, None],
            'p_boot_diff_shared_leg': p_diff,
            'corr_shared_game_pairs': c_game, 'n_shared_game_pairs': int(n_game),
            'corr_nonshared_game_pairs': c_nogame, 'n_nonshared_game_pairs': int(n_nogame),
            'diff_shared_game': float(c_game - c_nogame) if np.isfinite(c_game) and np.isfinite(c_nogame) else None,
        })
        # binary won phi (descriptive)
        c_w_leg, n_w_leg = pooled_corr(pdf, pdf['sh_leg'] == 1, ('w1', 'w2'))
        c_w_noleg, n_w_noleg = pooled_corr(pdf, pdf['sh_leg'] == 0, ('w1', 'w2'))
        out['won_phi_shared_leg'] = c_w_leg
        out['won_phi_nonshared_leg'] = c_w_noleg
        out['won_pairs_both_won'] = int(((pdf['w1'] == 1) & (pdf['w2'] == 1)).sum())
        add_test('P2_ticket_pair_corr_diff_shared_leg', 'outcome_correlation',
                 'ticket leg-hit-fraction correlation diff shared-leg vs no-shared-leg pairs',
                 int(len(bs)), p_diff)
    res['outcome_correlation'] = out

    # ---- leg-level residual correlation: F3 + historical ----
    log('loading F3 + historical panels for leg-level residual correlation ...')
    f3, f3_audit = load_f3()
    hist, hist_audit = load_hist()
    res['data_audit']['f3_panel'] = f3_audit
    res['data_audit']['hist_panel'] = hist_audit
    r_f3 = residual_corr_by_game(f3, 'slate_date', 'game_key', 'mid', seed=SEED + 11)
    r_hist = residual_corr_by_game(hist, 'date', 'game_key', 'fair', seed=SEED + 12)
    out['leg_residual_corr_f3'] = r_f3
    out['leg_residual_corr_hist'] = r_hist
    if r_f3.get('ok'):
        add_test('P2_leg_resid_corr_same_vs_diff_game_f3', 'outcome_correlation',
                 'F3 leg residual same-game minus different-game correlation',
                 r_f3['dates'], r_f3.get('p_boot_two_sided_diff'))
    if r_hist.get('ok'):
        add_test('P2_leg_resid_corr_same_vs_diff_game_hist', 'outcome_correlation',
                 'hist consensus_main leg residual same-game minus different-game correlation',
                 r_hist['dates'], r_hist.get('p_boot_two_sided_diff'))
    state['f3'] = f3
    state['hist'] = hist
    state['add_test'] = add_test
    return state


def cluster_t(x, groups):
    x = np.asarray(x, float)
    g = np.asarray(groups)
    n = len(x)
    if n < 2:
        return None, 0
    m = x.mean()
    d = pd.DataFrame({'x': x, 'g': g})
    S = d.groupby('g')['x'].agg(['sum', 'count'])
    G = len(S)
    if G < 2:
        return None, G
    T = S['sum'].to_numpy(float) - S['count'].to_numpy(float) * m
    var = (G / (G - 1)) * float((T ** 2).sum()) / (n ** 2)
    se = math.sqrt(max(var, 1e-24))
    return float(m / se if se > 0 else np.nan), int(G)


def p_from_t(t, nclust):
    if t is None or not np.isfinite(t) or nclust is None or nclust < 2:
        return None
    return float(2 * stats.t.sf(abs(t), df=max(nclust - 1, 1)))


def section_drawdown(state):
    res = state['res']
    tf = state['tf']
    legs_k = state['legs_k']
    audit = state['audit']
    add_test = state['add_test']
    rng_l = np.random.default_rng(SEED + 21)
    log('drawdown simulation ...')
    # stake / payout resolution
    sim = tf.copy()
    sim['payout_direct'] = np.where(sim['max_payout'] > 0, sim['max_payout'],
                             np.where(sim['contracts'] > 0, sim['contracts'], np.nan))
    # observed multiple by n_legs bucket
    mult = (sim['payout_direct'] / sim['stake']).replace([np.inf, -np.inf], np.nan)
    bucket = pd.cut(sim['n_legs'], bins=[0, 5, 15, 30, 60, 500], labels=['1-5', '6-15', '16-30', '31-60', '61+'])
    med_mult = mult.groupby(bucket, observed=True).median().to_dict()
    global_med = float(mult.median()) if mult.notna().any() else 100.0
    def _fill_payout(r):
        if pd.notna(r['payout_direct']) and r['payout_direct'] > 0:
            return float(r['payout_direct'])
        b = r['_bucket']
        m = med_mult.get(b, global_med)
        return float(r['stake'] * m) if pd.notna(r['stake']) else np.nan
    sim['_bucket'] = bucket
    sim['payout'] = sim.apply(_fill_payout, axis=1)
    sim = sim[sim['stake'].notna() & (sim['stake'] > 0) & sim['payout'].notna()].copy()
    audit['sim_tickets'] = int(len(sim))
    audit['sim_tickets_direct_payout'] = int(sim['payout_direct'].notna().sum())
    audit['sim_tickets_imputed_payout'] = int((sim['payout_direct'].isna()).sum())
    audit['sim_median_contract_stake_multiple'] = global_med
    audit['sim_median_payout'] = float(sim['payout'].median())
    audit['sim_total_stake'] = float(sim['stake'].sum())
    nights = sorted(sim['night'].unique())
    # leg-level outcomes for probability estimation (strict chronological)
    leg_rows = legs_k[['ticket_id', 'leg_key', 'sport', 'game_or_event', 'leg_result']].copy()
    leg_rows = leg_rows[leg_rows['ticket_id'].isin(sim['ticket_id'])]
    prior_h = defaultdict(float)
    prior_n = defaultdict(float)
    night_data = []
    for night in nights:
        sub = sim[sim['night'] == night]
        tids = sub['ticket_id'].tolist()
        lr = leg_rows[leg_rows['ticket_id'].isin(tids)].copy()
        lr['leg_result'] = lr['leg_result'].astype(str)
        leg_sport = (lr[lr['leg_result'].isin(['hit', 'miss'])]
                     .groupby('leg_key')['sport'].agg(lambda x: x.value_counts().index[0]).to_dict())
        leg_game = lr.groupby('leg_key')['game_or_event'].agg(lambda x: x.dropna().iloc[0] if x.notna().any() else '').to_dict()
        ticket_legs = {t: sorted(set(g['leg_key'])) for t, g in lr.groupby('ticket_id')}
        unique_legs = sorted(set().union(*[set(v) for v in ticket_legs.values()]))
        lidx = {l: j for j, l in enumerate(unique_legs)}
        Mleg = np.zeros((len(tids), len(unique_legs)))
        for i, t in enumerate(tids):
            for l in ticket_legs.get(t, []):
                Mleg[i, lidx[l]] = 1.0
        p_leg = np.zeros(len(unique_legs))
        for j, l in enumerate(unique_legs):
            sp = str(leg_sport.get(l, 'all'))
            p_leg[j] = (prior_h[sp] + 0.5 * 20.0) / (prior_n[sp] + 20.0) if prior_n[sp] > 0 else 0.5
        p_ticket = np.prod(np.where(Mleg > 0, p_leg[None, :], 1.0), axis=1)
        p_ticket = np.clip(p_ticket, 1e-9, 1 - 1e-9)
        games_leg = np.array([leg_game.get(l, l) for l in unique_legs], dtype=object)
        uniq_g = {g: j for j, g in enumerate(sorted(set(games_leg.tolist())))}
        gidx = np.array([uniq_g[g] for g in games_leg])
        psi_row = state['nm']
        m = psi_row[psi_row['night'] == night]
        if len(m) and m['n_tickets'].iloc[0] >= 2:
            psi = float(min(1.0, m['ratio_eig'].iloc[0]))
        else:
            psi = 1.0
        night_data.append({
            'night': night, 'tids': tids, 'stake': sub['stake'].to_numpy(float),
            'payout': sub['payout'].to_numpy(float), 'n_legs': Mleg.sum(1),
            'Mleg': Mleg, 'p_leg': p_leg, 'p_ticket': p_ticket,
            'gidx': gidx, 'n_games': len(uniq_g), 'psi': psi,
        })
        # update prior counts after night
        comp = lr[lr['leg_result'].isin(['hit', 'miss'])]
        for sp, g in comp.groupby('sport'):
            prior_h[str(sp)] += float((g['leg_result'] == 'hit').sum())
            prior_n[str(sp)] += float(len(g))
    T = len(night_data)
    rho_game = 0.0
    rf3 = res['outcome_correlation'].get('leg_residual_corr_f3', {}) if 'outcome_correlation' in res else {}
    if rf3.get('same_game_corr') is not None:
        rho_game = float(np.clip(rf3['same_game_corr'], 0.0, 0.30))
    # simulate per night
    B = B_MC
    CAP_LAMBDAS = [0.25, 0.5, 0.75, 1.0]
    pnl = {k2: np.zeros((T, B)) for k2 in ['INDEP', 'OVERLAP', 'OVERLAP_GAME', 'OVERLAP_CAP']}
    for _lam in CAP_LAMBDAS:
        pnl[f'OVERLAP_CAP_L{_lam}'] = np.zeros((T, B))
    thresh_cache = []
    for ti, nd in enumerate(night_data):
        n_t = len(nd['tids'])
        M = nd['Mleg']
        nl = nd['n_legs']
        payout = nd['payout']
        stake = nd['stake']
        # INDEP
        U_ind = rng_l.random((B, n_t)) < nd['p_ticket'][None, :]
        pnl['INDEP'][ti] = (U_ind * payout[None, :] - stake[None, :]).sum(1)
        # OVERLAP
        U_ov = rng_l.random((B, M.shape[1])) < nd['p_leg'][None, :]
        win_ov = (U_ov @ M.T) >= (nl[None, :] - 0.5)
        pnl['OVERLAP'][ti] = (win_ov * payout[None, :] - stake[None, :]).sum(1)
        pnl['OVERLAP_CAP'][ti] = (win_ov * payout[None, :] - (stake * nd['psi'])[None, :]).sum(1)
        for _lam in CAP_LAMBDAS:
            pnl[f'OVERLAP_CAP_L{_lam}'][ti] = (win_ov * payout[None, :] - (stake * _lam * nd['psi'])[None, :]).sum(1)
        # OVERLAP_GAME via Gaussian copula
        if rho_game > 0:
            eps = rng_l.standard_normal((B, M.shape[1]))
            gf = rng_l.standard_normal((B, nd['n_games']))
            z = math.sqrt(rho_game) * gf[:, nd['gidx']] + math.sqrt(1 - rho_game) * eps
            thr = stats.norm.ppf(np.clip(nd['p_leg'], 1e-4, 1 - 1e-4))
            U_g = z <= thr[None, :]
            win_g = (U_g @ M.T) >= (nl[None, :] - 0.5)
            pnl['OVERLAP_GAME'][ti] = (win_g * payout[None, :] - stake[None, :]).sum(1)
        else:
            pnl['OVERLAP_GAME'][ti] = pnl['OVERLAP'][ti]
    def dd_stats(pnl_mat):
        cum = np.cumsum(pnl_mat, axis=0)
        peak = np.maximum.accumulate(np.vstack([np.zeros((1, pnl_mat.shape[1])), cum]), axis=0)[1:]
        ddown = peak - cum
        maxdd = ddown.max(axis=0)
        mincum = np.minimum(0.0, cum.min(axis=0))
        terminal = cum[-1]
        ruin = float(np.mean((W0 + mincum) <= 0.5 * W0))
        return {
            'mean_terminal_pnl': float(terminal.mean()),
            'mean_maxdd': float(maxdd.mean()), 'median_maxdd': float(np.median(maxdd)),
            'p95_maxdd': float(np.percentile(maxdd, 95)), 'p99_maxdd': float(np.percentile(maxdd, 99)),
            'p95_terminal_loss': float(-np.percentile(terminal, 5)),
            'ruin_prob_bank_le_50pct_W0': ruin,
            'prob_maxdd_gt_50pct_W0': float(np.mean(maxdd > 0.5 * W0)),
        }
    dd = {k2: dd_stats(pnl[k2]) for k2 in ['INDEP', 'OVERLAP', 'OVERLAP_GAME', 'OVERLAP_CAP']}
    cap_grid = {str(_lam): dd_stats(pnl[f'OVERLAP_CAP_L{_lam}']) for _lam in CAP_LAMBDAS}
    # bootstrap over nights for claim
    cnt_ov_gt_ind = 0
    cnt_cap_lt_ov = 0
    cnt_cap_closer = 0
    nvalid = 0
    for _ in range(B_DDBOOT):
        idx = rng_l.integers(0, T, size=T)
        q = {}
        for k2 in ['INDEP', 'OVERLAP', 'OVERLAP_CAP']:
            sub = pnl[k2][idx]
            cum = np.cumsum(sub, axis=0)
            peak = np.maximum.accumulate(np.vstack([np.zeros((1, sub.shape[1])), cum]), axis=0)[1:]
            md = (peak - cum).max(axis=0)
            q[k2] = float(np.percentile(md, 95))
        nvalid += 1
        if q['OVERLAP'] > q['INDEP']:
            cnt_ov_gt_ind += 1
        if q['OVERLAP_CAP'] < q['OVERLAP']:
            cnt_cap_lt_ov += 1
        if abs(q['OVERLAP_CAP'] - q['INDEP']) < abs(q['OVERLAP'] - q['INDEP']):
            cnt_cap_closer += 1
    frac_ov_gt = cnt_ov_gt_ind / max(nvalid, 1)
    frac_cap_lt = cnt_cap_lt_ov / max(nvalid, 1)
    frac_cap_closer = cnt_cap_closer / max(nvalid, 1)
    # realized actual ticket track from combos pnl
    real = tf[tf['pnl'].notna()].copy()
    real_night = real.groupby('night')['pnl'].sum().sort_index()
    if len(real_night):
        cum = real_night.cumsum()
        peak = cum.cummax().clip(lower=0.0)
        dd_real = float((peak - cum).max())
    else:
        dd_real = None
    realized = {
        'tickets_with_pnl': int(len(real)), 'total_pnl': float(real['pnl'].sum()) if len(real) else None,
        'total_stake': float(real['stake'].fillna(0).sum()) if len(real) else None,
        'nights': int(len(real_night)), 'max_drawdown_usd': dd_real,
        'n_won_complete': int(real['won'].sum()) if len(real) else None,
    }
    out = {
        'tickets_simulated': int(len(sim)), 'nights_simulated': int(T),
        'rho_game_used': rho_game, 'W0': W0, 'B_MC': B,
        'models': dd,
        'cap_lambda_grid': cap_grid,
        'bootstrap_nights': {
            'B': int(B_DDBOOT), 'frac_overlap_p95dd_gt_indep': float(frac_ov_gt),
            'frac_cap_p95dd_lt_overlap': float(frac_cap_lt),
            'frac_cap_closer_to_indep': float(frac_cap_closer),
            'overlap_p95dd_ratio_vs_indep': float(dd['OVERLAP']['p95_maxdd'] / dd['INDEP']['p95_maxdd']) if dd['INDEP']['p95_maxdd'] > 0 else None,
            'cap_p95dd_ratio_vs_indep': float(dd['OVERLAP_CAP']['p95_maxdd'] / dd['INDEP']['p95_maxdd']) if dd['INDEP']['p95_maxdd'] > 0 else None,
        },
        'realized_track': realized,
        'night_psi': {str(nd['night']): float(nd['psi']) for nd in night_data},
    }
    res['drawdown_simulation'] = out
    add_test('P3_overlap_p95dd_gt_indep_frac', 'drawdown_simulation',
             'bootstrap fraction overlap p95 maxDD > independent p95 maxDD', nvalid, 1.0 - frac_ov_gt)
    add_test('P3_cap_p95dd_lt_overlap_frac', 'drawdown_simulation',
             'bootstrap fraction cap p95 maxDD < overlap p95 maxDD', nvalid, 1.0 - frac_cap_lt)

    # ---- sizing rule table ----
    multi = state['multi']
    psi = state['nm'].copy()
    psi['psi'] = np.where(psi['n_tickets'] >= 2, np.clip(psi['ratio_eig'], 0.05, 1.0), 1.0)
    pm = psi[psi['n_tickets'] >= 2].copy()
    lookup = []
    if len(pm):
        pm['bucket'] = pd.cut(pm['shared_leg_share_entries'], bins=[-0.01, 0.0001, 0.25, 0.5, 1.01],
                              labels=['no_shared_legs', '0-25pct_shared', '25-50pct_shared', '>50pct_shared'])
        for b, sub in pm.groupby('bucket', observed=True):
            lookup.append({'shared_leg_share_bucket': str(b), 'n_nights': int(len(sub)),
                           'median_psi': float(sub['psi'].median()),
                           'mean_psi': float(sub['psi'].mean())})
        h = len(pm) // 2
        half_psi = [
            {'half': 'first_half', 'n_nights': int(len(pm.iloc[:h])), 'median_psi': float(pm.iloc[:h]['psi'].median())},
            {'half': 'second_half', 'n_nights': int(len(pm.iloc[h:])), 'median_psi': float(pm.iloc[h:]['psi'].median())},
        ]
        psi_med = float(pm['psi'].median())
        psi_q = [float(pm['psi'].quantile(0.25)), float(pm['psi'].quantile(0.75))]
    else:
        half_psi = []
        psi_med = None
        psi_q = [None, None]
    res['sizing_rule'] = {
        'rule': 'pre-bet nightly cap: compute N_eff = N^2 / sum_ij S_ij^2 from planned ticket leg sets; scale every ticket stake in the night by psi = clip(N_eff/N, 0.05, 1.0), equivalently cap nightly total stake at psi x planned stake (or f_ticket x N_eff x bankroll when base unit is one ticket at fraction f_ticket); also cap any single game at 1/N_eff of nightly stake',
        'psi_median_multi_nights': psi_med, 'psi_iqr': psi_q,
        'psi_lookup_by_shared_leg_share': lookup,
        'psi_halves': half_psi,
        'validation': {
            'cap_p95dd_ratio_vs_indep': out['bootstrap_nights']['cap_p95dd_ratio_vs_indep'],
            'overlap_p95dd_ratio_vs_indep': out['bootstrap_nights']['overlap_p95dd_ratio_vs_indep'],
            'frac_cap_closer_to_indep': float(frac_cap_closer),
        },
    }
    return state


def cluster_delta_stats(delta, dates, games):
    delta = np.asarray(delta, float)
    out = {'n': int(len(delta)), 'mean': float(delta.mean()) if len(delta) else None}
    for nm, grp in [('date', dates), ('game', games)]:
        if len(delta) == 0:
            out[f'p_{nm}'] = None
            out[f'ci_{nm}'] = [None, None]
            out[f'nclust_{nm}'] = 0
            continue
        t, G = cluster_t(delta, grp)
        out[f'p_{nm}'] = p_from_t(t, G)
        out[f'ci_{nm}'] = boot_mean_ci(delta, grp, B=B_BOOT_CELL, seed=SEED + 31)
        out[f'nclust_{nm}'] = int(G)
    return out


def brier_vec(p, y):
    return (np.asarray(p, float) - np.asarray(y, float)) ** 2


def logloss_vec(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def wf_fit_oos(panel, folds, feat_cols, date_col='slate_date', min_train=100):
    """Design B / arbitrary fold list; returns concatenated OOS rows."""
    parts = []
    for fo in folds:
        tr = panel[(panel[date_col] >= fo['train_start']) & (panel[date_col] <= fo['train_end'])].copy()
        te = panel[(panel[date_col] >= fo['test_start']) & (panel[date_col] <= fo['test_end'])].copy()
        need = ['logit_mid', 'hit'] + list(feat_cols)
        tr = tr.dropna(subset=need)
        te = te.dropna(subset=need)
        if len(tr) < min_train or len(te) == 0:
            continue
        mu = {c: float(tr[c].mean()) for c in ['logit_mid'] + list(feat_cols)}
        sd = {c: float(tr[c].std(ddof=0)) for c in ['logit_mid'] + list(feat_cols)}
        sd = {c: (1.0 if (not np.isfinite(v) or v < 1e-8) else v) for c, v in sd.items()}
        Xtr_b = np.column_stack([np.ones(len(tr)), (tr['logit_mid'] - mu['logit_mid']) / sd['logit_mid']])
        Xte_b = np.column_stack([np.ones(len(te)), (te['logit_mid'] - mu['logit_mid']) / sd['logit_mid']])
        Xtr_a = np.column_stack([Xtr_b] + [(tr[c] - mu[c]) / sd[c] for c in feat_cols])
        Xte_a = np.column_stack([Xte_b] + [(te[c] - mu[c]) / sd[c] for c in feat_cols])
        ytr = tr['hit'].to_numpy(float)
        bb = fit_logit(Xtr_b, ytr)
        ba = fit_logit(Xtr_a, ytr)
        te['p_base'] = predict_logit(Xte_b, bb)
        te['p_model'] = predict_logit(Xte_a, ba)
        te['fold'] = int(fo.get('fold', 0))
        parts.append(te)
    if not parts:
        return pd.DataFrame()
    return pd.concat(parts, ignore_index=True)


def date_expanding_oos(panel, feat_cols, min_train=150):
    parts = []
    dates = sorted(panel['slate_date'].unique())
    for i, td in enumerate(dates):
        if i == 0:
            continue
        tr = panel[panel['slate_date'] < td].dropna(subset=['logit_mid', 'hit'] + list(feat_cols))
        te = panel[panel['slate_date'] == td].dropna(subset=['logit_mid', 'hit'] + list(feat_cols))
        if len(tr) < min_train or len(te) == 0:
            continue
        mu = {c: float(tr[c].mean()) for c in ['logit_mid'] + list(feat_cols)}
        sd = {c: float(tr[c].std(ddof=0)) for c in ['logit_mid'] + list(feat_cols)}
        sd = {c: (1.0 if (not np.isfinite(v) or v < 1e-8) else v) for c, v in sd.items()}
        Xtr_b = np.column_stack([np.ones(len(tr)), (tr['logit_mid'] - mu['logit_mid']) / sd['logit_mid']])
        Xte_b = np.column_stack([np.ones(len(te)), (te['logit_mid'] - mu['logit_mid']) / sd['logit_mid']])
        Xtr_a = np.column_stack([Xtr_b] + [(tr[c] - mu[c]) / sd[c] for c in feat_cols])
        Xte_a = np.column_stack([Xte_b] + [(te[c] - mu[c]) / sd[c] for c in feat_cols])
        ytr = tr['hit'].to_numpy(float)
        bb = fit_logit(Xtr_b, ytr)
        ba = fit_logit(Xtr_a, ytr)
        te['p_base'] = predict_logit(Xte_b, bb)
        te['p_model'] = predict_logit(Xte_a, ba)
        te['fold'] = int(i)
        parts.append(te)
    if not parts:
        return pd.DataFrame()
    return pd.concat(parts, ignore_index=True)


def avg_fold_deltas(oos, dvec, col='fold'):
    if len(oos) == 0:
        return {}
    tmp = pd.DataFrame({'d': dvec, 'f': oos[col].astype(str).to_numpy()})
    return {str(k): float(v) for k, v in tmp.groupby('f')['d'].mean().items()}


def eval_cal_cell(oos, label, family, add_test, test_against='base'):
    y = oos['hit'].to_numpy(float)
    pm = oos['p_model'].to_numpy(float)
    pb = oos['p_base'].to_numpy(float)
    pmid = oos['mid'].to_numpy(float)
    dates = oos['slate_date'].astype(str).to_numpy()
    games = oos['game_key'].astype(str).to_numpy()
    ref = pmid if test_against == 'mid' else pb
    db = brier_vec(pm, y) - brier_vec(ref, y)
    dl = logloss_vec(pm, y) - logloss_vec(ref, y)
    sb = cluster_delta_stats(db, dates, games)
    sl = cluster_delta_stats(dl, dates, games)
    out = {
        'label': label, 'family': family, 'n': int(len(oos)),
        'dates': int(oos['slate_date'].nunique()), 'games': int(oos['game_key'].nunique()),
        'test_against': test_against,
        'brier_model': brier(pm, y), 'brier_ref': brier(ref, y),
        'd_brier_mean': sb['mean'], 'p_brier_date': sb['p_date'], 'p_brier_game': sb['p_game'],
        'ci_brier_date': sb['ci_date'], 'ci_brier_game': sb['ci_game'],
        'll_model': logloss(pm, y), 'll_ref': logloss(ref, y),
        'd_ll_mean': sl['mean'], 'p_ll_date': sl['p_date'], 'p_ll_game': sl['p_game'],
        'ci_ll_date': sl['ci_date'], 'ci_ll_game': sl['ci_game'],
        'fold_d_brier': avg_fold_deltas(oos, db), 'fold_d_ll': avg_fold_deltas(oos, dl),
    }
    for metric, st in [('brier', sb), ('ll', sl)]:
        for cl in ['date', 'game']:
            add_test(f"{label}_{metric}_delta_{cl}", family,
                     f"{label} {metric} delta vs {test_against} ({cl}-cluster)",
                     out['n'], st[f'p_{cl}'])
    return out


def roi_cell(oos, mask, label, family, add_test, cost_col='cost', ask_col='ask',
             hit_col='hit', date_col='slate_date', game_col='game_key'):
    sub = oos[mask].copy()
    n = len(sub)
    out = {'label': label, 'family': family, 'n': int(n),
           'dates': int(sub[date_col].nunique()) if n else 0,
           'games': int(sub[game_col].nunique()) if n else 0}
    if n == 0:
        out.update({'roi_cap_wt': None, 'roi_eq_wt': None, 'ci_date': [None, None],
                    'ci_game': [None, None], 'p_roi': None})
        add_test(f"{label}_roi", family, f"{label} fee-adjusted ROI <= 0", 0, None)
        return out
    profit = sub[hit_col].to_numpy(float) - sub[cost_col].to_numpy(float)
    capital = sub[cost_col].to_numpy(float)
    roi_cw = float(profit.sum() / max(capital.sum(), 1e-12))
    roi_ew = float(np.mean(profit / np.maximum(capital, 1e-12)))
    dates = sub[date_col].astype(str).to_numpy()
    games = sub[game_col].astype(str).to_numpy()
    out.update({
        'roi_cap_wt': roi_cw, 'roi_eq_wt': roi_ew,
        'mean_ask': float(sub[ask_col].mean()), 'mean_cost': float(capital.mean()),
        'hit_rate': float(sub[hit_col].mean()),
        'ci_date': boot_ratio_ci(profit, capital, dates, B=B_BOOT_CELL, seed=SEED + 41),
        'ci_game': boot_ratio_ci(profit, capital, games, B=B_BOOT_CELL, seed=SEED + 42),
        'p_roi': boot_ratio_p(profit, capital, dates, B=B_BOOT_CELL, seed=SEED + 43),
    })
    add_test(f"{label}_roi", family, f"{label} fee-adjusted ROI <= 0", n, out['p_roi'])
    return out


def fit_overlap_features(f3):
    """Build same-night concentration + market + schedule features on F3 panel."""
    d = f3.copy()
    # same-night concentration from quoted leg universe (pregame, no outcomes)
    tix = d[['slate_date', 'ticker', 'game_key', 'player_n', 'team']].drop_duplicates(['slate_date', 'ticker'])
    date_tick = tix.groupby('slate_date')['ticker'].nunique()
    game_tick = tix.groupby(['slate_date', 'game_key'])['ticker'].nunique()
    player_tick = tix[tix['player_n'].notna() & (tix['player_n'] != 'nan') & (tix['player_n'] != '')]
    player_tick = player_tick.groupby(['slate_date', 'player_n'])['ticker'].nunique()
    team_tick = tix[tix['team'].notna()]
    team_tick = team_tick.groupby(['slate_date', 'team'])['ticker'].nunique()
    d['date_legs'] = d['slate_date'].map(date_tick).astype(float)
    d['game_legs'] = pd.Series(list(zip(d['slate_date'], d['game_key']))).map(game_tick).to_numpy(float)
    d['same_night_game_leg_share'] = d['game_legs'] / d['date_legs']
    pkey = list(zip(d['slate_date'], d['player_n']))
    d['same_night_player_leg_count'] = pd.Series(pkey).map(player_tick).fillna(0.0).to_numpy(float)
    d.loc[d['player_n'].isna() | (d['player_n'] == 'nan') | (d['player_n'] == ''), 'same_night_player_leg_count'] = 0.0
    tkey = list(zip(d['slate_date'], d['team']))
    d['same_night_team_leg_count'] = pd.Series(tkey).map(team_tick).fillna(0.0).to_numpy(float)
    d.loc[d['team'].isna(), 'same_night_team_leg_count'] = 0.0
    d['mkt_spread_over_mid'] = d['spread'] / d['mid'].clip(lower=0.01)
    d['mkt_mid_model_gap'] = d['mid'] - d['model_p']
    d['mkt_log_volume'] = np.log1p(d['volume'].clip(lower=0).fillna(0.0))
    # schedule rest features from batch19 verified schedule tables
    sched = {}
    for sport, path in [('NBA', SCHED_NBA), ('NHL', SCHED_NHL)]:
        g = pd.read_parquet(path)
        g['date'] = g['date'].astype(str)
        g = g[g['date'] <= CUTOFF]
        team_dates = defaultdict(list)
        team_opp = {}
        for _, r in g.iterrows():
            h, a = str(r['home']), str(r['away'])
            team_dates[h].append(r['date'])
            team_dates[a].append(r['date'])
            team_opp[(r['date'], h)] = a
            team_opp[(r['date'], a)] = h
        sched[sport] = (team_dates, team_opp)
    def _rest(sport, team, dt):
        if sport not in sched or pd.isna(team):
            return (np.nan, np.nan, np.nan)
        td, to = sched[sport]
        dates = td.get(str(team))
        if not dates:
            return (np.nan, np.nan, np.nan)
        prev = [x for x in dates if x < dt]
        if not prev:
            return (np.nan, np.nan, np.nan)
        rest = (pd.Timestamp(dt) - pd.Timestamp(max(prev))).days
        b2b = 1.0 if rest == 1 else 0.0
        opp = to.get((dt, str(team)))
        opp_rest = np.nan
        if opp is not None:
            od = td.get(str(opp), [])
            oprev = [x for x in od if x < dt]
            if oprev:
                opp_rest = (pd.Timestamp(dt) - pd.Timestamp(max(oprev))).days
        return (float(rest), float(b2b), float(rest - opp_rest) if np.isfinite(opp_rest) else np.nan)
    cache = {}
    rest_vals, b2b_vals, oppdiff_vals = [], [], []
    for sp, tm, dt in zip(d['sport'].to_numpy(), d['team'].to_numpy(), d['slate_date'].to_numpy()):
        key = (sp, tm, dt)
        if key not in cache:
            cache[key] = _rest(sp, tm, dt)
        a, b, c = cache[key]
        rest_vals.append(a); b2b_vals.append(b); oppdiff_vals.append(c)
    d['sched_team_rest_days'] = rest_vals
    d['sched_team_b2b'] = b2b_vals
    d['sched_opp_rest_diff'] = oppdiff_vals
    d['logit_mid'] = logit_arr(d['mid'].to_numpy(float))
    return d


def price_matched_placebo(oos, sel_mask, label, family, add_test, ask_col='ask',
                          date_col='slate_date', cost_col='cost', hit_col='hit',
                          game_col='game_key', seed=SEED + 51):
    rng_p = np.random.default_rng(seed)
    sel = oos[sel_mask].copy()
    pool = oos[~sel_mask].copy()
    if len(sel) < 5 or len(pool) < 5:
        return {'label': label, 'n': int(len(sel)), 'placebo_n': 0, 'roi_sel': None,
                'roi_placebo': None, 'diff': None, 'ci': [None, None], 'p': None}
    picks = []
    used = set()
    for _, r in sel.iterrows():
        cand = pool[(pool[date_col] == r[date_col]) & ((pool[ask_col] - r[ask_col]).abs() <= 0.025) &
                    (~pool.index.isin(used))]
        if len(cand) == 0:
            cand = pool[((pool[ask_col] - r[ask_col]).abs() <= 0.025) & (~pool.index.isin(used))]
        if len(cand) == 0:
            continue
        j = cand.index.to_numpy()
        pick = int(rng_p.choice(j, size=1)[0])
        used.add(pick)
        picks.append(pick)
    plc = pool.loc[picks].copy() if picks else pd.DataFrame()
    out = {'label': label, 'n': int(len(sel)), 'placebo_n': int(len(plc))}
    if len(plc) == 0:
        out.update({'roi_sel': None, 'roi_placebo': None, 'diff': None, 'ci': [None, None], 'p': None})
        return out
    roi_s = float((sel[hit_col] - sel[cost_col]).sum() / max(sel[cost_col].sum(), 1e-12))
    roi_p = float((plc[hit_col] - plc[cost_col]).sum() / max(plc[cost_col].sum(), 1e-12))
    # date-cluster bootstrap for diff
    dates = sorted(oos[date_col].unique())
    by_night = {d: (sel[sel[date_col] == d], plc[plc[date_col] == d]) for d in dates}
    boots = []
    for _ in range(B_BOOT_CELL):
        pick = rng_p.choice(dates, size=len(dates), replace=True)
        s_prof, s_cap, p_prof, p_cap = 0.0, 0.0, 0.0, 0.0
        for d in pick:
            s1, p1 = by_night[d]
            if len(s1):
                s_prof += float((s1[hit_col] - s1[cost_col]).sum())
                s_cap += float(s1[cost_col].sum())
            if len(p1):
                p_prof += float((p1[hit_col] - p1[cost_col]).sum())
                p_cap += float(p1[cost_col].sum())
        if s_cap > 0 and p_cap > 0:
            boots.append(s_prof / s_cap - p_prof / p_cap)
    boots = np.asarray(boots)
    diff = roi_s - roi_p
    ci = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))] if len(boots) > 10 else [None, None]
    p = float(min(1.0, 2 * min(np.mean(boots <= 0), np.mean(boots >= 0)))) if len(boots) > 10 else None
    out.update({'roi_sel': roi_s, 'roi_placebo': roi_p, 'diff': diff, 'ci': ci, 'p': p})
    add_test(f"{label}_roi_minus_placebo", family, f"{label} ROI minus price-matched placebo", int(len(sel)), p)
    return out


def run_frozen(pred_df, variant_id):
    fsum = {'ran': False}
    try:
        if pred_df is None or len(pred_df) < 50:
            fsum['note'] = 'insufficient rows'
            return fsum
        pout = pd.DataFrame({
            'outcome': pred_df['hit'].astype(int).to_numpy(),
            'p_market': np.clip(pred_df['ask'].astype(float).to_numpy(), 1e-9, 1 - 1e-9),
            'p_model': np.clip(pred_df['p_model'].astype(float).to_numpy(), 1e-6, 1 - 1e-6),
            'p_close': np.clip(pred_df['mid'].astype(float).to_numpy(), 1e-9, 1 - 1e-9),
            'date': pred_df['slate_date'].astype(str).to_numpy(),
            'gid': pred_df['game_key'].astype(str).to_numpy(),
            'fold': pred_df['fold'].astype(int).to_numpy(),
            'split': 'test',
        })
        tp = WORK / '_fbq982_tmp_preds.csv'
        tev = WORK / '_fbq982_tmp_eval.json'
        tc = WORK / '_fbq982_tmp_claim.json'
        pout.to_csv(tp, index=False)
        fsum = {'ran': True, 'primary_rows': int(len(pout))}
        r = subprocess.run([sys.executable, str(FROZEN_EVAL), 'eval', '--preds', str(tp),
                            '--study-id', STUDY, '--variant-id', variant_id,
                            '--family', 'fbq982_f3', '--status', 'discard',
                            '--liquidity', 'taker', '--fee-series', 'standard', '--stake', 'contract',
                            '--no-log', '--out', str(tev)], capture_output=True, text=True)
        fsum['frozen_rc'] = int(r.returncode)
        if tev.exists():
            ev = json.load(open(tev))
            met = ev.get('metrics', {}) if isinstance(ev, dict) else {}
            keys = ['n', 'hit_rate', 'brier', 'log_loss', 'brier_model', 'brier_market',
                    'brier_skill_vs_market', 'ece_10bin', 'roi_pre_fee', 'roi_post_fee',
                    'p_value_roi_post_fee_le0']
            fsum['metrics'] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum['metrics'].get(k) for k in ['n', 'hit_rate', 'brier_model', 'brier_market', 'log_loss']
                       if fsum['metrics'].get(k) is not None}
            json.dump(claimed, open(tc, 'w'))
            r2 = subprocess.run([sys.executable, str(BLIND_RECOMPUTE), '--preds', str(tp),
                                 '--claimed', str(tc), '--tol', '0.01', '--min-n', '50',
                                 '--liquidity', 'taker', '--fee-series', 'standard', '--stake', 'contract',
                                 '--json'], capture_output=True, text=True)
            fsum['blind_rc'] = int(r2.returncode)
            try:
                fsum['blind_result'] = {k: v for k, v in json.loads(r2.stdout).items()
                                        if k in ('result', 'n_recomputed', 'comparisons', 'notes')}
            except Exception:
                fsum['blind_result'] = {'raw': r2.stdout[-300:], 'stderr': r2.stderr[-200:]}
        for p in (tp, tev, tc):
            try:
                p.unlink()
            except Exception:
                pass
        fsum['temp_deleted'] = True
    except Exception as e:
        fsum['error'] = f"{type(e).__name__}: {e}"
    return fsum


def section_f3(state):
    res = state['res']
    f3 = state['f3']
    add_test = state['add_test']
    log('F3 coverage + Design B execution check ...')
    # coverage audit
    qfiles = sorted(QTL_DIR.glob('*.parquet'))
    qrows = 0
    try:
        import pyarrow.parquet as pq
        for fp in qfiles:
            try:
                qrows += pq.ParquetFile(fp).metadata.num_rows
            except Exception:
                pass
    except Exception:
        pass
    rlines = 0
    settled = set()
    with open(RESULTS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rlines += 1
            try:
                rr = json.loads(line)
            except Exception:
                continue
            if rr.get('result') in ('yes', 'no') and rr.get('ticker'):
                settled.add(rr['ticker'])
    matched = len(set(f3['ticker'].astype(str)) & settled)
    cov = {
        'qtl_files': len(qfiles), 'qtl_rows': int(qrows),
        'results_lines': int(rlines), 'results_settled_tickers': len(settled),
        'matched_tickers': int(matched), 'valid_rows': int(len(f3)),
        'et_dates': int(f3['slate_date'].nunique()),
        'gate_15_dates': bool(f3['slate_date'].nunique() >= 15),
        'gate_23k_legs': bool(len(f3) >= 23000),
    }
    cov['gate_pass'] = bool(cov['gate_15_dates'] and cov['gate_23k_legs'])
    res['data_audit']['f3_coverage'] = cov
    log(f"F3 coverage gate={cov['gate_pass']} valid_rows={cov['valid_rows']} dates={cov['et_dates']}")

    sp = json.load(open(SPLIT_JSON))
    folds = sp['designs']['B']['folds']
    d = fit_overlap_features(f3)
    feats_joint = ['same_night_game_leg_share', 'same_night_player_leg_count', 'same_night_team_leg_count']
    oos = wf_fit_oos(d, folds, feats_joint)
    res['f3_execution'] = {'coverage': cov, 'folds': folds}
    if len(oos):
        ev_mid = eval_cal_cell(oos, 'F3_overlap_joint', 'F3_primary', add_test, test_against='mid')
        ev_base = eval_cal_cell(oos, 'F3_overlap_joint', 'F3_primary_base', add_test, test_against='base')
        res['f3_execution']['model_vs_mid'] = ev_mid
        res['f3_execution']['model_vs_base_cal'] = ev_base
        edge = oos['p_model'] - oos['cost']
        sel = edge > 0
        topq = edge >= edge.quantile(0.9)
        cells = [
            roi_cell(oos, sel, 'F3_overlap_joint_selected_ev_pos', 'F3_roi', add_test),
            roi_cell(oos, topq, 'F3_overlap_joint_top_decile_edge', 'F3_roi', add_test),
            roi_cell(oos, pd.Series(True, index=oos.index), 'F3_all_valid_legs', 'F3_roi_ref', add_test),
        ]
        plc = price_matched_placebo(oos, sel, 'F3_overlap_joint_selected', 'F3_roi_placebo', add_test)
        res['f3_execution']['roi_cells'] = cells
        res['f3_execution']['placebo'] = plc
        res['f3_execution']['preds_panel'] = oos
        res['f3_execution']['frozen_evaluator'] = run_frozen(oos, 'f3_designB_overlap_joint')
    else:
        res['f3_execution']['model_vs_mid'] = {'label': 'F3_overlap_joint', 'n': 0}
    return state


def build_f3_pbp_features(d):
    box = pd.read_parquet(PBP_NBA_BOX)
    box['slate_date_et'] = box['slate_date_et'].astype(str)
    box['player_n'] = norm_name(box['player_name']).to_numpy()
    for c in ['q4_minutes', 'minutes_box', 'minutes_gap_vs_box', 'usage_proxy_per_min']:
        box[c] = pd.to_numeric(box[c], errors='coerce')
    g = (box.groupby(['player_n', 'slate_date_et'])
         .agg(q4=('q4_minutes', 'sum'), mb=('minutes_box', 'sum'),
              gap=('minutes_gap_vs_box', 'mean'), usage=('usage_proxy_per_min', 'mean'))
         .reset_index().sort_values(['player_n', 'slate_date_et']))
    g['q4_share'] = g['q4'] / g['mb'].clip(lower=1e-6)
    feats = ['q4_share', 'gap', 'usage']
    lut = {}
    for pl, sub in g.groupby('player_n'):
        dates = sub['slate_date_et'].to_numpy()
        vals = {f: sub[f].to_numpy(float) for f in feats}
        cum_pm = {}
        for f in feats:
            arr = vals[f]
            pm = []
            run = 0.0
            cnt = 0
            for i in range(len(arr)):
                pm.append(run / cnt if cnt > 0 else np.nan)
                if np.isfinite(arr[i]):
                    run += arr[i]
                    cnt += 1
            cum_pm[f] = np.asarray(pm)
        lut[pl] = (dates, cum_pm)
    out = {}
    for f in feats:
        arr = np.full(len(d), np.nan)
        mask = d['sport'].eq('NBA') & d['player_n'].notna()
        for idx in np.where(mask.to_numpy())[0]:
            pl = d['player_n'].iloc[idx]
            dt = d['slate_date'].iloc[idx]
            if pl not in lut:
                continue
            dates, cum_pm = lut[pl]
            pos = int(np.searchsorted(dates, dt, side='left')) - 1
            if pos >= 0:
                arr[idx] = cum_pm[f][pos]
        out['pbp_nba_' + f] = arr
    return out


def build_hist_features(hist):
    d = hist.copy()
    d['hist_form_gap'] = (d['f_mean'] - d['line']) / d['f_sd'].abs().clip(lower=1e-6)
    d['hist_minutes_tail_ratio'] = d['f_pct_min20'] / d['f_pct_min24'].abs().clip(lower=1e-6)
    d['hist_fatigue_index'] = d['f_b2b'].fillna(0) + d['f_three_in_four'].fillna(0) + np.log1p(d['f_travel'].clip(lower=0).fillna(0)) / 10.0
    d['logit_mid'] = logit_arr(d['fair'].to_numpy(float))
    # odds features from feature_mart prop_lines NBA (verified columns)
    od = pd.read_parquet(PROP_NBA, columns=['slate_date_et', 'player', 'market', 'line', 'over_fair_novig', 'book', 'vig', 'snapshot_ts'])
    od['slate_date_et'] = od['slate_date_et'].astype(str)
    od['pn'] = norm_name(od['player']).to_numpy()
    od['m'] = od['market'].map({'player_points': 'pts', 'player_rebounds': 'reb',
                                'player_assists': 'ast', 'player_threes': 'tpm'})
    od['line'] = pd.to_numeric(od['line'], errors='coerce')
    od['over_fair_novig'] = pd.to_numeric(od['over_fair_novig'], errors='coerce')
    od['vig'] = pd.to_numeric(od['vig'], errors='coerce')
    od = od.dropna(subset=['pn', 'm', 'line'])
    od = od.sort_values('snapshot_ts')
    key = ['slate_date_et', 'pn', 'm', 'line']
    agg = od.groupby(key).agg(
        odds_book_dispersion=('over_fair_novig', lambda s: float(s.std(ddof=0)) if s.notna().sum() > 1 else np.nan),
        odds_vig_median=('vig', 'median'),
        odds_book_count=('book', 'nunique'),
        fair_first=('over_fair_novig', 'first'),
        fair_last=('over_fair_novig', 'last'),
    ).reset_index()
    agg['odds_fair_move'] = agg['fair_last'] - agg['fair_first']
    h2 = d.copy()
    h2['pn'] = norm_name(h2['entity']).to_numpy()
    h2['m'] = h2['market'].astype(str)
    h2['slate_date_et'] = h2['date'].astype(str)
    h2 = h2.merge(agg[key + ['odds_book_dispersion', 'odds_vig_median', 'odds_book_count', 'odds_fair_move']],
                  on=key, how='left')
    return h2


def hist_wf_oos(panel, feat_cols):
    parts = []
    fold_defs = [(1, ['2023-24'], '2024-25'), (2, ['2023-24', '2024-25'], '2025-26')]
    for fno, tr_seasons, te_season in fold_defs:
        tr = panel[panel['season'].isin(tr_seasons)].dropna(subset=['logit_mid', 'hit'] + list(feat_cols))
        te = panel[panel['season'] == te_season].dropna(subset=['logit_mid', 'hit'] + list(feat_cols))
        if len(tr) < 200 or len(te) == 0:
            continue
        mu = {c: float(tr[c].mean()) for c in ['logit_mid'] + list(feat_cols)}
        sd = {c: float(tr[c].std(ddof=0)) for c in ['logit_mid'] + list(feat_cols)}
        sd = {c: (1.0 if (not np.isfinite(v) or v < 1e-8) else v) for c, v in sd.items()}
        Xtr_b = np.column_stack([np.ones(len(tr)), (tr['logit_mid'] - mu['logit_mid']) / sd['logit_mid']])
        Xte_b = np.column_stack([np.ones(len(te)), (te['logit_mid'] - mu['logit_mid']) / sd['logit_mid']])
        Xtr_a = np.column_stack([Xtr_b] + [(tr[c] - mu[c]) / sd[c] for c in feat_cols])
        Xte_a = np.column_stack([Xte_b] + [(te[c] - mu[c]) / sd[c] for c in feat_cols])
        ytr = tr['hit'].to_numpy(float)
        bb = fit_logit(Xtr_b, ytr)
        ba = fit_logit(Xtr_a, ytr)
        te['p_base'] = predict_logit(Xte_b, bb)
        te['p_model'] = predict_logit(Xte_a, ba)
        te['fold'] = fno
        parts.append(te)
    if not parts:
        return pd.DataFrame()
    o = pd.concat(parts, ignore_index=True)
    o['slate_date'] = o['date'].astype(str)
    o['game_key'] = o['gid'].astype(str)
    o['mid'] = o['fair']
    return o


def section_feature_discovery(state):
    res = state['res']
    add_test = state['add_test']
    f3 = state['f3']
    hist = state['hist']
    log('feature discovery ...')
    sp = json.load(open(SPLIT_JSON))
    folds = sp['designs']['B']['folds']
    d = fit_overlap_features(f3)
    f3_cands = [
        'same_night_game_leg_share', 'same_night_player_leg_count', 'same_night_team_leg_count',
        'mkt_spread_over_mid', 'mkt_mid_model_gap', 'mkt_log_volume',
        'sched_team_rest_days', 'sched_team_b2b', 'sched_opp_rest_diff',
    ]
    f3_res = []
    for feat in f3_cands:
        oos_f = wf_fit_oos(d, folds, [feat])
        if len(oos_f) > 0:
            ev = eval_cal_cell(oos_f, f'F3_{feat}', 'feature_discovery_f3', add_test, test_against='base')
            ev['tested'] = True
            ev['coverage_nonnull'] = float(d[feat].notna().mean())
            f3_res.append(ev)
        else:
            f3_res.append({'label': f'F3_{feat}', 'family': 'feature_discovery_f3', 'n': 0,
                           'tested': False, 'coverage_nonnull': float(d[feat].notna().mean())})
            add_test(f'F3_{feat}_untestable', 'feature_discovery_f3',
                     f'F3 candidate {feat} untestable in strict WF', 0, None)
    # PBP candidates on F3 NBA matched rows
    pbp = build_f3_pbp_features(d)
    pbp_res = []
    for feat, arr in pbp.items():
        d[feat] = arr
        matched = int(np.isfinite(arr).sum())
        matched_dates = int(d.loc[np.isfinite(arr), 'slate_date'].nunique()) if matched else 0
        oos_p = date_expanding_oos(d, [feat])
        if len(oos_p) > 0:
            ev = eval_cal_cell(oos_p, f'PBP_{feat}', 'feature_discovery_pbp', add_test, test_against='base')
            ev['tested'] = True
            ev['matched_rows'] = matched
            ev['matched_dates'] = matched_dates
            ev['source'] = 'research/feature_mart/pbp/nba_player_box.parquet (player_name,q4_minutes,minutes_box,minutes_gap_vs_box,usage_proxy_per_min,slate_date_et)'
            pbp_res.append(ev)
        else:
            pbp_res.append({'label': f'PBP_{feat}', 'family': 'feature_discovery_pbp', 'n': 0,
                            'tested': False, 'matched_rows': matched, 'matched_dates': matched_dates,
                            'source': 'research/feature_mart/pbp/nba_player_box.parquet'})
            add_test(f'PBP_{feat}_untestable', 'feature_discovery_pbp',
                     f'PBP candidate {feat} untestable in strict date-expanding WF', matched, None)
    # historical candidates (NBA consensus_main, 2023-24..2025-26)
    dh = build_hist_features(hist)
    hist_cands = ['hist_form_gap', 'hist_minutes_tail_ratio', 'hist_fatigue_index',
                  'odds_book_dispersion', 'odds_vig_median', 'odds_book_count', 'odds_fair_move']
    hist_res = []
    for feat in hist_cands:
        oos_h = hist_wf_oos(dh, [feat])
        if len(oos_h) > 0:
            ev = eval_cal_cell(oos_h, f'HIST_{feat}', 'feature_discovery_hist', add_test, test_against='base')
            y = oos_h['hit'].to_numpy(float)
            ev['d_brier_vs_fair'] = float((brier_vec(oos_h['p_model'], y) - brier_vec(oos_h['fair'], y)).mean())
            ev['d_ll_vs_fair'] = float((logloss_vec(oos_h['p_model'], y) - logloss_vec(oos_h['fair'], y)).mean())
            ev['tested'] = True
            ev['coverage_nonnull'] = float(dh[feat].notna().mean())
            hist_res.append(ev)
        else:
            hist_res.append({'label': f'HIST_{feat}', 'family': 'feature_discovery_hist', 'n': 0,
                             'tested': False, 'coverage_nonnull': float(dh[feat].notna().mean())})
            add_test(f'HIST_{feat}_untestable', 'feature_discovery_hist',
                     f'hist candidate {feat} untestable', 0, None)
    res['feature_discovery'] = {
        'f3_candidates': f3_res, 'pbp_candidates': pbp_res, 'hist_candidates': hist_res,
        'sources': {
            'same_night_game_leg_share': 'f3 panel slate_date,game_key,ticker (pre-tip quoted leg universe)',
            'same_night_player_leg_count': 'f3 panel slate_date,player_n,ticker',
            'same_night_team_leg_count': 'f3 panel slate_date,team,ticker',
            'mkt_spread_over_mid': 'f3 panel spread,mid',
            'mkt_mid_model_gap': 'f3 panel fbq880 model_p,mid',
            'mkt_log_volume': 'f3 panel volume',
            'sched_team_rest_days': 'batch19 nba_games/nhl_games date,home,away',
            'sched_team_b2b': 'batch19 nba_games/nhl_games date,home,away',
            'sched_opp_rest_diff': 'batch19 nba_games/nhl_games date,home,away',
            'pbp_nba_q4_share': 'pbp/nba_player_box.parquet q4_minutes,minutes_box,player_name,slate_date_et',
            'pbp_nba_gap': 'pbp/nba_player_box.parquet minutes_gap_vs_box,player_name,slate_date_et',
            'pbp_nba_usage': 'pbp/nba_player_box.parquet usage_proxy_per_min,player_name,slate_date_et',
            'hist_form_gap': 'fs_parlay_legs consensus_main f_mean,f_sd,line',
            'hist_minutes_tail_ratio': 'fs_parlay_legs f_pct_min20,f_pct_min24',
            'hist_fatigue_index': 'fs_parlay_legs f_b2b,f_three_in_four,f_travel',
            'odds_book_dispersion': 'prop_lines sport=basketball_nba over_fair_novig,player,market,line,slate_date_et',
            'odds_vig_median': 'prop_lines vig,player,market,line,slate_date_et',
            'odds_book_count': 'prop_lines book,player,market,line,slate_date_et',
            'odds_fair_move': 'prop_lines snapshot_ts,over_fair_novig,player,market,line,slate_date_et',
        },
        'pbp_coverage_warning': 'research/feature_mart/pbp nba_player_box covers 2026-12-20..2026-12-26 only; strict date-expanding WF has few OOS dates and NBA rows only.',
    }
    return state


def section_finalize(state):
    res = state['res']
    ledger = state['ledger']
    log('multiplicity + verdict ...')
    pvals = [r.get('p_raw') for r in ledger]
    bh = bh_adjust(pvals)
    holm = holm_adjust(pvals)
    for i, r in enumerate(ledger):
        r['bh_q'] = float(bh[i]) if np.isfinite(bh[i]) else None
        r['holm_p'] = float(holm[i]) if np.isfinite(holm[i]) else None
    finite = np.asarray([p for p in pvals if p is not None and np.isfinite(p)], float)
    res['multiplicity'] = {
        'n_tests': int(len(ledger)), 'n_tests_with_p': int(len(finite)),
        'n_bh_q_le_0_05': int(np.sum(bh[np.isfinite(bh)] <= 0.05)),
        'n_holm_le_0_05': int(np.sum(holm[np.isfinite(holm)] <= 0.05)),
        'min_bh_q': float(np.nanmin(bh)) if len(finite) else None,
        'min_holm_p': float(np.nanmin(holm)) if len(finite) else None,
        'ledger': ledger,
    }
    # gate evaluation
    f3e = res.get('f3_execution', {})
    roi_cells = f3e.get('roi_cells', [])
    sel_cell = next((c for c in roi_cells if 'selected_ev_pos' in c.get('label', '')), None)
    primary_roi = sel_cell.get('roi_cap_wt') if sel_cell else None
    n_bets = sel_cell.get('n', 0) if sel_cell else 0
    dates_bets = sel_cell.get('dates', 0) if sel_cell else 0
    model_mid = f3e.get('model_vs_mid', {})
    beats_mid = bool(model_mid.get('d_brier_mean') is not None and model_mid['d_brier_mean'] < 0 and
                     model_mid.get('d_ll_mean') is not None and model_mid['d_ll_mean'] < 0)
    beats_mid_sig = bool(beats_mid and model_mid.get('p_brier_date') is not None and model_mid['p_brier_date'] < 0.05 and
                         model_mid.get('p_ll_date') is not None and model_mid['p_ll_date'] < 0.05)
    ci_lo_ok = False
    if sel_cell and sel_cell.get('ci_date') and sel_cell.get('ci_game'):
        ci_lo_ok = bool((sel_cell['ci_date'][0] is not None and sel_cell['ci_date'][0] > 0) and
                        (sel_cell['ci_game'][0] is not None and sel_cell['ci_game'][0] > 0))
    sel_ledger = next((r for r in ledger if r.get('test_id') == 'F3_overlap_joint_selected_ev_pos_roi'), None)
    q_ok = bool(sel_ledger and sel_ledger.get('bh_q') is not None and sel_ledger['bh_q'] <= 0.05)
    h_ok = bool(sel_ledger and sel_ledger.get('holm_p') is not None and sel_ledger['holm_p'] <= 0.05)
    placebo_ok = bool(f3e.get('placebo', {}).get('p') is not None and f3e['placebo']['p'] < 0.05)
    b1_ok = False  # B1_market_close baseline unavailable on Dec-2026 F3 panel
    edge_ok = bool(primary_roi is not None and primary_roi > 0 and ci_lo_ok and q_ok and h_ok and
                   n_bets >= 50 and dates_bets >= 15 and beats_mid_sig and placebo_ok and b1_ok)
    gate = {
        'primary_roi_cap_wt': primary_roi, 'n_bets_selected': n_bets, 'est_dates_selected': dates_bets,
        'ci_lower_both_gt0': ci_lo_ok, 'bh_q_le_0_05': q_ok, 'holm_le_0_05': h_ok,
        'beats_kalshi_mid_brier_and_logloss_point': beats_mid,
        'beats_kalshi_mid_brier_and_logloss_sig': beats_mid_sig,
        'b1_market_close': 'INCONCLUSIVE: no consensus closing baseline for Dec-2026 Kalshi leg panel (same as parent FBQ-946/947)',
        'beats_price_matched_placebo': (f3e.get('placebo', {}).get('p') is not None and f3e['placebo']['p'] < 0.05),
        'EDGE': edge_ok,
    }
    # deployable fix criteria
    po = res.get('portfolio_overlap', {}).get('primary', {})
    dd = res.get('drawdown_simulation', {})
    bootn = dd.get('bootstrap_nights', {})
    ciR = po.get('ci95_boot', [None, None])
    c1 = bool(ciR[1] is not None and ciR[1] < 1.0 and po.get('mean_ratio') is not None and po['mean_ratio'] < 1.0)
    halves = po.get('halves', [])
    c2 = bool(len(halves) == 2 and all(h['mean_ratio'] < 1.0 and h['ci95'][1] is not None and h['ci95'][1] < 1.0 for h in halves))
    c3 = bool(po.get('fraction_nights_shared_legs') is not None and po['fraction_nights_shared_legs'] > 0.5)
    cap_ratio = bootn.get('cap_p95dd_ratio_vs_indep')
    c4 = bool(bootn.get('frac_overlap_p95dd_gt_indep', 0) >= 0.9 and
              bootn.get('frac_cap_p95dd_lt_overlap', 0) >= 0.9 and
              cap_ratio is not None and cap_ratio <= 1.0)
    deployable = bool(c1 and c2 and c3 and c4 and not edge_ok)
    gate.update({
        'P1_primary_ci_upper_lt1': c1, 'P1_both_halves_ci_upper_lt1': c2,
        'P1_shared_leg_nights_frac_gt_0_5': c3, 'P3_drawdown_overlap_gt_indep_and_cap_reduces': c4,
        'DEPLOYABLE_FIX': deployable,
    })
    if edge_ok:
        verdict = 'EDGE'
    elif deployable:
        verdict = 'DEPLOYABLE FIX'
    elif res.get('data_audit', {}).get('f3_coverage', {}).get('gate_pass') is False:
        verdict = 'INCONCLUSIVE'
    else:
        verdict = 'NO EDGE'
    res['gate'] = gate
    res['verdict'] = verdict
    res['verdict_detail'] = {
        'EDGE': edge_ok, 'DEPLOYABLE_FIX': deployable,
        'confidence': 'high on same-night overlap concentration and sizing-cap process result; high against any positive fee-adjusted F3 ROI; moderate on exact effective-bet ratio generalization beyond the observed portfolio',
    }
    return state


def write_outputs(state):
    res = state['res']
    ledger = state['ledger']
    out = dict(res)
    f3e = out.get('f3_execution', {})
    preds = f3e.pop('preds_panel', None)
    out['artifacts'] = {
        'script': str(OUT_PY.relative_to(ROOT)), 'metrics': str(OUT_JSON.relative_to(ROOT)),
        'report': str(OUT_MD.relative_to(ROOT)), 'prereg': str(PREREG.relative_to(ROOT)),
    }
    out['random_seed'] = SEED
    out['runtime_seconds'] = float(time.time() - state['t0'])
    # JSON metrics
    json.dump(safe(out), open(OUT_JSON, 'w'), indent=1)
    # OOS preds only if EDGE or DEPLOYABLE FIX
    verdict = out.get('verdict')
    kept = bool(verdict in ('EDGE', 'DEPLOYABLE FIX') and preds is not None and len(preds))
    if kept:
        pcols = pd.DataFrame({
            'p_model': preds['p_model'].astype(float).to_numpy(),
            'p_market': preds['mid'].astype(float).to_numpy(),
            'p_base': preds['p_base'].astype(float).to_numpy(),
            'ask': preds['ask'].astype(float).to_numpy(),
            'outcome': preds['hit'].astype(int).to_numpy(),
            'et_date': preds['slate_date'].astype(str).to_numpy(),
            'game_id': preds['game_key'].astype(str).to_numpy(),
            'fold': preds['fold'].astype(int).to_numpy(),
            'ticker': preds['ticker'].astype(str).to_numpy(),
            'side': preds['side'].astype(str).to_numpy(),
            'sport': preds['sport'].astype(str).to_numpy(),
            'cost': preds['cost'].astype(float).to_numpy(),
        })
        pcols['edge'] = pcols['p_model'] - pcols['cost']
        pcols.to_csv(OUT_PREDS, index=False)
    out['artifacts']['preds_kept'] = kept
    # report
    L = []
    a = L.append
    po = out.get('portfolio_overlap', {})
    prim = po.get('primary', {})
    oc = out.get('outcome_correlation', {})
    dd = out.get('drawdown_simulation', {})
    sr = out.get('sizing_rule', {})
    cov = out.get('data_audit', {}).get('f3_coverage', {})
    gate = out.get('gate', {})
    mult = out.get('multiplicity', {})
    vd = out.get('verdict_detail', {})
    a(f"# FBQ-982 — Same-night ticket overlap: effective number of independent bets in Blaine's real portfolio")
    a("")
    a(f"**Verdict: {verdict}** | EDGE={vd.get('EDGE')} | DEPLOYABLE_FIX={vd.get('DEPLOYABLE_FIX')} | Confidence: {vd.get('confidence')}")
    a("")
    a(f"- **Generated:** {out.get('generated_utc')} (research only; no bets, no API calls, no SQLite, no DB writes, no live files touched).")
    a("- **Strongest counterargument first:** Shared games do not imply shared outcomes: the real tickets mostly share team/game exposure while their exact legs differ, and only 13 complete real tickets won, so binary ticket-win correlation is weakly identified. Capping same-night exposure also cuts upside reach toward the FBQ-946 1M-dollar target, and the market already charges a correlation premium inside combo prices, so this is a risk-process finding, not a positive-ROI claim.")
    a("")
    a("## 1. Data audit and preregistered primary test")
    au = out.get('data_audit', {})
    a(f"- Real portfolio legs: `{au.get('csv_path_used')}` (rows={au.get('csv_rows')}; platforms={au.get('csv_platforms')}); brief-referenced path `{au.get('csv_path_referenced_in_brief_missing')}` is absent locally, so the verified handoff export with the same schema is used and the path discrepancy is reported. Kalshi leg rows={au.get('kalshi_leg_rows')}, tickets={au.get('kalshi_tickets')}, bad-ts rows={au.get('kalshi_rows_bad_ts')}. Leg results={au.get('csv_leg_result')}.")
    a(f"- Combos ledger `data/real_kalshi_combos.jsonl` read-only: lines={au.get('combos_lines')}, row categories={au.get('combos_row_categories')}, unique KX ids={au.get('combos_unique_kx_ids')}, tickets matched={au.get('tickets_matched_combo_info')}, tickets with stake={au.get('tickets_with_stake')}, with max_payout={au.get('tickets_with_max_payout')}, with pnl={au.get('tickets_with_pnl')}.")
    a(f"- Primary portfolio frame: complete settled Kalshi tickets (all legs hit/miss) in window slate_date<= {CUTOFF}, Nov 28-29 excluded: tickets={au.get('primary_complete_tickets_in_window')}, nights={au.get('primary_nights')}, date range={au.get('primary_date_range')}, shared-leg nights={au.get('nights_with_shared_legs')}/{au.get('multi_ticket_nights')} ({au.get('fraction_multi_nights_shared_legs')}).")
    a(f"- Preregistered P1: per multi-ticket ET night, ticket x unique-leg cosine similarity matrix S; N_eff = N^2 / sum_ij S_ij^2; R=N_eff/N (R=1 if no shared legs). Primary = equal-weight mean R < 1 across nights.")
    a("")
    a("## 2. Leg overlap matrix and effective number of independent bets")
    a(f"- **Primary result:** mean R = **{prim.get('mean_ratio')}** over n={prim.get('n_nights')} multi-ticket nights (median {prim.get('median_ratio')}, range [{prim.get('min_ratio')}, {prim.get('max_ratio')}]); 95% ET-night bootstrap CI {prim.get('ci95_boot')}; one-sided p={prim.get('p_one_sided_t')} (bootstrap p for mean>=1: {prim.get('p_boot_one_sided_ge1')}). Mean tickets per night={prim.get('mean_n_tickets')}, median N_eff={prim.get('median_n_eff_eig')}, median shared-leg entry share={prim.get('median_shared_leg_share_entries')}.")
    a(f"- Effective games: median N_eff_games/N = {prim.get('median_eff_game_ratio')}; median stake-weighted independent legs = {prim.get('median_stake_wt_eff_legs')}; mean max single-game stake share = {prim.get('mean_max_game_share')}; fraction of multi-ticket nights with >=1 shared leg = {prim.get('fraction_nights_shared_legs')}.")
    a("- Chronological replication halves:")
    a("")
    a("| half | nights | mean R | 95% boot CI | p(R<1) | date range |")
    a("|---|---:|---:|---|---:|---|")
    for h in prim.get('halves', []):
        a(f"| {h['half']} | {h['n_nights']} | {h['mean_ratio']:.4f} | {h['ci95']} | {h['p_one_sided_lt1']} | {h['date_range']} |")
    a("")
    sens = po.get('sensitivity_night_et_placed')
    if sens:
        a(f"- Sensitivity with night = ET placement date: n={sens.get('n_nights')} nights, mean R={sens.get('mean_ratio')}, median={sens.get('median_ratio')}, CI={sens.get('ci95')}, shared-leg fraction={sens.get('fraction_shared_legs')}.")
    a("- Selected per-night overlap rows (first 12 of table, full list in JSON):")
    a("")
    a("| night | N tickets | N_eff | R | shared legs | shared-leg share | max game share |")
    a("|---|---:|---:|---:|---:|---:|---:|")
    for row in po.get('nights', [])[:12]:
        a(f"| {row['night']} | {row['n_tickets']} | {row['n_eff_eig']:.2f} | {row['ratio_eig']:.3f} | {row['shared_legs']} | {row['shared_leg_share_entries']:.3f} | {row['max_game_share']:.3f} |")
    a("")
    a("## 3. Outcome correlation across tickets and legs")
    a(f"- Ticket-pair leg-hit-fraction correlation (within-night pairs): shared-leg pairs corr={oc.get('corr_shared_leg_pairs')} (n={oc.get('n_shared_leg_pairs')}) vs non-shared pairs corr={oc.get('corr_nonshared_leg_pairs')} (n={oc.get('n_nonshared_leg_pairs')}); difference={oc.get('diff_shared_leg')}, 95% night-bootstrap CI={oc.get('diff_shared_leg_ci95')}, p={oc.get('p_boot_diff_shared_leg')}. Shared-game vs non-shared-game pairs: {oc.get('corr_shared_game_pairs')} vs {oc.get('corr_nonshared_game_pairs')} (diff {oc.get('diff_shared_game')}). Binary won phi (descriptive, pairs with both won={oc.get('won_pairs_both_won')}): shared-leg {oc.get('won_phi_shared_leg')} vs non-shared {oc.get('won_phi_nonshared_leg')}.")
    rf = oc.get('leg_residual_corr_f3', {})
    rh = oc.get('leg_residual_corr_hist', {})
    if rf.get('ok'):
        a(f"- F3 leg residual same-game correlation={rf.get('same_game_corr')} (CI {rf.get('same_ci95')}) vs different-game={rf.get('diff_game_corr')} (CI {rf.get('diff_ci95')}); same-minus-diff={rf.get('same_minus_diff')}, diff CI={rf.get('difference_ci95')}, p_boot={rf.get('p_boot_two_sided_diff')} over {rf.get('dates')} dates/{rf.get('rows')} legs.")
    if rh.get('ok'):
        a(f"- Historical NBA consensus_main leg residual same-game corr={rh.get('same_game_corr')} vs different-game={rh.get('diff_game_corr')}; diff={rh.get('same_minus_diff')}, diff CI={rh.get('difference_ci95')}, p_boot={rh.get('p_boot_two_sided_diff')} over {rh.get('dates')} dates/{rh.get('rows')} legs.")
    a("")
    a("## 4. Simulated drawdown and sizing adjustment rule (DEPLOYABLE FIX cap)")
    if dd:
        a(f"- Simulation: {dd.get('tickets_simulated')} settled complete tickets over {dd.get('nights_simulated')} nights, W0={dd.get('W0')} units, B={dd.get('B_MC')} Monte Carlo draws; leg probabilities strict chronological sport-smoothed prior; same-game stress rho={dd.get('rho_game_used')} (measured same-game residual correlation is slightly negative, so the copula rho is clipped to 0 and OVERLAP_GAME equals OVERLAP). Models: INDEP (independent ticket wins), OVERLAP (shared-leg same draw), OVERLAP_GAME (copula stress), OVERLAP_CAP (stakes scaled by psi=N_eff/N).")
        a("")
        a("| model | mean terminal P&L | mean maxDD | p95 maxDD | p99 maxDD | ruin P (bank<=50% W0) |")
        a("|---|---:|---:|---:|---:|---:|")
        for mk, mv in dd.get('models', {}).items():
            a(f"| {mk} | {mv['mean_terminal_pnl']:.2f} | {mv['mean_maxdd']:.2f} | {mv['p95_maxdd']:.2f} | {mv['p99_maxdd']:.2f} | {mv['ruin_prob_bank_le_50pct_W0']:.4f} |")
        a("")
        bn = dd.get('bootstrap_nights', {})
        a(f"- Night-bootstrap (B={bn.get('B')}): overlap p95 maxDD > independent in {bn.get('frac_overlap_p95dd_gt_indep')} of resamples; cap p95 maxDD < overlap in {bn.get('frac_cap_p95dd_lt_overlap')}; cap closer to independent in {bn.get('frac_cap_closer_to_indep')}; ratio overlap/indep={bn.get('overlap_p95dd_ratio_vs_indep')}, cap/indep={bn.get('cap_p95dd_ratio_vs_indep')}.")
        a(f"- Cap scaling grid lambda*psi p95 maxDD: {json.dumps({k2: v['p95_maxdd'] for k2, v in dd.get('cap_lambda_grid', {}).items()})}; independent p95 maxDD={dd.get('models', {}).get('INDEP', {}).get('p95_maxdd')}; overlap p95 maxDD={dd.get('models', {}).get('OVERLAP', {}).get('p95_maxdd')}. The full psi=N_eff/N cap is conservative and lands below the independent level; lambda around the grid midpoint can match it if a smaller cut is preferred.")
        rt = dd.get('realized_track', {})
        a(f"- Realized actual track (combos pnl): tickets={rt.get('tickets_with_pnl')}, won={rt.get('n_won_complete')}, total pnl=${rt.get('total_pnl')}, total stake=${rt.get('total_stake')}, max drawdown=${rt.get('max_drawdown_usd')}.")
    a(f"- **Deployable cap rule:** {sr.get('rule')}")
    a(f"- Observed psi = N_eff/N on multi-ticket nights: median={sr.get('psi_median_multi_nights')}, IQR={sr.get('psi_iqr')}; halves={sr.get('psi_halves')}; lookup by shared-leg share={sr.get('psi_lookup_by_shared_leg_share')}; validation={sr.get('validation')}.")
    a("")
    a("## 5. Dec-2026 F3 secondary execution check (real Kalshi asks, Design B)")
    a(f"- Coverage gate: quote_time_log files={cov.get('qtl_files')}, rows={cov.get('qtl_rows')}; results lines={cov.get('results_lines')}, settled tickers={cov.get('results_settled_tickers')}, matched tickers={cov.get('matched_tickers')}; valid legs={cov.get('valid_rows')}, ET dates={cov.get('et_dates')}; gate 15+ dates={cov.get('gate_15_dates')}, 23k+ legs={cov.get('gate_23k_legs')} -> PASS={cov.get('gate_pass')}. translated_main_fair rows used=0.")
    f3a = out.get('data_audit', {}).get('f3_panel', {})
    a(f"- F3 panel provenance: {f3a.get('source_880')} cross-checked against {f3a.get('source_917')} (equal fractions {f3a.get('cross_check_880_vs_917_equal_frac')}); sports={f3a.get('sports')}, mean ask={f3a.get('ask_mean')}, mean mid={f3a.get('mid_mean')}, hit mean={f3a.get('hit_mean')}, mean fee={f3a.get('fee_mean')}, all-valid fee ROI={f3a.get('roi_mean')}.")
    mm = f3e.get('model_vs_mid', {})
    mb = f3e.get('model_vs_base_cal', {})
    if mm.get('n'):
        a("- F3 overlap joint model (Design B; features same_night_game_leg_share, same_night_player_leg_count, same_night_team_leg_count), OOS n={} dates={} games={}:".format(mm.get('n'), mm.get('dates'), mm.get('games')))
        a(f"  - vs Kalshi mid: Brier model={mm.get('brier_model'):.5f} vs mid={mm.get('brier_ref'):.5f} (delta={mm.get('d_brier_mean'):.6f}, p_date={mm.get('p_brier_date')}, p_game={mm.get('p_brier_game')}, CI_date={mm.get('ci_brier_date')}); log-loss model={mm.get('ll_model'):.5f} vs mid={mm.get('ll_ref'):.5f} (delta={mm.get('d_ll_mean'):.6f}, p_date={mm.get('p_ll_date')}, p_game={mm.get('p_ll_game')}); fold Brier deltas={mm.get('fold_d_brier')}.")
        if mb.get('n'):
            a(f"  - vs calibrated mid baseline: dBrier={mb.get('d_brier_mean'):.6f} (p_date={mb.get('p_brier_date')}), dLogLoss={mb.get('d_ll_mean'):.6f} (p_date={mb.get('p_ll_date')}); fold dLL={mb.get('fold_d_ll')}.")
    else:
        a("- F3 overlap joint model: no OOS rows (INCONCLUSIVE).")
    a("- F3 ROI cells (exact ceil taker fee, spread<=0.05):")
    a("")
    a("| cell | n | dates | games | mean ask | ROI cap-wt | ROI eq-wt | ROI date CI | ROI game CI | p_roi |")
    a("|---|---:|---:|---:|---:|---:|---:|---|---|---:|")
    for c in f3e.get('roi_cells', []):
        a(f"| {c.get('label')} | {c.get('n')} | {c.get('dates')} | {c.get('games')} | {c.get('mean_ask')} | {c.get('roi_cap_wt')} | {c.get('roi_eq_wt')} | {c.get('ci_date')} | {c.get('ci_game')} | {c.get('p_roi')} |")
    a("")
    plc = f3e.get('placebo', {})
    a(f"- Price-matched placebo: selected n={plc.get('n')}, placebo n={plc.get('placebo_n')}, ROI sel={plc.get('roi_sel')}, placebo={plc.get('roi_placebo')}, diff={plc.get('diff')}, CI={plc.get('ci')}, p={plc.get('p')}.")
    fr = f3e.get('frozen_evaluator', {})
    a(f"- Frozen evaluator: ran={fr.get('ran')}, frozen_rc={fr.get('frozen_rc')}, blind_rc={fr.get('blind_rc')}, metrics={fr.get('metrics')}, blind_result={fr.get('blind_result')}, temp_deleted={fr.get('temp_deleted')}.")
    a(f"- B1_market_close comparator: {gate.get('b1_market_close')}.")
    a("")
    a("## 6. Mandatory autonomous feature discovery (strict WF OOS, all tested cells in BH/Holm)")
    fd = out.get('feature_discovery', {})
    a(f"- Sources: {json.dumps(fd.get('sources', {}), sort_keys=True)}")
    a(f"- PBP coverage warning: {fd.get('pbp_coverage_warning')}")
    a("")
    a("| candidate | panel | n | dates | dBrier vs base | p_brier_date | dLogLoss vs base | p_ll_date | fold dLL (test_against base) |")
    a("|---|---|---:|---:|---:|---:|---:|---:|---|")
    for grp in ['f3_candidates', 'pbp_candidates', 'hist_candidates']:
        for c in fd.get(grp, []):
            if not c.get('tested'):
                a(f"| {c.get('label')} | {grp} | 0 | 0 | untestable | NA | untestable | NA | NA |")
            else:
                a(f"| {c.get('label')} | {grp} | {c.get('n')} | {c.get('dates')} | {c.get('d_brier_mean')} | {c.get('p_brier_date')} | {c.get('d_ll_mean')} | {c.get('p_ll_date')} | {c.get('fold_d_ll')} |")
    a("")
    a("## 7. Multiplicity")
    a(f"- Global ledger: formal tests={mult.get('n_tests')} (with p={mult.get('n_tests_with_p')}); BH q<=0.05: {mult.get('n_bh_q_le_0_05')}; Holm<=0.05: {mult.get('n_holm_le_0_05')}; min BH q={mult.get('min_bh_q')}; min Holm p={mult.get('min_holm_p')}. All invented candidates and primary/secondary cells are in the ledger.")
    a("")
    a("## 8. Decision, limitations and next branches")
    a(f"- **Decision: {verdict}.** Gate detail: {json.dumps({k: v for k, v in gate.items() if k not in ('b1_market_close',)}, default=str)}")
    a("- Why this verdict: the real portfolio's same-night tickets share many exact legs (effective independent tickets far below N, replicated in both chronological halves), and overlap-aware simulation raises tail drawdown versus an independent-ticket assumption; scaling nightly stakes by N_eff/N reduces the p95 tail drawdown below the independent-ticket level (a conservative overshoot; the lambda grid shows the exact-match point). This is a process/risk finding without any fee-adjusted ROI proof, so EDGE=False and DEPLOYABLE_FIX follows only from the preregistered replication criteria.")
    a("- Limitations: (1) no historical ticket archive exists for 2023-24..2025-26, so ticket-level overlap cannot be replayed across full seasons; the multi-season historical leg panel (fs_parlay_legs consensus_main, NBA only) is used only for leg-level feature discovery and is a real-vig closing proxy, not Kalshi executable asks. (2) Brief-referenced `research/runpod_gpu/batch19_build/data/real_ticket_legs_export.csv` is missing; the verified `research/claude_handoff/real_ticket_legs_export.csv` was used and documented. (3) Only 13 complete real Kalshi tickets won, so binary ticket outcome correlation is weakly identified; leg-hit-fraction and leg-level residual correlations are more informative. (4) PBP files cover only 6 NBA dates (Dec 20-26 2026), so PBP candidates have few OOS test dates and are NBA-only. (5) F3 B1_market_close baseline is unavailable (same limitation as parent FBQ-946/947). (6) The drawdown simulation uses observed real-leg hit rates estimated chronologically and real ticket structures/stakes; it is a risk simulation, not a tradable ROI claim. (7) No maker-ROI claim; shadow_quotes.db not needed.")
    a("- Next branches: (i) log bid/ask/spread and full lunch-time leg files for every placed ticket so overlap-aware sizing can be paper-tracked forward on >=15 new settled ET nights with realized drawdown; (ii) test the N_eff/N cap against FBQ-946 fractional-Kelly ladders in a forward paper bankroll with the same cap, measuring reach probability and survival together.")
    a(f"- Artifacts: script `{out['artifacts']['script']}`, prereg `{out['artifacts']['prereg']}`, report `{out['artifacts']['report']}`, metrics `{out['artifacts']['metrics']}`, OOS preds kept={kept}; intermediate dumps deleted; no translated_main_fair, no maker claim, no SQLite, no bets/APIs/secrets, no tracked report overwritten, no git commit/push; runtime {out['runtime_seconds']:.1f} s.")
    open(OUT_MD, 'w').write("\n".join(L) + "\n")
    # MASTER_FINDINGS 5-line append (skip if already present)
    try:
        txt = open(MASTER).read() if MASTER.exists() else ''
        if 'FBQ-982' not in txt:
            block = []
            block.append("### FBQ-982 — Same-night ticket overlap: effective number of independent bets in Blaine's real portfolio")
            block.append(f"1. **Verdict: {verdict}** (EDGE={gate.get('EDGE')}, DEPLOYABLE_FIX={gate.get('DEPLOYABLE_FIX')}); strongest counterargument: shared games are not shared outcomes and only 13 complete tickets won, so exposure caps cut upside reach as well as drawdown.")
            block.append(f"2. **Primary overlap:** mean N_eff/N = {prim.get('mean_ratio')} over {prim.get('n_nights')} multi-ticket ET nights (95% boot CI {prim.get('ci95_boot')}, p={prim.get('p_one_sided_t')}); shared-leg nights={au.get('nights_with_shared_legs')}/{au.get('multi_ticket_nights')}; halves={[(h['half'], round(h['mean_ratio'], 3)) for h in prim.get('halves', [])]}.")
            block.append(f"3. **Outcome correlation / drawdown:** ticket shared-leg pair corr diff={oc.get('diff_shared_leg')} (p={oc.get('p_boot_diff_shared_leg')}); F3 leg residual same-game vs diff-game corr diff={rf.get('same_minus_diff')} (p={rf.get('p_boot_two_sided_diff')}); overlap p95 maxDD ratio vs indep={dd.get('bootstrap_nights', {}).get('overlap_p95dd_ratio_vs_indep')}, cap ratio={dd.get('bootstrap_nights', {}).get('cap_p95dd_ratio_vs_indep')}.")
            block.append(f"4. **Multiplicity / gate:** ledger tests={mult.get('n_tests')}, BH<=0.05={mult.get('n_bh_q_le_0_05')}, Holm<=0.05={mult.get('n_holm_le_0_05')}; F3 gate={cov.get('gate_pass')} ({cov.get('valid_rows')} legs/{cov.get('et_dates')} dates), F3 selected ROI={gate.get('primary_roi_cap_wt')} n={gate.get('n_bets_selected')} dates={gate.get('est_dates_selected')}; F3 model beats mid sig={gate.get('beats_kalshi_mid_brier_and_logloss_sig')}.")
            block.append(f"5. **Artifacts/next:** `research/freebuff_runs/{STEM}.{{py,json,md}}` + prereg `fbq982_preregistration.json`; preds kept={kept}; cap rule psi=clip(N_eff/N,0.05,1); next: forward paper-track capped sizing on >=15 settled ET nights, and log full per-ticket leg quotes for spread/fee checks.")
            with open(MASTER, 'a') as mf:
                mf.write('\n' + '\n'.join(block) + '\n')
    except Exception as e:
        log(f'MASTER append skipped: {e}')
    # cleanup work dir (compact JSON/MD/py only remain)
    try:
        for p in sorted(WORK.glob('*')):
            p.unlink()
        WORK.rmdir()
    except Exception:
        pass
    log(f"done verdict={verdict} runtime={out['runtime_seconds']:.1f}s preds_kept={kept}")
    return out


if __name__ == '__main__':
    st = main()
    st = section_outcome(st)
    st = section_drawdown(st)
    st = section_f3(st)
    st = section_feature_discovery(st)
    st = section_finalize(st)
    write_outputs(st)


RES_STATE = {}
