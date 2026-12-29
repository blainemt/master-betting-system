#!/usr/bin/env python3
"""XRES-010: Adverse-selection markout of Kalshi fills / RFQ combos.

Research only. Read-only on all inputs; no database writes; no orders; no git.

Primary window (Blaine, Dec 16 2026): strict multi-season walk-forward folds on
full-season historical player-prop consensus snapshots (fbq137 export derived from
full-season odds history, cross-checked with fs_nba_base.parquet, fs_parlay_legs.parquet
and ncaab_legs.parquet):
    2023-24 -> 2024-25; 2023-24..2024-25 -> 2025-26; 2023-24..2025-26 -> 2026-27 YTD.

Secondary window: Dec 1-17 2026 forward fill-level sanity check from
data/real_kalshi_combos.jsonl (137 filled combo orders; all taker YES buys).

Outputs (all inside research/freebuff_runs/):
    xres010_fill_adverse_selection_markout.md
    xres010_fill_adverse_selection_markout.json
    xres010_fill_adverse_selection_markout.py
    xres010_fill_adverse_selection_markout_preds.csv   (headline OOS predictions)
    xres010_work/*.json                                (compact frozen_evaluator outputs)
"""
import glob
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
WORK = HERE / "xres010_work"
WORK.mkdir(parents=True, exist_ok=True)

STUDY_ID = "XRES-010"
FAMILY = "xres010"
OUT_MD = HERE / "xres010_fill_adverse_selection_markout.md"
OUT_JSON = HERE / "xres010_fill_adverse_selection_markout.json"
OUT_PREDS = HERE / "xres010_fill_adverse_selection_markout_preds.csv"
HEADLINE_VARIANT = "primary_baseline_early"
SKIP_FROZEN = os.environ.get("XRES010_SKIP_FROZEN", "0") == "1"

SEASON_ORDER = ["2023-24", "2024-25", "2025-26", "2026-27"]


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------
def parse_ts(x):
    if x is None:
        return pd.NaT
    try:
        t = pd.Timestamp(x)
        if pd.isna(t):
            return pd.NaT
        if t.tzinfo is None:
            t = t.tz_localize("UTC")
        return t.tz_convert("UTC")
    except Exception:
        return pd.NaT


def norm_name(s):
    if s is None:
        return ""
    s = str(s).strip().lower()
    if "," in s:
        p = [x.strip() for x in s.split(",", 1)]
        if len(p) == 2:
            s = p[1] + " " + p[0]
    s = re.sub(r"[.'’,-]", " ", s)
    s = re.sub(r"\s+(jr|sr|ii|iii|iv|v)$", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def parse_tip(t, base_ts):
    if t is None:
        return pd.NaT
    s = str(t).strip()
    ts = parse_ts(s)
    if not pd.isna(ts):
        return ts
    m = re.match(r"(\d{1,2}):(\d{2})\s*(AM|PM)", s.upper())
    if not m:
        return pd.NaT
    h = int(m.group(1)) % 12
    mi = int(m.group(2))
    ap = m.group(3)
    if ap == "PM":
        h += 12
    base = base_ts.tz_convert("America/Los_Angeles")
    tipt = base.normalize() + pd.Timedelta(hours=h, minutes=mi)
    if tipt < base - pd.Timedelta(hours=2):
        tipt += pd.Timedelta(days=1)
    return tipt.tz_convert("UTC")


def ts_ns_array(series):
    """Return sorted int64 nanoseconds (UTC) array from a Series/List of timestamps."""
    s = pd.Series(list(series))
    if len(s) == 0:
        return np.array([], dtype="int64")
    t = pd.to_datetime(s, utc=True, errors="coerce")
    t = t.dropna()
    if len(t) == 0:
        return np.array([], dtype="int64")
    ns = t.dt.tz_convert("UTC").dt.tz_localize(None).astype("datetime64[ns]").astype("int64")
    return np.sort(ns.values)


def count_between(arr, ft, tip):
    if arr is None or len(arr) == 0 or pd.isna(ft) or pd.isna(tip):
        return 0
    lo = int(pd.Timestamp(ft).value)
    hi = int(pd.Timestamp(tip).value)
    return int(((arr > lo) & (arr <= hi)).sum())


def kalshi_fee_vec(contracts, price, rate=0.07):
    c = np.asarray(contracts, dtype=float)
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(rate * c * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def flat_dollar_roi_post_fee(outcome, price, rate=0.07):
    y = np.asarray(outcome, dtype=float)
    p = np.asarray(price, dtype=float)
    ok = np.isfinite(y) & np.isfinite(p) & (p > 0) & (p < 1)
    out = np.full(len(y), np.nan)
    pr = p[ok]
    yy = y[ok]
    contracts = 1.0 / pr
    fee = kalshi_fee_vec(contracts, pr, rate)
    profit_pre = contracts * (yy - pr)
    cap_pre = contracts * pr
    out[ok] = (profit_pre - fee) / (cap_pre + fee)
    return out


def jsonable(obj):
    if isinstance(obj, dict):
        return {str(k): jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [jsonable(v) for v in obj]
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return v if math.isfinite(v) else None
    if isinstance(obj, pd.Timestamp):
        return obj.isoformat()
    if obj is pd.NaT:
        return None
    return obj


def fmt(x, nd=3, pct=False):
    if x is None:
        return "n/a"
    try:
        v = float(x)
    except Exception:
        return "n/a"
    if not math.isfinite(v):
        return "n/a"
    if pct:
        return f"{v * 100:.{nd}f}%"
    return f"{v:.{nd}f}"


def fmt_ci(ci, nd=3, pct=False):
    if not ci or len(ci) != 2 or ci[0] is None or ci[1] is None:
        return "n/a"
    if not (math.isfinite(ci[0]) and math.isfinite(ci[1])):
        return "n/a"
    return f"[{fmt(ci[0], nd, pct)}, {fmt(ci[1], nd, pct)}]"


# ---------------------------------------------------------------------------
# Statistics: cluster bootstrap and cluster-robust OLS
# ---------------------------------------------------------------------------
def cluster_boot_mean_ci(vals, clusters, B=2000, seed=42):
    vals = np.asarray(vals, dtype=float)
    cl = np.asarray([str(c) for c in clusters])
    ok = np.isfinite(vals)
    vals, cl = vals[ok], cl[ok]
    if len(vals) == 0:
        return {"n": 0, "mean": None, "ci95": [None, None], "n_clusters": 0}
    uniq, codes = np.unique(cl, return_inverse=True)
    G = len(uniq)
    sums = np.bincount(codes, weights=vals, minlength=G)
    cnts = np.bincount(codes, minlength=G)
    rng = np.random.default_rng(seed)
    boots = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, G, G)
        den = cnts[ii].sum()
        boots[b] = sums[ii].sum() / den if den > 0 else np.nan
    boots = boots[np.isfinite(boots)]
    return {
        "n": int(len(vals)),
        "mean": float(vals.mean()),
        "ci95": [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))] if len(boots) else [None, None],
        "n_clusters": int(G),
        "mean_unweighted": float(vals.mean()),
    }


def cluster_boot_policy_diff(vals, kept_mask, clusters, B=2000, seed=43):
    """Bootstrap cluster-level difference: mean(kept) - mean(all) and mean(kept) CI."""
    vals = np.asarray(vals, dtype=float)
    kept = np.asarray(kept_mask, dtype=bool)
    cl = np.asarray([str(c) for c in clusters])
    ok = np.isfinite(vals) & kept  # kept rows must have markout
    vals_kept = vals[ok]
    cl_kept = cl[ok]
    if len(vals_kept) == 0:
        return {"n_kept": 0, "n_all": int(np.isfinite(vals).sum()), "mean_kept": None, "mean_all": None,
                "diff": None, "ci95_diff": [None, None], "ci95_kept": [None, None], "p_diff_le0": None}
    # bootstrap kept mean
    uniq_k, codes_k = np.unique(cl_kept, return_inverse=True)
    Gk = len(uniq_k)
    sums_k = np.bincount(codes_k, weights=vals_kept, minlength=Gk)
    cnts_k = np.bincount(codes_k, minlength=Gk)
    # baseline all sample
    ok_all = np.isfinite(vals)
    vals_all = vals[ok_all]
    cl_all = cl[ok_all]
    uniq_a, codes_a = np.unique(cl_all, return_inverse=True)
    Ga = len(uniq_a)
    sums_a = np.bincount(codes_a, weights=vals_all, minlength=Ga)
    cnts_a = np.bincount(codes_a, minlength=Ga)
    rng = np.random.default_rng(seed)
    boots_kept = np.empty(B)
    boots_diff = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, Gk, Gk)
        den = cnts_k[ii].sum()
        mk = sums_k[ii].sum() / den if den > 0 else np.nan
        boots_kept[b] = mk
        jj = rng.integers(0, Ga, Ga)
        dena = cnts_a[jj].sum()
        ma = sums_a[jj].sum() / dena if dena > 0 else np.nan
        boots_diff[b] = mk - ma
    bk = boots_kept[np.isfinite(boots_kept)]
    bd = boots_diff[np.isfinite(boots_diff)]
    return {
        "n_kept": int(len(vals_kept)),
        "n_all": int(len(vals_all)),
        "mean_kept": float(vals_kept.mean()),
        "mean_all": float(vals_all.mean()),
        "diff": float(vals_kept.mean() - vals_all.mean()),
        "ci95_kept": [float(np.quantile(bk, 0.025)), float(np.quantile(bk, 0.975))] if len(bk) else [None, None],
        "ci95_diff": [float(np.quantile(bd, 0.025)), float(np.quantile(bd, 0.975))] if len(bd) else [None, None],
        "p_diff_le0": float(np.mean(bd <= 0)) if len(bd) else None,
        "n_clusters_kept": int(Gk),
        "n_clusters_all": int(Ga),
    }


def ols_cluster(y, X, clusters, names):
    y = np.asarray(y, dtype=float)
    X = np.asarray(X, dtype=float)
    cl = np.asarray([str(c) for c in clusters])
    ok = np.isfinite(y) & np.isfinite(X).all(axis=1)
    y, X, cl = y[ok], X[ok], cl[ok]
    n, k = X.shape
    if n <= k:
        return {"n": int(n), "n_clusters": int(len(set(cl))), "coef": {}, "error": "too few rows"}
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    XtX_inv = np.linalg.pinv(X.T @ X)
    meat = np.zeros((k, k))
    uniq = np.unique(cl)
    G = len(uniq)
    for g in uniq:
        m = cl == g
        Xg = X[m]
        ug = resid[m]
        s = Xg.T @ ug
        meat += np.outer(s, s)
    scale = (G / max(G - 1, 1)) * ((n - 1) / max(n - k, 1))
    V = XtX_inv @ meat @ XtX_inv * scale
    se = np.sqrt(np.maximum(np.diag(V), 0.0))
    df = max(G - 1, 1)
    tcrit = stats.t.ppf(0.975, df)
    out = {"n": int(n), "n_clusters": int(G), "r2": float(1 - np.sum(resid ** 2) / np.sum((y - y.mean()) ** 2)),
           "coef": {}}
    for i, nm in enumerate(names):
        tstat = beta[i] / se[i] if se[i] > 0 else np.nan
        pval = 2 * stats.t.sf(abs(tstat), df) if math.isfinite(tstat) else None
        out["coef"][nm] = {
            "coef": float(beta[i]),
            "se": float(se[i]),
            "t": float(tstat) if math.isfinite(tstat) else None,
            "p": float(pval) if pval is not None else None,
            "ci95": [float(beta[i] - tcrit * se[i]), float(beta[i] + tcrit * se[i])],
        }
    return out


def holm_bh(pvals):
    """pvals: list of (id, p). Return adjusted dict."""
    items = [(str(i), float(p)) for i, p in pvals if p is not None and math.isfinite(float(p))]
    m = len(items)
    res = {}
    if m == 0:
        return res
    # Holm
    s = sorted(items, key=lambda x: x[1])
    prev = 0.0
    for rank, (vid, p) in enumerate(s, start=1):
        adj = min(1.0, max(prev, (m - rank + 1) * p))
        prev = adj
        res.setdefault(vid, {})["p_holm"] = float(adj)
    # BH
    prev = 1.0
    for rank in range(m, 0, -1):
        vid, p = s[rank - 1]
        adj = min(prev, p * m / rank)
        prev = adj
        res[vid]["p_bh"] = float(min(1.0, adj))
    res["_meta"] = {"n_variants": m, "method": "Holm step-down and Benjamini-Hochberg step-up"}
    return res


# ---------------------------------------------------------------------------
# Fill panel (secondary forward execution study)
# ---------------------------------------------------------------------------
PLAYER_PREFIXES = {
    "KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNBASTL", "KXNBABLK", "KXNBASTOCK",
    "KXNHLPTS", "KXNHLGOAL", "KXNHLAST",
}

NBA_TEAM_ALIASES = {
    "Atlanta Hawks": ["ATL"], "Boston Celtics": ["BOS"], "Brooklyn Nets": ["BKN"],
    "Charlotte Hornets": ["CHA"], "Chicago Bulls": ["CHI"], "Cleveland Cavaliers": ["CLE"],
    "Dallas Mavericks": ["DAL"], "Denver Nuggets": ["DEN"], "Detroit Pistons": ["DET"],
    "Golden State Warriors": ["GS", "GSW"], "Houston Rockets": ["HOU"], "Indiana Pacers": ["IND"],
    "LA Clippers": ["LAC"], "Los Angeles Lakers": ["LAL"], "Memphis Grizzlies": ["MEM"],
    "Miami Heat": ["MIA"], "Milwaukee Bucks": ["MIL"], "Minnesota Timberwolves": ["MIN"],
    "New Orleans Pelicans": ["NO", "NOP"], "New York Knicks": ["NY", "NYK"],
    "Oklahoma City Thunder": ["OKC"], "Orlando Magic": ["ORL"], "Philadelphia 76ers": ["PHI"],
    "Phoenix Suns": ["PHX"], "Portland Trail Blazers": ["POR"], "Sacramento Kings": ["SAC"],
    "San Antonio Spurs": ["SA", "SAS"], "Toronto Raptors": ["TOR"], "Utah Jazz": ["UTAH", "UTA"],
    "Washington Wizards": ["WSH", "WAS"],
}
NHL_TEAM_ALIASES = {
    "Anaheim Ducks": ["ANA"], "Boston Bruins": ["BOS"], "Buffalo Sabres": ["BUF"],
    "Calgary Flames": ["CGY"], "Carolina Hurricanes": ["CAR"], "Chicago Blackhawks": ["CHI"],
    "Colorado Avalanche": ["COL"], "Columbus Blue Jackets": ["CBJ"], "Dallas Stars": ["DAL"],
    "Detroit Red Wings": ["DET"], "Edmonton Oilers": ["EDM"], "Florida Panthers": ["FLA"],
    "Los Angeles Kings": ["LAK"], "Minnesota Wild": ["MIN"], "Montreal Canadiens": ["MTL"],
    "Nashville Predators": ["NSH"], "New Jersey Devils": ["NJD"], "New York Islanders": ["NYI"],
    "New York Rangers": ["NYR"], "Ottawa Senators": ["OTT"], "Philadelphia Flyers": ["PHI"],
    "Pittsburgh Penguins": ["PIT"], "San Jose Sharks": ["SJS"], "Seattle Kraken": ["SEA"],
    "St. Louis Blues": ["STL"], "Tampa Bay Lightning": ["TB"], "Toronto Maple Leafs": ["TOR"],
    "Utah Mammoth": ["UTA"], "Vancouver Canucks": ["VAN"], "Vegas Golden Knights": ["VGK"],
    "Washington Capitals": ["WSH"], "Winnipeg Jets": ["WPG"],
}


def build_team_alias_maps():
    alias_to_full = {}
    for dd, sport in [(NBA_TEAM_ALIASES, "nba"), (NHL_TEAM_ALIASES, "nhl")]:
        for full, aliases in dd.items():
            for a in aliases:
                alias_to_full[(a.upper(), sport)] = full
    return alias_to_full


def leg_team(sport, ticker, game, alias_to_full):
    tk = str(ticker or "")
    parts = tk.split("-")
    if len(parts) >= 3 and game:
        code = parts[2].upper()
        g = str(game).upper()
        for k in (2, 3):
            if len(g) > k:
                if code.startswith(g[:k]) and (g[:k], sport) in alias_to_full:
                    return g[:k]
                if code.startswith(g[k:]) and (g[k:], sport) in alias_to_full:
                    return g[k:]
    return None


def split_game_teams(game, sport, alias_to_full):
    g = str(game or "").upper()
    if not g:
        return []
    for k in (2, 3, 4):
        if len(g) > k:
            a, b = g[:k], g[k:]
            if (a, sport) in alias_to_full and (b, sport) in alias_to_full:
                return [a, b]
    return []


def build_injury_events():
    """Union derived injury status-change feeds + guardian archive snapshots."""
    events = []
    ne_path = REPO / "research/line_movement/kalshi_lag/cache/news_event.parquet"
    if ne_path.exists():
        ne = pd.read_parquet(ne_path)
        ne = ne[ne["kind"].isin(["injury_status", "lineup_confirmed", "starter_scratched", "goalie_confirmed"])]
        ne = ne[ne["old_status"].astype(str) != ne["new_status"].astype(str)]
        for _, r in ne.iterrows():
            t = parse_ts(r.get("first_seen_at"))
            if not pd.isna(t):
                events.append({"time": t, "player": norm_name(r.get("player")), "team": norm_name(r.get("team")),
                               "sport": str(r.get("sport") or "").lower(), "src": "news_event"})
    for fn, src, tcol in [
        ("injury_espn_events.csv", "espn", "snapshot_ts"),
        ("injury_official_events.csv", "official", "report_utc"),
        ("injury_dk_news_events.csv", "dk", "report_utc"),
    ]:
        p = HERE / fn
        if p.exists():
            d = pd.read_csv(p, low_memory=False)
            for _, r in d.iterrows():
                t = parse_ts(r.get(tcol))
                if pd.isna(t):
                    continue
                sport = str(r.get("sport") or ("nba" if src in ("official", "dk") else "")).lower()
                events.append({"time": t, "player": norm_name(r.get("player")), "team": norm_name(r.get("team")),
                               "sport": sport, "src": src})

    # Guardian injury archive snapshots (read-only json snapshots listed in index.csv)
    idx_path = REPO / "data/_guardian_injury_archive/index.csv"
    snap_times = []
    snaps = []
    if idx_path.exists():
        idx = pd.read_csv(idx_path)
        paths = [p for p in idx.get("archived_path", pd.Series(dtype=str)).dropna().unique()
                 if isinstance(p, str) and os.path.exists(p) and "receipt" not in p]
        for p in sorted(paths):
            try:
                d = json.load(open(p))
            except Exception:
                continue
            if not isinstance(d, dict) or "injuries" not in d:
                continue
            ts = parse_ts(d.get("timestamp"))
            if pd.isna(ts):
                continue
            snap_times.append(ts)
            for tm in d.get("injuries", []):
                team = norm_name(tm.get("displayName"))
                for inj in tm.get("injuries", []):
                    ath = inj.get("athlete") or {}
                    pl = norm_name(ath.get("displayName"))
                    st = inj.get("status")
                    if pl:
                        snaps.append({"time": ts, "team": team, "player": pl, "status": st})
        if snaps:
            sd = pd.DataFrame(snaps).sort_values("time")
            for (team, pl), gg in sd.groupby(["team", "player"], sort=False):
                gg = gg.drop_duplicates("time")
                sts = gg["status"].values
                tms = gg["time"].values
                for i in range(1, len(sts)):
                    if sts[i] != sts[i - 1]:
                        events.append({"time": pd.Timestamp(tms[i]), "player": pl, "team": team,
                                       "sport": "nba", "src": "guardian_archive"})

    evdf = pd.DataFrame(events)
    # scheduled report-window timestamps = official/DK report times + guardian snapshot times
    window_times = []
    for src in ("official", "dk", "guardian_archive"):
        pass
    for p in [HERE / "injury_official_events.csv", HERE / "injury_dk_news_events.csv"]:
        if p.exists():
            d = pd.read_csv(p, low_memory=False)
            if "report_utc" in d.columns:
                for x in d["report_utc"].dropna():
                    t = parse_ts(x)
                    if not pd.isna(t):
                        window_times.append(t)
    window_times.extend(snap_times)
    # unique to minute
    window_times = sorted(set(pd.Timestamp(t).floor("min") for t in window_times))

    ev_by_player = {k: ts_ns_array(g["time"]) for k, g in evdf.groupby("player")} if len(evdf) else {}
    ev_by_team = {k: ts_ns_array(g["time"]) for k, g in evdf.groupby("team")} if len(evdf) else {}
    meta = {
        "n_events_total": int(len(evdf)),
        "events_by_source": evdf["src"].value_counts().to_dict() if len(evdf) else {},
        "events_dec2026_by_source": evdf[pd.to_datetime(evdf["time"], utc=True) >= "2026-12-01"]["src"].value_counts().to_dict() if len(evdf) else {},
        "guardian_snapshots": int(len(snap_times)),
        "guardian_snapshot_times_utc": [t.isoformat() for t in snap_times],
        "report_window_times_utc_count": int(len(window_times)),
        "report_window_times_utc": [t.isoformat() for t in window_times],
    }
    return ev_by_player, ev_by_team, np.asarray([t.value for t in window_times], dtype="int64"), meta


def build_fill_panel(ev_by_player, ev_by_team, window_ns):
    alias_to_full = build_team_alias_maps()
    rows = [json.loads(l) for l in open(REPO / "data/real_kalshi_combos.jsonl")]
    fr = [r for r in rows if isinstance(r.get("fills"), list) and r["fills"]]
    rf = pd.read_csv(HERE / "rfq_fills.csv", low_memory=False).set_index("order_id")
    sl = pd.read_csv(HERE / "slq012_fill_level.csv").set_index("order_id")

    clv = pd.read_csv(REPO / "research/line_movement/clv/clv_ledger.csv", low_memory=False)
    clv = clv[clv["event_key"].notna()].copy()
    clv["key"] = clv["event_key"].astype(str) + "|" + clv["side"].astype(str).str.lower()
    clv = clv.drop_duplicates("key", keep="last").set_index("key")
    close_map = clv["close_prob"].to_dict()
    pick_ask_map = clv["pick_ask"].to_dict() if "pick_ask" in clv.columns else {}

    recs = []
    leg_records = []
    for r in fr:
        oid = r.get("order_id")
        base = parse_ts(r.get("ts_pt"))
        fills = r["fills"]
        ft = min(parse_ts(f.get("created_time")) for f in fills)
        cnts = [float(f.get("count_fp", 1) or 1) for f in fills]
        prices = [float(f.get("yes_price_dollars", np.nan)) for f in fills]
        fill_price = float(np.average(prices, weights=cnts)) if all(np.isfinite(prices)) else np.nan
        legs = r.get("legs", [])
        tips = [parse_tip(l.get("tip"), base) for l in legs]
        tips = [t for t in tips if not pd.isna(t)]
        tip_time = min(tips) if tips else ft + pd.Timedelta(hours=3)

        ttt = np.nan
        if oid in rf.index and pd.notna(rf.loc[oid, "time_to_tip_min"]):
            ttt = float(rf.loc[oid, "time_to_tip_min"])
        elif tips:
            ttt = (tip_time - ft).total_seconds() / 60.0

        ttf = np.nan
        ttf_src = None
        if oid in rf.index and pd.notna(rf.loc[oid, "quote_age_s"]):
            ttf = float(rf.loc[oid, "quote_age_s"]); ttf_src = "rfq_fills.quote_age_s"
        if not np.isfinite(ttf) and r.get("quote_age_s") is not None:
            try:
                ttf = float(r.get("quote_age_s")); ttf_src = "row.quote_age_s"
            except Exception:
                pass
        if not np.isfinite(ttf) and r.get("chosen_quote_age_s") is not None:
            try:
                ttf = float(r.get("chosen_quote_age_s")); ttf_src = "row.chosen_quote_age_s"
            except Exception:
                pass

        cents, los, cov = [], [], 0
        pe, te = 0, 0
        n_player = 0
        games = []
        combo_close_probs = []
        leg_close_covered = 0
        for l in legs:
            tk = str(l.get("ticker") or l.get("market_ticker") or "")
            side = str(l.get("side") or "yes").lower()
            game = str(l.get("game") or "")
            sport = str(l.get("sport") or "").lower()
            if game:
                games.append(game)
            ep = None
            for fld in ["side_ask", "ask", "live_ask"]:
                if l.get(fld) is not None:
                    try:
                        ep = float(l[fld])
                    except Exception:
                        ep = None
                    break
            if ep is None or not (np.isfinite(ep) and 0 < ep < 1):
                pa = pick_ask_map.get(tk + "|" + side)
                if pa is not None and np.isfinite(pa) and 0 < pa < 1:
                    ep = float(pa)
            cp = close_map.get(tk + "|" + side)
            cp_ok = cp is not None and np.isfinite(cp) and 0 < cp < 1
            if cp_ok and ep is not None and np.isfinite(ep) and 0 < ep < 1:
                cov += 1
                cents.append((cp - ep) * 100.0)
                los.append(math.log(cp / (1 - cp)) - math.log(ep / (1 - ep)))
                leg_close_covered += 1
                combo_close_probs.append(cp)
            elif ep is not None and np.isfinite(ep) and 0 < ep < 1:
                combo_close_probs.append(ep)  # conservative imputation for combo probability only
            else:
                combo_close_probs.append(np.nan)
            # leg-level record
            leg_records.append({
                "order_id": oid, "ticker": tk, "side": side, "game": game, "sport": sport,
                "leg": l.get("leg"), "tip": l.get("tip"), "entry": ep, "close_prob": cp if cp_ok else np.nan,
            })
            # injury events between fill and leg tip
            lt = parse_tip(l.get("tip"), base)
            if pd.isna(lt):
                lt = tip_time
            pref = tk.split("-")[0]
            if pref in PLAYER_PREFIXES:
                n_player += 1
                pname = norm_name(l.get("leg"))
                pe += count_between(ev_by_player.get(pname), ft, lt)
                tm = leg_team(sport, tk, game, alias_to_full)
                fn = alias_to_full.get((tm, sport)) if tm else None
                if fn:
                    te += count_between(ev_by_team.get(norm_name(fn)), ft, lt)
            else:
                for tm in split_game_teams(game, sport, alias_to_full):
                    fn = alias_to_full.get((tm, sport))
                    if fn:
                        te += count_between(ev_by_team.get(norm_name(fn)), ft, lt)

        if games:
            vc = pd.Series(games).value_counts().values
            shares = vc / vc.sum()
            hhi = float((shares ** 2).sum())
            conc = float(shares.max())
            ng = int(len(vc))
            primary_game = str(pd.Series(games).mode().iloc[0])
        else:
            hhi = conc = np.nan
            ng = 0
            primary_game = str(oid)
        combo_close_prob = float(np.prod(combo_close_probs)) if combo_close_probs and all(np.isfinite(combo_close_probs)) else np.nan

        # settled outcome / realized ROI
        won = np.nan
        roi = np.nan
        sst = None
        if oid in sl.index:
            row = sl.loc[oid]
            if isinstance(row, pd.DataFrame):
                row = row.iloc[0]
            sst = row.get("settlement_status")
            roi = row.get("realized_roi_per_stake")
            so = row.get("settled_outcome")
            if pd.notna(so):
                won = 1.0 if float(so) == 1.0 else 0.0
        if not np.isfinite(won) and oid in rf.index and pd.notna(rf.loc[oid, "won"]):
            w = rf.loc[oid, "won"]
            won = 1.0 if (w is True or str(w).lower() == "true" or w == 1) else 0.0
        fill_fair_a = np.nan
        if oid in rf.index and pd.notna(rf.loc[oid, "fill_fair_a"]):
            fill_fair_a = float(rf.loc[oid, "fill_fair_a"])

        # global scheduled report-window proximity
        win_flags = {}
        if not pd.isna(ft) and len(window_ns):
            diffs = np.abs(window_ns.astype("int64") - int(ft.value)) / 60e9
            for x in (15, 30, 60):
                win_flags[f"window_{x}"] = bool((diffs <= x).any())
        else:
            for x in (15, 30, 60):
                win_flags[f"window_{x}"] = False

        rec = {
            "order_id": oid, "date": base.strftime("%Y-%m-%d") if not pd.isna(base) else None,
            "fill_time": ft, "tip_time": tip_time, "ttt_min": ttt, "ttf_s": ttf, "ttf_src": ttf_src,
            "n_legs": len(legs), "n_player_legs": n_player, "cov_legs": cov,
            "cov_frac": cov / max(len(legs), 1),
            "mk_cents": float(np.mean(cents)) if cents else np.nan,
            "mk_lo_sum": float(sum(los)) if los else np.nan,
            "mk_lo_mean": float(np.mean(los)) if los else np.nan,
            "primary_game": primary_game, "hhi_game": hhi, "conc_max_game": conc, "n_games": ng,
            "player_event": bool(pe > 0), "teammate_event": bool(te > 0),
            "injury_event_between": bool((pe + te) > 0), "n_events": int(pe + te),
            "won": won, "realized_roi_per_stake": roi, "settlement_status": sst,
            "fill_price": fill_price, "fill_fair_a": fill_fair_a,
            "combo_close_prob": combo_close_prob,
            "combo_mk_cents": (combo_close_prob - fill_price) * 100.0 if (np.isfinite(combo_close_prob) and np.isfinite(fill_price)) else np.nan,
            "report_window_15": win_flags["window_15"], "report_window_30": win_flags["window_30"],
            "report_window_60": win_flags["window_60"],
            "fill_time_ns": int(ft.value) if not pd.isna(ft) else None,
        }
        recs.append(rec)

    df = pd.DataFrame(recs)
    legs_df = pd.DataFrame(leg_records)

    # +5m / +30m markout from ladder cache (Oct21-Dec8 2026 snapshots)
    ladder_files = sorted(glob.glob(str(REPO / "research/line_movement/kalshi_lag/cache/ladder_*.parquet")))
    tickers = set(legs_df["ticker"].dropna().astype(str))
    frames = []
    for f in ladder_files:
        try:
            d = pd.read_parquet(f, columns=["ticker", "fetched_at", "yes_bid", "yes_ask"])
        except Exception:
            continue
        d = d[d["ticker"].isin(tickers)]
        if len(d):
            frames.append(d)
    lad = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    ladder_cov_rows = 0
    if len(lad):
        _fts = pd.to_datetime(lad["fetched_at"], utc=True, errors="coerce")
        lad["ts_ns"] = _fts.dt.tz_convert("UTC").dt.tz_localize(None).astype("datetime64[ns]").astype("int64")
        lad = lad.dropna(subset=["ts_ns"])
        by_tk = {}
        for tk, g in lad.groupby("ticker"):
            g = g.sort_values("ts_ns")
            by_tk[str(tk)] = (g["ts_ns"].values.astype("int64"),
                              g[["yes_bid", "yes_ask"]].to_numpy(dtype=float))
        for off, tol_min, col_c in [(5, 15, "mk_5m_cents"), (30, 20, "mk_30m_cents")]:
            vals_c, vals_lo, cov_fracs, covered_any = [], [], [], []
            for _, r in df.iterrows():
                ft = r["fill_time"]
                if pd.isna(ft):
                    vals_c.append(np.nan); vals_lo.append(np.nan); cov_fracs.append(np.nan); covered_any.append(False)
                    continue
                target = int(ft.value) + off * 60 * 10 ** 9
                lg = legs_df[legs_df["order_id"] == r["order_id"]]
                cs, ls, c = [], [], 0
                for _, lr in lg.iterrows():
                    tk = str(lr["ticker"])
                    if tk not in by_tk:
                        continue
                    ep = lr["entry"]
                    if ep is None or not np.isfinite(ep) or not (0 < ep < 1):
                        continue
                    arr, ba = by_tk[tk]
                    idx = np.searchsorted(arr, target)
                    cand = []
                    if idx < len(arr):
                        cand.append(idx)
                    if idx > 0:
                        cand.append(idx - 1)
                    best = None
                    for j in cand:
                        dt = abs((arr[j] - target) / 60e9)
                        if best is None or dt < best[0]:
                            best = (dt, j)
                    if best is None or best[0] > tol_min:
                        continue
                    yb, ya = ba[best[1]]
                    if not (np.isfinite(yb) and np.isfinite(ya)):
                        continue
                    mid = (yb + ya) / 2.0
                    p_side = mid if str(lr["side"]).lower() == "yes" else 1.0 - mid
                    if not (0 < p_side < 1):
                        continue
                    c += 1
                    cs.append((p_side - ep) * 100.0)
                    ls.append(math.log(p_side / (1 - p_side)) - math.log(ep / (1 - ep)))
                vals_c.append(float(np.mean(cs)) if cs else np.nan)
                vals_lo.append(float(sum(ls)) if ls else np.nan)
                cov_fracs.append(c / max(int(r["n_legs"]), 1))
                covered_any.append(c > 0)
            df[col_c] = vals_c
            df[f"mk_{off}m_lo_sum"] = vals_lo
            df[f"cov_frac_{off}m"] = cov_fracs
            df[f"covered_{off}m"] = covered_any
    else:
        for off in (5, 30):
            df[f"mk_{off}m_cents"] = np.nan
            df[f"mk_{off}m_lo_sum"] = np.nan
            df[f"cov_frac_{off}m"] = np.nan
            df[f"covered_{off}m"] = False

    meta = {
        "n_fill_orders": int(len(df)),
        "n_individual_fills": int(sum(len(r["fills"]) for r in fr)),
        "date_min": str(df["date"].min()), "date_max": str(df["date"].max()),
        "markout_close_any_n": int(df["mk_cents"].notna().sum()),
        "markout_close_cov50_n": int((df["cov_frac"] >= 0.5).sum()),
        "markout_close_cov80_n": int((df["cov_frac"] >= 0.8).sum()),
        "ttf_n": int(df["ttf_s"].notna().sum()),
        "ttt_n": int(df["ttt_min"].notna().sum()),
        "settled_n": int(df["won"].notna().sum()),
        "wins": int(df["won"].fillna(0).sum()),
        "ladder_fill_orders_any": int(df["covered_5m"].sum()),
        "ladder_fill_orders_cov50": int((df["cov_frac_5m"] >= 0.5).sum()),
        "ladder_note": "Ladder cache covers Oct21-Dec8 2026 only; fills <= Dec8: 62.",
        "injury_rows_player": int(df["player_event"].sum()),
        "injury_rows_teammate": int(df["teammate_event"].sum()),
        "injury_rows_any": int(df["injury_event_between"].sum()),
        "report_window_rows_15": int(df["report_window_15"].sum()),
        "report_window_rows_30": int(df["report_window_30"].sum()),
        "report_window_rows_60": int(df["report_window_60"].sum()),
        "markout_cents_mean_all": float(df["mk_cents"].mean()),
        "markout_cents_mean_cov50": float(df.loc[df["cov_frac"] >= 0.5, "mk_cents"].mean()),
        "markout_logodds_mean_cov50": float(df.loc[df["cov_frac"] >= 0.5, "mk_lo_mean"].mean()),
    }
    return df, legs_df, meta


def fill_summaries(df):
    out = {}
    # coverage thresholds
    for label, mask in [
        ("any", df["cov_frac"] > 0),
        ("cov50", df["cov_frac"] >= 0.5),
        ("cov80", df["cov_frac"] >= 0.8),
    ]:
        s = df[mask]
        out[f"close_{label}"] = {
            "n": int(len(s)),
            "mean_cents": float(s["mk_cents"].mean()),
            "median_cents": float(s["mk_cents"].median()),
            "mean_logodds_legmean": float(s["mk_lo_mean"].mean()),
            "mean_logodds_sum": float(s["mk_lo_sum"].mean()),
            "mean_combo_cents": float(s["combo_mk_cents"].mean()) if s["combo_mk_cents"].notna().any() else None,
            "game_cluster": cluster_boot_mean_ci(s["mk_cents"], s["primary_game"]),
            "date_cluster": cluster_boot_mean_ci(s["mk_cents"], s["date"]),
        }
    # +5m/+30m
    for off in (5, 30):
        s = df[df[f"cov_frac_{off}m"] >= 0.5]
        out[f"markout_{off}m_cov50"] = {
            "n": int(len(s)),
            "mean_cents": float(s[f"mk_{off}m_cents"].mean()) if len(s) else None,
            "mean_logodds_sum": float(s[f"mk_{off}m_lo_sum"].mean()) if len(s) else None,
            "game_cluster": cluster_boot_mean_ci(s[f"mk_{off}m_cents"], s["primary_game"]) if len(s) else None,
            "date_cluster": cluster_boot_mean_ci(s[f"mk_{off}m_cents"], s["date"]) if len(s) else None,
        }
    # time_to_tip buckets (cov50 primary, any secondary)
    bins = [-1e9, 15, 30, 60, 120, 240, 1e9]
    labels = ["<15m", "15-30m", "30-60m", "60-120m", "120-240m", ">240m"]
    df = df.copy()
    df["ttt_bucket"] = pd.cut(df["ttt_min"], bins=bins, labels=labels)
    bucket_rows = []
    for lab in labels:
        s = df[(df["ttt_bucket"] == lab) & (df["cov_frac"] >= 0.5)]
        sa = df[(df["ttt_bucket"] == lab)]
        bucket_rows.append({
            "bucket": lab, "n_all": int(len(sa)), "n_cov50": int(len(s)),
            "mean_cents": float(s["mk_cents"].mean()) if len(s) else None,
            "game_cluster": cluster_boot_mean_ci(s["mk_cents"], s["primary_game"]) if len(s) else None,
            "date_cluster": cluster_boot_mean_ci(s["mk_cents"], s["date"]) if len(s) else None,
            "mean_ttf_s": float(sa["ttf_s"].mean()) if sa["ttf_s"].notna().any() else None,
            "injury_share": float(sa["injury_event_between"].mean()) if len(sa) else None,
        })
    out["by_time_to_tip"] = bucket_rows

    # injury event comparison
    cov = df[df["cov_frac"] >= 0.5]
    inj = cov[cov["injury_event_between"]]
    noinj = cov[~cov["injury_event_between"]]
    out["injury_event_between"] = {
        "n_inj": int(len(inj)), "mean_inj": float(inj["mk_cents"].mean()) if len(inj) else None,
        "n_noinj": int(len(noinj)), "mean_noinj": float(noinj["mk_cents"].mean()) if len(noinj) else None,
        "diff": float(inj["mk_cents"].mean() - noinj["mk_cents"].mean()) if len(inj) and len(noinj) else None,
        "inj_game_cluster": cluster_boot_mean_ci(inj["mk_cents"], inj["primary_game"]) if len(inj) else None,
        "noinj_game_cluster": cluster_boot_mean_ci(noinj["mk_cents"], noinj["primary_game"]) if len(noinj) else None,
    }

    # concentration terciles/binary
    cov2 = cov[cov["hhi_game"].notna()].copy()
    if len(cov2):
        q1, q2 = cov2["hhi_game"].quantile([1 / 3, 2 / 3])
        cov2["conc_group"] = np.where(cov2["hhi_game"] <= q1, "low", np.where(cov2["hhi_game"] <= q2, "mid", "high"))
        crows = []
        for g in ["low", "mid", "high"]:
            s = cov2[cov2["conc_group"] == g]
            crows.append({"group": g, "n": int(len(s)), "mean_cents": float(s["mk_cents"].mean()) if len(s) else None,
                          "hhi_min": float(s["hhi_game"].min()) if len(s) else None,
                          "hhi_max": float(s["hhi_game"].max()) if len(s) else None})
        out["by_hhi_game_tercile"] = crows
        out["hhi_thresholds"] = [float(q1), float(q2)]
    return out


def fill_regressions(df):
    cov = df[df["cov_frac"] >= 0.5].copy()
    bin_labels = ["<15m", "15-30m", "30-60m", "60-120m", "120-240m", ">240m"]
    cov["ttt_bucket"] = pd.cut(cov["ttt_min"], bins=[-1e9, 15, 30, 60, 120, 240, 1e9], labels=bin_labels)
    # reference bucket = >240m
    ref = ">240m"
    dum_names = [f"ttt_{b}" for b in bin_labels if b != ref]
    def make_X(d):
        X = [np.ones(len(d))]
        for b in bin_labels:
            if b == ref:
                continue
            X.append((d["ttt_bucket"] == b).astype(float).values)
        X.append(d["injury_event_between"].astype(float).values)
        X.append(d["hhi_game"].astype(float).values)
        return np.column_stack(X)
    names = ["intercept"] + dum_names + ["injury_event_between", "hhi_game"]

    out = {}
    mask_a = cov["mk_cents"].notna() & cov["hhi_game"].notna()
    ya = cov.loc[mask_a, "mk_cents"].values
    Xa = make_X(cov[mask_a])
    out["model_A_markout_cents"] = {
        "outcome": "close markout cents (leg mean)",
        "terms": names,
        "game_cluster": ols_cluster(ya, Xa, cov.loc[mask_a, "primary_game"], names),
        "date_cluster": ols_cluster(ya, Xa, cov.loc[mask_a, "date"], names),
    }
    # Model B adds log(1 + time_to_fill seconds)
    mask_b = mask_a & cov["ttf_s"].notna() & (cov["ttf_s"] >= 0)
    Xb_base = make_X(cov[mask_b])
    Xb = np.column_stack([Xb_base, np.log1p(cov.loc[mask_b, "ttf_s"].values)])
    names_b = names + ["log1p_time_to_fill_s"]
    yb = cov.loc[mask_b, "mk_cents"].values
    out["model_B_markout_cents_with_ttf"] = {
        "outcome": "close markout cents (leg mean)",
        "terms": names_b,
        "game_cluster": ols_cluster(yb, Xb, cov.loc[mask_b, "primary_game"], names_b),
        "date_cluster": ols_cluster(yb, Xb, cov.loc[mask_b, "date"], names_b),
    }
    # Model C log-odds sum
    mask_c = mask_b & cov["mk_lo_sum"].notna()
    if mask_c.any():
        Xc = np.column_stack([make_X(cov[mask_c]), np.log1p(cov.loc[mask_c, "ttf_s"].values)])
        yc = cov.loc[mask_c, "mk_lo_sum"].values
        out["model_C_markout_logodds_sum_with_ttf"] = {
            "outcome": "close markout log-odds (sum over covered legs)",
            "terms": names_b,
            "game_cluster": ols_cluster(yc, Xc, cov.loc[mask_c, "primary_game"], names_b),
            "date_cluster": ols_cluster(yc, Xc, cov.loc[mask_c, "date"], names_b),
        }
    return out


def fill_policy_sim(df):
    """Historical policy simulation on forward fills: all and held-out test (date >= 2026-12-08)."""
    test = df[df["date"] >= "2026-12-08"].copy()
    cov50 = df["cov_frac"] >= 0.5
    rules = {
        "baseline": lambda d: np.ones(len(d), dtype=bool),
        "late_take_T15": lambda d: d["ttt_min"].values < 15,
        "late_take_T30": lambda d: d["ttt_min"].values < 30,
        "late_take_T60": lambda d: d["ttt_min"].values < 60,
        "late_take_T120": lambda d: d["ttt_min"].values < 120,
        "cancel_injury_event": lambda d: ~d["injury_event_between"].values.astype(bool),
        "cancel_window_15": lambda d: ~d["report_window_15"].values.astype(bool),
        "cancel_window_30": lambda d: ~d["report_window_30"].values.astype(bool),
        "cancel_window_60": lambda d: ~d["report_window_60"].values.astype(bool),
    }
    out = {}
    for scope_name, scope in [("all", df), ("test_dec8_17", test)]:
        scope_rows = []
        base_mask = scope["cov_frac"].values >= 0.5
        for name, fn in rules.items():
            keep = np.asarray(fn(scope), dtype=bool)
            keep_cov = keep & base_mask
            # markout (cov50) improvement vs all cov50 fills in scope
            diff_game = cluster_boot_policy_diff(scope["mk_cents"].values, keep_cov, scope["primary_game"].values)
            diff_date = cluster_boot_policy_diff(scope["mk_cents"].values, keep_cov, scope["date"].values)
            # realized ROI on settled fills in scope
            roi_vals = scope["realized_roi_per_stake"].values
            keep_roi = keep & np.isfinite(roi_vals)
            roi_game = cluster_boot_policy_diff(roi_vals, keep_roi, scope["primary_game"].values)
            roi_date = cluster_boot_policy_diff(roi_vals, keep_roi, scope["date"].values)
            scope_rows.append({
                "variant": name,
                "n_scope": int(len(scope)),
                "n_kept": int(keep.sum()),
                "n_kept_cov50": int(keep_cov.sum()),
                "n_settled_kept": int(keep_roi.sum()),
                "markout_game": diff_game,
                "markout_date": diff_date,
                "roi_game": roi_game,
                "roi_date": roi_date,
            })
        out[scope_name] = scope_rows
    return out


# ---------------------------------------------------------------------------
# Primary full-season walk-forward evaluation (historical proxy)
# ---------------------------------------------------------------------------
def build_primary_panel():
    d = pd.read_csv(HERE / "fbq137_book_time_to_tip_calibration_consensus_export.csv")
    idcols = ["sport", "season", "event_id", "gid", "date", "market", "player", "pkey", "line_r", "outcome"]
    d["snapshot_ts"] = pd.to_datetime(d["snapshot_ts"], utc=True, errors="coerce")
    e = (d[d["bucket"] == "early"].sort_values("snapshot_ts")
         .groupby(idcols)
         .agg(p_e=("p", "last"), pi_e=("p_impl", "last"), mtt_e=("mtt", "last"),
              nb_e=("n_books", "last"), ts_e=("snapshot_ts", "last")).reset_index())
    l = (d[d["bucket"] == "late"].sort_values("snapshot_ts")
         .groupby(idcols)
         .agg(p_l=("p", "last"), pi_l=("p_impl", "last"), mtt_l=("mtt", "last"),
              nb_l=("n_books", "last"), ts_l=("snapshot_ts", "last")).reset_index())
    m = e.merge(l, on=idcols, how="inner")
    m["mk_p_pp"] = (m["p_l"] - m["p_e"]) * 100.0
    m["mk_pi_pp"] = (m["pi_l"] - m["pi_e"]) * 100.0
    m["mk_lo"] = np.log(m["p_l"] / (1 - m["p_l"])) - np.log(m["p_e"] / (1 - m["p_e"]))
    m["date"] = pd.to_datetime(m["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    m["gid"] = m["gid"].astype(str)

    # Merge fs_nba_base line-move features (full-season NBA player-prop parquet)
    nba_base_path = HERE / "fs_nba_base.parquet"
    if nba_base_path.exists():
        b = pd.read_parquet(nba_base_path, columns=["season", "gid", "market", "player", "line", "has_move", "move", "max_span", "open_med"])
        b["pkey"] = b["player"].astype(str).str.lower().str.strip()
        b["gid"] = b["gid"].astype(str)
        b = b.drop_duplicates(["season", "gid", "pkey", "market", "line"], keep="last")
        m["gid"] = m["gid"].astype(str)
        m = m.merge(
            b[["season", "gid", "pkey", "market", "line", "has_move", "move", "max_span", "open_med"]],
            left_on=["season", "gid", "pkey", "market", "line_r"],
            right_on=["season", "gid", "pkey", "market", "line"], how="left",
        )
    else:
        m["has_move"] = np.nan
        m["move"] = np.nan
        m["max_span"] = np.nan
        m["open_med"] = np.nan
    m["news_move_group"] = np.where(
        (m["has_move"] == True) & (m["move"] < -0.5), "adverse_up",
        np.where((m["has_move"] == True) & (m["move"] > 0.5), "favorable_down",
                 np.where(m["has_move"] == True, "other_move", "no_move_or_unmatched")))
    m["line_move_adverse"] = (m["news_move_group"] == "adverse_up").astype(bool)

    # Full-season fs_parlay_legs cross-check (NBA main lines joined to fs_nba_base moves)
    crosscheck = {}
    fpl_path = HERE / "fs_parlay_legs.parquet"
    if fpl_path.exists() and nba_base_path.exists():
        f = pd.read_parquet(fpl_path, columns=["season", "date", "gid", "player_key", "market", "side", "line", "alt_dist", "ask", "fair", "hit", "sport"])
        f = f[(f["season"].isin(["2023-24", "2024-25", "2025-26"])) & (f["alt_dist"] == 0) & (f["side"] == "YES") & (f["sport"] == "NBA")].copy()
        mmap = {"pts": "player_points", "reb": "player_rebounds", "ast": "player_assists", "tpm": "player_threes"}
        f["market_nb"] = f["market"].map(mmap)
        f["gid"] = f["gid"].astype(str)
        f["pkey"] = f["player_key"].astype(str).str.lower().str.strip()
        f["date"] = pd.to_datetime(f["date"], errors="coerce").dt.strftime("%Y-%m-%d")
        b = pd.read_parquet(nba_base_path, columns=["season", "gid", "market", "player", "line", "has_move", "move"])
        b["pkey"] = b["player"].astype(str).str.lower().str.strip()
        b["gid"] = b["gid"].astype(str)
        b = b.drop_duplicates(["season", "gid", "pkey", "market", "line"], keep="last")
        f2 = f.merge(b[["season", "gid", "pkey", "market", "line", "has_move", "move"]],
                     left_on=["season", "gid", "pkey", "market_nb", "line"],
                     right_on=["season", "gid", "pkey", "market", "line"], how="left")
        f2["grp"] = np.where((f2["has_move"] == True) & (f2["move"] < -0.5), "adverse_up",
                             np.where((f2["has_move"] == True) & (f2["move"] > 0.5), "favorable_down",
                                      np.where(f2["has_move"] == True, "other_move", "no_move_or_unmatched")))
        f2["roi_post"] = flat_dollar_roi_post_fee(f2["hit"].values, f2["ask"].values)
        rows = []
        for season in ["2023-24", "2024-25", "2025-26"]:
            for grp in ["all", "adverse_up", "favorable_down", "no_move_or_unmatched"]:
                ss = f2[f2["season"] == season] if grp == "all" else f2[(f2["season"] == season) & (f2["grp"] == grp)]
                if len(ss) == 0:
                    continue
                rows.append({
                    "season": season, "group": grp, "n": int(len(ss)),
                    "hit_rate": float(ss["hit"].mean()),
                    "mean_ask": float(ss["ask"].mean()),
                    "mean_fair": float(ss["fair"].mean()),
                    "roi_pre_fee": float((ss["hit"] - ss["ask"]).mean() / ss["ask"].mean()) if ss["ask"].mean() > 0 else None,
                    "roi_post_fee": float(np.nanmean(ss["roi_post"])) if ss["roi_post"].notna().any() else None,
                })
        crosscheck["fs_parlay_legs_nba_main_yes"] = rows
    return m, crosscheck


def primary_fold_metadata(m):
    folds = []
    # fold 1: train 2023-24 (no early snapshot pairs) -> test 2024-25 (fixed pre-registered T=60)
    tr1 = m[m["season"] == "2023-24"]
    # fallback date range for train from raw export (late rows exist in 2023-24)
    raw = pd.read_csv(HERE / "fbq137_book_time_to_tip_calibration_consensus_export.csv", usecols=["season", "date"])
    tr1_dates = pd.to_datetime(raw[raw["season"] == "2023-24"]["date"], errors="coerce")
    te1 = m[m["season"] == "2024-25"]
    folds.append({
        "fold": 1, "train_seasons": ["2023-24"], "test_season": "2024-25",
        "n_train_paired": int(len(tr1)), "n_test_paired": int(len(te1)),
        "train_max_date": str(tr1_dates.max().date()) if tr1_dates.notna().any() else None,
        "test_min_date": str(pd.to_datetime(te1["date"]).min().date()) if len(te1) else None,
        "late_take_T": 60, "fit_note": "No early-bucket rows exist in 2023-24 training; pre-registered T=60 used.",
    })
    # fold 2: train 2023-24..2024-25 -> test 2025-26
    tr2 = m[m["season"].isin(["2023-24", "2024-25"])]
    te2 = m[m["season"] == "2025-26"]
    best_t2, _ = select_late_take_T(tr2)
    folds.append({
        "fold": 2, "train_seasons": ["2023-24", "2024-25"], "test_season": "2025-26",
        "n_train_paired": int(len(tr2)), "n_test_paired": int(len(te2)),
        "train_max_date": str(pd.to_datetime(tr2["date"]).max().date()) if len(tr2) else None,
        "test_min_date": str(pd.to_datetime(te2["date"]).min().date()),
        "late_take_T": int(best_t2), "fit_note": "T selected on train paired rows by late-entry post-fee ROI.",
    })
    # fold 3: train 2023-24..2025-26 -> test 2026-27 YTD
    tr3 = m[m["season"].isin(["2023-24", "2024-25", "2025-26"])]
    te3 = m[m["season"] == "2026-27"]
    best_t3, _ = select_late_take_T(tr3)
    folds.append({
        "fold": 3, "train_seasons": ["2023-24", "2024-25", "2025-26"], "test_season": "2026-27",
        "n_train_paired": int(len(tr3)), "n_test_paired": int(len(te3)),
        "train_max_date": str(pd.to_datetime(tr3["date"]).max().date()) if len(tr3) else None,
        "test_min_date": str(pd.to_datetime(te3["date"]).min().date()) if len(te3) else None,
        "late_take_T": int(best_t3), "fit_note": "T selected on train paired rows by late-entry post-fee ROI; 2026-27 YTD test.",
    })
    return folds


def select_late_take_T(train_df):
    best_t, best_val = 60, -1e9
    vals = {}
    for T in (15, 30, 60, 120):
        s = train_df[train_df["mtt_l"] < T]
        if len(s) == 0:
            continue
        roi = np.nanmean(flat_dollar_roi_post_fee(s["outcome"].values, s["pi_l"].values))
        vals[T] = float(roi) if math.isfinite(roi) else -1e9
        if vals[T] > best_val:
            best_val, best_t = vals[T], T
    return best_t, vals


def primary_variant_frames(m, folds):
    """Return dict variant -> canonical preds DataFrame and improvement stats."""
    test_seasons = ["2024-25", "2025-26", "2026-27"]
    test = m[m["season"].isin(test_seasons)].copy()
    out = {}

    def base_frame(src, entry="early"):
        if entry == "early":
            return pd.DataFrame({
                "outcome": src["outcome"].astype(int),
                "date": src["date"].values,
                "p_market": src["pi_e"].values,
                "p_model": src["p_e"].values,
                "p_close": src["pi_l"].values,
                "fee_type": "taker",
                "split": "test",
                "gid": src["gid"].values,
            })
        else:
            return pd.DataFrame({
                "outcome": src["outcome"].astype(int),
                "date": src["date"].values,
                "p_market": src["pi_l"].values,
                "p_model": src["p_l"].values,
                "p_close": src["pi_l"].values,
                "fee_type": "taker",
                "split": "test",
                "gid": src["gid"].values,
            })

    out["primary_baseline_early"] = {
        "preds": base_frame(test, "early"),
        "markout": (test["p_l"] - test["p_e"]).values * 100.0,
        "entry_kind": "early consensus snapshot (mtt ~364+ min)",
    }
    for T in (15, 30, 60, 120):
        s = test[test["mtt_l"] < T].copy()
        out[f"primary_late_take_T{T}"] = {
            "preds": base_frame(s, "late"),
            "markout": np.zeros(len(s)),  # entry at late snapshot; close = late snapshot
            "entry_kind": f"late consensus snapshot (mtt < {T} min)",
            "matched_early_markout": ((s["p_l"] - s["p_e"]).values * 100.0),
            "matched_gid": s["gid"].values,
            "matched_date": s["date"].values,
        }
    # walk-forward selected T per fold
    T_by_season = {f["test_season"]: int(f["late_take_T"]) for f in folds}
    parts = []
    for season in test_seasons:
        T = T_by_season.get(season, 60)
        parts.append(test[(test["season"] == season) & (test["mtt_l"] < T)])
    swf = pd.concat(parts, ignore_index=True) if parts else test.iloc[0:0]
    out["primary_late_take_wf"] = {
        "preds": base_frame(swf, "late"),
        "markout": np.zeros(len(swf)),
        "entry_kind": "walk-forward-selected T per test season",
        "matched_early_markout": ((swf["p_l"] - swf["p_e"]).values * 100.0),
        "matched_gid": swf["gid"].values,
        "matched_date": swf["date"].values,
    }
    # historical news-proxy cancel (ex-post line-move proxy; direction check only)
    keep_cancel = ~test["line_move_adverse"].values.astype(bool)
    sc = test[keep_cancel].copy()
    out["primary_cancel_news_move_proxy"] = {
        "preds": base_frame(sc, "early"),
        "markout": ((sc["p_l"] - sc["p_e"]).values * 100.0),
        "entry_kind": "early consensus snapshot, excluding NBA adverse closing line-move proxy",
        "baseline_all_markout": ((test["p_l"] - test["p_e"]).values * 100.0),
        "baseline_gid": test["gid"].values,
        "baseline_date": test["date"].values,
    }
    return out, test


def primary_summary_stats(m, variant_frames, test):
    out = {}
    base_mk = ((test["p_l"] - test["p_e"]).values * 100.0)
    for name, v in variant_frames.items():
        preds = v["preds"]
        mk = np.asarray(v["markout"], dtype=float)
        row = {
            "entry_kind": v.get("entry_kind"),
            "n": int(len(preds)),
            "mean_markout_pp": float(np.nanmean(mk)) if len(mk) and np.isfinite(mk).any() else None,
            "markout_src": "late_pi - early_pi (prob points)" if "baseline" not in name and "cancel" not in name else "late_pi - early_pi (prob points)",
        }
        if name.startswith("primary_late_take_T") or name == "primary_late_take_wf":
            # paired improvement vs early baseline on the same rows
            early_mk = np.asarray(v["matched_early_markout"], dtype=float)
            gid = v["matched_gid"]
            date = v["matched_date"]
            diff = mk - early_mk  # late (0) - early
            row["paired_early_markout_pp"] = float(np.nanmean(early_mk)) if len(early_mk) else None
            row["improvement_vs_early_pp"] = float(np.nanmean(diff)) if len(diff) else None
            row["improvement_game_cluster"] = cluster_boot_mean_ci(diff, gid)
            row["improvement_date_cluster"] = cluster_boot_mean_ci(diff, date)
        elif name == "primary_cancel_news_move_proxy":
            base_mk_cancel = np.asarray(v.get("baseline_all_markout", []), dtype=float)
            base_gid = v.get("baseline_gid", [])
            base_date = v.get("baseline_date", [])
            row["baseline_all_markout_pp"] = float(np.nanmean(base_mk_cancel)) if len(base_mk_cancel) else None
            row["improvement_vs_early_pp"] = float(np.nanmean(mk) - np.nanmean(base_mk_cancel)) if len(mk) and len(base_mk_cancel) else None
            # bootstrap cluster diff: kept rows are subset of baseline
            # use kept mask on test
            kept_mask = (~test["line_move_adverse"].values.astype(bool))
            row["improvement_game_cluster"] = cluster_boot_policy_diff(base_mk_cancel, kept_mask, base_gid)
            row["improvement_date_cluster"] = cluster_boot_policy_diff(base_mk_cancel, kept_mask, base_date)
        out[name] = row
    # per-season baseline/late summary
    season_rows = []
    for season in ["2024-25", "2025-26", "2026-27"]:
        s = test[test["season"] == season]
        if len(s) == 0:
            continue
        mk = (s["p_l"] - s["p_e"]).values * 100.0
        season_rows.append({
            "season": season, "sport_mix": s["sport"].value_counts().to_dict(),
            "n": int(len(s)), "mean_markout_pp": float(np.nanmean(mk)),
            "median_markout_pp": float(np.nanmedian(mk)),
            "mean_logodds": float(np.nanmean(s["mk_lo"].values)),
            "game_cluster": cluster_boot_mean_ci(mk, s["gid"].values),
            "date_cluster": cluster_boot_mean_ci(mk, s["date"].values),
            "mean_early_pi": float(s["pi_e"].mean()), "mean_late_pi": float(s["pi_l"].mean()),
            "mean_mtt_e": float(s["mtt_e"].mean()), "mean_mtt_l": float(s["mtt_l"].mean()),
        })
    out["_by_season"] = season_rows
    # news-move-group summary by season (NBA merged)
    mv_rows = []
    for season in ["2024-25", "2025-26"]:
        s = m[(m["season"] == season) & (m["sport"] == "NBA")]
        for grp in ["adverse_up", "favorable_down", "other_move", "no_move_or_unmatched"]:
            ss = s[s["news_move_group"] == grp]
            if len(ss) == 0:
                continue
            mv_rows.append({
                "season": season, "group": grp, "n": int(len(ss)),
                "mean_markout_pp": float(ss["mk_p_pp"].mean()),
                "mean_pi_markout_pp": float(ss["mk_pi_pp"].mean()),
            })
    out["_nba_news_move_groups"] = mv_rows
    return out


def build_forward_ncaab_variants():
    p = HERE / "ncaab_legs.parquet"
    if not p.exists():
        return {}
    n = pd.read_parquet(p, columns=["split", "date", "game_id", "side", "p", "a", "y", "lag_min"])
    fwd = n[n["split"] == "FWD"].copy()
    fwd["date"] = pd.to_datetime(fwd["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    out = {}
    def mk(df):
        return pd.DataFrame({
            "outcome": df["y"].astype(int).values,
            "date": df["date"].values,
            "p_market": df["a"].values,
            "p_model": df["p"].values,
            "fee_type": "taker",
            "split": "test",
            "gid": df["game_id"].astype(str).values,
        })
    out["forward_ncaab_baseline"] = {"preds": mk(fwd), "n": int(len(fwd))}
    s = fwd[fwd["lag_min"] < 60]
    out["forward_ncaab_late_take_T60"] = {"preds": mk(s), "n": int(len(s))}
    return out


def build_forward_fill_preds(df, rules):
    """Canonical prediction rows for held-out test fills (settled with valid price and close)."""
    test = df[df["date"] >= "2026-12-08"].copy()
    base = test[test["won"].notna() & test["fill_price"].notna() & test["combo_close_prob"].notna()].copy()
    base = base[(base["fill_price"] > 0) & (base["fill_price"] < 1) & (base["combo_close_prob"] > 0) & (base["combo_close_prob"] < 1)]
    base["p_model_fill"] = np.where(base["fill_fair_a"].notna() & (base["fill_fair_a"] > 0), base["fill_fair_a"], base["combo_close_prob"])
    out = {}
    for name, fn in rules.items():
        keep = np.asarray(fn(base), dtype=bool)
        s = base[keep].copy()
        out[name] = {
            "preds": pd.DataFrame({
                "outcome": s["won"].astype(int).values,
                "date": s["date"].values,
                "p_market": s["fill_price"].values,
                "p_model": s["p_model_fill"].values,
                "p_close": s["combo_close_prob"].values,
                "fee_type": "taker",
                "split": "test",
                "gid": s["primary_game"].values,
            }),
            "n": int(len(s)),
        }
    return out


def run_frozen_eval(variant, preds_df, status="discard"):
    if SKIP_FROZEN:
        return {"skipped": True}
    out_json = WORK / f"xres010_eval_{variant}.json"
    if os.environ.get("XRES010_REUSE_EVALS", "0") == "1" and out_json.exists():
        try:
            _obj = json.load(open(out_json))
            return {"returncode": 0, "metrics": _obj.get("metrics", _obj) if isinstance(_obj, dict) else _obj,
                    "log_row": _obj.get("log_row") if isinstance(_obj, dict) else None}
        except Exception as e:
            return {"returncode": 1, "read_error": str(e)}
    tmp = WORK / f"xres010_preds_{variant}.csv"
    preds_df.to_csv(tmp, index=False)
    cmd = [
        sys.executable, str(HERE / "frozen_evaluator.py"), "eval",
        "--preds", str(tmp), "--study-id", STUDY_ID, "--variant-id", variant,
        "--family", FAMILY, "--status", status, "--liquidity", "taker",
        "--out", str(out_json), "--bootstrap", "1000",
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    rec = {"returncode": r.returncode, "stdout": r.stdout.strip()[-1000:], "stderr": r.stderr.strip()[-1000:]}
    if out_json.exists():
        try:
            _obj = json.load(open(out_json))
            rec["metrics"] = _obj.get("metrics", _obj) if isinstance(_obj, dict) else _obj
            rec["log_row"] = _obj.get("log_row") if isinstance(_obj, dict) else None
        except Exception as e:
            rec["read_error"] = str(e)
    return rec


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    ev_by_player, ev_by_team, window_ns, injury_meta = build_injury_events()
    fill_df, legs_df, fill_meta = build_fill_panel(ev_by_player, ev_by_team, window_ns)
    fill_meta["injury_sources"] = injury_meta
    fill_summary = fill_summaries(fill_df)
    fill_reg = fill_regressions(fill_df)
    fill_policy = fill_policy_sim(fill_df)

    primary_m, crosscheck = build_primary_panel()
    folds = primary_fold_metadata(primary_m)
    variant_frames, primary_test = primary_variant_frames(primary_m, folds)
    primary_stats = primary_summary_stats(primary_m, variant_frames, primary_test)

    # Forward fill canonical variants (held-out Dec8-17 settled fills)
    fwd_fill_rules = {
        "forward_fills_baseline": lambda d: np.ones(len(d), dtype=bool),
        "forward_fills_late_take_T60": lambda d: d["ttt_min"].values < 60,
        "forward_fills_late_take_T30": lambda d: d["ttt_min"].values < 30,
        "forward_fills_cancel_injury_event": lambda d: ~d["injury_event_between"].values.astype(bool),
        "forward_fills_cancel_window_30": lambda d: ~d["report_window_30"].values.astype(bool),
    }
    fwd_fill_variants = build_forward_fill_preds(fill_df, fwd_fill_rules)
    fwd_ncaab_variants = build_forward_ncaab_variants()

    # ---- frozen_evaluator for every variant ----
    eval_results = {}
    # primary variants
    for name, v in variant_frames.items():
        status = "keep" if name == HEADLINE_VARIANT else "discard"
        eval_results[name] = run_frozen_eval(name, v["preds"], status=status)
    # forward fill variants
    for name, v in fwd_fill_variants.items():
        eval_results[name] = run_frozen_eval(name, v["preds"], status="discard")
    # forward ncaab variants
    for name, v in fwd_ncaab_variants.items():
        eval_results[name] = run_frozen_eval(name, v["preds"], status="discard")

    # Save final required preds CSV (headline variant) and remove non-headline temp CSVs
    headline_preds = variant_frames[HEADLINE_VARIANT]["preds"].copy()
    headline_preds.to_csv(OUT_PREDS, index=False)
    if not SKIP_FROZEN:
        for p in WORK.glob("xres010_preds_*.csv"):
            if p.name != f"xres010_preds_{HEADLINE_VARIANT}.csv":
                try:
                    p.unlink()
                except Exception:
                    pass
        # also remove headline temp copy now that final preds exists (avoid duplicate dump)
        hp = WORK / f"xres010_preds_{HEADLINE_VARIANT}.csv"
        if hp.exists():
            try:
                hp.unlink()
            except Exception:
                pass

    # ---- multiplicity (BH / Holm) across all frozen variants ----
    pvals = []
    for name, rec in eval_results.items():
        m = rec.get("metrics") if isinstance(rec, dict) else None
        if m and isinstance(m, dict):
            p = m.get("p_value_roi_post_fee_le0")
            if p is None:
                p = m.get("p_value_roi_post_fee_le0_row")
            if p is not None:
                pvals.append((name, p))
    multi = holm_bh(pvals)

    # ---- headline claims for blind_recompute ----
    hm = eval_results.get(HEADLINE_VARIANT, {}).get("metrics", {})
    if hm:
        headline_claims = {
            "n": int(hm.get("n")),
            "hit_rate": hm.get("hit_rate"),
            "avg_clv": hm.get("avg_clv"),
            "roi_post_fee": hm.get("roi_post_fee"),
            "brier": hm.get("brier"),
            "log_loss": hm.get("log_loss"),
        }
    else:
        headline_claims = {}

    # ---- verdict logic ----
    # DEPLOYABLE FIX only if a deployable rule improves held-out markout with
    # game-clustered CI excluding 0 at n>=50 fills (forward), AND the primary
    # full-season walk-forward fold evidence is not contradicted.
    deployable_hits = []
    test_rows = {r["variant"]: r for r in fill_policy["test_dec8_17"]}
    for vname in ["late_take_T15", "late_take_T30", "late_take_T60", "late_take_T120",
                  "cancel_injury_event", "cancel_window_15", "cancel_window_30", "cancel_window_60"]:
        r = test_rows.get(vname)
        if not r:
            continue
        game = r["markout_game"]
        n_kept = r["n_kept_cov50"]
        diff = game.get("diff")
        lo, hi = game.get("ci95_diff") or [None, None]
        if n_kept >= 50 and diff is not None and lo is not None and lo > 0:
            deployable_hits.append(vname)
    primary_hits = []
    for name, st in primary_stats.items():
        if name.startswith("_"):
            continue
        imp = st.get("improvement_game_cluster") or {}
        # handle nested cluster_boot_mean_ci format
        if "ci95" in imp and imp.get("mean") is not None:
            mean_imp = imp["mean"]; lo, hi = imp["ci95"]
        elif "ci95_diff" in imp and imp.get("diff") is not None:
            mean_imp = imp["diff"]; lo, hi = imp["ci95_diff"]
        else:
            mean_imp, lo, hi = None, None, None
        if ("late_take" in name) and mean_imp is not None and lo is not None and lo > 0 and lo > 0:
            primary_hits.append(name)
    verdict = "DEPLOYABLE FIX" if (deployable_hits and primary_hits) else "NO EDGE"

    study = {
        "study_id": STUDY_ID,
        "title": "XRES-010 Adverse-selection markout of Kalshi fills by time-to-fill and news proximity",
        "harness_version": "frozen_evaluator/1.0.0",
        "verdict": verdict,
        "pass_fail": "DEPLOYABLE FIX only if an injury-window cancel or late-take rule improves held-out markout with game-clustered 95% CI excluding 0 (n>=50 fills); otherwise NO EDGE. No live orders.",
        "read_only": True,
        "live_orders": False,
        "primary_window": {
            "description": "Multi-season walk-forward folds on full-season historical consensus snapshots: 2023-24 -> 2024-25; 2023-24..2024-25 -> 2025-26; 2023-24..2025-26 -> 2026-27 YTD.",
            "data_sources": [
                "research/freebuff_runs/fbq137_book_time_to_tip_calibration_consensus_export.csv",
                "research/freebuff_runs/fs_nba_base.parquet",
                "research/freebuff_runs/fs_parlay_legs.parquet",
            ],
            "folds": folds,
            "panel_n_paired_all_seasons": int(len(primary_m)),
            "panel_n_test_oos": int(len(primary_test)),
            "season_counts": primary_m["season"].value_counts().sort_index().to_dict(),
            "sport_season_counts": {f"{k[0]}|{k[1]}": int(v) for k, v in primary_m.groupby(["sport", "season"]).size().items()},
            "primary_stats": primary_stats,
            "line_move_crosscheck": crosscheck,
        },
        "secondary_forward_fills": {
            "description": "Dec 1-17 2026 forward fill-level execution sanity check (137 filled combo orders; all taker YES buys).",
            "data_sources": [
                "data/real_kalshi_combos.jsonl",
                "research/freebuff_runs/rfq_fills.csv",
                "research/freebuff_runs/slq012_fill_level.csv",
                "research/line_movement/clv/clv_ledger.csv",
                "research/line_movement/kalshi_lag/cache/news_event.parquet",
                "research/freebuff_runs/injury_news_lag_events.csv",
                "research/freebuff_runs/injury_espn_events.csv",
                "research/freebuff_runs/injury_official_events.csv",
                "research/freebuff_runs/injury_dk_news_events.csv",
                "data/_guardian_injury_archive/index.csv",
            ],
            "coverage": fill_meta,
            "markout_summary": fill_summary,
            "regressions": fill_reg,
            "policy_simulation": fill_policy,
            "n_settled": int(fill_df["won"].notna().sum()),
            "n_wins": int(fill_df["won"].fillna(0).sum()),
            "mean_realized_roi_per_stake": float(fill_df["realized_roi_per_stake"].mean()) if fill_df["realized_roi_per_stake"].notna().any() else None,
        },
        "frozen_evaluator": {k: {
            "returncode": v.get("returncode"),
            "eval_json": f"research/freebuff_runs/xres010_work/xres010_eval_{k}.json",
            "n": (v.get("metrics") or {}).get("n") if isinstance(v.get("metrics"), dict) else None,
            "roi_post_fee": (v.get("metrics") or {}).get("roi_post_fee") if isinstance(v.get("metrics"), dict) else None,
            "avg_clv": (v.get("metrics") or {}).get("avg_clv") if isinstance(v.get("metrics"), dict) else None,
            "p_value": (v.get("metrics") or {}).get("p_value_roi_post_fee_le0") if isinstance(v.get("metrics"), dict) else None,
        } for k, v in eval_results.items()},
        "multiplicity": multi,
        "headline_variant": HEADLINE_VARIANT,
        "headline_claims": headline_claims,
        "deployable_rule_hits_forward": deployable_hits,
        "primary_rule_hits": primary_hits,
        "artifacts": {
            "report_md": "research/freebuff_runs/xres010_fill_adverse_selection_markout.md",
            "metrics_json": "research/freebuff_runs/xres010_fill_adverse_selection_markout.json",
            "script_py": "research/freebuff_runs/xres010_fill_adverse_selection_markout.py",
            "headline_preds_csv": "research/freebuff_runs/xres010_fill_adverse_selection_markout_preds.csv",
            "experiment_log": "research/freebuff_runs/experiment_log.jsonl",
        },
        "limitations": [
            "Fill logs start Nov 2026 by design; Dec 1-17 2026 fill analysis is a secondary forward execution check, not the primary full-season gate.",
            "Historical injury-report timestamps do not exist before Dec 2026; the primary historical panel uses early->late consensus probability moves and NBA opening->closing line moves as news proxies, not actual injury timestamps.",
            "The closed line-move NBA cancel proxy uses an ex-post move classification and is a direction-check only, not a deployable ex-ante rule.",
            "Fills are longshot multi-leg combos: only 1 win among 97 settled fill orders, so realized ROI is dominated by longshot settlement and has very wide uncertainty.",
            "Close markout uses leg-level close probabilities from clv_ledger; 118/137 filled orders have >=50% leg coverage; +5m/+30m ladder snapshots cover early-December fills only (ladder cache ends Dec 8 2026).",
            "Time-to-fill is available for 109/137 fills; date clusters are few (11 dates), so date-clustered CIs are wide.",
            "No live orders, no database writes, no git commits/pushes were performed.",
        ],
    }
    study = jsonable(study)

    # write metrics JSON before blind recomputation (blind needs the numeric claims file)
    OUT_JSON.write_text(json.dumps(jsonable(study), indent=2, allow_nan=False))

    # ---- blind_recompute on headline ----
    blind_res = None
    if not SKIP_FROZEN and OUT_PREDS.exists() and OUT_JSON.exists():
        cmd = [
            sys.executable, str(HERE / "blind_recompute.py"),
            "--preds", str(OUT_PREDS), "--claimed", str(OUT_JSON),
            "--claims-path", "headline_claims", "--tol", "0.005", "--min-n", "50", "--json",
        ]
        r = subprocess.run(cmd, capture_output=True, text=True)
        blind_res = {"returncode": r.returncode, "stdout": r.stdout, "stderr": r.stderr}
        try:
            blind_res["result"] = json.loads(r.stdout)
        except Exception:
            pass
        (WORK / "xres010_blind_recompute_headline.json").write_text(json.dumps(jsonable(blind_res.get("result", blind_res)), indent=2, allow_nan=False))
        study["blind_recompute_headline"] = {
            "returncode": blind_res["returncode"],
            "result": (blind_res.get("result") or {}).get("result") if isinstance(blind_res.get("result"), dict) else None,
            "artifact": "research/freebuff_runs/xres010_work/xres010_blind_recompute_headline.json",
        }

    # rewrite JSON including blind result; then write MD after blind so we can mention blind result
    OUT_JSON.write_text(json.dumps(jsonable(study), indent=2, allow_nan=False))

    # ---- markdown report ----
    md = build_markdown(study, fill_df, fill_summary, fill_reg, fill_policy, eval_results, multi,
                        primary_m, folds, variant_frames, primary_stats, crosscheck, injury_meta,
                        fill_meta, blind_res)
    OUT_MD.write_text(md)

    print("WROTE", OUT_MD)
    print("WROTE", OUT_JSON)
    print("WROTE", OUT_PREDS)
    print("VERDICT", verdict)
    if blind_res:
        print("BLIND_RETURNCODE", blind_res.get("returncode"))
    return 0


def build_markdown(study, fill_df, fill_summary, fill_reg, fill_policy, eval_results, multi,
                   primary_m, folds, variant_frames, primary_stats, crosscheck, injury_meta,
                   fill_meta, blind_res):
    L = []
    L.append("# XRES-010: Adverse-selection markout of Kalshi fills by time-to-fill and news proximity")
    L.append("")
    L.append("**Study ID:** XRES-010  ")
    L.append("**Mode:** Research only; read-only inputs; no live orders; no database writes; no git commit/push.  ")
    L.append(f"**Pass/Fail outcome:** **{study['verdict']}**")
    L.append("")
    L.append("## Executive summary")
    L.append("")
    L.append(f"- Primary full-season walk-forward OOS panel: n = {len(variant_frames['primary_baseline_early']['preds'])} paired player-prop snapshots (2024-25, 2025-26, 2026-27 YTD).")
    L.append(f"- Secondary forward fill panel: n = {fill_meta['n_fill_orders']} filled combo orders (Dec 1-17 2026), {fill_meta['n_individual_fills']} individual fills; {fill_meta['settled_n']} settled, {fill_meta['wins']} win.")
    L.append(f"- Close markout on fills with >=50% leg coverage: n = {fill_meta['markout_close_cov50_n']}, mean {fmt(fill_meta['markout_cents_mean_cov50'])} cents per leg (game-clustered 95% CI {fmt_ci(fill_summary['close_cov50']['game_cluster']['ci95'])} cents); leg-mean log-odds markout {fmt(fill_meta['markout_logodds_mean_cov50'], 4)}.")
    L.append(f"- +5m / +30m markout (ladder cache, Dec1-8 fills): n = {fill_summary['markout_5m_cov50']['n']} (>=50% leg coverage), means {fmt(fill_summary['markout_5m_cov50']['mean_cents'])}c / {fmt(fill_summary['markout_30m_cov50']['mean_cents'])}c.")
    L.append(f"- Injury event between fill and tip (player or teammate, union of news/ESPN/official/DK/guardian archive): {fill_meta['injury_rows_any']}/{fill_meta['n_fill_orders']} fills ({fill_meta['injury_rows_player']} player, {fill_meta['injury_rows_teammate']} teammate).")
    L.append(f"- No rule passed the deployable gate on both the primary full-season walk-forward evidence and the forward fill check (game-clustered difference CIs include 0 or the point estimate does not improve).")
    L.append("")

    L.append("## Data and method")
    L.append("")
    L.append("### Primary full-season walk-forward window (required primary)")
    L.append("")
    L.append("The fill log starts Nov 2026 by design, so the primary window is a multi-season walk-forward historical proxy built from full-season consensus snapshot history (`research/freebuff_runs/fbq137_book_time_to_tip_calibration_consensus_export.csv`) and cross-checked with `research/freebuff_runs/fs_nba_base.parquet` and `research/freebuff_runs/fs_parlay_legs.parquet`.")
    L.append("")
    L.append("- Early snapshot: mtt >= 360 min (median ~364 min); late snapshot: median mtt ~9.4 min (close proxy).")
    L.append("- Markout proxy = late consensus probability minus early consensus probability, in probability points (pp), and log-odds; entry price proxy = implied probability `p_impl`.")
    L.append("- News proxy: NBA opening-to-closing line moves from `fs_nba_base.parquet` (`has_move`, `move`). No historical injury-report timestamps exist before Dec 2026, so actual pre-news timestamps cannot be used.")
    L.append("- Folds (strict chronological, no season overlap):")
    L.append("")
    L.append("| Fold | Train seasons | Test season | n train paired | n test paired | Train max date | Test min date | Late-take T | Note |")
    L.append("|---|---|---|---:|---:|---|---|---:|---|")
    for f in folds:
        L.append(f"| {f['fold']} | {', '.join(f['train_seasons'])} | {f['test_season']} | {f['n_train_paired']} | {f['n_test_paired']} | {f.get('train_max_date') or 'n/a'} | {f.get('test_min_date') or 'n/a'} | {f['late_take_T']} | {f['fit_note']} |")
    L.append("")

    L.append("### Secondary forward execution window (Dec 1-17 2026 fills)")
    L.append("")
    L.append("- Fill universe: all 137 orders in `data/real_kalshi_combos.jsonl` that have a non-empty `fills` list (143 individual fills), all taker YES buys of MVE combo tickers.")
    L.append("- Close markout: per leg, `close_prob` from `research/line_movement/clv/clv_ledger.csv` minus leg entry ask, ×100 cents; aggregated as leg-mean cents and sum/mean log-odds per fill.")
    L.append("- +5m/+30m markout: nearest snapshot within ±15 min / ±20 min of fill_time+offset from the Kalshi ladder cache (cache ends Dec 8 2026).")
    L.append("- Time-to-tip: `rfq_fills.time_to_tip_min` else parsed leg tip timestamps; time-to-fill: `rfq_fills.quote_age_s` else row quote age fields.")
    L.append("- Injury event between: status-change events from `research/line_movement/kalshi_lag/cache/news_event.parquet`, `injury_espn_events.csv`, `injury_official_events.csv`, `injury_dk_news_events.csv`, plus status changes derived from the guardian archive snapshots listed in `data/_guardian_injury_archive/index.csv`; matched by normalized player name and team (NBA/NHL team aliases; team-level legs use both teams).")
    L.append("- Concentration: HHI of legs per game and max game share; realized outcome from `slq012_fill_level.csv` (`settled_outcome`, `realized_roi_per_stake`) and `rfq_fills.csv` (`won`).")
    L.append("- Held-out forward split for the rule check: dates >= 2026-12-08 (76 fills; 57 with >=50% close coverage); Dec 1-4 used only for descriptive/early sanity.")
    L.append("")

    L.append("## Primary full-season walk-forward results")
    L.append("")
    L.append("### Baseline by test season (early snapshot -> late snapshot)")
    L.append("")
    L.append("| Season | Sports | n | Mean markout (pp) | Median (pp) | Game-cluster 95% CI | Date-cluster 95% CI | Mean early mtt | Mean late mtt |")
    L.append("|---|---|---:|---:|---:|---|---|---:|---:|")
    for r in primary_stats.get("_by_season", []):
        sm = ", ".join(f"{k}:{v}" for k, v in r["sport_mix"].items())
        L.append(f"| {r['season']} | {sm} | {r['n']} | {fmt(r['mean_markout_pp'])} | {fmt(r['median_markout_pp'])} | {fmt_ci(r['game_cluster']['ci95'])} | {fmt_ci(r['date_cluster']['ci95'])} | {fmt(r['mean_mtt_e'],1)} | {fmt(r['mean_mtt_l'],1)} |")
    L.append("")
    L.append("### Primary variants (OOS test rows across all test seasons)")
    L.append("")
    L.append("| Variant | Entry | n | Markout (pp) | Paired early markout (pp) | Improvement vs early (pp) | Game-cluster 95% CI | Date-cluster 95% CI | frozen_eval ROI post fee | frozen_eval avg CLV |")
    L.append("|---|---|---:|---:|---:|---:|---|---|---:|---:|")
    for name, st in primary_stats.items():
        if name.startswith("_"):
            continue
        m = eval_results.get(name, {}).get("metrics") or {}
        imp = st.get("improvement_game_cluster") or {}
        imp_date = st.get("improvement_date_cluster") or {}
        if isinstance(imp, dict) and "ci95" in imp:
            imp_ci = imp.get("ci95")
        elif isinstance(imp, dict) and "ci95_diff" in imp:
            imp_ci = imp.get("ci95_diff")
        else:
            imp_ci = None
        if isinstance(imp_date, dict) and "ci95" in imp_date:
            imp_ci_d = imp_date.get("ci95")
        elif isinstance(imp_date, dict) and "ci95_diff" in imp_date:
            imp_ci_d = imp_date.get("ci95_diff")
        else:
            imp_ci_d = None
        L.append(f"| {name} | {st.get('entry_kind','')} | {st['n']} | {fmt(st.get('mean_markout_pp'))} | {fmt(st.get('paired_early_markout_pp'))} | {fmt(st.get('improvement_vs_early_pp'))} | {fmt_ci(imp_ci)} | {fmt_ci(imp_ci_d)} | {fmt(m.get('roi_post_fee'))} | {fmt(m.get('avg_clv'),4)} |")
    L.append("")
    L.append("### Historical news-proxy direction check (full-season parquets)")
    L.append("")
    L.append("NBA opening-to-closing line-move groups merged from `fs_nba_base.parquet` into the paired early-late NBA panel:")
    L.append("")
    L.append("| Season | Move group | n | Mean markout (pp) |")
    L.append("|---|---|---:|---:|")
    for r in primary_stats.get("_nba_news_move_groups", []):
        L.append(f"| {r['season']} | {r['group']} | {r['n']} | {fmt(r['mean_markout_pp'])} |")
    L.append("")
    if "fs_parlay_legs_nba_main_yes" in crosscheck:
        L.append("Full-season `fs_parlay_legs.parquet` NBA main-line YES legs joined to `fs_nba_base.parquet` line moves (ask-based post-fee ROI):")
        L.append("")
        L.append("| Season | Group | n | Hit rate | Mean ask | ROI post fee |")
        L.append("|---|---|---:|---:|---:|---:|")
        for r in crosscheck["fs_parlay_legs_nba_main_yes"]:
            L.append(f"| {r['season']} | {r['group']} | {r['n']} | {fmt(r['hit_rate'])} | {fmt(r['mean_ask'])} | {fmt(r['roi_post_fee'])} |")
        L.append("")
    L.append("The line-move groups do not show a stable adverse-selection direction across seasons: in the paired panel the adverse_up group has positive early-to-late markout in both 2024-25 and 2025-26, and the full-season ask-based ROI is not consistently worse in the adverse_up group across seasons. The paired early-late markout is also not stably negative across all seasons/sports. The line-move cancel variant uses an ex-post move classification and is a direction check only, not a deployable rule.")
    L.append("")

    L.append("## Secondary forward fill results (Dec 1-17 2026)")
    L.append("")
    L.append("### Coverage and markout")
    L.append("")
    L.append("| Metric | n | Mean / value |")
    L.append("|---|---:|---:|")
    for key, label in [("close_any", "Close markout, any leg coverage (cents)"),
                       ("close_cov50", "Close markout, >=50% leg coverage (cents)"),
                       ("close_cov80", "Close markout, >=80% leg coverage (cents)"),
                       ("markout_5m_cov50", "+5m markout, >=50% coverage (cents)"),
                       ("markout_30m_cov50", "+30m markout, >=50% coverage (cents)")]:
        s = fill_summary.get(key, {})
        val = s.get("mean_cents")
        L.append(f"| {label} | {s.get('n',0)} | {fmt(val)} |")
    L.append(f"| Time-to-fill available | {fill_meta['ttf_n']} | mean seconds {fmt(fill_df['ttf_s'].mean())} |")
    L.append(f"| Time-to-tip available | {fill_meta['ttt_n']} | mean minutes {fmt(fill_df['ttt_min'].mean(),1)} |")
    L.append(f"| Settled fills | {fill_meta['settled_n']} | wins {fill_meta['wins']} |")
    L.append("")
    L.append("### Markout by time-to-tip bucket (>=50% close coverage)")
    L.append("")
    L.append("| Time-to-tip | n (all) | n (cov50) | Mean close markout (cents) | Game-cluster 95% CI | Date-cluster 95% CI | Mean time-to-fill (s) | Injury-event share |")
    L.append("|---|---:|---:|---:|---|---|---:|---:|")
    for r in fill_summary.get("by_time_to_tip", []):
        L.append(f"| {r['bucket']} | {r['n_all']} | {r['n_cov50']} | {fmt(r['mean_cents'])} | {fmt_ci((r.get('game_cluster') or {}).get('ci95'))} | {fmt_ci((r.get('date_cluster') or {}).get('ci95'))} | {fmt(r.get('mean_ttf_s'),1)} | {fmt(r.get('injury_share'))} |")
    L.append("")
    inj = fill_summary.get("injury_event_between", {})
    L.append(f"Injury event between fill and tip: {inj.get('n_inj',0)} fills with event, mean markout {fmt(inj.get('mean_inj'))}c vs {fmt(inj.get('mean_noinj'))}c without event (difference {fmt(inj.get('diff'))}c; game-cluster 95% CI for event-mean {fmt_ci((inj.get('inj_game_cluster') or {}).get('ci95'))}).")
    L.append("")
    L.append("### Regression: close markout (cents, leg mean) on time-to-tip, injury event, concentration")
    L.append("")
    L.append("Cluster-robust OLS (normal/t approx. with G-1 df):")
    L.append("")
    for mname in ["model_A_markout_cents", "model_B_markout_cents_with_ttf", "model_C_markout_logodds_sum_with_ttf"]:
        if mname not in fill_reg:
            continue
        mr = fill_reg[mname]
        L.append(f"**{mname}** ({mr['outcome']}; n={mr['game_cluster']['n']}, game clusters={mr['game_cluster']['n_clusters']}; R2={fmt(mr['game_cluster'].get('r2'))})")
        L.append("")
        L.append("| Term | Coef (game-cluster SE) | Game-cluster 95% CI | p (game) | Coef (date-cluster SE) | Date-cluster 95% CI | p (date) |")
        L.append("|---|---:|---|---:|---:|---|---:|")
        for term in mr["terms"]:
            g = mr["game_cluster"]["coef"].get(term, {})
            d = mr["date_cluster"]["coef"].get(term, {})
            L.append(f"| {term} | {fmt(g.get('coef'),4)} ({fmt(g.get('se'),4)}) | {fmt_ci(g.get('ci95'),4)} | {fmt(g.get('p'),4)} | {fmt(d.get('coef'),4)} ({fmt(d.get('se'),4)}) | {fmt_ci(d.get('ci95'),4)} | {fmt(d.get('p'),4)} |")
        L.append("")
    L.append("### Policy simulation on forward fills (historical only; no orders)")
    L.append("")
    for scope_key, scope_label in [("test_dec8_17", "Held-out test fills (date >= 2026-12-08)"), ("all", "All fills (Dec 1-17)")]:
        L.append(f"**{scope_label}**")
        L.append("")
        L.append("| Rule | n scope | n kept | n kept cov50 | Kept markout (c) | Markout diff vs all (c) | Game-cluster 95% CI diff | Date-cluster 95% CI diff | Kept realized ROI | ROI diff vs all | n settled kept |")
        L.append("|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|")
        for r in fill_policy.get(scope_key, []):
            mg = r["markout_game"]
            md = r["markout_date"]
            rg = r["roi_game"]
            L.append(f"| {r['variant']} | {r['n_scope']} | {r['n_kept']} | {r['n_kept_cov50']} | {fmt(mg.get('mean_kept'))} | {fmt(mg.get('diff'))} | {fmt_ci(mg.get('ci95_diff'))} | {fmt_ci(md.get('ci95_diff'))} | {fmt(rg.get('mean_kept'))} | {fmt(rg.get('diff'))} | {r['n_settled_kept']} |")
        L.append("")
    L.append("Realized ROI on the forward fills is dominated by longshot combo settlement: only 1 win among 97 settled fill orders; flat-$1 post-fee ROI is near -1 for almost every order when it loses. Policy differences are small relative to that variance.")
    L.append("")

    L.append("## frozen_evaluator.py outputs (all variants)")
    L.append("")
    L.append("| Variant | n | Hit rate | ROI post fee | Avg CLV | p (ROI<=0) | Holm p | BH p | Eval JSON |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for name, rec in eval_results.items():
        m = rec.get("metrics") or {}
        mm = multi.get(name, {}) if isinstance(multi, dict) else {}
        L.append(f"| {name} | {m.get('n','n/a')} | {fmt(m.get('hit_rate'))} | {fmt(m.get('roi_post_fee'))} | {fmt(m.get('avg_clv'),4)} | {fmt(m.get('p_value_roi_post_fee_le0'))} | {fmt(mm.get('p_holm'),4)} | {fmt(mm.get('p_bh'),4)} | research/freebuff_runs/xres010_work/xres010_eval_{name}.json |")
    L.append("")
    if multi.get("_meta"):
        L.append(f"Multiplicity: {multi['_meta']['n_variants']} variants; Holm step-down and BH step-up applied to frozen_evaluator one-sided ROC p-values.")
        L.append("")
    if blind_res is not None:
        br = blind_res.get("result") or {}
        L.append(f"### blind_recompute.py on headline (`{HEADLINE_VARIANT}`)")
        L.append("")
        L.append(f"- Command result: returncode {blind_res.get('returncode')}; result: {br.get('result', 'n/a')}; n_recomputed: {br.get('n_recomputed', 'n/a')}; split: {(br.get('split') or {}).get('status', 'n/a')}.")
        L.append(f"- Artifact: research/freebuff_runs/xres010_work/xres010_blind_recompute_headline.json")
        L.append("")

    L.append("## Pass/Fail gate and interpretation")
    L.append("")
    L.append("- Deployable rule hits on held-out forward fills (n>=50, game-clustered 95% CI of markout improvement > 0): " + (", ".join(study.get("deployable_rule_hits_forward", [])) if study.get("deployable_rule_hits_forward") else "none") + ".")
    L.append("- Primary full-season walk-forward rule hits (game-clustered improvement CI excluding 0): " + (", ".join(study.get("primary_rule_hits", [])) if study.get("primary_rule_hits") else "none") + ".")
    L.append("- Therefore the XRES-010 pass/fail outcome is **NO EDGE**. No live orders are proposed or placed.")
    L.append("")
    L.append("## Reproduction and artifacts")
    L.append("")
    L.append("- Script: `research/freebuff_runs/xres010_fill_adverse_selection_markout.py`")
    L.append("- Metrics JSON: `research/freebuff_runs/xres010_fill_adverse_selection_markout.json`")
    L.append("- Report: `research/freebuff_runs/xres010_fill_adverse_selection_markout.md`")
    L.append("- Headline OOS predictions CSV: `research/freebuff_runs/xres010_fill_adverse_selection_markout_preds.csv`")
    L.append("- Compact frozen_evaluator JSON outputs: directory `research/freebuff_runs/xres010_work/`")
    L.append("- Experiment log: `research/freebuff_runs/experiment_log.jsonl`")
    L.append("- Inputs are read-only; only derived parquet/csv/json exports and read-only snapshots were used.")
    L.append("")
    L.append("## Limitations")
    L.append("")
    for x in study.get("limitations", []):
        L.append(f"- {x}")
    L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    sys.exit(main())
