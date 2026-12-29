#!/usr/bin/env python3
"""CLA-308: tests of the short-start lead left open by CLA-258 (MLB-04). Research only.

  parity      the new state reproduces CLA-258's u_short10 on every start
  mechanism   [W] does the top-six short-start flag predict short / early / opener starts and lost strikeout
              floors on the NEXT start, beyond the pitcher's own history? (box files 2024-2026, no prices)
  floor_box   [W] YES strikeout floors rated 90%+ by a walk-forward base model: flagged against unflagged,
              by season. 2024 and 2025 are independent of the 2026 Kalshi legs the lead was found on.
  kalshi      [K] replay of the frozen gate on 2026 legs, with team-clustered errors, a team-label
              permutation, leave-one-team-out, decomposition and exit-class mediation

Writes out/results.json, the shadow rows, the state, the frozen constants and the gate-leg extract.
"""
import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import floor_exit_risk as fer  # noqa: E402
import forward_gate as fg  # noqa: E402

q = fer.q
BASE = ["p_outs", "p_bf", "p_pit", "p_k_bf", "p_r_bf", "p_nlog", "home"]
PIT_X = ["ser_p_short10", "ser_p_open"]
TEST = [2024, 2025, 2026]
LEDGER = []


def led(family, cell, name, z=None):
    LEDGER.append({"family": family, "cell": cell, "test": name, "z": None if z is None else round(float(z), 3)})


def r4(x, n=4):
    return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else round(float(x), n)


def fit_logit(X, y, lam=1.0, iters=40):
    X1 = np.column_stack([np.ones(len(X)), X])
    w = np.zeros(X1.shape[1])
    R = lam * np.eye(X1.shape[1])
    R[0, 0] = 0.0
    for _ in range(iters):
        p = 1.0 / (1.0 + np.exp(-np.clip(X1 @ w, -30, 30)))
        W = p * (1 - p) + 1e-9
        step = np.linalg.solve((X1 * W[:, None]).T @ X1 + R, X1.T @ (y - p) - R @ w)
        w = w + step
        if np.max(np.abs(step)) < 1e-8:
            break
    return w


def predict(w, X):
    return 1.0 / (1.0 + np.exp(-np.clip(np.column_stack([np.ones(len(X)), X]) @ w, -30, 30)))


def ridge_wf(d, y, feats):
    """Walk-forward base probability: train on seasons before T, predict season T."""
    p = pd.Series(np.nan, index=d.index)
    for T in TEST:
        tr, te = d.season < T, d.season == T
        mu, sd = d.loc[tr, feats].mean(), d.loc[tr, feats].std().replace(0, 1)
        w = fit_logit(((d.loc[tr, feats] - mu) / sd).values, y[tr].values.astype(float))
        p[te] = predict(w, ((d.loc[te, feats] - mu) / sd).values)
    return p


def contrast(x, flag, dates, teams, family, cell, name):
    flag = np.asarray(flag, bool)
    dd, sd_ = fg.cboot_diff(x, flag, ~flag, dates)
    _, st_ = fg.cboot_diff(x, flag, ~flag, teams)
    if dd is None:
        return {"n_flag": int(flag.sum())}
    led(family, cell, name, dd / sd_)
    return {"n_flag": int(flag.sum()), "n_unflag": int((~flag).sum()), "diff_pp": r4(dd * 100), "se_date_pp": r4(sd_ * 100),
            "z_date": r4(dd / sd_), "se_team_pp": r4(st_ * 100), "z_team": r4(dd / st_)}


def slope(y, p, z, dates, teams, family, cell, name):
    b = fg._slope_block(np.asarray(y, float), np.asarray(p, float), np.asarray(z, float), list(dates), list(teams))
    led(family, cell, name, b["z_date"])
    return b


# ---- parity --------------------------------------------------------------------------------------------------
def sec_parity(d, ref_path):
    out = {"starts": int(len(d)), "own_vs_cla258_formula_max_abs_diff": float((d.ser_u_short10 - d.u_short10).abs().max())}
    if os.path.exists(ref_path):
        ref = pd.read_parquet(ref_path)[["game_pk", "team_id", "u_short10"]].rename(columns={"u_short10": "u_ref"})
        m = d.merge(ref, on=["game_pk", "team_id"], how="inner")
        out["joined_to_cla258_parquet"] = int(len(m))
        out["vs_cla258_parquet_max_abs_diff"] = float((m.u_short10 - m.u_ref).abs().max())
    out["flag_share_by_season"] = {int(s): r4(v) for s, v in d.groupby("season").ser_flag.mean().items()}
    out["teams_flagged_per_date_2024plus"] = {
        "min": int(d[d.season >= 2024].groupby("date").apply(lambda x: x[x.ser_flag].team_id.nunique()).min()),
        "max": int(d[d.season >= 2024].groupby("date").apply(lambda x: x[x.ser_flag].team_id.nunique()).max())}
    # persistence of the flag: how many of this season's opening top six are still top six at season end
    pers = {}
    for s in TEST:
        x = d[d.season == s].sort_values("date")
        first = x.groupby("team_id").ser_flag.first()
        last = x.groupby("team_id").ser_flag.last()
        pers[s] = {"opening_flagged": int(first.sum()), "still_flagged_at_end": int((first & last).sum()),
                   "share_of_team_dates_flagged_given_opening_flag": r4(x[x.team_id.isin(first[first].index)].ser_flag.mean())}
    out["flag_persistence"] = pers
    return out


# ---- mechanism -----------------------------------------------------------------------------------------------
def sec_mechanism(d, zc):
    te = d.season >= 2024
    ev = {"short10": d.short10.astype(int), "early18": (d.bf < 18).astype(int), "opener": d.opener.astype(int),
          "k_lt2": (d.k < 2).astype(int), "k_lt3": (d.k < 3).astype(int)}
    out = {"test_starts": int(te.sum())}
    x = d[te]
    fl = x.ser_flag.values.astype(bool)
    z = (x.ser_u_short10.values - zc["mu"]) / zc["sd"]
    zl = (x.ser_u_short10_lpo.values - zc["mu"]) / zc["sd"]
    new = (x.ser_p_team_n.values == 0)
    for nm, y in ev.items():
        pb = ridge_wf(d, y, BASE + PIT_X)[te].values
        yy = y[te].values.astype(float)
        cell = {"rate_flagged": r4(yy[fl].mean()), "rate_unflagged": r4(yy[~fl].mean()), "expected_flagged": r4(pb[fl].mean()),
                "expected_unflagged": r4(pb[~fl].mean()),
                "raw": contrast(yy, fl, x.date.values, x.team_id.values, "mechanism", nm, "raw flag contrast"),
                "after_pitcher_expected": contrast(yy - pb, fl, x.date.values, x.team_id.values, "mechanism", nm, "residual flag contrast"),
                "slope_team": slope(yy, pb, z, x.date.values, x.team_id.values, "mechanism", nm, "slope u_short10"),
                "slope_team_pitcher_left_out": slope(yy, pb, zl, x.date.values, x.team_id.values, "mechanism", nm, "slope u_short10_lpo"),
                "by_season_residual_pp": {}}
        for s in TEST:
            m = (x.season.values == s)
            cell["by_season_residual_pp"][s] = r4(((yy - pb)[m & fl].mean() - (yy - pb)[m & ~fl].mean()) * 100)
        cell["new_to_team"] = contrast((yy - pb)[new], fl[new], x.date.values[new], x.team_id.values[new], "mechanism", nm,
                                       "residual flag contrast, first start for the team")
        out[nm] = cell
    return out


# ---- strikeout floors in the box files -----------------------------------------------------------------------
def sec_floor_box(d, zc):
    te = d.season >= 2024
    x = d[te]
    fl = x.ser_flag.values.astype(bool)
    z = (x.ser_u_short10.values - zc["mu"]) / zc["sd"]
    out = {}
    for base_name, feats in (("base7", BASE), ("base7_plus_pitcher_exit", BASE + PIT_X)):
        for rung in (2, 3, 4):
            y = (d.k >= rung).astype(int)
            pb = ridge_wf(d, y, feats)[te].values
            yy = y[te].values.astype(float)
            hi = pb >= 0.90
            cell = {"n_all": int(len(yy)), "n_90plus": int(hi.sum()), "pred_90plus": r4(pb[hi].mean()), "hit_90plus": r4(yy[hi].mean()),
                    "flag_contrast_90plus": contrast((yy - pb)[hi], fl[hi], x.date.values[hi], x.team_id.values[hi], "floor_box",
                                                     "%s_k%d" % (base_name, rung), "flag contrast 90+"),
                    "slope_90plus": slope(yy[hi], pb[hi], z[hi], x.date.values[hi], x.team_id.values[hi], "floor_box",
                                          "%s_k%d" % (base_name, rung), "slope 90+"),
                    "slope_all": slope(yy, pb, z, x.date.values, x.team_id.values, "floor_box", "%s_k%d" % (base_name, rung), "slope all"),
                    "by_season": {}}
            for s in TEST:
                m = hi & (x.season.values == s)
                c = contrast((yy - pb)[m], fl[m], x.date.values[m], x.team_id.values[m], "floor_box", "%s_k%d_%d" % (base_name, rung, s),
                             "flag contrast 90+ season")
                sb = slope(yy[m], pb[m], z[m], x.date.values[m], x.team_id.values[m], "floor_box", "%s_k%d_%d" % (base_name, rung, s),
                           "slope 90+ season")
                cell["by_season"][s] = {"n": int(m.sum()), "hit_flag": r4(yy[m & fl].mean()), "hit_unflag": r4(yy[m & ~fl].mean()),
                                        "pred_flag": r4(pb[m & fl].mean()), "pred_unflag": r4(pb[m & ~fl].mean()), "flag": c, "slope": sb}
            out["%s_k%d" % (base_name, rung)] = cell
    return out


# ---- Kalshi legs ---------------------------------------------------------------------------------------------
def build_legs(d, src):
    qd = pd.read_parquet("%s/kalshi_k_quotes.parquet" % src)
    n0 = len(qd)
    qd = qd[qd.result.isin(["yes", "no"]) & qd.yes_bid_pre.notna() & qd.yes_ask_pre.notna() & (qd.quote_ts < qd.tip_ts)].copy()
    qd["game_pk"] = qd.game_pk.astype(int)
    qd["player_norm"] = [q.norm_name(t.split(":")[0]) for t in qd.title]
    qd["rung"] = (qd.floor_strike + 0.5).astype(int)
    qd["lead_min"] = ((qd.tip_ts - qd.quote_ts) / 60.0).round(1)
    s = d[d.season == 2026].copy()
    s["player_norm"] = [q.norm_name(n) for n in s.name]
    keep = ["game_pk", "player_norm", "team_id", "pitcher_id", "date", "k", "bf", "exit_class", "u_short10", "p_n_starts"] + \
           [c for c in s.columns if c.startswith("ser_")]
    j = qd.merge(s[keep], on=["game_pk", "player_norm"], how="inner")
    cov = {"quote_rows": int(n0), "usable_pre_game_two_sided": int(len(qd)), "joined_to_actual_starter": int(len(j)),
           "pitcher_games": int(j.groupby(["game_pk", "pitcher_id"]).ngroups), "dates": int(j.date.nunique()),
           "graded_k_matches_box": r4(((j.k >= j.rung) == (j.result == "yes")).mean(), 6)}
    cols = ["ticker", "game_pk", "team_id", "pitcher_id", "player_norm", "date", "rung", "lead_min", "k", "bf", "exit_class",
            "u_short10", "p_n_starts"] + [c for c in j.columns if c.startswith("ser_")]
    yes = j[cols].assign(side="yes", side_ask=j.yes_ask_pre.values, side_bid=j.yes_bid_pre.values, hit=(j.result == "yes").astype(int).values)
    no = j[cols].assign(side="no", side_ask=(1 - j.yes_bid_pre).round(4).values, side_bid=(1 - j.yes_ask_pre).round(4).values,
                        hit=(j.result == "no").astype(int).values)
    L = pd.concat([yes, no], ignore_index=True)
    L["width"] = (L.side_ask - L.side_bid).round(2)
    L["tight"] = L.width < fer.TIGHT_WIDTH
    L["side_mid"] = ((L.side_ask + L.side_bid) / 2).round(4)
    return L, cov


def cell_summary(x):
    return {"n": int(len(x)), "pitcher_games": int(x.groupby(["game_pk", "pitcher_id"]).ngroups), "dates": int(x.date.nunique()),
            "teams": int(x.team_id.nunique()), "hit": r4(x.hit.mean()), "ask": r4(x.side_ask.mean()), "mid": r4(x.side_mid.mean()),
            "hit_minus_ask_pp": r4((x.hit - x.side_ask).mean() * 100), "hit_minus_mid_pp": r4((x.hit - x.side_mid).mean() * 100),
            "return_per_100_staked": r4((x.hit - x.side_ask).sum() / x.side_ask.sum() * 100)}


def sec_kalshi(d, L, tables, zc, zc_2325, zstats):
    out = {"cells": {}}
    cells = {"yes_floor_85_tight": L[(L.side == "yes") & (L.side_ask >= 0.85) & L.tight],
             "yes_floor_90_tight": L[(L.side == "yes") & (L.side_ask >= 0.90) & L.tight],
             "no_ceiling_85_tight": L[(L.side == "no") & (L.side_ask >= 0.85) & L.tight],
             "no_ceiling_90_tight": L[(L.side == "no") & (L.side_ask >= 0.90) & L.tight]}
    # team table for the permutation
    dates = sorted(x for x in tables if x.startswith("2026"))
    teams = sorted({t for x in dates for t in tables[x]}, key=int)
    U = np.array([[tables[x].get(t, np.nan) for t in teams] for x in dates])
    di = {x: i for i, x in enumerate(dates)}
    ti = {t: i for i, t in enumerate(teams)}
    out["team_table"] = {"dates": len(dates), "teams": len(teams), "nan_cells": int(np.isnan(U).sum())}
    for cname, x in cells.items():
        y, mid, ask = x.hit.values.astype(float), x.side_mid.values, x.side_ask.values
        z = (x.ser_u_short10.values - zc["mu"]) / zc["sd"]
        dts, tms = x.date.values, x.team_id.values
        cell = {"all": cell_summary(x)}
        cell["slope_frozen_z"] = slope(y, mid, z, dts, tms, "kalshi", cname, "slope u_short10 (frozen z)")
        b, se = fg.offset_logit(y, fg.logit(mid), z, x.pitcher_id.values)
        cell["slope_frozen_z"]["se_pitcher"] = r4(se[1])
        cell["slope_frozen_z"]["z_pitcher"] = r4(b[1] / se[1])
        z25 = (x.ser_u_short10.values - zc_2325["mu"]) / zc_2325["sd"]
        b, se = fg.offset_logit(y, fg.logit(mid), z25, dts)
        cell["slope_cla258_z_parity"] = {"slope_per_sd": r4(b[1]), "se_date": r4(se[1]), "z_date": r4(b[1] / se[1])}
        # top-six rank flag and the old fixed 0.15 flag
        fl = x.ser_flag.values.astype(bool)
        cell["flag_top6"] = contrast(y - ask, fl, dts, tms, "kalshi", cname, "top-six flag contrast (hit-ask)")
        cell["flag_top6"].update({"flagged": cell_summary(x[fl]), "unflagged": cell_summary(x[~fl]),
                                  "flagged_dates": int(x[fl].date.nunique())})
        h1 = np.array([dd[5:] < "07-01" for dd in dts])
        cell["flag_top6"]["half_season_diff_pp"] = [r4(((y - ask)[fl & m].mean() - (y - ask)[~fl & m].mean()) * 100) for m in (h1, ~h1)]
        f15 = x.ser_u_short10.values > q.SHORT10_FLAG
        cell["flag_fixed_015_parity"] = contrast(y - ask, f15, dts, tms, "kalshi", cname, "fixed 0.15 flag contrast (CLA-258 parity)")
        # permutation of team labels
        ok = np.array([dd in di for dd in dts])
        d_idx = np.array([di[dd] for dd in dts[ok]])
        t_idx = np.array([ti[str(int(t))] for t in tms[ok]])
        chk = float(np.nanmax(np.abs(U[d_idx, t_idx] - x.ser_u_short10.values[ok])))
        obs, p_lo, p_two, sd = fg.permutation_p(y[ok], fg.logit(mid[ok]), d_idx, t_idx, U, 2000, 308, zc["mu"], zc["sd"])
        cell["permutation"] = {"table_matches_leg_feature_max_abs_diff": chk, "slope": r4(obs), "p_one_sided": r4(p_lo),
                               "p_two_sided": r4(p_two), "perm_sd": r4(sd), "implied_z": r4(obs / sd)}
        led("kalshi", cname, "team-label permutation", obs / sd)
        if cname == "yes_floor_85_tight":
            # leave one team out
            loto = []
            for t in sorted(set(tms)):
                m = tms != t
                b, se = fg.offset_logit(y[m], fg.logit(mid[m]), z[m], dts[m])
                loto.append({"team_id": int(t), "legs_removed": int((~m).sum()), "slope": r4(b[1]), "z_date": r4(b[1] / se[1])})
            loto.sort(key=lambda r_: r_["z_date"], reverse=True)
            cell["leave_one_team_out"] = {"slope_min": min(r_["slope"] for r_ in loto), "slope_max": max(r_["slope"] for r_ in loto),
                                          "weakest_z": loto[0]["z_date"], "strongest_z": loto[-1]["z_date"],
                                          "teams_whose_removal_gives_abs_z_under_2_5": sum(1 for r_ in loto if abs(r_["z_date"]) < 2.5),
                                          "three_most_influential": loto[:3]}
            # halves and thirds of the season
            cell["by_half"] = []
            for lab, m in (("before_jul_1", h1), ("from_jul_1", ~h1)):
                cell["by_half"].append({"half": lab, **slope(y[m], mid[m], z[m], dts[m], tms[m], "kalshi", cname, "slope " + lab)})
            # one row per pitcher-game (the highest rung in the cell)
            pg = x.sort_values("rung", ascending=False).drop_duplicates(["game_pk", "pitcher_id"])
            zp = (pg.ser_u_short10.values - zc["mu"]) / zc["sd"]
            cell["one_per_pitcher_game"] = slope(pg.hit.values, pg.side_mid.values, zp, pg.date.values, pg.team_id.values, "kalshi", cname,
                                                 "slope, one leg per pitcher-game")
            # dose response by rank band
            cell["by_rank_band"] = []
            for lo, hi in ((1, 6), (7, 12), (13, 18), (19, 24), (25, 30)):
                m = (x.ser_rank.values >= lo) & (x.ser_rank.values <= hi)
                cell["by_rank_band"].append({"rank": "%d-%d" % (lo, hi), **cell_summary(x[m])})
            # descriptive: price band by flag (no test statistic; the frozen cell is 85c+)
            cell["by_price_band_and_flag"] = []
            for lab, m in (("85-90c", ask < 0.90), ("90c+", ask >= 0.90)):
                for fl_lab, fm in (("flagged", fl), ("unflagged", ~fl)):
                    cell["by_price_band_and_flag"].append({"band": lab, "group": fl_lab, **cell_summary(x[m & fm])})
            # decomposition: which variable carries the slope
            Z = lambda c: (x[c].values - zstats[c][0]) / zstats[c][1]
            thin = (x.p_n_starts.values < 5).astype(float)
            dec = {}
            for lab, cols_ in (("team_and_pitcher_own", ["ser_u_short10", "ser_p_short10"]), ("team_pitcher_left_out", ["ser_u_short10_lpo"]),
                               ("team_early18", ["ser_u_early18"]), ("team_opener_rate", ["ser_u_open"]),
                               ("pitcher_own_short10", ["ser_p_short10"]), ("pitcher_own_opener", ["ser_p_open"]),
                               ("pitcher_under_5_starts", ["thin"]),
                               ("joint", ["ser_u_short10", "ser_p_short10", "ser_p_open", "thin"])):
                X = np.column_stack([thin if c == "thin" else Z(c) for c in cols_])
                b, se = fg.offset_logit(y, fg.logit(mid), X, dts)
                bt, set_ = fg.offset_logit(y, fg.logit(mid), X, tms)
                dec[lab] = {c: {"b": r4(b[i + 1]), "z_date": r4(b[i + 1] / se[i + 1]), "z_team": r4(bt[i + 1] / set_[i + 1])}
                            for i, c in enumerate(cols_)}
                for i, c in enumerate(cols_):
                    led("kalshi", cname, "decomposition %s: %s" % (lab, c), b[i + 1] / se[i + 1])
            cell["decomposition"] = dec
            # mediation: does the flagged excess loss come through early exits?
            pgf = pg.assign(flag=pg.ser_flag.values.astype(bool))
            med = {}
            for lab, g in (("flagged", pgf[pgf.flag]), ("unflagged", pgf[~pgf.flag])):
                tab = {}
                for c in q.EXIT_CLASSES:
                    gg = g[g.exit_class == c]
                    tab[c] = {"games": int(len(gg)), "share": r4(len(gg) / max(len(g), 1)), "lost": int((gg.hit == 0).sum()),
                              "loss_rate": r4(1 - gg.hit.mean()) if len(gg) else None,
                              "loss_points_of_all_games": r4((gg.hit == 0).sum() / max(len(g), 1) * 100)}
                med[lab] = {"games": int(len(g)), "loss_rate": r4(1 - g.hit.mean()), "mid": r4(g.side_mid.mean()), "by_exit_class": tab}
            cell["mediation_by_exit_class"] = med
            cell["postmortem_all"] = fer.postmortem_by_exit_class(pg.to_dict("records"))
        out["cells"][cname] = cell
    return out, {"dates": dates, "teams": teams, "U": [[r4(v, 6) for v in row] for row in U]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="research/freebuff_runs/fbq529_work")
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    ap.add_argument("--ref", default=os.path.join(os.path.dirname(HERE), "CLA-258_scripts", "out", "qh_starts.parquet"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    starts = q.load_starts(a.src)
    rows, st, tables = fer.build_asof(starts, keep_tables=True)
    d = pd.DataFrame(rows)
    d["ser_flag"] = d.ser_flag.astype(bool)
    zc = {"mu": float(d.ser_u_short10.mean()), "sd": float(d.ser_u_short10.std()), "fit_on": "all starts 2023-2026 (CLA-258 section 9)"}
    tr = d[d.season < 2026]
    zc_2325 = {"mu": float(tr.ser_u_short10.mean()), "sd": float(tr.ser_u_short10.std())}
    zstats = {c: (float(d[c].mean()), float(d[c].std())) for c in d.columns if c.startswith("ser_u_") or c.startswith("ser_p_s") or c == "ser_p_open"}
    with open(os.path.join(a.out, "frozen_constants.json"), "w") as fh:
        json.dump({"schema": "cla308.mlb04b.constants.v1", "u_short10_z": zc, "top_n": fer.TOP_N, "n_teams": fer.N_TEAMS,
                   "gate_min_ask": fer.GATE_MIN_ASK, "tight_width": fer.TIGHT_WIDTH, "frozen_on": "2026-12-27",
                   "state_through": st.last_date}, fh, indent=1)
    res = {"parity": sec_parity(d, a.ref), "z_constants": {"frozen_2023_2026": zc, "cla258_replay_2023_2025": zc_2325}}
    res["mechanism"] = sec_mechanism(d, zc)
    res["floor_box"] = sec_floor_box(d, zc)
    L, cov = build_legs(d, a.src)
    res["kalshi_coverage"] = cov
    res["kalshi"], team_table = sec_kalshi(d, L, tables, zc, zc_2325, zstats)
    with open(os.path.join(a.out, "team_table_2026.json"), "w") as fh:
        json.dump(team_table, fh)
    # ---- shadow rows for 2026 (result block filled) and annotated gate / placebo legs
    udates = sorted(d.date.unique())
    prev = {x: (udates[i - 1] if i else None) for i, x in enumerate(udates)}
    srec, shadows = {}, []
    for r in rows:
        if int(r["season"]) != 2026:
            continue
        sh = fer.shadow_row(r["date"], r["game_pk"], r["team_id"], r["pitcher_id"], r["name"], r, prev[r["date"]], zc,
                            q.result_block(r), "research")
        errs = fer.validate_shadow_row(sh)
        if errs:
            raise SystemExit("invalid shadow row %s: %s" % (r["game_pk"], errs))
        shadows.append(sh)
        srec[(int(r["game_pk"]), int(r["pitcher_id"]))] = sh
    fer.write_jsonl(os.path.join(a.out, "shadow_mlb04b_2026.jsonl"), shadows)
    G = L[(L.side_ask >= fer.GATE_MIN_ASK) & L.tight]
    legs = []
    for r in G.itertuples():
        sh = srec[(int(r.game_pk), int(r.pitcher_id))]
        yb, ya = (r.side_bid, r.side_ask) if r.side == "yes" else (round(1 - r.side_ask, 4), round(1 - r.side_bid, 4))
        an = fer.annotate_floor_leg(sh, "k", int(r.rung), r.side, yes_bid=float(yb), yes_ask=float(ya), ticker=r.ticker)
        an.update({"hit": int(r.hit), "lead_min": float(r.lead_min), "graded_from": "box", "exit_class": r.exit_class,
                   "k_actual": int(r.k), "bf_actual": int(r.bf)})
        legs.append(an)
    fer.write_jsonl(os.path.join(a.out, "kalshi_k_gate_legs_2026.jsonl"), legs)
    res["gate_legs_written"] = {"rows": len(legs), "gate": sum(1 for x in legs if x["gate_leg"]),
                                "placebo": sum(1 for x in legs if x["placebo_leg"]),
                                "shadow_veto": sum(1 for x in legs if x["shadow_veto"])}
    res["gate_replay_2026"] = fg.evaluate(legs, 2026, None, team_table, zc, 2000)
    g85 = res["kalshi"]["cells"]["yes_floor_85_tight"]
    res["forward_power"] = fg.false_pass_and_power(g85["permutation"]["perm_sd"], g85["slope_frozen_z"]["se_date"],
                                                   g85["slope_frozen_z"]["se_team"])
    # the veto as it would have looked on 2026 (in sample): legs removed and dollars per $100 staked
    veto = {}
    for cname in ("yes_floor_85_tight", "yes_floor_90_tight"):
        f = res["kalshi"]["cells"][cname]["flag_top6"]
        veto[cname] = {"legs": f["flagged"]["n"] + f["unflagged"]["n"], "vetoed": f["flagged"]["n"],
                       "vetoed_share": r4(f["flagged"]["n"] / (f["flagged"]["n"] + f["unflagged"]["n"])),
                       "return_per_100_vetoed": f["flagged"]["return_per_100_staked"],
                       "return_per_100_kept": f["unflagged"]["return_per_100_staked"],
                       "hit_vetoed": f["flagged"]["hit"], "hit_kept": f["unflagged"]["hit"]}
    res["veto_in_sample_2026"] = veto
    # ---- opening table for 2027 and the state
    names = {}
    for s in (2026,):
        g = pd.read_parquet("%s/games_%d.parquet" % (a.src, s))
        names.update(dict(zip(g.home_id.astype(int), g.home)))
    tab = st.team_short_table(2027)
    opening = [{"team_id": int(t), "team": names.get(int(t)), "u_short10_open_2027": r4(v["u_short10"], 5),
                "u_short10_z": r4((v["u_short10"] - zc["mu"]) / zc["sd"]), "short_rank": v["rank"], "flag": v["flag"],
                "starts_2026": int(st.ts.get("%s|2026" % st.q.teams[t], [0])[0]),
                "short10_2026": int(st.ts.get("%s|2026" % st.q.teams[t], [0, 0])[1]), "mgr_source": "team_proxy"}
               for t, v in sorted(tab.items(), key=lambda kv: kv[1]["rank"])]
    fer.write_jsonl(os.path.join(a.out, "team_short_open_2027.jsonl"), opening)
    with open(os.path.join(a.out, "state_final.json"), "w") as fh:
        json.dump(st.to_json(), fh)
    fam = {}
    for e in LEDGER:
        fam[e["family"]] = fam.get(e["family"], 0) + 1
    res["ledger"] = {"tests_in_this_brief": len(LEDGER), "by_family": fam, "kalshi_tests_in_cla258": 198,
                     "max_abs_z_kalshi": max(abs(e["z"]) for e in LEDGER if e["family"] == "kalshi" and e["z"] is not None)}
    fer.write_jsonl(os.path.join(a.out, "test_ledger.jsonl"), LEDGER)
    with open(os.path.join(a.out, "results.json"), "w") as fh:
        json.dump(res, fh, indent=1, sort_keys=True, default=str)
    print("starts", len(d), "legs", len(L), "gate legs", res["gate_legs_written"], "tests", len(LEDGER))


if __name__ == "__main__":
    main()
