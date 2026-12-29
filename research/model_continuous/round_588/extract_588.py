#!/usr/bin/env python3
"""Round 588: light read-only extraction of the fresh multi-season
`odds_api_historical` NFL alternate-spread close ladder (2024 and 2025 seasons
only; 2026-season events excluded because they overlap the closed round-587
sample), consensus proportional-devig probabilities, key-number 3/7 factors,
joined to final NFL scores (`data/raw/nfl_games.csv` seasons 2024, 2025).
Writes only research/model_continuous/round_588/
nfl_keynum_altspread_panel_588.csv and extract_meta.json. No model fit, no
bootstrap (CoS-108). Vectorized (single concat + merge join)."""
from __future__ import annotations

import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
SRC = ROOT / "data/odds_api_historical/event_odds/sport=nfl/kind=close_alts"
NFL_CSV = ROOT / "data/raw/nfl_games.csv"

KEYS = (3.0, -3.0, 7.0, -7.0)
EXACT_KEYS = (-7.0, -3.0, 3.0, 7.0)

NFL_TM = {'Arizona Cardinals': 'ARI', 'Atlanta Falcons': 'ATL', 'Baltimore Ravens': 'BAL', 'Buffalo Bills': 'BUF',
          'Carolina Panthers': 'CAR', 'Chicago Bears': 'CHI', 'Cincinnati Bengals': 'CIN', 'Cleveland Browns': 'CLE',
          'Dallas Cowboys': 'DAL', 'Denver Broncos': 'DEN', 'Detroit Lions': 'DET', 'Green Bay Packers': 'GB',
          'Houston Texans': 'HOU', 'Indianapolis Colts': 'IND', 'Jacksonville Jaguars': 'JAX',
          'Kansas City Chiefs': 'KC', 'Las Vegas Raiders': 'LV', 'Los Angeles Chargers': 'LAC',
          'Los Angeles Rams': 'LA', 'Miami Dolphins': 'MIA', 'Minnesota Vikings': 'MIN',
          'New England Patriots': 'NE', 'New Orleans Saints': 'NO', 'New York Giants': 'NYG',
          'New York Jets': 'NYJ', 'Philadelphia Eagles': 'PHI', 'Pittsburgh Steelers': 'PIT',
          'Seattle Seahawks': 'SEA', 'San Francisco 49ers': 'SF', 'Tampa Bay Buccaneers': 'TB',
          'Tennessee Titans': 'TEN', 'Washington Commanders': 'WAS'}


def imp(p):
    p = pd.to_numeric(p, errors="coerce")
    return np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))


def key_sign(rung):
    sign = np.zeros(len(rung), dtype=int)
    keyv = np.full(len(rung), np.nan)
    for m in KEYS:
        rp = -m + 0.5
        rm = -m - 0.5
        a = np.isclose(rung, rp, atol=1e-9)
        b = np.isclose(rung, rm, atol=1e-9)
        sign[a] = 1
        keyv[a] = m
        sign[b] = -1
        keyv[b] = m
    return sign, keyv


def build_rungs():
    files = sorted(glob.glob(str(SRC / "*.parquet")))
    parts = []
    tape_rows = 0
    empty_files = 0
    cols = ["event_id", "commence_time", "home_team", "away_team",
            "bookmaker", "market", "outcome", "point", "price"]
    for f in files:
        d = pd.read_parquet(f, columns=cols)
        tape_rows += int(len(d))
        if len(d) == 0 or d["market"].isna().all():
            empty_files += 1
            continue
        parts.append(d[d["market"] == "alternate_spreads"])
    raw = pd.concat(parts, ignore_index=True)
    raw["imp"] = imp(raw["price"])
    raw = raw[np.isfinite(raw["imp"]) & (raw["imp"] > 0) & (raw["imp"] < 1)].copy()
    raw = raw[raw["outcome"].eq(raw["home_team"]) | raw["outcome"].eq(raw["away_team"])].copy()
    raw["rung"] = np.where(raw["outcome"] == raw["home_team"], raw["point"], -raw["point"])
    raw["side"] = np.where(raw["outcome"] == raw["home_team"], "Home", "Away")
    piv = raw.pivot_table(index=["event_id", "bookmaker", "rung"], columns="side",
                          values="imp", aggfunc="mean").reset_index()
    piv = piv.dropna(subset=["Home", "Away"])
    piv["p"] = piv["Home"] / (piv["Home"] + piv["Away"])
    agg = piv.groupby(["event_id", "rung"]).agg(
        p_raw=("p", "median"), nbooks=("bookmaker", "nunique"),
        disp=("p", lambda v: v.std(ddof=1) if len(v) >= 2 else np.nan)).reset_index()
    ev = raw.groupby("event_id").agg(
        commence_time=("commence_time", "first"), home_team=("home_team", "first"),
        away_team=("away_team", "first")).reset_index()
    agg = agg.merge(ev, on="event_id", how="left")
    agg["pt_date"] = (pd.to_datetime(agg["commence_time"]).dt.tz_convert("America/Los_Angeles")
                      .dt.strftime("%Y-%m-%d"))
    agg["utc_date"] = pd.to_datetime(agg["commence_time"]).dt.strftime("%Y-%m-%d")
    pt = pd.to_datetime(agg["pt_date"])
    agg["season"] = np.where(pt.dt.month >= 8, pt.dt.year, pt.dt.year - 1).astype(int)
    agg = agg[agg["season"].isin([2024, 2025])].copy()
    ev = agg[["event_id", "commence_time", "home_team", "away_team", "pt_date", "utc_date", "season"]].drop_duplicates("event_id")
    return agg, ev, tape_rows, len(files), empty_files


def load_nfl_sources():
    nf = pd.read_csv(NFL_CSV)
    nf = nf[nf.season.isin([2024, 2025]) & nf.away_score.notna() & nf.home_score.notna()].copy()
    g = nf.groupby("game_id").agg(hs=("home_score", "nunique"), as_=("away_score", "nunique"))
    conflict = set(g[(g.hs > 1) | (g.as_ > 1)].index.astype(str))
    out = pd.DataFrame({
        "gid": nf["game_id"].astype(str), "date": nf["gameday"].astype(str).str[:10],
        "home": nf["home_team"].astype(str), "hs": nf["home_score"].astype(float),
        "away": nf["away_team"].astype(str), "as_": nf["away_score"].astype(float),
        "src": "nfl_games_csv", "season": nf["season"].astype(int)})
    out = out[~out["gid"].isin(conflict)].sort_values(["date", "src"]).drop_duplicates("gid")
    return out.reset_index(drop=True), sorted(conflict)


def match_events(ev, src, conflict_gids):
    ev = ev.copy()
    ev["hk"] = ev.home_team.map(NFL_TM)
    ev["ak"] = ev.away_team.map(NFL_TM)
    sr = src.rename(columns={"gid": "match_gid", "date": "match_date", "src": "match_src",
                             "season": "match_season"})
    pool = ev.merge(sr, left_on=["hk", "ak"], right_on=["home", "away"], how="left")
    pool["d_pt"] = (pd.to_datetime(pool["match_date"]) - pd.to_datetime(pool["pt_date"])).abs().dt.days
    pool["d_utc"] = (pd.to_datetime(pool["match_date"]) - pd.to_datetime(pool["utc_date"])).abs().dt.days
    pool["d_min"] = pool[["d_pt", "d_utc"]].min(axis=1)
    kept = pool[pool["d_min"].notna() & (pool["d_min"] <= 1)].copy()
    kept["n_games_in_window"] = kept.groupby("event_id")["event_id"].transform("size")
    kept = kept.sort_values(["event_id", "d_pt", "d_utc", "match_date", "match_gid"]).drop_duplicates("event_id")
    unmatched = ev[~ev["event_id"].isin(kept["event_id"])]
    rep = {
        "events": int(len(ev)), "matched": int(len(kept)),
        "unmatched": [{"event_id": str(r.event_id), "pt_date": str(r.pt_date),
                       "home": str(r.home_team), "away": str(r.away_team)} for r in unmatched.itertuples()],
        "ambiguous": [],
        "src_used": {str(k): int(v) for k, v in kept["match_src"].value_counts().items()},
        "game_id_score_conflicts": [str(g) for g in conflict_gids],
        "n_multi_game_windows": int((kept["n_games_in_window"] > 1).sum()),
    }
    out = kept[["event_id", "hs", "as_", "match_gid", "match_date", "match_src",
                "match_season", "n_games_in_window"]]
    return out, rep


def main():
    agg, ev, tape_rows, n_files, empty_files = build_rungs()
    meta = {
        "source_dir": str(SRC.relative_to(ROOT)),
        "files": int(n_files),
        "tape_rows_total": int(tape_rows),
        "empty_or_marketless_files": int(empty_files),
        "events_in_fresh_tape": int(ev.event_id.nunique()),
        "consensus_rung_rows_before_outcome": int(len(agg)),
        "rows_events_by_season_before_outcome": {
            str(s): {"rows": int((agg["season"] == s).sum()),
                     "events": int(agg.loc[agg["season"] == s, "event_id"].nunique())}
            for s in (2024, 2025)},
    }
    src, conflict = load_nfl_sources()
    m, rep = match_events(ev, src, conflict)
    meta["outcome_match"] = rep
    meta["events_matched"] = int(len(m))
    p = agg.merge(m, on="event_id", how="inner")
    meta["rung_rows_with_outcome_before_push"] = int(len(p))

    margin = p.hs - p.as_
    p["margin"] = margin
    p["push"] = ((margin + p.rung) == 0).astype(int)
    p["y"] = ((margin + p.rung) > 0).astype(float)
    meta["push_rows_total"] = int(p.push.sum())
    p = p[p.push == 0].copy()
    p = p[np.isfinite(p.p_raw) & (p.p_raw > 0) & (p.p_raw < 1)].copy()
    p = p.reset_index(drop=True)

    # key-number factors (same definitions as round 587)
    sign, keyv = key_sign(p.rung.to_numpy(float))
    p["key_inclusion"] = sign
    p["key_val"] = keyv
    p["key_exact_rung"] = p.rung.isin(EXACT_KEYS).astype(int)
    p["key_implied_mass"] = np.nan
    p["key_implied_mass_signed"] = np.nan
    # vectorized implied key-number mass: pivot event x rung of p_raw
    pm = p.pivot_table(index="event_id", columns="rung", values="p_raw", aggfunc="first")
    bmask = p["key_inclusion"].to_numpy() != 0
    b_idx = np.where(bmask)[0]
    mass = []
    for i in b_idx:
        e = p.at[i, "event_id"]
        mm = float(p.at[i, "key_val"])
        rp = -mm + 0.5
        rm = -mm - 0.5
        if e in pm.index and rp in pm.columns and rm in pm.columns:
            val = pm.at[e, rp] - pm.at[e, rm]
            mass.append(float(p.at[i, "key_inclusion"]) * float(val))
        else:
            mass.append(np.nan)
    p.loc[bmask, "key_implied_mass_signed"] = mass
    p.loc[bmask, "key_implied_mass"] = np.abs(p.loc[bmask, "key_implied_mass_signed"])

    pt = p.pt_date.astype(str)
    p["fold_bucket"] = np.where(pt <= "2025-02-28", "train1_2024",
                                np.where(pt <= "2025-11-15", "test1_2025_early", "test2_2025_late"))
    p["gid"] = "nfl:" + p.event_id.astype(str)

    p.to_csv(ROUND / "nfl_keynum_altspread_panel_588.csv", index=False)

    meta["panel_rows"] = int(len(p))
    meta["panel_events"] = int(p.event_id.nunique())
    meta["rows_by_fold_bucket"] = {str(k): int(v) for k, v in p.fold_bucket.value_counts().sort_index().items()}
    meta["events_by_fold_bucket"] = {str(k): int(v) for k, v in p.groupby("fold_bucket").event_id.nunique().sort_index().items()}
    meta["rows_by_season"] = {str(k): int(v) for k, v in p.groupby("season").size().sort_index().items()}
    meta["events_by_season"] = {str(k): int(v) for k, v in p.groupby("season").event_id.nunique().sort_index().items()}
    meta["rows_by_pt_date"] = {str(k): int(v) for k, v in p.groupby("pt_date").size().sort_index().items()}
    meta["events_by_pt_date"] = {str(k): int(v) for k, v in p.groupby("pt_date").event_id.nunique().sort_index().items()}
    meta["key_inclusion_rows"] = int((p.key_inclusion != 0).sum())
    meta["key_inclusion_plus"] = int((p.key_inclusion == 1).sum())
    meta["key_inclusion_minus"] = int((p.key_inclusion == -1).sum())
    meta["key_exact_rows"] = int((p.key_exact_rung == 1).sum())
    meta["key_exact_int_rungs"] = {str(k): int(v) for k, v in p[p.key_exact_rung == 1].groupby("rung").size().items()}
    meta["key_implied_mass_nonmissing_rows"] = int(np.isfinite(p.key_implied_mass_signed).sum())
    meta["key_implied_mass_nonmissing_events"] = int(p[np.isfinite(p.key_implied_mass_signed)].event_id.nunique())
    meta["rows_look_inclusion_by_fold"] = {str(k): int(v) for k, v in
                                           p[p.key_inclusion != 0].fold_bucket.value_counts().sort_index().items()}
    meta["events_look_inclusion_by_fold"] = {str(k): int(v) for k, v in
                                             p[p.key_inclusion != 0].groupby("fold_bucket").event_id.nunique().sort_index().items()}
    meta["rows_look_exact_by_fold"] = {str(k): int(v) for k, v in
                                       p[p.key_exact_rung == 1].fold_bucket.value_counts().sort_index().items()}
    meta["events_look_exact_by_fold"] = {str(k): int(v) for k, v in
                                         p[p.key_exact_rung == 1].groupby("fold_bucket").event_id.nunique().sort_index().items()}
    meta["nbooks_dist"] = {str(k): int(v) for k, v in p.nbooks.value_counts().sort_index().items()}
    meta["y_mean"] = float(p.y.mean())
    meta["y_ones"] = int(p.y.sum())

    def desc(s):
        s = pd.to_numeric(s, errors="coerce").dropna()
        return {"n": int(len(s)), "mean": float(s.mean()), "sd": float(s.std(ddof=0)),
                "min": float(s.min()), "median": float(s.median()), "max": float(s.max())}

    meta["factor_describe"] = {
        "p_raw": desc(p.p_raw), "rung": desc(p.rung),
        "key_inclusion": desc(p.key_inclusion), "key_exact_rung": desc(p.key_exact_rung),
        "key_implied_mass": desc(p.key_implied_mass),
        "key_implied_mass_signed": desc(p.key_implied_mass_signed),
    }
    meta["leakage_guard_corr_y"] = {
        "p_raw": float(p.p_raw.corr(p.y)),
        "key_inclusion": float(p.key_inclusion.corr(p.y)),
        "key_exact_rung": float(p.key_exact_rung.corr(p.y)),
        "key_implied_mass_signed": float(p.key_implied_mass_signed.corr(p.y)),
    }
    meta["key_inclusion_vs_rung_corr"] = float(p.key_inclusion.corr(p.rung))
    meta["key_exact_vs_rung_corr"] = float(p.key_exact_rung.corr(p.rung))
    meta["descriptive_keynum_margin_freq_by_fold_bucket"] = {}
    for b, grp in p.groupby("fold_bucket"):
        evm = grp.groupby("event_id")["margin"].first()
        meta["descriptive_keynum_margin_freq_by_fold_bucket"][str(b)] = {
            "n_events": int(len(evm)),
            "freq_margin_eq_3": float((evm == 3).mean()),
            "freq_margin_eq_m3": float((evm == -3).mean()),
            "freq_margin_eq_7": float((evm == 7).mean()),
            "freq_margin_eq_m7": float((evm == -7).mean()),
        }
    meta["descriptive_mean_implied_mass_by_fold_bucket"] = {
        str(k): float(v) for k, v in p.groupby("fold_bucket")["key_implied_mass"].mean().items()
    }
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps({k: meta[k] for k in ("tape_rows_total", "consensus_rung_rows_before_outcome",
                                            "events_matched", "push_rows_total", "panel_rows", "panel_events",
                                            "rows_by_season", "rows_by_fold_bucket", "events_by_fold_bucket",
                                            "key_inclusion_rows", "key_exact_rows",
                                            "key_implied_mass_nonmissing_rows", "key_implied_mass_nonmissing_events",
                                            "rows_look_inclusion_by_fold", "rows_look_exact_by_fold",
                                            "y_mean", "leakage_guard_corr_y")}, indent=2))


if __name__ == "__main__":
    main()
