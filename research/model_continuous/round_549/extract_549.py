#!/usr/bin/env python3
"""Round 549: extract the Dec 26, 2026 PT forward-tracker cohort and settle it
from the final ESPN box scores in data/raw/grading/.

Read-only on research/forward_tracker/log.jsonl and data/raw/grading/*.json.
Writes only research/model_continuous/round_549/legs_dec26.csv and meta JSON.
Light local extraction (no model fit, no bootstrap) per CoS-108.
"""
from __future__ import annotations

import collections
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
LOG_PATH = ROOT / "research/forward_tracker/log.jsonl"
GRADING = ROOT / "data/raw/grading"
DATE_PT = "2026-12-26"
CODE = "26DEC26"

# Kalshi team code -> ESPN abbreviation (matches preflight team audit)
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
                    {
                        "labels": labels,
                        "stats": stats,
                        "dnp": bool(a.get("didNotPlay")),
                        "reason": a.get("reason"),
                    }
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
    latest = {}
    total_rows = 0
    skipped_posttip = 0
    skipped_seed = 0
    for line in open(LOG_PATH):
        if CODE not in line:
            continue
        r = json.loads(line)
        total_rows += 1
        src = str(r.get("src") or "")
        if src.startswith("import"):
            skipped_seed += 1
            continue
        t = r.get("ticker")
        side = str(r.get("side") or "").lower()
        if not t or side not in ("yes", "no"):
            continue
        if r.get("ask") is None or r.get("model_p") is None:
            continue
        try:
            ask = float(r["ask"])
            mp = float(r["model_p"])
        except Exception:
            continue
        if not (0.0 < ask < 1.0 and 0.0 < mp < 1.0):
            continue
        la = str(r.get("logged_at") or "")
        tip = str(r.get("tip") or "")
        if tip and la and la > tip:
            skipped_posttip += 1
            continue
        if tip[:10] != DATE_PT:
            continue
        key = (t, side)
        prev = latest.get(key)
        if prev is None or la >= str(prev.get("logged_at") or ""):
            latest[key] = r

    legs = list(latest.values())
    cols = [
        "ticker", "side", "sport", "market", "player", "team", "game_id",
        "date", "threshold", "ask", "bid", "model_p", "cal_p", "logged_at",
        "tip", "matched", "stat_value", "settled_yes", "y", "exclude_reason",
    ]
    rows = []
    excl = collections.Counter()
    matched_counts = collections.Counter()
    for r in legs:
        gid = str(r.get("game_id"))
        sport = str(r.get("sport") or "").lower()
        lookup = load_box(gid, sport)
        hits = match_player(lookup, r.get("team"), r.get("player")) if lookup else None
        rec = {
            "ticker": r.get("ticker"),
            "side": str(r.get("side") or "").lower(),
            "sport": sport,
            "market": str(r.get("market") or "").lower(),
            "player": r.get("player"),
            "team": r.get("team"),
            "game_id": gid,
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
        if lookup is None:
            rec["exclude_reason"] = "no_final_boxscore"
            excl["no_final_boxscore"] += 1
        elif not hits:
            rec["exclude_reason"] = "player_absent_from_boxscore_nonbinary_DNP_scalar"
            excl["player_absent_from_boxscore_nonbinary_DNP_scalar"] += 1
        else:
            rec["matched"] = 1
            h = hits[0]
            if len(hits) > 1 or h["dnp"] or not h["stats"]:
                rec["exclude_reason"] = "ambiguous_or_dnp_flag_or_empty_stats"
                rec["matched"] = 0
                excl["ambiguous_or_dnp_flag_or_empty_stats"] += 1
            else:
                sv = stat_value(h["labels"], h["stats"], rec["market"])
                if sv is None:
                    rec["matched"] = 0
                    rec["exclude_reason"] = "stat_not_found"
                    excl["stat_not_found"] += 1
                else:
                    settled_yes = 1 if sv >= float(rec["threshold"]) else 0
                    rec["stat_value"] = sv
                    rec["settled_yes"] = settled_yes
                    rec["y"] = 1 if (settled_yes == 1) == (rec["side"] == "yes") else 0
                    matched_counts[(sport, rec["market"])] += 1
        rows.append(rec)

    # write CSV manually (stdlib only)
    import csv
    out_csv = ROUND / "legs_dec26.csv"
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for rec in rows:
            w.writerow(rec)

    cols_meta = {
        "code": CODE,
        "date_pt": DATE_PT,
        "log_rows_with_code": total_rows,
        "skipped_seed_import_rows": skipped_seed,
        "skipped_posttip_rows": skipped_posttip,
        "dedup_legs": len(rows),
        "unique_tickers": len(set(r["ticker"] for r in rows)),
        "settled_binary_legs": sum(1 for r in rows if r["matched"] == 1),
        "excluded_legs": sum(1 for r in rows if r["matched"] == 0),
        "excluded_reasons": dict(excl),
        "settled_by_sport_market": {f"{k[0]}|{k[1]}": v for k, v in sorted(matched_counts.items())},
        "games": len(set(r["game_id"] for r in rows)),
        "games_by_sport": {
            sp: len(set(r["game_id"] for r in rows if r["sport"] == sp))
            for sp in sorted(set(r["sport"] for r in rows))
        },
        "unmatched_players": dict(
            collections.Counter(
                f"{r['sport']}|{r['player']}|{r['team']}"
                for r in rows
                if r["matched"] == 0
            )
        ),
    }
    (ROUND / "legs_dec26_meta.json").write_text(json.dumps(cols_meta, indent=2) + "\n")
    print(json.dumps(cols_meta, indent=2))


if __name__ == "__main__":
    main()
