#!/usr/bin/env python3
"""CLA-218 second-session checks. Research only: reads CSV / JSON files, never a database.

Run from the repository root:
    python3 research/claude_architect/reports/CLA-218_scripts/cla218_checks.py

Writes checks_results.json beside this file. Sections:
  ledger     multiplicity ledger recomputed from wf_results.json
  flags      the two TWIN_* profile flags tested as written (report section 5.5)
  fidelity   text labels vs touch class, PFF season snapshot comparison, Richardson
  tails      NEW: twin features on NFL tail-total and alt-spread legs (game level)
  placed     NEW: post-mortem tag of real placed Kalshi NFL legs (CLA-217 extract)
  starters   NEW: listed starter (games file) vs previous-game primary passer
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
import overthrow_underthrow as ou  # noqa: E402

R = "research/nfl_specialist/ns9_cos028/raw/"
PBP = [R + f"play_by_play_{y}.csv.gz" for y in (2023, 2024, 2025)] + [
    "data/_guardian_backfill/2026-12-26/nfl/play_by_play_2026.csv.gz"]
GAMES = "data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv"
LEGS = "research/claude_architect/reports/CLA-128_scripts/legs_all.jsonl"
PLACED = "research/claude_architect/reports/CLA-217_scripts/shadow_rows_placed_nfl.jsonl"
PFF = "data/_guardian_paid_feeds/pff/2026-12-26/passing_summary.csv"
FOLDS = (2024, 2025, 2026)


def diff_ci(res, a, b, k):
    """mean(res[a]) - mean(res[b]) in points, with a cluster (k) 95% interval."""
    a, b = np.asarray(a, bool), np.asarray(b, bool)
    if a.sum() == 0 or b.sum() == 0:
        return None
    d = res[a].mean() - res[b].mean()
    infl = np.where(a, (res - res[a].mean()) / a.sum(),
                    np.where(b, -(res - res[b].mean()) / b.sum(), 0.0))
    ck = pd.Series(infl).groupby(np.asarray(k)).sum()
    c = len(ck)
    se = float(np.sqrt((ck ** 2).sum() * c / (c - 1))) if c > 1 else float("nan")
    return {"diff_pp": round(100 * d, 2), "lo_pp": round(100 * (d - 1.96 * se), 2),
            "hi_pp": round(100 * (d + 1.96 * se), 2), "clusters": int(c)}


def ledger():
    w = json.loads((HERE / "wf_results.json").read_text())
    out = {}
    for ft, blk in w["features"].items():
        bc = blk["by_class"]
        out[ft] = {"classes": len(bc),
                   "brier_lower": sum(v["d_brier"] < 0 for v in bc.values()),
                   "sig_lower": sorted(c for c, v in bc.items() if v["d_brier_hi"] < 0),
                   "sig_higher": sorted(c for c, v in bc.items() if v["d_brier_lo"] > 0),
                   "pooled": {k: blk["pooled"][k] for k in
                              ("n", "clusters", "hit", "brier_p0", "brier_control", "brier_feature",
                               "d_brier", "d_brier_lo", "d_brier_hi", "folds_better")}}
    return out


def flag_cuts_by_t(feats, ts):
    return {int(t): ou.expanding_flag_cuts(feats, int(t)) for t in sorted(set(ts))}


def add_flags(df, feats):
    cuts = flag_cuts_by_t(feats, df["t"])
    lo = df["t"].map(lambda t: cuts[int(t)][0]).astype(float)
    hi = df["t"].map(lambda t: cuts[int(t)][1]).astype(float)
    d = df["dir_deep"].astype(float)
    df = df.copy()
    df["short"] = (d <= lo).fillna(False)
    df["long"] = (d >= hi).fillna(False)
    return df


def flags_test(feats):
    legs = ou.load_cla128_legs(LEGS)
    m = legs.merge(feats, on=["game_id", "team"], how="inner", suffixes=("", "_f"))
    m = m[m["dir_deep"].notna() & m["inacc"].notna()]
    m = add_flags(m, feats)
    m["fam"] = m["cls"].map(ou.leg_family)
    parts = []
    for cls, G in m.groupby("cls"):
        for S in FOLDS:
            tr, te = G[G["s"] < S], G[G["s"] == S]
            if len(te) == 0 or len(tr) < 200:
                continue
            parts.append(te.assign(p0=(tr["y"].sum() + 1.0) / (len(tr) + 2.0)))
    T = pd.concat(parts, ignore_index=True)
    out = {"test_legs": int(len(T))}
    for fam, G in T.groupby("fam"):
        y, p0, k = G["y"].to_numpy(float), G["p0"].to_numpy(float), G["t"].to_numpy()
        none = ~(G["short"] | G["long"]).to_numpy()
        blk = {"unflagged": {"n": int(none.sum()), "hit": round(float(y[none].mean()), 4),
                             "base": round(float(p0[none].mean()), 4)}}
        for fl in ("short", "long"):
            a = G[fl].to_numpy()
            blk[fl] = {"n": int(a.sum()), "hit": round(float(y[a].mean()), 4) if a.any() else None,
                       "base": round(float(p0[a].mean()), 4) if a.any() else None,
                       "vs_unflagged": diff_ci(y - p0, a, none, k)}
        out[fam] = blk
    return out


def fidelity(plays):
    out = {}
    lab = plays[plays["text_dir"].notna()]
    out["text_by_touch"] = {f"{a}|{b}": int(n) for (a, b), n in
                            lab.groupby(["text_dir", "touch"]).size().items()}
    out["text_by_season"] = {f"{a}|{int(b)}": int(n) for (a, b), n in
                             lab.groupby(["text_dir", "season"]).size().items()}
    out["aimed_by_season"] = {int(k): int(v) for k, v in plays.groupby("season").size().items()}
    out["touch_counts"] = {k: int(v) for k, v in plays["touch"].value_counts().items()}
    p = plays[plays["season"] == 2026]
    a = p.groupby(["passer_player_id", "passer_player_name"]).agg(
        att=("touch", "size"),
        unt=("touch", lambda s: int((s == "inc_untouched").sum())),
        reach=("touch", lambda s: int(s.isin(["inc_reach", "int"]).sum())),
        inc_hit=("touch", lambda s: int((s == "inc_hit").sum())),
        comp=("touch", lambda s: int((s == "comp").sum()))).reset_index()

    def key(n):
        t = [x for x in str(n).replace(".", " ").split() if x.strip(".").upper() not in
             ("JR", "SR", "II", "III", "IV", "V")]
        return (t[0][0] + "." + t[-1]).upper() if len(t) >= 2 else str(n).upper()

    a["key"] = a["passer_player_name"].map(key)
    pf = pd.read_csv(PFF)
    pf = pf[pf["position"] == "QB"].copy()
    pf["key"] = pf["player"].map(key)
    a = a[a["att"] >= 150].drop_duplicates("key", keep=False)
    pf = pf[pf["attempts"] >= 150].drop_duplicates("key", keep=False)
    j = a.merge(pf, on="key", how="inner")
    j["inacc"] = 100.0 - j["accuracy_percent"]
    out["pff"] = {
        "qbs": int(len(j)), "att_ratio": round(float(j["att"].sum() / j["attempts"].sum()), 4),
        "r_untouched": round(float(np.corrcoef(j["unt"] / j["att"], j["inacc"])[0, 1]), 3),
        "r_reach_or_int": round(float(np.corrcoef(j["reach"] / j["att"], j["inacc"])[0, 1]), 3),
        "r_incompletion": round(float(np.corrcoef(1 - j["comp"] / j["att"], j["inacc"])[0, 1]), 3),
        "untouched": int(j["unt"].sum()), "pff_thrown_aways": int(j["thrown_aways"].sum()),
        "pff_drops": int(j["drops"].sum()), "inc_hit": int(j["inc_hit"].sum()),
        "pff_hit_as_threw": int(j["hit_as_threw"].sum()),
        "r_inc_hit_vs_hit_as_threw": round(float(np.corrcoef(j["inc_hit"], j["hit_as_threw"])[0, 1]), 3)}
    r = p[p["passer_player_name"] == "A.Richardson"]
    out["richardson_2026"] = {"aimed": int(len(r)), "weeks": sorted(int(x) for x in r["week"].unique()),
                              "touch": {k: int(v) for k, v in r["touch"].value_counts().items()},
                              "deep": {k: int(v) for k, v in
                                       r[r["bucket"] == "deep"]["touch"].value_counts().items()}}
    return out


def tails(feats):
    """Twin features on game-level tail legs. Rungs sit a fixed distance from the closing line,
    so each leg is defined with pre-game information only. Control: the closing total."""
    g = pd.read_csv(GAMES, low_memory=False)
    g = g[(g["season"] >= 2023) & (g["game_type"] == "REG") & g["result"].notna()
          & g["total_line"].notna() & g["spread_line"].notna()]
    f = feats.set_index(["game_id", "team"])
    rows = []
    for r in g.itertuples(index=False):
        try:
            h, a = f.loc[(r.game_id, r.home_team)], f.loc[(r.game_id, r.away_team)]
        except KeyError:
            continue
        if pd.isna(h["dir_deep"]) or pd.isna(a["dir_deep"]):
            continue
        tot, ats = float(r.total), float(r.result) - float(r.spread_line)
        base = {"s": int(r.season), "w": int(r.week), "game_id": r.game_id,
                "total_line": float(r.total_line),
                "g_dir_deep_sum": float(h["dir_deep"] + a["dir_deep"]),
                "g_ur_deep_sum": float(h["ur_deep"] + a["ur_deep"]),
                "g_ou_deep_sum": float(h["ou_deep"] + a["ou_deep"]),
                "g_dir_deep_absdiff": abs(float(h["dir_deep"] - a["dir_deep"]))}
        for d in (10, 14, 17, 21):     # points away from the closing total / spread
            for cls, y in ((f"tot|no_over_{d}", tot < r.total_line + d + 0.5),
                           (f"tot|yes_over_{d}", tot > r.total_line - d - 0.5),
                           (f"spr|home_{d}", ats > -(d - 0.5)), (f"spr|away_{d}", ats < d - 0.5)):
                rows.append(dict(base, cls=cls, y=int(bool(y))))
    L = pd.DataFrame(rows)
    out = {"games": int(L["game_id"].nunique()), "legs": int(len(L)),
           "games_by_season": {int(k): int(v) for k, v in
                               L.drop_duplicates("game_id").groupby("s").size().items()},
           "features": {}}
    keep = ("n", "clusters", "hit", "brier_p0", "brier_control", "brier_feature", "d_brier",
            "d_brier_lo", "d_brier_hi", "folds_better", "folds", "resid_top_minus_bottom_tercile",
            "contrast_lo", "contrast_hi", "ge90_control", "ge90_feature")
    for ft in ("g_dir_deep_sum", "g_ur_deep_sum", "g_ou_deep_sum", "g_dir_deep_absdiff"):
        rw = ou.walk_forward(L, ft, control="total_line", folds=FOLDS, shrink=200.0, min_train=100)
        blk = {"pooled": {k: v for k, v in ou.summarize(rw).items() if k in keep}}
        rw["grp"] = rw["cls"].str.rsplit("_", n=1).str[0]
        rw["dist"] = "dist_" + rw["cls"].str.rsplit("_", n=1).str[1]
        for col in ("grp", "dist"):
            for grp, G in rw.groupby(col):
                blk[grp] = {k: v for k, v in ou.summarize(G).items() if k in keep}
        blk["by_class"] = {c: {k: v for k, v in ou.summarize(G).items()
                               if k in ("n", "hit", "d_brier", "d_brier_lo", "d_brier_hi")}
                           for c, G in rw.groupby("cls")}
        out["features"][ft] = blk
    return out


def placed(feats):
    pl = pd.DataFrame([json.loads(x) for x in open(PLACED)])
    j = ou.tag_legs(pl, feats)          # the module's post-mortem tagger (as-of cuts)
    j["short"] = j["nfl02_flag"] == "short_miss"
    j["long"] = j["nfl02_flag"] == "long_miss"
    j["y"] = (j["result"] == "hit").astype(int)
    j["passing_game"] = j["stat_group"].isin(["qb_passing", "receiving"])
    j["has_twin"] = j["dir_deep"].notna()
    out = {"rows": int(len(j)), "joined_to_team_game": int(j["direction_tier"].notna().sum()),
           "games": int(j["game_id"].nunique()),
           "passing_game_legs": int(j["passing_game"].sum()),
           "passing_game_pregame": int((j["passing_game"] & ~j["placed_in_game"]).sum()),
           "starter_was_expected": None, "cells": {}}
    pg = j[j["passing_game"] & ~j["placed_in_game"].astype(bool)]
    ok = pg[pg["expected_qb_id"].notna()]
    out["starter_was_expected"] = {"n": int(len(ok)),
                                   "match": int((ok["expected_qb_id"] == ok["actual_qb_id"]).sum())}
    out["passing_game_pregame_games"] = int(pg["game_id"].nunique())
    out["passing_game_pregame_with_ask"] = int(pg["ask"].notna().sum())
    out["passing_game_pregame_by_game"] = {k: int(v) for k, v in pg.groupby("game_id").size().items()}
    pg = pg.assign(flag=np.where(~pg["has_twin"], "no_twin",
                                 np.where(pg["short"], "short_miss",
                                          np.where(pg["long"], "long_miss", "unflagged"))))
    for (fam, fl), G in pg.groupby(["leg_family", "flag"]):
        q = G[G["ask"].notna()]
        out["cells"][f"{fam}|{fl}"] = {
            "n": int(len(G)), "games": int(G["game_id"].nunique()), "hit": round(float(G["y"].mean()), 4),
            "n_with_ask": int(len(q)),
            "mean_ask": round(float(q["ask"].mean()), 4) if len(q) else None,
            "hit_with_ask": round(float(q["y"].mean()), 4) if len(q) else None,
            "brier_ask": round(float(((q["y"] - q["ask"]) ** 2).mean()), 5) if len(q) else None}
    for fl, G in pg.groupby("flag"):
        out["cells"][f"ALL|{fl}"] = {"n": int(len(G)), "games": int(G["game_id"].nunique()),
                                     "hit": round(float(G["y"].mean()), 4)}
    return out


def starters(qbg):
    g = pd.read_csv(GAMES, low_memory=False)
    tg = ou.team_games(qbg)
    rows = []
    for side in ("home", "away"):
        x = g[["game_id", "season", "week", f"{side}_team", f"{side}_qb_id", f"{side}_score"]].copy()
        x.columns = ["game_id", "season", "week", "posteam", "listed", "score"]
        rows.append(x)
    x = pd.concat(rows, ignore_index=True)
    played = x.merge(tg, on=["game_id", "posteam"], how="inner")
    has = played[played["eqb"].notna() & played["listed"].notna()]
    out = {"played_team_games": int(len(has)),
           "listed_equals_primary_passer": int((has["listed"] == has["qb"]).sum()),
           "prev_game_equals_primary_passer": int((has["eqb"] == has["qb"]).sum()),
           "prev_game_equals_listed": int((has["eqb"] == has["listed"]).sum())}
    up = x[(x["season"] == 2026) & x["score"].isna()]
    last = tg.sort_values("t").groupby("posteam").tail(1).set_index("posteam")["qb"]
    up = up.assign(prev=up["posteam"].map(last))
    out["unplayed_2026"] = {
        "team_games": int(len(up)), "with_listed": int(up["listed"].notna().sum()),
        "by_week_listed": {int(k): int(v) for k, v in
                           up[up["listed"].notna()].groupby("week").size().items()},
        "week16_changes": sorted(f"{r.posteam}:{r.prev}->{r.listed}" for r in
                                 up[(up["week"] == 16) & up["listed"].notna()
                                    & (up["listed"] != up["prev"])].itertuples())}
    return out


def ticker_parse(feats):
    """Real-ticker test of kalshi_leg_context: every placed NFL leg in the CLA-217 extract is
    looked up through rows built for its game; the team found must equal the team CLA-217
    assigned by its own parser."""
    pl = [json.loads(x) for x in open(PLACED)]
    g = pd.read_csv(GAMES, low_memory=False).set_index("game_id")
    fidx = feats.set_index(["game_id", "team"])
    rows = []
    for gid in sorted({r["game_id"] for r in pl if r.get("game_id")}):
        if gid not in g.index:
            continue
        gr = g.loc[gid]
        for team, opp in ((gr["home_team"], gr["away_team"]), (gr["away_team"], gr["home_team"])):
            if (gid, team) not in fidx.index:
                continue
            f = dict(fidx.loc[(gid, team)].to_dict(), game_id=gid, team=team)
            rows.append(ou.make_shadow_row(f, "2026-01-01T00:00:00Z", opponent=opp, game=gr.to_dict()))
    idx = ou.index_shadow(rows)
    out = {"legs": len(pl), "rows_built": len(rows), "no_row": 0, "game_scope": 0,
           "player_team_match": 0, "player_team_mismatch": [], "is_prot_agree": 0,
           "applies_agree": 0, "game_scope_series": {}, "no_row_games": {}}
    for r in pl:
        c = ou.kalshi_leg_context(r["ticker"], idx)
        if c is None:
            out["no_row"] += 1
            out["no_row_games"][str(r.get("game_id"))] = out["no_row_games"].get(str(r.get("game_id")), 0) + 1
            continue
        out["is_prot_agree"] += int(c["is_prot"] == bool(r["is_prot"]))
        out["applies_agree"] += int(c["applies"] == (r["stat_group"] in ("qb_passing", "receiving")))
        if c["scope"] == "game":
            out["game_scope"] += 1
            out["game_scope_series"][r["series"]] = out["game_scope_series"].get(r["series"], 0) + 1
        elif c["teams"][0]["team"] == r["team"]:
            out["player_team_match"] += 1
        else:
            out["player_team_mismatch"].append([r["ticker"], r["team"], c["teams"][0]["team"]])
    return out


def known_starter_sensitivity(qbg):
    """Sensitivity only: rerun the rung-leg walk-forward with the window of the starter named in
    the games file. For played games that field is the quarterback who did start, which is known
    at kickoff rather than at bet time, so this is an upper bound on what a perfect listed-starter
    source could add. It is not a promotable result."""
    g = pd.read_csv(GAMES, low_memory=False)
    m = {}
    for side in ("home", "away"):
        for gid, tm, q in zip(g["game_id"], g[f"{side}_team"], g[f"{side}_qb_id"]):
            if isinstance(q, str):
                m[(gid, tm)] = q
    tg = ou.team_games(qbg)
    known = [m.get((a, b)) for a, b in zip(tg["game_id"], tg["posteam"])]
    tg = tg.assign(eqb=[k if k is not None else e for k, e in zip(known, tg["eqb"])])
    feats = ou.asof_features(qbg, tg=tg)
    legs = ou.load_cla128_legs(LEGS)
    j = legs.merge(feats, on=["game_id", "team"], how="inner", suffixes=("", "_f"))
    out = {"team_games_with_twin": int(feats["dir_deep"].notna().sum()),
           "legs_with_twin": int(j["dir_deep"].notna().sum()), "features": {}}
    keep = ("n", "hit", "brier_control", "brier_feature", "d_brier", "d_brier_lo", "d_brier_hi",
            "folds_better", "resid_top_minus_bottom_tercile", "contrast_lo", "contrast_hi",
            "ge90_control", "ge90_feature")
    for ft in ("ou_deep", "ur_deep", "dir_deep", "dir_all"):
        rw = ou.walk_forward(j, ft)
        blk = {"pooled": {k: v for k, v in ou.summarize(rw).items() if k in keep}}
        for fam, G in rw.groupby("fam"):
            blk[fam] = {k: v for k, v in ou.summarize(G).items() if k in keep}
        out["features"][ft] = blk
    return out


def main():
    plays = ou.build_play_table(ou.load_pbp(PBP))
    qbg = ou.qb_game_counts(plays)
    feats = ou.asof_features(qbg)
    res = {"ledger": ledger(), "flags": flags_test(feats), "fidelity": fidelity(plays),
           "tails": tails(feats), "placed": placed(feats), "starters": starters(qbg),
           "ticker_parse": ticker_parse(feats),
           "known_starter_sensitivity": known_starter_sensitivity(qbg)}
    (HERE / "checks_results.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: ("written" if v else "empty") for k, v in res.items()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
