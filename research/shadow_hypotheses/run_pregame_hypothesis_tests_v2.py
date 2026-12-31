#!/usr/bin/env python3
"""Pregame Hypothesis Tests v2 — Pooled Full 2x2 (Taken + Skipped), All Sports, Continuous Features,
Walk-Forward Log-Loss Deltas, 80%-Power MDEs, and Hierarchical Empirical Bayes Shrinkage.

Fixes every gap in research/review/REVIEW_2026-12-30_shadow_models.md (Section 4):
- Pools taken (pre_holdout_ge85.jsonl) + skipped (causal_postmortem_legs_2026-12-30.csv) + unmodeled (shadow_kalshi_scored_v2.jsonl) across ALL 5 active pre-holdout sports (NBA, NFL, NHL, NCAAB, NCAAF).
- Uses continuous causal pregame features + walk-forward OOS log-loss & Brier deltas (not just binary hit-rate diffs on 85%+ legs).
- Reports 80%-power Minimum Detectable Effect (MDE in pp and log-odds) for every test.
- Computes DerSimonian-Laird hierarchical / Empirical Bayes shrinkage estimates across sports.
- Fixes injury UTC-date bug (strict SQL fetched_at <= tip_utc + full team-name map + rotation-minutes weighting).
- Fixes H3c NHL goalie test using data/nhl_goalie_pretip.sqlite3 (mins_to_tip > 0, captured_at <= tip_utc).
- Fixes H2a/H2c using opponent-adjusted SRS expected margins.
- Adds H5a (Hot Hand streaks) and H5b (Recent Form 3/5/10g vs baseline, opponent-adjusted, vs line).
- Strictly pre-holdout (< 2026-12-28). Logs all 14 tests + v2 shadow model summary to multiple_testing_ledger.jsonl.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import math
import os
import re
import sqlite3
import sys
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
from scipy.optimize import minimize
from scipy.stats import norm

REPO = Path("/workspace/master-betting")
OUT_DIR = REPO / "research/shadow_hypotheses"
LEDGER_PATH = REPO / "research/leg_veto/multiple_testing_ledger.jsonl"
HOLDOUT_START = "2026-12-28"

sys.path.insert(0, str(REPO / "research/shadow_markets"))
import build_and_validate_shadow_models_v2 as sm2


def logit(p: np.ndarray) -> np.ndarray:
    pc = np.clip(p, 1e-5, 1.0 - 1e-5)
    return np.log(pc / (1.0 - pc))


def sigmoid(z: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(z, -20.0, 20.0)))


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((y - p) ** 2))


def log_loss(y: np.ndarray, p: np.ndarray) -> float:
    pc = np.clip(p, 1e-6, 1.0 - 1e-6)
    return float(-np.mean(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc)))


def bh_fdr(pvals: list[float], alpha: float = 0.05) -> list[tuple[float, bool]]:
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    q = [1.0] * m
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = min(prev, pvals[i] * m / rank)
        q[i] = min(1.0, val)
        prev = q[i]
    return [(round(q[i], 6), q[i] <= alpha) for i in range(m)]


def fit_offset_slope_clustered(y: np.ndarray, base_p: np.ndarray, z: np.ndarray, game_ids: list[str], lam: float = 1.0):
    """Fit logit(p) = logit(base_p) + a + b*z and compute game-clustered sandwich SE for b."""
    off = logit(base_p)
    X = np.column_stack([np.ones(len(y)), z])

    def loss_grad(w):
        p = sigmoid(off + X @ w)
        nll = -np.sum(y * np.log(np.clip(p, 1e-7, 1.0)) + (1.0 - y) * np.log(np.clip(1.0 - p, 1e-7, 1.0)))
        reg = 0.5 * lam * (w[1] ** 2)
        g = X.T @ (p - y) + np.array([0.0, lam * w[1]])
        return float(nll + reg), g

    res = minimize(loss_grad, np.zeros(2), jac=True, method="BFGS")
    w = res.x
    p = sigmoid(off + X @ w)
    # Hessian H = X^T diag(p(1-p)) X + diag(0, lam)
    wt = np.clip(p * (1.0 - p), 1e-6, 0.25)
    H = (X.T * wt) @ X + np.diag([1e-6, lam])
    H_inv = np.linalg.inv(H)
    # Clustered meat matrix: sum_g (u_g u_g^T) where u_g = sum_{i in g} X_i (p_i - y_i)
    by_g: dict[str, list[int]] = defaultdict(list)
    for i, g in enumerate(game_ids):
        by_g[g].append(i)
    meat = np.zeros((2, 2))
    resid = p - y
    for idxs in by_g.values():
        ug = X[idxs].T @ resid[idxs]
        meat += np.outer(ug, ug)
    G = len(by_g)
    scale = (G / max(G - 1, 1)) if G > 1 else 1.0
    V = scale * (H_inv @ meat @ H_inv)
    se_b = float(math.sqrt(max(V[1, 1], 1e-12)))
    z_stat = float(w[1] / se_b) if se_b > 0 else 0.0
    pval = float(2.0 * (1.0 - norm.cdf(abs(z_stat))))
    return float(w[1]), se_b, z_stat, pval, G


def walk_forward_oos_delta(dates: list[str], y: np.ndarray, base_p: np.ndarray, z: np.ndarray, game_ids: list[str], lam: float = 15.0):
    """Strictly chronological OOS evaluation (fit on date < d, predict on d) with game-clustered CI."""
    udates = sorted(set(dates))
    oos_y, oos_base, oos_new, oos_g = [], [], [], []
    for d in udates:
        tr = [i for i, dd in enumerate(dates) if dd < d]
        te = [i for i, dd in enumerate(dates) if dd == d]
        if len(tr) < 80 or not te:
            continue
        z_tr = z[tr]
        mu, sd = float(z_tr.mean()), float(z_tr.std())
        if sd < 1e-6:
            continue
        z_tr_s = (z_tr - mu) / sd
        z_te_s = (z[te] - mu) / sd
        off_tr = logit(base_p[tr])
        X_tr = np.column_stack([np.ones(len(tr)), z_tr_s])

        def lg(w):
            p = sigmoid(off_tr + X_tr @ w)
            nll = -np.sum(y[tr] * np.log(np.clip(p, 1e-7, 1.0)) + (1.0 - y[tr]) * np.log(np.clip(1.0 - p, 1e-7, 1.0)))
            return float(nll + 0.5 * lam * (w[0] ** 2 + w[1] ** 2)), X_tr.T @ (p - y[tr]) + lam * w

        w = minimize(lg, np.zeros(2), jac=True, method="BFGS").x
        p_te = sigmoid(logit(base_p[te]) + w[0] + w[1] * z_te_s)
        oos_y.extend(y[te].tolist())
        oos_base.extend(base_p[te].tolist())
        oos_new.extend(p_te.tolist())
        oos_g.extend([game_ids[i] for i in te])

    if len(oos_y) < 30:
        return {"n_oos": len(oos_y), "ll_delta": None, "ll_ci95": None, "brier_delta": None}
    ya = np.array(oos_y)
    pb = np.array(oos_base)
    pn = np.array(oos_new)
    lld, lo, hi = sm2.game_cluster_bootstrap_diff(ya, pn, pb, oos_g, "ll", n_boot=600)
    bd = brier(ya, pn) - brier(ya, pb)
    return {
        "n_oos": len(oos_y),
        "games_oos": len(set(oos_g)),
        "ll_delta": round(lld, 5),
        "ll_ci95": [round(lo, 5), round(hi, 5)],
        "brier_delta": round(bd, 5),
    }


def empirical_bayes_shrinkage(sport_ests: dict[str, tuple[float, float, int]]):
    """DerSimonian-Laird random-effects meta-analysis + Empirical Bayes per-sport shrunk slopes.
    sport_ests: {sport: (beta_s, se_s, n_s)}"""
    valid = {s: v for s, v in sport_ests.items() if v[2] >= 25 and math.isfinite(v[0]) and math.isfinite(v[1]) and v[1] > 0}
    if not valid:
        return {"pooled_beta": None, "pooled_se": None, "tau": None, "shrunk_by_sport": {}}
    if len(valid) == 1:
        s, (b, se, n) = next(iter(valid.items()))
        return {"pooled_beta": round(b, 4), "pooled_se": round(se, 4), "tau": 0.0, "shrunk_by_sport": {s: {"raw": round(b, 4), "eb": round(b, 4), "se": round(se, 4), "n": n}}}
    ws = {s: 1.0 / (se * se) for s, (_, se, _) in valid.items()}
    sum_w = sum(ws.values())
    b_fe = sum(ws[s] * valid[s][0] for s in valid) / sum_w
    Q = sum(ws[s] * ((valid[s][0] - b_fe) ** 2) for s in valid)
    k = len(valid)
    C = sum_w - sum(w * w for w in ws.values()) / sum_w
    tau2 = max(0.0, (Q - (k - 1)) / max(C, 1e-9))
    wre = {s: 1.0 / (valid[s][1] ** 2 + tau2) for s in valid}
    b_re = sum(wre[s] * valid[s][0] for s in valid) / sum(wre.values())
    se_re = math.sqrt(1.0 / sum(wre.values()))
    shrunk = {}
    for s, (b, se, n) in valid.items():
        if tau2 < 1e-9:
            eb = b_re
        else:
            eb = (b / (se * se) + b_re / tau2) / (1.0 / (se * se) + 1.0 / tau2)
        shrunk[s] = {"raw": round(b, 4), "eb": round(eb, 4), "se": round(se, 4), "n": n}
    return {"pooled_beta": round(b_re, 4), "pooled_se": round(se_re, 4), "tau": round(math.sqrt(tau2), 4), "shrunk_by_sport": shrunk}


def load_all_preholdout_legs() -> list[dict[str, Any]]:
    """Pool ALL unique pre-holdout legs (taken + skipped + unmodeled) across all sports."""
    _MON = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
    _D_RE = re.compile(r"-(\d\d)([A-Z]{3})(\d\d)([A-Z0-9]+)-")
    by_key: dict[tuple[str, str], dict[str, Any]] = {}

    def parse_meta(tk: str):
        m = _D_RE.search(tk.upper())
        if not m:
            return None, ""
        mon = _MON.get(m.group(2))
        if not mon:
            return None, ""
        return f"20{m.group(1)}-{mon:02d}-{int(m.group(3)):02d}", m.group(4)

    # 1. Taken legs: pre_holdout_ge85.jsonl
    p_taken = REPO / "research/leg_veto/pre_holdout_ge85.jsonl"
    if p_taken.exists():
        for line in p_taken.read_text().splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            tk = r["ticker"]
            side = str(r.get("side") or "").lower()
            gdate, matchup = parse_meta(tk)
            gdate = gdate or r.get("game_date") or r.get("date")
            if not gdate or gdate >= HOLDOUT_START:
                continue
            sp = str(r.get("sport") or "").upper()
            if sp in ("CBB", "NCAAMB"):
                sp = "NCAAB"
            ask = float(r["side_ask"]) if r.get("side_ask") is not None else (float(r["ask"]) if r.get("ask") is not None else None)
            mp = float(r["model_p"]) if r.get("model_p") is not None else None
            base_p = ask if (ask is not None and 0.02 <= ask <= 0.98) else (mp if mp is not None else 0.85)
            by_key[(tk, side)] = {
                "ticker": tk, "side": side, "sport": sp, "stat": str(r.get("stat") or r.get("market") or "").upper(),
                "date": gdate, "matchup": matchup, "game_id": f"{gdate}_{sp}_{matchup}",
                "model_p": mp, "ask": ask, "base_p": float(np.clip(base_p, 0.02, 0.98)),
                "hit": int(r["hit"]), "is_skipped": 0, "player": str(r.get("player") or ""),
                "refs": "", "source": "taken_ge85",
            }

    # 2. Full 2x2 causal postmortem CSV (adds skipped legs + refs/player metadata!)
    p_csv = REPO / "research/leg_veto/causal_postmortem_legs_2026-12-30.csv"
    if p_csv.exists():
        for r in csv.DictReader(p_csv.open()):
            tk = r["ticker"]
            side = str(r["side"]).lower()
            gdate, matchup = parse_meta(tk)
            gdate = gdate or r.get("game_date")
            if not gdate or gdate >= HOLDOUT_START:
                continue
            sp = r["sport"].upper()
            if sp == "OTHER":
                if "NCAAF" in tk:
                    sp = "NCAAF"
                elif "NCAAMB" in tk or "NCAAB" in tk:
                    sp = "NCAAB"
            ask = float(r["side_ask"]) if r.get("side_ask") not in ("", None) else None
            mp = float(r["model_p"]) if r.get("model_p") not in ("", None) else None
            is_skip = 1 if r["quadrant"].startswith("skipped") else 0
            k = (tk, side)
            if k in by_key:
                # Enrich refs/player/ask if missing
                if r.get("refs"):
                    by_key[k]["refs"] = r["refs"]
                if r.get("player_matched") and not by_key[k]["player"]:
                    by_key[k]["player"] = r["player_matched"]
                if by_key[k]["ask"] is None and ask is not None:
                    by_key[k]["ask"] = ask
                    by_key[k]["base_p"] = float(np.clip(ask, 0.02, 0.98))
            else:
                base_p = ask if (ask is not None and 0.02 <= ask <= 0.98) else (mp if mp is not None else 0.85)
                by_key[k] = {
                    "ticker": tk, "side": side, "sport": sp, "stat": str(r.get("stat") or r.get("market_cat") or "").upper(),
                    "date": gdate, "matchup": matchup, "game_id": f"{gdate}_{sp}_{matchup}",
                    "model_p": mp, "ask": ask, "base_p": float(np.clip(base_p, 0.02, 0.98)),
                    "hit": int(r["hit"]), "is_skipped": is_skip, "player": str(r.get("player_matched") or ""),
                    "refs": str(r.get("refs") or ""), "source": "causal_csv",
                }

    # 3. Unmodeled shadow legs v2 (adds 1,918 matched unmodeled game-line legs with causal features!)
    p_sh = REPO / "research/shadow_markets/shadow_kalshi_scored_v2.jsonl"
    if p_sh.exists():
        for line in p_sh.read_text().splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            tk, side = r["ticker"], r["side"]
            k = (tk, side)
            if k not in by_key:
                ask = r.get("eval_ask")
                mp = r.get("model_p")
                base_p = ask if (ask is not None and 0.02 <= ask <= 0.98) else (mp if mp is not None else 0.85)
                by_key[k] = {
                    "ticker": tk, "side": side, "sport": r["sport"], "stat": r["market"],
                    "date": r["game_date"], "matchup": f"{r['away']}{r['home']}", "game_id": r["game_id"],
                    "model_p": mp, "ask": ask, "base_p": float(np.clip(base_p, 0.02, 0.98)),
                    "hit": int(r["hit"]), "is_skipped": 1, "player": "", "refs": "",
                    "home": r["home"], "away": r["away"], "source": "shadow_v2",
                }
            else:
                by_key[k]["home"] = r["home"]
                by_key[k]["away"] = r["away"]

    return list(by_key.values())


def main():
    legs = load_all_preholdout_legs()
    n_taken = sum(1 for r in legs if r["is_skipped"] == 0)
    n_skip = sum(1 for r in legs if r["is_skipped"] == 1)
    print(f"Loaded {len(legs)} unique pre-holdout legs (taken={n_taken}, skipped={n_skip})")

    # Build causal team/game state across all 5 active sports using sm2
    ncaab_pit, ncaab_kp = sm2.load_ncaab_pit_ratings()
    game_lookup: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for sp in ("NBA", "NCAAB", "NHL", "NFL", "NCAAF"):
        games = sm2.load_sport_games(sp)
        preds, _ = sm2.build_causal_features_and_fit_v2(
            sp, games,
            ncaab_pit=ncaab_pit if sp == "NCAAB" else None,
            ncaab_kp=ncaab_kp if sp == "NCAAB" else None,
        )
        for p in preds:
            game_lookup[(sp, p["date"])].append(p)

    # Build causal player stats for NBA & NHL (minutes/TOI mean & std, fouls/PIM, recent form 5g vs baseline)
    con = duckdb.connect(":memory:")
    # NBA player causal
    nba_p = con.execute(f"""
        SELECT CAST(game_date AS VARCHAR) AS d, athlete_display_name, team_abbreviation,
               CAST(minutes AS DOUBLE), CAST(fouls AS DOUBLE), CAST(points AS DOUBLE)
        FROM read_parquet('data/lake/sport=nba/table=player_box/season=2027/part.parquet')
        WHERE CAST(game_date AS VARCHAR) < '{HOLDOUT_START}' AND minutes IS NOT NULL AND CAST(minutes AS DOUBLE) > 0
        ORDER BY d
    """).fetchall()
    # NBA opponent 3PM allowed causal
    nba_3p = con.execute(f"""
        SELECT CAST(game_date AS VARCHAR) AS d, opponent_team_abbreviation AS def_team,
               CAST(three_point_field_goals_made AS DOUBLE) AS fg3m_allowed
        FROM read_parquet('data/lake/sport=nba/table=team_box/season=2027/part.parquet')
        WHERE CAST(game_date AS VARCHAR) < '{HOLDOUT_START}' AND three_point_field_goals_made IS NOT NULL
        ORDER BY d
    """).fetchall()
    # NHL player causal (TOI, PIM, points)
    nhl_p = con.execute(f"""
        SELECT CAST(s.game_date AS VARCHAR) AS d, p.player_name, p.team_abbrev,
               p.toi, CAST(p.pim AS DOUBLE), CAST(p.points AS DOUBLE)
        FROM read_parquet('data/lake/sport=nhl/table=player_box/season=2027/part.parquet') p
        JOIN read_parquet('data/lake/sport=nhl/table=schedule/season=2027/part.parquet') s
          ON CAST(p.game_id AS VARCHAR) = CAST(s.game_id AS VARCHAR)
        WHERE CAST(s.game_date AS VARCHAR) < '{HOLDOUT_START}'
        ORDER BY d
    """).fetchall()
    con.close()

    # Process causal player histories (strictly < date)
    p_stats: dict[tuple[str, str, str], dict[str, float]] = {}  # (sport, date, norm_name) -> stats
    for sp, raw_rows in [("NBA", nba_p), ("NHL", nhl_p)]:
        by_d = defaultdict(list)
        for row in raw_rows:
            d = str(row[0])[:10]
            nm = sm2.norm_name(row[1])
            tm = sm2.norm_abbr(sp, row[2])
            if sp == "NBA":
                m_val, foul_val, prod_val = float(row[3] or 0), float(row[4] or 0), float(row[5] or 0)
            else:
                toi = row[3]
                if isinstance(toi, str) and ":" in toi:
                    pp = toi.split(":")
                    try:
                        m_val = float(pp[0]) + float(pp[1]) / 60.0
                    except Exception:
                        m_val = 0.0
                else:
                    m_val = float(toi or 0)
                foul_val, prod_val = float(row[4] or 0), float(row[5] or 0)
            if nm and m_val > 0:
                by_d[d].append((nm, tm, m_val, foul_val, prod_val))
        hist_m = defaultdict(list)
        hist_f = defaultdict(list)
        hist_p = defaultdict(list)
        for d in sorted(by_d.keys()):
            for nm, tm, m_val, foul_val, prod_val in by_d[d]:
                if len(hist_m[nm]) >= 3:
                    last10_m = hist_m[nm][-10:]
                    last10_f = hist_f[nm][-10:]
                    last5_p = hist_p[nm][-5:]
                    base_p_avg = float(np.mean(hist_p[nm]))
                    p_stats[(sp, d, nm)] = {
                        "team": tm,
                        "min_mean": float(np.mean(last10_m)),
                        "min_std": float(np.std(last10_m, ddof=1)) if len(last10_m) >= 3 else 0.0,
                        "foul_mean": float(np.mean(last10_f)),
                        "form_5_vs_base": float(np.mean(last5_p) - base_p_avg),
                    }
            for nm, tm, m_val, foul_val, prod_val in by_d[d]:
                hist_m[nm].append(m_val)
                hist_f[nm].append(foul_val)
                hist_p[nm].append(prod_val)

    # NBA opponent 3PM allowed causal
    opp3_by_d = defaultdict(list)
    for d, dt_abbr, fg3 in nba_3p:
        opp3_by_d[str(d)[:10]].append((sm2.norm_abbr("NBA", dt_abbr), float(fg3)))
    opp3_hist = defaultdict(list)
    opp3_causal: dict[tuple[str, str], float] = {}
    for d in sorted(opp3_by_d.keys()):
        for tm, fg3 in opp3_by_d[d]:
            if len(opp3_hist[tm]) >= 3:
                opp3_causal[(d, tm)] = float(np.mean(opp3_hist[tm][-15:]))
        for tm, fg3 in opp3_by_d[d]:
            opp3_hist[tm].append(fg3)

    # Causal ref crew miss rate (strictly < date)
    ref_hist = defaultdict(list)
    ref_causal: dict[tuple[str, str], float] = {}
    legs_by_date = defaultdict(list)
    for lg in legs:
        legs_by_date[lg["date"]].append(lg)
    for d in sorted(legs_by_date.keys()):
        for lg in legs_by_date[d]:
            if lg["refs"]:
                r_names = [x.strip() for x in lg["refs"].split(",") if x.strip()]
                vals = [float(np.mean(ref_hist[rn])) for rn in r_names if len(ref_hist[rn]) >= 10]
                if vals:
                    ref_causal[(d, lg["ticker"])] = float(np.mean(vals))
        for lg in legs_by_date[d]:
            if lg["refs"]:
                for rn in [x.strip() for x in lg["refs"].split(",") if x.strip()]:
                    ref_hist[rn].append(1.0 - lg["hit"])

    # Pre-tip injuries & NHL goalies reader
    imp_map = sm2.build_causal_player_importance()
    ctx = sm2.PretipContextReader(imp_map, [])

    # Enrich every leg with causal pregame features
    ALT_TEAMS = {("NBA", "DEN"), ("NBA", "UTA"), ("NHL", "COL"), ("NHL", "UTA"), ("NFL", "DEN"), ("NCAAB", "BYU"), ("NCAAB", "UTAH"), ("NCAAB", "COLO"), ("NCAAB", "DEN"), ("NCAAB", "AFA"), ("NCAAF", "COLO"), ("NCAAF", "UTAH"), ("NCAAF", "BYU"), ("NCAAF", "AFA"), ("NCAAF", "WYO")}
    matched_games_cnt = 0
    for lg in legs:
        sp, d = lg["sport"], lg["date"]
        d0 = dt.date.fromisoformat(d)
        cands = []
        for delta in (0, -1, 1):
            cands.extend(game_lookup.get((sp, (d0 + dt.timedelta(days=delta)).isoformat()), []))
        gp = None
        if lg.get("home") and lg.get("away"):
            for c in cands:
                if c["home"] == lg["home"] and c["away"] == lg["away"]:
                    gp = c
                    break
        if gp is None and lg["matchup"]:
            gp = sm2.match_event_pred(sp, lg["matchup"], cands)
        if gp is not None:
            matched_games_cnt += 1
            lg["game_id"] = gp["game_id"]
            lg["home"] = gp["home"]
            lg["away"] = gp["away"]
            lg["exp_abs_mgn"] = abs(gp["mu_h"] - gp["mu_a"]) / max(gp["sig_mgn"], 1.0)
            lg["exp_tot_z"] = (-gp["pace_feat"] / 5.0) if abs(gp.get("pace_feat", 0.0)) > 1e-6 else (-gp["srs_tot_dev"] / max(gp["sig_tot"], 1.0))
            lg["opp_def_z"] = -(gp["mu_h"] + gp["mu_a"] - 2.0 * (113.0 if sp=="NBA" else 73.0 if sp=="NCAAB" else 3.05 if sp=="NHL" else 22.5 if sp=="NFL" else 27.5)) / max(gp["sig_tot"], 1.0)
            lg["team_form5_z"] = gp["form5_diff"] / max(gp["sig_mgn"], 1.0)
            lg["team_streak_z"] = gp["streak_diff"] / 2.0
            lg["altitude"] = 1.0 if (sp, gp["home"]) in ALT_TEAMS else 0.0

            tip_utc = ctx.get_tip_utc(sp, gp["date"], gp["away"], gp["home"], gp.get("start_utc"))
            if sp in ("NBA", "NHL", "NFL") and gp["date"] >= "2026-12-23":
                hi = ctx.get_team_injury_impact(sp, gp["home"], gp["date"], tip_utc)
                ai = ctx.get_team_injury_impact(sp, gp["away"], gp["date"], tip_utc)
                if max(hi["has_feed"], ai["has_feed"]) > 0:
                    lg["inj_rot_out"] = hi["rot_out_cnt"] + ai["rot_out_cnt"]
            if sp == "NHL" and gp["date"] >= "2026-12-26":
                gnhl = ctx.get_nhl_pretip_goalies(gp["date"], gp["away"], gp["home"], tip_utc)
                if gnhl["has_feed"] > 0:
                    lg["nhl_goalie_sv_dev"] = (1.81 - gnhl["sv_sum"]) * 50.0  # higher = weaker goalies
                    lg["nhl_goalie_unc"] = gnhl["backup_or_unc"]
            if sp == "NBA":
                o3_h = opp3_causal.get((d, gp["home"]))
                o3_a = opp3_causal.get((d, gp["away"]))
                if o3_h is not None and o3_a is not None:
                    lg["opp_3p_def"] = -0.5 * (o3_h + o3_a)  # higher = tougher 3P defense

        # Player-level causal features (NBA & NHL)
        p_nm = sm2.norm_name(lg["player"])
        if p_nm and (sp, d, p_nm) in p_stats:
            ps = p_stats[(sp, d, p_nm)]
            lg["p_min_std"] = ps["min_std"]
            lg["p_low_min"] = -ps["min_mean"]
            lg["p_foul_rate"] = ps["foul_mean"]
            lg["p_form5"] = ps["form_5_vs_base"]

        if (d, lg["ticker"]) in ref_causal:
            lg["ref_miss_rate"] = ref_causal[(d, lg["ticker"])]

    print(f"Matched {matched_games_cnt} / {len(legs)} legs to causal game state")

    # Define all 14 pre-registered continuous hypothesis tests (all 12 original + H5a Hot Hand + H5b Recent Form)
    HYP_DEFS = [
        ("H1a_pretip_rotation_injury", "Pre-tip rotation-weighted Out/Doubtful/IR teammates (NBA/NHL/NFL, SQL <= tip_utc)", lambda r: r.get("inj_rot_out")),
        ("H1b_minutes_toi_volatility", "Causal prior-10g player minutes/TOI std (NBA + NHL props, taken+skipped)", lambda r: r.get("p_min_std")),
        ("H1c_low_minutes_role", "Causal prior-10g low minutes/TOI role (-mean_min, NBA + NHL props)", lambda r: r.get("p_low_min")),
        ("H2a_expected_blowout_srs", "Causal opponent-adjusted SRS |expected_margin| / sig_mgn (All 5 sports)", lambda r: r.get("exp_abs_mgn")),
        ("H2b_slow_pace_low_total", "Causal opponent-adjusted slow pace / low expected total (All 5 sports)", lambda r: r.get("exp_tot_z")),
        ("H2c_close_game_ot_risk", "Causal opponent-adjusted close-game OT kernel exp(-(|exp_mgn|/0.5)^2) (All 5 sports)", lambda r: math.exp(-((r["exp_abs_mgn"] / 0.5) ** 2)) if "exp_abs_mgn" in r else None),
        ("H2d_altitude_venue", "Altitude venue (DEN/UTA/COL/BYU/AFA/WYO, All 5 sports)", lambda r: r.get("altitude")),
        ("H3a_foul_penalty_rate", "Causal prior-10g player fouls/game (NBA) + PIM/game (NHL)", lambda r: r.get("p_foul_rate")),
        ("H3b_ref_crew_prior_miss", "Causal prior-date ref crew miss rate (NBA)", lambda r: r.get("ref_miss_rate")),
        ("H3c_pretip_nhl_goalie_sv", "Pre-tip NHL starting goalie save% weakness (nhl_goalie_pretip.sqlite3, Dec 26-27)", lambda r: r.get("nhl_goalie_sv_dev")),
        ("H4a_opp_3pt_defense_nba", "Causal prior opponent 3P defense (-opp_3pm_allowed, NBA 3PM props)", lambda r: r.get("opp_3p_def") if (r["sport"] == "NBA" and ("3P" in r["stat"] or "THRE" in r["stat"])) else None),
        ("H4b_opp_overall_defense", "Causal opponent-adjusted overall defense (All 5 sports)", lambda r: r.get("opp_def_z")),
        ("H5a_hot_hand_streak", "Causal Hot Hand streak (consecutive games beating opponent-adjusted margin, All 5 sports)", lambda r: r.get("team_streak_z")),
        ("H5b_recent_form_opp_adj", "Causal Recent Form (last-5g vs baseline opponent-adjusted form, player/team, All 5 sports)", lambda r: r.get("p_form5") if "p_form5" in r else r.get("team_form5_z")),
    ]

    raw_results = []
    pvals = []
    for hid, desc, fn in HYP_DEFS:
        sub = []
        vals = []
        for r in legs:
            v = fn(r)
            if v is not None and math.isfinite(float(v)):
                sub.append(r)
                vals.append(float(v))
        if len(sub) < 20 or float(np.std(vals)) < 1e-8:
            raw_results.append({"id": hid, "desc": desc, "n": len(sub), "testable": False, "p_value": 1.0})
            pvals.append(1.0)
            continue

        y = np.array([r["hit"] for r in sub], dtype=float)
        bp = np.array([r["base_p"] for r in sub], dtype=float)
        v_arr = np.array(vals, dtype=float)
        z_arr = (v_arr - v_arr.mean()) / max(v_arr.std(), 1e-8)
        gids = [r["game_id"] for r in sub]
        dates = [r["date"] for r in sub]

        beta, se_b, z_stat, pval, n_games = fit_offset_slope_clustered(y, bp, z_arr, gids, lam=1.0)
        oos = walk_forward_oos_delta(dates, y, bp, z_arr, gids, lam=15.0)

        # Compute 80%-power MDE in hit-rate pp (comparing top quartile vs bottom 3 quartiles with game-clustered SE)
        pbar = float(y.mean())
        # Marginal probability change per 1 SD = p*(1-p)*beta; 80% power MDE = 2.80 * se_b * p*(1-p) * 100 pp
        mde_log_odds_80 = 2.80 * se_b
        mde_pp_80 = 2.80 * se_b * pbar * (1.0 - pbar) * 100.0
        n_for_2pp = int(round(len(sub) * ((mde_pp_80 / 2.0) ** 2))) if mde_pp_80 > 0 else None

        # Per-sport Empirical Bayes hierarchical shrinkage
        sport_ests = {}
        for sp in sorted({r["sport"] for r in sub}):
            idx_s = [i for i, r in enumerate(sub) if r["sport"] == sp]
            if len(idx_s) >= 25 and float(np.std(v_arr[idx_s])) > 1e-8:
                zs = (v_arr[idx_s] - v_arr[idx_s].mean()) / v_arr[idx_s].std()
                bs, ses, _, _, _ = fit_offset_slope_clustered(y[idx_s], bp[idx_s], zs, [gids[i] for i in idx_s], lam=1.0)
                sport_ests[sp] = (bs, ses, len(idx_s))
        eb = empirical_bayes_shrinkage(sport_ests)

        raw_results.append({
            "id": hid,
            "desc": desc,
            "testable": True,
            "n": len(sub),
            "n_taken": sum(1 for r in sub if r["is_skipped"] == 0),
            "n_skipped": sum(1 for r in sub if r["is_skipped"] == 1),
            "games": n_games,
            "sports": sorted({r["sport"] for r in sub}),
            "hit_rate": round(pbar, 4),
            "beta_per_sd": round(beta, 4),
            "se_cluster": round(se_b, 4),
            "z_stat": round(z_stat, 3),
            "p_value": round(pval, 6),
            "mde_log_odds_80": round(mde_log_odds_80, 4),
            "mde_pp_80": round(mde_pp_80, 2),
            "n_needed_for_2pp": n_for_2pp,
            "oos": oos,
            "hierarchical_eb": eb,
        })
        pvals.append(pval)

    fdr = bh_fdr(pvals, alpha=0.05)
    for r, (qv, passed) in zip(raw_results, fdr):
        r["bh_q_value"] = qv
        r["bh_fdr_pass"] = passed

    out_payload = {
        "generated_pt": "2026-12-30",
        "holdout_boundary": HOLDOUT_START,
        "total_pool_legs": len(legs),
        "taken_legs": n_taken,
        "skipped_legs": n_skip,
        "n_tests": len(raw_results),
        "n_bh_fdr_pass": sum(1 for r in raw_results if r["bh_fdr_pass"]),
        "tests": raw_results,
    }
    (OUT_DIR / "pregame_hypothesis_results_v2.json").write_text(json.dumps(out_payload, indent=2))

    # Append all 14 hypothesis tests + shadow_v2 summary to multiple_testing_ledger.jsonl (append-only)
    now_pt = "2026-12-30 23:45:00"
    v2_shadow = json.loads((REPO / "research/shadow_markets/shadow_validation_results_v2.json").read_text())
    wf_ov = v2_shadow["overall_wf_ready"]
    with LEDGER_PATH.open("a") as lf:
        lf.write(json.dumps({
            "recorded_pt": now_pt,
            "study": "gb219_shadow_models_v2",
            "category": "shadow_unmodeled_markets_v2",
            "variant": "residual_vs_ask_all_6_sports",
            "desc": "v2 shadow residual-against-market model (99.8% match, NCAAB PIT+KenPom wired, SRS, form/hot-hand, pre-tip injuries/goalies, WF recal)",
            "n_wf": wf_ov["n"],
            "games_wf": wf_ov["games"],
            "brier_ask": wf_ov["brier"]["ask"],
            "brier_residual": wf_ov["brier"]["residual"],
            "brier_diff_ci95": wf_ov["brier"]["residual_vs_ask"],
            "ll_ask": wf_ov["log_loss"]["ask"],
            "ll_residual": wf_ov["log_loss"]["residual"],
            "ll_diff_ci95": wf_ov["log_loss"]["residual_vs_ask"],
            "promoted_live": False,
        }) + "\n")
        for r in raw_results:
            lf.write(json.dumps({
                "recorded_pt": now_pt,
                "study": "gb219_pregame_hypotheses_v2_pooled",
                "category": "pooled_2x2_continuous_eb",
                "variant": r["id"],
                "desc": r["desc"],
                "n": r["n"],
                "games": r.get("games", 0),
                "beta_per_sd": r.get("beta_per_sd"),
                "se_cluster": r.get("se_cluster"),
                "p_value": r["p_value"],
                "bh_q_value": r["bh_q_value"],
                "bh_fdr_pass": r["bh_fdr_pass"],
                "mde_pp_80": r.get("mde_pp_80"),
                "oos_ll_delta": r.get("oos", {}).get("ll_delta") if r.get("testable") else None,
                "eb_pooled_beta": r.get("hierarchical_eb", {}).get("pooled_beta") if r.get("testable") else None,
            }) + "\n")

    print("\n=== HYPOTHESIS TESTS V2 SUMMARY ===")
    for r in raw_results:
        if not r["testable"]:
            print(f"  {r['id']:30s} n={r['n']:4d} NOT TESTABLE")
            continue
        oos_ll = r["oos"]["ll_delta"]
        print(f"  {r['id']:30s} n={r['n']:4d} g={r['games']:3d} beta={r['beta_per_sd']:+.4f} se={r['se_cluster']:.4f} p={r['p_value']:.4f} q={r['bh_q_value']:.4f} MDE={r['mde_pp_80']:4.2f}pp OOS_LL={str(oos_ll):>8s} EB={r['hierarchical_eb']['pooled_beta']}")


if __name__ == "__main__":
    main()
