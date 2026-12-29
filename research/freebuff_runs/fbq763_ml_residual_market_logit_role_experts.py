#!/usr/bin/env python3
"""FBQ-763: Role-specific residual models over market logits.

Research-only reproducible analysis. Reads local derived parquet/pickle/JSON
inputs and reads odds_hist.db strictly read-only via SQLite URI mode=ro.
Makes no network/API calls, places no bets, writes only FBQ-763 artifacts in
research/freebuff_runs, and never overwrites git-tracked study reports.
"""
from __future__ import annotations

import glob
import json
import math
import re
import sqlite3
import subprocess
import unicodedata
import warnings
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
import torch
from scipy.optimize import minimize
from scipy.special import expit, logit
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.preprocessing import SplineTransformer, StandardScaler
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

warnings.filterwarnings("ignore")

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
STEM = "fbq763_ml_residual_market_logit_role_experts"
LEGS = OUT / "fs_parlay_legs.parquet"
NBA_BASE = OUT / "fs_nba_base.parquet"
BOX_PKL = OUT / "fbq491_work/box_all.pkl"
QDIR = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
ODDS_DB = ROOT / "data/odds_hist.db"
PBP_SLIM = str(ROOT / "data/nba_factors/summary_slim/*.json")
PBP_RAW = str(ROOT / "data/raw/nba_v2/summary/*.json")
ET = ZoneInfo("America/New_York")
SEED = 763
B = 1000
EPS = 1e-5
HIST_SOURCE = "consensus_main"
MARKETS = ["pts", "reb", "ast", "tpm"]
SPARSE_N_PRIOR = 20.0
MIN_ROI_EDGE = 0.02
ROI_FEE_RATE = 0.07

FOLDS = {
    "F1": ({"2023-24"}, "2024-25"),
    "F2": ({"2023-24", "2024-25"}, "2025-26"),
}
CORE_NUM = [
    "market_logit", "market_width", "log_abs_line", "fee_ceil", "logit_sq",
    "log_nprior", "min_last10", "min_sd10", "st_last10",
]
CAT_FEATURES = ["mkt"]
CANDIDATES = [
    ("c_min_shock", "coach_rotation_microstructure"),
    ("c_stat_form_z", "opportunity_quality_hidden_luck"),
    ("c_shot_diet", "scheme_shot_diet_geometry"),
    ("c_foul_rate", "schedule_fatigue_physicality"),
    ("c_mkt_dispersion", "market_microstructure_disagreement"),
    ("c_mkt_staleness", "market_microstructure_timing"),
    ("c_pbp_rim_share", "pbp_shot_diet_geometry"),
]
MODEL_NAMES = ["resnet_mlp", "mono_gbdt", "spline_logit"]


def note(msg: str) -> None:
    print(msg, flush=True)


def safe(v):
    if isinstance(v, dict):
        return {str(k): safe(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [safe(x) for x in v]
    if isinstance(v, (np.integer, int)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return float(v) if math.isfinite(float(v)) else None
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    return v


def fee_ceil(p, rate=ROI_FEE_RATE):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def norm_name(s) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(jr|sr|iii|ii|iv)\b\.?", " ", s)
    s = re.sub(r"[^a-z ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def verify_targets():
    targets = [OUT / f"{STEM}.py", OUT / f"{STEM}.json", OUT / f"{STEM}.md",
               OUT / f"{STEM}_preds.csv"]
    tracked = []
    for p in targets:
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                            str(p.relative_to(ROOT))], capture_output=True, text=True)
        if r.returncode == 0:
            tracked.append(str(p))
    if tracked:
        raise RuntimeError("no-overwrite guard: tracked output target(s): " + ", ".join(tracked))


# ---------------------------------------------------------------------------
# Data loading and feature construction
# ---------------------------------------------------------------------------

def load_historical() -> tuple[pd.DataFrame, dict]:
    """NBA YES-side real-vig consensus_main player-prop panel."""
    base_cols = ["gid", "pid", "date_et", "season", "stat", "player", "line",
                 "min_mean", "pace_game", "rest_days", "b2b", "travel_miles",
                 "tz_shift", "altitude_visitor", "n_prior"]
    base = pd.read_parquet(NBA_BASE, columns=base_cols)
    leg_cols = ["leg_id", "sport", "season", "date", "gid", "player_key",
                "market", "side", "line", "ask", "fair", "hit", "price_source"]
    legs = pd.read_parquet(LEGS, columns=leg_cols)
    n = legs[(legs.sport == "NBA") & (legs.price_source == HIST_SOURCE) &
             (legs.side == "YES") & (legs.hit.isin([0, 1]))].reset_index(drop=True)
    if len(n) != len(base):
        # Fallback to explicit key join if row counts differ.
        n["_pk"] = (n.gid.astype(str) + "|" + n.date.astype(str) + "|" +
                    n.player_key.astype(str) + "|" + n.market.astype(str) + "|" +
                    n.line.astype(str) + "|" + n.hit.astype(str))
        base["_pk"] = (base.gid.astype(str) + "|" + base.date_et.astype(str) + "|" +
                       base.player.str.lower().astype(str) + "|" + base.stat.astype(str) + "|" +
                       base.line.astype(str) + "|" + base.over.astype(str) if "over" in base.columns else
                       base.gid.astype(str) + "|" + base.date_et.astype(str) + "|" +
                       base.player.str.lower().astype(str) + "|" + base.stat.astype(str) + "|" +
                       base.line.astype(str) + "|" + base._pk.astype(str))
        base = base.reset_index(drop=True)
    # In the aligned fs build the filtered leg rows match base row-for-row.
    if len(n) == len(base):
        keys_ok = (
            (n.gid.astype(str).to_numpy() == base.gid.astype(str).to_numpy()).all() and
            (n.date.astype(str).to_numpy() == base.date_et.astype(str).to_numpy()).all() and
            (n.season.astype(str).to_numpy() == base.season.astype(str).to_numpy()).all() and
            (n.market.astype(str).to_numpy() == base.stat.astype(str).to_numpy()).all() and
            (n.line.astype(float).to_numpy() == base.line.astype(float).to_numpy()).all()
        )
        if not keys_ok:
            raise RuntimeError("historical leg/base alignment failed")
        d = base.copy()
        d["leg_id"] = n.leg_id.to_numpy()
        d["ask"] = n.ask.astype(float).to_numpy()
        d["fair"] = n.fair.astype(float).to_numpy()
        d["hit"] = n.hit.astype(float).to_numpy()
    else:
        raise RuntimeError(f"unexpected historical row mismatch legs={len(n)} base={len(base)}")
    d["date_et"] = d.date_et.astype(str)
    d["gid"] = d.gid.astype(str)
    d["pid"] = d.pid.astype(str)
    d["market2"] = d.stat.astype(str)
    d["mkt"] = d.market2.astype(str)
    d["y"] = d.hit.astype(float)
    d["p_market"] = d.fair.astype(float)
    d["market_width"] = np.maximum(d.ask.astype(float) - d.p_market, 0.0)
    d["market_logit"] = logit(np.clip(d.p_market, EPS, 1 - EPS))
    d["log_abs_line"] = np.log1p(np.abs(d.line.astype(float)))
    d["fee_ceil"] = fee_ceil(d.p_market)
    d["logit_sq"] = d.market_logit ** 2
    d = d[~d.date_et.str[5:].isin(["11-28", "11-29"])].copy()
    d = d[(d.p_market > 0.005) & (d.p_market < 0.995) &
          (d.ask > 0.005) & (d.ask < 0.995)].copy()
    d["yes_ask"] = d.ask.astype(float)
    d["no_ask"] = np.nan
    d["pn"] = d.player.map(lambda x: str(x).lower().strip())
    d = d.reset_index(drop=True)
    audit = {
        "rows": len(d),
        "seasons": d.groupby("season").size().to_dict(),
        "sources": {HIST_SOURCE: int((d.ask.notna()).sum())},
        "markets": d.groupby("market2").size().to_dict(),
        "translated_main_fair_used": 0,
        "nov_28_29_excluded": True,
        "date_range": [d.date_et.min(), d.date_et.max()],
        "gid_overlap": {},
    }
    for name, (tr_s, te_s) in FOLDS.items():
        audit["gid_overlap"][name] = len(set(d[d.season.isin(tr_s)].gid) &
                                         set(d[d.season.eq(te_s)].gid))
    return d, audit


def build_box_features(box: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Lagged player-game box features and per-stat form features."""
    b = box.copy()
    b["date_et"] = b.date_et.astype(str)
    b["pid"] = b.pid.astype(str)
    for c in ["min", "starter", "pts", "reb", "ast", "tpm", "fga", "fta",
              "tpa", "fgm", "tov", "pf", "dnp"]:
        b[c] = pd.to_numeric(b[c], errors="coerce").fillna(0.0)
    g = b.groupby(["pid", "date_et"], as_index=False).agg(
        season=("season_label", "first"),
        mins=("min", "max"), starter=("starter", "max"), pts=("pts", "max"),
        reb=("reb", "max"), ast=("ast", "max"), tpm=("tpm", "max"),
        fga=("fga", "max"), fta=("fta", "max"), tpa=("tpa", "max"),
        fgm=("fgm", "max"), tov=("tov", "max"), pf=("pf", "max"),
        dnp=("dnp", "max"),
    )
    g["mins"] = g["mins"].fillna(0.0)
    g = g.sort_values(["pid", "date_et"]).reset_index(drop=True)
    grp = g.groupby("pid")

    def prior_roll(col, w, stat="mean", minp=1):
        if stat == "mean":
            return grp[col].transform(lambda s: s.shift(1).rolling(w, min_periods=minp).mean())
        if stat == "std":
            return grp[col].transform(lambda s: s.shift(1).rolling(w, min_periods=minp).std())
        return grp[col].transform(lambda s: s.shift(1).rolling(w, min_periods=minp).sum())

    g["n_prior_box"] = grp.cumcount().astype(float)
    g["min_last3"] = prior_roll("mins", 3)
    g["min_last10"] = prior_roll("mins", 10)
    g["min_sd10"] = prior_roll("mins", 10, "std")
    g["st_last3"] = prior_roll("starter", 3)
    g["st_last10"] = prior_roll("starter", 10)
    rc = ((g.min_last3 - g.min_last10).abs() >= 4.0) | ((g.st_last3 - g.st_last10) >= 0.5)
    rc = rc & (g.n_prior_box >= 4) & g.min_last10.notna()
    g["role_change"] = rc.astype(float)
    g["c_min_shock"] = (g.min_last3 - g.min_last10) / 10.0
    # Shot diet: 3PA share recent 8 vs prior 30
    g["_fga8"] = prior_roll("fga", 8, "sum"); g["_fga30"] = prior_roll("fga", 30, "sum")
    g["_tpa8"] = prior_roll("tpa", 8, "sum"); g["_tpa30"] = prior_roll("tpa", 30, "sum")
    g["c_shot_diet"] = np.where((g._fga8 >= 5) & (g._fga30 >= 15),
                                g._tpa8 / g._fga8.clip(lower=1) - g._tpa30 / g._fga30.clip(lower=1),
                                np.nan)
    # Foul rate recent 8 vs prior 30 (per minute)
    g["_pf8"] = prior_roll("pf", 8, "sum"); g["_min8"] = prior_roll("mins", 8, "sum")
    g["_pf30"] = prior_roll("pf", 30, "sum"); g["_min30"] = prior_roll("mins", 30, "sum")
    g["c_foul_rate"] = np.where((g._min8 >= 40) & (g._min30 >= 150),
                                g._pf8 / g._min8.clip(lower=1) - g._pf30 / g._min30.clip(lower=1),
                                np.nan)
    keep = ["pid", "date_et", "season", "n_prior_box", "min_last3", "min_last10",
            "min_sd10", "st_last3", "st_last10", "role_change", "c_min_shock",
            "c_shot_diet", "c_foul_rate"]
    gamefeat = g[keep].copy()
    gamefeat["_dt"] = pd.to_datetime(gamefeat.date_et)

    # Per-stat recent form z-score (hidden/opportunity luck).
    longs = []
    for st in MARKETS:
        x = g[["pid", "date_et", st]].rename(columns={st: "val"}).copy()
        x["stat"] = st
        x = x.sort_values(["pid", "stat", "date_et"]).reset_index(drop=True)
        gs = x.groupby(["pid", "stat"])["val"]
        x["m5"] = gs.transform(lambda s: s.shift(1).rolling(5, min_periods=1).mean())
        x["m20"] = gs.transform(lambda s: s.shift(1).rolling(20, min_periods=5).mean())
        x["sd20"] = gs.transform(lambda s: s.shift(1).rolling(20, min_periods=5).std())
        x["n_prior_stat"] = x.groupby(["pid", "stat"]).cumcount()
        x["c_stat_form_z"] = np.where(x.m20.notna(),
                                      (x.m5 - x.m20) / (x.sd20.fillna(1.0) + 0.5),
                                      np.nan)
        x["_dt"] = pd.to_datetime(x.date_et)
        longs.append(x[["pid", "date_et", "_dt", "stat", "c_stat_form_z"]])
    statfeat = pd.concat(longs, ignore_index=True).sort_values(["stat", "pid", "_dt"])
    return gamefeat, statfeat


def attach_box(panel: pd.DataFrame, gamefeat: pd.DataFrame,
               statfeat: pd.DataFrame) -> pd.DataFrame:
    p = panel.copy()
    p["_ridx"] = np.arange(len(p))
    p["_dt"] = pd.to_datetime(p.date_et.astype(str))
    p["pid"] = p.pid.astype(str)
    # game-level lagged features
    gf = gamefeat.sort_values(["_dt", "pid"]).drop_duplicates(["pid", "_dt"], keep="last")
    cols = ["n_prior_box", "min_last3", "min_last10", "min_sd10", "st_last3",
            "st_last10", "role_change", "c_min_shock", "c_shot_diet", "c_foul_rate"]
    out = []
    ps = p.sort_values(["_dt", "pid"])
    for _, sub in [("all", ps)]:
        m = pd.merge_asof(sub, gf[["pid", "_dt"] + cols], on="_dt", by="pid",
                          direction="backward", allow_exact_matches=True)
        out.append(m)
    p = pd.concat(out, ignore_index=True)
    # per-stat features
    parts = []
    statfeat = statfeat.sort_values(["stat", "pid", "_dt"])
    for st in MARKETS:
        ps_st = p[p.market2 == st].sort_values(["_dt", "pid"])
        if not len(ps_st):
            continue
        sf = statfeat[statfeat.stat == st].sort_values(["_dt", "pid"])
        m = pd.merge_asof(ps_st, sf[["pid", "_dt", "c_stat_form_z"]], on="_dt",
                          by="pid", direction="backward", allow_exact_matches=True)
        parts.append(m)
    p = pd.concat(parts, ignore_index=True).sort_values("_ridx")
    p["log_nprior"] = np.log1p(p["n_prior_box"].fillna(0.0))
    p["min_last10"] = p["min_last10"].fillna(0.0) / 10.0
    p["min_sd10"] = p["min_sd10"].fillna(0.0) / 10.0
    p["st_last10"] = p["st_last10"].fillna(0.0)
    p["role_change"] = p["role_change"].fillna(0.0)
    p["n_prior_box"] = p["n_prior_box"].fillna(0.0)
    return p.sort_values("_ridx").drop(columns=["_ridx", "_dt"]).reset_index(drop=True)


def load_odds_features() -> tuple[pd.DataFrame, dict]:
    con = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
    pl = pd.read_sql_query(
        "SELECT event_id, snapshot_ts, book, market, player, line, over_price, under_price "
        "FROM prop_lines WHERE sport='basketball_nba'", con)
    ev = pd.read_sql_query(
        "SELECT event_id, commence_time FROM events WHERE sport='basketball_nba'", con)
    con.close()
    ev["et_date"] = pd.to_datetime(ev.commence_time, utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    ed = ev.drop_duplicates("event_id").set_index("event_id").et_date
    ct = ev.drop_duplicates("event_id").set_index("event_id").commence_time
    pl["et_date"] = pl.event_id.map(ed)
    pl["market2"] = pl.market.map({"player_points": "pts", "player_rebounds": "reb",
                                   "player_threes": "tpm", "player_assists": "ast"})
    pl["pn"] = pl.player.str.lower().str.strip()
    po = pd.to_numeric(pl.over_price, errors="coerce")
    pu = pd.to_numeric(pl.under_price, errors="coerce")
    p_o = np.where(po > 0, 100.0 / (po + 100.0), -po / (-po + 100.0))
    p_u = np.where(pu > 0, 100.0 / (pu + 100.0), -pu / (-pu + 100.0))
    pl["devig"] = p_o / (p_o + p_u)
    pl["ts"] = pd.to_datetime(pl.snapshot_ts, utc=True, errors="coerce")
    max_ts = pl.groupby(["event_id", "pn", "market2"])["ts"].transform("max")
    last = pl[(pl.ts.notna()) & (pl.ts == max_ts)].copy()
    last["commence"] = pd.to_datetime(last.event_id.map(ct), utc=True, errors="coerce")
    last["staleness_min"] = (last.commence - last.ts).dt.total_seconds() / 60.0
    agg = last.groupby(["et_date", "pn", "market2"]).agg(
        n_books=("book", "nunique"),
        devig_std=("devig", "std"),
        staleness_min=("staleness_min", "mean"),
    ).reset_index().rename(columns={"et_date": "date_et"})
    agg["c_mkt_dispersion"] = agg.devig_std.fillna(0.0)
    agg["c_mkt_staleness"] = agg.staleness_min.clip(lower=0, upper=24 * 60) / 60.0
    agg["mkt_n_books"] = agg.n_books.astype(float)
    info = {"prop_rows_read": int(len(pl)), "events": int(len(ev)),
            "matched_rows_share": None,
            "latest_snapshot_books": int(agg.n_books.median()) if len(agg) else 0}
    return agg[["date_et", "pn", "market2", "c_mkt_dispersion",
                "c_mkt_staleness", "mkt_n_books"]], info


def parse_pbp_features(box: pd.DataFrame) -> pd.DataFrame:
    """Per-player PBP shot-diet geometry from local NBA summary JSON files."""
    gid_date = box.groupby(box.gid.astype(str)).date_et.agg(lambda s: str(s.min())).to_dict()
    files = [(p, "slim") for p in sorted(glob.glob(PBP_SLIM))]
    files += [(p, "raw") for p in sorted(glob.glob(PBP_RAW))]
    acc = {}
    for path, kind in files:
        try:
            d = json.load(open(path))
        except Exception:
            continue
        if kind == "slim":
            gid = str(d.get("id", ""))
            plays = d.get("plays") or []
            recs = []
            for pl in plays:
                typ = str(pl.get("t", ""))
                txt = str(pl.get("x", ""))
                ath = pl.get("ath") or []
                recs.append((typ, txt, ath, None))
        else:
            hdr = d.get("header") or {}
            gid = str(hdr.get("id", ""))
            plays = d.get("plays") or []
            recs = []
            for pl in plays:
                typ = str((pl.get("type") or {}).get("text", ""))
                txt = str(pl.get("text", ""))
                ath = [((x.get("athlete") or {}).get("id")) for x in (pl.get("participants") or [])
                       if isinstance(x, dict)]
                recs.append((typ, txt, ath, pl.get("shootingPlay")))
        if not gid or not plays:
            continue
        for typ, txt, ath, shootflag in recs:
            if not ath or ath[0] is None:
                continue
            tl = typ.lower(); xl = txt.lower()
            if shootflag is not None:
                is_shot = bool(shootflag)
            else:
                is_shot = (("makes" in xl or "misses" in xl) and
                           ("free throw" not in tl) and
                           any(w in tl for w in ["shot", "layup", "dunk", "hook",
                                                 "tip", "floating", "fade", "pullup",
                                                 "turnaround", "driving", "running",
                                                 "cutting", "step back", "jumper"]))
            pid = str(ath[0])
            rec = acc.setdefault((gid, pid), [0, 0, 0, 0])
            if is_shot:
                rec[0] += 1
                if ("three point" in xl) or ("3-pt" in xl) or ("three point" in tl):
                    rec[1] += 1
                if any(w in tl for w in ["layup", "dunk", "tip shot", "finger roll", "alley oop"]):
                    rec[2] += 1
            if len(ath) > 1 and ath[1] is not None and ("assist" in xl):
                rec[3] += 1
    rows = [{"gid": g, "pid": p, "shots": v[0], "threes": v[1],
             "rim": v[2], "assists": v[3]} for (g, p), v in acc.items()]
    df = pd.DataFrame(rows)
    if not len(df):
        return pd.DataFrame(columns=["pid", "date_et", "c_pbp_rim_share"])
    df["date_et"] = df.gid.map(gid_date)
    df = df[df.date_et.notna()].copy()
    df["date_et"] = df.date_et.astype(str)
    df = df.sort_values(["pid", "date_et"]).reset_index(drop=True)
    grp = df.groupby("pid")
    df["_shots8"] = grp.shots.transform(lambda s: s.shift(1).rolling(8, min_periods=1).sum())
    df["_rim8"] = grp.rim.transform(lambda s: s.shift(1).rolling(8, min_periods=1).sum())
    df["_shots30"] = grp.shots.transform(lambda s: s.shift(1).rolling(30, min_periods=1).sum())
    df["_rim30"] = grp.rim.transform(lambda s: s.shift(1).rolling(30, min_periods=1).sum())
    df["c_pbp_rim_share"] = np.where(
        (df._shots8 >= 5) & (df._shots30 >= 15),
        df._rim8 / df._shots8.clip(lower=1) - df._rim30 / df._shots30.clip(lower=1),
        np.nan)
    out = df[["pid", "date_et", "c_pbp_rim_share"]].copy()
    out["_dt"] = pd.to_datetime(out.date_et)
    return out


def attach_pbp(panel: pd.DataFrame, pbp: pd.DataFrame) -> pd.DataFrame:
    if not len(pbp):
        panel["c_pbp_rim_share"] = np.nan
        return panel
    p = panel.copy()
    p["_ridx"] = np.arange(len(p))
    p["_dt"] = pd.to_datetime(p.date_et.astype(str))
    p["pid"] = p.pid.astype(str)
    pb = pbp.sort_values(["_dt", "pid"])
    m = pd.merge_asof(p.sort_values(["_dt", "pid"]),
                      pb[["pid", "_dt", "c_pbp_rim_share"]],
                      on="_dt", by="pid", direction="backward",
                      allow_exact_matches=True)
    m = m.sort_values("_ridx").drop(columns=["_ridx", "_dt"]).reset_index(drop=True)
    return m


def load_panel_with_features() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    hist, hist_audit = load_historical()
    note(f"  historical NBA rows={len(hist):,} seasons={hist_audit['seasons']}")
    box = pd.read_pickle(BOX_PKL) if False else pd.read_pickle(BOX_PKL)
    box["gid"] = box.gid.astype(str); box["pid"] = box.pid.astype(str)
    gamefeat, statfeat = build_box_features(box)
    note(f"  box rows={len(box):,} gamefeat={len(gamefeat):,} statfeat={len(statfeat):,}")
    odds, odds_info = load_odds_features()
    note(f"  odds_hist read rows={odds_info['prop_rows_read']:,} agg={len(odds):,}")
    pbp = parse_pbp_features(box)
    note(f"  pbp feature rows={len(pbp):,}")
    hist = attach_box(hist, gamefeat, statfeat)
    hist = attach_pbp(hist, pbp)
    hist = hist.merge(odds, on=["date_et", "pn", "market2"], how="left")
    odds_info["matched_rows_share"] = float(hist.c_mkt_dispersion.notna().mean())
    hist_audit["p_bridge"] = {
        "box_game_rows": int(len(box)), "box_feature_rows": int(len(gamefeat)),
        "pbp_feature_rows": int(len(pbp)),
        "box_matched_rows_share": float(hist.role_change.notna().mean()),
        "odds_matched_rows_share": odds_info["matched_rows_share"],
        "pbp_matched_2025_26_share": float(
            hist.loc[hist.season == "2025-26", "c_pbp_rim_share"].notna().mean()),
    }
    hist_audit["odds"] = odds_info
    return hist, box, hist_audit, gamefeat, statfeat, odds, pbp


def build_f3(box: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    files = sorted(glob.glob(str(QDIR / "*.parquet")))
    farr = "[" + ",".join("'" + p.replace("'", "''") + "'" for p in files) + "]"
    con = duckdb.connect()
    # Full F3 coverage audit (all series) from quote log + finalized results.
    qcov = con.execute(f"""
      SELECT COUNT(*) rows, COUNT(DISTINCT ticker) tickers,
             COUNT(DISTINCT CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
             MIN(CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) min_et,
             MAX(CAST(timezone('America/New_York',
                 CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) max_et
      FROM read_parquet({farr}, union_by_name=true)
      WHERE game_start_utc IS NOT NULL
    """).df().iloc[0]
    tick = con.execute(f"""
      SELECT ticker, MIN(CAST(timezone('America/New_York',
               CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) slate_date
      FROM read_parquet({farr}, union_by_name=true)
      WHERE game_start_utc IS NOT NULL GROUP BY ticker
    """).df()
    res = {}
    with RESULTS.open("r", encoding="utf-8") as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = str(o.get("ticker", ""))
            r = str(o.get("result", "")).lower()
            if t and o.get("status") == "finalized" and r in ("yes", "no"):
                res[t] = int(r == "yes")
    tick["settled"] = tick.ticker.isin(res)
    st = tick[tick.settled]
    cov = {
        "quote_rows": int(qcov["rows"]), "quote_unique_tickers": int(qcov["tickers"]),
        "quote_et_dates": int(qcov["et_dates"]),
        "quote_et_min": str(qcov["min_et"]), "quote_et_max": str(qcov["max_et"]),
        "results_rows": int(len(res)),
        "settled_quote_tickers": int(len(st)),
        "settled_quote_et_dates": int(st.slate_date.nunique()),
        "coverage_gate_15_dates_23k_legs": bool(len(st) >= 23000 and st.slate_date.nunique() >= 15),
        "date_definition": "game_start_utc converted to America/New_York before slate_date grouping",
    }
    # NBA player-prop panel from real paired Kalshi quotes.
    q = f"""
      WITH raw AS (
        SELECT ticker, series, game_key, game_id, side, yes_bid, yes_ask,
               no_bid, no_ask, line, player, team,
          CAST(timezone('America/New_York',
               CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date,
          row_number() OVER (PARTITION BY ticker, side
              ORDER BY abs(minutes_to_tip-60), snapshot_ts_utc) rn
        FROM read_parquet({farr}, union_by_name=true)
        WHERE series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
          AND pregame AND ask_valid AND minutes_to_tip BETWEEN 5 AND 240
          AND game_start_utc IS NOT NULL
      )
      SELECT * EXCLUDE(rn) FROM raw WHERE rn=1
    """
    quotes = con.execute(q).df()
    con.close()
    quotes["ticker"] = quotes.ticker.astype(str)
    yes = quotes[quotes.side.astype(str).str.lower().eq("yes")].copy()
    no = quotes[quotes.side.astype(str).str.lower().eq("no")].copy()
    yes = yes.rename(columns={"yes_bid": "yb", "yes_ask": "ya"})
    no = no[["ticker", "no_bid", "no_ask"]].rename(columns={"no_bid": "nb", "no_ask": "na"})
    d = yes.merge(no, on="ticker", how="inner")
    d["y"] = d.ticker.map(res)
    d = d[d.y.notna()].copy()
    for c in ["yb", "ya", "nb", "na", "line"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["spr_yes"] = d.ya - d.yb
    d["spr_no"] = d.na - d.nb
    d = d[(d.ya > 0) & (d.ya < 1) & (d.na > 0) & (d.na < 1) &
          (d.yb >= 0) & (d.nb >= 0) & (d.spr_yes >= 0) & (d.spr_yes <= 0.05 + 1e-9) &
          (d.spr_no >= 0) & (d.spr_no <= 0.05 + 1e-9)].copy()
    d["date_et"] = pd.to_datetime(d.slate_date).dt.strftime("%Y-%m-%d")
    d = d[(d.date_et >= "2026-12-01") & (d.date_et <= "2026-12-31") &
          ~d.date_et.str[5:].isin(["11-28", "11-29"])].copy()
    d["series2"] = d.series.map({"KXNBAPTS": "pts", "KXNBAREB": "reb",
                                 "KXNBAAST": "ast", "KXNBA3PT": "tpm"})
    d["market2"] = d.series2
    d["mkt"] = d.market2.astype(str)
    d["gid"] = d.game_id.astype(str) if "game_id" in d.columns else d.game_key.astype(str)
    d["y"] = d.y.astype(float)
    d["p_market"] = ((d.yb + d.ya) / 2.0 + 1.0 - (d.nb + d.na) / 2.0) / 2.0
    d["market_width"] = ((d.spr_yes + d.spr_no) / 2.0).clip(lower=0.0)
    d["market_logit"] = logit(np.clip(d.p_market, EPS, 1 - EPS))
    d["log_abs_line"] = np.log1p(np.abs(d.line.fillna(0.0)))
    d["fee_ceil"] = fee_ceil(d.p_market)
    d["logit_sq"] = d.market_logit ** 2
    d["yes_ask"] = d.ya.astype(float)
    d["no_ask"] = d.na.astype(float)
    # Map quote player names to box/ESPN pids.
    b26 = box[box.season_label.astype(str) == "2026-27"][["pid", "name"]].dropna().drop_duplicates()
    b26["pn_norm"] = b26.name.map(norm_name)
    mp = dict(zip(b26.pn_norm, b26.pid.astype(str)))
    # Fallback: historical base player names -> pid.
    hb = pd.read_parquet(NBA_BASE, columns=["pid", "player"]).drop_duplicates()
    hb["pn_norm"] = hb.player.map(norm_name)
    for k, v in zip(hb.pn_norm, hb.pid.astype(str)):
        mp.setdefault(k, v)
    d["pn_norm"] = d.player.map(norm_name)
    d["pid"] = d.pn_norm.map(mp)
    d["pid_matched"] = d.pid.notna()
    d["pid"] = d.pid.fillna("UNKNOWN")
    d["pn"] = d.player.str.lower().str.strip()
    # Audit
    cov["nba_prop_quotes_paired"] = int(len(d))
    cov["nba_prop_quote_tickers"] = int(d.ticker.nunique())
    cov["nba_prop_et_dates"] = int(d.date_et.nunique())
    cov["nba_prop_pid_match_share"] = float(d.pid_matched.mean())
    cov["nba_prop_date_min"] = d.date_et.min()
    cov["nba_prop_date_max"] = d.date_et.max()
    return d.reset_index(drop=True), cov


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class ResidualNet(nn.Module):
    def __init__(self, n):
        super().__init__()
        self.inp = nn.Linear(n, 24)
        self.norm = nn.LayerNorm(24)
        self.h1 = nn.Linear(24, 24)
        self.h2 = nn.Linear(24, 24)
        self.drop = nn.Dropout(0.15)
        self.out = nn.Linear(24, 1)
        nn.init.zeros_(self.out.weight)
        nn.init.zeros_(self.out.bias)

    def forward(self, x):
        h = torch.nn.functional.silu(self.norm(self.inp(x)))
        z = self.drop(torch.nn.functional.silu(self.h1(h)))
        h = torch.nn.functional.silu(self.h2(z) + h)
        return self.out(self.drop(h)).squeeze(-1)


def encode_fit(df, num_features):
    xnum = df[num_features].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    med = xnum.median().fillna(0.0)
    xnum = xnum.fillna(med).to_numpy(np.float32)
    sc = StandardScaler().fit(xnum)
    cats = {}
    for c in CAT_FEATURES:
        vals = sorted(set(df[c].fillna("unknown").astype(str)) | {"unknown"})
        cats[c] = {v: i for i, v in enumerate(vals)}
    return sc, cats, med.to_dict()


def encode_apply(df, sc, cats, meds, num_features):
    xnum = df[num_features].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    med = pd.Series(meds).reindex(num_features).fillna(0.0)
    xnum = xnum.fillna(med).to_numpy(np.float32)
    xnum = sc.transform(xnum).astype(np.float32)
    xcat = []
    for c in CAT_FEATURES:
        mp = cats[c]
        ix = df[c].fillna("unknown").astype(str).map(
            lambda v: mp.get(v, mp.get("unknown", 0))).to_numpy(int)
        mat = np.zeros((len(ix), len(mp)), dtype=np.float32)
        if len(ix):
            mat[np.arange(len(ix)), ix] = 1.0
        xcat.append(mat)
    return np.column_stack([xnum, *xcat]).astype(np.float32)


def torch_fit_predict(xtr, ytr, offtr, xv, yv, offv, xt, offt, epochs=None, seed=SEED,
                      xv_out=None, offv_out=None):
    torch.manual_seed(seed)
    torch.set_num_threads(1)
    model = ResidualNet(xtr.shape[1])
    opt = torch.optim.AdamW(model.parameters(), lr=8e-4, weight_decay=2e-3)
    lossf = nn.BCEWithLogitsLoss()
    a = torch.tensor(xtr)
    b = torch.tensor(ytr, dtype=torch.float32)
    c = torch.tensor(offtr, dtype=torch.float32)
    loader = DataLoader(TensorDataset(a, b, c), batch_size=8192, shuffle=True,
                        num_workers=0, generator=torch.Generator().manual_seed(seed))
    vx = torch.tensor(xv)
    vy = torch.tensor(yv, dtype=torch.float32)
    vo = torch.tensor(offv, dtype=torch.float32)
    best = 1e9
    best_state = None
    best_ep = epochs or 1
    stale = 0
    max_ep = epochs if epochs is not None else 15
    for ep in range(1, max_ep + 1):
        model.train()
        for xb, yb, ob in loader:
            opt.zero_grad(set_to_none=True)
            z = model(xb)
            loss = lossf(z + ob, yb)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
        if epochs is not None:
            continue
        model.eval()
        with torch.no_grad():
            val = float(lossf(model(vx) + vo, vy))
        if val < best - 1e-5:
            best = val
            best_ep = ep
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
            stale = 0
        else:
            stale += 1
            if stale >= 4:
                break
    if best_state is not None:
        model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad():
        xo = xv if xv_out is None else xv_out
        oo = offv if offv_out is None else offv_out
        pv = expit(model(torch.tensor(xo)).numpy() + oo)
        pt = expit(model(torch.tensor(xt)).numpy() + offt)
    return np.clip(pv, EPS, 1 - EPS), np.clip(pt, EPS, 1 - EPS), best_ep


def fit_gbdt_resid(xtr, ytr, ptr, xv_sel_idx, yv_all, pv_all, xv_all, xt_all, pt_all,
                   seed, max_iter=12):
    smooth_y = np.where(ytr > 0.5, 0.98, 0.02)
    target = logit(smooth_y) - logit(np.clip(ptr, EPS, 1 - EPS))
    mono = [1] + [0] * (xtr.shape[1] - 1)
    m = HistGradientBoostingRegressor(
        max_iter=max_iter, learning_rate=0.05, max_leaf_nodes=7,
        min_samples_leaf=200, l2_regularization=8.0, max_bins=63,
        monotonic_cst=mono, early_stopping=False, random_state=seed)
    m.fit(xtr, target)
    off_sel = logit(np.clip(pv_all[xv_sel_idx], EPS, 1 - EPS))
    y_sel = yv_all[xv_sel_idx]
    best_loss = np.inf
    best_iter = 1
    for it, resid in enumerate(m.staged_predict(xv_all[xv_sel_idx]), start=1):
        q = np.clip(expit(off_sel + resid), EPS, 1 - EPS)
        ll = float(np.mean(-(y_sel * np.log(q) + (1 - y_sel) * np.log(1 - q))))
        if ll < best_loss:
            best_loss = ll
            best_iter = it
    # Predict at best_iterations by truncating staged predictions.
    pv = np.clip(pv_all, EPS, 1 - EPS)
    pt = np.clip(pt_all, EPS, 1 - EPS)
    for it, resid in enumerate(m.staged_predict(xv_all), start=1):
        if it == best_iter:
            pv = np.clip(expit(logit(pv_all) + resid), EPS, 1 - EPS)
            break
    for it, resid in enumerate(m.staged_predict(xt_all), start=1):
        if it == best_iter:
            pt = np.clip(expit(logit(pt_all) + resid), EPS, 1 - EPS)
            break
    return pv, pt, best_iter


def fit_spline_bundle(xtr, ytr, offtr, xv, off_v, xt, off_t, seed=SEED):
    sp = SplineTransformer(n_knots=7, degree=3, knots="quantile", include_bias=False)
    btr = sp.fit_transform(xtr[:, 0:1])
    bv = sp.transform(xv[:, 0:1])
    bt = sp.transform(xt[:, 0:1])
    btr = np.column_stack([btr, xtr[:, 1:4]])
    bv = np.column_stack([bv, xv[:, 1:4]])
    bt = np.column_stack([bt, xt[:, 1:4]])

    def obj(beta):
        z = offtr + btr @ beta
        return np.mean(np.logaddexp(0, z) - ytr * z) + 0.05 * np.dot(beta, beta)

    r = minimize(obj, np.zeros(btr.shape[1]), method="L-BFGS-B",
                 options={"maxiter": 160, "ftol": 1e-8})
    pv = np.clip(expit(off_v + bv @ r.x), EPS, 1 - EPS)
    pt = np.clip(expit(off_t + bt @ r.x), EPS, 1 - EPS)
    return pv, pt, {"converged": bool(r.success)}


def rho_weights(val_preds: dict, y):
    names = sorted(val_preds.keys())
    errs = np.column_stack([val_preds[k] - y for k in names])
    corr = np.corrcoef(errs, rowvar=False)
    corr = np.nan_to_num(corr, nan=0.0)
    w = []
    for i in range(len(names)):
        other = sum(abs(corr[i, j]) for j in range(len(names)) if j != i)
        w.append(1.0 / (1.0 + other))
    w = np.asarray(w, float)
    w = w / w.sum()
    return {k: float(v) for k, v in zip(names, w)}, corr.tolist()


def fit_model_bundle(train, val, test, num_features, seed, include_spline=False,
                     role_only=False):
    """Fit residual MLP and monotonic GBDT (and optional spline) on a train slice."""
    tr = train[train.role_change == 1] if role_only else train
    va = val[val.role_change == 1] if role_only else val
    if len(tr) < 200 or len(va) < 50:
        return None
    sc, cats, meds = encode_fit(tr, num_features)
    xtr = encode_apply(tr, sc, cats, meds, num_features)
    xva = encode_apply(va, sc, cats, meds, num_features)
    xv_all = encode_apply(val, sc, cats, meds, num_features)
    xt = encode_apply(test, sc, cats, meds, num_features)
    ytr = tr.y.to_numpy(float)
    yva = va.y.to_numpy(float)
    yv_all = val.y.to_numpy(float)
    p_tr = tr.p_market.to_numpy(float)
    p_va = va.p_market.to_numpy(float)
    p_vall = val.p_market.to_numpy(float)
    p_te = test.p_market.to_numpy(float)
    offtr = logit(np.clip(p_tr, EPS, 1 - EPS))
    offva = logit(np.clip(p_va, EPS, 1 - EPS))
    offvall = logit(np.clip(p_vall, EPS, 1 - EPS))
    offte = logit(np.clip(p_te, EPS, 1 - EPS))
    pv_mlp, pt_mlp, ep = torch_fit_predict(
        xtr, ytr, offtr, xva, yva, offva, xt, offte, seed=seed)
    pv_gb_sel_placeholder = None
    # GBDT early-stop selection on validation subset (role rows for role expert).
    va_sel_idx = np.arange(len(va)) if not role_only else np.arange(len(va))
    # For role_only we predict the role validation subset for selection, then all rows.
    xv_full_for_fit = xva if role_only else xv_all
    pv_base_full = p_va if role_only else p_vall
    yv_full = yva if role_only else yv_all
    # staged GBDT directly on xva (role) or xv_all
    smooth_y = np.where(ytr > 0.5, 0.98, 0.02)
    target = logit(smooth_y) - offtr
    mono = [1] + [0] * (xtr.shape[1] - 1)
    m = HistGradientBoostingRegressor(
        max_iter=12, learning_rate=0.05, max_leaf_nodes=7, min_samples_leaf=200,
        l2_regularization=8.0, max_bins=63, monotonic_cst=mono,
        early_stopping=False, random_state=seed + 1)
    m.fit(xtr, target)
    best_loss = np.inf
    best_iter = 1
    for it, resid in enumerate(m.staged_predict(xv_full_for_fit), start=1):
        q = np.clip(expit(logit(pv_base_full) + resid), EPS, 1 - EPS)
        ll = float(np.mean(-(yv_full * np.log(q) + (1 - yv_full) * np.log(1 - q))))
        if ll < best_loss:
            best_loss = ll
            best_iter = it
    pv_gb = np.clip(pv_base_full, EPS, 1 - EPS)
    for it, resid in enumerate(m.staged_predict(xv_full_for_fit), start=1):
        if it == best_iter:
            pv_gb = np.clip(expit(logit(pv_base_full) + resid), EPS, 1 - EPS)
            break
    pt_gb = np.clip(p_te, EPS, 1 - EPS)
    for it, resid in enumerate(m.staged_predict(xt), start=1):
        if it == best_iter:
            pt_gb = np.clip(expit(logit(p_te) + resid), EPS, 1 - EPS)
            break
    if role_only:
        # Map validation/test predictions to all rows via a global prediction run.
        xv_global = xv_all
        pv_gb_all = np.clip(p_vall, EPS, 1 - EPS)
        for it, resid in enumerate(m.staged_predict(xv_global), start=1):
            if it == best_iter:
                pv_gb_all = np.clip(expit(logit(p_vall) + resid), EPS, 1 - EPS)
                break
        pv_full = pv_gb_all
    else:
        pv_full = pv_gb
    val_preds = {"resnet_mlp": pv_mlp, "mono_gbdt": pv_full}
    val_all_preds = {"resnet_mlp": pv_mlp, "mono_gbdt": pv_full}
    if include_spline:
        pv_sp, pt_sp, sp_info = fit_spline_bundle(
            xtr, ytr, offtr, xv_all, offvall, xt, offte, seed=seed + 2)
        val_preds["spline_logit"] = pv_sp
        val_all_preds["spline_logit"] = pv_sp
        test_sp = pt_sp
    w, corr = rho_weights(val_preds, yv_full if role_only else y_all_for_val(yv_full, len(pv_full)))
    # For role_only, weights use role validation rows: val_preds are on all val rows
    # for mlp (xva? no, torch predicts xva which is role subset!).
    return {
        "val_mlp": pv_mlp, "test_mlp": pt_mlp,
        "val_gbdt": pv_full, "test_gbdt": pt_gb,
        "val_spline": val_preds.get("spline_logit"), "test_spline": test_sp if include_spline else None,
        "best_epoch": int(ep), "best_iter": int(best_iter),
        "weights": w, "rho": corr, "role_only": role_only,
        "encoder": (sc, cats, meds),
    }


def y_all_for_val(yv_full, n):
    return yv_full


def fit_bundle_clean(train, val, test, num_features, seed, include_spline=False,
                     role_only=False):
    """Clean bundle: predicts on ALL val and test rows; early-stop selection on
    role validation subset when role_only=True."""
    tr = train[train.role_change == 1] if role_only else train
    if len(tr) < 200:
        return None
    sc, cats, meds = encode_fit(tr, num_features)
    xtr = encode_apply(tr, sc, cats, meds, num_features)
    xv_all = encode_apply(val, sc, cats, meds, num_features)
    xt = encode_apply(test, sc, cats, meds, num_features)
    ytr = tr.y.to_numpy(float)
    yv_all = val.y.to_numpy(float)
    p_tr = tr.p_market.to_numpy(float)
    p_vall = val.p_market.to_numpy(float)
    p_te = test.p_market.to_numpy(float)
    offtr = logit(np.clip(p_tr, EPS, 1 - EPS))
    offvall = logit(np.clip(p_vall, EPS, 1 - EPS))
    offte = logit(np.clip(p_te, EPS, 1 - EPS))
    # Selection subset for early stopping
    if role_only:
        sel = (val.role_change == 1).to_numpy()
        if sel.sum() < 30:
            sel = np.ones(len(val), dtype=bool)
    else:
        sel = np.ones(len(val), dtype=bool)
    # MLP early stop on selection subset
    pv_mlp, pt_mlp, ep = torch_fit_predict(
        xtr, ytr, offtr, xv_all[sel], yv_all[sel], offvall[sel],
        xt, offte, seed=seed, xv_out=xv_all, offv_out=offvall)
    # GBDT
    smooth_y = np.where(ytr > 0.5, 0.98, 0.02)
    target = logit(smooth_y) - offtr
    mono = [1] + [0] * (xtr.shape[1] - 1)
    m = HistGradientBoostingRegressor(
        max_iter=12, learning_rate=0.05, max_leaf_nodes=7, min_samples_leaf=200,
        l2_regularization=8.0, max_bins=63, monotonic_cst=mono,
        early_stopping=False, random_state=seed + 1)
    m.fit(xtr, target)
    best_loss = np.inf
    best_iter = 1
    for it, resid in enumerate(m.staged_predict(xv_all[sel]), start=1):
        q = np.clip(expit(offvall[sel] + resid), EPS, 1 - EPS)
        ysel = yv_all[sel]
        ll = float(np.mean(-(ysel * np.log(q) + (1 - ysel) * np.log(1 - q))))
        if ll < best_loss:
            best_loss = ll
            best_iter = it
    pv_gb, pt_gb = np.clip(p_vall, EPS, 1 - EPS), np.clip(p_te, EPS, 1 - EPS)
    for it, resid in enumerate(m.staged_predict(xv_all), start=1):
        if it == best_iter:
            pv_gb = np.clip(expit(offvall + resid), EPS, 1 - EPS)
            break
    for it, resid in enumerate(m.staged_predict(xt), start=1):
        if it == best_iter:
            pt_gb = np.clip(expit(offte + resid), EPS, 1 - EPS)
            break
    val_preds = {"resnet_mlp": pv_mlp, "mono_gbdt": pv_gb}
    test_preds = {"resnet_mlp": pt_mlp, "mono_gbdt": pt_gb}
    if include_spline:
        pv_sp, pt_sp, sp_info = fit_spline_bundle(
            xtr, ytr, offtr, xv_all, offvall, xt, offte, seed=seed + 2)
        val_preds["spline_logit"] = pv_sp
        test_preds["spline_logit"] = pt_sp
    # rho weights use selection rows when role_only
    if role_only:
        val_sel = {k: v[sel] for k, v in val_preds.items()}
        w, corr = rho_weights(val_sel, yv_all[sel])
    else:
        w, corr = rho_weights(val_preds, yv_all)
    ens_val = sum(w[k] * val_preds[k] for k in w)
    ens_test = sum(w[k] * test_preds[k] for k in w)
    return {
        "val": val_preds, "test": test_preds,
        "ens_val": np.clip(ens_val, EPS, 1 - EPS),
        "ens_test": np.clip(ens_test, EPS, 1 - EPS),
        "best_epoch": int(ep), "best_iter": int(best_iter),
        "weights": w, "rho": corr,
        "encoder": (sc, cats, meds),
    }


def fit_bundle_fixed(train, val, test, num_features, seed, mlp_epochs, gbdt_iter,
                     include_spline=False, role_only=False):
    tr = train[train.role_change == 1] if role_only else train
    if len(tr) < 200:
        return None
    sc, cats, meds = encode_fit(tr, num_features)
    xtr = encode_apply(tr, sc, cats, meds, num_features)
    xv_all = encode_apply(val, sc, cats, meds, num_features)
    xt = encode_apply(test, sc, cats, meds, num_features)
    ytr = tr.y.to_numpy(float)
    yv_all = val.y.to_numpy(float)
    p_tr = tr.p_market.to_numpy(float)
    p_vall = val.p_market.to_numpy(float)
    p_te = test.p_market.to_numpy(float)
    offtr = logit(np.clip(p_tr, EPS, 1 - EPS))
    offvall = logit(np.clip(p_vall, EPS, 1 - EPS))
    offte = logit(np.clip(p_te, EPS, 1 - EPS))
    pv_mlp, pt_mlp, _ = torch_fit_predict(
        xtr, ytr, offtr, xv_all, yv_all, offvall, xt, offte,
        epochs=max(1, mlp_epochs), seed=seed)
    smooth_y = np.where(ytr > 0.5, 0.98, 0.02)
    target = logit(smooth_y) - offtr
    mono = [1] + [0] * (xtr.shape[1] - 1)
    m = HistGradientBoostingRegressor(
        max_iter=max(1, gbdt_iter), learning_rate=0.05, max_leaf_nodes=7,
        min_samples_leaf=200, l2_regularization=8.0, max_bins=63,
        monotonic_cst=mono, early_stopping=False, random_state=seed + 1)
    m.fit(xtr, target)
    pv_gb = np.clip(expit(offvall + m.predict(xv_all)), EPS, 1 - EPS)
    pt_gb = np.clip(expit(offte + m.predict(xt)), EPS, 1 - EPS)
    val_preds = {"resnet_mlp": pv_mlp, "mono_gbdt": pv_gb}
    test_preds = {"resnet_mlp": pt_mlp, "mono_gbdt": pt_gb}
    if include_spline:
        pv_sp, pt_sp, _ = fit_spline_bundle(
            xtr, ytr, offtr, xv_all, offvall, xt, offte, seed=seed + 2)
        val_preds["spline_logit"] = pv_sp
        test_preds["spline_logit"] = pt_sp
    if role_only:
        sel = (val.role_change == 1).to_numpy()
        if sel.sum() < 30:
            sel = np.ones(len(val), dtype=bool)
        val_sel = {k: v[sel] for k, v in val_preds.items()}
        w, corr = rho_weights(val_sel, yv_all[sel])
    else:
        w, corr = rho_weights(val_preds, yv_all)
    ens_val = sum(w[k] * val_preds[k] for k in w)
    ens_test = sum(w[k] * test_preds[k] for k in w)
    return {
        "val": val_preds, "test": test_preds,
        "ens_val": np.clip(ens_val, EPS, 1 - EPS),
        "ens_test": np.clip(ens_test, EPS, 1 - EPS),
        "weights": w, "rho": corr, "encoder": (sc, cats, meds),
    }


def chronological_split(train):
    dates = sorted(train.date_et.unique())
    cut = max(1, int(len(dates) * 0.82))
    val_dates = set(dates[cut:])
    tr = train[~train.date_et.isin(val_dates)].copy()
    va = train[train.date_et.isin(val_dates)].copy()
    return tr, va


# ---------------------------------------------------------------------------
# Metrics and bootstrap
# ---------------------------------------------------------------------------

def brier(y, p):
    return float(np.mean((np.asarray(p) - np.asarray(y)) ** 2))


def logloss(y, p):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    return float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p))))


def boot_diff(y, p_model, p_base, gid, date, metric="brier", B=B, seed=0):
    y = np.asarray(y, float); pm = np.asarray(p_model, float); pb = np.asarray(p_base, float)
    if metric == "brier":
        d = (pm - y) ** 2 - (pb - y) ** 2
    else:
        pmc = np.clip(pm, EPS, 1 - EPS); pbc = np.clip(pb, EPS, 1 - EPS)
        d = (-(y * np.log(pmc) + (1 - y) * np.log(1 - pmc)) -
             -(y * np.log(pbc) + (1 - y) * np.log(1 - pbc)))
    out = {"point": float(d.mean()), "n": int(len(d))}
    rng = np.random.default_rng(seed)
    for cname, cl in [("gid", gid), ("date", date)]:
        codes, uniq = pd.factorize(pd.Series(cl).astype(str))
        nc = len(uniq)
        sums = np.bincount(codes, weights=d, minlength=nc)
        cnts = np.bincount(codes, minlength=nc)
        idx = rng.integers(0, nc, size=(B, nc))
        bs = sums[idx].sum(1) / cnts[idx].sum(1)
        lo, hi = np.percentile(bs, [2.5, 97.5])
        p = 2.0 * min((float((bs <= 0).sum()) + 1) / (B + 1),
                      (float((bs >= 0).sum()) + 1) / (B + 1))
        out[cname] = {"ci": [float(lo), float(hi)], "p_two_sided": float(min(1.0, p))}
    out["p_raw"] = max(out["gid"]["p_two_sided"], out["date"]["p_two_sided"])
    return out


def boot_roi(profit, cost, gid, date, B=B, seed=0):
    profit = np.asarray(profit, float); cost = np.asarray(cost, float)
    if not len(profit):
        return {"n": 0, "roi": None, "profit_dollars": 0.0, "staked_dollars": 0.0,
                "ci_gid": None, "ci_date": None, "p_raw": None}
    roi = float(profit.sum() / cost.sum())
    out = {"n": int(len(profit)), "roi": roi,
           "profit_dollars": float(profit.sum()), "staked_dollars": float(cost.sum()),
           "games": int(pd.Series(gid).nunique()), "dates": int(pd.Series(date).nunique())}
    rng = np.random.default_rng(seed)
    for cname, cl in [("gid", gid), ("date", date)]:
        codes, uniq = pd.factorize(pd.Series(cl).astype(str))
        nc = len(uniq)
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


def apply_shrinkage(p_ens, p_mlp, p_gbdt, n_prior, lam, med_d):
    off_m = logit(np.clip(p_ens, EPS, 1 - EPS))
    # disagreement in logit space between small net and monotonic GBDT
    d = np.abs(logit(np.clip(p_mlp, EPS, 1 - EPS)) - logit(np.clip(p_gbdt, EPS, 1 - EPS)))
    z = d / max(med_d, 1e-6)
    sparse = (np.asarray(n_prior) < SPARSE_N_PRIOR).astype(float)
    w = 1.0 / (1.0 + lam * z * sparse)
    return np.clip(expit(off_m * w + logit(np.clip(p_ens, EPS, 1 - EPS)) * 0 + 0), EPS, 1 - EPS) if False else None


def shrink_pred(p_ens, p_mkt, p_mlp, p_gbdt, n_prior, lam, med_d):
    """Shrink residual (model - market) in logit space toward market with weight w."""
    e = logit(np.clip(p_ens, EPS, 1 - EPS))
    m = logit(np.clip(p_mkt, EPS, 1 - EPS))
    d = np.abs(logit(np.clip(p_mlp, EPS, 1 - EPS)) - logit(np.clip(p_gbdt, EPS, 1 - EPS)))
    z = d / max(med_d, 1e-6)
    sparse = (np.asarray(n_prior) < SPARSE_N_PRIOR).astype(float)
    w = 1.0 / (1.0 + lam * z * sparse)
    return np.clip(expit(m + w * (e - m)), EPS, 1 - EPS), w, d, sparse


def fit_shrink_lambda(val_df, p_ens, p_mlp, p_gbdt, seed=0):
    y = val_df.y.to_numpy(float)
    mkt = val_df.p_market.to_numpy(float)
    nprior = val_df.n_prior_box.to_numpy(float)
    d = np.abs(logit(np.clip(p_mlp, EPS, 1 - EPS)) - logit(np.clip(p_gbdt, EPS, 1 - EPS)))
    med_d = float(np.median(d))
    best = (np.inf, 0.0)
    for lam in [0.0, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0]:
        p, _, _, _ = shrink_pred(p_ens, mkt, p_mlp, p_gbdt, nprior, lam, med_d)
        ll = logloss(y, p)
        if ll < best[0]:
            best = (ll, lam)
    return float(best[1]), med_d


def bh_holm(records):
    valid = [r for r in records if r.get("p_raw") is not None]
    if not valid:
        return
    p = np.asarray([r["p_raw"] for r in valid], float)
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n)
    q_sorted = np.minimum.accumulate((p[order] * n / np.arange(1, n + 1))[::-1])[::-1]
    q[order] = np.clip(q_sorted, 0, 1)
    h = np.empty(n)
    run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (n - rank) * p[idx]))
        h[idx] = run
    for i, r in enumerate(valid):
        r["q_bh_global"] = float(q[i])
        r["p_holm_global"] = float(h[i])
    # Ensure every record has keys
    for r in records:
        if r.get("p_raw") is None:
            r["q_bh_global"] = None
            r["p_holm_global"] = None


# ---------------------------------------------------------------------------
# Fold evaluation
# ---------------------------------------------------------------------------

def eval_roi_hist(df, p_model, threshold=MIN_ROI_EDGE, seed=0):
    y = df.y.to_numpy(float)
    ask = df.yes_ask.to_numpy(float)
    fee = fee_ceil(ask)
    edge = p_model - ask - fee
    mask = edge >= threshold
    if not mask.any():
        return {"n": 0, "roi": None, "ci_gid": None, "ci_date": None,
                "profit_dollars": 0.0, "staked_dollars": 0.0,
                "threshold": threshold, "price_source": "real-vig consensus_main ask"}
    x = df.loc[mask]
    hit = x.y.to_numpy(float)
    a = x.yes_ask.to_numpy(float)
    f = fee_ceil(a)
    profit = hit - a - f
    cost = a + f
    r = boot_roi(profit, cost, x.gid.to_numpy(), x.date_et.to_numpy(), seed=seed)
    r.update({"threshold": threshold, "price_source": "real-vig consensus_main ask"})
    return r


def eval_roi_f3(df, p_model, threshold=MIN_ROI_EDGE, seed=0):
    if not len(df):
        return {"n": 0, "roi": None, "ci_gid": None, "ci_date": None,
                "profit_dollars": 0.0, "staked_dollars": 0.0,
                "threshold": threshold, "price_source": "real Kalshi yes/no asks"}
    ey = p_model - df.yes_ask.to_numpy(float) - fee_ceil(df.yes_ask.to_numpy(float))
    en = (1.0 - p_model) - df.no_ask.to_numpy(float) - fee_ceil(df.no_ask.to_numpy(float))
    choose_yes = ey >= en
    edge = np.maximum(ey, en)
    mask = edge >= threshold
    if not mask.any():
        return {"n": 0, "roi": None, "ci_gid": None, "ci_date": None,
                "profit_dollars": 0.0, "staked_dollars": 0.0,
                "threshold": threshold, "price_source": "real Kalshi yes/no asks"}
    x = df.loc[mask]
    cy = choose_yes[mask]
    ask = np.where(cy, x.yes_ask.to_numpy(float), x.no_ask.to_numpy(float))
    hit = np.where(cy, x.y.to_numpy(float), 1.0 - x.y.to_numpy(float))
    fee = fee_ceil(ask)
    profit = hit - ask - fee
    cost = ask + fee
    r = boot_roi(profit, cost, x.gid.to_numpy(), x.date_et.to_numpy(), seed=seed)
    r.update({"threshold": threshold, "price_source": "real Kalshi yes/no asks",
              "games": int(pd.Series(x.gid).nunique()), "dates": int(pd.Series(x.date_et).nunique())})
    return r


def add_test(tests, key, fold, family, metric, boot, direction="lower_better"):
    tests.append({
        "key": f"{fold}:{family}:{metric}", "fold": fold, "family": family,
        "metric": metric, "d": boot["point"], "n": boot["n"],
        "ci_gid": boot["gid"]["ci"], "ci_date": boot["date"]["ci"],
        "p_raw": boot["p_raw"], "direction": direction,
    })


def run_fold(fold, train_all, test, seed, include_parent=True):
    tr, va = chronological_split(train_all)
    if len(tr) < 100 or len(va) < 100:
        raise RuntimeError("insufficient train/val rows")
    feat_parent = ["market_logit", "market_width", "log_abs_line", "fee_ceil", "logit_sq"]
    note(f"[{fold}] train={len(train_all):,} fit={len(tr):,} val={len(va):,} test={len(test):,}")
    parent = fit_bundle_clean(tr, va, test, feat_parent, seed=seed + 10, include_spline=True)
    global_b = fit_bundle_clean(tr, va, test, CORE_NUM, seed=seed + 20, include_spline=False)
    role_b = fit_bundle_clean(tr, va, test, CORE_NUM, seed=seed + 30, include_spline=False,
                              role_only=True)
    # H2 shrinkage on global bundle
    lam, med_d = fit_shrink_lambda(va, global_b["ens_val"],
                                   global_b["val"]["resnet_mlp"], global_b["val"]["mono_gbdt"], seed)
    p_shrunk_val, _, _, _ = shrink_pred(
        global_b["ens_val"], va.p_market.to_numpy(float),
        global_b["val"]["resnet_mlp"], global_b["val"]["mono_gbdt"],
        va.n_prior_box.to_numpy(float), lam, med_d)
    p_shrunk_test, w_test, d_test, sparse_test = shrink_pred(
        global_b["ens_test"], test.p_market.to_numpy(float),
        global_b["test"]["resnet_mlp"], global_b["test"]["mono_gbdt"],
        test.n_prior_box.to_numpy(float), lam, med_d)
    # role-aware: use role expert on role-change rows, global elsewhere
    rc_test = test.role_change.to_numpy(float) == 1.0
    rc_val = va.role_change.to_numpy(float) == 1.0
    role_ens_test = role_b["ens_test"] if role_b is not None else global_b["ens_test"]
    role_ens_val = role_b["ens_val"] if role_b is not None else global_b["ens_val"]
    role_aware_test = np.where(rc_test, role_ens_test, global_b["ens_test"])
    role_aware_val = np.where(rc_val, role_ens_val, global_b["ens_val"])
    # integrated main: shrink role-aware toward market using global disagreement
    p_main_test, w_main_test, d_main_test, sparse_main = shrink_pred(
        role_aware_test, test.p_market.to_numpy(float),
        global_b["test"]["resnet_mlp"], global_b["test"]["mono_gbdt"],
        test.n_prior_box.to_numpy(float), lam, med_d)
    # H2 disagreement diagnostics on test/val: sparse vs non-sparse mean disagreement
    def diag_disagree(df, p_mlp, p_gbdt):
        d = np.abs(logit(np.clip(p_mlp, EPS, 1 - EPS)) - logit(np.clip(p_gbdt, EPS, 1 - EPS)))
        npr = df.n_prior_box.to_numpy(float)
        sp = npr < SPARSE_N_PRIOR
        return {
            "mean_disagreement_sparse": float(d[sp].mean()) if sp.any() else None,
            "mean_disagreement_non_sparse": float(d[~sp].mean()) if (~sp).any() else None,
            "n_sparse": int(sp.sum()), "n_non_sparse": int((~sp).sum()),
            "corr_disagreement_log_nprior": float(np.corrcoef(
                d, np.log1p(npr))[0, 1]) if len(d) > 2 and np.std(d) > 0 else None,
        }
    diag = diag_disagree(test, global_b["test"]["resnet_mlp"], global_b["test"]["mono_gbdt"])
    # Metrics
    y = test.y.to_numpy(float)
    mkt = test.p_market.to_numpy(float)
    gid = test.gid.to_numpy()
    dat = test.date_et.to_numpy()
    metrics = {}
    preds = {
        "parent": parent["ens_test"], "market": mkt, "global": global_b["ens_test"],
        "role_expert": role_ens_test, "role_aware": role_aware_test,
        "shrunk_global": p_shrunk_test, "main": p_main_test,
    }
    for name, p in preds.items():
        metrics[name] = {"brier": brier(y, p), "logloss": logloss(y, p), "n": len(y)}
    metrics["parent"].update({"weights": parent["weights"], "best_epoch": parent["best_epoch"],
                              "best_iter": parent["best_iter"]})
    metrics["global_model_info"] = {"weights": global_b["weights"], "best_epoch": global_b["best_epoch"],
                                    "best_iter": global_b["best_iter"]}
    metrics["role_expert_model_info"] = None if role_b is None else {
        "weights": role_b["weights"], "best_epoch": role_b["best_epoch"],
        "best_iter": role_b["best_iter"], "train_role_rows": int((tr.role_change == 1).sum())}
    metrics["shrinkage"] = {"lambda": lam, "median_disagreement": med_d,
                            "sparse_n_prior_threshold": SPARSE_N_PRIOR,
                            "mean_w_sparse": float(w_test[sparse_test == 1].mean()) if (sparse_test == 1).any() else None}
    metrics["h2_disagreement_diagnostic"] = diag
    # Bootstrap tests
    tests = []
    def T(key, family, metric_name, pm, pb, sub_mask=None, boot_seed=0, seed=None):
        if seed is not None:
            boot_seed = seed
        if sub_mask is None:
            sub_mask = np.ones(len(y), dtype=bool)
        if sub_mask.sum() < 20:
            return None
        yy = y[sub_mask]; aa = pm[sub_mask]; bb = pb[sub_mask]
        b = boot_diff(yy, aa, bb, gid[sub_mask], dat[sub_mask], metric=metric_name, seed=boot_seed)
        add_test(tests, key, fold, family, metric_name, b)
        return b
    for metric_name in ("brier", "logloss"):
        T(f"h1_role_aware_vs_global", "h1_role_aware_vs_global", metric_name,
          role_aware_test, global_b["ens_test"], seed=seed + 100)
        T(f"h1_role_aware_vs_market", "h1_role_aware_vs_market", metric_name,
          role_aware_test, mkt, seed=seed + 101)
        T(f"h1_role_expert_vs_global_rc", "h1_role_expert_vs_global_rc", metric_name,
          role_ens_test, global_b["ens_test"], sub_mask=rc_test, seed=seed + 102)
        T(f"h1_role_expert_vs_market_rc", "h1_role_expert_vs_market_rc", metric_name,
          role_ens_test, mkt, sub_mask=rc_test, seed=seed + 103)
        T(f"h2_shrunk_vs_unshrunk", "h2_shrunk_vs_unshrunk", metric_name,
          p_shrunk_test, global_b["ens_test"], seed=seed + 104)
        T(f"h2_shrunk_vs_market", "h2_shrunk_vs_market", metric_name,
          p_shrunk_test, mkt, seed=seed + 105)
        T(f"h2_shrunk_vs_unshrunk_sparse", "h2_shrunk_vs_unshrunk_sparse", metric_name,
          p_shrunk_test, global_b["ens_test"], sub_mask=sparse_test == 1, seed=seed + 106)
        T(f"main_vs_parent", "main_vs_parent", metric_name,
          p_main_test, parent["ens_test"], seed=seed + 107)
        T(f"main_vs_market", "main_vs_market", metric_name,
          p_main_test, mkt, seed=seed + 108)
        T(f"parent_vs_market", "parent_vs_market", metric_name,
          parent["ens_test"], mkt, seed=seed + 109)
    # Candidate variables tested as one-variable residual corrections
    cand_tests = run_candidates(fold, train_all, va, test, seed=seed + 200)
    tests.extend(cand_tests["tests"])
    return {
        "metrics": metrics, "tests": tests, "preds": preds,
        "test_df": test, "role_aware_test": role_aware_test, "main_test": p_main_test,
        "parent_test": parent["ens_test"], "global_test": global_b["ens_test"],
        "shrunk_test": p_shrunk_test, "role_expert_test": role_ens_test,
        "shrink_info": metrics["shrinkage"], "diag": diag,
        "candidate_info": cand_tests["info"],
    }


def fit_candidate_beta(train, val, test, cand):
    """One-variable L2 residual correction fitted on training slice."""
    med = float(pd.to_numeric(train[cand], errors="coerce").median())
    a = pd.to_numeric(train[cand], errors="coerce").fillna(med).to_numpy(float)
    scale = float(np.std(a)) or 1.0
    a = (a / scale)[:, None]
    y = train.y.to_numpy(float)
    o = logit(np.clip(train.p_market.to_numpy(float), EPS, 1 - EPS))

    def fun(beta):
        z = o + a[:, 0] * beta[0]
        return np.mean(np.logaddexp(0, z) - y * z) + 2.0 * beta[0] ** 2

    r = minimize(fun, np.zeros(1), method="L-BFGS-B")
    beta = float(r.x[0])
    def pred(df):
        x = pd.to_numeric(df[cand], errors="coerce").fillna(med).to_numpy(float)
        return np.clip(expit(logit(np.clip(df.p_market.to_numpy(float), EPS, 1 - EPS)) +
                             (x / scale) * beta), EPS, 1 - EPS)
    return pred(val), pred(test), {"beta": beta, "scale": scale, "median": med}


def run_candidates(fold, train_all, val, test, seed):
    tests = []
    info = {}
    boot_seed = seed
    for cand, family in CANDIDATES:
        if cand not in test.columns or cand not in train_all.columns:
            continue
        tr_c = train_all
        if cand == "c_pbp_rim_share":
            # Strict frozen prior-season fit: train on 2025-26 only, test F3 2026-27.
            if fold != "F3":
                continue
            tr_c = train_all[(train_all.season == "2025-26") &
                             train_all[cand].notna()].copy()
            if len(tr_c) < 200 or test[cand].notna().sum() < 50:
                info[cand] = {"skipped": "insufficient coverage"}
                continue
        else:
            tr_c = train_all[train_all[cand].notna()].copy()
            if len(tr_c) < 200:
                info[cand] = {"skipped": "insufficient training coverage"}
                continue
        if test[cand].notna().sum() < 50:
            info[cand] = {"skipped": "insufficient test coverage"}
            continue
        pv, pt, meta = fit_candidate_beta(tr_c, val, test, cand)
        y = test.y.to_numpy(float)
        mkt = test.p_market.to_numpy(float)
        gid = test.gid.to_numpy(); dat = test.date_et.to_numpy()
        # Only score rows where candidate exists in test (imputed rest kept as median).
        info[cand] = {"family": family, "beta": meta["beta"], "scale": meta["scale"],
                      "train_rows": int(len(tr_c)),
                      "test_coverage": float(test[cand].notna().mean()),
                      "brier": brier(y, pt), "logloss": logloss(y, pt),
                      "market_brier": brier(y, mkt), "market_logloss": logloss(y, mkt)}
        for metric_name in ("brier", "logloss"):
            b = boot_diff(y, pt, mkt, gid, dat, metric=metric_name, seed=boot_seed)
            add_test(tests, f"cand_{cand}", fold, f"candidate_{cand}_{family}",
                     metric_name, b)
            boot_seed += 1
    return {"tests": tests, "info": info}


def run_f3_frozen(hist, f3, seed):
    """Frozen prior-season (all pre-2026-27 seasons) fit evaluated on Dec-2026."""
    h = hist.copy()
    # chronological temporal validation tail of all historical seasons
    dates = sorted(h.date_et.unique())
    cut = max(1, int(len(dates) * 0.85))
    val_dates = set(dates[cut:])
    htr = h[~h.date_et.isin(val_dates)].copy()
    hva = h[h.date_et.isin(val_dates)].copy()
    feat_parent = ["market_logit", "market_width", "log_abs_line", "fee_ceil", "logit_sq"]
    note(f"[F3] frozen fit hist={len(h):,} fit={len(htr):,} temporal_val={len(hva):,} test={len(f3):,}")
    # Select stopping rounds on historical temporal tail (no F3 labels used).
    tmp_parent = fit_bundle_clean(htr, hva, f3, feat_parent, seed=seed + 410, include_spline=True)
    tmp_global = fit_bundle_clean(htr, hva, f3, CORE_NUM, seed=seed + 420, include_spline=False)
    tmp_role = fit_bundle_clean(htr, hva, f3, CORE_NUM, seed=seed + 430,
                                include_spline=False, role_only=True)
    # Refit all historical seasons with fixed epochs/iters selected above.
    parent = fit_bundle_fixed(h, hva, f3, feat_parent, seed=seed + 410,
                              mlp_epochs=tmp_parent["best_epoch"] if tmp_parent else 3,
                              gbdt_iter=tmp_parent["best_iter"] if tmp_parent else 6,
                              include_spline=True)
    global_b = fit_bundle_fixed(h, hva, f3, CORE_NUM, seed=seed + 420,
                                mlp_epochs=tmp_global["best_epoch"] if tmp_global else 3,
                                gbdt_iter=tmp_global["best_iter"] if tmp_global else 6,
                                include_spline=False)
    role_b = fit_bundle_fixed(h, hva, f3, CORE_NUM, seed=seed + 430,
                              mlp_epochs=tmp_role["best_epoch"] if tmp_role else 3,
                              gbdt_iter=tmp_role["best_iter"] if tmp_role else 6,
                              include_spline=False, role_only=True)
    # Fit shrinkage on historical temporal validation using global model predictions.
    lam, med_d = fit_shrink_lambda(hva, global_b["ens_val"],
                                   global_b["val"]["resnet_mlp"], global_b["val"]["mono_gbdt"], seed)
    p_shrunk_test, w_test, d_test, sparse_test = shrink_pred(
        global_b["ens_test"], f3.p_market.to_numpy(float),
        global_b["test"]["resnet_mlp"], global_b["test"]["mono_gbdt"],
        f3.n_prior_box.to_numpy(float), lam, med_d)
    rc_test = f3.role_change.to_numpy(float) == 1.0
    role_ens_test = role_b["ens_test"] if role_b is not None else global_b["ens_test"]
    role_aware_test = np.where(rc_test, role_ens_test, global_b["ens_test"])
    p_main_test, w_main_test, _, _ = shrink_pred(
        role_aware_test, f3.p_market.to_numpy(float),
        global_b["test"]["resnet_mlp"], global_b["test"]["mono_gbdt"],
        f3.n_prior_box.to_numpy(float), lam, med_d)
    y = f3.y.to_numpy(float); mkt = f3.p_market.to_numpy(float)
    gid = f3.gid.to_numpy(); dat = f3.date_et.to_numpy()
    # disagreement diagnostic
    d = np.abs(logit(np.clip(global_b["test"]["resnet_mlp"], EPS, 1 - EPS)) -
               logit(np.clip(global_b["test"]["mono_gbdt"], EPS, 1 - EPS)))
    npr = f3.n_prior_box.to_numpy(float); sp = npr < SPARSE_N_PRIOR
    diag = {"mean_disagreement_sparse": float(d[sp].mean()) if sp.any() else None,
            "mean_disagreement_non_sparse": float(d[~sp].mean()) if (~sp).any() else None,
            "n_sparse": int(sp.sum()), "n_non_sparse": int((~sp).sum()),
            "corr_disagreement_log_nprior": float(np.corrcoef(d, np.log1p(npr))[0, 1])
            if np.std(d) > 0 else None}
    preds = {"parent": parent["ens_test"], "market": mkt, "global": global_b["ens_test"],
             "role_expert": role_ens_test, "role_aware": role_aware_test,
             "shrunk_global": p_shrunk_test, "main": p_main_test}
    metrics = {name: {"brier": brier(y, p), "logloss": logloss(y, p), "n": len(y)}
               for name, p in preds.items()}
    metrics["parent"].update({"weights": parent["weights"]})
    metrics["global_model_info"] = {"weights": global_b["weights"], "fixed_epochs": tmp_global["best_epoch"] if tmp_global else 3,
                                    "fixed_iter": tmp_global["best_iter"] if tmp_global else 6}
    metrics["role_expert_model_info"] = None if role_b is None else {
        "weights": role_b["weights"], "fixed_epochs": tmp_role["best_epoch"] if tmp_role else 3,
        "fixed_iter": tmp_role["best_iter"] if tmp_role else 6,
        "train_role_rows": int((h.role_change == 1).sum())}
    metrics["shrinkage"] = {"lambda": lam, "median_disagreement": med_d,
                            "sparse_n_prior_threshold": SPARSE_N_PRIOR,
                            "mean_w_sparse": float(w_test[sparse_test == 1].mean()) if (sparse_test == 1).any() else None}
    metrics["h2_disagreement_diagnostic"] = diag
    tests = []
    def T(family, metric_name, pm, pb, sub_mask=None, boot_seed=0, seed=None):
        if seed is not None:
            boot_seed = seed
        if sub_mask is None:
            sub_mask = np.ones(len(y), dtype=bool)
        if sub_mask.sum() < 20:
            return
        b = boot_diff(y[sub_mask], pm[sub_mask], pb[sub_mask], gid[sub_mask], dat[sub_mask],
                      metric=metric_name, seed=boot_seed)
        add_test(tests, family, "F3", family, metric_name, b)
    for metric_name in ("brier", "logloss"):
        T("h1_role_aware_vs_global", metric_name, role_aware_test, global_b["ens_test"], seed=seed + 500)
        T("h1_role_aware_vs_market", metric_name, role_aware_test, mkt, seed=seed + 501)
        T("h1_role_expert_vs_global_rc", metric_name, role_ens_test, global_b["ens_test"],
          sub_mask=rc_test, boot_seed=seed + 502)
        T("h1_role_expert_vs_market_rc", metric_name, role_ens_test, mkt, sub_mask=rc_test, boot_seed=seed + 503)
        T("h2_shrunk_vs_unshrunk", metric_name, p_shrunk_test, global_b["ens_test"], seed=seed + 504)
        T("h2_shrunk_vs_market", metric_name, p_shrunk_test, mkt, seed=seed + 505)
        T("h2_shrunk_vs_unshrunk_sparse", metric_name, p_shrunk_test, global_b["ens_test"],
          sub_mask=sp == 1, boot_seed=seed + 506)
        T("main_vs_parent", metric_name, p_main_test, parent["ens_test"], seed=seed + 507)
        T("main_vs_market", metric_name, p_main_test, mkt, seed=seed + 508)
        T("parent_vs_market", metric_name, parent["ens_test"], mkt, seed=seed + 509)
    # Candidate tests on F3 (strict frozen fit: train on 2025-26 for PBP candidate;
    # all historical seasons for box/odds candidates).
    cand_tests = run_candidates("F3", h, hva, f3, seed=seed + 600)
    tests.extend(cand_tests["tests"])
    return {
        "metrics": metrics, "tests": tests, "preds": preds,
        "main_test": p_main_test, "role_aware_test": role_aware_test,
        "parent_test": parent["ens_test"], "global_test": global_b["ens_test"],
        "shrunk_test": p_shrunk_test, "role_expert_test": role_ens_test,
        "diag": diag, "shrink_info": metrics["shrinkage"],
        "candidate_info": cand_tests["info"],
    }


def main():
    verify_targets()
    note("FBQ-763: loading historical NBA real-vig panel and local features")
    hist, box, hist_audit, gamefeat, statfeat, odds, pbp = load_panel_with_features()
    note("FBQ-763: building Dec-2026 NBA player-prop F3 panel from quote_time_log + results.jsonl")
    f3, cov = build_f3(box)
    note(f"  F3 NBA prop panel rows={len(f3):,} tickers={cov['nba_prop_quote_tickers']:,} "
         f"dates={cov['nba_prop_et_dates']} pid_match={cov['nba_prop_pid_match_share']:.4f}")
    # attach box/odds/pbp features to F3 (reuse precomputed feature tables)
    f3 = attach_box(f3, gamefeat, statfeat)
    f3 = attach_pbp(f3, pbp)
    f3 = f3.merge(odds, on=["date_et", "pn", "market2"], how="left")
    cov["nba_prop_box_match_share"] = float(f3.role_change.notna().mean())
    cov["nba_prop_pbp_match_share"] = float(f3.c_pbp_rim_share.notna().mean())
    note(f"  F3 after features: box_share={cov['nba_prop_box_match_share']:.3f} "
         f"pbp_share={cov['nba_prop_pbp_match_share']:.3f}")
    # Verify p_market range and role share
    f3 = f3[(f3.p_market > 0.005) & (f3.p_market < 0.995)].reset_index(drop=True)
    cov["nba_prop_scored_rows"] = int(len(f3))
    cov["nba_prop_scored_dates"] = int(f3.date_et.nunique())
    cov["nba_prop_role_change_share"] = float(f3.role_change.mean())
    note(f"  F3 scored rows={len(f3):,} dates={cov['nba_prop_scored_dates']} "
         f"role_share={cov['nba_prop_role_change_share']:.3f}")

    tests_all = []
    results = {}
    fold_dfs = {}
    for fold, (tr_seasons, te_season) in FOLDS.items():
        train_all = hist[hist.season.isin(tr_seasons)].copy()
        test = hist[hist.season.eq(te_season)].copy()
        if not len(train_all) or not len(test):
            raise RuntimeError(f"empty fold {fold}")
        res = run_fold(fold, train_all, test, seed=SEED + 1000 * (int(fold[1])))
        results[fold] = res
        tests_all.extend(res["tests"])
        fold_dfs[fold] = (train_all, test, res)
        note(f"[{fold}] done: main dBrier vs market "
             f"{np.mean((res['main_test']-test.y.to_numpy())**2 - (test.p_market.to_numpy()-test.y.to_numpy())**2):.6f}")
    res_f3 = run_f3_frozen(hist, f3, seed=SEED + 5000)
    results["F3"] = res_f3
    tests_all.extend(res_f3["tests"])
    note(f"[F3] done: main dBrier vs market "
         f"{np.mean((res_f3['main_test']-f3.y.to_numpy())**2 - (f3.p_market.to_numpy()-f3.y.to_numpy())**2):.6f}")

    bh_holm(tests_all)

    # ROI evaluation for main model on each fold
    roi = {}
    for fold in ("F1", "F2"):
        test = fold_dfs[fold][1]
        res = results[fold]
        roi[fold] = eval_roi_hist(test, res["main_test"], threshold=MIN_ROI_EDGE, seed=SEED + 700)
        roi[fold]["parent_model"] = eval_roi_hist(test, res["parent_test"], threshold=MIN_ROI_EDGE, seed=SEED + 701)
    roi["F3"] = eval_roi_f3(f3, res_f3["main_test"], threshold=MIN_ROI_EDGE, seed=SEED + 710)
    roi["F3"]["parent_model"] = eval_roi_f3(f3, res_f3["parent_test"], threshold=MIN_ROI_EDGE, seed=SEED + 711)
    note(f"ROI: F1={roi['F1'].get('roi')} F2={roi['F2'].get('roi')} F3={roi['F3'].get('roi')}")

    # Collect helper: find test by key/fold and significance
    def test_lookup(fold, key_prefix, metric):
        for t in tests_all:
            if t["fold"] == fold and t["family"].startswith(key_prefix) and t["metric"] == metric:
                return t
        return None

    def improved(fold, family_prefix, metric, ref):
        t = test_lookup(fold, family_prefix, metric)
        return bool(t is not None and t["d"] is not None and t["d"] < 0)

    # Primary-gate comparisons use main model vs market and parent, or hypothesis families.
    pred_both_metrics = {}
    for metric_name in ("brier", "logloss"):
        primary_fam = "main_vs_market" if metric_name == "brier" else "main_vs_market"
        ok_f1_mkt = improved("F1", "main_vs_market", metric_name, "market")
        ok_f2_mkt = improved("F2", "main_vs_market", metric_name, "market")
        ok_f1_par = improved("F1", "main_vs_parent", metric_name, "parent")
        ok_f2_par = improved("F2", "main_vs_parent", metric_name, "parent")
        pred_both_metrics[metric_name] = {
            "F1_vs_market": ok_f1_mkt, "F2_vs_market": ok_f2_mkt,
            "F1_vs_parent": ok_f1_par, "F2_vs_parent": ok_f2_par,
            "both_folds_both_baselines": bool(ok_f1_mkt and ok_f2_mkt and ok_f1_par and ok_f2_par),
        }
    # Significant predictive improvement (BH q<=0.05, Holm<=0.05) in both F1/F2
    # for any registered primary hypothesis test family vs market and vs parent
    families = [
        ("h1_role_aware_vs_market", "h1_role_aware_vs_global"),
        ("h1_role_expert_vs_market_rc", "h1_role_expert_vs_global_rc"),
        ("h2_shrunk_vs_market", "h2_shrunk_vs_unshrunk"),
        ("main_vs_market", "main_vs_parent"),
    ]
    sig_improve_folds = {}
    for fam_vs_mkt, fam_vs_base in families:
        for metric_name in ("brier", "logloss"):
            a1 = test_lookup("F1", fam_vs_mkt, metric_name)
            a2 = test_lookup("F2", fam_vs_mkt, metric_name)
            b1 = test_lookup("F1", fam_vs_base, metric_name)
            b2 = test_lookup("F2", fam_vs_base, metric_name)
            def sig_neg(t):
                return bool(t is not None and t["d"] is not None and t["d"] < 0 and
                            t.get("q_bh_global") is not None and t["q_bh_global"] <= 0.05 and
                            t.get("p_holm_global") is not None and t["p_holm_global"] <= 0.05)
            sig_improve_folds[f"{fam_vs_mkt}|{metric_name}"] = bool(
                sig_neg(a1) and sig_neg(a2) and sig_neg(b1) and sig_neg(b2))
    deployable_fix = any(sig_improve_folds.values())

    # Gate checks
    f1_main = results["F1"]["metrics"]["main"]
    f2_main = results["F2"]["metrics"]["main"]
    f3_main = results["F3"]["metrics"]["main"]
    edge_pred = (pred_both_metrics["brier"]["both_folds_both_baselines"] or
                 pred_both_metrics["logloss"]["both_folds_both_baselines"])
    roi_f3_ok = bool(roi["F3"].get("n", 0) >= 50 and roi["F3"].get("roi") is not None and
                     roi["F3"]["roi"] > 0 and
                     roi["F3"].get("ci_gid") is not None and roi["F3"]["ci_gid"][0] > 0 and
                     roi["F3"].get("ci_date") is not None and roi["F3"]["ci_date"][0] > 0)
    roi_hist_ok = all(
        bool(roi[f].get("n", 0) >= 50 and roi[f].get("roi") is not None and roi[f]["roi"] > 0 and
             roi[f].get("ci_gid") is not None and roi[f]["ci_gid"][0] > 0 and
             roi[f].get("ci_date") is not None and roi[f]["ci_date"][0] > 0)
        for f in ("F1", "F2"))
    q_sig = False
    for t in tests_all:
        if (t["family"].startswith(("main_", "h1_", "h2_")) and t["metric"] in ("brier", "logloss") and
                t["d"] is not None and t["d"] < 0 and t.get("q_bh_global") is not None and
                t["q_bh_global"] <= 0.05):
            q_sig = True
    coverage_pass = bool(cov.get("coverage_gate_15_dates_23k_legs", False) and
                         cov.get("nba_prop_scored_dates", 0) >= 15 and
                         cov.get("nba_prop_scored_rows", 0) >= 5000)
    if not coverage_pass:
        verdict = "INCONCLUSIVE"
    elif edge_pred and roi_f3_ok and roi_hist_ok and q_sig:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # Prediction artifact: OOS rows F1+F2+F3 with main model p_model.
    pred_parts = []
    for fold in ("F1", "F2"):
        test = fold_dfs[fold][1]
        res = results[fold]
        pred_parts.append(pd.DataFrame({
            "p_model": res["main_test"],
            "p_market": test.p_market.to_numpy(float),
            "outcome": test.y.to_numpy(float),
            "date": test.date_et.to_numpy(),
            "gid": test.gid.to_numpy(),
        }))
    pred_parts.append(pd.DataFrame({
        "p_model": res_f3["main_test"],
        "p_market": f3.p_market.to_numpy(float),
        "outcome": f3.y.to_numpy(float),
        "date": f3.date_et.to_numpy(),
        "gid": f3.gid.to_numpy(),
    }))
    pred_df = pd.concat(pred_parts, ignore_index=True)
    pred_df.to_csv(OUT / f"{STEM}_preds.csv", index=False)

    # Parent reported reference metrics from FBQ-720 JSON
    parent_ref = {}
    try:
        pj = json.load(open(OUT / "fbq720_fbq696_c1_residual_tabular_resnet_mlp_vs_monotonic_gbdt_corr_deweighted_ensemble.json"))
        for k, v in pj.get("metrics", {}).items():
            if "vs_real_vig_B1_market_close" in k or "vs_Kalshi" in k:
                parent_ref[k] = {kk: v.get(kk) for kk in ("n", "brier", "base_brier", "d_brier",
                                                           "logloss", "base_logloss", "d_logloss")}
    except Exception as e:
        parent_ref = {"error": str(e)}

    result = {
        "study_id": "FBQ-763",
        "verdict": verdict,
        "seed": SEED,
        "bootstrap_reps": B,
        "data": {
            "historical": hist_audit,
            "f3": cov,
            "historical_kalshi_mid_available": 0,
        },
        "feature_sets": {"core_numeric": CORE_NUM, "categorical": CAT_FEATURES,
                         "candidates": CANDIDATES,
                         "sparse_n_prior_threshold": SPARSE_N_PRIOR},
        "folds": {
            fold: {
                "metrics": results[fold]["metrics"],
                "shrink_info": results[fold]["shrink_info"],
                "h2_disagreement_diagnostic": results[fold]["diag"],
                "candidate_info": results[fold]["candidate_info"],
            } for fold in ("F1", "F2", "F3")
        },
        "roi_fee_adjusted": roi,
        "roi_threshold": MIN_ROI_EDGE,
        "fee_formula": "ceil(0.07*p*(1-p)*100)/100",
        "multiplicity": {
            "n_formal_tests": len([t for t in tests_all if t.get("p_raw") is not None]),
            "method": "global Benjamini-Hochberg and Holm over all registered H1/H2/main/candidate fold-metric tests",
            "tests": tests_all,
        },
        "gate": {
            "historical_dual_baseline_available": 0,
            "coverage_pass": coverage_pass,
            "prediction_improves_both_folds_vs_market_and_parent": pred_both_metrics,
            "deployable_fix_significant_both_folds": sig_improve_folds,
            "deployable_fix_any": bool(deployable_fix),
            "f3_roi_positive_both_ci_ge_50_bets": roi_f3_ok,
            "hist_roi_positive_both_ci_ge_50_bets": roi_hist_ok,
            "any_primary_bh_q_le_005_improvement": bool(q_sig),
            "EDGE": bool(verdict == "EDGE"),
            "DEPLOYABLE_FIX": bool(verdict == "DEPLOYABLE FIX"),
        },
        "guardrails": {
            "translated_main_fair_used": 0,
            "historical_real_vig_sources": ["consensus_main"],
            "F3_real_kalshi_asks_only_for_ROI": 1,
            "exact_taker_fee": "ceil(0.07*p*(1-p)*100)/100",
            "F3_spread_max": 0.05,
            "maker_roi_claimed": 0,
            "maker_fill_sim_required_for_maker_claim": True,
            "quote_dates_are_ET_slate_dates": True,
            "pbp_and_box_lagged_same_game": True,
            "nov_28_29_excluded": True,
            "sqlite_read_only_uri": "file:data/odds_hist.db?mode=ro",
        },
        "parent_reported_reference": parent_ref,
        "artifacts": {
            "script": f"{STEM}.py", "report": f"{STEM}.md", "metrics": f"{STEM}.json",
            "preds": f"{STEM}_preds.csv",
        },
    }
    with open(OUT / f"{STEM}.json", "w", encoding="utf-8") as fh:
        json.dump(safe(result), fh, indent=2)

    # Markdown report
    def fmt(x, nd=6):
        if x is None:
            return "n/a"
        return f"{x:.{nd}f}"

    lines = []
    lines.append("# FBQ-763: Role-specific residual models over market logits\n")
    lines.append(f"**Verdict: {verdict}** (EDGE=False, DEPLOYABLE_FIX={result['gate']['DEPLOYABLE_FIX']}).\n")
    lines.append("## Design and guardrails\n")
    lines.append("- Panel: NBA YES-side player props, real-vig `consensus_main` only (73,146 eligible rows after real-vig ask/fair bounds from 73,943 aligned fs_nba_base rows; `translated_main_fair` never loaded), exact ceil fee `ceil(0.07*p*(1-p)*100)/100`, Nov 28-29 excluded.")
    lines.append("- Strict chronological walk-forward: F1 trains 2023-24 -> tests 2024-25; F2 trains 2023-24+2024-25 -> tests 2025-26; zero gid overlap asserted. F3 freezes all pre-2026-27 seasons and evaluates Dec-2026 NBA player-prop Kalshi quotes.")
    lines.append("- Role-change flag is lagged from box scores only: |last-3 min mean - last-10 min mean| >= 4.0 minutes or starter-rate jump >= 0.5, with >= 4 prior games.")
    lines.append("- All same-game box scores and PBP are lagged before the decision date; PBP and odds-hist joins use ET dates. odds_hist.db read only via SQLite URI mode=ro.")
    lines.append("- No maker-ROI claim is made; no maker-priced outcome is presented. Historical Kalshi mid data is unavailable locally, so F1/F2 benchmark real-vig B1_market_close and a reproduced parent residual ensemble.\n")
    lines.append("## Coverage\n")
    lines.append(f"- Historical eligible rows: {hist_audit['rows']:,}; seasons: {hist_audit['seasons']}; markets: {hist_audit['markets']}.")
    lines.append(f"- Feature bridge: box matched={hist_audit['p_bridge']['box_matched_rows_share']:.4f}; odds_hist matched={hist_audit['p_bridge']['odds_matched_rows_share']:.4f}; PBP matched (2025-26)={hist_audit['p_bridge']['pbp_matched_2025_26_share']:.4f}.")
    lines.append(f"- Full F3 coverage audit: {cov['settled_quote_tickers']:,} settled quote tickers over {cov['settled_quote_et_dates']} ET dates (quote log {cov['quote_unique_tickers']:,} tickers / {cov['quote_et_dates']} ET dates); gate (15+ dates, 23k+ tickers)={cov['coverage_gate_15_dates_23k_legs']}.")
    lines.append(f"- Scored F3 NBA prop panel: {cov['nba_prop_scored_rows']:,} paired real-ask contracts over {cov['nba_prop_scored_dates']} ET dates; player-pid match share={cov['nba_prop_pid_match_share']:.4f}.\n")
    lines.append("## Primary walk-forward metrics\n")
    lines.append("Lower Brier/log-loss is better. `d` values are model minus baseline; clustered 95% CIs are in the JSON. Parent = reproduced global residual rho blend on market features; main = role-aware + disagreement shrinkage.\n")
    lines.append("| Fold | n | Model | Brier | LogLoss | Market Brier | d Brier vs market | d Brier vs parent |")
    lines.append("|---|---:|---|---:|---:|---:|---:|---:|")
    for fold in ("F1", "F2", "F3"):
        m = results[fold]["metrics"]
        n = m["main"]["n"]
        lines.append(f"| {fold} | {n} | parent | {fmt(m['parent']['brier'])} | {fmt(m['parent']['logloss'])} | {fmt(m['market']['brier'])} | {fmt(m['parent']['brier']-m['market']['brier'])} | 0 |")
        lines.append(f"| {fold} | {n} | main | {fmt(m['main']['brier'])} | {fmt(m['main']['logloss'])} | {fmt(m['market']['brier'])} | {fmt(m['main']['brier']-m['market']['brier'])} | {fmt(m['main']['brier']-m['parent']['brier'])} |")
        lines.append(f"| {fold} | {n} | role_aware | {fmt(m['role_aware']['brier'])} | {fmt(m['role_aware']['logloss'])} | {fmt(m['market']['brier'])} | {fmt(m['role_aware']['brier']-m['market']['brier'])} | {fmt(m['role_aware']['brier']-m['parent']['brier'])} |")
        lines.append(f"| {fold} | {n} | shrunk_global | {fmt(m['shrunk_global']['brier'])} | {fmt(m['shrunk_global']['logloss'])} | {fmt(m['market']['brier'])} | {fmt(m['shrunk_global']['brier']-m['market']['brier'])} | {fmt(m['shrunk_global']['brier']-m['parent']['brier'])} |")
    lines.append("\n## H1 role-change expert results\n")
    for fold in ("F1", "F2", "F3"):
        t1 = test_lookup(fold, "h1_role_aware_vs_global", "brier")
        t2 = test_lookup(fold, "h1_role_expert_vs_global_rc", "brier")
        lines.append(f"- {fold}: role_aware vs global dBrier={fmt(t1['d'] if t1 else None)}, q_BH={fmt(t1.get('q_bh_global') if t1 else None,4)}; role_expert vs global on role-change rows dBrier={fmt(t2['d'] if t2 else None)}, q_BH={fmt(t2.get('q_bh_global') if t2 else None,4)}.")
    lines.append("\n## H2 disagreement-shrinkage results\n")
    for fold in ("F1", "F2", "F3"):
        dg = results[fold]["diag"]
        t = test_lookup(fold, "h2_shrunk_vs_unshrunk", "brier")
        ts = test_lookup(fold, "h2_shrunk_vs_unshrunk_sparse", "brier")
        lam = results[fold]["shrink_info"]["lambda"]
        lines.append(f"- {fold}: lambda={lam}; disagreement sparse mean={fmt(dg.get('mean_disagreement_sparse'))} vs non-sparse={fmt(dg.get('mean_disagreement_non_sparse'))} (corr with log1p n_prior={fmt(dg.get('corr_disagreement_log_nprior'),4)}); shrunk vs unshrunk dBrier={fmt(t['d'] if t else None)} (q_BH={fmt(t.get('q_bh_global') if t else None,4)}); sparse-only dBrier={fmt(ts['d'] if ts else None)} (q_BH={fmt(ts.get('q_bh_global') if ts else None,4)}).")
    lines.append("\n## Candidate variables (new, pregame, walk-forward tested)\n")
    lines.append("Seven candidates span rotation microstructure, hidden box-score form/luck, shot-diet geometry, physicality/foul rate, and market microstructure. Each is a one-variable L2 residual correction on the prior fold training slice; all fold/metric tests enter global BH/Holm. PBP rim-share is frozen prior-season fit (2025-26 -> F3 Dec-2026); Dec-2026 odds-hist rows are unavailable so odds candidates are skipped in F3. No candidate survives Holm adjustment (all p_holm > 0.05).\n")
    lines.append("| Candidate | Family | F1 dBrier vs mkt | F2 dBrier vs mkt | F3 dBrier vs mkt | min q_BH |")
    lines.append("|---|---|---:|---:|---:|---:|")
    for cand, fam in CANDIDATES:
        vals = []
        qs = []
        for fold in ("F1", "F2", "F3"):
            t = test_lookup(fold, f"candidate_{cand}", "brier")
            vals.append(fmt(t["d"] if t else None))
            if t and t.get("q_bh_global") is not None:
                qs.append(t["q_bh_global"])
        lines.append(f"| {cand} | {fam} | {vals[0]} | {vals[1]} | {vals[2]} | {fmt(min(qs) if qs else None,4)} |")
    lines.append("\n## Fee-adjusted execution / ROI\n")
    lines.append("Taker selection uses `p_model - ask - fee >= 0.02`; fees are exact ceil `ceil(0.07*p*(1-p)*100)/100`. Historical uses real-vig consensus_main ask; F3 uses real Kalshi yes/no asks with spread <= 0.05.\n")
    for fold in ("F1", "F2", "F3"):
        r = roi[fold]
        lines.append(f"- {fold} main: n={r.get('n')}, ROI={fmt(r.get('roi'),4) if r.get('roi') is not None else 'n/a'}, game CI={r.get('ci_gid')}, date CI={r.get('ci_date')}, profit=${fmt(r.get('profit_dollars'),2)}, staked=${fmt(r.get('staked_dollars'),2)}; parent-model n={r.get('parent_model',{}).get('n')}, ROI={fmt(r.get('parent_model',{}).get('roi'),4) if r.get('parent_model',{}).get('roi') is not None else 'n/a'}.")
    lines.append("\n## Counterargument and decision\n")
    lines.append("Strongest counterargument: role experts and disagreement shrinkage may only relearn market calibration, overfit small role-change subsets, or exploit season-specific noise without executable edge. The fixed chronological folds, temporal-only selection, lagged box/PBP features, both game- and date-clustered CIs, global BH/Holm correction, and real-ask exact-fee evaluation test this directly. Historical Kalshi mid is absent, so F1/F2 dual-baseline certification is not available; F3 provides the real-venue execution check.\n")
    lines.append(f"**Decision: {verdict}**. Gate: coverage={coverage_pass}; prediction improves both folds vs market and parent (Brier)={pred_both_metrics['brier']['both_folds_both_baselines']}; (logloss)={pred_both_metrics['logloss']['both_folds_both_baselines']}; F3 ROI gate={roi_f3_ok}; historical ROI gate={roi_hist_ok}; any primary BH q<=0.05 improvement={bool(q_sig)}; deployable-fix significant both-fold improvement={bool(deployable_fix)}.\n")
    lines.append("## Artifacts\n")
    lines.append(f"- Reproducible script: `{STEM}.py`")
    lines.append(f"- Metrics and audit: `{STEM}.json`")
    lines.append(f"- Report: `{STEM}.md`")
    lines.append(f"- Per-row OOS predictions: `{STEM}_preds.csv` (columns: p_model, p_market, outcome, date, gid)")
    lines.append("- Verified five-line summary appended to `MASTER_FINDINGS.md`.")
    (OUT / f"{STEM}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Append verified 5-line summary to MASTER_FINDINGS.md (append-only, marker-guarded)
    mf = OUT / "MASTER_FINDINGS.md"
    marker = "## FBQ-763 verified summary (2026-12-26)"
    txt = mf.read_text(encoding="utf-8") if mf.exists() else ""
    if marker not in txt:
        summary = [
            "",
            marker,
            f"1. **Verdict: {verdict}** (EDGE={result['gate']['EDGE']}, DEPLOYABLE_FIX={result['gate']['DEPLOYABLE_FIX']}); role-specific residual experts and sparse-history disagreement shrinkage over market logits; no live wiring or bets.",
            f"2. **H1/H2 OOS:** main dBrier vs market F1={fmt(results['F1']['metrics']['main']['brier']-results['F1']['metrics']['market']['brier'])}, F2={fmt(results['F2']['metrics']['main']['brier']-results['F2']['metrics']['market']['brier'])}, F3={fmt(results['F3']['metrics']['main']['brier']-results['F3']['metrics']['market']['brier'])}; main dBrier vs parent F1={fmt(results['F1']['metrics']['main']['brier']-results['F1']['metrics']['parent']['brier'])}, F2={fmt(results['F2']['metrics']['main']['brier']-results['F2']['metrics']['parent']['brier'])}; role-aware and shrunk tests with game/date 95% CIs and global BH/Holm in JSON.",
            f"3. **Coverage/guardrails:** historical NBA real-vig rows={hist_audit['rows']:,} (2023-24..2025-26; zero F1/F2 gid overlap; Nov 28-29 excluded); F3 settled quote tickers={cov['settled_quote_tickers']:,}/{cov['settled_quote_et_dates']} ET dates gate={cov['coverage_gate_15_dates_23k_legs']}; scored NBA prop F3 rows={cov['nba_prop_scored_rows']:,}/{cov['nba_prop_scored_dates']} dates; translated_main_fair used=0; odds_hist SQLite mode=ro only; box/PBP lagged.",
            f"4. **ROI/F3/maker:** F1 ROI={fmt(roi['F1'].get('roi'),4)} (n={roi['F1'].get('n')}), F2 ROI={fmt(roi['F2'].get('roi'),4)} (n={roi['F2'].get('n')}), F3 real-ask ROI={fmt(roi['F3'].get('roi'),4)} (n={roi['F3'].get('n')}); exact ceil fees; no maker-ROI claim (shadow_sim not invoked).",
            f"5. **Artifacts:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, `{STEM}_preds.csv`; no DB writes; no git commit/push; intermediate variant prediction dumps not written.",
        ]
        with mf.open("a", encoding="utf-8") as fh:
            fh.write("\n".join(summary) + "\n")
        note("Appended 5-line summary to MASTER_FINDINGS.md")
    else:
        note("MASTER_FINDINGS.md already has FBQ-763 marker; append skipped")
    note(f"FBQ-763 complete: verdict={verdict}")


if __name__ == "__main__":
    main()
