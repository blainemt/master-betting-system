#!/usr/bin/env python3
"""Runpod GPU Batch 07 (batch07_v1): Joint Parlay Hit Probability & Lower-Tail Correlation Model.

Research / paper only. Reads ONLY safe exported research files from --data-dir. Never opens
production databases or live models. Core 6 sports only (NBA, NFL, NHL, NCAAB [shadow-only],
NCAAF, MLB). Every input row is filtered to event date < 2026-12-27 and asserted.

Stage 0  Real graded Kalshi multi-leg tickets (kalshi_combo_tickets/legs + legs_all + real ticket
         export for metadata). Reproduces the headline gap: realized all-hit vs prod(ask).
Stage 1  Leg-level marginal models, strictly chronological walk-forward by slate date:
         market ask baseline, walk-forward ask-bin recalibration, GPU XGBoost (CUDA),
         GPU CatBoost, GPU PyTorch leg bust-risk net. (No LightGBM.)
Stage 2  Ticket-level joint models, walk-forward by ticket slate date:
         independent prod(ask), independent prod(cal_p), Gaussian copula, Student-t copula
         (df 2.5, 3, 5, 8, 15), Clayton (bust-oriented lower-tail), one-factor slate-shock
         model, and a GPU PyTorch joint-slip neural model (offset = logit prod(ask)).
         All dependence parameters are estimated on training tickets only.
Stage 3  Gap decomposition prod(ask) -> realized: (a) marginal miscalibration, (b) same-game
         correlation drag, (c) cross-game same-slate / lower-tail shock drag, (d) leg-count
         compounding; plus residual and ex-post diagnostics.
Stage 4  Real-Kalshi-price parlay construction & filter optimizer: CUDA Monte Carlo >= 5M trials,
         exact combined-leg pricing P = prod(leg asks), taker fee 0.07*P*(1-P), realized replay
         on historical + forward real Kalshi legs, hardened promotion gate.
Stage 5  batch07_joint_parlay_report.{json,md}
"""
import argparse, hashlib, json, math, os, re, sys, time, warnings, traceback
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd
from scipy.stats import t as _tdist

T0 = time.time()
VERSION = "batch07_v1"
CUTOFF = pd.Timestamp("2026-12-27")
CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
SPORT_MAP = {"nba": "NBA", "nfl": "NFL", "nhl": "NHL", "cbb": "NCAAB", "ncaab": "NCAAB", "cfb": "NCAAF",
             "ncaaf": "NCAAF", "mlb": "MLB"}
FEE_K = 0.07
T_DFS = [2.5, 3.0, 5.0, 8.0, 15.0]
GATE = {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_clustered_t_min": 2.0,
        "forward_clustered_t_min": 3.0, "bonferroni_p_max": 0.05, "bh_q_max": 0.05,
        "positive_ev_after_fee": True, "real_market_asks_only": True, "ncaab_never_promote": True}

def rss():
    try:
        for l in open("/proc/self/status"):
            if l.startswith("VmRSS"): return int(l.split()[1]) // 1024
    except Exception:
        return -1
    return -1

def log(*a):
    print(f"[{time.time()-T0:8.1f}s] [rss {rss()}MB]", *a, flush=True)

def clip(p, lo=1e-4, hi=1 - 1e-4):
    return np.clip(np.asarray(p, dtype=np.float64), lo, hi)

def logit(p):
    p = clip(p); return np.log(p / (1 - p))

def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.asarray(x, float)))

def brier(y, p):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))

def logloss(y, p):
    p = clip(p, 1e-6, 1 - 1e-6); y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def fee_of(P):
    P = np.asarray(P, float); return FEE_K * P * (1 - P)

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def _jd(o):
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.floating,)): return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.bool_,)): return bool(o)
    if isinstance(o, (pd.Timestamp,)): return str(o)
    if isinstance(o, float) and not np.isfinite(o): return None
    if isinstance(o, np.ndarray): return o.tolist()
    if isinstance(o, (pd.Interval,)): return str(o)
    return str(o)

def jdump(obj, path):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1, default=_jd)
    os.replace(tmp, path)

def bh_qvalues(p):
    p = np.asarray(p, float); n = len(p)
    q = np.full(n, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0: return q
    idx = np.where(ok)[0]; pp = p[idx]; m = len(pp)
    order = np.argsort(pp)
    ranked = pp[order] * m / (np.arange(m) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(m); out[order] = np.minimum(ranked, 1.0)
    q[idx] = out
    return q

def clustered_t(v, groups):
    """t-stat of mean(v), cluster-robust SE."""
    v = np.asarray(v, float); groups = np.asarray(groups)
    ok = np.isfinite(v)
    v, groups = v[ok], groups[ok]
    n = len(v)
    if n < 3:
        return {"n": int(n), "clusters": 0, "mean": None, "t": None, "p_one": None}
    m = v.mean()
    s = pd.Series(v - m).groupby(pd.Series(groups).astype(str).values).sum().values
    G = len(s)
    if G < 2:
        return {"n": int(n), "clusters": int(G), "mean": round(float(m), 6), "t": None, "p_one": None}
    var = (s ** 2).sum() * (G / (G - 1.0)) / (n ** 2)
    se = math.sqrt(var) if var > 0 else float("nan")
    t = m / se if se and np.isfinite(se) and se > 0 else float("nan")
    from scipy.stats import t as tdist
    p_one = float(tdist.sf(t, G - 1)) if np.isfinite(t) else None
    return {"n": int(n), "clusters": int(G), "mean": round(float(m), 6),
            "se": round(float(se), 6) if np.isfinite(se) else None,
            "t": round(float(t), 3) if np.isfinite(t) else None, "p_one": p_one}

def min_cluster_t(v, g1, g2):
    a = clustered_t(v, g1); b = clustered_t(v, g2)
    ts = [x["t"] for x in (a, b) if x["t"] is not None]
    if not ts:
        return None, None, a, b
    if a["t"] is None or b["t"] is None:
        pick = a if a["t"] is not None else b
    else:
        pick = a if a["t"] <= b["t"] else b
    return pick["t"], pick["p_one"], a, b

# ----------------------------------------------------------------------------- parsing
MONTHS = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
EV_RE = re.compile(r"-(\d{2})([A-Z]{3})(\d{2})(\d{4})?([A-Z0-9]+)$")

def parse_event(mt):
    """Return (event_date, event_code, teams_code) from a Kalshi market ticker."""
    parts = str(mt).split("-")
    if len(parts) < 2:
        return pd.NaT, None, None
    ev = parts[1]
    m = EV_RE.match("-" + ev)
    if not m:
        return pd.NaT, ev, None
    yy, mon, dd, hhmm, teams = m.groups()
    try:
        d = pd.Timestamp(2000 + int(yy), MONTHS[mon], int(dd))
    except Exception:
        d = pd.NaT
    return d, ev, teams

def leg_kind(series):
    s = str(series).upper()
    if any(k in s for k in ["GAME", "SPREAD", "TOTAL", "TEAMTOTAL", "1H", "1Q", "2H"]):
        return "team"
    return "player"

def team_of_selection(mt, teams):
    """Team code prefix of the selection segment, matched against the event's team codes."""
    parts = str(mt).split("-")
    if len(parts) < 3 or not teams:
        return None
    sel = parts[2]
    m = re.match(r"([A-Z]+)", sel)
    if not m:
        return None
    pre = m.group(1)
    # find split of teams into two codes where pre starts with one of them
    best = None
    for k in range(2, len(teams) - 1):
        a, b = teams[:k], teams[k:]
        for c in (a, b):
            if pre.startswith(c) and (best is None or len(c) > len(best)):
                best = c
    if best is None:
        for c in (teams[:len(teams)//2],):
            pass
    return best

# ----------------------------------------------------------------------------- loading
AUDIT = {}

def _audit(name, df, datecol, before):
    d = pd.to_datetime(df[datecol], errors="coerce")
    AUDIT[name] = {"rows_before_filter": int(before), "rows_after_filter": int(len(df)),
                   "min_date": str(d.min().date()) if len(df) and pd.notna(d.min()) else None,
                   "max_date": str(d.max().date()) if len(df) and pd.notna(d.max()) else None}
    if len(df):
        assert d.notna().all(), f"{name}: unparsed dates"
        assert (d < CUTOFF).all(), f"{name}: holdout violation"

def load_real_tickets(dd):
    tk = pd.read_parquet(os.path.join(dd, "kalshi_combo_tickets.parquet"))
    lg = pd.read_parquet(os.path.join(dd, "kalshi_combo_legs.parquet"))
    n0 = len(lg)
    pe = lg.market_ticker.map(parse_event)
    lg["event_date"] = [x[0] for x in pe]
    lg["event"] = [x[1] for x in pe]
    lg["teams"] = [x[2] for x in pe]
    lg["sport"] = lg.sport.astype(str).str.upper().replace({"CBB": "NCAAB", "CFB": "NCAAF"})
    # ticket-level exclusion: any leg on/after cutoff, any unparsed date, any non-core sport
    bad = lg.groupby("ticker").apply(lambda g: bool((g.event_date.isna()).any() or (g.event_date >= CUTOFF).any()
                                                    or (~g.sport.isin(CORE)).any()))
    bad_t = set(bad[bad].index)
    excl = {"tickets_total": int(lg.ticker.nunique()), "tickets_excluded_holdout_or_noncore_or_unparsed": len(bad_t)}
    lg = lg[~lg.ticker.isin(bad_t)].copy()
    tk = tk[~tk.ticker.isin(bad_t)].copy()
    _audit("kalshi_combo_legs", lg, "event_date", n0)
    # metadata from legs_all (game margin realized -> ex-post diagnostic only; minutes)
    la_rows = []
    fp = os.path.join(dd, "legs_all.jsonl")
    if os.path.exists(fp):
        with open(fp) as f:
            for line in f:
                try: la_rows.append(json.loads(line))
                except Exception: pass
    if la_rows:
        la = pd.DataFrame(la_rows)
        la["slate"] = pd.to_datetime(la["slate_date"].fillna(la["date"]), errors="coerce")
        la = la[la.slate < CUTOFF]
        la = la[["combo", "ticker", "game_margin_abs", "minutes", "dnp", "player_team", "cal_p", "model_p"]].drop_duplicates(["combo", "ticker"])
        lg = lg.merge(la, left_on=["ticker", "market_ticker"], right_on=["combo", "ticker"], how="left", suffixes=("", "_la"))
    fp = os.path.join(dd, "real_ticket_legs_export.csv")
    if os.path.exists(fp):
        rt = pd.read_csv(fp)
        rt = rt[rt.platform == "kalshi"].copy()
        rt["key"] = rt.ticket_id.astype(str).str.replace("KXMVECROSSCATEGORY0-", "KXMVECROSSCATEGORY-", regex=False)
        rt["placed"] = pd.to_datetime(rt.time_placed_utc, errors="coerce", utc=True)
        rt = rt[["key", "leg_index", "fill_price", "closing_market_price", "placed"]].drop_duplicates(["key", "leg_index"])
        lg = lg.merge(rt, left_on=["ticker", "leg_idx"], right_on=["key", "leg_index"], how="left")
    lg["ask"] = pd.to_numeric(lg.side_ask, errors="coerce")
    lg["ask_source"] = np.where(lg.ask.notna(), "side_ask", None)
    if "fill_price" in lg:
        m = lg.ask.isna() & lg.fill_price.notna()
        lg.loc[m, "ask"] = lg.loc[m, "fill_price"]; lg.loc[m, "ask_source"] = "export_fill_price"
    # same market+side real ask observed on another ticket (real Kalshi price, possibly other time)
    px = lg[lg.ask.notna()].groupby(["market_ticker", "side"]).ask.median()
    m = lg.ask.isna()
    if m.any():
        vals = [px.get((a, b), np.nan) for a, b in zip(lg.market_ticker[m], lg.side[m])]
        lg.loc[m, "ask"] = vals
        lg.loc[m & lg.ask.notna(), "ask_source"] = "same_market_other_ticket"
    lg["model_p_any"] = pd.to_numeric(lg.get("cal_p"), errors="coerce")
    for c in ["cal_p_la", "model_p", "model_p_la", "placement_p_alt"]:
        if c in lg:
            lg["model_p_any"] = lg["model_p_any"].fillna(pd.to_numeric(lg[c], errors="coerce"))
    lg["side"] = lg.side.astype(str).str.upper()
    lg["prot"] = lg.series.astype(str).str.contains("PROT").astype(int)
    lg["kind"] = [leg_kind(s) for s in lg.series]
    lg["team"] = [team_of_selection(a, b) for a, b in zip(lg.market_ticker, lg.teams)]
    lg["outcome"] = lg.outcome.astype(str)
    excl["leg_ask_sources"] = lg.ask_source.value_counts(dropna=False).to_dict()
    return tk, lg, excl

def load_forward_pool(dd):
    fp = os.path.join(dd, "fs_parlay_forward_legs.parquet")
    f = pd.read_parquet(fp)
    n0 = len(f)
    f["date"] = pd.to_datetime(f.date, errors="coerce")
    f["sport"] = f.sport.astype(str).str.upper().replace({"CBB": "NCAAB"})
    f = f[(f.date < CUTOFF) & f.sport.isin(CORE) & (f.price_source == "kalshi_ask")].copy()
    f = f[f.ask.notna() & f.hit.isin([0, 1])]
    _audit("fs_parlay_forward_legs", f, "date", n0)
    f["side"] = f.side.astype(str).str.upper()
    f["kind"] = np.where(f.market.astype(str).isin(["spread", "total", "game", "moneyline", "team_total"]), "team", "player")
    return f

def input_manifest(dd):
    out = []
    for fn in ["kalshi_combo_tickets.parquet", "kalshi_combo_legs.parquet", "kalshi_mult_rows.parquet", "legs_all.jsonl",
               "real_ticket_legs_export.csv", "fs_parlay_forward_legs.parquet", "fs_parlay_legs.parquet", "fs_nhl_dataset.parquet"]:
        p = os.path.join(dd, fn)
        if os.path.exists(p):
            st = os.stat(p)
            out.append({"file": fn, "bytes": st.st_size, "mtime_local": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(st.st_mtime)),
                        "sha256": sha256_file(p)})
        else:
            out.append({"file": fn, "missing": True})
    return out

# ----------------------------------------------------------------------------- ticket tables
def build_ticket_tables(tk, lg):
    """Ticket universe: fully graded, no unfinalized legs, all non-void legs carry a real Kalshi ask, >=2 legs."""
    legs = lg[lg.outcome != "void"].copy()
    legs["hit"] = (legs.outcome == "hit").astype(int)
    g = legs.groupby("ticker")
    agg = pd.DataFrame({
        "n_legs": g.size(),
        "unfin": g.outcome.apply(lambda s: int((s == "unfinalized").sum())),
        "all_hit": g.hit.min(),
        "n_miss": g.hit.apply(lambda s: int((s == 0).sum())),
        "ask_cov": g.ask.apply(lambda s: float(s.notna().mean())),
        "slate_date": g.event_date.min(),
        "last_date": g.event_date.max(),
        "n_dates": g.event_date.nunique(),
        "n_games": g.event.nunique(),
        "n_sports": g.sport.nunique(),
        "sports": g.sport.apply(lambda s: "+".join(sorted(set(s)))),
        "has_ncaab": g.sport.apply(lambda s: int((s == "NCAAB").any())),
    })
    agg = agg.join(tk.set_index("ticker")[["ticket_result", "graded_complete"]], how="left")
    agg["won_kalshi"] = (agg.ticket_result == "yes").astype(int)
    u = agg[(agg.unfin == 0) & (agg.graded_complete == True) & (agg.ask_cov == 1.0) & (agg.n_legs >= 2)].copy()
    u["won"] = u.all_hit.astype(int)
    u = u.sort_values(["slate_date", "ticker"])
    legs_u = legs[legs.ticker.isin(u.index)].copy()
    # headline universe (batch03 definition): all tickets whose graded hit/miss legs all carry real asks
    hl = agg[(agg.ask_cov == 1.0) & (agg.n_legs >= 2)].copy()
    return agg, u, legs_u, hl, legs

def ticket_structure_features(legs_u):
    rows = []
    for t, g in legs_u.groupby("ticker"):
        n = len(g)
        asks = g.ask.values.astype(float)
        gc = g.event.value_counts()
        sports = g.sport.value_counts(normalize=True)
        # pair counts
        sg_pairs = float((gc * (gc - 1) / 2).sum())
        tot_pairs = n * (n - 1) / 2
        ent = float(-(sports * np.log(sports)).sum())
        blow = g.ask.groupby(g.event).mean()
        rows.append({
            "ticker": t, "n_legs": n, "log_n": math.log(n),
            "mean_ask": float(asks.mean()), "min_ask": float(asks.min()), "sd_ask": float(asks.std()) if n > 1 else 0.0,
            "share_ask_lt80": float((asks < 0.80).mean()), "share_ask_ge90": float((asks >= 0.90).mean()),
            "log_prod_ask": float(np.log(clip(asks, 1e-3, 1)).sum()),
            "legs_per_game": n / max(1, g.event.nunique()), "max_legs_game": int(gc.max()),
            "same_game_pair_share": sg_pairs / max(1.0, tot_pairs),
            "n_games": int(g.event.nunique()), "n_sports": int(g.sport.nunique()), "sport_entropy": ent,
            "share_no": float((g.side == "NO").mean()), "share_prot": float(g.prot.mean()),
            "share_team": float((g.kind == "team").mean()),
            "n_dates": int(g.event_date.nunique()),
            **{f"share_{s}": float((g.sport == s).mean()) for s in CORE},
            "bust_risk_mean": float((1 - asks).mean()), "bust_risk_max": float((1 - asks).max()),
            "game_concentration_hhi": float(((gc / n) ** 2).sum()),
        })
    return pd.DataFrame(rows).set_index("ticker")

# ----------------------------------------------------------------------------- leg marginal models
LEG_NUM = ["ask", "logit_ask", "prot", "is_no", "is_team", "legs_same_game", "legs_same_team", "ticket_n", "model_p_any", "has_model_p"]

def leg_feature_frame(legs):
    d = legs.copy()
    d["logit_ask"] = logit(d.ask.fillna(0.5))
    d["is_no"] = (d.side == "NO").astype(int)
    d["is_team"] = (d.kind == "team").astype(int)
    d["legs_same_game"] = d.groupby(["ticker", "event"]).market_ticker.transform("size")
    if "team" in d:
        d["legs_same_team"] = d.groupby(["ticker", "event", "team"]).market_ticker.transform("size")
    else:
        d["legs_same_team"] = 1
    d["ticket_n"] = d.groupby("ticker").market_ticker.transform("size")
    d["has_model_p"] = d.model_p_any.notna().astype(int) if "model_p_any" in d else 0
    if "model_p_any" not in d: d["model_p_any"] = np.nan
    d["model_p_any"] = d.model_p_any.fillna(d.ask)
    for s in CORE:
        d[f"sp_{s}"] = (d.sport == s).astype(int)
    return d

LEG_FEATS = LEG_NUM + [f"sp_{s}" for s in CORE]

class AskBinCal:
    """Walk-forward recalibration: empirical hit rate by ask bin x sport, shrunk to the ask."""
    BINS = [0, 0.6, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 1.0001]
    def fit(self, d, k=150.0):
        d = d[d.ask.notna()]
        b = pd.cut(d.ask, self.BINS, right=False)
        self.glob = {}
        gg = d.groupby(b, observed=True)
        for key, s in gg:
            self.glob[str(key)] = (s.hit.sum() + k * s.ask.mean(), len(s) + k)
        self.sp = {}
        for (sp, key), s in d.groupby(["sport", b], observed=True):
            pr = self.glob.get(str(key), (s.ask.mean(), 1.0))
            prior = pr[0] / pr[1]
            self.sp[(sp, str(key))] = (s.hit.sum() + k * prior, len(s) + k)
        return self
    def predict(self, d):
        b = pd.cut(d.ask, self.BINS, right=False).astype(str)
        out = []
        for sp, key, a in zip(d.sport, b, d.ask):
            v = self.sp.get((sp, key))
            if v is None:
                v = self.glob.get(key)
            out.append(v[0] / v[1] if v is not None else a)
        return clip(np.array(out))

def train_leg_xgb(tr, gpu, rounds=400, seed=0):
    import xgboost as xgb
    X = tr[LEG_FEATS].astype(float).values; y = tr.hit.values
    prm = {"objective": "binary:logistic", "max_depth": 4, "eta": 0.05, "subsample": 0.8, "colsample_bytree": 0.8,
           "min_child_weight": 20, "lambda": 5.0, "seed": seed, "tree_method": "hist", "device": "cuda" if gpu else "cpu"}
    dtr = xgb.DMatrix(X, label=y, base_margin=logit(tr.ask.values))
    bst = xgb.train(prm, dtr, num_boost_round=rounds)
    return bst

def pred_leg_xgb(bst, d):
    import xgboost as xgb
    return clip(bst.predict(xgb.DMatrix(d[LEG_FEATS].astype(float).values, base_margin=logit(d.ask.values))))

def train_leg_cat(tr, gpu, iters=500, seed=0):
    from catboost import CatBoostClassifier, Pool
    m = CatBoostClassifier(iterations=iters, depth=5, learning_rate=0.05, l2_leaf_reg=10, loss_function="Logloss",
                           task_type="GPU" if gpu else "CPU", devices="0", random_seed=seed, verbose=False,
                           allow_writing_files=False)
    pool = Pool(tr[LEG_FEATS].astype(float).values, label=tr.hit.values, baseline=logit(tr.ask.values))
    m.fit(pool)
    return m

def pred_leg_cat(m, d):
    from catboost import Pool
    raw = m.predict(Pool(d[LEG_FEATS].astype(float).values, baseline=logit(d.ask.values)), prediction_type="RawFormulaVal")
    return clip(sigmoid(raw))

class LegNet:
    pass

def train_leg_torch(tr, device, epochs=12, seed=0, hidden=64):
    import torch, torch.nn as nn
    torch.manual_seed(seed)
    X = tr[LEG_FEATS].astype(float).fillna(0).values
    mu = X.mean(0); sd = X.std(0) + 1e-6
    Xt = torch.tensor((X - mu) / sd, dtype=torch.float32, device=device)
    base = torch.tensor(logit(tr.ask.values), dtype=torch.float32, device=device)
    y = torch.tensor(tr.hit.values, dtype=torch.float32, device=device)
    net = nn.Sequential(nn.Linear(X.shape[1], hidden), nn.SiLU(), nn.Dropout(0.1), nn.Linear(hidden, hidden // 2), nn.SiLU(),
                        nn.Linear(hidden // 2, 1)).to(device)
    nn.init.zeros_(net[-1].weight); nn.init.zeros_(net[-1].bias)
    opt = torch.optim.AdamW(net.parameters(), lr=2e-3, weight_decay=1e-3)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    n = len(y); bs = 4096
    for ep in range(epochs):
        perm = torch.randperm(n, device=device)
        net.train()
        for i in range(0, n, bs):
            idx = perm[i:i + bs]
            z = base[idx] + net(Xt[idx]).squeeze(-1)
            loss = nn.functional.binary_cross_entropy_with_logits(z, y[idx])
            opt.zero_grad(); loss.backward(); opt.step()
        sched.step()
    net.eval()
    return {"net": net, "mu": mu, "sd": sd}

def pred_leg_torch(m, d, device):
    import torch
    X = d[LEG_FEATS].astype(float).fillna(0).values
    with torch.no_grad():
        Xt = torch.tensor((X - m["mu"]) / m["sd"], dtype=torch.float32, device=device)
        z = torch.tensor(logit(d.ask.values), dtype=torch.float32, device=device) + m["net"](Xt).squeeze(-1)
        return clip(torch.sigmoid(z).cpu().numpy())

def walk_forward_blocks(dates, n_blocks, min_train_frac=0.35):
    """Split sorted unique dates into chronological blocks; first block(s) covering min_train_frac are train-only."""
    ud = np.array(sorted(pd.unique(dates)))
    start = max(1, int(len(ud) * min_train_frac))
    rest = ud[start:]
    blocks = np.array_split(rest, n_blocks) if len(rest) else []
    out = []
    for b in blocks:
        if len(b) == 0: continue
        out.append((pd.Timestamp(b[0]), pd.Timestamp(b[-1])))
    return out, pd.Timestamp(ud[start]) if len(ud) > start else None

# ----------------------------------------------------------------------------- dependence
PAIR_TYPES = ["same_team_props", "same_game_other", "cross_game_same_sport", "cross_sport"]

def pair_type_codes(g):
    """Integer pair-type matrix for legs of one ticket (vectorized)."""
    ev = pd.factorize(g.event.values)[0]
    sp = pd.factorize(g.sport.values)[0]
    n = len(g)
    if "team" in g:
        team = np.array(["__none__" if (x is None or (isinstance(x, float) and np.isnan(x))) else str(x) for x in g.team.values])
    else:
        team = np.array(["__none__"] * n)
    kind = np.asarray(g.kind.values).astype(str)
    same_game = ev[:, None] == ev[None, :]
    same_sport = sp[:, None] == sp[None, :]
    same_team = (team[:, None] == team[None, :]) & (team[:, None] != "__none__")
    player = kind == "player"
    st_props = same_team & player[:, None] & player[None, :]
    T = np.where(same_game, np.where(st_props, 0, 1), np.where(same_sport, 2, 3)).astype(np.int8)
    return T

def latent_pair_corr(ri, rj, pi, pj, rho_grid):
    """Not used; placeholder."""
    return None

def estimate_pair_dependence(legs_train, pcol="ask", max_pairs_per_ticket=20000, rng=None):
    """Pair-type dependence from training tickets: residual correlation of (hit - p), plus co-bust lift.
    Returns dict per pair type."""
    rng = rng or np.random.default_rng(7)
    acc = {k: {"n": 0, "sxy": 0.0, "sxx": 0.0, "syy": 0.0, "both_miss": 0.0, "mi": 0.0, "mj": 0.0,
               "both_hit": 0.0, "exp_both_hit": 0.0} for k in PAIR_TYPES}
    for t, g in legs_train.groupby("ticker"):
        n = len(g)
        if n < 2: continue
        T = pair_type_codes(g)
        p = clip(g[pcol].values); h = g.hit.values.astype(float)
        r = h - p
        iu = np.triu_indices(n, 1)
        tt = T[iu]; ii, jj = iu
        for c, name in enumerate(PAIR_TYPES):
            m = tt == c
            if not m.any(): continue
            a = acc[name]
            i_, j_ = ii[m], jj[m]
            a["n"] += int(m.sum())
            a["sxy"] += float((r[i_] * r[j_]).sum())
            a["sxx"] += float((r[i_] ** 2).sum()); a["syy"] += float((r[j_] ** 2).sum())
            mi = 1 - h[i_]; mj = 1 - h[j_]
            a["both_miss"] += float((mi * mj).sum()); a["mi"] += float(mi.sum()); a["mj"] += float(mj.sum())
            a["both_hit"] += float((h[i_] * h[j_]).sum()); a["exp_both_hit"] += float((p[i_] * p[j_]).sum())
    out = {}
    for name, a in acc.items():
        if a["n"] > 10 and a["sxx"] > 0 and a["syy"] > 0:
            rho = a["sxy"] / math.sqrt(a["sxx"] * a["syy"])
        else:
            rho = 0.0
        pm_i = a["mi"] / a["n"] if a["n"] else np.nan
        pm_j = a["mj"] / a["n"] if a["n"] else np.nan
        cobust = (a["both_miss"] / a["n"]) / (pm_i * pm_j) if a["n"] and pm_i > 0 and pm_j > 0 else None
        out[name] = {"pairs": a["n"], "resid_corr": float(np.clip(rho, -0.5, 0.9)),
                     "co_bust_lift": cobust,
                     "both_hit_ratio_vs_indep": (a["both_hit"] / a["exp_both_hit"]) if a["exp_both_hit"] > 0 else None}
    return out

def corr_from_types(T, dep, mode="full"):
    vals = np.array([dep[k]["resid_corr"] for k in PAIR_TYPES], dtype=float)
    C = vals[T]
    if mode == "same_game_only":
        C = np.where(T >= 2, 0.0, C)
    elif mode == "cross_game_only":
        C = np.where(T < 2, 0.0, C)
    C = np.array(C, dtype=float)
    np.fill_diagonal(C, 1.0)
    return C

_TCDF_CACHE = {}

def get_tcdf(df, device):
    key = (float(df), str(device))
    if key not in _TCDF_CACHE:
        _TCDF_CACHE[key] = TCdf(df, device)
    return _TCDF_CACHE[key]

def nearest_pd_chol(C):
    C = np.asarray(C, float)
    w, v = np.linalg.eigh(C)
    w = np.clip(w, 1e-6, None)
    C2 = v @ np.diag(w) @ v.T
    d = np.sqrt(np.diag(C2)); C2 = C2 / np.outer(d, d)
    return np.linalg.cholesky(C2 + 1e-8 * np.eye(len(C)))

class TCdf:
    def __init__(self, df, device):
        import torch
        tdist = _tdist
        grid = np.concatenate([-np.geomspace(1e-4, 100, 6000)[::-1], [0.0], np.geomspace(1e-4, 100, 6000)])
        vals = tdist.cdf(grid, df)
        self.x = torch.tensor(grid, dtype=torch.float32, device=device)
        self.y = torch.tensor(vals, dtype=torch.float32, device=device)
    def __call__(self, z):
        import torch
        z = z.clamp(-100, 100)
        idx = torch.searchsorted(self.x, z.contiguous()).clamp(1, len(self.x) - 1)
        x0 = self.x[idx - 1]; x1 = self.x[idx]; y0 = self.y[idx - 1]; y1 = self.y[idx]
        w = (z - x0) / (x1 - x0)
        return y0 + w * (y1 - y0)

def sim_joint_copula(C, p_legs, trials, device, seed, family="gauss", df=None, chunk=250000):
    """P(all legs hit). Hit iff U_i <= p_i (U = copula uniform). family: gauss | t."""
    import torch
    n = len(p_legs)
    L = torch.tensor(nearest_pd_chol(C), dtype=torch.float32, device=device)
    p = torch.tensor(np.asarray(p_legs, np.float32), device=device)
    gen = torch.Generator(device=device); gen.manual_seed(int(seed) % (2**31 - 1))
    tcdf = get_tcdf(df, device) if family == "t" else None
    wins = 0; done = 0
    while done < trials:
        b = min(chunk, trials - done)
        z = torch.randn(b, n, generator=gen, device=device)
        x = z @ L.T
        if tcdf is not None:
            w = torch.distributions.Chi2(float(df)).sample((b,)).to(device)
            x = x / torch.sqrt(w / df)[:, None]
            u = tcdf(x)
        else:
            u = torch.special.ndtr(x)
        wins += int((u <= p[None, :]).all(dim=1).sum().item())
        done += b
    return wins / trials

def sim_joint_clayton_bust(theta, p_legs, trials, device, seed, chunk=250000, groups=None):
    """Clayton copula on bust-oriented uniforms V_i = 1 - U_i: lower-tail (joint bust) dependence.
    Leg hits iff V_i > 1 - p_i. Exchangeable Clayton; if groups given, hierarchical: shared ticket
    frailty mixed... (plain exchangeable used)."""
    import torch
    n = len(p_legs)
    p = torch.tensor(np.asarray(p_legs, np.float32), device=device)
    q = 1 - p
    gen = torch.Generator(device=device); gen.manual_seed(int(seed) % (2**31 - 1))
    wins = 0; done = 0
    theta = float(max(theta, 1e-4))
    while done < trials:
        b = min(chunk, trials - done)
        # frailty W ~ Gamma(1/theta, 1) via shape
        W = torch.distributions.Gamma(torch.tensor(1.0 / theta), torch.tensor(1.0)).sample((b,)).to(device).clamp_min(1e-12)
        E = -torch.log(torch.rand(b, n, generator=gen, device=device).clamp_min(1e-12))
        V = (1 + E / W[:, None]) ** (-1.0 / theta)
        wins += int((V > q[None, :]).all(dim=1).sum().item())
        done += b
    return wins / trials

def sim_joint_factor(p_legs, loads, trials, device, seed, chunk=250000):
    """One-factor Gaussian slate shock per factor group + idiosyncratic. loads: dict with arrays.
    Latent X_i = a_g * F_g + a_s * S_sport + a_e * G_game + sqrt(1 - a^2) eps; hit iff Phi(X) <= p."""
    import torch
    n = len(p_legs)
    p = torch.tensor(np.asarray(p_legs, np.float32), device=device)
    a_s = torch.tensor(loads["slate"], dtype=torch.float32, device=device)
    a_p = torch.tensor(loads["sport"], dtype=torch.float32, device=device)
    a_g = torch.tensor(loads["game"], dtype=torch.float32, device=device)
    sport_idx = torch.tensor(loads["sport_idx"], dtype=torch.long, device=device)
    game_idx = torch.tensor(loads["game_idx"], dtype=torch.long, device=device)
    ns = int(sport_idx.max().item()) + 1; ng = int(game_idx.max().item()) + 1
    idio = torch.sqrt(torch.clamp(1 - a_s ** 2 - a_p ** 2 - a_g ** 2, min=1e-4))
    gen = torch.Generator(device=device); gen.manual_seed(int(seed) % (2**31 - 1))
    wins = 0; done = 0
    while done < trials:
        b = min(chunk, trials - done)
        F = torch.randn(b, 1, generator=gen, device=device)
        S = torch.randn(b, ns, generator=gen, device=device)[:, sport_idx]
        G = torch.randn(b, ng, generator=gen, device=device)[:, game_idx]
        E = torch.randn(b, n, generator=gen, device=device)
        X = a_s * F + a_p * S + a_g * G + idio * E
        u = torch.special.ndtr(X)
        wins += int((u <= p[None, :]).all(dim=1).sum().item())
        done += b
    return wins / trials

def clayton_theta_from_dep(dep):
    """Map average cross-game residual correlation to a Clayton theta via Kendall tau approx (tau = 2/pi asin rho)."""
    rho = np.mean([dep["cross_game_same_sport"]["resid_corr"], dep["cross_sport"]["resid_corr"],
                   dep["same_game_other"]["resid_corr"]])
    rho = float(np.clip(rho, -0.95, 0.95))
    tau = 2 / math.pi * math.asin(rho)
    if tau <= 0:
        return 1e-3, rho, tau
    return float(2 * tau / (1 - tau)), rho, tau

# ----------------------------------------------------------------------------- stage 1: leg marginals
LEG_MODELS = ["ask", "cal_bin", "xgb_cuda", "cat_gpu", "torch_leg"]

def stage1_leg_models(legs_all_graded, device, gpu, smoke, n_blocks):
    """Walk-forward leg hit models on graded real Kalshi combo legs with real asks.
    legs_all_graded: one row per (ticket, leg), outcome hit/miss, ask present."""
    d = leg_feature_frame(legs_all_graded)
    d = d[d.ask.notna() & d.event_date.notna()].copy()
    # de-duplicate identical market legs across tickets for training? Keep all: ticket context features differ.
    blocks, wf_start = walk_forward_blocks(d.event_date.values, n_blocks, 0.35)
    oos = []
    fold_info = []
    for k, (b0, b1) in enumerate(blocks):
        tr = d[d.event_date < b0]
        te = d[(d.event_date >= b0) & (d.event_date <= b1)].copy()
        if len(te) == 0 or len(tr) < 200: continue
        te["fold"] = k
        te["p_ask"] = clip(te.ask.values)
        te["p_cal_bin"] = AskBinCal().fit(tr).predict(te)
        try:
            te["p_xgb_cuda"] = pred_leg_xgb(train_leg_xgb(tr, gpu, rounds=150 if smoke else 400), te)
        except Exception as e:
            log("xgb leg failed", e); te["p_xgb_cuda"] = te["p_cal_bin"]
        try:
            te["p_cat_gpu"] = pred_leg_cat(train_leg_cat(tr, gpu, iters=150 if smoke else 500), te)
        except Exception as e:
            log("cat leg failed", e); te["p_cat_gpu"] = te["p_cal_bin"]
        try:
            te["p_torch_leg"] = pred_leg_torch(train_leg_torch(tr, device, epochs=3 if smoke else 12), te, device)
        except Exception as e:
            log("torch leg failed", e); te["p_torch_leg"] = te["p_cal_bin"]
        oos.append(te)
        fold_info.append({"fold": k, "test_start": str(b0.date()), "test_end": str(b1.date()), "train_legs": int(len(tr)),
                          "train_max_date": str(tr.event_date.max().date()), "test_legs": int(len(te))})
        log(f"stage1 fold {k}: train {len(tr)} test {len(te)} {b0.date()}..{b1.date()}")
    oos = pd.concat(oos, ignore_index=True) if oos else pd.DataFrame()
    # final models trained on all pre-cutoff legs, for forward pool scoring
    final = {"cal": AskBinCal().fit(d)}
    try: final["xgb"] = train_leg_xgb(d, gpu, rounds=150 if smoke else 400)
    except Exception: final["xgb"] = None
    try: final["cat"] = train_leg_cat(d, gpu, iters=150 if smoke else 500)
    except Exception: final["cat"] = None
    try: final["torch"] = train_leg_torch(d, device, epochs=3 if smoke else 12)
    except Exception: final["torch"] = None
    return oos, fold_info, final, d

def leg_model_scores(oos):
    rows = []
    if len(oos) == 0: return rows
    for m in LEG_MODELS:
        c = f"p_{m}"
        if c not in oos: continue
        for sp in ["ALL"] + CORE:
            s = oos if sp == "ALL" else oos[oos.sport == sp]
            if len(s) < 20: continue
            dd = (s[c] - s.hit) ** 2 - (s.p_ask - s.hit) ** 2
            t, p, _, _ = min_cluster_t(-dd.values, s.event.values, s.event_date.astype(str).values)
            rows.append({"model": m, "sport": sp, "n": int(len(s)), "hit_rate": float(s.hit.mean()),
                         "mean_pred": float(s[c].mean()), "mean_ask": float(s.ask.mean()),
                         "brier": brier(s.hit, s[c]), "brier_ask": brier(s.hit, s.p_ask),
                         "brier_delta_vs_ask": brier(s.hit, s.p_ask) - brier(s.hit, s[c]),
                         "logloss": logloss(s.hit, s[c]), "logloss_ask": logloss(s.hit, s.p_ask),
                         "calib_gap_pred_minus_hit": float(s[c].mean() - s.hit.mean()),
                         "calib_gap_ask_minus_hit": float(s.ask.mean() - s.hit.mean()),
                         "brier_improve_clustered_t": t})
    return rows

def choose_leg_model(scores):
    best, bv = "cal_bin", -1e9
    for r in scores:
        if r["sport"] == "ALL" and r["model"] != "ask":
            if r["brier_delta_vs_ask"] > bv:
                bv, best = r["brier_delta_vs_ask"], r["model"]
    return best, bv

# ----------------------------------------------------------------------------- stage 2: joint models
def ticket_products(legs, col):
    return legs.groupby("ticker")[col].apply(lambda s: float(np.prod(clip(s.values, 1e-3, 1))))

def fit_clayton_theta_tickets(train_tickets, legs_train, pcol, device, trials, seed=11):
    """Choose Clayton theta maximizing training ticket log-likelihood over a grid (train only)."""
    grid = [1e-3, 0.05, 0.1, 0.2, 0.35, 0.5, 0.75, 1.0, 1.5, 2.0]
    groups = list(legs_train.groupby("ticker"))
    if len(groups) > 160:
        idx = np.linspace(0, len(groups) - 1, 160).astype(int)
        groups = [groups[i] for i in idx]
    best = (None, -1e18); table = []
    for th in grid:
        ll = 0.0
        for t, g in groups:
            pw = sim_joint_clayton_bust(th, clip(g[pcol].values), trials, device, seed + hash(t) % 1000)
            y = float(train_tickets.loc[t, "won"]) if t in train_tickets.index else 0.0
            pw = min(max(pw, 1e-5), 1 - 1e-5)
            ll += y * math.log(pw) + (1 - y) * math.log(1 - pw)
        table.append({"theta": th, "train_loglik": ll})
        if ll > best[1]: best = (th, ll)
    return best[0], table

def fit_factor_loadings(dep):
    """Convert pair-type residual correlations into factor loadings (variance shares)."""
    r_same = max(0.0, np.mean([dep["same_team_props"]["resid_corr"], dep["same_game_other"]["resid_corr"]]))
    r_cg_sp = max(0.0, dep["cross_game_same_sport"]["resid_corr"])
    r_xs = max(0.0, dep["cross_sport"]["resid_corr"])
    a_s2 = r_xs
    a_p2 = max(0.0, r_cg_sp - r_xs)
    a_g2 = max(0.0, r_same - r_cg_sp)
    tot = a_s2 + a_p2 + a_g2
    if tot > 0.9:
        sc = 0.9 / tot; a_s2 *= sc; a_p2 *= sc; a_g2 *= sc
    return {"slate": math.sqrt(a_s2), "sport": math.sqrt(a_p2), "game": math.sqrt(a_g2)}

def factor_loads_for_ticket(g, fl):
    sp_codes, sport_idx = np.unique(g.sport.values, return_inverse=True)
    gm_codes, game_idx = np.unique(g.event.values, return_inverse=True)
    n = len(g)
    return {"slate": np.full(n, fl["slate"]), "sport": np.full(n, fl["sport"]), "game": np.full(n, fl["game"]),
            "sport_idx": sport_idx, "game_idx": game_idx}

JOINT_FEATS = ["log_n", "mean_ask", "min_ask", "sd_ask", "share_ask_lt80", "share_ask_ge90", "legs_per_game",
               "max_legs_game", "same_game_pair_share", "n_games", "n_sports", "sport_entropy", "share_no",
               "share_prot", "share_team", "n_dates", "bust_risk_mean", "bust_risk_max", "game_concentration_hhi",
               "cal_shift_sum", "pred_bust_disp"] + [f"share_{s}" for s in CORE]

def train_joint_torch(F, y, offset, device, epochs=300, seed=0, hidden=32, wd=3e-2):
    import torch, torch.nn as nn
    torch.manual_seed(seed)
    mu = F.mean(0); sd = F.std(0) + 1e-6
    X = torch.tensor((F - mu) / sd, dtype=torch.float32, device=device)
    off = torch.tensor(offset, dtype=torch.float32, device=device)
    yt = torch.tensor(y, dtype=torch.float32, device=device)
    net = nn.Sequential(nn.Linear(X.shape[1], hidden), nn.SiLU(), nn.Dropout(0.2), nn.Linear(hidden, hidden // 2),
                        nn.SiLU(), nn.Linear(hidden // 2, 1)).to(device)
    nn.init.zeros_(net[-1].weight); nn.init.zeros_(net[-1].bias)
    opt = torch.optim.AdamW(net.parameters(), lr=5e-3, weight_decay=wd)
    for ep in range(epochs):
        net.train()
        z = off + net(X).squeeze(-1)
        loss = nn.functional.binary_cross_entropy_with_logits(z, yt)
        opt.zero_grad(); loss.backward(); opt.step()
    net.eval()
    return {"net": net, "mu": mu, "sd": sd}

def pred_joint_torch(m, F, offset, device):
    import torch
    with torch.no_grad():
        X = torch.tensor((F - m["mu"]) / m["sd"], dtype=torch.float32, device=device)
        z = torch.tensor(offset, dtype=torch.float32, device=device) + m["net"](X).squeeze(-1)
        return torch.sigmoid(z).cpu().numpy()

def train_joint_xgb(F, y, offset, gpu, rounds=200):
    import xgboost as xgb
    prm = {"objective": "binary:logistic", "max_depth": 3, "eta": 0.05, "subsample": 0.8, "colsample_bytree": 0.8,
           "min_child_weight": 5, "lambda": 5.0, "tree_method": "hist", "device": "cuda" if gpu else "cpu"}
    return xgb.train(prm, xgb.DMatrix(F, label=y, base_margin=offset), num_boost_round=rounds)

def pred_joint_xgb(bst, F, offset):
    import xgboost as xgb
    return bst.predict(xgb.DMatrix(F, base_margin=offset))

def stage2_joint(u, legs_u, feat, leg_oos, leg_choice, device, gpu, smoke, n_blocks, trials_ticket):
    """Walk-forward ticket-level joint hit probability. Returns OOS ticket predictions."""
    legs = legs_u.copy()
    # attach OOS leg predictions (only legs in WF test blocks have them); fallback: ask
    if len(leg_oos):
        key = leg_oos[["ticker", "market_ticker", "leg_idx"] + [f"p_{m}" for m in LEG_MODELS if f"p_{m}" in leg_oos]]
        key = key.drop_duplicates(["ticker", "market_ticker", "leg_idx"])
        legs = legs.merge(key, on=["ticker", "market_ticker", "leg_idx"], how="left")
    for m in LEG_MODELS:
        c = f"p_{m}"
        if c not in legs: legs[c] = np.nan
        legs[c] = legs[c].fillna(legs.ask)
    legs["p_cal"] = legs[f"p_{leg_choice}"]
    legs["p_cal_bin"] = legs["p_cal_bin"].fillna(legs.ask)
    blocks, wf_start = walk_forward_blocks(u.slate_date.values, n_blocks, 0.35)
    out = []
    fold_info = []
    dep_log = []
    clayton_log = []
    tickets_groups = {t: g for t, g in legs.groupby("ticker")}
    for k, (b0, b1) in enumerate(blocks):
        tr_ids = u.index[u.slate_date < b0]
        # purge: training tickets whose last leg date >= test start would leak outcomes
        tr_ids = [t for t in tr_ids if u.loc[t, "last_date"] < b0]
        te_ids = u.index[(u.slate_date >= b0) & (u.slate_date <= b1)]
        if len(te_ids) == 0 or len(tr_ids) < 30: continue
        legs_tr = legs[legs.ticker.isin(tr_ids)]
        dep_ask = estimate_pair_dependence(legs_tr, "ask")
        dep_cal = estimate_pair_dependence(legs_tr, "p_cal")
        fl = fit_factor_loadings(dep_cal)
        th_dep, rho_c, tau_c = clayton_theta_from_dep(dep_cal)
        th_fit, th_table = fit_clayton_theta_tickets(u.loc[tr_ids], legs_tr, "p_cal", device,
                                                     trials=2000 if smoke else 8000)
        dep_log.append({"fold": k, "dep_ask": dep_ask, "dep_cal": dep_cal, "factor_loadings": fl})
        clayton_log.append({"fold": k, "theta_from_pairs": th_dep, "rho_mean": rho_c, "kendall_tau": tau_c,
                            "theta_ticket_mle": th_fit, "grid": th_table})
        # neural / xgb joint model on training tickets: features + offset logit(prod cal)
        Ftr_df = feat.loc[tr_ids].copy()
        prod_cal_tr = ticket_products(legs_tr, "p_cal")
        prod_ask_tr = ticket_products(legs_tr, "ask")
        Ftr_df["cal_shift_sum"] = np.log(clip(prod_cal_tr.reindex(tr_ids).values, 1e-12, 1)) - np.log(clip(prod_ask_tr.reindex(tr_ids).values, 1e-12, 1))
        bd = legs_tr.assign(bq=1 - legs_tr.p_cal).groupby("ticker").bq.std().reindex(tr_ids).fillna(0)
        Ftr_df["pred_bust_disp"] = bd.values
        Ftr = Ftr_df[JOINT_FEATS].astype(float).fillna(0).values
        ytr = u.loc[tr_ids, "won"].values.astype(float)
        off_tr = logit(clip(prod_cal_tr.reindex(tr_ids).values, 1e-6, 1 - 1e-6))
        nn_models = [train_joint_torch(Ftr, ytr, off_tr, device, epochs=60 if smoke else 300, seed=s) for s in ([0] if smoke else [0, 1, 2])]
        try:
            xgb_j = train_joint_xgb(Ftr, ytr, off_tr, gpu, rounds=60 if smoke else 200)
        except Exception as e:
            log("joint xgb failed", e); xgb_j = None
        for t in te_ids:
            g = tickets_groups[t]
            T = pair_type_codes(g)
            p_ask = clip(g.ask.values); p_cal = clip(g.p_cal.values)
            row = {"ticker": t, "fold": k, "slate_date": str(u.loc[t, "slate_date"].date()),
                   "last_date": str(u.loc[t, "last_date"].date()), "n_legs": int(len(g)),
                   "won": int(u.loc[t, "won"]), "n_miss": int(u.loc[t, "n_miss"]),
                   "sports": u.loc[t, "sports"], "has_ncaab": int(u.loc[t, "has_ncaab"]),
                   "n_games": int(u.loc[t, "n_games"]),
                   "prod_ask": float(np.prod(clip(p_ask, 1e-3, 1))),
                   "prod_cal": float(np.prod(clip(p_cal, 1e-3, 1))),
                   "prod_cal_bin": float(np.prod(clip(g.p_cal_bin.values, 1e-3, 1)))}
            for m in ["xgb_cuda", "cat_gpu", "torch_leg"]:
                row[f"prod_{m}"] = float(np.prod(clip(g[f"p_{m}"].values, 1e-3, 1)))
            sd = (hash(t) % 100000)
            Cg = corr_from_types(T, dep_cal, "full")
            Csg = corr_from_types(T, dep_cal, "same_game_only")
            Ccg = corr_from_types(T, dep_cal, "cross_game_only")
            row["gauss_cal"] = sim_joint_copula(Cg, p_cal, trials_ticket, device, sd + 1, "gauss")
            row["gauss_ask"] = sim_joint_copula(corr_from_types(T, dep_ask, "full"), p_ask, trials_ticket, device, sd + 2, "gauss")
            row["gauss_same_game_only"] = sim_joint_copula(Csg, p_cal, trials_ticket, device, sd + 3, "gauss")
            row["gauss_cross_game_only"] = sim_joint_copula(Ccg, p_cal, trials_ticket, device, sd + 4, "gauss")
            for dfv in T_DFS:
                row[f"t_df{dfv}"] = sim_joint_copula(Cg, p_cal, trials_ticket, device, sd + 5, "t", df=dfv)
            row["clayton_pairs"] = sim_joint_clayton_bust(th_dep, p_cal, trials_ticket, device, sd + 6)
            row["clayton_mle"] = sim_joint_clayton_bust(th_fit, p_cal, trials_ticket, device, sd + 7)
            row["factor_shock"] = sim_joint_factor(p_cal, factor_loads_for_ticket(g, fl), trials_ticket, device, sd + 8)
            f1 = feat.loc[[t]].copy()
            f1["cal_shift_sum"] = math.log(max(row["prod_cal"], 1e-12)) - math.log(max(row["prod_ask"], 1e-12))
            f1["pred_bust_disp"] = float(np.std(1 - p_cal)) if len(p_cal) > 1 else 0.0
            F1 = f1[JOINT_FEATS].astype(float).fillna(0).values
            off1 = np.array([logit(clip(row["prod_cal"], 1e-6, 1 - 1e-6))])
            row["neural_joint"] = float(np.mean([pred_joint_torch(m, F1, off1, device)[0] for m in nn_models]))
            row["xgb_joint"] = float(pred_joint_xgb(xgb_j, F1, off1)[0]) if xgb_j is not None else row["neural_joint"]
            out.append(row)
        fold_info.append({"fold": k, "test_start": str(b0.date()), "test_end": str(b1.date()),
                          "train_tickets": int(len(tr_ids)), "test_tickets": int(len(te_ids)),
                          "train_max_last_date": str(max(u.loc[tr_ids, "last_date"]).date()),
                          "test_wins": int(u.loc[te_ids, "won"].sum())})
        log(f"stage2 fold {k}: train tickets {len(tr_ids)} test {len(te_ids)} {b0.date()}..{b1.date()} done")
    return pd.DataFrame(out), fold_info, dep_log, clayton_log, wf_start

JOINT_MODELS = ["prod_ask", "prod_cal", "prod_cal_bin", "prod_xgb_cuda", "prod_cat_gpu", "prod_torch_leg",
                "gauss_ask", "gauss_cal", "gauss_same_game_only", "gauss_cross_game_only"] + \
               [f"t_df{d}" for d in T_DFS] + ["clayton_pairs", "clayton_mle", "factor_shock", "neural_joint", "xgb_joint"]

def joint_scores(J, fwd_start):
    rows = []
    if len(J) == 0: return rows
    J = J.copy(); J["sd"] = pd.to_datetime(J.slate_date)
    for seg, s in [("wf_oos_all", J), ("wf_oos_pre_forward", J[J.sd < fwd_start]), ("forward", J[J.sd >= fwd_start])]:
        if len(s) == 0: continue
        for m in JOINT_MODELS:
            if m not in s: continue
            p = clip(s[m].values, 1e-6, 1 - 1e-6)
            diff = (p - s.won.values) ** 2 - (clip(s.prod_ask.values, 1e-6, 1 - 1e-6) - s.won.values) ** 2
            ct = clustered_t(-diff, s.slate_date.values)
            rows.append({"segment": seg, "model": m, "tickets": int(len(s)), "wins": int(s.won.sum()),
                         "realized_hit": float(s.won.mean()), "mean_pred": float(np.mean(p)),
                         "pred_minus_realized": float(np.mean(p) - s.won.mean()),
                         "brier": brier(s.won, p), "logloss": logloss(s.won, p),
                         "brier_delta_vs_prod_ask": brier(s.won, s.prod_ask) - brier(s.won, p),
                         "logloss_delta_vs_prod_ask": logloss(s.won, s.prod_ask) - logloss(s.won, p),
                         "brier_improve_date_clustered_t": ct["t"]})
    return rows

# ----------------------------------------------------------------------------- stage 3: decomposition
def decompose(J, label):
    if len(J) == 0: return {}
    A = float(J.prod_ask.mean()); B = float(J.prod_cal.mean())
    C = float(J.gauss_same_game_only.mean()); D = float(J.gauss_cal.mean()); R = float(J.won.mean())
    gap = A - R
    comp = {"a_marginal_miscalibration": A - B, "b_same_game_correlation_drag": B - C,
            "c_cross_game_slate_shock_drag": C - D, "d_residual_incl_lower_tail_and_model_error": D - R}
    out = {"segment": label, "tickets": int(len(J)), "wins": int(J.won.sum()),
           "mean_prod_ask": A, "mean_prod_cal": B, "mean_gauss_same_game_only": C, "mean_gauss_full": D,
           "mean_factor_shock": float(J.factor_shock.mean()), "mean_clayton_mle": float(J.clayton_mle.mean()),
           "mean_neural_joint": float(J.neural_joint.mean()), "realized_all_hit": R, "gap_prod_ask_minus_realized": gap,
           "components": comp,
           "component_share_of_gap": {k: (v / gap if abs(gap) > 1e-12 else None) for k, v in comp.items()}}
    # log-space compounding view
    eps = 1e-9
    la, lb, lr = np.log(J.prod_ask.clip(eps)), np.log(J.prod_cal.clip(eps)), None
    out["log_view"] = {"mean_log_prod_ask": float(la.mean()), "mean_log_prod_cal": float(lb.mean()),
                       "mean_per_leg_log_ratio_cal_over_ask": float(((lb - la) / J.n_legs).mean())}
    bins = [0, 5, 10, 15, 20, 30, 200]
    J2 = J.copy(); J2["leg_bin"] = pd.cut(J2.n_legs, bins).astype(str)
    tab = []
    for b, s in J2.groupby("leg_bin"):
        if b == "nan": continue
        tab.append({"leg_bin": b, "tickets": int(len(s)), "wins": int(s.won.sum()), "realized": float(s.won.mean()),
                    "prod_ask": float(s.prod_ask.mean()), "prod_cal": float(s.prod_cal.mean()),
                    "gauss_same_game_only": float(s.gauss_same_game_only.mean()), "gauss_full": float(s.gauss_cal.mean()),
                    "factor_shock": float(s.factor_shock.mean()), "clayton_mle": float(s.clayton_mle.mean()),
                    "neural_joint": float(s.neural_joint.mean()),
                    "a_marginal": float(s.prod_ask.mean() - s.prod_cal.mean()),
                    "b_same_game": float(s.prod_cal.mean() - s.gauss_same_game_only.mean()),
                    "c_cross_game": float(s.gauss_same_game_only.mean() - s.gauss_cal.mean()),
                    "d_residual": float(s.gauss_cal.mean() - s.won.mean())})
    out["by_leg_count"] = tab
    # (d) leg-count compounding: slope of log gap vs legs
    try:
        from scipy.stats import linregress
        ok = (J.prod_ask > 0)
        lr_ = linregress(J.n_legs[ok], np.log(J.prod_ask[ok].clip(eps)) - np.log(J.prod_cal[ok].clip(eps)))
        out["compounding"] = {"slope_log_prodask_minus_log_prodcal_per_leg": float(lr_.slope), "r": float(lr_.rvalue),
                              "note": "positive slope = per-leg marginal overpricing compounding multiplicatively with leg count"}
    except Exception:
        pass
    return out

def cobust_diagnostics(legs, u):
    """Ex-post diagnostics: co-bust lift by pair type, miss clustering by slate, blowout link (realized margins)."""
    out = {}
    lg = legs[legs.ticker.isin(u.index)]
    dep = estimate_pair_dependence(lg, "ask")
    out["pair_dependence_all_universe_descriptive"] = dep
    # slate-level clustering: variance of slate miss rate vs binomial expectation
    d = lg.assign(miss=1 - lg.hit)
    sl = d.groupby("event_date").agg(miss_rate=("miss", "mean"), n=("miss", "size"), ask=("ask", "mean"))
    sl = sl[sl.n >= 20]
    if len(sl) > 3:
        exp_var = float(np.mean(sl.miss_rate.mean() * (1 - sl.miss_rate.mean()) / sl.n))
        out["slate_miss_rate"] = {"slates": int(len(sl)), "mean": float(sl.miss_rate.mean()), "sd_observed": float(sl.miss_rate.std()),
                                  "sd_binomial_expected": math.sqrt(exp_var),
                                  "overdispersion_ratio": float(sl.miss_rate.var() / exp_var) if exp_var > 0 else None}
        out["slate_miss_rate_series"] = [{"date": str(i.date()), "miss_rate": float(r.miss_rate), "n": int(r.n), "mean_ask": float(r.ask)} for i, r in sl.iterrows()]
    # ticket miss counts vs independent expectation
    tm = u[["n_legs", "n_miss"]].copy()
    out["ticket_miss_counts"] = {"mean_misses": float(tm.n_miss.mean()), "var_misses": float(tm.n_miss.var()),
                                 "share_zero_miss": float((tm.n_miss == 0).mean()),
                                 "share_3plus_miss": float((tm.n_miss >= 3).mean())}
    if "game_margin_abs" in lg:
        x = lg[lg.game_margin_abs.notna()]
        if len(x) > 50:
            x = x.assign(blow=pd.cut(x.game_margin_abs, [-1, 5, 12, 20, 200], labels=["<=5", "6-12", "13-20", "21+"]).astype(str))
            out["ex_post_blowout_miss_rate_DIAGNOSTIC_ONLY"] = [
                {"sport": sp, "margin_bucket": b, "legs": int(len(s)), "miss_rate": float((1 - s.hit).mean()), "mean_ask": float(s.ask.mean())}
                for (sp, b), s in x.groupby(["sport", "blow"])]
    return out

# ----------------------------------------------------------------------------- stage 4: construction optimizer
def build_leg_pool(legs_graded, fwd, final_models, device):
    """Real Kalshi leg pool: unique (market, side) graded combo legs with real asks + fs forward kalshi_ask legs."""
    a = legs_graded[legs_graded.ask.notna() & legs_graded.outcome.isin(["hit", "miss"])].copy()
    a = a.sort_values("event_date").drop_duplicates(["market_ticker", "side"])
    pool_a = pd.DataFrame({"src": "kalshi_combo_legs", "date": a.event_date.values, "sport": a.sport.values,
                           "game": a.event.values, "entity": a.market_ticker.values, "market": a.series.values,
                           "side": a.side.values, "ask": a.ask.values.astype(float), "hit": (a.outcome == "hit").astype(int).values,
                           "prot": a.prot.values, "kind": a.kind.values, "team": a.team.values,
                           "model_p_any": a.model_p_any.values})
    b = fwd.copy()
    pool_b = pd.DataFrame({"src": "fs_forward_kalshi_ask", "date": b.date.values, "sport": b.sport.values,
                           "game": b.gid.astype(str).values, "entity": (b.gid.astype(str) + "|" + b.entity.astype(str)).values,
                           "market": b.market.astype(str).values, "side": b.side.values, "ask": b.ask.values.astype(float),
                           "hit": b.hit.astype(int).values, "prot": 0, "kind": b.kind.values, "team": None,
                           "model_p_any": b.f_p_model.values if "f_p_model" in b else np.nan})
    pool = pd.concat([pool_a, pool_b], ignore_index=True)
    pool = pool[(pool.date < CUTOFF) & pool.sport.isin(CORE) & (pool.ask > 0.01) & (pool.ask < 1.0)].copy()
    pool = pool.reset_index(drop=True)  # positional indices == labels (construction stores positions)
    # score bust risk with final leg models (trained on all pre-cutoff combo legs)
    ff = pd.DataFrame({"ask": pool.ask, "sport": pool.sport, "side": pool.side, "prot": pool.prot,
                       "kind": pool.kind, "model_p_any": pool.model_p_any, "ticker": pool.src + "|" + pool.date.astype(str),
                       "event": pool.game, "team": pool.team, "market_ticker": pool.entity})
    ff = leg_feature_frame(ff)
    pool["p_cal_bin"] = final_models["cal"].predict(ff)
    preds = [pool["p_cal_bin"].values]
    for k, fn in [("xgb", pred_leg_xgb), ("cat", pred_leg_cat)]:
        if final_models.get(k) is not None:
            try: preds.append(fn(final_models[k], ff))
            except Exception as e: log("pool score fail", k, e)
    if final_models.get("torch") is not None:
        try: preds.append(pred_leg_torch(final_models["torch"], ff, device))
        except Exception as e: log("pool score fail torch", e)
    pool["p_bust_model"] = np.mean(np.vstack(preds), axis=0)
    pool["bust_risk"] = 1 - pool.p_bust_model
    _audit("optimizer_leg_pool", pool, "date", len(pool_a) + len(pool_b))
    return pool

MIXES = {
    "all_core": ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"],
    "no_ncaab": ["NBA", "NFL", "NHL", "NCAAF", "MLB"],
    "nba_only": ["NBA"],
    "nba_nhl": ["NBA", "NHL"],
    "nba_nfl": ["NBA", "NFL"],
}

def prepare_pool_arrays(pool):
    """Column arrays for fast ticket construction (avoids per-leg DataFrame lookups)."""
    return {"sport": pool.sport.values.astype(str), "ask": pool.ask.values.astype(float),
            "bust": pool.bust_risk.values.astype(float), "score": pool.p_bust_model.values.astype(float),
            "game": pd.factorize(pool.game.astype(str))[0], "entity": pd.factorize(pool.entity.astype(str))[0],
            "src": pool.src.values.astype(str), "date": pool.date.values}

def construct_tickets(pool, cfg, rng, max_tickets_per_slate=6, PA=None):
    """Build tickets from one slate's real legs under a construction rule. Returns list of leg-index arrays."""
    PA = PA or prepare_pool_arrays(pool)
    out = []
    mask = np.isin(PA["sport"], MIXES[cfg["mix"]]) & (PA["ask"] >= cfg["min_ask"])
    if cfg["bust_veto"] is not None:
        mask &= PA["bust"] <= cfg["bust_veto"]
    idx_ok = np.where(mask)[0]
    if len(idx_ok) == 0:
        return out
    keys = pd.DataFrame({"src": PA["src"][idx_ok], "date": PA["date"][idx_ok], "i": idx_ok})
    for (src, d), g in keys.groupby(["src", "date"], sort=True):
        idx_all = g.i.values
        if len(idx_all) < 3:
            continue
        score = PA["score"][idx_all]
        games = PA["game"]; ents = PA["entity"]
        for rep in range(max_tickets_per_slate):
            noise = rng.normal(0, 0.03, len(idx_all))
            order = idx_all[np.argsort(-(score + noise))]
            chosen = []; per_game = {}; per_entity = set()
            for i in order:
                e = ents[i]
                if e in per_entity:
                    continue
                gm = games[i]
                if per_game.get(gm, 0) >= cfg["max_per_game"]:
                    continue
                per_entity.add(e)
                chosen.append(i); per_game[gm] = per_game.get(gm, 0) + 1
                if len(chosen) >= cfg["leg_cap"]:
                    break
            if len(chosen) >= 3:
                out.append({"src": src, "date": d, "legs": np.array(chosen), "rep": rep})
            if len(idx_all) < cfg["leg_cap"] * 1.5:
                break
    return out

def price_ticket(asks):
    P = float(np.prod(clip(asks, 1e-3, 1)))
    fee = FEE_K * P * (1 - P)
    cost = P + fee
    return P, fee, cost, 1.0 / cost

def sim_ticket_batch_gauss(C, P, trials, device, seed):
    return sim_joint_copula(C, P, trials, device, seed)

def stage4_optimizer(pool, dep_final, fl_final, theta_final, device, smoke, total_trials_target, fwd_start):
    rng = np.random.default_rng(2026)
    grid = []
    for mix in MIXES:
        for mpg in [1, 2, 3, 5]:
            for cap in [6, 10, 15, 25, 40]:
                for mn in [0.75, 0.80, 0.85, 0.90]:
                    for veto in [None, 0.15, 0.10]:
                        grid.append({"mix": mix, "max_per_game": mpg, "leg_cap": cap, "min_ask": mn, "bust_veto": veto,
                                     "one_per_entity": True})
    if smoke:
        grid = grid[::40]
    rows = []
    tickets_out = []
    mc_trials_total = 0
    per_ticket_trials = 2000 if smoke else 20000
    mc_tickets_per_rule = 2 if smoke else 6
    PA = prepare_pool_arrays(pool)
    for ci, cfg in enumerate(grid):
        tks = construct_tickets(pool, cfg, rng, max_tickets_per_slate=3 if smoke else 6, PA=PA)
        if not tks: continue
        recs = []
        for tk in tks:
            g = pool.loc[tk["legs"]]
            asks = g.ask.values.astype(float)
            P, fee, cost, mult = price_ticket(asks)
            won = int(g.hit.min())
            rec = {"cfg": ci, "src": tk["src"], "date": tk["date"], "n_legs": len(g), "P": P, "fee": fee, "cost": cost,
                   "payout_mult_net": mult, "won": won, "pnl": (mult - 1.0) if won else -1.0,
                   "has_ncaab": int((g.sport == "NCAAB").any()), "n_games": int(g.game.nunique()),
                   "prod_cal": float(np.prod(clip(g.p_cal_bin.values, 1e-3, 1))),
                   "_legs": np.asarray(tk["legs"])}
            if len(recs) < mc_tickets_per_rule:
                gg = pd.DataFrame({"event": g.game.values, "sport": g.sport.values, "team": g.team.values, "kind": g.kind.values})
                T = pair_type_codes(gg)
                C = corr_from_types(T, dep_final, "full")
                tt = per_ticket_trials if not smoke else 2000
                rec["mc_gauss_cal"] = sim_joint_copula(C, clip(g.p_cal_bin.values), tt, device, ci * 131 + len(recs))
                rec["mc_t_df3_cal"] = sim_joint_copula(C, clip(g.p_cal_bin.values), tt, device, ci * 131 + len(recs) + 1, "t", df=3.0)
                rec["mc_clayton_cal"] = sim_joint_clayton_bust(theta_final, clip(g.p_cal_bin.values), tt, device, ci * 131 + len(recs) + 2)
                mc_trials_total += 3 * tt
            recs.append(rec)
        R = pd.DataFrame(recs)
        R["date"] = pd.to_datetime(R.date)
        for period, S in [("all", R), ("wf_hist", R[R.date < fwd_start]), ("forward", R[R.date >= fwd_start])]:
            pass
        rows.append((ci, cfg, R))
        tickets_out.append(R.assign(**{f"cfg_{k}": v for k, v in cfg.items()}))
        if ci % 50 == 0:
            log(f"stage4 cfg {ci}/{len(grid)} tickets {len(R)} mc_trials {mc_trials_total}")
    # top up MC to reach target with extra trials on constructed tickets of the best configs (done below)
    return rows, (pd.concat(tickets_out, ignore_index=True) if tickets_out else pd.DataFrame()), mc_trials_total, grid, per_ticket_trials

def mc_topup_real_tickets(rows, pool, dep_final, theta_final, device, mc_total, target, smoke):
    """Additional CUDA trials on REAL constructed tickets (their actual legs, asks and dependence structure)
    until the trial target is reached. Never simulates synthetic/fake legs."""
    topup = 0
    cands = []
    for ci, cfg, R in rows:
        if "_legs" not in R:
            continue
        for ri in range(len(R)):
            cands.append((ci, ri))
    if not cands:
        return mc_total, 0
    tt = 2000 if smoke else 50000
    k = 0
    while mc_total < target and k < 100000:
        ci, ri = cands[k % len(cands)]
        R = next(r for c, _, r in rows if c == ci)
        legs = R.iloc[ri]["_legs"]
        g = pool.loc[legs]
        gg = pd.DataFrame({"event": g.game.values, "sport": g.sport.values, "team": g.team.values, "kind": g.kind.values})
        C = corr_from_types(pair_type_codes(gg), dep_final, "full")
        p = clip(g.p_cal_bin.values)
        seed = 900000 + k
        vals = [sim_joint_copula(C, p, tt, device, seed),
                sim_joint_copula(C, p, tt, device, seed + 1, "t", df=3.0),
                sim_joint_clayton_bust(theta_final, p, tt, device, seed + 2)]
        # blend extra trials into the ticket's MC estimates if it already had them, else set them
        prev_n = R.iloc[ri].get("mc_trials", np.nan)
        cols = ["mc_gauss_cal", "mc_t_df3_cal", "mc_clayton_cal"]
        for c in cols:
            if c not in R.columns:
                R[c] = np.nan
        if np.isfinite(prev_n) and prev_n > 0:
            for c, v in zip(cols, vals):
                R.iat[ri, R.columns.get_loc(c)] = (R.iloc[ri][c] * prev_n + v * tt) / (prev_n + tt)
            R.iat[ri, R.columns.get_loc("mc_trials")] = prev_n + tt
        else:
            for c, v in zip(cols, vals):
                R.iat[ri, R.columns.get_loc(c)] = v
            if "mc_trials" not in R.columns:
                R["mc_trials"] = np.nan
            R.iat[ri, R.columns.get_loc("mc_trials")] = tt
        topup += 3 * tt
        mc_total += 3 * tt
        k += 1
    return mc_total, topup

def evaluate_rules(rows, fwd_start, pool):
    cands = []
    n_tests = len(rows)
    for ci, cfg, R in rows:
        R = R.copy()
        wf = R[R.date < fwd_start]; fw = R[R.date >= fwd_start]
        c = {"cfg_id": ci, **cfg, "n_all": int(len(R)), "wins_all": int(R.won.sum()),
             "mean_legs": float(R.n_legs.mean()), "mean_cost": float(R.cost.mean()),
             "mean_payout_mult_net": float(R.payout_mult_net.mean()),
             "realized_hit_all": float(R.won.mean()), "mean_prod_ask_all": float(R.P.mean()),
             "ev_all": float(R.pnl.mean()),
             "wf_n": int(len(wf)), "wf_wins": int(wf.won.sum()), "wf_ev": float(wf.pnl.mean()) if len(wf) else None,
             "forward_n": int(len(fw)), "forward_wins": int(fw.won.sum()),
             "forward_losses": int((fw.won == 0).sum()),
             "forward_ev": float(fw.pnl.mean()) if len(fw) else None,
             "forward_realized_hit": float(fw.won.mean()) if len(fw) else None,
             "forward_indep_prod_ask": float(fw.P.mean()) if len(fw) else None,
             "has_ncaab": bool(cfg["mix"] == "all_core" and R.has_ncaab.any()),
             "real_asks_only": True}
        for k in ["mc_gauss_cal", "mc_t_df3_cal", "mc_clayton_cal"]:
            if k in R: c[f"mean_{k}"] = float(R[k].mean())
        if "mc_gauss_cal" in R:
            c["mc_ev_gauss_after_fee"] = float((R.mc_gauss_cal * R.payout_mult_net - 1).mean())
            c["mc_ev_t3_after_fee"] = float((R.mc_t_df3_cal * R.payout_mult_net - 1).mean())
            c["mc_ev_clayton_after_fee"] = float((R.mc_clayton_cal * R.payout_mult_net - 1).mean())
        # clustered t on pnl: cluster by slate date (tickets share legs within a slate)
        t_wf, p_wf, _, _ = min_cluster_t(wf.pnl.values, wf.date.astype(str).values, wf.src.values) if len(wf) else (None, None, None, None)
        t_fw, p_fw, _, _ = min_cluster_t(fw.pnl.values, fw.date.astype(str).values, fw.src.values) if len(fw) else (None, None, None, None)
        c["wf_clustered_t"] = t_wf
        c["forward_clustered_t"] = t_fw
        c["forward_p_one"] = p_fw
        c["forward_bonf_p"] = min(1.0, p_fw * n_tests) if p_fw is not None else None
        cands.append(c)
    q = bh_qvalues([c["forward_p_one"] if c["forward_p_one"] is not None else np.nan for c in cands])
    for c, qq in zip(cands, q):
        c["forward_bh_q"] = None if not np.isfinite(qq) else float(qq)
        reasons = []
        if c["forward_n"] < GATE["forward_n_min"]: reasons.append("forward n < 50")
        if c["forward_wins"] < GATE["forward_wins_min"]: reasons.append("forward wins < 3")
        if c["forward_losses"] < GATE["forward_losses_min"]: reasons.append("forward losses < 3")
        if c["wf_clustered_t"] is None or c["wf_clustered_t"] < GATE["wf_clustered_t_min"]: reasons.append("WF clustered t < 2.0")
        if c["forward_clustered_t"] is None or c["forward_clustered_t"] < GATE["forward_clustered_t_min"]: reasons.append("forward clustered t < 3.0")
        if c["forward_bonf_p"] is None or c["forward_bonf_p"] >= 0.05: reasons.append("Bonferroni p >= 0.05")
        if c["forward_bh_q"] is None or c["forward_bh_q"] >= 0.05: reasons.append("BH q >= 0.05")
        if c["forward_ev"] is None or c["forward_ev"] <= 0: reasons.append("forward EV after fee <= 0")
        if c["wf_ev"] is None or c["wf_ev"] <= 0: reasons.append("WF EV after fee <= 0")
        if c["has_ncaab"]: reasons.append("NCAAB shadow-only")
        c["gate_fail_reasons"] = reasons
        if not reasons:
            c["status"] = "PROMOTE"
        elif (c["forward_ev"] or -1) > 0 and (c["wf_ev"] or -1) > 0 and c["forward_n"] >= 20:
            c["status"] = "SHADOW"
        else:
            c["status"] = "REJECT"
        if c["has_ncaab"] and c["status"] == "PROMOTE":
            c["status"] = "SHADOW"
    return cands, n_tests

# ----------------------------------------------------------------------------- reporting
def fmt(x, nd=4):
    if x is None: return "-"
    try:
        if isinstance(x, (bool, np.bool_)): return str(bool(x))
        xf = float(x)
        if not np.isfinite(xf): return "-"
        return f"{xf:.{nd}f}"
    except Exception:
        return str(x)

def write_md(rep, path):
    L = []; A = L.append
    A(f"# Runpod GPU Batch 07 — Joint Parlay Hit Probability & Lower-Tail Correlation Model ({rep['version']})\n")
    A(f"Generated {rep['generated']} PT. Research / paper only. Safe exported inputs only. Core 6 sports (NCAAB shadow-only).\n")
    A(f"- Script SHA-256: `{rep['script_sha256']}`")
    A(f"- Device: {rep['env'].get('gpu_name')} | torch {rep['env'].get('torch')} | device {rep['env'].get('device_used')}")
    A(f"- Holdout rule: all inputs filtered to event date < {CUTOFF.date()}; observed input date range "
      f"{rep['holdout']['overall_min_date']} .. {rep['holdout']['overall_max_date']}\n")
    A("## Inputs\n")
    A("| file | bytes | mtime | sha256 |"); A("|---|---|---|---|")
    for r in rep["inputs"]:
        A(f"| {r['file']} | {r.get('bytes', 'missing')} | {r.get('mtime_local', '-')} | {str(r.get('sha256', '-'))[:16]} |")
    A("\n## Input date audit\n")
    A("| source | rows before | rows after | min date | max date |"); A("|---|---|---|---|---|")
    for k, v in rep["holdout"]["audit"].items():
        A(f"| {k} | {v['rows_before_filter']} | {v['rows_after_filter']} | {v['min_date']} | {v['max_date']} |")
    h = rep["headline"]
    A("\n## Headline: real graded Kalshi combos\n")
    for k, v in h.items():
        if isinstance(v, dict) and "tickets" in v:
            A(f"- {k}: tickets {v.get('tickets')}, realized all-hit {fmt(v.get('realized_all_hit'))}, mean prod(ask) {fmt(v.get('mean_prod_ask'))}, wins {v.get('wins')}")
    A("\n## Stage 1 — leg marginal models (walk-forward OOS)\n")
    A(f"Chosen calibrated marginal for joint models: **{rep['stage1']['leg_choice']}**\n")
    A("| model | sport | n | hit | mean pred | mean ask | brier | brier ask | Δ brier | ask−hit gap |"); A("|---|---|---|---|---|---|---|---|---|---|")
    for r in rep["stage1"]["scores"]:
        A(f"| {r['model']} | {r['sport']} | {r['n']} | {fmt(r['hit_rate'])} | {fmt(r['mean_pred'])} | {fmt(r['mean_ask'])} | {fmt(r['brier'],5)} | {fmt(r['brier_ask'],5)} | {fmt(r['brier_delta_vs_ask'],5)} | {fmt(r['calib_gap_ask_minus_hit'])} |")
    A("\n## Stage 2 — ticket joint models (walk-forward OOS)\n")
    A("| segment | model | tickets | wins | realized | mean pred | pred−real | brier | logloss | Δ brier vs prod(ask) | Δ logloss |"); A("|---|---|---|---|---|---|---|---|---|---|---|")
    for r in rep["stage2"]["scores"]:
        A(f"| {r['segment']} | {r['model']} | {r['tickets']} | {r['wins']} | {fmt(r['realized_hit'])} | {fmt(r['mean_pred'])} | {fmt(r['pred_minus_realized'])} | {fmt(r['brier'],5)} | {fmt(r['logloss'],4)} | {fmt(r['brier_delta_vs_prod_ask'],5)} | {fmt(r['logloss_delta_vs_prod_ask'],4)} |")
    A("\nFolds:\n")
    for f in rep["stage2"]["folds"]:
        A(f"- fold {f['fold']}: test {f['test_start']}..{f['test_end']}, train tickets {f['train_tickets']} (max last date {f['train_max_last_date']}), test tickets {f['test_tickets']}, wins {f['test_wins']}")
    A("\nDependence estimates (last fold, training tickets only):\n")
    if rep["stage2"]["dependence"]:
        dl = rep["stage2"]["dependence"][-1]
        A("| pair type | pairs | residual corr (cal) | co-bust lift | both-hit ratio |"); A("|---|---|---|---|---|")
        for k, v in dl["dep_cal"].items():
            A(f"| {k} | {v['pairs']} | {fmt(v['resid_corr'])} | {fmt(v['co_bust_lift'],3)} | {fmt(v['both_hit_ratio_vs_indep'],3)} |")
        A(f"\nFactor loadings: {json.dumps(dl['factor_loadings'])}")
    if rep["stage2"]["clayton"]:
        cl = rep["stage2"]["clayton"][-1]
        A(f"\nClayton theta (pairs) {fmt(cl['theta_from_pairs'],3)}, ticket-MLE theta {fmt(cl['theta_ticket_mle'],3)}")
    A("\n## Stage 3 — gap decomposition\n")
    for d in rep["stage3"]["decompositions"]:
        if not d: continue
        A(f"### {d['segment']}: {d['tickets']} tickets, {d['wins']} wins\n")
        A(f"- mean prod(ask) {fmt(d['mean_prod_ask'])} → realized {fmt(d['realized_all_hit'])}; gap {fmt(d['gap_prod_ask_minus_realized'])}")
        for k, v in d["components"].items():
            A(f"- {k}: {fmt(v)} ({fmt(d['component_share_of_gap'][k], 3)} of gap)")
        A("\n| legs | tickets | wins | realized | prod ask | prod cal | SG-only | full gauss | factor | clayton | neural | (a) | (b) | (c) | (d) |")
        A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for r in d["by_leg_count"]:
            A(f"| {r['leg_bin']} | {r['tickets']} | {r['wins']} | {fmt(r['realized'])} | {fmt(r['prod_ask'])} | {fmt(r['prod_cal'])} | {fmt(r['gauss_same_game_only'])} | {fmt(r['gauss_full'])} | {fmt(r['factor_shock'])} | {fmt(r['clayton_mle'])} | {fmt(r['neural_joint'])} | {fmt(r['a_marginal'])} | {fmt(r['b_same_game'])} | {fmt(r['c_cross_game'])} | {fmt(r['d_residual'])} |")
        A("")
    s4 = rep["stage4"]
    A("## Stage 4 — real-Kalshi-price construction & filter optimizer\n")
    A(f"- CUDA MC trials simulated: {s4['mc_trials_total']} (target >= {s4['mc_trials_target']})")
    A(f"- rules evaluated: {s4['n_rules']}; constructed tickets: {s4['n_constructed_tickets']}")
    A(f"- status counts: {json.dumps(s4['status_counts'])}")
    A(f"- pricing: {s4['pricing']}\n")
    A("| cfg | mix | max/game | leg cap | min ask | bust veto | tickets | wins | mean legs | payout net | realized hit | indep prod | EV all | WF EV | fwd n | fwd wins | fwd EV | fwd t | bonf p | BH q | MC EV gauss | status |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for c in s4["top_rules"]:
        A(f"| {c['cfg_id']} | {c['mix']} | {c['max_per_game']} | {c['leg_cap']} | {c['min_ask']} | {c['bust_veto']} | {c['n_all']} | {c['wins_all']} | {fmt(c['mean_legs'],1)} | {fmt(c['mean_payout_mult_net'],2)} | {fmt(c['realized_hit_all'])} | {fmt(c['mean_prod_ask_all'])} | {fmt(c['ev_all'],3)} | {fmt(c['wf_ev'],3)} | {c['forward_n']} | {c['forward_wins']} | {fmt(c['forward_ev'],3)} | {fmt(c['forward_clustered_t'],2)} | {fmt(c['forward_bonf_p'],4)} | {fmt(c['forward_bh_q'],4)} | {fmt(c.get('mc_ev_gauss_after_fee'),3)} | {c['status']} |")
    A("\n## Promotion gate\n")
    A(json.dumps(rep["gate"]))
    A("\n## Notes\n")
    for n in rep["notes"]:
        A(f"- {n}")
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")

# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch07/data")
    ap.add_argument("--out-dir", default="/root/batch07/out")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--mc-trials", type=int, default=6000000)
    ap.add_argument("--forward-start", default="2026-12-08")
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    import torch
    gpu = torch.cuda.is_available() and not args.cpu
    device = "cuda" if gpu else "cpu"
    env = {"torch": torch.__version__, "cuda_available": torch.cuda.is_available(), "device_used": device,
           "gpu_name": torch.cuda.get_device_name(0) if torch.cuda.is_available() else None}
    for mod in ["xgboost", "catboost", "numpy", "pandas", "scipy", "sklearn", "pyarrow"]:
        try: env[mod] = __import__(mod).__version__
        except Exception as e: env[mod] = f"missing: {e}"
    log("env", json.dumps(env))
    if not gpu:
        log("WARNING: CUDA not available; running on CPU")
    if gpu:
        torch.zeros(8, device=device)
    script_sha = sha256_file(os.path.abspath(__file__))
    manifest = input_manifest(args.data_dir)
    fwd_start = pd.Timestamp(args.forward_start)
    smoke = args.smoke

    tk, lg, excl = load_real_tickets(args.data_dir)
    agg, u, legs_u, hl, legs_graded = build_ticket_tables(tk, lg)
    log("tickets", excl, "universe", len(u), "wins", int(u.won.sum()), "headline", len(hl))
    feat = ticket_structure_features(legs_u)
    headline = {"exclusions": excl}
    hl_legs = legs_graded[legs_graded.ticker.isin(hl.index)]
    headline["batch03_definition_full_real_ask"] = {
        "tickets": int(len(hl)), "wins": int(hl.all_hit.sum()), "realized_all_hit": float(hl.all_hit.mean()),
        "mean_prod_ask": float(ticket_products(hl_legs, "ask").reindex(hl.index).mean())}
    headline["model_universe_graded_complete_full_real_ask"] = {
        "tickets": int(len(u)), "wins": int(u.won.sum()), "realized_all_hit": float(u.won.mean()),
        "mean_prod_ask": float(ticket_products(legs_u, "ask").reindex(u.index).mean()),
        "min_slate_date": str(u.slate_date.min().date()), "max_last_date": str(u.last_date.max().date()),
        "kalshi_ticket_result_yes": int(u.won_kalshi.sum())}

    # stage 1
    n_blocks = 3 if smoke else 6
    legs_s1 = legs_graded[legs_graded.outcome.isin(["hit", "miss"]) & legs_graded.ask.notna()].copy()
    legs_s1["hit"] = (legs_s1.outcome == "hit").astype(int)
    leg_oos, s1_folds, final_models, s1_train = stage1_leg_models(legs_s1, device, gpu, smoke, n_blocks)
    s1_scores = leg_model_scores(leg_oos)
    leg_choice, leg_choice_gain = choose_leg_model(s1_scores)
    log("stage1 leg choice", leg_choice, leg_choice_gain)
    if len(leg_oos):
        leg_oos.to_parquet(os.path.join(args.out_dir, "batch07_stage1_leg_oos.parquet"), index=False)

    # stage 2
    trials_ticket = 3000 if smoke else 40000
    J, s2_folds, dep_log, clayton_log, wf_start = stage2_joint(u, legs_u, feat, leg_oos, leg_choice, device, gpu, smoke,
                                                               2 if smoke else 5, trials_ticket)
    if len(J):
        J.to_csv(os.path.join(args.out_dir, "batch07_stage2_ticket_joint_oos.csv"), index=False)
    s2_scores = joint_scores(J, fwd_start)
    log("stage2 OOS tickets", len(J))

    # stage 3
    decomps = []
    if len(J):
        Jd = J.copy(); Jd["sd"] = pd.to_datetime(Jd.slate_date)
        decomps.append(decompose(Jd, "wf_oos_all"))
        decomps.append(decompose(Jd[Jd.sd < fwd_start], "wf_oos_pre_forward"))
        decomps.append(decompose(Jd[Jd.sd >= fwd_start], "forward"))
    diag = cobust_diagnostics(legs_graded[legs_graded.outcome.isin(["hit", "miss"]) & legs_graded.ask.notna()].assign(
        hit=lambda d: (d.outcome == "hit").astype(int)), u)

    # stage 4
    fwd_pool = load_forward_pool(args.data_dir)
    pool = build_leg_pool(legs_graded, fwd_pool, final_models, device)
    dep_final = dep_log[-1]["dep_cal"] if dep_log else estimate_pair_dependence(
        legs_u.assign(hit=(legs_u.outcome == "hit").astype(int)), "ask")
    fl_final = fit_factor_loadings(dep_final)
    theta_final = clayton_log[-1]["theta_ticket_mle"] if clayton_log else 0.1
    target = 20000 if smoke else args.mc_trials
    rows, constructed, mc_total, grid, per_tt = stage4_optimizer(pool, dep_final, fl_final, theta_final, device, smoke, target, fwd_start)
    topup = 0
    if rows and mc_total < target:
        mc_total, topup = mc_topup_real_tickets(rows, pool, dep_final, theta_final, device, mc_total, target, smoke)
    log("stage4 mc trials", mc_total, "topup", topup)
    cands, n_tests = evaluate_rules(rows, fwd_start, pool)
    if len(constructed):
        constructed.drop(columns=[c for c in ["_legs"] if c in constructed.columns]).to_csv(os.path.join(args.out_dir, "batch07_stage4_constructed_tickets.csv"), index=False)
    status_counts = {s: sum(c["status"] == s for c in cands) for s in ["PROMOTE", "SHADOW", "REJECT"]}
    order = {"PROMOTE": 0, "SHADOW": 1, "REJECT": 2}
    top = sorted(cands, key=lambda c: (order[c["status"]], -(c["forward_ev"] if c["forward_ev"] is not None else -9)))[:40]

    dates = [v["min_date"] for v in AUDIT.values() if v["min_date"]]
    maxdates = [v["max_date"] for v in AUDIT.values() if v["max_date"]]
    for m in maxdates:
        assert pd.Timestamp(m) < CUTOFF, "holdout violation in audit"
    notes = [
        "LightGBM is not imported or used. Leg models: GPU XGBoost (device=cuda), GPU CatBoost (task_type=GPU), GPU PyTorch residual nets (offset = market logit).",
        "Ticket slate date = earliest event date among legs; training tickets are purged unless their LAST leg date is before the test block start (no outcome leakage).",
        "Real ask = side_ask; when missing, the same market+side real Kalshi ask observed on another ticket is used and flagged; tickets without full real-ask coverage are excluded from real-price joint evaluation.",
        "Ticket win = every non-void leg hit (all_hit). Voids are dropped from the ticket.",
        "Clayton is oriented on busts (V = 1 - U) so it carries lower-tail joint-bust dependence; Gaussian/t copulas use the empirical residual correlation matrix by pair type (same-team props, same-game other, cross-game same sport, cross sport).",
        "Decomposition: (a) prod(ask) - prod(cal); (b) prod(cal) - Gaussian same-game-only; (c) Gaussian same-game-only - full Gaussian; (d) full Gaussian - realized. Components are sequential and signed; positive = drag.",
        "Optimizer pricing: P = prod(leg asks) of the constructed ticket, cost = P + 0.07*P*(1-P), net payout multiple = 1/cost. No fixed target multiple is paired with unrelated legs. pnl = payout-1 if all legs hit else -1.",
        "Optimizer pool = unique real Kalshi combo legs (market+side) + fs_parlay_forward_legs real kalshi_ask legs. Constructed tickets are counterfactual tickets replayed on realized outcomes.",
        "Clustered t for rules clusters by slate date and by source; min of the two.",
        "Realized game margins (legs_all) are used only as ex-post diagnostics, never as model inputs.",
        "NCAAB is shadow-only: any rule whose mix includes NCAAB cannot be PROMOTE.",
        f"Forward segment = slate date >= {fwd_start.date()} and < {CUTOFF.date()}.",
    ]
    if topup:
        notes.append(f"MC top-up: {topup} extra CUDA trials on real constructed tickets (actual legs/asks/dependence) to reach the >= {target} trial target.")
    rep = {
        "version": VERSION, "generated": time.strftime("%Y-%m-%d %H:%M:%S"), "script_sha256": script_sha,
        "env": env, "args": vars(args), "inputs": manifest,
        "holdout": {"cutoff": str(CUTOFF.date()), "audit": AUDIT,
                    "overall_min_date": min(dates) if dates else None, "overall_max_date": max(maxdates) if maxdates else None},
        "headline": headline,
        "stage1": {"folds": s1_folds, "scores": s1_scores, "leg_choice": leg_choice, "leg_choice_brier_gain": leg_choice_gain,
                   "features": LEG_FEATS},
        "stage2": {"folds": s2_folds, "scores": s2_scores, "dependence": dep_log, "clayton": clayton_log,
                   "models": JOINT_MODELS, "trials_per_ticket_model": trials_ticket, "joint_features": JOINT_FEATS,
                   "wf_start": str(wf_start.date()) if wf_start is not None else None},
        "stage3": {"decompositions": decomps, "diagnostics": diag},
        "stage4": {"mc_trials_total": int(mc_total), "mc_trials_target": int(target), "mc_topup_trials": int(topup),
                   "trials_per_ticket_per_model": int(per_tt), "n_rules": len(cands),
                   "n_constructed_tickets": int(len(constructed)), "status_counts": status_counts,
                   "pricing": "P=prod(leg asks); fee=0.07*P*(1-P); cost=P+fee; net multiple=1/cost",
                   "pool_rows": int(len(pool)), "pool_by_src": pool.src.value_counts().to_dict(),
                   "candidates": cands, "top_rules": top, "n_tests": n_tests,
                   "dep_final": dep_final, "theta_final": theta_final},
        "gate": GATE, "notes": notes,
        "runtime_sec": round(time.time() - T0, 1),
    }
    jdump(rep, os.path.join(args.out_dir, "batch07_joint_parlay_report.json"))
    write_md(rep, os.path.join(args.out_dir, "batch07_joint_parlay_report.md"))
    with open(os.path.join(args.out_dir, "batch07.done"), "w") as f:
        f.write("ok\n")
    log("DONE", "status", status_counts, "headline", headline["batch03_definition_full_real_ask"])

if __name__ == "__main__":
    main()
