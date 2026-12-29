#!/usr/bin/env python3
"""Runpod GPU Batch 10 (batch10_v1): structural player availability / minutes / per-minute production
simulation with shared game factors, scoring player props and real Kalshi combos at real Kalshi prices.

Research / paper-only. Core 6 sports (NBA, NFL, NHL, NCAAF, MLB; NCAAB shadow-only).
Every input filtered and asserted to date < 2026-12-27. Safe exported inputs only. No LightGBM.
Postgame box scores are used for training labels on strictly earlier games and as diagnostic labels only.
"""
import argparse, hashlib, json, math, os, re, sys, time, traceback, warnings, datetime as dt, unicodedata
warnings.filterwarnings("ignore")
import numpy as np
import pandas as pd

VERSION = "batch10_v1"
CUTOFF = "2026-12-27"
CORE = ["NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB"]
MAIN = ["NBA", "NFL", "NHL", "NCAAF", "MLB"]
SPORT_MAP = {"nba": "NBA", "nfl": "NFL", "nhl": "NHL", "cbb": "NCAAB", "ncaab": "NCAAB", "ncaamb": "NCAAB",
             "ncaaf": "NCAAF", "cfb": "NCAAF", "mlb": "MLB"}
FORWARD_START = "2026-12-18"
GATE = {"forward_n_min": 50, "forward_wins_min": 3, "forward_losses_min": 3, "wf_cluster_t_min": 2.0,
        "forward_cluster_t_min": 3.0, "bonferroni_p_max": 0.05, "bh_q_max": 0.05,
        "positive_ev_after_kalshi_fee": True, "real_market_asks_only": True, "ncaab_never_promote": True}
# Predeclared paper strategies (fixed before looking at results)
SINGLE_STRATEGIES = {
    "S1_prot_model_edge_ge_0": {"slice": "protected", "rule": "model_edge_after_fee > 0"},
    "S2_prot_model_edge_ge_3c": {"slice": "protected", "rule": "model_edge_after_fee > 0.03"},
    "S3_prot_skip_model_neg_edge": {"slice": "protected", "rule": "keep unless model_edge_after_fee < 0 (skipped legs pnl 0)"},
    "S4_nonprot_props_model_edge_ge_3c": {"slice": "nonprotected_props", "rule": "model_edge_after_fee > 0.03"},
    "S5_all_props_model_edge_ge_3c": {"slice": "all_props", "rule": "model_edge_after_fee > 0.03"},
}
PARLAY_STRATEGIES = {
    "P1_2leg_all_legs_model_edge_ge_0": {"k": 2, "rule": "both legs model_edge_after_fee > 0"},
    "P2_3leg_all_legs_model_edge_ge_0": {"k": 3, "rule": "all legs model_edge_after_fee > 0"},
    "P3_4leg_all_legs_model_edge_ge_0": {"k": 4, "rule": "all legs model_edge_after_fee > 0"},
    "P4_3leg_no_protected": {"k": 3, "rule": "exclude tickets containing a Protected leg"},
    "P5_3leg_replace_protected_with_nonprotected_same_game": {"k": 3, "rule": "replace Protected legs by model-best nonprotected prop leg in same game (product-of-asks approx)"},
}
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
    return {"bytes": st.st_size, "mtime_utc": dt.datetime.fromtimestamp(st.st_mtime, dt.timezone.utc).isoformat(), "sha256": sha256(path)}

def kalshi_fee(p):
    p = np.asarray(p, float)
    return 0.07 * p * (1.0 - p)

def num(s):
    return pd.to_numeric(s, errors="coerce")

def norm_sport(s):
    return SPORT_MAP.get(str(s).strip().lower(), str(s).strip().upper())

def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", "", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return re.sub(r"\s+", "", s)

MON = {m: i for i, m in enumerate(["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"], 1)}
TICK_RE = re.compile(r"^(KX[A-Z0-9]+)-(\d{2})([A-Z]{3})(\d{2})([A-Z0-9]*)(?:-(.*))?$")

def parse_ticker(t):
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
    return series, date, (yy + mon + dd + game) if game else None, subj, thr

def prop_stat(series):
    s = (series or "").upper().replace("PROT", "")
    if not s.startswith(("KXNBA", "KXNHL")):
        return None
    if "3PT" in s: return "tpm"
    if "PRA" in s: return "pra"
    if "REB" in s: return "reb"
    if "AST" in s: return "ast"
    if "PTS" in s: return "pts"
    if "GOAL" in s: return "goals"
    if "SHOT" in s or "SOG" in s: return "sog"
    if "STL" in s: return "stl"
    if "BLK" in s: return "blk"
    return None

NBA_TEAM_FIX = {"NY": "NYK", "NO": "NOP", "UTAH": "UTA", "SA": "SAS", "GS": "GSW", "WSH": "WAS"}

# -----------------------------------------------------------------------------
# Player-game panels
# -----------------------------------------------------------------------------
def load_panels(dd):
    panels = {}
    # NBA historical (2023-24 .. 2025-26): played games only
    b = pd.read_parquet(os.path.join(dd, "freebuff_runs/fs_nba_base.parquet"))
    b["date"] = b["date_et"].astype(str).str[:10]
    b = b[b["date"] < CUTOFF].drop_duplicates(["gid", "pid"]).copy()
    h = pd.DataFrame({"sport": "NBA", "game_id": "H" + b["gid"].astype(str), "date": b["date"], "team": b["team"].astype(str),
                      "pid": b["pid"].astype(str), "player": b["player"].astype(str), "minutes": num(b["min"]),
                      "pts": num(b["pts"]), "reb": num(b["reb"]), "ast": num(b["ast"]), "tpm": num(b["tpm"]),
                      "home": num(b["home"]), "rest_days_src": num(b["rest_days"]),
                      "spread_team": np.where(num(b["home"]) == 1, num(b["spread_proxy_home"]), -num(b["spread_proxy_home"])),
                      "margin": num(b["margin_actual"]), "played": 1.0, "src": "fs_nba_base"})
    # NBA 2026-27 box scores (includes DNP rows)
    x = pd.read_parquet(os.path.join(dd, "box/nba_box_player_games.parquet"))
    x = x[x["date"] < CUTOFF].copy()
    c = pd.DataFrame({"sport": "NBA", "game_id": "B" + x["game_id"].astype(str), "date": x["date"],
                      "team": x["team"].astype(str).replace(NBA_TEAM_FIX), "pid": x["pid"].astype(str), "player": x["player"].astype(str),
                      "minutes": num(x["minutes"]).fillna(0.0), "pts": num(x["pts"]), "reb": num(x["reb"]), "ast": num(x["ast"]),
                      "tpm": num(x["tpm"]), "margin": num(x["margin"]), "played": ((~x["dnp"].astype(bool)) & (num(x["minutes"]).fillna(0) > 0)).astype(float),
                      "reason": x["reason"].astype(str), "jersey": x["jersey"].astype(str), "src": "nba_box"})
    nba = pd.concat([h, c], ignore_index=True)
    nba["pra"] = nba["pts"] + nba["reb"] + nba["ast"]
    panels["NBA"] = nba
    # NHL historical
    n = pd.read_parquet(os.path.join(dd, "freebuff_runs/fs_nhl_dataset.parquet"))
    n["date"] = n["date"].astype(str).str[:10]
    n = n[n["date"] < CUTOFF].drop_duplicates(["gid", "pid"]).copy()
    hn = pd.DataFrame({"sport": "NHL", "game_id": "H" + n["gid"].astype(str), "date": n["date"], "team": n["team"].astype(str),
                       "pid": n["pid"].astype(str), "player": n["name"].astype(str), "minutes": num(n["cur_toi"]),
                       "goals": num(n["y_goals"]), "ast": num(n["y_assists"]), "pts": num(n["y_points"]), "sog": num(n["y_sog"]),
                       "home": num(n["home"]), "rest_days_src": num(n["player_rest"]).fillna(num(n["rest"])),
                       "played": (num(n["cur_toi"]) > 0).astype(float), "src": "fs_nhl_dataset"})
    y = pd.read_parquet(os.path.join(dd, "box/nhl_box_player_games.parquet"))
    y = y[(y["date"] < CUTOFF) & (y["date"] > hn["date"].max())].copy()
    cn = pd.DataFrame({"sport": "NHL", "game_id": "B" + y["game_id"].astype(str), "date": y["date"], "team": y["team"].astype(str),
                       "pid": y["pid"].astype(str), "player": y["player"].astype(str), "minutes": num(y["minutes"]),
                       "goals": num(y["goals"]), "ast": num(y["ast"]), "pts": num(y["pts"]), "sog": num(y["sog"]),
                       "margin": num(y["team_score"]) - num(y["opp_score"]), "played": (num(y["minutes"]) > 0).astype(float),
                       "jersey": y["jersey"].astype(str), "src": "nhl_box"})
    panels["NHL"] = pd.concat([hn, cn], ignore_index=True)
    for k, p in panels.items():
        p.sort_values(["date", "game_id", "team"], kind="mergesort", inplace=True)
        p.reset_index(drop=True, inplace=True)
        assert (p["date"] < CUTOFF).all()
    return panels

STATS = {"NBA": ["pts", "reb", "ast", "tpm", "pra"], "NHL": ["goals", "ast", "pts", "sog"]}

def add_history_features(p):
    """Past-only features from strictly earlier dates for the same player, plus team-level earlier games."""
    p = p.copy()
    p["minutes_played"] = np.where(p["played"] == 1, p["minutes"], np.nan)
    # rest days from previous team game / player appearance
    p["_d"] = pd.to_datetime(p["date"])
    tg = p[["team", "game_id", "_d"]].drop_duplicates().sort_values(["team", "_d"])
    tg["prev"] = tg.groupby("team")["_d"].shift(1)
    tg["team_rest"] = (tg["_d"] - tg["prev"]).dt.days
    p = p.merge(tg[["team", "game_id", "team_rest"]], on=["team", "game_id"], how="left")
    out = []
    for pid, g in p.groupby("pid", sort=False):
        g = g.sort_values(["date", "game_id"], kind="mergesort")
        dates = g["date"].values
        played = g["played"].values
        mins = g["minutes_played"].values
        # strictly earlier dates: use cumulative arrays by date
        rec = {k: np.full(len(g), np.nan) for k in ["prior_games", "play_rate5", "play_rate_all", "min_mean5", "min_mean10", "min_sd10",
                                                     "min_trend", "missed_prev", "consec_played", "days_since_played"]}
        for st in STATS[g["sport"].iloc[0]]:
            rec[f"rate_{st}"] = np.full(len(g), np.nan)
            rec[f"mean_{st}"] = np.full(len(g), np.nan)
        stats_arr = {st: g[st].values.astype(float) for st in STATS[g["sport"].iloc[0]]}
        for i in range(len(g)):
            m = dates < dates[i]
            if not m.any():
                continue
            pl = played[m]; mi = mins[m]
            rec["prior_games"][i] = m.sum()
            rec["play_rate_all"][i] = np.nanmean(pl)
            rec["play_rate5"][i] = np.nanmean(pl[-5:])
            rec["missed_prev"][i] = 1.0 - pl[-1]
            cp = 0
            for v in pl[::-1]:
                if v == 1: cp += 1
                else: break
            rec["consec_played"][i] = cp
            pm = mi[pl == 1]
            if len(pm):
                rec["min_mean5"][i] = np.nanmean(pm[-5:])
                rec["min_mean10"][i] = np.nanmean(pm[-10:])
                rec["min_sd10"][i] = np.nanstd(pm[-10:]) if len(pm[-10:]) > 1 else np.nan
                rec["min_trend"][i] = np.nanmean(pm[-3:]) - np.nanmean(pm[-10:])
                dd_ = pd.to_datetime(dates[m][pl == 1][-1])
                rec["days_since_played"][i] = (pd.to_datetime(dates[i]) - dd_).days
                for st, arr in stats_arr.items():
                    v = arr[m][pl == 1]
                    ok = np.isfinite(v) & np.isfinite(pm) & (pm > 0)
                    if ok.sum():
                        rec[f"rate_{st}"][i] = np.nansum(v[ok][-10:]) / max(np.nansum(pm[ok][-10:]), 1e-6)
                        rec[f"mean_{st}"][i] = np.nanmean(v[ok][-10:])
        gg = g.copy()
        for k, v in rec.items():
            gg[k] = v
        out.append(gg)
    p = pd.concat(out, ignore_index=True)
    if "rest_days_src" in p:
        p["rest_days"] = p["rest_days_src"].fillna(p["team_rest"])
    else:
        p["rest_days"] = p["team_rest"]
    p["b2b"] = np.where(p["rest_days"].notna(), (p["rest_days"] <= 1).astype(float), np.nan)
    if "spread_team" not in p:
        p["spread_team"] = np.nan
    if "home" not in p:
        p["home"] = np.nan
    p.drop(columns=["_d"], inplace=True)
    return p

FEATS = ["prior_games", "play_rate5", "play_rate_all", "min_mean5", "min_mean10", "min_sd10", "min_trend", "missed_prev",
         "consec_played", "days_since_played", "rest_days", "b2b", "spread_team", "home"]

# -----------------------------------------------------------------------------
# Real Kalshi legs / tickets
# -----------------------------------------------------------------------------
def load_real(dd):
    frames = []
    c = pd.read_csv(os.path.join(dd, "claude_handoff/real_ticket_legs_export.csv"))
    c = c[c["platform"].astype(str).str.lower() == "kalshi"].copy()
    placed = pd.to_datetime(c["time_placed_utc"], utc=True, errors="coerce")
    frames.append(pd.DataFrame({"src": "ticket_export", "ticket": c["ticket_id"].values, "ticker": c["market_or_ticker"].values,
                                "side": c["side"].astype(str).str.lower().replace({"more": "yes", "less": "no"}).values,
                                "sport": c["sport"].map(norm_sport).values, "price": num(c["fill_price"]).values,
                                "result": c["leg_result"].astype(str).str.lower().values,
                                "prot_flag": (c["is_protected"].astype(str).str.lower() == "yes").values,
                                "placed_date": placed.dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d").values}))
    l = pd.read_json(os.path.join(dd, "loss_autopsy/legs_all.jsonl"), lines=True)
    frames.append(pd.DataFrame({"src": "legs_all", "ticket": l["combo"].values, "ticker": l["ticker"].values,
                                "side": l["side"].astype(str).str.lower().values, "sport": l["sport"].map(norm_sport).values,
                                "price": num(l["ask"]).values, "result": l["result"].astype(str).str.lower().values,
                                "prot_flag": False, "placed_date": pd.to_datetime(l["date"]).dt.strftime("%Y-%m-%d").values,
                                "player_name": l["player"].values}))
    k = pd.read_parquet(os.path.join(dd, "combo/kalshi_combo_legs.parquet"))
    frames.append(pd.DataFrame({"src": "combo_legs", "ticket": k["ticker"].values, "ticker": k["market_ticker"].values,
                                "side": k["side"].astype(str).str.lower().values, "sport": k["sport"].map(norm_sport).values,
                                "price": num(k["side_ask"]).values, "result": k["outcome"].astype(str).str.lower().values,
                                "prot_flag": False, "placed_date": None}))
    raw = pd.concat(frames, ignore_index=True)
    parsed = [parse_ticker(t) for t in raw["ticker"]]
    raw["series"] = [x[0] for x in parsed]; raw["ev_date"] = [x[1] for x in parsed]
    raw["game_code"] = [x[2] for x in parsed]; raw["subj"] = [x[3] for x in parsed]; raw["thr"] = [x[4] for x in parsed]
    raw["date"] = raw["ev_date"].fillna(raw["placed_date"])
    raw = raw[raw["date"].notna() & (raw["date"] < CUTOFF) & raw["sport"].isin(CORE)].copy()
    raw["protected"] = (raw["series"].astype(str).str.contains("PROT") | raw["prot_flag"].astype(bool)).astype(int)
    raw["leg_key"] = raw["ticker"].astype(str) + "|" + raw["side"].astype(str)
    raw["price"] = num(raw["price"])
    pm = raw[raw["price"].notna() & (raw["price"] > 0) & (raw["price"] < 1)].groupby("leg_key")["price"].median().to_dict()
    names = {}
    if "player_name" in raw:
        for t, pnm in zip(raw["ticker"], raw["player_name"]):
            if isinstance(pnm, str) and pnm.strip():
                names.setdefault(t, pnm.split(":")[0].strip())
    g = raw[raw["result"].isin(["hit", "miss", "void"])].copy()
    legs = g.groupby("leg_key").agg(ticker=("ticker", "first"), side=("side", "first"), sport=("sport", "first"), date=("date", "min"),
                                    series=("series", "first"), game_code=("game_code", "first"), subj=("subj", "first"), thr=("thr", "first"),
                                    protected=("protected", "max"), result=("result", "first")).reset_index()
    legs["ask"] = legs["leg_key"].map(pm)
    legs["hit"] = np.where(legs["result"] == "hit", 1.0, np.where(legs["result"] == "miss", 0.0, np.nan))
    legs["player_name"] = legs["ticker"].map(names)
    legs["stat"] = [prop_stat(s) for s in legs["series"]]
    legs["game"] = legs["sport"] + ":" + legs["game_code"].fillna(legs["date"]).astype(str)
    return raw, legs, pm, names

def map_legs_to_players(legs, panels):
    """Map Kalshi player-prop legs to box-score / panel player ids by date + team + jersey (+ name when known)."""
    legs = legs.copy()
    legs["pid"] = None; legs["map_method"] = None
    for sport in ["NBA", "NHL"]:
        p = panels[sport]
        box = p[p["src"].isin(["nba_box", "nhl_box"])].copy()
        idx = {}
        for r in box.itertuples(index=False):
            idx.setdefault((r.date, str(r.jersey).replace(".0", "")), []).append(r)
        name_idx = {}
        for r in p.itertuples(index=False):
            nm = str(r.player)
            if sport == "NHL" and ". " in nm:
                nm = nm.split(". ", 1)[1]
            name_idx.setdefault((r.date, norm_name(nm)), []).append(r)
        sel = legs.index[(legs["sport"] == sport) & legs["stat"].notna() & legs["subj"].notna()]
        for i in sel:
            r = legs.loc[i]
            subj = str(r["subj"])
            m = re.search(r"(\d+)$", subj)
            jd = m.group(1) if m else None
            cands = [x for x in idx.get((r["date"], jd), []) if subj.startswith(str(x.team))] if jd is not None else []
            chosen, meth = None, None
            nm = r["player_name"]
            if isinstance(nm, str) and nm:
                nn = norm_name(nm)
                c2 = [x for x in cands if norm_name(x.player) == nn or norm_name(str(x.player).split(". ", 1)[-1]) == nn]
                if c2:
                    chosen, meth = c2[0], "box_jersey_name"
                else:
                    c4 = name_idx.get((r["date"], nn), [])
                    if len({x.pid for x in c4}) == 1:
                        chosen, meth = c4[0], "panel_name"
            if chosen is None and len(cands) == 1:
                chosen, meth = cands[0], "box_team_jersey"
            if chosen is None and len(cands) > 1:
                c3 = [x for x in cands if subj[len(str(x.team)):len(str(x.team)) + 1].lower() == norm_name(str(x.player).split(". ")[0].split()[0])[:1]]
                if len(c3) == 1:
                    chosen, meth = c3[0], "box_team_jersey_initial"
            if chosen is not None:
                legs.at[i, "pid"] = str(chosen.pid); legs.at[i, "map_method"] = meth
    return legs

# -----------------------------------------------------------------------------
# Hierarchical models
# -----------------------------------------------------------------------------
class TorchMLP:
    def __init__(self, device, out_dim=1, seed=0, epochs=8, hidden=(128, 64), lr=2e-3, batch=4096, loss="bce"):
        self.device = device; self.out_dim = out_dim; self.seed = seed; self.epochs = epochs
        self.hidden = hidden; self.lr = lr; self.batch = batch; self.loss = loss

    def _prep(self, X, fit=False):
        A = np.asarray(X, np.float32)
        if fit:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                self.med = np.nanmedian(A, axis=0)
            self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        M = (~np.isfinite(A)).astype(np.float32)
        A = np.where(np.isfinite(A), A, self.med)
        if fit:
            self.mu = A.mean(0); self.sd = A.std(0) + 1e-6
        return np.concatenate([np.clip((A - self.mu) / self.sd, -8, 8), M], 1).astype(np.float32)

    def fit(self, X, Y):
        import torch, torch.nn as nn
        torch.manual_seed(self.seed)
        A = self._prep(X, True); dev = self.device
        dims = [A.shape[1]] + list(self.hidden)
        layers = []
        for i in range(len(dims) - 1):
            layers += [nn.Linear(dims[i], dims[i + 1]), nn.LayerNorm(dims[i + 1]), nn.SiLU(), nn.Dropout(0.1)]
        layers += [nn.Linear(dims[-1], self.out_dim)]
        net = nn.Sequential(*layers).to(dev)
        opt = torch.optim.AdamW(net.parameters(), lr=self.lr, weight_decay=1e-4)
        Xt = torch.from_numpy(A).to(dev)
        Yt = torch.from_numpy(np.asarray(Y, np.float32)).to(dev)
        if Yt.dim() == 1: Yt = Yt[:, None]
        n = len(A); steps = max(1, math.ceil(n / self.batch))
        g = torch.Generator(device="cpu"); g.manual_seed(self.seed)
        net.train()
        for ep in range(self.epochs):
            perm = torch.randperm(n, generator=g).to(dev)
            for s in range(steps):
                idx = perm[s * self.batch:(s + 1) * self.batch]
                o = net(Xt[idx])
                if self.loss == "bce":
                    loss = nn.functional.binary_cross_entropy_with_logits(o, Yt[idx])
                elif self.loss == "quantile":
                    taus = torch.tensor(self.taus, device=dev)[None, :]
                    e = Yt[idx] - o
                    loss = torch.maximum(taus * e, (taus - 1) * e).mean()
                else:
                    loss = nn.functional.mse_loss(o, Yt[idx])
                opt.zero_grad(); loss.backward(); opt.step()
        self.net = net
        return self

    def predict(self, X):
        import torch
        A = self._prep(X); self.net.eval(); out = []
        with torch.no_grad():
            for s in range(0, len(A), 65536):
                o = self.net(torch.from_numpy(A[s:s + 65536]).to(self.device))
                if self.loss == "bce":
                    o = torch.sigmoid(o)
                out.append(o.cpu().numpy())
        r = np.concatenate(out) if out else np.zeros((0, self.out_dim))
        return r[:, 0] if self.out_dim == 1 else r

RATE_MODEL_WEIGHT = 0.25  # 0.25 model rate + 0.75 player's past per-minute rate (last 10 played games)
TAUS = [0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95]

def xgb_train_predict(Xtr, ytr, Xte, gpu, objective="reg:squarederror", rounds=400, **kw):
    import xgboost as xgb
    params = {"objective": objective, "max_depth": 5, "eta": 0.05, "subsample": 0.8, "colsample_bytree": 0.8,
              "min_child_weight": 10, "lambda": 2.0, "tree_method": "hist", "device": "cuda" if gpu else "cpu", "seed": 7}
    params.update(kw)
    bst = xgb.train(params, xgb.DMatrix(Xtr, label=ytr), num_boost_round=rounds)
    return bst.predict(xgb.DMatrix(Xte)), bst

def fit_hierarchy(train, test, sport, gpu, device, smoke):
    """Returns predictions for test rows: p_play, minute quantiles, per-minute rates, dispersion."""
    rounds = 60 if smoke else 400
    Xtr = train[FEATS].astype(np.float32); Xte = test[FEATS].astype(np.float32)
    res = pd.DataFrame(index=test.index)
    # 1) availability
    if train["played"].nunique() > 1:
        px, _ = xgb_train_predict(Xtr, train["played"].values, Xte, gpu, objective="binary:logistic", rounds=rounds)
        m = TorchMLP(device, 1, epochs=20 if smoke else 30, loss="bce").fit(Xtr.values, train["played"].values)
        res["p_play"] = 0.5 * px + 0.5 * m.predict(Xte.values)
    else:
        res["p_play"] = 1.0
    trp = train[train["played"] == 1]
    Xp = trp[FEATS].astype(np.float32)
    # 2) minutes quantiles (PyTorch) + mean (XGBoost)
    qm = TorchMLP(device, len(TAUS), epochs=60 if smoke else 80, loss="quantile")
    qm.taus = TAUS
    qm.fit(Xp.values, trp["minutes"].values.astype(float))
    Q = qm.predict(Xte.values)
    Q = np.sort(Q, axis=1)
    for j, t in enumerate(TAUS):
        res[f"min_q{int(t*100):02d}"] = Q[:, j]
    pm_mean, _ = xgb_train_predict(Xp, trp["minutes"].values, Xte, gpu, rounds=rounds)
    res["min_mean_pred"] = pm_mean
    # CatBoost GPU minutes mean as second view
    try:
        from catboost import CatBoostRegressor
        cb = CatBoostRegressor(iterations=60 if smoke else 500, depth=6, learning_rate=0.05, task_type="GPU" if gpu else "CPU",
                               devices="0", verbose=False, allow_writing_files=False, random_seed=3)
        cb.fit(Xp.fillna(-999), trp["minutes"].values)
        res["min_mean_pred"] = 0.5 * pm_mean + 0.5 * cb.predict(Xte.fillna(-999))
    except Exception as e:
        log("catboost minutes failed", repr(e))
    # 3) per-minute rates and dispersion per stat
    disp = {}
    mins = trp["minutes"].values.astype(float)
    for st in STATS[sport]:
        y = trp[st].values.astype(float)
        ok = np.isfinite(y) & np.isfinite(mins) & (mins > 0)
        if ok.sum() < 200:
            continue
        rate_pred, _ = xgb_train_predict(Xp[ok], y[ok], Xte, gpu, objective="count:poisson", rounds=rounds,
                                         base_margin=None) if False else (None, None)
        # rate model: predict stat count with exposure via log minutes offset
        import xgboost as xgb
        d = xgb.DMatrix(Xp[ok], label=y[ok], base_margin=np.log(mins[ok]))
        params = {"objective": "count:poisson", "max_depth": 4, "eta": 0.05, "subsample": 0.8, "colsample_bytree": 0.8,
                  "min_child_weight": 20, "tree_method": "hist", "device": "cuda" if gpu else "cpu", "seed": 7}
        bst = xgb.train(params, d, num_boost_round=rounds)
        rate = bst.predict(xgb.DMatrix(Xte, base_margin=np.zeros(len(Xte))))  # per-minute rate
        rate = np.clip(rate, 1e-4, None)
        # shrink model rate toward the player's own past per-minute rate (past-only feature); fixed weight, set before launch
        if f"rate_{st}" in test.columns:
            hr = test[f"rate_{st}"].values.astype(float)
            hr = np.where(np.isfinite(hr) & (hr > 0), hr, rate)
            rate = RATE_MODEL_WEIGHT * rate + (1 - RATE_MODEL_WEIGHT) * hr
        res[f"rate_pred_{st}"] = np.clip(rate, 1e-4, None)
        # dispersion: variance / mean of counts conditional on prediction (Pearson)
        fit_rate = bst.predict(xgb.DMatrix(Xp[ok], base_margin=np.log(mins[ok])))
        pear = np.sum((y[ok] - fit_rate) ** 2 / np.clip(fit_rate, 1e-3, None)) / max(1, ok.sum() - 1)
        disp[st] = float(pear)
    return res, disp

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
    return (float(min(ts)) if ts else float("nan")), max(1, min(n1, n2) - 1)

def p_one_sided(t, df=None):
    from scipy import stats
    if t is None or not np.isfinite(t):
        return float("nan")
    return float(1 - stats.t.cdf(t, df)) if df is not None and df >= 1 else float(1 - stats.norm.cdf(t))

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

def fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        if isinstance(x, (int, np.integer)):
            return str(int(x))
        xf = float(x)
        return f"{xf:.{nd}f}" if np.isfinite(xf) else "NA"
    except Exception:
        return str(x)

# -----------------------------------------------------------------------------
# Joint game simulation on CUDA
# -----------------------------------------------------------------------------
SIM = {"pace_sd": 0.05, "margin_sd": 13.5, "blowout_thr": {"NBA": 15.0, "NHL": 3.0}, "blowout_min_cut": {"NBA": 0.18, "NHL": 0.08},
       "team_minutes": {"NBA": 240.0, "NHL": 300.0}, "comp_strength": 0.5, "min_noise_sd": 0.12}

def simulate_games(players, legs_by_player, sport, disp, trials, device, seed):
    """players: rows for one fold's target player-games with model predictions (one row per sport/game/pid).
    Returns dict (game_id, pid) -> dict(stat -> np.int16 array of simulated stat, length trials) plus played array.
    legs_by_player is unused placeholder."""
    import torch
    out = {}
    gen = torch.Generator(device=device); gen.manual_seed(int(seed) % (2**31 - 1))
    taus = torch.tensor(TAUS, device=device, dtype=torch.float32)
    qcols = [f"min_q{int(t*100):02d}" for t in TAUS]
    stats = [s for s in STATS[sport] if f"rate_pred_{s}" in players.columns and s != "pra"]
    for gid, g in players.groupby("game_id"):
        n = len(g)
        # shared factors
        pace = torch.exp(SIM["pace_sd"] * torch.randn(trials, 1, generator=gen, device=device))
        margin_mu = float(np.nanmean(g["spread_team"].values)) if np.isfinite(g["spread_team"].values.astype(float)).any() else 0.0
        margin = margin_mu + SIM["margin_sd"] * torch.randn(trials, 1, generator=gen, device=device)
        blow = (margin.abs() > SIM["blowout_thr"][sport]).float()
        Q = torch.tensor(np.nan_to_num(g[qcols].values.astype(np.float32), nan=0.0), device=device)  # n x q
        u = torch.rand(trials, n, generator=gen, device=device).clamp(TAUS[0], TAUS[-1])
        # inverse CDF by linear interpolation across quantile knots
        idx = torch.searchsorted(taus, u.contiguous()).clamp(1, len(TAUS) - 1)
        t0 = taus[idx - 1]; t1 = taus[idx]
        q0 = Q.T[idx - 1, torch.arange(n, device=device)[None, :]]
        q1 = Q.T[idx, torch.arange(n, device=device)[None, :]]
        mins = q0 + (q1 - q0) * (u - t0) / (t1 - t0)
        mins = mins * torch.exp(SIM["min_noise_sd"] * torch.randn(trials, n, generator=gen, device=device) - 0.5 * SIM["min_noise_sd"] ** 2)
        starter_like = torch.tensor((g["min_mean10"].fillna(0).values >= (24.0 if sport == "NBA" else 15.0)).astype(np.float32), device=device)[None, :]
        mins = mins * (1 - blow * starter_like * SIM["blowout_min_cut"][sport])
        mins = mins * pace
        # teammate competition: rescale each team's minutes toward its budget
        teams = g["team"].values
        for tm in pd.unique(teams):
            cols = np.where(teams == tm)[0]
            if len(cols) < 3:
                continue
            tot = mins[:, cols].sum(1, keepdim=True).clamp(min=1.0)
            budget = SIM["team_minutes"][sport] * pace
            mins[:, cols] = mins[:, cols] * (budget / tot) ** SIM["comp_strength"]
        p_play = torch.tensor(g["p_play"].values.astype(np.float32), device=device)[None, :]
        played = (torch.rand(trials, n, generator=gen, device=device) < p_play)
        mins = torch.where(played, mins.clamp(min=0.0), torch.zeros_like(mins))
        sim_stats = {}
        for st in stats:
            rate = torch.tensor(np.clip(g[f"rate_pred_{st}"].values.astype(np.float32), 1e-4, None), device=device)[None, :]
            lam = mins * rate * pace
            d = disp.get(st, 1.0)
            if d > 1.05:  # negative binomial via gamma-poisson mixture
                # NB2: Var = mu + mu^2/k with Var/mu = d  =>  k = mu/(d-1) (per trial/player).
                # Old code used k = 1/(d-1), i.e. assumed mu = 1, which made k ~ mu times too small and blew up the variance.
                kshape = (lam / (d - 1.0)).clamp(min=1e-3)
                gam = torch.distributions.Gamma(kshape, kshape).sample().to(device)
                lam = lam * gam
            sim_stats[st] = torch.poisson(lam.clamp(max=1e4), generator=gen)
        if sport == "NBA" and all(s in sim_stats for s in ["pts", "reb", "ast"]):
            sim_stats["pra"] = sim_stats["pts"] + sim_stats["reb"] + sim_stats["ast"]
        played_np = played.cpu().numpy()
        mins_np = mins.cpu().numpy().astype(np.float32)  # float16 overflowed to inf in downstream std/sums
        stats_np = {k: v.cpu().numpy().astype(np.int16) for k, v in sim_stats.items()}
        for j, r in enumerate(g.itertuples(index=False)):
            out[(gid, str(r.pid))] = {"played": played_np[:, j], "minutes": mins_np[:, j], **{k: v[:, j] for k, v in stats_np.items()}}
    return out

def leg_hit_sims(leg, sims, sport_game_lookup):
    key = sport_game_lookup.get(leg.leg_key)
    if key is None or key not in sims or leg.stat not in sims[key] or not np.isfinite(leg.thr):
        return None
    s = sims[key]
    yes = s[leg.stat] >= leg.thr
    # Protected / standard props settle on stats if played; DNP -> void (excluded). Use played trials only.
    return yes if leg.side == "yes" else ~yes, s["played"]

# -----------------------------------------------------------------------------
# Postgame cause labels from box scores
# -----------------------------------------------------------------------------
def box_labels(legs, panels):
    rows = []
    lut = {}
    for sport in ["NBA", "NHL"]:
        p = panels[sport]
        for r in p[p["src"].isin(["nba_box", "nhl_box"])].itertuples(index=False):
            lut[(sport, r.game_id, str(r.pid))] = r
    return lut

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="/root/batch10/data")
    ap.add_argument("--out-dir", default="/root/batch10/out")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--mc-trials", type=int, default=6000000)
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    import torch
    gpu = (not args.cpu) and torch.cuda.is_available()
    device = torch.device("cuda" if gpu else "cpu")
    gpu_name = torch.cuda.get_device_name(0) if gpu else "cpu"
    log(f"{VERSION} start smoke={args.smoke} gpu={gpu} device={gpu_name} torch={torch.__version__}")
    assert "lightgbm" not in sys.modules
    dd = args.data_dir
    inputs = {}
    for rel in ["freebuff_runs/fs_nba_base.parquet", "freebuff_runs/fs_nhl_dataset.parquet", "freebuff_runs/fs_parlay_legs.parquet",
                "freebuff_runs/fs_parlay_forward_legs.parquet", "box/nba_box_player_games.parquet", "box/nhl_box_player_games.parquet",
                "loss_autopsy/legs_all.jsonl", "claude_handoff/real_ticket_legs_export.csv", "claude_handoff/real_tickets_export.csv",
                "combo/kalshi_combo_legs.parquet"]:
        p = os.path.join(dd, rel)
        if os.path.exists(p):
            inputs[rel] = file_meta(p)
    script_sha = sha256(os.path.abspath(__file__))
    log("script sha256", script_sha)

    panels = load_panels(dd)
    for k in panels:
        t1 = time.time()
        panels[k] = add_history_features(panels[k])
        log("features", k, len(panels[k]), "rows", round(time.time() - t1, 1), "s")
    raw, legs, pm, names = load_real(dd)
    legs = map_legs_to_players(legs, panels)
    date_ranges = {f"panel_{k}": {"min": str(v["date"].min()), "max": str(v["date"].max()), "rows": int(len(v)),
                                  "by_src": {s: int(n) for s, n in v["src"].value_counts().items()}} for k, v in panels.items()}
    for s, g in raw.groupby("src"):
        date_ranges[s] = {"min": str(g["date"].min()), "max": str(g["date"].max()), "rows": int(len(g))}
    for k, v in date_ranges.items():
        assert v["max"] < CUTOFF, f"holdout violation {k}"
    log("date ranges", json.dumps(date_ranges))

    # attach box outcome info for mapped legs (labels only)
    box_lut = {}
    for sport in ["NBA", "NHL"]:
        p = panels[sport]
        for r in p.itertuples(index=False):
            box_lut[(sport, r.date, str(r.pid))] = r
    def lab(r):
        if r.pid is None or r.sport not in ("NBA", "NHL"):
            return pd.Series({"box_found": 0})
        b = box_lut.get((r.sport, r.date, str(r.pid)))
        if b is None:
            return pd.Series({"box_found": 0})
        d = {"box_found": 1, "box_played": float(b.played), "box_minutes": float(b.minutes) if pd.notna(b.minutes) else np.nan,
             "box_margin": float(b.margin) if pd.notna(b.margin) else np.nan, "box_game_id": b.game_id,
             "box_min_mean10": float(b.min_mean10) if pd.notna(b.min_mean10) else np.nan}
        st = r.stat
        if st == "pra":
            vals = [getattr(b, s, np.nan) for s in ["pts", "reb", "ast"]]
            d["box_stat"] = float(np.sum(vals)) if all(pd.notna(v) for v in vals) else np.nan
        else:
            v = getattr(b, st, np.nan) if st is not None else np.nan
            d["box_stat"] = float(v) if pd.notna(v) else np.nan
        return pd.Series(d)
    legs = pd.concat([legs, legs.apply(lab, axis=1)], axis=1)
    legs["box_found"] = legs["box_found"].fillna(0).astype(int)

    def cause_of(r):
        if r.hit != 0:
            return None
        if r.box_found != 1:
            return "unknown_no_box"
        if r.box_played == 0:
            return "dnp"
        if np.isfinite(r.box_minutes) and np.isfinite(r.box_min_mean10) and r.box_min_mean10 > 0 and r.box_minutes < 0.75 * r.box_min_mean10:
            return "reduced_minutes"
        thr_b = 20.0 if r.sport == "NBA" else 4.0
        if np.isfinite(r.box_margin) and abs(r.box_margin) >= thr_b:
            return "blowout"
        return "normal_shortfall"
    legs["cause"] = legs.apply(cause_of, axis=1)
    prop = legs[legs["stat"].notna()]
    coverage = {
        "dedup_legs": int(len(legs)), "prop_legs": int(len(prop)),
        "protected_legs_graded": int((legs["protected"] == 1).sum()),
        "protected_prop_legs": int(((legs["protected"] == 1) & legs["stat"].notna()).sum()),
        "protected_mapped_to_player": int(((legs["protected"] == 1) & legs["pid"].notna()).sum()),
        "protected_with_box": int(((legs["protected"] == 1) & (legs["box_found"] == 1)).sum()),
        "protected_busts": int(((legs["protected"] == 1) & (legs["hit"] == 0)).sum()),
        "protected_bust_causes": {k: int(v) for k, v in legs[(legs["protected"] == 1) & (legs["hit"] == 0)]["cause"].value_counts().items()},
        "nonprotected_prop_bust_causes": {k: int(v) for k, v in legs[(legs["protected"] == 0) & legs["stat"].notna() & (legs["hit"] == 0)]["cause"].value_counts().items()},
        "map_methods": {k: int(v) for k, v in legs["map_method"].value_counts().items()},
        "note_batch08": "Batch 08 had postgame explanations for 9 of 131 Protected busts (122 unknown).",
    }
    pb = coverage["protected_bust_causes"]
    coverage["protected_busts_with_explanation"] = int(sum(v for k, v in pb.items() if not k.startswith("unknown")))
    log("coverage", json.dumps(coverage))

    # ---------------- walk-forward folds on real Kalshi prop legs
    target = legs[legs["stat"].notna() & legs["pid"].notna() & legs["sport"].isin(["NBA", "NHL"])].copy()
    real_dates = sorted(target["date"].unique())
    pre_dates = [d for d in real_dates if d < FORWARD_START]
    nblocks = 2 if args.smoke else 4
    blocks = [list(b) for b in np.array_split(np.array(pre_dates), nblocks)] if pre_dates else []
    folds = [{"name": f"wf{i+1}", "start": b[0], "end": b[-1], "kind": "wf"} for i, b in enumerate(blocks) if len(b)]
    folds.append({"name": "forward", "start": FORWARD_START, "end": "2026-12-26", "kind": "forward"})
    for i, f in enumerate(folds):
        f["order"] = i
    log("folds", json.dumps(folds))
    total_trials_target = 300000 if args.smoke else max(args.mc_trials, 5000000)
    n_games_total = target.groupby(["sport", "date", "game_code"]).ngroups
    trials_per_game = int(math.ceil(total_trials_target / max(1, n_games_total)))
    trials_per_game = max(trials_per_game, 2000 if args.smoke else 5000)
    log("games", n_games_total, "trials_per_game", trials_per_game)

    scored_parts = []; fold_reports = []; model_info = {}; sim_store = {}
    trials_done = 0
    for fd in folds:
        te_legs = target[(target["date"] >= fd["start"]) & (target["date"] <= fd["end"])].copy()
        if len(te_legs) == 0:
            continue
        fr = {"fold": fd["name"], "kind": fd["kind"], "test_start": fd["start"], "test_end": fd["end"], "test_legs": int(len(te_legs)),
              "sports": {}}
        fold_sims = {}
        lookup = {}
        for sport in ["NBA", "NHL"]:
            tl = te_legs[te_legs["sport"] == sport]
            if len(tl) == 0:
                continue
            panel = panels[sport]
            train = panel[(panel["date"] < fd["start"]) & (panel["prior_games"] >= 3)]
            if args.smoke and len(train) > 40000:
                train = train.sample(40000, random_state=0)
            # target player-games: all panel rows on test dates for games containing target legs, so teammate competition is represented
            test_dates = set(tl["date"])
            tgt_players = panel[panel["date"].isin(test_dates)].copy()
            keys = set(zip(tl["date"], tl["pid"].astype(str)))
            games_needed = set()
            for r in tgt_players.itertuples(index=False):
                if (r.date, str(r.pid)) in keys:
                    games_needed.add(r.game_id)
            tgt_players = tgt_players[tgt_players["game_id"].isin(games_needed)].drop_duplicates(["game_id", "pid"])
            te_games = set(tgt_players["game_id"])
            train = train[~train["game_id"].isin(te_games)]
            assert len(train) == 0 or train["date"].max() < fd["start"]
            t1 = time.time()
            preds, disp = fit_hierarchy(train, tgt_players, sport, gpu, device, args.smoke)
            for c in preds.columns:
                tgt_players[c] = preds[c].values
            sims = simulate_games(tgt_players, None, sport, disp, trials_per_game, device, seed=fd["order"] * 100 + (1 if sport == "NBA" else 2))
            trials_done += trials_per_game * len(games_needed)
            for r in tgt_players.itertuples(index=False):
                fold_sims[(r.game_id, str(r.pid))] = sims.get((r.game_id, str(r.pid)))
            for r in tgt_players.itertuples(index=False):
                lookup[(r.date, str(r.pid))] = (r.game_id, str(r.pid))
            fr["sports"][sport] = {"train_rows": int(len(train)), "train_max_date": str(train["date"].max()) if len(train) else None,
                                   "target_player_games": int(len(tgt_players)), "games_simulated": int(len(games_needed)),
                                   "dispersion_var_over_mean": disp, "secs": round(time.time() - t1, 1),
                                   "game_overlap_train_test": int(len(set(train["game_id"]) & te_games))}
            # availability / minutes accuracy on test player-games (labels)
            tp = tgt_players
            fr["sports"][sport]["play_rate_actual"] = float(tp["played"].mean())
            fr["sports"][sport]["play_rate_pred"] = float(tp["p_play"].mean())
            fr["sports"][sport]["play_brier"] = brier(tp["played"], tp["p_play"])
            played_tp = tp[tp["played"] == 1]
            if len(played_tp):
                fr["sports"][sport]["minutes_mae_median_pred"] = float(np.mean(np.abs(played_tp["minutes"] - played_tp["min_q50"])))
                fr["sports"][sport]["minutes_mae_prior10"] = float(np.mean(np.abs(played_tp["minutes"] - played_tp["min_mean10"]))) if played_tp["min_mean10"].notna().any() else None
                inside = ((played_tp["minutes"] >= played_tp["min_q10"]) & (played_tp["minutes"] <= played_tp["min_q90"])).mean()
                fr["sports"][sport]["minutes_80pct_interval_coverage"] = float(inside)
        # score legs
        recs = []
        for r in te_legs.itertuples(index=False):
            key = lookup.get((r.date, str(r.pid)))
            s = fold_sims.get(key) if key is not None else None
            rec = {"leg_key": r.leg_key, "p_sim": np.nan, "p_sim_played": np.nan, "sim_play_prob": np.nan}
            if s is not None and r.stat in s and np.isfinite(r.thr):
                yes = s[r.stat] >= r.thr
                hitv = yes if r.side == "yes" else ~yes
                played = s["played"]
                rec["p_sim"] = float(hitv.mean())
                rec["p_sim_played"] = float(hitv[played].mean()) if played.any() else np.nan
                rec["sim_play_prob"] = float(played.mean())
                sim_store[(fd["name"], r.leg_key)] = (np.asarray(hitv, dtype=bool), np.asarray(played, dtype=bool))
            recs.append(rec)
        sc = pd.concat([te_legs.reset_index(drop=True), pd.DataFrame(recs).drop(columns=["leg_key"])], axis=1)
        sc["fold"] = fd["name"]; sc["kind"] = fd["kind"]; sc["fold_order"] = fd["order"]
        scored_parts.append(sc)
        ev = sc[sc["hit"].notna() & sc["ask"].notna() & sc["p_sim_played"].notna()]
        for sl, m in [("all_mapped_props", np.ones(len(ev), bool)), ("protected", (ev["protected"] == 1).values),
                      ("nonprotected", (ev["protected"] == 0).values)]:
            sub = ev[m]
            if len(sub) == 0:
                continue
            fr[sl] = {"n": int(len(sub)), "hit": float(sub["hit"].mean()), "mean_ask": float(sub["ask"].mean()),
                      "sim_logloss": logloss(sub["hit"], sub["p_sim_played"]), "market_logloss": logloss(sub["hit"], sub["ask"]),
                      "sim_brier": brier(sub["hit"], sub["p_sim_played"]), "market_brier": brier(sub["hit"], sub["ask"]),
                      "sim_auc": auc(sub["hit"], sub["p_sim_played"]), "market_auc": auc(sub["hit"], sub["ask"]),
                      "sim_mean_p": float(sub["p_sim_played"].mean())}
        fr["mapped_scored_legs"] = int(sc["p_sim_played"].notna().sum())
        fold_reports.append(fr)
        log("fold", json.dumps(fr, default=str)[:3000])
    scored = pd.concat(scored_parts, ignore_index=True)
    scored.to_parquet(os.path.join(args.out_dir, "scored_prop_legs.parquet"), index=False)
    log("simulation trials done", trials_done)

    # ---------------- single-leg paper strategies
    s = scored[scored["hit"].notna() & scored["ask"].notna() & (scored["ask"] > 0) & (scored["ask"] < 1) & scored["p_sim_played"].notna()].copy()
    s["fee"] = kalshi_fee(s["ask"])
    s["model_edge_after_fee"] = s["p_sim_played"] - s["ask"] - s["fee"]
    s["pnl"] = s["hit"] - s["ask"] - s["fee"]
    strat_rows = []
    def summ(df, pnl_col="pnl"):
        if len(df) == 0:
            return {"n": 0}
        x = df[pnl_col].values.astype(float)
        tm, dfree = min_cluster_t(x, df["game"].values, df["date"].values)
        return {"n": int(len(df)), "wins": int((x > 0).sum()), "losses": int((x < 0).sum()), "mean_pnl": float(x.mean()),
                "hit": float(df["hit"].mean()) if "hit" in df else None, "t_min_cluster": tm, "df": dfree}
    single_results = {}
    for name, cfg in SINGLE_STRATEGIES.items():
        if cfg["slice"] == "protected":
            base = s[s["protected"] == 1]
        elif cfg["slice"] == "nonprotected_props":
            base = s[s["protected"] == 0]
        else:
            base = s
        base = base[base["sport"].isin(MAIN)]
        if name == "S3_prot_skip_model_neg_edge":
            sel = base.copy()
            sel["pnl_s"] = np.where(sel["model_edge_after_fee"] < 0, 0.0, sel["pnl"])
            col = "pnl_s"
        elif "3c" in cfg["rule"]:
            sel = base[base["model_edge_after_fee"] > 0.03]; col = "pnl"
        else:
            sel = base[base["model_edge_after_fee"] > 0.0]; col = "pnl"
        rec = {"strategy": name, **cfg}
        for kind in ["wf", "forward"]:
            k_sel = sel[sel["kind"] == kind]; k_base = base[base["kind"] == kind]
            r = summ(k_sel, col)
            r["baseline_all_n"] = int(len(k_base)); r["baseline_all_mean_pnl"] = float(k_base["pnl"].mean()) if len(k_base) else None
            r["frac_of_slice_selected"] = float(len(k_sel) / len(k_base)) if len(k_base) else None
            if name == "S3_prot_skip_model_neg_edge":
                r["frac_skipped"] = float((k_sel["model_edge_after_fee"] < 0).mean()) if len(k_sel) else None
            rec[kind] = r
        single_results[name] = rec
    log("single strategies done")

    # ---------------- parlays and combos
    parlay = run_parlays_and_combos(dd, raw, legs, scored, pm, device, gpu, args, trials_per_game, sim_store)
    log("parlays done", json.dumps({k: v for k, v in parlay.items() if k in ("tickets_evaluated", "sim_trials_parlay")}))

    # ---------------- gate
    cands = []
    for name, rec in single_results.items():
        cands.append(("single", name, rec.get("wf", {}), rec.get("forward", {})))
    for name, rec in parlay.get("strategy_results", {}).items():
        cands.append(("parlay", name, rec.get("wf", {}), rec.get("forward", {})))
    n_tests = len(cands)
    gate_rows = []
    for typ, name, wf, fw in cands:
        reasons = []
        if fw.get("n", 0) < 50: reasons.append("forward_n<50")
        if fw.get("wins", 0) < 3 or fw.get("losses", 0) < 3: reasons.append("forward_wins_or_losses<3")
        if not (np.isfinite(wf.get("t_min_cluster", np.nan)) and wf.get("t_min_cluster", 0) >= 2.0): reasons.append("wf_cluster_t<2")
        tf = fw.get("t_min_cluster", np.nan)
        if not (np.isfinite(tf) and tf >= 3.0): reasons.append("forward_cluster_t<3")
        if not ((fw.get("mean_pnl") or -1) > 0): reasons.append("ev_after_fee<=0")
        p = p_one_sided(tf, fw.get("df")) if np.isfinite(tf) else np.nan
        gate_rows.append({"type": typ, "strategy": name, "wf": wf, "forward": fw, "p_forward": p, "reasons": reasons})
    bonf = [min(1.0, g["p_forward"] * n_tests) if np.isfinite(g["p_forward"]) else np.nan for g in gate_rows]
    qs = bh([g["p_forward"] for g in gate_rows])
    for g, b_, q_ in zip(gate_rows, bonf, qs):
        g["bonferroni_p"] = b_; g["bh_q"] = float(q_) if np.isfinite(q_) else None
        if not (np.isfinite(b_) and b_ < 0.05): g["reasons"].append("bonferroni>=0.05")
        if not (np.isfinite(q_) and q_ < 0.05): g["reasons"].append("bh_q>=0.05")
        g["status"] = "PROMOTE" if not g["reasons"] else ("SHADOW" if (np.isfinite(g["forward"].get("t_min_cluster", np.nan)) and g["forward"].get("t_min_cluster", 0) >= 1.5 and (g["forward"].get("mean_pnl") or 0) > 0) else "REJECT")
    gate_summary = {"n_tests_bonferroni": n_tests, "promote": sum(g["status"] == "PROMOTE" for g in gate_rows),
                    "shadow": sum(g["status"] == "SHADOW" for g in gate_rows), "reject": sum(g["status"] == "REJECT" for g in gate_rows)}

    rep = {"version": VERSION, "smoke": bool(args.smoke), "gpu": gpu_name, "cuda_used": bool(gpu), "script_sha256": script_sha,
           "holdout_rule": "all inputs filtered and asserted date < 2026-12-27; forward window 2026-12-18..2026-12-26",
           "inputs": inputs, "date_ranges": date_ranges, "coverage": coverage,
           "features": FEATS, "feature_note": "all features computed from strictly earlier dates of the same player/team; teammate absences not used (no reliable pregame source for the Protected window)",
           "models": {"availability": "XGBoost CUDA binary + PyTorch MLP", "minutes": "PyTorch quantile MLP (taus " + str(TAUS) + ") + XGBoost/CatBoost GPU mean",
                      "production": "XGBoost CUDA Poisson rate with log-minutes offset; negative-binomial dispersion if var/mean > 1.05",
                      "shared_factors": SIM},
           "folds": folds, "trials_per_game": trials_per_game, "simulation_trials_total": int(trials_done + parlay.get("sim_trials_parlay", 0)),
           "fold_reports": fold_reports, "single_leg_strategies": single_results, "parlay_and_combo": parlay,
           "predeclared_strategies": {"single": SINGLE_STRATEGIES, "parlay": PARLAY_STRATEGIES},
           "gate": {"gate": GATE, **gate_summary, "candidates": gate_rows},
           "runtime_secs": round(time.time() - T0, 1)}
    with open(os.path.join(args.out_dir, "batch10_player_simulation_report.json"), "w") as f:
        json.dump(rep, f, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    write_md(rep, os.path.join(args.out_dir, "batch10_player_simulation_report.md"))
    log("done", rep["runtime_secs"])

# -----------------------------------------------------------------------------
# Parlays (paper 2-4 leg tickets built from real Kalshi legs) and real combos
# -----------------------------------------------------------------------------
def run_parlays_and_combos(dd, raw, legs, scored, pm, device, gpu, args, trials_per_game, sim_store):
    store = sim_store
    out = {"pricing_note": "Paper parlays are priced as the product of the real leg asks (approximation; no recorded combo price for constructed tickets). "
                          "Real combos use the recorded fill multiplier (cost = 1/multiplier) when present in the ticket export."}
    s = scored[scored["hit"].notna() & scored["ask"].notna() & (scored["ask"] > 0) & (scored["ask"] < 1)].copy()
    s["fee1"] = kalshi_fee(s["ask"])
    s["edge"] = np.where(s["p_sim_played"].notna(), s["p_sim_played"] - s["ask"] - s["fee1"], np.nan)
    hitmap = {(f, lk): h for f, lk, h in zip(s["fold"], s["leg_key"], s["hit"])}
    tickets = []
    for (fold, date), g in s.groupby(["fold", "date"]):
        g = g.sort_values("ticker", kind="mergesort").reset_index(drop=True)
        for k in (2, 3, 4):
            for st in range(k):
                gg = g.iloc[st:]
                nfull = len(gg) // k
                for j in range(nfull):
                    tickets.append((k, fold, date, gg.iloc[j * k:(j + 1) * k]))
    rows = []
    sim_trials = 0
    for k, fold, date, chunk in tickets:
        asks = chunk["ask"].values.astype(float)
        cost = float(np.prod(asks))
        if not (0 < cost < 1):
            continue
        fee = float(kalshi_fee(cost))
        hit = float(np.all(chunk["hit"].values == 1))
        vecs = []
        all_sim = True
        for r in chunk.itertuples(index=False):
            a = store.get((fold, r.leg_key))
            if a is None:
                all_sim = False; break
            vecs.append(a)
        p_joint = np.nan; p_indep = np.nan
        if all_sim and vecs:
            T = min(len(v[0]) for v in vecs)
            H = np.ones(T, bool); P = np.ones(T, bool)
            marg = []
            for hv, pv in vecs:
                H &= hv[:T].astype(bool); P &= pv[:T].astype(bool)
                marg.append(float(hv[:T][pv[:T]].mean()) if pv[:T].any() else float(hv[:T].mean()))
            p_joint = float(H[P].mean()) if P.any() else float(H.mean())
            p_indep = float(np.prod(marg))
            sim_trials += T
        elif chunk["p_sim_played"].notna().all():
            p_indep = float(np.prod(chunk["p_sim_played"].values))
        rows.append({"k": k, "fold": fold, "kind": chunk["kind"].iloc[0], "date": date,
                     "game": "|".join(sorted(set(chunk["game"]))), "n_games": int(chunk["game"].nunique()),
                     "ncaab": int((chunk["sport"] == "NCAAB").any()),
                     "n_protected": int(chunk["protected"].sum()), "all_modeled": int(chunk["edge"].notna().all()),
                     "min_edge": float(chunk["edge"].min()) if chunk["edge"].notna().all() else np.nan,
                     "cost": cost, "fee": fee, "hit": hit, "pnl": hit - cost - fee, "p_joint_sim": p_joint, "p_indep_sim": p_indep,
                     "leg_keys": ";".join(chunk["leg_key"]), "games_list": list(chunk["game"]), "asks": list(asks),
                     "prot": list(chunk["protected"])})
    tk = pd.DataFrame(rows)
    if len(tk):
        tk = tk.drop_duplicates(["k", "fold", "leg_keys"])
    out["tickets_evaluated"] = int(len(tk))
    res = {}
    def tsumm(df):
        if len(df) == 0:
            return {"n": 0}
        x = df["pnl"].values.astype(float)
        tm, dfree = min_cluster_t(x, df["game"].values, df["date"].values)
        return {"n": int(len(df)), "wins": int((x > 0).sum()), "losses": int((x < 0).sum()), "mean_pnl": float(x.mean()),
                "hit": float(df["hit"].mean()), "mean_cost": float(df["cost"].mean()), "t_min_cluster": tm, "df": dfree}
    npool = s[(s["protected"] == 0) & s["p_sim_played"].notna()]
    pool = {}
    for r in npool.itertuples(index=False):
        pool.setdefault((r.fold, r.game), []).append(r)
    for name, cfg in PARLAY_STRATEGIES.items():
        k = cfg["k"]
        base = tk[(tk["k"] == k) & (tk["ncaab"] == 0)] if len(tk) else tk
        rec = {"strategy": name, **cfg, "pricing": "product_of_real_asks_approximation"}
        if len(base) == 0:
            res[name] = rec; continue
        if name.startswith("P5"):
            new_rows = []
            for t in base.itertuples(index=False):
                if t.n_protected == 0 or not t.all_modeled:
                    continue
                keys = t.leg_keys.split(";")
                used = set(keys)
                asks = list(t.asks); leg_hits = []; ok = True
                for i, (lk, gm, pr) in enumerate(zip(keys, t.games_list, t.prot)):
                    if pr == 1:
                        cands = [c for c in pool.get((t.fold, gm), []) if c.leg_key not in used]
                        if not cands:
                            ok = False; break
                        c = max(cands, key=lambda c: c.edge)
                        used.add(c.leg_key); asks[i] = float(c.ask); leg_hits.append(float(c.hit))
                    else:
                        leg_hits.append(float(hitmap.get((t.fold, lk), 0.0)))
                if not ok:
                    continue
                cost = float(np.prod(asks))
                if not (0 < cost < 1):
                    continue
                fee = float(kalshi_fee(cost))
                h = float(all(x == 1 for x in leg_hits))
                new_rows.append({"kind": t.kind, "date": t.date, "game": t.game, "cost": cost, "hit": h, "pnl": h - cost - fee})
            sel = pd.DataFrame(new_rows) if new_rows else pd.DataFrame(columns=["kind", "pnl", "hit", "cost", "game", "date"])
            base_cmp = base[base["n_protected"] > 0]
        else:
            if name.startswith("P4"):
                sel = base[base["n_protected"] == 0]
            else:
                sel = base[(base["all_modeled"] == 1) & (base["min_edge"] > 0)]
            base_cmp = base
        for kind in ["wf", "forward"]:
            r = tsumm(sel[sel["kind"] == kind]) if len(sel) else {"n": 0}
            b = base_cmp[base_cmp["kind"] == kind]
            r["baseline_n"] = int(len(b)); r["baseline_mean_pnl"] = float(b["pnl"].mean()) if len(b) else None
            r["baseline_hit"] = float(b["hit"].mean()) if len(b) else None
            rec[kind] = r
        res[name] = rec
    out["strategy_results"] = res
    if len(tk):
        desc = {}
        for k, g in tk.groupby("k"):
            m = g["p_joint_sim"].notna()
            desc[f"{k}leg"] = {"n": int(len(g)), "hit_rate": float(g["hit"].mean()), "mean_product_asks": float(g["cost"].mean()),
                               "n_joint_simulated": int(m.sum()),
                               "mean_joint_sim_p": float(g.loc[m, "p_joint_sim"].mean()) if m.any() else None,
                               "mean_indep_sim_p": float(g.loc[m, "p_indep_sim"].mean()) if m.any() else None,
                               "same_game_share": float((g["n_games"] < k).mean())}
        out["paper_ticket_summary"] = desc
        tk.drop(columns=["games_list", "asks", "prot"]).to_parquet(os.path.join(args.out_dir, "paper_parlay_tickets.parquet"), index=False)

    # real combos
    combos = []
    tick = pd.read_csv(os.path.join(dd, "claude_handoff/real_tickets_export.csv"))
    tick = tick[(tick["platform"].astype(str).str.lower() == "kalshi")]
    mult = dict(zip(tick["ticket_id"].astype(str), num(tick["fill_price_or_mult"])))
    sc_map = {}
    for r in scored.itertuples(index=False):
        sc_map.setdefault(r.leg_key, r)
    for src in ["ticket_export", "combo_legs", "legs_all"]:
        rr = raw[raw["src"] == src]
        for tid, g in rr.groupby("ticket"):
            g = g.drop_duplicates("leg_key")
            if not g["result"].isin(["hit", "miss", "void"]).all():
                continue
            g = g[g["result"] != "void"]
            if len(g) < 2:
                continue
            combos.append((src, str(tid), g))
    seen = set(); crows = []
    for src, tid, g in combos:
        if tid in seen:
            continue
        seen.add(tid)
        keys = list(g["leg_key"])
        hit = float(all(x == "hit" for x in g["result"]))
        asks = [pm.get(kk, np.nan) for kk in keys]
        prod = float(np.prod(asks)) if all(np.isfinite(a) and 0 < a < 1 for a in asks) else np.nan
        m = mult.get(tid, np.nan)
        rec_cost = float(1.0 / m) if np.isfinite(m) and m > 1 else np.nan
        pj = np.nan; pi = np.nan; vecs = []; ps = []
        for kk in keys:
            r = sc_map.get(kk)
            if r is None:
                continue
            a = store.get((r.fold, kk))
            if a is not None and np.isfinite(r.p_sim_played):
                vecs.append(a); ps.append(float(r.p_sim_played))
        nsim = len(vecs)
        if nsim >= 2:
            T = min(len(v[0]) for v in vecs)
            H = np.ones(T, bool); P = np.ones(T, bool)
            for hv, pv in vecs:
                H &= hv[:T].astype(bool); P &= pv[:T].astype(bool)
            pj = float(H[P].mean()) if P.any() else float(H.mean())
            pi = float(np.prod(ps))
            sim_trials += T
        crows.append({"src": src, "ticket": tid, "n_legs": int(len(g)), "date": str(g["date"].min()), "hit": hit,
                      "n_protected": int(g["protected"].sum()), "n_modeled_legs": int(nsim), "product_asks": prod,
                      "recorded_cost": rec_cost, "p_joint_sim_modeled_legs": pj, "p_indep_sim_modeled_legs": pi,
                      "ncaab": int((g["sport"] == "NCAAB").any())})
    cb = pd.DataFrame(crows)
    out["sim_trials_parlay"] = int(sim_trials)
    if len(cb):
        cb.to_csv(os.path.join(args.out_dir, "real_combos_eval.csv"), index=False)
        rc = cb["recorded_cost"].notna()
        summ = {"n_real_combos": int(len(cb)), "hit_rate": float(cb["hit"].mean()),
                "n_with_recorded_price": int(rc.sum()),
                "mean_recorded_cost": float(cb.loc[rc, "recorded_cost"].mean()) if rc.any() else None,
                "hit_rate_recorded_price_subset": float(cb.loc[rc, "hit"].mean()) if rc.any() else None,
                "mean_product_asks": float(cb["product_asks"].mean()) if cb["product_asks"].notna().any() else None,
                "n_with_2plus_modeled_legs": int(cb["p_joint_sim_modeled_legs"].notna().sum())}
        mm = cb["p_joint_sim_modeled_legs"].notna()
        if mm.any():
            summ["modeled_subset"] = {"n": int(mm.sum()), "hit_rate": float(cb.loc[mm, "hit"].mean()),
                                      "mean_joint_sim_p_modeled_legs": float(cb.loc[mm, "p_joint_sim_modeled_legs"].mean()),
                                      "mean_indep_sim_p_modeled_legs": float(cb.loc[mm, "p_indep_sim_modeled_legs"].mean()),
                                      "note": "joint/indep probabilities cover only the modeled prop legs of each combo; other legs are excluded, so these exceed the full-combo probability"}
        wp = cb[cb["n_protected"] > 0]
        summ["combos_with_protected"] = {"n": int(len(wp)), "hit_rate": float(wp["hit"].mean()) if len(wp) else None}
        sub = cb[cb["n_modeled_legs"] == cb["n_legs"]]
        summ["all_legs_modeled"] = {"n": int(len(sub)), "hit_rate": float(sub["hit"].mean()) if len(sub) else None,
                                    "mean_joint_sim_p": float(sub["p_joint_sim_modeled_legs"].mean()) if sub["p_joint_sim_modeled_legs"].notna().any() else None,
                                    "mean_indep_sim_p": float(sub["p_indep_sim_modeled_legs"].mean()) if sub["p_indep_sim_modeled_legs"].notna().any() else None,
                                    "mean_product_asks": float(sub["product_asks"].mean()) if sub["product_asks"].notna().any() else None,
                                    "mean_recorded_cost": float(sub["recorded_cost"].mean()) if sub["recorded_cost"].notna().any() else None}
        out["real_combos"] = summ
    return out

def write_md(rep, path):
    L = []
    L.append(f"# Batch 10 player simulation report ({rep['version']})")
    L.append("")
    L.append(f"- Script SHA-256: {rep['script_sha256']}")
    L.append(f"- GPU: {rep['gpu']} (CUDA used: {rep['cuda_used']}); smoke: {rep['smoke']}; runtime {rep['runtime_secs']} s")
    L.append(f"- Holdout rule: {rep['holdout_rule']}")
    L.append(f"- Simulation trials (CUDA, real legs/tickets): {rep['simulation_trials_total']:,} (trials per game {rep['trials_per_game']:,})")
    L.append("")
    L.append("## Date ranges")
    for k, v in rep["date_ranges"].items():
        L.append(f"- {k}: {v['min']} .. {v['max']} ({v['rows']} rows)")
    L.append("")
    L.append("## Features (past-only)")
    L.append(", ".join(rep["features"]))
    L.append("")
    L.append(rep["feature_note"])
    L.append("")
    L.append("## Coverage")
    for k, v in rep["coverage"].items():
        L.append(f"- {k}: {json.dumps(v) if isinstance(v, (dict, list)) else v}")
    L.append("")
    L.append("## Walk-forward folds")
    for fr in rep["fold_reports"]:
        L.append(f"### {fr['fold']} ({fr['kind']}) {fr['test_start']} .. {fr['test_end']}: {fr['test_legs']} test prop legs, {fr.get('mapped_scored_legs')} scored by simulation")
        for sp, v in fr["sports"].items():
            L.append(f"- {sp}: " + ", ".join(f"{a}={fmt(b) if not isinstance(b, dict) else json.dumps({x: round(y, 3) for x, y in b.items()})}" for a, b in v.items()))
        for sl in ["all_mapped_props", "protected", "nonprotected"]:
            if sl in fr:
                v = fr[sl]
                L.append(f"- {sl}: n={v['n']} hit={fmt(v['hit'])} ask={fmt(v['mean_ask'])} sim_p={fmt(v['sim_mean_p'])} "
                         f"logloss sim/market={fmt(v['sim_logloss'])}/{fmt(v['market_logloss'])} brier sim/market={fmt(v['sim_brier'])}/{fmt(v['market_brier'])}")
        L.append("")
    L.append("## Single-leg paper strategies (Kalshi fee 0.07*P*(1-P) included)")
    for name, rec in rep["single_leg_strategies"].items():
        L.append(f"- {name}: " + " | ".join(f"{k}: " + ", ".join(f"{a}={fmt(b)}" for a, b in rec.get(k, {}).items()) for k in ["wf", "forward"]))
    L.append("")
    L.append("## Parlay paper strategies")
    pc = rep["parlay_and_combo"]
    L.append(pc.get("pricing_note", ""))
    for name, rec in pc.get("strategy_results", {}).items():
        L.append(f"- {name}: " + " | ".join(f"{k}: " + ", ".join(f"{a}={fmt(b)}" for a, b in rec.get(k, {}).items()) for k in ["wf", "forward"]))
    if "paper_ticket_summary" in pc:
        L.append("")
        L.append("Paper ticket summary: " + json.dumps(pc["paper_ticket_summary"]))
    if "real_combos" in pc:
        L.append("")
        L.append("## Real Kalshi combos")
        L.append(json.dumps(pc["real_combos"], indent=1))
    L.append("")
    L.append("## Promotion gate")
    g = rep["gate"]
    L.append(f"Gate: {json.dumps(g['gate'])}")
    L.append(f"Tests (Bonferroni family): {g['n_tests_bonferroni']}; PROMOTE {g['promote']}, SHADOW {g['shadow']}, REJECT {g['reject']}")
    for cnd in g["candidates"]:
        L.append(f"- {cnd['strategy']}: {cnd['status']} p={fmt(cnd['p_forward'])} bonf={fmt(cnd['bonferroni_p'])} bh={fmt(cnd['bh_q'])} reasons={','.join(cnd['reasons']) or 'none'}")
    L.append("")
    L.append("Research/paper only. No bets placed.")
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")

if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
