#!/usr/bin/env python3
"""Round 585: light read-only extraction of the 2026-27 sharp bookmaker tape's
college (NCAAB + NCAAF) main-line player props (close modal line, two-sided
devig Over probability, cross-book dispersion, book breadth) joined to college
player outcomes (data/cbb/player_box_2027.parquet and data/raw/cfb/summary).

Writes only research/model_continuous/round_585/college_main_props_panel_585.csv
and extract_meta.json. No model fit, no bootstrap (CoS-108)."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pyarrow.dataset as ds

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
TAPE = ROOT / "research/runpod_gpu/batch14_build/data/sharp_event_odds.parquet"
CBB_BOX = ROOT / "data/cbb/player_box_2027.parquet"
CBB_GAMES = ROOT / "data/cbb/games.parquet"
CFB_GAMES = ROOT / "data/raw/cfb/games.jsonl"
CFB_SUMMARY = ROOT / "data/raw/cfb/summary"

NCAAF_MARKETS = ["player_pass_yds", "player_reception_yds", "player_rush_yds"]
NCAAB_MARKETS = ["player_points", "player_rebounds", "player_assists"]
MAIN = NCAAF_MARKETS + NCAAB_MARKETS
NCAAB_COL = {"player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists"}
NCAAF_CAT = {"player_pass_yds": "passing", "player_reception_yds": "receiving", "player_rush_yds": "rushing"}
SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}
ALIAS = {"st": "state", "mt": "mount", "miss": "mississippi", "app": "appalachian", "chi": "chicago"}


def imp(p):
    p = pd.to_numeric(p, errors="coerce")
    return np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace("'", "").replace("&", " and ")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def toks(s: str):
    t = norm(s).split()
    out = []
    for i, x in enumerate(t):
        if x == "st" and i > 0:
            x = "state"
        elif x == "mt":
            x = "mount"
        elif x in ALIAS:
            x = ALIAS[x]
        out.append(x)
    return out


def team_match(a: str, b: str) -> float:
    ta, tb = toks(a), toks(b)
    if not ta or not tb:
        return 0.0
    sa, sb = set(ta), set(tb)
    jac = len(sa & sb) / len(sa | sb)
    f1, f2 = ta[0], tb[0]
    if f1 == f2 or (len(f1) >= 3 and f2.startswith(f1)) or (len(f2) >= 3 and f1.startswith(f2)):
        jac += 0.15
    return jac


def name_key(s: str):
    p = [x for x in norm(s).split() if x not in SUFFIXES]
    return (p[0], p[-1]) if len(p) >= 2 else (p[0] if p else "", "")


def name_match(a: str, b: str) -> bool:
    (f1, l1), (f2, l2) = name_key(a), name_key(b)
    if l1 != l2 or l1 == "":
        return False
    if f1 == f2:
        return True
    return (len(f1) >= 3 and f2.startswith(f1)) or (len(f2) >= 3 and f1.startswith(f2))


def pt_date_of(utc_str: str) -> str:
    return pd.to_datetime(utc_str, utc=True).tz_convert("America/Los_Angeles").strftime("%Y-%m-%d")


def main():
    dataset = ds.dataset(TAPE, format="parquet")
    flt = (ds.field("sport").isin(["ncaab", "ncaaf"])) & (ds.field("kind") == "close") & \
          (ds.field("market").isin(MAIN))
    a = dataset.to_table(filter=flt, columns=[
        "sport", "kind", "snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
        "bookmaker", "market", "outcome", "player", "point", "price"]).to_pandas()
    n_raw = int(len(a))
    a["imp"] = imp(a["price"])
    n_bad = int((~np.isfinite(a["imp"]) | (a["imp"] <= 0) | (a["imp"] >= 1)).sum())
    a = a[np.isfinite(a["imp"]) & (a["imp"] > 0) & (a["imp"] < 1)].copy()
    a["pt_date"] = (pd.to_datetime(a["commence_time"], utc=True)
                    .dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d"))

    piv = a.pivot_table(index=["event_id", "sport", "player", "market", "point", "bookmaker"],
                        columns="outcome", values="imp", aggfunc="mean").reset_index()
    pair = piv.dropna(subset=["Over", "Under"]).copy()
    pair["p_over"] = pair["Over"] / (pair["Over"] + pair["Under"])

    g = pair.groupby(["event_id", "player", "market", "point"]).agg(
        nbooks=("bookmaker", "nunique"), nrows=("bookmaker", "size")).reset_index()
    g = g.sort_values(["event_id", "player", "market", "nbooks", "nrows", "point"],
                      ascending=[True, True, True, False, False, True])
    modal = g.groupby(["event_id", "player", "market"]).head(1).copy()

    cm = modal.merge(pair, on=["event_id", "player", "market", "point"], how="left")
    agg = cm.groupby(["event_id", "sport", "player", "market", "point"]).agg(
        p_raw=("p_over", "median"),
        disp=("p_over", lambda x: float(np.std(x, ddof=1)) if len(x) >= 2 else np.nan),
        nbooks=("bookmaker", "nunique")).reset_index()

    ev = agg[["event_id", "sport"]].drop_duplicates().merge(
        a.groupby("event_id").agg(commence=("commence_time", "first"), home=("home_team", "first"),
                                  away=("away_team", "first")).reset_index(), on="event_id", how="left")
    ev["pt_date"] = (pd.to_datetime(ev["commence"], utc=True)
                     .dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d"))

    con = duckdb.connect()
    con.execute("SET memory_limit='200MB'; SET threads=1;")
    cbg = con.execute(
        "SELECT game_id, game_day, home_display, away_display FROM read_parquet(?) "
        "WHERE game_day BETWEEN '2026-12-14' AND '2026-12-25'", [str(CBB_GAMES)]).fetchdf()
    cbg["hkn"] = cbg["home_display"].map(norm)
    cbg["akn"] = cbg["away_display"].map(norm)
    cbg["d"] = pd.to_datetime(cbg["game_day"])

    maps = []
    unmatched = multi = 0
    for r in ev[ev["sport"] == "ncaab"].itertuples():
        cand = cbg[(cbg["d"] - pd.to_datetime(r.pt_date)).abs() <= pd.Timedelta(days=1)]
        best = []
        for x in cand.itertuples():
            s1 = team_match(r.home, x.home_display) + team_match(r.away, x.away_display)
            s2 = team_match(r.home, x.away_display) + team_match(r.away, x.home_display)
            best.append((max(s1, s2), str(x.game_id)))
        best.sort(reverse=True)
        if not best or best[0][0] < 1.5 or (len(best) > 1 and best[1][0] >= best[0][0] - 0.25):
            unmatched += 1
            maps.append((r.event_id, None))
        else:
            if len(best) > 1 and best[1][0] > best[0][0]:
                multi += 1
            maps.append((r.event_id, best[0][1]))
    ncaab_map = pd.DataFrame(maps, columns=["event_id", "game_id"])

    # NCAAF metadata + games
    cfb_games = [json.loads(l) for l in open(CFB_GAMES)
                 if "2026-12-14" <= json.loads(l).get("date", "") <= "2026-12-27"]
    cfb_meta = []
    for d in cfb_games:
        p = CFB_SUMMARY / f"{d['event']}.json"
        if not p.exists():
            continue
        s = json.load(open(p))
        comp = s.get("header", {}).get("competitions", [{}])[0]
        names = {c.get("homeAway"): c.get("team", {}).get("displayName") for c in comp.get("competitors", [])}
        cfb_meta.append({"game_id": str(d["event"]), "home": names.get("home"), "away": names.get("away"),
                         "pt_date": pt_date_of(comp.get("date") or d.get("kickoff")), "path": p})
    cf = pd.DataFrame(cfb_meta)
    maps2 = []
    unmatched2 = multi2 = 0
    for r in ev[ev["sport"] == "ncaaf"].itertuples():
        cand = cf[(pd.to_datetime(cf["pt_date"]) - pd.to_datetime(r.pt_date)).abs() <= pd.Timedelta(days=1)]
        best = []
        for x in cand.itertuples():
            s1 = team_match(r.home, x.home) + team_match(r.away, x.away)
            s2 = team_match(r.home, x.away) + team_match(r.away, x.home)
            best.append((max(s1, s2), str(x.game_id)))
        best.sort(reverse=True)
        if not best or best[0][0] < 1.5 or (len(best) > 1 and best[1][0] >= best[0][0] - 0.25):
            unmatched2 += 1
            maps2.append((r.event_id, None))
        else:
            if len(best) > 1 and best[1][0] > best[0][0]:
                multi2 += 1
            maps2.append((r.event_id, best[0][1]))
    ncaaf_map = pd.DataFrame(maps2, columns=["event_id", "game_id"])
    mp = pd.concat([ncaab_map, ncaaf_map], ignore_index=True)
    agg = agg.merge(mp, on="event_id", how="left").merge(
        ev[["event_id", "pt_date", "home", "away", "commence"]], on="event_id", how="left")

    # NCAAB box outcomes
    gids = [str(x) for x in agg.loc[agg["sport"] == "ncaab", "game_id"].dropna().unique()]
    box_grp = {}
    if gids:
        q = ("SELECT game_id, athlete_display_name, points, rebounds, assists, minutes, did_not_play "
             "FROM read_parquet(?) WHERE CAST(game_id AS VARCHAR) IN (" + ",".join(["?"] * len(gids)) + ")")
        bx = con.execute(q, [str(CBB_BOX)] + gids).fetchdf()
        bx["game_id"] = bx["game_id"].astype(str)
        for gid, grp in bx.groupby("game_id"):
            box_grp[gid] = grp

    # NCAAF summary outcomes
    path_of = {str(x.game_id): Path(x.path) for x in cf.itertuples()}
    cfb_grp = {}
    for gid in agg.loc[agg["sport"] == "ncaaf", "game_id"].dropna().unique():
        gid = str(gid)
        p = path_of.get(gid)
        if p is None or not p.exists():
            continue
        s = json.load(open(p))
        cat_rows = {"passing": [], "rushing": [], "receiving": []}
        for t in s.get("boxscore", {}).get("players", []):
            for st in t.get("statistics", []):
                nm = st.get("name")
                if nm in cat_rows:
                    labels = st.get("labels") or []
                    idx = labels.index("YDS") if "YDS" in labels else 1
                    for ath in st.get("athletes", []):
                        disp = (ath.get("athlete") or {}).get("displayName")
                        sts = ath.get("stats") or []
                        if disp is not None and len(sts) > idx:
                            cat_rows[nm].append((disp, sts[idx]))
        cfb_grp[gid] = cat_rows

    rows = []
    excl = {}
    src_counts = {}
    for rec in agg.to_dict("records"):
        exc = ""
        val = None
        src = ""
        gid = rec.get("game_id")
        if gid is None or (isinstance(gid, float) and np.isnan(gid)):
            exc = "no_game"
        elif rec["sport"] == "ncaab":
            grp = box_grp.get(str(gid))
            if grp is None or len(grp) == 0:
                exc = "no_box"
            else:
                hits = grp[[name_match(rec["player"], nm) for nm in grp["athlete_display_name"]]]
                if len(hits) == 0:
                    exc = "player_absent"
                elif len(hits) > 1:
                    exc = "ambiguous_name"
                else:
                    h = hits.iloc[0]
                    if bool(h["did_not_play"]) or pd.isna(h["minutes"]) or float(h["minutes"]) == 0.0:
                        exc = "dnp_or_empty_stats"
                    else:
                        col = NCAAB_COL[rec["market"]]
                        v = h[col]
                        if pd.isna(v):
                            exc = "stat_missing"
                        else:
                            val = float(v)
                            src = "cbb_box_2027"
        else:
            cats = cfb_grp.get(str(gid))
            if cats is None:
                exc = "no_box"
            else:
                cat = NCAAF_CAT[rec["market"]]
                lst = cats.get(cat, [])
                hits = [(nm, y) for nm, y in lst if name_match(rec["player"], nm)]
                if len(hits) == 0:
                    exc = "player_absent"
                elif len(hits) > 1:
                    exc = "ambiguous_name"
                else:
                    raw = hits[0][1]
                    try:
                        val = float(raw)
                        src = "cfb_summary"
                    except (TypeError, ValueError):
                        exc = "stat_missing"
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

    panel = pd.DataFrame(rows)
    panel["sport_market"] = panel["sport"] + "|" + panel["market"]
    for c in ("p_raw", "disp", "nbooks", "point", "actual", "y", "commence"):
        if c in panel.columns:
            panel[c] = pd.to_numeric(panel[c], errors="coerce")

    def fold_of(d):
        if d <= "2026-12-18":
            return "train1"
        if d <= "2026-12-21":
            return "test1"
        return "test2"
    panel["fold_bucket"] = panel["pt_date"].map(fold_of)
    settled = panel[panel["exclude"] == ""].copy()

    out_cols = ["event_id", "sport", "game_id", "pt_date", "fold_bucket", "player", "market",
                "point", "p_raw", "disp", "nbooks", "actual", "y", "exclude", "stat_src",
                "home", "away", "commence"]
    settled[out_cols].to_csv(ROUND / "college_main_props_panel_585.csv", index=False)

    pg = settled.copy()
    pg["_logit"] = np.log(pg.p_raw / (1 - pg.p_raw))
    pg["_logit2"] = pg["_logit"] ** 2
    meta = {
        "tape_rows_college_main_close": int(n_raw),
        "tape_rows_valid_implied": int(len(a)),
        "bad_implied_rows": int(n_bad),
        "book_pair_rows_all": int(len(piv)),
        "book_pair_rows_two_sided": int(len(pair)),
        "modal_rows_all": int(len(panel)),
        "modal_events_all": int(panel["event_id"].nunique()),
        "events_matched": int(panel["game_id"].notna().groupby(panel["event_id"]).any().sum()),
        "unmatched_events": int(unmatched + unmatched2),
        "multi_game_window_events": int(multi + multi2),
        "ncaab_unmatched": int(unmatched), "ncaaf_unmatched": int(unmatched2),
        "rows_after_exclusions": int(len(settled)),
        "games_after_exclusions": int(settled["game_id"].nunique()),
        "rows_by_exclusion": excl,
        "stat_src": src_counts,
        "rows_by_market": {k: int(v) for k, v in settled.groupby("market").size().items()},
        "games_by_market": {k: int(v) for k, v in settled.groupby("market")["game_id"].nunique().items()},
        "rows_by_fold_bucket": {k: int(v) for k, v in panel["fold_bucket"].value_counts().sort_index().items()},
        "settled_rows_by_fold_bucket": {k: int(v) for k, v in settled["fold_bucket"].value_counts().sort_index().items()},
        "games_by_fold_bucket_panel": {k: int(v) for k, v in panel.groupby("fold_bucket")["game_id"].nunique().sort_index().items()},
        "games_by_fold_bucket_settled": {k: int(v) for k, v in settled.groupby("fold_bucket")["game_id"].nunique().sort_index().items()},
        "rows_by_pt_date": {k: int(v) for k, v in settled["pt_date"].value_counts().sort_index().items()},
        "settled_by_sport": {k: int(v) for k, v in settled.groupby("sport").size().items()},
        "games_by_sport": {k: int(v) for k, v in settled.groupby("sport")["game_id"].nunique().items()},
        "disp_nonmissing_rows": int(settled.disp.notna().sum()),
        "disp_nonmissing_games": int(settled.loc[settled.disp.notna(), "game_id"].nunique()),
        "y_mean_by_market": {k: float(v) for k, v in settled.groupby("market")["y"].mean().items()},
        "y_mean": float(settled["y"].mean()),
        "ties": int(excl.get("tie", 0)),
        "p_raw_exactly_0p5_rows": int((settled["p_raw"] == 0.5).sum()),
        "nbooks_dist": {str(int(k)): int(v) for k, v in settled["nbooks"].value_counts().sort_index().items()},
    }
    meta["leakage_guard_corr_y"] = {
        "p_raw": float(pg.p_raw.corr(pg.y)),
        "logit_sq": float(pg["_logit2"].corr(pg.y)),
        "disp": float(pg.disp.corr(pg.y)),
        "nbooks": float(pg.nbooks.corr(pg.y)),
        "point": float(pg.point.corr(pg.y)),
        "logit_sq_vs_logit_p": float(pg["_logit2"].corr(pg["_logit"])),
    }
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2, default=str))


if __name__ == "__main__":
    main()
