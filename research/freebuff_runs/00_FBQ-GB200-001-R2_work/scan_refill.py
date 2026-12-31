#!/usr/bin/env python3
"""GB200-001 refill pass 2 -- discovery scan + red-team diagnostics (NBA 80-95% band).

NEW variants only (new dimensions + 3-way pre-specified cells) plus red-team diagnostics
of the earlier GB200-001 candidates. HOLD DISCLIPLINE: only is_holdout==0 rows are
used for every statistic here; rules are frozen to frozen_rules.json before holdout is read.
"""
import hashlib
import json
import math
from pathlib import Path
import numpy as np
import pandas as pd

from refill_defs import (BASE, NEW_DIMS, KEY_DIMS, add_folds, bh_mask, cluster_stats,
                         cluster_stats_both, fold_info, load_kalshi_nba, load_real_band_all,
                         logo_worst, lodo_worst)

WORK = Path("/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-001-R2_work")
WORK.mkdir(parents=True, exist_ok=True)
pd.set_option("display.width", 260)

# ===================================================================== REAL LEGS
allreal = load_real_band_all()
disc = allreal[allreal.is_holdout == 0].copy()
assert disc.placed_date.max() < "2026-12-28", "discovery slice leaked holdout date"
assert (disc.is_holdout == 0).all()
disc, fold_map = add_folds(disc, disc.placed_date.unique())
print("REAL discovery:", len(disc), "rows,", disc.game_key.nunique(), "games,", disc.placed_date.nunique(),
      "dates; folds:", fold_map)

rows = []


def eval_cell(g, depth, dims, rule, family="new_real", meta_extra=None):
    if len(g) < 30 or g.game_key.nunique() < 5:
        return None
    st = cluster_stats_both(g)
    fi = fold_info(g)
    r = {"family": family, "depth": depth, "dims": dims, "rule": rule,
         "n": st["n"], "hits": st["hits"], "hit": round(st["hit"], 4),
         "price": round(st["price"], 4), "edge": round(st["edge"], 4),
         "se": round(st["se"], 4) if np.isfinite(st["se"]) else None,
         "p2": round(st["p2"], 4) if np.isfinite(st["p2"]) else None,
         "p2_date": round(st["p2_date"], 4) if np.isfinite(st["p2_date"]) else None,
         "p2_cons": round(st["p2_cons"], 4) if np.isfinite(st["p2_cons"]) else None,
         "games": st["games"], "dates": st["dates"],
         "folds_valid": fi["folds_valid"], "folds_same_sign": fi["folds_same_sign"],
         "fold_stable": fi["fold_stable"],
         "edge_F1": round(fi["edge_F1"], 4) if np.isfinite(fi["edge_F1"]) else None,
         "edge_F2": round(fi["edge_F2"], 4) if np.isfinite(fi["edge_F2"]) else None,
         "edge_F3": round(fi["edge_F3"], 4) if np.isfinite(fi["edge_F3"]) else None,
         "n_F1": fi["n_F1"], "n_F2": fi["n_F2"], "n_F3": fi["n_F3"],
         "direction": "keep" if st["edge"] > 0 else "avoid"}
    if meta_extra:
        r.update(meta_extra)
    rows.append(r)
    return r


# --- NEW one-way dimensions
for dim in NEW_DIMS:
    for lv in sorted(disc[dim].astype(str).unique()):
        if lv in ("unk", "no_model", "na", "nan"):
            continue
        eval_cell(disc[disc[dim].astype(str) == lv], "1way_new", dim, f"{dim}={lv}")

# --- NEW two-way: new dim x key dim
for nd in NEW_DIMS:
    for kd in KEY_DIMS:
        if nd == kd:
            continue
        sub = disc.groupby([nd, kd], observed=True).size()
        for (v1, v2), cnt in sub.items():
            if cnt < 30 or str(v1) in ("unk", "no_model", "na", "nan") or str(v2) in ("unk", "nan"):
                continue
            g = disc[(disc[nd].astype(str) == str(v1)) & (disc[kd].astype(str) == str(v2))]
            eval_cell(g, "2way_new", f"{nd}|{kd}", f"{nd}={v1} AND {kd}={v2}")

# --- Pre-specified NEW 3-way rules on existing dimensions
def m3_band80_85(x):
    return x.price < 0.85
def m3_prop_ptast(x):
    return x.mtype.isin(["prop_pts", "prop_ast"])
def m3_prop_3rb(x):
    return x.mtype.isin(["prop_3pt", "prop_reb"])
def m3_live(x):
    return x.live.fillna(False).astype(bool)
def m3_pregame(x):
    return ~x.live.fillna(False).astype(bool)
def m3_prot(x):
    return x.prot.fillna(False).astype(bool)
def m3_sr_some(x):
    return (x.base_start_rate_l10 > 0.001) & (x.base_start_rate_l10 < 0.5)
def m3_mp_lt80(x):
    return x.mp < 0.80
def m3_mp_90_95(x):
    return (x.mp >= 0.90) & (x.mp < 0.95)
def m3_price_85_90(x):
    return (x.price >= 0.85) & (x.price < 0.90)
def m3_totals(x):
    return x.mtype.isin(["total", "team_total"])
def m3_side_no(x):
    return x.side == "no"

T3 = [
    ("T3-1", "band80-85 AND prop_pts/ast AND pregame", lambda x: m3_band80_85(x) & m3_prop_ptast(x) & m3_pregame(x)),
    ("T3-2", "band80-85 AND prop_3pt/reb AND pregame", lambda x: m3_band80_85(x) & m3_prop_3rb(x) & m3_pregame(x)),
    ("T3-3", "band80-85 AND start_rate sometimes", lambda x: m3_band80_85(x) & m3_sr_some(x)),
    ("T3-4", "prot AND prop_pts/ast", lambda x: m3_prot(x) & m3_prop_ptast(x)),
    ("T3-5", "prot AND band80-85", lambda x: m3_prot(x) & m3_band80_85(x)),
    ("T3-6", "live/after-start AND prop_pts/ast", lambda x: m3_live(x) & m3_prop_ptast(x)),
    ("T3-7", "live/after-start AND mp<80", lambda x: m3_live(x) & m3_mp_lt80(x)),
    ("T3-8", "start_rate sometimes AND prop_pts/ast", lambda x: m3_sr_some(x) & m3_prop_ptast(x)),
    ("T3-9", "mp<80 AND price 85-90", lambda x: m3_mp_lt80(x) & m3_price_85_90(x)),
    ("T3-10", "side=no AND band80-85 AND pregame", lambda x: m3_side_no(x) & m3_band80_85(x) & m3_pregame(x)),
    ("T3-11", "prop_3pt/reb AND mp 90-95", lambda x: m3_prop_3rb(x) & m3_mp_90_95(x)),
    ("T3-12", "totals AND pregame AND price 85-90", lambda x: m3_totals(x) & m3_pregame(x) & m3_price_85_90(x)),
]
for key, text, fn in T3:
    g = disc[fn(disc)]
    eval_cell(g, "3way", key, f"{key}: {text}")

L = pd.DataFrame(rows)
valid = L["p2_cons"].notna()
m = int(valid.sum())
L["bh_pass"] = False
L.loc[valid, "bh_pass"] = bh_mask(L.loc[valid, "p2_cons"].values, q=0.10)
bonf = 0.05 / max(m, 1)
L["bonf_pass"] = L["p2_cons"] < bonf
L["usable_feature"] = ~L["rule"].str.contains("=unk|no_model|=na|f_mpdef=none", regex=True)
L["date_span_ok"] = L["dates"] >= 4
L["candidate_pass"] = (L["bh_pass"] & L["fold_stable"] & L["usable_feature"] &
                       L["date_span_ok"] & (L["edge"].abs() >= 0.015) &
                       (L["n"] >= 40) & (L["games"] >= 10))
L.to_csv(WORK / "real_refill_ledger.csv", index=False)
print("\nNEW REAL VARIANTS:", len(L), "valid_p", m, "BH-pass", int(L.bh_pass.sum()),
      "Bonf-pass", int(L.bonf_pass.sum()), "fold-stable", int(L.fold_stable.sum()),
      "candidate_pass", int(L.candidate_pass.sum()))
cols = ["rule", "n", "hit", "price", "edge", "p2_cons", "p2", "p2_date", "games", "dates",
        "folds_same_sign", "folds_valid", "fold_stable", "bh_pass", "bonf_pass", "candidate_pass"]
print("\nTOP NEW KEEP (BH pass / fold-stable / edge>0):")
kp = L[L.bh_pass & L.fold_stable & (L.edge > 0)].sort_values("edge", ascending=False)
print(kp[cols].head(20).to_string(index=False))
print("\nTOP NEW AVOID (BH pass / fold-stable / edge<0):")
av = L[L.bh_pass & L.fold_stable & (L.edge < 0)].sort_values("edge")
print(av[cols].head(20).to_string(index=False))
print("\nALL CANDIDATE_PASS:")
print(L[L.candidate_pass][cols].sort_values("edge").to_string(index=False))

# ===================================================================== RED-TEAM DIAGNOSTICS
rt_rows = []


def add_rt(key, desc, g, extra=None):
    if len(g) == 0:
        return
    st = cluster_stats_both(g)
    fi = fold_info(g)
    pos = st["edge"] > 0
    r = {"family": "redteam_real", "depth": "diag", "dims": key, "rule": f"{key}: {desc}",
         "n": st["n"], "hits": st["hits"], "hit": round(st["hit"], 4),
         "price": round(st["price"], 4), "edge": round(st["edge"], 4),
         "p2": round(st["p2"], 4) if np.isfinite(st["p2"]) else None,
         "p2_date": round(st["p2_date"], 4) if np.isfinite(st["p2_date"]) else None,
         "p2_cons": round(st["p2_cons"], 4) if np.isfinite(st["p2_cons"]) else None,
         "games": st["games"], "dates": st["dates"],
         "folds_valid": fi["folds_valid"], "folds_same_sign": fi["folds_same_sign"],
         "fold_stable": fi["fold_stable"],
         "edge_F1": round(fi["edge_F1"], 4) if np.isfinite(fi["edge_F1"]) else None,
         "edge_F2": round(fi["edge_F2"], 4) if np.isfinite(fi["edge_F2"]) else None,
         "edge_F3": round(fi["edge_F3"], 4) if np.isfinite(fi["edge_F3"]) else None,
         "n_F1": fi["n_F1"], "n_F2": fi["n_F2"], "n_F3": fi["n_F3"],
         "direction": "keep" if st["edge"] > 0 else "avoid",
         "logo_worst": round(logo_worst(g, positive=pos), 4),
         "lodo_worst": round(lodo_worst(g, positive=pos), 4),
         "top_date_share": round(g.groupby("placed_date").size().max() / len(g), 4)}
    if extra:
        r.update(extra)
    rt_rows.append(r)


# prior rule predicates
def r_keep1(x):
    return (x.price >= 0.92) & (x.price < 0.95) & (x.mp >= 0.80) & (x.mp < 0.85)
def r_keep2(x):
    return (x.price >= 0.89) & (x.price < 0.92) & (x.gap >= 0.02) & (x.gap < 0.05)
def r_prot(x):
    return x.prot.fillna(False).astype(bool)
def r_sr(x):
    return (x.base_start_rate_l10 > 0.001) & (x.base_start_rate_l10 < 0.5)
def r_live(x):
    return x.live.fillna(False).astype(bool)
def r_mp_lt80(x):
    return x.mp < 0.80
def r_prop_ptast(x):
    return x.mtype.isin(["prop_pts", "prop_ast"])
def r_band80_85(x):
    return x.price < 0.85
def r_mp90_95(x):
    return (x.mp >= 0.90) & (x.mp < 0.95)
def r_spread(x):
    return x.mtype == "spread"

add_rt("RT-baseline", "overall NBA 80-95 discovery", disc)
add_rt("RT-baseline-nov", "overall Nov (placed_date < 2026-12-01)", disc[disc.placed_date < "2026-12-01"])
add_rt("RT-baseline-dec", "overall Dec (placed_date >= 2026-12-01)", disc[disc.placed_date >= "2026-12-01"])

# 1) COMPOSITE avoid policy
avoid_d = r_prot(disc) | r_sr(disc) | r_live(disc) | r_mp_lt80(disc) | r_prop_ptast(disc) | r_band80_85(disc) | r_mp90_95(disc) | r_spread(disc)
add_rt("RT-composite", "drop all prior avoid-flagged (kept)", disc[~avoid_d])
add_rt("RT-composite-dropped", "prior avoid-flagged (dropped)", disc[avoid_d])
print("\nCOMPOSITE kept: LOGO worst", rt_rows[-2]["logo_worst"], "LODO worst", rt_rows[-2]["lodo_worst"],
      "top_date_share", rt_rows[-2]["top_date_share"])
for nm, fn in [("prot", r_prot), ("sr_sometimes", r_sr), ("live", r_live), ("mp_lt80", r_mp_lt80),
               ("prop_pts_ast", r_prop_ptast), ("band80_85", r_band80_85),
               ("mp90_95", r_mp90_95), ("spread", r_spread)]:
    a2 = avoid_d & ~fn(disc)
    add_rt(f"RT-drop-{nm}", f"composite kept after removing {nm} flag", disc[~a2])

# 2) Prior keep cells red-team
for key, fn in [("keep_band92_95_model80_85", r_keep1), ("keep_band89_92_gap2_5c", r_keep2)]:
    g = disc[fn(disc)]
    add_rt(f"RT-{key}", "prior BH keep cell", g)
    # mp definition sensitivity
    g2 = disc[(disc.price >= (0.92 if "band92" in key else 0.89)) &
              (disc.price < (0.95 if "band92" in key else 0.92))]
    if "band92" in key:
        add_rt("RT-keep1-calonly", "keep1 with cal_p only (no fill)", g2[(g2.cal_p >= 0.80) & (g2.cal_p < 0.85)])
        add_rt("RT-keep1-modelonly", "keep1 with model_p only (no fill)", g2[(g2.model_p >= 0.80) & (g2.model_p < 0.85)])
        add_rt("RT-keep1-band91-95", "keep1 widened band 0.91-0.95", disc[(disc.price >= 0.91) & (disc.mp >= 0.80) & (disc.mp < 0.85)])
        add_rt("RT-keep1-mp78-87", "keep1 widened mp 0.78-0.87", disc[(disc.price >= 0.92) & (disc.mp >= 0.78) & (disc.mp < 0.87)])
    else:
        add_rt("RT-keep2-gap1-6", "keep2 widened gap 1-6c", disc[(disc.price >= 0.89) & (disc.price < 0.92) & (disc.gap >= 0.01) & (disc.gap < 0.06)])
        add_rt("RT-keep2-gap2-5-allband", "keep2 gap 2-5c all band", disc[(disc.gap >= 0.02) & (disc.gap < 0.05)])

# 3) prot red-team: confounded with Dec 21-27?
late = disc[disc.placed_date >= "2026-12-21"]
add_rt("RT-prot-latewindow", "prot within Dec21-27 only", late[r_prot(late)])
add_rt("RT-prot-latewindow-unprot", "unprot within Dec21-27 only", late[~r_prot(late)])
for mk in ["prop_reb", "prop_3pt", "prop_pts", "prop_ast", "total", "team_total"]:
    gg = late[(late.mtype == mk) & r_band80_85(late) & (late.price >= 0.85)]
    if len(gg) >= 30:
        add_rt(f"RT-prot-{mk}-prot", f"prot within late window mtype={mk} price>=85", gg[r_prot(gg)])
        add_rt(f"RT-prot-{mk}-unprot", f"unprot within late window mtype={mk} price>=85", gg[~r_prot(gg)])

# 4) start_rate sometimes matched peers
for mk in ["prop_reb", "prop_3pt", "prop_pts", "prop_ast"]:
    gg = disc[(disc.mtype == mk) & r_band80_85(disc) & (disc.price >= 0.85)]
    add_rt(f"RT-sr-{mk}-some", f"start_rate sometimes in mtype={mk} price>=85", gg[r_sr(gg)])
    add_rt(f"RT-sr-{mk}-rest", f"not-sometimes in mtype={mk} price>=85", gg[~r_sr(gg)])

# 5) live matched peers
for mk in ["prop_reb", "prop_3pt", "prop_pts", "prop_ast", "total", "team_total"]:
    gg = disc[disc.mtype == mk]
    if len(gg) >= 50:
        add_rt(f"RT-live-{mk}-live", f"live/after-start mtype={mk}", gg[r_live(gg)])
        add_rt(f"RT-live-{mk}-pre", f"pregame mtype={mk}", gg[~r_live(gg)])

# 6) model<80 on model-covered rows vs 80-85
mcov = disc[disc.mp.notna()]
add_rt("RT-mcov-lt80", "mp<80 (model-covered rows)", mcov[r_mp_lt80(mcov)])
add_rt("RT-mcov-80-85", "mp 80-85 (model-covered rows)", mcov[(mcov.mp >= 0.80) & (mcov.mp < 0.85)])
add_rt("RT-mcov-nomodel", "mp missing", disc[disc.mp.isna()])
add_rt("RT-mcov-model-only", "model_p present & cal_p missing", disc[disc.f_mpdef == "model_only"])
add_rt("RT-mcov-cal-only", "cal_p present & model_p missing", disc[disc.f_mpdef == "cal_only"])
add_rt("RT-mcov-both", "both cal_p & model_p present", disc[disc.f_mpdef == "both"])

# 7) prop splits
for mk in ["prop_pts", "prop_ast", "prop_3pt", "prop_reb", "prop_pra"]:
    add_rt(f"RT-mtype-{mk}", f"mtype={mk}", disc[disc.mtype == mk])

# 8) band 80-85 by market group
for nm, gg in [("props", disc[disc.mtype.str.startswith("prop_")]),
               ("games", disc[~disc.mtype.str.startswith("prop_")])]:
    add_rt(f"RT-band80-85-{nm}", f"band80-85 {nm}", gg[gg.price < 0.85])
    add_rt(f"RT-band85-95-{nm}", f"band85-95 {nm}", gg[gg.price >= 0.85])
add_rt("RT-band80-85-nonptsast", "band80-85 excluding prop_pts/ast",
       disc[(disc.price < 0.85) & (~disc.mtype.isin(["prop_pts", "prop_ast"]))])

# 9) new dims red-team: is n_tickets popularity a proxy for band/market/date?
for lv in ["1", "2", "3", "4-5", "6+"]:
    gg = disc[disc.f_ntix == lv]
    add_rt(f"RT-ntix-{lv}", f"n_tickets={lv}", gg)
# n_tickets within narrow price 85-90 & prop_3pt/reb to see if independent
for lv in ["1", "2+"]:
    gg = disc[(disc.price >= 0.85) & (disc.price < 0.90) & disc.mtype.isin(["prop_3pt", "prop_reb", "prop_pts", "prop_ast"])]
    add_rt(f"RT-ntix-{lv}-narrowprops", f"n_tickets={lv} narrow props 85-90",
           gg[gg.f_ntix.isin(["1"] if lv == "1" else ["2", "3", "4-5", "6+"])])
# placed hour ET groups
for lv in ["6-11", "12-14", "15-17", "18-20", "21-23", "0-5"]:
    add_rt(f"RT-hour-{lv}", f"placed hour ET {lv}", disc[disc.f_hour == lv])

RT = pd.DataFrame(rt_rows)
RT.to_csv(WORK / "real_redteam_diagnostics.csv", index=False)

# ===================================================================== KALSHI 85-95
k = load_kalshi_nba()
dates = sorted(k.date.unique())
c1, c2 = dates[len(dates) // 3], dates[(2 * len(dates)) // 3]
k["fold"] = np.where(k.date < c1, "F1", np.where(k.date < c2, "F2", "F3"))
print("\nKALSHI NBA:", len(k), "rows,", k.game.nunique(), "games,", k.date.nunique(), "dates")

krows = []


def eval_k(g, depth, dims, rule, family="new_kalshi"):
    if len(g) < 30 or g.game.nunique() < 5:
        return None
    st = cluster_stats_both(g)
    # edge vs mid (spread-cost diagnostic)
    grp = g.groupby("game")["y_mid"].agg(["sum", "count"])
    nn = len(g)
    em = float(g.y_mid.mean())
    mm = len(grp)
    if mm >= 2:
        resid = grp["sum"].values - grp["count"].values * em
        se_m = math.sqrt((mm / (mm - 1)) * np.sum(resid ** 2) / (nn ** 2))
        from scipy import stats as _st
        p_m = float(2 * _st.t.sf(abs(em / se_m), df=mm - 1)) if se_m > 0 else 0.0
    else:
        se_m = np.nan
        p_m = np.nan
    fi = fold_info(g)
    # month split
    mon_edges = {}
    for mth in sorted(g.f_month.unique()):
        gg = g[g.date.str[:7] == mth]
        mon_edges[mth] = round(float(gg.y.mean()), 4) if len(gg) >= 10 else None
    r = {"family": family, "depth": depth, "dims": dims, "rule": rule,
         "n": st["n"], "hit": round(st["hit"], 4), "price": round(st["price"], 4),
         "edge": round(st["edge"], 4),
         "se": round(st["se"], 4) if np.isfinite(st["se"]) else None,
         "p2": round(st["p2"], 4) if np.isfinite(st["p2"]) else None,
         "p2_date": round(st["p2_date"], 4) if np.isfinite(st["p2_date"]) else None,
         "p2_cons": round(st["p2_cons"], 4) if np.isfinite(st["p2_cons"]) else None,
         "games": st["games"], "dates": st["dates"],
         "edge_vs_mid": round(em, 4), "p2_vs_mid": round(p_m, 4) if np.isfinite(p_m) else None,
         "folds_valid": fi["folds_valid"], "folds_same_sign": fi["folds_same_sign"],
         "fold_stable": fi["fold_stable"],
         "edge_F1": round(fi["edge_F1"], 4) if np.isfinite(fi["edge_F1"]) else None,
         "edge_F2": round(fi["edge_F2"], 4) if np.isfinite(fi["edge_F2"]) else None,
         "edge_F3": round(fi["edge_F3"], 4) if np.isfinite(fi["edge_F3"]) else None,
         "month_edges": json.dumps(mon_edges),
         "direction": "keep" if st["edge"] > 0 else "avoid"}
    krows.append(r)
    return r


KD_NEW = ["f_timefine", "f_widthfine", "f_relw", "f_askexact", "f_depth", "f_slate", "f_sidefam"]
KEY_K = ["f_stat", "f_legtype", "f_side", "f_band", "f_time", "f_width", "f_month"]
for dim in KD_NEW:
    for lv in sorted(k[dim].astype(str).unique()):
        if lv in ("unk", "nan"):
            continue
        eval_k(k[k[dim].astype(str) == lv], "1way_new", dim, f"{dim}={lv}")
for nd in KD_NEW:
    for kd in KEY_K:
        if nd == kd:
            continue
        sub = k.groupby([nd, kd], observed=True).size()
        for (v1, v2), cnt in sub.items():
            if cnt < 30 or str(v1) in ("unk", "nan") or str(v2) in ("unk", "nan"):
                continue
            g = k[(k[nd].astype(str) == str(v1)) & (k[kd].astype(str) == str(v2))]
            eval_k(g, "2way_new", f"{nd}|{kd}", f"{nd}={v1} AND {kd}={v2}")

# Red-team prior Kalshi cells (all existing universe, diagnostics)
for key, desc, mask in [
    ("KRT-all", "all NBA 85-95 quotes", np.ones(len(k), bool)),
    ("KRT-spread", "stat_family=Spread", (k.f_stat == "Spread").values),
    ("KRT-ask93-95", "ask 93-95", (k.f_band == "93-95").values),
    ("KRT-ask95", "ask == 0.95", (k.ask >= 0.9499).values),
    ("KRT-width1c", "width <= 1c", (k.f_width == "1c").values),
    ("KRT-width3c", "width >= 3c", (k.f_width == "3c+").values),
    ("KRT-side-no", "side=no", (k.f_side == "no").values),
    ("KRT-spread-narrow", "Spread & width<=1c", ((k.f_stat == "Spread") & (k.f_width == "1c")).values),
    ("KRT-spread-wide", "Spread & width>=3c", ((k.f_stat == "Spread") & (k.f_width == "3c+")).values),
    ("KRT-ask93-95-narrow", "ask 93-95 & width<=1c", ((k.f_band == "93-95") & (k.f_width == "1c")).values),
    ("KRT-ask93-95-wide", "ask 93-95 & width>=3c", ((k.f_band == "93-95") & (k.f_width == "3c+")).values),
    ("KRT-ask95-narrow", "ask 0.95 & width<=1c", ((k.ask >= 0.9499) & (k.f_width == "1c")).values),
    ("KRT-total", "stat_family=Total", (k.f_stat == "Total").values),
    ("KRT-3pm-yes", "3PM side=yes", ((k.f_stat == "3PM") & (k.f_side == "yes")).values),
    ("KRT-3pm-no", "3PM side=no", ((k.f_stat == "3PM") & (k.f_side == "no")).values),
]:
    eval_k(k[mask], "redteam", key, f"{key}: {desc}", family="redteam_kalshi")

K = pd.DataFrame(krows)
valid = K["p2_cons"].notna()
mk = int(valid.sum())
K["bh_pass"] = False
K.loc[valid, "bh_pass"] = bh_mask(K.loc[valid, "p2_cons"].values, q=0.10)
K["bonf_pass"] = K["p2_cons"] < 0.05 / max(mk, 1)
K["edge_mid_same_sign"] = np.sign(K["edge_vs_mid"]) == np.sign(K["edge"])
K["candidate_pass"] = (K["bh_pass"] & K["fold_stable"] & (K["edge"].abs() >= 0.015) &
                       (K["n"] >= 100) & (K["games"] >= 20) & K["edge_mid_same_sign"] &
                       (K["edge_vs_mid"].abs() >= 0.005))
K.to_csv(WORK / "kalshi_refill_ledger.csv", index=False)
print("NEW KALSHI VARIANTS:", len(K), "valid_p", mk, "BH-pass", int(K.bh_pass.sum()),
      "candidate_pass", int(K.candidate_pass.sum()))
kcols = ["rule", "n", "hit", "price", "edge", "edge_vs_mid", "p2_cons", "p2_vs_mid", "games",
         "folds_same_sign", "folds_valid", "fold_stable", "bh_pass", "bonf_pass", "candidate_pass"]
print("\nTOP NEW KALSHI KEEP (BH+fold+mid same sign):")
print(K[K.bh_pass & K.fold_stable & (K.edge > 0)][kcols].sort_values("edge", ascending=False).head(15).to_string(index=False))
print("\nTOP NEW KALSHI AVOID (BH+fold+mid same sign):")
print(K[K.bh_pass & K.fold_stable & (K.edge < 0)][kcols].sort_values("edge").head(15).to_string(index=False))
print("\nKALSHI RED-TEAM:")
rcols = ["rule", "n", "hit", "price", "edge", "edge_vs_mid", "p2_cons", "p2_vs_mid", "folds_same_sign",
         "folds_valid", "fold_stable", "month_edges"]
print(K[K.family == "redteam_kalshi"][rcols].to_string(index=False))

# ===================================================================== FREEZE DISCOVERY RULES
frozen = {
    "study": "GB200-001-R2", "sport": "nba", "band": "[0.80,0.95)",
    "frozen_at": "2026-12-30", "selection": "discovery only (is_holdout==0)",
    "fold_map": fold_map,
    "real_candidates": L[L.candidate_pass].sort_values("edge")[["rule", "dims", "edge", "n",
                                                                 "hit", "price", "p2_cons", "fold_stable"]].to_dict("records"),
    "kalshi_candidates": K[K.candidate_pass].sort_values("edge")[["rule", "dims", "edge", "n",
                                                                  "edge_vs_mid", "p2_cons", "fold_stable"]].to_dict("records"),
    "composite_prior": "prior GB200-001 composite (unchanged; re-scored on holdout in holdout script)",
}
# freeze new real-leg candidates: top fold-stable usable by edge + pre-specified notable cells
cand = L[L.fold_stable & L.usable_feature & (L.n >= 40) & (L.games >= 10) & (L.dates >= 5)]
top_keep = cand[cand.edge > 0].sort_values("edge", ascending=False)["rule"].head(12).tolist()
top_avoid = cand[cand.edge < 0].sort_values("edge")["rule"].head(12).tolist()
explicit = ["f_leadfine=1-2h", "f_startfine=(0.3,0.6]", "f_hour=21-23",
            "f_price1c=0.87 AND f_side=no", "f_spreadfine=5-8 AND f_band=80-83",
            "f_hour=21-23 AND f_market=prop_reb", "f_hour=21-23 AND f_band=80-83",
            "f_price1c=0.80 AND f_side=no", "f_roledelta=0..2 AND f_band=80-83",
            "f_series=KXNBAREB", "f_series=KXNBAPTSPROT",
            "f_spreadfine=0-2.5 AND f_market=team_total",
            "f_leadfine=1-2h AND f_band=89-92", "f_leadfine=1-2h AND f_band=92-95",
            "f_leadfine=1-2h AND f_prot=unprot", "f_pglevels=1", "f_ntix=6+",
            "f_mpdef=none", "f_mpdef=cal_only", "f_roledelta=4+",
            "f_timefine=4-12h", "f_widthfine=1c", "f_depth=18-29", "f_askexact=0.93",
            "f_askexact=0.95", "f_sidefam=3PM|yes"]
all_rules = list(dict.fromkeys(top_keep + top_avoid + explicit))
all_rules = [r for r in all_rules if r in set(L["rule"])]
frozen["new_real_rules"] = L[L["rule"].isin(all_rules)][
    ["rule", "dims", "depth", "direction", "n", "hit", "price", "edge", "p2_cons", "games",
     "dates", "folds_same_sign", "folds_valid", "fold_stable", "bh_pass", "candidate_pass"]
].to_dict("records")
frozen["top_keep_real"] = top_keep
frozen["top_avoid_real"] = top_avoid
frozen["kalshi_new_rules"] = K[(K.depth != "redteam") & K.fold_stable & (K.edge.abs() >= 0.015) &
                               (K.n >= 50) & (K.games >= 10)][
    ["rule", "n", "hit", "price", "edge", "edge_vs_mid", "p2_cons", "games", "folds_same_sign",
     "folds_valid", "fold_stable", "bh_pass"]].sort_values("edge").to_dict("records")
print("\nKALSHI BH-PASS ALL:")
print(K[K.bh_pass][kcols].to_string(index=False))
print("\nREAL BH-PASS ALL:")
print(L[L.bh_pass][cols].to_string(index=False))
print("\nTOP REAL FOLD-STABLE BY EDGE (not BH):")
Lfs = L[L.fold_stable & L.usable_feature].sort_values("edge")
print(Lfs[cols].head(12).to_string(index=False))
print(Lfs[cols].tail(12).to_string(index=False))
fpath = WORK / "frozen_rules.json"
fpath.write_text(json.dumps(frozen, indent=1, default=str))
sha = hashlib.sha256(fpath.read_bytes()).hexdigest()
(WORK / "frozen_rules.sha256").write_text(sha + "\n")

meta = {"real_discovery_rows": int(len(disc)), "real_discovery_games": int(disc.game_key.nunique()),
        "real_discovery_dates": int(disc.placed_date.nunique()),
        "real_new_variants": int(len(L)), "real_valid_p": m,
        "real_bh_pass": int(L.bh_pass.sum()), "real_bonf_alpha": bonf,
        "real_bonf_pass": int(L.bonf_pass.sum()), "real_candidate_pass": int(L.candidate_pass.sum()),
        "redteam_rows": int(len(RT)),
        "kalshi_rows": int(len(k)), "kalshi_games": int(k.game.nunique()),
        "kalshi_new_variants": int(len(K)), "kalshi_valid_p": mk,
        "kalshi_bh_pass": int(K.bh_pass.sum()), "kalshi_candidate_pass": int(K.candidate_pass.sum()),
        "frozen_sha256": sha,
        "baseline_real": cluster_stats_both(disc),
        "baseline_kalshi": cluster_stats_both(k)}
(WORK / "discovery_summary.json").write_text(json.dumps(meta, indent=1, default=str))
print("\nFROZEN SHA256:", sha)
print("BASELINE REAL:", {k_: (round(v, 4) if isinstance(v, float) else v) for k_, v in meta["baseline_real"].items()})
print("FROZEN real candidates:", len(frozen["real_candidates"]), "kalshi candidates:", len(frozen["kalshi_candidates"]))
