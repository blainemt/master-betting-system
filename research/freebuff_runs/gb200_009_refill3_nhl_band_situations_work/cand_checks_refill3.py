#!/usr/bin/env python3
"""GB200-009 R3 candidate concentration / stability checks (discovery only)."""
import json, math
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from scipy import stats

BASE = Path("/workspace/master-betting/research/gb200_zero_miss")
WORK = Path("/workspace/master-betting/research/freebuff_runs/gb200_009_refill3_nhl_band_situations_work")


def cluster_stats(g, cluster="game_key"):
    n = len(g)
    if n == 0:
        return dict(n=0, hits=0, hit=np.nan, price=np.nan, edge=np.nan, se=np.nan, t=np.nan, p2=np.nan, games=0)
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
    return dict(n=n, hits=int(g["hit"].sum()), hit=round(float(g["hit"].mean()), 4),
                price=round(float(g["price"].mean()), 4), edge=round(edge, 4),
                se=round(se, 4) if se == se else np.nan,
                p2=round(p2, 4) if p2 == p2 else np.nan, games=int(g[cluster].nunique()))


def top_share(g, col):
    vc = g[col].dropna().astype(str).value_counts()
    return (str(vc.index[0]), round(float(vc.iloc[0] / max(len(g), 1)), 3), int(vc.iloc[0])) if len(vc) else (None, np.nan, 0)


def excl_top(g, col):
    if g[col].dropna().empty:
        return cluster_stats(g.iloc[0:0])
    top = g[col].dropna().astype(str).value_counts().index[0]
    return cluster_stats(g[g[col].astype(str) != top])


def date_mix(g, k=8):
    return {str(a): int(b) for a, b in g["placed_date"].value_counts().head(k).items()}


d = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
d = d[(d.sport == "nhl") & (d.price >= 0.80) & (d.price < 0.95)].copy()
d["mp"] = d["cal_p"].fillna(d["model_p"])
d["gap"] = d["mp"] - d["price"]
d["eq_fallback"] = d["cal_p"].notna() & ((d["cal_p"] - d["price"]).abs() < 1e-9)
d["y"] = d["hit"].astype(float) - d["price"].astype(float)
disc = d[d.is_holdout == 0].copy().reset_index(drop=True)
dates = sorted(disc["placed_date"].unique())
c1 = dates[len(dates) // 3]; c2 = dates[(2 * len(dates)) // 3]
disc["fold"] = np.where(disc.placed_date < c1, "F1", np.where(disc.placed_date < c2, "F2", "F3"))
disc["start_et"] = pd.to_datetime(disc["start"], utc=True, errors="coerce", format="ISO8601").dt.tz_convert(ZoneInfo("America/New_York"))
disc["placed_et"] = pd.to_datetime(disc["placed"], utc=True, errors="coerce", format="ISO8601").dt.tz_convert(ZoneInfo("America/New_York"))
full_all = pd.read_parquet(BASE / "inputs/real_distinct_legs.parquet")
ticket_sz = full_all.groupby("ticket").size()
nhl_full = full_all[full_all.sport == "nhl"].copy()
nhl_full["start_et"] = pd.to_datetime(nhl_full["start"], utc=True, errors="coerce", format="ISO8601").dt.tz_convert(ZoneInfo("America/New_York"))
slate_games = nhl_full.groupby(nhl_full["start_et"].dt.date)["game_key"].nunique()
disc["slate_games"] = disc["start_et"].dt.date.map(slate_games).astype(float)
disc["ticket_size"] = disc["ticket"].map(ticket_sz).astype(float)
disc["suffix"] = disc["market_ticker"].str.rsplit("-", n=1).str[-1]
disc["mtype2"] = disc["mtype2"].fillna(disc["mtype"]).astype(str)


def prop_thr(row):
    s, suf = row["series"], str(row["suffix"])
    if s.startswith("KXNHLPTS"):
        return "PTS2" if suf == "2" else ("PTS3" if suf == "3" else "PTS_other")
    if s.startswith("KXNHLGOAL"):
        return "GOAL1" if suf == "1" else "GOAL2"
    if s.startswith("KXNHLAST"):
        return "AST2" if suf == "2" else "AST1"
    if s.startswith("KXNHLTOTAL"):
        return "GAME_TOTAL"
    if s.startswith("KXNHLTEAMTOTAL"):
        return "TEAM_TOTAL"
    if "SPREAD" in s:
        return "GAME_SPREAD"
    return "GAME_OTHER"


disc["f_prop_thr"] = disc.apply(prop_thr, axis=1)
disc["f_prop_bar"] = disc["f_prop_thr"].map({
    "GOAL1": "1+", "PTS_other": "1+", "AST1": "1+", "PTS2": "2+", "GOAL2": "2+", "AST2": "2+",
    "PTS3": "3+", "GAME_TOTAL": "game", "TEAM_TOTAL": "game", "GAME_SPREAD": "game", "GAME_OTHER": "game"})
disc["f_is_prop"] = np.where(disc["f_prop_bar"] != "game", "prop", "game")
disc["f_placed_hour"] = pd.cut(disc["placed_et"].dt.hour, [-1, 11, 14, 17, 21, 24], labels=["am_lt12", "12-14", "15-17", "18-21", "22-23"]).astype(str)
disc["f_slate_size"] = pd.cut(disc["slate_games"], [0, 4, 8, 100], labels=["1-4", "5-8", "9+"]).astype(str)
disc["f_slate_fine"] = pd.cut(disc["slate_games"], [0, 2, 4, 6, 8, 11, 100], labels=["1-2", "3-4", "5-6", "7-8", "9-11", "12+"]).astype(str)
disc["f_ticket_size"] = pd.cut(disc["ticket_size"], [0, 10, 25, 45, 200], labels=["<=10", "11-25", "26-45", "46+"]).astype(str)
disc["f_market"] = disc["mtype2"]
disc["f_band"] = pd.cut(disc["price"], [0.80, 0.83, 0.86, 0.89, 0.92, 0.95], right=False).astype(str)
disc["f_rest_fine"] = disc["rest_days"].map(lambda v: "unk" if pd.isna(v) else ("b2b" if v <= 1 else ("2d" if v == 2 else ("3-4d" if v <= 4 else "5d+"))))
disc["f_lead_fine"] = pd.cut(disc["lead_h"], [-1e9, 0.0, 0.25, 0.5, 1, 2, 4, 8, 12, 24, 48, 1e9],
                             labels=["after_start", "0-0.25h", "0.25-0.5h", "0.5-1h", "1-2h", "2-4h", "4-8h", "8-12h", "12-24h", "24-48h", "48h+"]).astype(str)
disc.loc[disc["live"].fillna(False).astype(bool), "f_lead_fine"] = "after_start"
disc["f_model_src"] = np.where(disc.cal_p.notna() & disc.model_p.notna(), "both", np.where(disc.cal_p.notna(), "cal_only", np.where(disc.model_p.notna(), "model_only", "none")))
disc["f_dow"] = disc["start_et"].dt.dayofweek.map({0: "Mon", 1: "Tue", 2: "Wed", 3: "Thu", 4: "Fri", 5: "Sat", 6: "Sun"}).fillna("unk")
pd_pre = nhl_full[nhl_full.is_holdout == 0]
pf = pd_pre.dropna(subset=["player"]).groupby("player").size()
disc["f_player_freq"] = pd.cut(disc["player"].map(pf).fillna(0), [-1, 0, 1, 4, 9, 19, 1e9], labels=["new", "1", "2-4", "5-9", "10-19", "20+"]).astype(str)
gk = disc["game_key"].fillna("").astype(str)
away = gk.str[7:10]; home = gk.str[10:13]
disc["f_opp_team"] = np.where(disc["subject_team"].fillna("") == away, home, np.where(disc["subject_team"].fillna("") == home, away, "unk"))
disc["f_n_tick_exact"] = disc["n_tickets"].map(lambda v: "1" if v == 1 else ("2" if v == 2 else ("3" if v == 3 else ("4" if v == 4 else ("5-6" if v <= 6 else "7+")))))
disc["f_gap_fine"] = "no_model"
m = disc["mp"].notna() & ~disc["eq_fallback"]
disc.loc[m, "f_gap_fine"] = np.where(disc.loc[m, "gap"] < -0.02, "<-2c",
    np.where(disc.loc[m, "gap"] < 0, "-2..0c", np.where(disc.loc[m, "gap"] < 0.005, "0..0.5c",
    np.where(disc.loc[m, "gap"] < 0.01, "0.5..1c", np.where(disc.loc[m, "gap"] < 0.02, "1..2c",
    np.where(disc.loc[m, "gap"] < 0.03, "2..3c", np.where(disc.loc[m, "gap"] < 0.05, "3..5c", "5c+")))))))
disc.loc[disc["eq_fallback"], "f_gap_fine"] = "fallback0"
disc["f_gap"] = np.where(disc["gap"].isna(), "no_model", np.where(disc["eq_fallback"], "=0",
    np.where(disc["gap"] < -0.05, "<-5c", np.where(disc["gap"] < -0.02, "-5..-2c", np.where(disc["gap"] < 0, "-2..0c",
    np.where(disc["gap"] < 0.02, "0..2c", np.where(disc["gap"] < 0.05, "2..5c", "5c+")))))))
disc["f_price_cent"] = disc["price"].round(2).map(lambda v: f"{int(round(v*100))}c")
disc["f_home_away"] = disc["home_away"].fillna("unk").astype(str)
disc["f_placed_hour2"] = pd.cut(disc["placed_et"].dt.hour, [-1, 8, 11, 13, 15, 17, 19, 21, 24], labels=["<9", "9-11", "12-13", "14-15", "16-17", "18-19", "20-21", "22+"]).astype(str)
disc["f_opp_b2b"] = disc["opp_b2b"].map({True: "opp_b2b", False: "opp_rested"}).fillna("unk")
disc["f_side"] = disc["side"].astype(str)
disc["f_is_prop"] = disc["f_is_prop"].astype(str)

out = {}
gap02 = (disc["gap"] > 0) & (disc["gap"] < 0.02) & disc["mp"].notna()


def detail(mask):
    g = disc[mask]
    return {
        "all": cluster_stats(g), "fold": {f: cluster_stats(g[g.fold == f]) for f in ["F1", "F2", "F3"]},
        "n_dates": int(g.placed_date.nunique()), "date_mix": date_mix(g),
        "top_game": top_share(g, "game_key"), "top_team": top_share(g, "subject_team"),
        "top_player": top_share(g, "player"), "top_ticket": top_share(g, "ticket"),
        "excl_top_date": cluster_stats(g[g.placed_date != g.placed_date.value_counts().index[0]]) if len(g) else cluster_stats(g),
        "excl_top_game": excl_top(g, "game_key"), "excl_top_team": excl_top(g, "subject_team"),
    }


cands = {
    "c_rest34_gap02": disc.f_rest_fine.eq("3-4d") & gap02,
    "c_modelboth_gap02": disc.f_model_src.eq("both") & gap02,
    "c_gap12_away": disc.f_gap_fine.eq("1..2c") & disc.f_home_away.eq("away"),
    "c_slate911_band8992": disc.f_slate_fine.eq("9-11") & disc.f_band.eq("[0.89, 0.92)"),
    "c_thu_placed1214": disc.f_dow.eq("Thu") & disc.f_placed_hour.eq("12-14"),
    "c_slate12_band8386": disc.f_slate_fine.eq("12+") & disc.f_band.eq("[0.83, 0.86)"),
    "c_opp_phi": disc.f_opp_team.eq("PHI"),
    "c_opp_vgk": disc.f_opp_team.eq("VGK"),
    "c_n1_91c": disc.f_n_tick_exact.eq("1") & disc.f_price_cent.eq("91c"),
    "c_n2_model9095": disc.f_n_tick_exact.eq("2") & (disc.mp >= 0.90) & (disc.mp < 0.95),
    "c_pf24_gap02": disc.f_player_freq.eq("2-4") & gap02,
    "c_lead48_pfnew": disc.f_lead_fine.eq("4-8h") & disc.f_player_freq.eq("new"),
    "c_lead24_away": disc.f_lead_fine.eq("2-4h") & disc.f_home_away.eq("away"),
    "a_lead24_home": disc.f_lead_fine.eq("2-4h") & disc.f_home_away.eq("home"),
    "a_pfnew_t1125": disc.f_player_freq.eq("new") & disc.f_ticket_size.eq("11-25"),
    "a_pf1_93c": disc.f_player_freq.eq("1") & disc.f_price_cent.eq("93c"),
}
for k, v in cands.items():
    out[k] = detail(v)

# specific contrasts
lead24 = disc.f_lead_fine.eq("2-4h")
out["lead24_contrast"] = {
    "all": cluster_stats(disc[lead24]),
    "home": cluster_stats(disc[lead24 & disc.f_home_away.eq("home")]),
    "away": cluster_stats(disc[lead24 & disc.f_home_away.eq("away")]),
    "prop": cluster_stats(disc[lead24 & disc.f_is_prop.eq("prop")]),
    "game": cluster_stats(disc[lead24 & disc.f_is_prop.eq("game")]),
    "home_by_date": date_mix(disc[lead24 & disc.f_home_away.eq("home")]),
    "away_by_date": date_mix(disc[lead24 & disc.f_home_away.eq("away")]),
    "home_top_team": top_share(disc[lead24 & disc.f_home_away.eq("home")], "subject_team"),
    "away_top_team": top_share(disc[lead24 & disc.f_home_away.eq("away")], "subject_team"),
    "lead_fine_ha_table": {f"{lf}|{ha}": cluster_stats(disc[disc.f_lead_fine.eq(lf) & disc.f_home_away.eq(ha)])
                           for lf in ["0-0.25h", "0.25-0.5h", "0.5-1h", "1-2h", "2-4h", "4-8h", "8-12h", "12-24h", "24-48h", "48h+"]
                           for ha in ["home", "away"]},
}
out["gap02_rest_table"] = {rf: cluster_stats(disc[gap02 & disc.f_rest_fine.eq(rf)]) for rf in ["b2b", "2d", "3-4d", "5d+", "unk"]}
out["gap02_model_src_table"] = {ms: cluster_stats(disc[gap02 & disc.f_model_src.eq(ms)]) for ms in ["both", "cal_only", "model_only", "none"]}
out["gap02_date_all"] = date_mix(disc[gap02], 12)
out["same_day_levels"] = disc["f_lead_fine"].value_counts().to_dict()
sd = (disc["start_et"].dt.tz_localize(None).dt.normalize() - disc["placed_et"].dt.tz_localize(None).dt.normalize()).dt.days
out["same_day_dist"] = sd.value_counts().head(10).to_dict() if hasattr(sd, "value_counts") else {}
out["n2_model9095_table"] = {b: cluster_stats(disc[(disc.mp >= 0.90) & (disc.mp < 0.95) & disc.f_n_tick_exact.eq(b)]) for b in ["1", "2", "3", "4", "5-6", "7+"]}
out["slate_band_table"] = {f"{sl}|{b}": cluster_stats(disc[disc.f_slate_fine.eq(sl) & disc.f_band.eq(b)]) for sl in ["9-11", "12+"] for b in ["[0.83, 0.86)", "[0.86, 0.89)", "[0.89, 0.92)"]}

(WORK / "cand_checks_refill3.json").write_text(json.dumps(out, indent=1, default=str))
print("cand checks written")
for k in list(cands.keys()):
    v = out[k]
    print(k, v["all"]["n"], v["all"]["hit"], v["all"]["edge"], v["all"]["p2"], "dates", v["n_dates"],
          "top_date", v["date_mix"] and list(v["date_mix"].items())[:2], "top_team", v["top_team"],
          "excl_top_team", v["excl_top_team"]["n"], v["excl_top_team"]["edge"], v["excl_top_team"]["p2"],
          "excl_top_game", v["excl_top_game"]["n"], v["excl_top_game"]["edge"])
print("lead24 home", out["lead24_contrast"]["home"], "away", out["lead24_contrast"]["away"])
print("gap02 rest", out["gap02_rest_table"])
print("gap02 modelsrc", out["gap02_model_src_table"])
print("gap02 dates", out["gap02_date_all"])
print("n2 model table", out["n2_model9095_table"])
print("same day dist", out["same_day_dist"])
print("lead table 2-4h home/away", out["lead24_contrast"]["lead_fine_ha_table"]["2-4h|home"], out["lead24_contrast"]["lead_fine_ha_table"]["2-4h|away"])
