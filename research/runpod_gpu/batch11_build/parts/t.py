#!/usr/bin/env python3
"""Runpod GPU Batch 11 (batch11_v1): Execution Timing, Adverse Selection & Execution-Price Study for Protected legs and parlays.

Research / paper only. Reads ONLY safe exported research files from --data-dir. Never opens production databases
or live models. Core 6 sports only (NCAAB shadow-only). All dates < 2026-12-27 (asserted).

Stage 1  Outcomes by pregame lead time, in-game vs pregame entry, and pregame Kalshi price movement
         (recorded pregame bid/ask snapshots, research/freebuff_runs/_fbq723_snap_stage export).
Stage 2  GPU models (XGBoost CUDA, CatBoost GPU, PyTorch) on strictly decision-time information:
         bust prediction and adverse pregame price movement prediction. Strict chronological walk-forward.
Stage 3  Predeclared execution strategies on legs: buy at original time, wait for later pregame snapshot,
         limit orders (fill only if a later recorded ask <= limit), buy NO on overpriced Protected legs.
         Real recorded bids/asks used where available; otherwise labelled hypothetical sensitivity.
Stage 4  Real Kalshi combos: actual price paid vs prod(leg asks) vs joint probabilities; shortening to 2-4 legs
         and splitting long parlays into smaller tickets (leg-product approximation, labelled).
Stage 5  >= 5M CUDA Monte Carlo trials on real tickets (bootstrap of realized ticket PnL), fees 0.07*P*(1-P).
"""
import argparse, hashlib, json, math, os, re, sys, time, warnings
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

T0 = time.time()
VERSION = "batch11_v1"
CUTOFF = pd.Timestamp("2026-12-27")
CUTOFF_UTC = pd.Timestamp("2026-12-27T08:00:00Z")
CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
FEE_K = 0.07
FWD_START = pd.Timestamp("2026-12-18")
GATE = {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_clustered_t_min": 2.0,
        "forward_clustered_t_min": 3.0, "bonferroni_p_max": 0.05, "bh_q_max": 0.05,
        "positive_ev_after_fee": True, "real_market_asks_only": True, "ncaab_never_promote": True}
LIMIT_OFFSETS = [0.01, 0.02, 0.03]   # predeclared
NO_PROT_MIN_ASK = 0.80              # predeclared: Protected legs priced >= 80c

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
    if isinstance(o, set): return sorted(o)
    return str(o)

def jdump(obj, path):
    with open(path, "w") as f:
        json.dump(obj, f, indent=1, default=_jd)

def bh_qvalues(p):
    p = np.asarray(p, float)
    q = np.full(len(p), np.nan)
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
    ta, tb = a["t"], b["t"]
    if ta is None and tb is None: return None, None
    if ta is None: return tb, b["p_one"]
    if tb is None: return ta, a["p_one"]
    return (ta, a["p_one"]) if ta <= tb else (tb, b["p_one"])

def sanitize(cols):
    return [re.sub(r"[\[\]<>]", "_", str(c)) for c in cols]

def walk_forward_blocks(dates, n_blocks, min_train_frac=0.35):
    ud = np.array(sorted(pd.unique(dates)))
    start = max(1, int(len(ud) * min_train_frac))
    rest = ud[start:]
    blocks = np.array_split(rest, n_blocks) if len(rest) else []
    return [(pd.Timestamp(b[0]), pd.Timestamp(b[-1])) for b in blocks if len(b)]

AUDIT = {}

def _audit(name, df, datecol, before):
    d = pd.to_datetime(df[datecol], errors="coerce")
    AUDIT[name] = {"rows_before_filter": int(before), "rows_after_filter": int(len(df)),
                   "min_date": str(d.min().date()) if len(df) and pd.notna(d.min()) else None,
                   "max_date": str(d.max().date()) if len(df) and pd.notna(d.max()) else None}
    if len(df):
        assert d.notna().all(), f"{name}: unparsed dates"
        assert (d < CUTOFF).all(), f"{name}: holdout violation"

MONTHS = {m: i for i, m in enumerate(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}
EV_RE = re.compile(r"^(\d{2})([A-Z]{3})(\d{2})(\d{4})?([A-Z0-9]+)$")

def parse_ticker(mt):
    parts = str(mt).split("-")
    if len(parts) < 2:
        return pd.NaT, None
    m = EV_RE.match(parts[1])
    if not m:
        return pd.NaT, parts[1]
    yy, mon, dd, hhmm, teams = m.groups()
    try:
        d = pd.Timestamp(2000 + int(yy), MONTHS[mon], int(dd))
    except Exception:
        d = pd.NaT
    return d, parts[1]

def base_ticker(mt):
    """Protected series -> underlying base series ticker (price-path proxy, labelled)."""
    p = str(mt).split("-")
    p[0] = p[0].replace("PROT", "")
    return "-".join(p)

# ----------------------------------------------------------------------------- loading
def load_legs(dd):
    lg = pd.read_parquet(os.path.join(dd, "kalshi_combo_legs.parquet"))
    n0 = len(lg)
    pt = lg.market_ticker.map(parse_ticker)
    lg["event_date"] = [x[0] for x in pt]
    lg["event"] = [x[1] for x in pt]
    lg["sport"] = lg.sport.astype(str).str.upper().replace({"CBB": "NCAAB", "CFB": "NCAAF"})
    bad = lg.groupby("ticker").apply(lambda g: bool(g.event_date.isna().any() or (g.event_date >= CUTOFF).any() or (~g.sport.isin(CORE)).any()))
    bad_t = set(bad[bad].index)
    excl = {"tickets_total": int(lg.ticker.nunique()), "tickets_excluded": len(bad_t)}
    lg = lg[~lg.ticker.isin(bad_t)].copy()
    _audit("kalshi_combo_legs", lg, "event_date", n0)
    lg["side"] = lg.side.astype(str).str.lower()
    lg["series"] = lg.series.astype(str).str.upper()
    lg["prot"] = lg.series.str.contains("PROT").astype(int)
    # placement times from real ticket legs export
    rt = pd.read_csv(os.path.join(dd, "real_ticket_legs_export.csv"))
    rt = rt[rt.platform == "kalshi"].copy()
    rt["key"] = rt.ticket_id.astype(str).str.replace("KXMVECROSSCATEGORY0-", "KXMVECROSSCATEGORY-", regex=False)
    rt["placed"] = pd.to_datetime(rt.time_placed_utc, errors="coerce", utc=True)
    pe = rt.market_or_ticker.map(parse_ticker)
    rt["event_date"] = [x[0] for x in pe]
    n_rt = len(rt)
    rt = rt[rt.event_date.notna() & (rt.event_date < CUTOFF)]
    _audit("real_ticket_legs_export", rt, "event_date", n_rt)
    rt["is_prot_export"] = rt.is_protected.astype(str).str.lower().isin(["yes", "true", "1"]).astype(int)
    r1 = rt[["key", "leg_index", "placed", "fill_price", "closing_market_price", "is_prot_export"]].drop_duplicates(["key", "leg_index"])
    lg = lg.merge(r1, left_on=["ticker", "leg_idx"], right_on=["key", "leg_index"], how="left")
    # legs_all: lead time, in-game flag, placed
    rows = []
    with open(os.path.join(dd, "legs_all.jsonl")) as f:
        for line in f:
            try: rows.append(json.loads(line))
            except Exception: pass
    la = pd.DataFrame(rows)
    la["slate"] = pd.to_datetime(la["slate_date"].fillna(la["date"]), errors="coerce")
    n_la = len(la)
    la = la[la.slate < CUTOFF]
    _audit("legs_all_jsonl", la, "slate", n_la)
    la["placed_la"] = pd.to_datetime(la.placed, errors="coerce", utc=True)
    la2 = la[["combo", "ticker", "lead_h", "placed_in_game", "placed_la", "spread"]].drop_duplicates(["combo", "ticker"])
    lg = lg.merge(la2, left_on=["ticker", "market_ticker"], right_on=["combo", "ticker"], how="left", suffixes=("", "_la"))
    lg["placed"] = lg.placed.fillna(lg.placed_la)
    lg["ask"] = pd.to_numeric(lg.side_ask, errors="coerce")
    lg["ask_source"] = np.where(lg.ask.notna(), "side_ask", None)
    m = lg.ask.isna() & lg.fill_price.notna()
    lg.loc[m, "ask"] = lg.loc[m, "fill_price"]; lg.loc[m, "ask_source"] = "export_fill_price"
    px = lg[lg.ask.notna()].groupby(["market_ticker", "side"]).ask.median()
    m = lg.ask.isna()
    if m.any():
        lg.loc[m, "ask"] = [px.get((a, b), np.nan) for a, b in zip(lg.market_ticker[m], lg.side[m])]
        lg.loc[m & lg.ask.notna(), "ask_source"] = "same_market_other_ticket"
    lg["prot"] = ((lg.prot == 1) | (lg.is_prot_export.fillna(0) == 1)).astype(int)
    lg["outcome"] = lg.outcome.astype(str)
    lg["placed_in_game"] = lg.placed_in_game.map(lambda x: 1 if x is True else (0 if x is False else np.nan))
    excl["leg_ask_sources"] = {str(k): int(v) for k, v in lg.ask_source.value_counts(dropna=False).items()}
    excl["legs_with_placement_time"] = int(lg.placed.notna().sum())
    excl["legs_with_lead_h"] = int(lg.lead_h.notna().sum())
    return lg, excl

def load_snapshots(dd):
    s = pd.read_parquet(os.path.join(dd, "kalshi_pregame_snapshots.parquet"))
    n0 = len(s)
    s["snap_ts"] = pd.to_datetime(s.snapshot_id, format="%Y%m%dT%H%MZ", utc=True, errors="coerce")
    s["start"] = pd.to_datetime(s.game_start_utc, utc=True, errors="coerce")
    s["side"] = s.side.astype(str).str.lower()
    s = s[s.snap_ts.notna() & s.start.notna() & (s.start < CUTOFF_UTC) & (s.snap_ts <= s.start) & (s.pregame == True)].copy()
    s["gdate"] = s.start.dt.tz_convert("America/New_York").dt.tz_localize(None).dt.normalize()
    _audit("kalshi_pregame_snapshots", s, "gdate", n0)
    s = s[s.ask.notna() & (s.ask > 0) & (s.ask < 1)]
    s = s.sort_values(["ticker", "side", "snap_ts"]).drop_duplicates(["ticker", "side", "snap_ts"], keep="last")
    return s

def load_tickets_export(dd):
    t = pd.read_csv(os.path.join(dd, "real_tickets_export.csv"))
    t = t[t.platform == "kalshi"].copy()
    t["key"] = t.ticket_id.astype(str).str.replace("KXMVECROSSCATEGORY0-", "KXMVECROSSCATEGORY-", regex=False)
    t["placed"] = pd.to_datetime(t.time_placed_utc, errors="coerce", utc=True)
    n0 = len(t)
    t = t[t.placed.notna() & (t.placed < CUTOFF_UTC)]
    _audit("real_tickets_export", t.assign(d=t.placed.dt.tz_convert("America/Los_Angeles").dt.tz_localize(None)), "d", n0)
    return t.drop_duplicates("key")

def input_manifest(dd):
    out = []
    for fn in sorted(os.listdir(dd)):
        p = os.path.join(dd, fn)
        if os.path.isfile(p) and not fn.endswith((".db", ".sqlite", "-wal", "-shm")):
            out.append({"file": fn, "bytes": os.stat(p).st_size, "sha256": sha256_file(p)})
    return out

# ----------------------------------------------------------------------------- snapshot path features
def attach_paths(legs, snaps):
    """For each leg, use recorded pregame snapshots of its market+side (Protected legs -> base series proxy)."""
    legs = legs.copy()
    legs["snap_ticker"] = np.where(legs.prot == 1, legs.market_ticker.map(base_ticker), legs.market_ticker)
    legs["snap_proxy"] = (legs.prot == 1).astype(int)
    groups = {k: g for k, g in snaps.groupby(["ticker", "side"])}
    out = {c: [] for c in ["snap_n", "entry_snap_ask", "entry_snap_bid", "first_ask", "close_ask", "close_bid", "later_ask", "later_n",
                           "min_later_ask", "entry_snap_lead_min", "close_lead_min", "no_entry_ask", "no_close_ask", "snap_found"]}
    opp = {"yes": "no", "no": "yes"}
    for r in legs.itertuples():
        g = groups.get((r.snap_ticker, r.side))
        rec = {c: np.nan for c in out}
        rec["snap_found"] = 0; rec["snap_n"] = 0; rec["later_n"] = 0
        if g is not None and len(g):
            ts = g.snap_ts.values
            asks = g.ask.values.astype(float); bids = g.bid.values.astype(float)
            lead = g.minutes_to_tip.values.astype(float)
            rec["snap_found"] = 1; rec["snap_n"] = len(g)
            rec["first_ask"] = asks[0]
            rec["close_ask"] = asks[-1]; rec["close_bid"] = bids[-1]; rec["close_lead_min"] = lead[-1]
            if pd.notna(r.placed):
                p = np.datetime64(pd.Timestamp(r.placed).tz_convert("UTC").tz_localize(None))
                before = np.where(ts <= p)[0]
                after = np.where(ts > p)[0]
                if len(before):
                    i = before[-1]
                    rec["entry_snap_ask"] = asks[i]; rec["entry_snap_bid"] = bids[i]; rec["entry_snap_lead_min"] = lead[i]
                if len(after):
                    rec["later_n"] = len(after)
                    rec["later_ask"] = asks[after[-1]]
                    rec["min_later_ask"] = float(np.min(asks[after]))
            gn = groups.get((r.snap_ticker, opp.get(r.side, "no")))
            if gn is not None and len(gn) and pd.notna(r.placed):
                p = np.datetime64(pd.Timestamp(r.placed).tz_convert("UTC").tz_localize(None))
                b2 = np.where(gn.snap_ts.values <= p)[0]
                if len(b2): rec["no_entry_ask"] = float(gn.ask.values[b2[-1]])
                rec["no_close_ask"] = float(gn.ask.values[-1])
        for c in out:
            out[c].append(rec[c])
    for c in out:
        legs[c] = out[c]
    # lead time: prefer recorded lead_h; else minutes from placement to game start from snapshots
    st = snaps.drop_duplicates("ticker").set_index("ticker").start
    legs["game_start"] = legs.snap_ticker.map(st)
    calc = (legs.game_start - legs.placed).dt.total_seconds() / 3600.0
    legs["lead_h_use"] = legs.lead_h.astype(float)
    legs["lead_h_use"] = legs.lead_h_use.fillna(calc)
    legs["in_game"] = np.where(legs.placed_in_game.notna(), legs.placed_in_game, np.where(legs.lead_h_use.notna(), (legs.lead_h_use < 0).astype(float), np.nan))
    legs["move_entry_to_close"] = legs.close_ask - legs.entry_snap_ask
    legs["move_first_to_entry"] = legs.entry_snap_ask - legs.first_ask
    legs["snap_spread"] = legs.entry_snap_ask - legs.entry_snap_bid
    return legs

# ----------------------------------------------------------------------------- models
def train_xgb(X, y, offset, gpu, rounds=400, seed=0, depth=4):
    import xgboost as xgb
    d = xgb.DMatrix(X.values, label=y, base_margin=offset, feature_names=list(X.columns))
    params = {"objective": "binary:logistic", "max_depth": depth, "eta": 0.05, "subsample": 0.8, "colsample_bytree": 0.8,
              "min_child_weight": 5, "lambda": 2.0, "tree_method": "hist", "device": "cuda" if gpu else "cpu", "seed": seed, "verbosity": 0}
    return xgb.train(params, d, num_boost_round=rounds)

def pred_xgb(bst, X, offset):
    import xgboost as xgb
    return bst.predict(xgb.DMatrix(X.values, base_margin=offset, feature_names=list(X.columns)))

def train_cat(X, y, offset, gpu, iters=500, seed=0):
    from catboost import CatBoostClassifier, Pool
    m = CatBoostClassifier(iterations=iters, depth=5, learning_rate=0.05, l2_leaf_reg=5.0, loss_function="Logloss",
                           task_type="GPU" if gpu else "CPU", devices="0", random_seed=seed, verbose=False, allow_writing_files=False)
    m.fit(Pool(X.values, label=np.asarray(y).astype(int), baseline=np.asarray(offset, float), feature_names=list(X.columns)))
    return m

def pred_cat(m, X, offset):
    from catboost import Pool
    p = m.predict_proba(Pool(X.values, baseline=np.asarray(offset, float), feature_names=list(X.columns)))
    assert p.ndim == 2 and p.shape[1] == 2, f"catboost proba shape {p.shape}"
    return p[:, 1]

def train_torch(X, y, offset, device, epochs=60, seed=0, hidden=48, wd=1e-3):
    import torch
    torch.manual_seed(seed)
    mu = X.values.mean(0); sd = X.values.std(0) + 1e-6
    Xt = torch.tensor((X.values - mu) / sd, dtype=torch.float32, device=device)
    yt = torch.tensor(np.asarray(y, float), dtype=torch.float32, device=device)
    ot = torch.tensor(np.asarray(offset, float), dtype=torch.float32, device=device)
    net = torch.nn.Sequential(torch.nn.Linear(X.shape[1], hidden), torch.nn.ReLU(), torch.nn.Dropout(0.1),
                              torch.nn.Linear(hidden, hidden // 2), torch.nn.ReLU(), torch.nn.Linear(hidden // 2, 1)).to(device)
    torch.nn.init.zeros_(net[-1].weight); torch.nn.init.zeros_(net[-1].bias)
    opt = torch.optim.Adam(net.parameters(), lr=3e-3, weight_decay=wd)
    lossf = torch.nn.BCEWithLogitsLoss()
    for e in range(epochs):
        opt.zero_grad()
        loss = lossf(ot + net(Xt).squeeze(-1), yt)
        loss.backward(); opt.step()
    net.eval()
    return {"net": net, "mu": mu, "sd": sd}

def pred_torch(m, X, offset, device):
    import torch
    with torch.no_grad():
        Xt = torch.tensor((X.values - m["mu"]) / m["sd"], dtype=torch.float32, device=device)
        z = np.asarray(offset, float) + m["net"](Xt).squeeze(-1).cpu().numpy()
    return sigmoid(z)

FEATS = ["ask", "logit_ask", "lead_h_fill", "has_lead", "in_game_fill", "prot", "is_no", "snap_found", "snap_proxy",
         "entry_snap_ask_fill", "snap_minus_entry_ask", "snap_spread_fill", "move_first_to_entry_fill", "has_path",
         "b08_bust_fill", "has_b08"] + [f"sp_{s}" for s in CORE]

def features(df):
    X = pd.DataFrame(index=df.index)
    ask = df.ask.astype(float)
    X["ask"] = ask
    X["logit_ask"] = logit(ask)
    X["lead_h_fill"] = df.lead_h_use.clip(-6, 72).fillna(0.0)
    X["has_lead"] = df.lead_h_use.notna().astype(float)
    X["in_game_fill"] = df.in_game.fillna(0.0)
    X["prot"] = df.prot.astype(float)
    X["is_no"] = (df.side == "no").astype(float)
    X["snap_found"] = df.snap_found.astype(float)
    X["snap_proxy"] = df.snap_proxy.astype(float)
    X["entry_snap_ask_fill"] = df.entry_snap_ask.fillna(ask)
    X["snap_minus_entry_ask"] = (df.entry_snap_ask - ask).fillna(0.0)
    X["snap_spread_fill"] = df.snap_spread.fillna(0.0)
    X["move_first_to_entry_fill"] = df.move_first_to_entry.fillna(0.0)
    X["has_path"] = df.entry_snap_ask.notna().astype(float)
    X["b08_bust_fill"] = df.b08_bust.fillna(1 - ask) if "b08_bust" in df else (1 - ask)
    X["has_b08"] = df.b08_bust.notna().astype(float) if "b08_bust" in df else 0.0
    for s in CORE: X[f"sp_{s}"] = (df.sport == s).astype(float)
    X = X.replace([np.inf, -np.inf], np.nan).fillna(0.0).astype(np.float32)
    X.columns = sanitize(X.columns)
    return X

def walk_forward_models(df, target, offset_col, device, gpu, smoke, n_blocks, prefix):
    """Strict chronological WF by event_date; test rows whose game is in training are dropped."""
    df = df.sort_values(["event_date", "event"]).reset_index(drop=True)
    blocks = walk_forward_blocks(df.event_date.values, n_blocks, 0.35)
    outs, folds = [], []
    for fi, (d0, d1) in enumerate(blocks):
        tr = df[df.event_date < d0]
        te = df[(df.event_date >= d0) & (df.event_date <= d1)]
        te = te[~te.event.isin(set(tr.event))]
        if len(tr) < 200 or len(te) < 20 or tr[target].nunique() < 2: continue
        assert not (set(tr.event) & set(te.event))
        Xtr, Xte = features(tr), features(te)
        ytr = tr[target].values.astype(float)
        otr = df_off(tr, offset_col); ote = df_off(te, offset_col)
        o = te.copy(); o["fold"] = fi
        o[f"{prefix}_xgb"] = pred_xgb(train_xgb(Xtr, ytr, otr, gpu, rounds=120 if smoke else 400), Xte, ote)
        o[f"{prefix}_cat"] = pred_cat(train_cat(Xtr, ytr, otr, gpu, iters=150 if smoke else 600), Xte, ote)
        o[f"{prefix}_torch"] = pred_torch(train_torch(Xtr, ytr, otr, device, epochs=20 if smoke else 80), Xte, ote, device)
        o[f"{prefix}_ens"] = o[[f"{prefix}_xgb", f"{prefix}_cat", f"{prefix}_torch"]].mean(axis=1)
        outs.append(o)
        folds.append({"fold": fi, "train": int(len(tr)), "test": int(len(te)), "start": str(d0.date()), "end": str(d1.date()),
                      "test_target_rate": float(te[target].mean())})
        log(f"{prefix} fold {fi}: train {len(tr)} test {len(te)} {d0.date()}..{d1.date()}")
    return (pd.concat(outs, ignore_index=True) if outs else pd.DataFrame()), folds

def df_off(d, col):
    if col is None:
        return np.zeros(len(d))
    return logit(d[col].values)

# ----------------------------------------------------------------------------- stage 1: timing breakdowns
def lead_bucket(h):
    if pd.isna(h): return "unknown"
    if h < 0: return "in_game(<0h)"
    if h < 0.5: return "0-0.5h"
    if h < 2: return "0.5-2h"
    if h < 6: return "2-6h"
    if h < 24: return "6-24h"
    return ">=24h"

def leg_econ(d, price_col="ask"):
    p = d[price_col].astype(float)
    return d.hit - p - fee_of(p)

def summarize_group(d, label):
    if not len(d):
        return {"group": label, "n": 0}
    ev = leg_econ(d)
    return {"group": label, "n": int(len(d)), "hit": float(d.hit.mean()), "mean_ask": float(d.ask.mean()),
            "ev_after_fee_per_contract": float(np.mean(ev)), "roi_on_cost": float(np.sum(ev) / np.sum(d.ask + fee_of(d.ask))),
            "protected_share": float(d.prot.mean()), "n_games": int(d.event.nunique())}

def stage1(legs):
    d = legs.copy()
    d["lead_bucket"] = d.lead_h_use.map(lead_bucket)
    res = {"by_lead_time": [], "by_entry_type": [], "by_price_movement": [], "protected_by_lead_time": []}
    order = ["in_game(<0h)", "0-0.5h", "0.5-2h", "2-6h", "6-24h", ">=24h", "unknown"]
    for b in order:
        res["by_lead_time"].append(summarize_group(d[d.lead_bucket == b], b))
        res["protected_by_lead_time"].append(summarize_group(d[(d.lead_bucket == b) & (d.prot == 1)], "protected|" + b))
    main = d[d.sport != "NCAAB"]
    res["by_entry_type"].append(summarize_group(main[main.in_game == 1], "in_game_entry"))
    res["by_entry_type"].append(summarize_group(main[main.in_game == 0], "pregame_entry"))
    res["by_entry_type"].append(summarize_group(main[main.in_game.isna()], "entry_type_unknown"))
    res["by_entry_type"].append(summarize_group(d[d.sport == "NCAAB"], "ncaab_shadow_only"))
    pm = main[main.move_entry_to_close.notna()]
    for lab, m in [("adverse_move_ask_down_gt_1c", pm.move_entry_to_close < -0.01), ("flat_within_1c", pm.move_entry_to_close.abs() <= 0.01),
                   ("favorable_move_ask_up_gt_1c", pm.move_entry_to_close > 0.01)]:
        r = summarize_group(pm[m], lab)
        if m.sum():
            r["mean_move"] = float(pm[m].move_entry_to_close.mean())
            r["proxy_share"] = float(pm[m].snap_proxy.mean())
        res["by_price_movement"].append(r)
    hp = main[(main.ask >= 0.80) & (main.ask <= 0.95)]
    res["high_prob_80_95"] = summarize_group(hp, "high_prob_80_95")
    res["protected_80_95"] = summarize_group(hp[hp.prot == 1], "protected_80_95")
    return res

# ----------------------------------------------------------------------------- stage 3: execution strategies
def contract_pnl(win, price):
    price = np.asarray(price, float)
    return np.asarray(win, float) - price - fee_of(price)

def strategy_rows(legs):
    """Build per-leg outcomes for each predeclared execution strategy. Returns long DataFrame."""
    d = legs[(legs.sport != "NCAAB")].copy()
    rows = []
    def add(name, sub, price, win, real, note):
        if not len(sub): return
        t = pd.DataFrame({"strategy": name, "event_date": sub.event_date.values, "event": sub.event.values, "sport": sub.sport.values,
                          "prot": sub.prot.values, "price": np.asarray(price, float), "win": np.asarray(win, float),
                          "real_price": real, "note": note, "market_ticker": sub.market_ticker.values, "side": sub.side.values})
        rows.append(t)
    add("S0_buy_at_original_time", d, d.ask, d.hit, True, "recorded entry ask")
    # later snapshot: last pregame snapshot after placement; only legs with recorded path
    w = d[(d.later_n > 0) & d.later_ask.notna() & (d.in_game != 1)]
    add("S1_wait_later_pregame_snapshot", w, w.later_ask, w.hit, True, "recorded last pregame ask after placement (Protected: base-series proxy)")
    add("S1_baseline_same_legs_original", w, w.ask, w.hit, True, "original ask on the same legs as S1")
    for off in LIMIT_OFFSETS:
        L = d[(d.later_n > 0) & (d.in_game != 1)].copy()
        lim = (L.ask - off).clip(0.01, 0.99)
        filled = L.min_later_ask <= lim + 1e-9
        F = L[filled]
        add(f"S2_limit_minus_{int(off*100)}c", F, lim[filled], F.hit, True,
            "filled only if a later recorded pregame ask <= limit; fill at limit; unfilled = no trade")
        add(f"S2_baseline_same_legs_original_off{int(off*100)}c", F, F.ask, F.hit, True, "original ask on filled legs")
    # NO on overpriced Protected legs
    P = d[(d.prot == 1) & (d.ask >= NO_PROT_MIN_ASK) & (d.side == "yes")]
    Pr = P[P.no_entry_ask.notna()]
    add("S3_buy_NO_protected_recorded_no_ask", Pr, Pr.no_entry_ask, 1 - Pr.hit, True, "recorded NO ask at/before placement on base-series market (proxy for Protected contract)")
    Ph = P[P.no_entry_ask.isna()]
    add("S3_buy_NO_protected_hypothetical_1_minus_bid", Ph, (1 - (Ph.ask - 0.01)).clip(0.01, 0.99), 1 - Ph.hit, False,
        "HYPOTHETICAL: NO ask approximated as 1-(ask-1c); not promotable")
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()

def eval_strategy_table(S, n_tests_extra=0):
    out = []
    if not len(S): return out, 0
    names = list(S.strategy.unique())
    for nm in names:
        g = S[S.strategy == nm]
        pnl = contract_pnl(g.win, g.price)
        cost = g.price + fee_of(g.price)
        wf = g.event_date < FWD_START; fw = ~wf
        t_wf, p_wf = min_cluster_t(pnl[wf.values], g.event[wf].values, g.event_date[wf].astype(str).values) if wf.sum() else (None, None)
        t_fw, p_fw = min_cluster_t(pnl[fw.values], g.event[fw].values, g.event_date[fw].astype(str).values) if fw.sum() else (None, None)
        out.append({"strategy": nm, "n": int(len(g)), "wins": int(g.win.sum()), "losses": int((1 - g.win).sum()),
                    "hit": float(g.win.mean()), "mean_price": float(g.price.mean()),
                    "pnl_per_contract": float(np.mean(pnl)), "roi_on_cost": float(np.sum(pnl) / np.sum(cost)),
                    "real_price": bool(g.real_price.all()), "note": g.note.iloc[0],
                    "wf_n": int(wf.sum()), "wf_pnl": float(np.mean(pnl[wf.values])) if wf.sum() else None, "wf_clustered_t": t_wf,
                    "forward_n": int(fw.sum()), "forward_wins": int(g.win[fw].sum()), "forward_losses": int((1 - g.win[fw]).sum()),
                    "forward_pnl": float(np.mean(pnl[fw.values])) if fw.sum() else None, "forward_clustered_t": t_fw, "forward_p_one": p_fw})
    return out, len(out)

def apply_gate(cands, n_tests, real_required=True):
    praw = np.array([c["forward_p_one"] if c.get("forward_p_one") is not None else np.nan for c in cands])
    q = bh_qvalues(praw)
    for c, qq in zip(cands, q):
        pb = c.get("forward_p_one")
        c["bonferroni_p"] = min(1.0, pb * max(1, n_tests)) if pb is not None else None
        c["bh_q"] = float(qq) if np.isfinite(qq) else None
        fails = []
        if c["forward_n"] < GATE["forward_n_min"]: fails.append("forward_n<50")
        if c["forward_wins"] < GATE["forward_wins_min"]: fails.append("forward_wins<3")
        if c["forward_losses"] < GATE["forward_losses_min"]: fails.append("forward_losses<3")
        if c["wf_clustered_t"] is None or c["wf_clustered_t"] < 2.0: fails.append("wf_clustered_t<2")
        if c["forward_clustered_t"] is None or c["forward_clustered_t"] < 3.0: fails.append("forward_clustered_t<3")
        if c["bonferroni_p"] is None or c["bonferroni_p"] >= 0.05: fails.append("bonferroni")
        if c["bh_q"] is None or c["bh_q"] >= 0.05: fails.append("bh_q")
        fp = c.get("forward_pnl", c.get("forward_roi"))
        if fp is None or fp <= 0: fails.append("forward_ev<=0")
        if real_required and not c.get("real_price", False): fails.append("not_real_market_price")
        if c.get("has_ncaab", False): fails.append("ncaab")
        c["gate_failures"] = fails
        allroi = c.get("pnl_per_contract", c.get("roi_after_fee"))
        if not fails: c["status"] = "PROMOTE"
        elif fp is not None and fp > 0 and allroi is not None and allroi > 0 and "ncaab" not in fails and "not_real_market_price" not in fails:
            c["status"] = "SHADOW"
        else: c["status"] = "REJECT"
    return cands

# ----------------------------------------------------------------------------- stage 4: combos
def build_combo_table(lg, tk_export, mult_rows):
    g = lg[lg.outcome.isin(["hit", "miss"])].copy()
    g["hit"] = (g.outcome == "hit").astype(int)
    rows = []
    for t, gg in g.groupby("ticker"):
        if len(gg) < 2: continue
        asks = gg.ask.values.astype(float)
        rows.append({"ticker": t, "n_legs": len(gg), "all_hit": int(gg.hit.min() == 1), "ask_cov": float(np.mean(np.isfinite(asks))),
                     "prod_ask": float(np.prod(np.clip(asks[np.isfinite(asks)], 1e-3, 1))) if np.isfinite(asks).any() else np.nan,
                     "slate_date": gg.event_date.min(), "last_date": gg.event_date.max(),
                     "n_sports": int(gg.sport.nunique()), "has_ncaab": bool((gg.sport == "NCAAB").any()),
                     "prot_share": float(gg.prot.mean()), "in_game_share": float(gg.in_game.fillna(0).mean()),
                     "mean_lead_h": float(gg.lead_h_use.mean()) if gg.lead_h_use.notna().any() else np.nan})
    C = pd.DataFrame(rows)
    te = tk_export.set_index("key")
    C["mult_paid"] = C.ticker.map(te.fill_price_or_mult) if "fill_price_or_mult" in te else np.nan
    C["stake"] = C.ticker.map(te.stake_usd) if "stake_usd" in te else np.nan
    C["fees_usd"] = C.ticker.map(te.fees_usd) if "fees_usd" in te else np.nan
    C["ticket_result"] = C.ticker.map(te.result) if "result" in te else None
    C["price_paid"] = 1.0 / C.mult_paid
    C["fee_paid_per_contract"] = C.fees_usd / (C.stake * C.mult_paid)
    return C, g

def combo_price_comparison(C):
    d = C[(C.ask_cov == 1.0) & C.price_paid.notna() & (C.ticket_result != "cashed_out")].copy()
    res = {"tickets_with_paid_price_and_full_leg_asks": int(len(d))}
    if not len(d): return res
    d["paid_minus_prod"] = d.price_paid - d.prod_ask
    d["paid_over_prod"] = d.price_paid / d.prod_ask
    res.update({"realized_all_hit": float(d.all_hit.mean()), "mean_price_paid": float(d.price_paid.mean()),
                "mean_prod_leg_asks": float(d.prod_ask.mean()), "median_paid_over_prod": float(d.paid_over_prod.median()),
                "share_paid_above_prod": float((d.price_paid > d.prod_ask).mean()),
                "mean_fee_paid_per_contract": float(d.fee_paid_per_contract.mean()),
                "roi_at_paid_price": float(np.mean((d.all_hit - d.price_paid - d.fee_paid_per_contract.fillna(fee_of(d.price_paid))) / (d.price_paid + d.fee_paid_per_contract.fillna(fee_of(d.price_paid))))),
                "roi_at_prod_leg_asks": float(np.mean((d.all_hit - d.prod_ask - fee_of(d.prod_ask)) / (d.prod_ask + fee_of(d.prod_ask))))})
    bins = [1, 3, 5, 9, 17, 33, 200]
    d["leg_bin"] = pd.cut(d.n_legs, bins, right=False).astype(str)
    res["by_leg_count"] = []
    for b, gg in d.groupby("leg_bin"):
        res["by_leg_count"].append({"leg_bin": b, "n": int(len(gg)), "wins": int(gg.all_hit.sum()), "realized": float(gg.all_hit.mean()),
                                    "mean_paid": float(gg.price_paid.mean()), "mean_prod_ask": float(gg.prod_ask.mean()),
                                    "median_paid_over_prod": float(gg.paid_over_prod.median())})
    return res

def shorten_split(g, C, rng, smoke):
    """Counterfactual smaller tickets built from legs of real combos. Price = prod(leg asks) APPROXIMATION (no combo quotes recorded)."""
    out = []
    paid = C.set_index("ticker")
    tickets = {t: gg for t, gg in g.groupby("ticker") if len(gg) >= 2 and gg.ask.notna().all()}
    per = 20 if smoke else 200
    for t, gg in tickets.items():
        n = len(gg)
        base_paid = paid.price_paid.get(t, np.nan) if t in paid.index else np.nan
        for k in [2, 3, 4]:
            if n < k: continue
            # split: partition legs into chunks of k (random order), evaluate each chunk
            for rep in range(3 if smoke else 10):
                idx = rng.permutation(n)
                for s in range(0, n - k + 1, k):
                    sub = gg.iloc[idx[s:s + k]]
                    price = float(np.prod(sub.ask.values))
                    out.append({"orig_ticker": t, "orig_n": n, "k": k, "mode": "split_chunks", "slate_date": sub.event_date.min(),
                                "price_approx": price, "win": int(sub.hit.min() == 1), "has_ncaab": bool((sub.sport == "NCAAB").any()),
                                "orig_paid": base_paid})
            # shorten: random k-subsets
            for rep in range(3 if smoke else 10):
                sub = gg.iloc[rng.choice(n, size=k, replace=False)]
                price = float(np.prod(sub.ask.values))
                out.append({"orig_ticker": t, "orig_n": n, "k": k, "mode": "random_subset", "slate_date": sub.event_date.min(),
                            "price_approx": price, "win": int(sub.hit.min() == 1), "has_ncaab": bool((sub.sport == "NCAAB").any()),
                            "orig_paid": base_paid})
    R = pd.DataFrame(out)
    if len(R):
        R = R[(R.price_approx > 0.005) & (R.price_approx < 0.995)]
        R["pnl"] = np.where(R.win == 1, 1.0 / (R.price_approx + fee_of(R.price_approx)) - 1.0, -1.0)
    return R

def summarize_short(R):
    res = []
    if not len(R): return res
    for (mode, k), gg in R.groupby(["mode", "k"]):
        for scope, d in [("all", gg), ("ex_ncaab", gg[~gg.has_ncaab]), ("orig_long_ge8", gg[gg.orig_n >= 8])]:
            if not len(d): continue
            fw = d[d.slate_date >= FWD_START]
            t, p = min_cluster_t(d.pnl.values, d.orig_ticker.values, d.slate_date.astype(str).values)
            res.append({"mode": mode, "k": int(k), "scope": scope, "tickets": int(len(d)), "wins": int(d.win.sum()),
                        "realized_hit": float(d.win.mean()), "mean_price_approx": float(d.price_approx.mean()),
                        "roi_after_fee": float(d.pnl.mean()), "clustered_t": t,
                        "forward_n": int(len(fw)), "forward_roi": float(fw.pnl.mean()) if len(fw) else None,
                        "pricing": "APPROXIMATION prod(leg asks); actual combo quotes for counterfactual sub-tickets not recorded"})
    return res

# ----------------------------------------------------------------------------- stage 5: MC bootstrap on real tickets
def mc_bootstrap(pnl_sets, device, target, seed=11):
    """Each trial resamples realized PnL of REAL tickets (nonparametric bootstrap of ROI); returns per-set summaries."""
    import torch
    res = {}
    total = 0
    sets = {k: np.asarray(v, float) for k, v in pnl_sets.items() if len(v) >= 5}
    if not sets: return res, 0
    per_set = int(math.ceil(target / len(sets)))
    gen = torch.Generator(device=device); gen.manual_seed(seed)
    for k, v in sets.items():
        vt = torch.tensor(v, dtype=torch.float32, device=device)
        n = len(v)
        B = 2000
        means = []
        done = 0
        while done < per_set:
            b = min(B, int(math.ceil((per_set - done) / n)) + 1)
            idx = torch.randint(0, n, (b, n), generator=gen, device=device)
            means.append(vt[idx].mean(dim=1).cpu().numpy())
            done += b * n
        m = np.concatenate(means)[: max(1, per_set // n)]
        total += len(m) * n
        res[k] = {"n_real_tickets": int(n), "mean_pnl": float(v.mean()), "boot_p05": float(np.quantile(m, 0.05)),
                  "boot_p95": float(np.quantile(m, 0.95)), "boot_prob_positive": float(np.mean(m > 0)), "mc_trials": int(len(m) * n)}
    return res, int(total)
