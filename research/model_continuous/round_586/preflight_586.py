#!/usr/bin/env python3
"""Round 586 metadata-only preflight: 2026-27 sharp bookmaker tape NFL
`player_anytime_td` close rows. NO outcome join, NO outcome-conditioned
statistic. Writes preflight_586.json only."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
TAPE = ROOT / "research/runpod_gpu/batch14_build/data/sharp_event_odds.parquet"
NFL_GAMES_CSV = ROOT / "data/raw/nfl_games.csv"
NFL_WEEK_CSV = ROOT / "data/raw/nfl_week_2026.csv"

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
SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}


def imp(p):
    p = pd.to_numeric(p, errors="coerce")
    return np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", " ").replace("'", "").replace("-", " ")
    return re.sub(r"\s+", " ", s).strip()


def name_key(s: str):
    p = [x for x in norm(s).split() if x not in SUFFIXES]
    return (p[0], p[-1]) if len(p) >= 2 else (p[0], "")


def name_match(a: str, b: str) -> bool:
    (f1, l1), (f2, l2) = name_key(a), name_key(b)
    if l1 != l2:
        return False
    if f1 == f2:
        return True
    return (len(f1) >= 3 and f2.startswith(f1)) or (len(f2) >= 3 and f1.startswith(f2))


def main():
    t = pq.read_table(TAPE, columns=[
        "sport", "kind", "snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
        "bookmaker", "market", "outcome", "player", "point", "price"]).to_pandas()
    a = t[(t["sport"] == "nfl") & (t["market"] == "player_anytime_td")].copy()
    a["imp"] = imp(a["price"])
    n_bad = int((~np.isfinite(a["imp"]) | (a["imp"] <= 0) | (a["imp"] >= 1)).sum())
    a = a[np.isfinite(a["imp"]) & (a["imp"] > 0) & (a["imp"] < 1)].copy()
    a["pt_date"] = (pd.to_datetime(a["commence_time"], utc=True)
                    .dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d"))

    books = sorted(a["bookmaker"].unique().tolist())
    # per (event, player, book): Yes and No implied
    piv = a.pivot_table(index=["event_id", "player", "bookmaker"], columns="outcome",
                        values="imp", aggfunc="mean").reset_index()
    both = piv.dropna(subset=["Yes", "No"]).copy() if {"Yes", "No"} <= set(piv.columns) else pd.DataFrame()
    yes_only = piv[piv["Yes"].notna() & (piv["No"].isna() if "No" in piv.columns else True)]
    # per (event, player): consensus across books (median implied Yes; two-sided devig where available)
    g = a[a["outcome"] == "Yes"].groupby(["event_id", "player"]).agg(
        nbooks=("bookmaker", "nunique"), nrows=("bookmaker", "size"),
        p_yes_med=("imp", "median"),
        disp=("imp", lambda x: float(np.std(x, ddof=1)) if len(x) >= 2 else np.nan)).reset_index()
    g["pt_date"] = g["event_id"].map(a.groupby("event_id")["pt_date"].first())
    ev = a.groupby("event_id").agg(commence=("commence_time", "first"), home=("home_team", "first"),
                                   away=("away_team", "first")).reset_index()
    ev["pt_date"] = (pd.to_datetime(ev["commence"], utc=True) - pd.Timedelta(hours=8)).dt.strftime("%Y-%m-%d")

    # game mapping (metadata only)
    nf = pd.read_csv(NFL_GAMES_CSV)
    nf = nf[(nf["season"] == 2026) & nf["away_score"].notna() & nf["home_score"].notna()].copy()
    ev["hk"] = ev["home"].map(NFL_TM)
    ev["ak"] = ev["away"].map(NFL_TM)
    unmatched_team = int(ev["hk"].isna().sum() + ev["ak"].isna().sum())
    maps = []
    unmatched = 0
    multi = 0
    for r in ev.itertuples():
        mm = nf[(nf["home_team"] == r.hk) & (nf["away_team"] == r.ak)].copy()
        if len(mm) == 0:
            unmatched += 1
            maps.append((r.event_id, None))
            continue
        if len(mm) > 1:
            multi += 1
        mm["dt"] = (pd.to_datetime(mm["gameday"]) - pd.to_datetime(r.pt_date)).abs()
        mm = mm.sort_values(["dt", "game_id"])
        maps.append((r.event_id, str(mm.iloc[0]["game_id"])))
    mp = pd.DataFrame(maps, columns=["event_id", "game_id"])
    g = g.merge(mp, on="event_id", how="left")

    # name availability in nfl_week_2026 (names only, no stat values)
    wk = pd.read_csv(NFL_WEEK_CSV, low_memory=False,
                     usecols=["season", "season_type", "game_id", "player_display_name"])
    wk = wk[(wk["season"] == 2026) & (wk["season_type"] == "REG")].copy()
    wk["game_id"] = wk["game_id"].astype(str)
    wk_grp = {gid: grp["player_display_name"].tolist() for gid, grp in wk.groupby("game_id", sort=True)}
    na_counts = {"matched": 0, "absent_from_week_csv": 0, "ambiguous_name": 0, "no_game": 0}
    for rec in g.to_dict("records"):
        gid = rec.get("game_id")
        if gid is None or (isinstance(gid, float) and np.isnan(gid)):
            na_counts["no_game"] += 1
            continue
        names = wk_grp.get(str(gid), [])
        hits = [nm for nm in names if name_match(rec["player"], nm)]
        if len(hits) == 0:
            na_counts["absent_from_week_csv"] += 1
        elif len(hits) > 1:
            na_counts["ambiguous_name"] += 1
        else:
            na_counts["matched"] += 1

    meta = {
        "tape_rows_anytime_td": int(len(a)),
        "bad_implied_rows": n_bad,
        "outcome_counts": {k: int(v) for k, v in a["outcome"].value_counts().items()},
        "books": books,
        "book_counts": {k: int(v) for k, v in a["bookmaker"].value_counts().items()},
        "kind_counts": {k: int(v) for k, v in a["kind"].value_counts().items()},
        "events": int(a["event_id"].nunique()),
        "player_event_rows": int(len(g)),
        "players_unique": int(a["player"].nunique()),
        "book_pair_rows_with_both_yes_no": int(len(both)),
        "book_player_groups_yes_only": int(len(yes_only)),
        "pt_date_events": {k: int(v) for k, v in ev.groupby("pt_date")["event_id"].nunique().items()},
        "pt_date_player_rows": {k: int(v) for k, v in g["pt_date"].value_counts().sort_index().items()},
        "nbooks_dist_player_rows": {str(int(k)): int(v) for k, v in g["nbooks"].value_counts().sort_index().items()},
        "nbooks_dist_tape_rows": {k: int(v) for k, v in a["bookmaker"].value_counts().sort_index().items()},
        "p_yes_med_quantiles": {q: float(g["p_yes_med"].quantile(float(q)))
                                for q in ["0", "0.05", "0.25", "0.5", "0.75", "0.95", "1"]},
        "p_yes_med_mean_sd": [float(g["p_yes_med"].mean()), float(g["p_yes_med"].std(ddof=0))],
        "disp_nonmissing_rows": int(g["disp"].notna().sum()),
        "disp_quantiles": {q: float(g["disp"].dropna().quantile(float(q)))
                           for q in ["0", "0.25", "0.5", "0.75", "1"]},
        "events_matched_to_game": int(ev["event_id"].map(dict(zip(mp.event_id, mp.game_id))).notna().sum()),
        "unmatched_events": int(unmatched),
        "multi_game_window_events": int(multi),
        "unmapped_team_names": unmatched_team,
        "player_event_name_availability": na_counts,
        "book_player_two_sided_rows": int(len(both)),
        "snapshot_ts_min_max": [str(a["snapshot_ts"].min()), str(a["snapshot_ts"].max())],
    }
    (ROUND / "preflight_586.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
