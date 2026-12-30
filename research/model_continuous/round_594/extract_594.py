#!/usr/bin/env python3
"""Round 594 outcome join: attach final scores from data/cbb/games.parquet to the
pre-outcome odds_api_historical NCAAB alternate_totals close-ladder consensus
panel (Nov-Dec 2024 window).

Light read-only local join (csv streaming). Writes:
  research/model_continuous/round_594/panel_594.csv.gz
  research/model_continuous/round_594/panel_594.csv
  research/model_continuous/round_594/extract_594_meta.json
"""
from __future__ import annotations

import csv
import json
import math
import re
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
PRE = ROUND / "pre_consensus_594.csv"
GAMES = ROOT / "data/cbb/games.parquet"
WIN_START, WIN_END = "2024-09-01", "2026-09-01"

ABBR = {
    "st": "state", "univ": "university", "intl": "international",
    "cal": "california", "csu": "cal state", "fiu": "florida international",
    "gw": "george washington", "sfsu": "san francisco state",
    "sbu": "st bonaventure", "ut": "texas", "utsa": "texas san antonio",
    "unlv": "nevada las vegas", "umbc": "maryland baltimore county",
    "uic": "illinois chicago", "siu": "southern illinois",
    "smiss": "southern mississippi", "umkc": "kansas city",
    "pitt": "pittsburgh",
}
STOP = {"at", "vs", "and", "of", "the"}


def tokens(x):
    x = str(x).lower().replace("&", " and ").replace("&amp;", " and ")
    x = x.replace("'", "").replace(".", " ").replace("-", " ")
    x = re.sub(r"[^a-z0-9 ]", " ", x)
    x = x.replace("ole miss", "mississippi")
    flat = []
    for t in x.split():
        t = ABBR.get(t, t)
        flat.extend(t.split())
    return [t for t in flat if t and t not in STOP]


def tscore(ta, tb):
    s = set(ta)
    t = set(tb)
    if not s or not t:
        return 0.0
    inter = len(s & t)
    if inter == 0:
        return 0.0
    return max(inter / min(len(s), len(t)), inter / len(s | t))


def load_games():
    g = pd.read_parquet(GAMES, columns=[
        "game_id", "season", "start_utc", "state", "final",
        "home_name", "home_display", "home_abbr", "home_score",
        "away_name", "away_display", "away_abbr", "away_score"])
    g["gid"] = g["game_id"].astype(str)
    g["gd"] = pd.to_datetime(g["start_utc"], utc=True).dt.tz_convert(
        "America/Los_Angeles").dt.strftime("%Y-%m-%d")
    allg = g.drop_duplicates("gid").set_index("gid")
    sc = g[g["season"] == 2025].copy()
    sc = sc[sc["gd"].between(WIN_START, "2026-08-31")].copy()
    sc = sc[(sc["state"] == "post") & (sc["final"] == True)]
    sc = sc[sc["home_score"].notna() & sc["away_score"].notna()].copy()
    by_date = defaultdict(list)
    for r in sc.itertuples(index=False):
        ht = [tokens(r.home_name), tokens(r.home_display)]
        at = [tokens(r.away_name), tokens(r.away_display)]
        by_date[r.gd].append((str(r.game_id), r.gd, ht, at,
                              float(r.home_score), float(r.away_score)))
    return by_date, len(sc), allg


def match_event(home_team, away_team, pt_date, utc_date, by_date):
    th = tokens(home_team)
    ta = tokens(away_team)
    d0 = date.fromisoformat(pt_date)
    cands = []
    for k in (-1, 0, 1):
        dd = (d0 + timedelta(days=k)).isoformat()
        for gid, gd, hlist, alist, hs, as_ in by_date.get(dd, []):
            sh = max(tscore(th, x) for x in hlist)
            sa = max(tscore(ta, x) for x in alist)
            so = max(tscore(th, x) for x in alist)
            sao = max(tscore(ta, x) for x in hlist)
            sc_or = min(sh, sa)
            sc_re = min(so, sao)
            if max(sc_or, sc_re) >= 0.5:
                sc = max(sc_or, sc_re)
                dpt = abs((date.fromisoformat(gd) - d0).days)
                dut = abs((date.fromisoformat(gd) - date.fromisoformat(utc_date)).days)
                cands.append((sc, min(dpt, dut), dpt, dut,
                              "oriented" if sc_or >= sc_re else "reversed",
                              gid, gd, hs, as_))
    if not cands:
        return None, 0
    cands.sort(key=lambda t: (-t[0], t[1], t[2], t[3], t[5]))
    best = cands[0]
    ties = [c for c in cands if c[0] == best[0] and c[1] == best[1]
            and c[2] == best[2] and c[3] == best[3] and c[5] != best[5]]
    if ties:
        return None, len(ties)
    return best, 0


def validate_prior(allg):
    """Re-derive stored stat_value and y for prior settled NCAAB legs using
    games.parquet scores, where the ticker team code maps directly to a games
    home_abbr/away_abbr (totals need no team code)."""
    files = [
        ("r589_dec28_residual", ROOT / "research/model_continuous/round_589/legs_dec28_qtl_ncaab_residual.csv"),
        ("r591_dec28_tracker", ROOT / "research/model_continuous/round_591/legs_dec28_qtl_ncaab_tracker.csv"),
        ("r555_dec18_23", ROOT / "research/model_continuous/round_555/legs_dec18_19_21_22_23_qtl_ncaab_nfl_residual.csv"),
    ]
    res = {}
    for name, path in files:
        d = pd.read_csv(path)
        if "sport" in d.columns:
            d = d[d["sport"].astype(str).str.upper() == "NCAAB"]
        if "exclude_reason" in d.columns:
            d = d[d["y"].notna()]
        d = d[d["y"].notna()]
        total = len(d)
        covered = 0
        covered_total = 0
        agree_sv = 0
        agree_y = 0
        mism = []
        miss_codes = 0
        miss_games = 0
        for r in d.itertuples(index=False):
            gid = str(r.game_id)
            if gid not in allg.index:
                miss_games += 1
                continue
            row = allg.loc[gid]
            if pd.isna(row["home_score"]) or pd.isna(row["away_score"]):
                miss_games += 1
                continue
            mk = str(getattr(r, "market", getattr(r, "market_type", ""))).lower()
            hs = float(row["home_score"])
            as_ = float(row["away_score"])
            if mk == "total":
                sv = hs + as_
                line = float(r.line)
                y = int(sv > line)
                ok = True
            else:
                code = re.sub(r"\d+$", "", str(r.ticker).split("-")[-1])
                hab = str(row["home_abbr"])
                aab = str(row["away_abbr"])
                if code not in (hab, aab):
                    miss_codes += 1
                    continue
                team = as_ if code == aab else hs
                opp = hs if code == aab else as_
                line = float(r.line) if pd.notna(r.line) else None
                if mk == "spread":
                    sv = team - opp
                    y = int(sv > line)
                else:
                    sv = team
                    y = int(team > opp)
                ok = True
            if not ok:
                continue
            covered += 1
            if mk == "total":
                covered_total += 1
            if abs(sv - float(r.stat_value)) < 1e-9:
                agree_sv += 1
            else:
                mism.append({"ticker": str(r.ticker), "kind": "stat_value",
                             "got": sv, "stored": float(r.stat_value)})
            if y == int(r.y):
                agree_y += 1
            else:
                mism.append({"ticker": str(r.ticker), "kind": "y",
                             "got": y, "stored": int(r.y)})
        res[name] = {
            "rows_settled": int(total), "covered": int(covered),
            "covered_totals": int(covered_total),
            "uncovered_team_code_not_direct_abbr": int(miss_codes),
            "uncovered_game_missing": int(miss_games),
            "agree_stat_value": int(agree_sv), "agree_y": int(agree_y),
            "mismatches": len(mism), "mismatch_sample": mism[:10],
        }
    return res


def desc(vals):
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
    by_date, n_src_games, allg = load_games()
    val = validate_prior(allg)
    total_mism = sum(v["mismatches"] for v in val.values())
    if total_mism:
        raise SystemExit(f"settlement mapper validation FAILED: {total_mism} mismatches: {val}")

    cols = ["event_id", "commence_time", "home_team", "away_team", "pt_date",
            "rung", "p_raw", "nbooks", "disp", "overround_mean", "ladder_len",
            "ladder_curv", "logit_sq", "gid", "match_date", "match_src", "hs", "as_", "y"]
    meta = {
        "pre_rows": 0,
        "outcome_src_games_season2025": int(n_src_games),
        "push_rows": 0,
        "events_panel": 0,
        "unmatched_events": 0,
        "ambiguous_events": 0,
        "unmatched_sample": [],
        "ambiguous_sample": [],
        "matched_events": set(),
        "rows": [],
        "fold": {"train1": [0, set()], "test1": [0, set()], "train2": [0, set()], "test2": [0, set()]},
        "nonmissing": {"disp": 0, "disp_test": 0},
        "y_ones": 0,
        "store": {c: [] for c in ("p_raw", "rung", "disp", "overround_mean", "logit_sq", "nbooks", "ladder_len")},
        "date_min": None, "date_max": None,
    }
    cache = {}
    with open(PRE, newline="") as fin, open(ROUND / "panel_594.csv", "w", newline="") as fout:
        rd = csv.DictReader(fin)
        wr = csv.writer(fout)
        wr.writerow(cols)
        for row in rd:
            meta["pre_rows"] += 1
            eid = row["event_id"]
            pt = row["pt_date"]
            if meta["date_min"] is None or pt < meta["date_min"]:
                meta["date_min"] = pt
            if meta["date_max"] is None or pt > meta["date_max"]:
                meta["date_max"] = pt
            if eid not in cache:
                best, nties = match_event(row["home_team"], row["away_team"],
                                          pt, row["commence_time"][:10], by_date)
                if nties:
                    meta["ambiguous_events"] += 1
                    if len(meta["ambiguous_sample"]) < 10:
                        meta["ambiguous_sample"].append({"event_id": eid, "pt_date": pt,
                                                         "home": row["home_team"], "away": row["away_team"]})
                    cache[eid] = None
                elif best is None:
                    meta["unmatched_events"] += 1
                    if len(meta["unmatched_sample"]) < 15:
                        meta["unmatched_sample"].append({"event_id": eid, "pt_date": pt,
                                                         "home": row["home_team"], "away": row["away_team"]})
                    cache[eid] = None
                else:
                    cache[eid] = best
                    meta["matched_events"].add(eid)
            mres = cache[eid]
            if mres is None:
                continue
            sc, dmin, dpt, dut, orient, gid, gd, hs, as_ = mres
            rung = float(row["rung"])
            p_raw = float(row["p_raw"])
            if not (math.isfinite(p_raw) and 0.0 < p_raw < 1.0):
                continue
            total_s = hs + as_
            if total_s == rung:
                meta["push_rows"] += 1
                continue
            y = 1 if total_s > rung else 0
            disp_raw = row["disp"]
            disp = float(disp_raw) if disp_raw not in ("", "nan", "NaN") else None
            if disp is not None and not math.isfinite(disp):
                disp = None
            overround = float(row["overround_mean"])
            logit_sq = float(row["logit_sq"])
            nb = float(row["nbooks"])
            wr.writerow([eid, row["commence_time"], row["home_team"], row["away_team"],
                         pt, rung, p_raw, row["nbooks"], "" if disp is None else disp,
                         overround, row["ladder_len"], row["ladder_curv"], logit_sq,
                         gid, gd, "cbb_games_parquet", hs, as_, y])
            meta["rows"].append((pt, eid))
            meta["y_ones"] += y
            meta["nonmissing"]["disp"] += int(disp is not None)
            meta["store"]["p_raw"].append(p_raw)
            meta["store"]["rung"].append(rung)
            if disp is not None:
                meta["store"]["disp"].append(disp)
            meta["store"]["overround_mean"].append(overround)
            meta["store"]["logit_sq"].append(logit_sq)
            meta["store"]["nbooks"].append(nb)
            meta["store"]["ladder_len"].append(float(row["ladder_len"]))
            if pt < "2024-12-01":
                meta["fold"]["train1"][0] += 1; meta["fold"]["train1"][1].add(eid)
                meta["fold"]["train2"][0] += 1; meta["fold"]["train2"][1].add(eid)
            elif pt <= "2024-12-15":
                meta["fold"]["test1"][0] += 1; meta["fold"]["test1"][1].add(eid)
                meta["fold"]["train2"][0] += 1; meta["fold"]["train2"][1].add(eid)
                if disp is not None:
                    meta["nonmissing"]["disp_test"] += 1
            else:
                meta["fold"]["test2"][0] += 1; meta["fold"]["test2"][1].add(eid)
                if disp is not None:
                    meta["nonmissing"]["disp_test"] += 1

    panel_rows = len(meta["rows"])
    events = {e for _, e in meta["rows"]}
    out = {
        "pre_rows": meta["pre_rows"],
        "outcome_src_games_season2025": meta["outcome_src_games_season2025"],
        "push_rows_total": meta["push_rows"],
        "panel_rows": panel_rows,
        "panel_events": len(events),
        "matched_events": len(meta["matched_events"]),
        "unmatched_events": meta["unmatched_events"],
        "ambiguous_events": meta["ambiguous_events"],
        "unmatched_sample": meta["unmatched_sample"],
        "ambiguous_sample": meta["ambiguous_sample"],
        "y_ones": meta["y_ones"],
        "y_mean": meta["y_ones"] / panel_rows if panel_rows else None,
        "date_range": [meta["date_min"], meta["date_max"]],
        "folds": {k: {"rows": v[0], "events": len(v[1])} for k, v in meta["fold"].items()},
        "nonmissing": meta["nonmissing"],
        "factor_describe": {c: desc(v) for c, v in meta["store"].items()},
        "settlement_validation": val,
    }
    # leakage guard correlations on the settled panel
    d = pd.read_csv(ROUND / "panel_594.csv")
    guard = {}
    for c in ("logit_sq", "disp", "overround_mean"):
        s = d[d[c].notna()]
        guard[f"pooled:{c}"] = float(s[c].corr(s["y"]))
    out["leakage_guard_corr_y"] = guard
    (ROUND / "extract_594_meta.json").write_text(json.dumps(out, indent=2, default=str))
    # gzip the panel for off-box transfer
    d.to_csv(ROUND / "panel_594.csv.gz", index=False, compression="gzip")
    print(json.dumps({k: out[k] for k in (
        "pre_rows", "push_rows_total", "panel_rows", "panel_events",
        "matched_events", "unmatched_events", "ambiguous_events", "y_ones",
        "y_mean", "date_range", "folds", "nonmissing", "leakage_guard_corr_y",
        "settlement_validation")}, indent=2, default=str))


if __name__ == "__main__":
    main()
