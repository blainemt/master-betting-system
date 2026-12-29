# Leave-one-game-out same-team Gaussian copula vs independence (paper only).
# Pre-stated success: pooled held-out-game delta logloss (copula - independence) < 0 with
# game-clustered 95% bootstrap CI excluding 0, AND copula better in >=7/10 held-out games.
import json, random, math
exec(open('base.py').read())
rows = [r for r in train_menu + test_menu if r["side"] == "yes"]  # yes/over only; yes+no of one ticker are mechanically anti-correlated
games = sorted({r["event_id"] for r in rows if r["event_id"]})
out = []
for g in games:
    tr = [r for r in rows if r["event_id"] != g]
    te = [r for r in rows if r["event_id"] == g]
    rho = pair_corr(tr, same_team)["rho"] or 0.0
    # mean residual on training (marginal bias) for a calibrated-independence arm
    s = pair_joint_scores(te, rho, same_team)
    if not s.get("n_pairs"): continue
    s.update(game=g, rho_train=rho, date=te[0]["date"])
    out.append(s)
for s in out:
    print(s["date"], s["game"], s["n_pairs"], round(s["rho_train"],4), round(s["both_hit_rate"],4), round(s["mean_p_ind"],4), round(s["mean_p_cop"],4), round(s["delta_logloss_cop_minus_ind"],5))
N = sum(s["n_pairs"] for s in out)
pooled = sum(s["delta_logloss_cop_minus_ind"]*s["n_pairs"] for s in out)/N
wins = sum(s["delta_logloss_cop_minus_ind"] < 0 for s in out)
random.seed(7); bs=[]
for _ in range(4000):
    smp=[random.choice(out) for _ in out]; n=sum(x["n_pairs"] for x in smp)
    bs.append(sum(x["delta_logloss_cop_minus_ind"]*x["n_pairs"] for x in smp)/n)
bs.sort(); ci=(bs[100],bs[3899])
hit=sum(s["both_hit_rate"]*s["n_pairs"] for s in out)/N
pi=sum(s["mean_p_ind"]*s["n_pairs"] for s in out)/N; pc=sum(s["mean_p_cop"]*s["n_pairs"] for s in out)/N
res=dict(games=len(out),pairs=N,pooled_delta=pooled,ci95=ci,wins=wins,both_hit=hit,mean_p_ind=pi,mean_p_cop=pc,
  success=bool(pooled<0 and ci[1]<0 and wins>=7), per_game=out)
print(json.dumps({k:v for k,v in res.items() if k!='per_game'},indent=1))
json.dump(res,open('result.json','w'),indent=1)
