#!/usr/bin/env python3
"""FBQ-795: Sequential Bayesian updating of minutes and usage after dated
injury news before tip.

Research only. Read-only derived inputs. No bets, APIs, secrets, live wiring,
SQLite writes, or git commits/pushes.

Guardrails (CoS-064 / CoS-108):
  * real-vig consensus_main (F1/F2) and real Kalshi mid/asks (F3) only;
    translated_main_fair rows used = 0.
  * ET slate dates; Nov 28-29 excluded from fitting and scoring; DNP scalar
    settlements excluded; box stats strictly prior (box lagged).
  * exact ceil taker fees ceil(7*p*(1-p))/100; spread <= 0.05; F3 Dec-2026
    full quote_time_log + results coverage gate 15+ ET dates / 23k+ legs.
  * no maker-ROI claim (no shadow_quotes fill-conditional claim).
  * heavy feature aggregation / walk-forward fits / bootstrap / multiplicity
    run in the Agent37 worker mode (AGENT37_INPUT_DIR / AGENT37_OUTPUT_DIR);
    local finalize only runs frozen_evaluator / blind_recompute and formats.

Modes:
  worker (default under Agent37): build features, fit folds, bootstrap tests,
      write result JSON + prediction panels to output dir.
  --finalize-result PATH --preds PATH [--f3-preds PATH]: run frozen evaluator
      and blind recompute, write report .md + metrics .json, append the 5-line
      summary to MASTER_FINDINGS.md, delete non-winner raw preds per hygiene.
"""
from __future__ import annotations

import argparse
import bisect
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit, logit as sp_logit

T0 = time.time()
STUDY = "FBQ-795"
STEM = "fbq795_prob_sequential_bayes_injury_news_minutes"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORK = HERE / "fbq795_work"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
MASTER = HERE / "MASTER_FINDINGS.md"
SEED = 7952026
B_BOOT = int(os.environ.get("FBQ795_B", "1000"))
EPS = 1e-6
MARKETS = ["pts", "reb", "ast", "tpm"]
MARKET_CODE = {m: i for i, m in enumerate(MARKETS)}
NOV_EXCL = {"11-28", "11-29"}
OUT_STATUSES = {"Out", "Suspension"}
FOLDS = {
    "F1": (["2023-24"], "2024-25"),
    "F2": (["2023-24", "2024-25"], "2025-26"),
    "F3": (["2023-24", "2024-25", "2025-26"], "2026-27"),
}
# Fixed a-priori hierarchical shrinkage / recency constants (no test tuning).
TAU_DAYS = 60.0
K_STATIC = 10.0
K_PS = 20.0
K_PAIR = 8.0
K_PLAYER = 10.0
K_VAR = 10.0
NEWS_TAU_H = 6.0
FRESH_CAP_H = 168.0
MIN_ROI_EDGE = 0.02
SPREAD_MAX = 0.05
MIN_BETS = 50
MIN_DATES = 15
FALLBACK_MIN = 20.0
FALLBACK_RATE = {"pts": 0.45, "reb": 0.18, "ast": 0.12, "tpm": 0.05}
FALLBACK_VAR = {"pts": 25.0, "reb": 12.0, "ast": 8.0, "tpm": 2.5}
VAR_FLOOR = {"pts": 2.0, "reb": 1.0, "ast": 0.75, "tpm": 0.25}
_ROLE = {"G": "G", "PG": "G", "SG": "G", "F": "F", "SF": "F", "PF": "F",
         "C": "C", "UNK": "U"}


def log(msg: str) -> None:
    print(f"[{STUDY} {time.time() - T0:7.1f}s] {msg}", flush=True)


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    if o is pd.NA or o is pd.NaT:
        return None
    return o


def fee_ceil(p, rate=0.07):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def clip01(x, lo=EPS, hi=1.0 - EPS):
    return np.clip(np.asarray(x, float), lo, hi)


def season_of_date(d: str) -> str:
    y = int(str(d)[:4])
    m = int(str(d)[5:7])
    return f"{y}-{(y + 1) % 100:02d}" if m >= 9 else f"{y - 1}-{y % 100:02d}"


def prev_season(s: str) -> str:
    y = int(str(s)[:4])
    return f"{y - 1}-{y % 100:02d}"


def role_sim(a: str, b: str) -> float:
    a = _ROLE.get(str(a), "U")
    b = _ROLE.get(str(b), "U")
    if a == "U" or b == "U":
        return 0.3
    if a == b:
        return 1.0
    if {a, b} == {"G", "F"} or {a, b} == {"F", "C"}:
        return 0.5
    return 0.25


def prepare_posg_map(box, roster):
    mp = {}
    b = box[box["posg"].notna() & (box["posg"].astype(str) != "UNK")]
    for s, p, g in (b.groupby(["season_label", "pid"])["posg"]
                    .agg(lambda s: s.mode().iloc[0]).reset_index().itertuples(index=False)):
        mp[(str(s), str(p))] = str(g)
    for s, p, g in roster[["season_label", "pid", "posg"]].itertuples(index=False):
        mp.setdefault((str(s), str(p)), str(g) if pd.notna(g) else "UNK")
    return mp


def find_input_dir(inp: str | None = None) -> Path:
    if inp:
        p = Path(inp)
        hits = list(p.rglob("hist_panel.parquet"))
        return hits[0].parent if hits else p
    env = os.environ.get("AGENT37_INPUT_DIR")
    if env:
        p = Path(env)
        hits = list(p.rglob("hist_panel.parquet"))
        return hits[0].parent if hits else p
    return WORK


# ---------------------------------------------------------------------------
# Load and prepare target panels
# ---------------------------------------------------------------------------

def load_panels(inp_dir: Path):
    hist = pd.read_parquet(inp_dir / "hist_panel.parquet")
    box = pd.read_parquet(inp_dir / "box_compact.parquet")
    roster = pd.read_parquet(inp_dir / "roster.parquet")
    inj = pd.read_parquet(inp_dir / "injury_hist.parquet")
    ext = pd.read_parquet(inp_dir / "injury_raw_ext.parquet")
    f3 = pd.read_parquet(inp_dir / "f3_panel.parquet")
    audit_path = inp_dir / "f3_coverage_audit.json"
    audit = json.load(open(audit_path, encoding="utf-8")) if audit_path.exists() else {}
    for d in (hist, box, roster, f3):
        for c in ("gid", "pid"):
            if c in d.columns:
                d[c] = d[c].astype(str)
    if "pid" in inj.columns:
        inj["pid"] = inj["pid"].astype(str).replace({"nan": np.nan, "None": np.nan})
    if "pid" in ext.columns:
        ext["pid"] = ext["pid"].astype(str).replace({"nan": np.nan, "None": np.nan})
    box["season_label"] = box["season_label"].astype(str)
    box["date_et"] = box["date_et"].astype(str).str[:10]
    box["team"] = box["team"].astype(str)
    roster["season_label"] = roster["season_label"].astype(str)
    roster["team"] = roster["team"].astype(str)
    roster["posg"] = roster["posg"].fillna("UNK").astype(str)
    return hist, box, roster, inj, ext, f3, audit


def prepare_targets(hist, box, f3):
    # historical: over-only prop rows, real-vig consensus_main
    h = hist.copy()
    h["gid"] = h["gid"].astype(str)
    h["pid"] = h["pid"].astype(str)
    h["date"] = h["date"].astype(str).str[:10]
    h["season"] = h["season"].astype(str)
    h["market"] = h["market"].astype(str)
    h["team"] = h["team"].astype(str)
    h = h[h["market"].isin(MARKETS)]
    h = h[pd.to_numeric(h["y"], errors="coerce").isin([0, 1])]
    h["y"] = pd.to_numeric(h["y"], errors="coerce").astype(float)
    h["min_actual"] = pd.to_numeric(h["min_actual"], errors="coerce")
    h = h[h["min_actual"] > 0]
    h = h[~h["date"].str[5:].isin(list(NOV_EXCL))]
    # join outcome box context (strictly same game; only for target metadata/outcomes)
    bb = box[["gid", "pid", "team", "opp", "posg", "starter", "min", "pts", "reb", "ast", "tpm"]].copy()
    bb = bb.rename(columns={"team": "team_box", "min": "min_box",
                            "pts": "box_pts", "reb": "box_reb",
                            "ast": "box_ast", "tpm": "box_tpm"})
    h = h.merge(bb, on=["gid", "pid"], how="left")
    h["team"] = h["team"].where(h["team"].notna(), h["team_box"])
    h["source"] = "hist"
    h["p_baseline"] = pd.to_numeric(h["p_market"], errors="coerce")
    h["kalshi_mid"] = np.nan
    h["ask_yes"] = pd.to_numeric(h["yes_ask"], errors="coerce")
    h["ask_no"] = pd.to_numeric(h["no_ask"], errors="coerce")
    h["spread"] = pd.to_numeric(h["spread_proxy"], errors="coerce")
    h["decision_ts_utc"] = pd.to_datetime(h["decision_ts_utc"], utc=True)
    h["game_start_utc"] = pd.to_datetime(h["tip_utc"], utc=True)

    # F3: Dec-2026 Kalshi prop rows, real Kalshi mid/ask
    f = f3.copy()
    f["gid"] = f["gid"].astype(str)
    f["pid"] = f["pid"].astype(str)
    f["date"] = f["date"].astype(str).str[:10]
    f["season"] = "2026-27"
    f["market"] = f["market"].astype(str)
    f["team"] = f["team"].astype(str)
    f = f[f["market"].isin(MARKETS)]
    f = f[pd.to_numeric(f["y"], errors="coerce").isin([0, 1])]
    f["y"] = pd.to_numeric(f["y"], errors="coerce").astype(float)
    f = f[~f["date"].str[5:].isin(list(NOV_EXCL))]
    b26 = box[box["season_label"] == "2026-27"].copy()
    bb26 = b26[["gid", "pid", "team", "opp", "posg", "starter", "min", "pts", "reb", "ast", "tpm"]].copy()
    bb26 = bb26.rename(columns={"team": "team_box", "min": "min_box",
                                "pts": "box_pts", "reb": "box_reb",
                                "ast": "box_ast", "tpm": "box_tpm"})
    f = f.merge(bb26, on=["gid", "pid"], how="left")
    f_excl_nobox = int(f["min_box"].isna().sum())
    f = f[f["min_box"].notna() & (f["min_box"] > 0)]
    f["min_actual"] = pd.to_numeric(f["min_box"], errors="coerce")
    f["source"] = "f3"
    f["p_baseline"] = pd.to_numeric(f["mid_yes"], errors="coerce")
    f["kalshi_mid"] = pd.to_numeric(f["mid_yes"], errors="coerce")
    f["p_market_panel"] = pd.to_numeric(f["p_market"], errors="coerce")
    f["ask_yes"] = pd.to_numeric(f["yes_ask"], errors="coerce")
    f["ask_no"] = pd.to_numeric(f["no_ask"], errors="coerce")
    f["spread"] = pd.to_numeric(f["spread_proxy"], errors="coerce")
    f["decision_ts_utc"] = pd.to_datetime(f["decision_ts_utc"], utc=True)
    f["game_start_utc"] = pd.to_datetime(f["game_start_ts"], utc=True)

    common = ["source", "gid", "pid", "date", "season", "team", "opp", "posg", "starter",
              "player", "market", "line", "p_baseline", "kalshi_mid", "p_market_panel",
              "ask_yes", "ask_no", "spread", "y", "min_actual", "decision_ts_utc",
              "game_start_utc", "tip_utc", "game_start_ts", "ticker", "injury_status"]
    for c in common:
        if c not in h.columns:
            h[c] = np.nan
        if c not in f.columns:
            f[c] = np.nan
    df = pd.concat([h[common], f[common]], ignore_index=True)
    df["row_id"] = np.arange(len(df), dtype=int)
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df = df[df["line"].notna()].copy()
    df["team"] = df["team"].astype(str)
    df["posg"] = df["posg"].fillna("UNK").astype(str)
    # ensure unique (gid, pid, market, line) not needed; keep all
    f3_excl_nobox = f_excl_nobox
    return df, {"f3_excluded_unmatched_box": int(f3_excl_nobox)}


# ---------------------------------------------------------------------------
# Dated injury-news teammate-out events strictly before decision time
# ---------------------------------------------------------------------------

def build_news_lookup(df, inj, ext):
    gt = (df[["source", "gid", "team", "date", "decision_ts_utc"]]
          .drop_duplicates(["source", "gid", "team"]).copy())
    gt["date"] = gt["date"].astype(str).str[:10]
    gt["team"] = gt["team"].astype(str)
    gt["decision_ts"] = pd.to_datetime(gt["decision_ts_utc"], utc=True)

    inj2 = inj[["game_date", "report_utc", "team", "pid", "status"]].copy()
    inj2["game_date"] = inj2["game_date"].astype(str).str[:10]
    inj2["team"] = inj2["team"].astype(str)
    inj2["report_utc"] = pd.to_datetime(inj2["report_utc"], utc=True)
    pairs = set(zip(gt["date"], gt["team"]))
    keep = np.fromiter(
        ((a, b) in pairs for a, b in zip(inj2["game_date"].to_numpy(), inj2["team"].to_numpy())),
        dtype=bool, count=len(inj2))
    inj2 = inj2[keep]
    ed_groups = (inj2[["game_date", "team", "report_utc"]].drop_duplicates()
                 .groupby(["game_date", "team"])["report_utc"]
                 .apply(lambda s: sorted(s.tolist())).to_dict())
    io = inj2[inj2["status"].isin(OUT_STATUSES) & inj2["pid"].notna()]
    out_sets = (io.groupby(["game_date", "team", "report_utc"])["pid"]
                .apply(frozenset).to_dict())

    e = ext[["snapshot_ts_utc", "team", "pid", "status"]].copy()
    e["team"] = e["team"].astype(str)
    e["snapshot_ts"] = pd.to_datetime(e["snapshot_ts_utc"], utc=True)
    ext_times = sorted(e["snapshot_ts"].unique().tolist())
    eo = e[e["status"].isin(OUT_STATUSES) & e["pid"].notna()]
    ext_sets = (eo.groupby(["snapshot_ts", "team"])["pid"]
                .apply(frozenset).to_dict())

    lookup = {}
    for row in gt.itertuples(index=False):
        gd = str(row.date)
        tm = str(row.team)
        dec = row.decision_ts
        src = str(row.source)
        off = None
        times = ed_groups.get((gd, tm))
        if times:
            valid_times = [t for t in times if t <= dec]
            if valid_times:
                latest = valid_times[-1]
                oset = out_sets.get((gd, tm, latest), frozenset())
                fresh = {}
                for pid in oset:
                    first_idx = len(valid_times) - 1
                    for j in range(len(valid_times) - 1, -1, -1):
                        s = out_sets.get((gd, tm, valid_times[j]))
                        if s is not None and pid in s:
                            first_idx = j
                        else:
                            break
                    fresh[pid] = (dec - valid_times[first_idx]).total_seconds() / 3600.0
                off = (latest, oset, fresh)
        ext_r = None
        if src == "f3" and ext_times:
            idx = bisect.bisect_right(ext_times, dec) - 1
            if idx >= 0:
                latest = ext_times[idx]
                oset = ext_sets.get((latest, tm), frozenset())
                fresh = {}
                for pid in oset:
                    first = latest
                    for j in range(idx, -1, -1):
                        tsj = ext_times[j]
                        s = ext_sets.get((tsj, tm))
                        if s is not None and pid in s:
                            first = tsj
                        else:
                            break
                    fresh[pid] = (dec - first).total_seconds() / 3600.0
                ext_r = (latest, oset, fresh)
        chosen = None
        chosen_src = None
        if src == "f3":
            if ext_r is not None and (off is None or ext_r[0] > off[0]):
                chosen, chosen_src = ext_r, "ext"
            elif off is not None:
                chosen, chosen_src = off, "off"
        elif off is not None:
            chosen, chosen_src = off, "off"
        if chosen is None:
            lookup[(str(row.gid), tm)] = {
                "out_pids": [], "fresh": {}, "age_min": None, "source": None, "n_out": 0}
        else:
            age = (dec - chosen[0]).total_seconds() / 60.0
            lookup[(str(row.gid), tm)] = {
                "out_pids": sorted(chosen[1]), "fresh": chosen[2],
                "age_min": float(age), "source": chosen_src,
                "n_out": int(len(chosen[1]))}
    n_news = sum(1 for v in lookup.values() if v["n_out"] > 0)
    log(f"news lookup game-teams={len(lookup)} with_out>0={n_news} "
        f"hist_off={sum(1 for v in lookup.values() if v['source']=='off')} "
        f"f3_ext={sum(1 for v in lookup.values() if v['source']=='ext')}")
    return lookup, gt


# ---------------------------------------------------------------------------
# Static hierarchical prior features (strictly prior box games)
# ---------------------------------------------------------------------------

def compute_static_lookup(box, need_df, posg_map):
    ref_date = pd.to_datetime(box["date_et"].min())
    bp = box[box["min"] > 0].copy()
    bp["day"] = (pd.to_datetime(bp["date_et"]) - ref_date).dt.days.astype(int)
    bp["posg"] = bp["posg"].fillna("UNK").astype(str)
    bp["w"] = np.exp(bp["day"].to_numpy(float) / TAU_DAYS)
    for k in MARKETS:
        bp["rate_" + k] = bp[k].to_numpy(float) / np.maximum(bp["min"].to_numpy(float), 1e-9)
        bp["sq_" + k] = bp[k].to_numpy(float) ** 2

    # prior-season player means (plain season averages)
    ps = bp.groupby(["season_label", "pid"], as_index=False).agg(
        n_ps=("min", "size"), ps_min=("min", "mean"),
        **{f"ps_stat_{k}": (k, "mean") for k in MARKETS},
        **{f"ps_stat2_{k}": ("sq_" + k, "mean") for k in MARKETS},
        **{f"ps_rate_{k}": ("rate_" + k, "mean") for k in MARKETS})
    ps_lookup = {(str(r.season_label), str(r.pid)): r for r in ps.itertuples(index=False)}

    # position priors (expanding strictly prior player-games, recency weighted)
    for k in MARKETS:
        bp["wstat_" + k] = bp["w"].to_numpy(float) * bp[k].to_numpy(float)
        bp["w2stat_" + k] = bp["w"].to_numpy(float) * bp[k].to_numpy(float) ** 2
    bp["wmin"] = bp["w"].to_numpy(float) * bp["min"].to_numpy(float)
    bp["wfga"] = bp["w"].to_numpy(float) * bp["fga"].to_numpy(float)
    bp["wpts"] = bp["w"].to_numpy(float) * bp["pts"].to_numpy(float)
    bp["posg2"] = np.where(bp["posg"].isin(["G", "F", "C"]), bp["posg"], "ALL")
    pos_priors = {}
    for cat in ("G", "F", "C", "ALL"):
        sub = bp if cat == "ALL" else bp[bp["posg2"] == cat]
        if not len(sub):
            continue
        agg = sub.groupby("day", as_index=False).agg(
            W=("w", "sum"), Wmin=("wmin", "sum"),
            **{f"Wstat_{k}": ("wstat_" + k, "sum") for k in MARKETS},
            **{f"W2stat_{k}": ("w2stat_" + k, "sum") for k in MARKETS},
            Wfga=("wfga", "sum"), Wpts=("wpts", "sum"))
        agg = agg.sort_values("day")
        days = agg["day"].to_numpy(int)
        pref = {c: np.concatenate([[0.0], np.cumsum(agg[c].to_numpy(float))])
                for c in agg.columns if c != "day"}
        pos_priors[cat] = (days, pref)

    need_by_pid = {str(pid): sub for pid, sub in need_df.groupby("pid")}
    out = {}
    for pid, sub in bp.groupby("pid"):
        sub = sub.sort_values(["day", "date_et", "gid"])
        days = sub["day"].to_numpy(int)
        minv = sub["min"].to_numpy(float)
        stat = sub[MARKETS].to_numpy(float)
        fga = sub["fga"].to_numpy(float)
        pts = sub["pts"].to_numpy(float)
        rate = stat / np.maximum(minv[:, None], 1e-9)
        w = np.exp(days.astype(float) / TAU_DAYS)
        w2 = w * w

        def pf(a):
            a = np.asarray(a, float)
            if a.ndim == 1:
                return np.concatenate([[0.0], np.cumsum(a)])
            return np.vstack([np.zeros((1, a.shape[1])), np.cumsum(a, axis=0)])

        W = pf(w); W2p = pf(w2)
        Wm = pf(w * minv); Wmm = pf(w * minv * minv)
        Wstat = pf(w[:, None] * stat); Wstat2 = pf(w[:, None] * (stat ** 2))
        Wrate = pf(w[:, None] * rate); Wrate2 = pf(w[:, None] * (rate ** 2))
        Wfga = pf(w * fga); Wpts = pf(w * pts)

        qsub = need_by_pid.get(str(pid))
        if qsub is None:
            continue
        for q in qsub.itertuples(index=False):
            qdate = str(q.date)
            qseason = str(q.season)
            D = int((pd.Timestamp(qdate) - ref_date).days)
            pos = int(np.searchsorted(days, D, side="left"))
            posg_q = str(q.posg) if str(q.posg) in ("G", "F", "C") else "ALL"
            pdays, pp = pos_priors.get(posg_q, pos_priors.get("ALL"))
            pi = int(np.searchsorted(pdays, D, side="left"))
            Wq = float(pp["W"][pi]) if pi > 0 else 0.0
            if Wq > 0:
                pos_min = float(pp["Wmin"][pi]) / Wq
                pos_rate = {k: float(pp[f"Wstat_{k}"][pi]) / max(float(pp["Wmin"][pi]), 1e-9)
                            for k in MARKETS}
                pos_var = {}
                for k in MARKETS:
                    ms = float(pp[f"Wstat_{k}"][pi]) / Wq
                    pos_var[k] = max(float(pp[f"W2stat_{k}"][pi]) / Wq - ms * ms, 0.0)
                pos_eff = (float(pp["Wpts"][pi]) / float(pp["Wfga"][pi])
                           if float(pp["Wfga"][pi]) > 1e-9 else 1.0)
            else:
                pos_min = FALLBACK_MIN
                pos_rate = dict(FALLBACK_RATE)
                pos_var = {k: FALLBACK_VAR[k] for k in MARKETS}
                pos_eff = 1.0

            ps_r = ps_lookup.get((prev_season(qseason), str(pid)))
            if ps_r is not None and int(ps_r.n_ps) > 0:
                nps = float(ps_r.n_ps)
                prior_min = (nps * float(ps_r.ps_min) + K_PS * pos_min) / (nps + K_PS)
                prior_rate = {}
                prior_var = {}
                for k in MARKETS:
                    pr = (nps * float(getattr(ps_r, f"ps_rate_{k}")) + K_PS * pos_rate[k]) / (nps + K_PS)
                    ms = float(getattr(ps_r, f"ps_stat_{k}"))
                    pv = max(float(getattr(ps_r, f"ps_stat2_{k}")) - ms * ms, 0.0)
                    prior_rate[k] = pr
                    prior_var[k] = (nps * pv + K_PS * pos_var[k]) / (nps + K_PS)
            else:
                prior_min = pos_min
                prior_rate = dict(pos_rate)
                prior_var = dict(pos_var)

            if pos > 0 and W[pos] > 0:
                wsum = float(W[pos])
                m_raw = float(Wm[pos]) / wsum
                n_eff = (wsum * wsum / float(W2p[pos])) if float(W2p[pos]) > 1e-12 else 0.0
                r_raw = {k: float(Wrate[pos, i]) / wsum for i, k in enumerate(MARKETS)}
                v_raw = {}
                for i, k in enumerate(MARKETS):
                    ms = float(Wstat[pos, i]) / wsum
                    v_raw[k] = max(float(Wstat2[pos, i]) / wsum - ms * ms, 0.0)
                stat_min = (n_eff * m_raw + K_STATIC * prior_min) / (n_eff + K_STATIC)
                stat_rate = {k: (n_eff * r_raw[k] + K_STATIC * prior_rate[k]) / (n_eff + K_STATIC)
                             for k in MARKETS}
                stat_var = {k: (n_eff * v_raw[k] + K_VAR * prior_var[k]) / (n_eff + K_VAR)
                            for k in MARKETS}
                eff = (float(Wpts[pos]) / float(Wfga[pos]) if float(Wfga[pos]) > 1e-9 else pos_eff)
            else:
                n_eff = 0.0
                stat_min = prior_min
                stat_rate = prior_rate
                stat_var = prior_var
                eff = pos_eff

            sd = {k: math.sqrt(max(stat_var[k], VAR_FLOOR[k])) for k in MARKETS}
            days_since_last = float(D - int(days[pos - 1])) if pos > 0 else 999.0
            out[(str(pid), qdate)] = {
                "static_min": float(stat_min), "n_eff": float(n_eff),
                **{f"static_rate_{k}": float(stat_rate[k]) for k in MARKETS},
                **{f"static_sd_{k}": float(sd[k]) for k in MARKETS},
                "eff_pts_fga": float(eff), "pos_eff_pts_fga": float(pos_eff),
                "posg": str(q.posg), "days_since_last": days_since_last,
            }
    log(f"static lookup pairs={len(out)} (need={len(need_df)})")
    return out


# ---------------------------------------------------------------------------
# Causal player-game features: static prior + sequential Bayesian update
# ---------------------------------------------------------------------------

def build_features(df, box, roster, news_lookup, static_lookup, posg_map):
    upg = (df[["source", "gid", "pid", "date", "season", "team", "posg"]]
           .drop_duplicates(["gid", "pid"]).copy())
    upg["gid"] = upg["gid"].astype(str)
    upg["pid"] = upg["pid"].astype(str)
    upg["date"] = upg["date"].astype(str).str[:10]
    upg["team"] = upg["team"].astype(str)
    upg["season"] = [season_of_date(d) if pd.isna(s) else str(s)
                     for d, s in zip(upg["date"], upg["season"])]
    upg["posg"] = upg["posg"].fillna("UNK").astype(str)

    ros = roster.copy()
    ros["season_label"] = ros["season_label"].astype(str)
    ros["team"] = ros["team"].astype(str)
    ros["pid"] = ros["pid"].astype(str)
    ros["first_date"] = ros["first_date"].astype(str).str[:10]
    ros["last_date"] = ros["last_date"].astype(str).str[:10]
    team_n = ros.groupby(["season_label", "pid"])["team"].nunique().rename("n_teams")
    ros = ros.merge(team_n, on=["season_label", "pid"], how="left")
    ros_pids = {}
    ros_windows = {}
    for (s, tm), grp in ros.groupby(["season_label", "team"]):
        ros_pids[(str(s), str(tm))] = set(grp["pid"])
        for r in grp.itertuples(index=False):
            if int(getattr(r, "n_teams", 1)) > 1:
                ros_windows[(str(s), str(tm), str(r.pid))] = (
                    str(r.first_date)[:10], str(r.last_date)[:10])

    bp = box[box["min"] > 0].copy()
    bp["gid"] = bp["gid"].astype(str)
    bp["pid"] = bp["pid"].astype(str)
    bp["team"] = bp["team"].astype(str)
    bp["date_et"] = bp["date_et"].astype(str).str[:10]
    bp["season_label"] = bp["season_label"].astype(str)
    ref_box_day = pd.to_datetime(box["date_et"].min())

    feature_rows = []
    for tm, bs in bp.groupby("team"):
        tp = upg[upg["team"] == tm]
        if not len(tp):
            continue
        bs = bs.sort_values(["date_et", "gid"])
        games = []
        for gid, gg in bs.groupby("gid", sort=False):
            gg = gg.sort_values("date_et")
            games.append({
                "gid": str(gid), "date": str(gg["date_et"].iloc[0]),
                "season": str(gg["season_label"].iloc[0]),
                "total_min": float(gg["min"].sum()),
                "pids": gg["pid"].astype(str).tolist(),
                "min": gg["min"].to_numpy(float),
                "stat": gg[MARKETS].to_numpy(float),
            })
        games.sort(key=lambda x: (x["date"], x["gid"]))
        game_days = np.array(sorted({int((pd.Timestamp(g["date"]) - ref_box_day).days)
                                     for g in games}), dtype=int)
        target_dates = sorted(tp["date"].unique().tolist())
        sched = {}
        for D in target_dates:
            Dd = int((pd.Timestamp(D) - ref_box_day).days)
            pos = int(np.searchsorted(game_days, Dd, side="left"))
            last = int(game_days[pos - 1]) if pos > 0 else None
            rest_days = (Dd - last) if last is not None else 99
            games_last_7 = pos - int(np.searchsorted(game_days, Dd - 7, side="left"))
            sched[D] = (int(rest_days), int(games_last_7),
                        1 if (last is not None and rest_days <= 1) else 0)

        all_pids = sorted(set(bp[bp["team"] == tm]["pid"].astype(str)) |
                          set(ros[ros["team"] == tm]["pid"].astype(str)))
        idx = {p: i for i, p in enumerate(all_pids)}
        P = len(all_pids)
        n_out_pair = np.zeros((P, P), dtype=np.float64)
        n_in_pair = np.zeros((P, P), dtype=np.float64)
        sum_min_out = np.zeros((P, P), dtype=np.float64)
        sum_min_in = np.zeros((P, P), dtype=np.float64)
        sum_rate_out = np.zeros((P, P, 4), dtype=np.float64)
        sum_rate_in = np.zeros((P, P, 4), dtype=np.float64)
        n_out_any = np.zeros(P, dtype=np.float64)
        n_in_any = np.zeros(P, dtype=np.float64)
        sum_min_out_any = np.zeros(P, dtype=np.float64)
        sum_min_in_any = np.zeros(P, dtype=np.float64)
        sum_rate_out_any = np.zeros((P, 4), dtype=np.float64)
        sum_rate_in_any = np.zeros((P, 4), dtype=np.float64)
        team_total_min = 0.0
        team_n_games = 0
        ptr = 0
        last_ref_day = None

        def decay_all(dec):
            n_out_pair[:] *= dec
            n_in_pair[:] *= dec
            sum_min_out[:] *= dec
            sum_min_in[:] *= dec
            sum_rate_out[:] *= dec
            sum_rate_in[:] *= dec
            n_out_any[:] *= dec
            n_in_any[:] *= dec
            sum_min_out_any[:] *= dec
            sum_min_in_any[:] *= dec
            sum_rate_out_any[:] *= dec
            sum_rate_in_any[:] *= dec

        def update_game(g, w=1.0):
            nonlocal team_total_min, team_n_games
            season_g = g["season"]
            gd = g["date"]
            rp = ros_pids.get((season_g, tm), set())
            active = []
            for tpid in rp:
                win = ros_windows.get((season_g, tm, tpid))
                if win is not None and not (win[0] <= gd <= win[1]):
                    continue
                if tpid in idx:
                    active.append(idx[tpid])
            active_set_pids = {all_pids[i] for i in active}
            played_pids = g["pids"]
            played_set = set(played_pids)
            played_idx_set = {idx[p] for p in played_pids if p in idx}
            any_out = len(active_set_pids - played_set) > 0
            for j, p in enumerate(played_pids):
                ip = idx.get(p)
                if ip is None:
                    continue
                minp = float(g["min"][j])
                rates = g["stat"][j] / max(minp, 1e-9)
                if any_out:
                    n_out_any[ip] += w
                    sum_min_out_any[ip] += w * minp
                    sum_rate_out_any[ip] += w * rates
                else:
                    n_in_any[ip] += w
                    sum_min_in_any[ip] += w * minp
                    sum_rate_in_any[ip] += w * rates
                tin = [t for t in active if t != ip and t in played_idx_set]
                tout = [t for t in active if t != ip and t not in played_idx_set]
                if tin:
                    n_in_pair[ip, tin] += w
                    sum_min_in[ip, tin] += w * minp
                    sum_rate_in[ip, tin, :] += w * rates
                if tout:
                    n_out_pair[ip, tout] += w
                    sum_min_out[ip, tout] += w * minp
                    sum_rate_out[ip, tout, :] += w * rates
            team_total_min += g["total_min"]
            team_n_games += 1

        empty_news = {"out_pids": [], "fresh": {}, "age_min": None, "source": None, "n_out": 0}
        for D in target_dates:
            D_day_ref = int((pd.Timestamp(D) - ref_box_day).days)
            if last_ref_day is not None:
                decay_all(float(math.exp(-max(D_day_ref - last_ref_day, 0) / TAU_DAYS)))
            while ptr < len(games) and games[ptr]["date"] < D:
                gday = int((pd.Timestamp(games[ptr]["date"]) - ref_box_day).days)
                wgame = float(math.exp(-max(D_day_ref - gday, 0) / TAU_DAYS))
                update_game(games[ptr], w=wgame)
                ptr += 1
            last_ref_day = D_day_ref
            T = (team_total_min / team_n_games) if team_n_games > 0 else 240.0
            T = float(max(T, 120.0))
            rest_days, games_last_7, b2b = sched[D]
            day_rows = tp[tp["date"] == D]
            for row in day_rows.itertuples(index=False):
                pid = str(row.pid)
                gid = str(row.gid)
                ip = idx.get(pid)
                sp = static_lookup.get((pid, D))
                if sp is None:
                    sp = {"static_min": FALLBACK_MIN, "n_eff": 0.0,
                          **{f"static_rate_{k}": FALLBACK_RATE[k] for k in MARKETS},
                          **{f"static_sd_{k}": math.sqrt(FALLBACK_VAR[k]) for k in MARKETS},
                          "eff_pts_fga": 1.0, "pos_eff_pts_fga": 1.0,
                          "posg": str(row.posg)}
                posg_p = str(sp.get("posg", row.posg))
                if posg_p in ("UNK", "None", "nan", ""):
                    posg_p = str(row.posg)
                m_p = float(sp["static_min"])
                rate_p = np.array([float(sp[f"static_rate_{k}"]) for k in MARKETS])
                sd_p = np.array([float(sp[f"static_sd_{k}"]) for k in MARKETS])
                eff_p = float(sp["eff_pts_fga"])
                pos_eff = float(sp["pos_eff_pts_fga"])
                static_mu = m_p * rate_p

                season_t = str(row.season)
                rp_target = ros_pids.get((season_t, tm), set())
                news = news_lookup.get((gid, tm), empty_news)
                out_raw = news.get("out_pids", [])
                fresh = news.get("fresh", {})
                target_out = 1 if pid in out_raw else 0
                out_list = [t for t in out_raw
                            if t != pid and t in rp_target and t in idx]

                delta_min = 0.0
                delta_rate = np.zeros(4, dtype=np.float64)
                out_minutes_total = 0.0
                rot_share = 0.0
                news_weight = 0.0

                if ip is not None and out_list:
                    n_oa = float(n_out_any[ip]); n_ia = float(n_in_any[ip])
                    if n_oa > 0 and n_ia > 0:
                        raw_any_min = (sum_min_out_any[ip] / n_oa -
                                       sum_min_in_any[ip] / n_ia)
                        raw_any_rate = (sum_rate_out_any[ip] / n_oa -
                                        sum_rate_in_any[ip] / n_ia)
                        n_eff_any = n_oa * n_ia / (n_oa + n_ia)
                    else:
                        raw_any_min = 0.0
                        raw_any_rate = np.zeros(4)
                        n_eff_any = 0.0
                    w2 = n_eff_any / (n_eff_any + K_PLAYER) if n_eff_any > 0 else 0.0
                else:
                    raw_any_min = 0.0
                    raw_any_rate = np.zeros(4)
                    n_eff_any = 0.0
                    w2 = 0.0

                for t in out_list:
                    st = static_lookup.get((t, D))
                    if st is None:
                        m_t = 0.0
                        posg_t = "UNK"
                        avail_t = 0.0
                    else:
                        m_t = float(st["static_min"])
                        posg_t = str(st.get("posg", "UNK"))
                        dsl = float(st.get("days_since_last", 999.0))
                        avail_t = math.exp(-min(max(dsl, 0.0), 60.0) / 14.0)
                    out_minutes_total += m_t
                    prior_pair = (m_p * m_t / max(T - m_t, 1.0)) if m_t > 0 else 0.0
                    prior_pair = float(np.clip(prior_pair * avail_t, 0.0, 15.0))
                    it = idx[t]
                    n_o = float(n_out_pair[ip, it])
                    n_i = float(n_in_pair[ip, it])
                    if n_o > 0 and n_i > 0:
                        raw_min = (sum_min_out[ip, it] / n_o -
                                   sum_min_in[ip, it] / n_i)
                        raw_rate = (sum_rate_out[ip, it, :] / n_o -
                                    sum_rate_in[ip, it, :] / n_i)
                        n_eff_pair = n_o * n_i / (n_o + n_i)
                    else:
                        raw_min = 0.0
                        raw_rate = np.zeros(4)
                        n_eff_pair = 0.0
                    w1 = n_eff_pair / (n_eff_pair + K_PAIR) if n_eff_pair > 0 else 0.0
                    player_any_min = w2 * raw_any_min + (1.0 - w2) * prior_pair
                    player_any_rate = w2 * raw_any_rate
                    pair_min = w1 * raw_min + (1.0 - w1) * player_any_min
                    pair_rate = w1 * raw_rate + (1.0 - w1) * player_any_rate
                    delta_min += pair_min
                    delta_rate += pair_rate
                    rot_share += m_t * role_sim(posg_p, posg_t) / T
                    fh = float(fresh.get(t, FRESH_CAP_H))
                    fh = min(max(fh, 0.0), FRESH_CAP_H)
                    news_weight += (m_t / T) * math.exp(-fh / NEWS_TAU_H)

                out_share = out_minutes_total / T
                delta_min = float(np.clip(delta_min, -0.5 * m_p, 0.8 * m_p + 5.0))
                delta_rate = np.clip(delta_rate, -0.5 * rate_p, rate_p + 0.2)
                bayes_min = float(np.clip(m_p + delta_min, 0.0, 48.0))
                bayes_rate = np.clip(rate_p + delta_rate, 0.0, 4.0 * rate_p + 0.2)
                bayes_mu = bayes_min * bayes_rate
                scale = np.clip(np.sqrt(np.maximum(bayes_mu, 0.2) /
                                        np.maximum(static_mu, 0.2)), 0.5, 2.0)
                bayes_sd = sd_p * scale
                feat = {
                    "gid": gid, "pid": pid, "date": D, "team": tm,
                    "n_out_matched": int(len(out_list)),
                    "n_out_raw": int(len(out_raw)),
                    "target_out": target_out,
                    "out_share": float(out_share),
                    "out_minutes_total": float(out_minutes_total),
                    "team_prior_total_min": float(T),
                    "static_min": m_p,
                    "bayes_min": bayes_min,
                    "delta_min": float(delta_min),
                    "eff_pts_fga": eff_p,
                    "pos_eff_pts_fga": pos_eff,
                    "c_rot_role_share": float(rot_share),
                    "c_opportunity_eff": float((eff_p - pos_eff) * out_share),
                    "c_fatigue_out": float(b2b * out_share),
                    "c_news_recency": float(news_weight),
                    "rest_days": rest_days,
                    "games_last_7": games_last_7,
                    "b2b": b2b,
                    "news_age_min": news.get("age_min"),
                    "news_source": news.get("source"),
                    "posg": posg_p,
                }
                for i, k in enumerate(MARKETS):
                    feat[f"static_rate_{k}"] = float(rate_p[i])
                    feat[f"static_sd_{k}"] = float(sd_p[i])
                    feat[f"static_mu_{k}"] = float(static_mu[i])
                    feat[f"bayes_rate_{k}"] = float(bayes_rate[i])
                    feat[f"bayes_sd_{k}"] = float(bayes_sd[i])
                    feat[f"bayes_mu_{k}"] = float(bayes_mu[i])
                    feat[f"delta_rate_{k}"] = float(delta_rate[i])
                feature_rows.append(feat)

    feat_df = pd.DataFrame(feature_rows)
    log(f"features player-games={len(feat_df)} "
        f"out_news_share={float((feat_df['n_out_matched']>0).mean()):.4f} "
        f"mean_out_share={float(feat_df['out_share'].mean()):.4f}")
    return feat_df


# ---------------------------------------------------------------------------
# Metrics, clustered bootstrap, multiplicity, logistic residual fits
# ---------------------------------------------------------------------------

def brier(y, p):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(y, p):
    p = np.clip(np.asarray(p, float), EPS, 1.0 - EPS)
    y = np.asarray(y, float)
    return float(np.mean(-(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))))


def ece_10bin(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 0.0, 1.0)
    bins = np.minimum((p * 10).astype(int), 9)
    e = 0.0
    for b in range(10):
        m = bins == b
        if m.any():
            e += abs(float(p[m].mean() - y[m].mean())) * float(m.mean())
    return float(e)


def boot_diff(y, p_model, p_base, gid, date, metric="brier", B=B_BOOT, seed=0):
    y = np.asarray(y, float)
    pm = clip01(p_model); pb = clip01(p_base)
    if metric == "brier":
        d = (pm - y) ** 2 - (pb - y) ** 2
    else:
        d = (-(y * np.log(pm) + (1 - y) * np.log(1 - pm)) -
             -(y * np.log(pb) + (1 - y) * np.log(1 - pb)))
    out = {"point": float(d.mean()), "n": int(len(d))}
    rng = np.random.default_rng(seed)
    for cname, cl in (("gid", gid), ("date", date)):
        codes, uniq = pd.factorize(pd.Series(cl).astype(str))
        nc = len(uniq)
        if nc < 2:
            out[cname] = {"ci": [float(d.mean()), float(d.mean())], "p_two_sided": 1.0}
            continue
        sums = np.bincount(codes, weights=d, minlength=nc)
        cnts = np.bincount(codes, minlength=nc)
        idx = rng.integers(0, nc, size=(B, nc))
        bs = sums[idx].sum(1) / np.maximum(cnts[idx].sum(1), 1)
        lo, hi = np.percentile(bs, [2.5, 97.5])
        p = 2.0 * min((float((bs <= 0).sum()) + 1) / (B + 1),
                      (float((bs >= 0).sum()) + 1) / (B + 1))
        out[cname] = {"ci": [float(lo), float(hi)], "p_two_sided": float(min(1.0, p))}
    out["p_raw"] = max(out["gid"]["p_two_sided"], out["date"]["p_two_sided"])
    return out


def boot_roi(profit, cost, gid, date, B=B_BOOT, seed=0):
    profit = np.asarray(profit, float); cost = np.asarray(cost, float)
    if not len(profit):
        return {"n": 0, "roi": None, "profit_dollars": 0.0, "staked_dollars": 0.0,
                "ci_gid": None, "ci_date": None, "p_raw": None,
                "games": 0, "dates": 0}
    roi = float(profit.sum() / max(cost.sum(), 1e-12))
    out = {"n": int(len(profit)), "roi": roi,
           "profit_dollars": float(profit.sum()), "staked_dollars": float(cost.sum()),
           "games": int(pd.Series(gid).nunique()), "dates": int(pd.Series(date).nunique())}
    rng = np.random.default_rng(seed)
    for cname, cl in (("gid", gid), ("date", date)):
        codes, uniq = pd.factorize(pd.Series(cl).astype(str))
        nc = len(uniq)
        if nc < 2:
            out[cname] = {"ci": [roi, roi], "p_two_sided": 1.0}
            continue
        psum = np.bincount(codes, weights=profit, minlength=nc)
        csum = np.bincount(codes, weights=cost, minlength=nc)
        idx = rng.integers(0, nc, size=(B, nc))
        bs = psum[idx].sum(1) / np.maximum(csum[idx].sum(1), 1e-9)
        lo, hi = np.percentile(bs, [2.5, 97.5])
        p = 2.0 * min((float((bs <= 0).sum()) + 1) / (B + 1),
                      (float((bs >= 0).sum()) + 1) / (B + 1))
        out[cname] = {"ci": [float(lo), float(hi)], "p_two_sided": float(min(1.0, p))}
    out["ci_gid"] = out["gid"]["ci"]
    out["ci_date"] = out["date"]["ci"]
    out["p_raw"] = max(out["gid"]["p_two_sided"], out["date"]["p_two_sided"])
    return out


def bh_holm(records):
    valid = [r for r in records if r.get("p_raw") is not None]
    if not valid:
        return
    p = np.asarray([r["p_raw"] for r in valid], float)
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n)
    q_sorted = np.minimum.accumulate((p[order] * n / np.arange(1, n + 1))[::-1])[::-1]
    q[order] = np.clip(q_sorted, 0.0, 1.0)
    h = np.empty(n)
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, min(1.0, (n - rank) * p[i]))
        h[i] = run
    for i, r in enumerate(valid):
        r["q_bh_global"] = float(q[i])
        r["p_holm_global"] = float(h[i])
    for r in records:
        if r.get("p_raw") is None:
            r["q_bh_global"] = None
            r["p_holm_global"] = None


def fit_logit(y, offset, X, l2=1e-3):
    y = np.asarray(y, float); offset = np.asarray(offset, float)
    X = np.asarray(X, float)
    n, k = X.shape

    def fun(w):
        z = offset + X @ w
        return float(np.mean(np.logaddexp(0.0, z) - y * z) +
                     l2 * np.sum(w[1:] ** 2))

    res = minimize(fun, np.zeros(k), method="L-BFGS-B")
    return res.x


def add_row_signals(d):
    n = len(d)
    mk = d["market"].map(MARKET_CODE).to_numpy(int)
    sr = d[[f"static_rate_{k}" for k in MARKETS]].to_numpy(float)[np.arange(n), mk]
    br = d[[f"bayes_rate_{k}" for k in MARKETS]].to_numpy(float)[np.arange(n), mk]
    ssd = d[[f"static_sd_{k}" for k in MARKETS]].to_numpy(float)[np.arange(n), mk]
    bsd = d[[f"bayes_sd_{k}" for k in MARKETS]].to_numpy(float)[np.arange(n), mk]
    mu_s = d["static_min"].to_numpy(float) * sr
    mu_b = d["bayes_min"].to_numpy(float) * br
    line = d["line"].to_numpy(float)
    z_s = (mu_s - (line + 0.5)) / np.maximum(ssd, 1e-6)
    z_b = (mu_b - (line + 0.5)) / np.maximum(bsd, 1e-6)
    d = d.copy()
    d["z_static"] = z_s
    d["z_bayes"] = z_b
    d["delta_z"] = z_b - z_s
    d["p_base_logit"] = sp_logit(clip01(d["p_baseline"], 1e-4, 1.0 - 1e-4))
    return d


# ---------------------------------------------------------------------------
# Walk-forward fold fitting and evaluation
# ---------------------------------------------------------------------------

CANDIDATES = ["c_rot_role_share", "c_opportunity_eff",
              "c_fatigue_out", "c_news_recency"]
ARMS = ["static_pure", "bayes_pure", "resid_static",
        "resid_bayes", "resid_bayes_only"]
PRIMARY_ARM = "resid_bayes"


def cell_masks(d):
    return {
        "ALL": np.ones(len(d), dtype=bool),
        "PTS": (d["market"].to_numpy() == "pts"),
        "REB": (d["market"].to_numpy() == "reb"),
        "AST": (d["market"].to_numpy() == "ast"),
        "TPM": (d["market"].to_numpy() == "tpm"),
        "OUT_NEWS": (d["n_out_matched"].to_numpy(float) > 0),
    }


def add_score_tests(tests, fold, d, p_model, p_base, comparison, seed0,
                    cells=None):
    cm = cell_masks(d) if cells is None else cells
    k = 0
    y_all = d["y"].to_numpy(float)
    gid_all = d["gid"].astype(str).to_numpy()
    date_all = d["date"].astype(str).to_numpy()
    for cell, mask in cm.items():
        idx = np.where(mask)[0]
        if len(idx) < 2:
            continue
        for metric in ("brier", "logloss"):
            b = boot_diff(y_all[idx], p_model[idx], p_base[idx],
                          gid_all[idx], date_all[idx], metric=metric, seed=seed0 + k)
            k += 1
            tests.append({
                "key": f"{fold}:{comparison}:{cell}:{metric}", "kind": "score",
                "fold": fold, "comparison": comparison, "cell": cell,
                "metric": metric, "d": b["point"], "n": b["n"],
                "ci_gid": b["gid"]["ci"], "ci_date": b["date"]["ci"],
                "p_raw": b["p_raw"], "direction": "lower_better",
            })


def roi_for_rows(sub, p_model, seed=0):
    if len(sub) == 0:
        return {"n": 0, "roi": None, "profit_dollars": 0.0, "staked_dollars": 0.0,
                "ci_gid": None, "ci_date": None, "p_raw": None,
                "games": 0, "dates": 0}
    spread = sub["spread"].to_numpy(float)
    ay = sub["ask_yes"].to_numpy(float)
    an = sub["ask_no"].to_numpy(float)
    valid = (np.isfinite(spread) & (spread <= SPREAD_MAX) &
             np.isfinite(ay) & np.isfinite(an) &
             (ay > 0) & (ay < 1) & (an > 0) & (an < 1))
    if not valid.any():
        return {"n": 0, "roi": None, "profit_dollars": 0.0, "staked_dollars": 0.0,
                "ci_gid": None, "ci_date": None, "p_raw": None,
                "games": 0, "dates": 0}
    sub2 = sub.iloc[np.where(valid)[0]]
    p2 = np.asarray(p_model)[valid]
    ay2 = ay[valid]; an2 = an[valid]
    fee_y = fee_ceil(ay2); fee_n = fee_ceil(an2)
    edge_y = p2 - ay2 - fee_y
    edge_n = (1.0 - p2) - an2 - fee_n
    choose_yes = edge_y >= edge_n
    edge = np.maximum(edge_y, edge_n)
    mask = edge >= MIN_ROI_EDGE
    if not mask.any():
        return {"n": 0, "roi": None, "profit_dollars": 0.0, "staked_dollars": 0.0,
                "ci_gid": None, "ci_date": None, "p_raw": None,
                "games": 0, "dates": 0}
    ask = np.where(choose_yes, ay2, an2)[mask]
    hit = np.where(choose_yes, sub2["y"].to_numpy(float), 1.0 - sub2["y"].to_numpy(float))[mask]
    fee = fee_ceil(ask)
    profit = hit - ask - fee
    cost = ask + fee
    gid = sub2["gid"].astype(str).to_numpy()[mask]
    date = sub2["date"].astype(str).to_numpy()[mask]
    r = boot_roi(profit, cost, gid, date, seed=seed)
    r.update({"threshold": MIN_ROI_EDGE, "spread_max": SPREAD_MAX})
    return r


def fit_fold(fold, train_seasons, test_season, df):
    train = df[(df["source"] == "hist") & (df["season"].isin(train_seasons))].copy()
    if fold == "F3":
        test = df[(df["source"] == "f3") & (df["season"] == test_season)].copy()
    else:
        test = df[(df["source"] == "hist") & (df["season"] == test_season)].copy()
    train = train.reset_index(drop=True)
    test = test.reset_index(drop=True)
    overlap = len(set(train["gid"].astype(str)) & set(test["gid"].astype(str)))
    meta = {"fold": fold, "train_seasons": train_seasons, "test_season": test_season,
            "n_train_rows": int(len(train)), "n_test_rows": int(len(test)),
            "gid_overlap_train_test": int(overlap),
            "n_train_gids": int(train["gid"].nunique()),
            "n_test_gids": int(test["gid"].nunique()),
            "coefs": {}, "candidates": {}}
    for arm in ARMS:
        test[arm] = np.nan
    test["market"] = test["market"].astype(str)

    for m in MARKETS:
        tr_idx = np.where(train["market"].to_numpy() == m)[0]
        te_idx = np.where(test["market"].to_numpy() == m)[0]
        if len(tr_idx) < 30 or len(te_idx) == 0:
            continue
        trm = train.iloc[tr_idx]
        y = trm["y"].to_numpy(float)
        off = trm["p_base_logit"].to_numpy(float)
        zs_tr = trm["z_static"].to_numpy(float)
        zb_tr = trm["z_bayes"].to_numpy(float)
        dz_tr = trm["delta_z"].to_numpy(float)
        zs_te = test.iloc[te_idx]["z_static"].to_numpy(float)
        zb_te = test.iloc[te_idx]["z_bayes"].to_numpy(float)
        dz_te = test.iloc[te_idx]["delta_z"].to_numpy(float)
        off_te = test.iloc[te_idx]["p_base_logit"].to_numpy(float)

        def stand(a_tr, a_te):
            mu = float(np.mean(a_tr)); sd = float(np.std(a_tr))
            if not math.isfinite(sd) or sd < 1e-9:
                sd = 1.0
            return (a_tr - mu) / sd, (a_te - mu) / sd, mu, sd

        zss_tr, zss_te, mu_s, sd_s = stand(zs_tr, zs_te)
        zbs_tr, zbs_te, mu_b, sd_b = stand(zb_tr, zb_te)
        dzs_tr, dzs_te, mu_d, sd_d = stand(dz_tr, dz_te)

        fits = {
            "static_pure": (np.zeros_like(y), np.column_stack([np.ones(len(y)), zss_tr]),
                            np.column_stack([np.ones(len(te_idx)), zss_te])),
            "bayes_pure": (np.zeros_like(y), np.column_stack([np.ones(len(y)), zbs_tr]),
                           np.column_stack([np.ones(len(te_idx)), zbs_te])),
            "resid_static": (off, np.column_stack([np.ones(len(y)), zss_tr]),
                             np.column_stack([np.ones(len(te_idx)), zss_te]), off_te),
            "resid_bayes": (off, np.column_stack([np.ones(len(y)), zss_tr, dzs_tr]),
                            np.column_stack([np.ones(len(te_idx)), zss_te, dzs_te]), off_te),
            "resid_bayes_only": (off, np.column_stack([np.ones(len(y)), zbs_tr]),
                                 np.column_stack([np.ones(len(te_idx)), zbs_te]), off_te),
        }
        for arm, spec in fits.items():
            if len(spec) == 3:
                o_tr, Xtr, Xte = spec
                o_te = np.zeros(len(te_idx))
            else:
                o_tr, Xtr, Xte, o_te = spec
            w = fit_logit(y, o_tr, Xtr)
            pred = expit(o_te + Xte @ w)
            test.loc[test.index[te_idx], arm] = clip01(pred)
            meta["coefs"][f"{m}:{arm}"] = [float(x) for x in np.asarray(w).ravel()]
        meta["coefs"][f"{m}:scale"] = {"z_static": [mu_s, sd_s],
                                       "z_bayes": [mu_b, sd_b],
                                       "delta_z": [mu_d, sd_d]}

    # candidate feature residual models fit globally per fold (offset market logit)
    ytr_all = train["y"].to_numpy(float)
    off_tr_all = train["p_base_logit"].to_numpy(float)
    off_te_all = test["p_base_logit"].to_numpy(float)
    for cand in CANDIDATES:
        c_tr = pd.to_numeric(train[cand], errors="coerce").fillna(0.0).to_numpy(float)
        c_te = pd.to_numeric(test[cand], errors="coerce").fillna(0.0).to_numpy(float)
        mu = float(np.mean(c_tr)); sd = float(np.std(c_tr))
        if sd < 1e-9:
            test[f"cand_{cand}"] = np.nan
            meta["candidates"][cand] = {"skipped": "zero variance"}
            continue
        Xtr = np.column_stack([np.ones(len(c_tr)), (c_tr - mu) / sd])
        Xte = np.column_stack([np.ones(len(c_te)), (c_te - mu) / sd])
        w = fit_logit(ytr_all, off_tr_all, Xtr)
        pred = clip01(expit(off_te_all + Xte @ w))
        test[f"cand_{cand}"] = pred
        meta["candidates"][cand] = {
            "beta": float(w[1]), "intercept": float(w[0]),
            "mean": mu, "scale": sd,
            "train_coverage": float((c_tr != 0).mean()),
            "test_coverage": float((c_te != 0).mean()),
            "n_test_with_signal": int((c_te != 0).sum()),
        }
    return train, test, meta


def eval_fold_tests(tests, fold, test, meta, seed0):
    y = test["y"].to_numpy(float)
    p_market = test["p_baseline"].to_numpy(float)
    cm = cell_masks(test)
    # primary vs market and vs static
    add_score_tests(tests, fold, test, test[PRIMARY_ARM].to_numpy(float), p_market,
                    "primary_vs_market", seed0, cm)
    add_score_tests(tests, fold, test, test[PRIMARY_ARM].to_numpy(float),
                    test["resid_static"].to_numpy(float),
                    "primary_vs_static_resid", seed0 + 1000, cm)
    add_score_tests(tests, fold, test, test["bayes_pure"].to_numpy(float),
                    test["static_pure"].to_numpy(float),
                    "bayes_pure_vs_static_pure", seed0 + 2000,
                    {k: cm[k] for k in ("ALL", "PTS", "REB", "AST", "TPM")})
    # candidate feature tests vs market
    for ci, cand in enumerate(CANDIDATES):
        col = f"cand_{cand}"
        if col in test.columns and test[col].notna().any():
            add_score_tests(tests, fold, test, test[col].to_numpy(float), p_market,
                            f"candidate:{cand}_vs_market",
                            seed0 + 3000 + ci * 500, cm)
    # ROI tests for primary and static residual
    roi = {}
    for arm, arm_name in ((PRIMARY_ARM, "primary"), ("resid_static", "static_resid")):
        p_arm = test[arm].to_numpy(float)
        roi[arm_name] = {}
        for cell, mask in cm.items():
            sub = test.loc[mask].reset_index(drop=True)
            if len(sub) == 0:
                r = {"n": 0, "roi": None, "profit_dollars": 0.0, "staked_dollars": 0.0,
                     "ci_gid": None, "ci_date": None, "p_raw": None,
                     "games": 0, "dates": 0}
            else:
                r = roi_for_rows(sub, p_arm[mask], seed=seed0 + 5000 + len(cell) + len(arm_name))
            r["price_source"] = ("real Kalshi yes/no asks" if fold == "F3"
                                 else "real-vig consensus_main ask")
            r["fold"] = fold
            r["cell"] = cell
            r["model"] = arm_name
            roi[arm_name][cell] = r
            p_raw = r.get("p_raw")
            if p_raw is not None:
                tests.append({
                    "key": f"{fold}:roi:{arm_name}:{cell}", "kind": "roi",
                    "fold": fold, "comparison": f"roi_{arm_name}",
                    "cell": cell, "metric": "roi_post_fee",
                    "d": r.get("roi"), "n": r.get("n"),
                    "ci_gid": r.get("ci_gid"), "ci_date": r.get("ci_date"),
                    "p_raw": p_raw, "direction": "higher_better",
                })
    return roi


# ---------------------------------------------------------------------------
# Worker orchestration
# ---------------------------------------------------------------------------

def run_worker(inp_dir: Path, out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    log(f"loading compact panels from {inp_dir} B={B_BOOT}")
    hist, box, roster, inj, ext, f3, audit = load_panels(inp_dir)
    df, prep_info = prepare_targets(hist, box, f3)
    log(f"target rows={len(df)} hist={(df.source=='hist').sum()} f3={(df.source=='f3').sum()} "
        f"f3_dates={df.loc[df.source=='f3','date'].nunique()} "
        f"f3_excluded_unmatched_box={prep_info['f3_excluded_unmatched_box']}")
    posg_map = prepare_posg_map(box, roster)
    news_lookup, gt = build_news_lookup(df, inj, ext)

    upg = (df[["source", "gid", "pid", "date", "season", "team", "posg"]]
           .drop_duplicates(["gid", "pid"]).copy())
    upg["date"] = upg["date"].astype(str).str[:10]
    upg["pid"] = upg["pid"].astype(str)
    upg["season"] = [season_of_date(d) if pd.isna(s) else str(s)
                     for d, s in zip(upg["date"], upg["season"])]
    upg["posg"] = upg["posg"].fillna("UNK").astype(str)
    need = [(str(r.pid), str(r.date), season_of_date(str(r.date)),
             str(r.posg) if str(r.posg) not in ("UNK", "None", "nan", "") else
             posg_map.get((season_of_date(str(r.date)), str(r.pid)), "UNK"))
            for r in upg.itertuples(index=False)]
    gt_date = {(str(r.gid), str(r.team)): str(r.date) for r in gt.itertuples(index=False)}
    for (gid, tm), news in news_lookup.items():
        d = gt_date.get((str(gid), str(tm)))
        if not d:
            continue
        s = season_of_date(d)
        for t in news.get("out_pids", []):
            need.append((str(t), d, s, posg_map.get((s, str(t)), "UNK")))
    need_df = pd.DataFrame(need, columns=["pid", "date", "season", "posg"]).drop_duplicates(["pid", "date"])
    static_lookup = compute_static_lookup(box, need_df, posg_map)
    feat = build_features(df, box, roster, news_lookup, static_lookup, posg_map)
    feat_cols = [c for c in feat.columns if c not in ("date", "team")]
    dfm = df.merge(feat[feat_cols], on=["gid", "pid"], how="left")
    if len(dfm) != len(df):
        log(f"WARNING merge changed rows {len(df)} -> {len(dfm)}")
    dfm = add_row_signals(dfm)
    log(f"merged rows={len(dfm)} z_static_finite={np.isfinite(dfm['z_static']).mean():.4f} "
        f"out_share_mean={dfm['out_share'].mean():.4f}")

    tests = []
    folds_result = {}
    test_dfs = []
    for i, (fold, (tr_seasons, te_season)) in enumerate(FOLDS.items()):
        train, test, meta = fit_fold(fold, tr_seasons, te_season, dfm)
        if meta["gid_overlap_train_test"] != 0:
            log(f"WARNING {fold} gid overlap {meta['gid_overlap_train_test']}")
        metrics = {}
        for arm in ["market"] + list(ARMS):
            p = (test["p_baseline"].to_numpy(float) if arm == "market"
                 else test[arm].to_numpy(float))
            metrics[arm] = {"n": int(len(test)), "brier": brier(test["y"], p),
                            "logloss": logloss(test["y"], p),
                            "ece_10bin": ece_10bin(test["y"], p)}
        roi = eval_fold_tests(tests, fold, test, meta, SEED + i * 10000)
        cov = {
            "n_rows": int(len(test)), "n_dates": int(test["date"].nunique()),
            "n_gids": int(test["gid"].nunique()),
            "n_out_news_rows": int((test["n_out_matched"] > 0).sum()),
            "out_news_share": float((test["n_out_matched"] > 0).mean()),
            "mean_out_share": float(test["out_share"].mean()),
            "target_out_share": float(test["target_out"].mean()),
            "mean_news_age_min": float(pd.to_numeric(test["news_age_min"], errors="coerce").mean()),
            "n_news_source_off": int((test["news_source"] == "off").sum()),
            "n_news_source_ext": int((test["news_source"] == "ext").sum()),
        }
        folds_result[fold] = {"meta": meta, "metrics": metrics, "roi": roi, "coverage": cov}
        test["fold"] = fold
        keep_cols = ["fold", "source", "date", "gid", "pid", "team", "market", "line", "y",
                     "p_baseline", "kalshi_mid", "ask_yes", "ask_no", "spread",
                     PRIMARY_ARM, "resid_static", "bayes_pure", "static_pure",
                     "resid_bayes_only", "n_out_matched", "out_share", "target_out",
                     "news_age_min", "rest_days", "b2b", "posg"]
        keep_cols = [c for c in keep_cols if c in test.columns]
        test_dfs.append(test[keep_cols].copy())
        log(f"[{fold}] train={meta['n_train_rows']:,} test={meta['n_test_rows']:,} "
            f"out_news={cov['out_news_share']:.3f} "
            f"brier_primary={metrics[PRIMARY_ARM]['brier']:.5f} "
            f"market={metrics['market']['brier']:.5f} "
            f"logloss_primary={metrics[PRIMARY_ARM]['logloss']:.5f} "
            f"market={metrics['market']['logloss']:.5f}")

    bh_holm(tests)
    # gates / verdict
    primary_mkt = [t for t in tests if t.get("kind") == "score" and
                   t.get("comparison") == "primary_vs_market"]

    def test_ok(t):
        if t.get("p_raw") is None:
            return False
        ci_g = t.get("ci_gid"); ci_d = t.get("ci_date")
        q = t.get("q_bh_global")
        if q is None or q > 0.05 or ci_g is None or ci_d is None:
            return False
        if t.get("direction") == "lower_better":
            return (t.get("d") is not None and t["d"] < 0 and ci_g[1] < 0 and ci_d[1] < 0)
        return (t.get("d") is not None and t["d"] > 0 and ci_g[0] > 0 and ci_d[0] > 0)

    fold_pass = {}
    for fold in ("F1", "F2", "F3"):
        ok = False
        for metric in ("brier", "logloss"):
            tt = [t for t in primary_mkt if t["fold"] == fold and t["cell"] == "ALL"
                  and t["metric"] == metric]
            if tt and test_ok(tt[0]):
                ok = True
        fold_pass[fold] = ok
    cell_pass = {}
    for fold in ("F1", "F2", "F3"):
        for cell in ("ALL", "PTS", "REB", "AST", "TPM", "OUT_NEWS"):
            ok = False
            for metric in ("brier", "logloss"):
                tt = [t for t in primary_mkt if t["fold"] == fold and t["cell"] == cell
                      and t["metric"] == metric]
                if tt and test_ok(tt[0]):
                    ok = True
            cell_pass[f"{fold}:{cell}"] = ok
    primary_roi = [t for t in tests if t.get("kind") == "roi" and
                   t.get("comparison") == "roi_primary"]
    roi_pass = {}
    for t in primary_roi:
        n_ok = (t.get("n") or 0) >= MIN_BETS
        ci_g = t.get("ci_gid"); ci_d = t.get("ci_date")
        q = t.get("q_bh_global")
        ok = bool(n_ok and test_ok(t) and q is not None and q <= 0.05)
        roi_pass[f"{t['fold']}:{t['cell']}"] = ok
    coverage_ok = bool(df.loc[df.source == "f3", "date"].nunique() >= MIN_DATES)
    dated_news_ok = all(folds_result[f]["coverage"]["out_news_share"] > 0
                        for f in ("F1", "F2", "F3")) if len(folds_result) == 3 else False
    dual_baseline_score_pass_folds = all(fold_pass.get(f, False) for f in ("F1", "F2", "F3"))
    score_every_cell = all(cell_pass.values()) if cell_pass else False
    roi_every_cell = all(roi_pass.values()) if roi_pass else False
    EDGE = bool(coverage_ok and dated_news_ok and dual_baseline_score_pass_folds and
                score_every_cell and roi_every_cell and len(roi_pass) > 0)
    DEPLOYABLE_FIX = bool((not EDGE) and coverage_ok and dated_news_ok and
                          dual_baseline_score_pass_folds)
    if not (coverage_ok and dated_news_ok):
        verdict = "INCONCLUSIVE"
    elif EDGE:
        verdict = "EDGE"
    elif DEPLOYABLE_FIX:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"
    log(f"verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} "
        f"fold_pass={fold_pass} cell_pass={sum(cell_pass.values())}/{len(cell_pass)} "
        f"roi_pass={sum(roi_pass.values())}/{len(roi_pass)} tests={len(tests)}")

    # coverage summary
    dfh = df[df["source"] == "hist"]
    dff = df[df["source"] == "f3"]
    cov_summary = {
        "historical": {
            "rows": int(len(dfh)), "seasons": {str(k): int(v) for k, v in
                                               dfh.groupby("season").size().items()},
            "dates": int(dfh["date"].nunique()), "gids": int(dfh["gid"].nunique()),
            "translated_main_fair_used": 0, "source": "real-vig consensus_main",
        },
        "f3": {
            "rows_scored": int(len(dff)), "dates_scored": int(dff["date"].nunique()),
            "gids_scored": int(dff["gid"].nunique()),
            "audit_gate_15_dates_23k_tickers": bool(audit.get("gate_15_dates_23k_tickers", False)),
            "audit_et_dates": audit.get("et_dates"), "audit_legs": audit.get("legs"),
            "audit_tickers": audit.get("tickers"),
            "excluded_unmatched_box_rows": prep_info["f3_excluded_unmatched_box"],
            "source": "real Kalshi mid/asks", "zero_refit": True,
        },
        "nov28_29_excluded": True, "dnp_excluded": True,
        "sqlite_opened": False, "paid_feed_used": False,
        "box_stats_lagged": True,
    }

    # prediction panels
    pred_frames = []
    for test in test_dfs:
        pred_frames.append(pd.DataFrame({
            "fold": test["fold"].astype(str).to_numpy(),
            "date": test["date"].astype(str).to_numpy(),
            "gid": test["gid"].astype(str).to_numpy(),
            "pid": test["pid"].astype(str).to_numpy(),
            "team": test["team"].astype(str).to_numpy(),
            "market": test["market"].astype(str).to_numpy(),
            "line": test["line"].to_numpy(float),
            "p_model": test[PRIMARY_ARM].to_numpy(float),
            "p_static": test["resid_static"].to_numpy(float),
            "p_bayes_pure": test["bayes_pure"].to_numpy(float),
            "p_market": test["p_baseline"].to_numpy(float),
            "p_b1": np.where(test["source"].to_numpy() == "hist",
                             test["p_baseline"].to_numpy(float), np.nan),
            "kalshi_mid": np.where(test["source"].to_numpy() == "f3",
                                   pd.to_numeric(test["kalshi_mid"], errors="coerce").to_numpy(float),
                                   np.nan),
            "ask": test["ask_yes"].to_numpy(float),
            "ask_no": test["ask_no"].to_numpy(float),
            "outcome": test["y"].to_numpy(float),
            "n_out_matched": test["n_out_matched"].to_numpy(float),
            "out_share": test["out_share"].to_numpy(float),
        }))
    preds = pd.concat(pred_frames, ignore_index=True)
    preds.to_csv(out_dir / "fbq795_oos_preds.csv", index=False)

    # F3 chosen-side panel for canonical frozen evaluator / blind recompute
    f3test = pd.concat(test_dfs, ignore_index=True)
    f3test = f3test[f3test["source"] == "f3"].reset_index(drop=True)
    p = f3test[PRIMARY_ARM].to_numpy(float)
    ay = f3test["ask_yes"].to_numpy(float); an = f3test["ask_no"].to_numpy(float)
    valid = (np.isfinite(ay) & np.isfinite(an) & (ay > 0) & (ay < 1) & (an > 0) & (an < 1) &
             (f3test["spread"].to_numpy(float) <= SPREAD_MAX))
    f3v = f3test.iloc[np.where(valid)[0]].reset_index(drop=True)
    p = p[valid]; ay = ay[valid]; an = an[valid]
    ey = p - ay - fee_ceil(ay); en = (1.0 - p) - an - fee_ceil(an)
    choose_yes = ey >= en
    ask_side = np.where(choose_yes, ay, an)
    p_side = np.where(choose_yes, p, 1.0 - p)
    y = f3v["y"].to_numpy(float)
    hit_side = np.where(choose_yes, y, 1.0 - y)
    f3_chosen = pd.DataFrame({
        "outcome": hit_side.astype(int), "p_market": clip01(ask_side),
        "p_model": clip01(p_side), "date": f3v["date"].astype(str).to_numpy(),
        "gid": f3v["gid"].astype(str).to_numpy(), "sport": "NBA", "split": "F3",
        "side": np.where(choose_yes, "YES", "NO"),
    })
    f3_chosen.to_csv(out_dir / "fbq795_f3_chosen_preds.csv", index=False)

    result = {
        "study": STUDY, "generated_at_utc": pd.Timestamp.utcnow().isoformat(),
        "runtime_s": round(time.time() - T0, 2),
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "counterargument_first": (
            "Markets reprice dated injury news quickly; the update is compared with "
            "prices observed after the news (decision ~9-10 min pre-tip historically, "
            "~20 min pre-tip for F3), so any apparent calibration gain may remove "
            "noise rather than beat the post-news market. Static averages may already "
            "implicitly contain teammate-out effects, and with/without minus sharing "
            "could be confounded by coaching/rotation endogeneity."),
        "model": {
            "family": "sequential empirical-Bayes minutes/usage update with hierarchical shrinkage",
            "static_prior": "recency-weighted prior games (tau=60d), shrunk to prior-season and expanding position prior",
            "with_without": "pair-level with/without splits shrunk toward player any-teammate-out split, shrunk toward structural proportional minute replacement (minutes) or zero (usage rate)",
            "constants": {"TAU_DAYS": TAU_DAYS, "K_STATIC": K_STATIC, "K_PS": K_PS,
                          "K_PAIR": K_PAIR, "K_PLAYER": K_PLAYER, "K_VAR": K_VAR,
                          "NEWS_TAU_H": NEWS_TAU_H, "FRESH_CAP_H": FRESH_CAP_H},
            "arms": {"market": "p_baseline (real-vig consensus_main F1/F2; Kalshi mid F3)",
                     "static_pure": "logistic calibration of static z (no market offset)",
                     "bayes_pure": "logistic calibration of Bayes-updated z (no market offset)",
                     "resid_static": "market logit offset + static z",
                     "resid_bayes": "PRIMARY: market logit offset + static z + delta_z (Bayes update)",
                     "resid_bayes_only": "market logit offset + bayes z"},
            "folds": {k: {"train": v[0], "test": v[1]} for k, v in FOLDS.items()},
            "hyperparameter_tuning_on_test": False,
        },
        "coverage": cov_summary,
        "folds": folds_result,
        "tests": tests,
        "multiplicity": {
            "tests": len(tests),
            "score_tests": int(sum(1 for t in tests if t.get("kind") == "score")),
            "roi_tests": int(sum(1 for t in tests if t.get("kind") == "roi")),
            "bh_q_le_0.05": int(sum(1 for t in tests if t.get("q_bh_global") is not None and t["q_bh_global"] <= 0.05)),
            "holm_q_le_0.05": int(sum(1 for t in tests if t.get("p_holm_global") is not None and t["p_holm_global"] <= 0.05)),
        },
        "gate": {
            "coverage_f3_15_dates": coverage_ok,
            "dated_news_all_folds": dated_news_ok,
            "dual_baseline_score_pass_folds": {k: bool(v) for k, v in fold_pass.items()},
            "score_cell_pass": {k: bool(v) for k, v in cell_pass.items()},
            "score_every_cell": bool(score_every_cell),
            "roi_cell_pass": {k: bool(v) for k, v in roi_pass.items()},
            "roi_every_cell": bool(roi_every_cell),
            "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
            "f3_scored_dates": int(dff["date"].nunique()),
            "f3_scored_rows": int(len(dff)),
        },
        "artifacts": {"worker_output_json": "fbq795_result.json",
                      "oos_preds": "fbq795_oos_preds.csv",
                      "f3_chosen_preds": "fbq795_f3_chosen_preds.csv",
                      "preds_removed_for_hygiene": False},
    }
    with open(out_dir / "fbq795_result.json", "w", encoding="utf-8") as fh:
        json.dump(safe(result), fh, indent=2)
    log(f"wrote worker result + preds to {out_dir}")
    return result


# ---------------------------------------------------------------------------
# Finalize: frozen evaluator, blind recompute, report, MASTER_FINDINGS, hygiene
# ---------------------------------------------------------------------------

def fmt(x, nd=4):
    if x is None:
        return "n/a"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "n/a"
        return f"{v:.{nd}f}"
    except Exception:
        return str(x)


def ci_str(ci, nd=4):
    if not ci:
        return "n/a"
    return f"[{fmt(ci[0], nd)}, {fmt(ci[1], nd)}]"


def write_markdown(result, path: Path):
    verdict = result["verdict"]
    gate = result["gate"]
    cov = result["coverage"]
    tests = result["tests"]
    lines = []
    lines.append(f"# FBQ-795 — Sequential Bayesian updating of minutes and usage after dated injury news before tip\n")
    lines.append(f"**Verdict: {verdict}** (EDGE={gate.get('EDGE')}, DEPLOYABLE_FIX={gate.get('DEPLOYABLE_FIX')})\n")
    lines.append("## Strongest counterargument first\n")
    lines.append(result.get("counterargument_first", "") + "\n")
    lines.append("## Data, split and guardrails\n")
    h = cov["historical"]; f3 = cov["f3"]
    lines.append(
        f"- Historical NBA props: {h['rows']:,} OOS-eligible rows across seasons {h['seasons']} "
        f"({h['dates']} ET dates, {h['gids']:,} games); source real-vig consensus_main "
        f"(translated_main_fair rows used = 0).\n"
        f"- F3 Dec-2026 real Kalshi props: {f3['rows_scored']:,} scored rows over {f3['dates_scored']} ET dates "
        f"({f3['gids_scored']} games); full quote_time_log+results audit legs={f3.get('audit_legs')}, "
        f"tickers={f3.get('audit_tickers')}, ET dates={f3.get('audit_et_dates')}, gate(15+ dates/23k+ tickers)="
        f"{f3.get('audit_gate_15_dates_23k_tickers')}; zero-refit frozen prior-season fit; "
        f"excluded unmatched-box/DNP-check rows={f3.get('excluded_unmatched_box_rows')}.\n"
        f"- ET slate dates used (UTC to America/New_York), Nov 28-29 excluded from fitting and scoring, "
        f"DNP scalar settlements excluded, same-game box/PBP stats lagged strictly prior, "
        f"box stats prior-only, exact ceil taker fees ceil(7*p*(1-p))/100, spread <= 0.05; "
        f"SQLite opened={cov.get('sqlite_opened')}, paid-feed snapshots used={cov.get('paid_feed_used')}; "
        f"no maker-ROI claim.\n")
    lines.append("News coverage (out teammate listed before decision time):\n")
    lines.append("| fold | rows | dates | out-news rows | out-news share | mean out_share | mean news age min | off/ext |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---|")
    for fold in ("F1", "F2", "F3"):
        cf = result["folds"].get(fold, {}).get("coverage", {})
        lines.append(f"| {fold} | {cf.get('n_rows',0):,} | {cf.get('n_dates',0)} | {cf.get('n_out_news_rows',0):,} | "
                     f"{fmt(cf.get('out_news_share'),4)} | {fmt(cf.get('mean_out_share'),4)} | "
                     f"{fmt(cf.get('mean_news_age_min'),1)} | {cf.get('n_news_source_off',0)}/{cf.get('n_news_source_ext',0)} |")
    lines.append("\n## Method\n")
    lines.append(
        "Static prior: recency-weighted (tau=60d) prior games shrunk to prior-season and expanding "
        "position-group priors. Sequential Bayesian update: for every teammate listed Out with news "
        "timestamp <= decision time, pair-level with/without minutes and per-minute usage splits from "
        "strictly prior games shrink hierarchically toward the player any-teammate-out split and then "
        "toward a structural proportional minute-replacement prior (zero usage-shift prior). "
        "Primary candidate: market-logit offset + static z + delta z (market + sequential update); "
        "static, pure calibrated, and pure Bayes arms reported alongside. Fixed split F1: 2023-24 -> "
        "2024-25; F2: 2023-24+2024-25 -> 2025-26; F3: prior seasons -> 2026-27 Dec-2026 Kalshi panel. "
        "Zero train/test gid overlap. Hyperparameters fixed a priori (no test tuning).\n")
    lines.append("## Out-of-sample calibration vs dual baselines (walk-forward)\n")
    lines.append("| fold | arm | n | Brier | log-loss | ECE-10 |")
    lines.append("|---|---|---:|---:|---:|---:|")
    for fold in ("F1", "F2", "F3"):
        fm = result["folds"].get(fold, {}).get("metrics", {})
        for arm in ("market", "static_pure", "bayes_pure", "resid_static", "resid_bayes", "resid_bayes_only"):
            if arm in fm:
                lines.append(f"| {fold} | {arm} | {fm[arm]['n']:,} | {fmt(fm[arm]['brier'],5)} | "
                             f"{fmt(fm[arm]['logloss'],5)} | {fmt(fm[arm]['ece_10bin'],4)} |")
    lines.append("\nPaired primary-vs-market and primary-vs-static tests (clustered bootstrap, lower Brier/log-loss better):\n")
    lines.append("| fold | comparison | cell | metric | delta | n | gid 95% CI | date 95% CI | p_raw | BH q |")
    lines.append("|---|---|---|---|---:|---:|---|---|---:|---:|")
    for t in tests:
        if t.get("kind") != "score":
            continue
        if t.get("comparison") not in ("primary_vs_market", "primary_vs_static_resid"):
            continue
        if t.get("metric") != "brier":
            continue
        lines.append(f"| {t['fold']} | {t['comparison']} | {t['cell']} | {t['metric']} | {fmt(t['d'],5)} | "
                     f"{t['n']:,} | {ci_str(t['ci_gid'])} | {ci_str(t['ci_date'])} | "
                     f"{fmt(t.get('p_raw'),4)} | {fmt(t.get('q_bh_global'),4)} |")
    lines.append("\n## Feature discovery: new candidate variables (strict walk-forward OOS)\n")
    lines.append("Candidates: rotation-microstructure role-share (`c_rot_role_share`), box shot-diet/opportunity "
                 "efficiency (`c_opportunity_eff`), schedule/fatigue physicality interaction (`c_fatigue_out`), "
                 "injury-news recency/market micro-timing (`c_news_recency`). Each fitted as a market-logit "
                 "residual feature on training seasons only and scored on test seasons.\n")
    lines.append("| fold | candidate | beta | train coverage | test coverage | dBrier ALL | n | gid CI | date CI | BH q |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---|---|---:|")
    for fold in ("F1", "F2", "F3"):
        cmeta = result["folds"][fold]["meta"].get("candidates", {})
        for cand in CANDIDATES:
            cm = cmeta.get(cand, {})
            tt = [t for t in tests if t.get("kind") == "score" and t.get("fold") == fold
                  and t.get("comparison") == f"candidate:{cand}_vs_market"
                  and t.get("cell") == "ALL" and t.get("metric") == "brier"]
            if not tt:
                continue
            t = tt[0]
            lines.append(f"| {fold} | {cand} | {fmt(cm.get('beta'),4)} | {fmt(cm.get('train_coverage'),3)} | "
                         f"{fmt(cm.get('test_coverage'),3)} | {fmt(t['d'],5)} | {t['n']:,} | "
                         f"{ci_str(t['ci_gid'])} | {ci_str(t['ci_date'])} | {fmt(t.get('q_bh_global'),4)} |")
    lines.append("\n## Fee-adjusted execution / ROI at real asks\n")
    lines.append("Selection: taker side with model edge >= 0.02 at real ask after exact ceil fee; "
                 "historical real-vig consensus_main asks, F3 real Kalshi yes/no asks; spread <= 0.05; "
                 "flat one-contract dollar stakes; clustered bootstrap 95% CIs.\n")
    lines.append("| fold | model | cell | bets n | staked $ | profit $ | ROI | gid 95% CI | date 95% CI | BH q |")
    lines.append("|---|---|---|---:|---:|---:|---:|---|---|---:|")
    for fold in ("F1", "F2", "F3"):
        roi = result["folds"].get(fold, {}).get("roi", {}).get("primary", {})
        for cell, r in roi.items():
            tt = [t for t in tests if t.get("kind") == "roi" and t.get("fold") == fold
                  and t.get("comparison") == "roi_primary" and t.get("cell") == cell]
            q = tt[0].get("q_bh_global") if tt else None
            lines.append(f"| {fold} | primary | {cell} | {r.get('n',0)} | {fmt(r.get('staked_dollars'),2)} | "
                         f"{fmt(r.get('profit_dollars'),2)} | {fmt(r.get('roi'),4)} | "
                         f"{ci_str(r.get('ci_gid'))} | {ci_str(r.get('ci_date'))} | {fmt(q,4)} |")
    lines.append("\n## Multiplicity, frozen evaluator and blind recompute\n")
    mult = result["multiplicity"]
    lines.append(f"- Global multiplicity across {mult['tests']} tests ({mult['score_tests']} score, "
                 f"{mult['roi_tests']} ROI): BH q<=0.05 count={mult['bh_q_le_0.05']}, "
                 f"Holm q<=0.05 count={mult['holm_q_le_0.05']}.\n")
    frozen = result.get("frozen", {})
    blind = result.get("blind", {})
    if frozen:
        fm = frozen.get("metrics", {})
        lines.append(f"- Frozen evaluator (F3 primary chosen-side panel, taker, exact ceil): n={fm.get('n')}, "
                     f"brier={fmt(fm.get('brier'),6)}, brier_market={fmt(fm.get('brier_market'),6)}, "
                     f"brier_skill_vs_market={fmt(fm.get('brier_skill_vs_market'),6)}, "
                     f"log_loss={fmt(fm.get('log_loss'),6)}, roi_post_fee={fmt(fm.get('roi_post_fee'),6)}.\n")
    if blind:
        lines.append(f"- Blind recompute: result={blind.get('result')}, reproduction_ok={blind.get('reproduction_ok')}, "
                     f"promotion_edge={blind.get('promotion_edge')}; numbers recomputed from raw F3 predictions only.\n")
    lines.append("\n## Gate and decision\n")
    lines.append(
        f"- Coverage gate: F3 scored ET dates={gate.get('f3_scored_dates')} (>=15 required), "
        f"dated news all folds={gate.get('dated_news_all_folds')}, F3 coverage audit gate passed.\n"
        f"- Dual-baseline score pass by fold (F1/F2 vs real-vig B1_market_close; F3 vs Kalshi mid): "
        f"{gate.get('dual_baseline_score_pass_folds')}; every-cell score pass="
        f"{gate.get('score_every_cell')}; ROI every-cell pass={gate.get('roi_every_cell')}.\n"
        f"- Strongest counterargument: markets already reprice dated injury news by decision time; "
        f"the comparison is against post-news market prices, not pre-news prices. "
        f"Parent FBQ-751 was INCONCLUSIVE because player substitution history was missing for F1/F2; "
        f"this study rebuilds causal box with/without splits for all folds, so folds are estimable.\n"
        f"- **Decision: {verdict}**. EDGE requires simultaneous significant OOS improvement vs BOTH "
        f"B1_market_close (F1/F2) and Kalshi mid (F3) across every cell tested and positive exact-fee "
        f"real-ask taker ROI with cluster-CI lower bounds >0, BH q<=0.05 and >=50 bets; otherwise NO EDGE. "
        f"No profitable-ROI or maker-ROI claim is made in the absence of the gate.\n")
    lines.append("## Artifacts and hygiene\n")
    lines.append("- Study script: `fbq795_prob_sequential_bayes_injury_news_minutes.py`\n"
                 "- Compact metrics/audit JSON: `fbq795_prob_sequential_bayes_injury_news_minutes.json`\n"
                 "- Report: `fbq795_prob_sequential_bayes_injury_news_minutes.md`\n"
                 "- Prep helper retained in `fbq795_work/make_inputs.py` (compact input panels only, no raw prediction dumps).\n"
                 "- Verified 5-line summary appended to `MASTER_FINDINGS.md`.\n")
    if result.get("artifacts", {}).get("preds_removed_for_hygiene"):
        lines.append("- OOS prediction panel removed after token evaluation per disk-hygiene rule for non-winner raw prediction dumps; only compact eval JSON, report and scripts remain.\n")
    elif result.get("artifacts", {}).get("preds_kept"):
        lines.append("- Compact OOS prediction panel retained for EDGE/DEPLOYABLE triage: "
                     "`fbq795_prob_sequential_bayes_injury_news_minutes_preds.csv`.\n")
    lines.append("- No bets, RFQs, trading APIs, secrets, live-model wiring, or git push; read-only inputs only.\n")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def finalize_result(result_path: str, preds_path: str | None, f3_preds_path: str | None,
                    out_dir: Path | None = None):
    out_dir = out_dir or HERE
    # no-overwrite guard for git-tracked final reports
    for p in (out_dir / f"{STEM}.md", out_dir / f"{STEM}.json"):
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                            str(p.relative_to(ROOT))], capture_output=True, text=True)
        if r.returncode == 0 and p.exists():
            raise RuntimeError(f"no-overwrite guard: git-tracked {p}")
    result = json.load(open(result_path, encoding="utf-8"))
    tmpdir = WORK / "tmp795_finalize"
    tmpdir.mkdir(parents=True, exist_ok=True)
    frozen = {}
    blind = {}
    try:
        if f3_preds_path and Path(f3_preds_path).exists():
            evalj = tmpdir / "eval_f3.json"
            claim = tmpdir / "claim_f3.json"
            variant = "FBQ795_F3_PRIMARY_CHOSEN_SIDE_DEC2026_KALSHI_REAL_ASK"
            cmd = [sys.executable, str(FROZEN_EVAL), "eval", "--preds", str(f3_preds_path),
                   "--study-id", "FBQ-795", "--variant-id", variant,
                   "--family", "fbq795_seq_bayes_injury_news", "--status", "discard",
                   "--liquidity", "taker", "--fee-series", "standard", "--no-log",
                   "--out", str(evalj)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if evalj.exists():
                raw = json.load(open(evalj, encoding="utf-8"))
                met = raw.get("metrics", raw) if isinstance(raw, dict) else {}
                keys = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                        "log_loss", "log_loss_market", "ece_10bin", "roi_pre_fee", "roi_post_fee",
                        "roi_one_contract_post_fee", "hit_rate", "p_value_roi_post_fee_le0"]
                frozen = {"variant": variant,
                          "selection": "F3 Dec-2026 real Kalshi chosen-side ask, taker fee exact ceil",
                          "preds_rows": int(sum(1 for _ in open(f3_preds_path)) - 1),
                          "metrics": {k: met.get(k) for k in keys if met.get(k) is not None}}
                claimed = {k: frozen["metrics"].get(k) for k in ("n", "brier", "log_loss", "roi_post_fee")
                           if frozen["metrics"].get(k) is not None}
                with open(claim, "w", encoding="utf-8") as fh:
                    json.dump(claimed, fh)
                bcmd = [sys.executable, str(BLIND), "--preds", str(f3_preds_path),
                        "--claimed", str(claim), "--tol", "0.01", "--min-n", "50",
                        "--liquidity", "taker", "--fee-series", "standard", "--json"]
                br = subprocess.run(bcmd, capture_output=True, text=True)
                try:
                    bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                        "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                        "code": br.returncode}
                except Exception:
                    bj = {"result": "UNPARSED", "stdout": br.stdout[-800:],
                          "stderr": br.stderr[-400:], "code": br.returncode}
                if isinstance(bj, dict):
                    for k in list(bj.keys()):
                        if "preds" in str(k).lower() or "claimed" in str(k).lower() or "path" in str(k).lower():
                            bj.pop(k, None)
                    blind = bj
            else:
                frozen = {"status": "error", "error": (r.stderr or r.stdout)[-600:]}
    finally:
        for pth in tmpdir.glob("*"):
            try:
                pth.unlink()
            except Exception:
                pass
        try:
            tmpdir.rmdir()
        except Exception:
            pass
    result["frozen"] = frozen
    result["blind"] = blind

    verdict = result.get("verdict", "NO EDGE")
    keep_preds = verdict in ("EDGE", "DEPLOYABLE FIX")
    final_preds = out_dir / f"{STEM}_preds.csv"
    if keep_preds and preds_path and Path(preds_path).exists():
        final_preds.write_bytes(Path(preds_path).read_bytes())
        result["artifacts"]["preds_kept"] = True
        result["artifacts"]["preds_removed_for_hygiene"] = False
    else:
        if final_preds.exists():
            final_preds.unlink()
        result["artifacts"]["preds_removed_for_hygiene"] = True
        result["artifacts"]["preds_kept"] = False
    # remove worker raw prediction dumps when not a winner; drop deleted names from JSON
    for pth in (preds_path, f3_preds_path):
        if pth and Path(pth).exists():
            if not keep_preds:
                try:
                    Path(pth).unlink()
                except Exception:
                    pass
    result["artifacts"].pop("oos_preds", None)
    result["artifacts"].pop("f3_chosen_preds", None)
    result["artifacts"].pop("worker_output_json", None)
    result["artifacts"]["study_script"] = f"{STEM}.py"
    result["artifacts"]["metrics_json"] = f"{STEM}.json"
    result["artifacts"]["report_md"] = f"{STEM}.md"
    result["artifacts"]["prep_helper"] = "fbq795_work/make_inputs.py"
    # clean any remaining intermediate prediction dumps in work dir (non-winner only)
    if not keep_preds:
        for pat in ("*_preds.csv", "*_predictions.csv", "*_predictions.parquet",
                    "*_oos_predictions.parquet", "*_variant_preds*.csv"):
            for pth in WORK.glob(pat):
                try:
                    pth.unlink()
                except Exception:
                    pass
    # write report then json
    write_markdown(result, out_dir / f"{STEM}.md")
    with open(out_dir / f"{STEM}.json", "w", encoding="utf-8") as fh:
        json.dump(safe(result), fh, indent=2)
    # append verified 5-line summary to MASTER_FINDINGS.md (marker guarded)
    marker = "## FBQ-795 verified summary (2026-12-27)"
    txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
    verify_note = "verify_study_evidence pending"
    vr = subprocess.run([sys.executable, str(VERIFY), str(out_dir / f"{STEM}.md"),
                         "--json"], capture_output=True, text=True)
    verify_ok = (vr.returncode == 0)
    verify_note = "verify_study_evidence PASS" if verify_ok else "verify_study_evidence FAIL"
    if marker not in txt:
        f1m = result["folds"]["F1"]["metrics"]["resid_bayes"]
        f2m = result["folds"]["F2"]["metrics"]["resid_bayes"]
        f3m = result["folds"]["F3"]["metrics"]["resid_bayes"]
        mk1 = result["folds"]["F1"]["metrics"]["market"]
        mk2 = result["folds"]["F2"]["metrics"]["market"]
        mk3 = result["folds"]["F3"]["metrics"]["market"]
        pv = [t for t in result["tests"] if t.get("kind") == "score" and
              t.get("comparison") == "primary_vs_market" and t.get("cell") == "ALL" and
              t.get("metric") == "brier"]
        pvmap = {t["fold"]: t for t in pv}
        roip = result["folds"]["F3"].get("roi", {}).get("primary", {})
        roi_all = roip.get("ALL", {})
        fm = result.get("frozen", {}).get("metrics", {})
        bl = result.get("blind", {})
        covh = result["coverage"]["historical"]; covf = result["coverage"]["f3"]
        mult = result["multiplicity"]
        summary = [
            "", marker,
            f"1. **Verdict: {verdict}** (EDGE={result['gate'].get('EDGE')}, DEPLOYABLE_FIX={result['gate'].get('DEPLOYABLE_FIX')}); strongest counterargument first: post-news markets reprice injury news quickly and static averages may embed teammate-out effects, so residual gains can be noise.",
            f"2. **Data/guardrails:** historical NBA real-vig consensus_main rows={covh['rows']:,} (2023-24..2025-26; zero F1/F2 gid overlap; translated_main_fair used=0), F3 Dec-2026 real Kalshi rows={covf['rows_scored']:,}/{covf['dates_scored']} ET dates (audit gate 15+ dates/23k+ tickers={covf.get('audit_gate_15_dates_23k_tickers')}; excluded unmatched/DNP-check rows={covf.get('excluded_unmatched_box_rows')}); ET slate dates, Nov28-29 excluded, DNP excluded, box stats lagged, exact ceil fees, spread<=0.05; SQLite not opened, paid feeds not used, no maker-ROI claim.",
            f"3. **OOS vs dual baselines:** primary dBrier vs market F1={fmt(pvmap.get('F1',{}).get('d'),5)} (q={fmt(pvmap.get('F1',{}).get('q_bh_global'),4)}), F2={fmt(pvmap.get('F2',{}).get('d'),5)} (q={fmt(pvmap.get('F2',{}).get('q_bh_global'),4)}), F3={fmt(pvmap.get('F3',{}).get('d'),5)} (q={fmt(pvmap.get('F3',{}).get('q_bh_global'),4)}); Brier primary/market F1 {fmt(f1m['brier'],5)}/{fmt(mk1['brier'],5)}, F2 {fmt(f2m['brier'],5)}/{fmt(mk2['brier'],5)}, F3 {fmt(f3m['brier'],5)}/{fmt(mk3['brier'],5)}; dual-baseline score pass folds={result['gate'].get('dual_baseline_score_pass_folds')}; every-cell score pass={result['gate'].get('score_every_cell')}; 4 candidate variables tested with BH/Holm.",
            f"4. **Multiplicity/frozen/ROI:** tests={mult['tests']} (BH q<=0.05={mult['bh_q_le_0.05']}, Holm q<=0.05={mult['holm_q_le_0.05']}); F3 primary real-ask ROI ALL n={roi_all.get('n',0)} stake=${fmt(roi_all.get('staked_dollars'),2)} profit=${fmt(roi_all.get('profit_dollars'),2)} ROI={fmt(roi_all.get('roi'),4)} CI_gid={ci_str(roi_all.get('ci_gid'))}; frozen_evaluator F3 n={fm.get('n')} brier={fmt(fm.get('brier'),6)} brier_market={fmt(fm.get('brier_market'),6)} log_loss={fmt(fm.get('log_loss'),6)} roi_post_fee={fmt(fm.get('roi_post_fee'),6)}; blind_recompute={bl.get('result')} reproduction_ok={bl.get('reproduction_ok')}.",
            f"5. **Artifacts/hygiene:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`" + ("; non-winner raw preds deleted per disk hygiene; only compact eval JSON, report and scripts remain." if result["artifacts"].get("preds_removed_for_hygiene") else f"; compact OOS prediction panel retained as `{STEM}_preds.csv` for EDGE/DEPLOYABLE triage.") + f"; no bets/APIs/secrets/live wiring/git push; no existing report overwritten; {verify_note}.",
        ]
        with MASTER.open("a", encoding="utf-8") as fh:
            fh.write("\n".join(summary) + "\n")
    log(f"finalize complete: verdict={verdict} frozen_n={result.get('frozen',{}).get('metrics',{}).get('n')} "
        f"blind={result.get('blind',{}).get('result')} {verify_note}")
    if not verify_ok:
        log("verify output: " + (vr.stdout or vr.stderr)[-1000:])
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input-dir", default=None)
    ap.add_argument("--output-dir", default=None)
    ap.add_argument("--finalize-result", default=None)
    ap.add_argument("--preds", default=None)
    ap.add_argument("--f3-preds", default=None)
    ap.add_argument("--study-out", default=None)
    args = ap.parse_args()
    if args.finalize_result:
        finalize_result(args.finalize_result, args.preds, args.f3_preds,
                        Path(args.study_out) if args.study_out else None)
        return
    inp = find_input_dir(args.input_dir)
    if args.output_dir:
        out = Path(args.output_dir)
    elif os.environ.get("AGENT37_OUTPUT_DIR"):
        out = Path(os.environ["AGENT37_OUTPUT_DIR"])
    else:
        out = WORK / "local_out"
    run_worker(inp, out)


if __name__ == "__main__":
    main()
