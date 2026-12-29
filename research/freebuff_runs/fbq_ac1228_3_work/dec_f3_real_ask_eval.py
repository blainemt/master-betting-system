"""FBQ-AC1228-3 F3: Dec-2026 REAL Kalshi ask evaluation of the team-points conservation lock.

Inputs (derived, read-only): dec_kalshi_latest_asks.parquet (latest pre-tip ask/bid per ticker/side for
KXNBAPTS, KXNBATOTAL, KXNBASPREAD), kalshi_pts_settled.parquet (settled yes/no per PTS ticker + title),
dec_box_players.parquet (Nov 18 - Dec 26 box: minutes, dnp, pts).

Steps
- Kalshi-implied team points: game total = strike where KXNBATOTAL yes-ask crosses 0.50 (linear interp);
  team margin = strike where KXNBASPREAD yes-ask crosses 0.50 for that team. TI_team = (total + margin)/2.
- Player mean prior to game: expanding mean of prior Dec box pts (shift 1).
- Scratch trigger: a top-usage player (prior mean minutes >= 24, >=3 prior games) with dnp on the slate date.
- Conservation projection mu*_j = mu_j * TI_team / sum(mu over active players). Active = team players
  with minutes > 0 that game (post-scratch information; documented).
- Candidate YES tests on remaining active players' PTS rungs: (a) lowest-ask rung per player, (b) all rungs
  by price band, (c) model edge: NB(mu*_j) P(pts >= k) - yes_ask >= 0.03.
- Fee: ceil(0.07 p (1-p) 100)/100 per contract (taker). Dual baseline: Kalshi mid (bid+ask)/2 for YES.
- 95% CI: game-clustered bootstrap. Multiplicity: BH across looks.
"""
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path("/workspace/master-betting/research/freebuff_runs/fbq_ac1228_3_work")
IN = ROOT / "inputs"
OUT = ROOT / "f3_out"
OUT.mkdir(parents=True, exist_ok=True)
RNG = np.random.default_rng(20261228)
R_DISP = 5.9  # NB dispersion from historical moment-matching (agent37 summary)


def kfee(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.ceil(0.07 * p * (1 - p) * 100 - 1e-9) / 100


asks = pd.read_parquet(IN / "dec_kalshi_latest_asks.parquet")
settled = pd.read_parquet(IN / "kalshi_pts_settled.parquet")
box = pd.read_parquet(IN / "dec_box_players.parquet")
box["date"] = pd.to_datetime(box["date"])
box = box.sort_values(["player", "date"]).reset_index(drop=True)
box["prior_min"] = box.groupby("player")["minutes"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
box["prior_pts"] = box.groupby("player")["pts"].transform(lambda s: s.shift(1).expanding().mean())
box["prior_n"] = box.groupby("player").cumcount()


def parse_event(event):
    # 26DEC03CLECHI -> date 2026-12-03, teams CLE / CHI
    m = re.match(r"(\d{2})([A-Z]{3})(\d{2})([A-Z]{3})([A-Z]{3})", event)
    if not m:
        return None, None, None
    yy, mon, dd, a, h = m.groups()
    months = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8,
              "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
    return pd.Timestamp(2000 + int(yy), months[mon], int(dd)), a, h


def cross_median(df):
    """df: rows with strike (float) and yes ask; returns strike where yes prob crosses 0.5."""
    d = df.sort_values("strike")
    s, p = d["strike"].values, d["ask"].values
    if len(s) < 2:
        return np.nan
    for i in range(len(s) - 1):
        if (p[i] - 0.5) * (p[i + 1] - 0.5) <= 0 and p[i] != p[i + 1]:
            return s[i] + (0.5 - p[i]) * (s[i + 1] - s[i]) / (p[i + 1] - p[i])
    return np.nan


# ---------- Kalshi-implied totals and team margins ----------
tot = asks[(asks.series == "KXNBATOTAL") & (asks.side == "yes")].copy()
tot["event"] = tot["ticker"].str.split("-").str[1]
tot["strike"] = tot["ticker"].str.split("-").str[2].astype(float)
tot_med = tot.groupby("event").apply(cross_median, include_groups=False).rename("total").reset_index()

spr = asks[(asks.series == "KXNBASPREAD") & (asks.side == "yes")].copy()
spr["event"] = spr["ticker"].str.split("-").str[1]
spr["team"] = spr["ticker"].str.split("-").str[2].str.extract(r"([A-Z]{2,3})")[0]
spr["strike"] = spr["ticker"].str.split("-").str[2].str.extract(r"(\d+\.?\d*)")[0].astype(float)
spr_med = (spr.groupby(["event", "team"]).apply(cross_median, include_groups=False)
           .rename("margin").reset_index())
ev_m = spr_med.merge(tot_med, on="event").copy()
ev_m[["date", "away", "home"]] = pd.DataFrame(ev_m["event"].map(parse_event).tolist(), index=ev_m.index)
ev_m["date"] = pd.to_datetime(ev_m["date"])
ev_m = ev_m.dropna(subset=["total", "margin"])
ev_m["team_TI"] = (ev_m["total"] + ev_m["margin"]) / 2
ev_m.to_parquet(OUT / "kalshi_implied_team_points.parquet", index=False)

# ---------- PTS ladder rows ----------
pts = asks[asks.series == "KXNBAPTS"].copy()
pts_y = pts[pts.side == "yes"].set_index("ticker")[["ask", "bid", "minutes_to_tip", "game_start_utc"]]
pts_n = pts[pts.side == "no"].set_index("ticker")[["ask", "bid"]].add_prefix("no_")
L = pts_y.join(pts_n, how="inner").reset_index()
L = L.merge(settled[["ticker", "result", "title", "k"]], on="ticker", how="left")
L["event"] = L["ticker"].str.split("-").str[1]
L = L[L["result"].isin(["yes", "no"])].copy()
L["y"] = (L["result"] == "yes").astype(int)
L["k"] = L["k"].astype(float)
parts = L["ticker"].str.split("-")
L["player_code"] = parts.str[2]
L["team_code"] = L["player_code"].str[:3]
L["name"] = L["title"].str.replace(r":\s*\d+\+.*$", "", regex=True).str.strip()
L["date"] = pd.to_datetime(L["event"].map(lambda e: parse_event(e)[0]))
L["mid"] = (L["ask"] + L["bid"]) / 2
L["fee"] = kfee(L["ask"].values)
L["net_yes"] = np.where(L["y"] == 1, 1 - L["ask"] - L["fee"], -(L["ask"] + L["fee"]))
L = L[(L["ask"] > 0.01) & (L["ask"] < 0.99)].copy()

# ---------- join box (name + ET date) ----------
bx = box[["player", "date", "team", "minutes", "dnp", "pts", "prior_min", "prior_pts", "prior_n"]].copy()
bx = bx.rename(columns={"player": "name"})
L = L.merge(bx, on=["name", "date"], how="left")
match_rate = float(L["minutes"].notna().mean())

# ---------- triggers ----------
# top-usage scratch on the slate date for the same team (team code from box)
scr = box[(box["dnp"] == True) & (box["prior_min"] >= 24) & (box["prior_n"] >= 3)]
trig = scr[["team", "date", "player"]].drop_duplicates()
trig_keys = set(zip(trig["team"], trig["date"]))
box["is_trigger_game"] = [(t, d) in trig_keys for t, d in zip(box["team"], box["date"])]
active = box[(box["dnp"] == False) & (box["minutes"] > 0)]
# team TI joined by team/date using the ladder event teams
L["trigger_team_date"] = [(t, d) in trig_keys for t, d in zip(L["team_code"], L["date"])]
# conservation projection on triggers
team_act = active.groupby(["team", "date"]).agg(sum_mu=("prior_pts", "sum"), n_act=("player", "size")).reset_index()
L = L.merge(team_act, left_on=["team_code", "date"], right_on=["team", "date"], how="left", suffixes=("", "_a"))
if "team_TI" in ev_m.columns:
    ti_map = ev_m[["date", "team", "team_TI"]].rename(columns={"team": "team_code"})
    L = L.merge(ti_map, on=["team_code", "date"], how="left")
L["scale"] = L["team_TI"] / L["sum_mu"]
L["mu_star"] = L["prior_pts"] * L["scale"]

# NB probability for rung threshold k
def p_nb(mu, k, r=R_DISP):
    # P(pts >= k) for integer pts with threshold k (ladder strikes are integers): 1 - P(pts <= k-1)
    p = r / (r + np.maximum(mu, 1e-3))
    return 1 - stats.nbinom.cdf(k - 1, r, p)

L["p_model"] = p_nb(L["mu_star"].values, L["k"].values)

L_trig = L[L["trigger_team_date"] & (L["minutes"] > 0) & (L["dnp"] == False)].copy()
L_trig["price_band"] = pd.cut(L_trig["ask"], [0, 0.1, 0.3, 0.5, 0.7, 0.9, 1.0], include_lowest=True).astype(str)

# lowest-ask rung per player/event
lowest = (L_trig.sort_values("ask").groupby(["event", "player_code"], as_index=False).head(1))

def summ(d, label, col="net_yes", price="ask"):
    if len(d) == 0:
        return {"label": label, "n": 0}
    roi = d[col].sum() / (d[price] + d["fee"]).sum()
    games = d["event"].unique()
    idx = {g: d.index[d["event"] == g].values for g in games}
    boots = []
    for _ in range(500):
        pick = RNG.choice(games, size=len(games), replace=True)
        ii = np.concatenate([idx[x] for x in pick])
        boots.append(d.loc[ii, col].sum() / (d.loc[ii, price] + d.loc[ii, "fee"]).sum())
    lo, hi = np.percentile(boots, [2.5, 97.5])
    sd = np.std(boots) + 1e-12
    return {"label": label, "n": int(len(d)), "n_games": int(len(games)),
            "n_dates": int(d["date"].nunique()), "hit_rate": float(d["y"].mean()),
            "mean_ask": float(d[price].mean()), "fee_adj_roi": float(roi),
            "roi_ci95_game_cluster": [float(lo), float(hi)], "t_cluster": float(roi / sd)}


looks = []
looks.append(summ(lowest, "F3|trigger|lowest_ask_rung_per_player|YES"))
looks.append(summ(L_trig, "F3|trigger|all_rungs|YES"))
looks.append(summ(L_trig[L_trig["ask"] >= 0.85], "F3|trigger|ask>=0.85|YES"))
edge = L_trig[(L_trig["p_model"] - L_trig["ask"]) >= 0.03]
looks.append(summ(edge, "F3|trigger|NB_edge>=0.03|YES"))
edge_mid = L_trig[(L_trig["p_model"] - L_trig["mid"]) >= 0.03]
looks.append(summ(edge_mid, "F3|trigger|NB_edge_vs_mid>=0.03|YES"))
looks.append(summ(L[~L["trigger_team_date"] & L["minutes"].notna() & (L["minutes"] > 0)], "F3|notrigger|all_rungs|YES"))
band = []
for b, d in L_trig.groupby("price_band"):
    band.append({"band": b, **{k: v for k, v in summ(d, f"band {b}").items() if k != "label"}})

R = pd.DataFrame([x for x in looks if x.get("n", 0) > 0])
if len(R):
    p2 = 2 * stats.norm.sf(np.abs(R["t_cluster"].values))
    m = len(R)
    ordr = np.argsort(p2)
    qs = np.minimum.accumulate((p2[ordr] * m / np.arange(1, m + 1))[::-1])[::-1]
    qv = np.empty(m)
    qv[ordr] = np.clip(qs, 0, 1)
    R["p_two"] = p2
    R["bh_q"] = qv
R.to_csv(OUT / "f3_looks.csv", index=False)
pd.DataFrame(band).to_csv(OUT / "f3_price_bands.csv", index=False)
L_trig[["event", "date", "name", "ticker", "k", "ask", "mid", "y", "p_model", "mu_star", "fee", "net_yes"]].to_csv(
    OUT / "f3_trigger_rungs.csv", index=False)

summary = {
    "settled_pts_ladder_rows": int(len(L)),
    "settled_dates": int(L["date"].nunique()),
    "settled_events": int(L["event"].nunique()),
    "box_name_date_match_rate": round(match_rate, 4),
    "kalshi_implied_team_points_rows": int(len(ev_m)),
    "dec_scratch_trigger_player_dates": int(len(trig)),
    "trigger_team_dates": int(len(trig_keys)),
    "trigger_ladder_rows": int(len(L_trig)),
    "trigger_players": int(L_trig["name"].nunique()),
    "trigger_events": int(L_trig["event"].nunique()),
    "conservation_check_TI_minus_active_prior_mean": float((team_act.merge(ev_m, on=["team", "date"], how="inner").eval("team_TI - sum_mu")).mean()),
    "R_DISP": R_DISP,
}
(OUT / "f3_summary.json").write_text(json.dumps(summary, indent=1, default=str))
print(json.dumps(summary, indent=1, default=str))
print(R.round(4).to_string() if len(R) else "no looks")
print(pd.DataFrame(band).round(4).to_string() if band else "no bands")
