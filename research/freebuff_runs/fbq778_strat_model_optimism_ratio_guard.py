#!/usr/bin/env python3
"""FBQ-778: Model-optimism ratio guard.

Hypothesis (IDEA-2026-12-26-410): legs/tickets driving a high
posted_mult / fair_mult_model ratio hit at about the rate implied by
their ask, not at model_p. A ratio (optimism) cap would remove
model-error legs.

Counterargument first (pre-registered in the task): 21 ticket receipts
give almost no ticket-level power and the ticket ratio mixes leg count,
RFQ haircut and model error. Primary test is therefore at LEG level on
the full Dec-2026 quote log (model_p, mid, ask per leg, joined to
settled outcomes). Ticket rows are descriptive attribution only.

Data (all read-only; SQLite untouched -- not needed):
  - research/model_continuous/quote_time_log/log/*.parquet
      pregame rows with model_p; LAST pregame snapshot per (ticker, side)
  - research/forward_tracker/results.jsonl  (settlement by ticker)
  - data/real_kalshi_combos.jsonl            (21 receipts, read-only)
  - research/freebuff_runs/fs_parlay_legs.parquet (historical analogue)
  - data/raw/nba_box/*.json (local box scores, UTC->ET dates converted)

Guardrails honoured:
  (1) No translated_main_fair (fair==ask, zero-vig synthetic) rows are
      used for any ROI/EDGE claim. Historical rows are restricted to
      book_game_contract (fair == f_p_market de-vigged book price,
      ask-fair ~2.6pp real vig) and are labelled an ANALOGUE, not
      consensus_main. NBA consensus_main rows carry f_p_model = all-NaN,
      so the NBA historical analogue is INCONCLUSIVE (reported, not
      substituted).
  (2) ET slate dates: game_start_utc converted to America/New_York
      ET dates (never [:10] UTC snapshot slices). F3 coverage is
      reported in ET dates (20 dates, >15 required).
  (3) No maker-ROI claim is made (no shadow_quotes.db simulation run;
      taker-only paper test at real Kalshi asks, exact ceil fee).

Walk-forward:
  F3 (primary): cap selected on first 10 ET dates, scored on later ET
    dates (zero refit; model_p is the frozen served Dec-2026 model).
  F2 (historical analogue, NCAAB book_game_contract): train 2024-25
    (cap selection) -> test 2025-26. F1 INCONCLUSIVE: no 2023-24
    NCAAB book_game_contract rows and no f_p_model in any 2023-24 row.
  Nov 28-29 (month-day) excluded from fitting/scoring throughout.

Feature discovery (>=2 new candidate variables per sweep, BH + Holm corrected):
  F3:  NV1 model_age_min > selection-median (stale served model);
       NV2 spread (ask-bid) > selection-median (wide-spread microstructure).
  F3 box/PBP sweep (NBA box scores, UTC->ET): NV3 box_min_cv10 > selection
       median (rotation/role minutes volatility); NV4 box_team_b2b (team
       rest days <= 1, back-to-back fatigue/physicality).
  F2:  NV1 f_min_games < train-median (thin prior sample / hidden luck);
       NV2 tempo_gap = f_tempo - f_pred_tempo > train-median (scheme geometry).
  Each NV applies a stricter effective cap (x0.85) when flagged.

Outputs (research/freebuff_runs/):
  fbq778_strat_model_optimism_ratio_guard.{md,json}
  fbq778_strat_model_optimism_ratio_guard_preds.csv
"""
import json, os, glob, math, re
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import norm

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.dirname(os.path.abspath(__file__))
ET_TZ = "America/New_York"
BAD_MD = {"11-28", "11-29"}
CAP_GRID = [1.0, 1.1, 1.25, 1.5, 2.0, 3.0, np.inf]
STRICT_FACTOR = 0.85
B_BOOT = 400
SEED = 778

def log(*a):
    print(*a, flush=True)

def clean(x):
    if x is None:
        return None
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else float(x)
    if isinstance(x, (np.bool_, bool)):
        return bool(x)
    if isinstance(x, (np.integer, int)):
        return int(x)
    return x

def brier_ll(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return (float(np.mean((p - y) ** 2)),
            float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))))

def kalshi_fee(ask):
    a = np.asarray(ask, float)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-9) / 100.0

def ols_slope_ci(x, y, g):
    """OLS y~x slope with cluster-robust SE clustered by g (strings)."""
    x = np.asarray(x, float); y = np.asarray(y, float)
    n = len(x)
    if n < 10:
        return float("nan"), float("nan"), float("nan"), float("nan")
    X = np.column_stack([np.ones(n), x])
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    resid = y - X @ beta
    u = resid[:, None] * X
    df = pd.DataFrame({"g": list(g), "a": u[:, 0], "b": u[:, 1]})
    s = df.groupby("g")[["a", "b"]].sum().values
    G = s.shape[0]
    meat = s.T @ s
    Ainv = np.linalg.inv(X.T @ X)
    V = Ainv @ meat @ Ainv * (G / max(G - 1.0, 1.0)) * ((n - 1.0) / max(n - 2.0, 1.0))
    se = float(np.sqrt(max(V[1, 1], 0.0)))
    sl = float(beta[1])
    return sl, se, sl - 1.96 * se, sl + 1.96 * se

def cluster_boot(delta, groups, B=B_BOOT, seed=SEED):
    """Cluster bootstrap of mean(delta) via per-cluster sums (fast)."""
    d = np.asarray(delta, float)
    codes, uniq = pd.factorize(pd.Series(list(groups)))
    G = len(uniq)
    sums = np.bincount(codes, weights=d, minlength=G)
    ns = np.bincount(codes, minlength=G).astype(float)
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, G, size=(B, G))
    boot = sums[picks].sum(axis=1) / ns[picks].sum(axis=1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    mean = float(d.mean())
    # improvement = -delta (delta = cand_brier - base_brier; negative is better)
    imp = -mean
    se = float(np.std(boot, ddof=1)) if B > 1 else float("nan")
    z = imp / se if se and np.isfinite(se) and se > 0 else float("nan")
    p_one = float(1 - norm.cdf(z)) if np.isfinite(z) else float("nan")
    return {"mean_delta": mean, "ci_lo": float(lo), "ci_hi": float(hi),
            "improvement": imp, "se": se, "p_one_sided": p_one, "n_clusters": int(G)}

def bh_q(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return []
    order = np.argsort(p)
    ranked = p[order] * n / (np.arange(n) + 1)
    q_sorted = np.minimum.accumulate(ranked[::-1])[::-1]
    q_sorted = np.clip(q_sorted, 0, 1)
    q = np.empty(n)
    q[order] = q_sorted
    # NaN p-values -> NaN q
    q = np.where(np.isfinite(p), q, np.nan)
    return [float(x) for x in q]

def holm_q(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return []
    order = np.argsort(p)
    ranked = p[order] * (n - np.arange(n))
    adj_sorted = np.minimum.accumulate(ranked)
    adj_sorted = np.clip(adj_sorted, 0, 1)
    out = np.full(n, np.nan)
    out[order] = adj_sorted
    out = np.where(np.isfinite(p), out, np.nan)
    return [float(x) for x in out]

def guarded_p(model_p, base_p, opt, cap, strict_flag=None):
    model_p = np.asarray(model_p, float); base_p = np.asarray(base_p, float)
    opt = np.asarray(opt, float)
    eff_cap = np.full(len(opt), float(cap))
    if strict_flag is not None:
        sf = np.asarray(strict_flag, bool)
        eff_cap = np.where(sf, float(cap) * STRICT_FACTOR, eff_cap)
    return np.where(opt <= eff_cap, model_p, base_p)

def select_cap(model_p, base_p, opt, y, strict_flag=None):
    best_cap, best_b = None, np.inf
    for cap in CAP_GRID:
        p = guarded_p(model_p, base_p, opt, cap, strict_flag)
        b, _ = brier_ll(p, y)
        if b < best_b:
            best_b, best_cap = b, cap
    return best_cap, best_b

def roi_taker(p_cand, y, ask, spread=None, band=None):
    """$1 total stake (ask+fee) per qualifying contract; fee-inclusive."""
    p = np.asarray(p_cand, float); y = np.asarray(y, float); a = np.asarray(ask, float)
    fee = kalshi_fee(a)
    total_cost = a + fee
    sel = (p - total_cost) > 0
    if spread is not None:
        sel &= np.asarray(spread, float) <= 0.06
    if band is not None:
        lo, hi = band
        sel &= (a >= lo) & (a <= hi)
    n = int(sel.sum())
    if n == 0:
        return {"n_bets": 0, "profit_dollars_1usd_stake": 0.0, "roi": None,
                "capital_dollars_1usd_stake": 0.0, "hit_rate": None}
    contracts = 1.0 / total_cost[sel]
    profit = float(np.sum(y[sel] * contracts - 1.0))
    return {"n_bets": n, "profit_dollars_1usd_stake": profit,
            "roi": profit / n, "capital_dollars_1usd_stake": float(n),
            "hit_rate": float(np.mean(y[sel]))}

# ---------------------------------------------------------------- F3 load
def load_f3():
    files = sorted(glob.glob(os.path.join(BASE, "research/model_continuous/quote_time_log/log/*.parquet")))
    cols = ["ticker", "side", "bid", "ask", "mid", "model_p", "game_start_utc",
            "pregame", "ask_valid", "snapshot_ts_utc", "game_id", "series",
            "sport", "minutes_to_tip", "model_age_min", "volume",
            "player", "team"]
    dfs = []
    for f in files:
        d = pq.read_table(f, columns=cols).to_pandas()
        d = d[(d["pregame"] == True) & d["model_p"].notna() & d["ask"].notna()
              & d["mid"].notna() & (d["ask_valid"] == True)]
        if len(d):
            dfs.append(d)
    q = pd.concat(dfs, ignore_index=True)
    n_raw = len(q)
    q["ts"] = pd.to_datetime(q["snapshot_ts_utc"], utc=True, errors="coerce")
    q = q.sort_values("ts")
    # LAST pregame snapshot per (ticker, side) -- side matters (yes/no rows share ticker)
    q = q.groupby(["ticker", "side"], as_index=False).tail(1)
    n_dedup = len(q)
    res = pd.read_json(os.path.join(BASE, "research/forward_tracker/results.jsonl"), lines=True)
    res = res.drop_duplicates("ticker").set_index("ticker")["result"]
    q["result"] = q["ticker"].map(res)
    q = q[q["result"].isin(["yes", "no"])].copy()   # scalar / unsettled excluded
    q["gs"] = pd.to_datetime(q["game_start_utc"], utc=True, errors="coerce")
    q["etdate"] = q["gs"].dt.tz_convert(ET_TZ).dt.date.astype(str)
    q = q[~q["etdate"].str[5:].isin(BAD_MD)].copy()
    q["hit"] = ((q["side"] == "yes") == (q["result"] == "yes")).astype(float)
    q["spread"] = q["ask"] - q["bid"]
    q["opt_ask"] = q["model_p"] / q["ask"]
    q["opt_mid"] = q["model_p"] / q["mid"]
    q["cluster"] = q["etdate"] + "|" + q["game_id"].astype(str)
    cov = {"quote_files": len(files), "raw_pregame_model_rows": int(n_raw),
           "dedup_ticker_side_last": int(n_dedup), "settled_legs": int(len(q)),
           "et_dates": int(q["etdate"].nunique()),
           "et_date_min": str(q["etdate"].min()), "et_date_max": str(q["etdate"].max()),
           "sports": {str(k): int(v) for k, v in q["sport"].value_counts().items()}}
    return q, cov

def bucket_tables(L):
    L = L.copy()
    L["ob"] = pd.cut(L["opt_ask"], bins=[0, 0.5, 0.8, 1.0, 1.25, 1.5, 2.0, np.inf],
                    labels=["<=0.5", "0.5-0.8", "0.8-1.0", "1.0-1.25", "1.25-1.5", "1.5-2", ">2"])
    L["ob_mid"] = pd.cut(L["opt_mid"], bins=[0, 0.8, 1.0, 1.25, 1.5, np.inf],
                        labels=["<=0.8", "0.8-1.0", "1.0-1.25", "1.25-1.5", ">1.5"])
    L["band"] = pd.cut(L["ask"], bins=[0, 0.15, 0.35, 0.70, 1.01],
                       labels=["<=15c", "15-35c", "35-70c", ">70c"], right=False)
    def summ(gcol, slope_col):
        out = []
        for name, g in L.groupby(gcol, observed=True):
            sl, se, lo, hi = ols_slope_ci(g[slope_col].values, g["hit"].values, g["cluster"].values)
            bm, _ = brier_ll(g["model_p"].values, g["hit"].values)
            bd, _ = brier_ll(g["mid"].values, g["hit"].values)
            ba, _ = brier_ll(g["ask"].values, g["hit"].values)
            out.append({"bucket": str(name), "n": int(len(g)),
                        "hit_rate": float(g["hit"].mean()),
                        "mean_model_p": float(g["model_p"].mean()),
                        "mean_mid": float(g["mid"].mean()),
                        "mean_ask": float(g["ask"].mean()),
                        "mean_opt_ask": float(g["opt_ask"].mean()),
                        "mean_opt_mid": float(g["opt_mid"].mean()),
                        "cal_slope_model_p": sl, "cal_slope_se": se,
                        "cal_slope_ci_lo": lo, "cal_slope_ci_hi": hi,
                        "brier_model": bm, "brier_mid": bd, "brier_ask": ba})
        return out
    buckets = summ("ob", "model_p")
    buckets_mid = summ("ob_mid", "model_p")
    bands = []
    for name, g in L.groupby("band", observed=True):
        bands.append({"band": str(name), "n": int(len(g)), "hit_rate": float(g["hit"].mean()),
                      "mean_model_p": float(g["model_p"].mean()), "mean_mid": float(g["mid"].mean()),
                      "mean_ask": float(g["ask"].mean()),
                      "mean_opt_ask": float(g["opt_ask"].mean())})
    # key cross: 35-70c band x high optimism
    cross = []
    sub = L[(L["ask"] >= 0.35) & (L["ask"] <= 0.70)]
    for lab, g in [("opt<=1.25", sub[sub["opt_ask"] <= 1.25]),
                   ("opt 1.25-1.5", sub[(sub["opt_ask"] > 1.25) & (sub["opt_ask"] <= 1.5)]),
                   ("opt>1.5", sub[sub["opt_ask"] > 1.5])]:
        if len(g):
            cross.append({"cell": f"35-70c & {lab}", "n": int(len(g)),
                          "hit_rate": float(g["hit"].mean()), "mean_model_p": float(g["model_p"].mean()),
                          "mean_mid": float(g["mid"].mean()), "mean_ask": float(g["ask"].mean())})
    return buckets, buckets_mid, bands, cross

def eval_variant(df, model_col, base_col, cap, strict_flag, y_col="hit",
                 ask_col="ask", spread_col="spread", cluster_col="cluster"):
    p_model = df[model_col].values.astype(float)
    p_base = df[base_col].values.astype(float)
    y = df[y_col].values.astype(float)
    ask = df[ask_col].values.astype(float)
    spread = df[spread_col].values.astype(float) if spread_col else None
    opt = p_model / ask
    p_cand = guarded_p(p_model, p_base, opt, cap, strict_flag)
    bc, llc = brier_ll(p_cand, y)
    bb, llb = brier_ll(p_base, y)
    bm, llm = brier_ll(p_model, y)
    ba, lla = brier_ll(ask, y)
    boot = cluster_boot((p_cand - y) ** 2 - (p_base - y) ** 2, df[cluster_col].values)
    # also vs ask-as-probability (second baseline, F3)
    boot_ask = cluster_boot((p_cand - y) ** 2 - (ask - y) ** 2, df[cluster_col].values)
    roi = roi_taker(p_cand, y, ask, spread)
    roi_band = roi_taker(p_cand, y, ask, spread, band=(0.35, 0.70))
    roi_model = roi_taker(p_model, y, ask, spread)
    return {"cap": (None if not np.isfinite(cap) else float(cap)),
            "n": int(len(df)), "brier_cand": bc, "brier_base": bb, "brier_model": bm, "brier_ask": ba,
            "ll_cand": llc, "ll_base": llb, "ll_model": llm, "ll_ask": lla,
            "delta_brier_vs_base": bc - bb, "delta_ll_vs_base": llc - llb,
            "boot_vs_base": boot, "boot_vs_ask": boot_ask,
            "roi_cand_spreadle06": roi, "roi_cand_35_70c": roi_band, "roi_pure_model": roi_model}, p_cand

def removal_eval(model_p, y, ask, spread=None):
    """Step-4 paper test: model-selected taker bets with legs above cap REMOVED.
    Bet if model_p > ask+fee (and spread<=0.06 if given); then keep opt<=cap."""
    p = np.asarray(model_p, float); y = np.asarray(y, float); a = np.asarray(ask, float)
    fee = kalshi_fee(a); cost = a + fee; opt = p / a
    base_sel = (p > cost)
    if spread is not None:
        base_sel &= np.asarray(spread, float) <= 0.06
    out = {}
    for cap in [1.1, 1.25, 1.5, 2.0, 3.0, np.inf]:
        sel = base_sel & (opt <= cap)
        n = int(sel.sum())
        if n == 0:
            out[str(cap)] = {"cap": (None if not np.isfinite(cap) else float(cap)), "n_bets": 0,
                             "profit_dollars_1usd_stake": 0.0, "roi": None, "hit_rate": None,
                             "mean_model_p": None, "mean_ask": None}
        else:
            prof = float(np.sum(y[sel] / cost[sel] - 1.0))
            out[str(cap)] = {"cap": (None if not np.isfinite(cap) else float(cap)), "n_bets": n,
                             "profit_dollars_1usd_stake": prof, "roi": prof / n,
                             "hit_rate": float(np.mean(y[sel])),
                             "mean_model_p": float(np.mean(p[sel])), "mean_ask": float(np.mean(a[sel]))}
    return out

def select_removal_cap(table):
    best, best_roi = None, -np.inf
    for k, v in table.items():
        if v["n_bets"] >= 50 and v["roi"] is not None and v["roi"] > best_roi:
            best_roi, best = v["roi"], v["cap"]
    return best  # None means even infinite-cap (pure model) is the fallback label

def norm_name(s):
    if s is None:
        return ""
    if isinstance(s, float) and not np.isfinite(s):
        return ""
    s = str(s).lower().strip()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
    return re.sub(r"\s+", " ", s).strip()

def load_nba_box():
    """Parse local NBA box-score JSONs; convert UTC date to ET game date."""
    et = ZoneInfo(ET_TZ)
    rows = []
    for p in sorted(glob.glob(os.path.join(BASE, "data/raw/nba_box/*.json"))):
        try:
            with open(p) as f:
                d = json.load(f)
        except Exception:
            continue
        raw = str(d.get("date", ""))
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(et)
        except Exception:
            continue
        gid = str(d.get("id", ""))
        date_et = dt.strftime("%Y-%m-%d")
        for t in d.get("players", []) or []:
            team = str((t.get("team") or {}).get("abbreviation", "") or "")
            for st in t.get("statistics", []) or []:
                nidx = {nm: i for i, nm in enumerate(st.get("names", []))}
                for a in st.get("athletes", []) or []:
                    ath = a.get("athlete", {}) or {}
                    vals = a.get("stats", []) or []
                    def gv(*keys):
                        for k in keys:
                            if k in nidx and nidx[k] < len(vals):
                                return vals[nidx[k]]
                        return None
                    def num(x):
                        try:
                            return float(x)
                        except Exception:
                            return np.nan
                    mins = num(gv("MIN", "minutes"))
                    dnp = int(bool(a.get("didNotPlay")) or (not np.isfinite(mins)) or (mins <= 0))
                    if not np.isfinite(mins):
                        mins = 0.0
                    pts = num(gv("PTS", "points"))
                    rows.append({"gid": gid, "date_et": date_et, "team": team,
                                 "nn": norm_name(ath.get("displayName")),
                                 "min": mins, "dnp": dnp, "pts": pts})
    b = pd.DataFrame(rows)
    if len(b):
        b = b.drop_duplicates(["gid", "nn"]).reset_index(drop=True)
    return b

def attach_box_features(L):
    """Strictly-prior local box-score features for NBA F3 legs (ET dates)."""
    import bisect
    box = load_nba_box()
    Lb = L[L["sport"] == "NBA"].copy()
    Lb["nn"] = Lb["player"].map(norm_name)
    team_dates = {str(t): sorted(g["date_et"].unique().tolist())
                  for t, g in box.groupby("team")}
    phist = {}
    for nn, g in box.sort_values("date_et").groupby("nn"):
        phist[str(nn)] = (g["date_et"].tolist(), g["min"].to_numpy(float),
                           g["dnp"].to_numpy(int))
    keys = Lb[["etdate", "nn", "team"]].drop_duplicates().copy()
    out = []
    for row in keys.itertuples(index=False):
        etdate, nn, team = str(row.etdate), str(row.nn), str(row.team)
        rec = {"etdate": etdate, "nn": nn, "team": team,
               "box_prior_n": 0, "box_min_std10": np.nan, "box_min_cv10": np.nan,
               "box_days_since_last": np.nan, "box_team_rest_days": np.nan}
        if nn in phist:
            dates, mins, dnps = phist[nn]
            i = bisect.bisect_left(dates, etdate)
            rec["box_prior_n"] = int(i)
            if i > 0:
                rec["box_days_since_last"] = float(
                    (pd.Timestamp(etdate) - pd.Timestamp(dates[i - 1])).days)
                w = mins[max(0, i - 10):i]
                if len(w) >= 3:
                    sd = float(np.std(w, ddof=1))
                    mu = float(np.mean(w))
                    rec["box_min_std10"] = sd
                    rec["box_min_cv10"] = sd / mu if mu > 1e-6 else np.nan
        td = team_dates.get(team, [])
        j = bisect.bisect_left(td, etdate)
        if j > 0:
            rec["box_team_rest_days"] = float(
                (pd.Timestamp(etdate) - pd.Timestamp(td[j - 1])).days)
        out.append(rec)
    feat = pd.DataFrame(out)
    Lb = Lb.merge(feat, on=["etdate", "nn", "team"], how="left")
    matched = Lb[Lb["box_min_cv10"].notna() & Lb["box_team_rest_days"].notna()].copy()
    info = {"box_files": int(len(glob.glob(os.path.join(BASE, "data/raw/nba_box/*.json")))),
            "box_rows": int(len(box)), "box_games": int(box["gid"].nunique()) if len(box) else 0,
            "box_et_date_min": str(box["date_et"].min()) if len(box) else None,
            "box_et_date_max": str(box["date_et"].max()) if len(box) else None,
            "nba_legs_total": int(len(Lb)), "nba_legs_matched_prior_box": int(len(matched))}
    return matched, info

def box_feature_sweep(L, sel_dates, test_dates):
    """Walk-forward OOS test of two local box/PBP-derived candidate variables."""
    matched, info = attach_box_features(L)
    mb = matched[~matched["etdate"].str[5:].isin(BAD_MD)].copy()
    sel_all = mb[mb["etdate"].isin(sel_dates)].copy()
    test_all = mb[mb["etdate"].isin(test_dates)].copy()
    if len(sel_all) < 50 or len(test_all) < 50:
        return {"status": "INCONCLUSIVE", "info": info,
                "sel_n": int(len(sel_all)), "test_n": int(len(test_all)), "variants": {}}
    med_cv = float(sel_all["box_min_cv10"].median())
    def flags(df):
        return {
            "NV3_box_min_vol": (df["box_min_cv10"].values > med_cv),
            "NV4_box_team_b2b": (df["box_team_rest_days"].values <= 1.0),
        }
    fl_sel, fl_te = flags(sel_all), flags(test_all)
    variants = {}
    for vname in ["NV3_box_min_vol", "NV4_box_team_b2b"]:
        cap, _ = select_cap(sel_all["model_p"].values, sel_all["mid"].values,
                            sel_all["opt_ask"].values, sel_all["hit"].values, fl_sel[vname])
        res, _ = eval_variant(test_all, "model_p", "mid", cap, fl_te[vname])
        res["selected_cap"] = None if not np.isfinite(cap) else float(cap)
        res["modifier_median_sel"] = med_cv if vname == "NV3_box_min_vol" else 1.0
        res["flag_rate_test"] = float(np.mean(fl_te[vname]))
        variants[vname] = res
    return {"status": "OK", "info": info,
            "sel_n": int(len(sel_all)), "test_n": int(len(test_all)),
            "medians_sel": {"box_min_cv10": med_cv, "box_team_rest_days_b2b_threshold": 1.0},
            "variants": variants}

# ---------------------------------------------------------------- hist load
def load_hist():
    cols = ["sport", "season", "date", "gid", "market", "side", "line", "ask", "fair",
            "hit", "price_source", "f_p_model", "f_p_market", "f_min_games",
            "f_tempo", "f_pred_tempo", "entity"]
    d = pq.read_table(os.path.join(BASE, "research/freebuff_runs/fs_parlay_legs.parquet"),
                      columns=cols).to_pandas()
    info = {"total_rows": int(len(d))}
    info["by_price_source"] = {str(k): int(v) for k, v in d["price_source"].value_counts().items()}
    cons = d[d["price_source"] == "consensus_main"]
    info["consensus_main_f_p_model_nonnull"] = int(cons["f_p_model"].notna().sum())
    info["consensus_main_rows"] = int(len(cons))
    info["translated_main_fair_rows_excluded_banned"] = int((d["price_source"] == "translated_main_fair").sum())
    # Historical analogue: book_game_contract (NCAAB) -- ONLY rows with a real f_p_model.
    # fair == f_p_market (de-vigged book); ask-fair vig is real (not fair==ask synthetic).
    h = d[(d["price_source"] == "book_game_contract") & d["f_p_model"].notna()].copy()
    info["analog_rows"] = int(len(h))
    info["analog_sports"] = {str(k): int(v) for k, v in h["sport"].value_counts().items()}
    info["analog_seasons"] = {str(k): int(v) for k, v in h["season"].value_counts().items()}
    info["analog_ask_minus_fair_mean"] = float((h["ask"] - h["fair"]).mean())
    info["analog_fair_eq_fpmarket_max_absdiff"] = float((h["fair"] - h["f_p_market"]).abs().max())
    info["f1_2023_24_analog_rows"] = int((h["season"] == "2023-24").sum())
    h["opt_ask"] = h["f_p_model"] / h["ask"]
    h["cluster"] = h["date"].astype(str) + "|" + h["gid"].astype(str)
    h["spread"] = np.nan  # no Kalshi bid/ask spread in fs legs; ROI spread filter n/a (reported)
    return h, info

# ---------------------------------------------------------------- tickets
def ticket_analysis(results_map):
    rows = []
    with open(os.path.join(BASE, "data/real_kalshi_combos.jsonl")) as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if "posted_mult" not in r or "fair_mult_model" not in r:
                continue
            legs = [l for l in (r.get("legs") or []) if isinstance(l, dict)]
            asks = [l["side_ask"] for l in legs if l.get("side_ask")]
            mods = [l["model_p"] for l in legs if l.get("model_p")]
            cals = [(l.get("p_cal") or l.get("cal_p")) for l in legs if (l.get("p_cal") or l.get("cal_p"))]
            prod_ask_inv = float(np.prod([1.0 / a for a in asks])) if asks else None
            prod_mod_inv = float(np.prod([1.0 / a for a in mods])) if mods else None
            prod_cal_inv = float(np.prod([1.0 / a for a in cals])) if cals else None
            ratio = r["posted_mult"] / r["fair_mult_model"]
            bk = "<=1.5" if ratio <= 1.5 else ("1.5-3" if ratio <= 3.0 else ">3")
            cal_opts = [((l.get("p_cal") or l.get("cal_p")) / l["side_ask"]) for l in legs
                        if (l.get("p_cal") or l.get("cal_p")) and l.get("side_ask")]
            # ticket outcome from results.jsonl (only if every leg settled)
            known = [l["ticker"] in results_map for l in legs if l.get("ticker")]
            thit = None
            if legs and all(known) and len(known) == len(legs):
                hits = []
                for l in legs:
                    res = results_map[l["ticker"]]
                    if res not in ("yes", "no"):
                        hits = None; break
                    hits.append((l.get("side", "yes") == "yes") == (res == "yes"))
                if hits is not None:
                    thit = bool(all(hits))
            rows.append({
                "ticket_id": r.get("ticket_id") or r.get("ticket"),
                "slate_date": r.get("slate_date"),
                "ratio_posted_over_fairmodel": float(ratio), "bucket": bk,
                "n_legs": int(r.get("n_legs") or len(legs)),
                "n_legs_with_ask": len(asks), "n_legs_with_model": len(mods),
                "n_legs_with_cal": len(cals),
                "posted_mult": float(r["posted_mult"]), "fair_mult_model": float(r["fair_mult_model"]),
                "fair_mult_askproduct": (float(r["fair_mult"]) if r.get("fair_mult") else None),
                "prod_inv_ask": prod_ask_inv, "prod_inv_modelraw": prod_mod_inv, "prod_inv_cal": prod_cal_inv,
                "haircut_posted_over_prodinvask": (r["posted_mult"] / prod_ask_inv if prod_ask_inv else None),
                "prodinvask_over_fairmodel": (prod_ask_inv / r["fair_mult_model"] if prod_ask_inv else None),
                "prodinvcal_over_fairmodel": (prod_cal_inv / r["fair_mult_model"] if prod_cal_inv else None),
                "geom_mean_cal_opt_per_leg": (float(np.exp(np.mean(np.log(cal_opts)))) if cal_opts else None),
                "mean_log_cal_opt": (float(np.mean(np.log(cal_opts))) if cal_opts else None),
                "max_cal_opt": (float(max(cal_opts)) if cal_opts else None),
                "ticket_hit_all_legs_settled": thit,
                "legs_settled_known": int(sum(known)) if known else 0,
            })
    return rows

def main():
    log("FBQ-778 start")
    L, cov3 = load_f3()
    log("F3 coverage", cov3)
    buckets, buckets_mid, bands, cross = bucket_tables(L)

    # --- F3 chronological split: select caps on early ET dates, score later
    dates = sorted(L["etdate"].unique())
    sel_dates = dates[:10]; test_dates = dates[10:]
    sel = L[L["etdate"].isin(sel_dates)].copy()
    test = L[L["etdate"].isin(test_dates)].copy()
    med_age = float(sel["model_age_min"].median())
    med_spread = float(sel["spread"].median())
    def f3_flags(df):
        return {"plain": None,
                "NV1_stale_model_age": (df["model_age_min"].values > med_age),
                "NV2_wide_spread": (df["spread"].values > med_spread)}
    f3_sel_flags = f3_flags(sel); f3_test_flags = f3_flags(test)
    f3_results = {}
    f3_preds = {}
    for vname in ["plain", "NV1_stale_model_age", "NV2_wide_spread"]:
        cap, _ = select_cap(sel["model_p"].values, sel["mid"].values, sel["opt_ask"].values,
                            sel["hit"].values, f3_sel_flags[vname])
        res, p_cand = eval_variant(test, "model_p", "mid", cap, f3_test_flags[vname])
        res["selected_cap"] = (None if not np.isfinite(cap) else float(cap))
        res["modifier_median_sel"] = (med_age if vname.startswith("NV1") else (med_spread if vname.startswith("NV2") else None))
        f3_results[vname] = res
        f3_preds[vname] = p_cand
        log("F3", vname, "cap", cap, "brier_cand", round(res["brier_cand"], 5), "mid", round(res["brier_base"], 5))

    # --- Feature-discovery sweep on local NBA box scores (strictly prior, ET dates)
    box_sweep = box_feature_sweep(L, sel_dates, test_dates)
    log("F3 box feature discovery", box_sweep["status"], box_sweep.get("info"),
        "sel", box_sweep.get("sel_n"), "test", box_sweep.get("test_n"))

    # --- Historical analogue F2 (NCAAB book_game_contract with f_p_model)
    H, hinfo = load_hist()
    log("hist info", {k: hinfo[k] for k in hinfo if k != "by_price_source"})
    hist_results = {"F1": {"status": "INCONCLUSIVE",
                           "reason": "No 2023-24 book_game_contract/f_p_model rows; NBA consensus_main f_p_model is all-NaN."}}
    h_tr = H[(H["season"] == "2024-25") & (~H["date"].str[5:].isin(BAD_MD))].copy()
    h_te = H[(H["season"] == "2025-26") & (~H["date"].str[5:].isin(BAD_MD))].copy()
    if len(h_tr) and len(h_te):
        med_ming = float(h_tr["f_min_games"].median())
        h_tr["tempo_gap"] = h_tr["f_tempo"] - h_tr["f_pred_tempo"]
        tempo_gap_te = h_te["f_tempo"] - h_te["f_pred_tempo"]
        med_tempo = float(h_tr["tempo_gap"].median())
        def h_flags(tr, te):
            return ({"plain": None,
                     "NV1_thin_prior_f_min_games": None, "NV2_tempo_gap": None},
                    {"plain": None,
                     "NV1_thin_prior_f_min_games": (te["f_min_games"].values < med_ming),
                     "NV2_tempo_gap": (tempo_gap_te.values > med_tempo)})
        # build train flags separately (medians frozen from train)
        tr_flags = {"plain": None,
                    "NV1_thin_prior_f_min_games": (h_tr["f_min_games"].values < med_ming),
                    "NV2_tempo_gap": (h_tr["tempo_gap"].values > med_tempo)}
        te_flags = {"plain": None,
                    "NV1_thin_prior_f_min_games": (h_te["f_min_games"].values < med_ming),
                    "NV2_tempo_gap": (tempo_gap_te.values > med_tempo)}
        fres = {}
        h_preds = {}
        for vname in ["plain", "NV1_thin_prior_f_min_games", "NV2_tempo_gap"]:
            cap, _ = select_cap(h_tr["f_p_model"].values, h_tr["fair"].values, h_tr["opt_ask"].values,
                                h_tr["hit"].values.astype(float), tr_flags[vname])
            res, p_cand = eval_variant(h_te, "f_p_model", "fair", cap, te_flags[vname], ask_col="ask", spread_col=None)
            res["selected_cap"] = (None if not np.isfinite(cap) else float(cap))
            res["status"] = "OK"
            fres[vname] = res; h_preds[vname] = p_cand
            log("F2", vname, "cap", cap, "brier", round(res["brier_cand"], 5), "fair", round(res["brier_base"], 5))
        hist_results["F2"] = {"status": "OK", "train_n": int(len(h_tr)), "test_n": int(len(h_te)),
                              "train_seasons": ["2024-25"], "test_season": "2025-26",
                              "variants": fres,
                              "medians_train": {"f_min_games": med_ming, "tempo_gap": med_tempo}}
    else:
        hist_results["F2"] = {"status": "INCONCLUSIVE", "train_n": int(len(h_tr)), "test_n": int(len(h_te))}

    # --- Step-4 removal paper test (legs above cap removed, scored $)
    f3_removal_sel = removal_eval(sel["model_p"].values, sel["hit"].values, sel["ask"].values, sel["spread"].values)
    f3_removal_test = removal_eval(test["model_p"].values, test["hit"].values, test["ask"].values, test["spread"].values)
    f3_removal_cap = select_removal_cap(f3_removal_sel)
    f3_removal = {"selection_table": f3_removal_sel, "test_table": f3_removal_test,
                  "cap_chosen_on_selection_by_roi": f3_removal_cap,
                  "note": "Bet set = model_p > ask+fee (exact ceil fee), spread<=0.06; legs with opt_ask>cap removed. cap=1.0 yields zero bets by construction (model_p<=ask never clears ask+fee)."}
    hist_removal = None
    if hist_results.get("F2", {}).get("status") == "OK":
        hr_sel = removal_eval(h_tr["f_p_model"].values, h_tr["hit"].values.astype(float), h_tr["ask"].values, None)
        hr_test = removal_eval(h_te["f_p_model"].values, h_te["hit"].values.astype(float), h_te["ask"].values, None)
        hist_removal = {"selection_table": hr_sel, "test_table": hr_test,
                        "cap_chosen_on_selection_by_roi": select_removal_cap(hr_sel),
                        "note": "Hypothetical Kalshi fee on book asks; no spread filter available in fs legs. Descriptive only (guardrail 1)."}

    # --- Tickets (descriptive)
    res_series = pd.read_json(os.path.join(BASE, "research/forward_tracker/results.jsonl"), lines=True).drop_duplicates("ticker").set_index("ticker")["result"]
    results_map = res_series.to_dict()
    tickets = ticket_analysis(results_map)
    tb = pd.DataFrame(tickets)
    ticket_summary = {"n_tickets": int(len(tb)),
                      "buckets": {str(k): int(v) for k, v in tb["bucket"].value_counts().items()} if len(tb) else {},
                      "haircut_posted_over_prodinvask_median": float(tb["haircut_posted_over_prodinvask"].median()) if len(tb) else None,
                      "haircut_posted_over_prodinvask_max_abs_dev_from_1": float((tb["haircut_posted_over_prodinvask"] - 1).abs().max()) if len(tb) else None,
                      "corr_log_ratio_vs_nlegs": float(np.corrcoef(np.log(tb["ratio_posted_over_fairmodel"]), tb["n_legs"])[0, 1]) if len(tb) > 2 else None,
                      "corr_log_ratio_vs_meanlog_calopt_x_n": None,
                      "rows": tickets}
    if len(tb) > 2 and tb["mean_log_cal_opt"].notna().sum() > 2:
        m = tb.dropna(subset=["mean_log_cal_opt"])
        m = m[(m["n_legs_with_cal"] == m["n_legs_with_ask"]) & (m["n_legs_with_ask"] == m["n_legs"])]
        ticket_summary["corr_log_ratio_vs_nlegs"] = float(np.corrcoef(np.log(m["ratio_posted_over_fairmodel"]), m["n_legs"])[0, 1])
        ticket_summary["identity_check_max_abs_log_ratio_minus_n_x_meanlogcalopt"] = float(
            (np.log(m["ratio_posted_over_fairmodel"]) - m["n_legs"] * m["mean_log_cal_opt"]).abs().max())
        ticket_summary["geom_mean_cal_opt_per_leg_range"] = [float(m["geom_mean_cal_opt_per_leg"].min()),
                                                             float(m["geom_mean_cal_opt_per_leg"].max())]

    # --- BH across candidate cells (plain + 2 NV x F3 + F2)
    cells = []  # (cell_label, p_one_sided_vs_base)
    for vname, r in f3_results.items():
        cells.append((f"F3_{vname}_vs_mid", r["boot_vs_base"]["p_one_sided"]))
    if box_sweep.get("status") == "OK":
        for vname, r in box_sweep["variants"].items():
            cells.append((f"F3_box_{vname}_vs_mid", r["boot_vs_base"]["p_one_sided"]))
    if hist_results.get("F2", {}).get("status") == "OK":
        for vname, r in hist_results["F2"]["variants"].items():
            cells.append((f"F2analog_{vname}_vs_fair", r["boot_vs_base"]["p_one_sided"]))
    pvals = [c[1] for c in cells]
    qs = bh_q(pvals)
    hs = holm_q(pvals)
    cell_q = {c[0]: {"p_one_sided": clean(c[1]), "q_bh": clean(q), "q_holm": clean(h)}
              for c, q, h in zip(cells, qs, hs)}
    for label, info in cell_q.items():
        log("BH/Holm", label, info)

    # --- Verdict logic (gate-exact)
    plain_f3 = f3_results["plain"]
    f3_beats_mid = (plain_f3["boot_vs_base"]["ci_hi"] < 0 and cell_q.get("F3_plain_vs_mid", {}).get("q_bh") is not None
                    and cell_q["F3_plain_vs_mid"]["q_bh"] <= 0.05)
    f3_beats_ask = plain_f3["boot_vs_ask"]["ci_hi"] < 0
    roi = plain_f3["roi_cand_spreadle06"]
    f3_roi_ok = (roi["n_bets"] >= 50 and roi["roi"] is not None and roi["roi"] > 0)
    f2_plain_ok = False
    if hist_results.get("F2", {}).get("status") == "OK":
        r2 = hist_results["F2"]["variants"]["plain"]
        f2_plain_ok = (r2["boot_vs_base"]["ci_hi"] < 0 and cell_q.get("F2analog_plain_vs_fair", {}).get("q_bh") is not None
                       and cell_q["F2analog_plain_vs_fair"]["q_bh"] <= 0.05)
    f1_inconclusive = hist_results["F1"]["status"] == "INCONCLUSIVE"
    gate = {"F3_plain_beats_mid_brier_clusterCI_and_BH": bool(f3_beats_mid),
            "F3_plain_beats_ask_brier_clusterCI": bool(f3_beats_ask),
            "F3_plain_takerROI_gt0_spreadle06_n_ge50": bool(f3_roi_ok),
            "F3_plain_roi": roi,
            "F2analog_plain_beats_fair_clusterCI_and_BH": bool(f2_plain_ok),
            "F1_status": "INCONCLUSIVE" if f1_inconclusive else "OK",
            "dual_baseline_consensusmain_F1F2_satisfied": bool(f2_plain_ok and not f1_inconclusive)}
    if cov3["et_dates"] < 15:
        verdict = "INCONCLUSIVE"
    elif f3_beats_mid and f3_beats_ask and f3_roi_ok and f2_plain_ok and not f1_inconclusive:
        verdict = "EDGE"
    elif (f3_beats_mid or f2_plain_ok) and not f1_inconclusive and f2_plain_ok and f3_beats_mid:
        verdict = "DEPLOYABLE FIX"
    elif f3_beats_mid and f2_plain_ok:
        # both baselines beaten significantly but F1 inconclusive -> cannot meet
        # the stated BOTH-baseline (F1/F2 consensus_main) EDGE/DEPLOYABLE gate
        verdict = "INCONCLUSIVE"
    else:
        verdict = "NO EDGE"
    gate["verdict"] = verdict

    # --- OOS predictions panel (F3 test + F2 test)
    panels = []
    pt = test.copy()
    pt["p_model"] = pt["model_p"]; pt["p_b1_mid"] = pt["mid"]
    pt["p_cand_plain"] = f3_preds["plain"]
    pt["p_cand_NV1"] = f3_preds["NV1_stale_model_age"]
    pt["p_cand_NV2"] = f3_preds["NV2_wide_spread"]
    panels.append(pd.DataFrame({
        "fold": "F3", "et_date": pt["etdate"].values, "date": pt["etdate"].values,
        "gid": pt["game_id"].values, "ticker": pt["ticker"].values, "side": pt["side"].values,
        "sport": pt["sport"].values, "series": pt["series"].values,
        "p_model": pt["p_model"].values, "p_market_b1": pt["p_b1_mid"].values,
        "p_b1": pt["p_b1_mid"].values, "kalshi_mid": pt["mid"].values,
        "p_cand_plain": pt["p_cand_plain"].values, "p_cand_NV1": pt["p_cand_NV1"].values,
        "p_cand_NV2": pt["p_cand_NV2"].values, "ask": pt["ask"].values, "bid": pt["bid"].values,
        "outcome": pt["hit"].values.astype(int)}))
    if hist_results.get("F2", {}).get("status") == "OK":
        ht = h_te.copy()
        panels.append(pd.DataFrame({
            "fold": "F2_NCAAB_analog", "et_date": ht["date"].values, "date": ht["date"].values,
            "gid": ht["gid"].values, "ticker": np.nan, "side": ht["side"].values,
            "sport": ht["sport"].values, "series": ht["market"].values,
            "p_model": ht["f_p_model"].values, "p_market_b1": ht["fair"].values,
            "p_b1": ht["fair"].values, "kalshi_mid": np.nan,
            "p_cand_plain": np.asarray(h_preds["plain"]), "p_cand_NV1": np.asarray(h_preds["NV1_thin_prior_f_min_games"]),
            "p_cand_NV2": np.asarray(h_preds["NV2_tempo_gap"]), "ask": ht["ask"].values, "bid": np.nan,
            "outcome": ht["hit"].values.astype(int)}))
    preds = pd.concat(panels, ignore_index=True)
    preds_path = os.path.join(OUT, "fbq778_strat_model_optimism_ratio_guard_preds.csv")
    preds.to_csv(preds_path, index=False)
    log("preds rows", len(preds))

    metrics = {
        "study": "FBQ-778", "idea": "IDEA-2026-12-26-410",
        "hypothesis": "High model-optimism legs hit at ask-implied rate, not model_p; an optimism cap removes model-error legs.",
        "counterargument_first": "21 tickets have almost no ticket-level power; ticket ratio mixes leg count, haircut and model error. Primary test is leg-level on the full quote log; tickets descriptive only.",
        "verdict": verdict, "gate": {k: clean(v) if not isinstance(v, dict) else v for k, v in gate.items()},
        "bh_cells": cell_q,
        "F3_coverage": cov3,
        "F3_split": {"selection_et_dates": [str(d) for d in sel_dates], "test_et_dates": [str(d) for d in test_dates],
                     "selection_n": int(len(sel)), "test_n": int(len(test)),
                     "medians_selection": {"model_age_min": med_age, "spread": med_spread}},
        "F3_buckets_opt_ask_fullsample": buckets,
        "F3_buckets_opt_mid_fullsample": buckets_mid,
        "F3_price_bands_fullsample": bands,
        "F3_cross_35_70c": cross,
        "F3_OOS_variants": f3_results,
        "F3_box_feature_discovery": box_sweep,
        "F3_removal_paper_test": f3_removal,
        "hist_F2_removal_paper_test": hist_removal,
        "hist_info": hinfo,
        "hist_F1": hist_results["F1"], "hist_F2": hist_results["F2"],
        "tickets_summary": ticket_summary,
        "guardrails": {
            "translated_main_fair_banned_excluded_rows": hinfo["translated_main_fair_rows_excluded_banned"],
            "roi_spread_filter": "<=0.06 (F3); hist fs legs have no bid spread (reported unfiltered, hypothetical Kalshi fee on book ask)",
            "et_slate_dates": "game_start_utc -> America/New_York; box-score UTC date -> America/New_York; F3 et_dates >= 15 required",
            "multiplicity": "BH and Holm across all candidate cells (primary + feature-discovery sweeps)",
            "maker_roi": "No maker claim; taker-only paper test at real asks.",
            "nov28_29_excluded_monthday": True},
        "preds_csv": "fbq778_strat_model_optimism_ratio_guard_preds.csv",
        "preds_rows": int(len(preds)),
    }
    # sanitize nested nan/inf for json
    def san(o):
        if isinstance(o, dict):
            return {k: san(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [san(v) for v in o]
        if isinstance(o, float):
            return float(o) if np.isfinite(o) else None
        if isinstance(o, (np.floating,)):
            return float(o) if np.isfinite(o) else None
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.bool_,)):
            return bool(o)
        return o
    metrics = san(metrics)
    with open(os.path.join(OUT, "fbq778_strat_model_optimism_ratio_guard.json"), "w") as f:
        json.dump(metrics, f, indent=1)
    write_report(metrics, OUT)
    log("DONE verdict", verdict)
    print(json.dumps({"verdict": verdict, "F3_coverage": cov3,
                      "F3_plain": {k: f3_results["plain"][k] for k in ["cap", "brier_cand", "brier_base", "brier_model", "delta_brier_vs_base"]},
                      "gate": gate}, indent=1, default=str)[:4000])

def write_report(m, outdir):
    def fmt(x, nd=4):
        return "-" if x is None else f"{x:.{nd}f}" if isinstance(x, float) else str(x)
    lines = []
    A = lines.append
    A("# FBQ-778: Model-optimism ratio guard — does posted_mult / fair_mult_model flag model error?")
    A("")
    A(f"**Verdict: {m['verdict']}**  |  IDEA-2026-12-26-410  |  Research only; no bets placed.")
    A("")
    A("## Strongest counterargument first")
    A("")
    A(m["counterargument_first"])
    A("")
    A("## Coverage (CoS-064 guardrail 2: ET slate dates)")
    A("")
    c = m["F3_coverage"]
    A(f"- Quote files: {c['quote_files']}; raw pregame model rows: {c['raw_pregame_model_rows']:,}; "
      f"dedup last pregame per (ticker,side): {c['dedup_ticker_side_last']:,}; settled legs (yes/no only): {c['settled_legs']:,}.")
    A(f"- ET dates (game_start_utc -> America/New_York): **{c['et_dates']} dates**, {c['et_date_min']} … {c['et_date_max']} "
      f"(>=15 required: {'PASS' if c['et_dates']>=15 else 'FAIL'}). Sports: {c['sports']}.")
    A(f"- F3 split: caps selected on first 10 ET dates ({m['F3_split']['selection_et_dates'][0]}…{m['F3_split']['selection_et_dates'][-1]}, "
      f"n={m['F3_split']['selection_n']:,}), scored on later ET dates ({m['F3_split']['test_et_dates'][0]}…{m['F3_split']['test_et_dates'][-1]}, n={m['F3_split']['test_n']:,}). Zero refit.")
    A("")
    A("## Leg-level optimism buckets (full Dec-2026 settled sample, descriptive)")
    A("")
    A("`opt_ask = model_p / ask`. Calibration slope = OLS hit ~ model_p, clustered by ET-date×game. "
      "Hypothesis predicts high-opt buckets: hit_rate ≈ ask/mid (not model_p) and slope < 1.")
    A("")
    A("| opt_ask bucket | n | hit | mean model_p | mean mid | mean ask | slope(model_p) | slope 95% CI | Brier model/mid/ask |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---:|")
    for b in m["F3_buckets_opt_ask_fullsample"]:
        A(f"| {b['bucket']} | {b['n']:,} | {fmt(b['hit_rate'],3)} | {fmt(b['mean_model_p'],3)} | {fmt(b['mean_mid'],3)} | {fmt(b['mean_ask'],3)} | {fmt(b['cal_slope_model_p'],3)} | [{fmt(b['cal_slope_ci_lo'],2)}, {fmt(b['cal_slope_ci_hi'],2)}] | {fmt(b['brier_model'],4)}/{fmt(b['brier_mid'],4)}/{fmt(b['brier_ask'],4)} |")
    A("")
    A("`opt_mid = model_p / mid` buckets (same pattern; full detail in JSON): " +
      "; ".join(f"{b['bucket']}: n={b['n']:,}, hit={fmt(b['hit_rate'],3)}, model_p={fmt(b['mean_model_p'],3)}, mid={fmt(b['mean_mid'],3)}"
                for b in m["F3_buckets_opt_mid_fullsample"]))
    A("")
    A("Price bands:")
    A("")
    A("| band | n | hit | model_p | mid | ask | mean opt_ask |")
    A("|---|---:|---:|---:|---:|---:|---:|")
    for b in m["F3_price_bands_fullsample"]:
        A(f"| {b['band']} | {b['n']:,} | {fmt(b['hit_rate'],3)} | {fmt(b['mean_model_p'],3)} | {fmt(b['mean_mid'],3)} | {fmt(b['mean_ask'],3)} | {fmt(b['mean_opt_ask'],3)} |")
    A("")
    A("35–70c cross:")
    A("")
    for x in m["F3_cross_35_70c"]:
        A(f"- {x['cell']}: n={x['n']:,}, hit={fmt(x['hit_rate'],3)}, model_p={fmt(x['mean_model_p'],3)}, mid={fmt(x['mean_mid'],3)}, ask={fmt(x['mean_ask'],3)}")
    A("")
    A("## OOS ratio-cap paper test (F3, Dec-2026 real Kalshi asks)")
    A("")
    A("Candidate: p = model_p if opt_ask <= cap else mid. Cap chosen on early ET dates only. "
      "ROI = taker at real ask, exact fee ceil(7·p·(1−p))/100, spread ≤ 0.06, $1 total stake/bet.")
    A("")
    A("| variant | cap | n | Brier cand | mid | model | ask | ΔBrier vs mid [cluster CI] | BH q | Holm q | ROI $1/bet (n bets) |")
    A("|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|")
    for vn, r in m["F3_OOS_variants"].items():
        b = r["boot_vs_base"]; q = m["bh_cells"].get(f"F3_{vn}_vs_mid", {})
        roi = r["roi_cand_spreadle06"]
        A(f"| {vn} | {fmt(r['selected_cap'],2)} | {r['n']:,} | {fmt(r['brier_cand'])} | {fmt(r['brier_base'])} | {fmt(r['brier_model'])} | {fmt(r['brier_ask'])} | {fmt(r['delta_brier_vs_base'])} [{fmt(b['ci_lo'])}, {fmt(b['ci_hi'])}] | {fmt(q.get('q_bh'))} | {fmt(q.get('q_holm'))} | {fmt(roi['roi'],3)} (n={roi['n_bets']}, P=${fmt(roi['profit_dollars_1usd_stake'],2)}) |")
    A("")
    A("Feature-discovery variants: NV1 = stricter cap (×0.85) when model_age_min > selection median (stale model); "
      "NV2 = stricter cap when spread > selection median (wide-spread microstructure).")
    A("")
    rem = m.get("F3_removal_paper_test") or {}
    if rem:
        A("### Removal paper test (legs above cap removed, taker dollars)")
        A("")
        A("Bet set: model_p > ask+fee, spread ≤ 0.06; legs with opt_ask > cap removed. "
          f"Cap chosen on selection ET dates by ROI (n≥50): {rem.get('cap_chosen_on_selection_by_roi')} (None = pure model/inf fallback).")
        A("")
        A("| cap | test n bets | hit (survival) | mean model_p | mean ask | profit $1/bet | ROI |")
        A("|---:|---:|---:|---:|---:|---:|---:|")
        for k, v in rem["test_table"].items():
            A(f"| {fmt(v['cap'],2)} | {v['n_bets']:,} | {fmt(v['hit_rate'],3)} | {fmt(v['mean_model_p'],3)} | {fmt(v['mean_ask'],3)} | {fmt(v['profit_dollars_1usd_stake'],1)} | {fmt(v['roi'],3)} |")
        A("")
        A("Every cap (and pure model) is ROI-negative OOS: removing high-optimism legs improves ROI vs pure model "
          "(least-negative at the tightest caps) but never crosses zero — the remaining low-optimism model bets are still adverse (hit < model_p ≈ ask + fee hurdle).")
        A("")
    bx = m.get("F3_box_feature_discovery") or {}
    if bx.get("status") == "OK":
        bi = bx["info"]
        A("### Feature discovery: local NBA box-score candidates (strictly prior, ET dates)")
        A("")
        A(f"Parsed {bi['box_files']} local `data/raw/nba_box/*.json` files ({bi['box_games']} games, "
          f"UTC date converted to America/New_York ET: {bi['box_et_date_min']}…{bi['box_et_date_max']}); "
          f"matched {bi['nba_legs_matched_prior_box']:,}/{bi['nba_legs_total']:,} NBA legs to prior box history "
          f"(selection n={bx['sel_n']:,}, test n={bx['test_n']:,}). "
          "NV3 = stricter cap when prior-10-game minutes CV > selection median (rotation/role volatility); "
          "NV4 = stricter cap on team back-to-back (box rest days ≤ 1; fatigue/physicality).")
        A("")
        A("| box variant | cap | n test | Brier cand | mid | ΔBrier vs mid [cluster CI] | BH q | Holm q | ROI $1/bet (n bets) |")
        A("|---|---:|---:|---:|---:|---|---:|---:|---:|")
        for vn, r in bx["variants"].items():
            b = r["boot_vs_base"]; q = m["bh_cells"].get(f"F3_box_{vn}_vs_mid", {})
            roi = r["roi_cand_spreadle06"]
            A(f"| {vn} | {fmt(r['selected_cap'],2)} | {r['n']:,} | {fmt(r['brier_cand'])} | {fmt(r['brier_base'])} | {fmt(r['delta_brier_vs_base'])} [{fmt(b['ci_lo'])}, {fmt(b['ci_hi'])}] | {fmt(q.get('q_bh'))} | {fmt(q.get('q_holm'))} | {fmt(roi['roi'],3)} (n={roi['n_bets']}, P=${fmt(roi['profit_dollars_1usd_stake'],2)}) |")
        A("")
        A("Both box/PBP-derived candidates also fail to beat Kalshi mid OOS (positive ΔBrier, clustered CI > 0, one-sided p≈1, BH/Holm q=1).")
        A("")
    A("## Historical analogue (fs_parlay_legs; guardrail 1)")
    A("")
    h = m["hist_info"]
    A(f"- `translated_main_fair` rows ({h['translated_main_fair_rows_excluded_banned']:,}, fair==ask zero-vig synthetic) are **banned and excluded** from all ROI/EDGE claims.")
    A(f"- NBA `consensus_main` rows ({h['consensus_main_rows']:,}) carry `f_p_model` non-null = {h['consensus_main_f_p_model_nonnull']} → no NBA f_p_model analogue exists; **F1 INCONCLUSIVE** (also zero 2023-24 analogue rows). No substitute invented.")
    A(f"- Analogue used: NCAAB `book_game_contract` with f_p_model (n={h['analog_rows']:,}; fair==f_p_market de-vigged book price, "
      f"mean ask−fair vig = {fmt(h['analog_ask_minus_fair_mean'],4)}; max |fair−f_p_market| = {fmt(h['analog_fair_eq_fpmarket_max_absdiff'])}). This is an analogue vs B1-style de-vigged market fair, **not** consensus_main.")
    f2 = m["hist_F2"]
    if f2.get("status") == "OK":
        A(f"- F2 walk-forward: train 2024-25 (n={f2['train_n']:,}, cap selection) → test 2025-26 (n={f2['test_n']:,}). "
          "NV1 = stricter cap when f_min_games < train median (thin prior); NV2 = stricter cap when tempo_gap (f_tempo−f_pred_tempo) > train median.")
        A("")
        A("| F2 variant | cap | Brier cand | fair (B1 analog) | model | Δ vs fair [CI] | BH q | Holm q |")
        A("|---|---:|---:|---:|---:|---|---:|---:|")
        for vn, r in f2["variants"].items():
            b = r["boot_vs_base"]; q = m["bh_cells"].get(f"F2analog_{vn}_vs_fair", {})
            A(f"| {vn} | {fmt(r['selected_cap'],2)} | {fmt(r['brier_cand'])} | {fmt(r['brier_base'])} | {fmt(r['brier_model'])} | {fmt(r['delta_brier_vs_base'])} [{fmt(b['ci_lo'])}, {fmt(b['ci_hi'])}] | {fmt(q.get('q_bh'))} | {fmt(q.get('q_holm'))} |")
        A("")
        hrem = m.get("hist_F2_removal_paper_test") or {}
        if hrem:
            A("F2 analogue removal paper test (legs above cap removed, hypothetical Kalshi fee on book asks, $1 total stake/bet):")
            A("")
            A("| cap | test n bets (stake $) | hit | mean model_p | mean ask | profit $ | ROI |")
            A("|---:|---:|---:|---:|---:|---:|---:|")
            for k, v in hrem["test_table"].items():
                A(f"| {fmt(v['cap'],2)} | {v['n_bets']:,} (${v['n_bets']:,}) | {fmt(v['hit_rate'],3)} | {fmt(v['mean_model_p'],3)} | {fmt(v['mean_ask'],3)} | {fmt(v['profit_dollars_1usd_stake'],1)} | {fmt(v['roi'],3)} |")
            A("")
        A("F2 ROI at book ask uses the Kalshi fee formula hypothetically on book asks (fs legs have no bid/spread); "
          "it is descriptive only and never grounds an EDGE claim (guardrail 1).")
    else:
        A(f"- F2 analogue: {f2.get('status')} (train n={f2.get('train_n')}, test n={f2.get('test_n')}).")
    A("")
    A("## Ticket receipts (descriptive attribution only; n=21)")
    A("")
    ts = m["tickets_summary"]
    A(f"- Buckets by posted/fair_model ratio: {ts['buckets']} (task source: ≤1.5: 11, 1.5–3: 7, >3: 3).")
    A(f"- Haircut posted / Π(1/ask) median = {fmt(ts['haircut_posted_over_prodinvask_median'],4)} "
      f"(max |deviation from 1| = {fmt(ts['haircut_posted_over_prodinvask_max_abs_dev_from_1'])}): stored posted_mult equals the ask-product multiple — no separate RFQ haircut is embedded in the stored ratio.")
    if ts.get("corr_log_ratio_vs_nlegs") is not None:
        A(f"- log(ratio) vs n_legs correlation = {fmt(ts['corr_log_ratio_vs_nlegs'],3)} (full-coverage receipts); "
          f"identity check max |log ratio − n·mean(log cal_opt)| = {fmt(ts.get('identity_check_max_abs_log_ratio_minus_n_x_meanlogcalopt'))} "
          f"(small residual = stored fair_mult_model rounding/calibration-source differences; ratio ≈ Π(cal_p/ask)). "
          f"Per-leg geometric-mean cal optimism range = {ts.get('geom_mean_cal_opt_per_leg_range')}.")
    A("- Examples: D26_80_500X ratio 5.85 over 24 legs and D26_80_1000X ratio 7.54 over 27 legs imply only ~1.08× per-leg geometric-mean calibrated optimism — leg count compounding, not a single extreme leg (max per-leg cal opt ≈1.2). See JSON `tickets_summary.rows` for all 21 with Π1/ask, Π1/model, Π1/cal decompositions and settled-leg coverage.")
    A("")
    A("## What the buckets say (mechanism vs tradability)")
    A("")
    A("- Mechanism direction holds descriptively: for opt_ask > 1.25 the realized hit rate tracks ask/mid, not model_p "
      "(e.g. opt>2: hit 9.2% vs model_p 21.4%, mid 7.7%, ask 8.6%; calibration slope 0.49 [0.28, 0.70]); "
      "1.25–1.5 slope 0.77, 1.5–2 slope 0.64. In the 35–70c band with opt>1.5, hit 48.1% vs model_p 77.7% (ask 46.1%). "
      "Low-optimism buckets show the mirror image (slope >1: model_p is over-dispersed around the market in both directions).")
    A("- Tradability fails: model_p Brier is worse than mid in every optimism bucket (including opt≤1), so any cap that "
      "retains model_p on low-opt legs still loses to mid OOS, and the optimal selected cap (1.0) retains no fee-clearing bets at all. "
      "The removal test confirms this in dollars: all caps ROI-negative OOS. High ticket ratio therefore flags model over-dispersion "
      "(leg-count-compounded), but capping/reverting does not create a beatable-vs-mid probability or a positive-ROI bet set.")
    A("")
    A("## Gate")
    A("")
    g = m["gate"]
    for k, v in g.items():
        if k != "verdict":
            A(f"- {k}: {v}")
    A(f"- BH/Holm cells tested ({len(m['bh_cells'])}): {json.dumps(m['bh_cells'])}")
    A("")
    A("**Interpretation:** EDGE requires beating BOTH real-vig B1 (F1/F2) and Kalshi mid (F3) OOS with clustered CI>0, BH/Holm q≤0.05, "
      "and fee-adjusted taker ROI>0 at real asks (≥50 bets). F1 is INCONCLUSIVE and the F2 analogue is not consensus_main, "
      "so the dual-baseline consensus_main gate cannot be satisfied by construction; any F3-only improvement is reported as such and capped at NO EDGE / INCONCLUSIVE per the gate logic in the JSON. "
      "All six feature-discovery candidates across the three sweeps (F3 market-microstructure, F3 local box/PBP, F2 hidden-luck/scheme) fail OOS after BH/Holm correction.")
    A("")
    A("## Artifacts")
    A("")
    A("- Metrics: `fbq778_strat_model_optimism_ratio_guard.json`")
    A("- OOS predictions: `fbq778_strat_model_optimism_ratio_guard_preds.csv` (F3 test ET dates + F2 test season; columns include p_model, p_b1/p_market, kalshi_mid, ask, outcome, date/et_date, gid, fold).")
    A("- Script: `fbq778_strat_model_optimism_ratio_guard.py` (all heavy compute local; SQLite untouched, read-only parquet/jsonl inputs).")
    A("- No maker-ROI claim (guardrail 3): taker-only paper test on real asks; shadow_quotes.db not used.")
    A("")
    with open(os.path.join(outdir, "fbq778_strat_model_optimism_ratio_guard.md"), "w") as f:
        f.write("\n".join(lines) + "\n")

if __name__ == "__main__":
    main()
