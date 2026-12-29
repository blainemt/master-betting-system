#!/usr/bin/env python3
"""Preregistered NCAAB tests: scout-2026-12-02-150, 151, 154, 155.
Read-only on data/cbb/ and research/cbb/. Zero Kalshi calls, zero live DB reads.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.optimize import minimize
from scipy.sparse.linalg import lsqr
from scipy.special import gammaln
from scipy.stats import norm, t as student_t

ROOT = Path("/workspace/master-betting")
DATA = ROOT / "data" / "cbb"
OUT = ROOT / "research" / "codex_manager" / "ncaab_sigma_prior"
POLL_DIR = OUT / "espn_polls"

BASE_CONFIG = dict(
    version="cbb_efficiency_v1",
    league_efficiency=105.0,
    league_tempo=68.0,
    home_points=3.2,
    prior_games=8.0,
    tempo_prior_weight=2.0,
    retention_floor=0.40,
    retention_continuity=0.40,
    unknown_continuity=0.40,
    tempo_retention=0.65,
    new_non_d1_off=-12.0,
    new_non_d1_def=-12.0,
)

Z95 = 1.959963984540054
N_BOOT = 2000
SEED = 20261223
TARGETS = dict(
    margin=("margin", "raw_margin"),
    total=("total_points", "raw_total"),
)


def wilson_ci(k: int, n: int, z: float = Z95):
    if n <= 0:
        return [None, None]
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / denom
    return [float(max(0.0, center - half)), float(min(1.0, center + half))]


def cluster_boot_mean_ci(diff: np.ndarray, days: np.ndarray, n_boot: int = N_BOOT, seed: int = SEED):
    diff = np.asarray(diff, dtype=float)
    days = np.asarray(days)
    uniq, inv = np.unique(days, return_inverse=True)
    G = len(uniq)
    sums = np.bincount(inv, weights=diff, minlength=G)
    cnts = np.bincount(inv, minlength=G).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(n_boot, G))
    boot = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.quantile(boot, [0.025, 0.975])
    return dict(
        mean=float(diff.mean()),
        ci95=[float(lo), float(hi)],
        se=float(boot.std(ddof=1)),
        n=int(len(diff)),
        n_dates=int(G),
        p_lt_0=float(np.mean(boot < 0.0)),
    )


def gt_prob_normal(mean, sd, line=0.0, no_ties=True):
    boundary = np.floor(line) + 0.5
    p = norm.sf((boundary - mean) / sd)
    if no_ties:
        zero = norm.cdf((0.5 - mean) / sd) - norm.cdf((-0.5 - mean) / sd)
        p = (p - zero * (boundary < 0)) / (1.0 - zero)
    return np.clip(p, 1e-6, 1.0 - 1e-6)


def gt_prob_t(mean, scale, df, line=0.0, no_ties=True):
    boundary = np.floor(line) + 0.5
    p = student_t.sf((boundary - mean) / scale, df=df)
    if no_ties:
        zero = student_t.cdf((0.5 - mean) / scale, df=df) - student_t.cdf((-0.5 - mean) / scale, df=df)
        p = (p - zero * (boundary < 0)) / (1.0 - zero)
    return np.clip(p, 1e-6, 1.0 - 1e-6)


def binary_ll(y, p):
    p = np.clip(p, 1e-6, 1.0 - 1e-6)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def week_of_season(game_day_series: pd.Series, season_series: pd.Series) -> np.ndarray:
    dt = pd.to_datetime(game_day_series)
    start = pd.to_datetime((season_series.astype(int) - 1).astype(str) + "-11-01")
    days = (dt - start).dt.days.to_numpy()
    return np.floor(days / 7.0).astype(int)


@dataclass
class Ratings:
    team_ids: list
    offense: np.ndarray
    defense: np.ndarray
    tempo: np.ndarray
    counts: np.ndarray
    prior_counts: np.ndarray
    continuity: np.ndarray
    continuity_source: list


class RatingEngineCopy:
    def __init__(self, games: pd.DataFrame, participation: pd.DataFrame, config: dict,
                 use_conf_prior: bool = False, use_dated_eff: bool = False, eff_prior_w: float = 200.0):
        self.config = dict(config)
        self.games = games
        self.participation = participation
        self.use_conf_prior = use_conf_prior
        self.use_dated_eff = use_dated_eff
        self.eff_prior_w = eff_prior_w
        self.ids = sorted(set(games.home_id) | set(games.away_id))
        self.index = {int(t): i for i, t in enumerate(self.ids)}
        self.n = len(self.ids)
        self.previous: Ratings | None = None
        self.prev_season_eff_by_week: dict[int, float] = {}
        self.prev_season_eff_overall: float = float(self.config["league_efficiency"])

        self.part_by_season = {}
        for s, grp in participation.groupby("season"):
            self.part_by_season[int(s)] = grp
        self.roster_continuity = {}
        self.roster_at = None
        snapshot_file = DATA / "roster_continuity_snapshots.json"
        self.roster_snapshots = json.loads(snapshot_file.read_text()) if snapshot_file.exists() else []
        receipts = sorted((DATA / "raw/rosters_2027").glob("*.receipt.json"))
        if receipts and (DATA / "roster_continuity_2027.csv").exists():
            self.roster_at = pd.Timestamp(json.loads(receipts[0].read_text())["fetched_at"])
            rc = pd.read_csv(DATA / "roster_continuity_2027.csv")
            self.roster_continuity = dict(zip(rc.team_id.astype(int), rc.returning_minutes_share))

    def _eff_asof(self, season: int, day: str, before_valid: pd.DataFrame) -> float:
        if not self.use_dated_eff:
            return float(self.config["league_efficiency"])
        wk = int(math.floor((pd.Timestamp(day) - pd.Timestamp(f"{season - 1}-11-01")).days / 7.0))
        prior_eff = self.prev_season_eff_by_week.get(wk, self.prev_season_eff_overall)
        if len(before_valid) == 0:
            return float(prior_eff)
        g_eff = (before_valid.home_score.to_numpy() + before_valid.away_score.to_numpy()) / (2.0 * before_valid.possessions.to_numpy()) * 100.0
        n_g = len(g_eff)
        return float((g_eff.sum() + self.eff_prior_w * prior_eff) / (n_g + self.eff_prior_w))

    def _current_season_confs(self, season_rows: pd.DataFrame) -> dict[int, str]:
        confs: dict[int, str] = {}
        h = season_rows.loc[season_rows.home_conference.notna(), ["home_id", "home_conference"]]
        a = season_rows.loc[season_rows.away_conference.notna(), ["away_id", "away_conference"]]
        for tid, c in zip(h.home_id, h.home_conference):
            confs[int(tid)] = str(c)
        for tid, c in zip(a.away_id, a.away_conference):
            if int(tid) not in confs:
                confs[int(tid)] = str(c)
        return confs

    def run_all(self, seasons=(2023, 2024, 2025, 2026, 2027), max_day_2027=None):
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

            season_confs = self._current_season_confs(sg)
            conf_mean_o = {}
            conf_mean_d = {}
            if self.use_conf_prior and self.previous is not None:
                prev_c = self.previous.counts
                by_conf_o, by_conf_d = {}, {}
                for tid, c in season_confs.items():
                    i = self.index.get(tid)
                    if i is not None and prev_c[i] >= 8:
                        by_conf_o.setdefault(c, []).append(self.previous.offense[i])
                        by_conf_d.setdefault(c, []).append(self.previous.defense[i])
                for c in by_conf_o:
                    if len(by_conf_o[c]) >= 5:
                        conf_mean_o[c] = float(np.mean(by_conf_o[c]))
                        conf_mean_d[c] = float(np.mean(by_conf_d[c]))

            d1 = set(sg.loc[sg.home_conference.notna(), "home_id"]) | set(sg.loc[sg.away_conference.notna(), "away_id"])
            cfg, n = self.config, self.n
            baseline = np.array([0.0 if t in d1 else cfg["new_non_d1_off"] for t in self.ids])

            seen_pairs = set()
            seen_teams = set()

            for day, day_df in sg.groupby("game_day", sort=True):
                before_valid = season_valid_all[season_valid_all.game_day < day]
                eff_day = self._eff_asof(season, day, before_valid)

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
                    retention = cfg["retention_floor"] + cfg["retention_continuity"] * continuity
                    prev_counts = self.previous.counts.copy()
                    known = prev_counts >= 8
                    if self.use_conf_prior:
                        target_o = np.zeros(n)
                        target_d = np.zeros(n)
                        for tid, i in self.index.items():
                            c = season_confs.get(tid)
                            if c is not None and c in conf_mean_o:
                                target_o[i] = conf_mean_o[c]
                                target_d[i] = conf_mean_d[c]
                        prior_o = np.where(known, self.previous.offense * retention + (1.0 - retention) * target_o, baseline)
                        prior_d = np.where(known, self.previous.defense * retention + (1.0 - retention) * target_d, baseline)
                    else:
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

                # Predict games on this day
                for g in day_df.itertuples(index=False):
                    if not (g.box_valid and g.final):
                        continue
                    hi, ai = self.index[int(g.home_id)], self.index[int(g.away_id)]
                    pace = float(np.clip(cfg["league_tempo"] + 0.5 * (rating.tempo[hi] + rating.tempo[ai]), 50, 85))
                    hca = cfg["home_points"] * (not g.neutral)
                    raw_margin = pace / 100.0 * (rating.offense[hi] + rating.defense[hi] - rating.offense[ai] - rating.defense[ai]) + hca
                    raw_total = pace / 100.0 * (2.0 * eff_day + rating.offense[hi] + rating.offense[ai] - rating.defense[hi] - rating.defense[ai])
                    rows.append(dict(
                        game_id=g.game_id,
                        season=int(season),
                        game_day=day,
                        start_utc=g.start_utc,
                        neutral=bool(g.neutral),
                        home_id=int(g.home_id),
                        away_id=int(g.away_id),
                        home_conference=g.home_conference if pd.notna(g.home_conference) else None,
                        away_conference=g.away_conference if pd.notna(g.away_conference) else None,
                        margin=float(g.home_score - g.away_score),
                        total_points=float(g.home_score + g.away_score),
                        raw_margin=float(raw_margin),
                        raw_total=float(raw_total),
                        predicted_tempo=pace,
                        eff_used=float(eff_day),
                        min_games=int(min(rating.counts[hi], rating.counts[ai])),
                        home_games=int(rating.counts[hi]),
                        away_games=int(rating.counts[ai]),
                    ))

                for gid in day_df.game_id.to_numpy():
                    if gid in gid_to_players:
                        for tid, aid in gid_to_players[gid]:
                            seen_pairs.add((tid, aid))
                            seen_teams.add(tid)

            # End-of-season update for next season's prior
            if len(season_valid_all) > 0:
                h = season_valid_all.home_id.map(self.index).to_numpy(int)
                a = season_valid_all.away_id.map(self.index).to_numpy(int)
                counts = np.zeros(n)
                for i in np.concatenate([h, a]):
                    counts[i] += 1
                g_eff_all = (season_valid_all.home_score.to_numpy() + season_valid_all.away_score.to_numpy()) / (2.0 * season_valid_all.possessions.to_numpy()) * 100.0
                eff_end = float(g_eff_all.mean()) if self.use_dated_eff else float(cfg["league_efficiency"])
                wks = week_of_season(season_valid_all.game_day, season_valid_all.season)
                wk_map = {}
                for w in np.unique(wks):
                    vals = g_eff_all[wks == w]
                    if len(vals) >= 20:
                        wk_map[int(w)] = float(vals.mean())
                self.prev_season_eff_by_week = wk_map
                self.prev_season_eff_overall = float(g_eff_all.mean())

                m = len(season_valid_all)
                rr = np.repeat(np.arange(2 * m), 2)
                cc = np.column_stack([np.r_[h, a], n + np.r_[a, h]]).ravel()
                vv = np.tile([1.0, -1.0], 2 * m)
                design = sparse.csr_matrix((vv, (rr, cc)), shape=(2 * m, 2 * n))
                hc = cfg["home_points"] * (~season_valid_all.neutral).to_numpy() * 50.0 / season_valid_all.possessions.to_numpy()
                y = np.r_[
                    season_valid_all.home_score.to_numpy() / season_valid_all.possessions.to_numpy() * 100.0 - hc,
                    season_valid_all.away_score.to_numpy() / season_valid_all.possessions.to_numpy() * 100.0 + hc,
                ] - eff_end
                weight = np.sqrt(cfg["prior_games"])
                if self.previous is not None:
                    continuity = np.full(n, cfg["unknown_continuity"])
                    for tid, d_map in prev_mins_by_team.items():
                        i = self.index.get(tid)
                        if i is not None and tid in seen_teams and prev_totals[tid] > 0:
                            continuity[i] = sum(v for aid, v in d_map.items() if (tid, aid) in seen_pairs) / prev_totals[tid]
                    retention = cfg["retention_floor"] + cfg["retention_continuity"] * continuity
                    known = self.previous.counts >= 8
                    if self.use_conf_prior:
                        target_o, target_d = np.zeros(n), np.zeros(n)
                        for tid, i in self.index.items():
                            c = season_confs.get(tid)
                            if c is not None and c in conf_mean_o:
                                target_o[i], target_d[i] = conf_mean_o[c], conf_mean_d[c]
                        po = np.where(known, self.previous.offense * retention + (1.0 - retention) * target_o, baseline)
                        pd_ = np.where(known, self.previous.defense * retention + (1.0 - retention) * target_d, baseline)
                    else:
                        po = np.where(known, self.previous.offense * retention, baseline)
                        pd_ = np.where(known, self.previous.defense * retention, baseline)
                    pt = np.where(known, self.previous.tempo * cfg["tempo_retention"], 0.0)
                    prior = np.r_[po, pd_]
                else:
                    pt = np.zeros(n)
                    prior = np.r_[baseline, baseline]
                augmented = sparse.vstack([design, sparse.eye(2 * n) * weight], format="csr")
                sol = lsqr(augmented, np.r_[y, weight * prior], atol=1e-7, btol=1e-7, iter_lim=150)[0]
                tdesign = sparse.csr_matrix(
                    (np.full(2 * m, 0.5), (np.repeat(np.arange(m), 2), np.column_stack([h, a]).ravel())),
                    shape=(m, n),
                )
                tw = np.sqrt(cfg["tempo_prior_weight"])
                tempo = lsqr(
                    sparse.vstack([tdesign, sparse.eye(n) * tw], format="csr"),
                    np.r_[season_valid_all.tempo.to_numpy() - cfg["league_tempo"], tw * pt],
                    atol=1e-7, btol=1e-7, iter_lim=100,
                )[0]
                self.previous = Ratings(self.ids, sol[:n], sol[n:], tempo, counts, np.zeros(n), np.zeros(n), [])

        df = pd.DataFrame(rows)
        df["nonconf"] = ((df.home_conference != df.away_conference) | df.home_conference.isna() | df.away_conference.isna()).astype(float)
        df["early"] = (df.min_games < 5).astype(float)
        df["week"] = week_of_season(df.game_day, df.season)
        return df


def fit_affine_cal(train: pd.DataFrame):
    out = {}
    for name, (target, feat) in TARGETS.items():
        x = np.column_stack([np.ones(len(train)), train[feat].to_numpy()])
        y = train[target].to_numpy()
        beta = np.linalg.lstsq(x, y, rcond=None)[0]
        resid = y - x @ beta
        groups = {}
        for label, mask in [("early", train.min_games.to_numpy() < 5), ("regular", train.min_games.to_numpy() >= 5)]:
            loc = resid[mask]
            var = (np.sum(loc ** 2) + 100.0 * np.mean(resid ** 2)) / (len(loc) + 100.0)
            groups[label] = dict(sd=float(np.sqrt(var)), n=int(len(loc)))
        out[name] = dict(intercept=float(beta[0]), slope=float(beta[1]), residual_groups=groups)
    return out


def apply_affine_cal(df: pd.DataFrame, cal: dict) -> pd.DataFrame:
    d = df.copy()
    for name, (_, feat) in TARGETS.items():
        c = cal[name]
        d[f"mean_{name}"] = c["intercept"] + c["slope"] * d[feat]
        d[f"sd_{name}"] = np.where(d.min_games < 5, c["residual_groups"]["early"]["sd"], c["residual_groups"]["regular"]["sd"])
    return d


def reliability_bins(p_home: np.ndarray, y_home: np.ndarray):
    pick_home = p_home >= 0.5
    p_fav = np.where(pick_home, p_home, 1.0 - p_home)
    y_fav = np.where(pick_home, y_home, 1.0 - y_home)
    edges = [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.0001), (0.80, 1.0001)]
    out = {}
    for lo, hi in edges:
        mask = (p_fav >= lo) & (p_fav < hi)
        n = int(mask.sum())
        k = int(y_fav[mask].sum()) if n else 0
        pred = float(p_fav[mask].mean()) if n else None
        hit = float(k / n) if n else None
        key = f"[{lo:.2f},{min(hi,1.0):.2f}]" if hi > 1.0 else f"[{lo:.2f},{hi:.2f})"
        out[key] = dict(
            n=n, k=k, pred=pred, hit=hit,
            bias_pp=float((hit - pred) * 100.0) if n else None,
            wilson95=wilson_ci(k, n),
        )
    return out


def fit_and_eval_150(tr: pd.DataFrame, te: pd.DataFrame):
    r_tr = (tr.margin - tr.mean_margin).to_numpy()
    tot_mean = float(tr.mean_total.mean())

    def design(df: pd.DataFrame):
        return np.column_stack([
            np.ones(len(df)),
            np.abs(df.mean_margin.to_numpy()),
            df.nonconf.to_numpy(),
            df.mean_total.to_numpy() - tot_mean,
            df.early.to_numpy(),
        ])

    X_tr = design(tr)
    X_te = design(te)
    early_tr = tr.early.to_numpy() > 0.5
    early_te = te.early.to_numpy() > 0.5

    p_base = gt_prob_normal(te.mean_margin.to_numpy(), te.sd_margin.to_numpy(), 0.0, True)

    def nll_het_norm(theta):
        ls = np.clip(X_tr @ theta, -2.0, 5.0)
        s = np.exp(ls)
        return float(np.sum(ls + 0.5 * (r_tr / s) ** 2))

    res_hn = minimize(nll_het_norm, np.array([math.log(12.0), 0.0, 0.0, 0.0, 0.25]), method="BFGS")
    th_hn = res_hn.x
    s_hn_te = np.exp(np.clip(X_te @ th_hn, -2.0, 5.0))
    p_hn = gt_prob_normal(te.mean_margin.to_numpy(), s_hn_te, 0.0, True)

    def nll_hom_t(theta):
        ls_reg, ls_ear, log_nu_m = theta
        nu = 2.1 + math.exp(np.clip(log_nu_m, -6.0, 6.0))
        ls = np.where(early_tr, ls_ear, ls_reg)
        s = np.exp(np.clip(ls, -2.0, 5.0))
        z2 = (r_tr / s) ** 2
        return float(-np.sum(
            gammaln((nu + 1.0) / 2.0) - gammaln(nu / 2.0)
            - 0.5 * math.log(math.pi * nu) - ls
            - ((nu + 1.0) / 2.0) * np.log1p(z2 / nu)
        ))

    res_homt = minimize(nll_hom_t, np.array([math.log(11.5), math.log(15.0), math.log(18.0)]), method="Nelder-Mead", options=dict(maxiter=4000))
    res_homt = minimize(nll_hom_t, res_homt.x, method="BFGS")
    ls_reg, ls_ear, log_nu_m = res_homt.x
    nu_homt = float(2.1 + math.exp(np.clip(log_nu_m, -6.0, 6.0)))
    s_homt_te = np.exp(np.where(early_te, ls_ear, ls_reg))
    p_homt = gt_prob_t(te.mean_margin.to_numpy(), s_homt_te, nu_homt, 0.0, True)

    def nll_het_t(theta):
        beta, log_nu_m = theta[:-1], theta[-1]
        nu = 2.1 + math.exp(np.clip(log_nu_m, -6.0, 6.0))
        ls = np.clip(X_tr @ beta, -2.0, 5.0)
        s = np.exp(ls)
        z2 = (r_tr / s) ** 2
        return float(-np.sum(
            gammaln((nu + 1.0) / 2.0) - gammaln(nu / 2.0)
            - 0.5 * math.log(math.pi * nu) - ls
            - ((nu + 1.0) / 2.0) * np.log1p(z2 / nu)
        ))

    res_hett = minimize(nll_het_t, np.append(th_hn, log_nu_m), method="BFGS")
    beta_htt = res_hett.x[:-1]
    nu_htt = float(2.1 + math.exp(np.clip(res_hett.x[-1], -6.0, 6.0)))
    s_htt_te = np.exp(np.clip(X_te @ beta_htt, -2.0, 5.0))
    p_htt = gt_prob_t(te.mean_margin.to_numpy(), s_htt_te, nu_htt, 0.0, True)

    mask_nt = te.margin.to_numpy() != 0
    y_te = (te.margin.to_numpy()[mask_nt] > 0).astype(float)
    days_te = te.game_day.to_numpy()[mask_nt]

    ll_base = binary_ll(y_te, p_base[mask_nt])
    bins_base = reliability_bins(p_base[mask_nt], y_te)
    base_top_abs = abs(bins_base["[0.80,1.00]"]["bias_pp"])

    models = {}
    for name, p_arr, extra in [
        ("base_2grp_normal", p_base, {}),
        ("het_normal", p_hn, dict(
            coef=dict(zip(["a", "b_abs_mu", "c_nonconf", "d_tot_c", "e_early"], [float(x) for x in th_hn])),
            tot_mean_center=tot_mean,
            converged=bool(res_hn.success),
        )),
        ("hom_t", p_homt, dict(
            nu=nu_homt,
            scale_regular=float(math.exp(ls_reg)),
            scale_early=float(math.exp(ls_ear)),
            converged=bool(res_homt.success),
        )),
        ("het_t", p_htt, dict(
            nu=nu_htt,
            coef=dict(zip(["a", "b_abs_mu", "c_nonconf", "d_tot_c", "e_early"], [float(x) for x in beta_htt])),
            tot_mean_center=tot_mean,
            converged=bool(res_hett.success),
        )),
    ]:
        pm = p_arr[mask_nt]
        ll = binary_ll(y_te, pm)
        brier = (pm - y_te) ** 2
        bins = reliability_bins(pm, y_te)
        dll = cluster_boot_mean_ci(ll - ll_base, days_te) if name != "base_2grp_normal" else dict(mean=0.0, ci95=[0.0, 0.0], n=int(len(ll)), n_dates=int(len(np.unique(days_te))), p_lt_0=0.0)
        top_abs = abs(bins["[0.80,1.00]"]["bias_pp"])
        models[name] = dict(
            ll=float(ll.mean()),
            brier=float(brier.mean()),
            delta_ll=dll,
            top80_bias_pp=bins["[0.80,1.00]"]["bias_pp"],
            top80_abs_shrink_pp=float(base_top_abs - top_abs),
            bins=bins,
            params=extra,
        )
    return models


def parse_polls():
    polls = {}
    for yr in (2024, 2025, 2026, 2027):
        j = json.loads((POLL_DIR / f"ap_preseason_{yr}.json").read_text())
        scores = {}
        for item in j.get("ranks", []):
            ref = item.get("team", {}).get("$ref", "")
            m = re.search(r"/teams/(\d+)", ref)
            if m:
                tid = int(m.group(1))
                rk = int(item["current"])
                scores[tid] = float(max(0, 26 - rk))
        for item in j.get("others", []):
            ref = item.get("team", {}).get("$ref", "")
            m = re.search(r"/teams/(\d+)", ref)
            if m:
                tid = int(m.group(1))
                if tid not in scores:
                    scores[tid] = 0.5
        polls[yr] = scores
    return polls


def main():
    games = pd.read_parquet(DATA / "games.parquet")
    participation = pd.read_parquet(DATA / "participation.parquet")
    feats_ref = pd.read_parquet(DATA / "features.parquet")

    print("Building pg8_global...")
    df_pg8 = RatingEngineCopy(games, participation, BASE_CONFIG).run_all()
    ref_cmp = feats_ref[(feats_ref.season.isin([2024, 2025, 2026, 2027])) & (feats_ref.box_valid & feats_ref.final)].copy()
    merged = ref_cmp[["game_id", "raw_margin", "raw_total", "min_games"]].merge(
        df_pg8[["game_id", "raw_margin", "raw_total", "min_games"]], on="game_id", suffixes=("_ref", "_new")
    )
    parity = dict(
        n_matched=int(len(merged)),
        n_ref=int(len(ref_cmp)),
        max_abs_raw_margin_diff=float(np.abs(merged.raw_margin_ref - merged.raw_margin_new).max()),
        max_abs_raw_total_diff=float(np.abs(merged.raw_total_ref - merged.raw_total_new).max()),
        max_abs_min_games_diff=int(np.abs(merged.min_games_ref - merged.min_games_new).max()),
    )
    print("PARITY:", json.dumps(parity))

    variants = {"pg8_global": df_pg8}
    print("Building pg8_conf...")
    variants["pg8_conf"] = RatingEngineCopy(games, participation, BASE_CONFIG, use_conf_prior=True).run_all()
    for pg in (4, 12, 16):
        print(f"Building pg{pg}_global...")
        cfg = dict(BASE_CONFIG, prior_games=float(pg))
        variants[f"pg{pg}_global"] = RatingEngineCopy(games, participation, cfg).run_all()
    print("Building pg8_dated_eff...")
    variants["pg8_dated_eff"] = RatingEngineCopy(games, participation, BASE_CONFIG, use_dated_eff=True).run_all()

    tr8 = df_pg8[df_pg8.season.isin([2024, 2025, 2026])].copy()
    te8 = df_pg8[df_pg8.season == 2027].copy()
    te8_clean = te8[pd.to_datetime(te8.start_utc) >= pd.Timestamp("2026-12-03T00:00:00Z")].copy()
    cal8 = fit_affine_cal(tr8)
    tr8_c = apply_affine_cal(tr8, cal8)
    te8_c = apply_affine_cal(te8, cal8)
    te8_clean_c = apply_affine_cal(te8_clean, cal8)

    # ===== TEST #150 =====
    print("Running #150...")
    r150_full = fit_and_eval_150(tr8_c, te8_c)
    r150_clean = fit_and_eval_150(tr8_c, te8_clean_c)
    r150_loso = {}
    for val_s in (2024, 2025, 2026):
        sub_tr = tr8[tr8.season != val_s]
        sub_te = tr8[tr8.season == val_s]
        sc = fit_affine_cal(sub_tr)
        r150_loso[str(val_s)] = {
            k: dict(ll=v["ll"], delta_ll_mean=v["delta_ll"]["mean"], delta_ll_ci95=v["delta_ll"]["ci95"], top80_bias_pp=v["top80_bias_pp"])
            for k, v in fit_and_eval_150(apply_affine_cal(sub_tr, sc), apply_affine_cal(sub_te, sc)).items()
        }
    v150_pass = any(
        (m["delta_ll"]["ci95"][1] < 0.0) or (m["top80_abs_shrink_pp"] >= 1.0 and m["delta_ll"]["mean"] <= 0.0)
        for k, m in r150_full.items() if k != "base_2grp_normal"
    )
    res_150 = dict(
        verdict="PASS" if v150_pass else "FAIL_KILL",
        holdout_n=int(len(te8_c)),
        holdout_dates=int(te8_c.game_day.nunique()),
        holdout_range=[str(te8_c.game_day.min()), str(te8_c.game_day.max())],
        clean_n=int(len(te8_clean_c)),
        variants_tried=4,
        full_2027=r150_full,
        clean_post_dec2=r150_clean,
        loso_2024_2026=r150_loso,
    )

    # ===== TEST #151 =====
    print("Running #151...")
    base_ae_all = np.abs(te8_c.margin.to_numpy() - te8_c.mean_margin.to_numpy())
    base_gid = te8_c.set_index("game_id")
    r151_variants = {}
    v151_pass = False
    for vname in ("pg8_global", "pg8_conf", "pg4_global", "pg12_global", "pg16_global"):
        vdf = variants[vname]
        vtr = vdf[vdf.season.isin([2024, 2025, 2026])]
        vte = vdf[vdf.season == 2027]
        vcal = fit_affine_cal(vtr)
        vte_c = apply_affine_cal(vte, vcal).set_index("game_id").loc[base_gid.index].reset_index()

        ae_v = np.abs(vte_c.margin.to_numpy() - vte_c.mean_margin.to_numpy())
        se_v = (vte_c.margin.to_numpy() - vte_c.mean_margin.to_numpy()) ** 2
        p_v = gt_prob_normal(vte_c.mean_margin.to_numpy(), vte_c.sd_margin.to_numpy(), 0.0, True)
        y_v = (vte_c.margin.to_numpy() > 0).astype(float)
        ll_v = float(binary_ll(y_v, p_v).mean())

        m15 = vte_c.min_games.to_numpy() <= 15
        m5 = vte_c.min_games.to_numpy() < 5
        d_all = cluster_boot_mean_ci(ae_v - base_ae_all, vte_c.game_day.to_numpy())
        d_15 = cluster_boot_mean_ci((ae_v - base_ae_all)[m15], vte_c.game_day.to_numpy()[m15])
        d_5 = cluster_boot_mean_ci((ae_v - base_ae_all)[m5], vte_c.game_day.to_numpy()[m5]) if m5.any() else None

        if vname != "pg8_global" and d_all["ci95"][1] < 0.0 and d_15["ci95"][1] < 0.0:
            v151_pass = True

        r151_variants[vname] = dict(
            cal_margin=vcal["margin"],
            slope_dist_from_1=float(abs(vcal["margin"]["slope"] - 1.0)),
            mae_all=float(ae_v.mean()),
            rmse_all=float(math.sqrt(se_v.mean())),
            ml_ll_all=ll_v,
            mae_le15=float(ae_v[m15].mean()),
            n_le15=int(m15.sum()),
            mae_lt5=float(ae_v[m5].mean()) if m5.any() else None,
            n_lt5=int(m5.sum()),
            delta_mae_all=d_all,
            delta_mae_le15=d_15,
            delta_mae_lt5=d_5,
        )
    res_151 = dict(
        verdict="PASS" if v151_pass else "FAIL_KILL",
        variants_tried=5,
        variants=r151_variants,
    )

    # ===== TEST #154 =====
    print("Running #154...")
    polls = parse_polls()
    def attach_poll(df: pd.DataFrame) -> pd.DataFrame:
        d = df.copy()
        pdiff = []
        for s, hi, ai in zip(d.season.to_numpy(), d.home_id.to_numpy(), d.away_id.to_numpy()):
            pmap = polls.get(int(s), {})
            pdiff.append(pmap.get(int(hi), 0.0) - pmap.get(int(ai), 0.0))
        d["poll_diff"] = np.asarray(pdiff, dtype=float)
        d["resid_m"] = d.margin - d.mean_margin
        return d

    tr8_p = attach_poll(tr8_c)
    te8_p = attach_poll(te8_c)
    tr10 = tr8_p[tr8_p.min_games <= 10]
    te10 = te8_p[te8_p.min_games <= 10]

    def ols_noint(x, y):
        denom = float(np.sum(x * x))
        return float(np.sum(x * y) / denom) if denom > 0 else 0.0

    beta_full = ols_noint(tr10.poll_diff.to_numpy(), tr10.resid_m.to_numpy())
    loso_154 = {}
    all_loso_pos = True
    for vs in (2024, 2025, 2026):
        st = tr10[tr10.season != vs]
        sv = tr10[tr10.season == vs]
        b = ols_noint(st.poll_diff.to_numpy(), st.resid_m.to_numpy())
        if b <= 0:
            all_loso_pos = False
        ae0 = np.abs(sv.resid_m.to_numpy())
        ae1 = np.abs(sv.resid_m.to_numpy() - b * sv.poll_diff.to_numpy())
        loso_154[str(vs)] = dict(
            beta=b,
            n_val=int(len(sv)),
            n_nonzero_val=int((sv.poll_diff != 0).sum()),
            delta_mae=cluster_boot_mean_ci(ae1 - ae0, sv.game_day.to_numpy()),
        )

    ae10_0 = np.abs(te10.resid_m.to_numpy())
    ae10_1 = np.abs(te10.resid_m.to_numpy() - beta_full * te10.poll_diff.to_numpy())
    d10 = cluster_boot_mean_ci(ae10_1 - ae10_0, te10.game_day.to_numpy())
    nz10 = (te10.poll_diff != 0).to_numpy()
    d10_nz = cluster_boot_mean_ci((ae10_1 - ae10_0)[nz10], te10.game_day.to_numpy()[nz10]) if nz10.any() else None

    X_int = np.column_stack([np.ones(len(tr10)), tr10.poll_diff.to_numpy()])
    b_int = np.linalg.lstsq(X_int, tr10.resid_m.to_numpy(), rcond=None)[0]
    ae10_int = np.abs(te10.resid_m.to_numpy() - (b_int[0] + b_int[1] * te10.poll_diff.to_numpy()))
    d10_int = cluster_boot_mean_ci(ae10_int - ae10_0, te10.game_day.to_numpy())

    tr15 = tr8_p[tr8_p.min_games <= 15]
    te15 = te8_p[te8_p.min_games <= 15]
    b15 = ols_noint(tr15.poll_diff.to_numpy(), tr15.resid_m.to_numpy())
    d15_p = cluster_boot_mean_ci(
        np.abs(te15.resid_m.to_numpy() - b15 * te15.poll_diff.to_numpy()) - np.abs(te15.resid_m.to_numpy()),
        te15.game_day.to_numpy(),
    )

    v154_pass = bool(all_loso_pos and (d10["ci95"][1] < 0.0))
    res_154 = dict(
        verdict="PASS" if v154_pass else "FAIL_KILL",
        poll_counts={str(yr): len(polls[yr]) for yr in (2024, 2025, 2026, 2027)},
        train_n_le10=int(len(tr10)),
        train_nonzero_le10=int((tr10.poll_diff != 0).sum()),
        beta_noint_le10=beta_full,
        loso=loso_154,
        all_loso_beta_pos=all_loso_pos,
        holdout_n_le10=int(len(te10)),
        holdout_nonzero_le10=int(nz10.sum()),
        holdout_mae_base_le10=float(ae10_0.mean()),
        holdout_mae_poll_le10=float(ae10_1.mean()),
        holdout_mse_base_le10=float(np.mean(te10.resid_m.to_numpy() ** 2)),
        holdout_mse_poll_le10=float(np.mean((te10.resid_m.to_numpy() - beta_full * te10.poll_diff.to_numpy()) ** 2)),
        holdout_delta_mae_le10=d10,
        holdout_delta_mae_le10_nonzero=d10_nz,
        sensitivity_with_intercept_le10=dict(intercept=float(b_int[0]), beta=float(b_int[1]), delta_mae=d10_int),
        sensitivity_noint_le15=dict(beta=b15, n=int(len(te15)), delta_mae=d15_p),
    )

    # ===== TEST #155 =====
    print("Running #155...")
    df_de = variants["pg8_dated_eff"]
    dtr = df_de[df_de.season.isin([2024, 2025, 2026])]
    dte = df_de[df_de.season == 2027]
    dcal = fit_affine_cal(dtr)
    dte_c = apply_affine_cal(dte, dcal).set_index("game_id").loc[base_gid.index].reset_index()

    def weekly_table(df_in: pd.DataFrame):
        r = (df_in.total_points - df_in.mean_total).to_numpy()
        out = []
        for w in sorted(df_in.week.unique()):
            m = df_in.week.to_numpy() == w
            if m.sum() >= 25:
                out.append(dict(week=int(w), n=int(m.sum()), mean_resid=float(r[m].mean()), mae=float(np.abs(r[m]).mean())))
        return out

    def month_bias(df_in: pd.DataFrame):
        mo = pd.to_datetime(df_in.game_day).dt.month.to_numpy()
        r = (df_in.total_points - df_in.mean_total).to_numpy()
        nov = float(r[mo == 11].mean()) if (mo == 11).any() else None
        dec = float(r[mo == 12].mean()) if (mo == 12).any() else None
        return dict(nov_n=int((mo == 11).sum()), nov_bias=nov, dec_n=int((mo == 12).sum()), dec_bias=dec,
                    nov_minus_dec=float(nov - dec) if (nov is not None and dec is not None) else None)

    b_mb = month_bias(te8_c)
    d_mb = month_bias(dte_c)
    ae_tot_base = np.abs(te8_c.total_points.to_numpy() - te8_c.mean_total.to_numpy())
    ae_tot_de = np.abs(dte_c.total_points.to_numpy() - dte_c.mean_total.to_numpy())
    se_tot_base = (te8_c.total_points.to_numpy() - te8_c.mean_total.to_numpy()) ** 2
    se_tot_de = (dte_c.total_points.to_numpy() - dte_c.mean_total.to_numpy()) ** 2
    dtot = cluster_boot_mean_ci(ae_tot_de - ae_tot_base, te8_c.game_day.to_numpy())
    drift_shrunk = abs(d_mb["nov_minus_dec"]) < abs(b_mb["nov_minus_dec"]) if (d_mb["nov_minus_dec"] is not None and b_mb["nov_minus_dec"] is not None) else False

    res_155 = dict(
        verdict="PASS" if (dtot["ci95"][1] < 0.0 and drift_shrunk) else "FAIL_KILL",
        baseline_cal_total=cal8["total"],
        dated_eff_cal_total=dcal["total"],
        holdout_mae_base=float(ae_tot_base.mean()),
        holdout_mae_dated_eff=float(ae_tot_de.mean()),
        holdout_rmse_base=float(math.sqrt(se_tot_base.mean())),
        holdout_rmse_dated_eff=float(math.sqrt(se_tot_de.mean())),
        holdout_delta_mae=dtot,
        baseline_month_bias_2027=b_mb,
        dated_eff_month_bias_2027=d_mb,
        drift_shrunk=drift_shrunk,
        eff_used_2027_range=[float(dte_c.eff_used.min()), float(dte_c.eff_used.max())],
        weekly_baseline_2024_2026=weekly_table(tr8_c),
        weekly_baseline_2027=weekly_table(te8_c),
        weekly_dated_eff_2027=weekly_table(dte_c),
    )

    out = dict(
        parity=parity,
        train_n=int(len(tr8_c)),
        holdout_n=int(len(te8_c)),
        holdout_range=[str(te8_c.game_day.min()), str(te8_c.game_day.max())],
        clean_post_dec2_n=int(len(te8_clean_c)),
        cal_baseline_margin=cal8["margin"],
        test_150=res_150,
        test_151=res_151,
        test_154=res_154,
        test_155=res_155,
    )
    (OUT / "results.json").write_text(json.dumps(out, indent=2))
    print("VERDICTS:", dict(t150=res_150["verdict"], t151=res_151["verdict"], t154=res_154["verdict"], t155=res_155["verdict"]))
    print("DONE -> results.json")


if __name__ == "__main__":
    main()
