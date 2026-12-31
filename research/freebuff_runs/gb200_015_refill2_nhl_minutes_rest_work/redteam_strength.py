#!/usr/bin/env python3
"""Red-team the NEW refill2 pregame team-strength signal on real discovery rows."""
import json
import numpy as np
import pandas as pd
import scan_family1_real as F1
import sched2 as S
import common2 as C

d = F1.enrich_real()
B = pd.concat([d, F1.make_feats(d)], axis=1)
# add prior rest dims for adjustment
has = B.subject_team.notna()
B["f_three4_own"] = np.where(~has, "na", np.where(B.s_three4 == 1, "yes", "no"))
B["f_any_b2b_game"] = np.where(B.g_any_b2b == 1, "yes", "no")
B["f_three4_game"] = np.where(B.g_any_three4 == 1, "yes", "no")
disc = B[B.is_holdout == 0].copy().reset_index(drop=True)
_dates = sorted(disc.placed_date.unique())
_c1, _c2 = _dates[len(_dates)//3], _dates[(2*len(_dates))//3]
disc["fold"] = np.where(disc.placed_date < _c1, "F1", np.where(disc.placed_date < _c2, "F2", "F3"))


def blk(g):
    if len(g) == 0:
        return {"n": 0}
    st = C.cluster_stats(g, "y", "game_key")
    st["p_date"] = round(C.date_p(g, "placed_date"), 4) if g.placed_date.nunique() > 1 else None
    st["fold_stable"] = bool(C.fold_info(g)["fold_stable"])
    vc = g.placed_date.value_counts()
    st["date_conc"] = {"n_dates": int(g.placed_date.nunique()),
                       "max_date": str(vc.index[0]),
                       "max_date_share": round(float(vc.iloc[0] / len(g)), 3)}
    loans = []
    for dt in sorted(g.placed_date.unique()):
        gg = g[g.placed_date != dt]
        if len(gg) >= 15 and gg.game_key.nunique() >= 4:
            st2 = C.cluster_stats(gg, "y", "game_key")
            loans.append((round(st2["edge"], 4), round(st2["p_cons"], 4)))
    st["loo_edge_minmax"] = [min(x[0] for x in loans), max(x[0] for x in loans)] if loans else None
    st["loo_p_max"] = max(x[1] for x in loans) if loans else None
    ex = g[g.placed_date != "2026-11-28"]
    st["excl_1128"] = {k: C.cluster_stats(ex, "y", "game_key").get(k) for k in
                       ("n", "hit", "price", "edge", "p_cons", "games")} if len(ex) else {"n": 0}
    # team concentration
    st["top_teams"] = g.subject_team.value_counts().head(5).to_dict()
    st["n_teams"] = int(g.subject_team.nunique())
    # per-date edge sign
    de = g.groupby("placed_date").apply(lambda x: float(x.y.mean()), include_groups=False)
    st["date_edge_pos_share"] = round(float((de > 0).mean()), 3)
    st["n_dates_pos"] = int((de > 0).sum())
    st["n_dates_total"] = int(len(de))
    return st


out = {}
for nm, m in [
    ("strength_hi", disc.f_subj_win10_bin == "hi"),
    ("strength_lo", disc.f_subj_win10_bin == "lo"),
    ("strength_hi_prop_pts", (disc.f_subj_win10_bin == "hi") & (disc.f_market == "prop_pts")),
    ("strength_hi_three4game", (disc.f_subj_win10_bin == "hi") & (disc.f_three4_game == "yes")),
    ("win_gap_fav2", disc.f_win_gap_bin == "fav2"),
    ("gd_gap_heavy_fav", disc.f_gd_gap_bin == "heavy_fav"),
    ("gd_gap_even", disc.f_gd_gap_bin == "even"),
    ("gd_gap_heavy_dog", disc.f_gd_gap_bin == "heavy_dog"),
    ("last_W", disc.f_last_result == "W"),
    ("last_L", disc.f_last_result == "L"),
]:
    out[nm] = blk(disc[m])

# adjusted OLS strength_hi controlling price, rest, market, venue
sd = disc[disc.s_pre_win10.notna()].copy().reset_index(drop=True)
sd["price_c"] = sd["price"]
sd["_hi"] = (sd.f_subj_win10_bin == "hi").astype(float)
sd["_lo"] = (sd.f_subj_win10_bin == "lo").astype(float)
sd["_t4"] = (sd.f_three4_own == "yes").astype(float)
sd["_b2b"] = (sd.f_b2b == "b2b").astype(float)
sd["_away"] = (sd.f_home_away == "away").astype(float)
for m in ["prop_goal", "total", "spread", "alt_spread", "team_total", "moneyline", "prop_ast"]:
    sd[f"m_{m}"] = (sd["f_market"] == m).astype(float)
xs = ["price_c", "_hi", "_lo", "_t4", "_b2b", "_away", "m_prop_goal", "m_total",
      "m_spread", "m_alt_spread", "m_team_total", "m_moneyline", "m_prop_ast"]
out["adjusted_ols"] = S.ols_cluster(sd, "y", xs, cluster="game_key")

# within-rest stratification of strength_hi
strata = {}
for lv in ["b2b", "no_b2b"]:
    ss = disc[disc.f_b2b == lv]
    a = ss[ss.f_subj_win10_bin == "hi"]
    b = ss[ss.f_subj_win10_bin == "lo"]
    strata[lv] = {"hi": {"n": int(len(a)), "edge": round(float(a.y.mean()), 4) if len(a) else None},
                  "lo": {"n": int(len(b)), "edge": round(float(b.y.mean()), 4) if len(b) else None}}
out["strength_by_b2b"] = strata
# strength x market edges
mk = {}
for m in ["prop_pts", "prop_goal", "total", "spread", "alt_spread", "prop_ast"]:
    ss = disc[disc.f_market == m]
    mk[m] = {lv: {"n": int(len(g)), "edge": round(float(g.y.mean()), 4)}
             for lv, g in ss.groupby("f_subj_win10_bin") if lv != "na"}
out["strength_by_market"] = mk
json.dump(out, open("redteam_strength.json", "w"), indent=2, default=str)
print(json.dumps(out, indent=2, default=str)[:6000])
