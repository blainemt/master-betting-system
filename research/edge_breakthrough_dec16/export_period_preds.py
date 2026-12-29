import pandas as pd, os
H=os.path.dirname(os.path.abspath(__file__))
L=pd.read_parquet(H+"/periods_legs.parquet")
L["date"]=L.gamedate.dt.strftime("%Y-%m-%d")
def save(name,g,price):
    g.assign(outcome=g.hit,p_market=price,p_model=price)[["outcome","date","gid","p_market","p_model","ticker","sport","mtype","side"]].to_csv(H+f"/preds_m2_{name}.csv",index=False)
c=lambda s,m,sd,b: L[(L.sport==s)&(L.mtype==m)&(L.side==sd)&(L.band==b)]
g=c("NHL","WINNER","YES","(0.4, 0.6]"); save("taker_NHL_period_winner_YES_40_60",g,g.ask_s)
g=c("NBA","TOTAL","NO","(0.9, 1.0]"); save("taker_NBA_period_total_NO_90up",g,g.ask_s)
g=L; save("taker_all_period_legs",g,g.ask_s)
for (s,m,sd,b,nm) in [("NBA","SPREAD","YES","(0.0, 0.1]","NBA_spread_YES_lt10"),("NBA","WINNER","YES","(0.0, 0.1]","NBA_winner_YES_lt10"),("NBA","TOTAL","NO","(0.0, 0.1]","NBA_total_NO_lt10"),("NBA","TOTAL","NO","(0.9, 1.0]","NBA_total_NO_90up")]:
    g=c(s,m,sd,b); save("maker_fullfill_"+nm,g,g.bid_s)
print("ok")
