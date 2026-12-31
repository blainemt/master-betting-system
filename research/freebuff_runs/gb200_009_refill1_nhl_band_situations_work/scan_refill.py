#!/usr/bin/env python3
"""GB200-009 R1 (refill pass 1) NHL 80-95 band -- NEW discovery variants + red-team checks.

Discovery only (is_holdout == 0). Holdout is NOT read here.
All outputs go to research/freebuff_runs/gb200_009_refill1_nhl_band_situations_work/.
"""
import itertools, json, math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from scipy import stats

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_009_refill1_nhl_band_situations_work")
WORK.mkdir(parents=True, exist_ok=True)


def load_real():
    d = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
    d = d[(d.sport == "nhl") & (d.price >= 0.80) & (d.price < 0.95)].copy()
    d["mp"] = d["cal_p"].fillna(d["model_p"])
    d["gap"] = d["mp"] - d["price"]
    d["eq_fallback"] = d["cal_p"].notna() & ((d["cal_p"] - d["price"]).abs() < 1e-9)
    d["y"] = d["hit"].astype(float) - d["price"].astype(float)
    return d


def cluster_stats(g, cluster="game_key"):
    n = len(g)
    if n == 0:
        return dict(n=0, hits=0, hit=np.nan, price=np.nan, edge=np.nan, se=np.nan,
                    t=np.nan, p2=np.nan, games=0, wilson_lo=np.nan)
    edge = float(g["y"].mean())
    grp = g.groupby(cluster)["y"].agg(["sum", "count"])
    m = len(grp)
    if m < 2:
        se = np.nan; p2 = np.nan
    else:
        resid = grp["sum"].values - grp["count"].values * edge
        var = (m / (m - 1)) * np.sum(resid ** 2) / (n ** 2)
        se = float(math.sqrt(max(var, 1e-18)))
        p2 = (0.0 if abs(edge) > 0 else 1.0) if se == 0 else float(2 * stats.t.sf(abs(edge / se), df=m - 1))
    hit = float(g["hit"].mean()); k = int(g["hit"].sum())
    z = 1.96; den = 1 + z * z / n; c = hit + z * z / (2 * n)
    wl = (c - z * math.sqrt(hit * (1 - hit) / n + z * z / (4 * n * n))) / den
    return dict(n=n, hits=k, hit=round(hit, 4), price=round(float(g["price"].mean()), 4),
                edge=round(edge, 4), se=round(se, 4) if se == se else np.nan,
                t=round(edge / se, 3) if se == se and se > 0 else np.nan,
                p2=round(p2, 4) if p2 == p2 else np.nan, games=int(g[cluster].nunique()),
                wilson_lo=round(wl, 4),
                mp_mean=round(float(g["mp"].mean()), 4) if "mp" in g and g["mp"].notna().any() else np.nan)


def date_p(g, date_col="placed_date"):
    n = len(g)
    if n == 0 or g[date_col].nunique() < 2:
        return np.nan
    edge = float(g["y"].mean())
    grp = g.groupby(date_col)["y"].agg(["sum", "count"])
    m = len(grp)
    resid = grp["sum"].values - grp["count"].values * edge
    var = (m / (m - 1)) * np.sum(resid ** 2) / (n ** 2)
    se = math.sqrt(max(var, 1e-18))
    if se == 0:
        return 0.0 if abs(edge) > 0 else 1.0
    return float(2 * stats.t.sf(abs(edge / se), df=m - 1))


def bh(p, q=0.10):
    p = np.asarray(p, float); n = len(p)
    out = np.zeros(n, bool)
    if n == 0:
        return out
    o = np.argsort(p)
    ok = p[o] <= q * np.arange(1, n + 1) / n
    k = np.max(np.where(ok)[0]) + 1 if ok.any() else 0
    out[o[:k]] = True
    return out


d = load_real()
disc = d[d.is_holdout == 0].copy().reset_index(drop=True)
dates = sorted(disc["placed_date"].unique())
c1 = dates[len(dates) // 3]
c2 = dates[(2 * len(dates)) // 3]
disc["fold"] = np.where(disc.placed_date < c1, "F1", np.where(disc.placed_date < c2, "F2", "F3"))
def fold_of(dt):
    return "F1" if dt < c1 else ("F2" if dt < c2 else "F3")


fold_map = {f: {"start": str(min([dt for dt in dates if fold_of(dt) == f])),
                "end": str(max([dt for dt in dates if fold_of(dt) == f]))} for f in ["F1", "F2", "F3"]}


def fold_info(g):
    out = {}
    edges = []
    for f in ["F1", "F2", "F3"]:
        gg = g[g["fold"] == f]
        out[f"n_{f}"] = int(len(gg))
        out[f"edge_{f}"] = round(float(gg["y"].mean()), 4) if len(gg) else np.nan
        edges.append(out[f"edge_{f}"])
    sign = 1 if g["y"].mean() > 0 else -1
    tested = [(out[f"n_{f}"] >= 10, out[f"edge_{f}"]) for f in ["F1", "F2", "F3"]]
    valid = [e for ok, e in tested if ok and np.isfinite(e)]
    out["folds_valid"] = len(valid)
    out["folds_same_sign"] = int(sum((1 if e > 0 else -1) == sign for e in valid)) if sign != 0 else 0
    out["fold_min_edge"] = round(float(min(valid)), 4) if valid else np.nan
    out["fold_max_edge"] = round(float(max(valid)), 4) if valid else np.nan
    out["fold_stable"] = bool(len(valid) >= 2 and out["folds_same_sign"] >= 2 and
                              all(np.sign(e) == sign for e in valid) and abs(out["fold_min_edge"]) >= 0.005)
    return out


# ---------------- red-team part (pre-specified checks on prior candidates) ----------------
rt = {}
rt["baseline_discovery"] = cluster_stats(disc)
rt["baseline_discovery_date_p"] = round(date_p(disc), 4)
rt["eq_fallback_rows"] = int(disc.eq_fallback.sum())
rt["eq_fallback_dates"] = disc.loc[disc.eq_fallback, "placed_date"].value_counts().sort_index().to_dict()
rt["eq_fallback_markets"] = disc.loc[disc.eq_fallback, "mtype2"].fillna(disc["mtype"]).value_counts().to_dict()

# candidate definitions re-expressed on discovery
def cand_masks(x):
    mp = x["mp"]; gap = x["gap"]; m2 = x["mtype2"].fillna(x["mtype"])
    return {
        "prop_pts_model90_95": m2.eq("prop_pts") & (mp >= 0.90) & (mp < 0.95),
        "prop_pts_gap5p": m2.eq("prop_pts") & (gap >= 0.05),
        "prop_pts_band83_86": m2.eq("prop_pts") & (x.price >= 0.83) & (x.price < 0.86),
        "band86_89_opp_b2b": (x.price >= 0.86) & (x.price < 0.89) & x.opp_b2b.fillna(False).astype(bool),
        "b2b": x.b2b.fillna(False).astype(bool),
        "opp_b2b": x.opp_b2b.fillna(False).astype(bool),
        "gap5p": gap >= 0.05,
        "rest3d_gap0_2": (x.rest_days.fillna(0) >= 3) & (gap >= 0.0) & (gap < 0.02),
    }

cm = cand_masks(disc)
rt["candidates"] = {}
for name, mask in cm.items():
    g = disc[mask]
    g_noeq = disc[mask & (~disc.eq_fallback)]
    st = cluster_stats(g)
    st_ne = cluster_stats(g_noeq)
    # date composition
    vc = g["placed_date"].value_counts().sort_values(ascending=False)
    top_share = float(vc.iloc[0] / len(g)) if len(g) else np.nan
    # leave-one-date-out edge range
    loo = []
    for dt in vc.index:
        gg = g[g.placed_date != dt]
        if len(gg) >= 10:
            loo.append(float(gg["y"].mean()))
    # per-date hit/edge on the largest dates
    date_tbl = {str(dt): {"n": int(c), "edge": round(float(g[g.placed_date == dt]["y"].mean()), 4)}
                for dt, c in vc.head(5).items()}
    rt["candidates"][name] = {
        "all": st, "p2_date": round(date_p(g), 4) if np.isfinite(date_p(g)) else np.nan,
        "folds": fold_info(g), "no_eq_fallback": st_ne,
        "eq_fallback_share": round(float(g.eq_fallback.mean()), 4),
        "top_date": str(vc.index[0]) if len(vc) else None, "top_date_share": round(top_share, 4),
        "loo_date_edge_min": round(min(loo), 4) if loo else np.nan,
        "loo_date_edge_max": round(max(loo), 4) if loo else np.nan,
        "top_dates": date_tbl,
    }

# b2b / opp_b2b excluding 2026-11-28, per-date breakdown
for nm in ["b2b", "opp_b2b", "band86_89_opp_b2b", "prop_pts_model90_95"]:
    g = disc[cm[nm]]
    gx = g[g.placed_date != "2026-11-28"]
    rt["candidates"][nm]["excl_2026_11_28"] = cluster_stats(gx)
    rt["candidates"][nm]["excl_2026_11_28_date_p"] = round(date_p(gx), 4) if np.isfinite(date_p(gx)) else np.nan

# ---------------- role probe red-team: split Dec 2-12 vs Dec 13-27 ----------------
rows_j = []
with open(BASE / "inputs/real_legs_preholdout.jsonl") as f:
    for line in f:
        r = json.loads(line)
        if r.get("sport") == "nhl":
            rows_j.append(r)
rp = pd.DataFrame(rows_j)
rp["hit"] = rp.result.map({"hit": 1.0, "miss": 0.0, "void": np.nan})
rp = rp[(rp.ask >= 0.80) & (rp.ask < 0.95) & rp.hit.notna()].sort_values("placed").drop_duplicates("ticker").copy()
rp["y"] = rp.hit - rp.ask
rp["price"] = rp["ask"]
rp["game_id"] = rp.event_id.astype(str)
miss = rp.event_id.isna()
rp.loc[miss, "game_id"] = "T:" + rp.loc[miss, "ticker"].str.split("-").str[1]
rp["half"] = np.where(rp.slate_date <= "2026-12-12", "H1_1202_1212", "H2_1213_1227")
role_masks = {
    "l10_mean_ge1": rp.l10_mean >= 1.0,
    "l10_rate_0.7_0.9": (rp.l10_side_rate >= 0.7) & (rp.l10_side_rate < 0.9),
    "l10_ppp_2_4": (rp.l10_ppp >= 2) & (rp.l10_ppp < 4),
    "l5_min_lt15": rp.l5_min < 15,
    "l5_min_20p": rp.l5_min >= 20,
}
rt["role_split"] = {"meta": {"n": int(len(rp)), "games": int(rp.game_id.nunique()),
                             "dates": [str(rp.slate_date.min()), str(rp.slate_date.max())]}}
for nm, m in role_masks.items():
    g = rp[m]
    out = {}
    for half, gh in g.groupby("half"):
        out[half] = cluster_stats(gh, cluster="game_id")
    rt["role_split"][nm] = out

# ---------------- Kalshi 85-95 supporting red-team ----------------
k = pd.read_csv(BASE / "inputs/kalshi_legs_85_95.csv.gz")
kk = k[k.sport == "NHL"].copy()
kk["hit"] = kk.outcome_hit.astype(float)
kk["price"] = kk["ask"].astype(float)
kk["y"] = kk.hit - kk.price
kk["f_stat"] = kk.stat_family.astype(str)
kk["f_legtype"] = kk.leg_type.astype(str)
kk["f_side"] = kk.side.astype(str)
kk["f_band"] = pd.cut(kk.ask, [0.8499, 0.88, 0.91, 0.93, 0.9501],
                      labels=["85-88", "88-91", "91-93", "93-95"]).astype(str)
kk["f_time"] = pd.cut(kk.quote_minutes_before_start, [-1, 15, 30, 60, 180, 720, 1e9],
                      labels=["<15m", "15-30m", "30-60m", "1-3h", "3-12h", "12h+"]).astype(str)
kk["f_width"] = pd.cut(kk.ask - kk.bid, [-0.001, 0.011, 0.021, 1.0],
                       labels=["1c", "2c", "3c+"]).astype(str)
krt = {"baseline": cluster_stats(kk, cluster="game"), "n": int(len(kk)), "games": int(kk.game.nunique())}
for label, mask in {
    "points_no_85_95": (kk.f_stat == "NHL Points") & (kk.side == "no"),
    "points_all_85_95": (kk.f_stat == "NHL Points"),
    "spread_91_93": (kk.f_stat == "Spread") & (kk.f_band == "91-93"),
    "band_93_95": (kk.f_band == "93-95"),
    "side_yes": kk.side == "yes",
}.items():
    g = kk[mask]
    loo = []
    gc = g.groupby("game")["y"].mean()
    for gm in gc.index[:]:
        gg = g[g.game != gm]
        if len(gg) >= 10:
            loo.append(float(gg.y.mean()))
    krt[label] = {"st": cluster_stats(g, cluster="game"),
                  "loo_game_edge_min": round(min(loo), 4) if loo else np.nan,
                  "loo_game_edge_max": round(max(loo), 4) if loo else np.nan,
                  "n_games": int(g.game.nunique())}
rt["kalshi"] = krt

# ---------------- fs_parlay real-vig supporting red-team ----------------
fs = pd.read_parquet(BASE / "inputs/fs_parlay_legs.parquet",
                     columns=["sport", "season", "date", "gid", "market", "side", "ask", "fair", "hit", "price_source"])
fs = fs[fs.sport.astype(str).str.upper() == "NHL"].copy()
fs = fs[(fs.ask >= 0.80) & (fs.ask < 0.95) & (fs.fair < fs.ask)].copy()
fs["price"] = fs["ask"].astype(float)
fs["y"] = fs.hit.astype(float) - fs.price
frt = {"n": int(len(fs)), "games": int(fs.gid.nunique()),
       "seasons": fs.season.value_counts().to_dict(),
       "baseline": cluster_stats(fs, cluster="gid")}
for label, mask in {
    "player_points_no": (fs.market == "player_points") & (fs.side == "no"),
    "player_points_yes": (fs.market == "player_points") & (fs.side == "yes"),
    "sog_no": (fs.market == "player_shots_on_goal") & (fs.side == "no"),
    "season_2023_24": fs.season == "2023-24",
}.items():
    g = fs[mask]
    frt[label] = cluster_stats(g, cluster="gid")
rt["fs_parlay"] = frt

(WORK / "redteam_checks.json").write_text(json.dumps(rt, indent=1, default=str))
print("REDTEAM written", len(json.dumps(rt)))

# ---------------- NEW discovery variants ----------------
B = disc.copy()
B["mtype2"] = B["mtype2"].fillna(B["mtype"]).astype(str)
start_et = pd.to_datetime(B["start"], utc=True, errors="coerce").dt.tz_convert(ZoneInfo("America/New_York"))
B["f_market"] = B["mtype2"]
B["f_side"] = B["side"].astype(str)
B["f_band"] = pd.cut(B["price"], [0.80, 0.83, 0.86, 0.89, 0.92, 0.95], right=False).astype(str)
B["f_band4"] = pd.cut(B["price"], [0.80, 0.85, 0.90, 0.95], right=False).astype(str)
B["f_live"] = B["live"].map({True: "live", False: "pregame"}).fillna("unk")
B["f_lead_h"] = pd.cut(B["lead_h"], [-1e9, 0.0, 1, 3, 8, 24, 1e9],
                       labels=["after_start", "0-1h", "1-3h", "3-8h", "8-24h", "24h+"]).astype(str).fillna("unk")
B.loc[B["live"].fillna(False).astype(bool), "f_lead_h"] = "after_start"
B["f_rest"] = B["rest_days"].map(lambda v: "unk" if pd.isna(v) else ("b2b" if v <= 1 else ("2d" if v == 2 else "3d+")))
B["f_b2b"] = B["b2b"].map({True: "b2b", False: "no_b2b"}).fillna("unk")
B["f_opp_b2b"] = B["opp_b2b"].map({True: "opp_b2b", False: "opp_rested"}).fillna("unk")


def gap_bin(v):
    if pd.isna(v):
        return "no_model"
    if abs(v) < 1e-9:
        return "=0"
    if v < -0.05:
        return "<-5c"
    if v < -0.02:
        return "-5..-2c"
    if v < 0:
        return "-2..0c"
    if v < 0.02:
        return "0..2c"
    if v < 0.05:
        return "2..5c"
    return "5c+"


B["f_gap"] = B["gap"].map(gap_bin)
B["f_model"] = pd.cut(B["mp"], [0, 0.80, 0.85, 0.90, 0.95, 1.01], right=False,
                      labels=["<80", "80-85", "85-90", "90-95", "95+"]).astype(str)
B.loc[B["mp"].isna(), "f_model"] = "no_model"
B["f_home_away"] = B["home_away"].fillna("unk").astype(str)

# NEW dimensions
B["f_price_cent"] = B["price"].round(2).map(lambda v: f"{int(round(v*100))}c")
B["f_n_tickets"] = pd.cut(B["n_tickets"], [0, 1, 3, 6, 100], labels=["1", "2-3", "4-6", "7+"]).astype(str)
B["f_start_et"] = pd.cut(start_et.dt.hour, [-1, 14, 17, 19, 21, 24],
                         labels=["<15", "15-17", "18-19", "20-21", "22+"]).astype(str)
B.loc[start_et.isna(), "f_start_et"] = "unk"
B["f_weekend"] = np.where(start_et.dt.dayofweek >= 5, "weekend", "weekday")
B.loc[start_et.isna(), "f_weekend"] = "unk"
glegs = B.groupby("game_key")["ticker"].transform("size") if "ticker" in B.columns else B.groupby("game_key")["price"].transform("size")
B["f_game_legs"] = pd.cut(glegs, [0, 2, 5, 100], labels=["1-2", "3-5", "6+"]).astype(str)
# own-rest vs opp-b2b combined schedule spot (new)
B["f_sched_spot"] = np.where((B.f_b2b == "b2b") & (B.f_opp_b2b == "opp_b2b"), "b2b_vs_b2b",
                     np.where((B.f_b2b == "no_b2b") & (B.f_opp_b2b == "opp_b2b"), "rested_vs_b2b",
                     np.where((B.f_b2b == "b2b") & (B.f_opp_b2b == "opp_rested"), "b2b_vs_rested",
                     np.where((B.f_b2b == "no_b2b") & (B.f_opp_b2b == "opp_rested"), "rested_vs_rested", "unk"))))
# final third of the leg price band combined with side (new interaction)
B["f_side_band"] = B["f_side"] + "|" + B["f_band4"]

PRIOR = ["f_market", "f_side", "f_band", "f_live", "f_lead_h", "f_rest", "f_b2b", "f_opp_b2b",
         "f_gap", "f_model", "f_home_away"]
NEW = ["f_price_cent", "f_n_tickets", "f_start_et", "f_weekend", "f_game_legs", "f_sched_spot", "f_side_band"]
ALLD = PRIOR + NEW
rows = []


def add_cell(family, feat_names, keyvals, depth, min_n=30, min_games=5):
    mask = np.ones(len(B), dtype=bool)
    for fn, kv in zip(feat_names, keyvals):
        mask &= (B[fn].astype(str).values == str(kv))
    g = B[mask]
    if len(g) < min_n or g["game_key"].nunique() < min_games:
        return
    name = " AND ".join(f"{fn}={kv}" for fn, kv in zip(feat_names, keyvals))
    st = cluster_stats(g)
    fi = fold_info(g)
    r = {"family": family, "depth": depth, "rule": name, "dims": "|".join(feat_names),
         "spec": json.dumps({"feats": list(feat_names), "vals": [str(v) for v in keyvals]}),
         **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in st.items()},
         "p2_date": round(date_p(g), 4) if np.isfinite(date_p(g)) else np.nan,
         "n_dates": int(g["placed_date"].nunique())}
    r.update({k: (round(v, 4) if isinstance(v, float) else v) for k, v in fi.items()})
    r["direction"] = "keep" if st["edge"] > 0 else "avoid"
    rows.append(r)


# 1-way new dims
for dim in NEW:
    for lv in sorted(B[dim].astype(str).unique()):
        add_cell("new_1way", [dim], [lv], "1way")
# 2-way: new x prior, and new x new
for n1 in NEW:
    for other in ALLD:
        if other == n1:
            continue
        if other in NEW and NEW.index(other) < NEW.index(n1):
            continue
        sub = B.groupby([n1, other], observed=True).size()
        for (v1, v2), cnt in sub.items():
            if cnt < 30:
                continue
            add_cell("new_2way", [n1, other], [v1, v2], "2way")
# targeted 3-way combos among prior dims (new interactions, not tested before)
TRIPLES = [
    ("f_market", "f_band", "f_side"),
    ("f_market", "f_side", "f_model"),
    ("f_market", "f_model", "f_gap"),
    ("f_band", "f_model", "f_gap"),
    ("f_band", "f_b2b", "f_opp_b2b"),
    ("f_market", "f_b2b", "f_opp_b2b"),
    ("f_market", "f_rest", "f_opp_b2b"),
    ("f_side", "f_band", "f_model"),
    ("f_market", "f_band", "f_live"),
    ("f_market", "f_band", "f_b2b"),
    ("f_market", "f_band", "f_opp_b2b"),
    ("f_band4", "f_model", "f_side"),
    ("f_market", "f_band", "f_gap"),
]
for tr in TRIPLES:
    sub = B.groupby(list(tr), observed=True).size()
    for vals, cnt in sub.items():
        if cnt < 30:
            continue
        add_cell("new_3way", list(tr), list(vals), "3way")
# targeted 3-way with new dims x prior x prior (limited, interpretable)
TRIPLES2 = [
    ("f_price_cent", "f_market", "f_side"),
    ("f_n_tickets", "f_market", "f_band"),
    ("f_start_et", "f_market", "f_band"),
    ("f_game_legs", "f_market", "f_band"),
    ("f_sched_spot", "f_market", "f_band"),
    ("f_start_et", "f_band", "f_side"),
]
for tr in TRIPLES2:
    sub = B.groupby(list(tr), observed=True).size()
    for vals, cnt in sub.items():
        if cnt < 38:
            continue
        add_cell("new_3way", list(tr), list(vals), "3way")

L = pd.DataFrame(rows).drop_duplicates(subset=["rule", "family"])
valid_p = L["p2"].notna()
m = int(valid_p.sum())
L["bh_pass"] = False
L.loc[valid_p, "bh_pass"] = bh(L.loc[valid_p, "p2"].values, q=0.10)
bonf = 0.05 / max(m, 1)
L["bonf_pass"] = L["p2"] < bonf
L["usable_feature"] = ~L["rule"].str.contains("=unk|no_model", regex=True)
L["candidate_pass"] = (L["bh_pass"] & L["fold_stable"] & L["usable_feature"] &
                       (L["edge"].abs() >= 0.015) & (L["games"] >= 10) & (L["n"] >= 40))
L.to_csv(WORK / "refill_scan_ledger.csv", index=False)

meta = {
    "study": "GB200-009-R1", "sport": "nhl", "band": "[0.80,0.95)",
    "discovery_rows": int(len(B)), "discovery_games": int(B.game_key.nunique()),
    "discovery_dates": [str(dates[0]), str(dates[-1])], "n_dates": int(len(dates)),
    "folds": fold_map, "variants_tested": int(len(L)), "valid_p_variants": m,
    "bh_pass": int(L["bh_pass"].sum()), "bonf_pass": int(L["bonf_pass"].sum()),
    "candidate_pass": int(L["candidate_pass"].sum()), "bonferroni_alpha": bonf,
    "families": L.groupby("family").size().to_dict(),
    "baseline": cluster_stats(B), "baseline_date_p": round(date_p(B), 4),
    "role_probe_variants": 5, "kalshi_redteam_checks": 5, "fs_redteam_checks": 4,
}
(WORK / "refill_scan_meta.json").write_text(json.dumps(meta, indent=1, default=str))

pd.set_option("display.width", 320)
cols = ["family", "depth", "rule", "n", "hit", "price", "edge", "p2", "p2_date", "games",
        "n_F1", "edge_F1", "n_F2", "edge_F2", "n_F3", "edge_F3", "folds_same_sign", "folds_valid",
        "fold_stable", "bh_pass", "bonf_pass", "candidate_pass"]
print("NEW DISCOVERY VARIANTS:", len(L), "valid_p", m, "BH", int(L.bh_pass.sum()),
      "Bonf", int(L.bonf_pass.sum()), "candidate", int(L.candidate_pass.sum()))
print("\nTOP 20 BY p2 (usable, n>=40, games>=10):")
top = L[L.usable_feature & (L.n >= 40) & (L.games >= 10)].sort_values("p2").head(20)
print(top[cols].to_string(index=False) if len(top) else "(none)")
print("\nCANDIDATES:")
print(L[L.candidate_pass][cols].sort_values("edge", ascending=False).to_string(index=False) if L.candidate_pass.any() else "(none)")
print("\nTOP AVOID (edge<0 by p2):")
print(L[(L.edge < 0) & L.usable_feature].sort_values("p2").head(10)[cols].to_string(index=False))
print("\nTOP KEEP (edge>0 by p2):")
print(L[(L.edge > 0) & L.usable_feature].sort_values("p2").head(10)[cols].to_string(index=False))
