import sqlite3, json, math, os, glob
import numpy as np
import pandas as pd
from scipy import stats

HOLDOUT_START = "2026-12-28"

def cluster_stats(df, ask_col="ask", y_col="y", game_col="game_key"):
    n = len(df)
    if n < 15:
        return None
    g = df.groupby(game_col, observed=True).agg(
        s_r=(y_col, lambda s: float(s.sum())),
        s_a=(ask_col, lambda s: float(s.sum())),
        cnt=(y_col, "size"),
    )
    G = len(g)
    if G < 4:
        return None
    hit = g["s_r"].sum() / n
    ask = g["s_a"].sum() / n
    diff = hit - ask
    resid = (g["s_r"] - g["s_a"]) - g["cnt"] * diff
    var = (G / max(G - 1, 1)) * float((resid ** 2).sum()) / (n ** 2)
    se = math.sqrt(max(var, 1e-12))
    z = diff / se
    p_two = float(2 * stats.t.sf(abs(z), df=max(G - 1, 1)))
    p_pos = float(stats.t.sf(z, df=max(G - 1, 1)))
    return {
        "n": int(n), "n_games": int(G),
        "mean_ask": round(ask, 4), "hit": round(hit, 4),
        "edge_pp": round(diff * 100, 2), "se_pp": round(se * 100, 2),
        "z": round(z, 2), "p_two": p_two, "p_pos": p_pos
    }

# ==============================================================================
# PART A: Full real_kalshi_combos.jsonl leg-level join (all ref_id / ticker / order_id)
# ==============================================================================
placements = {} # key -> {slate_date, legs}
regrades = {}   # key -> {missed_set, void_set, graded_complete}
wins = set()

with open("data/real_kalshi_combos.jsonl") as f:
    for line in f:
        if not line.strip(): continue
        d = json.loads(line)
        ev = d.get("event", "")
        keys = [k for k in (d.get("id"), d.get("ref_id"), d.get("ticker"), d.get("market_ticker"), d.get("order_id"), d.get("tag")) if k]
        legs = d.get("legs")
        if not legs and d.get("legs_file") and os.path.exists(d["legs_file"]):
            try:
                with open(d["legs_file"]) as lf:
                    ld = json.load(lf)
                if isinstance(ld, list): legs = ld
                elif isinstance(ld, dict): legs = ld.get("legs")
            except Exception:
                pass
        if isinstance(legs, list) and legs and isinstance(legs[0], dict):
            sd = d.get("slate_date") or str(d.get("ts_pt") or d.get("placed_at") or d.get("ts_rfq") or "")[:10]
            rec = {"slate_date": sd, "legs": legs}
            for k in keys:
                placements[k] = rec
        if ev in ("missed_legs_final_regrade", "leg_grades_update"):
            ml = d.get("missed_legs_final") or d.get("new_missed_legs") or []
            vl = d.get("voided_legs") or []
            mset = {(item.get("ticker") or item.get("market_ticker") or "") if isinstance(item, dict) else str(item) for item in ml if item}
            vset = {(item.get("ticker") or item.get("market_ticker") or "") if isinstance(item, dict) else str(item) for item in vl if item}
            rrec = {"missed": mset, "void": vset, "complete": bool(d.get("graded_complete") or ev == "missed_legs_final_regrade")}
            for k in keys:
                regrades[k] = rrec
        if ev == "settlement" and d.get("won") is True:
            for k in keys:
                wins.add(k)

# Collect unique settled pre-holdout legs
leg_rows = {}
for k, prec in placements.items():
    rrec = regrades.get(k)
    is_win = k in wins
    if not rrec and not is_win:
        continue
    if rrec and not rrec["complete"] and not is_win:
        continue
    sd = prec["slate_date"]
    if not sd or sd >= HOLDOUT_START:
        continue
    mset = rrec["missed"] if rrec else set()
    vset = rrec["void"] if rrec else set()
    for lg in prec["legs"]:
        if not isinstance(lg, dict): continue
        ltk = lg.get("ticker") or lg.get("market_ticker")
        if not ltk or ltk in vset: continue
        ask = lg.get("live_ask") or lg.get("ask") or lg.get("side_ask")
        if ask is None: continue
        try: ask = float(ask)
        except: continue
        if not (0.80 <= ask <= 0.98): continue
        ser = ltk.split("-")[0]
        sp = "NBA" if "NBA" in ser else ("NHL" if "NHL" in ser else ("NFL" if "NFL" in ser else ("NCAAB" if "NCAAMB" in ser else ("NCAAF" if "NCAAF" in ser else "OTHER"))))
        bid = lg.get("live_bid") or lg.get("bid") or lg.get("side_bid")
        try: bid = float(bid) if bid is not None else np.nan
        except: bid = np.nan
        mp = lg.get("model_p") or lg.get("cal_p")
        try: mp = float(mp) if mp is not None else np.nan
        except: mp = np.nan
        leg_rows[ltk] = {
            "ticker": ltk, "sport": sp, "series": ser,
            "game_key": lg.get("game") or "-".join(ltk.split("-")[:2]),
            "ask": ask, "bid": bid, "spread": (ask - bid) if pd.notna(bid) else np.nan,
            "model_p": mp, "side": str(lg.get("side") or "").lower(),
            "is_prot": ser.endswith("PROT"),
            "y": 0.0 if ltk in mset else 1.0, "slate_date": sd,
        }

cdf = pd.DataFrame(list(leg_rows.values()))
print(f"=== FULL REAL_KALSHI_COMBOS SETTLED LEGS (>=0.80, pre-holdout): n={len(cdf)} ===")
if len(cdf) > 0:
    for sp, g in cdf.groupby("sport"):
        st = cluster_stats(g, "ask", "y", "game_key")
        print(f"  {sp:6s}: n={len(g):4d}, games={g['game_key'].nunique():3d}, dates={g['slate_date'].min()}..{g['slate_date'].max()}, st={st}")
    cdf.to_csv("research/creative/thin_markets/real_combos_legs_pre.csv", index=False)

# Also check NCAAF specifically in real_kalshi_combos (even if un-regraded or holdout)
ncaaf_all = []
for k, prec in placements.items():
    for lg in prec["legs"]:
        if isinstance(lg, dict) and "NCAAF" in str(lg.get("ticker") or ""):
            ncaaf_all.append((prec["slate_date"], lg.get("ticker"), lg.get("live_ask") or lg.get("ask"), k in regrades, k in wins))
print(f"  Total NCAAF leg mentions in placements: {len(ncaaf_all)}, unique tickers: {len({x[1] for x in ncaaf_all})}, in regrades: {sum(1 for x in ncaaf_all if x[3])}")

# ==============================================================================
# PART B: Per-Sport Model Accuracy & Coverage Audit (all 6 sports!)
# ==============================================================================
mcon = sqlite3.connect("file:data/master.db?mode=ro", uri=True)
print("\n=== MASTER.FORECASTS GRADED ACCURACY BY LEAGUE & MARKET (pre-holdout) ===")
f_rows = pd.read_sql_query("""
SELECT league, market, COUNT(*) as n,
       AVG(CASE WHEN (prob >= 0.5 AND y = 1) OR (prob < 0.5 AND y = 0) THEN 1.0 ELSE 0.0 END) as acc_all,
       AVG(CASE WHEN prob >= 0.85 THEN y END) as hit_p85,
       SUM(CASE WHEN prob >= 0.85 THEN 1 ELSE 0 END) as n_p85,
       AVG((prob - y)*(prob - y)) as brier,
       AVG(CASE WHEN nv_prob IS NOT NULL THEN (nv_prob - y)*(nv_prob - y) END) as brier_nv
FROM forecasts
WHERE y IS NOT NULL AND prob IS NOT NULL
  AND substr(COALESCE(start_utc, locked_at), 1, 10) < ?
GROUP BY league, market
HAVING COUNT(*) >= 50
ORDER BY league, n DESC
""", mcon, params=(HOLDOUT_START,))
mcon.close()
print(f_rows.to_string(index=False))

# Check data/lake season coverage for all 6 sports
print("\n=== DATA/LAKE SEASON COVERAGE BY SPORT ===")
for sp in ["nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"]:
    tables = sorted(glob.glob(f"data/lake/sport={sp}/table=*"))
    parts = []
    for t in tables:
        tname = os.path.basename(t).replace("table=", "")
        seasons = sorted([os.path.basename(s).replace("season=", "") for s in glob.glob(f"{t}/season=*")])
        parts.append(f"{tname}({len(seasons)}: {seasons[0]}..{seasons[-1]})" if seasons else tname)
    print(f"  {sp.upper():5s}: {', '.join(parts)}")
