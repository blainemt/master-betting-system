#!/usr/bin/env python3
"""CLA-928 stage 1: as-of NCAAB tempo / steal features for four seasons, from parquet only.

Reads data/cbb/{games,closing_lines,team_box_YYYY}.parquet (no database).
Sealed holdout: every game on or after 2026-12-27 PT is dropped at load, before any score is used.
Writes ncaab928_feat.csv beside this script (one row per D-I vs D-I final game, seasons 2024-2027).
All features for a game use only games on EARLIER game_days of the same season.
"""
import os
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research/claude_architect/reports/CLA-928_scripts")
SEAL_DAY = "2026-12-27"
SEAL_UTC = pd.Timestamp("2026-12-27T08:00:00Z")
K_TEMPO = 3.0      # ridge, games (CLA-162 section 3.3)
K_STEAL = 700.0    # league-prior possessions (CLA-162 section 10.1)
LAM_CTRL = 30.0    # ridge on the pace-control slope, in gap^2 units


def load():
    g = pd.read_parquet(os.path.join(ROOT, "data/cbb/games.parquet"))
    g = g[(g.game_day < SEAL_DAY) & (g.start_utc < SEAL_UTC)]          # holdout seal first
    g = g[g.final & g.box_valid & g.possessions.notna() & (g.season >= 2024)]
    g = g[g.home_conference.notna() & g.away_conference.notna()]       # D-I vs D-I only
    keep = set(g.game_id)
    tb = []
    cols = ["game_id", "team_id", "steals", "total_turnovers", "turnovers", "field_goals_attempted",
            "free_throws_attempted", "offensive_rebounds"]
    for s in (2024, 2025, 2026, 2027):
        t = pd.read_parquet(os.path.join(ROOT, f"data/cbb/team_box_{s}.parquet"), columns=cols)
        tb.append(t[t.game_id.isin(keep)])
    tb = pd.concat(tb)
    for c in cols[2:]:
        tb[c] = pd.to_numeric(tb[c], errors="coerce")
    tb["tov"] = tb.total_turnovers.fillna(tb.turnovers)
    tb["poss"] = tb.field_goals_attempted - tb.offensive_rebounds + tb.tov + 0.475 * tb.free_throws_attempted
    tb = tb.drop_duplicates(["game_id", "team_id"])[["game_id", "team_id", "steals", "tov", "poss"]]
    g = g.merge(tb.rename(columns={"team_id": "home_id", "steals": "h_stl", "tov": "h_tov", "poss": "h_poss"}),
                on=["game_id", "home_id"], how="left")
    g = g.merge(tb.rename(columns={"team_id": "away_id", "steals": "a_stl", "tov": "a_tov", "poss": "a_poss"}),
                on=["game_id", "away_id"], how="left")
    g["box_ok"] = g[["h_stl", "h_tov", "h_poss", "a_stl", "a_tov", "a_poss"]].notna().all(axis=1) & \
        (g.h_poss > 40) & (g.a_poss > 40)
    return g


def season_features(gs):
    gs = gs.sort_values(["game_day", "game_id"]).reset_index(drop=True)
    teams = pd.Index(sorted(set(gs.home_id) | set(gs.away_id)))
    nT = len(teams)
    h = teams.get_indexer(gs.home_id)
    a = teams.get_indexer(gs.away_id)
    tempo = gs.tempo.values.astype(float)
    n = len(gs)
    out = {k: np.full(n, np.nan) for k in
           ["n_h", "n_a", "muT", "t_h", "t_a", "raw_h", "raw_a", "c_h", "c_a", "sx", "nx", "muS",
            "f_h", "al_h", "f_a", "al_a"]}
    # running sums for steal / turnover rates
    st_by = np.zeros(nT); st_on = np.zeros(nT); ns_by = np.zeros(nT); ns_on = np.zeros(nT)
    own_p = np.zeros(nT); opp_p = np.zeros(nT)
    # pace-control running sums (as-of residual x as-of gap)
    ce = np.zeros(nT); cg = np.zeros(nT)
    days = gs.game_day.values
    uniq = pd.unique(days)
    start = 0
    for d in uniq:
        idx = np.where(days == d)[0]
        lo, hi = idx[0], idx[-1] + 1
        P = slice(0, lo)                                  # strictly earlier days
        if lo >= 60:
            mu = tempo[P].mean()
            cnt = np.bincount(h[P], minlength=nT) + np.bincount(a[P], minlength=nT)
            t = np.zeros(nT)
            for _ in range(8):
                num = np.bincount(h[P], weights=tempo[P] - mu - t[a[P]], minlength=nT) + \
                      np.bincount(a[P], weights=tempo[P] - mu - t[h[P]], minlength=nT)
                t = num / (cnt + K_TEMPO)
            rawsum = np.bincount(h[P], weights=tempo[P], minlength=nT) + np.bincount(a[P], weights=tempo[P], minlength=nT)
            raw = np.where(cnt > 0, rawsum / np.maximum(cnt, 1) - mu, 0.0)
            tot_p = own_p.sum()
            muS = st_by.sum() / tot_p if tot_p > 0 else np.nan
            muN = ns_by.sum() / tot_p if tot_p > 0 else np.nan
            forced = (st_by + muS * K_STEAL) / (opp_p + K_STEAL)
            allowed = (st_on + muS * K_STEAL) / (own_p + K_STEAL)
            nforced = (ns_by + muN * K_STEAL) / (opp_p + K_STEAL)
            ncommit = (ns_on + muN * K_STEAL) / (own_p + K_STEAL)
            c = ce / (cg + LAM_CTRL)
            hh, aa = h[lo:hi], a[lo:hi]
            out["n_h"][lo:hi] = cnt[hh]; out["n_a"][lo:hi] = cnt[aa]
            out["muT"][lo:hi] = mu; out["muS"][lo:hi] = muS
            out["t_h"][lo:hi] = t[hh]; out["t_a"][lo:hi] = t[aa]
            out["raw_h"][lo:hi] = raw[hh]; out["raw_a"][lo:hi] = raw[aa]
            out["c_h"][lo:hi] = c[hh]; out["c_a"][lo:hi] = c[aa]
            out["f_h"][lo:hi] = forced[hh]; out["al_h"][lo:hi] = allowed[hh]
            out["f_a"][lo:hi] = forced[aa]; out["al_a"][lo:hi] = allowed[aa]
            out["sx"][lo:hi] = (forced[hh] + allowed[aa] + forced[aa] + allowed[hh]) / 2 - muS
            out["nx"][lo:hi] = (nforced[hh] + ncommit[aa] + nforced[aa] + ncommit[hh]) / 2 - muN
            # as-of pace residual and gap feed the control sums AFTER the day is scored
            e = tempo[lo:hi] - (mu + t[hh] + t[aa])
            gp = t[hh] - t[aa]
            np.add.at(ce, hh, e * gp); np.add.at(cg, hh, gp * gp)
            np.add.at(ce, aa, e * (-gp)); np.add.at(cg, aa, gp * gp)
        # now add the day's games to the steal / turnover state
        sub = gs.iloc[lo:hi]
        ok = sub.box_ok.values
        hh, aa = h[lo:hi][ok], a[lo:hi][ok]
        s = sub[ok]
        np.add.at(st_by, hh, s.h_stl.values); np.add.at(st_on, hh, s.a_stl.values)
        np.add.at(st_by, aa, s.a_stl.values); np.add.at(st_on, aa, s.h_stl.values)
        np.add.at(ns_on, hh, s.h_tov.values - s.a_stl.values); np.add.at(ns_by, hh, s.a_tov.values - s.h_stl.values)
        np.add.at(ns_on, aa, s.a_tov.values - s.h_stl.values); np.add.at(ns_by, aa, s.h_tov.values - s.a_stl.values)
        np.add.at(own_p, hh, s.h_poss.values); np.add.at(opp_p, hh, s.a_poss.values)
        np.add.at(own_p, aa, s.a_poss.values); np.add.at(opp_p, aa, s.h_poss.values)
    for k, v in out.items():
        gs[k] = v
    return gs


def main():
    g = load()
    parts = [season_features(gs.copy()) for _, gs in g.groupby("season")]
    f = pd.concat(parts, ignore_index=True)
    f["P"] = f.muT + f.t_h + f.t_a
    f["tsum"] = f.t_h + f.t_a
    f["mm"] = (f.t_h - f.t_a).abs()
    f["ixT"] = f.t_h * f.t_a
    f["cx"] = (f.c_h - f.c_a) * (f.t_h - f.t_a) / 2
    f["sch"] = (f.raw_h - f.t_h) + (f.raw_a - f.t_a)
    f["al_sum"] = f.al_h + f.al_a
    f["f_sum"] = f.f_h + f.f_a
    cl = pd.read_parquet(os.path.join(ROOT, "data/cbb/closing_lines.parquet"),
                         columns=["game_id", "book", "home_spread", "total", "home_ml", "away_ml"])
    cl = cl.drop_duplicates("game_id")
    f = f.merge(cl, on="game_id", how="left")
    f["tot"] = f.home_score + f.away_score
    f["R"] = f.tot - f.total
    f["marg"] = f.home_score - f.away_score
    f["stl_rate"] = (f.h_stl + f.a_stl) / (f.h_poss + f.a_poss)
    keep = ["game_id", "season", "game_day", "neutral", "periods", "home_id", "away_id", "home_score", "away_score",
            "tempo", "n_h", "n_a", "muT", "muS", "t_h", "t_a", "P", "tsum", "mm", "ixT", "cx", "sch", "sx", "nx",
            "al_sum", "f_sum", "stl_rate", "book", "home_spread", "total", "home_ml", "away_ml", "tot", "R", "marg"]
    f[keep].to_csv(os.path.join(OUT, "ncaab928_feat.csv"), index=False)
    fs = f[(f.n_h >= 4) & (f.n_a >= 4) & f.total.notna() & f.sx.notna()]
    print("rows", len(f), "max day", f.game_day.max())
    print(f.groupby("season").agg(games=("game_id", "size"), lined=("total", "count"),
                                  first=("game_day", "min"), last=("game_day", "max")).to_string())
    print("feature set (lined, 4+ earlier games both teams):")
    print(fs.groupby("season").agg(n=("game_id", "size"), sx_mean=("sx", "mean"), sx_sd=("sx", "std"),
                                   muS=("muS", "mean"), P_sd=("P", "std"), mm_mean=("mm", "mean"),
                                   R_mean=("R", "mean"), R_sd=("R", "std"),
                                   flag_frozen=("sx", lambda x: (x >= 0.10333).mean())).round(4).to_string())
    # realised-outcome sanity: does the as-of feature predict what it should?
    for s, d in fs.groupby("season"):
        print(s, "r(P,tempo)=%.3f r(sx,stl_rate)=%.3f r(P,total_line)=%.3f r(sx,total_line)=%.3f" % (
            d.P.corr(d.tempo), d.sx.corr(d.stl_rate), d.P.corr(d.total), d.sx.corr(d.total)))


if __name__ == "__main__":
    main()
