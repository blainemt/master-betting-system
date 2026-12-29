#!/usr/bin/env python3
"""CLA-113 prototype: steam-to-leg outcome study and leg gate signal.

STATUS: WRITTEN, NOT EXECUTED. The authoring runner refused python3 and DuckDB.
Every number in the CLA-113 report came from the jq programs in README.md.
This file is a port of those programs plus the parquet loader the report could
not run. Research only: it reads files and writes files under its own folder.
It opens no SQLite database, imports no trading module and places nothing.

First tests, in order:
  1. python3 steam_leg_study.py selftest
       must print legs=94940 and, for NCAAB TOT AG, n=2779 hit=0.8471
       (README P1 and P2). A mismatch means the port is wrong, not the report.
  2. python3 steam_leg_study.py parquet-lines --sport nba --out lines_nba.jsonl
       builds opening and closing consensus lines per book family from the
       Odds API parquet (sharp and retail kept apart). Check the role names
       first: SELECT DISTINCT role FROM tg.
  3. Join lines_<sport>.jsonl to results (same schema as games_<sport>.jsonl),
     then run `legs` and `tables` on it. That is the sharp-book version of the
     report's section 3.

Core sports only: nba, nfl, nhl, ncaab, ncaaf, mlb. Anything else is refused.
"""
from __future__ import annotations

import argparse
import bisect
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
CORE = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
MIN_PRIOR = {"nba": 80, "ncaab": 300, "ncaaf": 80, "nfl": 300, "nhl": 45, "mlb": 1700}
RUNGS = (0.85, 0.90, 0.95)
EPS = 1e-6

# Book families (CLA-052 section 3). One family counts once in a quorum.
FAMILY = {"pinnacle": "pinnacle", "circasports": "circa", "betonlineag": "betonline", "lowvig": "betonline",
          "draftkings": "draftkings", "fanduel": "fanduel", "betmgm": "betmgm", "williamhill_us": "caesars",
          "betrivers": "betrivers", "fanatics": "fanatics"}
SHARP = {"pinnacle", "circa", "betonline"}
# Probability per unit of line at the main number (assumed; README conventions).
SLOPE = {"nhl_total": 0.16, "mlb_total": 0.095}

# Gate constants (report section 6). beta: share of a book move that reaches the outcome.
BETA_AGAINST = {"nba": 1.0, "ncaab": 1.0, "mlb": 0.85, "ncaaf": 1.0, "nfl": 1.0, "nhl": 1.0}
BETA_FOR = {"nba": 1.0, "ncaab": 0.95, "mlb": 0.85, "ncaaf": 0.65, "nfl": 0.5, "nhl": 0.5}
FLAG_PP, BLOCK_PP = 0.02, 0.04
CEILING_UP_HAIRCUT = 0.02          # basketball NO-ceiling legs after upward total steam (weak evidence, shadow)
MIN_FRESH_FAMILIES = 4


# ----------------------------------------------------------------------------- helpers
def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def cl(sorted_vals, x):
    """Count of values strictly below x (README: cl)."""
    return bisect.bisect_left(sorted_vals, x - EPS)


def cle(sorted_vals, x):
    """Count of values at or below x (README: cle)."""
    return bisect.bisect_left(sorted_vals, x + EPS)


def qv(sorted_vals, q):
    return sorted_vals[int(math.floor(len(sorted_vals) * q))]


def clip(p, lo=0.01, hi=0.995):
    return max(lo, min(hi, p))


# ----------------------------------------------------------------------------- P1 port
def build_legs(games):
    """Walk-forward synthetic tail legs. `games` rows use the games_<sport>.jsonl schema."""
    out = []
    by_sport = defaultdict(list)
    for g in games:
        if g["sp"] not in CORE:
            raise ValueError(f"non-core sport refused: {g['sp']}")
        by_sport[g["sp"]].append(g)
    for sp in sorted(by_sport):
        nm = MIN_PRIOR[sp]
        folds = defaultdict(list)
        for g in by_sport[sp]:
            folds[g["fk"]].append(g)
        rt, rs = [], []
        for fk in sorted(folds):
            T, S = sorted(rt), sorted(rs)
            nt, ns = len(T), len(S)
            for g in folds[fk]:
                base = {"sp": sp, "g": g["g"], "d": g["d"]}
                qt, qm = g.get("qt"), g.get("qm")
                if g.get("to") is not None and g.get("tc") is not None and g.get("ft") is not None and nt >= nm:
                    for q in RUNGS:
                        th = math.floor(g["to"] + qv(T, q)) + 0.5
                        out.append({"fam": "T_UNDER", "q": q, "thr": th, "hit": int(g["ft"] < th),
                                    "p0": cl(T, th - g["to"]) / nt, "p1": cl(T, th - g["tc"]) / nt,
                                    "qa": None if qt is None else qt == 1, "qf": None if qt is None else qt == -1, **base})
                    for q in RUNGS:
                        th = math.floor(g["to"] + qv(T, 1 - q)) + 0.5
                        out.append({"fam": "T_OVER", "q": q, "thr": th, "hit": int(g["ft"] > th),
                                    "p0": 1 - cle(T, th - g["to"]) / nt, "p1": 1 - cle(T, th - g["tc"]) / nt,
                                    "qa": None if qt is None else qt == -1, "qf": None if qt is None else qt == 1, **base})
                if g.get("so") is not None and g.get("sc") is not None and g.get("hm") is not None and ns >= nm:
                    for q in RUNGS:
                        th = math.floor(-g["so"] + qv(S, q)) + 0.5
                        out.append({"fam": "S_UNDER", "q": q, "thr": th, "hit": int(g["hm"] < th),
                                    "p0": cl(S, th + g["so"]) / ns, "p1": cl(S, th + g["sc"]) / ns,
                                    "qa": None, "qf": None, **base})
                    for q in RUNGS:
                        th = math.floor(-g["so"] + qv(S, 1 - q)) + 0.5
                        out.append({"fam": "S_OVER", "q": q, "thr": th, "hit": int(g["hm"] > th),
                                    "p0": 1 - cle(S, th + g["so"]) / ns, "p1": 1 - cle(S, th + g["sc"]) / ns,
                                    "qa": None, "qf": None, **base})
                if g.get("po") is not None and g.get("pc") is not None and g.get("hw") is not None:
                    home_fav = g["po"] >= 0.5
                    out.append({"fam": "ML_FAV", "q": None, "thr": None,
                                "hit": g["hw"] if home_fav else 1 - g["hw"],
                                "p0": g["po"] if home_fav else 1 - g["po"],
                                "p1": g["pc"] if home_fav else 1 - g["pc"],
                                "qa": None if qm is None else (qm == -1 if home_fav else qm == 1),
                                "qf": None if qm is None else (qm == 1 if home_fav else qm == -1), **base})
            rt += [g["ft"] - g["tc"] for g in folds[fk] if g.get("tc") is not None and g.get("ft") is not None]
            rs += [g["hm"] + g["sc"] for g in folds[fk] if g.get("sc") is not None and g.get("hm") is not None]
    return out


# ----------------------------------------------------------------------------- P2 port
def bucket(leg):
    d = leg["p1"] - leg["p0"]
    return "A2" if d <= -0.04 else "A1" if d <= -0.02 else "FL" if d < 0.02 else "UP"


def stats(rows):
    """n, games, dates, mean p0, mean p1, hit, hit-p0, SE, hit-p1, SE, Brier p0, Brier p1 (date-clustered SE)."""
    n = len(rows)
    if n == 0:
        return None
    r0 = sum(r["hit"] - r["p0"] for r in rows) / n
    r1 = sum(r["hit"] - r["p1"] for r in rows) / n
    ca, cb = defaultdict(float), defaultdict(float)
    for r in rows:
        ca[r["d"]] += r["hit"] - r["p0"] - r0
        cb[r["d"]] += r["hit"] - r["p1"] - r1
    return {"n": n, "games": len({r["g"] for r in rows}), "dates": len(ca),
            "p0": sum(r["p0"] for r in rows) / n, "p1": sum(r["p1"] for r in rows) / n,
            "hit": sum(r["hit"] for r in rows) / n,
            "hit_minus_p0": r0, "se0": math.sqrt(sum(v * v for v in ca.values())) / n,
            "hit_minus_p1": r1, "se1": math.sqrt(sum(v * v for v in cb.values())) / n,
            "brier0": sum((r["hit"] - r["p0"]) ** 2 for r in rows) / n,
            "brier1": sum((r["hit"] - r["p1"]) ** 2 for r in rows) / n}


def tables(legs):
    groups = {"TOT": ("T_UNDER", "T_OVER"), "SPR": ("S_UNDER", "S_OVER"), "ML": ("ML_FAV",)}
    rows = []
    for sp in sorted({l["sp"] for l in legs}):
        for name, fams in groups.items():
            sel = [l for l in legs if l["sp"] == sp and l["fam"] in fams]
            if not sel:
                continue
            for b in ("A2", "A1", "FL", "UP"):
                s = stats([l for l in sel if bucket(l) == b])
                if s:
                    rows.append({"sp": sp, "group": name, "bucket": b, **s})
            s = stats([l for l in sel if l["p1"] - l["p0"] <= -0.02])
            if s:
                rows.append({"sp": sp, "group": name, "bucket": "AG", **s})
            rows.append({"sp": sp, "group": name, "bucket": "ALL", **stats(sel)})
    return rows


# ----------------------------------------------------------------------------- gate signal (report section 6)
def leg_steam_signal(*, sport, leg_class, p_ref, p_now_book, n_fresh_families, sharp_among_movers,
                     families_with, families_against, quote_age_s, max_age_s=600, floor=0.85,
                     is_ceiling_on_total=False):
    """Shadow signal for one leg. All probabilities are for OUR side of the leg.

    p_ref        fair probability at the reference time (selection, or the ticket's own probability)
    p_now_book   the same leg re-priced from the current book consensus line (same model as p_ref)
    Returns a dict that matches the shadow schema; it names no price to trade, size or order verb.
    """
    if sport not in CORE:
        return {"status": "UNVERIFIED", "flags": ["NON_CORE_SPORT"], "p_adj": None}
    if p_now_book is None or n_fresh_families < MIN_FRESH_FAMILIES or quote_age_s is None or quote_age_s > max_age_s:
        return {"status": "UNVERIFIED", "flags": ["NO_FRESH_QUOTE"], "p_adj": None, "dp_book": None}
    dp = p_now_book - p_ref
    beta = BETA_AGAINST[sport] if dp < 0 else BETA_FOR[sport]
    p_adj = clip(p_ref + beta * dp)
    flags = []
    if dp <= -FLAG_PP:
        flags.append("SHARP_MOVED_AGAINST")
    quorum = families_with >= 3 and families_against <= 1 and (sharp_among_movers or families_with >= 4)
    if quorum:
        flags.append("STEAM_QUORUM")
    if is_ceiling_on_total and sport in ("nba", "ncaab") and dp <= -FLAG_PP:
        p_adj = clip(p_adj - CEILING_UP_HAIRCUT)
        flags.append("CEILING_UP_STEAM")
    if dp <= -BLOCK_PP or (dp <= -FLAG_PP and p_adj < floor):
        status = "BLOCK"
    elif dp <= -FLAG_PP:
        status = "FLAG"
    else:
        status = "PASS"
    out = {"status": status, "flags": flags, "dp_book": dp, "beta": beta, "p_adj": p_adj,
           "p_ref": p_ref, "p_now_book": p_now_book, "floor": floor, "leg_class": leg_class}
    if status == "BLOCK":
        # Standing rules: replace with a different player or game at the same rung class, never a tighter
        # rung on the same player; keep *PROT on every Kalshi YES player prop; a Dabble slip stays at 16 legs.
        out["replace_hint"] = {"rule": "different_player_same_rung_class", "keep_prot": True, "dabble_keep_16": True}
    return out


# ----------------------------------------------------------------------------- parquet loader (unexecuted)
def parquet_lines(sport, out_path):
    """Opening and closing consensus lines per family from the Odds API parquet. Needs duckdb.

    Reuses CLA-008's connect(), which defines the views gs (featured snapshots), tg (role targets), ev, eo.
    """
    if sport not in CORE:
        raise ValueError("non-core sport refused")
    sys.path.insert(0, str(HERE.parent / "CLA-008_scripts"))
    import cla008_common as c8  # noqa: E402  (read-only DuckDB over parquet, no SQLite)
    con = c8.connect()
    fam_case = " ".join(f"WHEN '{b}' THEN '{f}'" for b, f in FAMILY.items())
    sql = f"""
    WITH q AS (
      SELECT g.sport, g.event_id, g.home_team, g.away_team, t.role, g.bookmaker,
             CASE g.bookmaker {fam_case} END AS fam, g.market, g.outcome, g.point, imp(g.price) AS q,
             g.snap_ts, g.tip_ts, g.quote_ts
      FROM gs g JOIN tg t ON t.sport = g.sport AND t.event_id = g.event_id AND t.snap_raw = g.snap_raw
      WHERE g.sport = '{sport}' AND t.role IN ('open', 'close') AND g.snap_ts < g.tip_ts
    ), tot AS (
      SELECT sport, event_id, role, fam, bookmaker, any_value(home_team) AS home_team, any_value(away_team) AS away_team,
             max(CASE WHEN outcome = 'Over' THEN point END) AS line,
             max(CASE WHEN outcome = 'Over' THEN q END) AS qo, max(CASE WHEN outcome = 'Under' THEN q END) AS qu
      FROM q WHERE market = 'totals' AND fam IS NOT NULL GROUP BY ALL
    ), spr AS (
      SELECT sport, event_id, role, fam, bookmaker,
             max(CASE WHEN outcome = home_team THEN point END) AS hline,
             max(CASE WHEN outcome = home_team THEN q END) AS qh, max(CASE WHEN outcome = away_team THEN q END) AS qa
      FROM q WHERE market = 'spreads' AND fam IS NOT NULL GROUP BY ALL
    ), ml AS (
      SELECT sport, event_id, role, fam, bookmaker,
             max(CASE WHEN outcome = home_team THEN q END) AS qh, max(CASE WHEN outcome = away_team THEN q END) AS qa
      FROM q WHERE market = 'h2h' AND fam IS NOT NULL GROUP BY ALL
    )
    SELECT 'total' AS mk, sport, event_id, role, fam, line, qo / (qo + qu) AS p FROM tot WHERE qo IS NOT NULL AND qu IS NOT NULL
    UNION ALL SELECT 'spread', sport, event_id, role, fam, hline, qh / (qh + qa) FROM spr WHERE qh IS NOT NULL AND qa IS NOT NULL
    UNION ALL SELECT 'ml', sport, event_id, role, fam, NULL, qh / (qh + qa) FROM ml WHERE qh IS NOT NULL AND qa IS NOT NULL
    """
    rows = con.execute(sql).fetchall()
    # Per event and market: median line and no-vig probability over sharp families, over all families, and the
    # count of families whose own close differs from its own open by 1 pp or more in each direction.
    acc = defaultdict(lambda: defaultdict(dict))
    for mk, sp, ev, role, fam, line, p in rows:
        acc[(sp, ev, mk)][fam][role] = (line, p)
    with open(out_path, "w") as fh:
        for (sp, ev, mk), fams in sorted(acc.items()):
            both = {f: v for f, v in fams.items() if "open" in v and "close" in v}
            if len(both) < MIN_FRESH_FAMILIES:
                continue
            fh.write(json.dumps({"sp": sp, "event_id": ev, "mk": mk, "families": {
                f: {"open": v["open"], "close": v["close"], "sharp": f in SHARP} for f, v in both.items()}}) + "\n")


# ----------------------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("selftest")
    p = sub.add_parser("legs"); p.add_argument("games", nargs="+"); p.add_argument("--out", required=True)
    p = sub.add_parser("tables"); p.add_argument("legs")
    p = sub.add_parser("parquet-lines"); p.add_argument("--sport", required=True); p.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "selftest":
        games = [g for sp in CORE for g in read_jsonl(HERE / f"games_{sp}.jsonl")]
        legs = build_legs(games)
        row = next(r for r in tables(legs) if r["sp"] == "ncaab" and r["group"] == "TOT" and r["bucket"] == "AG")
        print(f"legs={len(legs)} (expect 94940)  ncaab TOT AG n={row['n']} (expect 2779) hit={row['hit']:.4f} (expect 0.8471)")
        return 0 if len(legs) == 94940 and row["n"] == 2779 else 1
    if a.cmd == "legs":
        legs = build_legs([g for path in a.games for g in read_jsonl(path)])
        with open(a.out, "w") as fh:
            for leg in legs:
                fh.write(json.dumps(leg) + "\n")
        return 0
    if a.cmd == "tables":
        for r in tables(read_jsonl(a.legs)):
            print(json.dumps(r))
        return 0
    if a.cmd == "parquet-lines":
        parquet_lines(a.sport, a.out)
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
