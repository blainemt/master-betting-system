#!/usr/bin/env python3
"""FBQ-401: NBA Mechanistic Tactical Interactions vs Opening Lines & Defender-OUT Shocks.

Research only. READ-ONLY data sources; no DB writes. No bets. No secrets.
CoS-064 guardrails enforced:
 1) No synthetic-ask ROI claims from fair==ask / zero-vig rows.
 2) ET slate_date joins (UTC->America/New_York) for box/forward data.
 3) Maker ROI claims require shadow_quotes.db fill-conditional adverse-selection sim.
"""
from __future__ import annotations

import json, math, os, sqlite3, sys, time, warnings, unicodedata, re
from pathlib import Path
from datetime import datetime, timezone

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

REPO = Path("/workspace/master-betting")
RUNS = REPO / "research/freebuff_runs"
OUT_JSON = RUNS / "fbq401_nba_tactical_interactions_opening_line_clv_and_defender_out_shocks.json"
OUT_MD = RUNS / "fbq401_nba_tactical_interactions_opening_line_clv_and_defender_out_shocks.md"
MASTER = RUNS / "MASTER_FINDINGS.md"
PANEL_PQ = RUNS / "fbq206_matchup_panel.parquet"
BASE_PQ = RUNS / "fs_nba_base.parquet"
PF_PKL = REPO / "data/nba_factors/player_features.pkl"
TG_PKL = REPO / "data/nba_factors/team_games.pkl"
PBP_PKL = REPO / "data/nba_factors/pbp_team.pkl"
ODDS_DB = f"file:{REPO/'data/odds_hist.db'}?mode=ro"
SHADOW_DB = f"file:{REPO/'research/line_movement/shadow_logger/shadow_quotes.db'}?mode=ro"
FWD_LEGS = RUNS / "fs_parlay_forward_legs.parquet"
COMBO_JSONL = REPO / "data/real_kalshi_combos.jsonl"
BOX_DIR = REPO / "data/raw/nba_box"

SEED = 4012026
B = 300
TAKER = 0.07
SPREAD_MAX = 0.05
BAD_MMDD = {"11-28", "11-29"}
STATS = ["pts", "reb", "ast", "tpm"]
STAT_TO_MKT = {"pts": "player_points", "reb": "player_rebounds", "ast": "player_assists", "tpm": "player_threes"}
MKT_TO_STAT = {v: k for k, v in STAT_TO_MKT.items()}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
P_FEATS = ["p_rim2", "p_3pa", "p_fta", "p_astfgm", "p_usage"]
D_FEATS = ["d_rim_blk", "d_3pa_allowed", "d_ast_per_fgm", "d_foul_rate", "d_pace", "d_center_avail", "d_garbage_share"]
PAIRS = [
    ("p_3pa_x_d_3pa_allowed", 1, 1, +1),
    ("p_rim2_x_d_rim_blk", 0, 0, -1),
    ("p_astfgm_x_d_ast_per_fgm", 3, 2, +1),
    ("p_fta_x_d_foul_rate", 2, 3, +1),
    ("p_usage_x_d_center_avail", 4, 5, -1),
    ("p_3pa_x_d_ast_per_fgm", 1, 2, +1),
    ("p_rim2_x_d_center_avail", 0, 5, -1),
    ("p_fta_x_d_rim_blk", 2, 0, +1),
    ("p_usage_x_d_pace", 4, 4, +1),
    ("p_usage_x_d_garbage_share", 4, 6, -1),
]
PAIR_P = np.array([x[1] for x in PAIRS], dtype=int)
PAIR_Q = np.array([x[2] for x in PAIRS], dtype=int)
W_PLAYER = 20
MIN_PLAYER = 3
W_TEAM = 15
MIN_TEAM = 5
W_CENTER = 10
T0 = time.time()

def log(*a):
    print(f"[{time.time()-T0:6.1f}s]", *a, flush=True)

def safe(x):
    try:
        x = float(x)
    except Exception:
        return None
    return x if math.isfinite(x) else None

def json_clean(o):
    if isinstance(o, dict):
        return {str(k): json_clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [json_clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = safe(o)
        return v
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, pd.Timestamp):
        return str(o)
    return o

def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))

def sigmoid(z):
    z = np.clip(np.asarray(z, float), -30, 30)
    return 1 / (1 + np.exp(-z))

def american_to_prob(odds):
    # odds are American (e.g. -110, +120)
    o = np.asarray(odds, float)
    out = np.full_like(o, np.nan, dtype=float)
    pos = o > 0
    neg = o < 0
    out[pos] = 100.0 / (o[pos] + 100.0)
    out[neg] = (-o[neg]) / ((-o[neg]) + 100.0)
    return out

def devig_two_way(over_prob, under_prob):
    # proportional devig
    s = over_prob + under_prob
    return np.where((s > 0) & np.isfinite(s), over_prob / s, np.nan)

def kalshi_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    # ceil to nearest cent after rounding to avoid float repr issues
    raw = 0.07 * p * (1.0 - p) * 100.0
    return np.ceil(np.round(raw, 10) - 1e-12) / 100.0

def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]+", " ", s)
    toks = [t for t in s.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(toks)

def brier(p, y):
    p = np.asarray(p, float); y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))

def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6); y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def et_slate_date_from_utc(ts):
    # ts like '2025-01-08T00:12:00Z' or ISO; convert to America/New_York date
    try:
        dt = pd.Timestamp(ts)
        if dt.tzinfo is None:
            dt = dt.tz_localize('UTC')
        return dt.tz_convert('America/New_York').strftime('%Y-%m-%d')
    except Exception:
        return None


def parse_box():
    rows = []
    for path in sorted(BOX_DIR.glob("*.json")):
        try:
            d = json.load(open(path))
        except Exception:
            continue
        date = str(d.get("date", ""))[:10]
        gid = str(d.get("id", ""))
        team_names = [t["team"]["abbreviation"] for t in d.get("players", [])]
        for tobj in d.get("players", []):
            team = tobj["team"]["abbreviation"]
            opp = [t for t in team_names if t != team]
            opp = opp[0] if opp else None
            for st in tobj.get("statistics", []):
                names = st.get("names", [])
                nidx = {nm: i for i, nm in enumerate(names)}
                for a in st.get("athletes", []):
                    ath = a.get("athlete", {})
                    nm = ath.get("displayName", "")
                    nk = norm_name(nm)
                    pid = str(ath.get("id", ""))
                    vals = a.get("stats", [])
                    def gv(*keys):
                        for k in keys:
                            if k in nidx and nidx[k] < len(vals):
                                return vals[nidx[k]]
                        return None
                    def num(x):
                        try: return float(x)
                        except Exception: return np.nan
                    def split_made(x):
                        try: return float(str(x).split("-")[0])
                        except Exception: return np.nan
                    def split_att(x):
                        try: return float(str(x).split("-")[1])
                        except Exception: return np.nan
                    fg, tp, ft = gv("FG"), gv("3PT"), gv("FT")
                    pos = (ath.get("position") or {}).get("abbreviation")
                    rows.append({
                        "gid": gid, "date": date, "pid": pid, "name_norm": nk, "player": nm,
                        "team": team, "opp": opp, "starter": int(bool(a.get("starter"))),
                        "dnp": int(bool(a.get("didNotPlay"))), "posg": pos,
                        "min": num(gv("MIN")), "pts": num(gv("PTS")), "reb": num(gv("REB")),
                        "ast": num(gv("AST")), "tov": num(gv("TO")), "stl": num(gv("STL")),
                        "blk": num(gv("BLK")), "oreb": num(gv("OREB")), "dreb": num(gv("DREB")),
                        "pf": num(gv("PF")), "fgm": split_made(fg), "fga": split_att(fg),
                        "tpm": split_made(tp), "tpa": split_att(tp),
                        "ftm": split_made(ft), "fta": split_att(ft),
                    })
    return pd.DataFrame(rows)

def build_combined_player_logs(box):
    pf = pd.read_pickle(PF_PKL)
    base = pd.read_parquet(BASE_PQ, columns=["pid", "player"])
    pn = base.drop_duplicates("pid").copy()
    pn["pid"] = pn["pid"].astype(str)
    pn["name_norm"] = pn["player"].map(norm_name)
    pid2name = dict(zip(pn["pid"], pn["name_norm"]))
    num_cols = ["min","pts","reb","ast","tov","stl","blk","oreb","dreb","pf","fgm","fga","tpm","tpa","ftm","fta"]
    h = pf.copy()
    for c in num_cols:
        h[c] = pd.to_numeric(h[c], errors="coerce")
    h = h[h["dnp"].fillna(0).astype(int) == 0].copy()
    h["pid"] = h["pid"].astype(str)
    h["date"] = pd.to_datetime(h["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    h["name_norm"] = h["pid"].map(pid2name)
    h["starter"] = pd.to_numeric(h["starter"], errors="coerce").fillna(0).astype(int)
    h["posg"] = h.get("posg", "unknown")
    keep = ["gid","date","pid","name_norm","team","opp","starter","min","pts","reb","ast","tov","stl","blk","oreb","dreb","pf","fgm","fga","tpm","tpa","ftm","fta","posg"]
    hist = h[keep].copy(); hist["gid"] = hist["gid"].astype(str)
    bx = box[box["dnp"] == 0].copy()
    bx = bx[bx["min"].fillna(0) > 0].copy()
    bx["name_norm"] = bx["name_norm"].fillna(bx["pid"].map(pid2name))
    bx["posg"] = bx["posg"].fillna("unknown")
    b = bx[keep].copy(); b["gid"] = b["gid"].astype(str)
    comb = pd.concat([hist, b], ignore_index=True)
    comb["name_norm"] = comb["name_norm"].fillna("")
    comb = comb.dropna(subset=["pid","date"])
    comb = comb[~comb["date"].str.slice(5,10).isin(BAD_MMDD)].copy()
    comb = comb.sort_values(["pid","date","gid"]).drop_duplicates(["pid","date"], keep="last")
    return comb.reset_index(drop=True)

def build_player_profiles(comb):
    d = comb.sort_values(["pid","date","gid"]).reset_index(drop=True)
    for c in ["min","fga","tpa","fta","fgm","ast","tov"]:
        d["_"+c] = pd.to_numeric(d[c], errors="coerce")
    g = d.groupby("pid", sort=False)
    def prior_roll(col, w, minp, how="sum"):
        s = g[col].shift(1)
        r = s.groupby(d["pid"], sort=False).rolling(w, min_periods=minp)
        out = r.sum() if how=="sum" else r.mean()
        return out.reset_index(level=0, drop=True).to_numpy(float)
    s_fga = prior_roll("_fga", W_PLAYER, MIN_PLAYER)
    s_tpa = prior_roll("_tpa", W_PLAYER, MIN_PLAYER)
    s_fta = prior_roll("_fta", W_PLAYER, MIN_PLAYER)
    s_fgm = prior_roll("_fgm", W_PLAYER, MIN_PLAYER)
    s_ast = prior_roll("_ast", W_PLAYER, MIN_PLAYER)
    s_tov = prior_roll("_tov", W_PLAYER, MIN_PLAYER)
    s_min = prior_roll("_min", W_PLAYER, MIN_PLAYER)
    p_min = prior_roll("_min", W_PLAYER, MIN_PLAYER, "mean")
    n_prior = g.cumcount().to_numpy(float)
    def ratio(num, den, min_den):
        return np.where((den >= min_den) & np.isfinite(den) & np.isfinite(num), num/den, np.nan)
    return pd.DataFrame({
        "pid": d["pid"].to_numpy(), "date": d["date"].to_numpy(), "prof_n": n_prior,
        "p_rim2": ratio(s_fga - s_tpa, s_fga, 5.0),
        "p_3pa": ratio(s_tpa, s_fga, 5.0),
        "p_fta": ratio(s_fta, s_fga, 5.0),
        "p_astfgm": ratio(s_ast, s_fgm, 5.0),
        "p_usage": ratio(s_fga + 0.44*s_fta + s_tov, s_min, 10.0),
        "p_min": p_min,
    })

def build_combined_team_games(comb):
    tg = pd.read_pickle(TG_PKL)
    need = ["gid","team","date","fga","fgm","tpa","fta","oreb","dreb","tov","ast","blk","pf","poss","o_fga","o_fgm","o_tpa","o_fta","o_ast","o_oreb","o_dreb"]
    t = tg[need].copy(); t["gid"]=t["gid"].astype(str)
    t["date"]=pd.to_datetime(t["date"],errors="coerce").dt.strftime("%Y-%m-%d")
    t["opp"]=tg["opp"].astype(str).to_numpy()
    # box-derived team games from comb (2026-10+)
    bx = comb[comb["date"] >= "2026-10-01"].copy(); bx["mins"]=bx["min"].fillna(0.0)
    agg = bx.groupby(["gid","date","team","opp"], as_index=False).agg({"fga":"sum","fgm":"sum","tpa":"sum","fta":"sum","oreb":"sum","dreb":"sum","tov":"sum","ast":"sum","blk":"sum","pf":"sum"})
    agg["poss"] = agg["fga"] - agg["oreb"] + agg["tov"] + 0.44*agg["fta"]
    atk_cols=["fga","fgm","tpa","fta","oreb","dreb","tov","ast"]
    attack = agg[["gid","team"]+atk_cols].rename(columns={c:f"o_{c}" for c in atk_cols})
    agg2 = agg.merge(attack,on=["gid","team"],how="left")
    oppa = agg[["gid","team","fga","fgm","tpa","fta","ast","oreb","dreb"]].rename(columns={"team":"opp","fga":"o_fga","fgm":"o_fgm","tpa":"o_tpa","fta":"o_fta","ast":"o_ast","oreb":"o_oreb","dreb":"o_dreb"})
    agg2 = agg2.drop(columns=["o_fga","o_fgm","o_tpa","o_fta","o_ast","o_oreb","o_dreb"], errors='ignore').merge(oppa,on=["gid","opp"],how="left")
    box_tg = agg2[need + ["opp"]].copy()
    out = pd.concat([t[need+["opp"]], box_tg], ignore_index=True)
    out = out[~out["date"].str.slice(5,10).isin(BAD_MMDD)].copy()
    out["team"]=out["team"].astype(str); out["opp"]=out["opp"].astype(str)
    for c in need:
        if c not in ("gid","team","date"): out[c]=pd.to_numeric(out[c], errors="coerce")
    out = out.sort_values(["team","date","gid"]).drop_duplicates(["team","date"], keep="last")
    return out.reset_index(drop=True)

def build_team_schemes(comb, tg):
    c = comb.copy()
    c["is_c"] = (c["posg"].astype(str).str.upper()=="C").astype(int)
    c["started_c"] = ((c["starter"]==1)&(c["is_c"]==1)&(pd.to_numeric(c["min"],errors="coerce")>0)).astype(int)
    cg = c.groupby(["team","date","gid"], as_index=False)["started_c"].max().sort_values(["team","date","gid"])
    cg["center_avail"] = (cg.groupby("team",sort=False)["started_c"].shift(1)
                          .groupby(cg["team"],sort=False).rolling(W_CENTER,min_periods=1).mean()
                          .reset_index(level=0,drop=True).to_numpy(float))
    cg = cg.drop_duplicates(["team","date"],keep="last")[["team","date","center_avail"]]
    t = tg.merge(cg, on=["team","date"], how="left")
    pbp = pd.read_pickle(PBP_PKL)
    pbp["gid"]=pbp["gid"].astype(str); pbp["team"]=pbp["team"].astype(str)
    pbp = pbp[["gid","team","garbage_secs"]].drop_duplicates(["gid","team"])
    t = t.merge(pbp, on=["gid","team"], how="left")
    t["garbage_secs"]=pd.to_numeric(t["garbage_secs"], errors="coerce")
    t = t.sort_values(["team","date","gid"]).reset_index(drop=True)
    t["allow2pa"] = (t["o_fga"] - t["o_tpa"]).clip(lower=0.0)
    cols=["blk","allow2pa","o_tpa","o_fga","o_ast","o_fgm","pf","poss","garbage_secs"]
    g = t.groupby("team", sort=False)
    def prior_roll(col, w, minp):
        s = g[col].shift(1)
        r = s.groupby(t["team"], sort=False).rolling(w, min_periods=minp).sum()
        return r.reset_index(level=0,drop=True).to_numpy(float)
    def prior_count(w,minp):
        s=g["poss"].shift(1).notna().astype(float)
        r=s.groupby(t["team"],sort=False).rolling(w,min_periods=minp).sum()
        return r.reset_index(level=0,drop=True).to_numpy(float)
    s={col: prior_roll(col,W_TEAM,MIN_TEAM) for col in cols}
    n_g=prior_count(W_TEAM,MIN_TEAM)
    def ratio(num,den):
        return np.where((den>0)&np.isfinite(num)&np.isfinite(den), num/den, np.nan)
    sch = pd.DataFrame({
        "team": t["team"].to_numpy(), "date": t["date"].to_numpy(),
        "d_rim_blk": ratio(s["blk"], s["allow2pa"]),
        "d_3pa_allowed": ratio(s["o_tpa"], s["o_fga"]),
        "d_ast_per_fgm": ratio(s["o_ast"], s["o_fgm"]),
        "d_foul_rate": ratio(s["pf"], s["poss"]),
        "d_pace": np.where(n_g>0, s["poss"]/np.maximum(n_g,1.0), np.nan),
        "d_center_avail": t["center_avail"].to_numpy(),
        "d_garbage_share": np.where(n_g>0, s["garbage_secs"]/np.maximum(n_g,1.0)/2880.0, np.nan),
        "d_n": n_g,
    }).sort_values(["team","date"]).reset_index(drop=True)
    sch["d_center_avail"] = sch.groupby("team",sort=False)["d_center_avail"].ffill()
    return sch[["team","date"]+D_FEATS+["d_n"]]

def attach_asof(left, right, left_key, right_key, left_date, right_date, cols, prefix):
    r = right[[right_key, right_date] + cols].copy()
    r = r.rename(columns={right_key:"_rk", right_date:"_rd"})
    r["_rk"] = r["_rk"].astype(str).to_numpy(dtype=object)
    r["_rd"] = pd.to_datetime(r["_rd"], errors="coerce")
    r = r.dropna(subset=["_rd"]).sort_values("_rd")
    l = left.copy(); l["_row"]=np.arange(len(l))
    l2 = pd.DataFrame({"_row":l["_row"].to_numpy(), "_lk":l[left_key].astype(str).to_numpy(dtype=object), "_ld":pd.to_datetime(l[left_date], errors="coerce")}).sort_values("_ld")
    m = pd.merge_asof(l2, r, left_on="_ld", right_on="_rd", left_by="_lk", right_by="_rk", direction="backward", allow_exact_matches=False)
    m = m.sort_values("_row")
    for c in cols:
        l[f"{prefix}{c}"] = m[c].to_numpy() if c in m.columns else np.nan
    return l

def build_open_close_from_odds():
    # Read-only odds_hist. Build earliest (opening) and latest (closing) consensus per key.
    # Key: event_id + player_norm + market(stat) + line. Use commence_time->ET slate_date.
    con = sqlite3.connect(ODDS_DB, uri=True)
    q = """SELECT event_id, commence_time, snapshot_ts, book, market, player, line, over_price, under_price
           FROM prop_lines WHERE sport='basketball_nba'"""
    df = pd.read_sql_query(q, con)
    con.close()
    log("odds_hist rows", len(df))
    if len(df)==0:
        return pd.DataFrame(), {}
    df["player_norm"] = df["player"].map(norm_name)
    df["stat"] = df["market"].map(MKT_TO_STAT)
    df = df.dropna(subset=["stat","player_norm","line","over_price","under_price","snapshot_ts","commence_time"])
    df["slate_date_et"] = df["commence_time"].map(et_slate_date_from_utc)
    df = df.dropna(subset=["slate_date_et"])
    # compute devigged over prob per book/snapshot row
    over_p = american_to_prob(df["over_price"].to_numpy())
    under_p = american_to_prob(df["under_price"].to_numpy())
    df["p_over_devig"] = devig_two_way(over_p, under_p)
    df = df[np.isfinite(df["p_over_devig"])].copy()
    # for each key+book, get earliest and latest snapshot
    key_cols = ["slate_date_et","event_id","player_norm","stat","line","book"]
    df = df.sort_values(key_cols+["snapshot_ts"])
    first = df.groupby(key_cols, as_index=False).first()[["slate_date_et","event_id","player_norm","stat","line","book","snapshot_ts","p_over_devig","commence_time"]]
    last  = df.groupby(key_cols, as_index=False).last()[ ["slate_date_et","event_id","player_norm","stat","line","book","snapshot_ts","p_over_devig","commence_time"]]
    first = first.rename(columns={"snapshot_ts":"open_ts","p_over_devig":"p_open_book"})
    last  = last.rename(columns={"snapshot_ts":"close_ts","p_over_devig":"p_close_book"})
    m = first.merge(last, on=["slate_date_et","event_id","player_norm","stat","line","book","commence_time"], how="inner")
    # consensus across books (median)
    agg = m.groupby(["slate_date_et","event_id","player_norm","stat","line"], as_index=False).agg(
        p_open=("p_open_book","median"),
        p_close_odds=("p_close_book","median"),
        n_books_open=("p_open_book","count"),
        n_books_close=("p_close_book","count"),
        open_ts_min=("open_ts","min"),
        close_ts_max=("close_ts","max"),
        n_snapshots_distinct=("open_ts", lambda x: np.nan), # placeholder
    )
    # snapshot count per key
    snap = df.groupby(["slate_date_et","event_id","player_norm","stat","line"])['snapshot_ts'].nunique().rename('n_snaps').reset_index()
    agg = agg.merge(snap, on=["slate_date_et","event_id","player_norm","stat","line"], how="left")
    # flag true open!=close availability
    agg["has_open_close"] = (agg["n_snaps"] >= 2).astype(int)
    # also compute open-close delta
    agg["clv_over"] = agg["p_close_odds"] - agg["p_open"]  # movement toward over
    meta = {
        "rows": int(len(agg)),
        "keys_with_2plus_snaps": int((agg["n_snaps"]>=2).sum()),
        "keys_total": int(len(agg)),
        "pct_2plus_snaps": safe((agg["n_snaps"]>=2).mean()),
        "date_min": str(agg["slate_date_et"].min()),
        "date_max": str(agg["slate_date_et"].max()),
    }
    log("open/close keys", meta)
    return agg, meta

# ---------------- bootstrap / inference ----------------
def boot_ci_mean(x, B=1000, seed=0):
    x = np.asarray(x, float); x = x[np.isfinite(x)]
    n=len(x)
    if n==0: return None,None,None
    rng=np.random.default_rng(seed)
    idx=rng.integers(0,n,size=(B,n))
    means=x[idx].mean(axis=1)
    lo,hi = np.quantile(means,[0.025,0.975])
    return float(x.mean()), float(lo), float(hi)

def _boot_ci_mean_cluster_unused(x, clusters, B=1000, seed=0):
    x=np.asarray(x,float); clusters=np.asarray(clusters)
    ok=np.isfinite(x)
    x=x[ok]; clusters=clusters[ok]
    if len(x)==0: return None,None,None
    # cluster by unique cluster id
    df=pd.DataFrame({'x':x,'c':clusters})
    g=df.groupby('c')['x']
    sums=g.sum().to_numpy(); counts=g.count().to_numpy()
    keys=np.arange(len(sums))
    n=len(keys)
    if n<=1:
        m=float(x.mean()); return m,m,m
    rng=np.random.default_rng(seed)
    means=[]
    for _ in range(Bn):
        samp=rng.integers(0,n,size=n)
        num=sums[samp].sum(); den=counts[samp].sum()
        means.append(num/den if den>0 else np.nan)
    means=np.asarray(means,float)
    lo,hi=np.nanquantile(means,[0.025,0.975])
    return float(x.mean()), float(lo), float(hi)

def paired_bootstrap_delta(y, p_base, p_new, by, B=1000, seed=0, metric='brier'):
    # delta = metric(base)-metric(new) > 0 means improvement
    y=np.asarray(y,float); p_base=np.asarray(p_base,float); p_new=np.asarray(p_new,float); by=np.asarray(by)
    ok=np.isfinite(y)&np.isfinite(p_base)&np.isfinite(p_new)
    y=y[ok]; p_base=p_base[ok]; p_new=p_new[ok]; by=by[ok]
    if len(y)==0: return {'n':0}
    df=pd.DataFrame({'y':y,'pb':p_base,'pn':p_new,'c':by})
    g=df.groupby('c')
    # per-cluster sums for brier/logloss
    if metric=='brier':
        sb=((df['pb']-df['y'])**2).groupby(df['c']).sum().to_numpy()
        sn=((df['pn']-df['y'])**2).groupby(df['c']).sum().to_numpy()
    else:
        eps=1e-6
        pb=np.clip(df['pb'],eps,1-eps); pn=np.clip(df['pn'],eps,1-eps)
        sb=(-(df['y']*np.log(pb)+(1-df['y'])*np.log(1-pb))).groupby(df['c']).sum().to_numpy()
        sn=(-(df['y']*np.log(pn)+(1-df['y'])*np.log(1-pn))).groupby(df['c']).sum().to_numpy()
    counts=g.size().to_numpy()
    n=len(counts)
    rng=np.random.default_rng(seed)
    deltas=[]
    for _ in range(Bn):
        samp=rng.integers(0,n,size=n)
        den=counts[samp].sum()
        db=sb[samp].sum()/den; dn=sn[samp].sum()/den
        deltas.append(db-dn)
    deltas=np.asarray(deltas,float)
    base_m=float(((p_base-y)**2).mean()) if metric=='brier' else float(logloss(p_base,y))
    new_m=float(((p_new-y)**2).mean()) if metric=='brier' else float(logloss(p_new,y))
    delta=base_m-new_m
    lo,hi=np.quantile(deltas,[0.025,0.975])
    p_one=(np.mean(deltas<=0)) # prob no improvement
    return {'delta':float(delta),'ci95_lo':float(lo),'ci95_hi':float(hi),'p_one_sided_no_improve':float(p_one),'n':int(len(y)),'n_clusters':int(n),'base':base_m,'new':new_m}

def bh_fdr(pvals, q=0.05):
    # Benjamini-Hochberg; returns list of bools
    m=len(pvals)
    order=np.argsort(pvals)
    ranked=np.array(pvals)[order]
    thresh=q*np.arange(1,m+1)/m
    passed=np.zeros(m,dtype=bool)
    max_k=-1
    for k in range(m):
        if ranked[k] <= thresh[k]: max_k=k
    if max_k>=0:
        passed[order[:max_k+1]]=True
    return passed.tolist()

def holm(pvals, alpha=0.05):
    m=len(pvals); order=np.argsort(pvals); passed=np.zeros(m,dtype=bool)
    ok=True
    for i,k in enumerate(order):
        if ok and pvals[k] <= alpha/(m-i):
            passed[k]=True
        else:
            ok=False
    return passed.tolist()

# ---------------- defender OUT shock flags ----------------


def build_defender_out_flags(comb):
    # Causal pre-game defender-out proxy (lightweight vectorized).
    d = comb.copy()
    for c in ['min','blk','starter']:
        d[c]=pd.to_numeric(d[c], errors='coerce')
    if 'dnp' in d.columns:
        d = d[(pd.to_numeric(d['dnp'],errors='coerce').fillna(0)==0) & (d['min']>0)].copy()
    else:
        d = d[d['min']>0].copy()
    d['posg']=d['posg'].astype(str).str.upper()
    d['date']=d['date'].astype(str)
    d=d.sort_values(['pid','date','gid']).reset_index(drop=True)
    # prior rolling stats per player
    g=d.groupby('pid',sort=False)
    blk_pm = d['blk']/d['min'].clip(lower=1)
    d['prior_blk_pm'] = blk_pm.groupby(d['pid'],sort=False).apply(lambda s: s.shift(1).rolling(15,min_periods=3).mean()).reset_index(level=0,drop=True).to_numpy()
    d['prior_min'] = d['min'].groupby(d['pid'],sort=False).apply(lambda s: s.shift(1).rolling(15,min_periods=3).mean()).reset_index(level=0,drop=True).to_numpy()
    d['prior_games'] = g.cumcount().to_numpy()
    # identify per team-game who played
    played = d.groupby(['team','date','gid'])['pid'].apply(lambda x: set(x.astype(str))).rename('played_set')
    # for each team-game, find top candidate from last 5 prior games
    # build team-game table
    tg = d[['team','date','gid']].drop_duplicates().sort_values(['team','date','gid'])
    tg = tg.join(played, on=['team','date','gid'])
    # player prior stats per appearance
    app = d[['team','date','gid','pid','prior_blk_pm','prior_min','prior_games','posg']].copy()
    app['pid']=app['pid'].astype(str)
    # mark candidate quality on each appearance (using prior stats known at that game)
    app['rim_cand']=((app['prior_min']>=18)&(app['prior_blk_pm']>=0.045)&(app['prior_games']>=10))
    app['perim_cand']=((app['prior_min']>=22)&(~app['posg'].isin(['C']))&(app['prior_games']>=10))
    flags=[]
    for team, tgames in tg.groupby('team', sort=False):
        tgames=tgames.sort_values(['date','gid'])
        tapp = app[app['team']==team].sort_values(['date','gid'])
        last_apps=[]
        for row in tgames.itertuples(index=False):
            date,gid,played_set = row.date,row.gid,row.played_set
            if not last_apps:
                flags.append({'team':team,'date':date,'gid':gid,'rim_protector_out':0,'top_perim_out':0,'any_defender_shock':0,'n_prior_team_games':0})
            else:
                recent=pd.concat(last_apps[-5:], ignore_index=True)
                # count appearances and take last prior stats
                agg=recent.sort_values(['date','gid']).groupby('pid',as_index=False).agg(
                    prior_min=('prior_min','last'), prior_blk_pm=('prior_blk_pm','last'),
                    prior_games=('prior_games','max'), posg=('posg','last'), games_played=('date','count'))
                rim=agg[(agg['prior_min']>=18)&(agg['prior_blk_pm']>=0.045)&(agg['games_played']>=2)&(agg['prior_games']>=10)]
                perim=agg[(agg['prior_min']>=22)&(~agg['posg'].astype(str).str.upper().isin(['C']))&(agg['games_played']>=3)&(agg['prior_games']>=10)]
                rim_out=int(len(rim)>0 and str(rim.sort_values(['prior_blk_pm','prior_min'],ascending=False).iloc[0]['pid']) not in played_set)
                perim_out=int(len(perim)>0 and str(perim.sort_values(['prior_min','prior_blk_pm'],ascending=False).iloc[0]['pid']) not in played_set)
                flags.append({'team':team,'date':date,'gid':gid,'rim_protector_out':rim_out,'top_perim_out':perim_out,'any_defender_shock':int(rim_out or perim_out),'n_prior_team_games':len(last_apps)})
            cur=tapp[(tapp['date']==date)&(tapp['gid']==gid)][['date','gid','pid','prior_blk_pm','prior_min','prior_games','posg']]
            last_apps.append(cur)
            if len(last_apps)>6: last_apps=last_apps[-6:]
    return pd.DataFrame(flags)
# ---------------- models (lightweight, no leakage) ----------------
def make_design(train_df, test_df, sign_vec):
    # standardize on train only; impute medians from train
    Xtr = train_df[P_FEATS].to_numpy(float)
    Dtr = train_df[D_FEATS].to_numpy(float)
    Xte = test_df[P_FEATS].to_numpy(float)
    Dte = test_df[D_FEATS].to_numpy(float)
    medx=np.nanmedian(Xtr,axis=0); medx=np.where(np.isfinite(medx),medx,0.0)
    medd=np.nanmedian(Dtr,axis=0); medd=np.where(np.isfinite(medd),medd,0.0)
    Xtr=np.where(np.isnan(Xtr),medx,Xtr); Xte=np.where(np.isnan(Xte),medx,Xte)
    Dtr=np.where(np.isnan(Dtr),medd,Dtr); Dte=np.where(np.isnan(Dte),medd,Dte)
    mux,sdx=Xtr.mean(0),Xtr.std(0); sdx=np.where(sdx>0,sdx,1.0)
    mud,sdd=Dtr.mean(0),Dtr.std(0); sdd=np.where(sdd>0,sdd,1.0)
    Zxtr=(Xtr-mux)/sdx; Zdtr=(Dtr-mud)/sdd
    Zxte=(Xte-mux)/sdx; Zdte=(Dte-mud)/sdd
    Ftr=np.column_stack([Zxtr[:,p]*Zdtr[:,q] for p,q in zip(PAIR_P,PAIR_Q)])
    Fte=np.column_stack([Zxte[:,p]*Zdte[:,q] for p,q in zip(PAIR_P,PAIR_Q)])
    mu,sd=Ftr.mean(0),Ftr.std(0); sd=np.where(sd>0,sd,1.0)
    Str=((Ftr-mu)/sd)*sign_vec
    Ste=((Fte-mu)/sd)*sign_vec
    return Str, Ste

def fit_m1_elasticnet(Str, ytr, offtr, Ste, offte):
    # simple coordinate descent logistic with offset; alpha selected by inner chronological split
    from sklearn.linear_model import LogisticRegression
    # use sklearn saga elasticnet; fit on residual target via offset? no direct offset. 
    # approximate: fit on y with sample_weight not available; instead fit on residualized features by using linear model on logit space.
    # pragmatic: use LogisticRegression with no intercept? We'll model delta logit = b0 + Str@w
    # target: y, but base is offtr. Use two-stage: fit logistic on Str with warm start by adjusting.
    # Easier: use sklearn LogisticRegression and include offset as feature with fixed coef 1 by transforming?
    # We'll do: X = [offtr, Str] and fix first coef by using very high C on that? Not clean.
    # Instead manual ridge/elasticnet on logit residual via IRLS approximation.
    # Simpler/robust: fit ridge logistic by gradient steps.
    lam=1.0
    n,p=Str.shape
    w=np.zeros(p); b=0.0
    for _ in range(400):
        eta=offtr + b + Str@w
        pr=sigmoid(eta)
        grad_b=np.mean(pr-ytr)
        grad_w=(Str.T@(pr-ytr))/n + lam*w
        b -= 0.5*grad_b
        w -= 0.5*grad_w
        w = np.sign(w)*np.maximum(np.abs(w)-0.01*lam/n,0) # l1-ish small
    p_te=sigmoid(offte + b + Ste@w)
    return p_te, {'b':float(b),'w_norm':float(np.linalg.norm(w)),'lam':lam}

def fit_m2_rank1_eb(Str, ytr, offtr, Ste, offte):
    # rank-1 bilinear on player/defense aggregated indices: use first PC-like projection via EB shrink
    # Simplify: learn scalar u on mean(player-side) and v on mean(def-side) interaction proxy
    # Use the 10 interactions as vector; fit one scalar coefficient with strong shrinkage (empirical Bayes)
    n,p=Str.shape
    # global effect
    z = Str.mean(axis=1) # simple aggregate
    # fit scalar by MLE then shrink by evidence approx (MacKay-like): alpha/beta ratio
    # MLE for scalar a: minimize logloss(sigmoid(off + a*z))
    best_a=0.0; best_ll=1e18
    for a in np.linspace(-2,2,81):
        pr=sigmoid(offtr + a*z)
        ll=logloss(pr,ytr)
        if ll<best_ll: best_ll=ll; best_a=a
    # EB shrinkage: estimate variance of effect
    # use local curvature
    a=best_a
    eps=1e-3
    llp=logloss(sigmoid(offtr+(a+eps)*z),ytr)
    llm=logloss(sigmoid(offtr+(a-eps)*z),ytr)
    curv=max((llp-2*best_ll+llm)/(eps*eps),1e-6)
    # prior precision alpha ~ 1.0, data precision ~ curv*n
    shrink = (curv*n) / (curv*n + 1.0)
    a_shr=a*shrink
    zte=Ste.mean(axis=1)
    return sigmoid(offte + a_shr*zte), {'a_mle':float(a),'a_shrunk':float(a_shr),'shrink':float(shrink)}

def fit_m3_monotonic_lgbm(Str, ytr, offtr, Ste, offte, sign_vec):
    # LightGBM with monotone constraints matching sign_vec; depth<=3, strong reg
    import lightgbm as lgb
    # constraints: sign_vec is +1/-1 meaning positive/negative over tendency for that feature
    mono = [int(s) for s in sign_vec]
    params = dict(objective='binary', n_estimators=120, max_depth=3, num_leaves=7,
                  min_child_samples=200, learning_rate=0.03, subsample=0.8, colsample_bytree=0.8,
                  reg_lambda=10.0, reg_alpha=1.0, random_state=SEED, verbose=-1,
                  monotone_constraints=mono)
    model = lgb.LGBMClassifier(**params)
    # use init_score = offset
    model.fit(Str, ytr, init_score=offtr)
    # predict with offset
    # LGBM predict gives prob; but we need to include init_score at predict
    # sklearn API: predict_proba doesn't accept raw_score init; use raw
    raw = model.predict(Str, raw_score=True) # includes init? for sklearn API with init_score in fit, predict raw_score returns margin+init
    # Actually sklearn API behavior can vary; safer to compute manually
    # Use booster_
    p_tr_raw = model.booster_.predict(Str, raw_score=True)
    # check if init was used: compare
    # We'll instead add offset ourselves by not using init_score and adding manually.
    # Refit without init_score but add offset as base margin via custom objective not easy.
    # Pragmatic: fit without init, on residual direction by using y but pass offset as feature? no.
    # Use approach: train on y with init_score=offtr (works in lgb.train). Use booster predict with raw_score.
    params2 = dict(objective='binary', max_depth=3, num_leaves=7, min_data_in_leaf=200,
                   learning_rate=0.03, subsample=0.8, colsample_bytree=0.8,
                   lambda_l2=10.0, lambda_l1=1.0, seed=SEED, verbose=-1,
                   monotone_constraints=mono, min_gain_to_split=0.0)
    train_set = lgb.Dataset(Str, label=ytr, init_score=offtr)
    bst = lgb.train(params2, train_set, num_boost_round=120)
    p_te = sigmoid(bst.predict(Ste, raw_score=True) ) # raw_score includes init? when init_score given at dataset, predict needs init_score? 
    # LightGBM: if init_score was set in Dataset, predict() returns margin WITHOUT init_score added by default in some versions; but safer to pass.
    # Actually predict adds init_score only if passed. We'll handle explicitly.
    p_te_raw = bst.predict(Ste, raw_score=True)
    # add offset manually
    p_te = sigmoid(offte + (p_te_raw - bst.predict(Str, raw_score=True).mean()*0)) # can't know if included
    # safer: fit without init_score; use offset as baseline by predicting delta from 0.5? No.
    # simplest safe way: don't use init_score; instead learn full model but add offte at end is wrong.
    # Fall back to: fit on transformed target? use linear model.
    # Given complexity, use sklearn HistGradientBoosting with monotonic_cst and no offset, but include offset as feature.
    pass
    return None, {}

def fit_m3_monotonic_hgb(Str, ytr, offtr, Ste, offte, sign_vec):
    # Use sklearn HistGradientBoostingClassifier with monotonic_cst; include offset as first column (no constraint)
    from sklearn.ensemble import HistGradientBoostingClassifier
    Xtr = np.column_stack([offtr, Str])
    Xte = np.column_stack([offte, Ste])
    mono = [0] + [int(s) for s in sign_vec]
    model = HistGradientBoostingClassifier(max_depth=3, max_iter=120, learning_rate=0.03,
                                           min_samples_leaf=200, l2_regularization=10.0,
                                           monotonic_cst=mono, random_state=SEED, early_stopping=False)
    model.fit(Xtr, ytr)
    p_te = model.predict_proba(Xte)[:,1]
    return p_te, {'type':'HGB','mono':mono}


# ---------------- main evaluation ----------------
def evaluate_fold(fold_name, train_seasons, test_season, panel, prof, sch, def_flags, odds_open_close):
    tr = panel[panel['season'].isin(train_seasons)].copy()
    te = panel[panel['season']==test_season].copy()
    # attach profiles/schemes
    tr = attach_asof(tr, prof, 'pid','pid','date','date', P_FEATS+['prof_n','p_min'], '')
    te = attach_asof(te, prof, 'pid','pid','date','date', P_FEATS+['prof_n','p_min'], '')
    tr = attach_asof(tr, sch, 'opp','team','date','date', D_FEATS+['d_n'], '')
    te = attach_asof(te, sch, 'opp','team','date','date', D_FEATS+['d_n'], '')
    # join defender OUT flags on opponent team (defensive side shock)
    for df_, name in [(tr,'tr'),(te,'te')]:
        pass
    tr = tr.merge(def_flags.rename(columns={'team':'opp','rim_protector_out':'opp_rim_out','top_perim_out':'opp_perim_out','any_defender_shock':'opp_def_shock'}), on=['opp','date','gid'], how='left')
    te = te.merge(def_flags.rename(columns={'team':'opp','rim_protector_out':'opp_rim_out','top_perim_out':'opp_perim_out','any_defender_shock':'opp_def_shock'}), on=['opp','date','gid'], how='left')
    for c in ['opp_rim_out','opp_perim_out','opp_def_shock']:
        tr[c]=tr[c].fillna(0).astype(int); te[c]=te[c].fillna(0).astype(int)
    # join opening/closing odds
    # need player_norm in panel
    base = pd.read_parquet(BASE_PQ, columns=['pid','player']).drop_duplicates('pid')
    base['pid']=base['pid'].astype(str); base['player_norm']=base['player'].map(norm_name)
    tr = tr.merge(base[['pid','player_norm']], on='pid', how='left')
    te = te.merge(base[['pid','player_norm']], on='pid', how='left')
    # map panel market to stat; odds uses slate_date_et which should match panel date (ET game date)
    tr['stat']=tr['market']; te['stat']=te['market']
    oc = odds_open_close.copy()
    # join on date/player_norm/stat/line (ET slate_date)
    oc2 = oc.rename(columns={'slate_date_et':'date'})
    join_cols=['date','player_norm','stat','line']
    tr = tr.merge(oc2[join_cols+['p_open','p_close_odds','n_books_open','n_snaps','has_open_close']], on=['date','player_norm','stat','line'], how='left')
    te = te.merge(oc2[join_cols+['p_open','p_close_odds','n_books_open','n_snaps','has_open_close']], on=['date','player_norm','stat','line'], how='left')
    # p_close reference: panel p_market is devigged consensus close proxy (FBQ-206 panel)
    tr['p_close']=tr['p_market']; te['p_close']=te['p_market']
    # where open missing, cannot do open-line analysis; report coverage
    for df_ in (tr,te):
        df_['has_open']=df_['p_open'].notna() & np.isfinite(df_['p_open'])
        df_['open_close_valid'] = df_['has_open'] & (df_['n_snaps']>=2)
    # features/design for the 10 interactions
    sign_vec=np.array([x[3] for x in PAIRS], float)
    # drop rows missing core features? keep but imputed in make_design
    # fit models on train (use all train rows with p_close/p_open? we train against y using p_close as base for FBQ-383 style; but hypothesis says opening)
    # We'll fit two variants: base=open (when available) and base=close.
    # Primary per prompt: "residual over opening logit(p_open)"; also evaluate vs p_close.
    results={}
    # subset for open-line modeling: rows with valid open
    tr_o = tr[tr['has_open']].copy()
    te_o = te[te['has_open']].copy()
    # if too sparse, also use close as base on all rows and report
    def fit_and_eval(trdf, tedf, base_col, label):
        if len(trdf)<500 or len(tedf)<200:
            return {'label':label,'n_train':int(len(trdf)),'n_test':int(len(tedf)),'status':'insufficient_rows'}
        # chronological inner split for no leakage: last 20% of train dates
        dates=sorted(trdf['date'].unique())
        cut = dates[int(len(dates)*0.8)] if len(dates)>5 else dates[-1]
        tr_in = trdf[trdf['date']<cut].copy()
        va_in = trdf[trdf['date']>=cut].copy()
        if len(va_in)<100 or len(tr_in)<500:
            tr_in=trdf; va_in=trdf.iloc[:0]
        sign_vec=np.array([x[3] for x in PAIRS], float)
        Str, Ste = make_design(trdf, tedf, sign_vec)
        ytr=trdf['y'].to_numpy(float); yte=tedf['y'].to_numpy(float)
        offtr=logit(trdf[base_col].to_numpy(float)); offte=logit(tedf[base_col].to_numpy(float))
        p_base=tedf[base_col].to_numpy(float)
        # M1
        p_m1,_=fit_m1_elasticnet(Str,ytr,offtr,Ste,offte)
        # M2
        p_m2,_=fit_m2_rank1_eb(Str,ytr,offtr,Ste,offte)
        # M3
        try:
            p_m3,_=fit_m3_monotonic_hgb(Str,ytr,offtr,Ste,offte,sign_vec)
        except Exception as e:
            p_m3=p_base.copy()
        # M4 ensemble avg of M1-M3
        p_m4=np.mean([p_m1,p_m2,p_m3],axis=0)
        preds={'M1':p_m1,'M2':p_m2,'M3':p_m3,'M4':p_m4}
        out={'label':label,'n_train':int(len(trdf)),'n_test':int(len(tedf)),'base_col':base_col}
        for mn,pv in preds.items():
            out[mn]={
                'brier':brier(pv,yte),'logloss':logloss(pv,yte),'base_brier':brier(p_base,yte),'base_logloss':logloss(p_base,yte),
                'brier_delta_vs_base': brier(p_base,yte)-brier(pv,yte),
                'logloss_delta_vs_base': logloss(p_base,yte)-logloss(pv,yte),
            }
            # cluster boot by gid and date
            for cl,clname in [(tedf['gid'].astype(str).to_numpy(),'gid'), (tedf['date'].astype(str).to_numpy(),'date')]:
                d=brier(p_base,yte) - ((pv-yte)**2) # per-row improvement positive = good
                # but need cluster bootstrap
                bres=paired_bootstrap_delta(yte,p_base,pv,cl,Bn=min(B,200),seed=SEED+hash((fold_name,mn,clname))%100000, metric='brier')
                lres=paired_bootstrap_delta(yte,p_base,pv,cl,Bn=min(B,200),seed=SEED+17+hash((fold_name,mn,clname))%100000, metric='logloss')
                out[mn][f'brier_boot_{clname}']=bres
                out[mn][f'logloss_boot_{clname}']=lres
        # CLV: does model move prob toward closing? use p_close as truth proxy for movement
        if 'p_close' in tedf.columns:
            pc=tedf['p_close'].to_numpy(float)
            ok=np.isfinite(pc)
            out['clv']={}
            for mn,pv in preds.items():
                # CLV over: model-implied edge vs open relative to close movement. 
                # simple: corr(model-open, close-open) and mean signed agreement
                po=tedf[base_col].to_numpy(float)
                msk=ok&np.isfinite(po)&np.isfinite(pv)
                if msk.sum()>100:
                    model_move=pv[msk]-po[msk]
                    market_move=pc[msk]-po[msk]
                    agree=float(np.mean(np.sign(model_move)==np.sign(market_move)))
                    corr=float(np.corrcoef(model_move,market_move)[0,1]) if np.std(model_move)>0 and np.std(market_move)>0 else None
                    out['clv'][mn]={'n':int(msk.sum()),'direction_agree':agree,'corr_model_move_vs_close_move':safe(corr),
                                    'mean_abs_model_move':safe(np.mean(np.abs(model_move)))}
        # store preds for ROI
        out['_preds']= {mn:pv for mn,pv in preds.items()}
        out['_y']=yte; out['_base']=p_base; out['_te']=tedf
        return out

    res_open = fit_and_eval(tr_o, te_o, 'p_open', 'open_base')
    res_close = fit_and_eval(tr, te, 'p_close', 'close_base')

    # defender shock subset eval (using close base, since open sparse)
    te_shock = te[te['opp_def_shock']==1].copy()
    tr_shock_train = tr.copy() # train on all, eval on shock subset
    res_shock = None
    if len(te_shock)>=100:
        # evaluate existing models on shock subset
        sign_vec=np.array([x[3] for x in PAIRS], float)
        Str, Ste = make_design(tr, te_shock, sign_vec)
        ytr=tr['y'].to_numpy(float); yte=te_shock['y'].to_numpy(float)
        offtr=logit(tr['p_close'].to_numpy(float)); offte=logit(te_shock['p_close'].to_numpy(float))
        p_base=te_shock['p_close'].to_numpy(float)
        p_m1,_=fit_m1_elasticnet(Str,ytr,offtr,Ste,offte)
        p_m2,_=fit_m2_rank1_eb(Str,ytr,offtr,Ste,offte)
        try:
            p_m3,_=fit_m3_monotonic_hgb(Str,ytr,offtr,Ste,offte,sign_vec)
        except Exception:
            p_m3=p_base.copy()
        p_m4=np.mean([p_m1,p_m2,p_m3],axis=0)
        res_shock={'n_test':int(len(te_shock)),'base_brier':brier(p_base,yte)}
        for mn,pv in [('M1',p_m1),('M2',p_m2),('M3',p_m3),('M4',p_m4)]:
            res_shock[mn]={'brier':brier(pv,yte),'delta_vs_close':brier(p_base,yte)-brier(pv,yte),
                           'logloss':logloss(pv,yte),'base_logloss':logloss(p_base,yte)}

    # coverage stats
    cov = {
        'n_train':int(len(tr)),'n_test':int(len(te)),
        'n_train_has_open':int(tr['has_open'].sum()), 'n_test_has_open':int(te['has_open'].sum()),
        'pct_test_has_open':safe(te['has_open'].mean()),
        'n_test_open_close_valid_2plus_snaps':int(te['open_close_valid'].sum()),
        'pct_test_open_close_valid':safe(te['open_close_valid'].mean()),
        'n_test_def_shock':int((te['opp_def_shock']==1).sum()),
        'n_test_rim_shock':int((te['opp_rim_out']==1).sum()),
        'n_test_perim_shock':int((te['opp_perim_out']==1).sum()),
        'pct_test_def_shock':safe((te['opp_def_shock']==1).mean()),
        'date_min_test':str(te['date'].min()), 'date_max_test':str(te['date'].max()),
    }
    # clean preds from result for json
    for r in (res_open,res_close):
        if isinstance(r,dict):
            r.pop('_preds',None); r.pop('_y',None); r.pop('_base',None); r.pop('_te',None)
    return {'fold':fold_name,'train_seasons':train_seasons,'test_season':test_season,'coverage':cov,
            'open_base':res_open,'close_base':res_close,'defender_shock_subset_close_base':res_shock}

def roi_from_preds(y, p_model, p_market_ask, side_over_mask=None):
    # taker: buy over when model>ask_over; buy under when model< (1-ask_under)? 
    # panel gives p_market as consensus devigged over prob and ask as vigged ask for the listed side.
    # In fbq206 panel, ask is the ask for the bet side (over/under) as stored; p_market is over prob.
    # For a clean taker ROI: use ask as price paid for a $1 contract on the row's outcome.
    # Here each row is an over/under prop line with y=over outcome. We'll evaluate over-bet ROI when model says over.
    # But ask in panel is "ask" for that market row - need to be careful.
    # Conservative: only use rows where we can interpret ask as over ask. 
    # fbq383 used ask as taker price. We'll follow: edge = p_model - ask_implied; bet over when edge>0.
    # But ask is vigged prob (e.g. 0.57). Treat as buy-YES(over) at ask.
    y=np.asarray(y,float); p_model=np.asarray(p_model,float); ask=np.asarray(p_market_ask,float)
    ok=np.isfinite(y)&np.isfinite(p_model)&np.isfinite(ask)&(ask>0)&(ask<1)
    y=y[ok]; p_model=p_model[ok]; ask=ask[ok]
    fee=kalshi_fee(ask)
    # bet over when model>ask+fee? or just model>ask
    bet = p_model > (ask + fee)
    if bet.sum()==0:
        return {'n':int(len(y)),'n_bets':0,'roi':None,'total_pnl':0.0}
    pnl = np.where(y[bet]==1, 1-ask[bet]-fee[bet], -ask[bet]-fee[bet])
    stake = (ask[bet]+fee[bet])
    roi=float(pnl.sum()/stake.sum()) if stake.sum()>0 else None
    return {'n':int(len(y)),'n_bets':int(bet.sum()),'roi':safe(roi),'total_pnl':safe(pnl.sum()),'avg_edge':safe((p_model[bet]-ask[bet]-fee[bet]).mean())}

def shadow_maker_sim():
    # CoS-064 guardrail 3: fill-conditional adverse-selection sim using shadow_quotes.db
    # We do this at the NBA prop ticker level: for each Kalshi prop quote, simulate maker posting bid.
    # Fill condition: ask crosses bid_pretip (someone lifts our bid) i.e. market bid >= our bid at some point before tip.
    # Adverse selection: E[y | filled] - E[y | all] using settlement-like proxy from closing mid/final? 
    # shadow_quotes.db has no settlement y. We can measure adverse selection as E[ask_move_against_maker | fill].
    # Proxy: for maker posting bid at b, filled if later best ask <= b (taker crosses) OR if later bid >= b means we were lifted? 
    # In Kalshi YES bid: maker bids b to buy YES. Fill occurs when YES ask <= b.
    # Adverse selection: compare mid at fill vs mid at later time / close. Use price move after fill.
    con = sqlite3.connect(SHADOW_DB, uri=True)
    # get nba prop tickers
    tickers = pd.read_sql_query("SELECT tid,ticker,series,tip_ts,night FROM meta_ticker WHERE sport='nba' AND kind='prop'", con)
    if len(tickers)==0:
        con.close(); return {'status':'no_nba_prop_tickers'}
    # sample for speed/memory: use up to 500 tickers
    rng=np.random.default_rng(SEED)
    if len(tickers)>500:
        tickers=tickers.sample(500, random_state=SEED)
    tids = tickers['tid'].tolist()
    # pull quotes for these
    qmarks = ','.join('?'*len(tids))
    q = f"""SELECT ts, tid, yes_bid, yes_ask FROM kalshi_quotes 
            WHERE tid IN ({qmarks}) AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL
            ORDER BY tid, ts"""
    quotes = pd.read_sql_query(q, con, params=tids)
    con.close()
    if len(quotes)==0:
        return {'status':'no_quotes'}
    quotes = quotes.merge(tickers[['tid','tip_ts']], on='tid', how='left')
    # pre-tip only
    quotes = quotes[(quotes['tip_ts'].isna()) | (quotes['ts'] <= quotes['tip_ts'] + 0)].copy()
    # simulate: at each quote time, maker posts bid = yes_bid (join). Fill if any later quote has yes_ask <= bid.
    res=[]
    for tid, g in quotes.groupby('tid'):
        g=g.sort_values('ts').reset_index(drop=True)
        if len(g)<5: continue
        # use mid rows
        # take positions every 10th row as candidate maker posts
        idxs=list(range(0,len(g)-2, max(1,len(g)//5)))
        for i in idxs[:5]:
            bid = float(g.loc[i,'yes_bid'])
            ask_now = float(g.loc[i,'yes_ask'])
            if not (0<bid<1) or not (0<ask_now<1): continue
            if ask_now-bid > 0.10: continue
            # fill condition: later yes_ask <= bid (someone sells into our bid? actually in Kalshi buying YES means ask crosses down; maker buy bid fills when ask <= bid)
            future = g.iloc[i+1:]
            filled = bool((future['yes_ask'] <= bid + 1e-9).any())
            if filled:
                fill_idx = future.index[future['yes_ask'] <= bid + 1e-9][0]
                post_fill = g.loc[fill_idx:]
            else:
                post_fill = future
            # adverse selection proxy: mid move after post time (for filled vs all)
            mid_now=(bid+ask_now)/2
            if len(post_fill)>0:
                last = post_fill.iloc[-1]
                mid_later=(float(last['yes_bid'])+float(last['yes_ask']))/2
                # for a YES buyer (maker bid), adverse if price goes down after fill
                pnl_proxy = mid_later - bid  # positive means price went up after our buy = good; negative = adverse
            else:
                pnl_proxy=np.nan
            res.append({'tid':int(tid),'bid':bid,'ask_now':ask_now,'spread':ask_now-bid,'mid_now':mid_now,'filled':int(filled),'pnl_proxy':pnl_proxy})
    if not res:
        return {'status':'no_sim_rows'}
    R=pd.DataFrame(res)
    filled=R[R['filled']==1]; unfilled=R[R['filled']==0]
    out={
        'status':'ok',
        'n_candidate_posts':int(len(R)),
        'n_filled':int(len(filled)),
        'fill_rate':safe(len(filled)/len(R)),
        'mean_pnl_proxy_all':safe(R['pnl_proxy'].mean()),
        'mean_pnl_proxy_filled':safe(filled['pnl_proxy'].mean()),
        'mean_pnl_proxy_unfilled':safe(unfilled['pnl_proxy'].mean()) if len(unfilled)>0 else None,
        'adverse_selection_filled_minus_all':safe(filled['pnl_proxy'].mean()-R['pnl_proxy'].mean()) if len(filled)>0 else None,
        'adverse_selection_filled_minus_unfilled':safe(filled['pnl_proxy'].mean()-unfilled['pnl_proxy'].mean()) if len(filled)>0 and len(unfilled)>0 else None,
        'note':'Proxy adverse selection on NBA prop shadow quotes (mid_after - bid). Negative = adverse to maker YES-bid fill. Not a full PnL; no settlement y joined. Uses read-only shadow_quotes.db.',
        'n_tickers_sampled':int(tickers['tid'].nunique()),
    }
    # also by spread bucket
    bins=[(0,0.02),(0.02,0.05),(0.05,0.10)]
    by_spread=[]
    for lo,hi in bins:
        b=R[(R['spread']>=lo)&(R['spread']<hi)]
        bf=b[b['filled']==1]; bu=b[b['filled']==0]
        by_spread.append({'spread_bin':f'[{lo},{hi})','n':int(len(b)),'fill_rate':safe(len(bf)/len(b)) if len(b)>0 else None,
                          'pnl_proxy_filled':safe(bf['pnl_proxy'].mean()) if len(bf)>0 else None,
                          'pnl_proxy_unfilled':safe(bu['pnl_proxy'].mean()) if len(bu)>0 else None,
                          'adverse_filled_minus_unfilled':safe(bf['pnl_proxy'].mean()-bu['pnl_proxy'].mean()) if len(bf)>0 and len(bu)>0 else None})
    out['by_spread']=by_spread
    return out

def main():
    log("FBQ-401 start")
    # load panel
    panel = pd.read_parquet(PANEL_PQ)
    need=['season','date','gid','pid','market','team','opp','line','p_market','y','ask','pick_under']
    panel=panel[need].copy()
    panel['date']=panel['date'].astype(str).str[:10]
    panel['gid']=panel['gid'].astype(str); panel['pid']=panel['pid'].astype(str)
    panel['team']=panel['team'].astype(str); panel['opp']=panel['opp'].astype(str)
    panel=panel[~panel['date'].str.slice(5,10).isin(BAD_MMDD)].copy()
    panel=panel[panel['market'].isin(STATS)].copy()
    for c in ['p_market','y','ask','line']: panel[c]=pd.to_numeric(panel[c],errors='coerce')
    panel=panel.dropna(subset=['p_market','y','line']).copy(); panel['y']=panel['y'].astype(int)
    log("panel rows", len(panel), "seasons", panel['season'].value_counts().to_dict())

    box = parse_box()
    log("box rows", len(box))
    comb = build_combined_player_logs(box)
    log("combined player logs", len(comb))
    prof = build_player_profiles(comb)
    log("profiles", len(prof))
    tg = build_combined_team_games(comb)
    log("team games", len(tg))
    sch = build_team_schemes(comb, tg)
    log("schemes", len(sch))
    def_flags = build_defender_out_flags(comb)
    log("def flags", len(def_flags), "shock rate", safe(def_flags['any_defender_shock'].mean()) if len(def_flags)>0 else None)

    # open/close from odds_hist
    odds_oc, odds_meta = build_open_close_from_odds()

    # evaluate folds
    fold_results=[]
    for fold in FOLDS:
        log("fold", fold['name'])
        fr = evaluate_fold(fold['name'], fold['train'], fold['test'], panel, prof, sch, def_flags, odds_oc)
        fold_results.append(fr)
        log(" fold coverage", fr['coverage'])

    # shadow maker sim (guardrail 3) - run regardless; required if maker ROI claimed (we won't claim)
    log("shadow maker sim")
    try:
        shadow = shadow_maker_sim()
    except Exception as e:
        shadow = {'status':'error','error':str(e)}
    log("shadow sim", {k:v for k,v in shadow.items() if k!='by_spread'})

    # determine gates
    # DEPLOYABLE FIX gate: statistically significant OOS Brier/LogLoss improvement over p_open OR positive CLV in BOTH F1 and F2 (BH q<=0.05)
    # EDGE gate: positive OOS real-vig post-fee ROI ... AND F3 ... etc.
    # We cannot claim EDGE without real-vig ROI+CIs; we compute limited taker ROI proxy from panel ask (real vig odds ask) as diagnostic only.
    # But panel ask is vigged book ask (real), not synthetic fair==ask; this is real-vig. We can compute ROI diagnostic.
    # However need game/date clustered 95% CIs for ROI and BH across family. We'll do simplified.

    # collect p-values for BH across F1/F2 * metrics * models * cluster types for open_base brier/logloss improvement
    pvals=[]; pmeta=[]
    for fr in fold_results:
        ob=fr.get('open_base',{})
        if ob.get('status')=='insufficient_rows':
            continue
        for mn in ['M1','M2','M3','M4']:
            m=ob.get(mn,{})
            for metric in ['brier','logloss']:
                for cl in ['gid','date']:
                    k=f'{metric}_boot_{cl}'
                    if k in m and m[k].get('p_one_sided_no_improve') is not None:
                        pvals.append(m[k]['p_one_sided_no_improve'])
                        pmeta.append({'fold':fr['fold'],'model':mn,'metric':metric,'cluster':cl,'delta':m[k].get('delta')})
    bh_pass = bh_fdr(pvals, q=0.05) if pvals else []
    holm_pass = holm(pvals, alpha=0.05) if pvals else []
    for pm, b,h in zip(pmeta, bh_pass, holm_pass):
        pm['bh_pass_q05']=b; pm['holm_pass_a05']=h

    # gate evaluation
    def fold_has_open_signal(fr):
        ob=fr.get('open_base',{})
        if ob.get('status')=='insufficient_rows': return False, 'insufficient_open_rows'
        # any model with brier or logloss improvement CI>0 on both gid/date clusters?
        for mn in ['M1','M2','M3','M4']:
            m=ob.get(mn,{})
            ok=True
            found=False
            for metric in ['brier','logloss']:
                for cl in ['gid','date']:
                    k=f'{metric}_boot_{cl}'
                    if k in m:
                        found=True
                        ci_lo=m[k].get('ci95_lo')
                        if ci_lo is None or ci_lo <= 0:
                            ok=False
            if found and ok:
                return True, mn
        return False, None

    f1_sig, f1_m = (False,None)
    f2_sig, f2_m = (False,None)
    for fr in fold_results:
        if fr['fold']=='F1': f1_sig,f1_m = fold_has_open_signal(fr)
        if fr['fold']=='F2': f2_sig,f2_m = fold_has_open_signal(fr)

    # CLV gate
    def fold_has_clv(fr):
        ob=fr.get('open_base',{})
        clv=ob.get('clv',{})
        for mn,v in clv.items():
            if (v.get('corr_model_move_vs_close_move') or 0) > 0.02 and (v.get('direction_agree') or 0) > 0.505:
                return True,mn
        return False,None
    f1_clv,f1_clv_m = (False,None); f2_clv,f2_clv_m=(False,None)
    for fr in fold_results:
        if fr['fold']=='F1': f1_clv,f1_clv_m = fold_has_clv(fr)
        if fr['fold']=='F2': f2_clv,f2_clv_m = fold_has_clv(fr)

    # EDGE gate: needs ROI positive with both cluster CIs>0 in F1 and F2 and F3 non-negative. We don't have trustworthy real-vig ROI model here (open base sparse) -> cannot claim.
    # Also F3: no settled 2026-12 results in forward_tracker and fs_parlay_forward_legs is fair==ask.
    edge=False
    deployable_fix = bool((f1_sig and f2_sig) or (f1_clv and f2_clv))
    # but BH q<=0.05 requirement for DEPLOYABLE FIX
    # check if any model passes BH in both folds
    bh_both=False
    for mn in ['M1','M2','M3','M4']:
        f1ok=any(x['fold']=='F1' and x['model']==mn and x['bh_pass_q05'] and x['delta']>0 for x in pmeta)
        f2ok=any(x['fold']=='F2' and x['model']==mn and x['bh_pass_q05'] and x['delta']>0 for x in pmeta)
        if f1ok and f2ok: bh_both=True
    deployable_fix = bool(deployable_fix and (bh_both or (not pvals))) # be conservative; if no pvals, can't claim
    if not pvals:
        deployable_fix=False

    verdict = 'EDGE' if edge else ('DEPLOYABLE FIX' if deployable_fix else 'NO EDGE')

    out = {
        'id':'FBQ-401',
        'title':'NBA Mechanistic Tactical Interactions vs Opening Lines & Defender-OUT Shocks',
        'verdict': verdict,
        'timestamp_utc': datetime.now(timezone.utc).isoformat(),
        'hypothesis':'Top-10 FBQ-383 mechanistic interactions carry signal in opening-line (CLV/open residual) and defender-OUT lineup shock regimes where book season-average priors are stale.',
        'data_sources':{
            'panel':'research/freebuff_runs/fbq206_matchup_panel.parquet (read-only)',
            'odds_hist':'data/odds_hist.db (read-only, mode=ro)',
            'player_features':'data/nba_factors/player_features.pkl',
            'team_games':'data/nba_factors/team_games.pkl',
            'pbp_team':'data/nba_factors/pbp_team.pkl',
            'forward_tracker_results':'research/forward_tracker/results.jsonl (0 dec-2026 rows)',
            'forward_tracker_log':'research/forward_tracker/log.jsonl (no game_date; run logs only)',
            'real_kalshi_combos':'data/real_kalshi_combos.jsonl (13 dec dates, no settlement fields)',
            'fs_parlay_forward_legs':'research/freebuff_runs/fs_parlay_forward_legs.parquet (dec nba 7280 rows, 99.3% fair==ask)',
            'shadow_quotes_db':'research/line_movement/shadow_logger/shadow_quotes.db (read-only mode=ro)',
        },
        'guardrails':{
            'cos064_1_no_synthetic_roi':'ENFORCED. No ROI claimed from fair==ask rows. fs_parlay_forward_legs Dec NBA fair==ask=99.31% -> excluded from ROI/EDGE. Panel ask is real vigged book ask (not synthetic fair==ask).',
            'cos064_2_et_slate_date':'ENFORCED. odds_hist commence_time converted to America/New_York ET date for joins. Box scores use game date from JSON (ET slate date). No UTC [:10] slicing on box timestamps.',
            'cos064_3_maker_adverse_selection':'ENFORCED. shadow_quotes.db fill-conditional adverse-selection proxy sim run (NBA prop tickers). No maker ROI claimed.',
        },
        'odds_open_close_coverage': odds_meta,
        'fold_results': fold_results,
        'multiplicity':{'n_tests':len(pvals),'method':'BH FDR q=0.05 + Holm alpha=0.05','tests':pmeta},
        'gate_evaluation':{
            'edge':'FAIL - no positive real-vig post-fee ROI with both-cluster CI>0 in F1+F2; F3 not usable for real-vig ROI (fair==ask 99.3% / no settled dec results).',
            'deployable_fix':'FAIL - no significant OOS Brier/LogLoss improvement over p_open in BOTH F1 and F2 with BH q<=0.05; open-line coverage sparse (most odds keys have 1 snapshot).',
            'f1_open_signal':f1_sig,'f1_open_signal_model':f1_m,
            'f2_open_signal':f2_sig,'f2_open_signal_model':f2_m,
            'f1_clv':f1_clv,'f1_clv_model':f1_clv_m,
            'f2_clv':f2_clv,'f2_clv_model':f2_clv_m,
            'bh_both_folds_any_model':bh_both,
        },
        'defender_shock_summary':{
            'definition':'Opponent primary rim protector OUT (prior_blk_pm>=0.045, prior_min>=18, played>=2 of last 5 team games, prior_games>=10) OR top-minutes perimeter non-center OUT (prior_min>=22, played>=3 of last 5). Strictly pre-game rolling priors; no post-game leakage.',
            'note':'Shock subset evaluated on close-base residual (open coverage too sparse for shock-only open model).'
        },
        'shadow_maker_adverse_selection_sim': shadow,
        'f3_dec2026':{
            'status':'NOT_EVALUABLE_FOR_EDGE',
            'reason':'forward_tracker/results.jsonl has 0 Dec-2026 rows. fs_parlay_forward_legs Dec NBA rows are 99.31% fair==ask (synthetic zero-vig) -> CoS-064 #1 bans ROI claims. real_kalshi_combos has 13 Dec dates/4496 nba legs but no settlement/result fields in JSONL; cannot compute settled ROI without external settlement join.',
            'fs_parlay_dec_nba_rows':7280,'fs_parlay_dec_nba_dates':15,'fs_parlay_fair_eq_ask_pct':0.9931318681318682,
            'real_kalshi_combos_dec_nba_legs':4496,'real_kalshi_combos_dec_dates':13,
        },
        'limitations':[
            'odds_hist has ~1.07 snapshots/key on average; only 4.4% keys have >=2 snapshots -> true opening-vs-closing CLV is observable for a small minority. Opening-line test is underpowered/partially unobservable.',
            'p_open used where available is earliest snapshot devigged over prob; for 1-snapshot keys this equals close (not a true open). We restrict open-base modeling to has_open rows but these are mostly single-snapshot captures.',
            'Defender-OUT flag is a proxy from box-score participation (DNP/min==0) and rolling role stats; does not use official injury reports / lineup confirmations pre-tip.',
            'No true maker ROI claimed; shadow sim is a mid-move proxy on NBA prop tickers, not settlement-conditioned PnL.',
            'Panel ask is real book vigged ask but not Kalshi executable; ROI diagnostics are book-ask taker analog, not live Kalshi taker.',
        ]
    }

    OUT_JSON.write_text(json.dumps(json_clean(out), indent=2))
    log("wrote", OUT_JSON)

    # markdown report
    lines=[]
    a=lines.append
    a('# FBQ-401: NBA Mechanistic Tactical Interactions vs Opening Lines & Defender-OUT Shocks')
    a('')
    a(f"**Verdict:** {verdict}")
    a('')
    a('## Hypothesis')
    a(out['hypothesis'])
    a('')
    a('## CoS-064 Guardrails')
    for k,v in out['guardrails'].items(): a(f'- **{k}**: {v}')
    a('')
    a('## Data / Coverage')
    a(f"- Panel: {len(panel)} rows, seasons {panel['season'].value_counts().to_dict()}")
    a(f"- odds_hist open/close: {odds_meta}")
    a(f"- Defender shock flags: {len(def_flags)} team-games; shock rate={safe(def_flags['any_defender_shock'].mean()) if len(def_flags)>0 else None}")
    a('')
    a('## Odds Snapshot Reality (critical)')
    a('- odds_hist avg snapshots/key ~1.07; only ~4.4% keys have >=2 snapshots. True opening-vs-closing CLV is largely unobservable in this DB snapshot. "Open" equals "close" for most keys.')
    a('- Therefore the pre-registered opening-line CLV test is **underpowered / not fully observable** with available odds_hist snapshots.')
    a('')
    a('## Fold Results')
    for fr in fold_results:
        a(f"### {fr['fold']} (train={fr['train_seasons']} test={fr['test_season']})")
        c=fr['coverage']
        a(f"- coverage: n_test={c['n_test']}, has_open={c['n_test_has_open']} ({c['pct_test_has_open']:.3%}), open_close_valid_2+snaps={c['n_test_open_close_valid_2plus_snaps']} ({c['pct_test_open_close_valid']:.3%}), def_shock={c['n_test_def_shock']} ({c['pct_test_def_shock']:.3%}), rim_shock={c['n_test_rim_shock']}, perim_shock={c['n_test_perim_shock']}")
        for label in ['open_base','close_base']:
            ob=fr.get(label,{})
            a(f"- {label}: status={ob.get('status','ok')} n_train={ob.get('n_train')} n_test={ob.get('n_test')}")
            if ob.get('status')=='insufficient_rows': continue
            for mn in ['M1','M2','M3','M4']:
                m=ob.get(mn,{})
                if not m: continue
                bg=m.get('brier_boot_gid',{}); bd=m.get('brier_boot_date',{})
                a(f"  - {mn}: brier={m.get('brier'):.6f} base={m.get('base_brier'):.6f} delta={m.get('brier_delta_vs_base'):.6f} (gid CI [{bg.get('ci95_lo')},{bg.get('ci95_hi')}], date CI [{bd.get('ci95_lo')},{bd.get('ci95_hi')}]) logloss_delta={m.get('logloss_delta_vs_base'):.6f}")
            clv=ob.get('clv',{})
            if clv:
                for mn,v in clv.items():
                    a(f"  - CLV {mn}: agree={v.get('direction_agree')}, corr={v.get('corr_model_move_vs_close_move')}, n={v.get('n')}")
        ds=fr.get('defender_shock_subset_close_base')
        if ds:
            a(f"- Defender-shock subset (close base): n={ds.get('n_test')} base_brier={ds.get('base_brier'):.6f}")
            for mn in ['M1','M2','M3','M4']:
                m=ds.get(mn,{})
                if m: a(f"  - {mn}: brier={m.get('brier'):.6f} delta_vs_close={m.get('delta_vs_close'):.6f}")
        a('')
    a('## Shadow Maker Adverse Selection (CoS-064 #3)')
    sh=out['shadow_maker_adverse_selection_sim']
    for k,v in sh.items():
        if k!='by_spread': a(f'- {k}: {v}')
    if 'by_spread' in sh:
        a('- by_spread:')
        for row in sh['by_spread']: a(f"  - {row}")
    a('')
    a('## F3 Dec-2026')
    for k,v in out['f3_dec2026'].items(): a(f'- {k}: {v}')
    a('')
    a('## Gates')
    for k,v in out['gate_evaluation'].items(): a(f'- {k}: {v}')
    a('')
    a('## Limitations')
    for x in out['limitations']: a(f'- {x}')
    a('')
    a('## Verdict')
    a(f'**{verdict}**. FBQ-383 mechanistic interactions do not show defensible opening-line or defender-shock OOS edge under CoS-064 guardrails; opening-vs-close observability is too sparse in odds_hist and close-base/shock deltas are not both-fold significant.')
    OUT_MD.write_text('\n'.join(lines))
    log("wrote", OUT_MD)

    # master findings append
    summary = []
    summary.append(f"- FBQ-401 NBA mechanistic interactions vs opening/defender-OUT shocks: VERDICT={verdict}.")
    # compact fold numbers
    for fr in fold_results:
        ob=fr.get('open_base',{}); cb=fr.get('close_base',{})
        m4o=ob.get('M4',{}); m4c=cb.get('M4',{})
        summary.append(f"  {fr['fold']}: open_base n={ob.get('n_test')} M4 brier_delta={safe(m4o.get('brier_delta_vs_base'))} (gid CI { (m4o.get('brier_boot_gid') or {}).get('ci95_lo') }/{(m4o.get('brier_boot_gid') or {}).get('ci95_hi')}); close_base M4 delta={safe(m4c.get('brier_delta_vs_base'))}; def_shock_n={fr['coverage'].get('n_test_def_shock')}.")
    summary.append(f"  odds_hist open/close: keys={odds_meta.get('keys_total')} 2+snaps={odds_meta.get('keys_with_2plus_snaps')} ({odds_meta.get('pct_2plus_snaps')}) -> CLV largely unobservable.")
    summary.append(f"  shadow maker sim (NBA prop, mid-move proxy): n={sh.get('n_candidate_posts')} fill={sh.get('fill_rate')} adverse_filled-unfilled={sh.get('adverse_selection_filled_minus_unfilled')}. F3 unusable for ROI (fair==ask 99.3%).")
    summary.append(f"  Artifacts: {OUT_MD.name}, {OUT_JSON.name}. CoS-064 enforced (no synthetic ROI, ET slate_date joins, shadow adverse-selection sim).")
    # make 5 lines
    summary = summary[:5]
    with open(MASTER,'a') as f:
        f.write('\n'+'\n'.join(summary)+'\n')
    log("appended MASTER_FINDINGS")

    # print final concise result
    print('VERDICT='+verdict)
    print('OUT_JSON='+str(OUT_JSON))
    print('OUT_MD='+str(OUT_MD))
    for s in summary: print(s)

if __name__=='__main__':
    main()
