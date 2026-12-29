#!/usr/bin/env python3
"""Round 577: extract the residual Dec 27, 2026 PT quote-time-log cohort
(YES-side tickers never scored by round 576 or any prior round) and settle it
from completed final box scores / game finals.

Read-only on research/model_continuous/quote_time_log/log/*.parquet,
data/raw/grading/espn_*.json, data/raw/nba_box/*.json, data/raw/nfl_games.csv
and prior-round leg files. Writes only
research/model_continuous/round_577/legs_dec27_qtl_residual.csv and meta JSON.
Light local extraction (no model fit, no bootstrap) per CoS-108.
"""
from __future__ import annotations

import collections
import csv
import glob
import json
import re
import unicodedata
from pathlib import Path

import pyarrow.parquet as pq
import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
GRADING = ROOT / "data/raw/grading"
NBA_BOX = ROOT / "data/raw/nba_box"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
R576_LEGS = ROOT / "research/model_continuous/round_576/legs_dec27.csv"
R555_LEGS = ROOT / "research/model_continuous/round_555/legs_dec18_19_21_22_23_qtl_ncaab_nfl_residual.csv"
DATE_PT = "2026-12-27"

TEAM_MAP = {"TBL": "TB", "NJD": "NJ", "LAK": "LA", "SJS": "SJ", "WAS": "WSH"}
NFL_ALIAS = {"LAR": "LA", "WSH": "WAS", "JAC": "JAX", "JAX": "JAC", "LA": "LAR", "WAS": "WSH"}

MARKET_MAP = {
    "prop_points": "player_points",
    "prop_rebounds": "player_rebounds",
    "prop_assists": "player_assists",
    "prop_threes": "player_threes",
    "spread": "spread",
    "total": "total",
    "moneyline": "moneyline",
}

STAT_KEYS = ("ticker", "side", "event_ticker", "game_date_pt", "pregame", "sport", "market_type",
             "game_id", "snapshot_ts_utc", "ask", "ask_valid", "minutes_to_tip", "model_p",
             "model_source", "player", "team", "line", "bid")


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def name_key(s: str):
    p = norm(s).split()
    return (p[0], p[-1]) if len(p) >= 2 else (p[0], "")


def _parse_people(players_list):
    out = {}
    for t in players_list or []:
        team = t.get("team", {}).get("abbreviation") if isinstance(t.get("team"), dict) else t.get("team")
        for grp in t.get("statistics", []):
            labels = grp.get("labels") or []
            for a in grp.get("athletes", []):
                nm = a.get("athlete", {}).get("displayName")
                stats = a.get("stats") or []
                if not nm:
                    continue
                out.setdefault((team, norm(nm)), []).append({
                    "labels": labels,
                    "stats": stats,
                    "dnp": bool(a.get("didNotPlay")),
                    "reason": a.get("reason"),
                })
    return out


def load_espn_grading_box(gid: str, sport: str):
    f = GRADING / f"espn_{sport}_{gid}.json"
    if not f.exists():
        return None, "no_grading_file"
    d = json.load(open(f))
    comp = d.get("header", {}).get("competitions", [{}])[0]
    if not comp.get("status", {}).get("type", {}).get("completed"):
        return None, "box_not_completed"
    out = _parse_people(d.get("boxscore", {}).get("players", []))
    if not out:
        return None, "empty_boxscore"
    return out, f"espn_{sport}_grading"


def load_nba_any_box(gid: str):
    """Prefer completed ESPN grading file; fall back to data/raw/nba_box (full ESPN box)."""
    lookup, src = load_espn_grading_box(gid, "nba")
    if lookup is not None:
        return lookup, src
    f = NBA_BOX / f"{gid}.json"
    if not f.exists():
        return None, "no_final_boxscore"
    d = json.load(open(f))
    out = _parse_people(d.get("players", []))
    if not out:
        return None, "empty_boxscore"
    return out, "nba_box"


def match_player(lookup: dict, team: str, player: str):
    team = TEAM_MAP.get(team, team)
    n = norm(re.sub(r"\(#\d+\)", "", player))
    hits = lookup.get((team, n))
    if hits:
        return hits
    k = name_key(n)
    cands = []
    for (tm, nm), v in lookup.items():
        if tm == team and name_key(nm) == k:
            cands.extend(v)
    return cands or None


def stat_value(labels, stats, market: str):
    d = dict(zip(labels, stats))
    if market == "player_points":
        if "PTS" in d:
            return float(d["PTS"])
        if "G" in d and "A" in d:
            return float(d["G"]) + float(d["A"])
        return None
    if market == "player_rebounds":
        return float(d["REB"]) if "REB" in d else None
    if market == "player_assists":
        return float(d["AST"]) if "AST" in d else None
    if market == "player_threes":
        return float(str(d["3PT"]).split("-")[0]) if "3PT" in d else None
    return None


def load_nfl_games():
    d = pd.read_csv(NFL_GAMES)
    d = d[d["season"] == 2026]
    rows = {}
    for x in d.itertuples(index=False):
        gd = str(x.gameday)[:10]
        key = (gd, str(x.away_team) + str(x.home_team))
        rows[key] = {
            "away": str(x.away_team), "home": str(x.home_team),
            "away_score": x.away_score, "home_score": x.home_score,
            "gameday": gd, "game_id": str(x.game_id),
        }
    return rows


def event_to_date(ev: str):
    m = re.match(r"^\d{2}([A-Z]{3})(\d{2})", ev)
    if not m:
        return None
    mon = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
           "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}.get(m.group(1))
    if not mon:
        return None
    return f"2026-{mon}-{m.group(2)}"


def parse_lead_code(sfx: str):
    if sfx.isdigit():
        return None, int(sfx)
    m = re.match(r"^(.*?)(\d+)$", sfx)
    if m:
        return m.group(1), int(m.group(2))
    return sfx, None


def settle_nfl(rec, nfl_rows):
    ticker = str(rec["ticker"])
    parts = ticker.split("-")
    ev = parts[1]
    dt = event_to_date(ev)
    rest = ev[7:]
    row = nfl_rows.get((dt, rest))
    if row is None:
        for a, b in NFL_ALIAS.items():
            if rest.startswith(a):
                row = nfl_rows.get((dt, b + rest[len(a):]))
                if row is not None:
                    break
            if a in rest:
                row = nfl_rows.get((dt, rest.replace(a, b)))
                if row is not None:
                    break
    if row is None:
        return 0, "", "", "no_final_nfl_game_row"
    if row["away_score"] is None or row["home_score"] is None or str(row["away_score"]) == "nan" or str(row["home_score"]) == "nan":
        return 0, "", "", "missing_score"
    try:
        scores = {row["away"]: float(row["away_score"]), row["home"]: float(row["home_score"])}
    except Exception:
        return 0, "", "", "missing_score"
    mk = str(rec["market"]).lower()
    sfx = parts[-1]
    code, num = parse_lead_code(sfx)
    line = rec.get("line")
    try:
        line_val = float(line) if line not in (None, "") and str(line) != "nan" else None
    except Exception:
        line_val = None
    if mk == "total":
        if line_val is None:
            return 0, "", "", "missing_line"
        tot = sum(scores.values())
        return 1, tot, (1 if tot > line_val else 0), ""
    team_code = str(code)
    if team_code not in scores:
        alt = NFL_ALIAS.get(team_code)
        if alt in scores:
            team_code = alt
        else:
            return 0, "", "", f"team_code_unmatched:{code}"
    opp = [k for k in scores if k != team_code][0]
    ts, os_ = scores[team_code], scores[opp]
    if mk == "moneyline":
        return 1, ts, (1 if ts > os_ else 0), ""
    if mk == "spread":
        if line_val is None:
            return 0, "", "", "missing_line"
        margin = ts - os_
        return 1, margin, (1 if margin > line_val else 0), ""
    return 0, "", "", "unhandled_market"


def build_exclusion_union():
    excl = {}
    leg_files = sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/legs*.csv")))
    for p in leg_files:
        if "/round_577/" in p:
            continue
        try:
            d = pd.read_csv(p)
        except Exception:
            continue
        s = set()
        for c in ("ticker", "ticker_ml", "ticker_sp"):
            if c in d.columns:
                s |= set(d[c].dropna().astype(str))
        if s:
            excl[Path(p).parent.name + "/" + Path(p).name] = {
                "n_tickers": len(s),
                "n_dec27": len([t for t in s if "26DEC27" in t]),
                "sample": [t for t in s if "26DEC27" in t][:3],
            }
            excl[Path(p).parent.name + "/" + Path(p).name]["_set"] = s
    union = set()
    for v in excl.values():
        union |= v["_set"]
    return union, excl, len(leg_files)


def main():
    union, excl, n_leg_files = build_exclusion_union()
    r576 = pd.read_csv(R576_LEGS)
    t576 = set(r576["ticker"].astype(str))

    frames = []
    n_files = 0
    for f in sorted(glob.glob(QUOTE_GLOB)):
        n_files += 1
        t = pq.read_table(f, columns=list(STAT_KEYS), filters=[("game_date_pt", "=", DATE_PT)])
        if t.num_rows:
            frames.append(t.to_pandas())
    q_all = pd.concat(frames, ignore_index=True)
    n_rows = int(len(q_all))
    n_snaps = int(q_all["snapshot_ts_utc"].nunique())
    n_tickers = int(q_all["ticker"].nunique())

    q = q_all.copy()
    for c in ("ask", "bid", "model_p", "minutes_to_tip", "line"):
        q[c] = pd.to_numeric(q[c], errors="coerce")
    q["side"] = q["side"].astype(str).str.lower()
    q = q[
        (q["pregame"] == True) & (q["ask_valid"] == True)
        & (q["minutes_to_tip"] > 0)
        & (q["ask"] > 0) & (q["ask"] < 1)
        & (q["model_p"] > 0) & (q["model_p"] < 1)
        & (q["side"].isin(["yes", "no"]))
    ].copy()
    q = q.sort_values("snapshot_ts_utc")
    q = q.groupby(["ticker", "side"], as_index=False).tail(1)
    n_joinable = int(len(q))
    n_joinable_tickers = int(q["ticker"].nunique())

    q = q[~q["ticker"].astype(str).isin(union)].copy()
    n_after_excl = int(len(q))
    q_yes = q[q["side"] == "yes"].copy()
    n_yes_candidates = int(len(q_yes))
    q_yes["sport"] = q_yes["sport"].astype(str).str.lower()
    q_yes["market_type"] = q_yes["market_type"].astype(str).str.lower()
    q_yes["market"] = q_yes["market_type"].map(MARKET_MAP).fillna(q_yes["market_type"])

    nba_cache = {}
    nhl_cache = {}
    nfl_rows = load_nfl_games()
    rows = []
    excl_reason = collections.Counter()
    matched_counts = collections.Counter()
    box_sources = collections.Counter()
    nfl_games_matched = set()

    for r in q_yes.to_dict(orient="records"):
        rec = {
            "ticker": r["ticker"],
            "side": "yes",
            "sport": r["sport"],
            "market": r["market"],
            "player": r["player"] if r.get("player") is not None else "",
            "team": r["team"] if r.get("team") is not None else "",
            "game_id": str(r["game_id"]) if r.get("game_id") is not None else "",
            "date": DATE_PT,
            "threshold": "",
            "line": "" if pd.isna(r.get("line")) else float(r["line"]),
            "ask": float(r["ask"]),
            "bid": "" if pd.isna(r.get("bid")) else float(r["bid"]),
            "model_p": float(r["model_p"]),
            "cal_p": float(r["model_p"]),
            "model_source": r.get("model_source") if r.get("model_source") is not None else "",
            "matched": 0,
            "stat_value": "",
            "settled_yes": "",
            "y": "",
            "exclude_reason": "",
        }
        sport = rec["sport"]
        market = rec["market"]
        gid = rec["game_id"]
        try:
            line_val = float(rec["line"])
        except Exception:
            line_val = None

        if market in ("player_points", "player_rebounds", "player_assists", "player_threes"):
            if sport == "nba":
                if gid not in nba_cache:
                    nba_cache[gid] = load_nba_any_box(gid)
                lookup, src = nba_cache[gid]
            elif sport == "nhl":
                if gid not in nhl_cache:
                    nhl_cache[gid] = load_espn_grading_box(gid, "nhl")
                lookup, src = nhl_cache[gid]
            else:
                lookup, src = None, "unhandled_sport"
            hits = match_player(lookup, rec["team"], rec["player"]) if lookup else None
            if lookup is None:
                rec["exclude_reason"] = f"no_final_boxscore:{src}"
                excl_reason[f"no_final_boxscore:{src}"] += 1
            elif not hits:
                rec["exclude_reason"] = "player_absent_from_boxscore_nonbinary_DNP_scalar"
                excl_reason["player_absent_from_boxscore_nonbinary_DNP_scalar"] += 1
            else:
                h = hits[0]
                if len(hits) > 1 or h["dnp"] or not h["stats"]:
                    rec["exclude_reason"] = "ambiguous_or_dnp_flag_or_empty_stats"
                    excl_reason["ambiguous_or_dnp_flag_or_empty_stats"] += 1
                else:
                    sv = stat_value(h["labels"], h["stats"], market)
                    if sv is None:
                        rec["exclude_reason"] = "stat_not_found"
                        excl_reason["stat_not_found"] += 1
                    elif line_val is None:
                        rec["exclude_reason"] = "missing_line"
                        excl_reason["missing_line"] += 1
                    else:
                        settled_yes = 1 if sv > line_val else 0
                        rec["stat_value"] = sv
                        rec["settled_yes"] = settled_yes
                        rec["threshold"] = line_val + 0.5
                        rec["y"] = 1 if settled_yes == 1 else 0
                        rec["matched"] = 1
                        matched_counts[(sport, market)] += 1
                        box_sources[src] += 1
        elif sport == "nfl" and market in ("moneyline", "spread", "total"):
            matched, sv, sy, reason = settle_nfl(rec, nfl_rows)
            if matched:
                rec["matched"] = 1
                rec["stat_value"] = sv
                rec["settled_yes"] = sy
                rec["y"] = 1 if sy == 1 else 0
                matched_counts[(sport, market)] += 1
                nfl_games_matched.add(gid)
            else:
                rec["exclude_reason"] = reason
                excl_reason[reason] += 1
        else:
            rec["exclude_reason"] = "unhandled_sport_market"
            excl_reason["unhandled_sport_market"] += 1
        rows.append(rec)

    out_cols = ["ticker", "side", "sport", "market", "player", "team", "game_id", "date",
                "threshold", "line", "ask", "bid", "model_p", "cal_p", "model_source",
                "matched", "stat_value", "settled_yes", "y", "exclude_reason"]
    out_csv = ROUND / "legs_dec27_qtl_residual.csv"
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=out_cols)
        w.writeheader()
        for rec in rows:
            w.writerow(rec)

    matched_rows = [r for r in rows if r["matched"] == 1]

    # Validation (a): NBA prop settlement rule against round 576's already-settled Dec 27 NBA props
    v576_m = v576_mis = 0
    v576_mis_rows = []
    for r in r576[r576["sport"].astype(str).str.lower() == "nba"].to_dict(orient="records"):
        if r.get("exclude_reason") not in (None, "", "nan") and str(r.get("exclude_reason")) != "nan":
            continue
        gid = str(r.get("game_id"))
        if gid not in nba_cache:
            nba_cache[gid] = load_nba_any_box(gid)
        lookup, src = nba_cache[gid]
        if lookup is None:
            continue
        hits = match_player(lookup, str(r.get("team")), str(r.get("player")))
        if not hits:
            continue
        h = hits[0]
        if len(hits) > 1 or h["dnp"] or not h["stats"]:
            continue
        sv = stat_value(h["labels"], h["stats"], str(r.get("market")))
        if sv is None:
            continue
        try:
            thr = float(r.get("threshold"))
        except Exception:
            continue
        calc = 1 if sv > (thr - 0.5) else 0
        if str(r.get("settled_yes")) in ("0", "1", "0.0", "1.0"):
            truth = int(float(r.get("settled_yes")))
            if calc == truth:
                v576_m += 1
            else:
                v576_mis += 1
                v576_mis_rows.append({"ticker": r.get("ticker"), "calc": calc, "truth": truth, "stat": sv, "thr": thr})

    # Validation (b): NFL settlement rule against round 555's validated NFL rows
    v555_m = v555_mis = 0
    try:
        r555 = pd.read_csv(R555_LEGS)
        r555 = r555[(r555["sport"].astype(str).str.lower() == "nfl") & (r555["matched"] == 1)]
        for r in r555.to_dict(orient="records"):
            matched, sv, sy, reason = settle_nfl(r, nfl_rows)
            if matched and int(sy) == int(float(r["settled_yes"])):
                v555_m += 1
            else:
                v555_mis += 1
    except Exception as e:
        v555_m = -1
        v555_mis = -1

    meta = {
        "code": "26DEC27",
        "date_pt": DATE_PT,
        "quote_files_scanned": n_files,
        "dec27_rows_total": n_rows,
        "dec27_snapshots_with_rows": n_snaps,
        "dec27_unique_tickers": n_tickers,
        "joinable_ticker_sides_pre_exclusion": n_joinable,
        "joinable_unique_tickers": n_joinable_tickers,
        "prior_round_leg_files_examined": n_leg_files,
        "exclusion_union_tickers": len(union),
        "exclusion_dec27_tickers": len([t for t in union if "26DEC27" in t]),
        "r576_tickers": len(t576),
        "ticker_sides_after_exclusion": n_after_excl,
        "yes_side_candidates": n_yes_candidates,
        "yes_candidates_by_sport_market": {f"{k[0]}|{k[1]}": int(v) for k, v in
                                           q_yes.groupby(["sport", "market_type"]).size().items()},
        "candidate_games_by_sport": {sp: int(q_yes[q_yes["sport"] == sp]["game_id"].nunique())
                                     for sp in sorted(q_yes["sport"].unique())},
        "settled_binary_legs": len(matched_rows),
        "excluded_legs": len(rows) - len(matched_rows),
        "excluded_reasons": dict(excl_reason),
        "settled_by_sport_market": {f"{k[0]}|{k[1]}": v for k, v in sorted(matched_counts.items())},
        "games": len(set(r["game_id"] for r in matched_rows)),
        "games_by_sport": {sp: len(set(r["game_id"] for r in matched_rows if r["sport"] == sp))
                           for sp in sorted(set(r["sport"] for r in matched_rows))},
        "box_sources": dict(box_sources),
        "nfl_games_matched": len(nfl_games_matched),
        "ask_min": round(min(r["ask"] for r in rows), 4) if rows else None,
        "ask_max": round(max(r["ask"] for r in rows), 4) if rows else None,
        "model_p_min": round(min(r["model_p"] for r in rows), 4) if rows else None,
        "model_p_max": round(max(r["model_p"] for r in rows), 4) if rows else None,
        "model_p_band_080_099": len([r for r in rows if 0.80 <= r["model_p"] <= 0.99]),
        "model_p_ge_090": len([r for r in rows if r["model_p"] >= 0.90]),
        "model_p_ge_095": len([r for r in rows if r["model_p"] >= 0.95]),
        "validation_r576_nba_props": {"matches": v576_m, "mismatches": v576_mis, "mismatch_rows": v576_mis_rows[:10]},
        "validation_r555_nfl": {"matches": v555_m, "mismatches": v555_mis},
        "note": "residual Dec 27 PT quote-log slice, YES-only one row per contract, tickers scored by round 576 (and any prior round legs file) excluded; settled from final ESPN box scores / nba_box / nfl_games.csv",
    }
    (ROUND / "legs_dec27_qtl_residual_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
