#!/usr/bin/env python3
"""CLA-316 stage 1: as-of charted blitz features (research only, read-only inputs).

Inputs (all files, no database):
  research/nfl_specialist/ns9_cos028/raw/play_by_play_{2023,2024,2025}.csv.gz
  research/nfl_specialist/ns9_cos028/raw/pbp_participation_{2023,2024,2025}.parquet
  research/matchup_features/cos061_tactical/nfl_tactical_features.parquet  (FTN, strictly prior)
Outputs (this folder): tg_features.csv, league_mechanism.json, qa.json
"""
import json
import numpy as np
import pandas as pd

REPO = "/workspace/master-betting/"
RAW = REPO + "research/nfl_specialist/ns9_cos028/raw/"
OUT = REPO + "research/claude_architect/reports/CLA-316_scripts/"
SEASONS = (2023, 2024, 2025)
K_SHRINK = 150.0      # pseudo-dropbacks toward the league rate
MIN_GAMES = 4         # defence needs 4 prior games
WIN = 8               # defence window, games
QB_WIN = 24           # quarterback window, games
QB_MIN = 20           # dropbacks needed in each split
QB_K = 60.0           # shrink for the quarterback split
PRIOR = 0.27          # league prior until 2,000 charted dropbacks exist

PB_COLS = ["game_id", "play_id", "season", "week", "season_type", "posteam", "defteam", "qb_dropback",
           "pass_attempt", "sack", "qb_scramble", "yards_gained", "passer_player_id", "passer_player_name",
           "rusher_player_id", "complete_pass", "air_yards", "interception", "play_type", "two_point_attempt"]


def load_plays():
    pb = pd.concat([pd.read_csv(f"{RAW}play_by_play_{y}.csv.gz", usecols=PB_COLS, low_memory=False) for y in SEASONS])
    pa = pd.concat([pd.read_parquet(f"{RAW}pbp_participation_{y}.parquet",
                                    columns=["nflverse_game_id", "play_id", "number_of_pass_rushers", "was_pressure",
                                             "time_to_throw"]) for y in SEASONS])
    pa = pa.rename(columns={"nflverse_game_id": "game_id"})
    pb["play_id"] = pb["play_id"].astype(int)
    pa["play_id"] = pa["play_id"].astype(int)
    d = pb[(pb["qb_dropback"] == 1) & (pb["two_point_attempt"] != 1) & pb["posteam"].notna()].copy()
    d = d.merge(pa, on=["game_id", "play_id"], how="left")
    nr = d["number_of_pass_rushers"]
    d["state"] = np.where(nr.isna() | (nr == 0), "missing", np.where((nr >= 1) & (nr <= 8), "ok", "invalid"))
    d["ok"] = (d["state"] == "ok").astype(int)
    d["blitz"] = ((nr >= 5) & (d["ok"] == 1)).astype(int)
    d["press"] = (d["was_pressure"].fillna(False).astype(bool) & (d["ok"] == 1)).astype(int)
    d["pyd"] = np.where(d["complete_pass"] == 1, d["yards_gained"].fillna(0), 0.0)
    d["qb"] = d["passer_player_id"].where(d["passer_player_id"].notna(), d["rusher_player_id"])
    d["t"] = d["season"] * 100 + d["week"]
    d["short"] = ((d["air_yards"] <= 2) & (d["pass_attempt"] == 1) & (d["sack"] != 1)).astype(int)
    d["att"] = ((d["pass_attempt"] == 1) & (d["sack"] != 1)).astype(int)
    d["expl"] = (d["pyd"] >= 20).astype(int)
    return d


def mechanism(d):
    v = d[d["ok"] == 1]
    out = {}
    for name, g in (("blitz5", v[v["blitz"] == 1]), ("rush4_or_fewer", v[v["blitz"] == 0])):
        a = g[g["att"] == 1]
        out[name] = {"dropbacks": int(len(g)), "pass_yds_per_dropback": float(g["pyd"].mean()),
                     "sd_pass_yds": float(g["pyd"].std()), "sack_rate": float((g["sack"] == 1).mean()),
                     "pressure_rate": float(g["press"].mean()), "comp_pct": float((a["complete_pass"] == 1).mean()),
                     "air_yards": float(a["air_yards"].mean()), "short_throw_share": float(a["short"].mean()),
                     "int_rate": float((a["interception"] == 1).mean()), "explosive20_rate": float(g["expl"].mean()),
                     "time_to_throw": float(g["time_to_throw"].mean()), "scramble_rate": float((g["qb_scramble"] == 1).mean())}
    return out


def defence_asof(d):
    D = d.groupby(["game_id", "season", "week", "t", "season_type", "defteam", "posteam"], as_index=False).agg(
        db=("ok", "size"), nv=("ok", "sum"), nb=("blitz", "sum"), npr=("press", "sum"), sk=("sack", "sum"),
        ninv=("state", lambda s: int((s == "invalid").sum())))
    D = D.sort_values(["t", "game_id"]).reset_index(drop=True)
    # league running totals strictly before each week code
    wk = D.groupby("t", as_index=False).agg(nv=("nv", "sum"), nb=("nb", "sum"), npr=("npr", "sum"))
    wk["cnv"] = wk["nv"].cumsum().shift(1).fillna(0)
    wk["cnb"] = wk["nb"].cumsum().shift(1).fillna(0)
    wk["cnp"] = wk["npr"].cumsum().shift(1).fillna(0)
    wk["mu"] = np.where(wk["cnv"] >= 2000, wk["cnb"] / wk["cnv"].replace(0, np.nan), PRIOR)
    wk["mup"] = np.where(wk["cnv"] >= 2000, wk["cnp"] / wk["cnv"].replace(0, np.nan), np.nan)
    mu = dict(zip(wk["t"], wk["mu"]))
    mup = dict(zip(wk["t"], wk["mup"]))
    rows = []
    for team, g in D.groupby("defteam"):
        g = g.sort_values("t").reset_index(drop=True)
        for i in range(len(g)):
            c = g.iloc[i]
            h = g.iloc[:i]
            h = h[(c["season"] - h["season"]) <= 1].tail(WIN)
            r = {"g": c["game_id"], "tm": c["posteam"], "d": team, "s": int(c["season"]), "w": int(c["week"]),
                 "t": int(c["t"]), "st": c["season_type"], "mu": float(mu[c["t"]]), "n_hist": int(len(h))}
            if len(h) >= MIN_GAMES and h["nv"].sum() > 0:
                m, mp = mu[c["t"]], mup[c["t"]]
                r["r5"] = float((h["nb"].sum() + K_SHRINK * m) / (h["nv"].sum() + K_SHRINK))
                r["r5_raw"] = float(h["nb"].sum() / h["nv"].sum())
                if mp == mp:
                    r["prs"] = float((h["npr"].sum() + K_SHRINK * mp) / (h["nv"].sum() + K_SHRINK))
                r["dsk"] = float(h["sk"].sum() / h["db"].sum())
                r["cov"] = float(h["nv"].sum() / h["db"].sum())
            rows.append(r)
    F = pd.DataFrame(rows)
    return D, F


def week_rank(F, col, out):
    F[out] = np.nan
    for t, g in F.groupby("t"):
        v = g[col].dropna()
        if len(v) < 8:
            continue
        vals = v.values
        F.loc[v.index, out] = [(vals < x).sum() / (len(vals) - 1) for x in vals]
    return F


def qb_response(d, F):
    v = d[d["ok"] == 1]
    tgq = d.groupby(["game_id", "posteam", "t", "qb"], as_index=False).size()
    prim = tgq.sort_values("size").groupby(["game_id", "posteam", "t"], as_index=False).tail(1)
    prim = prim.sort_values(["posteam", "t"])
    prim["eqb"] = prim.groupby("posteam")["qb"].shift(1)
    key = {(r.game_id, r.posteam): (r.qb, r.eqb) for r in prim.itertuples()}
    v = v.assign(nb_=v["blitz"], nn_=1 - v["blitz"], yb_=v["pyd"] * v["blitz"], yn_=v["pyd"] * (1 - v["blitz"]),
                 sb_=(v["sack"] == 1) * v["blitz"], sn_=(v["sack"] == 1) * (1 - v["blitz"]))
    QG = v.groupby(["qb", "game_id", "t"], as_index=False)[["nb_", "nn_", "yb_", "yn_", "sb_", "sn_"]].sum()
    QG = QG.sort_values(["qb", "t"])
    hist = {q: g for q, g in QG.groupby("qb")}
    names = d.dropna(subset=["passer_player_name"]).groupby("passer_player_id")["passer_player_name"].first().to_dict()
    add = []
    for r in F.itertuples():
        qb, eqb = key.get((r.g, r.tm), (None, None))
        o = {"qb": qb, "eqb": eqb, "eqb_name": names.get(eqb), "qb_change": int(eqb is not None and eqb == eqb and qb != eqb)}
        if eqb is not None and eqb == eqb and eqb in hist:
            h = hist[eqb]
            h = h[h["t"] < r.t].tail(QB_WIN)
            nb, nn = h["nb_"].sum(), h["nn_"].sum()
            o["qb_nb"], o["qb_nn"] = int(nb), int(nn)
            if nb >= QB_MIN and nn >= QB_MIN:
                sh = nb / (nb + QB_K)
                o["resp_raw"] = float(h["yb_"].sum() / nb - h["yn_"].sum() / nn)
                o["resp"] = float(sh * o["resp_raw"])
                o["resp_sk"] = float(sh * (h["sb_"].sum() / nb - h["sn_"].sum() / nn))
        add.append(o)
    A = pd.DataFrame(add)
    return pd.concat([F.reset_index(drop=True), A], axis=1)


def ftn_features():
    t = pd.read_parquet(REPO + "research/matchup_features/cos061_tactical/nfl_tactical_features.parquet",
                        columns=["gid", "team", "season", "week", "tb_nfl_opp_blitz_rate", "tb_nfl_opp_pressure_rate",
                                 "tb_nfl_opp_sack_rate"])
    g = t.groupby(["gid", "team"], as_index=False).agg(
        ftn_bz=("tb_nfl_opp_blitz_rate", "first"), ftn_pr=("tb_nfl_opp_pressure_rate", "first"),
        ftn_sk=("tb_nfl_opp_sack_rate", "first"), ftn_nuniq=("tb_nfl_opp_blitz_rate", "nunique"),
        fw=("week", "first"))
    g.loc[g["fw"] < 4, ["ftn_bz", "ftn_pr", "ftn_sk"]] = np.nan   # weeks 1-3 are mostly the 0.27 prior
    return g.rename(columns={"gid": "g", "team": "tm"}).drop(columns=["fw"])


def main():
    d = load_plays()
    qa = {"dropbacks": int(len(d)), "state_counts": d["state"].value_counts().to_dict(),
          "state_by_season": {int(s): g["state"].value_counts().to_dict() for s, g in d.groupby("season")},
          "league_rush5_rate_by_season": {int(s): float(g.loc[g.ok == 1, "blitz"].mean()) for s, g in d.groupby("season")},
          "league_pressure_rate_by_season": {int(s): float(g.loc[g.ok == 1, "press"].mean()) for s, g in d.groupby("season")}}
    json.dump(mechanism(d), open(OUT + "league_mechanism.json", "w"), indent=1)
    D, F = defence_asof(d)
    F = qb_response(d, F)
    F = F.merge(ftn_features(), on=["g", "tm"], how="left")
    for col, out in (("r5", "r5_rank"), ("prs", "prs_rank"), ("ftn_bz", "ftn_bz_rank"), ("ftn_pr", "ftn_pr_rank")):
        F = week_rank(F, col, out)
    F["shift_ypg"] = (F["r5"] - F["mu"]) * F["resp"] * 38.0
    # split-half persistence of the raw per-game rate (regular season; first 8 vs the rest of a team-season)
    Dr = D[D["season_type"] == "REG"].sort_values(["defteam", "t"]).copy()
    Dr["i"] = Dr.groupby(["defteam", "season"]).cumcount()
    h1 = Dr[Dr.i < 8].groupby(["defteam", "season"]).agg(a=("nb", "sum"), b=("nv", "sum"), c=("npr", "sum"))
    h2 = Dr[Dr.i >= 8].groupby(["defteam", "season"]).agg(a=("nb", "sum"), b=("nv", "sum"), c=("npr", "sum"))
    j = h1.join(h2, lsuffix="1", rsuffix="2").dropna()
    qa["split_half_rush5"] = float(np.corrcoef(j.a1 / j.b1, j.a2 / j.b2)[0, 1])
    qa["split_half_pressure"] = float(np.corrcoef(j.c1 / j.b1, j.c2 / j.b2)[0, 1])
    qa["team_seasons"] = int(len(j))
    sd = Dr.groupby(["defteam", "season"]).agg(a=("nb", "sum"), b=("nv", "sum"))
    qa["team_season_rush5_sd"] = float((sd.a / sd.b).std())
    qa["team_season_rush5_min_max"] = [float((sd.a / sd.b).min()), float((sd.a / sd.b).max())]
    qa["tg_rows"] = int(len(F))
    qa["tg_with_r5"] = int(F["r5"].notna().sum())
    qa["tg_with_ftn"] = int(F["ftn_bz"].notna().sum())
    qa["tg_with_resp"] = int(F["resp"].notna().sum())
    qa["ftn_rows_conflicting_values"] = int((F["ftn_nuniq"] > 1).sum())
    m = F.dropna(subset=["r5", "ftn_bz"])
    qa["corr_r5_vs_ftn_asof"] = float(np.corrcoef(m.r5, m.ftn_bz)[0, 1])
    m = F.dropna(subset=["prs", "ftn_pr"])
    qa["corr_pressure_part_vs_ftn_asof"] = float(np.corrcoef(m.prs, m.ftn_pr)[0, 1])
    qa["resp_quantiles_2023"] = [float(x) for x in F.loc[F.s == 2023, "resp"].dropna().quantile([0.1, 1 / 3, 0.5, 2 / 3, 0.9])]
    qa["resp_sd_all"] = float(F["resp"].std())
    qa["resp_raw_sd_all"] = float(F["resp_raw"].std())
    qa["shift_ypg_quantiles"] = [float(x) for x in F["shift_ypg"].dropna().quantile([0.01, 0.05, 0.5, 0.95, 0.99])]
    qa["qb_change_rate"] = float(F["qb_change"].mean())
    # persistence of the quarterback split: same QB, consecutive seasons, raw split
    v = d[d["ok"] == 1]
    qs = v.groupby(["qb", "season", "blitz"]).agg(n=("pyd", "size"), y=("pyd", "sum")).unstack("blitz")
    qs.columns = ["n0", "n1", "y0", "y1"]
    qs = qs[(qs.n0 >= 150) & (qs.n1 >= 60)]
    qs["split"] = qs.y1 / qs.n1 - qs.y0 / qs.n0
    sp = qs["split"].unstack("season")
    pairs = pd.concat([sp[[2023, 2024]].dropna().set_axis(["a", "b"], axis=1), sp[[2024, 2025]].dropna().set_axis(["a", "b"], axis=1)])
    qa["qb_split_year_to_year_corr"] = float(np.corrcoef(pairs.a, pairs.b)[0, 1]) if len(pairs) > 5 else None
    qa["qb_split_pairs"] = int(len(pairs))
    qa["qb_split_sd_qualified"] = float(qs["split"].std())
    F.to_csv(OUT + "tg_features.csv", index=False)
    json.dump(qa, open(OUT + "qa.json", "w"), indent=1)
    print(json.dumps(qa, indent=1))
    print(json.dumps(json.load(open(OUT + "league_mechanism.json")), indent=1))


if __name__ == "__main__":
    main()
