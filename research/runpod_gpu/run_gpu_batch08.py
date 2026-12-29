#!/usr/bin/env python3
"""Runpod GPU Batch 08 (batch08_v1): Why actual Protected (*PROT) Kalshi legs lose money,
whether pregame models can predict the CAUSE of a bust, and whether replacing Protected legs
with safer alternatives that existed pregame helps (leg level + 2M+ trial correlated parlay MC).

Research / paper-only. Core 6 sports (NBA, NFL, NHL, NCAAF, MLB; NCAAB shadow-only).
Every input is filtered and asserted to date < 2026-12-27. Safe exported inputs only. No LightGBM.
Postgame outcomes (DNP, minutes, margins, actual stats) are used ONLY as diagnostic labels.
"""
import argparse, hashlib, json, math, os, re, sys, time, traceback, warnings, datetime as dt
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

VERSION = "batch08_v1"
CUTOFF = "2026-12-27"
CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
MAIN = ["NBA", "NFL", "NHL", "NCAAF", "MLB"]
SPORT_MAP = {"nba": "NBA", "nfl": "NFL", "nhl": "NHL", "cbb": "NCAAB", "ncaab": "NCAAB", "ncaamb": "NCAAB",
             "ncaaf": "NCAAF", "cfb": "NCAAF", "mlb": "MLB"}
FORWARD_START = "2026-12-18"
DROP_FRACS = [0.05, 0.10, 0.15, 0.20, 0.30, 0.40]
SIM_PRICE_BAND = 0.04
GATE = {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_cluster_t_min": 2.0,
        "forward_cluster_t_min": 3.0, "bonferroni_p_max": 0.05, "bh_q_max": 0.05,
        "positive_ev_after_kalshi_fee": True, "real_market_asks_only": True, "ncaab_never_promote": True}
CAUSES = ["hit", "dnp", "reduced_minutes", "blowout", "normal_shortfall"]
BLOWOUT = {"NBA": 20.0, "NCAAB": 20.0, "NFL": 17.0, "NCAAF": 21.0, "NHL": 4.0, "MLB": 6.0}
T0 = time.time()

def log(*a):
    print(f"[{time.strftime('%H:%M:%S')} +{time.time()-T0:7.1f}s]", *a, flush=True)

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def file_meta(path):
    st = os.stat(path)
    return {"bytes": st.st_size, "mtime_utc": dt.datetime.fromtimestamp(st.st_mtime, dt.timezone.utc).isoformat(),
            "sha256": sha256(path)}

def kalshi_fee(p):
    p = np.asarray(p, float)
    return 0.07 * p * (1.0 - p)

def num(s):
    return pd.to_numeric(s, errors="coerce")

def norm_sport(s):
    return SPORT_MAP.get(str(s).strip().lower(), str(s).strip().upper())

MON = {m: i for i, m in enumerate(["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"], 1)}
TICK_RE = re.compile(r"^(KX[A-Z0-9]+)-(\d{2})([A-Z]{3})(\d{2})([A-Z0-9]*)(?:-(.*))?$")

def parse_ticker(t):
    """(series, event_date, game_code, subject, thr) from a Kalshi market ticker."""
    if not isinstance(t, str):
        return None, None, None, None, None
    m = TICK_RE.match(t.strip())
    if not m:
        return (t.split("-")[0] if t.startswith("KX") else None), None, None, None, None
    series, yy, mon, dd, game, rest = m.groups()
    date = None
    if mon in MON:
        try:
            date = f"20{yy}-{MON[mon]:02d}-{int(dd):02d}"
        except Exception:
            date = None
    subj, thr = None, None
    if rest:
        parts = rest.split("-")
        if len(parts) >= 2:
            subj = parts[0]
            try:
                thr = float(parts[-1])
            except Exception:
                thr = None
        elif not series.endswith(("SPREAD", "GAME", "TOTAL")):
            subj = parts[0]
    return series, date, (yy + mon + dd + game) if game else None, subj, thr

def market_family(series, market=None):
    s = ((series or "") + "|" + (str(market) if market is not None else "")).upper()
    if "SPREAD" in s: return "spread"
    if "TEAMTOTAL" in s: return "team_total"
    if "TOTAL" in s: return "total"
    if "GAME" in s or "MONEYLINE" in s or s.endswith("|GAME"): return "moneyline"
    if "3PT" in s or "TPM" in s or "THREE" in s: return "threes"
    if "REB" in s: return "reb"
    if "AST" in s: return "ast"
    if "PRA" in s: return "pra"
    if "GOAL" in s: return "goals"
    if "PTS" in s or "POINT" in s: return "pts"
    if "RECYDS" in s or "RECEPTION_YDS" in s: return "recyds"
    if "REC" in s: return "rec"
    if "RSH" in s or "RUSH" in s: return "rush"
    if "PASS" in s: return "pass"
    if "TD" in s: return "td"
    if "SHOT" in s or "SOG" in s: return "sog"
    if "STL" in s: return "stl"
    if "BLK" in s: return "blk"
    return "other"

def ask_band(a):
    a = np.asarray(a, float)
    return np.select([a < 0.60, a < 0.70, a < 0.75, a < 0.80, a < 0.85, a < 0.90, a < 0.95],
                     ["lt0.60", "0.60-0.70", "0.70-0.75", "0.75-0.80", "0.80-0.85", "0.85-0.90", "0.90-0.95"], "0.95+")

def norm_name(s):
    if not isinstance(s, str):
        return None
    s = s.strip()
    if "," in s:
        a, b = [x.strip() for x in s.split(",", 1)]
        s = b + " " + a
    s = re.sub(r"[^a-z ]", "", s.lower())
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return re.sub(r"\s+", " ", s).strip() or None

# -----------------------------------------------------------------------------
# Real Kalshi leg universe (graded exports) + alternative pool
# -----------------------------------------------------------------------------
def _tick_cols(tickers):
    parsed = [parse_ticker(t) for t in tickers]
    return pd.DataFrame({"series": [x[0] for x in parsed], "ev_date": [x[1] for x in parsed],
                         "game_code": [x[2] for x in parsed], "subj": [x[3] for x in parsed],
                         "thr": [x[4] for x in parsed]})

def load_real_legs(data_dir):
    frames = []
    # ticket export
    c = pd.read_csv(os.path.join(data_dir, "claude_handoff/real_ticket_legs_export.csv"))
    c = c[c["platform"].astype(str).str.lower() == "kalshi"].copy()
    placed = pd.to_datetime(c["time_placed_utc"], utc=True, errors="coerce")
    tc = _tick_cols(c["market_or_ticker"].tolist())
    o = pd.DataFrame({
        "src": "ticket_export", "ticket": c["ticket_id"].values, "ticker": c["market_or_ticker"].values,
        "side": c["side"].astype(str).str.lower().replace({"more": "yes", "less": "no"}).values,
        "sport": c["sport"].map(norm_sport).values,
        "price": num(c["fill_price"]).values, "result": c["leg_result"].astype(str).str.lower().values,
        "prot_flag": (c["is_protected"].astype(str).str.lower() == "yes").values,
        "model_p": num(c["model_prob"]).where(~c["notes"].astype(str).str.lower().str.contains("market mid")).values,
        "placed_utc": placed.dt.strftime("%Y-%m-%dT%H:%M:%SZ").values,
        "placed_date": placed.dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d").values,
        "player_name": None})
    o = pd.concat([o.reset_index(drop=True), tc], axis=1)
    frames.append(o)
    # legs_all autopsy export
    l = pd.read_json(os.path.join(data_dir, "loss_autopsy/legs_all.jsonl"), lines=True)
    tc = _tick_cols(l["ticker"].tolist())
    placed = pd.to_datetime(l["placed"], utc=True, errors="coerce")
    o = pd.DataFrame({
        "src": "legs_all", "ticket": l["combo"].values, "ticker": l["ticker"].values,
        "side": l["side"].astype(str).str.lower().values, "sport": l["sport"].map(norm_sport).values,
        "price": num(l["ask"]).values, "result": l["result"].astype(str).str.lower().values,
        "prot_flag": False, "model_p": num(l["model_p"]).values,
        "placed_utc": placed.dt.strftime("%Y-%m-%dT%H:%M:%SZ").values,
        "placed_date": pd.to_datetime(l["date"]).dt.strftime("%Y-%m-%d").values,
        "player_name": l["player"].values})
    o = pd.concat([o.reset_index(drop=True), tc], axis=1)
    frames.append(o)
    # combo legs export
    k = pd.read_parquet(os.path.join(data_dir, "combo/kalshi_combo_legs.parquet"))
    tc = _tick_cols(k["market_ticker"].tolist())
    o = pd.DataFrame({
        "src": "combo_legs", "ticket": k["ticker"].values, "ticker": k["market_ticker"].values,
        "side": k["side"].astype(str).str.lower().values, "sport": k["sport"].map(norm_sport).values,
        "price": num(k["side_ask"]).values, "result": k["outcome"].astype(str).str.lower().values,
        "prot_flag": False, "model_p": num(k["model_p"]).values,
        "placed_utc": None, "placed_date": None, "player_name": None})
    o = pd.concat([o.reset_index(drop=True), tc], axis=1)
    frames.append(o)
    raw = pd.concat(frames, ignore_index=True)
    raw["date"] = raw["ev_date"].fillna(raw["placed_date"])
    raw = raw[raw["date"].notna() & (raw["date"] < CUTOFF)]
    raw = raw[raw["sport"].isin(CORE)].copy()
    raw["protected"] = (raw["series"].astype(str).str.contains("PROT") | raw["prot_flag"].astype(bool)).astype(int)
    raw["base"] = raw["series"].astype(str).str.replace("PROT", "", regex=False)
    raw["market_family"] = [market_family(s) for s in raw["series"]]
    raw["game"] = [f"{s}:{g}" if g else f"{s}:{d}" for s, g, d in zip(raw["sport"], raw["game_code"], raw["date"])]
    raw["leg_key"] = raw["ticker"].astype(str) + "|" + raw["side"].astype(str)
    raw["price"] = num(raw["price"])
    return raw.reset_index(drop=True)

def build_price_map(*dfs):
    pm = {}
    for d in dfs:
        if d is None or len(d) == 0:
            continue
        for key, p in zip(d["leg_key"], d["price"]):
            if pd.notna(p) and 0 < p < 1:
                pm.setdefault(key, []).append(float(p))
    return {k: float(np.median(v)) for k, v in pm.items()}

def load_scout(data_dir):
    p = os.path.join(data_dir, "kalshi_scout/high_prob_legs_dec02.json")
    if not os.path.exists(p):
        return pd.DataFrame(columns=["leg_key", "price"])
    j = json.load(open(p))
    rows = []
    for key in ["legs", "legs_unverified_tip"]:
        for r in j.get(key, []) or []:
            sp = norm_sport(r.get("sport"))
            if sp not in CORE:
                continue
            side = str(r.get("side", "")).lower()
            a = r.get("ask")
            if a is None:
                continue
            rows.append({"leg_key": f"{r.get('ticker')}|{side}", "price": float(a), "ticker": r.get("ticker"),
                         "side": side, "sport": sp})
    return pd.DataFrame(rows)

def load_injury_lag_listings(data_dir):
    p = os.path.join(data_dir, "freebuff_runs/injury_news_lag_kalshi_legs.csv")
    if not os.path.exists(p):
        return pd.DataFrame(columns=["leg_key", "price"])
    x = pd.read_csv(p)
    x["sport"] = x["sport"].map(norm_sport)
    x = x[x["sport"].isin(CORE)]
    # entry_ask is the YES-side ask observed pre-news; listings only (no outcomes)
    return pd.DataFrame({"leg_key": x["ticker"].astype(str) + "|yes", "price": num(x["entry_ask"]),
                         "ticker": x["ticker"], "side": "yes", "sport": x["sport"]}).dropna(subset=["price"])

def dedupe_legs(raw, price_map):
    g = raw[raw["result"].isin(["hit", "miss", "void"])].copy()
    g["hit"] = np.where(g["result"] == "hit", 1.0, np.where(g["result"] == "miss", 0.0, np.nan))
    agg = g.groupby("leg_key").agg(ticker=("ticker", "first"), side=("side", "first"), sport=("sport", "first"),
                                   date=("date", "min"), series=("series", "first"), base=("base", "first"),
                                   game_code=("game_code", "first"), subj=("subj", "first"), thr=("thr", "first"),
                                   game=("game", "first"), market_family=("market_family", "first"),
                                   protected=("protected", "max"), result=("result", "first"), hit=("hit", "first"),
                                   model_p=("model_p", "median"), n_tickets=("ticket", "nunique"),
                                   srcs=("src", lambda s: ",".join(sorted(set(s))))).reset_index()
    agg["ask"] = [price_map.get(k, np.nan) for k in agg["leg_key"]]
    names = raw[raw["player_name"].notna()].groupby("leg_key")["player_name"].first()
    agg["player_name"] = agg["leg_key"].map(names)
    return agg

# -----------------------------------------------------------------------------
# Postgame diagnostics (labels only)
# -----------------------------------------------------------------------------
def load_postgame(data_dir):
    l = pd.read_json(os.path.join(data_dir, "loss_autopsy/legs_all.jsonl"), lines=True)
    l["date"] = pd.to_datetime(l["date"]).dt.strftime("%Y-%m-%d")
    l = l[l["date"] < CUTOFF]
    l["leg_key"] = l["ticker"].astype(str) + "|" + l["side"].astype(str).str.lower()
    cols = ["minutes", "dnp", "game_margin_abs", "actual", "season_min", "l5_min", "team_margin"]
    for c in cols:
        l[c] = num(l[c])
    pg = l.groupby("leg_key")[cols].agg(lambda s: s.dropna().iloc[0] if s.notna().any() else np.nan).reset_index()
    pg["dnp_reason"] = pg["leg_key"].map(l.groupby("leg_key")["dnp_reason"].agg(lambda s: s.dropna().iloc[0] if s.notna().any() else None))
    return pg

def label_causes(df):
    """Diagnostic cause labels from postgame info. Never used as features."""
    cause = np.full(len(df), "unknown", dtype=object)
    hit = df["hit"].values
    res = df["result"].values
    mins = df["minutes"].values.astype(float)
    dnp = df["dnp"].values.astype(float)
    gm = df["game_margin_abs"].values.astype(float)
    base_min = np.where(np.isfinite(df["season_min"].values.astype(float)), df["season_min"].values.astype(float),
                        df["l5_min"].values.astype(float))
    blow_thr = np.array([BLOWOUT.get(s, 20.0) for s in df["sport"]])
    has_any = np.isfinite(mins) | np.isfinite(dnp) | np.isfinite(gm) | (res == "void")
    for i in range(len(df)):
        if res[i] == "void":
            cause[i] = "void"; continue
        if hit[i] == 1:
            cause[i] = "hit"; continue
        if hit[i] != 0:
            continue
        if (np.isfinite(dnp[i]) and dnp[i] == 1) or (np.isfinite(mins[i]) and mins[i] <= 0):
            cause[i] = "dnp"; continue
        if np.isfinite(mins[i]) and np.isfinite(base_min[i]) and base_min[i] > 0 and mins[i] < 0.75 * base_min[i]:
            cause[i] = "reduced_minutes"; continue
        if np.isfinite(gm[i]) and gm[i] >= blow_thr[i]:
            cause[i] = "blowout"; continue
        cause[i] = "normal_shortfall" if has_any[i] else "unknown_no_postgame"
    df["cause"] = cause
    df["has_postgame"] = has_any
    return df

# -----------------------------------------------------------------------------
# Pregame features
# -----------------------------------------------------------------------------
def load_injury_timelines(data_dir):
    tl = {}
    p = os.path.join(data_dir, "freebuff_runs/injury_espn_events.csv")
    if os.path.exists(p):
        e = pd.read_csv(p)
        e["ts"] = pd.to_datetime(e["snapshot_ts"], utc=True, errors="coerce")
        e = e[e["ts"] < pd.Timestamp(CUTOFF, tz="UTC")]
        for pl, g in e.groupby("player"):
            n = norm_name(pl)
            if n:
                tl.setdefault(n, []).extend([(t, s) for t, s in zip(g["ts"], g["status_new"])])
    p = os.path.join(data_dir, "freebuff_runs/injury_official_events.csv")
    if os.path.exists(p):
        e = pd.read_csv(p)
        e["ts"] = pd.to_datetime(e["report_utc"], utc=True, errors="coerce")
        e = e[e["ts"] < pd.Timestamp(CUTOFF, tz="UTC")]
        for pl, g in e.groupby("player"):
            n = norm_name(pl)
            if n:
                tl.setdefault(n, []).extend([(t, s) for t, s in zip(g["ts"], g["status_new"])])
    for n in tl:
        tl[n] = sorted(tl[n], key=lambda x: x[0])
    cov_start = pd.Timestamp("2026-12-08T18:00:00Z"); cov_end = pd.Timestamp("2026-12-17T04:00:00Z")
    return tl, cov_start, cov_end

def injury_status_at(tl, name, ts):
    if name is None or name not in tl or pd.isna(ts):
        return None
    st = None
    for t, s in tl[name]:
        if t <= ts:
            st = s
        else:
            break
    return st

def add_pregame_features(legs, raw, data_dir):
    la = pd.read_json(os.path.join(data_dir, "loss_autopsy/legs_all.jsonl"), lines=True)
    la["leg_key"] = la["ticker"].astype(str) + "|" + la["side"].astype(str).str.lower()
    pre = pd.DataFrame({"leg_key": la["leg_key"]})
    for c in ["season_min", "l5_min", "n_prior", "l10_side_rate", "l10_mean", "starter", "lead_h", "spread", "placed_in_game"]:
        pre[c] = num(la[c]).values
    inj = la["injury_at_entry"].astype(str).str.lower()
    pre["injury_listed"] = np.where(la["injury_at_entry"].isna(), np.nan,
                                   (~inj.str.contains("not listed") & inj.str.contains("out|question|doubt|probab|day-to-day|gtd")).astype(float))
    pre = pre.groupby("leg_key").agg(lambda s: s.dropna().iloc[0] if s.notna().any() else np.nan).reset_index()
    legs = legs.drop(columns=[c for c in ["season_min", "l5_min"] if c in legs.columns])
    legs = legs.merge(pre, on="leg_key", how="left")
    # placement time per leg (earliest placement across tickets)
    pt = raw[raw["placed_utc"].notna()].groupby("leg_key")["placed_utc"].min()
    legs["placed_utc"] = legs["leg_key"].map(pt)
    tl, cov_start, cov_end = load_injury_timelines(data_dir)
    names = legs["player_name"].map(norm_name)
    ts = pd.to_datetime(legs["placed_utc"], utc=True, errors="coerce")
    in_cov = (ts >= cov_start) & (ts <= cov_end)
    st = [injury_status_at(tl, n, t) if c else None for n, t, c in zip(names, ts, in_cov)]
    legs["inj_timeline_covered"] = in_cov.astype(float)
    legs["inj_status_out"] = [1.0 if (s is not None and str(s).lower() in ("out", "injured reserve")) else (0.0 if c else np.nan) for s, c in zip(st, in_cov)]
    legs["inj_status_questionable"] = [1.0 if (s is not None and str(s).lower() in ("questionable", "day-to-day", "doubtful")) else (0.0 if c else np.nan) for s, c in zip(st, in_cov)]
    legs["injury_listed"] = legs["injury_listed"].fillna(legs["inj_status_out"])
    legs["role_shift_min"] = legs["l5_min"] - legs["season_min"]
    # past-only player bust rate on strictly earlier dates (real legs)
    legs = legs.sort_values("date", kind="mergesort").reset_index(drop=True)
    legs["bust"] = 1 - legs["hit"]
    pk = legs["subj"].fillna(legs["player_name"]).fillna("__none__")
    legs["_pk"] = legs["sport"] + ":" + pk.astype(str)
    hp = legs[(legs["ask"] >= 0.6) & legs["hit"].notna()]
    g = hp.groupby(["_pk", "date"])["bust"].agg(["sum", "count"]).reset_index().sort_values(["_pk", "date"])
    gg = g.groupby("_pk")
    g["csum"] = gg["sum"].cumsum() - g["sum"]; g["ccnt"] = gg["count"].cumsum() - g["count"]
    m = legs[["_pk", "date"]].merge(g[["_pk", "date", "csum", "ccnt"]], on=["_pk", "date"], how="left")
    legs["pl_prior_n"] = m["ccnt"].values
    legs["pl_prior_bust"] = np.where(m["ccnt"].values > 0, m["csum"].values / np.maximum(m["ccnt"].values, 1), np.nan)
    legs.drop(columns=["_pk"], inplace=True)
    return legs

FEATS_NUM = ["ask", "ask_logit", "thr", "model_p", "model_minus_ask", "season_min", "l5_min", "role_shift_min", "n_prior",
             "l10_side_rate", "l10_mean", "starter", "lead_h", "spread", "placed_in_game", "injury_listed",
             "inj_timeline_covered", "inj_status_out", "inj_status_questionable", "pl_prior_n", "pl_prior_bust",
             "protected", "side_no", "n_tickets"]
FEATS_CAT = ["sport", "market_family", "ask_band", "side"]
LEAK_COLS = ["minutes", "actual", "game_margin_abs", "team_margin", "dnp", "dnp_reason", "result", "hit", "cause", "has_postgame"]

def finish_features(df):
    for c in FEATS_NUM:
        if c not in df:
            df[c] = np.nan
        df[c] = num(df[c]).astype(float)
    a = df["ask"].clip(0.01, 0.99)
    df["ask_logit"] = np.log(a / (1 - a))
    df["model_minus_ask"] = df["model_p"] - df["ask"]
    df["side_no"] = (df["side"] == "no").astype(float)
    df["ask_band"] = ask_band(df["ask"].values)
    for c in FEATS_CAT:
        df[c] = df[c].astype(str)
    return df

def design(df, levels):
    X = df[FEATS_NUM].astype(np.float32).copy()
    for c in FEATS_CAT:
        for lv in levels[c]:
            X[f"{c}={lv}"] = (df[c] == lv).astype(np.float32)
    return X

# -----------------------------------------------------------------------------
# Models (binary bust + multiclass cause)
# -----------------------------------------------------------------------------
class TorchNet:
    def __init__(self, device, n_out, seed=0, epochs=12, hidden=(192, 96), lr=1.5e-3, batch=2048, residual_base=True):
        self.device = device; self.n_out = n_out; self.seed = seed; self.epochs = epochs
        self.hidden = hidden; self.lr = lr; self.batch = batch; self.residual_base = residual_base

    def _prep(self, X, fit=False):
        A = X.to_numpy(dtype=np.float32)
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

    def fit(self, X, y, w, base=None):
        import torch, torch.nn as nn
        torch.manual_seed(self.seed)
        A = self._prep(X, fit=True); dev = self.device
        dims = [A.shape[1]] + list(self.hidden)
        layers = []
        for i in range(len(dims) - 1):
            layers += [nn.Linear(dims[i], dims[i + 1]), nn.LayerNorm(dims[i + 1]), nn.SiLU(), nn.Dropout(0.15)]
        layers += [nn.Linear(dims[-1], self.n_out)]
        net = nn.Sequential(*layers).to(dev)
        nn.init.zeros_(net[-1].weight); nn.init.zeros_(net[-1].bias)
        opt = torch.optim.AdamW(net.parameters(), lr=self.lr, weight_decay=1e-4)
        Xt = torch.from_numpy(A).to(dev)
        wt = torch.from_numpy(np.asarray(w, np.float32)).to(dev)
        if self.n_out == 1:
            yt = torch.from_numpy(np.asarray(y, np.float32)).to(dev)
            bt = torch.from_numpy(np.asarray(base if base is not None else np.zeros(len(A)), np.float32)).to(dev)
        else:
            yt = torch.from_numpy(np.asarray(y, np.int64)).to(dev)
            bt = torch.from_numpy(np.asarray(base, np.float32)).to(dev)
        n = len(A); steps = max(1, math.ceil(n / self.batch))
        sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=self.lr, total_steps=steps * self.epochs)
        g = torch.Generator(device="cpu"); g.manual_seed(self.seed)
        net.train()
        for ep in range(self.epochs):
            perm = torch.randperm(n, generator=g).to(dev)
            for s in range(steps):
                idx = perm[s * self.batch:(s + 1) * self.batch]
                out = net(Xt[idx])
                if self.n_out == 1:
                    z = out.squeeze(1) + bt[idx]
                    l = nn.functional.binary_cross_entropy_with_logits(z, yt[idx], reduction="none")
                else:
                    z = out + bt[idx]
                    l = nn.functional.cross_entropy(z, yt[idx], reduction="none")
                loss = (l * wt[idx]).sum() / wt[idx].sum().clamp(min=1e-6)
                opt.zero_grad(); loss.backward(); opt.step(); sched.step()
        self.net = net
        return self

    def predict(self, X, base=None):
        import torch
        A = self._prep(X); out = []
        self.net.eval()
        with torch.no_grad():
            for s in range(0, len(A), 65536):
                o = self.net(torch.from_numpy(A[s:s + 65536]).to(self.device))
                if self.n_out == 1:
                    b = torch.from_numpy(np.asarray(base[s:s + 65536], np.float32)).to(self.device)
                    out.append(torch.sigmoid(o.squeeze(1) + b).cpu().numpy())
                else:
                    b = torch.from_numpy(np.asarray(base[s:s + 65536], np.float32)).to(self.device)
                    out.append(torch.softmax(o + b, 1).cpu().numpy())
        return np.concatenate(out) if out else np.zeros(0)

def fit_binary(Xtr, ytr, wtr, btr, Xte, bte, gpu, device, smoke, seeds):
    import xgboost as xgb
    from catboost import CatBoostClassifier, Pool
    preds = {}
    d = xgb.DMatrix(Xtr, label=ytr, weight=wtr, base_margin=btr)
    params = {"objective": "binary:logistic", "max_depth": 5, "eta": 0.04, "subsample": 0.8, "colsample_bytree": 0.8,
              "min_child_weight": 10, "lambda": 3.0, "tree_method": "hist", "device": "cuda" if gpu else "cpu", "seed": 7}
    bst = xgb.train(params, d, num_boost_round=60 if smoke else 600)
    preds["xgb"] = bst.predict(xgb.DMatrix(Xte, base_margin=bte))
    cb = CatBoostClassifier(iterations=80 if smoke else 800, depth=6, learning_rate=0.04, l2_leaf_reg=6.0,
                            loss_function="Logloss", task_type="GPU" if gpu else "CPU", devices="0", random_seed=11,
                            verbose=False, allow_writing_files=False)
    cb.fit(Pool(Xtr, label=ytr, weight=wtr, baseline=btr))
    praw = np.asarray(cb.predict(Pool(Xte, baseline=bte), prediction_type="RawFormulaVal"), float)
    preds["cat"] = 1 / (1 + np.exp(-praw))
    mp = []
    for sd in seeds:
        m = TorchNet(device, 1, seed=sd, epochs=2 if smoke else 14).fit(Xtr, ytr, wtr, btr)
        mp.append(m.predict(Xte, bte))
    preds["mlp"] = np.mean(mp, 0)
    preds["ens"] = np.mean([preds["xgb"], preds["cat"], preds["mlp"]], 0)
    imp = {"xgb_total_gain": {k: float(v) for k, v in sorted(bst.get_score(importance_type="total_gain").items(), key=lambda kv: -kv[1])[:30]}}
    return preds, imp, (bst, cb)

def fit_multiclass(Xtr, ytr, wtr, btr, Xte, bte, gpu, device, smoke, n_cls):
    import xgboost as xgb
    from catboost import CatBoostClassifier, Pool
    preds = {}
    d = xgb.DMatrix(Xtr, label=ytr, weight=wtr, base_margin=btr.reshape(-1))
    params = {"objective": "multi:softprob", "num_class": n_cls, "max_depth": 5, "eta": 0.05, "subsample": 0.8,
              "colsample_bytree": 0.8, "min_child_weight": 5, "lambda": 3.0, "tree_method": "hist",
              "device": "cuda" if gpu else "cpu", "seed": 7}
    bst = xgb.train(params, d, num_boost_round=50 if smoke else 400)
    px = bst.predict(xgb.DMatrix(Xte, base_margin=bte.reshape(-1))).reshape(len(Xte), n_cls)
    preds["xgb"] = px
    cb = CatBoostClassifier(iterations=60 if smoke else 500, depth=6, learning_rate=0.05, l2_leaf_reg=6.0,
                            loss_function="MultiClass", task_type="GPU" if gpu else "CPU", devices="0", random_seed=11,
                            verbose=False, allow_writing_files=False)
    cb.fit(Pool(Xtr, label=ytr, weight=wtr, baseline=btr))
    raw = np.asarray(cb.predict(Pool(Xte, baseline=bte), prediction_type="RawFormulaVal"), float).reshape(len(Xte), n_cls)
    raw = raw - raw.max(1, keepdims=True)
    preds["cat"] = np.exp(raw) / np.exp(raw).sum(1, keepdims=True)
    m = TorchNet(device, n_cls, seed=3, epochs=2 if smoke else 16).fit(Xtr, ytr, wtr, btr)
    preds["mlp"] = m.predict(Xte, bte).reshape(len(Xte), n_cls)
    preds["ens"] = np.mean([preds["xgb"], preds["cat"], preds["mlp"]], 0)
    return preds

# -----------------------------------------------------------------------------
# Stats helpers
# -----------------------------------------------------------------------------
def logloss(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 1e-5, 1 - 1e-5)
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
    e = pd.Series(x - x.mean()).groupby(np.asarray(clusters)).sum().values
    G = len(e)
    if G < 2:
        return float("nan"), G
    var = (e ** 2).sum() / n ** 2 * G / (G - 1)
    return (float(x.mean() / math.sqrt(var)) if var > 0 else float("nan")), G

def min_cluster_t(x, g1, g2):
    t1, n1 = clustered_t(x, g1); t2, n2 = clustered_t(x, g2)
    ts = [t for t in (t1, t2) if np.isfinite(t)]
    return (float(min(ts)) if ts else float("nan")), max(1, min(n1, n2) - 1), t1, t2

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

def leg_pnl(ask, hit):
    ask = np.asarray(ask, float); hit = np.asarray(hit, float)
    return hit - ask - kalshi_fee(ask)

def summarize_pnl(df, pnl_col, label=""):
    if len(df) == 0:
        return {"n": 0}
    x = df[pnl_col].values.astype(float)
    tm, dfree, tg, td = min_cluster_t(x, df["game"].values, df["date"].values)
    return {"n": int(len(df)), "mean_pnl_per_contract": float(np.mean(x)), "t_game": tg, "t_date": td, "t_min_cluster": tm,
            "n_games": int(df["game"].nunique()), "n_dates": int(df["date"].nunique())}

def fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        if isinstance(x, (int, np.integer)):
            return str(int(x))
        xf = float(x)
        if not np.isfinite(xf):
            return "NA"
        return f"{xf:.{nd}f}"
    except Exception:
        return str(x)

# -----------------------------------------------------------------------------
# Stage 1: diagnosis of the Protected gap (matched comparisons)
# -----------------------------------------------------------------------------
def matched_gap(legs, label):
    d = legs[legs["hit"].notna() & legs["ask"].notna() & (legs["ask"] > 0) & (legs["ask"] < 1)].copy()
    d["pnl"] = leg_pnl(d["ask"], d["hit"])
    keys = ["sport", "market_family", "side", "ask_band"]
    P = d[d["protected"] == 1]; N = d[d["protected"] == 0]
    out = {"label": label, "protected_n": int(len(P)), "nonprotected_n": int(len(N))}
    if len(P) == 0:
        return out
    out["protected_raw"] = {"n": int(len(P)), "hit": float(P["hit"].mean()), "mean_ask": float(P["ask"].mean()),
                            "ev_after_fee": float(P["pnl"].mean())}
    out["nonprotected_raw"] = {"n": int(len(N)), "hit": float(N["hit"].mean()), "mean_ask": float(N["ask"].mean()),
                               "ev_after_fee": float(N["pnl"].mean())}
    ns = N.groupby(keys).agg(n_np=("hit", "size"), hit_np=("hit", "mean"), ask_np=("ask", "mean"), pnl_np=("pnl", "mean")).reset_index()
    ps = P.groupby(keys).agg(n_p=("hit", "size"), hit_p=("hit", "mean"), ask_p=("ask", "mean"), pnl_p=("pnl", "mean")).reset_index()
    m = ps.merge(ns, on=keys, how="left")
    mm = m[m["n_np"].notna() & (m["n_np"] > 0)].copy()
    w = mm["n_p"].values.astype(float)
    out["matched_strata"] = int(len(mm)); out["protected_in_matched_strata"] = int(w.sum())
    out["protected_match_coverage"] = float(w.sum() / len(P))
    if len(mm):
        out["matched"] = {
            "protected_hit": float(np.average(mm["hit_p"], weights=w)),
            "nonprotected_hit_matched": float(np.average(mm["hit_np"], weights=w)),
            "protected_ask": float(np.average(mm["ask_p"], weights=w)),
            "nonprotected_ask_matched": float(np.average(mm["ask_np"], weights=w)),
            "protected_ev": float(np.average(mm["pnl_p"], weights=w)),
            "nonprotected_ev_matched": float(np.average(mm["pnl_np"], weights=w)),
        }
        out["matched"]["hit_gap_protected_minus_nonprotected"] = out["matched"]["protected_hit"] - out["matched"]["nonprotected_hit_matched"]
        out["matched"]["ask_gap_protected_minus_nonprotected"] = out["matched"]["protected_ask"] - out["matched"]["nonprotected_ask_matched"]
        out["matched"]["ev_gap_protected_minus_nonprotected"] = out["matched"]["protected_ev"] - out["matched"]["nonprotected_ev_matched"]
        # clustered test of matched gap: protected pnl minus matched nonprotected stratum mean pnl
        Pm = P.merge(ns[keys + ["pnl_np", "hit_np"]], on=keys, how="inner")
        diff = Pm["pnl"].values - Pm["pnl_np"].values
        tm, dfree, tg, td = min_cluster_t(diff, Pm["game"].values, Pm["date"].values)
        out["matched"]["pnl_diff_t_min_cluster"] = tm
        out["matched"]["pnl_diff_p_two_sided"] = float(min(1.0, 2 * (1 - p_one_sided(-abs(tm), dfree)))) if np.isfinite(tm) else float("nan")
    strata = m.copy()
    for c in ["hit_p", "ask_p", "pnl_p", "hit_np", "ask_np", "pnl_np"]:
        strata[c] = strata[c].astype(float)
    out["strata_table"] = strata.sort_values("n_p", ascending=False).head(40).to_dict("records")
    # by sport / side / band
    out["protected_by_sport"] = {s: {"n": int(len(g)), "hit": float(g["hit"].mean()), "ask": float(g["ask"].mean()), "ev": float(g["pnl"].mean())} for s, g in P.groupby("sport")}
    out["protected_by_family"] = {s: {"n": int(len(g)), "hit": float(g["hit"].mean()), "ask": float(g["ask"].mean()), "ev": float(g["pnl"].mean())} for s, g in P.groupby("market_family")}
    out["protected_by_band"] = {s: {"n": int(len(g)), "hit": float(g["hit"].mean()), "ask": float(g["ask"].mean()), "ev": float(g["pnl"].mean())} for s, g in P.groupby("ask_band")}
    out["protected_by_side"] = {s: {"n": int(len(g)), "hit": float(g["hit"].mean()), "ask": float(g["ask"].mean()), "ev": float(g["pnl"].mean())} for s, g in P.groupby("side")}
    # cause decomposition of busts
    def causes(g):
        b = g[g["hit"] == 0]
        vc = b["cause"].value_counts().to_dict()
        return {"n": int(len(g)), "busts": int(len(b)), "bust_rate": float(len(b) / len(g)) if len(g) else float("nan"),
                "postgame_coverage_of_busts": float(b["has_postgame"].mean()) if len(b) else float("nan"),
                "cause_counts": {k: int(v) for k, v in vc.items()},
                "cause_share_of_legs": {k: float(v / len(g)) for k, v in vc.items()} if len(g) else {}}
    out["protected_bust_causes"] = causes(P)
    matched_np = N.merge(mm[keys], on=keys, how="inner")
    out["matched_nonprotected_bust_causes"] = causes(matched_np)
    out["void_rates"] = {"protected_void_share_all_results": None}
    return out

def same_line_pairs(legs, label):
    """Same player/game/stat/threshold/side: Protected vs standard listing, both graded with real prices."""
    d = legs[legs["subj"].notna() & legs["thr"].notna() & legs["hit"].notna() & legs["ask"].notna()]
    P = d[d["protected"] == 1]; N = d[d["protected"] == 0]
    k = ["base", "game_code", "subj", "thr", "side"]
    m = P.merge(N[k + ["ask", "hit", "leg_key"]], on=k, suffixes=("_p", "_n"))
    r = {"label": label, "pairs": int(len(m))}
    if len(m):
        m["pnl_p"] = leg_pnl(m["ask_p"], m["hit_p"]); m["pnl_n"] = leg_pnl(m["ask_n"], m["hit_n"])
        r.update({"prot_ask": float(m["ask_p"].mean()), "std_ask": float(m["ask_n"].mean()),
                  "premium_prot_minus_std": float((m["ask_p"] - m["ask_n"]).mean()),
                  "prot_hit": float(m["hit_p"].mean()), "std_hit": float(m["hit_n"].mean()),
                  "outcome_disagreements": int((m["hit_p"] != m["hit_n"]).sum()),
                  "prot_ev": float(m["pnl_p"].mean()), "std_ev": float(m["pnl_n"].mean()),
                  "prot_void_or_saved": int(((m["hit_p"] == 1) & (m["hit_n"] == 0)).sum())})
    return r

# -----------------------------------------------------------------------------
# Alternatives that existed pregame
# -----------------------------------------------------------------------------
def build_alt_pool(graded, listings, price_map):
    """Pool of real Kalshi legs observed pregame in exports. Graded legs carry outcomes; listings carry prices only."""
    pool = graded[graded["subj"].notna() & graded["ask"].notna()].copy()
    pool["graded"] = pool["hit"].notna()
    extra = []
    if listings is not None and len(listings):
        L = listings[~listings["leg_key"].isin(set(pool["leg_key"]))].drop_duplicates("leg_key").copy()
        tc = _tick_cols(L["ticker"].tolist())
        L = pd.concat([L.reset_index(drop=True), tc], axis=1)
        L["protected"] = L["series"].astype(str).str.contains("PROT").astype(int)
        L["base"] = L["series"].astype(str).str.replace("PROT", "", regex=False)
        L["market_family"] = [market_family(s) for s in L["series"]]
        L["ask"] = L["price"]
        L["hit"] = np.nan; L["graded"] = False
        L["date"] = L["ev_date"]
        L = L[L["date"].notna() & (L["date"] < CUTOFF)]
        extra.append(L[["leg_key", "ticker", "side", "sport", "date", "series", "base", "game_code", "subj", "thr",
                        "market_family", "protected", "ask", "hit", "graded"]])
    cols = ["leg_key", "ticker", "side", "sport", "date", "series", "base", "game_code", "subj", "thr",
            "market_family", "protected", "ask", "hit", "graded"]
    pool = pd.concat([pool[cols]] + extra, ignore_index=True)
    pool = pool[pool["ask"].notna() & (pool["ask"] > 0) & (pool["ask"] < 1)]
    return pool.reset_index(drop=True)

def find_alternatives(prot, pool):
    """For each protected leg: (a) same player/stat/side standard line that is safer (YES: lower thr; NO: higher thr)
    and priced >= protected ask - 0.02; (b) other nonprotected leg in the same game at a similar price (+/- band),
    graded. Only alternatives observed in pregame exports."""
    by_player = {k if isinstance(k, tuple) else (k,): g for k, g in pool.groupby(["base", "game_code", "subj", "side"])}
    by_game = {(k[0] if isinstance(k, tuple) else k): g for k, g in pool.groupby(["game_code"])}
    rows = []
    for r in prot.itertuples(index=False):
        rec = {"leg_key": r.leg_key}
        # (a) same player safer line
        cand = by_player.get((r.base, r.game_code, r.subj, r.side))
        best = None
        if cand is not None and pd.notna(r.thr):
            c = cand[(cand["protected"] == 0) & cand["graded"] & cand["thr"].notna() & (cand["leg_key"] != r.leg_key)]
            if r.side == "yes":
                c = c[c["thr"] < r.thr]
            else:
                c = c[c["thr"] > r.thr]
            c = c[c["ask"] >= r.ask - 0.02]
            if len(c):
                c = c.assign(_d=(c["ask"] - r.ask).abs()).sort_values(["_d", "thr"])
                best = c.iloc[0]
        if best is not None:
            rec.update({"sp_key": best["leg_key"], "sp_ask": float(best["ask"]), "sp_hit": float(best["hit"]), "sp_thr": float(best["thr"])})
        # (a2) same player same line standard (switch protection off) -- reported as reference
        same = None
        if cand is not None and pd.notna(r.thr):
            c = cand[(cand["protected"] == 0) & cand["graded"] & (cand["thr"] == r.thr)]
            if len(c):
                same = c.iloc[0]
        if same is not None:
            rec.update({"ss_key": same["leg_key"], "ss_ask": float(same["ask"]), "ss_hit": float(same["hit"])})
        # (b) other nonprotected similar price same game
        g = by_game.get(r.game_code)
        ob = None
        if g is not None:
            c = g[(g["protected"] == 0) & g["graded"] & (g["subj"] != r.subj) & ((g["ask"] - r.ask).abs() <= SIM_PRICE_BAND)]
            c = c[~((c["base"] == r.base) & (c["subj"] == r.subj))]
            if len(c):
                c = c.assign(_d=(c["ask"] - r.ask).abs()).sort_values(["_d", "ask"], ascending=[True, False])
                ob = c.iloc[0]
        if ob is not None:
            rec.update({"op_key": ob["leg_key"], "op_ask": float(ob["ask"]), "op_hit": float(ob["hit"])})
        rows.append(rec)
    return pd.DataFrame(rows)

# -----------------------------------------------------------------------------
# Stage 3: replacement strategies
# -----------------------------------------------------------------------------
STRATS = ["keep", "skip", "repl_same_player_safer_else_keep", "repl_same_player_safer_else_skip",
          "repl_other_similar_else_keep", "repl_other_similar_else_skip", "switch_to_standard_same_line_else_keep"]

def apply_strategy(df, strat, gate=None):
    """Returns (pnl, played_mask, replaced_mask, alt_ask). gate: boolean array; if given, strategy only applied where gate True."""
    n = len(df)
    keep_pnl = leg_pnl(df["ask"], df["hit"])
    pnl = keep_pnl.copy(); played = np.ones(n, bool); replaced = np.zeros(n, bool); alt_ask = df["ask"].values.astype(float).copy()
    if strat == "keep":
        return pnl, played, replaced, alt_ask
    g = np.ones(n, bool) if gate is None else np.asarray(gate, bool)
    if strat == "skip":
        pnl[g] = 0.0; played[g] = False; alt_ask[g] = np.nan
        return pnl, played, replaced, alt_ask
    if strat.startswith("repl_same_player_safer"):
        ak, hk, else_skip = "sp_ask", "sp_hit", strat.endswith("else_skip")
    elif strat.startswith("repl_other_similar"):
        ak, hk, else_skip = "op_ask", "op_hit", strat.endswith("else_skip")
    else:
        ak, hk, else_skip = "ss_ask", "ss_hit", False
    has = df[ak].notna().values if ak in df else np.zeros(n, bool)
    use = g & has
    if use.any():
        a = df.loc[use, ak].values.astype(float); h = df.loc[use, hk].values.astype(float)
        pnl[use] = leg_pnl(a, h); replaced[use] = True; alt_ask[use] = a
    miss = g & ~has
    if else_skip:
        pnl[miss] = 0.0; played[miss] = False; alt_ask[miss] = np.nan
    return pnl, played, replaced, alt_ask

def within_slice_threshold(prev_scores, frac):
    prev_scores = np.asarray(prev_scores, float)
    prev_scores = prev_scores[np.isfinite(prev_scores)]
    if len(prev_scores) < 10:
        return np.nan
    return float(np.quantile(prev_scores, 1 - frac))

def slice_threshold(prev_slice, prev_ref, frac, min_n=50):
    """Within-slice threshold from strictly earlier OOS scores. If the earlier slice has < min_n scored legs,
    use the rank quantile of earlier OOS main-sport high-probability legs (ask >= 0.80) mapped onto the earlier
    slice score distribution when available."""
    a = np.asarray(prev_slice, float); a = a[np.isfinite(a)]
    if len(a) >= 10:
        return float(np.quantile(a, 1 - frac)), ("earlier_same_slice" if len(a) >= min_n else "earlier_same_slice_small"), int(len(a))
    ref = np.asarray(prev_ref, float); ref = ref[np.isfinite(ref)]
    if len(ref) >= min_n:
        return float(np.quantile(ref, 1 - frac)), "earlier_highprob_reference_ask_ge_0.80", int(len(ref))
    return np.nan, "none", 0

def strategy_eval(prot_oos, oos_all):
    """Walk-forward strategy evaluation on deduped protected legs with OOS bust-risk scores.
    Veto thresholds are within-slice quantiles of OOS scores from strictly earlier folds."""
    results = []
    folds = sorted(prot_oos["fold_order"].unique())
    per_leg = []
    for slice_name, sl in [("protected_main", prot_oos[prot_oos["sport"].isin(MAIN)]),
                           ("protected_nba", prot_oos[prot_oos["sport"] == "NBA"]),
                           ("protected_nfl", prot_oos[prot_oos["sport"] == "NFL"]),
                           ("protected_ncaab_shadow", prot_oos[prot_oos["sport"] == "NCAAB"])]:
        for fo in folds:
            cur = sl[sl["fold_order"] == fo].copy()
            if len(cur) == 0:
                continue
            prev = sl[sl["fold_order"] < fo]
            prev_ref = oos_all[(oos_all["fold_order"] < fo) & oos_all["sport"].isin(MAIN) & (oos_all["ask"] >= 0.80)]
            kind = cur["kind"].iloc[0]
            # ungated
            for strat in STRATS:
                pnl, played, replaced, aa = apply_strategy(cur, strat)
                t = cur[["leg_key", "sport", "date", "game", "ask", "hit", "kind"]].copy()
                t["pnl"] = pnl; t["played"] = played; t["replaced"] = replaced
                results.append({"slice": slice_name, "fold_order": int(fo), "kind": kind, "rule": "always", "strategy": strat,
                                "n_slice": int(len(cur)), "n_flagged": int(len(cur)) if strat != "keep" else 0,
                                "frac_flagged": 1.0 if strat != "keep" else 0.0, "n_replaced": int(replaced.sum()),
                                "n_skipped": int((~played).sum()), "threshold": None, "rows": t})
            for frac in DROP_FRACS:
                thr, thr_src, thr_n = slice_threshold(prev["p_ens_bust"].values, prev_ref["p_ens_bust"].values, frac)
                if not np.isfinite(thr):
                    continue
                flag = cur["p_ens_bust"].values >= thr
                for strat in STRATS[1:]:
                    pnl, played, replaced, aa = apply_strategy(cur, strat, gate=flag)
                    t = cur[["leg_key", "sport", "date", "game", "ask", "hit", "kind"]].copy()
                    t["pnl"] = pnl; t["played"] = played; t["replaced"] = replaced
                    results.append({"slice": slice_name, "fold_order": int(fo), "kind": kind, "rule": f"veto_top_{int(frac*100)}pct",
                                    "strategy": strat, "n_slice": int(len(cur)), "n_flagged": int(flag.sum()),
                                    "frac_flagged": float(flag.mean()), "n_replaced": int(replaced.sum()),
                                    "n_skipped": int((~played).sum()), "threshold": thr, "threshold_source": thr_src, "threshold_n": thr_n, "rows": t})
    # aggregate by slice/rule/strategy over wf and forward
    agg = []
    groups = {}
    for r in results:
        groups.setdefault((r["slice"], r["rule"], r["strategy"]), []).append(r)
    for (sl, rule, strat), rs in groups.items():
        rec = {"slice": sl, "rule": rule, "strategy": strat}
        for kind in ["wf", "forward"]:
            parts = [r for r in rs if r["kind"] == kind]
            if not parts:
                rec[kind] = {"n": 0}; continue
            rows = pd.concat([p["rows"] for p in parts], ignore_index=True)
            keep_rows = [p for p in rs if p["kind"] == kind]
            n_slice = sum(p["n_slice"] for p in parts)
            s = summarize_pnl(rows, "pnl")
            s.update({"n_slice": int(n_slice), "n_flagged": int(sum(p["n_flagged"] for p in parts)),
                      "actual_frac_flagged": float(sum(p["n_flagged"] for p in parts) / max(1, n_slice)),
                      "n_replaced": int(sum(p["n_replaced"] for p in parts)), "n_skipped": int(sum(p["n_skipped"] for p in parts)),
                      "actual_frac_removed_or_replaced": float((sum(p["n_replaced"] for p in parts) + sum(p["n_skipped"] for p in parts)) / max(1, n_slice)),
                      "played_n": int(rows["played"].sum()),
                      "played_hit_rate": float(rows.loc[rows["played"], "hit"].mean()) if rows["played"].any() else float("nan"),
                      "wins": int(((rows["pnl"] > 0)).sum()), "losses": int(((rows["pnl"] < 0)).sum()),
                      "thresholds": [p["threshold"] for p in parts],
                      "threshold_sources": [p.get("threshold_source") for p in parts]})
            # delta vs keep on same legs
            kp = [g for g in groups.get((sl, "always", "keep"), []) if g["kind"] == kind]
            if kp:
                krows = pd.concat([p["rows"] for p in kp], ignore_index=True).set_index("leg_key")
                d = rows.set_index("leg_key")
                common = d.index.intersection(krows.index)
                delta = d.loc[common, "pnl"].values - krows.loc[common, "pnl"].values
                tm, dfree, tg, td = min_cluster_t(delta, d.loc[common, "game"].values, d.loc[common, "date"].values)
                s.update({"delta_vs_keep_mean": float(np.mean(delta)) if len(delta) else float("nan"), "delta_t_min_cluster": tm,
                          "delta_df": dfree, "keep_mean_pnl": float(krows.loc[common, "pnl"].mean()) if len(common) else float("nan")})
            rec[kind] = s
        agg.append(rec)
    return agg

# -----------------------------------------------------------------------------
# Stage 4: correlated parlay Monte Carlo
# -----------------------------------------------------------------------------
def nearest_pd_chol(C):
    C = np.asarray(C, float)
    w, v = np.linalg.eigh(C)
    w = np.clip(w, 1e-6, None)
    C2 = v @ np.diag(w) @ v.T
    d = np.sqrt(np.diag(C2)); C2 = C2 / np.outer(d, d)
    return np.linalg.cholesky(C2 + 1e-8 * np.eye(len(C)))

def ticket_corr(games, rho_same, rho_diff):
    n = len(games)
    C = np.eye(n)
    for i in range(n):
        for j in range(i + 1, n):
            C[i, j] = C[j, i] = rho_same if games[i] == games[j] else rho_diff
    return C

def estimate_rhos(tickets_legs):
    acc = {"same": [0.0, 0.0, 0.0, 0], "diff": [0.0, 0.0, 0.0, 0]}
    for t, g in tickets_legs.groupby("ticket"):
        g = g[g["hit"].notna() & g["ask"].notna()]
        n = len(g)
        if n < 2 or n > 80:
            continue
        r = g["hit"].values - g["ask"].values
        gm = g["game"].values
        for i in range(n):
            for j in range(i + 1, n):
                k = "same" if gm[i] == gm[j] else "diff"
                a = acc[k]; a[0] += r[i] * r[j]; a[1] += r[i] ** 2; a[2] += r[j] ** 2; a[3] += 1
    out = {}
    for k, a in acc.items():
        rho = a[0] / math.sqrt(a[1] * a[2]) if a[3] > 10 and a[1] > 0 and a[2] > 0 else 0.0
        out[k] = {"pairs": a[3], "rho": float(np.clip(rho, -0.3, 0.8))}
    return out

def sim_joint(C, p, trials, device, seed, chunk=250000):
    import torch
    n = len(p)
    if n == 0:
        return 1.0
    L = torch.tensor(nearest_pd_chol(C), dtype=torch.float32, device=device)
    pt = torch.tensor(np.asarray(p, np.float32), device=device)
    gen = torch.Generator(device=device); gen.manual_seed(int(seed) % (2**31 - 1))
    wins = 0; done = 0
    while done < trials:
        b = min(chunk, trials - done)
        z = torch.randn(b, n, generator=gen, device=device)
        u = torch.special.ndtr(z @ L.T)
        wins += int((u <= pt[None, :]).all(dim=1).sum().item())
        done += b
    return wins / trials

def ticket_strategy_legs(g, strat, alt_lookup, gate_flags):
    """Modify ticket legs. Returns list of (leg_key, game, ask, hit, void) for remaining legs, cost multiplier ratio."""
    out = []; ratio = 1.0; n_prot = 0; n_changed = 0
    for r in g.itertuples(index=False):
        is_p = r.protected == 1
        if is_p and r.result != "void":
            n_prot += 1
        void = (r.result == "void")
        if not is_p or strat == "keep" or void:
            if not void:
                out.append((r.leg_key, r.game, r.ask, r.hit))
            continue
        flagged = gate_flags.get(r.leg_key, True)
        if not flagged:
            out.append((r.leg_key, r.game, r.ask, r.hit)); continue
        if strat == "skip":
            ratio /= r.ask; n_changed += 1  # dropping a leg lowers the payout multiple, raising cost; continue
        alt = alt_lookup.get(r.leg_key, {})
        key = "sp" if strat.startswith("repl_same_player_safer") else ("op" if strat.startswith("repl_other_similar") else "ss")
        if f"{key}_ask" in alt and alt[f"{key}_ask"] is not None and np.isfinite(alt[f"{key}_ask"]):
            a = alt[f"{key}_ask"]; h = alt[f"{key}_hit"]
            ratio *= r.ask / a; n_changed += 1
            out.append((alt[f"{key}_key"], r.game, a, h))
        elif strat.endswith("else_skip"):
            ratio /= r.ask; n_changed += 1  # dropping a leg lowers the payout multiple, raising cost
        else:
            out.append((r.leg_key, r.game, r.ask, r.hit))
    return out, ratio, n_prot, n_changed

# -----------------------------------------------------------------------------
# Main
# -----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch08/data")
    ap.add_argument("--out-dir", default="/root/batch08/out")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--mc-trials", type=int, default=4000000)
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    import torch
    gpu = (not args.cpu) and torch.cuda.is_available()
    device = torch.device("cuda" if gpu else "cpu")
    gpu_name = torch.cuda.get_device_name(0) if gpu else "cpu"
    log(f"{VERSION} start smoke={args.smoke} gpu={gpu} device={gpu_name} torch={torch.__version__}")
    if gpu:
        x = torch.randn(2048, 2048, device=device); torch.cuda.synchronize()
        log("cuda matmul check", float((x @ x).sum()))
    assert "lightgbm" not in sys.modules
    dd = args.data_dir
    inputs = {}
    for rel in ["freebuff_runs/fs_parlay_legs.parquet", "freebuff_runs/fs_parlay_forward_legs.parquet",
                "freebuff_runs/injury_espn_events.csv", "freebuff_runs/injury_official_events.csv",
                "freebuff_runs/injury_news_lag_kalshi_legs.csv", "loss_autopsy/legs_all.jsonl",
                "claude_handoff/real_ticket_legs_export.csv", "claude_handoff/real_tickets_export.csv",
                "combo/kalshi_combo_legs.parquet", "kalshi_scout/high_prob_legs_dec02.json"]:
        p = os.path.join(dd, rel)
        if os.path.exists(p):
            inputs[rel] = file_meta(p)
    script_sha = sha256(os.path.abspath(__file__))
    log("script sha256", script_sha)

    raw = load_real_legs(dd)
    scout = load_scout(dd)
    lag = load_injury_lag_listings(dd)
    price_map = build_price_map(raw[raw["price"].notna()], scout, lag)
    legs = dedupe_legs(raw, price_map)
    pg = load_postgame(dd)
    legs = legs.merge(pg, on="leg_key", how="left")
    legs = label_causes(legs)
    legs = add_pregame_features(legs, raw, dd)
    legs = finish_features(legs)
    assert (legs["date"] < CUTOFF).all()
    graded = legs[legs["hit"].notna()].copy()
    priced = graded[graded["ask"].notna() & (graded["ask"] > 0) & (graded["ask"] < 1)].copy()
    date_ranges = {}
    for s, g in raw.groupby("src"):
        date_ranges[s] = {"min": str(g["date"].min()), "max": str(g["date"].max()), "rows": int(len(g))}
    date_ranges["dedup_graded_legs"] = {"min": str(graded["date"].min()), "max": str(graded["date"].max()), "rows": int(len(graded))}
    for k, v in date_ranges.items():
        assert v["max"] < CUTOFF, f"holdout violation {k}"
    log("date ranges", json.dumps(date_ranges))
    coverage = {
        "raw_rows": int(len(raw)), "dedup_legs": int(len(legs)), "graded_hit_miss": int(len(graded)), "graded_priced": int(len(priced)),
        "protected_graded": int((graded["protected"] == 1).sum()), "protected_graded_priced": int((priced["protected"] == 1).sum()),
        "protected_by_sport": {k: int(v) for k, v in priced[priced["protected"] == 1]["sport"].value_counts().items()},
        "postgame_coverage_protected": float(graded.loc[graded["protected"] == 1, "has_postgame"].mean()),
        "postgame_coverage_nonprotected": float(graded.loc[graded["protected"] == 0, "has_postgame"].mean()),
        "injury_timeline_covered_protected": float(priced.loc[priced["protected"] == 1, "inj_timeline_covered"].mean()),
        "void_counts": {f"protected={p}": int(((legs["protected"] == p) & (legs["result"] == "void")).sum()) for p in [0, 1]},
        "void_dnp_share_protected": float((legs.loc[(legs["protected"] == 1) & (legs["result"] == "void"), "dnp"] == 1).mean()) if ((legs["protected"] == 1) & (legs["result"] == "void")).any() else None,
    }
    log("coverage", json.dumps(coverage))

    # ---------------- Stage 1 diagnosis
    stage1 = {
        "all_dates_main_sports": matched_gap(priced[priced["sport"].isin(MAIN)], "all dates, main sports (NCAAB excluded)"),
        "forward_main_sports": matched_gap(priced[priced["sport"].isin(MAIN) & (priced["date"] >= FORWARD_START)], "forward 2026-12-18..26, main sports"),
        "pre_forward_main_sports": matched_gap(priced[priced["sport"].isin(MAIN) & (priced["date"] < FORWARD_START)], "before 2026-12-18, main sports"),
        "ncaab_shadow": matched_gap(priced[priced["sport"] == "NCAAB"], "NCAAB shadow"),
        "same_line_pairs_all": same_line_pairs(graded, "same player/game/stat/threshold/side PROT vs STD, all dates"),
        "same_line_pairs_forward": same_line_pairs(graded[graded["date"] >= FORWARD_START], "same-line PROT vs STD, forward"),
    }
    log("stage1 done")

    # ---------------- Stage 2 models
    listings = pd.concat([scout, lag], ignore_index=True) if len(scout) or len(lag) else None
    pool = build_alt_pool(legs, listings, price_map)
    log("alt pool", len(pool), "graded", int(pool["graded"].sum()))

    # historical book/Kalshi forward legs as auxiliary binary training rows (pregame features only)
    aux = []
    for rel, srcname, only_kalshi in [("freebuff_runs/fs_parlay_legs.parquet", "hist_book", False),
                                      ("freebuff_runs/fs_parlay_forward_legs.parquet", "fwd_kalshi_legs", True)]:
        f = pd.read_parquet(os.path.join(dd, rel))
        f["date"] = f["date"].astype(str).str[:10]
        f = f[f["date"] < CUTOFF]
        if only_kalshi:
            f = f[f["price_source"].astype(str) == "kalshi_ask"]
        f["sport"] = f["sport"].map(norm_sport)
        f = f[f["sport"].isin(CORE)]
        f["ask"] = num(f["ask"]); f["hit"] = num(f["hit"])
        f = f[(f["ask"] >= 0.6) & (f["ask"] < 1) & f["hit"].isin([0, 1])]
        o = pd.DataFrame({"source": srcname, "sport": f["sport"].values, "date": f["date"].values,
                          "game": (f["sport"] + ":" + f["gid"].astype(str)).values,
                          "side": f["side"].astype(str).str.lower().values,
                          "market_family": [market_family(None, m) for m in f["market"]],
                          "ask": f["ask"].values, "hit": f["hit"].astype(int).values,
                          "model_p": num(f["f_p_model"]).values, "thr": num(f["line"]).values,
                          "protected": 0.0, "real_kalshi": 1.0 if only_kalshi else 0.0})
        aux.append(o)
    aux = pd.concat(aux, ignore_index=True)
    if args.smoke:
        aux = aux.sample(min(len(aux), 30000), random_state=0)
    aux = finish_features(aux)
    aux["bust"] = 1 - aux["hit"]
    assert (aux["date"] < CUTOFF).all()
    date_ranges["aux_hist_and_fwd_kalshi"] = {"min": str(aux["date"].min()), "max": str(aux["date"].max()), "rows": int(len(aux))}

    real = priced[priced["ask"] >= 0.5].copy()
    real["source"] = "real_kalshi_dedup"; real["real_kalshi"] = 1.0
    real["bust"] = 1 - real["hit"]
    levels = {c: sorted(set(real[c].unique()) | set(aux[c].unique())) for c in FEATS_CAT}
    feature_list = FEATS_NUM + [f"{c}={lv}" for c in FEATS_CAT for lv in levels[c]]

    real_dates = sorted(real["date"].unique())
    pre_dates = [d for d in real_dates if d < FORWARD_START]
    nblocks = 2 if args.smoke else 4
    blocks = [list(b) for b in np.array_split(np.array(pre_dates), nblocks)] if pre_dates else []
    folds = [{"name": f"wf{i+1}", "start": b[0], "end": b[-1], "kind": "wf"} for i, b in enumerate(blocks) if len(b)]
    folds.append({"name": "forward", "start": FORWARD_START, "end": "2026-12-26", "kind": "forward"})
    for i, f in enumerate(folds):
        f["order"] = i
    log("folds", json.dumps(folds))
    seeds = [0, 1] if args.smoke else [0, 1, 2, 3, 4]
    oos_parts = []; fold_reports = []; cause_reports = []; importances = {}
    cause_idx = {c: i for i, c in enumerate(CAUSES)}
    for fd in folds:
        tr_real = real[real["date"] < fd["start"]]
        tr_aux = aux[aux["date"] < fd["start"]]
        te = real[(real["date"] >= fd["start"]) & (real["date"] <= fd["end"])]
        te_games = set(te["game"])
        tr_real = tr_real[~tr_real["game"].isin(te_games)]
        tr_aux = tr_aux[~tr_aux["game"].isin(te_games)]
        overlap = len((set(tr_real["game"]) | set(tr_aux["game"])) & te_games)
        assert overlap == 0
        assert (len(tr_real) == 0 or tr_real["date"].max() < fd["start"]) and (len(tr_aux) == 0 or tr_aux["date"].max() < fd["start"])
        if len(te) == 0 or pd.concat([tr_real["bust"], tr_aux["bust"]]).nunique() < 2:
            log("skip fold", fd); continue
        tr = pd.concat([tr_aux, tr_real], ignore_index=True, sort=False)
        w = np.where(tr["real_kalshi"].values == 1, 4.0, 1.0) * np.where(tr["protected"].values == 1, 4.0, 1.0)
        Xtr = design(tr, levels); Xte = design(te, levels)
        btr = np.log(np.clip(1 - tr["ask"].values, 0.01, 0.99) / np.clip(tr["ask"].values, 0.01, 0.99)).astype(np.float32)
        bte = np.log(np.clip(1 - te["ask"].values, 0.01, 0.99) / np.clip(te["ask"].values, 0.01, 0.99)).astype(np.float32)
        t1 = time.time()
        preds, imp, _ = fit_binary(Xtr, tr["bust"].values.astype(int), w, btr, Xte, bte, gpu, device, args.smoke, seeds)
        part = te[["leg_key", "ticker", "side", "sport", "date", "game", "market_family", "protected", "ask", "ask_band", "hit", "bust",
                   "cause", "thr", "base", "game_code", "subj"]].copy()
        part["fold"] = fd["name"]; part["kind"] = fd["kind"]; part["fold_order"] = fd["order"]
        for k, v in preds.items():
            part["p_" + k + "_bust"] = np.asarray(v, float)
        part["p_market_bust"] = 1 - te["ask"].values
        # multiclass cause model (diagnostic labels; rows with known cause)
        trc = tr_real[tr_real["cause"].isin(CAUSES)]
        tec_mask = te["cause"].isin(CAUSES).values
        cm = None
        if len(trc) > 200 and trc["cause"].nunique() >= 2:
            yc = trc["cause"].map(cause_idx).values.astype(int)
            # CatBoost multiclass needs every class index present: add zero-weight anchor rows for absent classes
            missing = [ci for ci in range(len(CAUSES)) if ci not in set(yc.tolist())]
            if missing:
                anchors = pd.concat([trc.iloc[[0]]] * len(missing), ignore_index=True)
                trc = pd.concat([trc.reset_index(drop=True), anchors], ignore_index=True)
                yc = np.concatenate([yc, np.array(missing, dtype=int)])
                anchor_w = np.zeros(len(missing))
            else:
                anchor_w = np.zeros(0)
            wc = np.concatenate([np.where(trc["protected"].values[:len(trc) - len(anchor_w)] == 1, 4.0, 1.0), anchor_w])
            prior = np.bincount(yc, weights=wc, minlength=len(CAUSES)).astype(float) + 1.0
            prior = np.log(prior / prior.sum())
            Xc = design(trc, levels)
            bc = np.tile(prior, (len(trc), 1)).astype(np.float32)
            bce = np.tile(prior, (len(te), 1)).astype(np.float32)
            try:
                cm = fit_multiclass(Xc, yc, wc, bc, Xte, bce, gpu, device, args.smoke, len(CAUSES))
            except Exception as e:
                log("multiclass failed", repr(e)); cm = None
        if cm is not None:
            for k, v in cm.items():
                for ci, cn in enumerate(CAUSES):
                    part[f"pc_{k}_{cn}"] = v[:, ci]
            part["p_ens_bust_from_cause"] = 1 - cm["ens"][:, 0]
        oos_parts.append(part)
        importances[fd["name"]] = imp
        fr = {"fold": fd["name"], "kind": fd["kind"], "test_start": fd["start"], "test_end": fd["end"],
              "train_aux_n": int(len(tr_aux)), "train_real_n": int(len(tr_real)), "train_protected_n": int((tr_real["protected"] == 1).sum()),
              "test_n": int(len(te)), "test_protected_n": int((te["protected"] == 1).sum()), "game_overlap": overlap,
              "train_max_date": str(tr["date"].max()), "secs": round(time.time() - t1, 1)}
        for sl_name, mask in [("main_all", te["sport"].isin(MAIN).values), ("main_protected", (te["sport"].isin(MAIN) & (te["protected"] == 1)).values),
                              ("ncaab_shadow", (te["sport"] == "NCAAB").values)]:
            if mask.sum() == 0:
                continue
            sub = part[mask]
            fr[sl_name] = {"n": int(len(sub)), "bust_rate": float(sub["bust"].mean())}
            for k in ["market", "xgb", "cat", "mlp", "ens"]:
                col = "p_market_bust" if k == "market" else f"p_{k}_bust"
                fr[sl_name][f"{k}_logloss"] = logloss(sub["bust"], sub[col]); fr[sl_name][f"{k}_auc"] = auc(sub["bust"], sub[col])
            if cm is not None and tec_mask.any():
                m2 = mask & tec_mask
                if m2.sum():
                    yk = te.loc[m2, "cause"].map(cause_idx).values.astype(int)
                    P = cm["ens"][m2]
                    fr[sl_name]["cause_n"] = int(m2.sum())
                    fr[sl_name]["cause_multiclass_logloss_ens"] = float(-np.mean(np.log(np.clip(P[np.arange(len(yk)), yk], 1e-6, 1))))
                    pr = np.bincount(trc["cause"].map(cause_idx).values.astype(int), minlength=len(CAUSES)).astype(float) + 1
                    pr /= pr.sum()
                    fr[sl_name]["cause_multiclass_logloss_prior"] = float(-np.mean(np.log(pr[yk])))
                    bust_m = yk != 0
                    if bust_m.sum():
                        Pc = P[bust_m][:, 1:]
                        pred_c = Pc.argmax(1) + 1
                        fr[sl_name]["cause_of_bust_accuracy"] = float((pred_c == yk[bust_m]).mean())
                        fr[sl_name]["cause_of_bust_n"] = int(bust_m.sum())
                        fr[sl_name]["cause_of_bust_pred_dist"] = {CAUSES[i]: int((pred_c == i).sum()) for i in range(1, len(CAUSES))}
                        fr[sl_name]["cause_of_bust_true_dist"] = {CAUSES[i]: int((yk[bust_m] == i).sum()) for i in range(1, len(CAUSES))}
        fold_reports.append(fr)
        log("fold", json.dumps(fr))
    oos = pd.concat(oos_parts, ignore_index=True)
    oos.to_parquet(os.path.join(args.out_dir, "stage2_oos_predictions.parquet"), index=False)

    # ---------------- alternatives for protected legs
    prot_all = legs[(legs["protected"] == 1) & legs["hit"].notna() & legs["ask"].notna()].copy()
    alts = find_alternatives(prot_all, pool)
    prot_all = prot_all.merge(alts, on="leg_key", how="left")
    alt_cov = {"protected_legs": int(len(prot_all)),
               "with_same_player_safer_line": int(prot_all["sp_ask"].notna().sum()) if "sp_ask" in prot_all else 0,
               "with_same_player_same_line_standard": int(prot_all["ss_ask"].notna().sum()) if "ss_ask" in prot_all else 0,
               "with_other_similar_price_same_game": int(prot_all["op_ask"].notna().sum()) if "op_ask" in prot_all else 0,
               "pool_size": int(len(pool)), "pool_graded": int(pool["graded"].sum())}
    for c in ["sp_ask", "ss_ask", "op_ask"]:
        if c not in prot_all:
            prot_all[c] = np.nan; prot_all[c.replace("ask", "hit")] = np.nan
    log("alt coverage", json.dumps(alt_cov))

    # ---------------- Stage 3
    prot_oos = oos[oos["protected"] == 1].drop_duplicates("leg_key").copy()
    prot_oos = prot_oos.merge(prot_all[["leg_key"] + [c for c in ["sp_key", "sp_ask", "sp_hit", "ss_key", "ss_ask", "ss_hit", "op_key", "op_ask", "op_hit"] if c in prot_all]],
                              on="leg_key", how="left")
    stage3 = strategy_eval(prot_oos, oos.drop_duplicates("leg_key"))
    prot_oos.to_parquet(os.path.join(args.out_dir, "stage3_protected_legs_with_alternatives.parquet"), index=False)
    log("stage3 done", len(stage3), "candidates")

    # ---------------- Stage 3 gate
    cands = [r for r in stage3 if not (r["rule"] == "always" and r["strategy"] == "keep")]
    n_tests = max(1, len([r for r in cands if not r["slice"].endswith("shadow")]))
    gate_rows = []
    for r in cands:
        fw = r.get("forward", {"n": 0}); wf = r.get("wf", {"n": 0})
        # test improvement vs keep (delta), one-sided
        dt_f = fw.get("delta_t_min_cluster", float("nan")); dt_w = wf.get("delta_t_min_cluster", float("nan"))
        p_f = p_one_sided(dt_f, fw.get("delta_df")) if np.isfinite(dt_f) else float("nan")
        shadow = r["slice"].endswith("shadow")
        reasons = []
        if fw.get("played_n", 0) < GATE["forward_n_min"]: reasons.append("forward_n<50")
        if fw.get("wins", 0) < 3 or fw.get("losses", 0) < 3: reasons.append("forward_wins_or_losses<3")
        if not (np.isfinite(dt_w) and dt_w >= 2.0): reasons.append("wf_delta_cluster_t<2")
        if not (np.isfinite(dt_f) and dt_f >= 3.0): reasons.append("forward_delta_cluster_t<3")
        if not (fw.get("mean_pnl_per_contract", -1) > 0): reasons.append("forward_ev_after_fee<=0")
        if shadow: reasons.append("ncaab_shadow")
        gate_rows.append({"slice": r["slice"], "rule": r["rule"], "strategy": r["strategy"],
                          "forward_n_slice": fw.get("n_slice", 0), "forward_played_n": fw.get("played_n", 0),
                          "forward_actual_frac_flagged": fw.get("actual_frac_flagged"),
                          "forward_actual_frac_removed_or_replaced": fw.get("actual_frac_removed_or_replaced"),
                          "forward_wins": fw.get("wins", 0), "forward_losses": fw.get("losses", 0),
                          "forward_mean_pnl": fw.get("mean_pnl_per_contract"), "forward_keep_mean_pnl": fw.get("keep_mean_pnl"),
                          "forward_delta_vs_keep": fw.get("delta_vs_keep_mean"), "forward_delta_t": dt_f,
                          "wf_n_slice": wf.get("n_slice", 0), "wf_mean_pnl": wf.get("mean_pnl_per_contract"),
                          "wf_delta_vs_keep": wf.get("delta_vs_keep_mean"), "wf_delta_t": dt_w,
                          "wf_actual_frac_flagged": wf.get("actual_frac_flagged"),
                          "forward_threshold_sources": fw.get("threshold_sources"),
                          "p_forward_delta": p_f, "shadow": shadow, "reasons": reasons})
    pv = [g["p_forward_delta"] if not g["shadow"] else np.nan for g in gate_rows]
    bonf = [min(1.0, p * n_tests) if np.isfinite(p) else np.nan for p in pv]
    qs = bh(pv)
    for g, b_, q_ in zip(gate_rows, bonf, qs):
        g["bonferroni_p"] = b_; g["bh_q"] = float(q_) if np.isfinite(q_) else None
        if not (np.isfinite(b_) and b_ < 0.05): g["reasons"].append("bonferroni>=0.05")
        if not (q_ is not None and np.isfinite(q_) and q_ < 0.05): g["reasons"].append("bh_q>=0.05")
        if not g["reasons"]:
            g["status"] = "PROMOTE"
        elif g["shadow"]:
            g["status"] = "SHADOW"
        elif (np.isfinite(g["forward_delta_vs_keep"] or np.nan) and (g["forward_delta_vs_keep"] or 0) > 0 and
              np.isfinite(g["forward_delta_t"]) and g["forward_delta_t"] >= 1.5):
            g["status"] = "SHADOW"
        else:
            g["status"] = "REJECT"
    gate_summary = {"n_tests_bonferroni": n_tests, "promote": sum(g["status"] == "PROMOTE" for g in gate_rows),
                    "shadow": sum(g["status"] == "SHADOW" for g in gate_rows), "reject": sum(g["status"] == "REJECT" for g in gate_rows)}
    log("gate", json.dumps(gate_summary))

    # ---------------- Stage 4 MC
    stage4 = run_mc(dd, raw, legs, prot_all, prot_oos, device, args, price_map, oos)
    log("stage4 done", json.dumps({k: v for k, v in stage4.items() if k in ("tickets", "total_trials", "rhos")}))

    rep = {"version": VERSION, "smoke": bool(args.smoke), "gpu": gpu_name, "cuda_used": bool(gpu), "script_sha256": script_sha,
           "holdout_rule": "all inputs filtered and asserted date < 2026-12-27; forward window 2026-12-18..2026-12-26",
           "inputs": inputs, "date_ranges": date_ranges, "coverage": coverage,
           "features": feature_list, "excluded_leakage_columns_postgame_labels_only": LEAK_COLS,
           "model_weights": "aux book rows 1.0; real Kalshi rows 4.0; Protected real rows 16.0 (binary). Cause model: Protected x4.",
           "models": {"binary_bust": "XGBoost CUDA hist (market-logit base_margin), CatBoost GPU (baseline=market logit), PyTorch residual MLP seeds " + str(seeds),
                      "cause_multiclass": "XGBoost CUDA multi:softprob, CatBoost GPU MultiClass, PyTorch MLP; classes " + str(CAUSES),
                      "ensemble": "mean of xgb, cat, mlp"},
           "folds": folds, "stage1_diagnosis": stage1, "stage2_folds": fold_reports, "feature_importance": importances,
           "alternative_coverage": alt_cov, "alternative_rules": {
               "same_player_safer_line": "same base series/game/subject/side, standard (non-PROT) listing, YES: lower threshold, NO: higher threshold, ask >= protected ask - 0.02, graded",
               "other_similar_price": f"other nonprotected graded leg in same game, different subject, |ask - protected ask| <= {SIM_PRICE_BAND}",
               "standard_same_line": "same player/stat/threshold/side standard listing (switch protection off), graded",
               "existence": "alternatives must appear in exported real Kalshi legs/listings (ticket export, legs_all, combo legs, Dec 2 scout scan, injury-lag listings)"},
           "veto_thresholds": {"method": "within-slice quantile (1-frac) of ensemble bust scores from strictly earlier OOS folds, same slice; if earlier slice has < 10 scored legs, threshold = (1-frac) quantile of earlier OOS main-sport legs with ask>=0.80 (source logged per fold); actual fraction flagged is always reported", "fractions": DROP_FRACS},
           "stage3_strategies": [{k: v for k, v in r.items()} for r in stage3],
           "stage3_gate": {"gate": GATE, **gate_summary, "candidates": gate_rows},
           "stage4_parlay_mc": stage4,
           "runtime_secs": round(time.time() - T0, 1)}
    with open(os.path.join(args.out_dir, "batch08_protected_causes_report.json"), "w") as f:
        json.dump(rep, f, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    write_md(rep, os.path.join(args.out_dir, "batch08_protected_causes_report.md"))
    log("done", rep["runtime_secs"])

def run_mc(dd, raw, legs, prot_all, prot_oos, device, args, price_map, oos=None):
    tl = pd.read_csv(os.path.join(dd, "claude_handoff/real_ticket_legs_export.csv"))
    tl = tl[tl["platform"].astype(str).str.lower() == "kalshi"].copy()
    tt = pd.read_csv(os.path.join(dd, "claude_handoff/real_tickets_export.csv"))
    tt = tt[tt["platform"].astype(str).str.lower() == "kalshi"].copy()
    tt["mult"] = num(tt["fill_price_or_mult"])
    placed = pd.to_datetime(tl["time_placed_utc"], utc=True, errors="coerce")
    tc = _tick_cols(tl["market_or_ticker"].tolist())
    L = pd.DataFrame({"ticket": tl["ticket_id"].values, "ticker": tl["market_or_ticker"].values,
                      "side": tl["side"].astype(str).str.lower().replace({"more": "yes", "less": "no"}).values,
                      "sport": tl["sport"].map(norm_sport).values, "result": tl["leg_result"].astype(str).str.lower().values,
                      "prot_flag": (tl["is_protected"].astype(str).str.lower() == "yes").values,
                      "placed_date": placed.dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d").values})
    L = pd.concat([L.reset_index(drop=True), tc], axis=1)
    L["date"] = L["ev_date"].fillna(L["placed_date"])
    L["leg_key"] = L["ticker"].astype(str) + "|" + L["side"]
    L["protected"] = (L["series"].astype(str).str.contains("PROT") | L["prot_flag"]).astype(int)
    L["ask"] = [price_map.get(k, np.nan) for k in L["leg_key"]]
    L["hit"] = np.where(L["result"] == "hit", 1.0, np.where(L["result"] == "miss", 0.0, np.nan))
    L["game"] = [f"{s}:{g}" if g else f"{s}:{d}" for s, g, d in zip(L["sport"], L["game_code"], L["date"])]
    L = L.drop_duplicates(["ticket", "leg_key"])
    tinfo = L.groupby("ticket").agg(n=("leg_key", "size"), date=("date", "max"), min_date=("date", "min"),
                                    noncore=("sport", lambda s: (~s.isin(CORE)).any()),
                                    unfinished=("result", lambda s: (~s.isin(["hit", "miss", "void"])).any()),
                                    n_prot=("protected", "sum"), priced_all=("ask", lambda s: s.notna().all())).reset_index()
    tinfo = tinfo.merge(tt[["ticket_id", "mult", "result", "status"]].rename(columns={"ticket_id": "ticket", "result": "ticket_result"}), on="ticket", how="left")
    elig = tinfo[(tinfo["date"] < CUTOFF) & (~tinfo["noncore"]) & (~tinfo["unfinished"]) & tinfo["priced_all"] &
                 tinfo["mult"].notna() & (tinfo["mult"] > 1.0)].copy()
    elig["cost"] = 1.0 / elig["mult"]
    elig = elig[elig["cost"] < 1.0]
    train_t = L[L["ticket"].isin(set(elig.loc[elig["date"] < FORWARD_START, "ticket"]))]
    rhos = estimate_rhos(train_t)
    rho_same = rhos["same"]["rho"]; rho_diff = rhos["diff"]["rho"]
    prot_tickets = elig[elig["n_prot"] > 0].copy()
    if args.smoke:
        prot_tickets = prot_tickets.head(8)
    total_target = 200000 if args.smoke else max(args.mc_trials, 2000000)
    strategies = [("keep", None), ("skip", None), ("repl_same_player_safer_else_keep", None), ("repl_other_similar_else_keep", None),
                  ("repl_other_similar_else_skip", None), ("switch_to_standard_same_line_else_keep", None),
                  ("skip", "gate20"), ("repl_other_similar_else_keep", "gate20")]
    per = int(math.ceil(total_target / max(1, len(prot_tickets) * len(strategies))))
    per = max(per, 2000 if args.smoke else 20000)
    alt_lookup = {}
    for r in prot_all.itertuples(index=False):
        d = {}
        for k in ["sp", "ss", "op"]:
            kk = getattr(r, f"{k}_key", None); aa = getattr(r, f"{k}_ask", np.nan); hh = getattr(r, f"{k}_hit", np.nan)
            if isinstance(kk, str) and pd.notna(aa):
                d[f"{k}_key"] = kk; d[f"{k}_ask"] = float(aa); d[f"{k}_hit"] = float(hh) if pd.notna(hh) else np.nan
        alt_lookup[r.leg_key] = d
    score = prot_oos.set_index("leg_key")["p_ens_bust"].to_dict()
    fold_of = prot_oos.set_index("leg_key")["fold_order"].to_dict()
    max_fo = prot_oos["fold_order"].max() if len(prot_oos) else 0
    main_prev_fwd = prot_oos[(prot_oos["kind"] == "wf") & prot_oos["sport"].isin(MAIN)]["p_ens_bust"].values
    ref_fwd = oos[(oos["kind"] == "wf") & oos["sport"].isin(MAIN) & (oos["ask"] >= 0.80)]["p_ens_bust"].values
    thr_fwd = slice_threshold(main_prev_fwd, ref_fwd, 0.20)[0]
    gate20 = {}
    for k, s in score.items():
        fo = fold_of[k]
        if fo == max_fo:
            thr = thr_fwd
        else:
            ref_prev = oos[(oos["fold_order"] < fo) & oos["sport"].isin(MAIN) & (oos["ask"] >= 0.80)]["p_ens_bust"].values
            thr = slice_threshold(prot_oos[(prot_oos["fold_order"] < fo) & prot_oos["sport"].isin(MAIN)]["p_ens_bust"].values, ref_prev, 0.20)[0]
        gate20[k] = bool(np.isfinite(thr) and s >= thr)
    rows = []; trials_done = 0
    tstart = time.time()
    for ti, t in enumerate(prot_tickets.itertuples(index=False)):
        g = L[L["ticket"] == t.ticket]
        base_cost = float(t.cost)
        for si, (strat, gate) in enumerate(strategies):
            flags = gate20 if gate else {k: True for k in g["leg_key"]}
            mod, ratio, n_prot, n_changed = ticket_strategy_legs(g, strat, alt_lookup, flags)
            sname = strat + ("_gated20" if gate else "")
            fwd = bool(t.date >= FORWARD_START)
            if len(mod) == 0:
                rows.append({"ticket": t.ticket, "date": t.date, "strategy": sname, "n_legs": 0, "cost": 0.0, "mc_hit": 0.0,
                             "indep_hit": 0.0, "realized_hit": np.nan, "mc_return_per_stake": 0.0, "realized_return_per_stake": 0.0,
                             "n_prot": n_prot, "n_changed": n_changed, "trials": 0, "forward": fwd})
                continue
            cost = float(np.clip(base_cost * ratio, 1e-4, 0.999))
            asks = np.array([m[2] for m in mod], float)
            games = [m[1] for m in mod]
            hits = np.array([m[3] for m in mod], float)
            C = ticket_corr(games, rho_same, rho_diff)
            mc = sim_joint(C, asks, per, device, seed=1000 + ti * 17 + si)
            trials_done += per
            fee = float(kalshi_fee(cost))
            realized = float(np.all(hits == 1)) if np.isfinite(hits).all() else np.nan
            rows.append({"ticket": t.ticket, "date": t.date, "strategy": sname, "n_legs": len(mod),
                         "cost": cost, "fee": fee, "mc_hit": mc, "indep_hit": float(np.prod(asks)), "realized_hit": realized,
                         "mc_return_per_stake": mc / cost - 1 - fee / cost,
                         "realized_return_per_stake": (realized / cost - 1 - fee / cost) if np.isfinite(realized) else np.nan,
                         "n_prot": n_prot, "n_changed": n_changed, "trials": per, "forward": fwd, "mult": float(t.mult)})
    R = pd.DataFrame(rows)
    R.to_csv(os.path.join(args.out_dir, "stage4_ticket_mc.csv"), index=False)
    out = {"tickets": int(len(prot_tickets)), "eligible_tickets_all": int(len(elig)), "total_trials": int(trials_done),
           "trials_per_ticket_strategy": per, "rhos": rhos, "gate20_forward_threshold": thr_fwd,
           "pricing": "ticket cost = 1 / recorded real combined multiplier (fill_price_or_mult); modified tickets rescale cost by product(new leg asks)/product(old leg asks); fee = 0.07*cost*(1-cost) per contract",
           "dependence": "Gaussian copula with same-game / different-game residual correlations estimated on eligible tickets before 2026-12-18",
           "secs": round(time.time() - tstart, 1), "summary": {}}
    if len(R):
        for period, sub in [("all", R), ("forward", R[R["forward"]]), ("pre_forward", R[~R["forward"]])]:
            s = {}
            keep = sub[sub["strategy"] == "keep"].set_index("ticket")
            for strat, g in sub.groupby("strategy"):
                gi = g.set_index("ticket")
                common = gi.index.intersection(keep.index)
                d_mc = gi.loc[common, "mc_hit"].values - keep.loc[common, "mc_hit"].values
                d_ret = gi.loc[common, "mc_return_per_stake"].values - keep.loc[common, "mc_return_per_stake"].values
                dr = (gi.loc[common, "realized_return_per_stake"] - keep.loc[common, "realized_return_per_stake"]).dropna()
                if len(dr) >= 3:
                    tm, dfree, _, _ = min_cluster_t(dr.values, keep.loc[dr.index, "date"].values, dr.index.values)
                else:
                    tm = float("nan")
                s[strat] = {"tickets": int(len(g)), "mean_mc_joint_hit": float(g["mc_hit"].mean()),
                            "mean_indep_joint_hit": float(g["indep_hit"].mean()),
                            "realized_joint_hit": float(g["realized_hit"].mean()) if g["realized_hit"].notna().any() else None,
                            "mean_cost": float(g["cost"].mean()),
                            "mean_mc_return_per_stake": float(g["mc_return_per_stake"].mean()),
                            "mean_realized_return_per_stake": float(g["realized_return_per_stake"].mean()) if g["realized_return_per_stake"].notna().any() else None,
                            "delta_mc_hit_vs_keep": float(np.mean(d_mc)) if len(d_mc) else None,
                            "delta_mc_return_vs_keep": float(np.mean(d_ret)) if len(d_ret) else None,
                            "delta_realized_return_vs_keep": float(dr.mean()) if len(dr) else None,
                            "delta_realized_return_t_date_cluster": tm,
                            "tickets_changed": int((g["n_changed"] > 0).sum()), "protected_legs": int(g["n_prot"].sum()),
                            "protected_legs_changed": int(g["n_changed"].sum())}
            out["summary"][period] = s
    return out

def write_md(r, path):
    L = []
    L.append(f"# Runpod GPU Batch 08 — Protected-Leg Loss Causes & Replacement Strategies ({r['version']})")
    L.append("")
    L.append(f"- smoke: {r['smoke']}  GPU: {r['gpu']} (CUDA used: {r['cuda_used']})")
    L.append(f"- script SHA-256: {r['script_sha256']}")
    L.append(f"- holdout rule: {r['holdout_rule']}")
    L.append("- inputs:")
    for k, v in r["inputs"].items():
        L.append(f"  - {k}: {v['bytes']} bytes, mtime {v['mtime_utc']}, sha256 {v['sha256'][:16]}")
    L.append("- date ranges (min .. max, rows):")
    for k, v in r["date_ranges"].items():
        L.append(f"  - {k}: {v['min']} .. {v['max']} ({v['rows']})")
    L.append(f"- coverage: {json.dumps(r['coverage'])}")
    L.append(f"- models: {json.dumps(r['models'])}")
    L.append(f"- weights: {r['model_weights']}")
    L.append(f"- features ({len(r['features'])}): " + ", ".join(r["features"]))
    L.append(f"- postgame columns used only as diagnostic labels: {', '.join(r['excluded_leakage_columns_postgame_labels_only'])}")
    L.append("")
    L.append("## Stage 1 — Protected gap diagnosis (matched on sport, market family, side, ask band)")
    for k, d in r["stage1_diagnosis"].items():
        if k.startswith("same_line"):
            L.append(f"- {k}: " + json.dumps(d))
            continue
        L.append(f"### {k}: {d.get('label')}")
        for kk in ["protected_raw", "nonprotected_raw", "matched_strata", "protected_match_coverage", "matched",
                   "protected_by_sport", "protected_by_family", "protected_by_band", "protected_by_side",
                   "protected_bust_causes", "matched_nonprotected_bust_causes"]:
            if kk in d:
                L.append(f"- {kk}: {json.dumps(d[kk], default=str)}")
        if d.get("strata_table"):
            L.append("")
            L.append("| sport | family | side | band | n_prot | hit_prot | ask_prot | n_nonprot | hit_nonprot | ask_nonprot |")
            L.append("|---|---|---|---|---|---|---|---|---|---|")
            for s in d["strata_table"][:25]:
                L.append(f"| {s['sport']} | {s['market_family']} | {s['side']} | {s['ask_band']} | {s['n_p']} | {fmt(s['hit_p'])} | {fmt(s['ask_p'])} | {fmt(s['n_np'],0)} | {fmt(s['hit_np'])} | {fmt(s['ask_np'])} |")
        L.append("")
    L.append("## Stage 2 — walk-forward GPU models (binary bust + multiclass bust cause)")
    L.append("| fold | kind | window | train aux/real/prot | test n (prot) | overlap | main LL mkt/ens | main AUC mkt/ens | prot LL mkt/ens | prot AUC mkt/ens | cause LL ens/prior | cause-of-bust acc (n) |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for f in r["stage2_folds"]:
        m = f.get("main_all", {}); p = f.get("main_protected", {})
        L.append(f"| {f['fold']} | {f['kind']} | {f['test_start']}..{f['test_end']} | {f['train_aux_n']}/{f['train_real_n']}/{f['train_protected_n']} | {f['test_n']} ({f['test_protected_n']}) | {f['game_overlap']} | "
                 f"{fmt(m.get('market_logloss'))}/{fmt(m.get('ens_logloss'))} | {fmt(m.get('market_auc'),3)}/{fmt(m.get('ens_auc'),3)} | "
                 f"{fmt(p.get('market_logloss'))}/{fmt(p.get('ens_logloss'))} | {fmt(p.get('market_auc'),3)}/{fmt(p.get('ens_auc'),3)} | "
                 f"{fmt(p.get('cause_multiclass_logloss_ens'))}/{fmt(p.get('cause_multiclass_logloss_prior'))} | {fmt(p.get('cause_of_bust_accuracy'),3)} ({p.get('cause_of_bust_n', 0)}) |")
    for f in r["stage2_folds"]:
        p = f.get("main_protected", {})
        if "cause_of_bust_true_dist" in p:
            L.append(f"- {f['fold']} protected cause-of-bust true {json.dumps(p['cause_of_bust_true_dist'])} predicted {json.dumps(p.get('cause_of_bust_pred_dist'))}")
        s = f.get("ncaab_shadow")
        if s:
            L.append(f"- {f['fold']} NCAAB shadow: n={s['n']} LL mkt/ens {fmt(s.get('market_logloss'))}/{fmt(s.get('ens_logloss'))}")
    L.append("")
    L.append("## Stage 3 — replacement strategies at real Kalshi prices (fee 0.07*P*(1-P))")
    L.append(f"- alternative coverage: {json.dumps(r['alternative_coverage'])}")
    L.append(f"- alternative rules: {json.dumps(r['alternative_rules'])}")
    L.append(f"- veto thresholds: {json.dumps(r['veto_thresholds'])}")
    L.append("")
    L.append("| slice | rule | strategy | status | fwd slice n | fwd played n | fwd actual frac flagged | fwd frac removed/replaced | fwd W/L | fwd pnl | fwd keep pnl | fwd delta | fwd delta t | wf delta | wf delta t | wf frac flagged | bonf p | BH q | reasons |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for c in r["stage3_gate"]["candidates"]:
        L.append(f"| {c['slice']} | {c['rule']} | {c['strategy']} | {c['status']} | {c['forward_n_slice']} | {c['forward_played_n']} | {fmt(c['forward_actual_frac_flagged'],3)} | "
                 f"{fmt(c['forward_actual_frac_removed_or_replaced'],3)} | {c['forward_wins']}/{c['forward_losses']} | {fmt(c['forward_mean_pnl'])} | {fmt(c['forward_keep_mean_pnl'])} | "
                 f"{fmt(c['forward_delta_vs_keep'])} | {fmt(c['forward_delta_t'],2)} | {fmt(c['wf_delta_vs_keep'])} | {fmt(c['wf_delta_t'],2)} | {fmt(c['wf_actual_frac_flagged'],3)} | "
                 f"{fmt(c['bonferroni_p'])} | {fmt(c['bh_q'])} | {','.join(c['reasons'])} |")
    g = r["stage3_gate"]
    L.append("")
    L.append(f"- gate: PROMOTE {g['promote']} / SHADOW {g['shadow']} / REJECT {g['reject']} (Bonferroni over {g['n_tests_bonferroni']} tests)")
    L.append("")
    L.append("## Stage 4 — correlated parlay Monte Carlo")
    s4 = r["stage4_parlay_mc"]
    L.append(f"- protected tickets: {s4.get('tickets')} (eligible real Kalshi tickets: {s4.get('eligible_tickets_all')}); total MC trials: {s4.get('total_trials')}; trials per ticket-strategy: {s4.get('trials_per_ticket_strategy')}")
    L.append(f"- dependence: {s4.get('dependence')}; rhos: {json.dumps(s4.get('rhos'))}")
    L.append(f"- pricing: {s4.get('pricing')}")
    for period, s in s4.get("summary", {}).items():
        L.append(f"### {period}")
        L.append("| strategy | tickets | changed tickets | prot legs changed/total | MC joint hit | indep joint hit | realized joint hit | mean cost | MC return/stake | realized return/stake | d MC hit vs keep | d MC return vs keep | d realized return vs keep | t |")
        L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for strat, v in s.items():
            L.append(f"| {strat} | {v['tickets']} | {v['tickets_changed']} | {v['protected_legs_changed']}/{v['protected_legs']} | {fmt(v['mean_mc_joint_hit'])} | {fmt(v['mean_indep_joint_hit'])} | {fmt(v['realized_joint_hit'])} | "
                     f"{fmt(v['mean_cost'])} | {fmt(v['mean_mc_return_per_stake'])} | {fmt(v['mean_realized_return_per_stake'])} | {fmt(v['delta_mc_hit_vs_keep'])} | {fmt(v['delta_mc_return_vs_keep'])} | "
                     f"{fmt(v['delta_realized_return_vs_keep'])} | {fmt(v['delta_realized_return_t_date_cluster'],2)} |")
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
