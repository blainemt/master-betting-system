#!/usr/bin/env python3
"""Runpod GPU Batch 06 (batch06_v1): High-Probability Bust-Risk & Protected-Leg Failure Model.

Research / paper-only. Core 6 sports only (NBA, NFL, NHL, NCAAB shadow-only, NCAAF, MLB).
All inputs are filtered and asserted to date < 2026-12-27 (Dec 27+ and the Dec 28-Feb 25 holdout untouched).
Safe exported inputs only. Models: XGBoost CUDA, CatBoost GPU, PyTorch CUDA focal residual MLP (multi-seed).
No LightGBM.

Stage A: leak-free walk-forward bust-risk classifier on high-probability legs (ask >= 0.75) + Protected/ask>=0.85 slice.
Stage B: real-Kalshi bust-veto & EV counterfactual backtest (drop top 5..40% predicted bust risk).
Stage C: hardened promotion gate.
"""
import argparse, hashlib, json, math, os, re, sys, time, traceback, warnings, datetime as dt
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

VERSION = "batch06_v1"
CUTOFF = "2026-12-27"
CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
SPORT_MAP = {"nba": "NBA", "nfl": "NFL", "nhl": "NHL", "cbb": "NCAAB", "ncaab": "NCAAB", "ncaaf": "NCAAF",
             "cfb": "NCAAF", "mlb": "MLB"}
FORWARD_START = "2026-12-18"   # real-Kalshi forward window: 2026-12-18 .. 2026-12-26
DROP_FRACS = [0.05, 0.10, 0.15, 0.20, 0.30, 0.40]
GATE = {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_cluster_t_min": 2.0,
        "forward_cluster_t_min": 3.0, "bonferroni_p_max": 0.05, "bh_q_max": 0.05,
        "positive_ev_after_kalshi_fee": True, "real_market_asks_only": True, "ncaab_never_promote": True}
T0 = time.time()

def log(*a):
    print(f"[{time.strftime('%H:%M:%S')} +{time.time()-T0:7.1f}s]", *a, flush=True)

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def kalshi_fee(p):
    return 0.07 * p * (1.0 - p)

MON = {m: i for i, m in enumerate(["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"], 1)}
TICK_RE = re.compile(r"^(KX[A-Z0-9]+)-(\d{2})([A-Z]{3})(\d{2})([A-Z0-9]*)(?:-(.*))?$")

def parse_ticker(t):
    """Return (series, event_date, game_code, subject) from a Kalshi market ticker."""
    if not isinstance(t, str):
        return None, None, None, None
    m = TICK_RE.match(t.strip())
    if not m:
        return (t.split("-")[0] if t.startswith("KX") else None), None, None, None
    series, yy, mon, dd, game, rest = m.groups()
    date = None
    if mon in MON:
        try:
            date = f"20{yy}-{MON[mon]:02d}-{int(dd):02d}"
        except Exception:
            date = None
    subj = None
    if rest:
        parts = rest.split("-")
        if len(parts) >= 2:
            subj = parts[0]
        elif series.endswith(("SPREAD", "GAME")):
            subj = parts[0]
    return series, date, (yy + mon + dd + game) if game else None, subj

def market_family(series, market):
    s = (series or "") + "|" + (str(market) if market is not None else "")
    s = s.upper()
    if "SPREAD" in s: return "spread"
    if "TEAMTOTAL" in s: return "team_total"
    if "TOTAL" in s: return "total"
    if "GAME" in s or "MONEYLINE" in s: return "moneyline"
    if "3PT" in s or "TPM" in s or "THREE" in s: return "threes"
    if "REB" in s: return "reb"
    if "AST" in s: return "ast"
    if "PRA" in s: return "pra"
    if "GOAL" in s: return "goals"
    if "PTS" in s or "POINT" in s: return "pts"
    if "REC" in s: return "rec"
    if "RSH" in s or "RUSH" in s: return "rush"
    if "PASS" in s: return "pass"
    if "TD" in s: return "td"
    if "SHOT" in s or "SOG" in s: return "sog"
    if "STL" in s: return "stl"
    return "other"

def norm_sport(s):
    return SPORT_MAP.get(str(s).strip().lower(), str(s).strip().upper())

def num(s):
    return pd.to_numeric(s, errors="coerce")

def file_meta(path):
    st = os.stat(path)
    return {"path": path, "bytes": st.st_size,
            "mtime_utc": dt.datetime.fromtimestamp(st.st_mtime, dt.timezone.utc).isoformat(),
            "sha256": sha256(path)}

def load_hist(data_dir, smoke):
    p = os.path.join(data_dir, "freebuff_runs/fs_parlay_legs.parquet")
    f = pd.read_parquet(p)
    f["date"] = f["date"].astype(str).str[:10]
    f = f[f["date"] < CUTOFF]
    f["sport"] = f["sport"].map(norm_sport)
    f = f[f["sport"].isin(CORE)]
    f["ask"] = num(f["ask"]); f["fair"] = num(f["fair"]); f["hit"] = num(f["hit"])
    f = f[(f["ask"] >= 0.75) & (f["ask"] < 1.0) & f["hit"].isin([0, 1])].copy()
    o = pd.DataFrame(index=f.index)
    o["source"] = "hist_book"; o["real_kalshi"] = 0
    o["sport"] = f["sport"].values; o["date"] = f["date"].values
    o["game"] = (f["sport"] + ":" + f["gid"].astype(str)).values
    o["player"] = (f["sport"] + ":" + f["player_key"].astype(str).str.lower()).values
    o["side"] = f["side"].astype(str).str.lower().values
    o["market_family"] = [market_family(None, m) for m in f["market"]]
    o["protected"] = 0
    o["ask"] = f["ask"].values; o["fair"] = f["fair"].values
    o["model_p"] = num(f["f_p_model"]).values
    o["line"] = num(f["line"]).values
    o["hit"] = f["hit"].astype(int).values
    o["min_mean"] = num(f["f_min_mean"]).values
    o["min_sd"] = num(f["f_min_sd"]).values
    o["pct_min_low"] = num(f["f_pct_min20"]).values
    o["toi_prior"] = num(f["f_toi"]).values
    o["toi_trend"] = num(f["f_toi_trend"]).values
    o["usage_prior"] = num(f["f_ewm5_usage"]).fillna(num(f["f_snap"])).values
    o["backup"] = num(f["f_backup"]).values
    o["stat_mean"] = num(f["f_mean"]).values
    o["stat_sd"] = num(f["f_sd"]).values
    o["z_line"] = num(f["f_z"]).values
    o["prior_hit_rate"] = num(f["f_prior_over"]).values
    o["prior_miss"] = num(f["f_prior_miss"]).values
    o["n_prior"] = num(f["f_n_prior"]).values
    o["exp_margin_abs"] = num(f["f_blowout"]).fillna(num(f["f_abs_spread"])).values
    o["blowout_rate"] = num(f["f_blowout_rate"]).values
    o["game_total"] = num(f["f_total"]).fillna(num(f["f_close_tot"])).values
    o["pace"] = num(f["f_pace"]).fillna(num(f["f_pred_tempo"])).values
    o["rest_days"] = num(f["f_rest_days"]).fillna(num(f["f_rest"])).values
    o["b2b"] = num(f["f_b2b"]).values
    o["three_in_four"] = num(f["f_three_in_four"]).values
    o["travel"] = num(f["f_travel"]).values
    o["price_source"] = f["price_source"].astype(str).values
    o["ticker"] = None; o["leg_key"] = None
    if smoke:
        o = o.sample(min(len(o), 40000), random_state=0)
    return o.reset_index(drop=True)

def load_forward_kalshi(data_dir):
    p = os.path.join(data_dir, "freebuff_runs/fs_parlay_forward_legs.parquet")
    f = pd.read_parquet(p)
    f["date"] = f["date"].astype(str).str[:10]
    f = f[(f["date"] < CUTOFF) & (f["price_source"].astype(str) == "kalshi_ask")]
    f["sport"] = f["sport"].map(norm_sport)
    f = f[f["sport"].isin(CORE)]
    f["ask"] = num(f["ask"]); f["hit"] = num(f["hit"])
    f = f[(f["ask"] >= 0.75) & (f["ask"] < 1.0) & f["hit"].isin([0, 1])].copy()
    o = pd.DataFrame(index=f.index)
    o["source"] = "fwd_kalshi_legs"; o["real_kalshi"] = 1
    o["sport"] = f["sport"].values; o["date"] = f["date"].values
    o["game"] = (f["sport"] + ":" + f["gid"].astype(str)).values
    o["player"] = (f["sport"] + ":" + f["player_key"].astype(str).str.lower()).values
    o["side"] = f["side"].astype(str).str.lower().values
    o["market_family"] = [market_family(None, m) for m in f["market"]]
    o["protected"] = 0
    o["ask"] = f["ask"].values; o["fair"] = num(f["fair"]).values
    o["model_p"] = num(f["f_p_model"]).values
    o["line"] = num(f["line"]).values
    o["hit"] = f["hit"].astype(int).values
    o["price_source"] = "kalshi_ask"
    o["ticker"] = None
    o["leg_key"] = (f["gid"].astype(str) + "|" + f["player_key"].astype(str) + "|" + f["market"].astype(str) + "|" +
                    f["side"].astype(str) + "|" + f["line"].astype(str)).values
    return o.reset_index(drop=True)

def load_legs_all(data_dir):
    p = os.path.join(data_dir, "loss_autopsy/legs_all.jsonl")
    l = pd.read_json(p, lines=True)
    l["date"] = pd.to_datetime(l["date"]).dt.strftime("%Y-%m-%d")
    l = l[l["date"] < CUTOFF]
    l["sport"] = l["sport"].map(norm_sport)
    l = l[l["sport"].isin(CORE)]
    l = l[l["result"].isin(["hit", "miss"])].copy()
    l["ask"] = num(l["ask"])
    l = l[(l["ask"] > 0.0) & (l["ask"] < 1.0)]
    parsed = [parse_ticker(t) for t in l["ticker"]]
    o = pd.DataFrame(index=l.index)
    o["source"] = "legs_all"; o["real_kalshi"] = 1
    o["sport"] = l["sport"].values; o["date"] = l["date"].values
    game = []
    for (series, d, g, subj), ev, sp, dt_ in zip(parsed, l["event_id"], l["sport"], l["date"]):
        if pd.notna(ev) and str(ev) not in ("", "nan"):
            game.append(f"{sp}:ev{ev}")
        elif g:
            game.append(f"{sp}:{g}")
        else:
            game.append(f"{sp}:{dt_}")
    o["game"] = game
    players = []
    for (series, d, g, subj), pl, sp in zip(parsed, l["player"], l["sport"]):
        if isinstance(pl, str) and pl.strip() and ":" not in pl and "@" not in pl:
            players.append(f"{sp}:" + pl.strip().lower())
        elif subj:
            players.append(f"{sp}:tk:" + subj.lower())
        else:
            players.append(None)
    o["player"] = players
    o["side"] = l["side"].astype(str).str.lower().values
    o["series"] = [x[0] for x in parsed]
    o["market_family"] = [market_family(a, b) for a, b in zip(o["series"], l["market"])]
    o["protected"] = l["market"].astype(str).str.upper().str.contains("PROT").astype(int).values
    o["ask"] = l["ask"].values
    o["fair"] = np.nan
    o["model_p"] = num(l["model_p"]).values
    o["cal_p"] = num(l["cal_p"]).values
    o["line"] = num(l["thr"]).values
    o["hit"] = (l["result"] == "hit").astype(int).values
    o["l5_min"] = num(l["l5_min"]).values
    o["season_min"] = num(l["season_min"]).values
    o["min_mean"] = num(l["season_min"]).values
    o["n_prior"] = num(l["n_prior"]).values
    o["prior_hit_rate"] = num(l["l10_side_rate"]).values
    o["stat_mean"] = num(l["l10_mean"]).values
    o["starter"] = num(l["starter"]).values
    inj = l["injury_at_entry"].astype(str).str.lower()
    o["injury_listed"] = np.where(l["injury_at_entry"].isna(), np.nan,
                                 (~inj.str.contains("not listed") & inj.str.contains("out|question|doubt|probab|day-to-day|gtd")).astype(float))
    o["lead_h"] = num(l["lead_h"]).values
    o["placed_in_game"] = num(l["placed_in_game"]).fillna(0).values
    o["spread_pre"] = num(l["spread"]).values
    o["price_source"] = "kalshi_ask"
    o["ticker"] = l["ticker"].values
    o["leg_key"] = (l["ticker"].astype(str) + "|" + o["side"].astype(str)).values
    return o.reset_index(drop=True)

def load_tickets(data_dir):
    p = os.path.join(data_dir, "claude_handoff/real_ticket_legs_export.csv")
    c = pd.read_csv(p)
    c = c[c["platform"].astype(str).str.lower() == "kalshi"].copy()
    parsed = [parse_ticker(t) for t in c["market_or_ticker"]]
    placed = pd.to_datetime(c["time_placed_utc"], utc=True, errors="coerce").dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    ev_date = pd.Series([x[1] for x in parsed], index=c.index)
    c["date"] = ev_date.fillna(placed)
    c = c[c["date"].notna() & (c["date"] < CUTOFF)]
    c["sport"] = c["sport"].map(norm_sport)
    c = c[c["sport"].isin(CORE)]
    c = c[c["leg_result"].isin(["hit", "miss"])].copy()
    parsed = [parse_ticker(t) for t in c["market_or_ticker"]]
    side = c["side"].astype(str).str.lower().replace({"more": "yes", "less": "no"})
    price = num(c["fill_price"])
    o = pd.DataFrame(index=c.index)
    o["source"] = "ticket_export"; o["real_kalshi"] = 1
    o["sport"] = c["sport"].values; o["date"] = c["date"].values
    o["game"] = [f"{sp}:{g}" if g else f"{sp}:{d}" for (s_, d_, g, subj), sp, d in zip(parsed, c["sport"], c["date"])]
    o["player"] = [f"{sp}:tk:{subj.lower()}" if subj else None for (s_, d_, g, subj), sp in zip(parsed, c["sport"])]
    o["side"] = side.values
    o["series"] = [x[0] for x in parsed]
    o["market_family"] = [market_family(a, b) for a, b in zip(o["series"], c["market_or_ticker"])]
    o["protected"] = ((c["is_protected"].astype(str).str.lower() == "yes") |
                      c["market_or_ticker"].astype(str).str.upper().str.contains("PROT")).astype(int).values
    o["ask"] = price.values
    o["fair"] = np.nan
    mp = num(c["model_prob"])
    notes = c["notes"].astype(str).str.lower()
    mp = mp.where(~notes.str.contains("market mid"))
    o["model_p"] = mp.values
    o["line"] = np.nan
    o["hit"] = (c["leg_result"] == "hit").astype(int).values
    o["price_source"] = "kalshi_fill"
    o["ticker"] = c["market_or_ticker"].values
    o["leg_key"] = (c["market_or_ticker"].astype(str) + "|" + o["side"].astype(str)).values
    o = o[o["ask"].notna() & (o["ask"] > 0) & (o["ask"] < 1)]
    return o.reset_index(drop=True)

# -----------------------------------------------------------------------------
# Feature engineering (strictly past-only)
# -----------------------------------------------------------------------------
def add_schedule_from_history(df):
    """Past-only rest days / back-to-back from each player's earlier appearances (strictly earlier dates)."""
    df["_d"] = pd.to_datetime(df["date"])
    rest = np.full(len(df), np.nan)
    ok = df["player"].notna().values
    sub = df.loc[ok, ["player", "_d"]].copy()
    sub["i"] = np.where(ok)[0]
    app = sub[["player", "_d"]].drop_duplicates().sort_values(["player", "_d"])
    app["prev"] = app.groupby("player")["_d"].shift(1)
    m = sub.merge(app, on=["player", "_d"], how="left")
    rest[m["i"].values] = (m["_d"] - m["prev"]).dt.days.values.astype(float)
    df["rest_from_hist"] = rest
    df.drop(columns=["_d"], inplace=True)
    return df

def add_past_bust_rates(df):
    """Strictly past-only expanding bust rates (high-prob legs, dates strictly earlier)."""
    df = df.sort_values(["date"], kind="mergesort").reset_index(drop=True)
    df["bust"] = 1 - df["hit"]
    hp = df["ask"] >= 0.75
    def expanding_prior(keys):
        g = df.loc[hp].groupby(keys + ["date"], dropna=False)["bust"].agg(["sum", "count"]).reset_index()
        g = g.sort_values(keys + ["date"])
        gg = g.groupby(keys, dropna=False)
        g["csum"] = gg["sum"].cumsum() - g["sum"]
        g["ccnt"] = gg["count"].cumsum() - g["count"]
        return g[keys + ["date", "csum", "ccnt"]]
    pk = df["player"].fillna("__none__")
    df["_pk"] = pk
    t = expanding_prior(["_pk"])
    m = df[["_pk", "date"]].merge(t, on=["_pk", "date"], how="left")
    df["pl_prior_n"] = m["ccnt"].values
    df["pl_prior_bust"] = np.where(m["ccnt"].values > 0, m["csum"].values / np.maximum(m["ccnt"].values, 1), np.nan)
    df["_pks"] = pk + "|" + df["side"].astype(str)
    t = expanding_prior(["_pks"])
    m = df[["_pks", "date"]].merge(t, on=["_pks", "date"], how="left")
    df["pl_side_prior_bust"] = np.where(m["ccnt"].values > 0, m["csum"].values / np.maximum(m["ccnt"].values, 1), np.nan)
    t = expanding_prior(["sport", "market_family", "side"])
    m = df[["sport", "market_family", "side", "date"]].merge(t, on=["sport", "market_family", "side", "date"], how="left")
    df["mkt_prior_bust"] = np.where(m["ccnt"].values > 0, m["csum"].values / np.maximum(m["ccnt"].values, 1), np.nan)
    df.drop(columns=["_pk", "_pks"], inplace=True)
    return df

def add_colisting(df):
    """Absent-regulars / vacated-usage proxy from co-listing; uses only games on strictly earlier dates."""
    sub = df[df["player"].notna()][["game", "date", "player"]].drop_duplicates(["game", "player"])
    usage = df.groupby("player")["min_mean"].mean()
    games = sub.groupby("game").agg(date=("date", "min")).reset_index().sort_values(["date", "game"])
    members = {g: set(s) for g, s in sub.groupby("game")["player"]}
    hist = {}          # player -> list of (date, frozenset)
    last_usage = {}
    recs = []
    for d, grp in games.groupby("date", sort=True):
        pending = []
        for g in grp["game"]:
            pset = members.get(g, set())
            absent = set()
            for p in pset:
                h = [s for (dd, s) in hist.get(p, []) if dd < d][-8:]
                if len(h) < 3:
                    continue
                cnt = {}
                for s in h:
                    for q in s:
                        if q != p:
                            cnt[q] = cnt.get(q, 0) + 1
                need = max(2, 0.6 * len(h))
                for q, c in cnt.items():
                    if c >= need and q not in pset:
                        absent.add(q)
            vals = [last_usage.get(q, np.nan) for q in absent]
            vac = float(np.nansum(vals)) if absent and np.isfinite(vals).any() else 0.0
            recs.append((g, len(pset), len(absent), vac))
            pending.append(pset)
        for pset in pending:
            for p in pset:
                hist.setdefault(p, []).append((d, frozenset(pset)))
                u = usage.get(p, np.nan)
                if u is not None and np.isfinite(u):
                    last_usage[p] = float(u)
    col = pd.DataFrame(recs, columns=["game", "lu_n_listed", "lu_n_absent_reg", "lu_vacated"])
    return df.merge(col, on="game", how="left")

BASE_NUM = ["ask", "fair", "ask_minus_fair", "model_p", "model_minus_ask", "cal_p", "line",
            "min_mean", "min_sd", "min_cv", "pct_min_low", "l5_min", "season_min", "role_shift_min", "toi_prior", "toi_trend",
            "usage_prior", "backup", "starter", "stat_mean", "stat_sd", "z_line", "prior_hit_rate", "prior_miss", "n_prior",
            "exp_margin_abs", "blowout_rate", "game_total", "pace", "spread_pre",
            "rest_days", "rest_from_hist", "b2b", "b2b_hist", "three_in_four", "travel", "lead_h", "placed_in_game",
            "injury_listed", "lu_n_listed", "lu_n_absent_reg", "lu_vacated",
            "pl_prior_n", "pl_prior_bust", "pl_side_prior_bust", "mkt_prior_bust", "side_no", "protected", "real_kalshi",
            "ask_logit", "mkt_bust"]
CATS = ["sport", "market_family", "ask_band", "side"]

def ask_band(a):
    a = np.asarray(a, float)
    return np.select([a < 0.75, a < 0.80, a < 0.85, a < 0.90, a < 0.95],
                     ["<0.75", "0.75-0.80", "0.80-0.85", "0.85-0.90", "0.90-0.95"], "0.95+")

def build_features(df):
    for c in BASE_NUM:
        if c not in df:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    df["side_no"] = (df["side"].astype(str).str.lower() == "no").astype(float)
    df["real_kalshi"] = df["real_kalshi"].astype(float)
    df["protected"] = df["protected"].astype(float)
    a = df["ask"].clip(0.01, 0.99)
    df["ask_logit"] = np.log(a / (1 - a))
    df["mkt_bust"] = 1 - df["ask"]
    df["ask_minus_fair"] = df["ask"] - df["fair"]
    df["model_minus_ask"] = df["model_p"] - df["ask"]
    df["min_cv"] = df["min_sd"] / df["min_mean"].replace(0, np.nan)
    df["role_shift_min"] = df["l5_min"] - df["season_min"]
    df["b2b_hist"] = np.where(df["rest_from_hist"].notna(), (df["rest_from_hist"] <= 1).astype(float), np.nan)
    df["ask_band"] = ask_band(df["ask"].values)
    for c in CATS:
        df[c] = df[c].astype(str)
    return df

def design_matrix(df, cat_levels):
    X = df[BASE_NUM].astype(np.float32).copy()
    for c in CATS:
        for lv in cat_levels[c]:
            X[f"{c}={lv}"] = (df[c] == lv).astype(np.float32)
    return X

# -----------------------------------------------------------------------------
# Models
# -----------------------------------------------------------------------------
class FocalResidualMLP:
    """Bust logit = market-implied logit(1-ask) + learned residual; focal loss."""
    def __init__(self, device, seed=0, hidden=(256, 128, 64), epochs=10, lr=1.5e-3, gamma=1.5, batch=4096, wd=1e-4):
        self.device = device; self.seed = seed; self.hidden = hidden; self.epochs = epochs
        self.lr = lr; self.gamma = gamma; self.batch = batch; self.wd = wd

    def _prep(self, X, fit=False):
        A = X.to_numpy(dtype=np.float32)
        A = np.where(np.isfinite(A), A, np.nan)
        if fit:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                self.med = np.nanmedian(A, axis=0)
            self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        M = (~np.isfinite(A)).astype(np.float32)
        A = np.where(np.isfinite(A), A, self.med)
        if fit:
            self.mu = A.mean(0); self.sd = A.std(0) + 1e-6
        A = np.clip((A - self.mu) / self.sd, -8, 8)
        return np.concatenate([A, M], 1).astype(np.float32)

    def fit(self, X, y, base_logit):
        import torch, torch.nn as nn
        torch.manual_seed(self.seed)
        A = self._prep(X, fit=True)
        dev = self.device
        dims = [A.shape[1]] + list(self.hidden)
        layers = []
        for i in range(len(dims) - 1):
            layers += [nn.Linear(dims[i], dims[i + 1]), nn.LayerNorm(dims[i + 1]), nn.SiLU(), nn.Dropout(0.15)]
        layers += [nn.Linear(dims[-1], 1)]
        net = nn.Sequential(*layers).to(dev)
        nn.init.zeros_(net[-1].weight); nn.init.zeros_(net[-1].bias)
        opt = torch.optim.AdamW(net.parameters(), lr=self.lr, weight_decay=self.wd)
        Xt = torch.from_numpy(A).to(dev)
        yt = torch.from_numpy(np.asarray(y, dtype=np.float32)).to(dev)
        bt = torch.from_numpy(np.asarray(base_logit, dtype=np.float32)).to(dev)
        n = len(A)
        steps = max(1, math.ceil(n / self.batch))
        sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=self.lr, total_steps=steps * self.epochs)
        g = torch.Generator(device="cpu"); g.manual_seed(self.seed)
        net.train()
        for ep in range(self.epochs):
            perm = torch.randperm(n, generator=g).to(dev)
            for s in range(steps):
                idx = perm[s * self.batch:(s + 1) * self.batch]
                z = bt[idx] + net(Xt[idx]).squeeze(1)
                p = torch.sigmoid(z)
                yy = yt[idx]
                bce = nn.functional.binary_cross_entropy_with_logits(z, yy, reduction="none")
                pt = p * yy + (1 - p) * (1 - yy)
                loss = ((1 - pt) ** self.gamma * bce).mean()
                opt.zero_grad(); loss.backward(); opt.step(); sched.step()
        self.net = net
        return self

    def predict(self, X, base_logit):
        import torch
        A = self._prep(X)
        self.net.eval()
        out = []
        with torch.no_grad():
            for s in range(0, len(A), 65536):
                Xt = torch.from_numpy(A[s:s + 65536]).to(self.device)
                bt = torch.from_numpy(np.asarray(base_logit[s:s + 65536], dtype=np.float32)).to(self.device)
                out.append(torch.sigmoid(bt + self.net(Xt).squeeze(1)).cpu().numpy())
        return np.concatenate(out) if out else np.zeros(0)

def base_logit_of(df):
    m = df["mkt_bust"].clip(0.01, 0.99).values.astype(np.float64)
    return np.log(m / (1 - m)).astype(np.float32)

def fit_predict_all(Xtr, ytr, btr, Xte, bte, device, gpu, smoke, seeds):
    preds = {}
    import xgboost as xgb
    dx = xgb.DMatrix(Xtr, label=ytr, base_margin=btr)
    dte = xgb.DMatrix(Xte, base_margin=bte)
    params = {"objective": "binary:logistic", "eval_metric": "logloss", "max_depth": 6, "eta": 0.05,
              "subsample": 0.8, "colsample_bytree": 0.8, "min_child_weight": 20, "lambda": 2.0,
              "tree_method": "hist", "device": "cuda" if gpu else "cpu", "seed": 7}
    bst = xgb.train(params, dx, num_boost_round=60 if smoke else 500)
    preds["xgb"] = bst.predict(dte)
    gain = bst.get_score(importance_type="total_gain")
    from catboost import CatBoostClassifier, Pool
    cb = CatBoostClassifier(iterations=80 if smoke else 700, depth=6, learning_rate=0.05, l2_leaf_reg=5.0,
                            loss_function="Logloss", task_type="GPU" if gpu else "CPU", devices="0",
                            random_seed=11, verbose=False, allow_writing_files=False)
    cb.fit(Pool(Xtr, label=ytr, baseline=btr))
    praw = cb.predict(Pool(Xte, baseline=bte), prediction_type="RawFormulaVal")
    preds["cat"] = 1 / (1 + np.exp(-np.asarray(praw, dtype=np.float64)))
    cb_imp = cb.get_feature_importance(type="PredictionValuesChange")
    mlp_p = []
    for sd in seeds:
        m = FocalResidualMLP(device, seed=sd, epochs=2 if smoke else 10)
        m.fit(Xtr, ytr, btr)
        mlp_p.append(m.predict(Xte, bte))
    preds["mlp"] = np.mean(mlp_p, 0)
    preds["ens"] = np.mean([preds["xgb"], preds["cat"], preds["mlp"]], 0)
    imp = {"xgb_total_gain": {k: float(v) for k, v in sorted(gain.items(), key=lambda kv: -kv[1])[:40]},
           "catboost_prediction_values_change": {k: float(v) for k, v in sorted(zip(Xtr.columns, cb_imp), key=lambda kv: -kv[1])[:40]}}
    return preds, imp

# -----------------------------------------------------------------------------
# Stats
# -----------------------------------------------------------------------------
def logloss(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))) if len(y) else float("nan")

def brier(y, p):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2)) if len(y) else float("nan")

def auc(y, s):
    y = np.asarray(y); s = np.asarray(s)
    n1 = y.sum(); n0 = len(y) - n1
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = pd.Series(s).rank().values
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))

def clustered_t(x, clusters):
    x = np.asarray(x, float); n = len(x)
    if n < 3:
        return float("nan"), 0
    mu = x.mean()
    e = pd.Series(x - mu).groupby(np.asarray(clusters)).sum().values
    G = len(e)
    if G < 2:
        return float("nan"), G
    var = (e ** 2).sum() / n ** 2 * G / (G - 1)
    return (float(mu / math.sqrt(var)) if var > 0 else float("nan")), G

def p_one_sided(t, df=None):
    from scipy import stats
    if t is None or not np.isfinite(t):
        return float("nan")
    if df is None or df < 1:
        return float(1 - stats.norm.cdf(t))
    return float(1 - stats.t.cdf(t, df))

def bh(pvals):
    p = np.asarray(pvals, float); q = np.full(len(p), np.nan)
    idx = np.where(np.isfinite(p))[0]
    if len(idx) == 0:
        return q
    order = idx[np.argsort(p[idx])]
    m = len(order); prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * m / rank)
        q[i] = prev
    return q

def pnl_of(sub):
    p = sub["ask"].values.astype(float)
    return sub["hit"].values.astype(float) - p - kalshi_fee(p)

def ev_stats(sub):
    if len(sub) == 0:
        return {"n": 0}
    p = sub["ask"].values.astype(float); hit = sub["hit"].values.astype(float)
    fee = kalshi_fee(p)
    pnl = hit - p - fee
    tg, gg = clustered_t(pnl, sub["game"].values)
    td, gd = clustered_t(pnl, sub["date"].values)
    ts = [t for t in (tg, td) if np.isfinite(t)]
    tmin = float(min(ts)) if ts else float("nan")
    dfree = max(1, min(gg, gd) - 1)
    return {"n": int(len(sub)), "wins": int(hit.sum()), "losses": int(len(sub) - hit.sum()),
            "hit_rate": float(hit.mean()), "mean_ask": float(p.mean()), "bust_rate": float(1 - hit.mean()),
            "ev_per_contract": float(pnl.mean()), "ev_per_dollar": float(pnl.sum() / (p + fee).sum()),
            "t_game": tg, "t_date": td, "t_min_cluster": tmin, "n_games": int(gg), "n_dates": int(gd),
            "p_one_sided": p_one_sided(tmin, dfree), "brier_market": brier(hit, p), "logloss_market": logloss(hit, p)}

def lift_test(base, kept, B=400):
    """EV lift of kept vs baseline with cluster bootstrap SE by game and by date."""
    out = {"ev_lift": float("nan")}
    if len(kept) == 0 or len(base) == 0:
        return out
    pb, pk = pnl_of(base), pnl_of(kept)
    lift = float(pk.mean() - pb.mean())
    out["ev_lift"] = lift
    rng = np.random.default_rng(0)
    for cl in ["game", "date"]:
        bcl = base[cl].values; kcl = kept[cl].values
        groups = pd.unique(bcl)
        bidx = pd.Series(np.arange(len(base))).groupby(bcl).apply(lambda s: s.values).to_dict()
        kidx = pd.Series(np.arange(len(kept))).groupby(kcl).apply(lambda s: s.values).to_dict()
        boots = []
        for _ in range(B):
            samp = rng.choice(groups, size=len(groups), replace=True)
            bi = np.concatenate([bidx[g] for g in samp])
            kk = [kidx[g] for g in samp if g in kidx]
            if not kk:
                continue
            ki = np.concatenate(kk)
            boots.append(pk[ki].mean() - pb[bi].mean())
        se = float(np.std(boots)) if len(boots) > 10 else float("nan")
        out[f"lift_t_{cl}"] = float(lift / se) if (np.isfinite(se) and se > 0) else float("nan")
    return out

# -----------------------------------------------------------------------------
# Pipeline
# -----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch06/data")
    ap.add_argument("--out-dir", default="/root/batch06/out")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cpu", action="store_true")
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    import torch
    gpu = (not args.cpu) and torch.cuda.is_available()
    device = torch.device("cuda" if gpu else "cpu")
    gpu_name = torch.cuda.get_device_name(0) if gpu else "cpu"
    log(f"{VERSION} start smoke={args.smoke} gpu={gpu} device={gpu_name} torch={torch.__version__}")
    if not gpu and not args.cpu:
        log("WARNING: CUDA not available")
    if gpu:
        x = torch.randn(2048, 2048, device=device); torch.cuda.synchronize()
        log("cuda matmul check", float((x @ x).sum()))
    assert "lightgbm" not in sys.modules

    inputs = {}
    for rel in ["freebuff_runs/fs_parlay_legs.parquet", "freebuff_runs/fs_parlay_forward_legs.parquet",
                "freebuff_runs/fs_nhl_dataset.parquet", "loss_autopsy/legs_all.jsonl", "claude_handoff/real_ticket_legs_export.csv"]:
        p = os.path.join(args.data_dir, rel)
        if os.path.exists(p):
            inputs[rel] = file_meta(p)
    script_sha = sha256(os.path.abspath(__file__))

    hist = load_hist(args.data_dir, args.smoke)
    fwdk = load_forward_kalshi(args.data_dir)
    la = load_legs_all(args.data_dir)
    tk = load_tickets(args.data_dir)
    log("loaded hist", len(hist), "fwd_kalshi", len(fwdk), "legs_all", len(la), "tickets", len(tk))

    la_dd = la.sort_values("date", kind="mergesort").drop_duplicates("leg_key", keep="first").copy()
    tk_dd = tk.sort_values("date", kind="mergesort").drop_duplicates("leg_key", keep="first").copy()
    fwdk_dd = fwdk.drop_duplicates("leg_key", keep="first").copy()
    real_train = pd.concat([la_dd, tk_dd, fwdk_dd], ignore_index=True, sort=False)
    real_train["_k"] = np.where(real_train["ticker"].notna(), real_train["leg_key"].astype(str),
                               "fwd|" + real_train["leg_key"].astype(str))
    real_train = real_train.drop_duplicates("_k", keep="first").drop(columns=["_k"])
    df = pd.concat([hist, real_train], ignore_index=True, sort=False)
    df = df[df["date"] < CUTOFF].reset_index(drop=True)
    assert (df["date"] < CUTOFF).all(), "holdout violation"
    date_ranges = {}
    for s, g in df.groupby("source"):
        date_ranges[s] = {"min": g["date"].min(), "max": g["date"].max(), "n": int(len(g))}
    for nm, g in [("legs_all_raw", la), ("ticket_export_raw", tk)]:
        date_ranges[nm] = {"min": g["date"].min(), "max": g["date"].max(), "n": int(len(g))}
    for k, v in date_ranges.items():
        assert v["max"] < CUTOFF, f"holdout violation in {k}"
    log("date ranges", json.dumps(date_ranges))

    t1 = time.time()
    df = add_schedule_from_history(df)
    df = add_past_bust_rates(df)
    df = add_colisting(df)
    df = build_features(df)
    df["bust"] = 1 - df["hit"]
    log("features built", round(time.time() - t1, 1), "s")
    hp = df[df["ask"] >= 0.75].copy().reset_index(drop=True)
    log("high-prob rows", len(hp), "real", int(hp["real_kalshi"].sum()))

    cat_levels = {c: sorted(hp[c].unique().tolist()) for c in CATS}
    feature_list = BASE_NUM + [f"{c}={lv}" for c in CATS for lv in cat_levels[c]]

    # ---------------- Stage A folds
    real_dates = sorted(hp.loc[hp["real_kalshi"] == 1, "date"].unique())
    pre_dates = [d for d in real_dates if d < FORWARD_START]
    nblocks = 2 if args.smoke else 5
    blocks = [list(b) for b in np.array_split(np.array(pre_dates), nblocks)] if pre_dates else []
    folds = []
    for i, b in enumerate(blocks):
        if len(b) == 0:
            continue
        folds.append({"name": f"wf{i+1}", "start": b[0], "end": b[-1], "kind": "wf"})
    folds.append({"name": "forward", "start": FORWARD_START, "end": "2026-12-26", "kind": "forward"})
    log("folds", json.dumps(folds))
    seeds = [0, 1] if args.smoke else [0, 1, 2, 3, 4]
    oos_parts = []; fold_reports = []; importances = {}
    for fd in folds:
        tr = hp[hp["date"] < fd["start"]]
        te = hp[(hp["date"] >= fd["start"]) & (hp["date"] <= fd["end"]) & (hp["real_kalshi"] == 1)]
        te_games = set(te["game"])
        tr = tr[~tr["game"].isin(te_games)]
        overlap = len(set(tr["game"]) & te_games)
        assert overlap == 0
        if len(te) == 0 or tr["bust"].nunique() < 2:
            log("skip fold", fd, len(tr), len(te)); continue
        Xtr = design_matrix(tr, cat_levels); Xte = design_matrix(te, cat_levels)
        t1 = time.time()
        preds, imp = fit_predict_all(Xtr, tr["bust"].values, base_logit_of(tr), Xte, base_logit_of(te), device, gpu, args.smoke, seeds)
        part = te[["source", "sport", "date", "game", "player", "side", "market_family", "protected", "ask", "ask_band",
                   "hit", "bust", "leg_key", "ticker", "real_kalshi", "model_p"]].copy()
        part["fold"] = fd["name"]; part["kind"] = fd["kind"]
        for k, v in preds.items():
            part["p_" + k] = np.asarray(v, float)
        part["p_market"] = te["mkt_bust"].values
        oos_parts.append(part)
        importances[fd["name"]] = imp
        fr = {"fold": fd["name"], "kind": fd["kind"], "test_start": fd["start"], "test_end": fd["end"],
              "train_n": int(len(tr)), "train_real_n": int(tr["real_kalshi"].sum()), "test_n": int(len(te)),
              "game_overlap": overlap, "train_max_date": str(tr["date"].max()), "secs": round(time.time() - t1, 1)}
        for k in ["market", "xgb", "cat", "mlp", "ens"]:
            col = "p_market" if k == "market" else "p_" + k
            fr[f"{k}_logloss"] = logloss(part["bust"], part[col]); fr[f"{k}_brier"] = brier(part["bust"], part[col])
            fr[f"{k}_auc"] = auc(part["bust"], part[col])
        fold_reports.append(fr)
        log("fold", json.dumps(fr))
    oos = pd.concat(oos_parts, ignore_index=True)
    oos.to_parquet(os.path.join(args.out_dir, "stage_a_oos_predictions.parquet"), index=False)

    def slice_metrics(part):
        r = {"n": int(len(part)), "bust_rate": float(part["bust"].mean()) if len(part) else float("nan")}
        for k in ["market", "xgb", "cat", "mlp", "ens"]:
            col = "p_market" if k == "market" else "p_" + k
            if len(part):
                r[f"{k}_logloss"] = logloss(part["bust"], part[col]); r[f"{k}_brier"] = brier(part["bust"], part[col])
                r[f"{k}_auc"] = auc(part["bust"], part[col])
        return r
    stage_a = {"folds": fold_reports, "slices": {}}
    for kind in ["wf", "forward", "all"]:
        pk = oos if kind == "all" else oos[oos["kind"] == kind]
        stage_a["slices"][kind] = {
            "all_real_highprob": slice_metrics(pk),
            "protected_or_ask85": slice_metrics(pk[(pk["protected"] == 1) | (pk["ask"] >= 0.85)]),
            "protected": slice_metrics(pk[pk["protected"] == 1]),
            "by_sport": {sp: slice_metrics(g) for sp, g in pk.groupby("sport")},
            "by_ask_band": {b: slice_metrics(g) for b, g in pk.groupby("ask_band")},
            "by_side": {s: slice_metrics(g) for s, g in pk.groupby("side")},
        }

    # ---------------- Stage B
    pred_cols = ["p_xgb", "p_cat", "p_mlp", "p_ens", "fold", "kind"]
    oos_key = oos[oos["leg_key"].notna()].copy()
    oos_key["jk"] = oos_key["source"] + "|" + oos_key["leg_key"].astype(str)
    oos_key = oos_key.drop_duplicates("jk")
    evals = {}
    for nm, src in [("legs_all", la_dd), ("ticket_export", tk_dd)]:
        s = src.copy()
        s["jk"] = s["source"] + "|" + s["leg_key"].astype(str)
        s = s.merge(oos_key[["jk"] + pred_cols], on="jk", how="left")
        evals[nm] = s
    la_raw_prot = la[(la["protected"] == 1)]
    baseline_check = {"legs_all_protected_raw_n": int(len(la_raw_prot)),
                      "legs_all_protected_raw_hit": float(la_raw_prot["hit"].mean()),
                      "legs_all_protected_raw_mean_ask": float(la_raw_prot["ask"].mean())}
    log("baseline check", json.dumps(baseline_check))

    stage_b = {"baseline_check": baseline_check, "sources": {}}
    candidates = []
    B = 100 if args.smoke else 400
    for nm, s in evals.items():
        s_all = s[s["p_ens"].notna()].copy().reset_index(drop=True)
        s_all["bust"] = 1 - s_all["hit"]
        res = {"rows_dedup": int(len(s)), "rows_with_oos_pred": int(len(s_all)),
               "rows_highprob_with_oos_pred": int((s_all["ask"] >= 0.75).sum()), "slices": {}}
        slices = {
            "highprob_ask75": s_all["ask"] >= 0.75,
            "protected_or_ask85": (s_all["ask"] >= 0.75) & ((s_all["protected"] == 1) | (s_all["ask"] >= 0.85)),
            "protected": s_all["protected"] == 1,
        }
        for sl, mask in slices.items():
            base_all = s_all[mask]
            sres = {"baseline_all_oos": ev_stats(base_all), "rules": {}}
            for frac in DROP_FRACS:
                kept_parts = []; base_parts = []; thr_log = {}
                for fd in folds:
                    cur = base_all[base_all["fold"] == fd["name"]]
                    if len(cur) == 0:
                        continue
                    earlier = base_all[base_all["date"] < fd["start"]]
                    if len(earlier) >= 30:
                        thr = float(np.quantile(earlier["p_ens"].values, 1 - frac)); src_thr = "earlier_oos_real_legs"
                    else:
                        # fall back to earlier OOS predictions of ALL real high-prob legs in this source's scored set
                        earlier2 = s_all[(s_all["date"] < fd["start"]) & (s_all["ask"] >= 0.75)]
                        if len(earlier2) >= 30:
                            thr = float(np.quantile(earlier2["p_ens"].values, 1 - frac)); src_thr = "earlier_oos_all_highprob"
                        else:
                            thr = None; src_thr = "none_skipped"
                    thr_log[fd["name"]] = {"threshold": thr, "source": src_thr, "n_earlier": int(len(earlier))}
                    if thr is None:
                        continue
                    base_parts.append(cur)
                    kept_parts.append(cur[cur["p_ens"] < thr])
                if not kept_parts:
                    continue
                base = pd.concat(base_parts); kept = pd.concat(kept_parts)
                rr = {"thresholds": thr_log, "baseline": ev_stats(base), "kept": ev_stats(kept),
                      "dropped_n": int(len(base) - len(kept))}
                if len(kept):
                    rr["hit_rate_lift_pp"] = float(100 * (kept["hit"].mean() - base["hit"].mean()))
                    rr["bust_rate_reduction_pp"] = float(100 * ((1 - base["hit"].mean()) - (1 - kept["hit"].mean())))
                    rr["brier_market_kept"] = brier(kept["hit"], kept["ask"]); rr["brier_market_base"] = brier(base["hit"], base["ask"])
                    rr["logloss_market_kept"] = logloss(kept["hit"], kept["ask"]); rr["logloss_market_base"] = logloss(base["hit"], base["ask"])
                    rr["brier_improvement"] = rr["brier_market_base"] - rr["brier_market_kept"]
                    rr["logloss_improvement"] = rr["logloss_market_base"] - rr["logloss_market_kept"]
                rr.update(lift_test(base, kept, B=B))
                kw = kept[kept["kind"] == "wf"]; kf = kept[kept["kind"] == "forward"]
                rr["kept_wf"] = ev_stats(kw); rr["kept_forward"] = ev_stats(kf)
                rr["baseline_forward"] = ev_stats(base[base["kind"] == "forward"])
                drop = base.loc[base.index.difference(kept.index)]
                rr["dropped_bust_rate"] = float(1 - drop["hit"].mean()) if len(drop) else float("nan")
                rr["dropped_mean_ask"] = float(drop["ask"].mean()) if len(drop) else float("nan")
                sres["rules"][f"drop_top_{int(round(frac*100))}pct"] = rr
                candidates.append({"source": nm, "slice": sl, "rule": f"drop_top_{int(round(frac*100))}pct",
                                   "sports": sorted(kept["sport"].unique().tolist()) if len(kept) else [],
                                   "ncaab_only": bool(len(kept) and set(kept["sport"].unique()) == {"NCAAB"}),
                                   "wf": rr["kept_wf"], "forward": rr["kept_forward"], "kept": rr["kept"],
                                   "hit_rate_lift_pp": rr.get("hit_rate_lift_pp")})
            res["slices"][sl] = sres
        d = s_all[s_all["ask"] >= 0.75]
        res["bust_table_by_sport"] = {sp: {"n": int(len(g)), "hit": float(g["hit"].mean()), "ask": float(g["ask"].mean()),
                                           "mean_pred_bust": float(g["p_ens"].mean())} for sp, g in d.groupby("sport")}
        res["bust_table_by_band"] = {str(b): {"n": int(len(g)), "hit": float(g["hit"].mean()), "ask": float(g["ask"].mean())}
                                     for b, g in d.groupby(ask_band(d["ask"].values))}
        res["bust_table_by_side"] = {sd: {"n": int(len(g)), "hit": float(g["hit"].mean()), "ask": float(g["ask"].mean())}
                                     for sd, g in d.groupby("side")}
        res["bust_table_protected"] = {str(int(pv)): {"n": int(len(g)), "hit": float(g["hit"].mean()), "ask": float(g["ask"].mean())}
                                       for pv, g in d.groupby("protected")}
        stage_b["sources"][nm] = res
        s_all.to_parquet(os.path.join(args.out_dir, f"stage_b_{nm}_scored.parquet"), index=False)
        log("stage B done", nm, len(s_all))

    # ---------------- bust drivers
    drivers = {}
    try:
        tr = hp[hp["date"] < FORWARD_START]
        te = hp[(hp["date"] >= FORWARD_START) & (hp["real_kalshi"] == 1)]
        tr = tr[~tr["game"].isin(set(te["game"]))]
        if len(te) > 50:
            Xtr = design_matrix(tr, cat_levels); Xte = design_matrix(te, cat_levels)
            import xgboost as xgb
            params = {"objective": "binary:logistic", "max_depth": 6, "eta": 0.05, "subsample": 0.8, "colsample_bytree": 0.8,
                      "min_child_weight": 20, "lambda": 2.0, "tree_method": "hist", "device": "cuda" if gpu else "cpu", "seed": 7}
            bst = xgb.train(params, xgb.DMatrix(Xtr, label=tr["bust"].values, base_margin=base_logit_of(tr)),
                            num_boost_round=60 if args.smoke else 500)
            bte = base_logit_of(te)
            base_ll = logloss(te["bust"], bst.predict(xgb.DMatrix(Xte, base_margin=bte)))
            rng = np.random.default_rng(1)
            perm = {}
            reps = 2 if args.smoke else 5
            for col in Xte.columns:
                incs = []
                for _ in range(reps):
                    Xp = Xte.copy(); Xp[col] = rng.permutation(Xp[col].values)
                    incs.append(logloss(te["bust"], bst.predict(xgb.DMatrix(Xp, base_margin=bte))) - base_ll)
                perm[col] = float(np.mean(incs))
            perm = dict(sorted(perm.items(), key=lambda kv: -kv[1]))
            fam = {"minutes_injury_usage": ["min_mean", "min_sd", "min_cv", "pct_min_low", "l5_min", "season_min", "toi_prior",
                                            "usage_prior", "backup", "injury_listed", "lu_n_listed", "lu_n_absent_reg", "lu_vacated", "n_prior"],
                   "blowout_script": ["exp_margin_abs", "blowout_rate", "game_total", "pace", "spread_pre"],
                   "role_change": ["role_shift_min", "toi_trend", "starter", "stat_mean", "stat_sd", "z_line"],
                   "schedule_rest": ["rest_days", "rest_from_hist", "b2b", "b2b_hist", "three_in_four", "travel", "lead_h", "placed_in_game"],
                   "market_structure": ["ask", "fair", "ask_minus_fair", "model_p", "model_minus_ask", "cal_p", "line", "side_no",
                                        "protected", "ask_logit", "mkt_bust", "real_kalshi"],
                   "player_history_bust": ["pl_prior_n", "pl_prior_bust", "pl_side_prior_bust", "mkt_prior_bust", "prior_hit_rate", "prior_miss"]}
            fam_gain = {f: 0.0 for f in fam}; fam_gain["sport_market"] = 0.0
            for k, v in perm.items():
                placed = False
                for f, cols in fam.items():
                    if k in cols:
                        fam_gain[f] += v; placed = True; break
                if placed:
                    continue
                if k.startswith("sport=") or k.startswith("market_family="):
                    fam_gain["sport_market"] += v
                elif k.startswith("ask_band=") or k.startswith("side="):
                    fam_gain["market_structure"] += v
            busts = te[te["bust"] == 1]; hits = te[te["bust"] == 0]
            contrast = {}
            for c in BASE_NUM:
                if te[c].notna().sum() > 30:
                    contrast[c] = {"bust_mean": float(busts[c].mean()) if busts[c].notna().any() else None,
                                   "hit_mean": float(hits[c].mean()) if hits[c].notna().any() else None,
                                   "coverage": float(te[c].notna().mean())}
            # protected-leg bust contrast
            prot = te[te["protected"] == 1]
            drivers = {"forward_real_n": int(len(te)), "forward_real_busts": int(te["bust"].sum()),
                       "forward_protected_n": int(len(prot)), "forward_protected_busts": int(prot["bust"].sum()),
                       "base_logloss": base_ll,
                       "permutation_logloss_increase": dict(list(perm.items())[:40]), "family_gain": fam_gain,
                       "bust_vs_hit_feature_means": contrast}
    except Exception as e:
        drivers = {"error": repr(e), "trace": traceback.format_exc()[-2000:]}
    log("drivers done")

    # ---------------- Stage C gate
    m_tests = max(1, len(candidates))
    pvals = [(c["forward"].get("p_one_sided", float("nan")) if c["forward"].get("n", 0) else float("nan")) for c in candidates]
    qvals = bh(pvals)
    gate_rows = []
    for c, pv, qv in zip(candidates, pvals, qvals):
        f, w = c["forward"], c["wf"]
        bonf = min(1.0, pv * m_tests) if np.isfinite(pv) else float("nan")
        ft = f.get("t_min_cluster", float("nan")); wt = w.get("t_min_cluster", float("nan"))
        checks = {
            "forward_n>=50": f.get("n", 0) >= GATE["forward_n_min"],
            "forward_wins>=3": f.get("wins", 0) >= 3,
            "forward_losses>=3": f.get("losses", 0) >= 3,
            "wf_min_cluster_t>=2.0": bool(np.isfinite(wt) and wt >= 2.0),
            "forward_min_cluster_t>=3.0": bool(np.isfinite(ft) and ft >= 3.0),
            "bonferroni_p<0.05": bool(np.isfinite(bonf) and bonf < 0.05),
            "bh_q<0.05": bool(np.isfinite(qv) and qv < 0.05),
            "positive_ev_after_fee": f.get("ev_per_contract", -1) > 0,
            "real_market_asks_only": True,
            "not_ncaab_only": not c["ncaab_only"],
        }
        if all(checks.values()):
            status = "PROMOTE"
        elif f.get("n", 0) >= 20 and f.get("ev_per_contract", -1) > 0 and not c["ncaab_only"]:
            status = "SHADOW"
        else:
            status = "REJECT"
        gate_rows.append({"source": c["source"], "slice": c["slice"], "rule": c["rule"], "status": status, "checks": checks,
                          "forward_n": f.get("n", 0), "forward_wins": f.get("wins", 0), "forward_losses": f.get("losses", 0),
                          "forward_hit": f.get("hit_rate"), "forward_ev_per_contract": f.get("ev_per_contract"),
                          "forward_t_min": ft, "wf_n": w.get("n", 0), "wf_ev_per_contract": w.get("ev_per_contract"),
                          "wf_t_min": wt, "p_one_sided": pv, "bonferroni_p": bonf,
                          "bh_q": float(qv) if np.isfinite(qv) else None,
                          "hit_rate_lift_pp": c.get("hit_rate_lift_pp"), "sports": c["sports"]})
    stage_c = {"gate": GATE, "n_tests_bonferroni": m_tests,
               "promote": sum(r["status"] == "PROMOTE" for r in gate_rows),
               "shadow": sum(r["status"] == "SHADOW" for r in gate_rows),
               "reject": sum(r["status"] == "REJECT" for r in gate_rows), "candidates": gate_rows}

    report = {
        "version": VERSION, "smoke": args.smoke, "script_sha256": script_sha, "inputs": inputs,
        "gpu": gpu_name, "cuda_used": bool(gpu), "cutoff_exclusive": CUTOFF, "date_ranges": date_ranges,
        "forward_window": [FORWARD_START, "2026-12-26"], "feature_list": feature_list,
        "excluded_leakage_columns": ["minutes", "actual", "game_margin_abs", "team_margin", "margin", "dnp", "dnp_reason",
                                     "final", "closing_market_price", "result", "kalshi_outcome", "ticket_won", "ticket_pnl"],
        "models": {"xgb": "xgboost hist device=cuda, market-logit base_margin residual", "catboost": "CatBoost GPU, baseline=market logit",
                   "mlp": f"PyTorch focal residual MLP seeds={seeds}, base=logit(1-ask)", "ensemble": "mean(xgb, cat, mlp)"},
        "stage_a": stage_a, "stage_b": stage_b, "bust_drivers": drivers, "stage_c": stage_c,
        "feature_importance_by_fold": importances, "runtime_secs": round(time.time() - T0, 1),
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
    }
    def clean(o):
        if isinstance(o, dict):
            return {str(k): clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if isinstance(o, (np.floating, float)):
            return float(o) if np.isfinite(o) else None
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.bool_,)):
            return bool(o)
        return o
    jp = os.path.join(args.out_dir, "batch06_bust_risk_report.json")
    with open(jp, "w") as f:
        json.dump(clean(report), f, indent=1, default=str)
    write_md(clean(report), os.path.join(args.out_dir, "batch06_bust_risk_report.md"))
    log("DONE", jp)

def fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        if not np.isfinite(x):
            return "NA"
    except Exception:
        return str(x)
    return f"{x:.{nd}f}"

def write_md(r, path):
    L = []
    L.append(f"# Runpod GPU Batch 06 — High-Probability Bust-Risk & Protected-Leg Failure Model ({r['version']})")
    L.append("")
    L.append(f"- version: `{r['version']}`  smoke: {r['smoke']}  GPU: {r['gpu']} (CUDA used: {r['cuda_used']})")
    L.append(f"- script SHA-256: `{r['script_sha256']}`")
    L.append(f"- holdout rule: all inputs filtered to date < {r['cutoff_exclusive']}; forward window {r['forward_window'][0]}..{r['forward_window'][1]}")
    L.append("- input files:")
    for k, v in r["inputs"].items():
        L.append(f"  - `{k}`: {v['bytes']} bytes, mtime {v['mtime_utc']}, sha256 `{v['sha256'][:16]}`")
    L.append("- date ranges (min .. max, n):")
    for k, v in r["date_ranges"].items():
        L.append(f"  - {k}: {v['min']} .. {v['max']} (n={v['n']})")
    L.append(f"- models: {json.dumps(r['models'])}")
    L.append(f"- features ({len(r['feature_list'])}): " + ", ".join(r["feature_list"]))
    L.append("- excluded leakage columns: " + ", ".join(r["excluded_leakage_columns"]))
    L.append("")
    L.append("## Stage A — walk-forward bust-risk classifier (real Kalshi OOS legs)")
    L.append("")
    L.append("| fold | kind | test window | train n (real) | test n | game overlap | market LL | ens LL | market Brier | ens Brier | market AUC | ens AUC | xgb AUC | cat AUC | mlp AUC |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for f in r["stage_a"]["folds"]:
        L.append(f"| {f['fold']} | {f['kind']} | {f['test_start']}..{f['test_end']} | {f['train_n']} ({f['train_real_n']}) | {f['test_n']} | {f['game_overlap']} | "
                 f"{fmt(f['market_logloss'])} | {fmt(f['ens_logloss'])} | {fmt(f['market_brier'])} | {fmt(f['ens_brier'])} | {fmt(f['market_auc'],3)} | {fmt(f['ens_auc'],3)} | "
                 f"{fmt(f['xgb_auc'],3)} | {fmt(f['cat_auc'],3)} | {fmt(f['mlp_auc'],3)} |")
    L.append("")
    for kind, sl in r["stage_a"]["slices"].items():
        L.append(f"### {kind}")
        for nm in ["all_real_highprob", "protected_or_ask85", "protected"]:
            m = sl[nm]
            L.append(f"- {nm}: n={m['n']} bust_rate={fmt(m.get('bust_rate'))} market LL={fmt(m.get('market_logloss'))} ens LL={fmt(m.get('ens_logloss'))} "
                     f"market Brier={fmt(m.get('market_brier'))} ens Brier={fmt(m.get('ens_brier'))} ens AUC={fmt(m.get('ens_auc'),3)}")
        L.append("- by sport: " + "; ".join(f"{sp}: n={m['n']} ens AUC={fmt(m.get('ens_auc'),3)} ens LL={fmt(m.get('ens_logloss'))} mkt LL={fmt(m.get('market_logloss'))}" for sp, m in sl["by_sport"].items()))
        L.append("- by ask band: " + "; ".join(f"{b}: n={m['n']} bust={fmt(m.get('bust_rate'),3)} ens AUC={fmt(m.get('ens_auc'),3)}" for b, m in sorted(sl["by_ask_band"].items())))
        L.append("- by side: " + "; ".join(f"{b}: n={m['n']} bust={fmt(m.get('bust_rate'),3)} ens AUC={fmt(m.get('ens_auc'),3)}" for b, m in sl["by_side"].items()))
        L.append("")
    L.append("## Stage B — real-Kalshi bust-veto & EV counterfactual (dedup per source by ticker+side, Kalshi fee 0.07*P*(1-P))")
    bc = r["stage_b"]["baseline_check"]
    L.append(f"- Baseline check, legs_all Protected raw: n={bc['legs_all_protected_raw_n']} hit={fmt(bc['legs_all_protected_raw_hit'])} mean ask={fmt(bc['legs_all_protected_raw_mean_ask'])}")
    for src, res in r["stage_b"]["sources"].items():
        L.append("")
        L.append(f"### Source: {src} (dedup rows {res['rows_dedup']}, with OOS prediction {res['rows_with_oos_pred']})")
        L.append("- by sport: " + "; ".join(f"{k}: n={v['n']} hit={fmt(v['hit'],3)} ask={fmt(v['ask'],3)}" for k, v in res["bust_table_by_sport"].items()))
        L.append("- by band: " + "; ".join(f"{k}: n={v['n']} hit={fmt(v['hit'],3)} ask={fmt(v['ask'],3)}" for k, v in sorted(res["bust_table_by_band"].items())))
        L.append("- by side: " + "; ".join(f"{k}: n={v['n']} hit={fmt(v['hit'],3)} ask={fmt(v['ask'],3)}" for k, v in res["bust_table_by_side"].items()))
        L.append("- protected flag: " + "; ".join(f"{k}: n={v['n']} hit={fmt(v['hit'],3)} ask={fmt(v['ask'],3)}" for k, v in res["bust_table_protected"].items()))
        for sl, sres in res["slices"].items():
            b = sres["baseline_all_oos"]
            L.append("")
            L.append(f"#### slice {sl}: baseline n={b.get('n')} hit={fmt(b.get('hit_rate'))} ask={fmt(b.get('mean_ask'))} EV/contract={fmt(b.get('ev_per_contract'))}")
            L.append("| rule | base n | base hit | kept n | kept hit | hit lift pp | dropped bust rate | kept EV/contract | base EV/contract | EV lift | lift t(game) | lift t(date) | kept t_min | fwd kept n | fwd kept hit | fwd kept EV | fwd t_min |")
            L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
            for rule, rr in sres["rules"].items():
                k, bb, kf = rr["kept"], rr["baseline"], rr["kept_forward"]
                L.append(f"| {rule} | {bb.get('n')} | {fmt(bb.get('hit_rate'))} | {k.get('n')} | {fmt(k.get('hit_rate'))} | {fmt(rr.get('hit_rate_lift_pp'),2)} | "
                         f"{fmt(rr.get('dropped_bust_rate'),3)} | {fmt(k.get('ev_per_contract'))} | {fmt(bb.get('ev_per_contract'))} | {fmt(rr.get('ev_lift'))} | "
                         f"{fmt(rr.get('lift_t_game'),2)} | {fmt(rr.get('lift_t_date'),2)} | {fmt(k.get('t_min_cluster'),2)} | {kf.get('n')} | {fmt(kf.get('hit_rate'))} | "
                         f"{fmt(kf.get('ev_per_contract'))} | {fmt(kf.get('t_min_cluster'),2)} |")
    L.append("")
    L.append("## Bust drivers (permutation log-loss increase on real Kalshi forward legs)")
    d = r["bust_drivers"]
    if "error" in d:
        L.append(f"- error: {d['error']}")
    elif d:
        L.append(f"- forward real n={d['forward_real_n']} busts={d['forward_real_busts']} protected n={d['forward_protected_n']} base LL={fmt(d['base_logloss'])}")
        L.append("- family gain: " + "; ".join(f"{k}: {fmt(v,5)}" for k, v in sorted(d["family_gain"].items(), key=lambda kv: -kv[1])))
        L.append("- top features: " + "; ".join(f"{k}: {fmt(v,5)}" for k, v in list(d["permutation_logloss_increase"].items())[:20]))
    L.append("")
    L.append("## Stage C — hardened promotion gate")
    g = r["stage_c"]
    L.append(f"- gate: {json.dumps(g['gate'])}")
    L.append(f"- PROMOTE {g['promote']} / SHADOW {g['shadow']} / REJECT {g['reject']} (Bonferroni over {g['n_tests_bonferroni']} tests)")
    L.append("")
    L.append("| source | slice | rule | status | fwd n | fwd W/L | fwd hit | fwd EV | fwd t_min | wf n | wf EV | wf t_min | bonf p | BH q | hit lift pp |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for c in g["candidates"]:
        L.append(f"| {c['source']} | {c['slice']} | {c['rule']} | {c['status']} | {c['forward_n']} | {c['forward_wins']}/{c['forward_losses']} | {fmt(c['forward_hit'])} | "
                 f"{fmt(c['forward_ev_per_contract'])} | {fmt(c['forward_t_min'],2)} | {c['wf_n']} | {fmt(c['wf_ev_per_contract'])} | {fmt(c['wf_t_min'],2)} | "
                 f"{fmt(c['bonferroni_p'])} | {fmt(c['bh_q'])} | {fmt(c['hit_rate_lift_pp'],2)} |")
    L.append("")
    L.append(f"runtime_secs: {r['runtime_secs']}")
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")

if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
