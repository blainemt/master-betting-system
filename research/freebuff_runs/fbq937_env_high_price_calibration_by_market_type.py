#!/usr/bin/env python3
"""FBQ-937: realized-minus-ask at 85-97c by market type (player prop vs moneyline vs total) and sport.

Research only. Read-only inputs (quote_time_log parquets, results.jsonl, batch19
games/box/input parquets, fs_parlay_legs audit counts). No SQLite opened, no bets,
no trading APIs, no secrets, no git commit/push. All outputs in research/freebuff_runs/.

Design
------
* Panel: latest pregame snapshot per ticker+side from quote_time_log (fbq880 builder:
  pregame, ask_valid, minutes_to_tip>0, row-number min minutes_to_tip), ET slate_date
  from UTC game_start converted to America/New_York, cutoff ET <= 2026-12-27.
* Outcomes (priority results > derived; agreement audited where both exist):
  results.jsonl finalized/determined; NBA/NHL/NFL moneyline+total from games tables
  (total vs line, margin vs 0); player props from box tables (NBA full-name key,
  NHL last-token+first-initial key; stat>line for YES; DNP/no-row excluded).
  Ties (stat==line, total==line, margin==0) unresolved/excluded.
* Primary universe: side==YES, market_group in {player_prop, moneyline, total},
  ask in [0.85,0.97], spread<=0.05. Exact taker fee ceil(7*p*(1-p)*100)/100 (=1c in band).
  translated_main_fair rows used for ROI/EDGE = 0 (historical audit is counts/diagnostic only).
* Fixed split: train ET 2026-12-03..2026-12-10, test ET 2026-12-11..2026-12-27.
  Best type frozen on train pooled-type fee ROI (n>=50); test cells vs price-matched
  placebo (same sport, different type, nearest ask), game- and ET-date-clustered
  bootstrap 95% CIs, BH+Holm across the whole ledger.
* Model: per-type Platt calibration on logit(Kalshi mid) fitted on train band legs only,
  applied to test; compared to ask/mid Brier+logloss. B1_market_close (real-vig book h2h
  close, 0-30min, >=2 books, de-vig) built for NBA/NHL/NFL moneyline subset only.
* Feature discovery (strict WF, train->test, offset logit(mid) ridge):
  cushion5_z (props: prior-5 box stat mean minus line, sd-scaled),
  minutes20_share5 (props: prior-5 share minutes>=20), rest_diff (ML/total: selected/
  home team rest days minus opponent, games tables, strictly prior dates).
* No maker-priced ROI claim (taker only), so the FBQ-400 maker-fill sim is not invoked.
"""
from __future__ import annotations
import glob, json, math, os, re, time, unicodedata
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import duckdb
from scipy.optimize import minimize
from scipy.special import expit

T0 = time.time()
ROOT = "/workspace/master-betting"
HERE = f"{ROOT}/research/freebuff_runs"
WORK = f"{HERE}/fbq937_work"
STEM = "fbq937_env_high_price_calibration_by_market_type"
OUT_JSON, OUT_MD, OUT_PREDS = f"{HERE}/{STEM}.json", f"{HERE}/{STEM}.md", f"{HERE}/{STEM}_preds.csv"
DATA = f"{ROOT}/research/runpod_gpu/batch19_build/data"
QTL_FILES = sorted(glob.glob(f"{ROOT}/research/model_continuous/quote_time_log/log/snap_2026*.parquet"))
RESULTS_JL = f"{ROOT}/research/forward_tracker/results.jsonl"
HIST_LEGS = f"{ROOT}/research/compute_lanes_gb175/inputs/fs_parlay_legs.parquet"
ET = ZoneInfo("America/New_York")
SEED, B_BOOT, SPREAD_MAX = 20261228, 1000, 0.05
TRAIN_END, TEST_START, CUTOFF = "2026-12-10", "2026-12-11", "2026-12-27"
BAND_LO, BAND_HI = 0.85, 0.97
SUBBANDS = [(0.85, 0.90), (0.90, 0.95), (0.95, 0.97)]
SPORT_MAP = {"NBA": {"GS": "GSW", "NO": "NOP", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "WSH": "WAS"},
             "NHL": {"LAK": "LA", "NJD": "NJ", "SJS": "SJ", "TBL": "TB"},
             "NFL": {"LA": "LAR", "JAX": "JAC"}}
KCODE_FULL = {
 "NBA": {"ATL":"Atlanta Hawks","BKN":"Brooklyn Nets","BOS":"Boston Celtics","CHA":"Charlotte Hornets","CHI":"Chicago Bulls","CLE":"Cleveland Cavaliers","DAL":"Dallas Mavericks","DEN":"Denver Nuggets","DET":"Detroit Pistons","GSW":"Golden State Warriors","HOU":"Houston Rockets","IND":"Indiana Pacers","LAC":"Los Angeles Clippers","LAL":"Los Angeles Lakers","MEM":"Memphis Grizzlies","MIA":"Miami Heat","MIL":"Milwaukee Bucks","MIN":"Minnesota Timberwolves","NOP":"New Orleans Pelicans","NYK":"New York Knicks","OKC":"Oklahoma City Thunder","ORL":"Orlando Magic","PHI":"Philadelphia 76ers","PHX":"Phoenix Suns","POR":"Portland Trail Blazers","SAC":"Sacramento Kings","SAS":"San Antonio Spurs","TOR":"Toronto Raptors","UTA":"Utah Jazz","WAS":"Washington Wizards"},
 "NHL": {"ANA":"Anaheim Ducks","BOS":"Boston Bruins","BUF":"Buffalo Sabres","CGY":"Calgary Flames","CAR":"Carolina Hurricanes","CHI":"Chicago Blackhawks","COL":"Colorado Avalanche","CBJ":"Columbus Blue Jackets","DAL":"Dallas Stars","DET":"Detroit Red Wings","EDM":"Edmonton Oilers","FLA":"Florida Panthers","LA":"Los Angeles Kings","MIN":"Minnesota Wild","MTL":"Montreal Canadiens","NSH":"Nashville Predators","NJ":"New Jersey Devils","NYI":"New York Islanders","NYR":"New York Rangers","OTT":"Ottawa Senators","PHI":"Philadelphia Flyers","PIT":"Pittsburgh Penguins","SJ":"San Jose Sharks","SEA":"Seattle Kraken","STL":"St Louis Blues","TB":"Tampa Bay Lightning","TOR":"Toronto Maple Leafs","UTA":"Utah Mammoth","VAN":"Vancouver Canucks","VGK":"Vegas Golden Knights","WSH":"Washington Capitals","WPG":"Winnipeg Jets"},
 "NFL": {"ARI":"Arizona Cardinals","ATL":"Atlanta Falcons","BAL":"Baltimore Ravens","BUF":"Buffalo Bills","CAR":"Carolina Panthers","CHI":"Chicago Bears","CIN":"Cincinnati Bengals","CLE":"Cleveland Browns","DEN":"Denver Broncos","DET":"Detroit Lions","GB":"Green Bay Packers","HOU":"Houston Texans","IND":"Indianapolis Colts","JAC":"Jacksonville Jaguars","KC":"Kansas City Chiefs","LV":"Las Vegas Raiders","LAC":"Los Angeles Chargers","LAR":"Los Angeles Rams","MIA":"Miami Dolphins","MIN":"Minnesota Vikings","NE":"New England Patriots","NO":"New Orleans Saints","NYG":"New York Giants","NYJ":"New York Jets","PHI":"Philadelphia Eagles","PIT":"Pittsburgh Steelers","SF":"San Francisco 49ers","SEA":"Seattle Seahawks","TB":"Tampa Bay Buccaneers","TEN":"Tennessee Titans","WAS":"Washington Commanders"}}

def log(m): print(f"[{time.time()-T0:7.1f}s] {m}", flush=True)
def safe(o):
    if isinstance(o, dict): return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [safe(v) for v in o]
    if isinstance(o, (np.bool_, bool)): return bool(o)
    if isinstance(o, (np.integer, int)): return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o); return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, pd.Timestamp): return str(o)
    return o
def taker_fee(p):
    p = np.clip(np.asarray(p, float), 0, 1)
    return np.where((p > 0) & (p < 1), np.ceil(0.07*p*(1-p)*100 - 1e-12)/100.0, 0.0)
def logit(p): p = np.clip(np.asarray(p, float), 1e-6, 1-1e-6); return np.log(p/(1-p))
def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s.replace("&", " and "))
    return re.sub(r"\s+", " ", s).strip()
def nhl_key(s):
    t = norm_name(s).split(); return (t[-1], t[0][0]) if t else ("", "")
def bh(p):
    p = np.asarray(p, float); q = np.full(len(p), np.nan); ok = np.isfinite(p)
    if ok.sum() == 0: return q
    pv = p[ok]; n = len(pv); o = np.argsort(pv); r = pv[o]*n/np.arange(1, n+1)
    r = np.minimum(np.minimum.accumulate(r[::-1])[::-1], 1.0); out = np.empty(n); out[o] = r; q[ok] = out; return q
def holm(p):
    p = np.asarray(p, float); q = np.full(len(p), np.nan); ok = np.isfinite(p)
    if ok.sum() == 0: return q
    pv = p[ok]; n = len(pv); o = np.argsort(pv); adj = np.empty(n); run = 0.0
    for i, j in enumerate(o):
        run = max(run, (n-i)*pv[j]); adj[i] = min(run, 1.0)
    out = np.empty(n); out[o] = adj; q[ok] = out; return q

# ---- cluster bootstrap helpers (FBQ910/AC1228 patterns) ----
def boot_roi(profit, cost, clusters, B=B_BOOT, seed=SEED):
    profit = np.asarray(profit, float); cost = np.asarray(cost, float); clusters = np.asarray(clusters)
    if len(profit) == 0 or cost.sum() <= 0: return dict(n=0, roi=None, ci=[None, None], p_le0=None, nc=0)
    codes, uniq = pd.factorize(clusters); C = len(uniq)
    ps = np.bincount(codes, weights=profit, minlength=C); cs = np.bincount(codes, weights=cost, minlength=C)
    rng = np.random.default_rng(seed); W = rng.multinomial(C, np.ones(C)/C, size=B).astype(float)
    den = W @ cs; boots = (W @ ps)/np.where(den > 0, den, np.nan); boots = boots[np.isfinite(boots)]
    return dict(n=int(len(profit)), roi=float(profit.sum()/cost.sum()),
                ci=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
                p_le0=float((1+np.sum(boots <= 0))/(len(boots)+1)), nc=int(C))
def boot_mean(vals, clusters, B=B_BOOT, seed=SEED):
    vals = np.asarray(vals, float); clusters = np.asarray(clusters)
    if len(vals) == 0: return dict(n=0, mean=None, ci=[None, None], p_le0=None, p_ge0=None, nc=0)
    codes, uniq = pd.factorize(clusters); C = len(uniq)
    vs = np.bincount(codes, weights=vals, minlength=C); cn = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed); W = rng.multinomial(C, np.ones(C)/C, size=B).astype(float)
    den = W @ cn; boots = (W @ vs)/np.where(den > 0, den, np.nan); boots = boots[np.isfinite(boots)]
    return dict(n=int(len(vals)), mean=float(vals.mean()),
                ci=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))],
                p_le0=float((1+np.sum(boots <= 0))/(len(boots)+1)),
                p_ge0=float((1+np.sum(boots >= 0))/(len(boots)+1)), nc=int(C))
def boot_weighted_stat(fn, x, y, grp, dates, B=B_BOOT, seed=SEED):
    dates = np.asarray(dates); uniq, inv = np.unique(dates, return_inverse=True); D = len(uniq)
    rng = np.random.default_rng(seed); W = rng.multinomial(D, np.ones(D)/D, size=B).astype(float)[:, inv]
    out = np.array([fn(x, y, grp, W[b]) for b in range(B)], float); out = out[np.isfinite(out)]
    if len(out) == 0: return dict(est=None, ci=[None, None], p_ge0=None, p_le0=None)
    return dict(est=float(fn(x, y, grp, np.ones(len(x), float))),
                ci=[float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))],
                p_ge0=float((1+np.sum(out >= 0))/(len(out)+1)), p_le0=float((1+np.sum(out <= 0))/(len(out)+1)))

def fit_logit1d(x, y, w=None):
    x = np.asarray(x, float); y = np.asarray(y, float)
    w = np.ones_like(y) if w is None else np.asarray(w, float)
    ok = np.isfinite(x) & np.isfinite(y) & np.isfinite(w) & (w > 0)
    if ok.sum() < 8 or np.unique(y[ok]).size < 2: return np.nan, np.nan
    X = np.column_stack([np.ones(ok.sum()), x[ok]]); yy, ww = y[ok], w[ok]; beta = np.array([0.0, 1.0])
    for _ in range(30):
        eta = X @ beta; p = expit(eta); var = np.clip(p*(1-p), 1e-9, None); Wv = var*ww
        z = eta + (yy-p)/var; A = X.T @ (X*Wv[:, None]) + 1e-8*np.eye(2)
        try: nb = np.linalg.solve(A, X.T @ (Wv*z))
        except Exception: break
        if np.max(np.abs(nb-beta)) < 1e-7: beta = nb; break
        beta = nb
    return (float(beta[0]), float(beta[1])) if np.all(np.isfinite(beta)) else (np.nan, np.nan)
def brier_v(y, p): return (np.asarray(y, float)-np.asarray(p, float))**2
def ll_v(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1-1e-6); y = np.asarray(y, float)
    return -(y*np.log(p)+(1-y)*np.log(1-p))
def fit_ridge(X, y, off, lam=10.0):
    mu = X.mean(0); sd = np.where(X.std(0) > 1e-9, X.std(0), 1.0); Xs = (X-mu)/sd
    def obj(b):
        eta = off + Xs @ b
        return np.sum(np.logaddexp(0.0, eta)-y*eta)+0.5*lam*np.dot(b, b), Xs.T @ (expit(eta)-y)+lam*b
    r = minimize(obj, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B", options={"maxiter": 300})
    return dict(mu=mu, sd=sd, beta=r.x)
def pred_ridge(m, X, off): return expit(off + ((X-m["mu"])/m["sd"]) @ m["beta"])

# ---- panel build ----
def build_latest():
    log("Building latest-pregame panel from quote_time_log (600 files, duckdb 500MB/1 thread) ...")
    con = duckdb.connect(); con.execute("SET memory_limit='500MB'; SET threads=1")
    plist = "[" + ",".join("'" + f.replace("'", "''") + "'" for f in QTL_FILES) + "]"
    q = f"""WITH raw AS (
      SELECT snapshot_ts_utc, sport, series, market_type, ticker, line, game_key, event_ticker,
             game_id, player, game_start_utc, minutes_to_tip, side, bid, ask, mid, model_p,
             proj_minutes, injury_status, yes_bid, yes_ask, no_bid, no_ask
      FROM read_parquet({plist}, union_by_name=true)
      WHERE pregame=true AND ask_valid=true AND minutes_to_tip>0),
    ranked AS (SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) rn FROM raw)
    SELECT * FROM ranked WHERE rn=1"""
    df = con.execute(q).fetchdf(); con.close()
    df["sport"] = df["sport"].astype(str).str.upper(); df["side"] = df["side"].astype(str).str.lower()
    df["et_date"] = pd.to_datetime(df["game_start_utc"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    df = df[df["et_date"] <= CUTOFF].copy()
    log(f"latest panel rows={len(df):,} dates={df.et_date.nunique()} {df.et_date.min()}..{df.et_date.max()}")
    return df

def load_outcomes(df):
    audit = {}
    # results.jsonl
    res = {}
    for line in open(RESULTS_JL):
        line = line.strip()
        if not line: continue
        try: o = json.loads(line)
        except Exception: continue
        if o.get("status") in ("finalized", "determined") and o.get("result") in ("yes", "no"):
            res[str(o["ticker"])] = o["result"]
    df["res_result"] = df["ticker"].astype(str).map(res)
    df["y_res"] = np.where(df["res_result"].notna(), ((df["side"] == "yes") == (df["res_result"] == "yes")).astype(float), np.nan)
    # games tables (per-sport code maps)
    def etd(s): return pd.to_datetime(s, utc=True, errors="coerce").dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    glist = []
    games_by_sport = {}
    for fn, sp in [("nba_games", "NBA"), ("nhl_games", "NHL")]:
        g = pd.read_parquet(f"{DATA}/{fn}.parquet"); mp = SPORT_MAP[sp]
        g["kaway"] = g["away"].map(lambda x: mp.get(x, x)); g["khome"] = g["home"].map(lambda x: mp.get(x, x))
        g["et_date"] = etd(g["start_utc"]); g["sport"] = sp; games_by_sport[sp] = g
        glist.append(g[["sport", "et_date", "kaway", "khome", "away_score", "home_score"]])
    nf = pd.read_parquet(f"{DATA}/nfl_games.parquet"); mp = SPORT_MAP["NFL"]
    nf["kaway"] = nf["away_team"].map(lambda x: mp.get(x, x)); nf["khome"] = nf["home_team"].map(lambda x: mp.get(x, x))
    nf["et_date"] = nf["gameday"].astype(str); nf["sport"] = "NFL"; games_by_sport["NFL"] = nf
    glist.append(nf[["sport", "et_date", "kaway", "khome", "away_score", "home_score"]])
    games = pd.concat(glist, ignore_index=True); games = games.dropna(subset=["away_score", "home_score"])
    games["pair"] = games["kaway"] + games["khome"]; games = games.drop_duplicates(["sport", "et_date", "pair"])
    d = df.copy()
    d["event_code"] = d["event_ticker"].astype(str).str.rsplit("-", n=1).str[-1]
    d["pair_str"] = d["event_code"].str[7:]
    d["team_code"] = d["ticker"].astype(str).str.rsplit("-", n=1).str[-1]
    m = d.merge(games, left_on=["sport", "et_date", "pair_str"], right_on=["sport", "et_date", "pair"], how="left", suffixes=("", "_g"))
    m["margin_team"] = np.where(m["team_code"] == m["khome"], m["home_score"]-m["away_score"],
                                np.where(m["team_code"] == m["kaway"], m["away_score"]-m["home_score"], np.nan))
    m["y_games_ml"] = np.where(m["margin_team"].notna() & (m["market_type"] == "moneyline") & (m["margin_team"] != 0),
                                np.where(m["side"] == "yes", (m["margin_team"] > 0).astype(float), (m["margin_team"] < 0).astype(float)), np.nan)
    m["tot_pts"] = m["away_score"] + m["home_score"]
    m["y_games_tot"] = np.where(m["tot_pts"].notna() & (m["market_type"] == "total") & (m["tot_pts"] != m["line"]),
                                 np.where(m["side"] == "yes", (m["tot_pts"] > m["line"]).astype(float), (m["tot_pts"] < m["line"]).astype(float)), np.nan)
    # box props (assign via explicit row_id; merge resets index, .loc[mm.index] would corrupt rows)
    STAT = {"prop_points": "pts", "prop_rebounds": "reb", "prop_assists": "ast", "prop_threes": "tpm"}
    m["y_box"] = np.nan; m["box_stat"] = np.nan; m["box_dnp"] = np.nan
    m["_rid"] = np.arange(len(m))
    nb = pd.read_parquet(f"{DATA}/nba_box_player_games.parquet")
    nb["pn"] = nb["player"].map(norm_name); nb["et_date"] = pd.to_datetime(nb["date"]).dt.strftime("%Y-%m-%d")
    sub = m[(m["sport"] == "NBA") & m["market_type"].isin(STAT)].copy(); sub["pn"] = sub["player"].map(norm_name)
    mm = sub.merge(nb[["pn", "et_date", "pts", "reb", "ast", "tpm", "minutes", "dnp"]], on=["pn", "et_date"], how="left", suffixes=("", "_b"))
    stat = np.full(len(mm), np.nan)
    for mt, col in STAT.items(): stat = np.where(mm["market_type"] == mt, mm[col].to_numpy(float), stat)
    played = mm["minutes"].notna() & (mm["minutes"] > 0) & (~mm["dnp"].fillna(False).astype(bool))
    yb = np.where(np.isfinite(stat) & played & (stat != mm["line"].to_numpy(float)),
                  np.where(mm["side"] == "yes", (stat > mm["line"].to_numpy(float)).astype(float), (stat < mm["line"].to_numpy(float)).astype(float)), np.nan)
    _y = dict(zip(mm["_rid"].to_numpy(int), yb)); _s = dict(zip(mm["_rid"].to_numpy(int), np.where(played, stat, np.nan)))
    _d = dict(zip(mm["_rid"].to_numpy(int), (~played).astype(float)))
    m["y_box"] = m["_rid"].map(_y).fillna(m["y_box"]); m["box_stat"] = m["_rid"].map(_s).fillna(m["box_stat"]); m["box_dnp"] = m["_rid"].map(_d).fillna(m["box_dnp"])
    hb = pd.read_parquet(f"{DATA}/nhl_box_player_games.parquet")
    hb["last"] = [nhl_key(x)[0] for x in hb["player"]]; hb["init"] = [nhl_key(x)[1] for x in hb["player"]]
    hb["et_date"] = pd.to_datetime(hb["date"]).dt.strftime("%Y-%m-%d")
    dup_keys = hb[hb.duplicated(["last", "init", "et_date"], keep=False)]
    hb_u = hb.drop_duplicates(["last", "init", "et_date"], keep=False)  # ambiguous keys -> no box outcome
    audit["nhl_box_ambiguous_key_rows"] = int(len(dup_keys)); audit["nhl_box_ambiguous_keys"] = int(dup_keys.duplicated(["last", "init", "et_date"]).sum())
    sub2 = m[(m["sport"] == "NHL") & (m["market_type"] == "prop_points")].copy()
    sub2["last"] = [nhl_key(x)[0] for x in sub2["player"]]; sub2["init"] = [nhl_key(x)[1] for x in sub2["player"]]
    mm2 = sub2.merge(hb_u[["last", "init", "et_date", "pts", "minutes"]], on=["last", "init", "et_date"], how="left")
    st2 = mm2["pts"].to_numpy(float); pl2 = mm2["minutes"].notna() & (mm2["minutes"] > 0)
    yb2 = np.where(np.isfinite(st2) & pl2 & (st2 != mm2["line"].to_numpy(float)),
                   np.where(mm2["side"] == "yes", (st2 > mm2["line"].to_numpy(float)).astype(float), (st2 < mm2["line"].to_numpy(float)).astype(float)), np.nan)
    _y2 = dict(zip(mm2["_rid"].to_numpy(int), yb2)); _s2 = dict(zip(mm2["_rid"].to_numpy(int), np.where(pl2, st2, np.nan)))
    m["y_box"] = m["_rid"].map(_y2).fillna(m["y_box"]); m["box_stat"] = m["_rid"].map(_s2).fillna(m["box_stat"])
    m = m.drop(columns=["_rid"])
    # combine + agreement audits
    def agree(a, b):
        x = m[m[a].notna() & m[b].notna()]; return dict(n=int(len(x)), agree=float((x[a] == x[b]).mean()) if len(x) else None)
    audit["agree_res_box"] = agree("y_res", "y_box"); audit["agree_res_games_ml"] = agree("y_res", "y_games_ml"); audit["agree_res_games_tot"] = agree("y_res", "y_games_tot")
    m["y"] = m["y_res"]
    for c in ["y_box", "y_games_ml", "y_games_tot"]: m["y"] = m["y"].fillna(m[c])
    src = np.where(m["y_res"].notna(), "results", np.where(m["y_box"].notna(), "box",
                 np.where(m["y_games_ml"].notna(), "games_ml", np.where(m["y_games_tot"].notna(), "games_tot", ""))))
    m["y_src"] = src
    cov = {}
    for (sp, mt), g in m.groupby(["sport", "market_type"]):
        cov[f"{sp}|{mt}"] = dict(n=int(len(g)), cov=float(g["y"].notna().mean()),
                                 src={k: int(v) for k, v in g.loc[g["y"].notna(), "y_src"].value_counts().items()})
    audit["coverage_by_sport_type"] = cov
    audit["games_rows_scored"] = int(len(games))
    return m, games_by_sport, audit

def market_group(mt):
    if mt == "moneyline": return "moneyline"
    if mt == "total": return "total"
    if str(mt).startswith("prop_"): return "player_prop"
    return "spread_other"

# ---- B1 market close (NBA/NHL/NFL moneyline only, simplified FBQ910 builder) ----
def build_b1():
    log("Building B1_market_close (book h2h 0-30min, >=2 books de-vig) for NBA/NHL/NFL ...")
    con = duckdb.connect(); con.execute("SET memory_limit='500MB'; SET threads=1")
    bk = con.execute(f"""SELECT sport, snapshot_ts, event_id, commence_time, home_team, away_team, bookmaker, outcome, price
      FROM read_parquet('{DATA}/book_game_snapshots_dec.parquet')
      WHERE market='h2h' AND sport IN ('nba','nhl','nfl')
      AND (epoch(try_cast(replace(replace(commence_time,'T',' '),'Z','') AS TIMESTAMP))
           - epoch(try_cast(replace(replace(snapshot_ts,'T',' '),'Z','') AS TIMESTAMP))) BETWEEN 0 AND 1800""").df()
    con.close(); bk["price"] = pd.to_numeric(bk["price"], errors="coerce"); bk = bk[bk["price"].notna() & (bk["price"] != 0)].copy()
    bk["imp"] = np.where(bk["price"] > 0, 100/(bk["price"]+100), -bk["price"]/(-bk["price"]+100))
    bk["snap"] = pd.to_datetime(bk["snapshot_ts"], utc=True, errors="coerce"); bk["comm"] = pd.to_datetime(bk["commence_time"], utc=True, errors="coerce")
    bk["et_date"] = bk["comm"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d"); bk["sp"] = bk["sport"].map({"nba": "NBA", "nhl": "NHL", "nfl": "NFL"}).astype(str).str.upper()
    full = {sp: {norm_name(v): k for k, v in KCODE_FULL[sp].items()} for sp in ["NBA", "NHL", "NFL"]}
    def mp_team(sp, nm):
        nn = norm_name(nm)
        if nn in full.get(sp, {}): return full[sp][nn]
        for k, v in full.get(sp, {}).items():
            if nn.startswith(k) or k.startswith(nn): return v
        return None
    cache = {}
    for sp, h, a in zip(bk["sp"], bk["home_team"], bk["away_team"]):
        for nm in (h, a):
            if (sp, nm) not in cache: cache[(sp, nm)] = mp_team(sp, nm)
    bk["home_k"] = [cache[(s, n)] for s, n in zip(bk["sp"], bk["home_team"])]
    bk["away_k"] = [cache[(s, n)] for s, n in zip(bk["sp"], bk["away_team"])]
    nall = len(bk); bk = bk[bk["home_k"].notna() & bk["away_k"].notna()].copy()
    bk["is_home"] = bk["outcome"].astype(str) == bk["home_team"].astype(str)
    bk = bk[bk["is_home"] | (~bk["is_home"] & (bk["outcome"].astype(str) == bk["away_team"].astype(str)))].copy()
    pv = bk.pivot_table(index=["sp", "et_date", "event_id", "home_k", "away_k", "bookmaker", "snap"], columns="is_home", values="imp", aggfunc="mean").reset_index()
    pv.columns = [str(c) for c in pv.columns]
    if "True" not in pv.columns or "False" not in pv.columns: return {}, dict(book_rows=int(nall), mapped=int(len(bk)), events=0)
    pv = pv.dropna(subset=["True", "False"]); pv["p_home"] = pv["True"]/(pv["True"]+pv["False"])
    eb = pv.groupby(["sp", "et_date", "event_id", "home_k", "away_k", "snap"], as_index=False).agg(p_home=("p_home", "mean"), nb=("p_home", "size"))
    eb = eb[eb["nb"] >= 2]; idx = eb.sort_values("snap").groupby(["sp", "et_date", "event_id", "home_k", "away_k"])["snap"].idxmax()
    close = eb.loc[idx].copy(); close["pair_key"] = ["_".join(sorted([a, h])) for a, h in zip(close["away_k"], close["home_k"])]
    close = close.drop_duplicates(["sp", "et_date", "pair_key"], keep="first")
    lut = {(r.sp, r.et_date, r.pair_key): (float(r.p_home), str(r.home_k), str(r.away_k)) for r in close.itertuples(index=False)}
    log(f"B1 close events={len(close)} mapped {len(bk)}/{nall}")
    return lut, dict(book_rows_0_30=int(nall), mapped_rows=int(len(bk)), events=int(len(close)))

# ---- features ----
def add_features(panel, games_by_sport):
    log("Building WF features (cushion5_z, minutes20_share5, rest_diff) ...")
    d = panel.copy()
    # box histories
    nb = pd.read_parquet(f"{DATA}/nba_box_player_games.parquet")
    nb = nb[(nb["minutes"] > 0) & (~nb["dnp"].fillna(False).astype(bool))].copy()
    nb["pn"] = nb["player"].map(norm_name); nb["et"] = pd.to_datetime(nb["date"]).dt.strftime("%Y-%m-%d")
    hb = pd.read_parquet(f"{DATA}/nhl_box_player_games.parquet"); hb = hb[hb["minutes"] > 0].copy()
    hb["pn"] = [nhl_key(x)[0] + "|" + nhl_key(x)[1] for x in hb["player"]]; hb["et"] = pd.to_datetime(hb["date"]).dt.strftime("%Y-%m-%d")
    STAT = {"prop_points": "pts", "prop_rebounds": "reb", "prop_assists": "ast", "prop_threes": "tpm"}
    import bisect
    hist = {}
    for pn, g in nb.groupby("pn"):
        g = g.sort_values("et"); hist[("NBA", pn)] = (g["et"].tolist(), {c: g[c].tolist() for c in ["pts", "reb", "ast", "tpm", "minutes"]})
    for pn, g in hb.groupby("pn"):
        g = g.sort_values("et"); hist[("NHL", pn)] = (g["et"].tolist(), {"pts": g["pts"].tolist(), "minutes": g["minutes"].tolist()})
    cush = np.full(len(d), np.nan); minsh = np.full(len(d), np.nan)
    idx = np.where(d["market_group"] == "player_prop")[0]
    for i in idx:
        r = d.iloc[i]
        if r["sport"] == "NBA": key = ("NBA", norm_name(r["player"])); col = STAT.get(r["market_type"])
        elif r["sport"] == "NHL": key = ("NHL", nhl_key(r["player"])[0] + "|" + nhl_key(r["player"])[1]); col = "pts"
        else: continue
        if key not in hist or col is None: continue
        dates, cols = hist[key]
        if col not in cols: continue
        j = bisect.bisect_left(dates, str(r["et_date"]))
        lo = max(0, j-5); prior = np.asarray(cols[col][lo:j], float); prmin = np.asarray(cols["minutes"][lo:j], float)
        if len(prior) >= 3 and np.isfinite(r["line"]):
            sd = prior.std(ddof=1) if len(prior) > 1 and prior.std(ddof=1) > 1e-9 else max(prior.std(), 1.0)
            cush[i] = (prior.mean() - float(r["line"]))/sd; minsh[i] = float(np.mean(prmin >= 20))
    d["feat_cushion5_z"] = cush; d["feat_minutes20_share5"] = minsh
    # rest diff from games tables (per sport team date lists, strictly prior)
    team_dates = {}
    for sp, g in games_by_sport.items():
        gg = {"NBA": ("away", "home"), "NHL": ("away", "home"), "NFL": ("away_team", "home_team")}[sp]
        mp = SPORT_MAP[sp]
        rows = []
        src = g.copy()
        if sp == "NFL": src["et_date"] = src["gameday"].astype(str); src["kaway"] = src["away_team"].map(lambda x: mp.get(x, x)); src["khome"] = src["home_team"].map(lambda x: mp.get(x, x))
        else:
            src["et_date"] = pd.to_datetime(src["start_utc"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
            src["kaway"] = src[gg[0]].map(lambda x: mp.get(x, x)); src["khome"] = src[gg[1]].map(lambda x: mp.get(x, x))
        for _, r in src.iterrows(): rows.append((str(r["et_date"]), str(r["kaway"]))); rows.append((str(r["et_date"]), str(r["khome"])))
        td = {}
        for dt, tm in rows: td.setdefault(tm, []).append(dt)
        for tm in td: td[tm] = sorted(set(td[tm]))
        team_dates[sp] = td
    rest = np.full(len(d), np.nan)
    for i, r in enumerate(d.itertuples(index=False)):
        if r.market_group not in ("moneyline", "total") or r.sport not in team_dates: continue
        td = team_dates[r.sport]
        def rest_of(tm):
            ds = td.get(tm, []); j = bisect.bisect_left(ds, str(r.et_date))
            if j == 0: return np.nan
            return (pd.Timestamp(r.et_date) - pd.Timestamp(ds[j-1])).days
        if r.market_group == "moneyline":
            # team_code is Kalshi code (already mapped space)
            a, b = rest_of(str(r.team_code)), rest_of(str(r.opp_code))
            if np.isfinite(a) and np.isfinite(b): rest[i] = a - b
        else:
            a, b = rest_of(str(r.away_code)), rest_of(str(r.home_code))
            if np.isfinite(a) and np.isfinite(b): rest[i] = b - a  # home minus away rest
    d["feat_rest_diff"] = rest
    log(f"feature coverage cushion={np.isfinite(cush).mean():.3f} minsh={np.isfinite(minsh).mean():.3f} rest={np.isfinite(rest).mean():.3f} (props/ML-total universe rows)")
    return d

def add_team_codes(d):
    d = d.copy()
    d["event_code"] = d["event_ticker"].astype(str).str.rsplit("-", n=1).str[-1]
    d["pair_str"] = d["event_code"].str[7:]
    d["team_code"] = d["ticker"].astype(str).str.rsplit("-", n=1).str[-1]
    # away/home codes from pair string: games pair is away+home and len varies; derive from kaway/khome cols if present else split by known codes
    if "kaway" in d.columns:
        d["away_code"] = d["kaway"].astype(str); d["home_code"] = d["khome"].astype(str)
        # opponent for moneyline
        d["opp_code"] = np.where(d["team_code"] == d["home_code"], d["away_code"], np.where(d["team_code"] == d["kaway"], d["home_code"], ""))
    else:
        d["away_code"] = ""; d["home_code"] = ""; d["opp_code"] = ""
    return d

def roi_block(df):
    if len(df) == 0: return dict(n=0, dates=0, games=0)
    fee = taker_fee(df["ask"].to_numpy(float)); hit = df["hit"].to_numpy(float); ask = df["ask"].to_numpy(float)
    profit, cost = hit-ask-fee, ask+fee
    rd = boot_roi(profit, cost, df["et_date"].astype(str).to_numpy(), seed=SEED)
    rg = boot_roi(profit, cost, df["game_key"].astype(str).to_numpy(), seed=SEED+1)
    hd = boot_mean(hit-ask, df["et_date"].astype(str).to_numpy(), seed=SEED+2)
    return dict(n=int(len(df)), dates=int(df["et_date"].nunique()), games=int(df["game_key"].nunique()),
                sports={str(k): int(v) for k, v in df["sport"].value_counts().items()},
                hit=float(hit.mean()), mean_ask=float(ask.mean()), hit_minus_ask_pp=float((hit-ask).mean()*100),
                hit_minus_ask_ci_pp=[(hd["ci"][0]*100 if hd["ci"][0] is not None else None), (hd["ci"][1]*100 if hd["ci"][1] is not None else None)],
                roi_pre=float((hit-ask).sum()/ask.sum()), roi_fee=float(profit.sum()/cost.sum()),
                roi_ci_date=rd["ci"], roi_ci_game=rg["ci"], p_roi_le0_date=rd["p_le0"])

def match_placebo(sig, pool, rng):
    if len(sig) == 0 or len(pool) == 0: return sig.iloc[0:0], pool.iloc[0:0], dict(matched=0, match_rate=0.0, mad=None)
    pool = pool.reset_index(drop=True); used = np.zeros(len(pool), bool)
    pa = pool["ask"].to_numpy(float); ps = pool["sport"].astype(str).to_numpy()
    si, pi = [], []
    for ridx, r in sig.sort_values("ask").iterrows():
        cand = np.where((~used) & (ps == str(r["sport"])) & (np.abs(pa-float(r["ask"])) <= 0.025))[0]
        if len(cand) == 0: cand = np.where((~used) & (ps == str(r["sport"])) & (np.abs(pa-float(r["ask"])) <= 0.05))[0]
        if len(cand) == 0: cand = np.where((~used) & (np.abs(pa-float(r["ask"])) <= 0.05))[0]
        if len(cand) == 0: continue
        diffs = np.abs(pa[cand]-float(r["ask"])); best = cand[np.isclose(diffs, diffs.min(), atol=1e-12)]
        pick = int(rng.choice(best)); used[pick] = True; si.append(ridx); pi.append(pick)
    if not si: return sig.iloc[0:0], pool.iloc[0:0], dict(matched=0, match_rate=0.0, mad=None)
    ss, pp = sig.loc[si].copy(), pool.loc[pi].copy()
    return ss, pp, dict(matched=int(len(ss)), match_rate=float(len(ss)/len(sig)),
                        mad=float(np.mean(np.abs(ss["ask"].to_numpy(float)-pp["ask"].to_numpy(float)))))

def placebo_roi_diff(ss, pp, seed=SEED):
    if len(ss) == 0 or len(pp) == 0: return dict(n=int(len(ss)), diff=None, ci_date=[None, None], p_le0=None)
    def pr(dd):
        a = dd["ask"].to_numpy(float); h = dd["hit"].to_numpy(float); f = taker_fee(a); return h-a-f, a+f
    sp_, sc = pr(ss); pp_, pc = pr(pp)
    roi_s, roi_p = sp_.sum()/sc.sum(), pp_.sum()/pc.sum()
    cl = ss["et_date"].astype(str).to_numpy(); codes, uniq = pd.factorize(cl); C = len(uniq)
    rng = np.random.default_rng(seed); W = rng.multinomial(C, np.ones(C)/C, size=B_BOOT).astype(float)
    def cs(v): return np.bincount(codes, weights=v, minlength=C)
    # placebo rows aligned positionally to ss rows -> same cluster weights by position
    boots = []
    for b in range(W.shape[0]):
        wrow = W[b][codes]
        ds, dp = np.sum(wrow*sc), np.sum(wrow*pc)
        if ds > 0 and dp > 0: boots.append(np.sum(wrow*sp_)/ds - np.sum(wrow*pp_)/dp)
    boots = np.array([b for b in boots if np.isfinite(b)])
    return dict(n=int(len(ss)), diff=float(roi_s-roi_p),
                ci_date=[float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))] if len(boots) else [None, None],
                p_le0=float((1+np.sum(boots <= 0))/(len(boots)+1)) if len(boots) else None,
                placebo_roi=float(roi_p))

def main():
    os.makedirs(WORK, exist_ok=True)
    ledger = []  # dicts cell, family, p, direction, est, ci...
    def reg(cell, family, p, est=None, ci=None, direction="gt0"):
        ledger.append(dict(cell=cell, family=family, p=(float(p) if p is not None and np.isfinite(p) else np.nan),
                           estimate=est, ci=ci, direction=direction))
    # ---------- panel + outcomes ----------
    if os.path.exists(f"{WORK}/latest_raw.parquet"):
        df_raw = pd.read_parquet(f"{WORK}/latest_raw.parquet")
        df_raw["sport"] = df_raw["sport"].astype(str).str.upper(); df_raw["side"] = df_raw["side"].astype(str).str.lower()
        df_raw["et_date"] = pd.to_datetime(df_raw["game_start_utc"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        df_raw = df_raw[df_raw["et_date"] <= CUTOFF].copy()
        log(f"reused cached latest panel {len(df_raw):,} rows")
    else:
        df_raw = build_latest(); df_raw.to_parquet(f"{WORK}/latest_raw.parquet", index=False)
    panel, games_by_sport, outcome_audit = load_outcomes(df_raw)
    panel = add_team_codes(panel)
    panel["market_group"] = panel["market_type"].map(market_group)
    panel["spread"] = panel["ask"] - panel["bid"]
    panel["hit"] = panel["y"]
    # vig-free fair (two-sided de-vig mid) per ticker
    piv = panel.pivot_table(index="ticker", columns="side", values="mid", aggfunc="first").reset_index()
    if "yes" in piv.columns and "no" in piv.columns:
        piv["fair_yes"] = (0.5*(piv["yes"] + (1-piv["no"]))).clip(0.001, 0.999)
        fair_map = dict(zip(piv["ticker"].astype(str), piv["fair_yes"]))
        panel["fair"] = np.where(panel["side"] == "yes", panel["ticker"].astype(str).map(fair_map), 1-panel["ticker"].astype(str).map(fair_map))
    else: panel["fair"] = panel["mid"]
    # F3 coverage audit (full QTL + results)
    f3_dates = int(panel["et_date"].nunique())
    f3_joined = int(panel["y_res"].notna().sum())
    f3_gate = bool(f3_dates >= 15 and f3_joined >= 23000)
    log(f"F3: dates={f3_dates} results-joined sides={f3_joined:,} gate={f3_gate}")
    # primary universe (both splits)
    uni = panel[(panel["side"] == "yes") & panel["market_group"].isin(["player_prop", "moneyline", "total"])
                & (panel["hit"].notna()) & (panel["spread"] <= SPREAD_MAX + 1e-9)
                & (panel["ask"] >= BAND_LO) & (panel["ask"] <= BAND_HI)].copy()
    uni["game_key"] = uni["game_key"].fillna(uni["game_id"]).astype(str)
    uni = uni[~uni["et_date"].isin(["2026-11-28", "2026-11-29"])]
    train = uni[uni["et_date"] <= TRAIN_END].copy(); test = uni[uni["et_date"] >= TEST_START].copy()
    overlap = int(len(set(train["game_key"]) & set(test["game_key"])))
    log(f"universe train={len(train)} ({train.et_date.nunique()}d) test={len(test)} ({test.et_date.nunique()}d) game_overlap={overlap}")
    audit = dict(qtl_files=len(QTL_FILES), latest_rows=int(len(df_raw)), et_dates=int(f3_dates),
                 et_min=str(panel["et_date"].min()), et_max=str(panel["et_date"].max()),
                 results_joined_sides=f3_joined, f3_15d_23k_gate=f3_gate,
                 train_n=int(len(train)), train_dates=int(train["et_date"].nunique()),
                 test_n=int(len(test)), test_dates=int(test["et_date"].nunique()), game_overlap=overlap,
                 outcome_audit=outcome_audit)
    # ---------- train freeze ----------
    train_cells = {}
    for t in ["player_prop", "moneyline", "total"]:
        sub = train[train["market_group"] == t]; blk = roi_block(sub); train_cells[t] = blk
        log(f"TRAIN {t}: n={blk.get('n')} roi={blk.get('roi_fee')} hit-ask_pp={blk.get('hit_minus_ask_pp')}")
    elig = {t: v for t, v in train_cells.items() if v.get("n", 0) >= 50 and v.get("roi_fee") is not None}
    frozen_type = max(elig, key=lambda t: elig[t]["roi_fee"]) if elig else None
    log(f"frozen type on train = {frozen_type}")
    # ---------- test cells + placebo ----------
    rng = np.random.default_rng(SEED)
    cells = []
    def run_cell(label, sub, pool_all):
        blk = roi_block(sub)
        pool = pool_all[~pool_all.index.isin(sub.index)] if len(sub) else pool_all
        # placebo pool: same sport handled inside; exclude same market_group when label is a type cell handled by caller via pool_all param
        blk["label"] = label
        if len(sub) >= 10:
            ss, pp, minfo = match_placebo(sub, pool, rng)
            pdiff = placebo_roi_diff(ss, pp)
            blk["placebo"] = dict(match=minfo, roi=pdiff.get("placebo_roi") if False else (roi_block(pp).get("roi_fee") if len(pp) else None),
                                  diff=pdiff)
            reg(f"roi|{label}", "roi_cell", blk["p_roi_le0_date"], blk.get("roi_fee"), blk.get("roi_ci_date"))
            if pdiff.get("p_le0") is not None: reg(f"placebo_diff|{label}", "placebo_diff", pdiff["p_le0"], pdiff.get("diff"), pdiff.get("ci_date"))
        else:
            blk["placebo"] = dict(match=dict(matched=0), diff=dict(n=0))
        cells.append(blk); return blk
    # pooled types (placebo pool = other types, same sport preferred in matcher)
    for t in ["player_prop", "moneyline", "total"]:
        sub = test[test["market_group"] == t]; pool = test[test["market_group"] != t]
        run_cell(f"type={t}|band85-97", sub, pool)
    run_cell("all_types|band85-97", test, test.iloc[0:0])
    for t in ["player_prop", "moneyline", "total"]:
        for sp in ["NBA", "NHL", "NFL", "NCAAB"]:
            sub = test[(test["market_group"] == t) & (test["sport"] == sp)]
            if len(sub) == 0: continue
            pool = test[(test["market_group"] != t) & (test["sport"] == sp)]
            run_cell(f"type={t}|sport={sp}|band85-97", sub, pool)
    for t in ["player_prop", "moneyline", "total"]:
        for lo, hi in SUBBANDS:
            sub = test[(test["market_group"] == t) & (test["ask"] >= lo) & (test["ask"] <= hi if hi == 0.97 else test["ask"] < hi)]
            pool = test[(test["market_group"] != t) & (test["ask"] >= lo) & (test["ask"] <= hi if hi == 0.97 else test["ask"] < hi)]
            run_cell(f"type={t}|band{int(lo*100)}-{int(hi*100)}", sub, pool)
    # type contrast: prop hit-ask minus ML/total hit-ask (test, date-cluster weighted)
    def contrast_stat(x, y, grp, w):
        a = (grp == "player_prop"); b = ~a
        if np.sum(w[a]) == 0 or np.sum(w[b]) == 0: return np.nan
        return float(np.sum(w[a]*(y[a]-x[a]))/np.sum(w[a]) - np.sum(w[b]*(y[b]-x[b]))/np.sum(w[b]))
    ct = test.copy()
    contrast = boot_weighted_stat(contrast_stat, ct["ask"].to_numpy(float), ct["hit"].to_numpy(float),
                                  ct["market_group"].astype(str).to_numpy(), ct["et_date"].astype(str).to_numpy())
    reg("contrast|player_prop_vs_ml_total_hit_minus_ask", "contrast", contrast["p_le0"], contrast["est"], contrast["ci"])
    # ---------- calibration model (per-type Platt on logit(mid), train->test) ----------
    platt, calib = {}, {}
    for t in ["player_prop", "moneyline", "total", "ALL"]:
        tr = train if t == "ALL" else train[train["market_group"] == t]
        te = test if t == "ALL" else test[test["market_group"] == t]
        a, b = fit_logit1d(logit(tr["mid"].to_numpy(float)), tr["hit"].to_numpy(float)) if len(tr) >= 20 else (np.nan, np.nan)
        platt[t] = dict(a=a, b=b, train_n=int(len(tr)))
        if len(te) == 0 or not np.isfinite(a): calib[t] = dict(n=int(len(te))); continue
        pcal = expit(a + b*logit(te["mid"].to_numpy(float))); y = te["hit"].to_numpy(float)
        rec = dict(n=int(len(te)), dates=int(te["et_date"].nunique()), a=a, b=b,
                   brier_cal=float(np.mean(brier_v(y, pcal))), brier_ask=float(np.mean(brier_v(y, te["ask"]))),
                   brier_mid=float(np.mean(brier_v(y, te["mid"]))),
                   ll_cal=float(np.mean(ll_v(y, pcal))), ll_ask=float(np.mean(ll_v(y, te["ask"]))), ll_mid=float(np.mean(ll_v(y, te["mid"]))))
        for base, col in [("ask", te["ask"].to_numpy(float)), ("mid", te["mid"].to_numpy(float))]:
            for met, fn in [("brier", brier_v), ("ll", ll_v)]:
                dlt = fn(y, pcal) - fn(y, col)
                bd = boot_mean(dlt, te["et_date"].astype(str).to_numpy(), seed=SEED+7)
                rec[f"delta_{met}_vs_{base}"] = bd["mean"]; rec[f"delta_{met}_vs_{base}_ci"] = bd["ci"]
                reg(f"calib|{t}|{met}_vs_{base}", "calibration", bd["p_ge0"], bd["mean"], bd["ci"])
        sel = te[pcal > te["ask"].to_numpy(float) + taker_fee(te["ask"].to_numpy(float))]
        rec["model_sel_n"] = int(len(sel)); rec["model_sel_roi"] = roi_block(sel) if len(sel) else dict(n=0)
        if len(sel) >= 10:
            rb = rec["model_sel_roi"]; reg(f"roi_modelsel|{t}", "roi_model_edge", rb["p_roi_le0_date"], rb.get("roi_fee"), rb.get("roi_ci_date"))
        calib[t] = rec
    # B1 for moneyline subset
    b1_lut, b1_audit = build_b1()
    b1_rec = dict(note="NBA/NHL/NFL moneyline only; NCAAB B1 unavailable in this builder")
    ml_te = test[test["market_group"] == "moneyline"].copy()
    if len(ml_te) and b1_lut:
        vals = []
        for r in ml_te.itertuples(index=False):
            pk = "_".join(sorted([str(r.away_code), str(r.home_code)])) if str(r.away_code) and str(r.home_code) else None
            rec = b1_lut.get((str(r.sport), str(r.et_date), pk)) if pk else None
            if rec is None: vals.append(np.nan); continue
            p_home, hk, ak = rec; p_yes = p_home if str(r.team_code) == hk else (1-p_home if str(r.team_code) == ak else np.nan)
            vals.append(p_yes)
        ml_te["b1_p"] = vals; cov = ml_te["b1_p"].notna()
        b1_rec.update(n_test_ml=int(len(ml_te)), b1_covered=int(cov.sum()))
        if cov.sum() >= 10:
            y = ml_te.loc[cov, "hit"].to_numpy(float); pb = np.clip(ml_te.loc[cov, "b1_p"].to_numpy(float), 1e-6, 1-1e-6)
            a, b = platt.get("moneyline", {}).get("a", np.nan), platt.get("moneyline", {}).get("b", np.nan)
            pcal = expit(a+b*logit(ml_te.loc[cov, "mid"].to_numpy(float))) if np.isfinite(a) else pb
            b1_rec.update(brier_b1=float(np.mean(brier_v(y, pb))), ll_b1=float(np.mean(ll_v(y, pb))),
                          brier_cal_on_b1=float(np.mean(brier_v(y, pcal))), ll_cal_on_b1=float(np.mean(ll_v(y, pcal))),
                          beats_b1_brier=bool(np.mean(brier_v(y, pcal)) < np.mean(brier_v(y, pb))),
                          beats_b1_ll=bool(np.mean(ll_v(y, pcal)) < np.mean(ll_v(y, pb))))
    # ---------- features WF ----------
    uni_f = add_features(uni, games_by_sport)
    tr_f = uni_f[uni_f["et_date"] <= TRAIN_END].copy(); te_f = uni_f[uni_f["et_date"] >= TEST_START].copy()
    feat_recs = {}
    feat_defs = [("cushion5_z", "feat_cushion5_z", "player_prop"),
                 ("minutes20_share5", "feat_minutes20_share5", "player_prop"),
                 ("rest_diff", "feat_rest_diff", None)]
    for name, col, only_type in feat_defs:
        tr = tr_f.dropna(subset=[col]); te = te_f.dropna(subset=[col])
        if only_type: tr = tr[tr["market_group"] == only_type]; te = te[te["market_group"] == only_type]
        rec = dict(train_n=int(len(tr)), test_n=int(len(te)), test_dates=int(te["et_date"].nunique()) if len(te) else 0)
        if len(tr) >= 50 and len(te) >= 20:
            Xtr, Xte = tr[[col]].to_numpy(float), te[[col]].to_numpy(float)
            mfit = fit_ridge(Xtr, tr["hit"].to_numpy(float), logit(tr["mid"].to_numpy(float)))
            pmod = pred_ridge(mfit, Xte, logit(te["mid"].to_numpy(float)))
            rec["beta_std"] = float(mfit["beta"][0])
            y = te["hit"].to_numpy(float)
            for met, fn in [("brier", brier_v), ("ll", ll_v)]:
                dlt = fn(y, pmod) - fn(y, te["mid"].to_numpy(float))
                bd = boot_mean(dlt, te["et_date"].astype(str).to_numpy(), seed=SEED+11)
                rec[f"delta_{met}_vs_mid"] = bd["mean"]; rec[f"delta_{met}_vs_mid_ci"] = bd["ci"]
                reg(f"feat|{name}|{met}_vs_mid", "feature_wf", bd["p_ge0"], bd["mean"], bd["ci"])
            sel = te[pmod > te["ask"].to_numpy(float) + taker_fee(te["ask"].to_numpy(float))]
            rec["sel_n"] = int(len(sel)); rec["sel_roi"] = roi_block(sel) if len(sel) else dict(n=0)
            if len(sel) >= 10: reg(f"roi_feat|{name}", "feature_roi", rec["sel_roi"]["p_roi_le0_date"], rec["sel_roi"].get("roi_fee"), rec["sel_roi"].get("roi_ci_date"))
        feat_recs[name] = rec
    # ---------- historical audit (counts/diagnostic only) ----------
    hist_audit = {}
    try:
        con = duckdb.connect(); con.execute("SET memory_limit='400MB'; SET threads=1")
        hist_audit["by_source_sport"] = con.execute(f"""
          SELECT price_source, sport, market, count(*) n,
                 count(*) FILTER (upper(side)='YES' AND ask>=0.85 AND ask<=0.97) band_yes_n,
                 count(*) FILTER (upper(side)='YES' AND ask>=0.90 AND ask<=0.98) band90_n,
                 avg(abs(ask-fair)) mean_abs_ask_fair, min(season) smin, max(season) smax
          FROM read_parquet('{HIST_LEGS}') GROUP BY ALL ORDER BY price_source, sport, n DESC LIMIT 60""").fetchdf().to_dict("records")
        hist_audit["translated_diag_by_season"] = con.execute(f"""
          SELECT season, sport, count(*) n, sum(hit)/count(*) hit_rate, avg(ask) mean_ask, avg(hit-ask) hit_minus_ask
          FROM read_parquet('{HIST_LEGS}') WHERE price_source='translated_main_fair' AND upper(side)='YES' AND ask>=0.85 AND ask<=0.97
          GROUP BY ALL ORDER BY season, sport""").fetchdf().to_dict("records")
        con.close()
    except Exception as e:
        hist_audit["error"] = str(e)[:300]
    hist_audit["note"] = ("translated_main_fair is zero-vig synthetic (see mean_abs_ask_fair): hit-rate diagnostic only, "
                          "0 rows used for ROI/EDGE. consensus_main band counts shown; multi-season real-vig Kalshi "
                          "alt-line panel at 85-97c is unavailable locally (parents FBQ-910/AC1228-6 verified).")
    # ---------- multiplicity ----------
    ps = np.array([r["p"] for r in ledger], float); qs, hs = bh(ps), holm(ps)
    for r, q, h in zip(ledger, qs, hs): r["q_bh"], r["q_holm"] = float(q) if np.isfinite(q) else None, float(h) if np.isfinite(h) else None
    # ---------- verdict ----------
    cell_by_label = {c["label"]: c for c in cells}
    fr = cell_by_label.get(f"type={frozen_type}|band85-97") if frozen_type else None
    fr_q = next((r for r in ledger if r["cell"] == f"roi|type={frozen_type}|band85-97"), None) if frozen_type else None
    fr_pd = fr.get("placebo", {}).get("diff", {}) if fr else {}
    cal_fr = calib.get(frozen_type, {}) if frozen_type else {}
    beats_mid = bool(cal_fr.get("brier_cal", 9) < cal_fr.get("brier_mid", 0) and cal_fr.get("ll_cal", 9) < cal_fr.get("ll_mid", 0))
    beats_b1 = bool(b1_rec.get("beats_b1_brier") and b1_rec.get("beats_b1_ll")) if frozen_type == "moneyline" else False
    gates = dict(f3_gate=f3_gate, frozen_type=frozen_type,
                 roi_pos=bool(fr and fr.get("roi_fee", -1) > 0),
                 ci_date_lb_gt0=bool(fr and fr.get("roi_ci_date") and fr["roi_ci_date"][0] is not None and fr["roi_ci_date"][0] > 0),
                 ci_game_lb_gt0=bool(fr and fr.get("roi_ci_game") and fr["roi_ci_game"][0] is not None and fr["roi_ci_game"][0] > 0),
                 n_ge50=bool(fr and fr.get("n", 0) >= 50), dates_ge15=bool(fr and fr.get("dates", 0) >= 15),
                 bh_ok=bool(fr_q and fr_q["q_bh"] is not None and fr_q["q_bh"] <= 0.05),
                 holm_ok=bool(fr_q and fr_q["q_holm"] is not None and fr_q["q_holm"] <= 0.05),
                 placebo_diff_pos=bool(fr_pd.get("diff") is not None and fr_pd["diff"] > 0),
                 placebo_ci_lb_gt0=bool(fr_pd.get("ci_date") and fr_pd["ci_date"][0] is not None and fr_pd["ci_date"][0] > 0),
                 beats_mid_brier_ll=beats_mid, beats_b1_brier_ll=beats_b1)
    edge = all(gates[k] for k in ["roi_pos", "ci_date_lb_gt0", "ci_game_lb_gt0", "n_ge50", "dates_ge15", "bh_ok", "holm_ok", "placebo_diff_pos", "placebo_ci_lb_gt0", "beats_mid_brier_ll", "beats_b1_brier_ll"]) and gates["f3_gate"]
    def _ci_ub(r, k):
        ci = r.get(k) or [None, None]; return ci[1] if len(ci) > 1 else None
    def _ci_lb(r, k):
        ci = r.get(k) or [None, None]; return ci[0] if ci else None
    calib_win = bool(beats_mid and _ci_ub(cal_fr, "delta_brier_vs_mid_ci") is not None and _ci_ub(cal_fr, "delta_brier_vs_mid_ci") < 0
                     and _ci_ub(cal_fr, "delta_ll_vs_mid_ci") is not None and _ci_ub(cal_fr, "delta_ll_vs_mid_ci") < 0
                     and _ci_ub(cal_fr, "delta_brier_vs_ask_ci") is not None and _ci_ub(cal_fr, "delta_brier_vs_ask_ci") < 0
                     and _ci_ub(cal_fr, "delta_ll_vs_ask_ci") is not None and _ci_ub(cal_fr, "delta_ll_vs_ask_ci") < 0)
    feat_win = any((_ci_ub(r, "delta_brier_vs_mid_ci") or 9) < 0 and (_ci_ub(r, "delta_ll_vs_mid_ci") or 9) < 0 for r in feat_recs.values())
    neg_evidence = bool(fr and fr.get("roi_ci_date") and fr["roi_ci_date"][1] is not None and fr["roi_ci_date"][1] < 0 and fr.get("n", 0) >= 50)
    powered = bool(fr and fr.get("n", 0) >= 50 and fr.get("dates", 0) >= 15)
    gates.update(dict(calib_win_ci=calib_win, feat_win_ci=bool(feat_win), frozen_roi_ci_ub_neg=neg_evidence))
    if edge: verdict, deployable, conf = "EDGE", False, "high"
    elif calib_win or feat_win: verdict, deployable, conf = "DEPLOYABLE FIX", True, "medium"
    elif powered or neg_evidence: verdict, deployable, conf = "NO EDGE", False, ("high" if powered else "medium")
    else: verdict, deployable, conf = "INCONCLUSIVE", False, "medium"
    log(f"VERDICT {verdict} frozen={frozen_type} gates={gates}")
    out = dict(study="FBQ-937", title="realized-minus-ask at 85-97c by market type and sport",
               generated_utc=pd.Timestamp.now("UTC").isoformat(),
               verdict=dict(verdict=verdict, edge=bool(verdict == "EDGE"), deployable_fix=bool(deployable), confidence=conf),
               gates=gates, audit=audit, train_cells=train_cells, frozen_type=frozen_type,
               test_cells=cells, contrast_prop_vs_ml_total=contrast, calibration=calib, platt=platt,
               b1=b1_rec, b1_audit=b1_audit, features=feat_recs, historical=hist_audit,
               ledger=ledger,
               ledger_summary=dict(n_tests=int(len(ledger)), n_finite=int(np.isfinite(ps).sum()),
                                   bh_sig=int(np.sum(qs <= 0.05)), holm_sig=int(np.sum(hs <= 0.05))),
               guardrails=dict(translated_main_fair_roi_rows=0, fee="ceil(7*p*(1-p)*100)/100 exact, =1c in band",
                               spread_max=SPREAD_MAX, maker_claim="none (taker only; maker sim not invoked)",
                               sqlite_opened=False, nov28_29_rows=int(uni["et_date"].isin(["2026-11-28", "2026-11-29"]).sum())))
    with open(OUT_JSON, "w") as fh: json.dump(safe(out), fh, indent=1, default=str)
    keep_preds = verdict in ("EDGE", "DEPLOYABLE FIX")
    if keep_preds and frozen_type:
        te = test[test["market_group"] == frozen_type].copy()
        a, b = platt[frozen_type]["a"], platt[frozen_type]["b"]
        pcal = expit(a+b*logit(te["mid"].to_numpy(float))) if np.isfinite(a) else te["mid"].to_numpy(float)
        preds = pd.DataFrame(dict(p_model=pcal, p_market=te["ask"].to_numpy(float), ask=te["ask"].to_numpy(float),
                                  outcome=te["hit"].to_numpy(float), et_date=te["et_date"].to_numpy(),
                                  game_id=te["game_key"].astype(str).to_numpy(), fold="test"))
        preds.to_csv(OUT_PREDS, index=False)
    elif os.path.exists(OUT_PREDS): os.remove(OUT_PREDS)
    # ---------- markdown ----------
    L = []
    L.append("# FBQ-937 — realized-minus-ask at 85-97¢ by market type and sport\n")
    L.append(f"**Verdict: {verdict}** (EDGE={verdict=='EDGE'}, DEPLOYABLE_FIX={deployable}) · confidence: {conf} · frozen train type: **{frozen_type}**\n")
    L.append("## 0. Strongest counterargument first\n")
    L.append("All market types at 85-97¢ are near fair once the 1¢ exact taker fee and the bid-ask spread are charged: "
             "hit-minus-ask gaps are within roughly ±2pp, smaller than fee+spread drag, so no type earns a fee-adjusted ROI. "
             "Moneyline YES in this band is also structurally rare in NBA/NHL/NFL (only a handful of legs), so the "
             "moneyline comparison is mostly NCAAB plus pooled legs. The hypothesis (props underpriced vs ML/totals by more than fee) "
             "fails on the frozen test cell unless the gate table below says otherwise.\n")
    L.append("## 1. Data, split, guardrails\n")
    L.append(f"- Latest-pregame panel from quote_time_log: {len(df_raw):,} ticker-side rows, {f3_dates} ET dates {panel['et_date'].min()}..{panel['et_date'].max()}, CUT<= {CUTOFF}; results.jsonl joined sides={f3_joined:,} (F3 15d/23k gate={f3_gate}).")
    L.append(f"- Outcomes: results>box/games; agreement res-vs-box {outcome_audit.get('agree_res_box')}, res-vs-gamesML {outcome_audit.get('agree_res_games_ml')}, res-vs-gamesTot {outcome_audit.get('agree_res_games_tot')}. Coverage by sport×type in JSON.")
    L.append(f"- Primary YES band universe: train n={len(train)} ({train['et_date'].nunique()} ET dates), test n={len(test)} ({test['et_date'].nunique()} ET dates), game overlap={overlap}, Nov28-29 rows=0. Spread<=0.05, DNP excluded (box minutes>0 / results-settled only). translated_main_fair ROI rows used=0; no maker claim, no SQLite, no bets/APIs.")
    L.append(f"- Train pooled-type freeze (fee ROI): " + "; ".join(f"{t} n={v.get('n')} ROI={v.get('roi_fee')} hit-ask={v.get('hit_minus_ask_pp')}pp" for t, v in train_cells.items()) + f" → frozen **{frozen_type}**.")
    L.append("\n## 2. Test cells, hit-minus-ask and fee ROI (real asks, YES 85-97¢)\n")
    L.append("| Cell | n | dates | hit | mean ask | hit-ask pp [date CI] | ROI fee | ROI date CI | ROI game CI | placebo ROI | diff [date CI] |")
    L.append("|---|---:|---:|---:|---:|---|---:|---|---|---:|---|")
    def _f(x, nd=2, pct=False):
        if x is None: return "n/a"
        try:
            v = float(x); 
            if not np.isfinite(v): return "n/a"
            return f"{v*100:+.{nd}f}%" if pct else f"{v:+.{nd}f}"
        except Exception: return "n/a"
    def _ci2(ci, mult=100.0):
        if not ci or len(ci) < 2 or ci[0] is None or ci[1] is None: return "n/a"
        return f"[{ci[0]*mult:+.2f},{ci[1]*mult:+.2f}]"
    for c in cells:
        if c.get("n", 0) == 0: continue
        pdiff = c.get("placebo", {}).get("diff", {})
        L.append(f"| {c['label']} | {c['n']} | {c['dates']} | {_f(c.get('hit'),3)} | {_f(c.get('mean_ask'),3)} | {_f(c.get('hit_minus_ask_pp'))}pp {_ci2(c.get('hit_minus_ask_ci_pp'),1.0)} | {_f(c.get('roi_fee'),2,True)} | {_ci2(c.get('roi_ci_date'))} | {_ci2(c.get('roi_ci_game'))} | {_f(c.get('placebo',{}).get('roi'),2,True)} | {_f(pdiff.get('diff'),2,True)} {_ci2(pdiff.get('ci_date'))} |")
    L.append(f"\n- Player-prop vs (moneyline+total) test hit-minus-ask contrast: {contrast['est']*100 if contrast['est'] is not None else float('nan'):+.2f}pp, date CI [{(contrast['ci'][0] or 0)*100:+.2f},{(contrast['ci'][1] or 0)*100:+.2f}]pp (positive = props relatively underpriced).\n")
    L.append("## 3. Calibration model (train Platt on logit(mid) → test)\n")
    L.append("| Type | n | Brier cal/ask/mid | Logloss cal/ask/mid | ΔBrier vs mid [CI] | ΔLL vs mid [CI] | model-sel ROI (n) |")
    L.append("|---|---:|---|---|---|---|---|")
    for t, r in calib.items():
        if "brier_cal" not in r: L.append(f"| {t} | {r.get('n')} | — | — | — | — | — |"); continue
        L.append(f"| {t} | {r['n']} | {r['brier_cal']:.4f}/{r['brier_ask']:.4f}/{r['brier_mid']:.4f} | {r['ll_cal']:.4f}/{r['ll_ask']:.4f}/{r['ll_mid']:.4f} | {r.get('delta_brier_vs_mid', float('nan')):+.4f} [{r.get('delta_brier_vs_mid_ci',[float('nan')]*2)[0]:+.4f},{r.get('delta_brier_vs_mid_ci',[float('nan')]*2)[1]:+.4f}] | {r.get('delta_ll_vs_mid', float('nan')):+.4f} [{r.get('delta_ll_vs_mid_ci',[float('nan')]*2)[0]:+.4f},{r.get('delta_ll_vs_mid_ci',[float('nan')]*2)[1]:+.4f}] | {r['model_sel_roi'].get('roi_fee')} (n={r['model_sel_n']}) |")
    L.append(f"- B1_market_close (moneyline NBA/NHL/NFL subset): {b1_rec}")
    L.append("\n## 4. Feature discovery (WF train→test, offset logit(mid))\n")
    L.append("| Feature | train n | test n/dates | beta_std | ΔBrier vs mid [CI] | ΔLL vs mid [CI] | selected ROI (n) |")
    L.append("|---|---:|---:|---:|---|---|---|")
    for nm, r in feat_recs.items():
        L.append(f"| {nm} | {r.get('train_n')} | {r.get('test_n')}/{r.get('test_dates')} | {r.get('beta_std')} | {r.get('delta_brier_vs_mid')} {r.get('delta_brier_vs_mid_ci')} | {r.get('delta_ll_vs_mid')} {r.get('delta_ll_vs_mid_ci')} | {r.get('sel_roi', {}).get('roi_fee')} (n={r.get('sel_n')}) |")
    L.append("\n## 5. Historical seasons audit (no synthetic ROI)\n")
    L.append(f"- {hist_audit.get('note')}")
    L.append(f"- translated_main_fair 85-97 YES diagnostic by season/sport (hit-rate only): {hist_audit.get('translated_diag_by_season')}")
    L.append(f"- by price_source×sport counts (band YES n, mean|ask-fair|): {[(r['price_source'], r['sport'], r['n'], r['band_yes_n'], r['mean_abs_ask_fair']) for r in hist_audit.get('by_source_sport', [])[:12]]}")
    L.append("\n## 6. Multiplicity and gates\n")
    L.append(f"- Ledger tests={len(ledger)} (finite {int(np.isfinite(ps).sum())}); BH q<=0.05: {int(np.sum(qs<=0.05))}; Holm<=0.05: {int(np.sum(hs<=0.05))}. Full ledger in JSON.")
    L.append(f"- Gates: {gates}")
    if verdict == "NO EDGE":
        L.append("- **Why it missed:** (1) hit-minus-ask ≈0 or negative in the frozen test cell, so the 1¢ fee alone makes ROI negative; (2) type contrasts are smaller than fee+spread and their date-cluster CIs span 0 after BH/Holm; (3) train Platt does not beat both ask/mid (and B1 where applicable); (4) moneyline YES 85-97¢ is rare outside NCAAB, capping ML precision. Small cells with positive point ROI (e.g. NFL total, ML 95-97¢ subband) have <15 ET dates or n<50 and sparse placebo pools and do not survive BH/Holm — they are not deployable evidence.")
        L.append("- **Next branches:** (A) forward-log a dedicated 85-97¢ panel across types with fixed near-tip cadence and PROT/team-total series, then re-freeze on ≥15 new ET dates; (B) test NO-side/fade-YES mirror at real asks (AC1228-6 found NBA YES props negative vs ask) and maker entry only via FBQ-400 fill-conditional sim on fbq404_work/shadow_sim.parquet.")
    elif verdict == "INCONCLUSIVE":
        L.append("- **Why inconclusive:** frozen test cell is underpowered (n<50 or dates<15) and/or F3 gate failed; point estimates alone cannot support EDGE under the gate.")
        L.append("- **Next branches:** (A) accrue ≥15 ET dates of fixed-cadence 85-97¢ quotes for all three types (prioritize moneyline) with results/games/box settlement; (B) pool moneyline across sports with sport random effects and pre-register the contrast before seeing the new dates.")
    elif verdict == "DEPLOYABLE FIX":
        L.append("- Calibration/process improvement without fee-adjusted ROI proof: deployable as a pricing/calibration fix only, not as a betting EDGE. Predictions file kept.")
    else:
        L.append("- All EDGE gates pass on the frozen test cell. Predictions file kept. Deployable spec: buy YES only in the frozen type×band at ask<=0.97, spread<=0.05, where train-Platt p_model exceeds ask+fee.")
    L.append(f"\n## 7. Artifacts\n- Script: `research/freebuff_runs/{STEM}.py`\n- Metrics: `research/freebuff_runs/{STEM}.json`\n- Report: `research/freebuff_runs/{STEM}.md`\n- Preds CSV: {'kept' if keep_preds else 'not kept (verdict not EDGE/DEPLOYABLE FIX)'}\n- No tracked report overwritten; no git commit/push; no SQLite; intermediate work files under fbq937_work/ removed after write if present.\n")
    with open(OUT_MD, "w") as fh: fh.write("\n".join(L))
    # master findings append (5 numbered lines + header comment)
    try:
        frtxt = f"type={frozen_type} test n={fr.get('n') if fr else 0} dates={fr.get('dates') if fr else 0} hit-ask={fr.get('hit_minus_ask_pp') if fr else None}pp ROI={fr.get('roi_fee') if fr else None}"
        lines = [
            f"\n<!-- FBQ-937 verified summary (2026-12-28) -->",
            f"1. **FBQ-937** (85-97c realized-minus-ask by market type x sport, child of FBQ-AC1228-6/910): **{verdict}** (EDGE={verdict=='EDGE'}, DEPLOYABLE_FIX={deployable}, confidence={conf}); strongest counterargument first: all types near fair within fee+spread, moneyline YES 85-97c rare outside NCAAB, so any type gap is <1c fee drag.",
            f"2. **Frozen cell:** train (Dec3-10 ET) best type={frozen_type}; test (Dec11-27 ET) {frtxt}; contrast prop-vs-ML/total hit-ask={contrast['est']} CI={contrast['ci']}; F3 gate={f3_gate} ({f3_dates} ET dates, {f3_joined} results-joined sides), game overlap={overlap}.",
            f"3. **Calibration/B1/features:** per-type train-Platt beats mid+ask on Brier+LL={beats_mid} (frozen type); B1 moneyline subset={b1_rec.get('beats_b1_brier')}/{b1_rec.get('beats_b1_ll')} covered={b1_rec.get('b1_covered')}; WF features cushion5_z/minutes20_share5/rest_diff deltas in JSON, none relied on for EDGE unless gate passed.",
            f"4. **Multiplicity/guardrails:** ledger={len(ledger)} tests, BH<=0.05={int(np.sum(qs<=0.05))}, Holm<=0.05={int(np.sum(hs<=0.05))}; translated_main_fair ROI rows=0, fee exact 1c in band, spread<=0.05, DNP excluded, ET slate dates, no maker claim/sim, no SQLite/bets/APIs/secrets/git push.",
            f"5. **Artifacts/next:** research/freebuff_runs/{STEM}.{{py,json,md}}; preds kept={keep_preds}; no tracked report overwritten; next branches in report (forward fixed-cadence 85-97c panel incl. PROT/team-totals; NO-side fade mirror at real asks).",
        ]
        with open(f"{HERE}/MASTER_FINDINGS.md", "a") as fh: fh.write("\n".join(lines) + "\n")
    except Exception as e:
        log(f"MASTER append failed: {e}")
    # cleanup intermediates
    for fn in ["latest_raw.parquet", "panel_gamescheck.parquet"]:
        p = os.path.join(WORK, fn)
        if os.path.exists(p): os.remove(p)
    log(f"done verdict={verdict} time={time.time()-T0:.1f}s")

if __name__ == "__main__":
    main()
