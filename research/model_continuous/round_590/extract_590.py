#!/usr/bin/env python3
"""Round 590 outcome join (lean streaming version): attach final scores to the
pre-outcome odds_api_historical multi-season NBA/NFL/NHL alternate_totals
close-ladder consensus panel (2024-2025 seasons, pt_date in [2024-09-01, 2026-09-01)).

Light read-only local join (csv streaming, <100 MB RSS). Writes:
  research/model_continuous/round_590/alt_totals_panel_590.csv
  research/model_continuous/round_590/extract_meta.json
"""
from __future__ import annotations

import csv
import json
import math
from datetime import date
from pathlib import Path

import pyarrow.parquet as pq
import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
PRE = ROUND / "pre_consensus_590.csv"
NBA_GAMES = ROOT / "research/runpod_gpu/batch14_build/data/nba_games.parquet"
NHL_GAMES = ROOT / "research/runpod_gpu/batch14_build/data/nhl_games.parquet"
NFL_CSV = ROOT / "data/raw/nfl_games.csv"
WIN_START, WIN_END = "2024-09-01", "2026-09-01"

NBA_NAME2ABBR = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
    "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
    "Golden State Warriors": "GS", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM",
    "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN",
    "New Orleans Pelicans": "NO", "New York Knicks": "NY", "Oklahoma City Thunder": "OKC",
    "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX",
    "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SA",
    "Toronto Raptors": "TOR", "Utah Jazz": "UTAH", "Washington Wizards": "WSH",
}
NFL_TM = {'Arizona Cardinals': 'ARI', 'Atlanta Falcons': 'ATL', 'Baltimore Ravens': 'BAL',
          'Buffalo Bills': 'BUF', 'Carolina Panthers': 'CAR', 'Chicago Bears': 'CHI',
          'Cincinnati Bengals': 'CIN', 'Cleveland Browns': 'CLE', 'Dallas Cowboys': 'DAL',
          'Denver Broncos': 'DEN', 'Detroit Lions': 'DET', 'Green Bay Packers': 'GB',
          'Houston Texans': 'HOU', 'Indianapolis Colts': 'IND', 'Jacksonville Jaguars': 'JAX',
          'Kansas City Chiefs': 'KC', 'Las Vegas Raiders': 'LV', 'Los Angeles Chargers': 'LAC',
          'Los Angeles Rams': 'LA', 'Miami Dolphins': 'MIA', 'Minnesota Vikings': 'MIN',
          'New England Patriots': 'NE', 'New Orleans Saints': 'NO', 'New York Giants': 'NYG',
          'New York Jets': 'NYJ', 'Philadelphia Eagles': 'PHI', 'Pittsburgh Steelers': 'PIT',
          'Seattle Seahawks': 'SEA', 'San Francisco 49ers': 'SF', 'Tampa Bay Buccaneers': 'TB',
          'Tennessee Titans': 'TEN', 'Washington Commanders': 'WAS'}
NHL_TM = {'Anaheim Ducks': 'ANA', 'Boston Bruins': 'BOS', 'Buffalo Sabres': 'BUF',
          'Calgary Flames': 'CGY', 'Carolina Hurricanes': 'CAR', 'Chicago Blackhawks': 'CHI',
          'Colorado Avalanche': 'COL', 'Columbus Blue Jackets': 'CBJ', 'Dallas Stars': 'DAL',
          'Detroit Red Wings': 'DET', 'Edmonton Oilers': 'EDM', 'Florida Panthers': 'FLA',
          'Los Angeles Kings': 'LAK', 'Minnesota Wild': 'MIN', 'Montréal Canadiens': 'MTL',
          'Nashville Predators': 'NSH', 'New Jersey Devils': 'NJD', 'New York Islanders': 'NYI',
          'New York Rangers': 'NYR', 'Ottawa Senators': 'OTT', 'Philadelphia Flyers': 'PHI',
          'Pittsburgh Penguins': 'PIT', 'San Jose Sharks': 'SJS', 'Seattle Kraken': 'SEA',
          'St Louis Blues': 'STL', 'Tampa Bay Lightning': 'TBL', 'Toronto Maple Leafs': 'TOR',
          'Utah Mammoth': 'UTA', 'Utah Hockey Club': 'UTA', 'Vancouver Canucks': 'VAN',
          'Vegas Golden Knights': 'VGK', 'Washington Capitals': 'WSH', 'Winnipeg Jets': 'WPG'}
TEAM_MAP = {"nba": NBA_NAME2ABBR, "nfl": NFL_TM, "nhl": NHL_TM}


def ordinal(s):
    return date.fromisoformat(str(s)[:10]).toordinal()


def load_sources():
    out = {}
    ng = pq.read_table(NBA_GAMES, columns=["gid", "date", "home", "away", "home_score", "away_score"]).to_pandas()
    ng = ng[ng.date.notna() & ng.away_score.notna() & ng.home_score.notna()].copy()
    rows = []
    for r in ng.itertuples(index=False):
        dd = str(r.date)[:10]
        if WIN_START <= dd < WIN_END:
            rows.append((str(r.gid), dd, r.home, r.away, float(r.home_score), float(r.away_score), "nba_games_parquet"))
    out["nba"] = rows

    nh = pq.read_table(NHL_GAMES, columns=["gid", "date", "home", "away", "home_score", "away_score"]).to_pandas()
    nh = nh[nh.date.notna() & nh.away_score.notna() & nh.home_score.notna()].copy()
    rows = []
    for r in nh.itertuples(index=False):
        dd = str(r.date)[:10]
        if WIN_START <= dd < WIN_END:
            rows.append((str(r.gid), dd, r.home, r.away, float(r.home_score), float(r.away_score), "nhl_games_parquet"))
    out["nhl"] = rows

    nf = pd.read_csv(NFL_CSV, usecols=["game_id", "season", "gameday", "away_team", "away_score", "home_team", "home_score"])
    nf = nf[nf.season.isin([2024, 2025]) & nf.away_score.notna() & nf.home_score.notna()].copy()
    rows = []
    for r in nf.itertuples(index=False):
        dd = str(r.gameday)[:10]
        rows.append((str(r.game_id), dd, r.home_team, r.away_team, float(r.home_score), float(r.away_score), "nfl_games_csv"))
    out["nfl"] = rows
    return out


def dedupe_games(rows):
    """Dedupe by gid; conflicting score pairs for same gid are excluded."""
    by_gid = {}
    conflicts = []
    for gid, dd, h, a, hs, as_, src in rows:
        by_gid.setdefault(gid, []).append((dd, h, a, hs, as_, src))
    games = []
    for gid, lst in by_gid.items():
        pairs = {(x[3], x[4]) for x in lst}
        if len(pairs) > 1:
            conflicts.append(gid)
            continue
        x = sorted(lst, key=lambda t: (t[0], t[5]))[0]
        games.append((gid, ordinal(x[0]), x[0], x[1], x[2], x[3], x[4], x[5]))
    by_pair = {}
    for g in games:
        by_pair.setdefault((g[3], g[4]), []).append(g)
    return by_pair, conflicts


def desc_from_list(vals):
    v = sorted(x for x in vals if x is not None and math.isfinite(x))
    n = len(v)
    if n == 0:
        return {"n": 0}
    mean = sum(v) / n
    var = sum((x - mean) ** 2 for x in v) / n
    return {"n": n, "mean": mean, "sd": math.sqrt(var), "min": v[0],
            "median": v[n // 2] if n % 2 else 0.5 * (v[n // 2 - 1] + v[n // 2]),
            "max": v[-1]}


def main():
    src = load_sources()
    by_pair = {}
    conflict_counts = {}
    for sp, rows in src.items():
        bp, conf = dedupe_games(rows)
        by_pair[sp] = bp
        conflict_counts[sp] = len(conf)

    meta = {
        "pre_rows": 0, "sources": {sp: {"src_rows": len(rows), "src_games": len({r[0] for r in rows}),
                                        "conflict_gids": conflict_counts[sp]} for sp, rows in src.items()},
        "outcome_match": {}, "push_rows_total": 0,
    }
    unmatched = {sp: [] for sp in ("nba", "nfl", "nhl")}
    unmatched_n = {sp: 0 for sp in ("nba", "nfl", "nhl")}
    multi_n = {sp: 0 for sp in ("nba", "nfl", "nhl")}
    event_match_cache = {}
    event_stats = {sp: {"events": set(), "matched_events": set()} for sp in ("nba", "nfl", "nhl")}

    cols = ["sport", "event_id", "commence_time", "home_team", "away_team", "pt_date",
            "rung", "p_raw", "nbooks", "disp", "overround_mean", "ladder_len",
            "ladder_curv", "logit_sq", "gid", "match_date", "match_src", "hs", "as_", "y"]
    # accumulators
    rows_by_sport = {"nba": 0, "nfl": 0, "nhl": 0}
    events_by_sport = {"nba": set(), "nfl": set(), "nhl": set()}
    y_ones = 0
    y_sum = {"nba": 0.0, "nfl": 0.0, "nhl": 0.0}
    y_n = {"nba": 0, "nfl": 0, "nhl": 0}
    push_by_sport = {"nba": 0, "nfl": 0, "nhl": 0}
    fold = {"train1": [0, 0], "test1": [0, 0], "train2": [0, 0], "test2": [0, 0]}  # rows, event keys set later
    fold_events = {k: set() for k in fold}
    nonmissing = {"disp": 0, "disp_test": 0, "ladder_curv": 0}
    nbooks_dist = {}
    store = {c: [] for c in ("p_raw", "rung", "disp", "overround_mean", "logit_sq", "nbooks", "ladder_len")}
    # correlation accumulators (sum, sumsq, sumy, sumxy, n) per factor per group
    guard_keys = [f"pooled:{c}" for c in ("logit_sq", "disp", "overround_mean")]
    guard_keys += [f"{sp}:{c}" for sp in ("nba", "nfl", "nhl") for c in ("logit_sq", "disp", "overround_mean")]
    gacc = {k: [0, 0.0, 0.0, 0.0, 0.0] for k in guard_keys}  # n, sx, sxx, sy, sxy
    brier_sum = 0.0

    with open(PRE, newline="") as fin, open(ROUND / "alt_totals_panel_590.csv", "w", newline="") as fout:
        rd = csv.DictReader(fin)
        wr = csv.writer(fout)
        wr.writerow(cols)
        for row in rd:
            meta["pre_rows"] += 1
            sp = row["sport"]
            eid = row["event_id"]
            event_stats[sp]["events"].add(eid)
            key = (sp, eid)
            if key not in event_match_cache:
                hk = TEAM_MAP[sp].get(row["home_team"])
                ak = TEAM_MAP[sp].get(row["away_team"])
                mres = None
                if hk is not None and ak is not None:
                    cand = by_pair[sp].get((hk, ak))
                    if cand:
                        pt_o = ordinal(row["pt_date"])
                        ut_o = ordinal(row["commence_time"][:10])
                        pool = []
                        for g in cand:
                            dpt = abs(g[1] - pt_o)
                            dut = abs(g[1] - ut_o)
                            dmin = min(dpt, dut)
                            if dmin <= 1:
                                pool.append((dmin, dpt, dut, g))
                        if pool:
                            if len(pool) > 1:
                                multi_n[sp] += 1
                            pool.sort(key=lambda t: (t[0], t[1], t[2], t[3][2], t[3][0]))
                            b = pool[0][3]
                            mres = (b[0], b[2], b[7], b[5], b[6], pool[0][0], len(pool))
                if mres is None:
                    unmatched_n[sp] += 1
                    if len(unmatched[sp]) < 10:
                        unmatched[sp].append({"event_id": eid, "pt_date": row["pt_date"],
                                              "home": row["home_team"], "away": row["away_team"]})
                else:
                    event_stats[sp]["matched_events"].add(eid)
                event_match_cache[key] = mres
            mres = event_match_cache[key]
            if mres is None:
                continue
            gid, mdate, msrc, hs, as_, dmin, nwin = mres
            rung = float(row["rung"])
            p_raw = float(row["p_raw"])
            if not (math.isfinite(p_raw) and 0.0 < p_raw < 1.0):
                continue
            total = hs + as_
            if total == rung:
                meta["push_rows_total"] += 1
                push_by_sport[sp] += 1
                continue
            y = 1.0 if total > rung else 0.0
            disp_raw = row["disp"]
            disp = float(disp_raw) if disp_raw not in ("", "nan", "NaN") else None
            if disp is not None and not math.isfinite(disp):
                disp = None
            overround = float(row["overround_mean"])
            logit_sq = float(row["logit_sq"])
            nb = float(row["nbooks"])
            llen = row["ladder_len"]
            lcurv = row["ladder_curv"]
            wr.writerow([sp, eid, row["commence_time"], row["home_team"], row["away_team"],
                         row["pt_date"], rung, p_raw, row["nbooks"], "" if disp is None else disp,
                         overround, llen, lcurv, logit_sq, gid, mdate, msrc, hs, as_, int(y)])

            rows_by_sport[sp] += 1
            events_by_sport[sp].add(eid)
            y_ones += int(y)
            y_sum[sp] += y
            y_n[sp] += 1
            nonmissing["disp"] += int(disp is not None)
            nonmissing["ladder_curv"] += int(lcurv not in ("", "nan"))
            nbooks_dist[int(nb)] = nbooks_dist.get(int(nb), 0) + 1
            store["p_raw"].append(p_raw); store["rung"].append(rung)
            if disp is not None:
                store["disp"].append(disp)
            store["overround_mean"].append(overround); store["logit_sq"].append(logit_sq)
            store["nbooks"].append(nb)
            store["ladder_len"].append(float(llen))
            pt = row["pt_date"]
            fk = None
            if pt < "2025-09-01":
                fk = "train1"; fold["train1"][0] += 1; fold_events["train1"].add((sp, eid))
                fold["train2"][0] += 1; fold_events["train2"].add((sp, eid))
            elif pt <= "2025-12-31":
                fk = "test1"; fold["test1"][0] += 1; fold_events["test1"].add((sp, eid))
                fold["train2"][0] += 1; fold_events["train2"].add((sp, eid))
            else:
                fk = "test2"; fold["test2"][0] += 1; fold_events["test2"].add((sp, eid))
            if fk in ("test1", "test2") and disp is not None:
                nonmissing["disp_test"] += 1
            # guards
            vals = {"logit_sq": logit_sq, "disp": disp, "overround_mean": overround}
            for c, x in vals.items():
                if x is None:
                    continue
                for gk in (f"pooled:{c}", f"{sp}:{c}"):
                    a = gacc[gk]
                    a[0] += 1; a[1] += x; a[2] += x * x; a[3] += y; a[4] += x * y
            if disp is None:
                brier_sum += (p_raw - y) ** 2
            else:
                brier_sum += (p_raw - y) ** 2

    meta["outcome_match"] = {
        sp: {"events": len(event_stats[sp]["events"]),
             "matched": len(event_stats[sp]["matched_events"]),
             "unmatched": unmatched_n[sp], "unmatched_sample": unmatched[sp],
             "multi_game_windows": multi_n[sp]} for sp in ("nba", "nfl", "nhl")}
    meta["push_rows_by_sport"] = push_by_sport
    meta["panel_rows"] = sum(rows_by_sport.values())
    meta["panel_events"] = len({(sp, e) for sp in events_by_sport for e in events_by_sport[sp]})
    meta["rows_by_sport"] = rows_by_sport
    meta["events_by_sport"] = {sp: len(events_by_sport[sp]) for sp in events_by_sport}
    meta["y_ones"] = y_ones
    meta["y_mean"] = y_ones / meta["panel_rows"]
    meta["y_mean_by_sport"] = {sp: (y_sum[sp] / y_n[sp]) for sp in y_n if y_n[sp]}
    meta["folds"] = {k: {"rows": fold[k][0], "events": len(fold_events[k])} for k in fold}
    meta["nonmissing"] = nonmissing
    meta["factor_describe"] = {c: desc_from_list(v) for c, v in store.items()}
    guard = {}
    for k, a in gacc.items():
        n, sx, sxx, sy, sxy = a
        if n < 3:
            guard[k] = None
            continue
        cov = sxy / n - (sx / n) * (sy / n)
        vx = sxx / n - (sx / n) ** 2
        vy = (sy * (1 - sy / n)) / n * 0 + 0.0
        # recompute vy requires sum y^2; since y is 0/1, sum y^2 = sy
        vy = sy / n - (sy / n) ** 2
        guard[k] = cov / math.sqrt(vx * vy) if vx > 0 and vy > 0 else None
    meta["leakage_guard_corr_y"] = guard
    meta["mean_p_raw"] = sum(store["p_raw"]) / len(store["p_raw"])
    # baseline p_raw brier across matched rows = recompute mean over all rows: approximate via store? recompute exact in a second light pass not needed;
    # accumulate exact in guard-like scalar below
    meta["nbooks_dist"] = {str(k): v for k, v in sorted(nbooks_dist.items())}
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps({k: meta[k] for k in ("panel_rows", "panel_events", "rows_by_sport",
                                            "events_by_sport", "y_ones", "y_mean",
                                            "push_rows_total", "outcome_match", "folds",
                                            "nonmissing", "leakage_guard_corr_y",
                                            "mean_p_raw")}, indent=2, default=str))


if __name__ == "__main__":
    main()
