#!/usr/bin/env python3
"""FBQ-913: Replicate the 90%+ base-rate prior shift on real-vig-only legs.

Child of DISC-012 (INCONCLUSIVE: 2 of 3 passing blocks used banned
translated_main_fair rows).  Research only.  Read-only derived inputs; the only
SQLite use is read-only probing of data/odds_hist.db via ?mode=ro (coverage
counts).  No bets, no APIs, no live files/processes, no git, no secrets.

What this script does
---------------------
1. Strict parent filter (DISC-012 panel, price_source in {consensus_main,
   kalshi_ask}): report dropped-row counts and per-block coverage.  On the
   historical seasons real-vig consensus_main has only 15 ask>=0.90 rows, so
   the parent's NBA blocks and the NCAAB book-proxy training panel are absent.
2. Pre-registered Dec-2026 real Kalshi ask panel built from the full
   multi-date research/model_continuous/quote_time_log/*.parquet joined to
   research/forward_tracker/results.jsonl (ET slate_date = America/New_York
   date of game_start_utc).  Fixed split train 2026-12-03..2026-12-10, test
   2026-12-11..2026-12-27 (latest settled ET date).  FBQ-911 canonical
   Design-B rolling-origin 3-fold split is run as the pre-registered fallback
   because the parent fixed split has only 14 settled test ET dates (<15).
3. Expanded real-vig book-consensus panel from real book offers with vig
   (research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet, close
   snapshot per book, median implied probability across >=3 bookmakers,
   alternate spreads/totals for NBA/NHL/NFL, graded with the games tables).
   This supplies the >=2 historical seasons of real-vig 90%+ legs that the
   parent consensus_main label does not have.  Labelled real-vig book
   consensus (alternate lines), NOT consensus_main and NOT a Kalshi ask.
4. Reuse DISC-012 modeling: base-rate prior shift p_shift = clip(p + lam *
   (base_rate - mean_p_train)), Platt, isotonic, cap95/cap94, raw.  Metrics
   ECE90, fixed-bin ECE, Brier, log-loss; 5,000-replicate date- and
   game-clustered bootstrap CIs; BH and Holm across all cells.
5. Fee-adjusted ROI at real asks (exact taker fee ceil(7*p*(1-p)*100)/100,
   cost = ask + fee) for all rows and take rows where p_model > ask + fee, with
   a price-matched placebo; real-ask ROI only on the Kalshi panel.
6. Feature discovery: >=2 new candidate variables from local games / box /
   quote-log tables WF-tested OOS with BH/Holm.

Guardrails: translated_main_fair rows used = 0 for any metric/ROI claim;
ET slate dates; spread <= 0.05; DNP excluded where box available; no Nov
28-29 2026 fitting; no maker-ROI claim (no maker sim needed); no overwrite of
git-tracked reports.
"""
from __future__ import annotations

import json
import math
import re
import unicodedata
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize, minimize_scalar
from sklearn.isotonic import IsotonicRegression

T0 = time.time()


def log(msg):
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


ROOT = Path("/workspace/master-betting")
FR = ROOT / "research/freebuff_runs"
DATA = ROOT / "research/runpod_gpu/batch19_build/data"
QTL_DIR = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
HIST = ROOT / "research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_legs.parquet"
FWD = ROOT / "research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_forward_legs.parquet"
ODDS_DB = ROOT / "data/odds_hist.db"
WORK = FR / "fbq913_work"
SHARP_CACHE = WORK / "sharp_cons90_raw.parquet"
OUT_JSON = FR / "fbq913_prob_prior_shift_real_vig_only_replication.json"
OUT_MD = FR / "fbq913_prob_prior_shift_real_vig_only_replication.md"
OUT_PREDS = FR / "fbq913_prob_prior_shift_real_vig_only_replication_preds.csv"

SEED = 20261228
B_BOOT = 5000
ASK_MIN = 0.90
FEE_RATE = 0.07
RFQ_H = 0.95
BAD_DATES = {"2026-11-28", "2026-11-29"}
CLIP_LO, CLIP_HI = 0.01, 0.99
ECE_EDGES = np.array([0.0, 0.50, 0.80, 0.85, 0.90, 0.92, 0.94, 0.96, 0.98, 1.0000001])
FIXED_TRAIN_END = "2026-12-10"
FIXED_TEST_START = "2026-12-11"
FIXED_TEST_END = "2026-12-27"
DESIGN_B_FOLDS = [
    {"fold": 1, "train_end": "2026-12-06", "test_start": "2026-12-07", "test_end": "2026-12-13"},
    {"fold": 2, "train_end": "2026-12-13", "test_start": "2026-12-14", "test_end": "2026-12-19"},
    {"fold": 3, "train_end": "2026-12-19", "test_start": "2026-12-21", "test_end": "2026-12-27"},
]

KCODE_FULL = {
    "NBA": {
        "ATL": "Atlanta Hawks", "BKN": "Brooklyn Nets", "BOS": "Boston Celtics",
        "CHA": "Charlotte Hornets", "CHI": "Chicago Bulls", "CLE": "Cleveland Cavaliers",
        "DAL": "Dallas Mavericks", "DEN": "Denver Nuggets", "DET": "Detroit Pistons",
        "GSW": "Golden State Warriors", "HOU": "Houston Rockets", "IND": "Indiana Pacers",
        "LAC": "Los Angeles Clippers", "LAL": "Los Angeles Lakers", "MEM": "Memphis Grizzlies",
        "MIA": "Miami Heat", "MIL": "Milwaukee Bucks", "MIN": "Minnesota Timberwolves",
        "NOP": "New Orleans Pelicans", "NYK": "New York Knicks", "OKC": "Oklahoma City Thunder",
        "ORL": "Orlando Magic", "PHI": "Philadelphia 76ers", "PHX": "Phoenix Suns",
        "POR": "Portland Trail Blazers", "SAC": "Sacramento Kings", "SAS": "San Antonio Spurs",
        "TOR": "Toronto Raptors", "UTA": "Utah Jazz", "WAS": "Washington Wizards"},
    "NHL": {
        "ANA": "Anaheim Ducks", "BOS": "Boston Bruins", "BUF": "Buffalo Sabres",
        "CGY": "Calgary Flames", "CAR": "Carolina Hurricanes", "CHI": "Chicago Blackhawks",
        "COL": "Colorado Avalanche", "CBJ": "Columbus Blue Jackets", "DAL": "Dallas Stars",
        "DET": "Detroit Red Wings", "EDM": "Edmonton Oilers", "FLA": "Florida Panthers",
        "LA": "Los Angeles Kings", "MIN": "Minnesota Wild", "MTL": "Montréal Canadiens",
        "NSH": "Nashville Predators", "NJ": "New Jersey Devils", "NYI": "New York Islanders",
        "NYR": "New York Rangers", "OTT": "Ottawa Senators", "PHI": "Philadelphia Flyers",
        "PIT": "Pittsburgh Penguins", "SJ": "San Jose Sharks", "SEA": "Seattle Kraken",
        "STL": "St Louis Blues", "TB": "Tampa Bay Lightning", "TOR": "Toronto Maple Leafs",
        "UTA": "Utah Mammoth", "UTAH": "Utah Hockey Club", "VAN": "Vancouver Canucks",
        "VGK": "Vegas Golden Knights", "WSH": "Washington Capitals", "WPG": "Winnipeg Jets"},
    "NFL": {
        "ARI": "Arizona Cardinals", "ATL": "Atlanta Falcons", "BAL": "Baltimore Ravens",
        "BUF": "Buffalo Bills", "CAR": "Carolina Panthers", "CHI": "Chicago Bears",
        "CIN": "Cincinnati Bengals", "CLE": "Cleveland Browns", "DAL": "Dallas Cowboys",
        "DEN": "Denver Broncos", "DET": "Detroit Lions", "GB": "Green Bay Packers",
        "HOU": "Houston Texans", "IND": "Indianapolis Colts", "JAC": "Jacksonville Jaguars",
        "KC": "Kansas City Chiefs", "LV": "Las Vegas Raiders", "LAC": "Los Angeles Chargers",
        "LAR": "Los Angeles Rams", "MIA": "Miami Dolphins", "MIN": "Minnesota Vikings",
        "NE": "New England Patriots", "NO": "New Orleans Saints", "NYG": "New York Giants",
        "NYJ": "New York Jets", "PHI": "Philadelphia Eagles", "PIT": "Pittsburgh Steelers",
        "SF": "San Francisco 49ers", "SEA": "Seattle Seahawks", "TB": "Tampa Bay Buccaneers",
        "TEN": "Tennessee Titans", "WAS": "Washington Commanders"},
}
G2K = {
    "NBA": {"GS": "GSW", "NY": "NYK", "NO": "NOP", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"},
    "NHL": {"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB", "UTA": "UTA", "WSH": "WSH"},
    "NFL": {"JAX": "JAC", "LA": "LAR", "WAS": "WAS"},
}


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", "", s)
    return re.sub(r"\s+", " ", s).strip()


FULL2CODE = {}
for _sp, _m in KCODE_FULL.items():
    for _k, _v in _m.items():
        FULL2CODE[(_sp, norm_name(_v))] = _k


def clip_p(p):
    return np.clip(np.asarray(p, dtype=float), CLIP_LO, CLIP_HI)


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def ll_vec(y, p):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier_vec(y, p):
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    return (y - p) ** 2


def ece90(y, p):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    return float(abs(p.mean() - y.mean()))


def ece_fixed(y, p, edges=ECE_EDGES):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    idx = np.digitize(p, edges[1:-1], right=False)
    total = 0.0
    n = len(y)
    for b in np.unique(idx):
        m = idx == b
        if m.sum() == 0:
            continue
        total += (m.sum() / n) * abs(float(p[m].mean() - y[m].mean()))
    return float(total)


def taker_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    ranked = p[order]
    q_sorted = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        prev = min(prev, ranked[i] * m / (i + 1))
        q_sorted[i] = prev
    q = np.empty(m)
    q[order] = q_sorted
    holm_sorted = np.empty(m)
    running = 0.0
    for i in range(m):
        running = max(running, min(1.0, ranked[i] * (m - i)))
        holm_sorted[i] = running
    holm = np.empty(m)
    holm[order] = holm_sorted
    return q, holm


def fit_platt(q, y):
    z = logit(clip_p(q))
    y = np.asarray(y, float)

    def nll(th):
        a, b = th
        p = sigmoid(a + b * z)
        return float(np.mean(ll_vec(y, p)))

    res = minimize(nll, x0=np.array([0.0, 1.0]), method="Nelder-Mead",
                   options={"xatol": 1e-9, "fatol": 1e-12, "maxiter": 5000})
    return {"a": float(res.x[0]), "b": float(res.x[1])}


def apply_platt(q, par):
    return clip_p(sigmoid(par["a"] + par["b"] * logit(clip_p(q))))


def fit_isotonic(q, y):
    qr = np.round(clip_p(q), 2)
    iso = IsotonicRegression(y_min=CLIP_LO, y_max=CLIP_HI, out_of_bounds="clip")
    iso.fit(qr, np.asarray(y, float))
    return iso


def apply_isotonic(q, iso):
    return clip_p(iso.predict(np.round(clip_p(q), 2)))


def fit_lambda(q, y, delta, metric="logloss"):
    q = clip_p(q)
    y = np.asarray(y, float)
    d = np.asarray(delta, float)
    if not np.isfinite(d).any() or np.all(d == 0):
        return 0.0, float(np.mean(ll_vec(y, q)) if metric == "logloss" else np.mean(brier_vec(y, q)))

    def obj(lam):
        p = clip_p(q + lam * d)
        return float(np.mean(ll_vec(y, p) if metric == "logloss" else brier_vec(y, p)))

    res = minimize_scalar(obj, bounds=(0.0, 3.0), method="bounded")
    return float(res.x), float(res.fun)


def add_delta(train, test, key_cols=("market", "side"), min_n=100):
    t = train.copy()
    g_cell = t.groupby(list(key_cols), as_index=False).agg(
        base_rate=("hit", "mean"), mean_p=("p", "mean"), n=("hit", "size"))
    g_side = t.groupby(["side"], as_index=False).agg(
        base_rate_s=("hit", "mean"), mean_p_s=("p", "mean"), n_s=("hit", "size"))
    base_overall = float(t["hit"].mean())
    mp_overall = float(t["p"].mean())
    n_overall = int(len(t))
    out = {}
    for name, df in [("train", train), ("test", test)]:
        x = df.merge(g_cell, on=list(key_cols), how="left")
        x = x.merge(g_side[["side", "base_rate_s", "mean_p_s", "n_s"]], on="side", how="left")
        use_cell = x["n"].fillna(0) >= min_n
        use_side = (~use_cell) & (x["n_s"].fillna(0) >= min_n)
        br = np.where(use_cell, x["base_rate"], np.where(use_side, x["base_rate_s"], base_overall))
        mp = np.where(use_cell, x["mean_p"], np.where(use_side, x["mean_p_s"], mp_overall))
        x["base_rate_used"] = br
        x["mean_p_used"] = mp
        x["delta"] = br - mp
        x["fallback_level"] = np.where(use_cell, "cell", np.where(use_side, "side", "sport"))
        out[name] = x
    return out["train"], out["test"], {
        "overall_base_rate": base_overall, "overall_mean_p": mp_overall,
        "overall_n": n_overall, "cell_table": g_cell.to_dict("records"),
    }


def make_boot_idx(clusters, B=B_BOOT, seed=SEED):
    cl = pd.Series(clusters).astype(str).fillna("NA")
    codes, uniq = pd.factorize(cl, sort=True)
    codes = np.asarray(codes, dtype=int)
    G = len(uniq)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G), dtype=np.int32)
    return codes, G, idx


def boot_mean_diff(diff_rows, codes, idx):
    diff_rows = np.asarray(diff_rows, float)
    G = idx.shape[1]
    csum = np.bincount(codes, weights=diff_rows, minlength=G)
    ccnt = np.bincount(codes, minlength=G).astype(float)
    vals = csum[idx].sum(axis=1) / np.maximum(ccnt[idx].sum(axis=1), 1e-12)
    lo, hi = np.percentile(vals, [2.5, 97.5])
    p_one = (1.0 + np.sum(vals <= 0.0)) / (len(vals) + 1.0)
    p_two = min(1.0, 2.0 * min(p_one, 1.0 - p_one))
    return {"point": float(diff_rows.mean()), "ci95": [float(lo), float(hi)],
            "p_two_sided": float(p_two), "n": int(len(diff_rows)), "n_clusters": int(G)}


def boot_ece90_diff(y, pred_raw, pred_cand, codes, idx):
    y = np.asarray(y, float)
    pred_raw = np.asarray(pred_raw, float)
    pred_cand = np.asarray(pred_cand, float)
    G = idx.shape[1]
    nb_g = np.bincount(codes, minlength=G)
    sp_r = np.bincount(codes, weights=pred_raw, minlength=G)
    sp_c = np.bincount(codes, weights=pred_cand, minlength=G)
    sy = np.bincount(codes, weights=y, minlength=G)
    nb = nb_g[idx].sum(axis=1)
    my = sy[idx].sum(axis=1) / np.maximum(nb, 1e-12)
    gr = np.abs(sp_r[idx].sum(axis=1) / np.maximum(nb, 1e-12) - my)
    gc = np.abs(sp_c[idx].sum(axis=1) / np.maximum(nb, 1e-12) - my)
    vals = gr - gc
    point = abs(pred_raw.mean() - y.mean()) - abs(pred_cand.mean() - y.mean())
    lo, hi = np.percentile(vals, [2.5, 97.5])
    p_one = (1.0 + np.sum(vals <= 0.0)) / (len(vals) + 1.0)
    p_two = min(1.0, 2.0 * min(p_one, 1.0 - p_one))
    return {"point": float(point), "ci95": [float(lo), float(hi)],
            "p_two_sided": float(p_two), "n": int(len(y)), "n_clusters": int(G)}


def boot_roi(net, cost, codes, idx):
    net = np.asarray(net, float)
    cost = np.asarray(cost, float)
    if len(net) == 0 or cost.sum() <= 0:
        return {"n": int(len(net)), "roi": None, "ci95": [None, None],
                "p_one_sided": None, "sum_net": 0.0, "sum_cost": 0.0}
    G = idx.shape[1]
    sn = np.bincount(codes, weights=net, minlength=G)
    sc = np.bincount(codes, weights=cost, minlength=G)
    num = sn[idx].sum(axis=1)
    den = sc[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        vals = np.where(den > 0, num / den, np.nan)
    vals = vals[np.isfinite(vals)]
    point = float(net.sum() / cost.sum())
    lo, hi = np.percentile(vals, [2.5, 97.5]) if len(vals) else (np.nan, np.nan)
    p_one = ((1.0 + np.sum(vals <= 0.0)) / (len(vals) + 1.0)) if len(vals) else np.nan
    return {"n": int(len(net)), "roi": point, "ci95": [float(lo), float(hi)],
            "p_one_sided": float(p_one), "sum_net": float(net.sum()),
            "sum_cost": float(cost.sum())}


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, pd.Timestamp):
        return str(o)
    return o


# ---------------------------------------------------------------------------
# 1) strict parent filter audit (DISC-012 panel)
# ---------------------------------------------------------------------------
def audit_parent_strict():
    hcols = ["sport", "season", "date", "gid", "market", "side", "ask", "fair",
             "hit", "price_source", "f_p_model", "alt_dist"]
    h = pd.read_parquet(HIST, columns=hcols)
    h["date"] = pd.to_datetime(h["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    for c in ["ask", "fair", "hit", "f_p_model", "alt_dist"]:
        h[c] = pd.to_numeric(h[c], errors="coerce")
    valid = h["hit"].isin([0, 1]) & (h["ask"] > 0) & (h["ask"] < 1.0)
    a90 = valid & (h["ask"] >= ASK_MIN)
    by_src = h.groupby("price_source").agg(rows=("hit", "size")).to_dict("index")
    by_src90 = h[a90].groupby("price_source").agg(
        rows=("hit", "size"), dates=("date", "nunique"), games=("gid", "nunique"),
        mean_ask=("ask", "mean"), mean_hit=("hit", "mean")).reset_index().to_dict("records")
    for r in by_src90:
        r["ask_minus_hit_pp"] = 100.0 * (r["mean_ask"] - r["mean_hit"])
    fair_eq_ask = h.groupby("price_source").apply(
        lambda d: float((np.abs(d["ask"] - d["fair"]) < 1e-9).mean()), include_groups=False).to_dict()
    dropped_90 = int(a90.sum() - ((h["price_source"] == "consensus_main") & a90).sum())

    cm = h[(h["price_source"] == "consensus_main") & a90].copy()
    cm["market"] = cm["market"].astype(str)
    cm["side"] = cm["side"].astype(str)
    cm_by = cm.groupby(["sport", "season", "market", "side"]).agg(
        n=("hit", "size"), dates=("date", "nunique"), mean_ask=("ask", "mean"),
        mean_hit=("hit", "mean")).reset_index().to_dict("records")
    cm["panel"] = "nba_consensus_realvig"

    fcols = ["sport", "season", "date", "gid", "market", "side", "ask", "fair",
             "hit", "price_source", "f_p_model"]
    f = pd.read_parquet(FWD, columns=fcols)
    f["date"] = pd.to_datetime(f["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    for c in ["ask", "fair", "hit", "f_p_model"]:
        f[c] = pd.to_numeric(f[c], errors="coerce")
    f = f[(f["price_source"] == "kalshi_ask") & (~f["date"].isin(BAD_DATES)) &
          (f["ask"] > 0) & (f["ask"] < 1.0) & (f["hit"].isin([0, 1]))].copy()
    f["season"] = "2026-27"
    fa90 = f[f["ask"] >= ASK_MIN].copy()
    fa_by = fa90.groupby(["sport", "market", "side"]).agg(
        n=("hit", "size"), dates=("date", "nunique"), games=("gid", "nunique"),
        mean_ask=("ask", "mean"), mean_hit=("hit", "mean")).reset_index()
    fa_by["ask_minus_hit_pp"] = 100.0 * (fa_by["mean_ask"] - fa_by["mean_hit"])
    fa_by_rec = fa_by.to_dict("records")
    fa90["panel"] = "kalshi_fwd"

    db_info = {}
    try:
        import sqlite3
        scon = sqlite3.connect(f"file:{ODDS_DB}?mode=ro", uri=True)
        cur = scon.cursor()
        cur.execute("PRAGMA query_only=ON")
        db_info = {"path": "data/odds_hist.db?mode=ro", "query_only": True,
                   "prop_lines_rows": int(cur.execute("select count(*) from prop_lines").fetchone()[0]),
                   "events_rows": int(cur.execute("select count(*) from events").fetchone()[0]),
                   "sports": [r[0] for r in cur.execute("select distinct sport from events").fetchall()],
                   "markets": [r[0] for r in cur.execute("select distinct market from prop_lines").fetchall()]}
        scon.close()
    except Exception as e:
        db_info = {"error": str(e)}

    audit = {
        "historical_rows_by_price_source": {k: int(v["rows"]) for k, v in by_src.items()},
        "historical_ask90_by_price_source": by_src90,
        "fair_equals_ask_share_by_price_source": fair_eq_ask,
        "hist_ask90_total": int(a90.sum()),
        "hist_ask90_kept_consensus_main": int(len(cm)),
        "hist_ask90_dropped_non_realvig": dropped_90,
        "consensus_main_ask90_by_cell": cm_by,
        "consensus_main_ask90_rows": int(len(cm)),
        "kalshi_forward_rows_valid": int(len(f)),
        "kalshi_forward_ask90_rows": int(len(fa90)),
        "kalshi_forward_ask90_by_market": fa_by_rec,
        "db_coverage_probe": db_info,
        "rule": "price_source in {consensus_main, kalshi_ask} only; translated_main_fair/book_game_contract/book_contract dropped",
    }
    log(f"strict audit: hist ask90 total={audit['hist_ask90_total']:,} kept consensus_main="
        f"{len(cm)} dropped={dropped_90:,}; fwd kalshi ask90={len(fa90):,}")
    return audit, cm, fa90


# ---------------------------------------------------------------------------
# 2) Panel K: Dec-2026 real Kalshi asks (quote_time_log + results.jsonl)
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    n_lines = 0
    with open(RESULTS) as fh:
        for line in fh:
            n_lines += 1
            try:
                o = json.loads(line)
            except Exception:
                continue
            if str(o.get("status", "")).lower() != "finalized":
                continue
            r = str(o.get("result", "")).lower()
            if r in ("yes", "no"):
                res[str(o["ticker"])] = 1 if r == "yes" else 0
    return res, n_lines


def build_panel_k():
    res, n_res_lines = load_results_map()
    con = duckdb.connect()
    con.execute("SET threads=1; SET memory_limit='1200MB'; SET preserve_insertion_order=false")
    con.register("res", pd.DataFrame({"ticker": list(res.keys()), "res_yes": list(res.values())}))
    q = """
    WITH base AS (
      SELECT ticker, sport, series, market_type, side, line, player, ask, bid, game_key,
             game_id, game_start_utc, snapshot_ts_utc, minutes_to_tip, volume, open_interest,
             strftime(timezone('America/New_York', cast(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') et_date,
             row_number() OVER (PARTITION BY ticker, side ORDER BY snapshot_ts_utc DESC) rn_l,
             row_number() OVER (PARTITION BY ticker, side ORDER BY snapshot_ts_utc ASC) rn_f,
             count(*) OVER (PARTITION BY ticker, side) n_snaps
      FROM read_parquet('research/model_continuous/quote_time_log/log/*.parquet', union_by_name=true)
      WHERE pregame = true AND ask_valid = true
    ), firsts AS (
      SELECT ticker, side, ask AS first_ask FROM base WHERE rn_f = 1
    )
    SELECT b.ticker, b.sport, b.series, b.market_type, b.side, b.line, b.player,
           b.ask, b.bid, b.game_key, b.game_id, b.game_start_utc, b.snapshot_ts_utc,
           b.minutes_to_tip, b.volume, b.open_interest, b.et_date, b.n_snaps,
           f.first_ask, r.res_yes
    FROM base b JOIN firsts f USING(ticker, side) LEFT JOIN res r USING(ticker)
    WHERE b.rn_l = 1
    """
    d = con.execute(q).df()
    con.close()
    n_all = len(d)
    d["ask"] = pd.to_numeric(d["ask"], errors="coerce")
    d["bid"] = pd.to_numeric(d["bid"], errors="coerce")
    d["first_ask"] = pd.to_numeric(d["first_ask"], errors="coerce")
    d["res_yes"] = pd.to_numeric(d["res_yes"], errors="coerce")
    d["hit"] = np.where(d["side"].astype(str).str.lower() == "yes", d["res_yes"], 1.0 - d["res_yes"])
    d["spread"] = d["ask"] - d["bid"]
    d["et_date"] = d["et_date"].astype(str)
    n_joined = int(d["res_yes"].notna().sum())
    n_dates_all = int(d["et_date"].nunique())
    n90_raw = int((d["res_yes"].notna() & (d["ask"] >= ASK_MIN) & (d["ask"] < 1.0)).sum())
    ok = (d["res_yes"].notna() & d["ask"].notna() & d["bid"].notna() &
          (d["ask"] > 0) & (d["ask"] < 1.0) & (d["bid"] >= 0) &
          (d["ask"] >= ASK_MIN) & (d["spread"] <= 0.05 + 1e-9) &
          (~d["et_date"].isin(BAD_DATES)) & d["hit"].isin([0, 1]))
    x0 = d[ok].copy()
    # DNP exclusion (CoS-064 Guardrail 1): NBA/NHL player-prop legs only; team markets have no DNP.
    dnp_excl = 0
    box_matched = {"NBA": 0, "NHL": 0}
    box_unmatched = {"NBA": 0, "NHL": 0}
    drop_idx = set()
    if len(x0):
        nb = pd.read_parquet(DATA / "nba_box_player_games.parquet")
        nh = pd.read_parquet(DATA / "nhl_box_player_games.parquet")
        nb = nb.copy(); nh = nh.copy()
        nb["date"] = nb["date"].astype(str); nh["date"] = nh["date"].astype(str)
        nb["pn"] = nb["player"].astype(str).str.lower().str.strip()
        nh["ln"] = nh["player"].astype(str).str.replace(r"^[A-Z]\.\s*", "", regex=True).str.lower().str.strip()
        def _expand(df, key):
            parts = []
            for sh in (0, -1):
                t = df.copy()
                t["d_et"] = (pd.to_datetime(t["date"]) + pd.Timedelta(days=sh)).dt.strftime("%Y-%m-%d")
                t["_dnp"] = t["dnp"].astype(bool) if "dnp" in t.columns else False
                parts.append(t[["d_et", key, "_dnp", "minutes"]].rename(columns={"_dnp": "dnp"}))
            return pd.concat(parts, ignore_index=True).drop_duplicates(["d_et", key])
        nbe = _expand(nb, "pn")
        nhe = _expand(nh, "ln")
        b_mask = x0["sport"] == "NBA"
        if b_mask.any():
            q = x0.loc[b_mask, ["et_date", "player"]].copy()
            q["pn"] = q["player"].astype(str).str.lower().str.strip()
            m = q.merge(nbe, left_on=["et_date", "pn"], right_on=["d_et", "pn"], how="left")
            matched = m["minutes"].notna().to_numpy()
            bad = matched & ((m["dnp"].fillna(False).astype(bool).to_numpy()) | (m["minutes"].fillna(1).to_numpy() <= 0))
            box_matched["NBA"] += int(matched.sum()); box_unmatched["NBA"] += int((~matched).sum())
            dnp_excl += int(bad.sum())
            drop_idx.update(np.asarray(q.index)[np.asarray(bad, dtype=bool)].tolist())
        h_mask = x0["sport"] == "NHL"
        if h_mask.any():
            q = x0.loc[h_mask, ["et_date", "player"]].copy()
            q["ln"] = q["player"].astype(str).str.split().str[-1].str.lower()
            m = q.merge(nhe, left_on=["et_date", "ln"], right_on=["d_et", "ln"], how="left")
            matched = m["minutes"].notna().to_numpy()
            bad = matched & (m["minutes"].fillna(1).to_numpy() <= 0)
            box_matched["NHL"] += int(matched.sum()); box_unmatched["NHL"] += int((~matched).sum())
            dnp_excl += int(bad.sum())
            drop_idx.update(np.asarray(q.index)[np.asarray(bad, dtype=bool)].tolist())
    x = x0.drop(index=list(drop_idx)).copy() if drop_idx else x0.copy()
    x["market"] = x["market_type"].astype(str)
    x["panel"] = "kalshi_dec2026"
    x["season"] = "2026-27"
    x["date"] = x["et_date"]
    x["gid"] = x["game_key"].astype(str).where(x["game_key"].notna(), "UNK|" + x["date"].astype(str) + "|" + x["ticker"].astype(str))
    x["p"] = clip_p(x["ask"])
    x["ask_drift"] = x["ask"] - x["first_ask"]
    x["log_volume"] = np.log1p(np.maximum(pd.to_numeric(x["volume"], errors="coerce"), 0))
    x["log_oi"] = np.log1p(np.maximum(pd.to_numeric(x["open_interest"], errors="coerce"), 0))
    x["log_minutes"] = np.log1p(np.maximum(pd.to_numeric(x["minutes_to_tip"], errors="coerce"), 0))
    x["log_nsnaps"] = np.log1p(np.maximum(pd.to_numeric(x["n_snaps"], errors="coerce"), 0))
    x = x.sort_values(["date", "gid", "ticker", "side"]).reset_index(drop=True)

    by_sp = x.groupby("sport").agg(n=("hit", "size"), games=("gid", "nunique"),
                                   dates=("date", "nunique"), mean_ask=("ask", "mean"),
                                   mean_hit=("hit", "mean")).reset_index()
    by_sp["ask_minus_hit_pp"] = 100.0 * (by_sp["mean_ask"] - by_sp["mean_hit"])
    by_mkt = x.groupby(["sport", "market"]).agg(n=("hit", "size"), games=("gid", "nunique"),
                                                dates=("date", "nunique"), mean_ask=("ask", "mean"),
                                                mean_hit=("hit", "mean")).reset_index()
    by_mkt["ask_minus_hit_pp"] = 100.0 * (by_mkt["mean_ask"] - by_mkt["mean_hit"])
    by_date = x.groupby("date").agg(n=("hit", "size"), games=("gid", "nunique")).reset_index()
    audit = {
        "source": "research/model_continuous/quote_time_log/log/*.parquet + research/forward_tracker/results.jsonl",
        "quote_files": len(list(QTL_DIR.glob("*.parquet"))),
        "latest_pregame_ask_valid_rows": int(n_all),
        "results_jsonl_lines": int(n_res_lines),
        "results_finalized_yn_tickers": int(len(res)),
        "settled_legs_joined": int(n_joined),
        "settled_et_dates": int(n_dates_all),
        "ask90_before_spread_filter": int(n90_raw),
        "ask90_final_rows": int(len(x)),
        "ask90_dropped_spread_gt_05": int(n90_raw - len(x) - dnp_excl),
        "dnp_excluded": int(dnp_excl),
        "dnp_box_matched_legs": box_matched,
        "dnp_box_unmatched_legs": box_unmatched,
        "dnp_note": "NBA/NHL player-prop legs matched to box score by ET date (box UTC date shifted -1..0) and player name; dnp=True or minutes<=0 excluded. NCAAB/team markets have no DNP. Box coverage ends 2026-12-26, so 2026-12-27 prop legs are unmatched and kept.",
        "ask90_by_sport": by_sp.to_dict("records"),
        "ask90_by_sport_market": by_mkt.to_dict("records"),
        "ask90_by_date": by_date.to_dict("records"),
        "dates_min": str(x["date"].min()), "dates_max": str(x["date"].max()),
        "games": int(x["gid"].nunique()),
        "bad_dates_present": sorted(set(x["date"]) & BAD_DATES),
        "f3_full_coverage_gate": bool(n_dates_all >= 15 and n_joined >= 23000),
        "translated_main_fair_rows_used": 0,
        "et_date_conversion": "America/New_York date of game_start_utc (not UTC slice)",
        "spread_filter": "ask - bid <= 0.05",
    }
    log(f"panel K: {len(x):,} 90%+ real-ask legs, {x['date'].nunique()} dates, "
        f"{x['gid'].nunique()} games; joined={n_joined:,}, dates={n_dates_all}")
    return x, audit


# ---------------------------------------------------------------------------
# 3) Panel S: expanded real-vig book consensus (Sharp/OddsAPI close, alt lines)
# ---------------------------------------------------------------------------
def build_sharp_consensus_raw():
    WORK.mkdir(parents=True, exist_ok=True)
    if SHARP_CACHE.exists():
        return pd.read_parquet(SHARP_CACHE)
    con = duckdb.connect()
    tmp_dir = WORK / "duckdb_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    con.execute("SET threads=1; SET memory_limit='1500MB'; "
                f"SET temp_directory='{tmp_dir}'; SET preserve_insertion_order=false")
    q = """
    WITH latest AS (
      SELECT sport, event_id, bookmaker, market, outcome, point, home_team, away_team,
             commence_time, arg_max(price, snapshot_ts) price
      FROM read_parquet('research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet')
      WHERE sport IN ('nba','nhl','nfl') AND market IN ('alternate_spreads','alternate_totals')
      GROUP BY 1,2,3,4,5,6,7,8,9
    ), imp AS (
      SELECT *, CASE WHEN CAST(price AS DOUBLE) > 0 THEN 100.0/(CAST(price AS DOUBLE)+100.0)
                     ELSE (-CAST(price AS DOUBLE))/((-CAST(price AS DOUBLE))+100.0) END p
      FROM latest
    ), cons AS (
      SELECT sport, event_id, market, outcome, point, any_value(home_team) ht,
             any_value(away_team) awt, any_value(commence_time) ct,
             count(DISTINCT bookmaker) nb, median(p) p_med
      FROM imp GROUP BY 1,2,3,4,5
      HAVING count(DISTINCT bookmaker) >= 3 AND median(p) >= 0.90
    )
    SELECT * FROM cons
    """
    df = con.execute(q).df()
    con.close()
    df.to_parquet(SHARP_CACHE, index=False)
    return df


def load_games_normalized():
    nb = pd.read_parquet(DATA / "nba_games.parquet")
    nh = pd.read_parquet(DATA / "nhl_games.parquet")
    nf = pd.read_parquet(DATA / "nfl_games.parquet")
    out = []
    for sp, df, dc, hc, ac, hs, as_ in [
        ("NBA", nb, "date", "home", "away", "home_score", "away_score"),
        ("NHL", nh, "date", "home", "away", "home_score", "away_score"),
        ("NFL", nf, "gameday", "home_team", "away_team", "home_score", "away_score"),
    ]:
        z = df[[dc, hc, ac, hs, as_]].copy()
        z.columns = ["date", "home", "away", "home_score", "away_score"]
        z["sport"] = sp
        z["home_k"] = z["home"].astype(str).map(lambda s: G2K[sp].get(s, s))
        z["away_k"] = z["away"].astype(str).map(lambda s: G2K[sp].get(s, s))
        z["date"] = z["date"].astype(str).str[:10]
        z = z.dropna(subset=["home_score", "away_score"])
        out.append(z[["sport", "date", "home_k", "away_k", "home_score", "away_score"]])
    g = pd.concat(out, ignore_index=True).drop_duplicates(["sport", "date", "home_k", "away_k"])
    g["home_score"] = pd.to_numeric(g["home_score"], errors="coerce")
    g["away_score"] = pd.to_numeric(g["away_score"], errors="coerce")
    g = g.dropna(subset=["home_score", "away_score"]).copy()
    return g


def add_schedule_form_features(g):
    rows = []
    for r in g.itertuples(index=False):
        rows.append((r.sport, r.home_k, r.date, 1, r.home_score, r.away_score))
        rows.append((r.sport, r.away_k, r.date, 0, r.away_score, r.home_score))
    t = pd.DataFrame(rows, columns=["sport", "team", "date", "is_home", "score", "opp_score"])
    t["date_dt"] = pd.to_datetime(t["date"], errors="coerce")
    t["win"] = (t["score"] > t["opp_score"]).astype(float)
    t["margin"] = t["score"] - t["opp_score"]
    t = t.sort_values(["sport", "team", "date_dt"]).reset_index(drop=True)
    feats = []
    for (sp, tm), d in t.groupby(["sport", "team"], sort=False):
        d = d.sort_values("date_dt")
        dates = d["date_dt"].to_numpy()
        prev = np.empty(len(d))
        prev[0] = np.nan
        prev[1:] = (dates[1:] - dates[:-1]) / np.timedelta64(1, "D")
        rest = prev
        b2b = np.where(np.isfinite(prev), (prev <= 1.0).astype(float), np.nan)
        g4 = np.full(len(d), np.nan)
        for i in range(len(d)):
            if i < 1:
                continue
            prior = dates[max(0, i - 5):i]
            cnt = np.sum((prior >= dates[i] - np.timedelta64(3, "D")) & (prior < dates[i]))
            g4[i] = float(cnt >= 2)
        form5 = d["win"].shift(1).rolling(5, min_periods=1).mean().to_numpy()
        form5 = np.where(np.arange(len(d)) >= 1, form5, np.nan)
        margin5 = d["margin"].shift(1).rolling(5, min_periods=1).mean().to_numpy()
        margin5 = np.where(np.arange(len(d)) >= 1, margin5, np.nan)
        feats.append(pd.DataFrame({
            "sport": sp, "team": tm, "date": d["date"].to_numpy(),
            "rest": rest, "b2b": b2b, "three_in_four": g4,
            "form5": form5, "margin5": margin5}))
    ft = pd.concat(feats, ignore_index=True)
    hf = ft.add_prefix("h_").rename(columns={"h_sport": "sport", "h_team": "home_k", "h_date": "date"})
    af = ft.add_prefix("a_").rename(columns={"a_sport": "sport", "a_team": "away_k", "a_date": "date"})
    out = g.merge(hf, on=["sport", "date", "home_k"], how="left")
    out = out.merge(af, on=["sport", "date", "away_k"], how="left")
    return out


def build_panel_s():
    raw = build_sharp_consensus_raw()
    games = add_schedule_form_features(load_games_normalized())

    df = raw.copy()
    df["sp"] = df["sport"].str.upper()
    df["ht_k"] = [FULL2CODE.get((sp, norm_name(x))) for sp, x in zip(df["sp"], df["ht"])]
    df["aw_k"] = [FULL2CODE.get((sp, norm_name(x))) for sp, x in zip(df["sp"], df["awt"])]
    df["ct"] = pd.to_datetime(df["ct"], utc=True, errors="coerce")
    df["date"] = df["ct"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df["point"] = pd.to_numeric(df["point"], errors="coerce")
    df = df.dropna(subset=["ht_k", "aw_k", "date", "point"])

    m = df.merge(games, left_on=["sp", "date", "ht_k", "aw_k"],
                 right_on=["sport", "date", "home_k", "away_k"],
                 how="left", suffixes=("", "_g"))
    if "home_score" not in m.columns:
        raise RuntimeError("games join failed")
    matched = m["home_score"].notna()
    log(f"panel S sharp events matched to games: {matched.mean():.3f} "
        f"({int(matched.sum())}/{len(m)})")

    hit = np.full(len(m), np.nan)
    side = np.full(len(m), "", dtype=object)
    is_spread = m["market"].eq("alternate_spreads").to_numpy()
    oc = [FULL2CODE.get((sp, norm_name(x))) for sp, x in zip(m["sp"], m["outcome"])]
    oc = np.array(["" if x is None else x for x in oc], dtype=object)
    home_k = m["home_k"].astype(str).to_numpy()
    away_k = m["away_k"].astype(str).to_numpy()
    hs = m["home_score"].to_numpy(float)
    as_ = m["away_score"].to_numpy(float)
    pt = m["point"].to_numpy(float)
    sp_mask = is_spread & np.isfinite(hs) & np.isfinite(as_)
    is_home = sp_mask & (oc == home_k)
    is_away = sp_mask & (oc == away_k)
    margin = np.where(is_home, hs - as_, as_ - hs)
    cov = margin + pt
    hit_sp = np.where(cov > 0, 1.0, np.where(cov < 0, 0.0, np.nan))
    hit = np.where(sp_mask, hit_sp, hit)
    side = np.where(sp_mask, np.where(is_home, "HOME", np.where(is_away, "AWAY", "")), side)
    tot_mask = (~is_spread) & np.isfinite(hs) & np.isfinite(as_)
    total = hs + as_
    out_l = m["outcome"].astype(str).str.lower().to_numpy()
    over = tot_mask & (out_l == "over")
    under = tot_mask & (out_l == "under")
    hit_t = np.where(total > pt, 1.0, np.where(total < pt, 0.0, np.nan))
    hit_tu = np.where(total < pt, 1.0, np.where(total > pt, 0.0, np.nan))
    hit = np.where(over, hit_t, hit)
    hit = np.where(under, hit_tu, hit)
    side = np.where(over, "OVER", side)
    side = np.where(under, "UNDER", side)

    team_code = np.where(is_home, home_k, np.where(is_away, away_k, ""))
    opp_code = np.where(is_home, away_k, np.where(is_away, home_k, ""))

    x = pd.DataFrame({
        "panel": "sharp_book",
        "sport": m["sp"].astype(str).to_numpy(),
        "date": m["date"].astype(str).to_numpy(),
        "gid": m["event_id"].astype(str).to_numpy(),
        "market": np.where(is_spread, "spread", "total"),
        "side": side,
        "ask": clip_p(m["p_med"].to_numpy(float)),
        "hit": hit, "n_books": m["nb"].to_numpy(float), "line": pt,
        "home_k": home_k, "away_k": away_k, "team_k": team_code, "opp_k": opp_code,
        "is_home": np.where(sp_mask, is_home.astype(float), np.nan),
        "h_rest": m["h_rest"].to_numpy(float), "a_rest": m["a_rest"].to_numpy(float),
        "h_b2b": m["h_b2b"].to_numpy(float), "a_b2b": m["a_b2b"].to_numpy(float),
        "h_form5": m["h_form5"].to_numpy(float), "a_form5": m["a_form5"].to_numpy(float),
        "h_margin5": m["h_margin5"].to_numpy(float), "a_margin5": m["a_margin5"].to_numpy(float),
        "home_score": hs, "away_score": as_,
    })
    x["team_rest"] = np.where(x["is_home"] == 1, x["h_rest"], x["a_rest"])
    x["opp_rest"] = np.where(x["is_home"] == 1, x["a_rest"], x["h_rest"])
    x["team_b2b"] = np.where(x["is_home"] == 1, x["h_b2b"], x["a_b2b"])
    x["team_form5"] = np.where(x["is_home"] == 1, x["h_form5"], x["a_form5"])
    x["team_margin5"] = np.where(x["is_home"] == 1, x["h_margin5"], x["a_margin5"])
    x["opp_form5"] = np.where(x["is_home"] == 1, x["a_form5"], x["h_form5"])
    x["opp_margin5"] = np.where(x["is_home"] == 1, x["a_margin5"], x["h_margin5"])
    for c, fc in [("team_rest", "h_rest"), ("opp_rest", "a_rest"), ("team_b2b", "h_b2b"),
                  ("team_form5", "h_form5"), ("opp_form5", "a_form5"),
                  ("team_margin5", "h_margin5"), ("opp_margin5", "a_margin5")]:
        x[c] = x[c].fillna(x[fc])
    x["rest_diff"] = x["team_rest"] - x["opp_rest"]
    x["form_diff"] = x["team_form5"] - x["opp_form5"]
    x["margin_diff"] = x["team_margin5"] - x["opp_margin5"]
    x["line_dist"] = np.where(x["market"] == "spread", np.abs(x["line"]), np.nan)
    tot = x["market"] == "total"
    if tot.any():
        med = x[tot].groupby(["sport", "date"])["line"].transform("median")
        x.loc[tot, "line_dist"] = (x.loc[tot, "line"] - med).abs()

    yr = x["date"].str[:4].astype(int)
    mo = x["date"].str[5:7].astype(int)
    sy = np.where(mo >= 7, yr, yr - 1)
    x["season"] = [f"{a}-{(a + 1) % 100:02d}" for a in sy]
    x["p"] = clip_p(x["ask"])

    n_raw = len(x)
    n_push = int(x["hit"].isna().sum())
    ok = (x["hit"].isin([0, 1]) & x["ask"].notna() & (x["ask"] >= ASK_MIN) &
          (x["ask"] < 1.0) & (x["n_books"] >= 3) & (~x["date"].isin(BAD_DATES)))
    xs = x[ok].copy().reset_index(drop=True)

    by_sp = xs.groupby(["sport", "season"]).agg(
        n=("hit", "size"), games=("gid", "nunique"), dates=("date", "nunique"),
        mean_ask=("ask", "mean"), mean_hit=("hit", "mean"),
        mean_books=("n_books", "mean")).reset_index()
    by_sp["ask_minus_hit_pp"] = 100.0 * (by_sp["mean_ask"] - by_sp["mean_hit"])
    by_mkt = xs.groupby(["sport", "market"]).agg(
        n=("hit", "size"), mean_ask=("ask", "mean"), mean_hit=("hit", "mean")).reset_index()
    audit = {
        "source": "research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet "
                  "(real book offers with vig; latest snapshot per book/market/outcome/line; "
                  "median implied probability across >=3 bookmakers; alternate spreads/totals)",
        "raw_consensus_ask90_rows": int(n_raw),
        "matched_to_games_share": float(matched.mean()),
        "pushes_dropped": n_push,
        "final_rows": int(len(xs)),
        "final_sports": xs["sport"].value_counts().to_dict(),
        "final_seasons": xs["season"].value_counts().to_dict(),
        "bad_dates_present": sorted(set(xs["date"]) & BAD_DATES),
        "by_sport_season": by_sp.to_dict("records"),
        "by_sport_market": by_mkt.to_dict("records"),
        "dates_min": str(xs["date"].min()), "dates_max": str(xs["date"].max()),
        "games": int(xs["gid"].nunique()),
        "translated_main_fair_rows_used": 0,
        "label": "real-vig book consensus on offered alternate lines (NOT parent consensus_main, NOT Kalshi ask)",
    }
    log(f"panel S: {len(xs):,} 90%+ real-vig book-consensus legs, "
        f"{xs['gid'].nunique()} games, seasons {xs['season'].value_counts().to_dict()}")
    return xs, audit


# ---------------------------------------------------------------------------
# 4) block evaluation (reuse DISC-012)
# ---------------------------------------------------------------------------
def price_matched_placebo(te, take_mask, ask, y, cost, n_rep=200, seed=SEED + 9):
    if take_mask.sum() == 0:
        return {"n": 0, "roi": None, "p_two_sided": None}
    rng = np.random.default_rng(seed)
    sport = te["sport"].astype(str).to_numpy()
    sel = np.where(take_mask)[0]
    pool = np.where(~take_mask)[0]
    rois = []
    base_roi = float((y[sel] - cost[sel]).sum() / cost[sel].sum())
    for _ in range(n_rep):
        pick = []
        for s in sel:
            cand = pool[(sport[pool] == sport[s])]
            if len(cand) == 0:
                cand = pool
            if len(cand) == 0:
                continue
            d = np.abs(ask[cand] - ask[s])
            k = np.argsort(d)[:max(1, min(5, len(cand)))]
            pick.append(int(cand[rng.choice(k)]))
        if not pick:
            continue
        pick = np.array(pick)
        rois.append(float((y[pick] - cost[pick]).sum() / cost[pick].sum()))
    if not rois:
        return {"n": int(len(sel)), "roi": None, "p_two_sided": None}
    rois = np.array(rois)
    p_two = float(min(1.0, 2.0 * min((1 + np.sum(rois >= base_roi)) / (len(rois) + 1),
                                     (1 + np.sum(rois <= base_roi)) / (len(rois) + 1))))
    return {"n": int(len(sel)), "roi": float(base_roi),
            "placebo_mean_roi": float(rois.mean()),
            "placebo_ci95": [float(np.percentile(rois, 2.5)), float(np.percentile(rois, 97.5))],
            "p_two_sided": p_two, "n_rep": int(len(rois))}


def evaluate_block(bid, tr, te, key_cols, real_ask=False, fee_apply=True,
                   kind="real_kalshi_ask", meta=None):
    tr = tr.sort_values(["date", "gid"]).reset_index(drop=True)
    te = te.sort_values(["date", "gid"]).reset_index(drop=True)
    if len(tr) == 0 or len(te) == 0:
        return {"id": bid, "error": "empty", "n_train": int(len(tr)), "n_test": int(len(te)),
                "meta": meta or {}}
    tr, te, brmeta = add_delta(tr, te, key_cols=tuple(key_cols))

    lam_ll, _ = fit_lambda(tr["p"].to_numpy(), tr["hit"].to_numpy(), tr["delta"].to_numpy(), "logloss")
    lam_br, _ = fit_lambda(tr["p"].to_numpy(), tr["hit"].to_numpy(), tr["delta"].to_numpy(), "brier")
    platt_par = fit_platt(tr["p"].to_numpy(), tr["hit"].to_numpy())
    iso = fit_isotonic(tr["p"].to_numpy(), tr["hit"].to_numpy())

    y = te["hit"].to_numpy(float)
    raw_p = clip_p(te["p"].to_numpy(float))
    delta_te = te["delta"].to_numpy(float)
    preds = {
        "raw": raw_p,
        "platt": apply_platt(raw_p, platt_par),
        "isotonic": apply_isotonic(raw_p, iso),
        "p_shift": clip_p(raw_p + lam_ll * delta_te),
        "p_shift_lam1": clip_p(raw_p + 1.0 * delta_te),
        "p_shift_brier": clip_p(raw_p + lam_br * delta_te),
        "cap95": clip_p(np.minimum(raw_p, 0.95)),
        "cap94": clip_p(np.minimum(raw_p, 0.94)),
    }

    date_vals = te["date"].astype(str).to_numpy()
    gid_vals = (te["gid"].astype(str) + "|" + te["date"].astype(str)).to_numpy()
    codes_d, Gd, idx_d = make_boot_idx(date_vals, seed=SEED)
    codes_g, Gg, idx_g = make_boot_idx(gid_vals, seed=SEED + 1)

    metrics = {}
    for name, p in preds.items():
        metrics[name] = {
            "n": int(len(y)), "mean_p": float(p.mean()), "mean_hit": float(y.mean()),
            "ece90": ece90(y, p), "ece_fixed": ece_fixed(y, p),
            "brier": float(np.mean(brier_vec(y, p))),
            "logloss": float(np.mean(ll_vec(y, p))),
            "cal_gap_pp": float(100.0 * (p.mean() - y.mean())),
        }

    contrasts = [("p_shift", "raw"), ("p_shift_lam1", "raw"), ("platt", "raw"),
                 ("isotonic", "raw"), ("cap95", "raw"), ("cap94", "raw"),
                 ("p_shift", "platt"), ("p_shift", "isotonic"),
                 ("p_shift", "cap95"), ("p_shift", "cap94")]
    tests = []
    for cand, base in contrasts:
        pc = preds[cand]
        pb = preds[base]
        for metric in ["ece90", "brier", "logloss"]:
            if metric == "ece90":
                r_d = boot_ece90_diff(y, pb, pc, codes_d, idx_d)
                r_g = boot_ece90_diff(y, pb, pc, codes_g, idx_g)
            else:
                fn = brier_vec if metric == "brier" else ll_vec
                diff = fn(y, pb) - fn(y, pc)
                r_d = boot_mean_diff(diff, codes_d, idx_d)
                r_g = boot_mean_diff(diff, codes_g, idx_g)
            tests.append({"block": bid, "metric": metric, "candidate": cand,
                          "baseline": base, "date_cluster": r_d, "game_cluster": r_g})

    roi = None
    if real_ask or fee_apply:
        ask = te["ask"].to_numpy(float)
        fee = taker_fee(ask) if fee_apply else np.zeros_like(ask)
        cost = ask + fee
        codes_r, Gr, idx_r = make_boot_idx(date_vals, seed=SEED + 2)
        codes_rg, Grg, idx_rg = make_boot_idx(gid_vals, seed=SEED + 3)
        roi = {
            "kind": kind, "real_ask": bool(real_ask), "fee_applied": bool(fee_apply),
            "n": int(len(y)),
            "all_rows": {
                "mean_hit": float(y.mean()), "mean_ask": float(ask.mean()),
                "mean_fee": float(fee.mean()),
                "gross_edge_pp": float(100.0 * (y.mean() - ask.mean())),
                "post_fee_edge_pp": float(100.0 * np.mean(y - ask - fee)),
                "post_fee_roi_date": boot_roi(y - ask - fee, cost, codes_r, idx_r),
                "post_fee_roi_game": boot_roi(y - ask - fee, cost, codes_rg, idx_rg),
                "post_fee_rfq95_edge_pp": float(100.0 * np.mean(RFQ_H * y - ask - fee)),
                "post_fee_rfq95_roi_date": boot_roi(RFQ_H * y - ask - fee, cost, codes_r, idx_r),
            },
            "by_model": {},
        }
        for name, p in preds.items():
            edge = p - ask - fee
            take = edge > 0
            pme = {"n_take": int(take.sum()), "take_frac": float(take.mean()),
                   "mean_model_edge_all_pp": float(100.0 * edge.mean()),
                   "mean_model_edge_rfq95_all_pp": float(100.0 * (RFQ_H * p - ask - fee).mean())}
            if take.sum() > 0:
                codes_t, G_t, idx_t = make_boot_idx(date_vals[take], seed=SEED + 4)
                codes_tg, G_tg, idx_tg = make_boot_idx(gid_vals[take], seed=SEED + 5)
                pme["take_post_fee_date"] = boot_roi(y[take] - ask[take] - fee[take],
                                                    cost[take], codes_t, idx_t)
                pme["take_post_fee_game"] = boot_roi(y[take] - ask[take] - fee[take],
                                                    cost[take], codes_tg, idx_tg)
                pme["take_n_dates"] = int(te.loc[take, "date"].nunique())
                pme["take_post_fee_rfq95"] = boot_roi(RFQ_H * y[take] - ask[take] - fee[take],
                                                     cost[take], codes_t, idx_t)
                pme["placebo"] = price_matched_placebo(te, take, ask, y, cost)
            roi["by_model"][name] = pme

    res = {
        "id": bid, "meta": meta or {}, "kind": kind,
        "n_train": int(len(tr)), "n_test": int(len(te)),
        "train_dates": int(tr["date"].nunique()), "test_dates": int(te["date"].nunique()),
        "train_games": int(tr["gid"].nunique()), "test_games": int(te["gid"].nunique()),
        "dmin": str(te["date"].min()), "dmax": str(te["date"].max()),
        "mean_ask_test": float(te["ask"].mean()),
        "mean_p_train": float(tr["p"].mean()), "mean_hit_train": float(tr["hit"].mean()),
        "base_rate_meta": {
            "overall_base_rate": brmeta["overall_base_rate"],
            "overall_mean_p": brmeta["overall_mean_p"],
            "overall_n": brmeta["overall_n"],
            "test_fallback_counts": te["fallback_level"].value_counts().to_dict(),
            "train_fallback_counts": tr["fallback_level"].value_counts().to_dict(),
            "cell_table": brmeta["cell_table"],
        },
        "lambda_logloss": lam_ll, "lambda_brier": lam_br,
        "platt": platt_par,
        "isotonic_n": int(len(np.unique(np.round(tr["p"].to_numpy(), 2)))),
        "metrics": metrics, "tests": tests, "roi": roi,
        "gate_n_days_ge_14": bool(te["date"].nunique() >= 14),
        "gate_n_days_ge_15": bool(te["date"].nunique() >= 15),
    }
    te_pred = pd.DataFrame({
        "block_id": bid, "sport": te["sport"].astype(str).to_numpy(),
        "date": date_vals, "gid": te["gid"].astype(str).to_numpy(),
        "season": te["season"].astype(str).to_numpy(),
        "y": y, "ask": te["ask"].to_numpy(float),
        "raw": preds["raw"], "platt": preds["platt"], "isotonic": preds["isotonic"],
        "p_shift": preds["p_shift"], "p_shift_lam1": preds["p_shift_lam1"],
        "p_shift_brier": preds["p_shift_brier"], "cap95": preds["cap95"], "cap94": preds["cap94"],
    })
    return res, te_pred


def evaluate_pooled(pred_df, label, base_candidates=("p_shift", "platt", "isotonic", "cap95")):
    y = pred_df["y"].to_numpy(float)
    date_vals = (pred_df["block_id"].astype(str) + "|" + pred_df["date"].astype(str)).to_numpy()
    gid_vals = (pred_df["block_id"].astype(str) + "|" + pred_df["gid"].astype(str)).to_numpy()
    codes_d, Gd, idx_d = make_boot_idx(date_vals, seed=SEED + 10)
    codes_g, Gg, idx_g = make_boot_idx(gid_vals, seed=SEED + 11)
    metrics = {}
    for c in ["raw"] + list(base_candidates):
        p = pred_df[c].to_numpy(float)
        metrics[c] = {"n": int(len(y)), "mean_p": float(p.mean()), "mean_hit": float(y.mean()),
                      "ece90": ece90(y, p), "ece_fixed": ece_fixed(y, p),
                      "brier": float(np.mean(brier_vec(y, p))),
                      "logloss": float(np.mean(ll_vec(y, p)))}
    tests = []
    for cand in base_candidates:
        for metric in ["ece90", "brier", "logloss"]:
            if metric == "ece90":
                r_d = boot_ece90_diff(y, pred_df["raw"].to_numpy(), pred_df[cand].to_numpy(), codes_d, idx_d)
                r_g = boot_ece90_diff(y, pred_df["raw"].to_numpy(), pred_df[cand].to_numpy(), codes_g, idx_g)
            else:
                fn = brier_vec if metric == "brier" else ll_vec
                diff = fn(y, pred_df["raw"].to_numpy()) - fn(y, pred_df[cand].to_numpy())
                r_d = boot_mean_diff(diff, codes_d, idx_d)
                r_g = boot_mean_diff(diff, codes_g, idx_g)
            tests.append({"pooled": label, "metric": metric, "candidate": cand,
                          "baseline": "raw", "date_cluster": r_d, "game_cluster": r_g})
    return {"label": label, "n": int(len(y)), "dates": int(pred_df["date"].nunique()),
            "games": int(pred_df["gid"].nunique()),
            "blocks": sorted(pred_df["block_id"].unique().tolist()),
            "metrics": metrics, "tests": tests}


# ---------------------------------------------------------------------------
# 5) feature discovery (WF OOS logistic incremental test)
# ---------------------------------------------------------------------------
def fit_logit_feature(q, f, y):
    z = logit(clip_p(q))
    f = np.asarray(f, float)
    y = np.asarray(y, float)

    def nll(th):
        a, b, c = th
        p = sigmoid(a + b * z + c * f)
        return float(np.mean(ll_vec(y, p)))

    res = minimize(nll, x0=np.array([0.0, 1.0, 0.0]), method="Nelder-Mead",
                   options={"xatol": 1e-8, "fatol": 1e-11, "maxiter": 4000})
    return res.x


def feature_test(bid, train_df, test_df, feat, panel_name):
    tr = train_df.copy()
    te = test_df.copy()
    tr[feat] = pd.to_numeric(tr[feat], errors="coerce")
    te[feat] = pd.to_numeric(te[feat], errors="coerce")
    tr = tr[tr[feat].notna()].copy()
    te = te[te[feat].notna()].copy()
    if len(tr) < 100 or len(te) < 50:
        return {"block": bid, "panel": panel_name, "feature": feat, "error": "insufficient",
                "n_train": int(len(tr)), "n_test": int(len(te))}
    mu, sd = float(tr[feat].mean()), float(tr[feat].std())
    if not np.isfinite(sd) or sd <= 1e-12:
        sd = 1.0
    ftr = ((tr[feat].to_numpy(float) - mu) / sd)
    fte = ((te[feat].to_numpy(float) - mu) / sd)
    th = fit_logit_feature(tr["p"].to_numpy(float), ftr, tr["hit"].to_numpy(float))
    th0 = fit_logit_feature(tr["p"].to_numpy(float), np.zeros_like(ftr), tr["hit"].to_numpy(float))
    zte = logit(clip_p(te["p"].to_numpy(float)))
    p_te = clip_p(sigmoid(th[0] + th[1] * zte + th[2] * fte))
    p_base = clip_p(sigmoid(th0[0] + th0[1] * zte))
    p_raw = clip_p(te["p"].to_numpy(float))
    y = te["hit"].to_numpy(float)
    diff_b = brier_vec(y, p_base) - brier_vec(y, p_te)
    diff_l = ll_vec(y, p_base) - ll_vec(y, p_te)
    codes_d, Gd, idx_d = make_boot_idx(te["date"].astype(str).to_numpy(), seed=SEED + 30)
    rb = boot_mean_diff(diff_b, codes_d, idx_d)
    rl = boot_mean_diff(diff_l, codes_d, idx_d)
    return {
        "block": bid, "panel": panel_name, "feature": feat,
        "n_train": int(len(tr)), "n_test": int(len(te)),
        "test_dates": int(te["date"].nunique()),
        "coef": {"a": float(th[0]), "b": float(th[1]), "c_feature": float(th[2])},
        "raw_brier": float(np.mean(brier_vec(y, p_raw))),
        "base_calibrated_brier": float(np.mean(brier_vec(y, p_base))),
        "model_brier": float(np.mean(brier_vec(y, p_te))),
        "raw_logloss": float(np.mean(ll_vec(y, p_raw))),
        "base_calibrated_logloss": float(np.mean(ll_vec(y, p_base))),
        "model_logloss": float(np.mean(ll_vec(y, p_te))),
        "delta_vs_recalibrated_baseline_brier": rb, "delta_vs_recalibrated_baseline_logloss": rl,
        "delta_brier": rb, "delta_logloss": rl,
    }


def price_matched_placebo_population(te, ask, y, cost, n_rep=100, seed=SEED + 12):
    rng = np.random.default_rng(seed)
    sport = te["sport"].astype(str).to_numpy()
    n = len(ask)
    if n < 10:
        return None
    base_roi = float((y - cost).sum() / cost.sum())
    rois = []
    for _ in range(n_rep):
        pick = np.empty(n, dtype=int)
        for i in range(n):
            cand = np.where(sport == sport[i])[0]
            cand = cand[cand != i]
            if len(cand) == 0:
                cand = np.arange(n)
                cand = cand[cand != i]
            d = np.abs(ask[cand] - ask[i])
            k = np.argsort(d)[:max(1, min(5, len(cand)))]
            pick[i] = int(cand[rng.choice(k)])
        rois.append(float((y[pick] - cost[pick]).sum() / cost[pick].sum()))
    rois = np.array(rois)
    p_two = float(min(1.0, 2.0 * min((1 + np.sum(rois >= base_roi)) / (len(rois) + 1),
                                     (1 + np.sum(rois <= base_roi)) / (len(rois) + 1))))
    return {"roi": base_roi, "placebo_mean_roi": float(rois.mean()),
            "placebo_ci95": [float(np.percentile(rois, 2.5)), float(np.percentile(rois, 97.5))],
            "p_two_sided": p_two, "n_rep": int(len(rois))}


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    WORK.mkdir(parents=True, exist_ok=True)
    results = {"study_id": "FBQ-913", "seed": SEED, "B": B_BOOT, "ask_min": ASK_MIN,
               "fee_rate": FEE_RATE, "rfq_h": RFQ_H,
               "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}

    # ---- 1. strict parent filter audit ----
    parent_audit, cm_realvig, fa90_fwd = audit_parent_strict()
    results["parent_filter_audit"] = parent_audit

    # ---- 2. Panel K (Dec-2026 real Kalshi) ----
    pk, k_audit = build_panel_k()
    results["panel_k_audit"] = k_audit
    results["f3_coverage"] = {
        "source": "research/model_continuous/quote_time_log + research/forward_tracker/results.jsonl",
        "full_15_date_23k_leg_gate": k_audit["f3_full_coverage_gate"],
        "settled_legs_joined": k_audit["settled_legs_joined"],
        "settled_et_dates": k_audit["settled_et_dates"],
        "not_single_date_real_kalshi_combos": True,
    }

    # ---- 3. Panel S (real-vig book consensus alt lines) ----
    ps, s_audit = build_panel_s()
    results["panel_s_audit"] = s_audit
    ps.to_parquet(WORK / "panel_s_90.parquet", index=False)
    pk.to_parquet(WORK / "panel_k_90.parquet", index=False)

    # ---- 4. blocks ----
    blocks_out = []
    pred_frames = {}

    cm = cm_realvig.copy()
    cm["p"] = clip_p(cm["ask"])
    cm["date"] = cm["date"].astype(str)
    cm["gid"] = cm["gid"].astype(str)
    for bid, tr_s, te_s in [
        ("STRICT_NBA_2024-25_consensus_main", ["2023-24"], "2024-25"),
        ("STRICT_NBA_2025-26_consensus_main", ["2023-24", "2024-25"], "2025-26"),
    ]:
        tr = cm[cm["season"].isin(tr_s)]
        te = cm[cm["season"] == te_s]
        r = evaluate_block(bid, tr, te, ["market", "side"], real_ask=False, fee_apply=False,
                           kind="real_vig_consensus_main",
                           meta={"strict_filter": True, "parent_block": True, "season": te_s})
        if isinstance(r, tuple):
            blocks_out.append(r[0]); pred_frames[bid] = r[1]
        else:
            blocks_out.append(r)
    blocks_out.append({
        "id": "STRICT_NCAAB_2026-27_fwd_kalshi_ask", "error": "no_train_under_strict_filter",
        "n_train": 0, "n_test": int((fa90_fwd["sport"] == "NCAAB").sum()),
        "meta": {"strict_filter": True, "parent_block": True,
                 "note": "parent trained on book_game_contract 90%+ rows, dropped by real-vig consensus_main/kalshi_ask filter"},
    })
    blocks_out.append({
        "id": "STRICT_NCAAB_2025-26_book_proxy", "error": "dropped_book_game_contract",
        "n_train": 0, "n_test": 0,
        "meta": {"strict_filter": True, "parent_block": True},
    })

    # pre-registered real-vig blocks
    tr = ps[ps["season"] == "2024-25"]
    te = ps[ps["season"] == "2025-26"]
    r = evaluate_block("SHARP_BOOK_2025-26", tr, te, ["sport", "market", "side"],
                       real_ask=False, fee_apply=False, kind="real_vig_book_consensus_no_fee",
                       meta={"panel": "sharp_book", "train": ["2024-25"],
                             "season": "2025-26", "test": "2025-26",
                             "price_note": "book consensus ask includes vig; no Kalshi fee"})
    blocks_out.append(r[0]); pred_frames[r[0]["id"]] = r[1]

    tr = ps[ps["season"].isin(["2024-25", "2025-26"])]
    te = ps[ps["season"] == "2026-27"]
    r = evaluate_block("SHARP_BOOK_2026-27", tr, te, ["sport", "market", "side"],
                       real_ask=False, fee_apply=False, kind="real_vig_book_consensus_no_fee",
                       meta={"panel": "sharp_book", "train": ["2024-25", "2025-26"],
                             "season": "2026-27", "test": "2026-27",
                             "price_note": "book consensus ask includes vig; no Kalshi fee"})
    blocks_out.append(r[0]); pred_frames[r[0]["id"]] = r[1]

    tr = pk[pk["date"] <= FIXED_TRAIN_END]
    te = pk[(pk["date"] >= FIXED_TEST_START) & (pk["date"] <= FIXED_TEST_END)]
    r = evaluate_block("KALSHI_DEC2026_FIXED", tr, te, ["sport", "market", "side"],
                       real_ask=True, fee_apply=True, kind="real_kalshi_ask",
                       meta={"panel": "kalshi_dec2026", "season": "2026-27",
                             "train": ["2026-12-03", "2026-12-10"],
                             "test": ["2026-12-11", "2026-12-27"],
                             "split_note": "parent fixed split; 14 settled ET test dates (<15)"})
    blocks_out.append(r[0]); pred_frames[r[0]["id"]] = r[1]

    all_te_preds = []
    fold_res = []
    for fd in DESIGN_B_FOLDS:
        tr = pk[pk["date"] <= fd["train_end"]]
        te = pk[(pk["date"] >= fd["test_start"]) & (pk["date"] <= fd["test_end"])]
        rid = f"KALSHI_DEC2026_DESIGNB_F{fd['fold']}"
        rr = evaluate_block(rid, tr, te, ["sport", "market", "side"],
                            real_ask=True, fee_apply=True, kind="real_kalshi_ask",
                            meta={"panel": "kalshi_dec2026", "fold": fd["fold"],
                                  "season": "2026-27", "train_end": fd["train_end"],
                                  "test": [fd["test_start"], fd["test_end"]]})
        if isinstance(rr, tuple):
            fold_res.append(rr[0]); all_te_preds.append(rr[1])
    if all_te_preds:
        pdf_b = pd.concat(all_te_preds, ignore_index=True)
        pdf_b["block_id"] = "KALSHI_DEC2026_DESIGNB"
        pooled_b = evaluate_pooled(pdf_b, "KALSHI_DEC2026_DESIGNB")
        blocks_out.append({
            "id": "KALSHI_DEC2026_DESIGNB",
            "meta": {"panel": "kalshi_dec2026", "season": "2026-27",
                     "design": "FBQ-911 canonical B (rolling-origin expanding 3-fold)",
                     "folds": DESIGN_B_FOLDS},
            "n_train": sum(f["n_train"] for f in fold_res),
            "n_test": int(pooled_b["n"]), "test_dates": pooled_b["dates"],
            "test_games": pooled_b["games"], "dmin": str(pdf_b["date"].min()),
            "dmax": str(pdf_b["date"].max()),
            "folds": fold_res, "pooled_oos": pooled_b,
            "gate_n_days_ge_15": bool(pooled_b["dates"] >= 15),
            "gate_n_days_ge_14": bool(pooled_b["dates"] >= 14),
        })
        pred_frames["KALSHI_DEC2026_DESIGNB"] = pdf_b

    results["blocks"] = blocks_out

    secondary = []
    for sp in ["NBA", "NCAAB", "NHL"]:
        tr = pk[(pk["sport"] == sp) & (pk["date"] <= FIXED_TRAIN_END)]
        te = pk[(pk["sport"] == sp) & (pk["date"] >= FIXED_TEST_START) & (pk["date"] <= FIXED_TEST_END)]
        rr = evaluate_block(f"KALSHI_DEC2026_{sp}", tr, te, ["market", "side"],
                            real_ask=True, fee_apply=True, kind="real_kalshi_ask",
                            meta={"panel": "kalshi_dec2026", "sport": sp, "season": "2026-27",
                                  "secondary": True})
        if isinstance(rr, tuple):
            secondary.append(rr[0]); pred_frames[rr[0]["id"]] = rr[1]
        else:
            secondary.append(rr)
    results["secondary_blocks"] = secondary

    # ---- 5. model vs Kalshi mid / B1 status ----
    mid_metrics = None
    if "KALSHI_DEC2026_FIXED" in pred_frames:
        pfd = pred_frames["KALSHI_DEC2026_FIXED"]
        te_k = pk[(pk["date"] >= FIXED_TEST_START) & (pk["date"] <= FIXED_TEST_END)]
        te_k = te_k.sort_values(["date", "gid", "ticker", "side"]).reset_index(drop=True)
        mid = ((te_k["bid"].to_numpy(float) + te_k["ask"].to_numpy(float)) / 2.0)
        y = pfd["y"].to_numpy(float)
        mid_metrics = {
            "n": int(len(y)),
            "kalshi_mid": {"brier": float(np.mean(brier_vec(y, mid))),
                           "logloss": float(np.mean(ll_vec(y, mid))),
                           "mean_mid": float(mid.mean())},
            "raw": {"brier": float(np.mean(brier_vec(y, pfd["raw"].to_numpy()))),
                    "logloss": float(np.mean(ll_vec(y, pfd["raw"].to_numpy())))},
            "p_shift": {"brier": float(np.mean(brier_vec(y, pfd["p_shift"].to_numpy()))),
                        "logloss": float(np.mean(ll_vec(y, pfd["p_shift"].to_numpy())))},
            "b1_market_close_status": (
                "UNAVAILABLE_FOR_90PCT_POPULATION: no full real-vig consensus main-line close "
                "exists for the Kalshi 90%+ population (NBA/NHL prop alt rungs + NCAAB spread/total); "
                "book_game_snapshots_dec covers only main h2h/spreads/totals; sharp_event_odds "
                "close covers main player lines and alt team lines, not the matched Kalshi 90%+ legs. "
                "Dual-baseline EDGE gate cannot be satisfied."),
        }

    # ---- 6. feature discovery ----
    feat_tests = []
    tr_s = ps[ps["season"] == "2024-25"]
    te_s = ps[ps["season"] == "2025-26"]
    for f in ["rest_diff", "team_b2b", "form_diff", "margin_diff", "line_dist"]:
        feat_tests.append(feature_test("SHARP_BOOK_2025-26", tr_s, te_s, f, "sharp_book"))
    tr_s2 = ps[ps["season"].isin(["2024-25", "2025-26"])]
    te_s2 = ps[ps["season"] == "2026-27"]
    for f in ["rest_diff", "team_b2b", "form_diff", "margin_diff", "line_dist"]:
        feat_tests.append(feature_test("SHARP_BOOK_2026-27", tr_s2, te_s2, f, "sharp_book"))
    tr_k = pk[pk["date"] <= FIXED_TRAIN_END]
    te_k_f = pk[(pk["date"] >= FIXED_TEST_START) & (pk["date"] <= FIXED_TEST_END)]
    for f in ["ask_drift", "spread", "log_volume", "log_oi", "log_minutes", "log_nsnaps"]:
        feat_tests.append(feature_test("KALSHI_DEC2026_FIXED", tr_k, te_k_f, f, "kalshi_dec2026"))
    okf = [t for t in feat_tests if "delta_brier" in t]
    if okf:
        q, holm = bh_holm([t["delta_brier"]["p_two_sided"] for t in okf])
        for t, qv, hv in zip(okf, q, holm):
            t["feature_bh_q_brier"] = float(qv)
            t["feature_holm_p_brier"] = float(hv)
        q, holm = bh_holm([t["delta_logloss"]["p_two_sided"] for t in okf])
        for t, qv, hv in zip(okf, q, holm):
            t["feature_bh_q_logloss"] = float(qv)
            t["feature_holm_p_logloss"] = float(hv)
    results["feature_tests"] = feat_tests

    # ---- 7. pooled diagnostics ----
    pooled = []
    for key in ["SHARP_BOOK_2025-26", "SHARP_BOOK_2026-27", "KALSHI_DEC2026_FIXED", "KALSHI_DEC2026_DESIGNB"]:
        if key in pred_frames:
            pooled.append(evaluate_pooled(pred_frames[key], key))
    results["pooled"] = pooled
    results["mid_baseline"] = mid_metrics

    # ---- 8. multiplicity ----
    MAIN_IDS = {"SHARP_BOOK_2025-26", "SHARP_BOOK_2026-27",
                "KALSHI_DEC2026_FIXED", "KALSHI_DEC2026_DESIGNB"}
    all_blocks_for_mult = list(results["blocks"]) + secondary
    primary_tests, secondary_tests = [], []
    for res in all_blocks_for_mult:
        tests = res.get("tests", [])
        if not tests and res.get("pooled_oos"):
            tests = res["pooled_oos"]["tests"]
        for t in tests:
            if t["metric"] not in ("ece90", "brier"):
                continue
            bid = res["id"]
            if (bid in MAIN_IDS and t["candidate"] == "p_shift" and t["baseline"] == "raw"):
                primary_tests.append(t)
            else:
                secondary_tests.append(t)

    def apply_bh_holm(tests, fam_name):
        if not tests:
            return []
        q, holm = bh_holm([t["date_cluster"]["p_two_sided"] for t in tests])
        for t, qv, hv in zip(tests, q, holm):
            t[f"{fam_name}_bh_q"] = float(qv)
            t[f"{fam_name}_holm_p"] = float(hv)
        return [{"block": t.get("block", t.get("pooled")), "metric": t["metric"],
                 "candidate": t["candidate"], "baseline": t["baseline"],
                 "point": t["date_cluster"]["point"], "ci95": t["date_cluster"]["ci95"],
                 "p2": t["date_cluster"]["p_two_sided"], "bh_q": float(qv), "holm_p": float(hv)}
                for t, qv, hv in zip(tests, q, holm)]

    results["multiplicity"] = {
        "primary_p_shift_vs_raw": apply_bh_holm(primary_tests, "primary"),
        "secondary_all_contrasts": apply_bh_holm(secondary_tests, "secondary"),
    }
    pooled_tests = [t for p in results["pooled"] for t in p["tests"]
                    if t["metric"] in ("ece90", "brier")]
    results["multiplicity"]["pooled"] = apply_bh_holm(pooled_tests, "pooled")

    # ---- 9. pass gate ----
    gate_detail = []
    passing_seasons = set()
    for res in results["blocks"]:
        if "error" in res:
            gate_detail.append({"block": res["id"], "valid": False, "reason": res["error"],
                                "n_test": res.get("n_test", 0)})
            continue
        tests = res.get("tests", [])
        if not tests and res.get("pooled_oos"):
            tests = res["pooled_oos"]["tests"]
        pt = [t for t in tests if t["metric"] == "ece90" and t["candidate"] == "p_shift" and t["baseline"] == "raw"]
        bt = [t for t in tests if t["metric"] == "brier" and t["candidate"] == "p_shift" and t["baseline"] == "raw"]
        if not pt or not bt:
            gate_detail.append({"block": res["id"], "valid": False, "reason": "no_primary_tests"})
            continue
        pt, bt = pt[0], bt[0]
        ece_ok = (pt["date_cluster"]["point"] > 0 and pt["date_cluster"]["ci95"][0] > 0 and
                  pt["date_cluster"]["p_two_sided"] <= 0.05 and pt.get("primary_bh_q", 1.0) <= 0.05)
        brier_ok = (bt["date_cluster"]["point"] > 0 and bt["date_cluster"]["ci95"][0] > 0 and
                    bt["date_cluster"]["p_two_sided"] <= 0.05 and bt.get("primary_bh_q", 1.0) <= 0.05)
        n_dates = res.get("test_dates") or (res.get("pooled_oos", {}) or {}).get("dates", 0)
        n_test = res.get("n_test", 0)
        powered = bool(n_test >= 50 and n_dates >= 14)
        block_ok = bool(ece_ok and brier_ok and powered)
        season = str(res.get("meta", {}).get("season", ""))
        if block_ok and season:
            passing_seasons.add(season)
        gate_detail.append({
            "block": res["id"], "valid": True,
            "n_test": n_test, "test_dates": int(n_dates),
            "ece_point": pt["date_cluster"]["point"], "ece_ci": pt["date_cluster"]["ci95"],
            "ece_p2": pt["date_cluster"]["p_two_sided"], "ece_q": pt.get("primary_bh_q"),
            "ece_ok": bool(ece_ok),
            "brier_point": bt["date_cluster"]["point"], "brier_ci": bt["date_cluster"]["ci95"],
            "brier_p2": bt["date_cluster"]["p_two_sided"], "brier_q": bt.get("primary_bh_q"),
            "brier_ok": bool(brier_ok),
            "n_days_ok_ge14": bool(n_dates >= 14), "powered": powered,
            "block_ok": block_ok, "season": season,
        })
    results["pass_gate"] = {
        "rule": ("p_shift vs raw: ΔECE90 and ΔBrier positive with date-cluster 95% CI lower>0, "
                 "p2<=0.05, primary BH q<=0.05, n_test>=50 and n_days>=14"),
        "blocks_pass": int(sum(1 for g in gate_detail if g.get("block_ok"))),
        "passing_seasons": sorted(passing_seasons),
        "distinct_seasons_pass": int(len(passing_seasons)),
        "required_distinct_seasons": 2,
        "detail": gate_detail,
        "pass_calibration_gate": bool(len(passing_seasons) >= 2),
    }

    # ---- 10. ROI / EDGE gate ----
    roi_cells = []
    for res in all_blocks_for_mult:
        r = res.get("roi")
        if not r:
            continue
        ask_te_n = r["n"]
        for name in ["raw", "p_shift", "cap95"]:
            v = r.get("by_model", {}).get(name)
            if not v:
                continue
            if "take_post_fee_date" in v:
                roi_cells.append({
                    "block": res["id"], "sport": res.get("meta", {}).get("sport", "ALL"),
                    "model": name, "rule": "take", "kind": r["kind"], "real_ask": r["real_ask"],
                    "fee_applied": r["fee_applied"], "n": v["take_post_fee_date"]["n"],
                    "n_dates": v.get("take_n_dates", 0),
                    "roi": v["take_post_fee_date"]["roi"],
                    "ci95_date": v["take_post_fee_date"]["ci95"],
                    "ci95_game": v["take_post_fee_game"]["ci95"],
                    "p_one_date": v["take_post_fee_date"].get("p_one_sided"),
                    "placebo": v.get("placebo"),
                })
            if name in ("raw", "p_shift", "cap95"):
                allr = r["all_rows"]
                roi_cells.append({
                    "block": res["id"], "sport": res.get("meta", {}).get("sport", "ALL"),
                    "model": name, "rule": "all", "kind": r["kind"], "real_ask": r["real_ask"],
                    "fee_applied": r["fee_applied"], "n": allr["post_fee_roi_date"]["n"],
                    "n_dates": res.get("test_dates", 0),
                    "roi": allr["post_fee_roi_date"]["roi"],
                    "ci95_date": allr["post_fee_roi_date"]["ci95"],
                    "ci95_game": allr["post_fee_roi_game"]["ci95"],
                    "p_one_date": allr["post_fee_roi_date"].get("p_one_sided"),
                    "placebo": None,
                })
    if roi_cells:
        q, holm = bh_holm([c["p_one_date"] if c["p_one_date"] is not None else 1.0 for c in roi_cells])
        for c, qv, hv in zip(roi_cells, q, holm):
            c["roi_bh_q"] = float(qv)
            c["roi_holm_p"] = float(hv)
    results["roi_cells"] = roi_cells

    edge_cells = []
    for c in roi_cells:
        if not c["real_ask"] or c["model"] != "p_shift":
            continue
        ok = bool(c["roi"] is not None and c["roi"] > 0 and
                  c["ci95_date"][0] is not None and c["ci95_date"][0] > 0 and
                  c["ci95_game"][0] is not None and c["ci95_game"][0] > 0 and
                  c["n"] >= 50 and c["n_dates"] >= 15 and
                  c.get("roi_bh_q", 1.0) <= 0.05 and c.get("roi_holm_p", 1.0) <= 0.05)
        if ok:
            edge_cells.append(c)
    beats_mid = False
    if mid_metrics:
        beats_mid = bool(mid_metrics["p_shift"]["brier"] < mid_metrics["kalshi_mid"]["brier"])
    results["edge_gate"] = {
        "real_ask_roi_cells_pass": len(edge_cells),
        "p_shift_beats_kalshi_mid_brier": beats_mid,
        "b1_market_close_status": (mid_metrics or {}).get("b1_market_close_status"),
        "edge": bool(len(edge_cells) > 0 and beats_mid),
        "note": ("EDGE requires real-ask fee-adjusted ROI>0 with game- and ET-date-clustered "
                 "95% CI lower>0, n>=50 over >=15 ET dates, BH q<=0.05 and Holm, and beating "
                 "both B1_market_close and Kalshi mid on Brier/log-loss."),
    }

    # ---- 11. verdict ----
    calib_pass = results["pass_gate"]["pass_calibration_gate"]
    any_block_pass = results["pass_gate"]["blocks_pass"] > 0
    strict_historical_rows = parent_audit["consensus_main_ask90_rows"]
    if results["edge_gate"]["edge"]:
        verdict = "EDGE"
    elif calib_pass:
        verdict = "DEPLOYABLE FIX"
    elif any_block_pass:
        verdict = "INCONCLUSIVE"
    else:
        powered_blocks = [g for g in gate_detail if g.get("powered")]
        verdict = "NO EDGE" if powered_blocks else "INCONCLUSIVE"
    results["verdict"] = {
        "verdict": verdict,
        "confidence": ("HIGH for the real-vig testable panels; the strict parent "
                       "consensus_main filter cannot support a historical replication "
                       f"({strict_historical_rows} rows at ask>=0.90)"),
        "strongest_counterargument": (
            "The parent's improvement was produced by zero-vig translated_main_fair (fair==ask) "
            "rows; on real-vig 90%+ legs the prior shift has no reliable advantage and no "
            "fee-adjusted real-ask ROI."),
    }

    # ---- 12. write compact outputs ----
    OUT_JSON.write_text(json.dumps(safe_json(results), indent=1, default=float))
    log(f"wrote {OUT_JSON} ({OUT_JSON.stat().st_size} bytes)")
    if OUT_PREDS.exists():
        OUT_PREDS.unlink()

    print("\n=== FBQ-913 SUMMARY ===")
    print("verdict:", verdict)
    print("strict historical consensus_main ask>=0.90 rows:", strict_historical_rows,
          "dropped ask90 non-real-vig:", parent_audit["hist_ask90_dropped_non_realvig"])
    print("panel K:", k_audit["ask90_final_rows"], "legs",
          {r["sport"]: r["n"] for r in k_audit["ask90_by_sport"]})
    print("panel S:", s_audit["final_rows"], "legs", s_audit["final_seasons"])
    print("pass gate:", results["pass_gate"]["blocks_pass"], "blocks;",
          "distinct seasons pass:", results["pass_gate"]["distinct_seasons_pass"])
    for g in gate_detail:
        if not g.get("valid"):
            print("  ", g["block"], "INVALID", g.get("reason"))
            continue
        print(f"  {g['block']}: n={g['n_test']} dates={g['test_dates']} "
              f"dECE={g['ece_point']:+.5f} CI={[round(x,5) for x in g['ece_ci']]} q={g['ece_q']} "
              f"dBrier={g['brier_point']:+.6f} CI={[round(x,6) for x in g['brier_ci']]} "
              f"q={g['brier_q']} pass={g['block_ok']}")
    print("edge gate:", results["edge_gate"]["edge"], "roi pass cells:",
          results["edge_gate"]["real_ask_roi_cells_pass"])
    if okf:
        print("feature tests:", len(okf), "min bh_q brier:",
              min([t.get("feature_bh_q_brier", 1.0) for t in okf]))


if __name__ == "__main__":
    main()
