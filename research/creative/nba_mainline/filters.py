"""Pre-registered NBA selective filters, walk-forward OOS seasons 2025 and 2026, BH correction."""
import pandas as pd, numpy as np, json
from math import sqrt
from scipy.stats import binomtest

oos = pd.read_parquet("research/creative/nba_mainline/oos_preds.parquet")
oos["hit_fav"] = oos.fav_hit.astype(bool)
oos["is_home"] = (oos.home_away.astype(str).str.lower()=="home").astype(int)
oos["form_gap"] = oos.stat10 - oos.line
# model side
oos["gb_over"] = oos.p_gb >= 0.5
oos["agree"] = oos.gb_over == oos.fav_over
oos["lr_agree"] = (oos.p_lr >= 0.5) == oos.fav_over
# movement agrees with favorite: if fav over, p_over rose; if fav under, p_over fell
oos["move_agree"] = np.where(oos.fav_over, oos.p_move > 0.005, oos.p_move < -0.005)
oos["move_against"] = np.where(oos.fav_over, oos.p_move < -0.005, oos.p_move > 0.005)
oos["fav_under"] = ~oos.fav_over
oos["min_stable"] = (oos.min3 - oos.min_ewm10).abs() <= 2
oos["starter"] = oos.starter_now == 1
oos["low_vac"] = oos.vacated_min.fillna(0) <= 5
oos["high_vac"] = oos.vacated_min.fillna(0) >= 15
oos["rested"] = oos.rest_days.fillna(1) >= 2
oos["b2b"] = oos.b2b == 1
oos["low_travel"] = oos.travel_miles.fillna(0) < 500
oos["ref_known"] = oos.crew_z.notna()

# strength cutoffs from each season's own distribution would leak coverage; use pooled OOS rank within season
oos["str_pct"] = oos.groupby("season").strength.rank(ascending=False, pct=True)

rules = []
def add(name, mask):
    rules.append((name, mask))

for cov, lab in [(0.35,"top35"), (0.25,"top25"), (0.10,"top10"), (0.05,"top05")]:
    base = oos.str_pct <= cov
    add(f"fav_{lab}", base)
    add(f"fav_{lab}_threes", base & (oos.market=="player_threes"))
    add(f"fav_{lab}_ast", base & (oos.market=="player_assists"))
    add(f"fav_{lab}_reb", base & (oos.market=="player_rebounds"))
    add(f"fav_{lab}_pts", base & (oos.market=="player_points"))
    add(f"fav_{lab}_under", base & oos.fav_under)
    add(f"fav_{lab}_over", base & ~oos.fav_under)
    add(f"fav_{lab}_agree_gb", base & oos.agree)
    add(f"fav_{lab}_agree_lr", base & oos.lr_agree)
    add(f"fav_{lab}_move_agree", base & oos.move_agree)
    add(f"fav_{lab}_not_move_against", base & ~oos.move_against)
    add(f"fav_{lab}_starter", base & oos.starter)
    add(f"fav_{lab}_min_stable", base & oos.min_stable)
    add(f"fav_{lab}_low_vac", base & oos.low_vac)
    add(f"fav_{lab}_rested", base & oos.rested)
    add(f"fav_{lab}_home", base & (oos.is_home==1))
    add(f"fav_{lab}_threes_under", base & (oos.market=="player_threes") & oos.fav_under)
    add(f"fav_{lab}_threes_agree", base & (oos.market=="player_threes") & oos.agree)
    add(f"fav_{lab}_threes_starter", base & (oos.market=="player_threes") & oos.starter)
    add(f"fav_{lab}_agree_starter", base & oos.agree & oos.starter)
    add(f"fav_{lab}_agree_minstable", base & oos.agree & oos.min_stable)

rows=[]
for name, mask in rules:
    sub = oos[mask]
    if len(sub) < 80:
        continue
    acc = float(sub.hit_fav.mean())
    by = {int(s): (int(len(g)), round(float(g.hit_fav.mean()),4)) for s,g in sub.groupby("season")}
    # one-sided test vs 0.75? No: test whether acc exceeds the unfiltered favorite at same? 
    # We care about reaching 75. Also test improvement vs market favorite baseline of all games is not the right null.
    # Test H0: accuracy <= 0.75, one-sided greater. If p small, rule beats 75.
    k = int(sub.hit_fav.sum()); n = int(len(sub))
    p_vs_75 = binomtest(k, n, 0.75, alternative="greater").pvalue
    # stability: both seasons
    stable = all(v[1] >= 0.70 for v in by.values()) and len(by)==2
    rows.append(dict(rule=name, n=n, acc=round(acc,4), coverage_of_oos=round(n/len(oos),4),
                     by_season=by, p_gt_75=p_vs_75, both_seasons_ge_70=stable))

res = pd.DataFrame(rows).sort_values("acc", ascending=False)
# BH on p_gt_75
m = len(res)
order = res.p_gt_75.rank(method="first")
res = res.sort_values("p_gt_75")
res["bh_q"] = (res.p_gt_75 * m / np.arange(1, m+1)).clip(upper=1)
res["bh_q"] = res.bh_q[::-1].cummin()[::-1]
res = res.sort_values("acc", ascending=False)
print("rules tested", m, "oos n", len(oos))
print(res.head(25).to_string(index=False))
print("--- any acc>=0.75 ---")
print(res[res.acc>=0.75].to_string(index=False))
print("--- best by coverage band ---")
res.to_json("research/creative/nba_mainline/filter_results.json", orient="records", indent=1)
print("max acc", res.acc.max(), res.iloc[0].rule, res.iloc[0].n)
