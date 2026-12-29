import json, pandas as pd, numpy as np

from run_analysis import leg_side_ask  # CoS-066 side-correct ask

FLIPPED = {"401921688", "401917677", "401911216", "401909692"}
fc = pd.read_parquet("research/ncaab/ask_gap_diagnosis/fresh_contracts.parquet")
fc["game_id"] = fc["game_id"].astype(str)
fc = fc[(fc["series"] != "KXNCAAMBTEAMTOTAL") & (~fc["game_id"].isin(FLIPPED))].copy()
fc["spread_width"] = fc["ya"] - fc["yb"]

yes_df = fc.assign(leg_side="yes", ask=fc["ya"], hit=fc["outcome"].astype(int), p_mod=fc["p_model"])
no_df = fc.assign(leg_side="no", ask=fc["na"], hit=1-fc["outcome"].astype(int), p_mod=1-fc["p_model"])
legs = pd.concat([yes_df, no_df], ignore_index=True)

a80 = legs[legs["ask"] >= 0.80].copy()
a80["miss_conf"] = a80["tier"] == "missing_conf"
a80["mg_lt5"] = a80["min_games"] < 5
a80["w_gt7"] = a80["spread_width"] > 0.07
a80["a90_p_lt80"] = (a80["ask"] >= 0.90) & (a80["p_mod"] < 0.80)

print("=== OVERLAP MATRIX (ask>=0.80, n=14770) ===")
for k in ["miss_conf", "mg_lt5", "w_gt7", "a90_p_lt80"]:
    s = a80[k]
    print(f"  {k:12s}: n={int(s.sum()):4d} games={a80.loc[s,'game_id'].nunique():3d} bust={100*(1-a80.loc[s,'hit'].mean()):5.2f}% imp={100*(1-a80.loc[s,'ask'].mean()):5.2f}%")

print("\n=== EXACT COMBINATIONS (miss_conf, mg_lt5, w_gt7) ===")
g = a80.groupby(["miss_conf", "mg_lt5", "w_gt7"]).agg(
    n=("hit","count"), games=("game_id","nunique"),
    bust=("hit", lambda x: round(100*(1-x.mean()), 2)),
    imp=("ask", lambda x: round(100*(1-x.mean()), 2)),
    mean_ask=("ask", lambda x: round(x.mean(), 3)),
)
print(g.to_string())

bad = a80[a80["miss_conf"] | a80["mg_lt5"] | a80["w_gt7"]]
print("\n=== FLAGGED GAMES ===")
print("series:", bad["series"].value_counts().to_dict())
games = pd.read_parquet("data/cbb/games.parquet")
games["game_id"] = games["game_id"].astype(str)
bg = games[games["game_id"].isin(bad["game_id"].unique())][["game_id","game_day","home_name","away_name","home_conference","away_conference","home_score","away_score"]]
print("distinct games flagged:", len(bg))
print(bg.head(15).to_string(index=False))

print("\n=== CHECK a90_p_lt80 CLEAN (excl miss_conf, mg_lt5, w_gt7) ===")
a90p = a80[a80["a90_p_lt80"]].copy()
a90p["any_bad"] = a90p["miss_conf"] | a90p["mg_lt5"] | a90p["w_gt7"]
print(a90p.groupby("any_bad").agg(n=("hit","count"), games=("game_id","nunique"), busts=("hit", lambda x: int((1-x).sum())), bust=("hit", lambda x: round(100*(1-x.mean()), 2)), imp=("ask", lambda x: round(100*(1-x.mean()), 2)), ask=("ask", lambda x: round(x.mean(), 3)), p_mod=("p_mod", lambda x: round(x.mean(), 3))).to_string())
print("series on clean a90_p_lt80:", a90p[~a90p["any_bad"]]["series"].value_counts().to_dict())
print("by series clean a90_p_lt80:")
print(a90p[~a90p["any_bad"]].groupby("series").agg(n=("hit","count"), busts=("hit", lambda x: int((1-x).sum())), bust=("hit", lambda x: round(100*(1-x.mean()), 2)), imp=("ask", lambda x: round(100*(1-x.mean()), 2))).to_string())

print("\n=== CHECK ask>=0.99 CLEAN (excl miss_conf, mg_lt5, w_gt7) ===")
a99 = a80[a80["ask"] >= 0.99].copy()
a99["any_bad"] = a99["miss_conf"] | a99["mg_lt5"] | a99["w_gt7"]
print(a99.groupby("any_bad").agg(n=("hit","count"), games=("game_id","nunique"), busts=("hit", lambda x: int((1-x).sum())), bust=("hit", lambda x: round(100*(1-x.mean()), 2)), imp=("ask", lambda x: round(100*(1-x.mean()), 2))).to_string())
print("clean ask>=0.99 by series:")
print(a99[~a99["any_bad"]].groupby("series").agg(n=("hit","count"), busts=("hit", lambda x: int((1-x).sum())), bust=("hit", lambda x: round(100*(1-x.mean()), 2))).to_string())

print("\n=== CLEAN ask>=0.80 OVERALL (excl miss_conf, mg_lt5, w_gt7) ===")
clean = a80[~(a80["miss_conf"] | a80["mg_lt5"] | a80["w_gt7"])].copy()
for lo, hi in [(0.80,0.85),(0.85,0.90),(0.90,0.95),(0.95,0.99),(0.99,1.01)]:
    s = clean[(clean["ask"]>=lo)&(clean["ask"]<hi)]
    fe = np.ceil(0.07*s["ask"]*(1-s["ask"])*100-1e-12)/100.0
    cost = s["ask"] + fe
    roi = 100*(s["hit"]-cost).sum()/cost.sum()
    print(f"  [{lo:.2f},{hi:.2f}) n={len(s):4d} g={s['game_id'].nunique():3d} bust={100*(1-s['hit'].mean()):5.2f}% imp={100*(1-s['ask'].mean()):5.2f}% ex={100*((1-s['hit'].mean())-(1-s['ask'].mean())):+5.2f}pp ceilROI={roi:+5.2f}%")

print("\n=== CHECK CLEAN BY SERIES x SIDE (ask>=0.80) ===")
for (ser, sd), s in clean.groupby(["series","leg_side"]):
    fe = np.ceil(0.07*s["ask"]*(1-s["ask"])*100-1e-12)/100.0
    cost = s["ask"] + fe
    roi = 100*(s["hit"]-cost).sum()/cost.sum()
    print(f"  {ser:20s} {sd:3s} n={len(s):4d} bust={100*(1-s['hit'].mean()):5.2f}% imp={100*(1-s['ask'].mean()):5.2f}% ex={100*((1-s['hit'].mean())-(1-s['ask'].mean())):+5.2f}pp ceilROI={roi:+5.2f}%")

print("\n=== CHECK real_kalshi_combos uniq_cal_ge_95 (n=46) ===")
settled = pd.read_parquet("research/ncaab/capture/settled_last_pretip.parquet")
settled = settled[settled["series"] != "KXNCAAMBTEAMTOTAL"].copy()
settled["game_id"] = settled["game_id"].astype(str)
s_map = settled.set_index("ticker")[["outcome","series","game_id","observed_at"]].to_dict("index")
rows = []
for line in open("data/real_kalshi_combos.jsonl"):
    d = json.loads(line)
    for leg in d.get("legs", []):
        if not isinstance(leg, dict): continue
        tk = str(leg.get("ticker",""))
        if not tk.startswith("KXNCAAMB") or tk.startswith("KXNCAAMBTEAMTOTAL") or tk not in s_map: continue
        info = s_map[tk]
        if str(info["game_id"]) in FLIPPED: continue
        cal_p = leg.get("cal_p")
        # CoS-066: same inclusion rule as before, priced with the bought-side ask
        # (ask_at_place is the YES quote even on NO legs).
        raw_ask = leg.get("ask_at_place") if leg.get("ask_at_place") is not None else leg.get("ask")
        ask = leg_side_ask(leg) if raw_ask is not None else None
        side = str(leg.get("side","")).lower()
        if cal_p is None or ask is None or side not in ("yes","no"): continue
        if float(cal_p) >= 0.95:
            out = int(info["outcome"])
            rows.append((tk, info["series"], side, float(ask), float(leg.get("model_p") or np.nan), float(cal_p), out if side=="yes" else 1-out, str(info["observed_at"])[:10]))
df = pd.DataFrame(rows, columns=["tk","ser","side","ask","mp","cp","hit","dt"]).drop_duplicates(["tk","side"])
print("n=", len(df), "dates:", df["dt"].value_counts().sort_index().to_dict())
print("series:", df["ser"].value_counts().to_dict())
print("ask q:", df["ask"].quantile([0,0.1,0.25,0.5,0.75,0.9,1]).to_dict())
print("hit%:", round(100*df["hit"].mean(), 2), "mean ask:", round(df["ask"].mean(), 3), "mean cal_p:", round(df["cp"].mean(), 3))
print("low-ask (<0.70) rows:", len(df[df["ask"]<0.70]))
print(df[df["ask"]<0.70].head(10).to_string(index=False))
