#!/usr/bin/env python3
"""Round 585 metadata-only preflight: 2026-27 sharp bookmaker tape's college
(NCAAB + NCAAF) main-line player props (close only).

NO outcome join and NO outcome-conditioned statistic is computed here. Only
schema, row/event/player/point/book counts, factor distributions, date buckets
and outcome-source coverage (files, dates, team-name match rates) are printed.
Writes preflight_585.json only.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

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


def imp(p):
    p = pd.to_numeric(p, errors="coerce")
    return np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", " ").replace("'", "").replace("-", " ")
    return re.sub(r"\s+", " ", s).strip()


def main():
    dataset = ds.dataset(TAPE, format="parquet")
    flt = (ds.field("sport").isin(["ncaab", "ncaaf"])) & (ds.field("kind") == "close") & \
          (ds.field("market").isin(MAIN))
    a = dataset.to_table(filter=flt, columns=[
        "sport", "kind", "snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
        "bookmaker", "market", "outcome", "player", "point", "price"]).to_pandas()
    meta = {}
    meta["tape_rows_college_main_close"] = int(len(a))
    meta["rows_by_sport_market"] = {f"{k[0]}|{k[1]}": int(v) for k, v in a.groupby(["sport", "market"]).size().items()}
    meta["outcomes"] = sorted(a["outcome"].dropna().unique().tolist())
    meta["books"] = sorted(a["bookmaker"].dropna().unique().tolist())
    meta["n_books"] = int(a["bookmaker"].nunique())
    meta["events_by_sport"] = {k: int(v) for k, v in a.groupby("sport")["event_id"].nunique().items()}
    meta["events"] = int(a["event_id"].nunique())

    a["imp"] = imp(a["price"])
    n_bad = int((~np.isfinite(a["imp"]) | (a["imp"] <= 0) | (a["imp"] >= 1)).sum())
    meta["bad_implied_rows"] = n_bad
    a = a[np.isfinite(a["imp"]) & (a["imp"] > 0) & (a["imp"] < 1)].copy()
    meta["tape_rows_valid_implied"] = int(len(a))
    a["pt_date"] = (pd.to_datetime(a["commence_time"], utc=True)
                    .dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d"))

    piv = a.pivot_table(index=["event_id", "sport", "player", "market", "point", "bookmaker"],
                        columns="outcome", values="imp", aggfunc="mean").reset_index()
    meta["book_pair_rows_all"] = int(len(piv))
    pair = piv.dropna(subset=["Over", "Under"]).copy()
    pair["p_over"] = pair["Over"] / (pair["Over"] + pair["Under"])
    meta["book_pair_rows_two_sided"] = int(len(pair))

    # modal main line per (event, player, market)
    g = pair.groupby(["event_id", "player", "market", "point"]).agg(
        nbooks=("bookmaker", "nunique"), nrows=("bookmaker", "size")).reset_index()
    g = g.sort_values(["event_id", "player", "market", "nbooks", "nrows", "point"],
                      ascending=[True, True, True, False, False, True])
    modal = g.groupby(["event_id", "player", "market"]).head(1).copy()
    meta["modal_rows"] = int(len(modal))
    meta["modal_events"] = int(modal["event_id"].nunique())
    meta["modal_players_by_market"] = {k: int(v) for k, v in modal.groupby("market")["player"].nunique().items()}
    meta["modal_rows_by_market"] = {k: int(v) for k, v in modal.groupby("market").size().items()}
    meta["modal_events_by_market"] = {k: int(v) for k, v in modal.groupby("market")["event_id"].nunique().items()}
    meta["modal_integer_point_rows"] = int((np.abs(modal["point"] - np.round(modal["point"])) < 1e-9).sum())
    meta["modal_integer_share"] = float((np.abs(modal["point"] - np.round(modal["point"])) < 1e-9).mean())
    meta["modal_integer_by_market"] = {
        k: int((np.abs(v["point"] - np.round(v["point"])) < 1e-9).sum())
        for k, v in modal.groupby("market")}
    # ties on modal point across books (how many modal rows have >1 candidate point with same top nbooks)
    top_n = g.groupby(["event_id", "player", "market"])["nbooks"].transform("max")
    tie = g[g["nbooks"] == top_n].groupby(["event_id", "player", "market"]).size()
    meta["modal_point_tie_groups"] = int((tie > 1).sum())

    cm = modal.merge(pair, on=["event_id", "player", "market", "point"], how="left")
    agg = cm.groupby(["event_id", "sport", "player", "market", "point"]).agg(
        p_raw=("p_over", "median"),
        disp=("p_over", lambda x: float(np.std(x, ddof=1)) if len(x) >= 2 else np.nan),
        nbooks=("bookmaker", "nunique")).reset_index()
    agg["logit"] = np.log(agg["p_raw"].clip(1e-6, 1 - 1e-6) / (1 - agg["p_raw"].clip(1e-6, 1 - 1e-6)))
    agg["logit_sq"] = agg["logit"] ** 2

    meta["factor_distributions"] = {}
    for col in ["p_raw", "disp", "nbooks", "point", "logit_sq"]:
        x = agg[col].astype(float)
        meta["factor_distributions"][col] = {
            "nonmissing": int(x.notna().sum()),
            "mean": float(x.mean()), "sd": float(x.std(ddof=1)) if x.notna().sum() > 1 else None,
            "min": float(x.min()), "median": float(x.median()), "max": float(x.max()),
        }
    meta["disp_nonmissing_rows"] = int(agg["disp"].notna().sum())
    meta["disp_nonmissing_events"] = int(agg.loc[agg["disp"].notna(), "event_id"].nunique())
    meta["nbooks_dist"] = {str(int(k)): int(v) for k, v in agg["nbooks"].value_counts().sort_index().items()}
    meta["p_raw_exactly_0p5_rows"] = int((agg["p_raw"] == 0.5).sum())
    meta["factor_by_market"] = {}
    for m, sub in agg.groupby("market"):
        meta["factor_by_market"][m] = {
            "rows": int(len(sub)), "events": int(sub["event_id"].nunique()),
            "p_raw_mean": float(sub["p_raw"].mean()), "p_raw_sd": float(sub["p_raw"].std(ddof=1)),
            "disp_nonmissing": int(sub["disp"].notna().sum()),
            "disp_mean": float(sub["disp"].mean()),
            "nbooks_mean": float(sub["nbooks"].mean()),
            "integer_rows": int((np.abs(sub["point"] - np.round(sub["point"])) < 1e-9).sum()),
            "point_min": float(sub["point"].min()), "point_max": float(sub["point"].max()),
        }

    ev = agg[["event_id", "sport"]].drop_duplicates().merge(
        a.groupby("event_id").agg(commence=("commence_time", "first"), home=("home_team", "first"),
                                  away=("away_team", "first")).reset_index(), on="event_id", how="left")
    ev["pt_date"] = (pd.to_datetime(ev["commence"], utc=True)
                     .dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d"))
    meta["events_by_pt_date_sport"] = {
        f"{k[1]}|{k[0]}": int(v) for k, v in ev.groupby(["pt_date", "sport"])["event_id"].nunique().items()}
    meta["rows_by_pt_date_sport"] = {
        f"{k[1]}|{k[0]}": int(v) for k, v in agg.merge(ev[["event_id", "pt_date"]], on="event_id")
        .groupby(["pt_date", "sport"]).size().items()}

    # ---- outcome-source coverage metadata only (no stat values, no y) ----
    import duckdb
    con = duckdb.connect()
    con.execute("SET memory_limit='150MB'; SET threads=1;")
    box_dates = con.execute(
        "SELECT game_date, count(*) n, count(distinct game_id) g FROM read_parquet(?) "
        "WHERE game_date BETWEEN DATE '2026-12-14' AND DATE '2026-12-25' GROUP BY 1 ORDER BY 1",
        [str(CBB_BOX)]).fetchall()
    meta["cbb_box_coverage"] = {
        "date_min": str(con.execute("SELECT min(game_date) FROM read_parquet(?)", [str(CBB_BOX)]).fetchone()[0]),
        "date_max": str(con.execute("SELECT max(game_date) FROM read_parquet(?)", [str(CBB_BOX)]).fetchone()[0]),
        "rows": int(con.execute("SELECT count(*) FROM read_parquet(?)", [str(CBB_BOX)]).fetchone()[0]),
        "dec14_25": [{"date": str(d), "rows": int(n), "games": int(g)} for d, n, g in box_dates],
    }
    cbg = con.execute(
        "SELECT game_id, game_day, home_display, away_display, start_utc, final, state "
        "FROM read_parquet(?) WHERE game_day BETWEEN '2026-12-14' AND '2026-12-25'",
        [str(CBB_GAMES)]).fetchdf()
    meta["cbb_games_coverage"] = {
        "games_dec14_25": int(len(cbg)),
        "dates": {str(k): int(v) for k, v in cbg.groupby("game_day").size().items()},
        "all_final_col": bool(cbg["final"].notna().all()),
    }
    # NCAAB team-name matching (metadata: team names only)
    nev = ev[ev["sport"] == "ncaab"].copy()
    cbg["hkn"] = cbg["home_display"].map(norm)
    cbg["akn"] = cbg["away_display"].map(norm)
    matched, unmatched, multi = 0, 0, 0
    for r in nev.itertuples():
        mm = cbg[(cbg["hkn"] == norm(r.home)) & (cbg["akn"] == norm(r.away))]
        if len(mm) == 0:
            unmatched += 1
        else:
            matched += 1
            if len(mm) > 1:
                multi += 1
    meta["ncaab_event_team_match"] = {"events": int(len(nev)), "matched": matched,
                                      "unmatched": unmatched, "multi_game": multi}

    # NCAAF metadata: 25 games.jsonl Dec 14-27 and summary presence + team match
    cfb_games = []
    for line in open(CFB_GAMES):
        d = json.loads(line)
        if "2026-12-14" <= d.get("date", "") <= "2026-12-27":
            cfb_games.append(d)
    meta["cfb_games_coverage"] = {
        "games_dec14_27": int(len(cfb_games)),
        "completed": int(sum(1 for d in cfb_games if d.get("completed"))),
        "summaries_present": int(sum(1 for d in cfb_games if (CFB_SUMMARY / f"{d['event']}.json").exists())),
    }
    # summary team display names (metadata only)
    cfb_teams = []
    for d in cfb_games:
        p = CFB_SUMMARY / f"{d['event']}.json"
        if not p.exists():
            continue
        s = json.load(open(p))
        comp = s.get("header", {}).get("competitions", [{}])[0]
        names = {}
        for c in comp.get("competitors", []):
            names[c.get("homeAway")] = c.get("team", {}).get("displayName")
        cats = []
        for t in s.get("boxscore", {}).get("players", []):
            for st in t.get("statistics", []):
                cats.append(st.get("name"))
        cfb_teams.append({"event": d["event"], "date": d.get("date"),
                          "home": names.get("home"), "away": names.get("away"),
                          "has_passing": "passing" in cats, "has_rushing": "rushing" in cats,
                          "has_receiving": "receiving" in cats})
    ncaaf_ev = ev[ev["sport"] == "ncaaf"].copy()
    m2, u2, multi2 = 0, 0, 0
    for r in ncaaf_ev.itertuples():
        mm = [x for x in cfb_teams
              if x["home"] and x["away"] and norm(x["home"]) == norm(r.home) and norm(x["away"]) == norm(r.away)]
        if len(mm) == 0:
            u2 += 1
        else:
            m2 += 1
            if len(mm) > 1:
                multi2 += 1
    meta["ncaaf_event_team_match"] = {"events": int(len(ncaaf_ev)), "matched": m2,
                                      "unmatched": u2, "multi_game": multi2}
    meta["cfb_summary_stat_categories_ok"] = int(sum(
        1 for x in cfb_teams if x["has_passing"] and x["has_rushing"] and x["has_receiving"]))

    (ROUND / "preflight_585.json").write_text(json.dumps(meta, indent=2, default=str))
    print(json.dumps(meta, indent=2, default=str))


if __name__ == "__main__":
    main()
