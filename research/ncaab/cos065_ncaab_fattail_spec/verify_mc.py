import pandas as pd
FLIPPED = {"401921688", "401917677", "401911216", "401909692"}
fc = pd.read_parquet("research/ncaab/ask_gap_diagnosis/fresh_contracts.parquet")
fc["game_id"] = fc["game_id"].astype(str)
fc = fc[(fc["series"] != "KXNCAAMBTEAMTOTAL") & (~fc["game_id"].isin(FLIPPED))].copy()
fc["spread_width"] = fc["ya"] - fc["yb"]
yes_df = fc.assign(leg_side="yes", ask=fc["ya"], hit=fc["outcome"].astype(int), p_mod=fc["p_model"])
no_df = fc.assign(leg_side="no", ask=fc["na"], hit=1-fc["outcome"].astype(int), p_mod=1-fc["p_model"])
legs = pd.concat([yes_df, no_df], ignore_index=True)
a80 = legs[(legs["ask"] >= 0.80) & (legs["tier"] == "missing_conf") & (legs["hit"] == 0)].copy()
print("missing_conf busted legs:", len(a80), "games:", a80["game_id"].nunique())
print(a80.groupby(["game_id","series","leg_side"]).agg(n=("hit","count"), min_st=("strike","min"), max_st=("strike","max"), mean_ask=("ask","mean"), mean_w=("spread_width","mean"), h=("home_score","first"), a=("away_score","first"), mg=("min_games","first")).head(25).to_string())
print("\n=== CHECK CLEAN ask>=0.99 TOTAL BUSTS (11 rows) ===")
clean99 = legs[(legs["ask"]>=0.99)&(legs["tier"]!="missing_conf")&(legs["min_games"]>=5)&(legs["spread_width"]<=0.07)&(legs["series"]=="KXNCAAMBTOTAL")&(legs["hit"]==0)]
print(clean99[["pt_date","ticker","leg_side","strike","ask","ya","yb","p_mod","home_score","away_score","is_ot" if "is_ot" in clean99.columns else "neutral"]].to_string(index=False))
