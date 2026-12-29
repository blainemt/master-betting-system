#!/usr/bin/env python3
"""Preregistered NCAAB tests: scout-2026-12-02-144 (rest differential)
and scout-2026-12-02-147 (roster-continuity drift & carry-over refit).

PREREG.md committed FIRST at 1e9884249.
Read-only on data/cbb/ and research/cbb/. Zero Kalshi calls, zero live DB reads.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
DATA = ROOT / "data" / "cbb"
OUT = ROOT / "research" / "codex_manager" / "ncaab_rest_continuity"
SIGMA_PRIOR_DIR = ROOT / "research" / "codex_manager" / "ncaab_sigma_prior"
sys.path.insert(0, str(SIGMA_PRIOR_DIR))

from run_tests import (  # noqa: E402
    BASE_CONFIG,
    N_BOOT,
    Ratings,
    RatingEngineCopy,
    SEED,
    Z95,
    cluster_boot_mean_ci,
    wilson_ci,
)
from scipy import sparse  # noqa: E402
from scipy.sparse.linalg import lsqr, spsolve  # noqa: E402

HIGH_MAJOR_CONFS = {2, 4, 7, 8, 23}  # ACC, Big East, Big Ten, Big 12, SEC


def to_conf_int(val):
    if pd.isna(val):
        return None
    try:
        return int(float(val))
    except Exception:
        return None


def american_profit_per_dollar(odds):
    o = float(odds)
    if o > 0:
        return o / 100.0
    elif o < 0:
        return 100.0 / abs(o)
    return 0.0


def american_implied_prob(odds):
    o = float(odds)
    if o > 0:
        return 100.0 / (o + 100.0)
    elif o < 0:
        return abs(o) / (abs(o) + 100.0)
    return 0.5


def cluster_ols(y: np.ndarray, X: np.ndarray, cluster_ids: np.ndarray, days: np.ndarray,
                names: list[str], n_boot: int = N_BOOT, seed: int = SEED):
    """OLS with Liang-Zeger team-clustered SEs and date-clustered bootstrap 95% CIs."""
    y = np.asarray(y, dtype=float)
    X = np.asarray(X, dtype=float)
    n, k = X.shape
    if n <= k + 5:
        return {"n": int(n), "error": "insufficient_n"}
    XtX = X.T @ X
    try:
        XtX_inv = np.linalg.inv(XtX)
    except np.linalg.LinAlgError:
        XtX_inv = np.linalg.pinv(XtX)
    beta = XtX_inv @ (X.T @ y)
    resid = y - X @ beta

    # Team-clustered sandwich variance
    uniq_c, inv_c = np.unique(cluster_ids, return_inverse=True)
    G = len(uniq_c)
    meat = np.zeros((k, k))
    scores = X * resid[:, None]
    for g in range(G):
        sg = scores[inv_c == g].sum(axis=0)
        meat += np.outer(sg, sg)
    dof = (G / max(1, G - 1)) * ((n - 1) / max(1, n - k))
    vcov = dof * XtX_inv @ meat @ XtX_inv
    se = np.sqrt(np.maximum(np.diag(vcov), 0.0))

    # Date-clustered bootstrap CI on coefficients
    uniq_d, inv_d = np.unique(days, return_inverse=True)
    Gd = len(uniq_d)
    # Precompute sufficient stats per date for fast exact bootstrap
    XX_d = np.zeros((Gd, k, k))
    Xy_d = np.zeros((Gd, k))
    for i in range(Gd):
        m = inv_d == i
        Xd = X[m]
        yd = y[m]
        XX_d[i] = Xd.T @ Xd
        Xy_d[i] = Xd.T @ yd

    rng = np.random.default_rng(seed)
    boot_b = np.full((n_boot, k), np.nan)
    for b in range(n_boot):
        idx = rng.integers(0, Gd, size=Gd)
        XXb = XX_d[idx].sum(axis=0)
        Xyb = Xy_d[idx].sum(axis=0)
        try:
            boot_b[b] = np.linalg.solve(XXb, Xyb)
        except np.linalg.LinAlgError:
            boot_b[b] = np.linalg.pinv(XXb) @ Xyb

    out = {"n": int(n), "n_clusters_team": int(G), "n_dates": int(Gd), "coefs": {}}
    for j, nm in enumerate(names):
        col = boot_b[:, j]
        col = col[np.isfinite(col)]
        lo, hi = np.quantile(col, [0.025, 0.975]) if len(col) else (np.nan, np.nan)
        t_stat = float(beta[j] / se[j]) if se[j] > 0 else None
        out["coefs"][nm] = {
            "beta": float(beta[j]),
            "se_team_cl": float(se[j]),
            "t_team_cl": t_stat,
            "boot_ci95": [float(lo), float(hi)],
            "boot_se": float(col.std(ddof=1)) if len(col) > 1 else None,
            "p_gt_0_boot": float(np.mean(col > 0.0)) if len(col) else None,
        }
    return out


def compute_rest_gaps(games: pd.DataFrame, d1_only: bool = True) -> pd.DataFrame:
    """Compute per-team calendar day gap (ET date) strictly prior to each game."""
    g = games.copy()
    g["start_dt"] = pd.to_datetime(g["start_utc"], utc=True, errors="coerce")
    g["et_date"] = g["start_dt"].dt.tz_convert("America/New_York").dt.date
    g["home_conf_i"] = g["home_conference"].apply(to_conf_int)
    g["away_conf_i"] = g["away_conference"].apply(to_conf_int)
    g["is_d1_game"] = g["home_conf_i"].notna() & g["away_conf_i"].notna()
    g = g.sort_values(["season", "start_dt", "game_id"]).reset_index(drop=True)

    col_h = "home_gap" if d1_only else "home_gap_all"
    col_a = "away_gap" if d1_only else "away_gap_all"
    h_gaps = np.full(len(g), np.nan)
    a_gaps = np.full(len(g), np.nan)

    for season, grp in g.groupby("season", sort=True):
        last_date = {}
        for idx, row in grp.iterrows():
            if not row["final"] or pd.isna(row["et_date"]):
                continue
            if d1_only and not row["is_d1_game"]:
                continue
            d = row["et_date"]
            hid = int(row["home_id"])
            aid = int(row["away_id"])
            if hid in last_date:
                h_gaps[idx] = (d - last_date[hid]).days
            if aid in last_date:
                a_gaps[idx] = (d - last_date[aid]).days
            last_date[hid] = d
            last_date[aid] = d

    return pd.DataFrame({"game_id": g["game_id"], col_h: h_gaps, col_a: a_gaps})


class ClippedRatingEngine(RatingEngineCopy):
    """Same exact engine as RatingEngineCopy, except retention is clipped to [0, 1]."""

    def _precompute_season_data(self, seasons=(2023, 2024, 2025, 2026, 2027)):
        if hasattr(self, "_precomp"):
            return self._precomp
        self._precomp = {}
        snap_parsed = [(pd.Timestamp(s["fetched_at"]), {int(k): v for k, v in s["teams"].items()}) for s in self.roster_snapshots]
        for season in seasons:
            sg = self.games[self.games.season == season].sort_values(["game_day", "start_utc", "game_id"]).reset_index(drop=True)
            sv = sg[sg.box_valid & sg.final].copy()
            d1 = set(sg.loc[sg.home_conference.notna(), "home_id"]) | set(sg.loc[sg.away_conference.notna(), "away_id"])
            cfg, n = self.config, self.n
            baseline = np.array([0.0 if t in d1 else cfg["new_non_d1_off"] for t in self.ids])

            prev_mins_by_team = {}
            if (season - 1) in self.part_by_season:
                pp = self.part_by_season[season - 1]
                mins = pp.groupby(["team_id", "athlete_id"]).minutes.sum()
                for (tid, aid), v in mins.items():
                    prev_mins_by_team.setdefault(int(tid), {})[int(aid)] = float(v)
            prev_totals = {tid: sum(d.values()) for tid, d in prev_mins_by_team.items()}
            curr_part = self.part_by_season.get(season, pd.DataFrame(columns=["game_id", "team_id", "athlete_id"]))
            gid_to_players = {}
            if len(curr_part):
                for gid, tid, aid in zip(curr_part.game_id.to_numpy(), curr_part.team_id.to_numpy(), curr_part.athlete_id.to_numpy()):
                    gid_to_players.setdefault(gid, []).append((int(tid), int(aid)))

            # Precompute cumulative normal equation blocks incrementally per day
            day_list = []
            seen_pairs = set()
            seen_teams = set()
            AtA_cum = sparse.csr_matrix((2 * n, 2 * n))
            Aty_cum = np.zeros(2 * n)
            tAtA_cum = sparse.csr_matrix((n, n))
            tAty_cum = np.zeros(n)
            counts_cum = np.zeros(n)
            eff_day = float(cfg["league_efficiency"])

            for day, day_df in sg.groupby("game_day", sort=True):
                # Continuity snapshot strictly as-of day start ET -> UTC
                continuity = np.full(n, cfg["unknown_continuity"])
                sources = ["unknown_league_prior"] * n
                if season > 2023:
                    for tid, d_map in prev_mins_by_team.items():
                        i = self.index.get(tid)
                        if i is not None and tid in seen_teams and prev_totals[tid] > 0:
                            continuity[i] = sum(v for aid, v in d_map.items() if (tid, aid) in seen_pairs) / prev_totals[tid]
                            sources[i] = "earlier_games_returning_minutes"
                    if season == 2027 and snap_parsed:
                        cutoff = pd.Timestamp(day, tz="America/New_York").tz_convert("UTC")
                        avail = [s for s in snap_parsed if s[0] <= cutoff]
                        if avail:
                            _, rc_map = max(avail, key=lambda x: x[0])
                            for team, frac in rc_map.items():
                                if team in self.index:
                                    ii = self.index[team]
                                    continuity[ii], sources[ii] = frac, "current_roster_snapshot"

                pred_games = []
                for row in day_df.itertuples(index=False):
                    if not (row.box_valid and row.final):
                        continue
                    pred_games.append((row.game_id, self.index[int(row.home_id)], self.index[int(row.away_id)], bool(row.neutral)))

                day_list.append({
                    "day": day,
                    "n_seen": int(counts_cum.sum()),
                    "counts": counts_cum.copy(),
                    "continuity": continuity,
                    "sources": sources,
                    "AtA": AtA_cum.copy(),
                    "Aty": Aty_cum.copy(),
                    "tAtA": tAtA_cum.copy(),
                    "tAty": tAty_cum.copy(),
                    "pred_games": pred_games,
                })

                # Update cumulative stats with valid games on this day
                dv = day_df[day_df.box_valid & day_df.final]
                if len(dv):
                    h = dv.home_id.map(self.index).to_numpy(int)
                    a = dv.away_id.map(self.index).to_numpy(int)
                    np.add.at(counts_cum, h, 1)
                    np.add.at(counts_cum, a, 1)
                    m = len(dv)
                    rr = np.repeat(np.arange(2 * m), 2)
                    cc = np.column_stack([np.r_[h, a], n + np.r_[a, h]]).ravel()
                    vv = np.tile([1.0, -1.0], 2 * m)
                    D = sparse.csr_matrix((vv, (rr, cc)), shape=(2 * m, 2 * n))
                    hc = cfg["home_points"] * (~dv.neutral).to_numpy() * 50.0 / dv.possessions.to_numpy()
                    y = np.r_[
                        dv.home_score.to_numpy() / dv.possessions.to_numpy() * 100.0 - hc,
                        dv.away_score.to_numpy() / dv.possessions.to_numpy() * 100.0 + hc,
                    ] - eff_day
                    AtA_cum = AtA_cum + (D.T @ D)
                    Aty_cum = Aty_cum + (D.T @ y)

                    tD = sparse.csr_matrix(
                        (np.full(2 * m, 0.5), (np.repeat(np.arange(m), 2), np.column_stack([h, a]).ravel())),
                        shape=(m, n),
                    )
                    ty = dv.tempo.to_numpy() - cfg["league_tempo"]
                    tAtA_cum = tAtA_cum + (tD.T @ tD)
                    tAty_cum = tAty_cum + (tD.T @ ty)

                for gid in day_df.game_id.to_numpy():
                    if gid in gid_to_players:
                        for tid, aid in gid_to_players[gid]:
                            seen_pairs.add((tid, aid))
                            seen_teams.add(tid)

            cont_end = np.full(n, cfg["unknown_continuity"])
            if season > 2023:
                for tid, d_map in prev_mins_by_team.items():
                    i = self.index.get(tid)
                    if i is not None and tid in seen_teams and prev_totals[tid] > 0:
                        cont_end[i] = sum(v for aid, v in d_map.items() if (tid, aid) in seen_pairs) / prev_totals[tid]

            self._precomp[season] = {
                "baseline": baseline,
                "days": day_list,
                "end_AtA": AtA_cum,
                "end_Aty": Aty_cum,
                "end_tAtA": tAtA_cum,
                "end_tAty": tAty_cum,
                "end_counts": counts_cum,
                "end_cont": cont_end,
            }
        return self._precomp

    def run_all_clipped_fast(self, seasons=(2023, 2024, 2025, 2026, 2027), return_meta=False):
        pre = self._precompute_season_data(seasons)
        cfg, n = self.config, self.n
        w2 = float(cfg["prior_games"])
        tw2 = float(cfg["tempo_prior_weight"])
        I2n = sparse.eye(2 * n, format="csc") * w2
        In = sparse.eye(n, format="csc") * tw2
        prev = None
        rows = []
        for season in seasons:
            sd = pre[season]
            baseline = sd["baseline"]
            if prev is not None:
                prev_counts, prev_o, prev_d, prev_t = prev
                known = prev_counts >= 8
            else:
                prev_counts = np.zeros(n)
                known = np.zeros(n, dtype=bool)
                prev_o = prev_d = prev_t = np.zeros(n)

            for dinfo in sd["days"]:
                cont = dinfo["continuity"]
                if prev is None:
                    po = baseline
                    pd_ = baseline
                    pt = np.zeros(n)
                else:
                    ret = np.clip(cfg["retention_floor"] + cfg["retention_continuity"] * cont, 0.0, 1.0)
                    po = np.where(known, prev_o * ret, baseline)
                    pd_ = np.where(known, prev_d * ret, baseline)
                    pt = np.where(known, prev_t * cfg["tempo_retention"], 0.0)
                if dinfo["n_seen"] == 0:
                    o_vec, d_vec, t_vec = po, pd_, pt
                elif not dinfo["pred_games"]:
                    continue
                else:
                    prior = np.r_[po, pd_]
                    sol = spsolve((dinfo["AtA"] + I2n).tocsc(), dinfo["Aty"] + w2 * prior)
                    o_vec, d_vec = sol[:n], sol[n:]
                    t_vec = spsolve((dinfo["tAtA"] + In).tocsc(), dinfo["tAty"] + tw2 * pt)
                cnt = dinfo["counts"]
                day = dinfo["day"]
                srcs = dinfo["sources"]
                for gid, hi, ai, neut in dinfo["pred_games"]:
                    pace = float(np.clip(cfg["league_tempo"] + 0.5 * (t_vec[hi] + t_vec[ai]), 50, 85))
                    hca = cfg["home_points"] * (not neut)
                    rm = pace / 100.0 * (o_vec[hi] + d_vec[hi] - o_vec[ai] - d_vec[ai]) + hca
                    if return_meta:
                        rows.append({
                            "game_id": gid, "season": int(season), "game_day": day,
                            "raw_margin": float(rm),
                            "min_games": int(min(cnt[hi], cnt[ai])),
                            "home_games": int(cnt[hi]), "away_games": int(cnt[ai]),
                            "home_continuity": float(cont[hi]), "away_continuity": float(cont[ai]),
                            "home_continuity_source": srcs[hi], "away_continuity_source": srcs[ai],
                        })
                    else:
                        rows.append((gid, float(rm)))

            # End-of-season update
            if prev is None:
                po_e, pd_e, pt_e = baseline, baseline, np.zeros(n)
            else:
                ret_e = np.clip(cfg["retention_floor"] + cfg["retention_continuity"] * sd["end_cont"], 0.0, 1.0)
                po_e = np.where(known, prev_o * ret_e, baseline)
                pd_e = np.where(known, prev_d * ret_e, baseline)
                pt_e = np.where(known, prev_t * cfg["tempo_retention"], 0.0)
            sol_e = spsolve((sd["end_AtA"] + I2n).tocsc(), sd["end_Aty"] + w2 * np.r_[po_e, pd_e])
            t_e = spsolve((sd["end_tAtA"] + In).tocsc(), sd["end_tAty"] + tw2 * pt_e)
            prev = (sd["end_counts"], sol_e[:n], sol_e[n:], t_e)

        if return_meta:
            return pd.DataFrame(rows)
        return pd.DataFrame(rows, columns=["game_id", "raw_margin"])

    def run_all_clipped(self, seasons=(2023, 2024, 2025, 2026, 2027), max_day_2027=None):
        rows = []
        for season in seasons:
            sg = self.games[self.games.season == season].copy()
            if season == 2027 and max_day_2027 is not None:
                sg = sg[sg.game_day <= max_day_2027].copy()
            sg = sg.sort_values(["game_day", "start_utc", "game_id"]).reset_index(drop=True)
            season_valid_all = sg[sg.box_valid & sg.final].copy()

            prev_mins_by_team = {}
            if self.previous is not None and (season - 1) in self.part_by_season:
                pp = self.part_by_season[season - 1]
                mins = pp.groupby(["team_id", "athlete_id"]).minutes.sum()
                for (tid, aid), v in mins.items():
                    prev_mins_by_team.setdefault(int(tid), {})[int(aid)] = float(v)
            prev_totals = {tid: sum(d.values()) for tid, d in prev_mins_by_team.items()}
            curr_part = self.part_by_season.get(season, pd.DataFrame(columns=["game_id", "team_id", "athlete_id"]))
            gid_to_players = {}
            if len(curr_part):
                for gid, tid, aid in zip(curr_part.game_id.to_numpy(), curr_part.team_id.to_numpy(), curr_part.athlete_id.to_numpy()):
                    gid_to_players.setdefault(gid, []).append((int(tid), int(aid)))

            d1 = set(sg.loc[sg.home_conference.notna(), "home_id"]) | set(sg.loc[sg.away_conference.notna(), "away_id"])
            cfg, n = self.config, self.n
            baseline = np.array([0.0 if t in d1 else cfg["new_non_d1_off"] for t in self.ids])

            seen_pairs = set()
            seen_teams = set()

            for day, day_df in sg.groupby("game_day", sort=True):
                before_valid = season_valid_all[season_valid_all.game_day < day]
                eff_day = float(cfg["league_efficiency"])
                continuity = np.full(n, cfg["unknown_continuity"])
                sources = ["unknown_league_prior"] * n
                prev_counts = np.zeros(n)

                if self.previous is None:
                    prior_o = baseline.copy()
                    prior_d = baseline.copy()
                    prior_t = np.zeros(n)
                else:
                    for tid, d_map in prev_mins_by_team.items():
                        i = self.index.get(tid)
                        if i is not None and tid in seen_teams and prev_totals[tid] > 0:
                            ret_m = sum(v for aid, v in d_map.items() if (tid, aid) in seen_pairs)
                            continuity[i] = ret_m / prev_totals[tid]
                            sources[i] = "earlier_games_returning_minutes"
                    cutoff = pd.Timestamp(day, tz="America/New_York").tz_convert("UTC")
                    roster_at, roster_continuity = self.roster_at, self.roster_continuity
                    if self.roster_snapshots:
                        available = [s for s in self.roster_snapshots if pd.Timestamp(s["fetched_at"]) <= cutoff]
                        roster_at, roster_continuity = None, {}
                        if available:
                            snapshot = max(available, key=lambda s: s["fetched_at"])
                            roster_at = pd.Timestamp(snapshot["fetched_at"])
                            roster_continuity = {int(k): v for k, v in snapshot["teams"].items()}
                    if season == 2027 and roster_at is not None and roster_at <= cutoff:
                        for team, fraction in roster_continuity.items():
                            if team in self.index:
                                i = self.index[team]
                                continuity[i], sources[i] = fraction, "current_roster_snapshot"
                    retention = np.clip(cfg["retention_floor"] + cfg["retention_continuity"] * continuity, 0.0, 1.0)
                    prev_counts = self.previous.counts.copy()
                    known = prev_counts >= 8
                    prior_o = np.where(known, self.previous.offense * retention, baseline)
                    prior_d = np.where(known, self.previous.defense * retention, baseline)
                    prior_t = np.where(known, self.previous.tempo * cfg["tempo_retention"], 0.0)

                counts = np.zeros(n)
                if len(before_valid) == 0:
                    rating = Ratings(self.ids, prior_o, prior_d, prior_t, counts, prev_counts, continuity, sources)
                else:
                    h = before_valid.home_id.map(self.index).to_numpy(int)
                    a = before_valid.away_id.map(self.index).to_numpy(int)
                    for i in np.concatenate([h, a]):
                        counts[i] += 1
                    m = len(before_valid)
                    rr = np.repeat(np.arange(2 * m), 2)
                    cc = np.column_stack([np.r_[h, a], n + np.r_[a, h]]).ravel()
                    vv = np.tile([1.0, -1.0], 2 * m)
                    design = sparse.csr_matrix((vv, (rr, cc)), shape=(2 * m, 2 * n))
                    hc = cfg["home_points"] * (~before_valid.neutral).to_numpy() * 50.0 / before_valid.possessions.to_numpy()
                    y = np.r_[
                        before_valid.home_score.to_numpy() / before_valid.possessions.to_numpy() * 100.0 - hc,
                        before_valid.away_score.to_numpy() / before_valid.possessions.to_numpy() * 100.0 + hc,
                    ] - eff_day
                    weight = np.sqrt(cfg["prior_games"])
                    prior = np.r_[prior_o, prior_d]
                    augmented = sparse.vstack([design, sparse.eye(2 * n) * weight], format="csr")
                    sol = lsqr(augmented, np.r_[y, weight * prior], atol=1e-7, btol=1e-7, iter_lim=150)[0]
                    tdesign = sparse.csr_matrix(
                        (np.full(2 * m, 0.5), (np.repeat(np.arange(m), 2), np.column_stack([h, a]).ravel())),
                        shape=(m, n),
                    )
                    tw = np.sqrt(cfg["tempo_prior_weight"])
                    tempo = lsqr(
                        sparse.vstack([tdesign, sparse.eye(n) * tw], format="csr"),
                        np.r_[before_valid.tempo.to_numpy() - cfg["league_tempo"], tw * prior_t],
                        atol=1e-7, btol=1e-7, iter_lim=100,
                    )[0]
                    rating = Ratings(self.ids, sol[:n], sol[n:], tempo, counts, prev_counts, continuity, sources)

                for row in day_df.itertuples(index=False):
                    hi = self.index[int(row.home_id)]
                    ai = self.index[int(row.away_id)]
                    if not (row.box_valid and row.final):
                        continue
                    pace = float(np.clip(cfg["league_tempo"] + 0.5 * (rating.tempo[hi] + rating.tempo[ai]), 50, 85))
                    hca = cfg["home_points"] * (not row.neutral)
                    raw_margin = pace / 100.0 * (rating.offense[hi] + rating.defense[hi] - rating.offense[ai] - rating.defense[ai]) + hca
                    rows.append({
                        "game_id": row.game_id,
                        "season": int(season),
                        "game_day": row.game_day,
                        "raw_margin": float(raw_margin),
                        "min_games": int(min(rating.counts[hi], rating.counts[ai])),
                        "home_games": int(rating.counts[hi]),
                        "away_games": int(rating.counts[ai]),
                        "home_continuity": float(rating.continuity[hi]),
                        "away_continuity": float(rating.continuity[ai]),
                        "home_continuity_source": rating.continuity_source[hi],
                        "away_continuity_source": rating.continuity_source[ai],
                    })
                    pass

                for gid in day_df.game_id.to_numpy():
                    if gid in gid_to_players:
                        for tid, aid in gid_to_players[gid]:
                            seen_pairs.add((tid, aid))
                            seen_teams.add(tid)

            # End-of-season ratings for carry-over to next season
            if len(season_valid_all):
                h = season_valid_all.home_id.map(self.index).to_numpy(int)
                a = season_valid_all.away_id.map(self.index).to_numpy(int)
                c_end = np.zeros(n)
                for i in np.concatenate([h, a]):
                    c_end[i] += 1
                m = len(season_valid_all)
                rr = np.repeat(np.arange(2 * m), 2)
                cc = np.column_stack([np.r_[h, a], n + np.r_[a, h]]).ravel()
                vv = np.tile([1.0, -1.0], 2 * m)
                design = sparse.csr_matrix((vv, (rr, cc)), shape=(2 * m, 2 * n))
                hc = cfg["home_points"] * (~season_valid_all.neutral).to_numpy() * 50.0 / season_valid_all.possessions.to_numpy()
                y = np.r_[
                    season_valid_all.home_score.to_numpy() / season_valid_all.possessions.to_numpy() * 100.0 - hc,
                    season_valid_all.away_score.to_numpy() / season_valid_all.possessions.to_numpy() * 100.0 + hc,
                ] - float(cfg["league_efficiency"])
                weight = np.sqrt(cfg["prior_games"])
                if self.previous is None:
                    prior = np.r_[baseline, baseline]
                    prior_t = np.zeros(n)
                else:
                    cont_end = np.full(n, cfg["unknown_continuity"])
                    for tid, d_map in prev_mins_by_team.items():
                        i = self.index.get(tid)
                        if i is not None and tid in seen_teams and prev_totals[tid] > 0:
                            cont_end[i] = sum(v for aid, v in d_map.items() if (tid, aid) in seen_pairs) / prev_totals[tid]
                    ret = np.clip(cfg["retention_floor"] + cfg["retention_continuity"] * cont_end, 0.0, 1.0)
                    known = self.previous.counts >= 8
                    prior = np.r_[
                        np.where(known, self.previous.offense * ret, baseline),
                        np.where(known, self.previous.defense * ret, baseline),
                    ]
                    prior_t = np.where(known, self.previous.tempo * cfg["tempo_retention"], 0.0)
                sol = lsqr(sparse.vstack([design, sparse.eye(2 * n) * weight], format="csr"),
                           np.r_[y, weight * prior], atol=1e-7, btol=1e-7, iter_lim=150)[0]
                tdesign = sparse.csr_matrix(
                    (np.full(2 * m, 0.5), (np.repeat(np.arange(m), 2), np.column_stack([h, a]).ravel())),
                    shape=(m, n),
                )
                tw = np.sqrt(cfg["tempo_prior_weight"])
                tempo = lsqr(sparse.vstack([tdesign, sparse.eye(n) * tw], format="csr"),
                             np.r_[season_valid_all.tempo.to_numpy() - cfg["league_tempo"], tw * prior_t],
                             atol=1e-7, btol=1e-7, iter_lim=100)[0]
                self.previous = Ratings(self.ids, sol[:n], sol[n:], tempo, c_end,
                                        np.zeros(n) if self.previous is None else self.previous.counts,
                                        np.full(n, cfg["unknown_continuity"]), ["end_of_season"] * n)
        return pd.DataFrame(rows)


def ats_summary(df: pd.DataFrame, rested_side_col: str, seed: int = SEED):
    """Evaluate rested side ATS vs closing spread at actual American odds."""
    sub = df[df[rested_side_col].isin(["home", "away"])].copy()
    if len(sub) == 0:
        return {"n_total": 0}
    home_rest = sub[rested_side_col] == "home"
    rest_margin = np.where(home_rest, sub["margin"], -sub["margin"])
    rest_close_margin = np.where(home_rest, -sub["home_spread"], sub["home_spread"])
    odds_raw = np.where(home_rest, sub["home_spread_odds"], sub["away_spread_odds"])
    missing_odds = int(pd.isna(odds_raw).sum())
    odds = np.where(pd.isna(odds_raw), -110.0, odds_raw.astype(float))

    diff = rest_margin - rest_close_margin
    wins = diff > 1e-9
    losses = diff < -1e-9
    pushes = ~(wins | losses)

    dec = sub[~pushes].copy()
    w = wins[~pushes].astype(float)
    o = odds[~pushes]
    prof = np.array([american_profit_per_dollar(x) for x in o])
    pnl = np.where(w == 1.0, prof, -1.0)
    imp = np.array([american_implied_prob(x) for x in o])

    n_w = int(wins.sum())
    n_l = int(losses.sum())
    n_p = int(pushes.sum())
    n_dec = n_w + n_l
    if n_dec == 0:
        return {"n_total": int(len(sub)), "w": n_w, "l": n_l, "p": n_p}

    win_ci_boot = cluster_boot_mean_ci(w, dec["game_day"].to_numpy(), seed=seed)
    roi_ci_boot = cluster_boot_mean_ci(pnl, dec["game_day"].to_numpy(), seed=seed + 1)
    return {
        "n_total": int(len(sub)),
        "w": n_w,
        "l": n_l,
        "p": n_p,
        "n_dec": int(n_dec),
        "missing_odds_filled_m110": missing_odds,
        "win_pct": float(n_w / n_dec),
        "wilson_ci95": wilson_ci(n_w, n_dec),
        "boot_win_ci95": win_ci_boot["ci95"],
        "n_dates": win_ci_boot["n_dates"],
        "avg_breakeven": float(imp.mean()),
        "edge_vs_breakeven": float(n_w / n_dec - imp.mean()),
        "roi_per_dollar": float(pnl.mean()),
        "roi_boot_ci95": roi_ci_boot["ci95"],
        "mean_margin_vs_close": float(diff.mean()),
    }


def fit_affine(raw: np.ndarray, y: np.ndarray):
    X = np.column_stack([np.ones(len(raw)), raw])
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    return float(b[0]), float(b[1])


def main():
    games = pd.read_parquet(DATA / "games.parquet")
    part = pd.read_parquet(DATA / "participation.parquet")
    close = pd.read_parquet(DATA / "closing_lines.parquet")
    feat_ref = pd.read_parquet(DATA / "features.parquet")
    prod_cal = json.loads((DATA / "production_calibration.json").read_text())

    # 1. Exact parity check using RatingEngineCopy (matches ncaab_sigma_prior)
    print("Running baseline RatingEngineCopy for exact parity...", flush=True)
    eng = ClippedRatingEngine(games, part, BASE_CONFIG)
    feat_all = eng.run_all_clipped_fast(seasons=(2023, 2024, 2025, 2026, 2027), return_meta=True)

    ref27 = feat_ref[feat_ref.season == 2027][["game_id", "raw_margin", "min_games", "home_continuity", "away_continuity"]]
    chk = feat_all[feat_all.season == 2027].merge(ref27, on="game_id", suffixes=("", "_ref"))
    parity = {
        "n_2027_ref": int(len(chk)),
        "max_abs_raw_margin_diff": float((chk["raw_margin"] - chk["raw_margin_ref"]).abs().max()),
        "max_abs_min_games_diff": int((chk["min_games"] - chk["min_games_ref"]).abs().max()),
        "max_abs_home_cont_diff": float((chk["home_continuity"] - chk["home_continuity_ref"]).abs().max()),
    }
    print("Parity (2027 through Dec 1):", parity, flush=True)

    # Also check parity of 2024-2026
    ref24_26 = feat_ref[feat_ref.season.isin([2024, 2025, 2026])][["game_id", "raw_margin", "min_games", "home_continuity"]]
    chk_h = feat_all[feat_all.season.isin([2024, 2025, 2026])].merge(ref24_26, on="game_id", suffixes=("", "_ref"))
    parity["n_2024_2026_ref"] = int(len(chk_h))
    parity["max_abs_raw_margin_diff_24_26"] = float((chk_h["raw_margin"] - chk_h["raw_margin_ref"]).abs().max())
    parity["max_abs_home_cont_diff_24_26"] = float((chk_h["home_continuity"] - chk_h["home_continuity_ref"]).abs().max())
    print("Parity (2024-2026):", parity["max_abs_raw_margin_diff_24_26"], parity["max_abs_home_cont_diff_24_26"], flush=True)

    # Build master evaluation table (final D-I-vs-D-I games, seasons 2024-2027)
    g = games[games.final & games.season.isin([2023, 2024, 2025, 2026, 2027])].copy()
    g["margin"] = g["home_score"].astype(float) - g["away_score"].astype(float)
    g["home_conf_i"] = g["home_conference"].apply(to_conf_int)
    g["away_conf_i"] = g["away_conference"].apply(to_conf_int)
    g["is_d1_game"] = g["home_conf_i"].notna() & g["away_conf_i"].notna()
    g["is_conf_game"] = (g["home_conf_i"] == g["away_conf_i"]) & g["is_d1_game"]
    g["is_high_major"] = g["home_conf_i"].isin(HIGH_MAJOR_CONFS) & g["away_conf_i"].isin(HIGH_MAJOR_CONFS)

    gaps_d1 = compute_rest_gaps(games, d1_only=True)
    gaps_all = compute_rest_gaps(games, d1_only=False)

    # Deduplicate closing_lines by game_id (lowest priority number first, latest fetched_at tie-break)
    cl = close.sort_values(["game_id", "priority", "fetched_at"]).drop_duplicates("game_id", keep="first")
    cl = cl[["game_id", "book", "phase", "home_spread", "away_spread", "home_spread_odds", "away_spread_odds"]]

    df = g[g.season.isin([2024, 2025, 2026, 2027]) & g.is_d1_game].merge(
        feat_all[["game_id", "raw_margin", "min_games", "home_games", "away_games",
                  "home_continuity", "away_continuity", "home_continuity_source", "away_continuity_source"]],
        on="game_id", how="inner"
    ).merge(gaps_d1, on="game_id", how="left").merge(gaps_all, on="game_id", how="left").merge(cl, on="game_id", how="left")

    # Baseline calibrated margin from production_calibration.json (fit on 2024-2026)
    m_int = float(prod_cal["targets"]["margin"]["intercept"])
    m_slp = float(prod_cal["targets"]["margin"]["slope"])
    df["cal_margin"] = m_int + m_slp * df["raw_margin"]
    df["close_margin"] = -df["home_spread"]
    df["resid_model"] = df["margin"] - df["cal_margin"]
    df["resid_close"] = df["margin"] - df["close_margin"]
    df["neutral_i"] = df["neutral"].astype(float)
    df["conf_i"] = df["is_conf_game"].astype(float)

    data_span = {
        s: {
            "n_d1_final": int((df.season == s).sum()),
            "n_with_close": int(((df.season == s) & df.home_spread.notna()).sum()),
            "min_day": str(df.loc[df.season == s, "game_day"].min()),
            "max_day": str(df.loc[df.season == s, "game_day"].max()),
        }
        for s in [2024, 2025, 2026, 2027]
    }
    print("Data span:", data_span, flush=True)

    # ============================================================
    # TEST 1: scout-2026-12-02-144 — NCAAB Rest Differential
    # ============================================================
    print("=== TEST 1: REST DIFFERENTIAL (#144) ===", flush=True)
    d144 = df[df.home_gap.notna() & df.away_gap.notna()].copy()
    d144["rest_diff_clip"] = np.clip(d144["home_gap"] - d144["away_gap"], -5.0, 5.0)
    d144["flag_a_side"] = np.where(
        (d144["home_gap"] >= 3) & (d144["away_gap"] == 1), "home",
        np.where((d144["away_gap"] >= 3) & (d144["home_gap"] == 1), "away", "none")
    )
    d144["flag_a_signed"] = np.where(d144["flag_a_side"] == "home", 1.0,
                                     np.where(d144["flag_a_side"] == "away", -1.0, 0.0))
    d144["flag_a_opp0_side"] = np.where(
        (d144["home_gap"] >= 3) & (d144["away_gap"] == 0), "home",
        np.where((d144["away_gap"] >= 3) & (d144["home_gap"] == 0), "away", "none")
    )
    d144["flag_a2_side"] = np.where(
        (d144["home_gap"] >= 3) & (d144["away_gap"] == 2), "home",
        np.where((d144["away_gap"] >= 3) & (d144["home_gap"] == 2), "away", "none")
    )
    d144["flag_n_side"] = np.where(
        (d144["home_gap"] >= 4) & (d144["away_gap"] == 3), "home",
        np.where((d144["away_gap"] >= 4) & (d144["home_gap"] == 3), "away", "none")
    )

    d144_cl = d144[d144.home_spread.notna()].copy()

    def rest_site(row):
        if row["flag_a_side"] == "none":
            return "none"
        if row["neutral"]:
            return "neutral_rested"
        return "home_rested" if row["flag_a_side"] == "home" else "away_rested"

    d144_cl["flag_a_site"] = d144_cl.apply(rest_site, axis=1)

    res_144 = {
        "n_with_both_gaps_d1": int(len(d144)),
        "n_with_both_gaps_and_close": int(len(d144_cl)),
        "defs_tried": 3,
        "bonferroni_factor_primary": 2,
        "flag_a_ats": {
            "train_2024_2026": ats_summary(d144_cl[d144_cl.season.isin([2024, 2025, 2026])], "flag_a_side"),
            "2024": ats_summary(d144_cl[d144_cl.season == 2024], "flag_a_side"),
            "2025": ats_summary(d144_cl[d144_cl.season == 2025], "flag_a_side"),
            "2026": ats_summary(d144_cl[d144_cl.season == 2026], "flag_a_side"),
            "holdout_2027": ats_summary(d144_cl[d144_cl.season == 2027], "flag_a_side"),
            "holdout_2027_post_dec2": ats_summary(d144_cl[(d144_cl.season == 2027) & (d144_cl.game_day >= "2026-12-03")], "flag_a_side"),
        },
        "flag_a_by_site_2024_2026": {
            site: ats_summary(d144_cl[d144_cl.season.isin([2024, 2025, 2026]) & (d144_cl.flag_a_site == site)], "flag_a_side")
            for site in ["home_rested", "away_rested", "neutral_rested"]
        },
        "flag_a_by_site_2027": {
            site: ats_summary(d144_cl[(d144_cl.season == 2027) & (d144_cl.flag_a_site == site)], "flag_a_side")
            for site in ["home_rested", "away_rested", "neutral_rested"]
        },
        "flag_a_opp0_sensitivity_2024_2026": ats_summary(d144_cl[d144_cl.season.isin([2024, 2025, 2026])], "flag_a_opp0_side"),
        "flag_a2_opp2_diag_2024_2026": ats_summary(d144_cl[d144_cl.season.isin([2024, 2025, 2026])], "flag_a2_side"),
        "flag_n_null_2024_2026": ats_summary(d144_cl[d144_cl.season.isin([2024, 2025, 2026])], "flag_n_side"),
        "flag_n_null_2027": ats_summary(d144_cl[d144_cl.season == 2027], "flag_n_side"),
    }

    # Sensitivity: gap_all (including non-D1)
    d144_all_cl = d144_cl[d144_cl.home_gap_all.notna() & d144_cl.away_gap_all.notna()].copy()
    d144_all_cl["flag_a_all_side"] = np.where(
        (d144_all_cl["home_gap_all"] >= 3) & (d144_all_cl["away_gap_all"] == 1), "home",
        np.where((d144_all_cl["away_gap_all"] >= 3) & (d144_all_cl["home_gap_all"] == 1), "away", "none")
    )
    res_144["flag_a_gap_all_sens_2024_2026"] = ats_summary(d144_all_cl[d144_all_cl.season.isin([2024, 2025, 2026])], "flag_a_all_side")

    # OLS vs close and vs model
    def run_rest_ols(sub: pd.DataFrame, target_col: str, pred_col: str):
        X = np.column_stack([np.ones(len(sub)), sub[pred_col].to_numpy(), sub["neutral_i"].to_numpy(), sub["conf_i"].to_numpy()])
        return cluster_ols(sub[target_col].to_numpy(), X, sub["home_id"].to_numpy(), sub["game_day"].to_numpy(),
                           ["intercept", pred_col, "neutral", "is_conf"])

    tr_cl = d144_cl[d144_cl.season.isin([2024, 2025, 2026])]
    ho_cl = d144_cl[d144_cl.season == 2027]
    tr_m = d144[d144.season.isin([2024, 2025, 2026])]
    ho_m = d144[d144.season == 2027]
    ho_m_p2 = d144[(d144.season == 2027) & (d144.game_day >= "2026-12-03")]

    res_144["ols_vs_close"] = {
        "train_2024_2026_cont": run_rest_ols(tr_cl, "resid_close", "rest_diff_clip"),
        "train_2024_2026_flaga": run_rest_ols(tr_cl, "resid_close", "flag_a_signed"),
        "holdout_2027_cont": run_rest_ols(ho_cl, "resid_close", "rest_diff_clip"),
        "holdout_2027_flaga": run_rest_ols(ho_cl, "resid_close", "flag_a_signed"),
        "by_season_cont": {str(s): run_rest_ols(d144_cl[d144_cl.season == s], "resid_close", "rest_diff_clip") for s in [2024, 2025, 2026, 2027]},
    }
    res_144["ols_vs_model"] = {
        "train_2024_2026_cont": run_rest_ols(tr_m, "resid_model", "rest_diff_clip"),
        "train_2024_2026_flaga": run_rest_ols(tr_m, "resid_model", "flag_a_signed"),
        "holdout_2027_cont": run_rest_ols(ho_m, "resid_model", "rest_diff_clip"),
        "holdout_2027_flaga": run_rest_ols(ho_m, "resid_model", "flag_a_signed"),
        "by_season_cont": {str(s): run_rest_ols(d144[d144.season == s], "resid_model", "rest_diff_clip") for s in [2024, 2025, 2026, 2027]},
    }

    # OOS model improvement check using beta_rest fit on 2024-2026
    b_rest = res_144["ols_vs_model"]["train_2024_2026_cont"]["coefs"]["rest_diff_clip"]["beta"]
    oos_rest = {}
    for label, sub in [("2027_all", ho_m), ("2027_post_dec2", ho_m_p2)]:
        e0 = (sub["margin"] - sub["cal_margin"]).to_numpy()
        e1 = (sub["margin"] - (sub["cal_margin"] + b_rest * sub["rest_diff_clip"])).to_numpy()
        d_ae = np.abs(e1) - np.abs(e0)
        d_se = e1**2 - e0**2
        oos_rest[label] = {
            "n": int(len(sub)),
            "beta_rest_train": float(b_rest),
            "mae_base": float(np.abs(e0).mean()),
            "mae_plus_rest": float(np.abs(e1).mean()),
            "d_mae_boot": cluster_boot_mean_ci(d_ae, sub["game_day"].to_numpy()),
            "rmse_base": float(np.sqrt((e0**2).mean())),
            "rmse_plus_rest": float(np.sqrt((e1**2).mean())),
            "d_mse_boot": cluster_boot_mean_ci(d_se, sub["game_day"].to_numpy()),
        }
    res_144["oos_model_plus_rest"] = oos_rest

    # Kill rule evaluation (#144)
    fa_tr = res_144["flag_a_ats"]["train_2024_2026"]
    fa_24 = res_144["flag_a_ats"]["2024"]["win_pct"] - 0.5
    fa_25 = res_144["flag_a_ats"]["2025"]["win_pct"] - 0.5
    fa_26 = res_144["flag_a_ats"]["2026"]["win_pct"] - 0.5
    signs = [fa_24 > 0, fa_25 > 0, fa_26 > 0]
    ci_includes_50 = fa_tr["wilson_ci95"][0] <= 0.5 <= fa_tr["wilson_ci95"][1]
    sign_flips = not (all(signs) or not any(signs))
    verdict_144 = "FAIL_KILL" if (ci_includes_50 or sign_flips or fa_tr["win_pct"] <= 0.5) else (
        "PASS" if (res_144["flag_a_ats"]["holdout_2027"]["win_pct"] > 0.5) else "FAIL_HOLDOUT"
    )
    res_144["verdict"] = verdict_144
    res_144["kill_checks"] = {
        "train_wilson_ci_includes_50": bool(ci_includes_50),
        "sign_flips_2024_2026": bool(sign_flips),
        "season_edges_vs_50": {"2024": float(fa_24), "2025": float(fa_25), "2026": float(fa_26)},
    }
    print(f"#144 Verdict: {verdict_144} | train Flag A: {fa_tr['w']}-{fa_tr['l']} ({fa_tr['win_pct']:.4f}) CI {fa_tr['wilson_ci95']} ROI {fa_tr['roi_per_dollar']:.4f}", flush=True)
    print(f"#144 2027 holdout Flag A: {res_144['flag_a_ats']['holdout_2027'].get('w')}-{res_144['flag_a_ats']['holdout_2027'].get('l')} ({res_144['flag_a_ats']['holdout_2027'].get('win_pct')})", flush=True)

    # ============================================================
    # TEST 2: scout-2026-12-02-147 — Roster-Continuity Drift & Refit
    # ============================================================
    print("=== TEST 2: ROSTER-CONTINUITY DRIFT (#147) ===", flush=True)
    d147 = df.copy()
    d147["cont_diff"] = d147["home_continuity"] - d147["away_continuity"]
    d147["g_bucket"] = np.where(d147["min_games"] < 5, "1-5",
                                np.where(d147["min_games"] < 12, "6-12", "13+"))

    # Mean continuity by season and tier (using home+away team-appearances)
    cont_means = {}
    for s in [2024, 2025, 2026, 2027]:
        sub = d147[d147.season == s]
        hm_vals = np.r_[sub.loc[sub.home_conf_i.isin(HIGH_MAJOR_CONFS), "home_continuity"].to_numpy(),
                        sub.loc[sub.away_conf_i.isin(HIGH_MAJOR_CONFS), "away_continuity"].to_numpy()]
        ot_vals = np.r_[sub.loc[~sub.home_conf_i.isin(HIGH_MAJOR_CONFS), "home_continuity"].to_numpy(),
                        sub.loc[~sub.away_conf_i.isin(HIGH_MAJOR_CONFS), "away_continuity"].to_numpy()]
        cont_means[str(s)] = {
            "all_mean": float(np.r_[hm_vals, ot_vals].mean()),
            "high_major_mean": float(hm_vals.mean()) if len(hm_vals) else None,
            "other_mean": float(ot_vals.mean()) if len(ot_vals) else None,
            "sources": sub["home_continuity_source"].value_counts().to_dict(),
        }

    def run_cont_ols(sub: pd.DataFrame, target_col: str):
        sub = sub[sub[target_col].notna()].copy()
        if len(sub) < 30 or sub["cont_diff"].std() < 1e-6:
            return {"n": int(len(sub)), "error": "insufficient_n_or_var"}
        X = np.column_stack([np.ones(len(sub)), sub["cont_diff"].to_numpy()])
        return cluster_ols(sub[target_col].to_numpy(), X, sub["home_id"].to_numpy(), sub["game_day"].to_numpy(),
                           ["intercept", "cont_diff"])

    slopes_model = {}
    slopes_close = {}
    slopes_model_hm = {}
    for s in [2024, 2025, 2026, 2027]:
        slopes_model[str(s)] = {}
        slopes_close[str(s)] = {}
        slopes_model_hm[str(s)] = {}
        sub_s = d147[d147.season == s]
        for bkt in ["all", "1-5", "6-12", "13+"]:
            sub_b = sub_s if bkt == "all" else sub_s[sub_s.g_bucket == bkt]
            slopes_model[str(s)][bkt] = run_cont_ols(sub_b, "resid_model")
            slopes_close[str(s)][bkt] = run_cont_ols(sub_b, "resid_close")
        for tier, mask in [("high_major", sub_s.is_high_major), ("other", ~sub_s.is_high_major)]:
            slopes_model_hm[str(s)][tier] = run_cont_ols(sub_s[mask], "resid_model")

    # Early-season (min_games < 12) slope by season
    early_model = {str(s): run_cont_ols(d147[(d147.season == s) & (d147.min_games < 12)], "resid_model") for s in [2024, 2025, 2026, 2027]}
    early_close = {str(s): run_cont_ols(d147[(d147.season == s) & (d147.min_games < 12)], "resid_close") for s in [2024, 2025, 2026, 2027]}

    # Check Part A kill rules
    any_nonzero_ci = False
    for s in ["2024", "2025", "2026"]:
        for bkt in ["1-5", "6-12", "13+"]:
            c = slopes_model[s][bkt].get("coefs", {}).get("cont_diff")
            if c and (c["boot_ci95"][0] > 0 or c["boot_ci95"][1] < 0):
                any_nonzero_ci = True
    b24_15 = slopes_model["2024"]["1-5"].get("coefs", {}).get("cont_diff", {}).get("beta")
    b26_15 = slopes_model["2026"]["1-5"].get("coefs", {}).get("cont_diff", {}).get("beta")
    b24_612 = slopes_model["2024"]["6-12"].get("coefs", {}).get("cont_diff", {}).get("beta")
    b26_612 = slopes_model["2026"]["6-12"].get("coefs", {}).get("cont_diff", {}).get("beta")
    downward_15 = (b24_15 is not None and b26_15 is not None and b26_15 < b24_15)
    downward_612 = (b24_612 is not None and b26_612 is not None and b26_612 < b24_612)

    print(f"Continuity slopes vs model (1-5): 2024={b24_15}, 2026={b26_15} | (6-12): 2024={b24_612}, 2026={b26_612}", flush=True)

    # Part B: Grid refit of (a, b) on 2024-2025, validate 2026, holdout 2026-27
    print("Running 16-point carry-over (a, b) grid...", flush=True)
    y_lookup = df[["game_id", "season", "game_day", "margin", "min_games"]].copy()
    grid_rows = []
    preds_by_ab = {}
    for a in [0.20, 0.30, 0.40, 0.50]:
        for b in [0.00, 0.20, 0.40, 0.60]:
            cfg = dict(BASE_CONFIG, retention_floor=a, retention_continuity=b)
            eng.config = dict(cfg)
            eng.previous = None
            print(f"  grid ({a:.2f}, {b:.2f})...", flush=True)
            f_ab = eng.run_all_clipped_fast(seasons=(2023, 2024, 2025, 2026, 2027), return_meta=False)
            m_ab = y_lookup.merge(f_ab[["game_id", "raw_margin"]], on="game_id", how="inner")
            tr = m_ab[m_ab.season.isin([2024, 2025])]
            va = m_ab[m_ab.season == 2026]
            ho = m_ab[m_ab.season == 2027]
            ic, sl = fit_affine(tr["raw_margin"].to_numpy(), tr["margin"].to_numpy())
            m_ab["cal"] = ic + sl * m_ab["raw_margin"]
            m_ab["ae"] = (m_ab["margin"] - m_ab["cal"]).abs()
            m_ab["se"] = (m_ab["margin"] - m_ab["cal"]) ** 2

            tr_ae = float(m_ab.loc[m_ab.season.isin([2024, 2025]), "ae"].mean())
            va_ae = float(m_ab.loc[m_ab.season == 2026, "ae"].mean())
            va_e_ae = float(m_ab.loc[(m_ab.season == 2026) & (m_ab.min_games < 12), "ae"].mean())
            ho_ae = float(m_ab.loc[m_ab.season == 2027, "ae"].mean())
            ho_e_ae = float(m_ab.loc[(m_ab.season == 2027) & (m_ab.min_games < 12), "ae"].mean())
            ho_p2_ae = float(m_ab.loc[(m_ab.season == 2027) & (m_ab.game_day >= "2026-12-03"), "ae"].mean())

            grid_rows.append({
                "a": a, "b": b,
                "cal_intercept_2425": ic, "cal_slope_2425": sl,
                "mae_2024_2025": tr_ae,
                "mae_2026_val": va_ae,
                "mae_2026_early": va_e_ae,
                "mae_2027_holdout": ho_ae,
                "mae_2027_early": ho_e_ae,
                "mae_2027_post_dec2": ho_p2_ae,
                "rmse_2027_holdout": float(np.sqrt(m_ab.loc[m_ab.season == 2027, "se"].mean())),
            })
            preds_by_ab[(a, b)] = m_ab[["game_id", "season", "game_day", "min_games", "ae", "se"]].copy()

    grid_rows_sorted = sorted(grid_rows, key=lambda r: r["mae_2024_2025"])
    best_ab = (grid_rows_sorted[0]["a"], grid_rows_sorted[0]["b"])
    base_ab = (0.40, 0.40)
    portal_ab = (0.40, 0.00)

    def paired_diff(cand_ab, ref_ab):
        c = preds_by_ab[cand_ab].merge(preds_by_ab[ref_ab][["game_id", "ae", "se"]], on="game_id", suffixes=("", "_ref"))
        out = {}
        for label, mask in [
            ("2026_all", c.season == 2026),
            ("2026_early", (c.season == 2026) & (c.min_games < 12)),
            ("2027_all", c.season == 2027),
            ("2027_early", (c.season == 2027) & (c.min_games < 12)),
            ("2027_post_dec2", (c.season == 2027) & (c.game_day >= "2026-12-03")),
        ]:
            sub = c[mask]
            out[label] = {
                "n": int(len(sub)),
                "mae_cand": float(sub["ae"].mean()),
                "mae_base": float(sub["ae_ref"].mean()),
                "d_mae_boot": cluster_boot_mean_ci((sub["ae"] - sub["ae_ref"]).to_numpy(), sub["game_day"].to_numpy()),
                "rmse_cand": float(np.sqrt(sub["se"].mean())),
                "rmse_base": float(np.sqrt(sub["se_ref"].mean())),
                "d_mse_boot": cluster_boot_mean_ci((sub["se"] - sub["se_ref"]).to_numpy(), sub["game_day"].to_numpy()),
            }
        return out

    best_vs_base = paired_diff(best_ab, base_ab)
    portal_vs_base = paired_diff(portal_ab, base_ab)
    b0_50_vs_base = paired_diff((0.50, 0.00), base_ab)

    # Overall verdict #147
    ho_best_ci = best_vs_base["2027_all"]["d_mae_boot"]["ci95"]
    va_best_ci = best_vs_base["2026_all"]["d_mae_boot"]["ci95"]
    verdict_147 = "PASS" if (
        any_nonzero_ci and (downward_15 or downward_612)
        and best_ab[1] < base_ab[1]
        and ho_best_ci[1] < 0 and va_best_ci[1] < 0
    ) else "FAIL_KILL"

    res_147 = {
        "continuity_means_by_season": cont_means,
        "slopes_vs_model": slopes_model,
        "slopes_vs_close": slopes_close,
        "slopes_vs_model_by_tier": slopes_model_hm,
        "early_slopes_vs_model": early_model,
        "early_slopes_vs_close": early_close,
        "grid_results_sorted_by_2425_mae": grid_rows_sorted,
        "best_ab_2425": list(best_ab),
        "best_vs_base_040_040": best_vs_base,
        "portal_040_000_vs_base": portal_vs_base,
        "ab_050_000_vs_base": b0_50_vs_base,
        "kill_checks": {
            "any_nonzero_boot_ci_in_2024_2026_buckets": bool(any_nonzero_ci),
            "slope_2026_below_2024_1_5": bool(downward_15),
            "slope_2026_below_2024_6_12": bool(downward_612),
        },
        "verdict": verdict_147,
    }
    print(f"#147 Best (a,b) on 2024-25: {best_ab} | vs (0.40,0.40) 2026 dMAE={best_vs_base['2026_all']['d_mae_boot']['mean']:.4f} {va_best_ci} | 2027 dMAE={best_vs_base['2027_all']['d_mae_boot']['mean']:.4f} {ho_best_ci}", flush=True)
    print(f"#147 Verdict: {verdict_147}", flush=True)

    output = {
        "prereg_commit": "1e9884249",
        "parity": parity,
        "data_span": data_span,
        "high_major_confs": sorted(HIGH_MAJOR_CONFS),
        "test_144_rest_differential": res_144,
        "test_147_roster_continuity": res_147,
    }
    (OUT / "results.json").write_text(json.dumps(output, indent=2))
    print("Wrote", OUT / "results.json", flush=True)


if __name__ == "__main__":
    main()
