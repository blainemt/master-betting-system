#!/usr/bin/env python3
"""Round 578: light read-only extraction of the 2026-27 NBA player-prop sharp
bookmaker tape panel (main-line close consensus + cross-book dispersion + book
breadth + same-point open-to-close probability drift), joined to completed ESPN
game box scores (data/raw/nba_box primary, data/raw/grading/espn_nba fallback).

Writes only research/model_continuous/round_578/nba26_sharp_props_panel.csv and
extract_meta.json. No model fit, no bootstrap (CoS-108).
"""
from __future__ import annotations

import glob
import json
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
TAPE = ROOT / "research/runpod_gpu/batch14_build/data/sharp_event_odds.parquet"
NBA_GAMES = ROOT / "research/runpod_gpu/batch14_build/data/nba_games.parquet"
NBA_BOX = ROOT / "data/raw/nba_box"
GRADING = ROOT / "data/raw/grading"
MAIN = ["player_points", "player_rebounds", "player_assists", "player_threes"]
TM = {'Atlanta Hawks':'ATL','Boston Celtics':'BOS','Brooklyn Nets':'BKN','Charlotte Hornets':'CHA',
      'Chicago Bulls':'CHI','Cleveland Cavaliers':'CLE','Dallas Mavericks':'DAL','Denver Nuggets':'DEN',
      'Detroit Pistons':'DET','Golden State Warriors':'GS','Houston Rockets':'HOU','Indiana Pacers':'IND',
      'Los Angeles Clippers':'LAC','Los Angeles Lakers':'LAL','Memphis Grizzlies':'MEM','Miami Heat':'MIA',
      'Milwaukee Bucks':'MIL','Minnesota Timberwolves':'MIN','New Orleans Pelicans':'NO','New York Knicks':'NY',
      'Oklahoma City Thunder':'OKC','Orlando Magic':'ORL','Philadelphia 76ers':'PHI','Phoenix Suns':'PHX',
      'Portland Trail Blazers':'POR','Sacramento Kings':'SAC','San Antonio Spurs':'SA','Toronto Raptors':'TOR',
      'Utah Jazz':'UTAH','Washington Wizards':'WSH'}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}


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


def imp(p):
    p = pd.to_numeric(p, errors="coerce")
    return np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))


def parse_groups(groups):
    """groups: list of {'team': name, 'labels': [...], 'athletes': [...]} -> list of dicts."""
    out = []
    for g in groups:
        team = g.get("team")
        labels = g.get("labels") or []
        for a in g.get("athletes", []):
            nm = a.get("athlete", {}).get("displayName")
            if not nm:
                continue
            out.append({
                "team": team, "name": nm, "labels": labels,
                "stats": a.get("stats") or [], "dnp": bool(a.get("didNotPlay")),
                "reason": a.get("reason"),
            })
    return out


def load_box(gid: str):
    f = NBA_BOX / f"{gid}.json"
    if f.exists():
        d = json.load(open(f))
        tms = [t["team"]["displayName"] for t in d.get("players", [])]
        groups = [{"team": t["team"]["displayName"], "labels": (t["statistics"][0]["labels"] if t.get("statistics") else []),
                   "athletes": (t["statistics"][0].get("athletes", []) if t.get("statistics") else [])}
                  for t in d.get("players", [])]
        return parse_groups(groups), "nba_box", tms
    f2 = GRADING / f"espn_nba_{gid}.json"
    if f2.exists():
        d = json.load(open(f2))
        bp = d.get("boxscore", {}).get("players", [])
        groups = [{"team": (t.get("team") or {}).get("abbreviation") or (t.get("team") or {}).get("displayName"),
                   "labels": (t.get("statistics") or [{}])[0].get("labels", []),
                   "athletes": (t.get("statistics") or [{}])[0].get("athletes", [])}
                  for t in bp]
        return parse_groups(groups), "espn_grading", []
    return None, "no_box", []


def stat_val(row, market):
    d = dict(zip(row["labels"], row["stats"]))
    try:
        if market == "player_points":
            if "PTS" in d:
                return float(d["PTS"])
        if market == "player_rebounds":
            if "REB" in d:
                return float(d["REB"])
        if market == "player_assists":
            if "AST" in d:
                return float(d["AST"])
        if market == "player_threes":
            if "3PT" in d:
                return float(str(d["3PT"]).split("-")[0])
    except Exception:
        return None
    return None


def main():
    s = pd.read_parquet(TAPE, columns=["sport","kind","market","player","point","snapshot_ts",
                                        "commence_time","bookmaker","price","outcome","event_id",
                                        "home_team","away_team"])
    n = s[(s["sport"] == "nba") & (s["market"].isin(MAIN)) & (s["kind"].isin(["close","open"]))].copy()
    n["imp"] = imp(n["price"])
    piv = n.pivot_table(index=["event_id","player","market","point","kind","bookmaker"],
                        columns="outcome", values="imp", aggfunc="mean").reset_index()
    piv = piv.dropna(subset=["Over","Under"])
    assert len(piv) > 0
    piv["p_over"] = piv["Over"] / (piv["Over"] + piv["Under"])

    def main_line(part):
        g = part.groupby(["event_id","player","market","point"]).agg(
            nbooks=("bookmaker","nunique"), nrows=("bookmaker","size")).reset_index()
        g = g.sort_values(["event_id","player","market","nbooks","nrows","point"],
                          ascending=[True,True,True,False,False,True])
        return g.groupby(["event_id","player","market"]).head(1).copy()

    close_mp = main_line(piv[piv["kind"] == "close"])
    open_mp = main_line(piv[piv["kind"] == "open"])

    cm = close_mp.merge(piv[piv["kind"] == "close"], on=["event_id","player","market","point"], how="left")
    agg = cm.groupby(["event_id","player","market","point"]).agg(
        p_raw=("p_over","median"),
        disp=("p_over", lambda x: float(np.std(x, ddof=1)) if len(x) >= 2 else np.nan),
        nbooks=("bookmaker","nunique")).reset_index()

    om = open_mp.merge(piv[piv["kind"] == "open"], on=["event_id","player","market","point"], how="left")
    oagg = om.groupby(["event_id","player","market","point"]).agg(
        open_nv=("p_over","median")).reset_index()

    agg = agg.merge(oagg, on=["event_id","player","market","point"], how="left")
    agg["prob_drift"] = agg["p_raw"] - agg["open_nv"]
    # line move (descriptive only): close main point - open main point per (event, player, market)
    op = open_mp[["event_id","player","market","point"]].rename(columns={"point":"open_point"})
    agg = agg.merge(op, on=["event_id","player","market"], how="left")
    agg["line_move"] = agg["point"] - agg["open_point"]

    # event -> game
    ev = agg[["event_id"]].drop_duplicates().merge(
        s[(s["sport"]=="nba") & (s["market"].isin(MAIN)) & (s["kind"]=="close")]
        .groupby("event_id").agg(commence=("commence_time","first"), home=("home_team","first"), away=("away_team","first")).reset_index(),
        on="event_id", how="left")
    ev["home_ab"] = ev["home"].map(TM); ev["away_ab"] = ev["away"].map(TM)
    assert ev["home_ab"].notna().all() and ev["away_ab"].notna().all()
    ev["pt_date"] = (pd.to_datetime(ev["commence"], utc=True) - pd.Timedelta(hours=8)).dt.strftime("%Y-%m-%d")
    ng = pd.read_parquet(NBA_GAMES)
    ng = ng[ng["date"] >= "2026-12-15"].copy()
    ng["gid"] = ng["gid"].astype(str)
    ng["start_dt"] = pd.to_datetime(ng["start_utc"], utc=True)
    maps = []
    unmatched = 0
    for r in ev.itertuples():
        mm = ng[(ng["home"] == r.home_ab) & (ng["away"] == r.away_ab)].copy()
        if len(mm) == 0:
            unmatched += 1
            maps.append((r.event_id, None, None))
            continue
        mm["dt"] = (mm["start_dt"] - pd.to_datetime(r.commence, utc=True)).abs()
        mm = mm.sort_values("dt")
        maps.append((r.event_id, mm.iloc[0]["gid"], float(mm.iloc[0]["dt"].total_seconds() / 60.0)))
    mp = pd.DataFrame(maps, columns=["event_id","gid","start_delta_min"])
    agg = agg.merge(mp, on="event_id", how="left").merge(ev[["event_id","pt_date","home","away"]], on="event_id", how="left")
    assert agg["gid"].notna().all(), "unmapped events"
    agg["gid"] = agg["gid"].astype(str)

    # outcomes
    box_cache = {}
    rows = []
    excl = {}
    src_counts = {}
    for rec in agg.to_dict("records"):
        gid = rec["gid"]
        if gid not in box_cache:
            box_cache[gid] = load_box(gid)
        players, src, _ = box_cache[gid]
        if players is None:
            rec["exclude"] = "no_box"
            excl["no_box"] = excl.get("no_box", 0) + 1
            rec["y"] = np.nan
            rows.append(rec); continue
        hits = [p for p in players if name_match(rec["player"], p["name"])]
        if len(hits) == 0:
            rec["exclude"] = "player_absent"
            excl["player_absent"] = excl.get("player_absent", 0) + 1
            rec["y"] = np.nan
            rows.append(rec); continue
        if len(hits) > 1:
            rec["exclude"] = "ambiguous_name"
            excl["ambiguous_name"] = excl.get("ambiguous_name", 0) + 1
            rec["y"] = np.nan
            rows.append(rec); continue
        h = hits[0]
        if h["dnp"] or not h["stats"]:
            rec["exclude"] = "dnp_or_empty_stats"
            excl["dnp_or_empty_stats"] = excl.get("dnp_or_empty_stats", 0) + 1
            rec["y"] = np.nan
            rows.append(rec); continue
        v = stat_val(h, rec["market"])
        if v is None:
            rec["exclude"] = "stat_missing"
            excl["stat_missing"] = excl.get("stat_missing", 0) + 1
            rec["y"] = np.nan
            rows.append(rec); continue
        if abs(v - rec["point"]) < 1e-9:
            rec["exclude"] = "tie"
            excl["tie"] = excl.get("tie", 0) + 1
            rec["y"] = np.nan
            rows.append(rec); continue
        rec["actual"] = float(v)
        rec["y"] = int(v > rec["point"])
        rec["stat_src"] = src
        rec["exclude"] = ""
        src_counts[src] = src_counts.get(src, 0) + 1
        rows.append(rec)

    panel = pd.DataFrame(rows)
    panel = panel[panel["y"].notna()].copy()
    panel["y"] = panel["y"].astype(int)
    assert panel.duplicated(["event_id","player","market"]).sum() == 0
    assert ((panel["p_raw"] > 0) & (panel["p_raw"] < 1)).all()
    assert set(panel["market"]) == set(MAIN)
    panel = panel[["event_id","gid","pt_date","market","player","point","p_raw","nbooks","disp",
                   "open_nv","prob_drift","open_point","line_move","actual","y","stat_src"]]
    panel = panel.sort_values(["pt_date","gid","market","player"]).reset_index(drop=True)
    panel.to_csv(ROUND / "nba26_sharp_props_panel.csv", index=False)

    # outcome-free metadata summary
    def fold_of(d):
        if d <= "2026-12-18": return "pre"
        if d <= "2026-12-22": return "test1"
        return "test2"
    panel["fold_bucket"] = panel["pt_date"].map(fold_of)
    meta = {
        "tape_rows_nba_main_close_open": int(len(n)),
        "book_pair_rows": int(len(piv)),
        "close_modal_lines_all": int(len(close_mp)),
        "events": int(agg["event_id"].nunique()),
        "events_matched": int(agg["gid"].nunique()),
        "unmatched_events": int(unmatched),
        "pt_date_games": {k: int(v) for k, v in ev.groupby("pt_date")["event_id"].nunique().items()},
        "rows_after_exclusions": int(len(panel)),
        "rows_by_exclusion": excl,
        "stat_src": src_counts,
        "rows_by_market": {k: int(v) for k, v in panel["market"].value_counts().items()},
        "n_games": int(panel["gid"].nunique()),
        "fold_bucket_rows": {k: {"n": int(v["n"].iloc[0]), "games": int(v["g"].iloc[0]),
                                 "n_dates": int(v["d"].iloc[0])} for k, v in
                             panel.groupby("fold_bucket").agg(n=("y","size"), g=("gid","nunique"), d=("pt_date","nunique")).groupby(level=0).apply(lambda x: x.reset_index(drop=True)).items()} if False else {},
        "factor_describe": {},
        "open_samepoint_rows": int(panel["prob_drift"].notna().sum()),
        "disp_ge2_rows": int(panel["disp"].notna().sum()),
    }
    for c in ["p_raw","disp","nbooks","prob_drift","line_move"]:
        d = panel[c].dropna()
        meta["factor_describe"][c] = {
            "n_nonnull": int(d.size), "mean": float(d.mean()), "sd": float(d.std(ddof=1)),
            "min": float(d.min()), "median": float(d.median()), "max": float(d.max()),
        }
    for k in ["pre","test1","test2"]:
        sub = panel[panel["fold_bucket"] == k]
        meta[f"fold_{k}"] = {"rows": int(len(sub)), "games": int(sub["gid"].nunique()),
                             "dates": int(sub["pt_date"].nunique())}
    # test-row counts per registered look x fold
    lt = panel[(panel["pt_date"] >= "2026-12-19")]
    meta["test_rows_total"] = int(len(lt))
    meta["look_test_counts"] = {
        "look1_disp_ge2": {"n": int(lt["disp"].notna().sum()) if False else int((lt["disp"].notna()).sum()), "games": int(lt.loc[lt["disp"].notna(),"gid"].nunique())},
        "look2_breadth_all": {"n": int(len(lt)), "games": int(lt["gid"].nunique())},
        "look3_drift_samepoint": {"n": int(lt["prob_drift"].notna().sum()), "games": int(lt.loc[lt["prob_drift"].notna(),"gid"].nunique())},
    }
    meta["leak_reference_corr_with_y"] = {
        c: float(panel[c].corr(panel["y"])) for c in ["p_raw","disp","nbooks","prob_drift","line_move"]
    }
    json.dump(meta, open(ROUND / "extract_meta.json", "w"), indent=2, default=float)
    print(json.dumps(meta, indent=2, default=float))


if __name__ == "__main__":
    main()
