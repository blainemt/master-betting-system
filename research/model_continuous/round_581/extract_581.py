#!/usr/bin/env python3
"""Round 581: light read-only extraction of the 2026-27 sharp bookmaker tape's
NHL main-line player props (close modal line, two-sided devig Over probability,
cross-book dispersion, same-point open-to-close drift) joined to NHL player
box-score outcomes.

Writes only research/model_continuous/round_581/nhl_main_props_panel_581.csv and
extract_meta.json. No model fit, no bootstrap (CoS-108)."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
TAPE = ROOT / "research/runpod_gpu/batch14_build/data/sharp_event_odds.parquet"
NHL_GAMES = ROOT / "research/runpod_gpu/batch14_build/data/nhl_games.parquet"
NHL_BOX_PQ = ROOT / "research/runpod_gpu/batch14_build/data/nhl_box_player_games.parquet"

MAIN = ["player_points", "player_shots_on_goal", "player_assists", "player_goals"]
STAT_COL = {"player_points": "pts", "player_shots_on_goal": "sog",
            "player_assists": "ast", "player_goals": "goals"}

NHL_TM = {'Anaheim Ducks': 'ANA', 'Boston Bruins': 'BOS', 'Buffalo Sabres': 'BUF', 'Calgary Flames': 'CGY',
          'Carolina Hurricanes': 'CAR', 'Chicago Blackhawks': 'CHI', 'Colorado Avalanche': 'COL',
          'Columbus Blue Jackets': 'CBJ', 'Dallas Stars': 'DAL', 'Detroit Red Wings': 'DET',
          'Edmonton Oilers': 'EDM', 'Florida Panthers': 'FLA', 'Los Angeles Kings': 'LAK', 'Minnesota Wild': 'MIN',
          'Montréal Canadiens': 'MTL', 'Nashville Predators': 'NSH', 'New Jersey Devils': 'NJD',
          'New York Islanders': 'NYI', 'New York Rangers': 'NYR', 'Ottawa Senators': 'OTT',
          'Philadelphia Flyers': 'PHI', 'Pittsburgh Penguins': 'PIT', 'San Jose Sharks': 'SJS',
          'Seattle Kraken': 'SEA', 'St Louis Blues': 'STL', 'Tampa Bay Lightning': 'TBL',
          'Toronto Maple Leafs': 'TOR', 'Utah Mammoth': 'UTA', 'Vancouver Canucks': 'VAN',
          'Vegas Golden Knights': 'VGK', 'Washington Capitals': 'WSH', 'Winnipeg Jets': 'WPG'}

SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}


def imp(p):
    p = pd.to_numeric(p, errors="coerce")
    return np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower()
    s = re.sub(r"[.'\-]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def nhl_key(s: str):
    toks = [t for t in norm(s).split() if t not in SUFFIXES]
    if not toks:
        return ("", "")
    return (toks[0][0], toks[-1])


def main():
    s = pd.read_parquet(TAPE, columns=["sport", "kind", "market", "player", "point", "snapshot_ts",
                                       "commence_time", "bookmaker", "price", "outcome", "event_id",
                                       "home_team", "away_team"])
    n = s[(s["sport"] == "nhl") & (s["market"].isin(MAIN)) & (s["kind"].isin(["close", "open"]))].copy()
    n["imp"] = imp(n["price"])
    n = n[np.isfinite(n["imp"]) & (n["imp"] > 0) & (n["imp"] < 1)].copy()
    piv = n.pivot_table(index=["event_id", "player", "market", "point", "kind", "bookmaker"],
                        columns="outcome", values="imp", aggfunc="mean").reset_index()
    piv = piv.dropna(subset=["Over", "Under"])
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
        n[n["kind"] == "close"].groupby("event_id").agg(
            commence=("commence_time", "first"), home=("home_team", "first"),
            away=("away_team", "first")).reset_index(), on="event_id", how="left")
    ev["pt_date"] = (pd.to_datetime(ev["commence"], utc=True) - pd.Timedelta(hours=8)).dt.strftime("%Y-%m-%d")

    # event -> game
    nh = pd.read_parquet(NHL_GAMES)
    nh = nh[(nh["date"] >= "2026-12-15") & nh.away_score.notna() & nh.home_score.notna()].copy()
    nh["gid"] = nh["gid"].astype(str)
    nh["date"] = nh["date"].astype(str).str[:10]
    ev["hk"] = ev["home"].map(NHL_TM)
    ev["ak"] = ev["away"].map(NHL_TM)
    assert ev["hk"].notna().all() and ev["ak"].notna().all(), "unmapped team name"
    maps = []
    unmatched = 0
    multi = 0
    for r in ev.itertuples():
        mm = nh[(nh["home"] == r.hk) & (nh["away"] == r.ak)].copy()
        if len(mm) == 0:
            unmatched += 1
            maps.append((r.event_id, None))
            continue
        if len(mm) > 1:
            multi += 1
        mm["dt"] = (pd.to_datetime(mm["date"]) - pd.to_datetime(r.pt_date)).abs()
        mm = mm.sort_values(["dt", "date", "gid"])
        maps.append((r.event_id, mm.iloc[0]["gid"]))
    mp = pd.DataFrame(maps, columns=["event_id", "game_id"])
    agg = agg.merge(mp, on="event_id", how="left").merge(ev[["event_id", "pt_date", "home", "away"]], on="event_id", how="left")

    # outcomes
    nhl_box = pd.read_parquet(NHL_BOX_PQ, columns=["game_id", "player", "pts", "ast", "goals", "sog"])
    nhl_box["game_id"] = nhl_box["game_id"].astype(str)
    nhl_box["nkey"] = nhl_box["player"].map(nhl_key)
    nhl_group = {gid: grp for gid, grp in nhl_box.groupby("game_id", sort=True)}

    rows = []
    excl = {}
    src_counts = {}
    for rec in agg.to_dict("records"):
        gid = rec.get("game_id")
        if gid is None or (isinstance(gid, float) and np.isnan(gid)):
            rec["exclude"] = "no_game"
            rec["y"] = np.nan
            excl["no_game"] = excl.get("no_game", 0) + 1
            rows.append(rec)
            continue
        grp = nhl_group.get(str(gid))
        if grp is None or len(grp) == 0:
            rec["exclude"] = "no_box"
            rec["y"] = np.nan
            excl["no_box"] = excl.get("no_box", 0) + 1
            rows.append(rec)
            continue
        k = nhl_key(rec["player"])
        hits = grp[grp["nkey"] == k]
        if len(hits) == 0:
            rec["exclude"] = "player_absent"
            rec["y"] = np.nan
            excl["player_absent"] = excl.get("player_absent", 0) + 1
            rows.append(rec)
            continue
        if len(hits) > 1:
            rec["exclude"] = "ambiguous_name"
            rec["y"] = np.nan
            excl["ambiguous_name"] = excl.get("ambiguous_name", 0) + 1
            rows.append(rec)
            continue
        v = hits.iloc[0][STAT_COL[rec["market"]]]
        if pd.isna(v):
            rec["exclude"] = "stat_missing"
            rec["y"] = np.nan
            excl["stat_missing"] = excl.get("stat_missing", 0) + 1
            rows.append(rec)
            continue
        v = float(v)
        if abs(v - rec["point"]) < 1e-9:
            rec["exclude"] = "tie"
            rec["y"] = np.nan
            excl["tie"] = excl.get("tie", 0) + 1
            rows.append(rec)
            continue
        rec["actual"] = v
        rec["y"] = int(v > rec["point"])
        rec["stat_src"] = "nhl_box_parquet"
        rec["exclude"] = ""
        src_counts["nhl_box_parquet"] = src_counts.get("nhl_box_parquet", 0) + 1
        rows.append(rec)

    panel = pd.DataFrame(rows)
    panel = panel[panel["y"].notna()].copy()
    panel["y"] = panel["y"].astype(int)
    assert panel.duplicated(["event_id", "player", "market"]).sum() == 0
    assert ((panel["p_raw"] > 0) & (panel["p_raw"] < 1)).all()
    assert set(panel["market"]) == set(MAIN)
    panel = panel[["event_id", "game_id", "pt_date", "market", "player", "point", "p_raw", "nbooks",
                   "disp", "open_nv", "prob_drift", "open_point", "line_move", "actual", "y", "stat_src"]]
    panel = panel.sort_values(["pt_date", "game_id", "market", "player"]).reset_index(drop=True)
    panel.to_csv(ROUND / "nhl_main_props_panel_581.csv", index=False)

    # outcome-free metadata summary
    def fold_of(d):
        if d <= "2026-12-18":
            return "train1"
        if d <= "2026-12-22":
            return "test1"
        return "test2"
    panel["fold_bucket"] = panel["pt_date"].map(fold_of)
    meta = {
        "tape_rows_nhl_main_close_open": int(len(n)),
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
        "rows_by_market": {k: int(v) for k, v in panel.groupby("market").size().items()},
        "games_by_market": {k: int(v) for k, v in panel.groupby("market")["game_id"].nunique().items()},
        "rows_by_fold_bucket": {k: int(v) for k, v in panel["fold_bucket"].value_counts().sort_index().items()},
        "games_by_fold_bucket": {k: int(v) for k, v in panel.groupby("fold_bucket")["game_id"].nunique().sort_index().items()},
        "rows_by_pt_date": {k: int(v) for k, v in panel["pt_date"].value_counts().sort_index().items()},
        "disp_nonmissing_rows": int(panel.disp.notna().sum()),
        "disp_nonmissing_games": int(panel.loc[panel.disp.notna(), "game_id"].nunique()),
        "prob_drift_nonmissing_rows": int(panel.prob_drift.notna().sum()),
        "prob_drift_nonmissing_games": int(panel.loc[panel.prob_drift.notna(), "game_id"].nunique()),
        "y_mean_by_market": {k: float(v) for k, v in panel.groupby("market")["y"].mean().items()},
        "y_mean": float(panel["y"].mean()),
        "ties": int(excl.get("tie", 0)),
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
        "corr_logit_sq_logit": float(pg["_logit2"].corr(pg["_logit"])),
    }
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2, default=str))


if __name__ == "__main__":
    main()
