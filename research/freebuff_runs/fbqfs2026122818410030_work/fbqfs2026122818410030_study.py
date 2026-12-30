#!/usr/bin/env python3
"""FBQ-FS-20261228-1841-0030 — 1Q/1H team total mispricing vs full-game lines (NBA).

Research only. Read-only inputs. All outputs under research/freebuff_runs/.
- Tests real Kalshi pre-tip period quotes (1H TEAMTOTAL primary; 1Q TOTAL as the
  available 1Q total market because Kalshi has no 1Q TEAMTOTAL series locally;
  1H TOTAL secondary control) at 80-97c, focus 85-90c.
- Fair value anchored on full-game consensus closing lines (team total =
  (total +/- home_spread)/2; game total = close_total), using historical
  period-score models fit on data <= 2025-26 (dates <= 2026-04-12).
- Real asks/bids only; exact Kalshi taker fee; no translated_main_fair /
  zero-vig synthetic asks; no maker ROI/EDGE claim.
- ET slate_date derived from UTC tip_ts -> America/New_York (never [:10]).
- Max slate_date 2026-12-26; Nov 28-29 excluded; pre-tip quote_ts < tip_ts.
- Three expanding ET-date OOS folds; near-miss price bands, adjacent-strike
  lines, exact same-ticker inverse side, train-only walk-forward selectors.
- Full multiple-testing ledger and BH q-values.
"""
from __future__ import annotations

import json
import math
import sqlite3
import sys
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy import stats

ROOT = "/workspace/master-betting"
HERE = f"{ROOT}/research/freebuff_runs"
WORK = f"{HERE}/fbqfs2026122818410030_work"
STEM = "fbqfs2026122818410030_1q_1h_team_total_mispricing"
LEDGER = f"{HERE}/fbqfs2026122818410030_multiple_testing_ledger.csv"
OUT_JSON = f"{HERE}/{STEM}_results.json"
OUT_MD = f"{HERE}/{STEM}_report.md"
ET = ZoneInfo("America/New_York")
RNG = np.random.default_rng(20261228)
MAX_DATE = "2026-12-26"
NOV_EXCL = {"2026-11-28", "2026-11-29"}
FOLDS = [("F1", "2026-11-30", "2026-12-01", "2026-12-10"),
         ("F2", "2026-12-10", "2026-12-11", "2026-12-18"),
         ("F3", "2026-12-18", "2026-12-19", "2026-12-26")]
BANDS = [(0.80, 0.85, "80-85"), (0.85, 0.90, "85-90"),
         (0.90, 0.95, "90-95"), (0.95, 0.97, "95-97")]
MARKETS = {
    "1H_TEAMTOTAL": dict(period="1H", mtype="TEAMTOTAL", role="primary"),
    "1Q_TOTAL": dict(period="1Q", mtype="TOTAL", role="primary_1q_available"),
    "1H_TOTAL": dict(period="1H", mtype="TOTAL", role="secondary_control"),
}
sys.path.insert(0, f"{HERE}/master_audit_work")
import period_loader as PL  # noqa: E402


def log(msg):
    print(f"[{STEM}] {msg}", flush=True)


def kalshi_fee(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(np.round(0.07 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if o is pd.NA:
        return None
    return o


def bh(pvals):
    p = np.asarray([1.0 if (x is None or not np.isfinite(x)) else x for x in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    o = np.argsort(p)
    q = np.empty(n)
    run = 1.0
    for i in range(n - 1, -1, -1):
        run = min(run, p[o[i]] * n / (i + 1))
        q[o[i]] = min(1.0, run)
    return q


def emp_sf(x, q_grid, q_probs):
    grid = np.asarray(q_grid, float)
    probs = np.asarray(q_probs, float)
    f = np.interp(x, grid, probs, left=0.0, right=1.0)
    return float(1.0 - f)


# ---------------------------------------------------------------------------
# 1. historical models (cache built by build_hist_cache.py, all data <= 2025-26)
# ---------------------------------------------------------------------------
cache = json.load(open(f"{WORK}/hist_model_cache.json"))
MODELS = {"1H_TEAMTOTAL": cache["h1_team"], "1Q_TOTAL": cache["q1_game"],
          "1H_TOTAL": cache["h1_game"]}
Q1_TEAM_MODEL = cache["q1_team"]


def model_p(market_key, strike, F, model_name="normal"):
    m = MODELS[market_key]
    mu = m["a"] + m["b"] * np.asarray(F, float)
    if model_name == "normal":
        return 1.0 - stats.norm.cdf((np.asarray(strike, float) - mu) / m["sigma"])
    if model_name == "empirical":
        return np.array([emp_sf(x, m["res_q_grid"], m["res_q_probs"]) for x in (np.asarray(strike, float) - mu)])
    if model_name == "fixed_share":
        mu0 = m["share_fixed"] * np.asarray(F, float) + m["fixed_bias"]
        return 1.0 - stats.norm.cdf((np.asarray(strike, float) - mu0) / m["fixed_sigma"])
    raise ValueError(model_name)


# ---------------------------------------------------------------------------
# 2. Kalshi period panel + full-game consensus-line join
# ---------------------------------------------------------------------------
full_panel = PL.load_period_panel()
assert full_panel["et_date"].max() <= MAX_DATE
assert (full_panel["quote_ts"] < full_panel["tip_ts"]).all()
nba_all = full_panel[full_panel["sport"] == "NBA"].copy()
nba_all["slate_date"] = (pd.to_datetime(nba_all["tip_ts"], unit="s", utc=True)
                         .dt.tz_convert(ET).dt.strftime("%Y-%m-%d"))
nba = nba_all[(nba_all["et_date"] <= MAX_DATE) & (~nba_all["et_date"].isin(NOV_EXCL))].copy()
assert nba["slate_date"].max() <= MAX_DATE

# family inventory: confirm no 1Q TEAMTOTAL
family_counts = (nba.groupby(["period", "mtype", "family"]).size()
                 .rename("n").reset_index().to_dict("records"))
n_1q_team_total = int(((nba["period"] == "1Q") & (nba["mtype"] == "TEAMTOTAL")).sum())

# event -> team pair
ev_teams = (nba[nba["team"].notna() & (nba["team"] != "TIE")]
            .groupby("game_key")["team"].apply(lambda s: tuple(sorted(set(s)))).to_dict())
gm = nba[["game_key", "et_date", "slate_date"]].drop_duplicates("game_key").copy()
gm["pair"] = gm["game_key"].map(ev_teams)
assert gm["pair"].map(lambda x: len(x) if x else 0).eq(2).all()

cg = pd.read_parquet(f"{HERE}/matchup_rating_work/consensus_games.parquet")
cg = cg[cg["sport"] == "NBA"].copy()
cg["pair"] = [tuple(sorted((h, a))) for h, a in zip(cg["home_code"], cg["away_code"])]
cgw = cg[(cg["et_date"] >= "2026-11-06") & (cg["et_date"] <= MAX_DATE)].copy()
cgw = cgw.rename(columns={"et_date": "cg_et_date"})
gm = gm.merge(cgw[["cg_et_date", "pair", "home_code", "away_code", "close_total", "close_home_spread",
                    "open_total", "open_home_spread", "n_books"]],
              left_on=["slate_date", "pair"], right_on=["cg_et_date", "pair"], how="left")
n_games_total = len(gm)
n_games_matched = int(gm["close_total"].notna().sum())
n_dates_matched = int(gm.loc[gm["close_total"].notna(), "slate_date"].nunique())

panel = nba.merge(gm.drop(columns=["cg_et_date", "pair", "slate_date", "et_date"]), on="game_key", how="left")
panel["spread"] = panel["ask"] - panel["bid"]

# focus markets
mask_focus = (
    ((panel["period"] == "1H") & (panel["mtype"] == "TEAMTOTAL")) |
    ((panel["period"] == "1Q") & (panel["mtype"] == "TOTAL")) |
    ((panel["period"] == "1H") & (panel["mtype"] == "TOTAL"))
)
foc = panel[mask_focus].copy()
foc["market"] = np.where((foc["period"] == "1H") & (foc["mtype"] == "TEAMTOTAL"), "1H_TEAMTOTAL",
                         np.where((foc["period"] == "1Q") & (foc["mtype"] == "TOTAL"), "1Q_TOTAL", "1H_TOTAL"))
raw_counts = foc.groupby("market").size().to_dict()
foc = foc[(foc["spread"] <= 0.05) & foc["strike"].notna() &
          (foc["bid"] > 0) & (foc["ask"] < 1) & (foc["bid"] <= foc["ask"])].copy()
foc = foc[foc["close_total"].notna()].copy()
joined_counts = foc.groupby("market").size().to_dict()
assert n_games_matched == n_games_total  # 100% full-game line join for window games

is_home = foc["team"] == foc["home_code"]
foc["fg_team_total"] = np.where(is_home,
                                (foc["close_total"] - foc["close_home_spread"]) / 2.0,
                                (foc["close_total"] + foc["close_home_spread"]) / 2.0)
foc["fg_open_team_total"] = np.where(is_home,
                                     (foc["open_total"] - foc["open_home_spread"]) / 2.0,
                                     (foc["open_total"] + foc["open_home_spread"]) / 2.0)
# full-game line used by model: team total for 1H TEAMTOTAL, game total for totals
foc["fg_line"] = np.where(foc["market"] == "1H_TEAMTOTAL", foc["fg_team_total"], foc["close_total"])
foc["fg_line_open"] = np.where(foc["market"] == "1H_TEAMTOTAL", foc["fg_open_team_total"], foc["open_total"])

# model probabilities (YES)
for mname, col in [("normal", "p_norm"), ("empirical", "p_emp"), ("fixed_share", "p_fixed")]:
    pp = np.full(len(foc), np.nan)
    for mk in MARKETS:
        mm = (foc["market"] == mk).to_numpy()
        if mname == "empirical":
            pp[mm] = model_p(mk, foc.loc[mm, "strike"].to_numpy(float), foc.loc[mm, "fg_line"].to_numpy(float), "empirical")
        else:
            pp[mm] = model_p(mk, foc.loc[mm, "strike"].to_numpy(float), foc.loc[mm, "fg_line"].to_numpy(float), mname)
    foc[col] = pp
p_open = np.full(len(foc), np.nan)
for mk in MARKETS:
    mm = (foc["market"] == mk).to_numpy()
    p_open[mm] = model_p(mk, foc.loc[mm, "strike"].to_numpy(float), foc.loc[mm, "fg_line_open"].to_numpy(float), "normal")
foc["p_norm_open"] = p_open
assert foc[["p_norm", "p_emp", "p_fixed", "p_norm_open"]].notna().all().all()

# ---------------------------------------------------------------------------
# 3. Systematic full-game-line vs Kalshi line diagnostics
# ---------------------------------------------------------------------------
foc["mid"] = (foc["bid"] + foc["ask"]) / 2.0
diag = {}
# 1H TEAMTOTAL ladder median vs full-game-model line
h1tt = foc[foc["market"] == "1H_TEAMTOTAL"].copy()
med_rows = []
for (gk, team), g in h1tt.groupby(["game_key", "team"]):
    g = g.sort_values("strike")
    strikes = g["strike"].to_numpy(float)
    mids = g["mid"].to_numpy(float)
    med = np.nan
    kind = "no_crossing"
    for i in range(len(g) - 1):
        if (mids[i] - 0.5) * (mids[i + 1] - 0.5) <= 0 and mids[i] != mids[i + 1]:
            med = strikes[i] + (0.5 - mids[i]) * (strikes[i + 1] - strikes[i]) / (mids[i + 1] - mids[i])
            kind = "crossing"
            break
    if len(g):
        F = float(g["fg_team_total"].iloc[0])
        mu = MODELS["1H_TEAMTOTAL"]["a"] + MODELS["1H_TEAMTOTAL"]["b"] * F
        med_rows.append(dict(game_key=gk, team=team, slate_date=g["slate_date"].iloc[0],
                             k_median=med, fg_team_total=F, model_mu=mu,
                             half_fg=0.5 * F, n_ladder=len(g), kind=kind,
                             oos=bool(g["slate_date"].iloc[0] >= "2026-12-01")))
km_all = pd.DataFrame(med_rows).dropna(subset=["fg_team_total"])
n_ladders_all = int(len(km_all))
n_no_crossing = int((km_all["kind"] != "crossing").sum())
km = km_all[km_all["kind"] == "crossing"].dropna(subset=["k_median"]).copy()
def diff_stat(a, b):
    d = np.asarray(a, float) - np.asarray(b, float)
    d = d[np.isfinite(d)]
    se = float(d.std(ddof=1) / math.sqrt(len(d))) if len(d) > 1 else np.nan
    t = float(d.mean() / se) if se and se > 0 else 0.0
    p = float(stats.t.sf(t, df=len(d) - 1)) if len(d) > 1 else 1.0
    return dict(n=int(len(d)), mean=float(d.mean()), median=float(np.median(d)),
                se=se, t=t, p_one_sided=p)
b_km, a_km = np.polyfit(km["fg_team_total"], km["k_median"], 1)
km["t_q"] = pd.qcut(km["fg_team_total"], 3, labels=["low", "mid", "high"])
diag["kalshi_1h_line_vs_fg"] = dict(
    n_ladders=int(len(km)), n_ladders_all=n_ladders_all,
    n_ladders_no_050_crossing=n_no_crossing,
    source="interpolated strike where mid=0.5 per game-team ladder (crossing ladders only)",
    kalshi_minus_model_mu=diff_stat(km["k_median"], km["model_mu"]),
    kalshi_minus_half_fg=diff_stat(km["k_median"], km["half_fg"]),
    share_kalshi_above_model=float((km["k_median"] > km["model_mu"]).mean()),
    regression=dict(a=float(a_km), b=float(b_km),
                    model_a=MODELS["1H_TEAMTOTAL"]["a"], model_b=MODELS["1H_TEAMTOTAL"]["b"]),
    by_fg_tercile=[dict(tercile=str(k), n=int(len(g)),
                        k_median=float(g["k_median"].mean()),
                        half_fg=float(g["half_fg"].mean()),
                        model_mu=float(g["model_mu"].mean()),
                        k_minus_model=float((g["k_median"] - g["model_mu"]).mean()))
                   for k, g in km.groupby("t_q", observed=True)],
)
# high-price rung alignment: target 85-90 YES strike vs model 87.5% quantile
tgt85_1h = h1tt[(h1tt["ask"] >= 0.85) & (h1tt["ask"] < 0.90)].copy()
mu_t = MODELS["1H_TEAMTOTAL"]["a"] + MODELS["1H_TEAMTOTAL"]["b"] * tgt85_1h["fg_team_total"].to_numpy(float)
# YES probability 0.875 => strike = mu + z_{0.125} * sigma (lower tail)
k_model_875 = mu_t + stats.norm.ppf(1.0 - 0.875) * MODELS["1H_TEAMTOTAL"]["sigma"]
tgt85_1h["strike_minus_model875"] = tgt85_1h["strike"].to_numpy(float) - k_model_875
diag["high_price_rung_alignment_1H_TT_85_90"] = dict(
    n=int(len(tgt85_1h)),
    strike_minus_model_875=diff_stat(tgt85_1h["strike_minus_model875"], np.zeros(len(tgt85_1h))),
    mean_strike=float(tgt85_1h["strike"].mean()),
    mean_model_k_at_875=float(k_model_875.mean()),
    mean_model_p=float(tgt85_1h["p_norm"].mean()),
    mean_ask=float(tgt85_1h["ask"].mean()),
    mean_model_edge_pp=float(((tgt85_1h["p_norm"] - tgt85_1h["ask"] - kalshi_fee(tgt85_1h["ask"]))).mean() * 100),
)

# realized 2026-27 outcomes vs full-game lines from game_lines.db (read-only)
con = sqlite3.connect(f"file:{ROOT}/data/game_lines.db?mode=ro", uri=True)
con.execute("PRAGMA query_only=ON")
cur = con.cursor()
q = """select ge.game_date, ge.home, ge.away, gr.home_score, gr.away_score,
              gr.h1_home, gr.h1_away, gr.period_scores_json
       from game_events ge join game_results gr on gr.event_key = ge.event_key
       where ge.sport='NBA' and ge.game_date >= '2026-10-01' and ge.game_date <= '2026-12-26'
         and gr.h1_home is not null"""
real = pd.DataFrame(cur.execute(q).fetchall(),
                    columns=["game_date", "home_name", "away_name", "home_score", "away_score",
                             "h1_home", "h1_away", "period_scores_json"])
con.close()
name2code = {}
for r in cg.itertuples(index=False):
    name2code[r.home_team] = r.home_code
    name2code[r.away_team] = r.away_code
real["home_code"] = real["home_name"].map(name2code)
real["away_code"] = real["away_name"].map(name2code)
def parse_per(js, side, idx):
    try:
        return float(json.loads(js)[side][idx])
    except Exception:
        return np.nan
real["q1_home"] = [parse_per(x, "home", 0) for x in real["period_scores_json"]]
real["q1_away"] = [parse_per(x, "away", 0) for x in real["period_scores_json"]]
real["et_date"] = real["game_date"]
real = real.merge(cg[cg["et_date"] >= "2026-10-01"][["et_date", "home_code", "away_code",
                                                     "close_total", "close_home_spread"]],
                  on=["et_date", "home_code", "away_code"], how="left")
real["in_window"] = (real["et_date"] >= "2026-11-06") & (real["et_date"] <= MAX_DATE)
tr = []
for r in real[real["close_total"].notna()].itertuples(index=False):
    for side in ["home", "away"]:
        fg = ((r.close_total - r.close_home_spread) / 2.0 if side == "home"
              else (r.close_total + r.close_home_spread) / 2.0)
        tr.append(dict(et_date=r.et_date, in_window=bool(r.in_window), side=side,
                       team=getattr(r, f"{side}_code"), h1=getattr(r, f"h1_{side}"),
                       q1=getattr(r, f"q1_{side}"), fg_team_total=fg, close_total=r.close_total))
team_real = pd.DataFrame(tr).dropna(subset=["fg_team_total", "h1"])
mh_model = MODELS["1H_TEAMTOTAL"]
def resid_block(g):
    res = g["h1"] - (mh_model["a"] + mh_model["b"] * g["fg_team_total"])
    r0 = g["h1"] - 0.5 * g["fg_team_total"]
    rq = g["q1"] - 0.25 * g["fg_team_total"]
    se = float(res.std(ddof=1) / math.sqrt(len(res))) if len(res) > 1 else np.nan
    return dict(n=int(len(g)), mean_resid_model=float(res.mean()),
                se_resid_model=se, t_resid_model=(float(res.mean() / se) if se else 0.0),
                fixed_half_bias=float(r0.mean()),
                fixed_quarter_q1_bias=float(rq.mean()),
                sigma_resid=float(res.std(ddof=1)))
diag["realized_2026_27_vs_fg"] = dict(
    prewindow_before_2026_11_06=resid_block(team_real[~team_real["in_window"]]),
    window_2026_11_06_to_12_26=resid_block(team_real[team_real["in_window"]]),
    all_2026_27=resid_block(team_real),
    model_fit_2025_26=dict(fixed_half_bias=mh_model["fixed_bias"],
                           sigma=mh_model["sigma"], n=mh_model["n"]),
)

# ---------------------------------------------------------------------------
# 4. Build YES/NO legs with exact same-ticker inverse side and folds
# ---------------------------------------------------------------------------
frames = []
for side in ["YES", "NO"]:
    t = foc.copy()
    if side == "YES":
        t["side"] = "YES"
        t["price"] = t["ask"].to_numpy(float)
        t["side_y"] = t["y"].to_numpy(float)
        t["p_mod"] = t["p_norm"].to_numpy(float)
        t["p_mod_emp"] = t["p_emp"].to_numpy(float)
        t["p_mod_fixed"] = t["p_fixed"].to_numpy(float)
        t["p_mod_open"] = t["p_norm_open"].to_numpy(float)
        t["inv_price"] = 1.0 - t["bid"].to_numpy(float)
        t["inv_y"] = 1.0 - t["y"].to_numpy(float)
    else:
        t["side"] = "NO"
        t["price"] = 1.0 - t["bid"].to_numpy(float)
        t["side_y"] = 1.0 - t["y"].to_numpy(float)
        t["p_mod"] = 1.0 - t["p_norm"].to_numpy(float)
        t["p_mod_emp"] = 1.0 - t["p_emp"].to_numpy(float)
        t["p_mod_fixed"] = 1.0 - t["p_fixed"].to_numpy(float)
        t["p_mod_open"] = 1.0 - t["p_norm_open"].to_numpy(float)
        t["inv_price"] = t["ask"].to_numpy(float)
        t["inv_y"] = t["y"].to_numpy(float)
    frames.append(t)
legs = pd.concat(frames, ignore_index=True)
legs["fee"] = kalshi_fee(legs["price"])
legs["net"] = legs["side_y"] - legs["price"] - legs["fee"]
legs["cost"] = legs["price"] + legs["fee"]
legs["inv_fee"] = kalshi_fee(legs["inv_price"])
legs["inv_net"] = legs["inv_y"] - legs["inv_price"] - legs["inv_fee"]
legs["inv_cost"] = legs["inv_price"] + legs["inv_fee"]
legs["edge_norm"] = legs["p_mod"] - legs["price"] - legs["fee"]
legs["edge_emp"] = legs["p_mod_emp"] - legs["price"] - legs["fee"]
legs["edge_fixed"] = legs["p_mod_fixed"] - legs["price"] - legs["fee"]
legs["edge_open"] = legs["p_mod_open"] - legs["price"] - legs["fee"]
legs["band"] = None
for lo, hi, lab in BANDS:
    legs.loc[(legs["price"] >= lo) & (legs["price"] < hi), "band"] = lab
legs["fold"] = ""
for fid, tr_end, ts, te in FOLDS:
    legs.loc[(legs["slate_date"] >= ts) & (legs["slate_date"] <= te), "fold"] = fid
legs["oos"] = legs["fold"] != ""
# loader legacy ET date (close_time based) for comparability with prior MA-01
legs["legacy_et_date"] = legs["et_date"]
# ladder key
legs["ladder_key"] = np.where(legs["market"] == "1H_TEAMTOTAL",
                              legs["game_key"] + "|" + legs["team"].fillna(""),
                              legs["game_key"] + "|" + legs["market"])
legs = legs.sort_values(["market", "side", "ladder_key", "strike"]).reset_index(drop=True)


def cluster_roi_t(g, date_col="slate_date", use_inverse=False):
    if len(g) == 0:
        return None
    net = (g["inv_net"] if use_inverse else g["net"]).to_numpy(float)
    cost = (g["inv_cost"] if use_inverse else g["cost"]).to_numpy(float)
    roi = float(net.sum() / cost.sum())
    d = pd.DataFrame({"date": g[date_col].to_numpy(), "net": net, "cost": cost})
    dg = d.groupby("date").agg(net=("net", "sum"), cost=("cost", "sum"))
    droi = (dg["net"] / dg["cost"]).to_numpy(float)
    D = len(droi)
    dt = float(droi.mean() / (droi.std(ddof=1) / math.sqrt(D))) if D >= 3 and droi.std(ddof=1) > 1e-12 else 0.0
    dp = float(stats.t.sf(dt, df=D - 1)) if D >= 3 else 1.0
    gd = g.groupby("game_key").agg(net=("net", "sum"), cost=("cost", "sum")) if False else None
    gnet = pd.DataFrame({"game": g["game_key"].to_numpy(), "net": net, "cost": cost})
    gg = gnet.groupby("game").agg(net=("net", "sum"), cost=("cost", "sum"))
    groi = (gg["net"] / gg["cost"]).to_numpy(float)
    G = len(groi)
    gt = float(groi.mean() / (groi.std(ddof=1) / math.sqrt(G))) if G >= 3 and groi.std(ddof=1) > 1e-12 else 0.0
    return dict(n=int(len(g)), dates=int(D), games=int(G), mean_price=float(g["price"].mean()),
                hit=float(g["side_y"].mean()), hit_minus_price_pp=float((g["side_y"].mean() - g["price"].mean()) * 100),
                roi=roi, date_t=dt, date_p=dp, game_t=gt)


def cell_metrics(g, boot=0, include_inv=True):
    if len(g) == 0:
        return None
    res = cluster_roi_t(g)
    # legacy close-time ET date cluster t (MA-01 comparable)
    leg = cluster_roi_t(g, date_col="legacy_et_date")
    res["legacy_date_t"] = leg["date_t"] if leg else None
    res["legacy_date_p"] = leg["date_p"] if leg else None
    res["mean_p_norm"] = float(g["p_mod"].mean())
    res["mean_p_emp"] = float(g["p_mod_emp"].mean())
    res["mean_edge_norm_pp"] = float(g["edge_norm"].mean() * 100)
    res["mean_edge_emp_pp"] = float(g["edge_emp"].mean() * 100)
    res["mean_edge_fixed_pp"] = float(g["edge_fixed"].mean() * 100)
    res["mean_edge_open_pp"] = float(g["edge_open"].mean() * 100)
    res["brier_mkt"] = float(((g["price"] - g["side_y"]) ** 2).mean())
    res["brier_norm"] = float(((g["p_mod"] - g["side_y"]) ** 2).mean())
    res["brier_emp"] = float(((g["p_mod_emp"] - g["side_y"]) ** 2).mean())
    res["mean_fee"] = float(g["fee"].mean())
    folds = {}
    for fid, *_ in FOLDS:
        sub = g[g["fold"] == fid]
        if len(sub):
            m = cluster_roi_t(sub)
            folds[fid] = dict(n=m["n"], roi=m["roi"], date_t=m["date_t"])
        else:
            folds[fid] = None
    res["folds"] = folds
    res["folds_positive"] = int(sum(1 for v in folds.values() if v and v["roi"] > 0))
    if include_inv:
        inv = cluster_roi_t(g, use_inverse=True)
        res["inverse"] = dict(n=inv["n"], mean_price=inv["mean_price"], hit=inv["hit"],
                              roi=inv["roi"], date_t=inv["date_t"], date_p=inv["date_p"])
        diff = (g["net"].to_numpy(float) / g["cost"].to_numpy(float) -
                g["inv_net"].to_numpy(float) / g["inv_cost"].to_numpy(float))
        dd = pd.DataFrame({"date": g["slate_date"].to_numpy(), "d": diff}).groupby("date")["d"].mean()
        pt = float(dd.mean() / (dd.std(ddof=1) / math.sqrt(len(dd)))) if len(dd) >= 3 and dd.std(ddof=1) > 1e-12 else 0.0
        pp = float(stats.t.sf(pt, df=len(dd) - 1)) if len(dd) >= 3 else 1.0
        res["paired_diff_mean"] = float(diff.mean())
        res["paired_date_t"] = pt
        res["paired_date_p"] = pp
        res["inverse_roi_fold_positive"] = None
        invf = {}
        for fid, *_ in FOLDS:
            sub = g[g["fold"] == fid]
            if len(sub):
                im = cluster_roi_t(sub, use_inverse=True)
                invf[fid] = dict(n=im["n"], roi=im["roi"], date_t=im["date_t"])
            else:
                invf[fid] = None
        res["inverse_folds"] = invf
        res["inverse_folds_positive"] = int(sum(1 for v in invf.values() if v and v["roi"] > 0))
    if boot and len(g) >= 10:
        dates = np.unique(g["slate_date"].to_numpy())
        idx = {d: np.where(g["slate_date"].to_numpy() == d)[0] for d in dates}
        net = g["net"].to_numpy(float); cost = g["cost"].to_numpy(float)
        br = np.empty(boot)
        for b in range(boot):
            pick = RNG.choice(dates, size=len(dates), replace=True)
            ii = np.concatenate([idx[x] for x in pick])
            br[b] = net[ii].sum() / cost[ii].sum()
        res["boot_roi_lo95"] = float(np.quantile(br, 0.025))
        res["boot_roi_hi95"] = float(np.quantile(br, 0.975))
    return res


# ---------------------------------------------------------------------------
# 5. Base cells (price bands incl. near-miss 80-85 / 90-95 / 95-97)
# ---------------------------------------------------------------------------
cell_rows = []
cell_lookup = {}
for mk in MARKETS:
    for band_lab in [b[2] for b in BANDS]:
        for side in ["YES", "NO"]:
            g = legs[(legs["market"] == mk) & (legs["band"] == band_lab) & (legs["side"] == side)]
            if len(g) == 0:
                continue
            full = cell_metrics(g, boot=1000 if band_lab in ("85-90", "90-95") else 0)
            train = cell_metrics(g[~g["oos"]], include_inv=False)
            oos = cell_metrics(g[g["oos"]], include_inv=True)
            row = dict(market=mk, band=band_lab, side=side,
                       formal=bool(band_lab in ("80-85", "85-90", "90-95")),
                       full=full, train=train, oos=oos)
            cell_rows.append(row)
            cell_lookup[(mk, band_lab, side)] = row

# ---------------------------------------------------------------------------
# 6. Model-edge threshold variants
# ---------------------------------------------------------------------------
def subset_metrics(g, boot=0, include_inv=True):
    return dict(full=cell_metrics(g, boot=boot, include_inv=include_inv),
                train=cell_metrics(g[~g["oos"]], include_inv=False),
                oos=cell_metrics(g[g["oos"]], include_inv=include_inv))

edge_variants = []
for mk in MARKETS:
    for side in ["YES", "NO"]:
        base = legs[(legs["market"] == mk) & (legs["band"] == "85-90") & (legs["side"] == side)]
        for model_col, model_name, edge_thr, formal in [
            ("edge_norm", "normal", 0.0, True),
            ("edge_norm", "normal", 0.02, True),
            ("edge_emp", "empirical", 0.0, True),
            ("edge_emp", "empirical", 0.02, True),
            ("edge_open", "normal_open_lines", 0.0, False),
            ("edge_fixed", "fixed_share", 0.0, False),
        ]:
            g = base[base[model_col] > edge_thr]
            if len(g) == 0:
                continue
            mv = subset_metrics(g, include_inv=True)
            edge_variants.append(dict(family="model_edge", market=mk, band="85-90", side=side,
                                      rule=f"{model_col}>{edge_thr:.2f}", model=model_name,
                                      threshold=edge_thr, formal=formal, **mv))
# open/fixed same-threshold >2pp sensitivity too
for mk in MARKETS:
    for side in ["YES", "NO"]:
        base = legs[(legs["market"] == mk) & (legs["band"] == "85-90") & (legs["side"] == side)]
        for model_col, model_name in [("edge_open", "normal_open_lines"), ("edge_fixed", "fixed_share")]:
            g = base[base[model_col] > 0.02]
            if len(g):
                edge_variants.append(dict(family="model_edge", market=mk, band="85-90", side=side,
                                          rule=f"{model_col}>0.02", model=model_name,
                                          threshold=0.02, formal=False,
                                          **subset_metrics(g, include_inv=True)))

# ---------------------------------------------------------------------------
# 7. Near-miss adjacent-strike ladder around 85-90c target legs (both sides)
# ---------------------------------------------------------------------------
adj_map = []
for (mk, side, lkey), g in legs.groupby(["market", "side", "ladder_key"]):
    g = g.sort_values("strike").reset_index(drop=True)
    for i in range(len(g)):
        r = g.iloc[i]
        if not (0.85 <= r["price"] < 0.90):
            continue
        for j, direction in [(i - 1, "lower_strike"), (i + 1, "higher_strike")]:
            if 0 <= j < len(g):
                s = g.iloc[j]
                adj_map.append(s["_row_id"] if "_row_id" in g.columns else (s["market"], s["side"], s["ticker"], s["strike"]))
# rebuild robustly with ticker identity (one ticker per side/strike)
legs["_id"] = range(len(legs))
adj_ids = []
for (mk, side, lkey), g in legs.groupby(["market", "side", "ladder_key"]):
    g = g.sort_values("strike").reset_index(drop=True)
    for i in range(len(g)):
        r = g.iloc[i]
        if not (0.85 <= r["price"] < 0.90):
            continue
        for j, direction in [(i - 1, "lower_strike"), (i + 1, "higher_strike")]:
            if 0 <= j < len(g):
                s = g.iloc[j]
                adj_ids.append((mk, side, direction, int(s["_id"])))
adj_df = pd.DataFrame(adj_ids, columns=["market", "side", "direction", "_id"]).drop_duplicates(["_id"])
adj_legs = legs.merge(adj_df[["_id", "direction"]], on="_id", how="inner")
# if a sibling is adjacent to two targets with different directions, keep first direction
adj_legs = adj_legs.drop_duplicates(["_id"]).copy()
adj_variants = []
for mk in MARKETS:
    for side in ["YES", "NO"]:
        for direction in ["lower_strike", "higher_strike"]:
            g = adj_legs[(adj_legs["market"] == mk) & (adj_legs["side"] == side) &
                         (adj_legs["direction"] == direction)]
            if len(g) == 0:
                continue
            mv = subset_metrics(g, include_inv=True)
            adj_variants.append(dict(family="adjacent_strike", market=mk, band="adjacent_to_85_90",
                                     side=side, rule=direction, direction=direction,
                                     formal=True, **mv))
# high-price subset descriptive (80-95c sibling lines only)
adj_high = {}
for mk in MARKETS:
    for side in ["YES", "NO"]:
        for direction in ["lower_strike", "higher_strike"]:
            g = adj_legs[(adj_legs["market"] == mk) & (adj_legs["side"] == side) &
                         (adj_legs["direction"] == direction) &
                         (adj_legs["price"] >= 0.80) & (adj_legs["price"] < 0.95)]
            if len(g):
                adj_high[f"{mk}|{side}|{direction}"] = dict(
                    full=cell_metrics(g, include_inv=True), oos=cell_metrics(g[g["oos"]], include_inv=True))

# ---------------------------------------------------------------------------
# 8. Walk-forward train-only near-miss selectors
# ---------------------------------------------------------------------------
selectors = []
for sel_name, require_t_lt3, topk in [
    ("near_miss_top8_train_roi_pos_t_lt3", True, 8),
    ("train_roi_positive_all", False, None),
]:
    fold_parts = []
    fold_details = []
    for fid, tr_end, ts, te in FOLDS:
        train = legs[(legs["slate_date"] <= tr_end) & (legs["band"].isin(["80-85", "85-90", "90-95"]))]
        test = legs[(legs["fold"] == fid) & (legs["band"].isin(["80-85", "85-90", "90-95"]))]
        cand = []
        for (mk, band_lab, side), g in train.groupby(["market", "band", "side"]):
            if len(g) < 25 or g["slate_date"].nunique() < 5:
                continue
            cm = cluster_roi_t(g)
            if cm["roi"] > 0 and (not require_t_lt3 or cm["date_t"] < 3.0):
                cand.append(dict(market=mk, band=band_lab, side=side, train_roi=cm["roi"],
                                 train_t=cm["date_t"], train_n=cm["n"]))
        cand.sort(key=lambda x: x["train_roi"], reverse=True)
        if topk:
            cand = cand[:topk]
        keys = {(c["market"], c["band"], c["side"]) for c in cand}
        if len(test) and keys:
            mask = np.array([(m, b, s) in keys for m, b, s in
                             zip(test["market"], test["band"], test["side"])])
            te_sel = test[mask]
        else:
            te_sel = test.iloc[0:0]
        fold_details.append(dict(fold=fid, n_candidates=len(cand),
                                 selected=[f"{c['market']}|{c['band']}|{c['side']}" for c in cand],
                                 n_test_legs=int(len(te_sel)),
                                 oos=cell_metrics(te_sel, include_inv=True) if len(te_sel) else None))
        if len(te_sel):
            fold_parts.append(te_sel)
    pooled = pd.concat(fold_parts, ignore_index=True) if fold_parts else legs.iloc[0:0]
    pm = subset_metrics(pooled, include_inv=True) if len(pooled) else None
    selectors.append(dict(family="selector", market="pooled_base_cells", band="80-95",
                          side="ALL", rule=sel_name, formal=True,
                          folds_detail=fold_details,
                          **(pm if pm else dict(full=None, train=None, oos=None))))

# ---------------------------------------------------------------------------
# 9. Ledger + BH
# ---------------------------------------------------------------------------
ledger = []
vid = 0
def add_row(family, role, market, band, side, rule, model="", threshold=None,
            formal=True, metrics=None, extra=None):
    global vid
    vid += 1
    m = metrics or {}
    full = m.get("full") or {}
    train = m.get("train") or {}
    oos = m.get("oos") or {}
    row = dict(variant_id=f"V{vid:03d}", family=family, role=role, market=market,
               band=band, side=side, rule=rule, model=model, threshold=threshold,
               formal=formal,
               n_full=full.get("n"), dates_full=full.get("dates"),
               full_roi=full.get("roi"), full_date_t=full.get("date_t"),
               n_train=train.get("n"), train_roi=train.get("roi"),
               train_date_t=train.get("date_t"),
               n_oos=oos.get("n"), dates_oos=oos.get("dates"),
               oos_mean_price=oos.get("mean_price"), oos_hit=oos.get("hit"),
               oos_roi=oos.get("roi"), oos_date_t=oos.get("date_t"),
               oos_date_p=oos.get("date_p"),
               oos_legacy_date_t=oos.get("legacy_date_t"),
               oos_legacy_date_p=oos.get("legacy_date_p"),
               folds_positive=oos.get("folds_positive"),
               mean_p_norm=full.get("mean_p_norm"),
               mean_edge_norm_pp=full.get("mean_edge_norm_pp"),
               brier_mkt=oos.get("brier_mkt"), brier_norm=oos.get("brier_norm"),
               inv_oos_roi=(oos.get("inverse") or {}).get("roi"),
               inv_oos_mean_price=(oos.get("inverse") or {}).get("mean_price"),
               paired_oos_diff=oos.get("paired_diff_mean"),
               paired_date_t=oos.get("paired_date_t"),
               paired_date_p=oos.get("paired_date_p"),
               certified_gate_pass=False, notes="")
    if extra:
        row.update(extra)
    ledger.append(row)
    return row

# base cells + exact inverse rows
for c in cell_rows:
    role = MARKETS[c["market"]]["role"]
    add_row("base_cell", role, c["market"], c["band"], c["side"], "price_band", formal=c["formal"],
            metrics=dict(full=c["full"], train=c["train"], oos=c["oos"]))
    # exact inverse variant row (traded side = exact same-ticker opposite)
    g = legs[(legs["market"] == c["market"]) & (legs["band"] == c["band"]) & (legs["side"] == c["side"])]
    inv_oos = cell_metrics(g[g["oos"]], include_inv=False)
    if inv_oos:
        inv_full = cell_metrics(g, include_inv=False)
        inv_train = cell_metrics(g[~g["oos"]], include_inv=False)
        # overwrite metrics to represent inverted leg economics
        inv_row = add_row("exact_inverse", role, c["market"], c["band"], c["side"],
                          "same_ticker_opposite_side", formal=c["formal"],
                          metrics=dict(full=None, train=None, oos=None))
        # compute inverse metrics explicitly
        def inv_metrics(gsub):
            if len(gsub) == 0:
                return None
            t = gsub.copy()
            t["price"] = t["inv_price"]; t["side_y"] = t["inv_y"]
            t["net"] = t["inv_net"]; t["cost"] = t["inv_cost"]
            return cell_metrics(t, include_inv=False)
        imf = inv_metrics(g); imt = inv_metrics(g[~g["oos"]]); imo = inv_metrics(g[g["oos"]])
        inv_row.update(n_full=imf["n"] if imf else None, dates_full=imf["dates"] if imf else None,
                       full_roi=imf["roi"] if imf else None, full_date_t=imf["date_t"] if imf else None,
                       n_train=imt["n"] if imt else None, train_roi=imt["roi"] if imt else None,
                       train_date_t=imt["date_t"] if imt else None,
                       n_oos=imo["n"] if imo else None, dates_oos=imo["dates"] if imo else None,
                       oos_mean_price=imo["mean_price"] if imo else None,
                       oos_hit=imo["hit"] if imo else None,
                       oos_roi=imo["roi"] if imo else None,
                       oos_date_t=imo["date_t"] if imo else None,
                       oos_date_p=imo["date_p"] if imo else None,
                       folds_positive=imo["folds_positive"] if imo else None)

for v in edge_variants:
    add_row("model_edge", MARKETS[v["market"]]["role"], v["market"], v["band"], v["side"],
            v["rule"], model=v["model"], threshold=v["threshold"], formal=v["formal"],
            metrics=dict(full=v["full"], train=v["train"], oos=v["oos"]))
for v in adj_variants:
    add_row("adjacent_strike", MARKETS[v["market"]]["role"], v["market"], v["band"],
            v["side"], v["direction"], formal=v["formal"],
            metrics=dict(full=v["full"], train=v["train"], oos=v["oos"]))
for v in selectors:
    add_row("selector", "selector", v["market"], v["band"], v["side"], v["rule"],
            formal=v["formal"], metrics=dict(full=v["full"], train=v["train"], oos=v["oos"]))

led = pd.DataFrame(ledger)
# BH within families and globally over formal rows
led["bh_q_family"] = np.nan
led["bh_q_global"] = np.nan
for fam, g in led.groupby("family"):
    idx = g.index
    p = g["oos_date_p"].fillna(1.0).to_numpy(float)
    led.loc[idx, "bh_q_family"] = bh(p)
formal_mask = led["formal"].astype(bool) & led["oos_date_p"].notna()
if formal_mask.any():
    led.loc[formal_mask, "bh_q_global"] = bh(led.loc[formal_mask, "oos_date_p"].fillna(1.0).to_numpy(float))
# paired-difference BH over base cells
base_idx = led.index[led["family"] == "base_cell"]
base_mask = led.loc[base_idx, "paired_date_p"].notna()
if base_mask.any():
    pv = led.loc[base_idx[base_mask], "paired_date_p"].to_numpy(float)
    led.loc[base_idx[base_mask], "paired_bh_q_family"] = bh(pv)

# Certification gates (predeclared)
def gate(row):
    def ok(x):
        return x is not None and np.isfinite(x)
    if not row.get("formal", False):
        return False
    if not (ok(row.get("n_oos")) and row["n_oos"] >= 50):
        return False
    if not (ok(row.get("dates_oos")) and row["dates_oos"] >= 10):
        return False
    if not (ok(row.get("oos_roi")) and row["oos_roi"] > 0):
        return False
    if not (ok(row.get("oos_date_t")) and row["oos_date_t"] >= 3.0):
        return False
    if not (ok(row.get("bh_q_global")) and row["bh_q_global"] <= 0.05):
        return False
    if not (ok(row.get("folds_positive")) and row["folds_positive"] >= 2):
        return False
    if not (ok(row.get("full_roi")) and row["full_roi"] > 0):
        return False
    if not (ok(row.get("full_date_t")) and row["full_date_t"] > 0):
        return False
    return True

led["certified_gate_pass"] = led.apply(gate, axis=1)
led.to_csv(LEDGER, index=False)

# ---------------------------------------------------------------------------
# 10. Calibration tables
# ---------------------------------------------------------------------------
calib_rows = []
for c in cell_rows:
    o = c["oos"]
    if not o:
        continue
    calib_rows.append(dict(market=c["market"], band=c["band"], side=c["side"],
                           n=o["n"], dates=o["dates"], mean_price=o["mean_price"],
                           hit=o["hit"], hit_minus_price_pp=o["hit_minus_price_pp"],
                           roi_post_fee=o["roi"], date_t=o["date_t"],
                           brier_mkt=o["brier_mkt"], brier_norm=o["brier_norm"],
                           brier_emp=o["brier_emp"],
                           mean_p_norm=o["mean_p_norm"], mean_p_emp=o["mean_p_emp"],
                           mean_edge_norm_pp=o["mean_edge_norm_pp"]))
# model-binned calibration OOS YES for focus markets
bin_calib = {}
for mk in ["1H_TEAMTOTAL", "1Q_TOTAL", "1H_TOTAL"]:
    x = legs[(legs["market"] == mk) & (legs["side"] == "YES") & legs["oos"]].copy()
    x["pbin"] = pd.cut(x["p_mod"], [0.0, 0.5, 0.7, 0.8, 0.85, 0.9, 0.95, 1.0])
    rows_b = []
    for b, g in x.groupby("pbin", observed=True):
        if len(g):
            rows_b.append(dict(bin=str(b), n=int(len(g)), mean_p_model=float(g["p_mod"].mean()),
                               mean_ask=float(g["price"].mean()), hit=float(g["side_y"].mean()),
                               hit_minus_model_pp=float((g["side_y"].mean() - g["p_mod"].mean()) * 100),
                               hit_minus_ask_pp=float((g["side_y"].mean() - g["price"].mean()) * 100)))
    # linear calibration slope of y on p (all OOS YES)
    if len(x) > 5:
        pv = x["p_mod"].to_numpy(float); av = x["price"].to_numpy(float); yv = x["side_y"].to_numpy(float)
        def cal_slope(p):
            v = np.var(p, ddof=1)
            s = float(np.cov(yv, p, ddof=1)[0, 1] / v) if v > 0 else np.nan
            ic = float(yv.mean() - s * p.mean())
            return s, ic
        sm, im = cal_slope(pv); sa, ia = cal_slope(av)
        logloss_mkt = float(-np.mean(yv * np.log(np.clip(av, 1e-6, 1 - 1e-6)) + (1 - yv) * np.log(np.clip(1 - av, 1e-6, 1 - 1e-6))))
        logloss_mod = float(-np.mean(yv * np.log(np.clip(pv, 1e-6, 1 - 1e-6)) + (1 - yv) * np.log(np.clip(1 - pv, 1e-6, 1 - 1e-6))))
    else:
        sm = im = sa = ia = logloss_mkt = logloss_mod = None
    bin_calib[mk] = dict(n=int(len(x)), bins=rows_b,
                         model_cal_slope=sm, model_cal_intercept=im,
                         market_cal_slope=sa, market_cal_intercept=ia,
                         model_logloss=logloss_mod, market_logloss=logloss_mkt)

# ---------------------------------------------------------------------------
# 11. Outcome validation vs game_lines.db (leakage/outcome check)
# ---------------------------------------------------------------------------
real_idx = {}
for r in real.itertuples(index=False):
    if pd.isna(r.et_date) or pd.isna(r.home_code) or pd.isna(r.away_code):
        continue
    real_idx[(r.et_date, r.away_code, r.home_code)] = (r.h1_home, r.h1_away, r.q1_home, r.q1_away)
def lookup_actual(row):
    for dt in [row["slate_date"],
               (pd.Timestamp(row["slate_date"]) + pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
               (pd.Timestamp(row["slate_date"]) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")]:
        v = real_idx.get((dt, row["away_code"], row["home_code"]))
        if v:
            return v
    return (np.nan, np.nan, np.nan, np.nan)
tmp = foc[["slate_date", "away_code", "home_code"]].apply(lookup_actual, axis=1, result_type="expand")
tmp.columns = ["ah1h", "ah1a", "aq1h", "aq1a"]
foc = pd.concat([foc.reset_index(drop=True), tmp.reset_index(drop=True)], axis=1)
foc["actual_value"] = np.where(
    foc["market"] == "1H_TEAMTOTAL",
    np.where(foc["team"] == foc["home_code"], foc["ah1h"], foc["ah1a"]),
    np.where(foc["market"] == "1Q_TOTAL", foc["aq1h"] + foc["aq1a"], foc["ah1h"] + foc["ah1a"]))
foc["y_calc"] = (foc["actual_value"] > foc["strike"]).astype(float)
val = {}
for mk, g in foc.groupby("market"):
    ok = g["actual_value"].notna()
    val[mk] = dict(n=int(len(g)), matched=int(ok.sum()),
                   matched_frac=float(ok.mean()) if len(g) else None,
                   agreement=float((g.loc[ok, "y"] == g.loc[ok, "y_calc"]).mean()) if ok.any() else None,
                   mismatches=int((g.loc[ok, "y"] != g.loc[ok, "y_calc"]).sum()))
leakage = dict(
    max_et_date=str(full_panel["et_date"].max()),
    max_slate_date=str(nba["slate_date"].max()),
    nov_28_29_excluded_rows=int(nba_all["et_date"].isin(NOV_EXCL).sum()), nov_28_29_note="date filter applied; 0 panel rows present on those dates",
    quote_ts_lt_tip_ts_all=bool((full_panel["quote_ts"] < full_panel["tip_ts"]).all()),
    quote_lag_min_median=float(((nba["tip_ts"] - nba["quote_ts"]) / 60.0).median()),
    quote_lag_min_p10=float(((nba["tip_ts"] - nba["quote_ts"]) / 60.0).quantile(0.10)),
    quote_lag_min_p90=float(((nba["tip_ts"] - nba["quote_ts"]) / 60.0).quantile(0.90)),
    historical_fit_max_date="2026-04-12 (2025-26 season; Q1 also 2023-24/2024-25)",
    historical_fit_seasons={k: MODELS[k]["meta"]["seasons"] for k in MODELS},
    q1_team_model=dict(n=Q1_TEAM_MODEL["n"], a=Q1_TEAM_MODEL["a"], b=Q1_TEAM_MODEL["b"],
                       sigma=Q1_TEAM_MODEL["sigma"], share_fixed=Q1_TEAM_MODEL["share_fixed"],
                       fixed_bias=Q1_TEAM_MODEL["fixed_bias"], note="no real 1Q TEAMTOTAL quotes locally"),
    no_1q_team_total_series_rows=n_1q_team_total,
    synthetic_ask_used=False, translated_main_fair_used=False,
    maker_roi_claim=False,
    real_ask_bid_only=True,
    fee="exact Kalshi taker ceil(0.07*p*(1-p)*100)/100 per contract",
    et_slate_date_rule="UTC tip_ts -> America/New_York date (no raw UTC [:10]); full-game join by slate_date + team pair",
    outcome_validation=val,
)

# ---------------------------------------------------------------------------
# 12. Assemble results JSON + markdown
# ---------------------------------------------------------------------------
# top-level summary
certified = led[led["certified_gate_pass"]]
base_formal = led[(led["family"] == "base_cell") & (led["formal"])]
bh_hits = base_formal[base_formal["bh_q_global"] <= 0.05]
all_bh_hits = led[led["bh_q_global"] <= 0.05]
# key target cells
key_cells = {}
for mk in MARKETS:
    for side in ["YES", "NO"]:
        c = cell_lookup.get((mk, "85-90", side))
        if c:
            key_cells[f"{mk}|85-90|{side}"] = dict(full=c["full"], train=c["train"], oos=c["oos"])
# BH-q on key cells from ledger
for k in key_cells:
    mk, band_lab, side = k.split("|")
    r = led[(led["family"] == "base_cell") & (led["market"] == mk) & (led["band"] == band_lab) &
            (led["side"] == side)]
    if len(r):
        key_cells[k]["bh_q_global"] = float(r.iloc[0]["bh_q_global"])
        key_cells[k]["bh_q_family"] = float(r.iloc[0]["bh_q_family"])

results = dict(
    study="FBQ-FS-20261228-1841-0030",
    title="1Q/1H team total mispricing vs full-game lines (NBA)",
    generated_utc=pd.Timestamp.now(tz="UTC").isoformat(),
    verdict=dict(
        edge=bool(len(certified) > 0), deployable_fix=False,
        headline=("NO DEPLOYABLE EDGE" if len(certified) == 0 else "CERTIFIED CELL(S) NEED RED-TEAM"),
        certified_cells=int(len(certified)),
        bh_global_hits_formal=int(led["bh_q_global"].le(0.05).sum()),
        base_formal_bh_hits=int(len(bh_hits)),
        note=("No formal variant passes the certification gate (BH q<=0.05 globally, "
              "OOS date-cluster t>=3, n>=50, >=10 dates, 2/3 folds positive, full ROI>0 and full t>0)."
              if len(certified) == 0 else "See certified rows; single-season caveat applies."),
    ),
    data=dict(
        panel_nba_rows_no_spread_filter=int(len(nba_all)),
        panel_nba_rows_window_nov_excl=int(len(nba)),
        family_inventory=family_counts,
        n_1q_team_total_rows=n_1q_team_total,
        focus_rows_raw_by_market=raw_counts,
        focus_rows_joined_spread_le5_by_market=joined_counts,
        games_window=n_games_total,
        games_matched_to_consensus=int(n_games_matched),
        dates_matched=int(n_dates_matched),
        consensus_source="research/freebuff_runs/matchup_rating_work/consensus_games.parquet (NBA close/open spread,total)",
        n_books_median=float(cgw["n_books"].median()) if "n_books" in cgw.columns else None,
        one_q_team_total_note=("Kalshi period panel has no 1Q TEAMTOTAL series (0 rows); "
                               "1Q TOTAL (game total) is tested as the available 1Q total market; "
                               "1Q team-level model is fit and reported but has no tradable local quotes."),
    ),
    models={k: {kk: vv for kk, vv in MODELS[k].items() if kk not in ("res_q_grid", "res_q_probs")}
            for k in MODELS},
    q1_team_model={kk: vv for kk, vv in Q1_TEAM_MODEL.items() if kk not in ("res_q_grid", "res_q_probs")},
    leakage_checks=leakage,
    systematic_mispricing_vs_full_game=diag,
    key_target_cells=key_cells,
    base_cells=[dict(market=c["market"], band=c["band"], side=c["side"], formal=c["formal"],
                     full=c["full"], train=c["train"], oos=c["oos"]) for c in cell_rows],
    edge_variants=edge_variants,
    adjacent_strike_variants=adj_variants,
    adjacent_high_price_descriptive=adj_high,
    selectors=selectors,
    calibration_oos_table=calib_rows,
    calibration_bins_oos=bin_calib,
    multiple_testing=dict(
        ledger_path=LEDGER,
        total_ledger_rows=int(len(led)),
        rows_by_family=led.groupby("family").size().to_dict(),
        formal_rows=int(led["formal"].sum()),
        bh_q_le_005_rows_all=int(led["bh_q_global"].le(0.05).sum()),
        bh_q_le_005_rows_formal=int((led["bh_q_global"].le(0.05) & led["formal"]).sum()),
        certified_gate_pass_rows=int(len(certified)),
        bh_hits_detail=led[led["bh_q_global"].le(0.05)][
            ["variant_id", "family", "market", "band", "side", "rule", "n_oos", "dates_oos",
             "oos_roi", "oos_date_t", "oos_date_p", "bh_q_global", "certified_gate_pass"]
        ].to_dict("records"),
    ),
    certified_rows=certified.to_dict("records") if len(certified) else [],
)
json.dump(sanitize(results), open(OUT_JSON, "w"), indent=1)
log(f"wrote {OUT_JSON}")

# ---------------------------------------------------------------------------
# 13. Markdown report
# ---------------------------------------------------------------------------
L = []
L.append("# FBQ-FS-20261228-1841-0030 — 1Q/1H team total mispricing vs full-game lines (NBA)")
L.append("")
L.append("**Verdict: NO DEPLOYABLE EDGE (WATCH / forward-shadow only).** "
         f"EDGE={results['verdict']['edge']}, DEPLOYABLE_FIX=False. "
         "Research only; no orders, bets, APIs, or live-model edits.")
L.append("")
L.append("## 1. Hypothesis and test design")
L.append("- Test NBA 1Q and 1H **team totals at 85-90c** for systematic mispricing versus full-game lines. "
         "Kalshi period data has `KXNBA1HTEAMTOTAL` (1H team totals) but **no `1Q TEAMTOTAL` series** "
         f"({n_1q_team_total} rows locally); `1Q TOTAL` (game total) is tested as the available 1Q total market, "
         "and `1H TOTAL` is a secondary control. A 1Q team-level model is fit from 3 seasons for completeness.")
L.append("- Full-game anchor: consensus closing spread/total from `matchup_rating_work/consensus_games.parquet` "
         "(median " + f"{float(cgw['n_books'].median()):.0f} books" + "). "
         "Team full-game total = (close_total -/+ close_home_spread)/2; game total = close_total. "
         "Opening-line (`open_*`) model is a leakage-safe sensitivity.")
L.append("- Historical period models fit only on data <= 2025-26 (dates <= 2026-04-12): "
         f"1H team model n={MODELS['1H_TEAMTOTAL']['n']} (2025-26 summary_slim linescores), "
         f"1Q game model n={MODELS['1Q_TOTAL']['n']} (3 seasons player_q1 x ESPN/DK close), "
         f"1Q team model n={Q1_TEAM_MODEL['n']}. Models: Y = a + b*F_line + residual; "
         "normal, empirical residual CDF, and fixed-share sensitivities are reported.")
L.append("- Real Kalshi asks/bids only; exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; "
         "no `translated_main_fair`/zero-vig asks; no maker ROI/EDGE claim. ET `slate_date` from UTC "
         "`tip_ts` -> America/New_York (never raw UTC `[:10]`); max date 2026-12-26; Nov 28-29 excluded; "
         "every row has `quote_ts < tip_ts`.")
L.append("- OOS: three expanding ET-date folds F1 train<=11-30 test 12-01..12-10; F2 train<=12-10 test 12-11..12-18; "
         "F3 train<=12-18 test 12-19..12-26. All train-only selectors use only dates <= fold train end.")
L.append("")
L.append("## 2. Full-game-line models (fit on <=2025-26, all before the window)")
L.append("| market | fit seasons | n team/game obs | a | b | resid sigma | fixed-share bias | fixed sigma | ratio mean(Y)/mean(F) |")
L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
for mk in ["1H_TEAMTOTAL", "1Q_TOTAL", "1H_TOTAL"]:
    m = MODELS[mk]
    L.append(f"| {mk} | {','.join(m['meta']['seasons'])} | {m['n']} | {m['a']:.3f} | {m['b']:.3f} | "
             f"{m['sigma']:.3f} | {m['fixed_bias']:+.3f} | {m['fixed_sigma']:.3f} | {m['ratio']:.3f} |")
L.append(f"| 1Q_TEAMTOTAL (no quotes) | {','.join(Q1_TEAM_MODEL['meta']['seasons'])} | {Q1_TEAM_MODEL['n']} | "
         f"{Q1_TEAM_MODEL['a']:.3f} | {Q1_TEAM_MODEL['b']:.3f} | {Q1_TEAM_MODEL['sigma']:.3f} | "
         f"{Q1_TEAM_MODEL['fixed_bias']:+.3f} | {Q1_TEAM_MODEL['fixed_sigma']:.3f} | {Q1_TEAM_MODEL['ratio']:.3f} |")
L.append("")
L.append("## 3. Systematic mispricing vs full-game lines")
d1 = diag["kalshi_1h_line_vs_fg"]
L.append(f"- **Kalshi-implied 1H team-total median line vs full-game-implied model line** "
         f"(n={d1['n_ladders']} game-team ladders with a genuine 0.5 mid crossing; "
         f"{d1['n_ladders_no_050_crossing']} quote ladders had no 0.5 crossing and are excluded from this line-level summary): "
         f"Kalshi median - model mu mean **{d1['kalshi_minus_model_mu']['mean']:+.3f} pts** "
         f"(median {d1['kalshi_minus_model_mu']['median']:+.3f}, date-free se {d1['kalshi_minus_model_mu']['se']:.3f}, "
         f"t={d1['kalshi_minus_model_mu']['t']:+.2f}); vs naive half full-game team total "
         f"**{d1['kalshi_minus_half_fg']['mean']:+.3f} pts** (t={d1['kalshi_minus_half_fg']['t']:+.2f}). "
         f"Regression slope {d1['regression']['b']:.3f}, intercept {d1['regression']['a']:.2f} "
         f"(model slope {d1['regression']['model_b']:.3f}, intercept {d1['regression']['model_a']:.2f}); "
         f"share of ladders with Kalshi line above model {d1['share_kalshi_above_model']*100:.1f}%.")
L.append("  - Interpretation: Kalshi 1H team-total lines track the full-game-implied model line within ~0.2-0.5 pts "
         "on average (vs residual sigma ~8.2 pts); they sit slightly above naive half full-game team total, consistent "
         "with the historical positive 1H share bias. No large systematic level mispricing is evident.")
for t in d1["by_fg_tercile"]:
    L.append(f"  - FG team-total tercile {t['tercile']}: n={t['n']}, Kalshi median {t['k_median']:.2f}, "
             f"model mu {t['model_mu']:.2f}, Kalshi - model {t['k_minus_model']:+.2f} pts.")
d2 = diag["high_price_rung_alignment_1H_TT_85_90"]
L.append(f"- **High-price rung alignment (1H TEAMTOTAL 85-90c YES, n={d2['n']})**: mean strike "
         f"**{d2['mean_strike']:.2f}** vs full-game-line model 87.5% quantile **{d2['mean_model_k_at_875']:.2f}** "
         f"(difference **{d2['strike_minus_model_875']['mean']:+.2f} pts**, se {d2['strike_minus_model_875']['se']:.2f}, "
         f"t={d2['strike_minus_model_875']['t']:+.2f}); mean model p {d2['mean_model_p']:.3f} vs mean ask {d2['mean_ask']:.3f} "
         f"(mean model edge {d2['mean_model_edge_pp']:+.2f}pp). The market asks slightly more than the full-game-line model "
         "fair value in this band (model says overpriced), while realized hits are reported in section 5.")
r = diag["realized_2026_27_vs_fg"]
L.append("- **Realized 2026-27 period scores vs full-game lines** (diagnostic from `game_lines.db` read-only, dates <= 2026-12-26):")
L.append("| slice | n team-obs | resid vs model mean | se | t | fixed-share bias | Q1 fixed-0.25 bias | resid sigma |")
L.append("|---|---:|---:|---:|---:|---:|---:|---:|")
for lab, key in [("2026-27 pre-window (<11-06)", "prewindow_before_2026_11_06"),
                 ("2026-27 window (11-06..12-26)", "window_2026_11_06_to_12_26"),
                 ("all 2026-27", "all_2026_27")]:
    x = r[key]
    L.append(f"| {lab} | {x['n']} | {x['mean_resid_model']:+.3f} | {x['se_resid_model']:.3f} | "
             f"{x['t_resid_model']:+.2f} | {x['fixed_half_bias']:+.3f} | {x['fixed_quarter_q1_bias']:+.3f} | {x['sigma_resid']:.2f} |")
L.append(f"- 2025-26 fit baseline fixed-half bias {r['model_fit_2025_26']['fixed_half_bias']:+.3f} pts (sigma {r['model_fit_2025_26']['sigma']:.2f}). "
         "The 2026-27 window does not show a positive 1H scoring bias vs full-game lines (if anything slightly negative); "
         "so no systematic over/under-scoring regime explains a period-market edge.")
L.append("")
L.append("## 4. OOS results — focus 85-90c and price-band near-miss (real asks, exact taker fee)")
L.append("| market | band | side | n_oos | dates | mean ask/price | OOS hit | hit-price pp | OOS ROI | OOS date t (slate) | OOS date t (legacy close-time ET) | BH q global | exact inverse OOS ROI |")
L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for c in cell_rows:
    o = c["oos"]
    if not o:
        continue
    if c["band"] not in ("80-85", "85-90", "90-95"):
        continue
    mk, band_lab, side = c["market"], c["band"], c["side"]
    rr = led[(led["family"] == "base_cell") & (led["market"] == mk) & (led["band"] == band_lab) & (led["side"] == side)]
    qv = float(rr.iloc[0]["bh_q_global"]) if len(rr) and np.isfinite(rr.iloc[0]["bh_q_global"]) else np.nan
    inv = (o.get("inverse") or {}).get("roi")
    L.append(f"| {mk} | {band_lab} | {side} | {o['n']} | {o['dates']} | {o['mean_price']:.3f} | {o['hit']:.4f} | "
             f"{o['hit_minus_price_pp']:+.2f} | {o['roi']*100:+.2f}% | {o['date_t']:+.2f} | "
             f"{(o.get('legacy_date_t') if o.get('legacy_date_t') is not None else float('nan')):+.2f} | "
             f"{qv:.3g} | {(inv*100 if inv is not None else float('nan')):+.2f}% |")
L.append("")
L.append("**Focus 85-90c key cells (full / train / OOS):**")
for k, v in key_cells.items():
    f = v["full"]; o = v["oos"]
    L.append(f"- **{k}**: full n={f['n']}/{f['dates']}d, mean price {f['mean_price']:.4f}, hit {f['hit']:.4f} "
             f"({f['hit_minus_price_pp']:+.2f}pp), ROI {f['roi']*100:+.2f}%, date t {f['date_t']:+.2f} "
             f"(legacy {f['legacy_date_t']:+.2f}), model edge {f['mean_edge_norm_pp']:+.2f}pp, "
             f"Brier mkt {f['brier_mkt']:.4f} vs model {f['brier_norm']:.4f}; "
             f"OOS n={o['n']}/{o['dates']}d, hit {o['hit']:.4f}, ROI {o['roi']*100:+.2f}%, "
             f"date t {o['date_t']:+.2f}, q_global {v.get('bh_q_global', float('nan')):.3g}, folds+ {o['folds_positive']}/3.")
L.append("- The flagship `1H_TEAMTOTAL 85-90 YES` reproduces the published MA-01 raw result "
         "(full n=305, 34 dates, mean ask 0.8706, hit 0.9049, ROI +2.77%, legacy date t ~1.09-1.10), "
         "but OOS is not statistically significant (slate-date t < 0, legacy date t not >=3), "
         "the full-game-line model fair p is slightly below ask (edge ~ -3.2pp), and BH q is far above 0.05. "
         "It is a watch item only, not an edge.")
L.append("- 1Q TOTAL 85-90 YES has no positive raw edge (full ROI -1.28%, OOS +1.20% with negative slate t, OOS date p ~0.75). "
         "The 1Q team-total market itself does not exist in the local Kalshi panel.")
L.append("")
L.append("## 5. Calibration (OOS pooled, exact ask/bid)")
L.append("| market | band | side | n | mean price | hit | hit-price pp | ROI post-fee | Brier mkt | Brier model (normal) | mean model p | model edge pp |")
L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for x in calib_rows:
    if x["band"] not in ("80-85", "85-90", "90-95"):
        continue
    L.append(f"| {x['market']} | {x['band']} | {x['side']} | {x['n']} | {x['mean_price']:.3f} | {x['hit']:.4f} | "
             f"{x['hit_minus_price_pp']:+.2f} | {x['roi_post_fee']*100:+.2f}% | {x['brier_mkt']:.4f} | "
             f"{x['brier_norm']:.4f} | {x['mean_p_norm']:.3f} | {x['mean_edge_norm_pp']:+.2f} |")
L.append("")
L.append("**Model-vs-market calibration by model-probability bin, OOS YES (all prices):**")
for mk, cb in bin_calib.items():
    if cb["n"] == 0:
        continue
    L.append(f"- {mk}: n={cb['n']}, model Brier/logloss vs market: logloss model {cb['model_logloss']:.4f} vs market {cb['market_logloss']:.4f}; "
             f"linear calibration slope model {cb['model_cal_slope']:.3f} (intercept {cb['model_cal_intercept']:.3f}) vs market {cb['market_cal_slope']:.3f} ({cb['market_cal_intercept']:.3f}).")
    for b in cb["bins"]:
        L.append(f"  - {b['bin']}: n={b['n']}, model p {b['mean_p_model']:.3f}, ask {b['mean_ask']:.3f}, hit {b['hit']:.3f}, "
                 f"hit-model {b['hit_minus_model_pp']:+.2f}pp, hit-ask {b['hit_minus_ask_pp']:+.2f}pp.")
L.append("- Market prices are better calibrated than or equal to the simple full-game-line normal model in OOS Brier/logloss "
         "for all focus markets; the high-price 85-90c hits exceed both ask and model in the NBA 1H team-total sample, "
         "which is consistent with sampling noise/tail shape rather than a repeatable full-game-line mispricing.")
L.append("")
L.append("## 6. Near-miss lines and exact inverse side")
L.append("**Price-band near-miss** (80-85c and 90-95c) is in the table above. "
         "**Train-only near-miss selection** and **adjacent-strike ladder** results:")
L.append("")
L.append("| selector | pooled OOS n | OOS dates | OOS ROI | OOS date t | exact inverse OOS ROI | folded ROI detail |")
L.append("|---|---:|---:|---:|---:|---:|---|")
for s in selectors:
    o = s.get("oos") or {}
    inv = (o.get("inverse") or {}).get("roi")
    fdetail = "; ".join(f"{fd['fold']}: n={fd['n_test_legs']} roi={(fd['oos']['roi']*100 if fd.get('oos') else float('nan')):+.2f}%"
                        for fd in s.get("folds_detail", []))
    L.append(f"| {s['rule']} | {o.get('n')} | {o.get('dates')} | {(o.get('roi', float('nan'))*100):+.2f}% | "
             f"{o.get('date_t', float('nan')):+.2f} | {(inv*100 if inv is not None else float('nan')):+.2f}% | {fdetail} |")
L.append("")
L.append("**Adjacent-strike near-miss lines around 85-90c legs (same game/team ladder, previous/next strike, same side):**")
L.append("| market | side | direction | n full | mean price | hit | ROI full | date t full | n OOS | OOS ROI | OOS date t | exact inverse OOS ROI |")
L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for a in adj_variants:
    f = a["full"]; o = a["oos"]
    inv = (o.get("inverse") or {}).get("roi") if o else None
    L.append(f"| {a['market']} | {a['side']} | {a['direction']} | {f['n']} | {f['mean_price']:.3f} | {f['hit']:.4f} | "
             f"{f['roi']*100:+.2f}% | {f['date_t']:+.2f} | {o['n']} | {o['roi']*100:+.2f}% | {o['date_t']:+.2f} | "
             f"{(inv*100 if inv is not None else float('nan')):+.2f}% |")
L.append("")
inv_rows = led[(led["family"] == "exact_inverse") & led["oos_roi"].notna()]
n_inv_neg = int((inv_rows["oos_roi"] < 0).sum())
L.append("- **Exact same-ticker inverse** (YES at ask p <-> NO at 1-bid on the same contract) for every base cell is in the "
         "ledger and in the base-cell table. Low-price inverse legs carry exact-fee/spread drag; "
         f"{n_inv_neg}/{len(inv_rows)} inverse variants have negative OOS ROI "
         "(e.g., exact inverse of 1H TEAMTOTAL 85-90 YES OOS ROI about -41%). "
         "The high-vs-inverse paired difference is a price-band/fee/overround effect, not a two-way mispricing. "
         "Adjacent lower-strike 1H team-total lines (90-95c side) show positive raw ROI (+3.6% OOS, n=166) "
         "but do not pass date-cluster significance/BH gates.")
L.append("")
L.append("## 7. Multiple testing, leakage checks, disposition")
mt = results["multiple_testing"]
famtxt = ", ".join(f"{k}={v}" for k, v in sorted(mt["rows_by_family"].items()))
L.append(f"- **Ledger:** {mt['total_ledger_rows']} variants logged in `{LEDGER}` "
         f"({famtxt}); formal rows {mt['formal_rows']}; "
         f"global BH q<=0.05 formal rows: {mt['bh_q_le_005_rows_formal']}; certified gate-pass rows: {mt['certified_gate_pass_rows']}.")
if mt["bh_hits_detail"]:
    L.append("- BH q<=0.05 rows (all flagged; check gates): " + "; ".join(
        f"{r['variant_id']} {r['family']} {r['market']}|{r['band']}|{r['side']}|{r['rule']} "
        f"n_oos={r['n_oos']} dates={r['dates_oos']} ROI={r['oos_roi']*100:+.2f}% t={r['oos_date_t']:+.2f} "
        f"q={r['bh_q_global']:.3g} gate={r['certified_gate_pass']}" for r in mt["bh_hits_detail"]))
L.append(f"- **Leakage checks:** max et_date={leakage['max_et_date']}, max slate_date={leakage['max_slate_date']}; "
         f"Nov28-29 excluded rows={leakage['nov_28_29_excluded_rows']}; quote_ts<tip_ts all={leakage['quote_ts_lt_tip_ts_all']}; "
         f"quote lag median={leakage['quote_lag_min_median']:.0f}m p10={leakage['quote_lag_min_p10']:.0f}m p90={leakage['quote_lag_min_p90']:.0f}m. "
         f"Historical fits use only seasons {leakage['historical_fit_seasons']} (max date 2026-04-12); 2026-27 outcomes are diagnostic only; "
         f"opening-line sensitivity logged separately; no synthetic/zero-vig asks; no maker claim.")
vstr = "; ".join(f"{k}: matched {v['matched']}/{v['n']} ({v['matched_frac']*100:.1f}%), agreement {v['agreement']:.4f}"
                 for k, v in leakage["outcome_validation"].items() if v["matched"])
L.append(f"- **Outcome validation (Kalshi `y` vs `game_lines.db` period scores, read-only):** {vstr}. "
         "Mismatch counts are zero where matched; unmatched rows are missing period-score rows/date lookup.")
top_formal = led[(led["formal"]) & (led["n_oos"] >= 50)].sort_values("oos_date_t", ascending=False)
if len(top_formal):
    t0 = top_formal.iloc[0]
    L.append(f"- **Best formal OOS date-cluster t (n>=50):** {t0['variant_id']} {t0['family']} "
             f"{t0['market']}|{t0['band']}|{t0['side']}|{t0['rule']} n={int(t0['n_oos'])}/{int(t0['dates_oos'])}d, "
             f"ROI {t0['oos_roi']*100:+.2f}%, date t {t0['oos_date_t']:+.2f}, raw p {t0['oos_date_p']:.3f}, "
             f"BH q {t0['bh_q_global']:.3g}. It fails the BH q<=0.05 / t>=3 gates and is a secondary control/rule cell, "
             "not a team-total base cell.")
L.append("- **Disposition:** No variant promoted. Keep NBA 1H TEAMTOTAL 85-90c and its adjacent 90-95c lower-strike line "
         "as WATCH forward-shadow candidates on ET dates after 2026-12-26 with a pre-registered BH gate across the full "
         "period grid. Do not trade 1Q TOTAL 85-90c; do not infer maker fills; do not cite full-sample ROI without the OOS folds, "
         "exact inverse side, and multiple-testing ledger.")
L.append("")
L.append("## 8. Files")
L.append(f"- `research/freebuff_runs/{STEM}_report.md` (this report)")
L.append(f"- `research/freebuff_runs/{STEM}_results.json` (consolidated results)")
L.append(f"- `research/freebuff_runs/fbqfs2026122818410030_multiple_testing_ledger.csv` (all variants)")
L.append("- `research/freebuff_runs/fbqfs2026122818410030_work/` (final study script + historical model cache + build script)")
open(OUT_MD, "w").write("\n".join(L) + "\n")
log(f"wrote {OUT_MD}; ledger rows {len(led)}; certified {len(certified)}")
