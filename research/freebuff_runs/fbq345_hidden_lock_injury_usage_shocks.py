#!/usr/bin/env python3
"""
FBQ-345: Hidden Lock Detector #2 -- Injury/Inactive/Scratch -> Role, Minutes &
Usage Redistribution Shocks in 35-65c Legs.

Research only. Read-only inputs. All outputs under research/freebuff_runs/.
No database writes, no bets/APIs, no secrets, no live processes.

Design (available-data reality):
 - Historical F1/F2/F3 (NBA/NFL/NHL): no official injury timestamps exist before
   2026-12-08 in the verified inputs. Verified OUT trigger is therefore an
   absence proxy: a team top-2 prior-usage player (recent starter) absent from
   the team's full box/active panel. Closing no-vig consensus probability is the
   ask proxy (35-65c over side).  DNP rows are excluded.
 - Dec-2026 real-ask panels:
   (a) E3 Kalshi ladder cache (2026-10-21..2026-12-08, yes_ask/yes_bid/spread,
       fetched_at) linked to news_event.parquet OUT transitions for high-usage
       players.  This gives a strict pre-reprice vs post-reprice timing split
       relative to the news timestamp, with strict spread<=0.05 filter and DNP
       exclusion via box scores.
   (b) fs_parlay_forward_legs.parquet Dec-2026 real Kalshi asks (ask==fair, no
       stored spread) linked to verified ESPN/official injury events + box DNP.
 - NCAAB: no historical player-prop lines and no structured NCAAB injury events
   (all ESPN NCAAB injury snapshots empty); excluded and documented.
"""
from __future__ import annotations

import glob
import json
import math
import os
import pickle
import re
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
import lightgbm as lgb

REPO = Path("/workspace/master-betting")
FR = REPO / "research" / "freebuff_runs"
DATA = REPO / "data"
E3 = REPO / "research" / "line_movement" / "kalshi_lag" / "cache"
OUT_JSON = FR / "fbq345_hidden_lock_injury_usage_shocks.json"
OUT_MD = FR / "fbq345_hidden_lock_injury_usage_shocks.md"
MASTER = FR / "MASTER_FINDINGS.md"

B = 1000
SEED = 345
BAD_MMDD = {"11-28", "11-29"}
SPREAD_MAX = 0.05
SPREAD_SENS = 0.06
BAND = (0.35, 0.65)

SPORT_STATS = {
    "nba": ["pts", "reb", "ast", "tpm"],
    "nfl": ["rec_yds", "receptions", "rush_yds"],
    "nhl": ["points", "sog"],
}
# historical high-usage / beneficiary thresholds in native usage units
MIN_HIGH = {"nba": 22.0, "nfl": 4.5, "nhl": 12.0}
MIN_BEN = {"nba": 10.0, "nfl": 1.0, "nhl": 8.0}
USAGE_COL = {"nba": "min", "nfl": "touches", "nhl": "toi"}
ROLE_COL = {"nba": "starter", "nfl": "snap_pct", "nhl": "pp_share"}
# projected usage-jump selection thresholds (pre-registered)
JUMP_THRESH = {"nba": 6.0, "nfl": 0.08, "nhl": 3.0}  # nfl is share (8pp)
# nfl team full-name map (for injury CSV / news joins)
NFL_TEAM_ABBR = {
    "arizona cardinals": "ARI", "atlanta falcons": "ATL", "baltimore ravens": "BAL",
    "buffalo bills": "BUF", "carolina panthers": "CAR", "chicago bears": "CHI",
    "cincinnati bengals": "CIN", "cleveland browns": "CLE", "dallas cowboys": "DAL",
    "denver broncos": "DEN", "detroit lions": "DET", "green bay packers": "GB",
    "houston texans": "HOU", "indianapolis colts": "IND", "jacksonville jaguars": "JAX",
    "kansas city chiefs": "KC", "las vegas raiders": "LV", "los angeles chargers": "LAC",
    "los angeles rams": "LA", "miami dolphins": "MIA", "minnesota vikings": "MIN",
    "new england patriots": "NE", "new orleans saints": "NO", "new york giants": "NYG",
    "new york jets": "NYJ", "philadelphia eagles": "PHI", "pittsburgh steelers": "PIT",
    "san francisco 49ers": "SF", "seattle seahawks": "SEA", "tampa bay buccaneers": "TB",
    "tennessee titans": "TEN", "washington commanders": "WAS",
}


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------
def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def norm_name(s) -> str:
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ""
    s = str(s).strip()
    if "," in s:
        parts = [p.strip() for p in s.split(",")]
        if len(parts) == 2 and parts[0] and parts[1]:
            s = parts[1] + " " + parts[0]
    s = s.lower().replace("’", "'")
    s = re.sub(r"[^a-z ]", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def name_parts(s: str):
    n = norm_name(s)
    if not n:
        return ("", "")
    parts = [p for p in n.split() if p not in ("jr", "sr", "ii", "iii", "iv")]
    if not parts:
        return ("", "")
    return (parts[-1], parts[0][0])


def match_name_key(name: str, full_map: dict, parts_map: dict):
    """Match full/abbreviated name to a canonical id.
    full_map: normalized full name -> id; parts_map: (last, initial) -> id (or list).
    """
    n = norm_name(name)
    if n in full_map:
        return full_map[n]
    last, ini = name_parts(name)
    if (last, ini) in parts_map:
        v = parts_map[(last, ini)]
        return v[0] if isinstance(v, list) else v
    return None


def add_name_part_maps(df_names: pd.DataFrame, id_col="pid", name_col="name"):
    full_map, parts_map = {}, {}
    for pid, nm in zip(df_names[id_col].astype(str), df_names[name_col]):
        n = norm_name(nm)
        if not n:
            continue
        full_map.setdefault(n, pid)
        last, ini = name_parts(nm)
        if last:
            parts_map.setdefault((last, ini), []).append(pid)
    for k, v in list(parts_map.items()):
        # de-dup
        parts_map[k] = list(dict.fromkeys(v))
    return full_map, parts_map


def fee_taker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0


def fee_maker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0) / 100.0


def boot_mean(df, val_col, cluster_col, B=B, seed=SEED):
    if len(df) == 0:
        return (None, None, None)
    d = df[[val_col, cluster_col]].dropna()
    if len(d) == 0:
        return (None, None, None)
    g = d.groupby(cluster_col)[val_col].agg(["sum", "count"])
    s = g["sum"].to_numpy(float)
    c = g["count"].to_numpy(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), size=(B, len(g)))
    est = s[idx].sum(axis=1) / np.maximum(c[idx].sum(axis=1), 1e-12)
    lo, hi = np.percentile(est, [2.5, 97.5])
    p = 2.0 * min((est <= 0).mean(), (est >= 0).mean())
    p = min(1.0, max(p, 1.0 / (B + 1)))
    return (float(lo), float(hi), float(p))


def boot_ratio(df, num_col, den_col, cluster_col, B=B, seed=SEED):
    if len(df) == 0:
        return (None, None, None)
    d = df[[num_col, den_col, cluster_col]].dropna()
    if len(d) == 0 or d[den_col].sum() <= 0:
        return (None, None, None)
    g = d.groupby(cluster_col)[[num_col, den_col]].sum()
    n = g[num_col].to_numpy(float)
    c = g[den_col].to_numpy(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(g), size=(B, len(g)))
    est = n[idx].sum(axis=1) / np.maximum(c[idx].sum(axis=1), 1e-12)
    lo, hi = np.percentile(est, [2.5, 97.5])
    p = 2.0 * min((est <= 0).mean(), (est >= 0).mean())
    p = min(1.0, max(p, 1.0 / (B + 1)))
    return (float(lo), float(hi), float(p))


def bh_holm(tests):
    """tests: list of dicts with key 'p'. Adds q_BH and p_holm."""
    if not tests:
        return tests
    p = np.array([float(t["p"]) for t in tests])
    m = len(p)
    order = np.argsort(p, kind="mergesort")
    ps = p[order]
    qs = ps * m / (np.arange(m) + 1)
    qs = np.minimum.accumulate(qs[::-1])[::-1]
    qs = np.clip(qs, 0, 1)
    q = np.empty(m)
    q[order] = qs
    holm_s = np.maximum.accumulate(ps * (m - np.arange(m)))
    holm_s = np.clip(holm_s, 0, 1)
    holm = np.empty(m)
    holm[order] = holm_s
    for i, t in enumerate(tests):
        t["q_BH"] = float(q[i])
        t["p_holm"] = float(holm[i])
    return tests


# ---------------------------------------------------------------------------
# Venn-Abers calibrator (inductive, grid approximation)
# ---------------------------------------------------------------------------
class VennAbers:
    def __init__(self, n_grid=256):
        self.n_grid = n_grid
        self.grid = None
        self.pmid = None
        self.plo = None
        self.phi = None

    def fit(self, calib_scores, y):
        s = np.asarray(calib_scores, float)
        y = np.asarray(y, float)
        grid = np.unique(np.quantile(s, np.linspace(0, 1, self.n_grid)))
        if len(grid) < 3:
            grid = np.unique(np.concatenate([grid, [0.0, 0.5, 1.0]]))
        p0 = np.empty(len(grid))
        p1 = np.empty(len(grid))
        xs = np.concatenate([s, [0.0]])  # placeholder length
        for gi, gval in enumerate(grid):
            x_aug = np.append(s, gval)
            for label, out in ((0.0, p0), (1.0, p1)):
                y_aug = np.append(y, label)
                iso = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip")
                iso.fit(x_aug, y_aug)
                out[gi] = float(np.clip(iso.predict(np.array([gval]))[0], 0.0, 1.0))
        self.grid = grid
        self.plo = np.minimum(p0, p1)
        self.phi = np.maximum(p0, p1)
        self.pmid = 0.5 * (self.plo + self.phi)
        return self

    def predict(self, scores):
        s = np.asarray(scores, float)
        p = np.interp(s, self.grid, self.pmid)
        lo = np.interp(s, self.grid, self.plo)
        hi = np.interp(s, self.grid, self.phi)
        return np.clip(p, 0.0, 1.0), np.clip(lo, 0.0, 1.0), np.clip(hi, 0.0, 1.0)


# ---------------------------------------------------------------------------
# Historical data loading and leak-free roster shock table
# ---------------------------------------------------------------------------
def load_nba_athlete_names():
    full, parts = {}, {}
    for p in glob.glob(str(DATA / "nba_factors" / "athletes" / "*.json")):
        try:
            j = json.load(open(p))
        except Exception:
            continue
        pid = str(j.get("id", ""))
        nm = j.get("displayName", "")
        if pid and nm:
            n = norm_name(nm)
            if n:
                full.setdefault(n, pid)
                last, ini = name_parts(nm)
                if last:
                    parts.setdefault((last, ini), []).append(pid)
    for k, v in list(parts.items()):
        parts[k] = list(dict.fromkeys(v))
    return full, parts


def load_hist_nba():
    pf = pd.read_pickle(DATA / "nba_factors" / "player_features.pkl")
    pf = pf[pf.season.isin([2023, 2024, 2025])].copy()
    smap = {2023: "2023-24", 2024: "2024-25", 2025: "2025-26"}
    pf["season"] = pf["season"].map(smap).astype(str)
    pf["date"] = pd.to_datetime(pf["date"]).dt.normalize()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    pf["team"] = pf["team"].astype(str)
    full, parts = load_nba_athlete_names()
    # name map via fs_nba_base as well (covers all prop players)
    base = pd.read_parquet(FR / "fs_nba_base.parquet", columns=["pid", "player", "gid", "stat", "line", "nv_over", "over", "actual", "date_et", "season", "team"])
    base["pid"] = base["pid"].astype(str)
    nm = base[["pid", "player"]].drop_duplicates("pid")
    for pid, player in zip(nm.pid, nm.player):
        n = norm_name(player)
        if n and pid not in set(full.values()):
            full.setdefault(n, pid)
        last, ini = name_parts(player)
        if last:
            parts.setdefault((last, ini), []).append(pid)
    for k, v in list(parts.items()):
        parts[k] = list(dict.fromkeys(v))
    pid2name = {}
    for n, pid in full.items():
        pid2name.setdefault(pid, n)
    # build pid -> display name map for norm_name lookup (use raw names from athletes)
    pid2raw = {}
    for p in glob.glob(str(DATA / "nba_factors" / "athletes" / "*.json")):
        try:
            j = json.load(open(p))
            pid2raw[str(j.get("id", ""))] = j.get("displayName", "")
        except Exception:
            pass
    pf["player_norm"] = pf["pid"].map(lambda x: norm_name(pid2raw.get(x, "")))
    box = pd.DataFrame({
        "season": pf["season"],
        "gid": pf["gid"],
        "date": pf["date"],
        "team": pf["team"],
        "pid": pf["pid"],
        "player_norm": pf["player_norm"],
        "pos": pf["pos"].astype(str) if "pos" in pf else "",
        "usage": pd.to_numeric(pf["min"], errors="coerce"),
        "role": pd.to_numeric(pf["starter"], errors="coerce"),
        "pts": pd.to_numeric(pf["pts"], errors="coerce"),
        "reb": pd.to_numeric(pf["reb"], errors="coerce"),
        "ast": pd.to_numeric(pf["ast"], errors="coerce"),
        "tpm": pd.to_numeric(pf["tpm"], errors="coerce"),
    })
    box = box.dropna(subset=["usage"])
    box = box[box["usage"] > 0]
    box = box.drop_duplicates(["gid", "pid"], keep="first")
    base["date"] = pd.to_datetime(base["date_et"]).dt.normalize()
    base["season"] = base["season"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base["gid"] = base["gid"].astype(str)
    base["team"] = base["team"].astype(str)
    base["stat"] = base["stat"].astype(str).str.lower()
    lines = base.rename(columns={"nv_over": "ask", "over": "y"}).copy()
    lines["line"] = pd.to_numeric(lines["line"], errors="coerce")
    lines["ask"] = pd.to_numeric(lines["ask"], errors="coerce")
    lines["y"] = pd.to_numeric(lines["y"], errors="coerce")
    lines["actual"] = pd.to_numeric(lines["actual"], errors="coerce")
    lines["sport"] = "nba"
    lines["player_norm"] = ""
    lines = lines[["sport", "season", "gid", "pid", "date", "team", "stat", "line", "ask", "y", "actual", "player_norm"]]
    return box, lines, (full, parts), pid2raw


def load_hist_nfl():
    nf = pd.read_parquet(FR / "fs_nfl_dataset.parquet")
    props = pd.read_parquet(FR / "fbq006_nfl_props_dataset.parquet",
                            columns=["event_id", "market", "player", "line", "gid", "pid", "date", "nfl_season",
                                     "actual", "y", "market_p", "modal_line"])
    nf = nf[nf.season.isin([2023, 2024, 2025])].copy()
    nf["season"] = nf["season"].astype(str)
    nf["date"] = pd.to_datetime(nf["date"]).dt.normalize()
    nf["gid"] = nf["gid"].astype(str)
    nf["pid"] = nf["pid"].astype(str)
    nf["team"] = nf["team"].astype(str)
    nf["player_norm"] = nf["player_name"].map(norm_name)
    snap = pd.to_numeric(nf["snap_pct"], errors="coerce")
    if snap.dropna().max() is not None and snap.dropna().max() <= 1.5:
        snap = snap * 100.0
    nf["role"] = snap / 100.0  # 0-1
    nf["usage"] = pd.to_numeric(nf["targets"], errors="coerce").fillna(0) + pd.to_numeric(nf["carries"], errors="coerce").fillna(0)
    box = pd.DataFrame({
        "season": nf["season"], "gid": nf["gid"], "date": nf["date"], "team": nf["team"], "pid": nf["pid"],
        "player_norm": nf["player_norm"], "pos": nf["position"].astype(str),
        "usage": nf["usage"].astype(float), "role": nf["role"].astype(float),
        "rec_yds": pd.to_numeric(nf["receiving_yards"], errors="coerce"),
        "receptions": pd.to_numeric(nf["receptions"], errors="coerce"),
        "rush_yds": pd.to_numeric(nf["rushing_yards"], errors="coerce"),
    })
    box = box.drop_duplicates(["gid", "pid"], keep="first")
    props = props[props.nfl_season.isin([2023, 2024, 2025])].copy()
    mmap = {"player_reception_yds": "rec_yds", "player_receptions": "receptions", "player_rush_yds": "rush_yds"}
    props["stat"] = props["market"].map(mmap)
    props = props[props["stat"].notna()].copy()
    props["season"] = props["nfl_season"].astype(str)
    props["gid"] = props["gid"].astype(str)
    props["pid"] = props["pid"].astype(str)
    props["date"] = pd.to_datetime(props["date"]).dt.normalize()
    # team from box (first matching)
    tm = box[["gid", "pid", "team"]].drop_duplicates(["gid", "pid"])
    props = props.merge(tm, on=["gid", "pid"], how="left")
    lines = pd.DataFrame({
        "sport": "nfl", "season": props["season"], "gid": props["gid"], "pid": props["pid"],
        "date": props["date"], "team": props["team"].fillna(""), "stat": props["stat"],
        "line": pd.to_numeric(props["line"], errors="coerce"),
        "ask": pd.to_numeric(props["market_p"], errors="coerce"),
        "y": pd.to_numeric(props["y"], errors="coerce"),
        "actual": pd.to_numeric(props["actual"], errors="coerce"),
        "player_norm": props["player"].map(norm_name),
    })
    names = nf[["pid", "player_name"]].drop_duplicates("pid")
    full, parts = add_name_part_maps(names.rename(columns={"player_name": "name"}))
    return box, lines, (full, parts)


def load_hist_nhl():
    nh = pd.read_parquet(FR / "fs_nhl_dataset.parquet")
    h = pd.read_parquet(FR / "fs_nhl_contracts_features.parquet",
                        columns=["gid", "pid", "date", "stat", "line", "y", "market_p", "player", "season", "actual"])
    seasons = ["2023-24", "2024-25", "2025-26", "2026-27"]
    nh = nh[nh.season.isin(seasons)].copy()
    nh["date"] = pd.to_datetime(nh["date"]).dt.normalize()
    nh["gid"] = nh["gid"].astype(str)
    nh["pid"] = nh["pid"].astype(str)
    nh["team"] = nh["team"].astype(str)
    nh["season"] = nh["season"].astype(str)
    # full name map: contracts player/pid + abbreviated dataset names
    names = pd.concat([
        h[["pid", "player"]].rename(columns={"player": "name"}),
        nh[["pid", "name"]],
    ], ignore_index=True)
    names = names[names["name"].notna()].copy()
    names["pid"] = names["pid"].astype(str)
    full, parts = add_name_part_maps(names.drop_duplicates(["pid", "name"]))
    pid2name = {}
    for pid, nm in zip(h["pid"].astype(str), h["player"]):
        if isinstance(nm, str) and nm.strip():
            pid2name.setdefault(pid, norm_name(nm))
    for pid, nm in zip(nh["pid"].astype(str), nh["name"]):
        if isinstance(nm, str) and nm.strip():
            n = norm_name(nm)
            if len(n.split()) >= 2:
                pid2name.setdefault(pid, n)
    pp = pd.to_numeric(nh.get("pp_share"), errors="coerce")
    if pp.dropna().empty:
        pp = pd.to_numeric(nh.get("pp_toi"), errors="coerce")
    box = pd.DataFrame({
        "season": nh["season"], "gid": nh["gid"], "date": nh["date"], "team": nh["team"], "pid": nh["pid"],
        "player_norm": nh["pid"].map(lambda x: pid2name.get(x, "")),
        "pos": nh["pos"].astype(str) if "pos" in nh else "",
        "usage": pd.to_numeric(nh["cur_toi"], errors="coerce"),
        "role": pd.to_numeric(pp, errors="coerce").fillna(0.0),
        "points": pd.to_numeric(nh["y_points"], errors="coerce"),
        "sog": pd.to_numeric(nh["y_sog"], errors="coerce"),
    })
    box = box.drop_duplicates(["gid", "pid"], keep="first")
    h = h[h.season.isin(seasons)].copy()
    h["stat"] = h["stat"].astype(str).str.lower()
    h = h[h.stat.isin(["points", "sog"])].copy()
    h["date"] = pd.to_datetime(h["date"]).dt.normalize()
    h["gid"] = h["gid"].astype(str)
    h["pid"] = h["pid"].astype(str)
    tm = box[["gid", "pid", "team"]].drop_duplicates(["gid", "pid"])
    h = h.merge(tm, on=["gid", "pid"], how="left")
    lines = pd.DataFrame({
        "sport": "nhl", "season": h["season"].astype(str), "gid": h["gid"], "pid": h["pid"],
        "date": h["date"], "team": h["team"].fillna(""), "stat": h["stat"],
        "line": pd.to_numeric(h["line"], errors="coerce"),
        "ask": pd.to_numeric(h["market_p"], errors="coerce"),
        "y": pd.to_numeric(h["y"], errors="coerce"),
        "actual": pd.to_numeric(h["actual"], errors="coerce"),
        "player_norm": h["player"].map(norm_name),
    })
    return box, lines, (full, parts), pid2name


def build_roster_table(hist: pd.DataFrame, sport: str, target_gids=None, return_all=False):
    """Leak-free roster snapshot per team-game.

    Prior features for every candidate player come only from appearances strictly
    earlier than the target game date (within the supplied hist grouping season).
    Returns beneficiary rows (top-6 present eligible players per team-game) with
    shock flag, vacancy share, prior usage/role/stat means and sds.  If
    return_all=True, also returns the full candidate snapshot (including absent
    players) for verified-trigger use in the Dec-2026 panels.
    """
    stat_cols = SPORT_STATS[sport]
    usage_col = "usage"
    role_col = "role"
    out_rows = []
    all_rows = []
    hist = hist.sort_values(["season", "team", "date", "gid"])
    for (season, team), grp in hist.groupby(["season", "team"], sort=False):
        grp = grp.sort_values(["date", "gid"])
        games = grp[["gid", "date"]].drop_duplicates().sort_values(["date", "gid"]).reset_index(drop=True)
        gidx = {g: i for i, g in enumerate(games["gid"].tolist())}
        grp = grp.copy()
        grp["gi"] = grp["gid"].map(gidx)
        play = {}
        for pid, pg in grp.groupby("pid", sort=False):
            pg = pg.sort_values("gi")
            play[pid] = {
                "gi": pg["gi"].to_numpy(int),
                "usage": pd.to_numeric(pg["usage"], errors="coerce").to_numpy(float),
                "role": pd.to_numeric(pg["role"], errors="coerce").to_numpy(float),
                "stats": {s: pd.to_numeric(pg[s], errors="coerce").to_numpy(float) for s in stat_cols},
                "pn": pg["player_norm"].iloc[0] if "player_norm" in pg else "",
                "pos": str(pg["pos"].iloc[0]) if "pos" in pg else "",
            }
        present = {g: set() for g in games["gid"].tolist()}
        rowmap = {}
        for r in grp.itertuples(index=False):
            d = r._asdict()
            present[d["gid"]].add(str(d["pid"]))
            rowmap[(d["gid"], str(d["pid"]))] = d
        pids = list(play.keys())
        min_hi = MIN_HIGH[sport]
        min_ben = MIN_BEN[sport]
        for i, (gid, date) in enumerate(zip(games["gid"].tolist(), games["date"].tolist())):
            if target_gids is not None and gid not in target_gids:
                continue
            cands = []
            for pid in pids:
                P = play[pid]
                mask = P["gi"] < i
                if int(mask.sum()) < 3:
                    continue
                if int(np.sum((P["gi"] >= i - 5) & (P["gi"] < i))) < 2:
                    continue
                idxs = np.where(mask)[0][-10:]
                u_arr = P["usage"][idxs]
                u_arr = u_arr[np.isfinite(u_arr)]
                if len(u_arr) == 0:
                    continue
                prior_usage = float(u_arr.mean())
                if not np.isfinite(prior_usage) or prior_usage <= 0:
                    continue
                r_arr = P["role"][idxs]
                r_arr = r_arr[np.isfinite(r_arr)]
                prior_role = float(r_arr.mean()) if len(r_arr) else 0.0
                pr = pid in present[gid]
                row = rowmap.get((gid, pid)) if pr else None
                rec = {
                    "season": season, "gid": gid, "date": date, "team": team, "pid": pid,
                    "player_norm": P["pn"], "pos": P["pos"], "present": pr,
                    "prior_usage": prior_usage, "prior_role": prior_role,
                    "prior_apps": int(mask.sum()),
                    "actual_usage": float(row["usage"]) if row is not None and np.isfinite(row["usage"]) else np.nan,
                }
                for s in stat_cols:
                    arr = P["stats"][s][idxs]
                    arr = arr[np.isfinite(arr)]
                    rec["prior_mean_" + s] = float(arr.mean()) if len(arr) else np.nan
                    rec["prior_sd_" + s] = float(arr.std(ddof=1)) if len(arr) > 1 else np.nan
                    rec["actual_" + s] = float(row.get(s, np.nan)) if row is not None else np.nan
                cands.append(rec)
            if not cands:
                continue
            cdf = pd.DataFrame(cands).sort_values("prior_usage", ascending=False).reset_index(drop=True)
            cdf["rank_all"] = np.arange(1, len(cdf) + 1)
            team_total = float(cdf["prior_usage"].sum())
            if return_all:
                all_rows.append(cdf)
            high = cdf[(cdf["rank_all"] <= 2) & (cdf["prior_usage"] >= min_hi)]
            absent_high = high[~high["present"]]
            shock = int(len(absent_high) > 0)
            out_usage = float(absent_high["prior_usage"].sum()) if shock else 0.0
            vac = out_usage / team_total if (shock and team_total > 0) else 0.0
            ben = cdf[cdf["present"] & (cdf["prior_usage"] >= min_ben)].sort_values("prior_usage", ascending=False).head(6).copy()
            if len(ben) == 0:
                continue
            ben["shock"] = shock
            ben["out_usage"] = out_usage
            ben["vacancy_share"] = vac
            ben["team_total_usage"] = team_total
            ben["ben_rank"] = np.arange(1, len(ben) + 1)
            ben["ben_prior_share"] = ben["prior_usage"] / team_total if team_total > 0 else 0.0
            out_rows.append(ben)
    ben_df = pd.concat(out_rows, ignore_index=True) if out_rows else pd.DataFrame()
    if return_all:
        all_df = pd.concat(all_rows, ignore_index=True) if all_rows else pd.DataFrame()
        return ben_df, all_df
    return ben_df


def attach_lines_to_benef(lines: pd.DataFrame, ben: pd.DataFrame, sport: str):
    """Join 35-65c lines to beneficiary player-games and add stat-specific priors."""
    if len(ben) == 0 or len(lines) == 0:
        return pd.DataFrame()
    d = lines.copy()
    d = d[d["sport"] == sport]
    d = d[(d["ask"] >= BAND[0] - 1e-9) & (d["ask"] <= BAND[1] + 1e-9)]
    d = d[d["y"].notna() & d["line"].notna() & d["ask"].notna()]
    mmdd = d["date"].dt.strftime("%m-%d")
    d = d[~mmdd.isin(BAD_MMDD)].copy()
    b = ben.copy()
    keep = ["season", "gid", "pid", "team", "shock", "out_usage", "vacancy_share", "team_total_usage",
            "prior_usage", "prior_role", "prior_apps", "ben_rank", "ben_prior_share"]
    for s in SPORT_STATS[sport]:
        keep += ["prior_mean_" + s, "prior_sd_" + s]
    b = b[keep].copy()
    m = d.merge(b, on=["season", "gid", "pid"], how="inner", suffixes=("", "_b"))
    if len(m) == 0:
        return m
    m["prior_stat_mean"] = np.nan
    m["prior_stat_sd"] = np.nan
    for s in SPORT_STATS[sport]:
        mask = m["stat"] == s
        m.loc[mask, "prior_stat_mean"] = m.loc[mask, "prior_mean_" + s]
        m.loc[mask, "prior_stat_sd"] = m.loc[mask, "prior_sd_" + s]
    m = m[m["prior_stat_mean"].notna()].copy()
    m["stat_id"] = m["stat"]
    m["z_line"] = (m["line"] + 0.5 - m["prior_stat_mean"]) / m["prior_stat_sd"].replace(0, np.nan).clip(lower=0.25)
    m["z_line"] = m["z_line"].fillna((m["line"] + 0.5 - m["prior_stat_mean"]) / 1.0)
    return m


def model_features(df: pd.DataFrame):
    X = pd.DataFrame(index=df.index)
    ask = pd.to_numeric(df["ask"], errors="coerce").clip(1e-4, 1 - 1e-4)
    X["ask"] = ask
    X["logit_ask"] = np.log(ask / (1.0 - ask))
    X["line"] = pd.to_numeric(df["line"], errors="coerce")
    X["prior_stat_mean"] = pd.to_numeric(df["prior_stat_mean"], errors="coerce")
    X["prior_stat_sd"] = pd.to_numeric(df["prior_stat_sd"], errors="coerce")
    X["z_line"] = pd.to_numeric(df["z_line"], errors="coerce")
    X["prior_usage"] = pd.to_numeric(df["prior_usage"], errors="coerce")
    X["prior_role"] = pd.to_numeric(df["prior_role"], errors="coerce")
    X["vacancy_share"] = pd.to_numeric(df["vacancy_share"], errors="coerce")
    X["ben_prior_share"] = pd.to_numeric(df["ben_prior_share"], errors="coerce")
    X["ben_rank"] = pd.to_numeric(df["ben_rank"], errors="coerce")
    X["shock"] = pd.to_numeric(df["shock"], errors="coerce")
    X["shock_x_vac"] = X["shock"] * X["vacancy_share"]
    X["shock_x_z"] = X["shock"] * X["z_line"]
    for s in ["nba", "nfl", "nhl"]:
        X["sport_" + s] = (df["sport"] == s).astype(float)
    for s in ["pts", "reb", "ast", "tpm", "rec_yds", "receptions", "rush_yds", "points", "sog"]:
        X["stat_" + s] = (df["stat"] == s).astype(float)
    return X


def usage_features(df: pd.DataFrame):
    X = pd.DataFrame(index=df.index)
    X["prior_usage"] = pd.to_numeric(df["prior_usage"], errors="coerce")
    X["prior_role"] = pd.to_numeric(df["prior_role"], errors="coerce")
    X["vacancy_share"] = pd.to_numeric(df["vacancy_share"], errors="coerce")
    X["out_usage"] = pd.to_numeric(df["out_usage"], errors="coerce")
    X["ben_prior_share"] = pd.to_numeric(df["ben_prior_share"], errors="coerce")
    X["ben_rank"] = pd.to_numeric(df["ben_rank"], errors="coerce")
    X["team_total_usage"] = pd.to_numeric(df["team_total_usage"], errors="coerce")
    for s in ["nba", "nfl", "nhl"]:
        X["sport_" + s] = (df["sport"] == s).astype(float)
    return X


def fit_usage_model(train_ben: pd.DataFrame):
    d = train_ben[train_ben["shock"] == 1].copy()
    d = d[d["actual_usage"].notna() & d["prior_usage"].notna()].copy()
    d["delta_usage"] = d["actual_usage"] - d["prior_usage"]
    # clip extreme target (robustness)
    lo, hi = d["delta_usage"].quantile([0.01, 0.99])
    y = d["delta_usage"].clip(lo, hi).to_numpy(float)
    X = usage_features(d).fillna(-999.0)
    scaler = StandardScaler()
    Xs = scaler.fit_transform(X)
    reg = Ridge(alpha=10.0)
    reg.fit(Xs, y)
    return scaler, reg, X.columns.tolist(), float(d["delta_usage"].mean())


def predict_usage_model(ben: pd.DataFrame, scaler, reg, cols):
    if len(ben) == 0:
        return np.array([])
    X = usage_features(ben).reindex(columns=cols, fill_value=0.0).fillna(-999.0)
    Xs = scaler.transform(X)
    return reg.predict(Xs)


class OutcomeModel:
    """LightGBM base model + Venn-Abers calibrator fitted chronologically."""

    def __init__(self, fit_frac=0.80):
        self.fit_frac = fit_frac
        self.model = None
        self.va = None
        self.cols = None

    def fit(self, df_train: pd.DataFrame):
        df = df_train.sort_values("date").reset_index(drop=True)
        X = model_features(df)
        self.cols = X.columns.tolist()
        y = df["y"].astype(int).to_numpy()
        dates = np.sort(df["date"].unique())
        if len(dates) < 5:
            cut = dates[-1]
        else:
            cut = dates[int(len(dates) * self.fit_frac)]
        fit_mask = (df["date"] <= cut).to_numpy()
        cal_mask = ~fit_mask
        if fit_mask.sum() < 200 or cal_mask.sum() < 100:
            # fallback 80/20 random-by-date halves
            cut = dates[len(dates) // 2]
            fit_mask = (df["date"] <= cut).to_numpy()
            cal_mask = ~fit_mask
        self.model = lgb.LGBMClassifier(
            n_estimators=250, learning_rate=0.05, num_leaves=15, max_depth=6,
            min_child_samples=80, subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
            reg_lambda=1.0, random_state=SEED, n_jobs=1, verbose=-1,
        )
        self.model.fit(X.loc[fit_mask], y[fit_mask])
        cal_scores = self.model.predict_proba(X.loc[cal_mask])[:, 1]
        self.va = VennAbers(n_grid=256).fit(cal_scores, y[cal_mask])
        self.n_fit = int(fit_mask.sum())
        self.n_cal = int(cal_mask.sum())
        self.cut_date = str(pd.Timestamp(cut).date())
        return self

    def predict(self, df_test: pd.DataFrame):
        if len(df_test) == 0:
            return np.array([]), np.array([]), np.array([])
        X = model_features(df_test).reindex(columns=self.cols, fill_value=0.0)
        scores = self.model.predict_proba(X)[:, 1]
        p, lo, hi = self.va.predict(scores)
        return p, lo, hi


class PerSportOutcomeModel:
    """GB-198: fit the LightGBM + Venn-Abers calibrator separately per sport.

    The previous code fitted one pooled model and one pooled calibrator on NBA+NFL+NHL rows,
    which breaks the standing rule that sports stay strictly separated. Sports with too few
    rows to fit fall back to no prediction (NaN), never to another sport's calibrator."""

    def __init__(self, fit_frac=0.80):
        self.fit_frac = fit_frac
        self.models = {}
        self.n_fit = 0
        self.n_cal = 0
        self.cut_date = {}

    def fit(self, df_train: pd.DataFrame):
        for sp, sub in df_train.groupby("sport"):
            if len(sub) < 300 or sub["y"].nunique() < 2:
                continue
            try:
                m = OutcomeModel(fit_frac=self.fit_frac).fit(sub)
            except Exception:
                continue
            self.models[str(sp)] = m
            self.n_fit += m.n_fit
            self.n_cal += m.n_cal
            self.cut_date[str(sp)] = m.cut_date
        return self

    def predict(self, df_test: pd.DataFrame):
        n = len(df_test)
        p = np.full(n, np.nan); lo = np.full(n, np.nan); hi = np.full(n, np.nan)
        if n == 0:
            return p, lo, hi
        sports = df_test["sport"].astype(str).to_numpy()
        for sp, m in self.models.items():
            idx = np.where(sports == sp)[0]
            if len(idx) == 0:
                continue
            pp, ll, hh = m.predict(df_test.iloc[idx])
            p[idx] = pp; lo[idx] = ll; hi[idx] = hh
        return p, lo, hi


def evaluate_group(df: pd.DataFrame, group_name: str, variant: str, sport_name: str):
    """Side-by-side metrics + clustered bootstrap CIs for a row subset."""
    n = len(df)
    if n == 0:
        return None
    ask = pd.to_numeric(df["ask"], errors="coerce").to_numpy(float)
    y = pd.to_numeric(df["y"], errors="coerce").to_numpy(float)
    mp = pd.to_numeric(df["model_p"], errors="coerce").to_numpy(float)
    fee = fee_taker(ask)
    fee_m = fee_maker(ask)
    cost = ask + fee
    cost_m = ask + fee_m
    profit = y - cost
    profit_m = y - cost_m
    out = {
        "group": group_name, "sport": sport_name, "variant": variant,
        "n": int(n), "n_games": int(df["gid"].nunique()), "n_dates": int(df["date"].nunique()),
        "mean_ask": float(np.nanmean(ask)),
        "mean_model_p": float(np.nanmean(mp)),
        "realized_hit_rate": float(np.nanmean(y)),
        "realized_minus_ask": float(np.nanmean(y - ask)),
        "realized_minus_model_p": float(np.nanmean(y - mp)),
        "brier_model": float(np.nanmean((mp - y) ** 2)),
        "brier_market": float(np.nanmean((ask - y) ** 2)),
        "logloss_model": float(np.nanmean(-(y * np.log(np.clip(mp, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - mp, 1e-6, 1 - 1e-6))))),
        "logloss_market": float(np.nanmean(-(y * np.log(np.clip(ask, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - ask, 1e-6, 1 - 1e-6))))),
        "roi_taker": float(np.sum(profit) / np.sum(cost)) if np.sum(cost) > 0 else None,
        "roi_maker": float(np.sum(profit_m) / np.sum(cost_m)) if np.sum(cost_m) > 0 else None,
        "ci": {},
        "tests": [],
    }
    out["dbrier"] = out["brier_model"] - out["brier_market"]
    out["dlogloss"] = out["logloss_model"] - out["logloss_market"]
    df2 = df.copy().reset_index(drop=True)
    df2["y_minus_ask"] = y - ask
    df2["y_minus_model"] = y - mp
    df2["profit"] = profit
    df2["cost"] = cost
    df2["profit_maker"] = profit_m
    df2["cost_maker"] = cost_m
    df2["dbrier_row"] = (mp - y) ** 2 - (ask - y) ** 2
    df2["dlogloss_row"] = (
        -(y * np.log(np.clip(mp, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - mp, 1e-6, 1 - 1e-6)))
        - (-(y * np.log(np.clip(ask, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - ask, 1e-6, 1 - 1e-6))))
    )
    metrics = [
        ("realized_minus_ask", "mean", "y_minus_ask", "realized_minus_ask"),
        ("realized_minus_model_p", "mean", "y_minus_model", "realized_minus_model_p"),
        ("roi_taker", "ratio", ("profit", "cost"), "roi_taker"),
        ("roi_maker", "ratio", ("profit_maker", "cost_maker"), "roi_maker"),
        ("dbrier", "mean", "dbrier_row", "dbrier"),
        ("dlogloss", "mean", "dlogloss_row", "dlogloss"),
    ]
    for mname, kind, col, est_key in metrics:
        for cl in ["gid", "date"]:
            if kind == "mean":
                lo, hi, p = boot_mean(df2, col, cl)
            else:
                lo, hi, p = boot_ratio(df2, col[0], col[1], cl)
            out["ci"][f"{mname}_{cl}"] = [lo, hi]
            if p is not None:
                out["tests"].append({
                    "name": f"{group_name}|{sport_name}|{variant}|{mname}|{cl}",
                    "estimate": out[est_key], "p": p, "ci_low": lo, "ci_high": hi,
                })
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Dec-2026 panels: box parsing, E3 Kalshi ladder timing panel, forward panel
# ---------------------------------------------------------------------------
MONTH_NUM = {'JAN': 1, 'FEB': 2, 'MAR': 3, 'APR': 4, 'MAY': 5, 'JUN': 6,
             'JUL': 7, 'AUG': 8, 'SEP': 9, 'OCT': 10, 'NOV': 11, 'DEC': 12}
NBA_ALIAS2BOX = {'GSW': 'GS', 'NOP': 'NO', 'NYK': 'NY', 'SAS': 'SA', 'UTA': 'UTAH', 'WAS': 'WSH',
                 'BRK': 'BKN', 'PHO': 'PHX', 'CHO': 'CHA'}
NHL_ALIAS2BOX = {'LA': 'LAK', 'TB': 'TBL', 'NJ': 'NJD', 'SJ': 'SJS'}
TEAM_ALIAS2BOX = {**NBA_ALIAS2BOX, **NHL_ALIAS2BOX}
ALLOWED_LADDER_MARKETS = {
    'nba': {'PROP:player_points', 'PROP:player_rebounds', 'PROP:player_assists', 'PROP:player_threes'},
    'nhl': {'PROP:player_points'},
    'nfl': {'PROP:player_reception_yds', 'PROP:player_receptions', 'PROP:player_rush_yds'},
}
LADDER_STAT_MAP = {
    'PROP:player_points': 'pts', 'PROP:player_rebounds': 'reb', 'PROP:player_assists': 'ast',
    'PROP:player_threes': 'tpm', 'PROP:player_reception_yds': 'rec_yds',
    'PROP:player_receptions': 'receptions', 'PROP:player_rush_yds': 'rush_yds',
}
FORWARD_STAT_MAP = {
    'points': ('pts', 'nba'), 'rebounds': ('reb', 'nba'), 'assists': ('ast', 'nba'), 'threes': ('tpm', 'nba'),
}


def parse_ticker(t, teams_set):
    parts = str(t).split('-')
    if len(parts) < 3:
        return None
    rest = parts[1]
    code = parts[2]
    m = re.match(r'^(\d{2})([A-Z]{3})(\d{2})([A-Z]+)$', rest)
    if not m or m.group(2) not in MONTH_NUM:
        return None
    date = f"20{m.group(1)}-{MONTH_NUM[m.group(2)]:02d}-{m.group(3)}"
    game = m.group(4)
    team = ini = last = sweater = None
    for ta in sorted(teams_set, key=len, reverse=True):
        if code.startswith(ta):
            r = code[len(ta):]
            m2 = re.match(r'^([A-Z])([A-Z]+?)(\d+)$', r)
            if m2:
                team, ini, last, sweater = TEAM_ALIAS2BOX.get(ta, ta), m2.group(1).lower(), m2.group(2).lower(), m2.group(3)
                break
    return {'date': date, 'game': game, 'team': team, 'ini': ini, 'last': last, 'sweater': sweater}


def parse_nba_box_all():
    rows, games = [], {}
    for sub in ['nba_v2/box', 'nba_box']:
        for p in sorted(glob.glob(str(DATA / 'raw' / sub / '*.json'))):
            try:
                j = json.load(open(p))
            except Exception:
                continue
            gid = str(j.get('id') or '')
            if not gid or gid in games:
                continue
            comps = j.get('header', {}).get('competitions', []) if isinstance(j.get('header'), dict) else []
            start_s = comps[0].get('date') if comps else j.get('date')
            start_ts = pd.to_datetime(start_s, utc=True, errors='coerce')
            if pd.isna(start_ts):
                continue
            local_date = (start_ts - pd.Timedelta(hours=5)).strftime('%Y-%m-%d')
            home = away = home_name = away_name = None
            if comps:
                for c in comps[0].get('competitors', []) or []:
                    ab = c.get('team', {}).get('abbreviation')
                    nm = c.get('team', {}).get('displayName', '')
                    if c.get('homeAway') == 'home':
                        home, home_name = ab, nm
                    else:
                        away, away_name = ab, nm
            games[gid] = {'gid': gid, 'start_utc': start_ts, 'date_local': local_date,
                          'home': home, 'away': away, 'home_name': home_name, 'away_name': away_name}
            for tobj in j.get('players', []) or []:
                team = tobj.get('team', {}).get('abbreviation')
                team_name = tobj.get('team', {}).get('displayName', '')
                for st in tobj.get('statistics', []) or []:
                    names = st.get('names', []) or []
                    nidx = {nm: i for i, nm in enumerate(names)}
                    for a in st.get('athletes', []) or []:
                        ath = a.get('athlete', {}) or {}
                        pid = str(ath.get('id', ''))
                        nm = ath.get('displayName', '')
                        vals = a.get('stats') or []

                        def gv(*keys):
                            for k in keys:
                                if k in nidx and nidx[k] < len(vals):
                                    return vals[nidx[k]]
                            return None

                        def num(x):
                            try:
                                return float(str(x)) if x is not None else np.nan
                            except Exception:
                                return np.nan

                        mins = num(gv('MIN', 'minutes'))
                        tp = gv('3PT')
                        tpm = np.nan
                        if tp is not None:
                            try:
                                tpm = float(str(tp).split('-')[0])
                            except Exception:
                                tpm = np.nan
                        dnp = bool(a.get('didNotPlay')) or (not vals) or (not np.isfinite(mins))
                        rows.append({'gid': gid, 'start_utc': start_ts, 'date_local': local_date, 'team': team,
                                     'team_name_norm': norm_name(team_name), 'pid': pid, 'player_norm': norm_name(nm),
                                     'player': nm, 'dnp': int(dnp), 'min': mins, 'pts': num(gv('PTS')),
                                     'reb': num(gv('REB')), 'ast': num(gv('AST')), 'tpm': tpm,
                                     'starter': int(bool(a.get('starter')))})
    return pd.DataFrame(rows), games


def parse_nhl_box_all():
    rows, games = [], {}
    for p in sorted(glob.glob(str(DATA / 'raw' / 'nhl_box' / '*.json'))):
        try:
            j = json.load(open(p))
        except Exception:
            continue
        gid = str(j.get('id'))
        date = str(j.get('gameDate'))
        start_ts = pd.to_datetime(j.get('startTimeUTC'), utc=True, errors='coerce')
        ht, at = j.get('homeTeam', {}), j.get('awayTeam', {})
        games[gid] = {'gid': gid, 'date': date, 'start_utc': start_ts,
                      'home': ht.get('abbrev'), 'away': at.get('abbrev'),
                      'home_name': norm_name(str(ht.get('placeName', {}).get('default', '')) + ' ' + str(ht.get('commonName', {}).get('default', ''))),
                      'away_name': norm_name(str(at.get('placeName', {}).get('default', '')) + ' ' + str(at.get('commonName', {}).get('default', '')))}
        for side, tdict in [('awayTeam', at), ('homeTeam', ht)]:
            team = tdict.get('abbrev')
            s = (j.get('playerByGameStats', {}) or {}).get(side, {}) or {}
            for pk in ['forwards', 'defense', 'goalies']:
                for pl in s.get(pk, []) or []:
                    nm = (pl.get('name', {}) or {}).get('default', '')
                    last, ini = name_parts(nm)
                    toi = pl.get('toi', '0:0') or '0:0'
                    try:
                        mm, ss = str(toi).split(':')[:2]
                        toi_min = float(mm) + float(ss) / 60.0
                    except Exception:
                        toi_min = np.nan
                    rows.append({'gid': gid, 'date': date, 'start_utc': start_ts, 'team': team,
                                 'pid': str(pl.get('playerId')), 'sweater': str(pl.get('sweaterNumber', '')),
                                 'player_abbr': nm, 'player_last': last, 'player_ini': ini,
                                 'pos': pl.get('position', ''), 'goals': pl.get('goals', 0),
                                 'assists': pl.get('assists', 0), 'points': pl.get('points', 0),
                                 'sog': pl.get('sog', 0), 'toi_min': toi_min})
    return pd.DataFrame(rows), games


def load_nfl_games_2026():
    g = pd.read_csv(DATA / 'raw' / 'nfl_games.csv', low_memory=False)
    g = g[g['season'] == 2026].copy()
    g['gid'] = g['game_id'].astype(str)
    g['espn'] = g['espn'].astype(str).str.replace('.0', '', regex=False)
    g['date'] = pd.to_datetime(g['gameday']).dt.normalize()
    gt = g['gametime'].fillna('13:00').astype(str)
    g['start_utc'] = (pd.to_datetime(g['gameday'].astype(str) + ' ' + gt, errors='coerce') + pd.Timedelta(hours=5)).dt.tz_localize('UTC')
    return g


def build_ladder_event_map(nba_games, nhl_games, nfl_games, nfl2026_teams):
    # team sets for ticker code parsing
    nba_teams = {g['home'] for g in nba_games.values() if g.get('home')} | {g['away'] for g in nba_games.values() if g.get('away')}
    nhl_teams = {g['home'] for g in nhl_games.values() if g.get('home')} | {g['away'] for g in nhl_games.values() if g.get('away')}
    teams_sets = {'nba': nba_teams | set(NBA_ALIAS2BOX), 'nhl': nhl_teams | set(NHL_ALIAS2BOX),
                  'nfl': set(nfl2026_teams)}
    # nhl date+game-string lookup (both orders), and +/-1 day fallback
    nhl_lookup = {}
    for gid, g in nhl_games.items():
        if g.get('home') and g.get('away'):
            nhl_lookup[(g['date'], g['away'] + g['home'])] = gid
            nhl_lookup[(g['date'], g['home'] + g['away'])] = gid
    nfl_espn2gid = {str(r.espn): r.gid for r in nfl_games.itertuples(index=False) if str(r.espn) not in ('', 'nan')}
    nfl_gid_row = {str(r.gid): r for r in nfl_games.itertuples(index=False)}
    ev_map = {}
    for f in sorted(glob.glob(str(E3 / 'ladder_*.parquet'))):
        df = pd.read_parquet(f, columns=['league', 'event_id', 'ticker', 'market'])
        fl = df['league'].astype(str)
        mk = df['market'].astype(str)
        allowed = np.zeros(len(df), dtype=bool)
        for lg in ['nba', 'nhl', 'nfl']:
            allowed |= (fl == lg).to_numpy() & mk.isin(ALLOWED_LADDER_MARKETS[lg]).to_numpy()
        df = df[allowed].drop_duplicates(['league', 'event_id', 'ticker'])
        for r in df.itertuples(index=False):
            lg = str(r.league)
            key = (lg, str(r.event_id))
            if key in ev_map:
                continue
            info = parse_ticker(r.ticker, teams_sets.get(lg, set()))
            if info is None:
                continue
            if lg == 'nba':
                gid = str(r.event_id)
                if gid in nba_games:
                    g = nba_games[gid]
                    ev_map[key] = {'gid': gid, 'date': g['date_local'], 'start_utc': g['start_utc'],
                                   'league': lg, 'teams': (g.get('home'), g.get('away')),
                                   'home': g.get('home'), 'away': g.get('away')}
            elif lg == 'nhl':
                gid = nhl_lookup.get((info['date'], info['game']))
                if gid is None:
                    for dd in (-1, 1):
                        d2 = (pd.Timestamp(info['date']) + pd.Timedelta(days=dd)).strftime('%Y-%m-%d')
                        gid = nhl_lookup.get((d2, info['game']))
                        if gid:
                            break
                if gid and gid in nhl_games:
                    g = nhl_games[gid]
                    ev_map[key] = {'gid': gid, 'date': info['date'], 'start_utc': g['start_utc'],
                                   'league': lg, 'teams': (g.get('home'), g.get('away')),
                                   'home': g.get('home'), 'away': g.get('away')}
            elif lg == 'nfl':
                gid = nfl_espn2gid.get(str(r.event_id))
                if gid and gid in nfl_gid_row:
                    g = nfl_gid_row[gid]
                    ev_map[key] = {'gid': gid, 'date': info['date'], 'start_utc': g.start_utc,
                                   'league': lg, 'teams': (g.away_team, g.home_team),
                                   'home': g.home_team, 'away': g.away_team}
    return ev_map, teams_sets


def team_name_resolver(nba_games, nhl_games):
    m = {}
    for g in nba_games.values():
        if g.get('home_name') and g.get('home'):
            m[norm_name(g['home_name'])] = g['home']
        if g.get('away_name') and g.get('away'):
            m[norm_name(g['away_name'])] = g['away']
    for g in nhl_games.values():
        if g.get('home_name') and g.get('home'):
            m.setdefault(norm_name(g['home_name']), g['home'])
        if g.get('away_name') and g.get('away'):
            m.setdefault(norm_name(g['away_name']), g['away'])
    m.update({k: v for k, v in NFL_TEAM_ABBR.items()})
    return m


def resolve_team(team_str, team_map, known_abbrs):
    if team_str is None or (isinstance(team_str, float) and math.isnan(team_str)):
        return None
    s = str(team_str).strip()
    su = s.upper()
    if su in TEAM_ALIAS2BOX:
        return TEAM_ALIAS2BOX[su]
    if su in known_abbrs:
        return TEAM_ALIAS2BOX.get(su, su)
    n = norm_name(s)
    for ak, av in TEAM_ALIAS2BOX.items():
        if norm_name(ak) == n:
            return av
    if n in team_map:
        return team_map[n]
    # try suffix/contains for full names
    for k, v in team_map.items():
        if k and (k in n or n in k):
            return v
    return None


def build_dec_histories(nba_box_dec, nba_games, nhl_box_dec, nhl_games, nhl_pid2name):
    # NBA: 2025-26 player_features + 2026-27 box rows (played)
    pf = pd.read_pickle(DATA / 'nba_factors' / 'player_features.pkl')
    pf = pf[pf.season == 2025].copy()
    full, parts = load_nba_athlete_names()
    # pid -> name norm from athletes
    pid2raw = {}
    for p in glob.glob(str(DATA / 'nba_factors' / 'athletes' / '*.json')):
        try:
            j = json.load(open(p))
            pid2raw[str(j.get('id', ''))] = j.get('displayName', '')
        except Exception:
            pass
    # also names from 2026-27 box
    box_name = nba_box_dec[['pid', 'player']].drop_duplicates('pid')
    for pid, nm in zip(box_name.pid, box_name.player):
        pid2raw.setdefault(str(pid), nm)
    h1 = pd.DataFrame({
        'season': '2026-27', 'gid': pf['gid'].astype(str), 'date': pd.to_datetime(pf['date']).dt.normalize(),
        'team': pf['team'].astype(str), 'pid': pf['pid'].astype(str),
        'player_norm': pf['pid'].astype(str).map(lambda x: norm_name(pid2raw.get(x, ''))),
        'pos': pf['pos'].astype(str) if 'pos' in pf else '',
        'usage': pd.to_numeric(pf['min'], errors='coerce'), 'role': pd.to_numeric(pf['starter'], errors='coerce'),
        'pts': pd.to_numeric(pf['pts'], errors='coerce'), 'reb': pd.to_numeric(pf['reb'], errors='coerce'),
        'ast': pd.to_numeric(pf['ast'], errors='coerce'), 'tpm': pd.to_numeric(pf['tpm'], errors='coerce'),
    })
    bx = nba_box_dec.copy()
    bx = bx[(bx['dnp'] == 0) & (bx['min'] > 0)].copy()
    h2 = pd.DataFrame({
        'season': '2026-27', 'gid': bx['gid'], 'date': pd.to_datetime(bx['date_local']).dt.normalize(),
        'team': bx['team'], 'pid': bx['pid'].astype(str), 'player_norm': bx['player_norm'],
        'pos': '', 'usage': bx['min'], 'role': bx['starter'],
        'pts': bx['pts'], 'reb': bx['reb'], 'ast': bx['ast'], 'tpm': bx['tpm'],
    })
    nba_hist = pd.concat([h1, h2], ignore_index=True).dropna(subset=['usage'])
    nba_hist = nba_hist[nba_hist['usage'] > 0].drop_duplicates(['gid', 'pid'], keep='last')

    # NHL: 2025-26 + 2026-27 full skater panel from fs_nhl_dataset
    nh = pd.read_parquet(FR / 'fs_nhl_dataset.parquet',
                         columns=['gid', 'pid', 'team', 'date', 'season', 'cur_toi', 'pp_share', 'pp_toi', 'y_points', 'y_sog', 'pos']) if False else None
    nh = pd.read_parquet(FR / 'fs_nhl_dataset.parquet')
    nh = nh[nh['season'].isin(['2025-26', '2026-27'])].copy()
    pp = pd.to_numeric(nh.get('pp_share'), errors='coerce')
    if pp.dropna().empty:
        pp = pd.to_numeric(nh.get('pp_toi'), errors='coerce')
    # attach full names from 2026-27 contracts and abbreviated names via last_init map
    hc = pd.read_parquet(FR / 'fs_nhl_contracts_features.parquet', columns=['player', 'pid']).drop_duplicates()
    nhl_full = {}
    for nm, pid in zip(hc['player'], hc['pid']):
        if isinstance(nm, str) and nm.strip():
            nhl_full.setdefault(str(pid), norm_name(nm))
    for pid, nm in nhl_pid2name.items():
        nhl_full.setdefault(str(pid), nm)
    nhl_hist = pd.DataFrame({
        'season': '2026-27', 'gid': nh['gid'].astype(str), 'date': pd.to_datetime(nh['date']).dt.normalize(),
        'team': nh['team'].astype(str), 'pid': nh['pid'].astype(str),
        'player_norm': nh['pid'].astype(str).map(lambda x: nhl_full.get(x, '')),
        'pos': nh['pos'].astype(str) if 'pos' in nh else '',
        'usage': pd.to_numeric(nh['cur_toi'], errors='coerce'),
        'role': pd.to_numeric(pp, errors='coerce').fillna(0.0),
        'points': pd.to_numeric(nh['y_points'], errors='coerce'),
        'sog': pd.to_numeric(nh['y_sog'], errors='coerce'),
    }).dropna(subset=['usage'])
    nhl_hist = nhl_hist[nhl_hist['usage'] > 0].drop_duplicates(['gid', 'pid'], keep='first')

    # NFL: 2025 + 2026
    nf = pd.read_parquet(FR / 'fs_nfl_dataset.parquet')
    nf = nf[nf['season'].isin([2025, 2026])].copy()
    snap = pd.to_numeric(nf['snap_pct'], errors='coerce')
    if snap.dropna().max() is not None and snap.dropna().max() > 1.5:
        snap = snap / 100.0
    usage = pd.to_numeric(nf['targets'], errors='coerce').fillna(0) + pd.to_numeric(nf['carries'], errors='coerce').fillna(0)
    nfl_hist = pd.DataFrame({
        'season': '2026-27', 'gid': nf['gid'].astype(str), 'date': pd.to_datetime(nf['date']).dt.normalize(),
        'team': nf['team'].astype(str), 'pid': nf['pid'].astype(str),
        'player_norm': nf['player_name'].map(norm_name), 'pos': nf['position'].astype(str),
        'usage': usage.astype(float), 'role': snap.fillna(0.0).astype(float),
        'rec_yds': pd.to_numeric(nf['receiving_yards'], errors='coerce'),
        'receptions': pd.to_numeric(nf['receptions'], errors='coerce'),
        'rush_yds': pd.to_numeric(nf['rushing_yards'], errors='coerce'),
    })
    nfl_hist = nfl_hist.drop_duplicates(['gid', 'pid'], keep='first')
    return {'nba': nba_hist, 'nhl': nhl_hist, 'nfl': nfl_hist}


def build_dec_beneficiaries(hist_by_sport, target_gids_by_sport):
    """Return (beneficiaries, candidates) per sport for target gids in 2026-27."""
    ben_all, cand_all = {}, {}
    for sp in ['nba', 'nhl', 'nfl']:
        gids = target_gids_by_sport.get(sp, set())
        if not gids:
            ben_all[sp] = pd.DataFrame()
            cand_all[sp] = pd.DataFrame()
            continue
        b, c = build_roster_table(hist_by_sport[sp], sp, target_gids=gids, return_all=True)
        ben_all[sp] = b
        cand_all[sp] = c
    return ben_all, cand_all


def make_dec_benef_from_verified(cand: pd.DataFrame, sport: str, gid: str, team: str, out_pids: set):
    """Given candidate snapshot for (gid,team) and verified OUT pids, build
    beneficiary feature table with vacancy share. Returns (benef_df, info)."""
    if len(cand) == 0:
        return pd.DataFrame(), {'ok': False, 'reason': 'no_candidates'}
    c = cand[(cand['gid'] == gid) & (cand['team'] == team)].copy()
    if len(c) == 0:
        return pd.DataFrame(), {'ok': False, 'reason': 'no_team_candidates'}
    out_rows = c[c['pid'].isin(out_pids)]
    if len(out_rows) == 0:
        return pd.DataFrame(), {'ok': False, 'reason': 'out_not_in_candidates'}
    high = out_rows[(out_rows['rank_all'] <= 2) & (out_rows['prior_usage'] >= MIN_HIGH[sport])]
    if len(high) == 0:
        return pd.DataFrame(), {'ok': False, 'reason': 'out_not_high_usage',
                                'out_rank': out_rows['rank_all'].min(), 'out_usage': float(out_rows['prior_usage'].max())}
    team_total = float(np.nansum(c['prior_usage']))
    out_usage = float(np.nansum(high['prior_usage']))
    vac = out_usage / team_total if team_total > 0 else 0.0
    ben = c[(c['present'] == True) & (~c['pid'].isin(high['pid'])) & (c['prior_usage'] >= MIN_BEN[sport])].copy()
    ben = ben.sort_values('prior_usage', ascending=False).head(6).reset_index(drop=True)
    if len(ben) == 0:
        return pd.DataFrame(), {'ok': False, 'reason': 'no_beneficiaries'}
    ben['shock'] = 1
    ben['out_usage'] = out_usage
    ben['vacancy_share'] = vac
    ben['team_total_usage'] = team_total
    ben['ben_rank'] = np.arange(1, len(ben) + 1)
    ben['ben_prior_share'] = ben['prior_usage'] / team_total if team_total > 0 else 0.0
    return ben, {'ok': True, 'out_pids': list(high['pid']), 'out_usage': out_usage,
                 'vacancy_share': vac, 'n_candidates': int(len(c))}


def build_e3_panel(hist_by_sport, final_om, final_usage, nba_box_dec, nba_games, nhl_box_dec, nhl_games,
                   nfl_games, ev_map, team_map, nba_names, nhl_names, nhl_pid2name, nfl_names,
                   teams_sets):
    """E3 Kalshi ladder real-ask pre/post-reprice timing panel."""
    audit = {'ladder_rows_read': 0, 'news_out_status_rows': 0, 'trigger_groups': 0,
             'trigger_groups_verified_high_usage': 0, 'legs_matched_beneficiary': 0,
             'legs_excluded_dnp_or_missing': 0, 'quotes_rows': 0,
             'legs_with_pre_quote': 0, 'legs_with_post_quote': 0, 'legs_with_close_quote': 0,
             'pre_rows_band_spread05': 0, 'post_rows_band_spread05': 0, 'close_rows_band_spread05': 0,
             'pre_rows_band_spread06': 0, 'post_rows_band_spread06': 0, 'close_rows_band_spread06': 0,
             'paired_pre_post_spread05': 0}
    known_abbrs = set()
    for sp in teams_sets:
        known_abbrs |= set(teams_sets[sp])
    news = pd.read_parquet(E3 / 'news_event.parquet')
    news['status_l'] = news['new_status'].astype(str).str.lower()
    out_status = {'out', 'injured reserve', 'ir', 'scratched'}
    ne_out = news[news['status_l'].isin(out_status) & news['kind'].astype(str).str.contains('injury|scratch', case=False, na=False)].copy()
    ne_out['t_out'] = pd.to_datetime(ne_out['first_seen_at'], utc=True)
    ne_out['player_norm'] = ne_out['player'].map(norm_name)
    audit['news_out_status_rows'] = int(len(ne_out))

    # raw trigger records: (sport, event_id, gid, team, player_norm, t_out)
    raw_trig = []
    for r in ne_out.itertuples(index=False):
        sp = str(r.sport).lower()
        if sp not in ('nba', 'nhl', 'nfl') or pd.isna(r.t_out) or not r.player_norm:
            continue
        if sp in ('nba', 'nhl'):
            ev = str(r.event_id)
            key = (sp, ev)
            if key not in ev_map:
                continue
            info = ev_map[key]
            if pd.isna(info['start_utc']) or r.t_out >= info['start_utc']:
                continue
            team = resolve_team(r.team, team_map, known_abbrs)
            raw_trig.append({'sport': sp, 'event_id': ev, 'gid': info['gid'], 'team': team,
                             'player_norm': r.player_norm, 't_out': r.t_out, 'date': info['date']})
        else:
            team = resolve_team(r.team, team_map, known_abbrs)
            if team is None:
                continue
            cand_g = nfl_games[(nfl_games['away_team'] == team) | (nfl_games['home_team'] == team)].copy()
            tdate = (r.t_out - pd.Timedelta(hours=7)).tz_localize(None).normalize()
            cand_g = cand_g[(cand_g['start_utc'] > r.t_out) & (cand_g['date'] >= tdate) &
                            (cand_g['date'] <= tdate + pd.Timedelta(days=8))].sort_values('start_utc')
            if len(cand_g) == 0:
                continue
            g = cand_g.iloc[0]
            ev = str(g['espn'])
            key = ('nfl', ev)
            if key not in ev_map:
                continue
            info = ev_map[key]
            raw_trig.append({'sport': 'nfl', 'event_id': ev, 'gid': info['gid'], 'team': team,
                             'player_norm': r.player_norm, 't_out': r.t_out, 'date': info['date']})
    if not raw_trig:
        return {'pre': pd.DataFrame(), 'post': pd.DataFrame(), 'close': pd.DataFrame(), 'paired': pd.DataFrame()}, audit
    raw_trig = pd.DataFrame(raw_trig).drop_duplicates(['sport', 'event_id', 'gid', 'player_norm'], keep='first')

    # roster lookup helpers for resolving out players to pid/team
    nba_box_idx = {}
    for r in nba_box_dec.itertuples(index=False):
        nba_box_idx.setdefault((str(r.gid), str(r.player_norm)), r)
    # nba name maps (full/parts) from athletes/base
    nba_full, nba_parts = nba_names
    nhl_full, nhl_parts = nhl_names
    nfl_full, nfl_parts = nfl_names
    # history latest-team lookup
    hist_latest_team = {}
    for sp in ['nba', 'nhl', 'nfl']:
        h = hist_by_sport[sp]
        if len(h) == 0:
            continue
        d = h.sort_values('date').groupby('pid')['team'].last()
        hist_latest_team[sp] = d.to_dict()

    # resolve out pid/team for each trigger row
    resolved = []
    for r in raw_trig.itertuples(index=False):
        sp, ev, gid, team, pn, t_out, date = r.sport, r.event_id, r.gid, r.team, r.player_norm, r.t_out, r.date
        pid = None
        if sp == 'nba':
            br = nba_box_idx.get((str(gid), pn))
            if br is not None:
                pid = str(br.pid)
                team = str(br.team)
            else:
                pid = match_name_key(pn, nba_full, nba_parts)
        elif sp == 'nhl':
            pid = match_name_key(pn, nhl_full, nhl_parts)
        else:
            pid = match_name_key(pn, nfl_full, nfl_parts)
        if team is None and pid is not None:
            team = hist_latest_team.get(sp, {}).get(str(pid))
        if pid is None or team is None:
            continue
        resolved.append({'sport': sp, 'event_id': ev, 'gid': str(gid), 'team': str(team),
                         'pid': str(pid), 'player_norm': pn, 't_out': t_out, 'date': date})
    if not resolved:
        return {'pre': pd.DataFrame(), 'post': pd.DataFrame(), 'close': pd.DataFrame(), 'paired': pd.DataFrame()}, audit
    res_df = pd.DataFrame(resolved)
    # group by team-game: out pids and earliest t_out
    grp_rows = []
    for (sp, gid, team), g in res_df.groupby(['sport', 'gid', 'team'], sort=False):
        evs = g['event_id'].unique().tolist()
        grp_rows.append({'sport': sp, 'gid': str(gid), 'team': str(team), 'event_ids': evs,
                         'out_pids': set(g['pid'].unique().tolist()),
                         't_out': g['t_out'].min(), 'date': g['date'].iloc[0]})
    audit['trigger_groups'] = len(grp_rows)

    target_gids = {'nba': set(), 'nhl': set(), 'nfl': set()}
    for tr in grp_rows:
        target_gids[tr['sport']].add(tr['gid'])
    ben_all, cand_all = build_dec_beneficiaries(hist_by_sport, target_gids)

    benef_key = {}
    trig_key = {}
    event_team_ok = {}  # (sport,event_id) -> set(teams verified)
    for tr in grp_rows:
        sp, gid, team = tr['sport'], tr['gid'], tr['team']
        cand = cand_all.get(sp, pd.DataFrame())
        ben, info = make_dec_benef_from_verified(cand, sp, gid, team, tr['out_pids'])
        if not info['ok']:
            continue
        audit['trigger_groups_verified_high_usage'] += 1
        benef_key[(sp, gid, team)] = ben
        trig_key[(sp, gid, team)] = tr
        for ev in tr['event_ids']:
            event_team_ok.setdefault((sp, str(ev)), set()).add(team)
    if not benef_key:
        return {'pre': pd.DataFrame(), 'post': pd.DataFrame(), 'close': pd.DataFrame(), 'paired': pd.DataFrame()}, audit

    # pass 2: load ladder quotes for verified triggered event ids
    ev_by_sport = {'nba': set(), 'nhl': set(), 'nfl': set()}
    for (sp, ev) in event_team_ok.keys():
        ev_by_sport[sp].add(str(ev))
    qframes = []
    cols = ['league', 'event_id', 'ticker', 'market', 'line', 'threshold', 'yes_bid', 'yes_ask',
            'no_bid', 'no_ask', 'fetched_at']
    for f in sorted(glob.glob(str(E3 / 'ladder_*.parquet'))):
        df = pd.read_parquet(f, columns=cols)
        fl = df['league'].astype(str)
        mk = df['market'].astype(str)
        keep = np.zeros(len(df), dtype=bool)
        for lg in ['nba', 'nhl', 'nfl']:
            if ev_by_sport[lg]:
                keep |= (fl == lg).to_numpy() & df['event_id'].astype(str).isin(ev_by_sport[lg]).to_numpy() & mk.isin(ALLOWED_LADDER_MARKETS[lg]).to_numpy()
        if keep.any():
            qframes.append(df[keep].copy())
    if not qframes:
        return {'pre': pd.DataFrame(), 'post': pd.DataFrame(), 'close': pd.DataFrame(), 'paired': pd.DataFrame()}, audit
    q = pd.concat(qframes, ignore_index=True)
    audit['ladder_rows_read'] = int(len(q))
    q['fetched_at'] = pd.to_datetime(q['fetched_at'], utc=True)
    q['league'] = q['league'].astype(str)
    q['event_id'] = q['event_id'].astype(str)
    # map ticker to info & game gid
    uniq = q[['league', 'event_id', 'ticker', 'market', 'line', 'threshold']].drop_duplicates(['league', 'event_id', 'ticker']).copy()
    tinfo = {}
    for r in uniq.itertuples(index=False):
        key = (str(r.league), str(r.event_id), str(r.ticker))
        info = parse_ticker(r.ticker, teams_sets.get(str(r.league), set()))
        tinfo[key] = info
    uniq['date'] = [tinfo[(r.league, r.event_id, r.ticker)]['date'] if tinfo[(r.league, r.event_id, r.ticker)] else None for r in uniq.itertuples(index=False)]
    uniq['game'] = [tinfo[(r.league, r.event_id, r.ticker)]['game'] if tinfo[(r.league, r.event_id, r.ticker)] else None for r in uniq.itertuples(index=False)]
    uniq['t_team'] = [tinfo[(r.league, r.event_id, r.ticker)]['team'] if tinfo[(r.league, r.event_id, r.ticker)] else None for r in uniq.itertuples(index=False)]
    uniq['t_ini'] = [tinfo[(r.league, r.event_id, r.ticker)]['ini'] if tinfo[(r.league, r.event_id, r.ticker)] else None for r in uniq.itertuples(index=False)]
    uniq['t_last'] = [tinfo[(r.league, r.event_id, r.ticker)]['last'] if tinfo[(r.league, r.event_id, r.ticker)] else None for r in uniq.itertuples(index=False)]
    uniq['t_sweater'] = [tinfo[(r.league, r.event_id, r.ticker)]['sweater'] if tinfo[(r.league, r.event_id, r.ticker)] else None for r in uniq.itertuples(index=False)]
    q = q.merge(uniq, on=['league', 'event_id', 'ticker'], how='left')

    # outcome / player resolution lookups
    # NBA box index by gid+player_norm -> row (already nba_box_idx); include all rows
    # NHL box lookup by gid+team+sweater+last+ini
    nhl_idx = {}
    nhl_idx_ni = {}
    for r in nhl_box_dec.itertuples(index=False):
        nhl_idx[(str(r.gid), str(r.team), str(r.sweater), str(r.player_last), str(r.player_ini))] = r
        nhl_idx_ni.setdefault((str(r.gid), str(r.team), str(r.player_last), str(r.player_ini)), r)
    # NFL dataset 2026 rows by gid
    nf = pd.read_parquet(FR / 'fs_nfl_dataset.parquet')
    nf = nf[nf['season'] == 2026].copy()
    nf['gid'] = nf['gid'].astype(str)
    nf['pn'] = nf['player_name'].map(norm_name)
    nf_idx = {}
    for r in nf.itertuples(index=False):
        last, ini = name_parts(r.pn)
        nf_idx[(str(r.gid), str(r.team), last, ini)] = r

    leg_records = []
    for r in uniq.itertuples(index=False):
        lg = str(r.league)
        ev = str(r.event_id)
        tkey = (lg, ev)
        if tkey not in event_team_ok:
            continue
        ok_teams = event_team_ok[tkey]
        info = ev_map.get((lg, ev))
        if info is None:
            continue
        gid = str(info['gid'])
        t_date = r.date
        # resolve player & outcome
        if lg == 'nba':
            # match ticker code (team + first initial + last name) to box roster
            cand_rows = nba_box_dec[nba_box_dec['gid'] == gid]
            hit = None
            for b in cand_rows.itertuples(index=False):
                last_b, ini_b = name_parts(b.player_norm)
                if last_b == r.t_last and ini_b == r.t_ini and str(b.team) == str(r.t_team):
                    hit = b
                    break
            if hit is None:
                # fallback: team + last name only
                for b in cand_rows.itertuples(index=False):
                    last_b, _ = name_parts(b.player_norm)
                    if last_b == r.t_last and str(b.team) == str(r.t_team):
                        hit = b
                        break
            if hit is None:
                audit['legs_excluded_dnp_or_missing'] += 1
                if hit is not None:
                    pass
                continue
            team = str(hit.team)
            pid = str(hit.pid)
            if int(hit.dnp) == 1 or not np.isfinite(hit.min) or hit.min <= 0:
                audit['legs_excluded_dnp_or_missing'] += 1
                continue
            if team not in ok_teams:
                continue
            stat = LADDER_STAT_MAP.get(str(r.market))
            if stat is None:
                continue
            actual = getattr(hit, stat)
            if not np.isfinite(actual):
                audit['legs_excluded_dnp_or_missing'] += 1
                continue
            player_norm = hit.player_norm
        elif lg == 'nhl':
            br = nhl_idx.get((gid, str(r.t_team), str(r.t_sweater), str(r.t_last), str(r.t_ini))) or nhl_idx_ni.get((gid, str(r.t_team), str(r.t_last), str(r.t_ini)))
            if br is None:
                audit['legs_excluded_dnp_or_missing'] += 1
                continue
            team = str(br.team)
            pid = str(br.pid)
            if team not in ok_teams:
                continue
            stat = 'points'
            actual = float(br.points)
            player_norm = ''
        else:  # nfl
            hit = nf_idx.get((gid, str(r.t_team), r.t_last, r.t_ini))
            if hit is None:
                audit['legs_excluded_dnp_or_missing'] += 1
                continue
            team = str(hit.team)
            pid = str(hit.pid)
            if team not in ok_teams:
                continue
            mmap = {'PROP:player_reception_yds': 'receiving_yards', 'PROP:player_receptions': 'receptions',
                    'PROP:player_rush_yds': 'rushing_yards'}
            col = mmap.get(str(r.market))
            if col is None:
                continue
            actual = float(getattr(hit, col)) if pd.notna(getattr(hit, col)) else np.nan
            if not np.isfinite(actual):
                audit['legs_excluded_dnp_or_missing'] += 1
                continue
            stat = LADDER_STAT_MAP.get(str(r.market))
            player_norm = str(hit.pn)
        # beneficiary lookup
        ben = benef_key.get((lg, gid, team))
        if ben is None or len(ben) == 0:
            continue
        bmatch = ben[ben['pid'].astype(str) == str(pid)]
        if len(bmatch) == 0:
            continue
        b = bmatch.iloc[0]
        if 'prior_mean_' + stat not in b.index:
            continue
        prior_mean = b.get('prior_mean_' + stat, np.nan)
        prior_sd = b.get('prior_sd_' + stat, np.nan)
        if not np.isfinite(prior_mean):
            continue
        threshold = r.threshold if pd.notna(r.threshold) else (r.line + 0.5 if pd.notna(r.line) else np.nan)
        if not np.isfinite(threshold):
            continue
        y = int(actual >= float(threshold))
        line_model = float(r.line) if pd.notna(r.line) else float(threshold) - 0.5
        trg = trig_key[(lg, gid, team)]
        start_utc = info['start_utc']
        if pd.isna(start_utc):
            continue
        leg_records.append({
            'sport': lg, 'event_id': ev, 'ticker': str(r.ticker), 'gid': gid, 'team': team, 'pid': pid,
            'player_norm': player_norm, 'stat': stat, 'line': line_model, 'threshold': float(threshold),
            'actual': float(actual), 'y': y,
            'prior_stat_mean': float(prior_mean), 'prior_stat_sd': float(prior_sd),
            'prior_usage': float(b['prior_usage']), 'prior_role': float(b['prior_role']) if pd.notna(b['prior_role']) else 0.0,
            'vacancy_share': float(b['vacancy_share']), 'ben_prior_share': float(b['ben_prior_share']),
            'ben_rank': float(b['ben_rank']), 'shock': 1, 'out_usage': float(b['out_usage']),
            'team_total_usage': float(b['team_total_usage']), 't_out': trg['t_out'], 'start_utc': start_utc,
            'game_date': info['date'],
        })
    legs = pd.DataFrame(leg_records)
    if len(legs) == 0:
        return {'pre': pd.DataFrame(), 'post': pd.DataFrame(), 'close': pd.DataFrame(), 'paired': pd.DataFrame()}, audit
    legs = legs.drop_duplicates(['sport', 'event_id', 'ticker'], keep='first')
    audit['legs_matched_beneficiary'] = int(len(legs))
    legs['z_line'] = (legs['line'] + 0.5 - legs['prior_stat_mean']) / legs['prior_stat_sd'].replace(0, np.nan).clip(lower=0.25)
    legs['z_line'] = legs['z_line'].fillna((legs['line'] + 0.5 - legs['prior_stat_mean']))

    # join quotes to legs on (league/sport,event_id,ticker)
    qq = q[['league', 'event_id', 'ticker', 'fetched_at', 'yes_bid', 'yes_ask']].copy()
    qq = qq.merge(legs[['sport', 'event_id', 'ticker', 't_out', 'start_utc']].rename(columns={'sport': 'league'}),
                  on=['league', 'event_id', 'ticker'], how='inner')
    qq = qq[qq['fetched_at'] < qq['start_utc']].copy()
    qq = qq.sort_values(['league', 'event_id', 'ticker', 'fetched_at'])
    audit['quotes_rows'] = int(len(qq))
    timing_rows = {'pre': [], 'post': [], 'close': []}
    leg_map = legs.set_index(['sport', 'event_id', 'ticker'])
    n_pre = n_post = n_close = 0
    for (ticker_league, ev, ticker), g in qq.groupby(['league', 'event_id', 'ticker'], sort=False):
        t_out = g['t_out'].iloc[0]
        start = g['start_utc'].iloc[0]
        qp = g[(g['fetched_at'] < t_out) & (g['fetched_at'] >= t_out - pd.Timedelta(hours=6))]
        qa = g[(g['fetched_at'] >= t_out) & (g['fetched_at'] < start)]
        pre_r = qp.iloc[-1] if len(qp) else None
        post_r = qa.iloc[0] if len(qa) else None
        close_r = g.iloc[-1] if len(g) else None
        if pre_r is not None:
            n_pre += 1
            timing_rows['pre'].append((ticker_league, ev, ticker, pre_r['fetched_at'], pre_r['yes_bid'], pre_r['yes_ask'], 'pre'))
        if post_r is not None:
            n_post += 1
            timing_rows['post'].append((ticker_league, ev, ticker, post_r['fetched_at'], post_r['yes_bid'], post_r['yes_ask'], 'post'))
        if close_r is not None:
            n_close += 1
            timing_rows['close'].append((ticker_league, ev, ticker, close_r['fetched_at'], close_r['yes_bid'], close_r['yes_ask'], 'close'))
    audit['legs_with_pre_quote'] = n_pre
    audit['legs_with_post_quote'] = n_post
    audit['legs_with_close_quote'] = n_close

    def build_timing_df(rows_list, timing_name):
        if not rows_list:
            return pd.DataFrame()
        tdf = pd.DataFrame(rows_list, columns=['sport_league', 'event_id', 'ticker', 'quote_ts', 'yes_bid', 'yes_ask', 'timing'])
        tdf['sport'] = tdf['sport_league']
        tdf = tdf.merge(legs, on=['sport', 'event_id', 'ticker'], how='inner')
        tdf['ask'] = pd.to_numeric(tdf['yes_ask'], errors='coerce')
        tdf['bid'] = pd.to_numeric(tdf['yes_bid'], errors='coerce')
        tdf['spread'] = tdf['ask'] - tdf['bid']
        # band + spread filters: retain flags for sensitivity
        tdf['in_band'] = tdf['ask'].between(BAND[0] - 1e-9, BAND[1] + 1e-9)
        tdf['spread05'] = tdf['spread'].notna() & (tdf['spread'] <= SPREAD_MAX + 1e-9) & (tdf['spread'] >= -1e-9)
        tdf['spread06'] = tdf['spread'].notna() & (tdf['spread'] <= SPREAD_SENS + 1e-9) & (tdf['spread'] >= -1e-9)
        tdf['timing'] = timing_name
        return tdf

    panels = {}
    for tname in ['pre', 'post', 'close']:
        tdf = build_timing_df(timing_rows[tname], tname)
        if len(tdf):
            audit[f'{tname}_rows_band_spread05'] = int((tdf['in_band'] & tdf['spread05']).sum())
            audit[f'{tname}_rows_band_spread06'] = int((tdf['in_band'] & tdf['spread06']).sum())
            dd = tdf[tdf['in_band'] & tdf['spread05']].copy()
            if len(dd):
                # final usage model jump and outcome model p on this timing's ask
                scaler, reg, ucols, _ = final_usage
                dd['proj_jump'] = predict_usage_model(dd, scaler, reg, ucols)
                dd['proj_jump_share'] = np.where(
                    dd['sport'] == 'nfl',
                    dd['proj_jump'] / pd.to_numeric(dd['team_total_usage'], errors='coerce').replace(0, np.nan).clip(lower=1.0),
                    dd['proj_jump'])
                p, lo, hi = final_om.predict(dd)
                dd['model_p'] = p
                dd['model_lo'] = lo
                dd['model_hi'] = hi
                dd['ask'] = dd['ask'].astype(float)
                dd['y'] = dd['y'].astype(float)
                dd['date'] = pd.to_datetime(dd['game_date']).dt.strftime('%Y-%m-%d')
                dd['quote_date'] = pd.to_datetime(dd['quote_ts'], utc=True).dt.strftime('%Y-%m-%d')
            panels[tname] = dd
        else:
            panels[tname] = pd.DataFrame()
    # paired pre+post tickers
    paired = pd.DataFrame()
    pre_df = panels.get('pre', pd.DataFrame())
    post_df = panels.get('post', pd.DataFrame())
    if len(pre_df) and len(post_df):
        keys = ['sport', 'event_id', 'ticker']
        paired = pre_df[keys + ['ask', 'y', 'model_p', 'spread', 'date', 'gid', 'stat', 'line', 'threshold']].merge(
            post_df[keys + ['ask', 'y', 'model_p', 'spread', 'date', 'gid', 'stat', 'line', 'threshold']],
            on=keys, how='inner', suffixes=('_pre', '_post'))
        if len(paired):
            paired['date'] = paired['date_pre']
            paired['gid'] = paired['gid_pre']
            paired['y'] = paired['y_pre']
            paired['ask_delta'] = paired['ask_post'] - paired['ask_pre']
            audit['paired_pre_post_spread05'] = int(len(paired))
    panels['paired'] = paired
    return panels, audit


def build_forward_panel(hist_by_sport, final_om, final_usage, nba_box_dec, nba_games, nhl_box_dec, nhl_games,
                        ev_map, team_map, nba_names, nhl_names, nfl_names, teams_sets):
    """Dec-2026 real-ask forward panel from fs_parlay_forward_legs + verified injury events."""
    audit = {'raw_legs': 0, 'after_band_yes': 0, 'after_dnp_exclusion': 0,
             'verified_out_events': 0, 'trigger_groups': 0, 'trigger_groups_verified_high_usage': 0,
             'legs_matched_beneficiary': 0, 'legs_excluded_dnp_or_missing': 0}
    fw = pd.read_parquet(FR / 'fs_parlay_forward_legs.parquet')
    audit['raw_legs'] = int(len(fw))
    fw['sport_l'] = fw['sport'].astype(str).str.lower()
    fw['date'] = pd.to_datetime(fw['date']).dt.normalize()
    fw = fw[(fw['sport_l'].isin(['nba', 'nhl'])) & (fw['date'] >= '2026-12-01') & (fw['date'] <= '2026-12-23')]
    fw = fw[~fw['date'].dt.strftime('%m-%d').isin(BAD_MMDD)]
    fw['side'] = fw['side'].astype(str).str.upper()
    fw['market_l'] = fw['market'].astype(str).str.lower()
    fw = fw[(fw['side'] == 'YES') & fw['hit'].notna()]
    fw['ask'] = pd.to_numeric(fw['ask'], errors='coerce')
    fw = fw[(fw['ask'] >= BAND[0] - 1e-9) & (fw['ask'] <= BAND[1] + 1e-9)]
    fw = fw[((fw['sport_l'] == 'nba') & fw['market_l'].isin(['points', 'rebounds', 'assists', 'threes'])) |
            ((fw['sport_l'] == 'nhl') & (fw['market_l'] == 'points'))].copy()
    audit['after_band_yes'] = int(len(fw))
    if len(fw) == 0:
        return pd.DataFrame(), audit

    # game lookups by (sport, date, team) and concat
    nba_teams = teams_sets['nba']
    nhl_teams = teams_sets['nhl']
    nba_game_by_teams = {}
    nba_game_by_teamdate = {}
    for gid, g in nba_games.items():
        if g.get('home') and g.get('away'):
            nba_game_by_teams[(g['date_local'], frozenset([g['home'], g['away']]))] = gid
            for tm in (g['home'], g['away']):
                nba_game_by_teamdate.setdefault(tm, []).append((g['date_local'], gid, g['start_utc']))
    def code_variants(code):
        return [code] + [a for a, b in TEAM_ALIAS2BOX.items() if b == code]
    nhl_game_by_concat = {}
    nhl_game_by_teamdate = {}
    for gid, g in nhl_games.items():
        if g.get('home') and g.get('away'):
            for h in code_variants(g['home']):
                for a in code_variants(g['away']):
                    nhl_game_by_concat[(g['date'], a + h)] = gid
                    nhl_game_by_concat[(g['date'], h + a)] = gid
            for tm in (g['home'], g['away']):
                nhl_game_by_teamdate.setdefault(tm, []).append((g['date'], gid, g['start_utc']))

    def split_two_teams(rest, teams_set):
        for a in teams_set:
            for b in teams_set:
                if a + b == rest:
                    return (a, b)
        return None

    def find_team_game(team, date_str, start_after, sport_l):
        idx = nba_game_by_teamdate if sport_l == 'nba' else nhl_game_by_teamdate
        cands = idx.get(team, [])
        best = None
        best_key = None
        ed = pd.Timestamp(date_str)
        for d, gid, st in cands:
            dd = pd.Timestamp(d)
            delta = abs((dd - ed).days)
            if delta > 2:
                continue
            if pd.notna(st) and pd.notna(start_after) and st <= start_after:
                continue
            key = (delta, 0 if dd >= ed else 1)
            if best_key is None or key < best_key:
                best_key = key
                best = gid
        return best

    # box lookups
    nhl_idx = {}
    nhl_idx_ni = {}
    for r in nhl_box_dec.itertuples(index=False):
        nhl_idx[(str(r.gid), str(r.team), str(r.sweater), str(r.player_last), str(r.player_ini))] = r
        nhl_idx_ni.setdefault((str(r.gid), str(r.team), str(r.player_last), str(r.player_ini)), r)
    nba_by_gid = {gid: df for gid, df in nba_box_dec.groupby('gid')}

    legs = []
    for r in fw.itertuples(index=False):
        lg = r.sport_l
        gid_str = str(r.gid)
        rest = gid_str[7:]
        gdate = gid_str[:7]
        date = f"20{gdate[:2]}-{MONTH_NUM.get(gdate[2:5], 0):02d}-{gdate[5:7]}"
        if lg == 'nba':
            teams = split_two_teams(rest, nba_teams)
            if teams is None:
                continue
            teams = tuple(TEAM_ALIAS2BOX.get(t, t) for t in teams)
            gid = nba_game_by_teams.get((date, frozenset(teams)))
            if gid is None:
                for dd in (-1, 1):
                    d2 = (pd.Timestamp(date) + pd.Timedelta(days=dd)).strftime('%Y-%m-%d')
                    gid = nba_game_by_teams.get((d2, frozenset(teams)))
                    if gid:
                        break
            if gid is None:
                continue
            bdf = nba_by_gid.get(gid)
            if bdf is None:
                continue
            pn = norm_name(r.entity)
            hit = bdf[bdf['player_norm'] == pn]
            if len(hit) == 0:
                lname, ini = name_parts(pn)
                mask = bdf['player_norm'].map(lambda x: name_parts(x) == (lname, ini))
                hit = bdf[mask]
            if len(hit) == 0:
                audit['legs_excluded_dnp_or_missing'] += 1
                continue
            h = hit.iloc[0]
            if int(h['dnp']) == 1 or not np.isfinite(h['min']) or h['min'] <= 0:
                audit['legs_excluded_dnp_or_missing'] += 1
                continue
            stat, _ = FORWARD_STAT_MAP[r.market_l]
            actual = h[stat]
            if not np.isfinite(actual):
                audit['legs_excluded_dnp_or_missing'] += 1
                continue
            team = str(h['team']); pid = str(h['pid']); player_norm = h['player_norm']
        else:
            gid = nhl_game_by_concat.get((date, rest))
            if gid is None:
                for dd in (-1, 1):
                    d2 = (pd.Timestamp(date) + pd.Timedelta(days=dd)).strftime('%Y-%m-%d')
                    gid = nhl_game_by_concat.get((d2, rest))
                    if gid:
                        break
            if gid is None:
                continue
            info_code = parse_ticker('X-' + gid_str + '-' + str(r.player_key).upper() + '-1', nhl_teams)
            if info_code is None:
                continue
            br = nhl_idx.get((gid, info_code['team'], info_code['sweater'], info_code['last'], info_code['ini'])) or \
                nhl_idx_ni.get((gid, info_code['team'], info_code['last'], info_code['ini']))
            if br is None:
                audit['legs_excluded_dnp_or_missing'] += 1
                continue
            stat = 'points'; actual = float(br.points); team = str(br.team); pid = str(br.pid); player_norm = ''
        threshold = float(r.line)
        y = int(actual >= threshold)
        line_model = threshold - 0.5
        legs.append({'sport': lg, 'gid': str(gid), 'team': team, 'pid': pid, 'player_norm': player_norm,
                     'stat': stat, 'line': line_model, 'threshold': threshold, 'actual': float(actual), 'y': y,
                     'ask': float(r.ask), 'date': pd.Timestamp(date),
                     'player_key': str(r.player_key), 'entity': str(r.entity)})
    legs = pd.DataFrame(legs)
    if len(legs) == 0:
        return legs, audit
    legs = legs.drop_duplicates(['sport', 'gid', 'pid', 'stat', 'threshold', 'ask'], keep='first')
    audit['after_dnp_exclusion'] = int(len(legs))
    fwd_gids = {'nba': set(legs[legs['sport'] == 'nba']['gid']), 'nhl': set(legs[legs['sport'] == 'nhl']['gid'])}

    # verified injury triggers Dec 2026
    trig_records = []
    known_abbrs = set(nba_teams) | set(nhl_teams) | set(teams_sets['nfl'])
    # 1) ESPN events
    try:
        esp = pd.read_csv(FR / 'injury_espn_events.csv')
        esp['sport_l'] = esp['sport'].astype(str).str.lower()
        esp = esp[esp['sport_l'].isin(['nba', 'nhl'])].copy()
        esp = esp[esp['status_new'].astype(str).str.lower() == 'out'].copy()
        esp['t_out'] = pd.to_datetime(esp['snapshot_ts'], utc=True, errors='coerce')
        esp['tip'] = pd.to_datetime(esp['tip_utc'], utc=True, errors='coerce')
        for r in esp.itertuples(index=False):
            if pd.isna(r.t_out):
                continue
            sp = r.sport_l
            team = resolve_team(r.team, team_map, known_abbrs)
            if team is None:
                continue
            ref_ts = r.tip if pd.notna(r.tip) else r.t_out
            dloc = (ref_ts - pd.Timedelta(hours=5)).strftime('%Y-%m-%d')
            gid = find_team_game(team, dloc, r.t_out, sp)
            if gid is None or gid not in fwd_gids.get(sp, set()):
                continue
            trig_records.append({'sport': sp, 'gid': str(gid), 'team': team,
                                 'player_norm': norm_name(r.player), 'pid_ev': str(r.pid) if pd.notna(getattr(r, 'pid', np.nan)) else '',
                                 't_out': r.t_out, 'source': 'espn'})
    except Exception as e:
        log(f'ESPN events parse warning: {e}')
    # 2) official NBA events
    try:
        off = pd.read_csv(FR / 'injury_official_events.csv')
        off = off[off['status_new'].astype(str).str.lower() == 'out'].copy()
        off['t_out'] = pd.to_datetime(off['report_utc'], utc=True, errors='coerce')
        for r in off.itertuples(index=False):
            if pd.isna(r.t_out):
                continue
            team = resolve_team(r.team, team_map, known_abbrs)
            if team is None:
                continue
            gdate = str(r.game_date)[:10]
            gid = find_team_game(team, gdate, r.t_out, 'nba')
            if gid is None or gid not in fwd_gids['nba']:
                continue
            pnm = norm_name(getattr(r, 'player_norm', '') or getattr(r, 'player', ''))
            trig_records.append({'sport': 'nba', 'gid': str(gid), 'team': team, 'player_norm': pnm,
                                 'pid_ev': '', 't_out': r.t_out, 'source': 'official'})
    except Exception as e:
        log(f'official events parse warning: {e}')
    # 3) E3 news events (covers Dec 1-8)
    try:
        news = pd.read_parquet(E3 / 'news_event.parquet')
        news['status_l'] = news['new_status'].astype(str).str.lower()
        ne = news[news['status_l'].isin(['out', 'injured reserve', 'ir', 'scratched']) &
                  news['kind'].astype(str).str.contains('injury|scratch', case=False, na=False)].copy()
        ne['t_out'] = pd.to_datetime(ne['first_seen_at'], utc=True, errors='coerce')
        for r in ne.itertuples(index=False):
            if pd.isna(r.t_out):
                continue
            sp = str(r.sport).lower()
            if sp == 'nba':
                gid = str(r.event_id)
                if gid not in fwd_gids['nba']:
                    continue
                team = resolve_team(r.team, team_map, known_abbrs)
                if team is None:
                    continue
                trig_records.append({'sport': 'nba', 'gid': gid, 'team': team, 'player_norm': norm_name(r.player),
                                     'pid_ev': '', 't_out': r.t_out, 'source': 'news'})
            elif sp == 'nhl':
                key = ('nhl', str(r.event_id))
                if key in ev_map:
                    gid = str(ev_map[key]['gid'])
                else:
                    team = resolve_team(r.team, team_map, known_abbrs)
                    if team is None:
                        continue
                    dloc = (r.t_out - pd.Timedelta(hours=5)).strftime('%Y-%m-%d')
                    gid = find_team_game(team, dloc, r.t_out, 'nhl')
                if gid is None or gid not in fwd_gids.get('nhl', set()):
                    continue
                team = resolve_team(r.team, team_map, known_abbrs)
                if team is None:
                    continue
                trig_records.append({'sport': 'nhl', 'gid': str(gid), 'team': team, 'player_norm': norm_name(r.player),
                                     'pid_ev': '', 't_out': r.t_out, 'source': 'news'})
    except Exception as e:
        log(f'news events parse warning: {e}')
    if not trig_records:
        return legs.iloc[0:0].copy(), audit
    trg = pd.DataFrame(trig_records).drop_duplicates(['sport', 'gid', 'team', 'player_norm'], keep='first')
    audit['verified_out_events'] = int(len(trg))

    # resolve pids & snapshots for trigger gids
    nba_full, nba_parts = nba_names
    nhl_full, nhl_parts = nhl_names
    resolved = []
    for r in trg.itertuples(index=False):
        sp, gid, team, pn, pid = r.sport, str(r.gid), str(r.team), r.player_norm, r.pid_ev
        if sp == 'nba':
            bdf = nba_by_gid.get(gid)
            hit = None
            if bdf is not None:
                h0 = bdf[(bdf['team'] == team) & (bdf['player_norm'] == pn)]
                if len(h0):
                    hit = h0.iloc[0]
                elif pid and str(pid) not in ('', 'nan'):
                    h1 = bdf[bdf['pid'].astype(str) == str(pid)]
                    if len(h1):
                        hit = h1.iloc[0]
            if hit is not None:
                pid = str(hit['pid']); team = str(hit['team'])
            else:
                pid = match_name_key(pn, nba_full, nba_parts)
        elif sp == 'nhl':
            pid = match_name_key(pn, nhl_full, nhl_parts)
        if pid is None:
            continue
        resolved.append({'sport': sp, 'gid': gid, 'team': team, 'pid': str(pid), 'player_norm': pn, 't_out': r.t_out})
    if not resolved:
        return legs.iloc[0:0].copy(), audit
    rdf = pd.DataFrame(resolved)
    grp_rows = []
    for (sp, gid, team), g in rdf.groupby(['sport', 'gid', 'team'], sort=False):
        grp_rows.append({'sport': sp, 'gid': str(gid), 'team': str(team),
                         'out_pids': set(g['pid'].astype(str).unique().tolist()), 't_out': g['t_out'].min()})
    audit['trigger_groups'] = len(grp_rows)
    target_gids = {'nba': set(), 'nhl': set(), 'nfl': set()}
    for tr in grp_rows:
        target_gids[tr['sport']].add(tr['gid'])
    ben_all, cand_all = build_dec_beneficiaries(hist_by_sport, target_gids)
    benef_key = {}
    trig_key = {}
    for tr in grp_rows:
        sp, gid, team = tr['sport'], tr['gid'], tr['team']
        cand = cand_all.get(sp, pd.DataFrame())
        ben, info = make_dec_benef_from_verified(cand, sp, gid, team, tr['out_pids'])
        if not info['ok']:
            continue
        audit['trigger_groups_verified_high_usage'] += 1
        benef_key[(sp, gid, team)] = ben
        trig_key[(sp, gid, team)] = tr
    if not benef_key:
        return legs.iloc[0:0].copy(), audit

    out = []
    for r in legs.itertuples(index=False):
        sp, gid, team, pid = r.sport, str(r.gid), str(r.team), str(r.pid)
        ben = benef_key.get((sp, gid, team))
        if ben is None:
            continue
        bm = ben[ben['pid'].astype(str) == pid]
        if len(bm) == 0:
            continue
        b = bm.iloc[0]
        stat = r.stat
        if 'prior_mean_' + stat not in b.index:
            continue
        pm = b.get('prior_mean_' + stat, np.nan)
        ps = b.get('prior_sd_' + stat, np.nan)
        if not np.isfinite(pm):
            continue
        out.append({**r._asdict(),
                    'prior_stat_mean': float(pm), 'prior_stat_sd': float(ps),
                    'prior_usage': float(b['prior_usage']),
                    'prior_role': float(b['prior_role']) if pd.notna(b['prior_role']) else 0.0,
                    'vacancy_share': float(b['vacancy_share']), 'ben_prior_share': float(b['ben_prior_share']),
                    'ben_rank': float(b['ben_rank']), 'shock': 1, 'out_usage': float(b['out_usage']),
                    'team_total_usage': float(b['team_total_usage'])})
    out = pd.DataFrame(out)
    if len(out) == 0:
        return out, audit
    out['z_line'] = (out['line'] + 0.5 - out['prior_stat_mean']) / out['prior_stat_sd'].replace(0, np.nan).clip(lower=0.25)
    out['z_line'] = out['z_line'].fillna((out['line'] + 0.5 - out['prior_stat_mean']))
    scaler, reg, ucols, _ = final_usage
    out['proj_jump'] = predict_usage_model(out, scaler, reg, ucols)
    out['proj_jump_share'] = np.where(out['sport'] == 'nfl',
                                      out['proj_jump'] / pd.to_numeric(out['team_total_usage'], errors='coerce').replace(0, np.nan).clip(lower=1.0),
                                      out['proj_jump'])
    p, lo, hi = final_om.predict(out)
    out['model_p'] = p; out['model_lo'] = lo; out['model_hi'] = hi
    out['ask'] = out['ask'].astype(float); out['y'] = out['y'].astype(float)
    audit['legs_matched_beneficiary'] = int(len(out))
    return out, audit


def main():
    t0 = time.time()
    log("Loading historical inputs")
    nba_box, nba_lines, nba_names, nba_pid2raw = load_hist_nba()
    nfl_box, nfl_lines, nfl_names = load_hist_nfl()
    nhl_box, nhl_lines, nhl_names, nhl_pid2name = load_hist_nhl()
    log(f"NBA box={len(nba_box)} lines={len(nba_lines)}; NFL box={len(nfl_box)} lines={len(nfl_lines)}; NHL box={len(nhl_box)} lines={len(nhl_lines)}")

    # beneficiary roster tables
    cache_path = FR / "_fbq345_hist_cache.pkl"
    if os.environ.get("FBQ345_CACHE") == "1" and cache_path.exists():
        log(f"Loading cached historical roster tables from {cache_path.name}")
        with open(cache_path, "rb") as fh:
            hist_ben = pickle.load(fh)
    else:
        log("Building leak-free historical roster shock tables")
        hist_ben = {}
        hist_ben["nba"] = build_roster_table(nba_box, "nba")
        hist_ben["nfl"] = build_roster_table(nfl_box, "nfl")
        hist_ben["nhl"] = build_roster_table(nhl_box, "nhl")
        if os.environ.get("FBQ345_CACHE") == "1":
            with open(cache_path, "wb") as fh:
                pickle.dump(hist_ben, fh)
    for s in ["nba", "nfl", "nhl"]:
        b = hist_ben[s]
        log(f"  {s} beneficiary player-game rows={len(b)} shock_rows={int((b['shock']==1).sum()) if len(b) else 0}")

    # join lines to beneficiaries (this also excludes lines for players absent from box panels)
    hist_rows = {}
    for s, lines in [("nba", nba_lines), ("nfl", nfl_lines), ("nhl", nhl_lines)]:
        hist_rows[s] = attach_lines_to_benef(lines, hist_ben[s], s)
        log(f"  {s} 35-65c beneficiary line rows={len(hist_rows[s])} shock={(hist_rows[s]['shock']==1).sum() if len(hist_rows[s]) else 0}")

    all_rows = pd.concat([hist_rows[s] for s in ["nba", "nfl", "nhl"]], ignore_index=True)

    # folds
    folds = [
        {"name": "F1", "train": {"nba": ["2023-24"], "nfl": ["2023"], "nhl": ["2023-24"]},
         "test": {"nba": ["2024-25"], "nfl": ["2024"], "nhl": ["2024-25"]}},
        {"name": "F2", "train": {"nba": ["2023-24", "2024-25"], "nfl": ["2023", "2024"], "nhl": ["2023-24", "2024-25"]},
         "test": {"nba": ["2025-26"], "nfl": ["2025"], "nhl": ["2025-26"]}},
        {"name": "F3", "train": {"nhl": ["2023-24", "2024-25", "2025-26"]}, "test": {"nhl": ["2026-27"]}},
    ]

    def in_seasons(df, sport, seasons):
        return df[(df["sport"] == sport) & (df["season"].isin(seasons))]

    results = []
    tests_all = []
    fold_audit = {}
    dec_ctx = {}
    for fold in folds:
        fn = fold["name"]
        train_parts = []
        for s in ["nba", "nfl", "nhl"]:
            if s in fold["train"]:
                train_parts.append(in_seasons(all_rows, s, fold["train"][s]))
        train = pd.concat(train_parts, ignore_index=True)
        test_parts = []
        for s in ["nba", "nfl", "nhl"]:
            if s in fold["test"]:
                test_parts.append(in_seasons(all_rows, s, fold["test"][s]))
        test = pd.concat(test_parts, ignore_index=True)
        # zero gid overlap / chronology assertions
        overlap = len(set(train["gid"]) & set(test["gid"]))
        chrono = bool(train["date"].max() < test["date"].min()) if len(train) and len(test) else True
        fold_audit[fn] = {
            "train_rows": int(len(train)), "test_rows": int(len(test)),
            "train_seasons": {k: v for k, v in fold["train"].items()},
            "test_seasons": {k: v for k, v in fold["test"].items()},
            "gid_overlap": int(overlap), "chronology_ok": chrono,
            "train_dates": [str(train["date"].min().date()), str(train["date"].max().date())] if len(train) else None,
            "test_dates": [str(test["date"].min().date()), str(test["date"].max().date())] if len(test) else None,
            "nov2829_excluded": True,
        }
        log(f"{fn}: train={len(train)} test={len(test)} overlap={overlap} chrono={chrono}")

        # usage-jump model on train beneficiary player-games (shock only)
        train_ben = pd.concat([hist_ben[s][hist_ben[s]["season"].isin(fold["train"][s])].assign(sport=s)
                               for s in fold["train"] if len(hist_ben[s])], ignore_index=True)
        scaler, reg, ucols, dmean = fit_usage_model(train_ben)
        # projected usage jump for all all_rows (we only use on test later)
        jump = predict_usage_model(all_rows, scaler, reg, ucols)
        all_rows["proj_jump"] = jump
        if "team_total_usage" not in all_rows:
            all_rows["team_total_usage"] = np.nan
        all_rows["proj_jump_share"] = np.where(
            all_rows["sport"] == "nfl",
            all_rows["proj_jump"] / pd.to_numeric(all_rows["team_total_usage"], errors="coerce").replace(0, np.nan).clip(lower=1.0),
            all_rows["proj_jump"],
        )
        # recompute test/train subsets after jump cols added
        train_parts = []
        for s in ["nba", "nfl", "nhl"]:
            if s in fold["train"]:
                train_parts.append(in_seasons(all_rows, s, fold["train"][s]))
        train = pd.concat(train_parts, ignore_index=True)
        test_parts = []
        for s in ["nba", "nfl", "nhl"]:
            if s in fold["test"]:
                test_parts.append(in_seasons(all_rows, s, fold["test"][s]))
        test = pd.concat(test_parts, ignore_index=True)

        # outcome model + Venn-Abers
        om = PerSportOutcomeModel(fit_frac=0.80).fit(train)
        p, lo, hi = om.predict(test)
        test = test.copy()
        test["model_p"] = p
        test["model_lo"] = lo
        test["model_hi"] = hi

        # evaluation variants
        for sp in sorted(test["sport"].unique().tolist()) + ["POOLED"]:
            sub_sp = test if sp == "POOLED" else test[test["sport"] == sp]
            if len(sub_sp) == 0:
                continue
            shock_df = sub_sp[sub_sp["shock"] == 1].copy()
            variants = {
                "all_beneficiary": shock_df,
                "jump_selected": shock_df[
                    (shock_df["proj_jump_share"] >= shock_df["sport"].map(JUMP_THRESH))
                ].copy(),
                "model_selected": shock_df[
                    shock_df["model_p"] > (shock_df["ask"] + fee_taker(shock_df["ask"]))
                ].copy(),
            }
            for vname, vdf in variants.items():
                r = evaluate_group(vdf, fn, vname, sp)
                if r is not None:
                    results.append(r)
                    tests_all.extend(r["tests"])
        log(f"  {fn} model fit={om.n_fit} cal={om.n_cal} cut={om.cut_date}; test shock rows={int((test['shock']==1).sum())}")
        dec_ctx[fn] = {"om": om, "usage_model": (scaler, reg, ucols), "test_shock_n": int((test["shock"] == 1).sum())}

    # pooled F1+F2 test rows would require refitting; keep fold-level replication primary.

    # ------------------------------------------------------------------
    # Final historical models (2023-24..2025-26) for zero-refit Dec 2026
    # ------------------------------------------------------------------
    log("Fitting final historical usage-jump and outcome models for Dec-2026 zero-refit")
    all_ben = pd.concat([hist_ben[s].assign(sport=s) for s in ["nba", "nfl", "nhl"] if len(hist_ben[s])], ignore_index=True)
    final_usage_model = fit_usage_model(all_ben)
    final_om = PerSportOutcomeModel(fit_frac=0.80).fit(all_rows)

    log("Parsing Dec-2026 boxes and E3 ladder event map")
    t_dec = time.time()
    nba_box_dec, nba_games = parse_nba_box_all()
    nhl_box_dec, nhl_games = parse_nhl_box_all()
    nfl_games = load_nfl_games_2026()
    nf_all = pd.read_parquet(FR / "fs_nfl_dataset.parquet", columns=["season", "team", "player_name", "pid"])
    nfl2026_teams = sorted(nf_all[nf_all["season"] == 2026]["team"].astype(str).unique().tolist())
    ev_map, teams_sets = build_ladder_event_map(nba_games, nhl_games, nfl_games, nfl2026_teams)
    team_map = team_name_resolver(nba_games, nhl_games)
    # augment name maps with 2026-27 names
    nfl_names_dec = add_name_part_maps(nf_all[["pid", "player_name"]].rename(columns={"player_name": "name"}).drop_duplicates())
    nh_names = pd.read_parquet(FR / "fs_nhl_contracts_features.parquet", columns=["player", "pid"]).rename(columns={"player": "name"})
    nh_ds = pd.read_parquet(FR / "fs_nhl_dataset.parquet", columns=["pid", "name"]).dropna()
    nhl_names_dec = add_name_part_maps(pd.concat([nh_names, nh_ds], ignore_index=True).drop_duplicates(["pid", "name"]))
    nba_names_dec = nba_names
    hist_dec = build_dec_histories(nba_box_dec, nba_games, nhl_box_dec, nhl_games, nhl_pid2name)
    log(f"Dec parsing done in {time.time()-t_dec:.1f}s: nba_box={len(nba_box_dec)} nhl_box={len(nhl_box_dec)} ev_map={len(ev_map)}")

    # E3 real-ask pre/post-reprice timing panel
    log("Building E3 pre/post-reprice real-ask panel")
    panels_e3, e3_audit = build_e3_panel(hist_dec, final_om, final_usage_model, nba_box_dec, nba_games,
                                         nhl_box_dec, nhl_games, nfl_games, ev_map, team_map,
                                         nba_names_dec, nhl_names_dec, nhl_pid2name, nfl_names_dec, teams_sets)
    dec_results = []
    log(f'E3 audit: {json.dumps(e3_audit)}')

    def make_variants(df):
        if len(df) == 0:
            return {}
        shock_df = df[df["shock"] == 1].copy()
        return {
            "all_beneficiary": shock_df,
            "jump_selected": shock_df[shock_df["proj_jump_share"] >= shock_df["sport"].map(JUMP_THRESH)].copy(),
            "model_selected": shock_df[shock_df["model_p"] > (shock_df["ask"] + fee_taker(shock_df["ask"]))].copy(),
        }

    for tname in ["pre", "post", "close"]:
        df_t = panels_e3.get(tname, pd.DataFrame()) if panels_e3 else pd.DataFrame()
        if len(df_t) == 0:
            continue
        for sp in sorted(df_t["sport"].unique().tolist()) + ["POOLED"]:
            sub = df_t if sp == "POOLED" else df_t[df_t["sport"] == sp]
            for vname, vdf in make_variants(sub).items():
                r = evaluate_group(vdf, f"DEC_E3_{tname.upper()}", vname, sp)
                if r is not None:
                    dec_results.append(r)
                    tests_all.extend(r["tests"])
    paired_summary = {}
    paired = panels_e3.get("paired", pd.DataFrame()) if panels_e3 else pd.DataFrame()
    if len(paired):
        paired = paired.copy()
        paired["y_minus_ask_pre"] = paired["y"] - paired["ask_pre"]
        paired["y_minus_ask_post"] = paired["y"] - paired["ask_post"]
        paired_summary = {
            "n": int(len(paired)), "n_games": int(paired["gid"].nunique()),
            "mean_ask_pre": float(paired["ask_pre"].mean()), "mean_ask_post": float(paired["ask_post"].mean()),
            "mean_ask_delta": float(paired["ask_delta"].mean()),
            "realized_hit_rate": float(paired["y"].mean()),
            "realized_minus_ask_pre": float(paired["y_minus_ask_pre"].mean()),
            "realized_minus_ask_post": float(paired["y_minus_ask_post"].mean()),
            "share_ask_increased": float((paired["ask_delta"] > 0).mean()),
            "ask_delta_ci_date": list(boot_mean(paired, "ask_delta", "date")[:2]),
            "ask_delta_ci_gid": list(boot_mean(paired, "ask_delta", "gid")[:2]),
        }

    # Dec-2026 forward real-ask panel
    log("Building Dec-2026 forward real-ask panel")
    fwd_df, fwd_audit = build_forward_panel(hist_dec, final_om, final_usage_model, nba_box_dec, nba_games,
                                            nhl_box_dec, nhl_games, ev_map, team_map,
                                            nba_names_dec, nhl_names_dec, nfl_names_dec, teams_sets)
    if len(fwd_df):
        for sp in sorted(fwd_df["sport"].unique().tolist()) + ["POOLED"]:
            sub = fwd_df if sp == "POOLED" else fwd_df[fwd_df["sport"] == sp]
            for vname, vdf in make_variants(sub).items():
                r = evaluate_group(vdf, "DEC_FORWARD", vname, sp)
                if r is not None:
                    dec_results.append(r)
                    tests_all.extend(r["tests"])

    # multiplicity over ALL tested cells (historical + Dec panels)
    bh_holm(tests_all)
    test_map = {t["name"]: t for t in tests_all}

    # ------------------------------------------------------------------
    # Gate evaluation
    # ------------------------------------------------------------------
    def find_res(grp, sp, var):
        for r in results + dec_results:
            if r["group"] == grp and r["sport"] == sp and r["variant"] == var:
                return r
        return None

    def passes_roi_ci(r):
        if r is None or r.get("roi_taker") is None:
            return False
        ci_d = r["ci"].get("roi_taker_date")
        ci_g = r["ci"].get("roi_taker_gid")
        return bool(r["roi_taker"] > 0 and ci_d and ci_d[0] > 0 and ci_g and ci_g[0] > 0)

    def check_deploy(r):
        if r is None:
            return False
        for m in ["dbrier", "dlogloss"]:
            if r.get(m) is None or r[m] >= 0:
                return False
            for cl in ["gid", "date"]:
                ci = r["ci"].get(f"{m}_{cl}")
                if not ci or ci[1] >= 0:
                    return False
        return True

    edge_cells, deploy_cells = [], []
    for var in ["all_beneficiary", "jump_selected", "model_selected"]:
        for sp in ["nba", "nfl", "nhl", "POOLED"]:
            f1 = find_res("F1", sp, var)
            f2 = find_res("F2", sp, var)
            if passes_roi_ci(f1) and passes_roi_ci(f2):
                t1 = test_map.get(f"F1|{sp}|{var}|roi_taker|date")
                t2 = test_map.get(f"F2|{sp}|{var}|roi_taker|date")
                q_ok = bool(t1 and t2 and t1["q_BH"] <= 0.05 and t2["q_BH"] <= 0.05)
                dec_candidates = [find_res(g, sp, var) for g in ["DEC_FORWARD", "DEC_E3_POST", "DEC_E3_CLOSE", "DEC_E3_PRE"]]
                dec_candidates = [r for r in dec_candidates if r is not None]
                dec_nonneg = any(r.get("roi_taker") is not None and r["roi_taker"] >= 0 for r in dec_candidates)
                if q_ok and dec_nonneg and dec_candidates:
                    edge_cells.append({"sport": sp, "variant": var})
            if check_deploy(f1) and check_deploy(f2):
                deploy_cells.append({"sport": sp, "variant": var})
    EDGE = len(edge_cells) > 0
    DEPLOYABLE_FIX = len(deploy_cells) > 0
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    log(f"Verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX}; results hist={len(results)} dec={len(dec_results)} tests={len(tests_all)}")

    # ------------------------------------------------------------------
    # Artifacts: JSON
    # ------------------------------------------------------------------
    tests_family = {
        "n_tests": len(tests_all),
        "bh_q_le_0_05": int(sum(1 for t in tests_all if t["q_BH"] <= 0.05)),
        "holm_p_le_0_05": int(sum(1 for t in tests_all if t["p_holm"] <= 0.05)),
        "min_q_BH": min([t["q_BH"] for t in tests_all], default=None),
        "min_p_holm": min([t["p_holm"] for t in tests_all], default=None),
        "tests": tests_all,
    }
    data_audit = {
        "historical": {
            "nba_box_rows": int(len(nba_box)), "nba_line_rows": int(len(nba_lines)),
            "nfl_box_rows": int(len(nfl_box)), "nfl_line_rows": int(len(nfl_lines)),
            "nhl_box_rows": int(len(nhl_box)), "nhl_line_rows": int(len(nhl_lines)),
            "beneficiary_player_games": {s: int(len(hist_ben[s])) for s in hist_ben},
            "shock_player_games": {s: int((hist_ben[s]['shock'] == 1).sum()) if len(hist_ben[s]) else 0 for s in hist_ben},
            "shock_line_rows_35_65": {s: int((hist_rows[s]['shock'] == 1).sum()) if len(hist_rows[s]) else 0 for s in hist_rows},
            "out_trigger": "absence proxy (top-2 prior-usage recent starter absent from full team box/active panel); official injury timestamps start only 2026-12-08",
            "ask_proxy": "closing no-vig consensus over probability (sportsbook proxy, not executable Kalshi ask)",
            "dnp_exclusion": "lines joined to full box/active panels; absent/DNP players excluded",
        },
        "ncab_exclusion": "No historical NCAAB player-prop lines (only game total/spread/moneyline in ncaab_legs.parquet); all ESPN NCAAB injury snapshots are empty; no structured NCAAB injury timestamps. Excluded.",
        "dec2026": {
            "e3_ladder": e3_audit,
            "forward_panel": fwd_audit,
            "e3_source": "research/line_movement/kalshi_lag/cache/ladder_*.parquet + news_event.parquet (2026-10-21..2026-12-08), real Kalshi yes_bid/yes_ask/spread, pre/post relative to news_event OUT timestamp; spread<=0.05 primary, <=0.06 sensitivity; DNP excluded via NBA/NHL box scores",
            "forward_source": "fs_parlay_forward_legs.parquet Dec-2026 NBA/NHL YES asks (ask==fair, no stored spread) + injury_espn_events.csv/injury_official_events.csv/news_event.parquet OUT events + box/fs DNP exclusion",
            "real_kalshi_combos_dec_35_65": "0 legs with ask in [0.35,0.65] (Dec combo legs were high-probability selections; not used)",
        },
        "exact_fee": "taker ceil(0.07*p*(1-p)*100)/100; maker stress ceil(0.0175*p*(1-p)*100)/100",
        "bootstrap": f"B={B} percentile 95% CIs, game and date clustered",
        "bad_dates_excluded": "2026-11-28/29 (all rows removed when present); historical Nov 28-29 also excluded",
    }
    out_json = {
        "study": "FBQ-345 Hidden Lock Detector #2: Injury/Inactive/Scratch -> Role, Minutes & Usage Redistribution Shocks in 35-65c Legs",
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "edge_cells": edge_cells, "deployable_fix_cells": deploy_cells,
        "fold_audit": fold_audit,
        "data_audit": data_audit,
        "historical_results": results,
        "dec_results": dec_results,
        "paired_pre_post": paired_summary,
        "multiplicity": {k: v for k, v in tests_family.items() if k != "tests"},
        "tests_family": tests_family["tests"],
        "limitations": [
            "Historical OUT trigger is an absence proxy, not an official injury event (official/ESPN events only exist from 2026-12-08).",
            "Historical ask proxy is closing no-vig sportsbook consensus, not executable Kalshi ask; historical ROI is a proxy ROI.",
            "Strict spread<=0.05 filter is only measurable on E3 Kalshi ladder quotes (Oct21-Dec8); fs_parlay_forward_legs stores ask==fair and no spread.",
            "E3 news timestamps are snapshot detection times (up to ~30 min lag); pre/post windows use a 6h pre window and first post quote before tip.",
            "NCAAB excluded: no historical player-prop line panel and no structured NCAAB injury timestamps (all ESPN NCAAB snapshots empty).",
            "NBA early-season Dec panel prior usage blends 2025-26 with 2026-27 games; team changes and offseason roster turnover are imperfectly observed.",
            "NFL weekly panel can omit zero-participation active players, so absence/DNP classification is noisier for NFL.",
            "Venn-Abers calibrator uses a 256-point score-grid interpolation approximation.",
        ],
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(out_json, fh, indent=1, default=str)

    # ------------------------------------------------------------------
    # Markdown report
    # ------------------------------------------------------------------
    lines = []
    A = lines.append
    A("# FBQ-345: Hidden Lock Detector #2 -- Injury/Inactive/Scratch -> Role, Minutes & Usage Redistribution Shocks in 35-65c Legs")
    A("")
    A(f"- **Verdict:** **{verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX})")
    A(f"- **Generated:** {time.strftime('%Y-%m-%d %H:%M:%S')}")
    A("- **Scope:** Research only. Read-only inputs. No bets, trading APIs, database writes, live models, or secrets. All outputs under `research/freebuff_runs/`.")
    A("")
    A("## 1. Data, coverage and hard-guardrail audit")
    A("")
    A(f"- Historical panels: NBA box={data_audit['historical']['nba_box_rows']} lines={data_audit['historical']['nba_line_rows']}; "
      f"NFL box={data_audit['historical']['nfl_box_rows']} lines={data_audit['historical']['nfl_line_rows']}; "
      f"NHL box={data_audit['historical']['nhl_box_rows']} lines={data_audit['historical']['nhl_line_rows']}.")
    A(f"- Shock beneficiary player-games: NBA={data_audit['historical']['beneficiary_player_games']['nba']} (shock={data_audit['historical']['shock_player_games']['nba']}), "
      f"NFL={data_audit['historical']['beneficiary_player_games']['nfl']} (shock={data_audit['historical']['shock_player_games']['nfl']}), "
      f"NHL={data_audit['historical']['beneficiary_player_games']['nhl']} (shock={data_audit['historical']['shock_player_games']['nhl']}).")
    A(f"- 35-65c shock line rows (historical): NBA={data_audit['historical']['shock_line_rows_35_65']['nba']}, "
      f"NFL={data_audit['historical']['shock_line_rows_35_65']['nfl']}, NHL={data_audit['historical']['shock_line_rows_35_65']['nhl']}.")
    A(f"- **Verified OUT timestamps:** official NBA / ESPN injury events exist only from 2026-12-08. Historical OUT trigger is an **absence proxy**: a team top-2 prior-usage recent starter (NBA min>=22, NFL touches>=4.5, NHL TOI>=12) absent from the full box/active panel. This is not an official injury label and can include rest, suspension, or panel gaps.")
    A(f"- **Ask proxy:** historical legs use closing no-vig consensus over probability (sportsbook proxy, not executable Kalshi ask). "
      f"**DNP exclusion:** lines are joined to full box/active panels; absent/DNP players are excluded.")
    A(f"- **NCAAB:** excluded. {data_audit['ncab_exclusion']}")
    A(f"- **Dec-2026 E3 real-ask ladder audit:** {json.dumps(e3_audit)}")
    A(f"- **Dec-2026 forward real-ask audit:** {json.dumps(fwd_audit)}")
    A(f"- **CoS-058 guardrails:** spread<=0.05 primary / <=0.06 sensitivity enforced on E3 real Kalshi quotes; DNP scalar settlements excluded via box scores; no DraftKings retail triggers (triggers are verified OUT news/absence only). `real_kalshi_combos` Dec legs had 0 asks in 35-65c.")
    A("")
    A("## 2. Fixed chronological walk-forward folds")
    A("")
    A("| Fold | Train seasons | Test seasons | Train rows | Test rows | gid overlap | Chronology | Test dates |")
    A("|---|---|---|---:|---:|---:|---|---|")
    for fn, fa in fold_audit.items():
        A(f"| {fn} | {json.dumps(fa['train_seasons'])} | {json.dumps(fa['test_seasons'])} | {fa['train_rows']} | {fa['test_rows']} | {fa['gid_overlap']} | {fa['chronology_ok']} | {fa['test_dates']} |")
    A("")
    A("All folds exclude Nov 28-29 and have zero gid overlap. F3 is NHL 2026-27 YTD (only NHL has 2026-27 historical prop lines through 2026-10-20); NBA/NFL 2026-27 are covered by the zero-refit Dec-2026 real-ask checks.")
    A("")
    A("## 3. Historical OOS results (side-by-side calibration + ROI)")
    A("")
    A("`ask` is the market/ask proxy; `model_p` is LightGBM + Venn-Abers; ROI uses exact taker fee ceil(0.07*p*(1-p)*100)/100. CIs are 95% percentile bootstrap (B=1000) clustered by game (gid) and date. `r-a`=realized-ask, `r-m`=realized-model_p, `dBrier`=model-market, `dLL`=model-market.")
    A("")
    A("| Fold | Sport | Variant | n | mean ask | mean model_p | realized hit | realized-ask | realized-model_p | ROI taker [date CI] | ROI maker | dBrier [date CI] | dLL | q(BH) min |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|---:|---:|")
    for r in results:
        cid = r['ci'].get('roi_taker_date')
        cid_b = r['ci'].get('dbrier_date')
        qmin = min([t['q_BH'] for t in r['tests']], default=None)
        A(f"| {r['group']} | {r['sport']} | {r['variant']} | {r['n']} | {r['mean_ask']:.3f} | {r['mean_model_p']:.3f} | {r['realized_hit_rate']:.3f} | "
          f"{r['realized_minus_ask']:+.3f} | {r['realized_minus_model_p']:+.3f} | "
          f"{r['roi_taker'] if r['roi_taker'] is None else f'{r["roi_taker"]:+.3f}'} {f'[{cid[0]:+.3f},{cid[1]:+.3f}]' if cid else 'n/a'} | "
          f"{r['roi_maker'] if r['roi_maker'] is None else f'{r["roi_maker"]:+.3f}'} | "
          f"{r['dbrier']:+.4f} {f'[{cid_b[0]:+.4f},{cid_b[1]:+.4f}]' if cid_b else 'n/a'} | {r['dlogloss']:+.4f} | {qmin:.3g} |")
    A("")
    A("## 4. Dec-2026 real-ask pre-reprice vs post-reprice timing split (E3 Kalshi ladder)")
    A("")
    A(f"Pre-reprice = last quote in the 6h window before the news OUT timestamp; post-reprice = first quote after the news OUT timestamp (before tip); closing = last quote before tip. Only legs with yes_ask in [0.35,0.65] and bid-ask spread <=0.05 are scored. Paired pre/post summary: `{json.dumps(paired_summary)}`.")
    A("")
    A("| Panel | Sport | Variant | n | mean ask | mean model_p | realized hit | realized-ask | realized-model_p | ROI taker [date CI] | dBrier | dLL |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|")
    for r in dec_results:
        if not r['group'].startswith('DEC_E3'):
            continue
        cid = r['ci'].get('roi_taker_date')
        A(f"| {r['group']} | {r['sport']} | {r['variant']} | {r['n']} | {r['mean_ask']:.3f} | {r['mean_model_p']:.3f} | {r['realized_hit_rate']:.3f} | "
          f"{r['realized_minus_ask']:+.3f} | {r['realized_minus_model_p']:+.3f} | "
          f"{r['roi_taker'] if r['roi_taker'] is None else f'{r["roi_taker"]:+.3f}'} {f'[{cid[0]:+.3f},{cid[1]:+.3f}]' if cid else 'n/a'} | {r['dbrier']:+.4f} | {r['dlogloss']:+.4f} |")
    A("")
    A("## 5. Dec-2026 real-ask forward check (fs_parlay_forward_legs + verified injury events)")
    A("")
    A("| Panel | Sport | Variant | n | mean ask | mean model_p | realized hit | realized-ask | realized-model_p | ROI taker [date CI] | dBrier | dLL |")
    A("|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|")
    for r in dec_results:
        if not r['group'].startswith('DEC_FORWARD'):
            continue
        cid = r['ci'].get('roi_taker_date')
        A(f"| {r['group']} | {r['sport']} | {r['variant']} | {r['n']} | {r['mean_ask']:.3f} | {r['mean_model_p']:.3f} | {r['realized_hit_rate']:.3f} | "
          f"{r['realized_minus_ask']:+.3f} | {r['realized_minus_model_p']:+.3f} | "
          f"{r['roi_taker'] if r['roi_taker'] is None else f'{r["roi_taker"]:+.3f}'} {f'[{cid[0]:+.3f},{cid[1]:+.3f}]' if cid else 'n/a'} | {r['dbrier']:+.4f} | {r['dlogloss']:+.4f} |")
    if not any(r['group'].startswith('DEC_FORWARD') for r in dec_results):
        A("| DEC_FORWARD | -- | -- | 0 | -- | -- | -- | -- | -- | -- | -- | -- |")
        A("")
        A("No Dec-2026 forward legs survived the verified high-usage OUT + beneficiary + 35-65c filter; audit in Section 1.")
    A("")
    A("## 6. Multiplicity, pass/fail gate and verdict")
    A("")
    A(f"- Family tests (historical + Dec, all metrics x game/date clusters): {tests_family['n_tests']}; BH q<=0.05: {tests_family['bh_q_le_0_05']}; Holm p<=0.05: {tests_family['holm_p_le_0_05']}; min BH q={tests_family['min_q_BH']}; min Holm p={tests_family['min_p_holm']}.")
    A(f"- EDGE cells passing F1+F2 replicated positive date-CI ROI + BH q<=0.05 + non-negative Dec real asks: {len(edge_cells)}.")
    A(f"- DEPLOYABLE FIX cells (dBrier<0 and dLL<0 with both clustered CIs <0 in both F1 and F2): {len(deploy_cells)}.")
    A(f"- **Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}).")
    A("")
    A("## 7. Limitations and counterarguments")
    A("")
    for x in out_json["limitations"]:
        A(f"- {x}")
    A("")
    A("## 8. Artifacts and compliance")
    A("")
    A("- Artifacts: `research/freebuff_runs/fbq345_hidden_lock_injury_usage_shocks.py`, `.json`, `.md`; 5-line summary appended to `MASTER_FINDINGS.md`.")
    A("- Inputs read-only: fs_nba_base.parquet, fs_nfl_dataset.parquet, fs_nhl_dataset.parquet, fs_ncaab_features.parquet, injury_espn_events.csv, injury_official_events.csv, data/nba_factors/player_features.pkl, data/nba_factors/athletes/*.json, data/raw/nba_v2/box/*.json, data/raw/nba_box/*.json, data/raw/nhl_box/*.json, data/raw/nfl_games.csv, data/real_kalshi_combos.jsonl (inventory only, 0 legs in band), research/line_movement/kalshi_lag/cache/ladder_*.parquet + news_event.parquet, fs_parlay_forward_legs.parquet. `data/odds_hist.db` was NOT opened (no SQLite access needed).")
    A("- No bets, RFQs, trading APIs, credential files, secrets, recorders, live daemons, or database writes. No raw prediction dumps retained. No git commit/push.")
    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(lines) + "\n")

    # ------------------------------------------------------------------
    # Append 5-line summary to MASTER_FINDINGS.md (only once)
    # ------------------------------------------------------------------
    marker = "## FBQ-345 verified summary"
    existing = MASTER.read_text() if MASTER.exists() else ""
    if marker not in existing:
        # extract key numbers from results
        def get_r(lst, grp, sp, var):
            for r in lst:
                if r['group'] == grp and r['sport'] == sp and r['variant'] == var:
                    return r
            return None
        f1 = get_r(results, 'F1', 'POOLED', 'all_beneficiary')
        f2 = get_r(results, 'F2', 'POOLED', 'all_beneficiary')
        f1m = get_r(results, 'F1', 'POOLED', 'model_selected')
        f2m = get_r(results, 'F2', 'POOLED', 'model_selected')
        def brief(r):
            if r is None:
                return 'n=0'
            ci = r['ci'].get('roi_taker_date')
            return (f"n={r['n']} ask={r['mean_ask']:.3f} model_p={r['mean_model_p']:.3f} hit={r['realized_hit_rate']:.3f} "
                    f"r-a={r['realized_minus_ask']:+.3f} r-m={r['realized_minus_model_p']:+.3f} "
                    f"ROI={r['roi_taker']:+.3f} CI_date={[round(ci[0],3),round(ci[1],3)] if ci else 'n/a'} dBrier={r['dbrier']:+.4f}")
        pre = None; post = None; fwd = None
        for r in dec_results:
            if r['group'] == 'DEC_E3_PRE' and r['sport'] == 'POOLED' and r['variant'] == 'all_beneficiary':
                pre = r
            if r['group'] == 'DEC_E3_POST' and r['sport'] == 'POOLED' and r['variant'] == 'all_beneficiary':
                post = r
            if r['group'] == 'DEC_FORWARD' and r['sport'] == 'POOLED' and r['variant'] == 'all_beneficiary':
                fwd = r
        sm = []
        sm.append(f"{marker} (2026-12-23)")
        sm.append(f"1. **Verdict:** **{verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); leak-free usage-jump Ridge + LightGBM shock model + Venn-Abers calibration; 35-65c over-legs on top-2 prior-usage OUT shock games; F1 2023-24->2024-25, F2 2023-24..2024-25->2025-26, F3 NHL 2026-27 YTD, zero gid overlap, Nov28-29 excluded; B=1000 game+date bootstrap, exact Kalshi taker/maker fees; full-family BH+Holm over {tests_family['n_tests']} tests (BH q<=0.05={tests_family['bh_q_le_0_05']}, Holm<=0.05={tests_family['holm_p_le_0_05']}, min BH q={tests_family['min_q_BH']}).")
        sm.append(f"2. **Historical absence-proxy OOS (POOLED, all_beneficiary):** F1 {brief(f1)}; F2 {brief(f2)}; model_selected F1 {brief(f1m)}; F2 {brief(f2m)} (r-a=realized-ask, r-m=realized-model_p; historical ask is closing no-vig sportsbook proxy, DNP excluded, shock beneficiary definition top-2 prior usage absent from full box).")
        sm.append(f"3. **Dec-2026 real-ask timing split (E3 Kalshi ladder, spread<=0.05, DNP excluded):** pre-reprice POOLED all_beneficiary {brief(pre)}; post-reprice POOLED {brief(post)}; paired pre/post n={paired_summary.get('n', 0)} mean ask pre={paired_summary.get('mean_ask_pre', 'n/a')} post={paired_summary.get('mean_ask_post', 'n/a')} delta={paired_summary.get('mean_ask_delta', 'n/a')}; forward Dec panel all_beneficiary {brief(fwd)} (forward has no stored spread; audit counts in JSON).")
        sm.append(f"4. **NCAAB/guardrails/artifacts:** NCAAB excluded (no historical player-prop lines; all ESPN NCAAB injury snapshots empty); strict spread<=0.05 on E3 real Kalshi asks, DNP scalar-settlement exclusion via box, no retail DK triggers, read-only inputs (odds_hist.db not opened); artifacts `research/freebuff_runs/fbq345_hidden_lock_injury_usage_shocks.py/.json/.md`; no raw prediction dumps retained, no bets/APIs/secrets/live processes, no git push.")
        with open(MASTER, "a") as fh:
            fh.write("\n\n" + "\n".join(sm) + "\n")
    # clean intermediate dev files (keep only scripts/JSON/MD)
    for pth in [FR / "_fbq345_partial_hist.json", FR / "_fbq345_hist_cache.pkl"]:
        try:
            if pth.exists():
                pth.unlink()
        except Exception:
            pass
    log(f"Done in {time.time()-t0:.1f}s")


if __name__ == "__main__":
    main()
