#!/usr/bin/env python3
"""Round 584: light read-only extraction of the 2026-27 sharp bookmaker tape's
NFL main-line player props (close modal line, two-sided devig Over probability,
cross-book dispersion, same-point open-to-close drift) joined to NFL weekly
player outcomes.

Writes only research/model_continuous/round_584/nfl_main_props_panel_584.csv and
extract_meta.json. No model fit, no bootstrap (CoS-108)."""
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

MAIN = ["player_pass_yds", "player_reception_yds", "player_receptions",
        "player_rush_yds", "player_pass_tds"]
STAT_COL = {"player_pass_yds": "passing_yards", "player_reception_yds": "receiving_yards",
            "player_receptions": "receptions", "player_rush_yds": "rushing_yards",
            "player_pass_tds": "passing_tds"}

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
    s = pq.read_table(TAPE, columns=[
        "sport", "kind", "snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
        "bookmaker", "market", "outcome", "player", "point", "price"]).to_pandas()
    a = s[(s["sport"] == "nfl") & (s["market"].isin(MAIN)) & (s["kind"].isin(["close", "open"]))].copy()
    a["imp"] = imp(a["price"])
    a = a[np.isfinite(a["imp"]) & (a["imp"] > 0) & (a["imp"] < 1)].copy()
    a["pt_date"] = (pd.to_datetime(a["commence_time"], utc=True)
                    .dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d"))

    piv = a.pivot_table(index=["event_id", "player", "market", "point", "kind", "bookmaker"],
                        columns="outcome", values="imp", aggfunc="mean").reset_index()
    piv = piv.dropna(subset=["Over", "Under"]).copy()
    piv["p_over"] = piv["Over"] / (piv["Over"] + piv["Under"])

    def main_line(part):
        g = part.groupby(["event_id", "player", "market", "point"]).agg(
            nbooks=("bookmaker", "nunique"), nrows=("bookmaker", "size")).reset_index()
        g = g.sort_values(["event_id", "player", "market", "nbooks", "nrows", "point"],
                          ascending=[True, True, True, False, False, True])
        return g.groupby(["event_id", "player", "market"]).head(1).copy()

    close_mp = main_line(piv[piv["kind"] == "close"])
    open_mp = main_line(piv[piv["kind"] == "open"])

    cm = close_mp.merge(piv[piv["kind"] == "close"], on=["event_id", "player", "market", "point"], how="left")
    agg = cm.groupby(["event_id", "player", "market", "point"]).agg(
        p_raw=("p_over", "median"),
        disp=("p_over", lambda x: float(np.std(x, ddof=1)) if len(x) >= 2 else np.nan),
        nbooks=("bookmaker", "nunique")).reset_index()

    om = open_mp.merge(piv[piv["kind"] == "open"], on=["event_id", "player", "market", "point"], how="left")
    oagg = om.groupby(["event_id", "player", "market", "point"]).agg(
        open_nv=("p_over", "median")).reset_index()

    agg = agg.merge(oagg, on=["event_id", "player", "market", "point"], how="left")
    agg["prob_drift"] = agg["p_raw"] - agg["open_nv"]
    op = open_mp[["event_id", "player", "market", "point"]].rename(columns={"point": "open_point"})
    agg = agg.merge(op, on=["event_id", "player", "market"], how="left")
    agg["line_move"] = agg["point"] - agg["open_point"]

    ev = agg[["event_id"]].drop_duplicates().merge(
        a.groupby("event_id").agg(commence=("commence_time", "first"), home=("home_team", "first"),
                                  away=("away_team", "first")).reset_index(), on="event_id", how="left")
    ev["pt_date"] = (pd.to_datetime(ev["commence"], utc=True) - pd.Timedelta(hours=8)).dt.strftime("%Y-%m-%d")

    # event -> game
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
    agg = agg.merge(mp, on="event_id", how="left").merge(ev[["event_id", "pt_date", "home", "away"]],
                                                         on="event_id", how="left")

    # outcomes
    wk = pd.read_csv(NFL_WEEK_CSV, low_memory=False)
    wk = wk[(wk["season"] == 2026) & (wk["season_type"] == "REG")].copy()
    wk["game_id"] = wk["game_id"].astype(str)
    cols = ["game_id", "player_display_name", "passing_yards", "receiving_yards",
            "receptions", "rushing_yards", "passing_tds"]
    wk = wk[cols].copy()
    dup_pairs = int(wk.duplicated(["game_id", "player_display_name"]).sum())
    wk_grp = {gid: grp for gid, grp in wk.groupby("game_id", sort=True)}

    rows = []
    excl = {}
    src_counts = {}
    for rec in agg.to_dict("records"):
        exc = ""
        val = None
        src = ""
        g = rec.get("game_id")
        if g is None or (isinstance(g, float) and np.isnan(g)):
            exc = "no_game"
        else:
            grp = wk_grp.get(str(g))
            if grp is None or len(grp) == 0:
                exc = "no_box"
            else:
                hits = grp[[name_match(rec["player"], nm) for nm in grp["player_display_name"]]]
                if len(hits) == 0:
                    exc = "player_absent"
                elif len(hits) > 1:
                    exc = "ambiguous_name"
                else:
                    col = STAT_COL[rec["market"]]
                    v = hits.iloc[0][col]
                    if pd.isna(v):
                        exc = "stat_missing"
                    else:
                        val = float(v)
                        src = "nfl_week_csv"
        if exc:
            rec["exclude"] = exc
            rec["actual"] = np.nan
            rec["y"] = np.nan
            rec["stat_src"] = ""
            excl[exc] = excl.get(exc, 0) + 1
            rows.append(rec)
            continue
        if abs(val - rec["point"]) < 1e-9:
            rec["exclude"] = "tie"
            rec["actual"] = val
            rec["y"] = np.nan
            rec["stat_src"] = ""
            excl["tie"] = excl.get("tie", 0) + 1
            rows.append(rec)
            continue
        rec["actual"] = val
        rec["y"] = int(val > rec["point"])
        rec["stat_src"] = src
        rec["exclude"] = ""
        src_counts[src] = src_counts.get(src, 0) + 1
        rows.append(rec)

    allrows = pd.DataFrame(rows)
    panel = allrows[allrows["y"].notna()].copy()
    panel["y"] = panel["y"].astype(int)
    assert panel.duplicated(["event_id", "player", "market"]).sum() == 0
    assert ((panel["p_raw"] > 0) & (panel["p_raw"] < 1)).all()
    assert set(panel["market"]) <= set(MAIN)
    panel = panel[["event_id", "game_id", "pt_date", "market", "player", "point", "p_raw", "nbooks",
                   "disp", "open_nv", "prob_drift", "open_point", "line_move", "actual", "y", "stat_src"]]
    panel = panel.sort_values(["pt_date", "game_id", "market", "player"]).reset_index(drop=True)
    panel.to_csv(ROUND / "nfl_main_props_panel_584.csv", index=False)

    def fold_of(d):
        if d <= "2026-12-20":
            return "train1"
        if d <= "2026-12-24":
            return "test1"
        return "test2"
    panel["fold_bucket"] = panel["pt_date"].map(fold_of)

    meta = {
        "tape_rows_nfl_main_close_open": int(len(a)),
        "book_pair_rows": int(len(piv)),
        "close_modal_lines_all": int(len(close_mp)),
        "open_modal_lines_all": int(len(open_mp)),
        "events": int(agg["event_id"].nunique()),
        "events_matched": int(panel["game_id"].nunique()),
        "unmatched_events": int(unmatched),
        "multi_game_window_events": int(multi),
        "pt_date_events": {k: int(v) for k, v in ev.groupby("pt_date")["event_id"].nunique().items()},
        "rows_after_exclusions": int(len(panel)),
        "games_after_exclusions": int(panel["game_id"].nunique()),
        "rows_by_exclusion": excl,
        "stat_src": src_counts,
        "nfl_week_duplicate_game_player_name_rows": dup_pairs,
        "rows_by_market": {k: int(v) for k, v in panel.groupby("market").size().items()},
        "games_by_market": {k: int(v) for k, v in panel.groupby("market")["game_id"].nunique().items()},
        "rows_by_fold_bucket": {k: int(v) for k, v in panel["fold_bucket"].value_counts().sort_index().items()},
        "games_by_fold_bucket": {k: int(v) for k, v in panel.groupby("fold_bucket")["game_id"].nunique().sort_index().items()},
        "rows_by_pt_date": {k: int(v) for k, v in panel["pt_date"].value_counts().sort_index().items()},
        "disp_nonmissing_rows": int(panel.disp.notna().sum()),
        "disp_nonmissing_games": int(panel.loc[panel.disp.notna(), "game_id"].nunique()),
        "prob_drift_nonmissing_rows": int(panel.prob_drift.notna().sum()),
        "prob_drift_nonmissing_games": int(panel.loc[panel.prob_drift.notna(), "game_id"].nunique()),
        "open_point_nonmissing_rows": int(panel.open_point.notna().sum()),
        "y_mean_by_market": {k: float(v) for k, v in panel.groupby("market")["y"].mean().items()},
        "y_mean": float(panel["y"].mean()),
        "ties": int(excl.get("tie", 0)),
        "p_raw_exactly_0p5_rows": int((panel["p_raw"] == 0.5).sum()),
        "nbooks_dist": {str(int(k)): int(v) for k, v in panel["nbooks"].value_counts().sort_index().items()},
    }
    pg = panel.copy()
    pg["_logit"] = np.log(pg.p_raw / (1 - pg.p_raw))
    pg["_logit2"] = pg["_logit"] ** 2
    meta["leakage_guard_corr_y"] = {
        "p_raw": float(pg.p_raw.corr(pg.y)),
        "logit_sq": float(pg["_logit2"].corr(pg.y)),
        "disp": float(pg.disp.corr(pg.y)),
        "nbooks": float(pg.nbooks.corr(pg.y)),
        "prob_drift": float(pg.prob_drift.corr(pg.y)),
        "point": float(pg.point.corr(pg.y)),
        "logit_sq_vs_logit_p": float(pg["_logit2"].corr(pg["_logit"])),
    }
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2, default=str))


if __name__ == "__main__":
    main()
