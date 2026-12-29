#!/usr/bin/env python3
"""FBQ-792 F3: Dec-2026 NBA rebounds real-ask panel (quote_time_log + results.jsonl).
Latest pregame NO quote per ticker joined to results.jsonl outcome and to strictly-prior
box_all 2026-27 mean reb (frozen r-only model from F2, mu=mean_stat). Real-vig: Kalshi
mid/ask only; no translated prices. Writes f3_metrics.json + f3_preds.csv to CWD.
"""
import json, math, glob
from pathlib import Path
import numpy as np
import pandas as pd
import pickle
from scipy.special import gammaincc

OUT = Path(".")
R_FROZEN = 0.25  # fitted dispersion from F2 train

def fee(p):
    return math.ceil(7 * p * (1 - p)) / 100.0

# ---------- 1. prior mean reb from box_all 2026-27 (strictly prior) ----------
with open("research/freebuff_runs/fbq491_work/box_all.pkl", "rb") as fh:
    box = pickle.load(fh)
box = box.reset_index(drop=True)
box["date_et"] = pd.to_datetime(box["date_et"])
b27 = box[box["season_label"] == "2026-27"].copy()
b27 = b27.sort_values("date_et")
# strictly-prior season-to-date mean reb per player (name)
b27["pri_mean_reb"] = b27.groupby("name")["reb"].transform(lambda s: s.shift(1).expanding().mean())
b27["pri_games"] = b27.groupby("name").cumcount()
player_prior = b27.sort_values("date_et").groupby(["gid", "name"], as_index=False).tail(1)[
    ["gid", "name", "pri_mean_reb", "pri_games", "team", "opp", "date_et"]]

# ---------- 2. quote_time_log: latest pregame NO rebound quote per ticker ----------
cols = ["snapshot_id", "snapshot_ts_utc", "ticker", "player", "team", "game_date_pt",
        "line", "side", "bid", "ask", "mid", "no_bid", "no_ask", "ask_valid",
        "game_id", "market_status", "minutes_to_tip"]
frames = []
for f in sorted(glob.glob("research/model_continuous/quote_time_log/log/snap_*.parquet")):
    t = pd.read_parquet(f, columns=cols)
    frames.append(t)
qt = pd.concat(frames, ignore_index=True)
del frames
from scipy.special import betainc
qt = qt[qt["ticker"].astype(str).str.startswith("KXNBAREB")].copy()
qt = qt[qt["side"] == "no"].copy()
qt = qt[qt["ask_valid"] == True]
qt = qt[qt["market_status"].astype(str) == "active"]
qt["snapshot_ts_utc"] = pd.to_datetime(qt["snapshot_ts_utc"])
qt["minutes_to_tip"] = pd.to_numeric(qt["minutes_to_tip"], errors="coerce")
qt = qt[qt["minutes_to_tip"] > 0]
# latest pregame snapshot per ticker
qt = qt.sort_values("snapshot_ts_utc").groupby("ticker", as_index=False).tail(1)
qt["line"] = pd.to_numeric(qt["line"], errors="coerce")
qt["ask"] = pd.to_numeric(qt["ask"], errors="coerce")
qt["mid"] = pd.to_numeric(qt["mid"], errors="coerce")
qt["game_id"] = qt["game_id"].astype(str)
print("unique pregame NO rebound tickers:", len(qt), "dates:", sorted(qt.game_date_pt.dropna().unique())[:3], "..",
      sorted(qt.game_date_pt.dropna().unique())[-3:], "n dates", qt.game_date_pt.nunique())

# ---------- 3. outcomes from results.jsonl ----------
res = []
with open("research/forward_tracker/results.jsonl") as fh:
    for line in fh:
        o = json.loads(line)
        if o["ticker"].startswith("KXNBAREB"):
            res.append(o)
res = pd.DataFrame(res)
res = res[res["status"] == "finalized"]
res["hit_no"] = (res["result"] == "no").astype(int)
print("results.jsonl REB tickers:", len(res))

m = qt.merge(res[["ticker", "hit_no", "result"]], on="ticker", how="left")
print("matched to results:", m["hit_no"].notna().sum(), "of", len(m))

# ---------- 4. prior mean reb features ----------
m = m.merge(player_prior, left_on=["game_id", "player"], right_on=["gid", "name"], how="left")
print("matched to box prior mean:", m["pri_mean_reb"].notna().sum(), "of", len(m))

m = m.dropna(subset=["line", "ask", "mid", "hit_no", "pri_mean_reb"])
# restrict to games with box outcome window (through 12-23) for feature validity; use results for outcome
m["date"] = pd.to_datetime(m["game_date_pt"])
m = m.sort_values("date")

mu = m["pri_mean_reb"].clip(lower=0.1).values
k = np.floor(m["line"].values).astype(int)
p_model = gammaincc(k + 1, np.clip(mu, 1e-9, None))  # P(NB/Pois(r,mu) <= k), r large ~ Poisson-ish
# Use NB2 with r=0.25 for overdispersion:
from scipy.special import betainc
r = R_FROZEN
p = r / (r + mu)
p_model = betainc(r, k + 1, p)

ask = m["ask"].values.astype(float)
mid = m["mid"].values.astype(float)
hit = m["hit_no"].values.astype(float)

edge = p_model - ask
bet = edge > 0
f = np.array([fee(a) for a in ask])
profit = np.where(hit == 1, (1 - ask) - f, -ask)
bet_profit = profit[bet]
stake = ask[bet]
n_bet = int(bet.sum())
roi = float(bet_profit.sum() / stake.sum()) if stake.sum() > 0 else 0.0

brier_model = float(np.mean((p_model - hit) ** 2))
brier_mid = float(np.mean((mid - hit) ** 2))
eps = 1e-9
ll_m = float(-np.mean(hit * np.log(np.clip(p_model, eps, 1 - eps)) + (1 - hit) * np.log(np.clip(1 - p_model, eps, 1 - eps))))
ll_mid = float(-np.mean(hit * np.log(np.clip(mid, eps, 1 - eps)) + (1 - hit) * np.log(np.clip(1 - mid, eps, 1 - eps))))

preds = pd.DataFrame({
    "date": m["date"].dt.strftime("%Y-%m-%d").values, "gid": m["game_id"].values,
    "entity": m["player"].values, "team": m.get("team_x", m.get("team")).values,
    "line": m["line"].values, "side": "NO", "ask": ask, "fair": mid, "hit": hit.astype(int),
    "p_model": p_model, "p_market": mid, "actual": np.nan,
})
preds.to_csv("f3_preds.csv", index=False)

metrics = {
    "fold": "F3", "cell": "NO_all", "model": "nb2_ronly_frozen_from_F2",
    "n": int(len(m)), "n_dates": int(m["game_date_pt"].nunique()),
    "n_bets": n_bet, "hit_rate": float(hit.mean()),
    "p_model_mean": float(p_model.mean()), "p_market_mean": float(mid.mean()),
    "brier_model": brier_model, "brier_market": brier_mid, "dBrier": brier_mid - brier_model,
    "logloss_model": ll_m, "logloss_market": ll_mid, "dLogLoss": ll_mid - ll_m,
    "roi": roi, "pl": float(bet_profit.sum()), "stake": float(stake.sum()),
    "ask_mean": float(ask.mean()),
}
print(json.dumps(metrics, indent=2))
with open("f3_metrics.json", "w") as fh:
    json.dump(metrics, fh, indent=2)
print("wrote f3_metrics.json, f3_preds.csv")
