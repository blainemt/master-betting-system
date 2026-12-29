#!/usr/bin/env python3
"""Round 587: light read-only extraction of the 2026-27 sharp bookmaker tape's
NFL alternate-spread close ladder (230 events), consensus devig probabilities,
key-number 3/7 factors, joined to final NFL scores (`data/raw/nfl_games.csv`
season 2026). Writes only research/model_continuous/round_587/
nfl_keynum_altspread_panel_587.csv and extract_meta.json. No model fit, no
bootstrap (CoS-108)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
TAPE = ROOT / "research/runpod_gpu/batch14_build/data/sharp_event_odds.parquet"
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


def pt_date_of(series):
    return pd.to_datetime(series).dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")


def us_date_of(series):
    return pd.to_datetime(series).dt.strftime("%Y-%m-%d")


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
    cols = ["sport", "kind", "snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
            "bookmaker", "market", "outcome", "point", "price"]
    s = pq.read_table(TAPE, columns=cols).to_pandas()
    s = s[(s.sport == "nfl") & (s.market == "alternate_spreads") & s.kind.isin(["close", "close_alts"])].copy()
    tape_rows = int(len(s))
    kk = s.groupby("event_id")["kind"].transform(lambda v: "close" if (v == "close").any() else "close_alts")
    s = s[s.kind == kk].copy()
    s["imp"] = imp(s["price"])
    s = s[np.isfinite(s["imp"]) & (s["imp"] > 0) & (s["imp"] < 1)].copy()
    sp = s[s.outcome.isin(s.home_team) | s.outcome.isin(s.away_team)].copy()
    sp["rung"] = np.where(sp.outcome == sp.home_team, sp.point, -sp.point)
    sp["side"] = np.where(sp.outcome == sp.home_team, "Home", "Away")
    piv = sp.pivot_table(index=["event_id", "bookmaker", "rung"], columns="side",
                         values="imp", aggfunc="mean").reset_index()
    piv = piv.dropna(subset=["Home", "Away"])
    piv["p"] = piv["Home"] / (piv["Home"] + piv["Away"])
    agg = piv.groupby(["event_id", "rung"]).agg(
        p_raw=("p", "median"), nbooks=("bookmaker", "nunique"),
        disp=("p", lambda v: v.std(ddof=1) if len(v) >= 2 else np.nan)).reset_index()
    ev = s.groupby("event_id").agg(
        commence_time=("commence_time", "first"), home_team=("home_team", "first"),
        away_team=("away_team", "first"), ladder_kind=("kind", "first")).reset_index()
    ev["pt_date"] = pt_date_of(ev.commence_time)
    ev["utc_date"] = us_date_of(ev.commence_time)
    agg = agg.merge(ev, on="event_id", how="left")
    agg["pt_date"] = pt_date_of(agg.commence_time)
    agg["utc_date"] = us_date_of(agg.commence_time)
    return agg, ev, tape_rows


def load_nfl_sources():
    nf = pd.read_csv(NFL_CSV)
    nf = nf[(nf.season == 2026) & nf.away_score.notna() & nf.home_score.notna()].copy()
    rows = []
    for r in nf.itertuples():
        rows.append(dict(gid=str(r.game_id), date=str(r.gameday)[:10], home=r.home_team, hs=float(r.home_score),
                         away=r.away_team, as_=float(r.away_score), src="nfl_games_csv"))
    return pd.DataFrame(rows)


def match_events(ev, src):
    ev = ev.copy()
    ev["hk"] = ev.home_team.map(NFL_TM)
    ev["ak"] = ev.away_team.map(NFL_TM)
    conflict_gids = []
    games = []
    for gid, grp in src.groupby("gid", sort=True):
        pairs = grp[["hs", "as_"]].drop_duplicates()
        if len(pairs) > 1:
            conflict_gids.append(gid)
            continue
        r = grp.sort_values(["date", "src"]).iloc[0]
        games.append(dict(gid=gid, date=str(r.date)[:10], home=r.home, hs=float(r.hs),
                          away=r.away, as_=float(r.as_), src=r.src))
    games = pd.DataFrame(games)
    by_pair = {(h, a): grp for (h, a), grp in games.groupby(["home", "away"])}

    out = []
    rep = {"events": int(len(ev)), "matched": 0, "unmatched": [], "ambiguous": [],
           "src_used": {}, "game_id_score_conflicts": [str(g) for g in conflict_gids],
           "n_multi_game_windows": 0}
    for r in ev.itertuples():
        grp = by_pair.get((r.hk, r.ak))
        if grp is None or len(grp) == 0:
            rep["unmatched"].append({"event_id": r.event_id, "pt_date": r.pt_date,
                                     "home": r.home_team, "away": r.away_team, "why": "no_team_pair"})
            continue
        pool = grp.copy()
        pool["d_pt"] = (pd.to_datetime(pool.date) - pd.to_datetime(r.pt_date)).abs().dt.days
        pool["d_utc"] = (pd.to_datetime(pool.date) - pd.to_datetime(r.utc_date)).abs().dt.days
        pool["d_min"] = pool[["d_pt", "d_utc"]].min(axis=1)
        pool = pool[pool.d_min <= 1]
        if len(pool) == 0:
            rep["unmatched"].append({"event_id": r.event_id, "pt_date": r.pt_date,
                                     "home": r.home_team, "away": r.away_team, "why": "no_date_within_1d"})
            continue
        if len(pool) > 1:
            rep["n_multi_game_windows"] += 1
        best = pool.sort_values(["d_pt", "d_utc", "date", "gid"]).iloc[0]
        rep["matched"] += 1
        rep["src_used"][best.src] = rep["src_used"].get(best.src, 0) + 1
        out.append(dict(event_id=r.event_id, hs=float(best.hs), as_=float(best.as_),
                        match_gid=str(best.gid), match_date=str(best.date), match_src=best.src,
                        n_games_in_window=int(len(pool))))
    return pd.DataFrame(out), rep


def main():
    agg, ev, tape_rows = build_rungs()
    meta = {
        "tape_rows_nfl_altspread_close": tape_rows,
        "events_in_tape": int(ev.event_id.nunique()),
        "consensus_rung_rows_before_outcome": int(len(agg)),
        "ladder_kind_by_events": {str(k): int(v) for k, v in ev.ladder_kind.value_counts().items()},
    }
    src = load_nfl_sources()
    m, rep = match_events(ev, src)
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

    # key-number factors
    sign, keyv = key_sign(p.rung.to_numpy(float))
    p["key_inclusion"] = sign
    p["key_val"] = keyv
    p["key_exact_rung"] = p.rung.isin(EXACT_KEYS).astype(int)
    mass_map = {}
    for eid, grp in p.groupby("event_id"):
        rp_by_key = {}
        for mm in KEYS:
            rp = -mm + 0.5
            rm = -mm - 0.5
            if rp in grp.rung.values and rm in grp.rung.values:
                p_rp = grp.loc[grp.rung == rp, "p_raw"].iloc[0]
                p_rm = grp.loc[grp.rung == rm, "p_raw"].iloc[0]
                rp_by_key[mm] = float(p_rp - p_rm)
            else:
                rp_by_key[mm] = None
        mass_map[eid] = rp_by_key

    def mass_lookup(row):
        if row["key_inclusion"] == 0:
            return np.nan
        return mass_map[row["event_id"]].get(float(row["key_val"]), np.nan)

    p["key_implied_mass"] = p.apply(mass_lookup, axis=1)
    p["key_implied_mass_signed"] = p["key_inclusion"] * p["key_implied_mass"]

    pt = p.pt_date.astype(str)
    p["fold_bucket"] = np.where(pt <= "2026-11-14", "train1_le_1114",
                                np.where(pt <= "2026-12-04", "test1_1115_1204", "test2_ge_1205"))
    p["gid"] = "nfl:" + p.event_id.astype(str)

    p.to_csv(ROUND / "nfl_keynum_altspread_panel_587.csv", index=False)

    meta["panel_rows"] = int(len(p))
    meta["panel_events"] = int(p.event_id.nunique())
    meta["rows_by_fold_bucket"] = {str(k): int(v) for k, v in p.fold_bucket.value_counts().sort_index().items()}
    meta["events_by_fold_bucket"] = {str(k): int(v) for k, v in p.groupby("fold_bucket").event_id.nunique().sort_index().items()}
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
    # descriptive (outcome-conditioned; report-only, not a registered look)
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
        str(k): float(v) for k, v in
        p.groupby("fold_bucket")["key_implied_mass"].mean().items()
    }
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps({k: meta[k] for k in ("tape_rows_nfl_altspread_close", "consensus_rung_rows_before_outcome",
                                            "events_matched", "push_rows_total", "panel_rows", "panel_events",
                                            "rows_by_fold_bucket", "events_by_fold_bucket",
                                            "key_inclusion_rows", "key_exact_rows",
                                            "key_implied_mass_nonmissing_rows", "key_implied_mass_nonmissing_events",
                                            "rows_look_inclusion_by_fold", "rows_look_exact_by_fold",
                                            "y_mean", "leakage_guard_corr_y")}, indent=2))


if __name__ == "__main__":
    main()
