#!/usr/bin/env python3
"""Round 612 independent off-box verifier.

Re-derives the NFL join counts, y/total rules, the three strictly-prior rest/
schedule factors (same-season rest, div_game), folds, all fits/predictions,
every Brier/log-loss value, bootstrap CIs/p-values, Holm p, shape flags,
leakage guards, prior-leg settlement validation and ledger rows.
Reads panel_612_scored.csv.gz, test_preds_612.csv, result.json, meta_612.json,
ledger_rows_612.json, nfl_games.csv and the three prior NFL leg CSVs from
AGENT37_INPUT_DIR.
"""
from __future__ import annotations

import json
import os
import re
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

IN = Path(os.environ["AGENT37_INPUT_DIR"]) if os.environ.get("AGENT37_INPUT_DIR") else Path(".")
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR")) if os.environ.get("AGENT37_OUTPUT_DIR") else Path(".")
SAMPLE_ID = "oa_hist_nfl_gamesnap_totals_rest_div_wf_2024_2027"
SEED = 20261333
B_BOOT = 2000
LOOKS = [
    ("look1_min_rest", "min_rest"),
    ("look2_rest_diff", "rest_diff"),
    ("look3_div_game", "div_game"),
]
EXPECT_N = {
    "look1_min_rest": 487,
    "look2_rest_diff": 487,
    "look3_div_game": 519,
}
EXPECT_PANEL = 800
EXPECT_SEASONS = {"2024": 281, "2025": 280, "2026": 239}
checks = []


def chk(name, cond, detail=""):
    checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})


def _find(name):
    for base in (IN, Path("."), Path("/home/node/agent37-job")):
        if (base / name).exists():
            return base / name
        hits = list(base.rglob(name))
        if hits:
            return hits[0]
    raise FileNotFoundError(name)


def sigmoid(z):
    out = np.empty_like(z, dtype=float)
    pos = z >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-z[pos]))
    ez = np.exp(z[~pos])
    out[~pos] = ez / (1.0 + ez)
    return out


def logit(p):
    pc = np.clip(p, 1e-6, 1.0 - 1e-6)
    return np.log(pc / (1.0 - pc))


def fit_logistic(X, y, maxiter=100, tol=1e-9):
    X = X.astype(float)
    y = y.astype(float)
    n, k = X.shape
    beta = np.zeros(k)
    ridge = np.full(k, 1e-6)
    ridge[0] = 0.0
    for it in range(1, maxiter + 1):
        eta = X @ beta
        p = sigmoid(eta)
        w = p * (1.0 - p)
        g = X.T @ (y - p) - ridge * beta
        H = (X * w[:, None]).T @ X + np.diag(ridge)
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        scale = 1.0
        nll0 = float(np.sum(np.logaddexp(0.0, eta) - y * eta))
        while scale > 1e-4:
            bn = beta + scale * step
            en = X @ bn
            nlln = float(np.sum(np.logaddexp(0.0, en) - y * en))
            if nlln <= nll0 + 1e-12:
                break
            scale *= 0.5
        beta = beta + scale * step
        if np.max(np.abs(scale * step)) < 1e-12 and np.max(np.abs(g)) < tol:
            break
    eta = X @ beta
    p = sigmoid(eta)
    g = X.T @ (y - p) - ridge * beta
    return beta, float(np.max(np.abs(g)))


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    pc = np.clip(p, 1e-12, 1.0 - 1e-12)
    return float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))


def cluster_boot(d, gids, rng):
    df = pd.DataFrame({"g": gids, "d": d})
    agg = df.groupby("g", sort=True)["d"].agg(["sum", "count"])
    sums = agg["sum"].to_numpy()
    cnts = agg["count"].to_numpy()
    m = len(sums)
    idx = rng.integers(0, m, size=(B_BOOT, m))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p_ge = (1 + np.sum(bs >= 0.0)) / (B_BOOT + 1)
    p_le = (1 + np.sum(bs <= 0.0)) / (B_BOOT + 1)
    return float(lo), float(hi), float(min(1.0, 2.0 * min(p_ge, p_le)))


def season_from_dates(dates):
    dt = pd.to_datetime(pd.Series(dates))
    return np.where(dt.dt.month >= 8, dt.dt.year, dt.dt.year - 1).astype(int)


ALIAS = {"JAC": "JAX", "LAR": "LA", "WSH": "WAS", "LVR": "LV",
         "SFO": "SF", "TAM": "TB", "NWE": "NE", "GNB": "GB",
         "KAN": "KC", "NOR": "NO", "SD": "LAC", "ARZ": "ARI",
         "CLV": "CLE", "HST": "HOU", "BLT": "BAL"}


def load_dedup_games():
    g = pd.read_csv(_find("nfl_games.csv"))
    g = g[g["season"].isin([2024, 2025, 2026])].copy()
    g["hs"] = pd.to_numeric(g["home_score"], errors="coerce")
    g["as_"] = pd.to_numeric(g["away_score"], errors="coerce")
    g["gd"] = g["gameday"].astype(str).str[:10]
    g = g[g["gd"].notna() & (g["gd"] != "None") & g["hs"].notna() & g["as_"].notna()].copy()
    g["gid_s"] = g["game_id"].astype(str)
    g["home_s"] = g["home_team"].astype(str)
    g["away_s"] = g["away_team"].astype(str)
    g["season"] = g["season"].astype(int)
    g["div_game"] = pd.to_numeric(g["div_game"], errors="coerce")
    agg = g.groupby("gid_s").agg(hs_n=("hs", "nunique"), as_n=("as_", "nunique"))
    conflict = sorted(agg[(agg.hs_n > 1) | (agg.as_n > 1)].index.astype(str).tolist())
    g = g[~g["gid_s"].isin(set(conflict))].copy()
    g = g.sort_values(["gid_s", "gd", "home_s", "away_s"]).drop_duplicates("gid_s", keep="first")
    return g.reset_index(drop=True), conflict


def recompute_rest(panel, all_g):
    team_dates = {}
    for r in all_g.itertuples(index=False):
        for tm in (str(r.home_s), str(r.away_s)):
            team_dates.setdefault((tm, int(r.season)), []).append((str(r.gd), str(r.gid_s)))
    for k in team_dates:
        team_dates[k] = sorted(set(team_dates[k]))
    div_map = {str(r.gid_s): float(r.div_game) for r in all_g.itertuples(index=False)}
    min_rest, rest_diff, div_v = [], [], []
    for r in panel.itertuples(index=False):
        D_str = str(r.match_date)
        D = date.fromisoformat(D_str)
        cur = str(r.gid)
        season = int(r.season)

        def rest(tm):
            prior = [gd for gd, gid in team_dates.get((str(tm), season), [])
                     if gid != cur and gd < D_str]
            if not prior:
                return None
            return min((D - date.fromisoformat(max(prior))).days, 14)

        rh = rest(r.hk)
        ra = rest(r.ak)
        if rh is None or ra is None:
            min_rest.append(np.nan)
            rest_diff.append(np.nan)
        else:
            min_rest.append(float(min(rh, ra)))
            rest_diff.append(float(rh - ra))
        div_v.append(div_map.get(cur, np.nan))
    return np.array(min_rest), np.array(rest_diff), np.array(div_v)


def settle_prior_independent(all_g):
    lut = {}
    for r in all_g.itertuples(index=False):
        lut.setdefault((str(r.away_s), str(r.home_s)), []).append(r)
    files = [
        ("r540_dec24", "legs_dec24.csv"),
        ("r593_dec28", "legs_dec28_qtl_nfl_yes.csv"),
        ("r611_dec27", "legs_dec27_qtl_late_games_yes.csv"),
    ]
    out = {}
    for key, fn in files:
        d = pd.read_csv(_find(fn))
        if "sport" in d.columns:
            d = d[d["sport"].astype(str).str.lower() == "nfl"].copy()
        total = len(d)
        covered = agree = miss_parse = miss_game = skipped_other = 0
        mism = []
        for row in d.itertuples(index=False):
            ticker = str(row.ticker)
            mk = None
            if hasattr(row, "market") and isinstance(getattr(row, "market"), str) \
                    and getattr(row, "market") in ("spread", "total"):
                mk = getattr(row, "market")
            elif "TOTAL" in ticker:
                mk = "total"
            elif "SPREAD" in ticker:
                mk = "spread"
            else:
                mk = "other"
            if mk == "other":
                skipped_other += 1
                continue
            m = re.match(r"^[A-Z]+-(\d{2}[A-Z]{3}\d{2})([A-Z]{6})-([A-Z0-9]+)$", ticker)
            if not m:
                miss_parse += 1
                continue
            try:
                dt = datetime.strptime(m.group(1), "%y%b%d").date()
            except Exception:
                miss_parse += 1
                continue
            teams = m.group(2)
            suffix = m.group(3)
            away_code = ALIAS.get(teams[:3], teams[:3])
            home_code = ALIAS.get(teams[3:], teams[3:])
            cands = []
            for gr in lut.get((away_code, home_code), []):
                dd = abs((date.fromisoformat(str(gr.gd)) - dt).days)
                if dd <= 1:
                    cands.append((dd, gr))
            if not cands:
                miss_game += 1
                continue
            cands.sort(key=lambda t: t[0])
            gr = cands[0][1]
            hs, as_ = float(gr.hs), float(gr.as_)
            line = float(row.line)
            if mk == "total":
                y = int((hs + as_) > line)
            else:
                tcode = ALIAS.get(suffix[:3], suffix[:3])
                if tcode not in (home_code, away_code):
                    miss_parse += 1
                    continue
                team = hs if tcode == home_code else as_
                opp = as_ if tcode == home_code else hs
                y = int((team - opp) > line)
            covered += 1
            if y == int(row.y):
                agree += 1
            else:
                mism.append(ticker)
        out[key] = {"rows": total, "covered": covered, "agree": agree,
                    "mismatches": len(mism), "unparsed": miss_parse,
                    "unmatched_game": miss_game, "skipped_other": skipped_other}
    return out


def main():
    r = json.loads(_find("result.json").read_text())
    meta = json.loads(_find("meta_612.json").read_text())
    panel = pd.read_csv(_find("panel_612_scored.csv.gz"),
                        dtype={"event_id": str, "gid": str, "pt_date": str,
                               "utc_date": str, "match_date": str, "hk": str, "ak": str})
    preds = pd.read_csv(_find("test_preds_612.csv"), dtype={"gid": str, "look": str})
    panel["season"] = panel["season"].astype(int)
    all_g, conflict = load_dedup_games()
    chk("nfl_games_completed_810", len(all_g) == 810, len(all_g))

    chk("sample_id", r["sample_id"] == SAMPLE_ID, r.get("sample_id"))
    chk("looks_registered_3", r["looks_registered"] == 3)
    chk("promotion_false", r["promotion"] is False)
    chk("counts_zero_real_kalshi", r["counts"]["exposed_real_kalshi_comparisons"] == 0)
    chk("counts_zero_prospective", r["counts"]["prospective_legs"] == 0)
    chk("counts_zero_heldout", r["counts"]["held_out_oos"] == 0)
    chk("counts_zero_clock", r["counts"]["clock_snapshots"] == 0)
    chk("counts_zero_promotions", r["counts"]["promotions"] == 0)
    chk("fits_ok", r["fits_ok"] is True)
    chk("max_abs_grad", r["max_abs_grad"] <= 1e-4, r["max_abs_grad"])
    chk("seed_base", r["seed_base"] == 20261333, r["seed_base"])
    chk("boot_draws", r["boot_draws"] == 2000, r["boot_draws"])
    TOTAL = int(sum(EXPECT_N.values()))
    chk("test_rows_total", r["test_rows_total_across_looks"] == TOTAL,
        (r["test_rows_total_across_looks"], TOTAL))
    chk("counts_rows_match", r["counts"]["exposed_bookmaker_close_proxy_rows"] == TOTAL)
    chk("looks_keys", set(r["looks"].keys()) == {n for n, _ in LOOKS},
        sorted(r["looks"].keys()))

    # panel integrity
    chk("panel_rows", len(panel) == EXPECT_PANEL, len(panel))
    chk("panel_events_unique", panel["event_id"].is_unique)
    chk("panel_games_unique", panel["gid"].is_unique)
    chk("panel_y_binary", set(np.unique(panel["y"].astype(int))) == {0, 1})
    chk("panel_p_range", bool(((panel["p_close"] > 0) & (panel["p_close"] < 1)).all()))
    chk("panel_no_pushes", bool((panel["total_margin"].abs() >= 1e-9).all()))
    chk("panel_total_points_rule", float(np.max(np.abs(
        panel["hs"] + panel["as_"] - panel["total_points"]))) < 1e-9)
    chk("panel_total_margin_rule", float(np.max(np.abs(
        panel["total_points"] - panel["line_total_close"] - panel["total_margin"]))) < 1e-9)
    chk("panel_y_rule", np.array_equal(
        (panel["total_margin"] > 0).astype(int), panel["y"].to_numpy(int)))
    chk("panel_y_ones", int(panel["y"].sum()) == 423, int(panel["y"].sum()))
    chk("panel_seasons", {str(k): int(v) for k, v in panel["season"].value_counts().sort_index().items()}
        == EXPECT_SEASONS, panel["season"].value_counts().to_dict())
    chk("panel_date_range", str(panel["pt_date"].min()) == "2024-09-05" and
        str(panel["pt_date"].max()) == "2026-12-28",
        (panel["pt_date"].min(), panel["pt_date"].max()))
    chk("panel_season_rule", np.array_equal(
        season_from_dates(panel["pt_date"]), panel["season"].to_numpy(int)))
    chk("panel_nbooks_modal_ge3", bool((panel["nbooks_modal_close"] >= 3).all()))
    chk("panel_whole_line_rule", bool(np.array_equal(
        (np.abs(panel["line_total_close"] - np.round(panel["line_total_close"])) < 1e-6).astype(int),
        panel["line_is_whole_close"].to_numpy(int))))
    chk("panel_quote_age_nonneg", bool((panel["quote_age_h"] >= 0).all()))
    chk("panel_preds_total_rows", len(preds) == TOTAL, len(preds))
    chk("preds_look_rows", preds["look"].value_counts().to_dict() == EXPECT_N,
        preds["look"].value_counts().to_dict())

    # outcome source agreement and independent factor re-derivation
    gm = all_g[["gid_s", "hs", "as_"]].copy()
    gm["gid"] = gm["gid_s"].astype(str)
    gm = gm.drop_duplicates("gid").set_index("gid")
    joined = panel[["gid", "hs", "as_"]].merge(
        gm[["hs", "as_"]].rename(columns={"hs": "o_hs", "as_": "o_as"}),
        left_on="gid", right_index=True, how="left")
    chk("outcome_scores_joined", bool(joined["o_hs"].notna().all()))
    chk("outcome_scores_match",
        bool(np.allclose(joined["hs"].to_numpy(float), joined["o_hs"].to_numpy(float)) and
             np.allclose(joined["as_"].to_numpy(float), joined["o_as"].to_numpy(float))))

    ind_mr, ind_rd, ind_dv = recompute_rest(panel, all_g)
    for col, ind in (("min_rest", ind_mr), ("rest_diff", ind_rd), ("div_game", ind_dv)):
        got = panel[col].to_numpy(float)
        chk(f"factor_mask_{col}", np.array_equal(np.isnan(got), np.isnan(ind)),
            (int(np.isnan(got).sum()), int(np.isnan(ind).sum())))
        m = ~np.isnan(ind)
        chk(f"factor_values_{col}", float(np.max(np.abs(got[m] - ind[m]))) < 1e-10,
            float(np.max(np.abs(got[m] - ind[m]))) if m.sum() else None)
    chk("div_game_binary", set(np.unique(panel["div_game"].dropna().astype(float))) <= {0.0, 1.0},
        sorted(set(np.unique(panel["div_game"].dropna().astype(float)).tolist())))

    # meta agreement (join report and settlement validation)
    jr = meta["join_report"]
    chk("meta_conflicts", jr["score_conflict_gids"] == [] and conflict == [])
    chk("meta_events_pre_join", jr["events_in_panel_pre_join"] == 840, jr["events_in_panel_pre_join"])
    chk("meta_matched_pre_dedupe", jr["matched_events_pre_dedupe"] == 811, jr["matched_events_pre_dedupe"])
    chk("meta_dup_dropped", jr["duplicate_match_gid_events_dropped"] == 1, jr["duplicate_match_gid_events_dropped"])
    chk("meta_dup_removed_n", len(jr["duplicate_match_gid_removed"]) == 1)
    chk("meta_dup_gid", jr["duplicate_match_gid_removed"][0]["match_gid"] == "2024_09_IND_MIN",
        jr["duplicate_match_gid_removed"][0]["match_gid"])
    chk("meta_pushes_dropped", jr["push_events_dropped"] == 10, jr["push_events_dropped"])
    chk("meta_panel_events", jr["panel_events"] == EXPECT_PANEL, jr["panel_events"])
    chk("meta_unmatched", jr["unmatched_events"] == 29, jr["unmatched_events"])
    chk("meta_ambiguous", jr["ambiguous_events"] == 0, jr["ambiguous_events"])
    chk("meta_unmapped", jr["unmapped_team_events"] == 0, jr["unmapped_team_events"])
    chk("meta_multi_windows", jr["n_multi_game_windows"] == 0, jr["n_multi_game_windows"])
    chk("meta_matched_events", jr["matched_events"] == 811, jr["matched_events"])
    chk("meta_conservation_events", jr["matched_events_pre_dedupe"] +
        jr["unmatched_events"] == jr["events_in_panel_pre_join"])
    chk("meta_matched_conservation", jr["panel_events"] + jr["push_events_dropped"] +
        jr["duplicate_match_gid_events_dropped"] == jr["matched_events_pre_dedupe"])
    chk("meta_y_ones", jr["y_ones"] == 423, jr["y_ones"])
    chk("meta_by_season", {str(int(float(k))): int(v) for k, v in jr["matched_by_season"].items()}
        == EXPECT_SEASONS, jr["matched_by_season"])
    chk("meta_nfl_completed_rows", jr["nfl_csv_completed_rows_2024_2026"] == 810,
        jr["nfl_csv_completed_rows_2024_2026"])
    chk("meta_factor_coverage", jr["factor_coverage"] == {
        "min_rest": int((~np.isnan(ind_mr)).sum()),
        "rest_diff": int((~np.isnan(ind_rd)).sum()),
        "div_game": int((~np.isnan(ind_dv)).sum()),
        "panel_rows": EXPECT_PANEL}, jr["factor_coverage"])

    val = meta["settlement_validation"]
    exp_val = {
        "r540_dec24": (32, 32, {"spread": 16, "total": 16}, 0),
        "r593_dec28": (13, 13, {"spread": 11, "total": 2}, 0),
        "r611_dec27": (46, 44, {"spread": 25, "total": 19}, 2),
    }
    for key, (erows, ecov, emkt, eskip) in exp_val.items():
        v = val.get(key, {})
        chk(f"val_{key}_available", v.get("available") is True)
        chk(f"val_{key}_rows", v.get("rows") == erows, v.get("rows"))
        chk(f"val_{key}_covered", v.get("covered") == ecov, v.get("covered"))
        chk(f"val_{key}_market", v.get("covered_by_market") == emkt, v.get("covered_by_market"))
        chk(f"val_{key}_skipped_other", v.get("skipped_other") == eskip, v.get("skipped_other"))
        chk(f"val_{key}_unparsed0", v.get("unparsed") == 0, v.get("unparsed"))
        chk(f"val_{key}_unmatched0", v.get("unmatched_game") == 0, v.get("unmatched_game"))
        chk(f"val_{key}_agree", v.get("agree_y") == ecov, v.get("agree_y"))
        chk(f"val_{key}_mismatches0", v.get("mismatches") == 0, v.get("mismatches"))
        iv = settle_prior_independent(all_g)[key]
        chk(f"val_{key}_ind_rows", iv["rows"] == erows, iv["rows"])
        chk(f"val_{key}_ind_covered", iv["covered"] == ecov, iv["covered"])
        chk(f"val_{key}_ind_agree", iv["agree"] == ecov, iv["agree"])
        chk(f"val_{key}_ind_mismatches0", iv["mismatches"] == 0, iv["mismatches"])
        chk(f"val_{key}_ind_unparsed0", iv["unparsed"] == 0, iv["unparsed"])
        chk(f"val_{key}_ind_unmatched0", iv["unmatched_game"] == 0, iv["unmatched_game"])
        chk(f"val_{key}_ind_skipped_other", iv["skipped_other"] == eskip, iv["skipped_other"])
    chk("meta_panel_rows", meta["panel_rows"] == EXPECT_PANEL, meta["panel_rows"])
    chk("meta_date_range", meta["date_range_pt"] == ["2024-09-05", "2026-12-28"], meta["date_range_pt"])
    chk("meta_seasons", meta["seasons"] == EXPECT_SEASONS, meta["seasons"])

    # folds from panel
    tr1 = panel[panel["season"] == 2024]
    t1 = panel[panel["season"] == 2025]
    tr2 = panel[panel["season"].isin([2024, 2025])]
    t2 = panel[panel["season"] == 2026]
    chk("fold_train1_n", len(tr1) == 281, len(tr1))
    chk("fold_test1_n", len(t1) == 280, len(t1))
    chk("fold_train2_n", len(tr2) == 561, len(tr2))
    chk("fold_test2_n", len(t2) == 239, len(t2))
    chk("fold_no_overlap", len(t1) + len(t2) == 519, len(t1) + len(t2))

    # leakage guards (pooled + per-season descriptive)
    for c in ("min_rest", "rest_diff", "div_game"):
        s = panel[panel[c].notna()]
        cc = float(s[c].corr(s["y"]))
        chk(f"leakage_{c}_corr", abs(cc) < 0.25, cc)
        chk(f"result_corr_{c}", abs(r["factor_corr_with_y"][f"pooled:{c}"] - cc) < 1e-12)

    looks = r["looks"]
    for i, (look_name, factor) in enumerate(LOOKS):
        x = looks[look_name]
        look_panel = panel[panel[factor].notna()].reset_index(drop=True)
        chk(f"{look_name}_factor", x["factor"] == factor)
        chk(f"{look_name}_panel_rows", x["panel_rows"] == len(look_panel),
            (x["panel_rows"], len(look_panel)))
        chk(f"{look_name}_panel_games", x["panel_games"] == int(look_panel["gid"].nunique()))
        chk(f"{look_name}_n", x["n"] == EXPECT_N[look_name], x["n"])
        tp = look_panel[look_panel["season"].isin([2025, 2026])].reset_index(drop=True)
        pr = preds[preds["look"] == look_name].sort_values("gid").reset_index(drop=True)
        tp = tp.sort_values("gid").reset_index(drop=True)
        chk(f"{look_name}_preds_gid_match", tp["gid"].tolist() == pr["gid"].tolist())
        xv = look_panel[factor].to_numpy(float)
        y_all = look_panel["y"].to_numpy(float)
        L = logit(look_panel["p_close"].to_numpy(float))
        season = look_panel["season"].to_numpy(int)
        gid = look_panel["gid"].astype(str).to_numpy()
        p_base = np.full(len(look_panel), np.nan)
        p_chal = np.full(len(look_panel), np.nan)
        my_fold = np.zeros(len(look_panel), dtype=int)
        for fold_id, trm, tem in [
                (1, season == 2024, season == 2025),
                (2, np.isin(season, [2024, 2025]), season == 2026)]:
            trm = np.asarray(trm); tem = np.asarray(tem)
            mu = float(np.mean(xv[trm])); sd = float(np.std(xv[trm], ddof=0))
            z = (xv - mu) / sd
            my_fold[tem] = fold_id
            Xb_tr = np.column_stack([np.ones(int(trm.sum())), L[trm]])
            Xb_te = np.column_stack([np.ones(int(tem.sum())), L[tem]])
            bb, gb = fit_logistic(Xb_tr, y_all[trm])
            chk(f"{look_name}_f{fold_id}_base_grad", gb <= 1e-4, gb)
            p_base[tem] = sigmoid(Xb_te @ bb)
            Xc_tr = np.column_stack([Xb_tr, z[trm]])
            Xc_te = np.column_stack([Xb_te, z[tem]])
            bc, gc = fit_logistic(Xc_tr, y_all[trm])
            chk(f"{look_name}_f{fold_id}_chal_grad", gc <= 1e-4, gc)
            p_chal[tem] = sigmoid(Xc_te @ bc)
            bc_rep = x["baseline_coefs"][fold_id - 1]
            lc_rep = x["look_coefs"][fold_id - 1]
            chk(f"{look_name}_f{fold_id}_train_n",
                bc_rep["n_train"] == int(trm.sum()) and lc_rep["n_train"] == int(trm.sum()))
            chk(f"{look_name}_f{fold_id}_test_n",
                bc_rep["n_test"] == int(tem.sum()) and lc_rep["n_test"] == int(tem.sum()))
            chk(f"{look_name}_f{fold_id}_coef_base",
                max(abs(bb[0] - bc_rep["coef"]["const"]),
                    abs(bb[1] - bc_rep["coef"]["logit_p_close"])) < 1e-8)
            chk(f"{look_name}_f{fold_id}_coef_chal",
                max(abs(bc[0] - lc_rep["coef"]["const"]),
                    abs(bc[1] - lc_rep["coef"]["logit_p_close"]),
                    abs(bc[2] - lc_rep["coef"][f"z_{factor}"])) < 1e-8)
            chk(f"{look_name}_f{fold_id}_factor_mu", abs(lc_rep["factor_mu_train"] - mu) < 1e-12)
            chk(f"{look_name}_f{fold_id}_factor_sd", abs(lc_rep["factor_sd_train"] - sd) < 1e-12)

        dfp = look_panel.copy()
        dfp["p_base_ind"] = p_base
        dfp["p_chal_ind"] = p_chal
        dfp["fold_ind"] = my_fold
        dft = dfp[dfp["season"].isin([2025, 2026])].sort_values(["gid", "season"]).reset_index(drop=True)
        pb = dft["p_base_ind"].to_numpy(float)
        pc = dft["p_chal_ind"].to_numpy(float)
        y_te = dft["y"].to_numpy(float)
        g_te = dft["gid"].to_numpy()
        p_cl_te = dft["p_close"].to_numpy(float)
        chk(f"{look_name}_fold_assign",
            dft["fold_ind"].astype(int).tolist() == pr["fold"].astype(int).tolist())
        chk(f"{look_name}_pred_base_match",
            float(np.max(np.abs(pb - pr["p_base"].to_numpy(float)))) < 1e-10)
        chk(f"{look_name}_pred_chal_match",
            float(np.max(np.abs(pc - pr["p_chal"].to_numpy(float)))) < 1e-10)
        chk(f"{look_name}_pred_y_match",
            np.array_equal(dft["y"].to_numpy(int), pr["y"].to_numpy(int)))
        db = (pc - y_te) ** 2 - (pb - y_te) ** 2
        dl = (-(y_te * np.log(np.clip(pc, 1e-12, 1 - 1e-12)) +
                (1 - y_te) * np.log(np.clip(1 - pc, 1e-12, 1 - 1e-12)))
              + (y_te * np.log(np.clip(pb, 1e-12, 1 - 1e-12)) +
                 (1 - y_te) * np.log(np.clip(1 - pb, 1e-12, 1 - 1e-12))))
        chk(f"{look_name}_brier_base", abs(x["brier_base"] - brier(pb, y_te)) < 1e-12)
        chk(f"{look_name}_brier_chal", abs(x["brier_chal"] - brier(pc, y_te)) < 1e-12)
        chk(f"{look_name}_brier_pclose", abs(x["brier_p_close"] - brier(p_cl_te, y_te)) < 1e-12)
        chk(f"{look_name}_dBrier", abs(x["dBrier"] - float(np.mean(db))) < 1e-15)
        chk(f"{look_name}_ll_base", abs(x["ll_base"] - logloss(pb, y_te)) < 1e-12)
        chk(f"{look_name}_ll_chal", abs(x["ll_chal"] - logloss(pc, y_te)) < 1e-12)
        chk(f"{look_name}_dLogLoss", abs(x["dLogLoss"] - float(np.mean(dl))) < 1e-15)
        chk(f"{look_name}_hit", abs(x["hit"] - float(np.mean(y_te))) < 1e-12)
        chk(f"{look_name}_mean_pclose", abs(x["mean_p_close"] - float(np.mean(p_cl_te))) < 1e-12)
        chk(f"{look_name}_mean_pbase", abs(x["mean_p_base"] - float(np.mean(pb))) < 1e-12)
        chk(f"{look_name}_mean_pchal", abs(x["mean_p_chal"] - float(np.mean(pc))) < 1e-12)
        rng = np.random.default_rng(SEED + (i + 1))
        lo, hi, pval = cluster_boot(db, g_te, rng)
        lo_ll, hi_ll, p_ll = cluster_boot(dl, g_te, rng)
        chk(f"{look_name}_dBrier_ci", abs(x["dBrier_ci"][0] - lo) < 1e-12 and
            abs(x["dBrier_ci"][1] - hi) < 1e-12, (x["dBrier_ci"], [lo, hi]))
        chk(f"{look_name}_dBrier_raw_p", abs(x["dBrier_raw_p"] - pval) < 1e-12)
        chk(f"{look_name}_dLogLoss_ci", abs(x["dLogLoss_ci"][0] - lo_ll) < 1e-12 and
            abs(x["dLogLoss_ci"][1] - hi_ll) < 1e-12)
        chk(f"{look_name}_dLogLoss_raw_p", abs(x["dLogLoss_raw_p"] - p_ll) < 1e-12)
        for fid in (1, 2):
            m = dft["fold_ind"].to_numpy() == fid
            chk(f"{look_name}_f{fid}_n", x["by_fold"][str(fid)]["n"] == int(m.sum()))
            chk(f"{look_name}_f{fid}_games",
                x["by_fold"][str(fid)]["n_games"] == int(len(np.unique(g_te[m]))))
            chk(f"{look_name}_f{fid}_dBrier",
                abs(x["by_fold"][str(fid)]["dBrier"] - float(np.mean(db[m]))) < 1e-12)
        chk(f"{look_name}_same_sign_flag",
            x["both_folds_same_sign"] == bool(
                x["by_fold"]["1"]["dBrier"] * x["by_fold"]["2"]["dBrier"] > 0))
        dt = x["descriptive_terciles"]
        chk(f"{look_name}_terc_n_total",
            sum(v["n"] for v in dt["terciles"].values()) == x["n"])
        chk(f"{look_name}_fits_ok", x["fits_ok"] is True)
        chk(f"{look_name}_grad_reported", x["max_abs_grad"] <= 1e-4, x["max_abs_grad"])

    names = sorted(looks, key=lambda n: looks[n]["dBrier_raw_p"])
    m = 3
    running = 0.0
    holm = {}
    for i, n in enumerate(names):
        adj = min(1.0, (m - i) * looks[n]["dBrier_raw_p"])
        running = max(running, adj)
        holm[n] = running
    for n in names:
        x = looks[n]
        chk(f"holm_{n}", abs(holm[n] - x["dBrier_holm_p"]) < 1e-12)
        exp_shape = bool(x["dBrier"] < 0 and x["dBrier_ci"][1] < 0 and
                         holm[n] < 0.05 and x["both_folds_same_sign"])
        chk(f"shape_{n}", exp_shape == x["meets_shape_criterion"], x["meets_shape_criterion"])
        chk(f"ci_guard_{n}", x["ci_guard_adjusted"] is False)
        chk(f"ci_contains_effect_{n}", x["dBrier_ci"][0] < x["dBrier"] < x["dBrier_ci"][1])
    chk("shape_count_consistent",
        r["n_shape_met"] == sum(1 for x in looks.values() if x["meets_shape_criterion"]))

    rows = [json.loads(L) for L in _find("ledger_rows_612.json").read_text().splitlines() if L.strip()]
    chk("ledger_rows_3", len(rows) == 3, len(rows))
    chk("ledger_all_sample", all(rw["sample_id"] == SAMPLE_ID for rw in rows))
    variants = {rw["variant"]: rw for rw in rows}
    for look_name, _ in LOOKS:
        var = look_name + "_dBrier_vs_baseline"
        chk(f"ledger_row_{look_name}", var in variants)
        if var in variants:
            rw = variants[var]
            x = looks[look_name]
            chk(f"ledger_effect_{look_name}", abs(rw["effect"] - x["dBrier"]) < 1e-15)
            chk(f"ledger_n_{look_name}", rw["n"] == x["n"] == EXPECT_N[look_name])
            chk(f"ledger_round_{look_name}", rw["round"] == "612")
            chk(f"ledger_ci_{look_name}", rw["ci"][0] < rw["effect"] < rw["ci"][1])

    n_pass = sum(c["pass"] for c in checks)
    summary = {"checks_total": len(checks), "checks_pass": int(n_pass),
               "checks_fail": int(len(checks) - n_pass),
               "failed": [c for c in checks if not c["pass"]]}
    (OUT / "verification.json").write_text(json.dumps({"summary": summary, "checks": checks}, indent=2))
    print(json.dumps(summary, indent=2))
    assert n_pass == len(checks), "verification failed"
    print(f"ALL {len(checks)} VERIFICATION CHECKS PASS")


if __name__ == "__main__":
    main()
