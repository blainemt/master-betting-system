#!/usr/bin/env python3
"""CLA-303 series tight-liquidity prototype, v2 stages (Python port).

NOT EXECUTED. The research runner refused python3 on 2026-12-27, so this file has never been
run. The tested reference is the jq text in this folder (stage_a2_pool_rows.jq,
stage_c2_build_v2.jq, stage_c3_evidence_tier.jq, stage_d2_picks_v2.jq), which ran inline and
passed tests/v2_expected.json (17 rows, 241 field checks). Run `selftest` and
test_cla303_series_tight_v2.py once before trusting this port.

Research and shadow use only: no database, no network, no orders, no RFQs. Standard library only.

What v2 adds to the CLA-264 classifier:
  * pool_rows      stage A2: a prewarm pool snapshot -> one row per leg with its own bid and ask
  * start_rule     an independent start time for every pool row; fail closed when there is none
  * build_v2       stage C2: classify pool rows, resolve standard <-> protected twins, rank rungs
  * evidence_tier  stage C3: how much graded history stands behind the row's family
  * series_table   by-series counts (read against series_table_v2.jq in the second pass on
                   Dec 27 and found to match field for field; still unexecuted)
  * picks_v2       stage D2 v2.1: shadow pick lists, safest tight rung per ladder only

Second pass, Dec 27 about 3:10 PM PT (also unexecuted): rung ranks now sort on mid instead of
p_use, and picks_v2 drops rows whose is_safest_rung is False. Both follow the jq
(stage_c2_build_v2.jq as amended, stage_d2_picks_v2_1.jq). The Dec 27 shadow file and its
pick lists are unchanged by either rule.

Known shortcuts in the jq that this port does NOT copy:
  * the jq hardcodes month 12 in slate_date; here the month comes from the ticker date token
  * the first jq text crashed on a pool row with a null start (defect S1 in
    tests/v2_results.json); the saved stage_c2_build_v2.jq was guarded at 2:45 PM PT and this
    port follows the guarded rule: the tracker start is used if there is one, otherwise the
    row fails closed with start_time_unverified, lead_min None and start_ts None
Shortcut kept for parity: Pacific wall-clock strings are converted with the offset written in
the string, falling back to -08:00 (the jq adds 28800 s unconditionally).
"""
from __future__ import annotations

import argparse
import calendar
import importlib.util
import json
import math
import os
import sys
import time
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA = "cla303.series_tight.v2"
RULE_VERSION = "cla303-v2"
TABLE_SCHEMA = "cla303.series_table.v2"
PICKS_SCHEMA = "cla303.picks_shadow.v2"
CONFLICT_MIN = 30          # pool start and tracker start may differ by at most this many minutes
PT_OFFSET_S = 28800        # Pacific standard time; the jq stage assumes it
TRACKED = ("KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT", "KXNHLPTS")
LINE_FAMILIES = ("TOTAL", "SPREAD", "TEAM_TOTAL", "MONEYLINE", "PERIOD_LINE")
MONTHS = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
          "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}
PICK_FIELDS = ("ticker", "side", "family", "sport", "game_key", "ask", "bid", "width_c", "mid",
               "p_use", "p_source", "p_twin", "start_src", "lead_min")


def _load_v1():
    """classify and pick come from the CLA-264 port: the desk-checked v1_1 copy if present."""
    for path in (os.path.join(HERE, "cla264_series_tight_v1_1.py"),
                 os.path.join(HERE, "..", "CLA-264_scripts", "cla264_series_tight.py")):
        if os.path.exists(path):
            spec = importlib.util.spec_from_file_location("cla264_series_tight_port", path)
            mod = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)
            return mod
    raise ImportError("no CLA-264 classifier port found beside this file or in ../CLA-264_scripts")


_v1 = _load_v1()
classify = _v1.classify
pick = _v1.pick


# ---------------------------------------------------------------- helpers
def jq_round(x: float) -> float:
    """jq rounds half away from zero; Python's round() rounds half to even."""
    a = abs(x)
    r = math.floor(a)
    if a - r >= 0.5:
        r += 1
    return math.copysign(float(r), x)


def r4(x: float) -> float:
    return jq_round(x * 10000) / 10000


def _utc_epoch(s: str, n: int = 19) -> int:
    """Read the first n characters of an ISO string as UTC, the way jq fromdateiso8601 does
    after "Z" is appended. n=16 gives minute precision (the pool start)."""
    fmt = "%Y-%m-%dT%H:%M:%S" if n >= 19 else "%Y-%m-%dT%H:%M"
    return calendar.timegm(time.strptime(s[:n], fmt))


def pool_start_epoch(start: Optional[str]) -> Optional[int]:
    """Pool start_utc is written with +00:00; the jq reads characters 0-15 as UTC."""
    if not start:
        return None
    return _utc_epoch(start, 16)


def tracker_start_epoch(start_ts: Optional[str]) -> Optional[int]:
    """Tracker start_ts is a Pacific wall-clock string such as 2026-12-27T16:00:00-08:00."""
    if not start_ts:
        return None
    off = PT_OFFSET_S
    tail = start_ts[19:]
    if len(tail) >= 6 and tail[0] in "+-" and tail[3] == ":":
        off = (int(tail[1:3]) * 3600 + int(tail[4:6]) * 60) * (1 if tail[0] == "-" else -1)
    return _utc_epoch(start_ts, 19) + off


def pt_string(epoch: Optional[float]) -> Optional[str]:
    if epoch is None:
        return None
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(epoch - PT_OFFSET_S)) + "-08:00"


def slate_date_of(game_key: Optional[str]) -> Optional[str]:
    """26DEC27ATLSAS -> 2026-12-27 (full month map; the jq stage hardcodes December)."""
    if not game_key or len(game_key) < 7:
        return None
    mm = MONTHS.get(game_key[2:5])
    if mm is None:
        return None
    return "20" + game_key[0:2] + "-" + mm + "-" + game_key[5:7]


def _key(r: Mapping[str, Any]) -> str:
    return str(r.get("ticker")) + ":" + str(r.get("side"))


# ---------------------------------------------------------------- stage A2
def pool_rows(snapshot: Mapping[str, Any]) -> List[Dict[str, Any]]:
    """One row per leg of a prewarm pool snapshot (data/prewarm_pool/pool_<stamp>.json)."""
    gp = str(snapshot.get("generated_pt") or "")[:19] + "-08:00"
    out = []
    for l in snapshot.get("legs") or []:
        out.append({
            "ticker": l.get("ticker"), "side": l.get("side"), "kind": l.get("kind"),
            "series": l.get("series"), "game_key": l.get("game_key"),
            "ask": l.get("side_ask"), "bid": l.get("side_bid"), "strike": l.get("floor_strike"),
            "rung": l.get("rung"), "player": l.get("player"), "leg_type": l.get("leg_type"),
            "phase": l.get("phase"), "model_p": l.get("model_p"), "sharp_p": l.get("sharp_p"),
            "start": l.get("start_utc"), "start_source": l.get("start_source"), "gen_pt": gp,
        })
    return out


# ---------------------------------------------------------------- start rule
def start_rule(pool_start: Optional[float], tracker_start: Optional[float],
               start_source: Optional[str]) -> Tuple[Optional[float], str, Optional[float], Optional[str]]:
    """Returns (start_epoch, start_src, conflict_min, block).

    start_epoch  the earlier of the two starts when the tracker has one, else the pool start
    start_src    tracker | odds_api | unverified
    conflict_min pool start minus tracker start, in minutes (None without a tracker start)
    block        start_time_unverified when no independent start exists (the pool's own phase
                 flag is not trusted: before 19:27 PT on Dec 26 it came from Kalshi's
                 occurrence_datetime, which is about three hours after the real start);
                 start_time_conflict when the two starts differ by more than 30 minutes
    """
    if tracker_start is not None:
        src = "tracker"
    elif start_source == "odds_api_commence" and pool_start is not None:
        src = "odds_api"
    else:
        src = "unverified"
    if tracker_start is not None and (pool_start is None or tracker_start < pool_start):
        st = tracker_start
    else:
        st = pool_start
    cf = None
    if tracker_start is not None and pool_start is not None:
        cf = (pool_start - tracker_start) / 60
    block = None
    if src == "unverified":
        block = "start_time_unverified"
    if cf is not None and (cf > CONFLICT_MIN or cf < -CONFLICT_MIN):
        block = "start_time_conflict"
    return st, src, cf, block


def _fail(row: Dict[str, Any], why: str) -> None:
    row["blocks"] = list(row.get("blocks") or []) + [why]
    row["kalshi_parlay_ok"] = False
    row["kalshi_parlay_ok_shadow"] = False
    row["audit"] = "FAIL"


def _tq(row: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    if row is None:
        return {"found": False}
    return {"found": True, "ticker": row.get("ticker"), "ask": row.get("ask"), "bid": row.get("bid"),
            "width_c": row.get("width_c"), "mid": row.get("mid"), "quote_class": row.get("quote_class")}


# ---------------------------------------------------------------- stage C3
def evidence_tier(row: Mapping[str, Any]) -> str:
    fam, se = row.get("family"), row.get("series")
    if fam == "PLAYER_PROP" and se in TRACKED:
        return "A_TRACKED_PROP"
    if fam == "PROT_PROP":
        return "B_PROTECTED"
    if fam in LINE_FAMILIES:
        return "C_LINE"
    return "D_UNTESTED"


# ---------------------------------------------------------------- stage C2
def build_v2(tracker_rows: Iterable[Mapping[str, Any]], pool: Iterable[Mapping[str, Any]],
             asof_epoch: float, with_tier: bool = True) -> List[Dict[str, Any]]:
    """tracker_rows: CLA-264 shadow rows (schema cla264.series_tight.v1), already classified.
    pool: rows from pool_rows(). asof_epoch: UTC epoch seconds of the as-of time.
    Output: tracker rows first, then pool rows, schema cla303.series_tight.v2."""
    T = [dict(r) for r in tracker_rows]
    P = [dict(q) for q in pool]
    tip: Dict[Any, Any] = {}
    TI: Dict[str, Mapping[str, Any]] = {}
    for r in T:
        tip[r.get("game_key")] = r.get("start_ts")
        TI[_key(r)] = r

    PR: List[Dict[str, Any]] = []
    for q in P:
        ps = pool_start_epoch(q.get("start"))
        ts = tracker_start_epoch(tip.get(q.get("game_key")))
        st, ssrc, cf, block = start_rule(ps, ts, q.get("start_source"))
        lead = (jq_round((st - asof_epoch) / 6) / 10) if st is not None else None
        c = dict(classify({"ticker": q["ticker"], "side": q["side"], "ask": q.get("ask"),
                           "bid": q.get("bid"), "model_p": q.get("model_p"), "lead_min": lead}))
        c.pop("schema", None)
        c.pop("rule_version", None)
        c.update({"src": "pool", "start_src": ssrc, "start_conflict_min": cf,
                  "slate_date": slate_date_of(c.get("game_key")), "asof_ts": pt_string(asof_epoch),
                  "quote_ts": q.get("gen_pt"), "start_ts": pt_string(st), "player": q.get("player"),
                  "sharp_p": q.get("sharp_p"), "series_monitor": {"status": "INSUFFICIENT", "n": 0}})
        if block is not None:
            _fail(c, block)
        PR.append(c)
    PI = {_key(r): r for r in PR}

    rows: List[Dict[str, Any]] = []
    for r in T:
        o = {k: v for k, v in r.items() if k not in ("schema", "rule_version")}
        o.update({"src": "tracker", "start_src": "tracker", "start_conflict_min": None, "sharp_p": None})
        tw = o.get("prot_twin_ticker")
        o["twin"] = _tq(PI.get(tw + ":yes")) if tw is not None else None
        rows.append(o)
    for c in PR:
        tw = c.get("std_twin_ticker")
        c["twin"] = _tq(TI.get(tw + ":" + str(c.get("side")))) if tw is not None else None
        rows.append(c)

    for o in rows:
        tw = o.get("twin")
        prot = o.get("family") == "PROT_PROP" and tw is not None and bool(tw.get("found"))
        if prot and tw.get("mid") is not None and o.get("ask") is not None:
            o["prot_premium_c"] = jq_round((o["ask"] - tw["mid"]) * 1000) / 10
        else:
            o["prot_premium_c"] = None
        o["p_twin"] = tw.get("mid") if (prot and tw.get("quote_class") == "TIGHT") else None

    ladders: Dict[Any, List[Dict[str, Any]]] = {}
    for o in rows:
        if o.get("quote_class") == "TIGHT":
            ladders.setdefault(o.get("ladder_key"), []).append(o)
    rk: Dict[str, Dict[str, int]] = {}
    for lk in sorted(ladders, key=lambda k: (k is not None, str(k))):
        # Rank on the book's own mid, not p_use. The Protected band offset is not monotone in
        # the ask (89c/86c gives 0.844, 91c/88c gives 0.842), so p_use can put the riskier
        # rung first. Mid equals p_use on every tight row that is not a Protected YES under 96c.
        grp = sorted(ladders[lk], key=lambda x: (-x["mid"], x["ticker"]))
        for i, x in enumerate(grp):
            rk[_key(x)] = {"rank": i + 1, "n": len(grp)}

    out: List[Dict[str, Any]] = []
    for o in rows:
        k = rk.get(_key(o))
        row = {"schema": SCHEMA, "rule_version": RULE_VERSION}
        row.update(o)
        row["rung_rank"] = k["rank"] if k else None
        row["ladder_rungs"] = k["n"] if k else None
        row["is_safest_rung"] = (k["rank"] == 1) if k else None
        if with_tier:
            row["evidence_tier"] = evidence_tier(row)
        out.append(row)
    return out


# ---------------------------------------------------------------- series table
def series_table(rows: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    """By-series table. Read against series_table_v2.jq on Dec 27 (second pass): grouping,
    in_band, the four price floors and the three means match the jq. Not executed."""
    rs = list(rows)
    by: Dict[str, List[Mapping[str, Any]]] = {}
    for r in rs:
        by.setdefault(str(r.get("series")), []).append(r)
    table = []
    for se in sorted(by):
        g = by[se]
        tight = [r for r in g if r.get("quote_class") == "TIGHT"]

        def floor_n(f: float) -> int:
            return sum(1 for r in tight if r["ask"] >= f - 0.0001)

        def mean(vals: List[float]) -> Optional[float]:
            if not vals:
                return None
            acc = 0.0
            for v in vals:
                acc += v
            return r4(acc / len(vals))

        table.append({
            "series": se, "sport": g[0].get("sport"), "family": g[0].get("family"),
            "evidence_tier": g[0].get("evidence_tier") or evidence_tier(g[0]), "src": g[0].get("src"),
            "legs": len(g), "games": len({r.get("game_key") for r in g}),
            "in_band": sum(1 for r in g if r.get("ask") is not None and 0.7999 <= r["ask"] <= 0.9801),
            "tight_80": floor_n(0.80), "tight_85": floor_n(0.85), "tight_90": floor_n(0.90),
            "tight_95": floor_n(0.95),
            "tight_yes": sum(1 for r in tight if r.get("side") == "yes"),
            "tight_no": sum(1 for r in tight if r.get("side") == "no"),
            "wide_5_7c": sum(1 for r in g if r.get("quote_class") == "WIDE_5_7C"),
            "wide_8c": sum(1 for r in g if r.get("quote_class") == "WIDE_BID_BACKED"),
            "start_unverified": sum(1 for r in g if r.get("start_src") == "unverified"),
            "kalshi_parlay_ok": sum(1 for r in g if r.get("kalshi_parlay_ok")),
            "kalshi_parlay_ok_shadow": sum(1 for r in g if r.get("kalshi_parlay_ok_shadow")),
            "mean_tight_width_c": mean([r["width_c"] for r in tight]),
            "mean_tight_p_use": mean([r["p_use"] for r in tight]),
            "half_spread_cost": mean([math.log(r["ask"] / r["mid"]) for r in tight]),
        })
    return {"schema": TABLE_SCHEMA, "slate_date": rs[0].get("slate_date") if rs else None,
            "asof_ts": rs[0].get("asof_ts") if rs else None, "rows": table}


# ---------------------------------------------------------------- stage D2
def _prod(legs: List[Mapping[str, Any]], field: str) -> float:
    p = 1.0
    for l in legs:
        p = p * l[field]
    return r4(p)


def _slim(res: Mapping[str, Any]) -> Dict[str, Any]:
    legs = list(res["legs"])
    return {"status": res["status"], "n": res["n"], "prod_p_use": _prod(legs, "p_use"),
            "prod_ask": _prod(legs, "ask"), "prod_mid": _prod(legs, "mid"),
            "n_skipped": len(res["skipped"]), "legs": [{f: l.get(f) for f in PICK_FIELDS} for l in legs]}


def picks_v2(rows: Iterable[Mapping[str, Any]]) -> Dict[str, Any]:
    """Shadow pick lists. Never an order: Dabble slips are placed by hand and are 16 legs or
    nothing (exact=True); Kalshi lists take one leg per game."""
    rs = list(rows)

    def run(el, k: int, maxg: int, exact: bool) -> Dict[str, Any]:
        # stage_d2_picks_v2_1.jq: only the safest tight rung of a ladder is a candidate, so a
        # capped safest rung blocks the player instead of passing the slot to a tighter rung.
        return _slim(pick([dict(r, eligible=bool(el(r)) and r.get("is_safest_rung") is not False)
                           for r in rs], k, maxg, exact))

    lines = ("TOTAL", "SPREAD", "TEAM_TOTAL")
    return {
        "schema": PICKS_SCHEMA,
        "slate_date": "2026-12-27" if not rs else (rs[0].get("slate_date")),
        "asof_ts": rs[0].get("asof_ts") if rs else None,
        "graded": False,
        "dabble16_ref": run(lambda r: r.get("src") == "tracker" and r.get("dabble_ref_ok"), 16, 4, True),
        "kalshi8_all_ok": run(lambda r: r.get("kalshi_parlay_ok"), 8, 1, False),
        "kalshi8_shadow_ok": run(lambda r: r.get("kalshi_parlay_ok_shadow"), 8, 1, False),
        "prot_anchors_96c": run(lambda r: r.get("kalshi_parlay_ok_shadow") and r.get("family") == "PROT_PROP", 8, 1, False),
        "line_boosters": run(lambda r: r.get("kalshi_parlay_ok") and r.get("family") in lines, 8, 1, False),
    }


# ---------------------------------------------------------------- expectations (shared with the tests)
def getpath(row: Optional[Mapping[str, Any]], path: str) -> Any:
    cur: Any = row
    for part in path.split("."):
        if not isinstance(cur, Mapping):
            return None
        cur = cur.get(part)
    return cur


def same(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) < 1e-9
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, Mapping) and isinstance(b, Mapping):
        return set(a) == set(b) and all(same(a[k], b[k]) for k in a)
    return a == b


def check_expectations(rows: Iterable[Mapping[str, Any]], expected: Iterable[Mapping[str, Any]]) -> List[Dict[str, Any]]:
    """Same checks as the jq checker in README.md. Returns the list of failures."""
    idx = {_key(r): r for r in rows}
    bad: List[Dict[str, Any]] = []
    for e in expected:
        row = idx.get(e["key"])
        if row is None:
            bad.append({"id": e["id"], "k": "row", "want": "present", "got": None})
            continue
        for k, want in (e.get("exp") or {}).items():
            got = getpath(row, k)
            if not same(got, want):
                bad.append({"id": e["id"], "k": k, "want": want, "got": got})
        for k, want in (e.get("contains") or {}).items():
            if want not in (row.get(k) or []):
                bad.append({"id": e["id"], "k": k, "want_contains": want, "got": row.get(k)})
        for k, want in (e.get("lacks") or {}).items():
            if want in (row.get(k) or []):
                bad.append({"id": e["id"], "k": k, "want_lacks": want, "got": row.get(k)})
    return bad


# ---------------------------------------------------------------- CLI
def _read_jsonl(path: str) -> List[Dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def selftest() -> int:
    fx = _read_jsonl(os.path.join(HERE, "tests", "v2_fixture_in.jsonl"))
    with open(os.path.join(HERE, "tests", "v2_expected.json"), "r", encoding="utf-8") as fh:
        expected = json.load(fh)
    rows = build_v2([r for r in fx if "schema" in r], [r for r in fx if "kind" in r],
                    _utc_epoch("2026-12-27T16:15:00"))
    bad = check_expectations(rows, expected)
    print(json.dumps({"n": len(expected), "fail": bad}, indent=1))
    return 1 if bad else 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="CLA-303 series tight-liquidity v2 (shadow only)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="write the v2 shadow rows")
    b.add_argument("--tracker", required=True, help="CLA-264 shadow rows (jsonl)")
    b.add_argument("--pool", required=True, help="pool rows from stage A2 (jsonl) or a raw pool snapshot (json)")
    b.add_argument("--asof-utc", required=True, help="as-of time, e.g. 2026-12-27T16:15:00")
    b.add_argument("--out", required=True)
    b.add_argument("--table-out")
    b.add_argument("--picks-out")
    sub.add_parser("selftest", help="run tests/v2_expected.json against tests/v2_fixture_in.jsonl")
    args = ap.parse_args(argv)
    if args.cmd == "selftest":
        return selftest()
    if args.pool.endswith(".jsonl"):
        pool = _read_jsonl(args.pool)
    else:
        with open(args.pool, "r", encoding="utf-8") as fh:
            pool = pool_rows(json.load(fh))
    rows = build_v2(_read_jsonl(args.tracker), pool, _utc_epoch(args.asof_utc))
    with open(args.out, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, separators=(",", ":"), ensure_ascii=False) + "\n")
    if args.table_out:
        with open(args.table_out, "w", encoding="utf-8") as fh:
            json.dump(series_table(rows), fh)
    if args.picks_out:
        with open(args.picks_out, "w", encoding="utf-8") as fh:
            json.dump(picks_v2(rows), fh)
    print(json.dumps({"rows": len(rows), "pool": sum(1 for r in rows if r["src"] == "pool"),
                      "kalshi_parlay_ok": sum(1 for r in rows if r.get("kalshi_parlay_ok"))}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
