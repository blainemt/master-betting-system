#!/usr/bin/env python3
"""Round 576: extract the Dec 27, 2026 PT forward-tracker cohort and settle it
from the official forward-tracker results.jsonl (finalized yes/no; void/scalar
excluded). Cross-validate against ESPN box scores where grading files exist.

Read-only on research/forward_tracker/log.jsonl, results.jsonl and
data/raw/grading/espn_*.json. Writes only
research/model_continuous/round_576/legs_dec27.csv and meta JSON.
Light local extraction (no model fit, no bootstrap) per CoS-108.
"""
from __future__ import annotations

import collections
import csv
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
LOG_PATH = ROOT / "research/forward_tracker/log.jsonl"
RES_PATH = ROOT / "research/forward_tracker/results.jsonl"
GRADING = ROOT / "data/raw/grading"
DATE_PT = "2026-12-27"
CODE = "26DEC27"

TEAM_MAP = {"TBL": "TB", "NJD": "NJ", "LAK": "LA", "SJS": "SJ"}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def name_key(s: str):
    p = norm(s).split()
    return (p[0], p[-1]) if len(p) >= 2 else (p[0], "")


def load_box(gid: str, sport: str):
    f = GRADING / f"espn_{sport}_{gid}.json"
    if not f.exists():
        return None
    d = json.load(open(f))
    comp = d.get("header", {}).get("competitions", [{}])[0]
    st = comp.get("status", {}).get("type", {})
    if not st.get("completed"):
        return None
    out = {}
    for t in d.get("boxscore", {}).get("players", []):
        team = t.get("team", {}).get("abbreviation")
        for grp in t.get("statistics", []):
            labels = grp.get("labels") or []
            for a in grp.get("athletes", []):
                nm = a.get("athlete", {}).get("displayName")
                stats = a.get("stats") or []
                if not nm:
                    continue
                out.setdefault((team, norm(nm)), []).append(
                    {"labels": labels, "stats": stats, "dnp": bool(a.get("didNotPlay")),
                     "reason": a.get("reason")}
                )
    return out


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


def main():
    total_rows = 0
    skipped_seed = 0
    skipped_bad = 0
    skipped_posttip = 0
    skipped_date = 0
    latest = {}
    for line in open(LOG_PATH):
        if CODE not in line:
            continue
        r = json.loads(line)
        t = str(r.get("ticker") or "")
        if CODE not in t:
            continue
        total_rows += 1
        src = str(r.get("src") or "")
        if src.startswith("import"):
            skipped_seed += 1
            continue
        side = str(r.get("side") or "").lower()
        if not t or side not in ("yes", "no"):
            skipped_bad += 1
            continue
        if r.get("ask") is None or r.get("model_p") is None:
            skipped_bad += 1
            continue
        try:
            ask = float(r["ask"])
            mp = float(r["model_p"])
        except Exception:
            skipped_bad += 1
            continue
        if not (0.0 < ask < 1.0 and 0.0 < mp < 1.0):
            skipped_bad += 1
            continue
        la = str(r.get("logged_at") or "")
        tip = str(r.get("tip") or "")
        if tip and la and la > tip:
            skipped_posttip += 1
            continue
        if tip[:10] != DATE_PT:
            skipped_date += 1
            continue
        key = (t, side)
        prev = latest.get(key)
        if prev is None or la >= str(prev.get("logged_at") or ""):
            latest[key] = r

    res = {}
    for line in open(RES_PATH):
        if CODE not in line:
            continue
        o = json.loads(line)
        t = str(o.get("ticker") or "")
        if CODE in t:
            res[t] = o

    legs = list(latest.values())
    cols = ["ticker", "side", "sport", "market", "player", "team", "game_id",
            "date", "threshold", "ask", "bid", "model_p", "cal_p", "logged_at",
            "tip", "matched", "stat_value", "settled_yes", "y", "exclude_reason"]
    rows = []
    excl = collections.Counter()
    matched_counts = collections.Counter()
    box_validation = {"tickers_checked": 0, "matches": 0, "mismatches": {}, "no_box": 0}
    for r in legs:
        t = str(r.get("ticker"))
        o = res.get(t)
        rec = {
            "ticker": t,
            "side": str(r.get("side") or "").lower(),
            "sport": str(r.get("sport") or "").lower(),
            "market": str(r.get("market") or "").lower(),
            "player": r.get("player"),
            "team": r.get("team"),
            "game_id": str(r.get("game_id")),
            "date": str(r.get("tip") or r.get("logged_at") or "")[:10],
            "threshold": r.get("threshold"),
            "ask": float(r["ask"]),
            "bid": float(r["bid"]) if r.get("bid") is not None else "",
            "model_p": float(r["model_p"]),
            "cal_p": r.get("cal_p") if r.get("cal_p") is not None else "",
            "logged_at": r.get("logged_at"),
            "tip": r.get("tip"),
            "matched": 0,
            "stat_value": "",
            "settled_yes": "",
            "y": "",
            "exclude_reason": "",
        }
        if o is None:
            rec["exclude_reason"] = "no_results_record"
            excl["no_results_record"] += 1
        elif o.get("status") != "finalized" or o.get("result") not in ("yes", "no"):
            rec["exclude_reason"] = "void_scalar_nonbinary_settlement"
            excl["void_scalar_nonbinary_settlement"] += 1
        else:
            settled_yes = 1 if o.get("result") == "yes" else 0
            rec["matched"] = 1
            rec["settled_yes"] = settled_yes
            rec["y"] = 1 if (settled_yes == 1) == (rec["side"] == "yes") else 0
            matched_counts[(rec["sport"], rec["market"])] += 1
            # cross-validate against ESPN box score where grading file exists
            gid = rec["game_id"]
            lookup = load_box(gid, rec["sport"])
            if lookup is None:
                box_validation["no_box"] += 1
            else:
                hits = match_player(lookup, r.get("team"), r.get("player"))
                if hits and len(hits) == 1 and not hits[0]["dnp"] and hits[0]["stats"]:
                    sv = stat_value(hits[0]["labels"], hits[0]["stats"], rec["market"])
                    if sv is not None:
                        box_validation["tickers_checked"] += 1
                        box_yes = 1 if sv >= float(rec["threshold"]) else 0
                        if box_yes == settled_yes:
                            box_validation["matches"] += 1
                        else:
                            box_validation["mismatches"][f"{t}|{rec['side']}"] = {
                                "box_stat": sv, "threshold": rec["threshold"],
                                "box_yes": box_yes, "results_yes": settled_yes,
                            }
                    else:
                        box_validation["no_box"] += 1
                else:
                    box_validation["no_box"] += 1
        rows.append(rec)

    out_csv = ROUND / "legs_dec27.csv"
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for rec in rows:
            w.writerow(rec)

    meta = {
        "code": CODE,
        "date_pt": DATE_PT,
        "log_rows_with_code": total_rows,
        "skipped_seed_import_rows": skipped_seed,
        "skipped_bad_rows": skipped_bad,
        "skipped_posttip_rows": skipped_posttip,
        "skipped_other_date_rows": skipped_date,
        "dedup_legs": len(rows),
        "unique_tickers": len(set(r["ticker"] for r in rows)),
        "settled_binary_legs": sum(1 for r in rows if r["matched"] == 1),
        "unique_tickers_settled_binary": len(set(r["ticker"] for r in rows if r["matched"] == 1)),
        "excluded_legs": sum(1 for r in rows if r["matched"] == 0),
        "excluded_reasons": dict(excl),
        "settled_by_sport_market": {f"{k[0]}|{k[1]}": v for k, v in sorted(matched_counts.items())},
        "sides_settled_binary": dict(collections.Counter(r["side"] for r in rows if r["matched"] == 1)),
        "games": len(set(r["game_id"] for r in rows)),
        "games_by_sport": {
            sp: len(set(r["game_id"] for r in rows if r["sport"] == sp))
            for sp in sorted(set(r["sport"] for r in rows))
        },
        "games_settled_binary_by_sport": {
            sp: len(set(r["game_id"] for r in rows if r["sport"] == sp and r["matched"] == 1))
            for sp in sorted(set(r["sport"] for r in rows))
        },
        "settlement_source": "research/forward_tracker/results.jsonl (status finalized, result yes/no; void/scalar excluded)",
        "box_score_cross_validation": box_validation,
        "note": "Dec 27 2026 PT forward-tracker slice; last pre-tip row per (ticker, side); 5 double-sided tickers kept as separate legs; 71 void/scalar legs excluded",
    }
    (ROUND / "legs_dec27_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
