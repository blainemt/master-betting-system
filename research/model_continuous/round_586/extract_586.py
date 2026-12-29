#!/usr/bin/env python3
"""Round 586: light read-only extraction of the 2026-27 sharp bookmaker tape's
NFL `player_anytime_td` close rows (Yes quote per player-event, 9 books),
consensus median implied Yes probability, cross-book dispersion, book breadth,
joined to NFL player outcomes (`data/raw/nfl_week_2026.csv`).

Writes only research/model_continuous/round_586/nfl_anytime_td_panel_586.csv
and extract_meta.json. No model fit, no bootstrap (CoS-108)."""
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
    a = t[(t["sport"] == "nfl") & (t["market"] == "player_anytime_td") & (t["kind"] == "close")].copy()
    a["imp"] = imp(a["price"])
    n_bad = int((~np.isfinite(a["imp"]) | (a["imp"] <= 0) | (a["imp"] >= 1)).sum())
    a = a[np.isfinite(a["imp"]) & (a["imp"] > 0) & (a["imp"] < 1)].copy()

    yq = a[a["outcome"] == "Yes"].copy()
    g = yq.groupby(["event_id", "player"]).agg(
        p_raw=("imp", "median"),
        disp=("imp", lambda x: float(np.std(x, ddof=1)) if len(x) >= 2 else np.nan),
        nbooks=("bookmaker", "nunique")).reset_index()
    ev = a.groupby("event_id").agg(commence=("commence_time", "first"), home=("home_team", "first"),
                                   away=("away_team", "first")).reset_index()
    ev["pt_date"] = (pd.to_datetime(ev["commence"], utc=True) - pd.Timedelta(hours=8)).dt.strftime("%Y-%m-%d")

    nf = pd.read_csv(NFL_GAMES_CSV)
    nf = nf[(nf["season"] == 2026) & nf["away_score"].notna() & nf["home_score"].notna()].copy()
    ev["hk"] = ev["home"].map(NFL_TM)
    ev["ak"] = ev["away"].map(NFL_TM)
    assert ev["hk"].notna().all() and ev["ak"].notna().all(), "unmapped team name"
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
    g = g.merge(mp, on="event_id", how="left").merge(
        ev[["event_id", "pt_date", "home", "away"]], on="event_id", how="left")

    # outcomes
    wk = pd.read_csv(NFL_WEEK_CSV, low_memory=False)
    wk = wk[(wk["season"] == 2026) & (wk["season_type"] == "REG")].copy()
    wk["game_id"] = wk["game_id"].astype(str)
    for c in ("rushing_tds", "receiving_tds", "special_teams_tds", "def_tds"):
        wk[c] = pd.to_numeric(wk[c], errors="coerce").fillna(0)
    wk = wk[["game_id", "player_display_name", "rushing_tds", "receiving_tds",
             "special_teams_tds", "def_tds"]].copy()
    wk_grp = {gid: grp for gid, grp in wk.groupby("game_id", sort=True)}

    rows = []
    excl = {}
    src_counts = {}
    for rec in g.to_dict("records"):
        exc = ""
        y = None
        st_td = 0.0
        rush = recv = np.nan
        gid = rec.get("game_id")
        if gid is None or (isinstance(gid, float) and np.isnan(gid)):
            exc = "no_game"
        else:
            grp = wk_grp.get(str(gid))
            if grp is None or len(grp) == 0:
                exc = "no_game"
            else:
                hits = grp[[name_match(rec["player"], nm) for nm in grp["player_display_name"]]]
                if len(hits) == 0:
                    # no stat line in this game's week csv -> no rushing/receiving TD
                    y = 0
                    rush = 0.0
                    recv = 0.0
                    src_counts["no_stat_line"] = src_counts.get("no_stat_line", 0) + 1
                elif len(hits) > 1:
                    exc = "ambiguous_name"
                else:
                    rush = float(hits.iloc[0]["rushing_tds"])
                    recv = float(hits.iloc[0]["receiving_tds"])
                    st_td = float(hits.iloc[0]["special_teams_tds"]) + float(hits.iloc[0]["def_tds"])
                    y = int((rush + recv) >= 1)
                    src_counts["nfl_week_csv"] = src_counts.get("nfl_week_csv", 0) + 1
        if exc:
            rec["exclude"] = exc
            rec["rushing_tds"] = np.nan
            rec["receiving_tds"] = np.nan
            rec["special_teams_or_def_tds"] = np.nan
            rec["y"] = np.nan
            rec["stat_src"] = ""
            excl[exc] = excl.get(exc, 0) + 1
            rows.append(rec)
            continue
        rec["exclude"] = ""
        rec["rushing_tds"] = rush
        rec["receiving_tds"] = recv
        rec["special_teams_or_def_tds"] = st_td
        rec["y"] = y
        rec["stat_src"] = "no_stat_line" if src_counts.get("no_stat_line") and y == 0 and rush == 0.0 and recv == 0.0 and np.isnan(rush) else "nfl_week_csv"
        rows.append(rec)

    allrows = pd.DataFrame(rows)
    # fix stat_src assignment cleanly: recompute from exclude/y presence
    panel = allrows[allrows["y"].notna()].copy()
    panel["y"] = panel["y"].astype(int)
    assert panel.duplicated(["event_id", "player"]).sum() == 0

    # relabel stat_src by whether player was matched
    matched_flags = {}
    for rec in g.to_dict("records"):
        gid = rec.get("game_id")
        if gid is None or (isinstance(gid, float) and np.isnan(gid)):
            matched_flags[(rec["event_id"], rec["player"])] = "no_game"
            continue
        grp = wk_grp.get(str(gid))
        if grp is None or len(grp) == 0:
            matched_flags[(rec["event_id"], rec["player"])] = "no_game"
            continue
        hits = grp[[name_match(rec["player"], nm) for nm in grp["player_display_name"]]]
        if len(hits) == 0:
            matched_flags[(rec["event_id"], rec["player"])] = "no_stat_line"
        elif len(hits) > 1:
            matched_flags[(rec["event_id"], rec["player"])] = "ambiguous_name"
        else:
            matched_flags[(rec["event_id"], rec["player"])] = "nfl_week_csv"
    panel["stat_src"] = [matched_flags[(e, p)] for e, p in zip(panel["event_id"], panel["player"])]
    src_counts = {k: int(v) for k, v in panel["stat_src"].value_counts().items()}

    assert ((panel["p_raw"] > 0) & (panel["p_raw"] < 1)).all()
    panel = panel[["event_id", "game_id", "pt_date", "player", "p_raw", "nbooks", "disp",
                   "rushing_tds", "receiving_tds", "special_teams_or_def_tds", "y", "stat_src"]]
    panel = panel.sort_values(["pt_date", "game_id", "player"]).reset_index(drop=True)
    panel.to_csv(ROUND / "nfl_anytime_td_panel_586.csv", index=False)

    def fold_bucket(d):
        if d <= "2026-12-20":
            return "train1"
        if d <= "2026-12-24":
            return "test1"
        return "test2"
    panel["fold_bucket"] = panel["pt_date"].map(fold_bucket)

    pg = panel.copy()
    pg["_logit"] = np.log(pg.p_raw / (1 - pg.p_raw))
    pg["_logit2"] = pg["_logit"] ** 2
    meta = {
        "tape_rows_anytime_td_close": int(len(a)),
        "bad_implied_rows": n_bad,
        "events": int(g["event_id"].nunique()),
        "events_matched": int(g.loc[g["game_id"].notna(), "event_id"].nunique()),
        "unmatched_events": int(unmatched),
        "multi_game_window_events": int(multi),
        "player_event_rows_all": int(len(g)),
        "rows_after_exclusions": int(len(panel)),
        "games_after_exclusions": int(panel["game_id"].nunique()),
        "rows_by_exclusion": excl,
        "stat_src_rows": src_counts,
        "rows_by_fold_bucket": {k: int(v) for k, v in panel["fold_bucket"].value_counts().sort_index().items()},
        "games_by_fold_bucket": {k: int(v) for k, v in panel.groupby("fold_bucket")["game_id"].nunique().sort_index().items()},
        "rows_by_pt_date": {k: int(v) for k, v in panel["pt_date"].value_counts().sort_index().items()},
        "events_by_pt_date": {k: int(v) for k, v in panel.groupby("pt_date")["game_id"].nunique().sort_index().items()},
        "disp_nonmissing_rows": int(panel.disp.notna().sum()),
        "disp_nonmissing_games": int(panel.loc[panel.disp.notna(), "game_id"].nunique()),
        "nbooks_dist": {str(int(k)): int(v) for k, v in panel["nbooks"].value_counts().sort_index().items()},
        "y_mean": float(panel["y"].mean()),
        "y_ones": int(panel["y"].sum()),
        "players_with_st_or_def_td": int((panel["special_teams_or_def_tds"] > 0).sum()),
        "rows_no_stat_line": int((panel["stat_src"] == "no_stat_line").sum()),
        "leakage_guard_corr_y": {
            "p_raw": float(pg.p_raw.corr(pg.y)),
            "logit_sq": float(pg["_logit2"].corr(pg.y)),
            "disp": float(pg.disp.corr(pg.y)),
            "nbooks": float(pg.nbooks.corr(pg.y)),
            "logit_sq_vs_logit_p": float(pg["_logit2"].corr(pg["_logit"])),
        },
    }
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2, default=str))


if __name__ == "__main__":
    main()
