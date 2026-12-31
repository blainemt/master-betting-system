"""Auto-grading and lifecycle joins for research/telemetry/.

Links every candidate_leg (taken AND skipped) to its outcome via:
1. Local Kalshi settlement cache (research/accel/grader/results_cache.json)
2. Optional public Kalshi GET (/trade-api/v2/markets?tickers=...) for unsettled tickers
3. Best-effort read-only box-score lookup from data/master.db (?mode=ro) when matched.

Exposes query helpers for skipped winners, taken misses, funnel, and calibration.
"""
from __future__ import annotations

import json
import sqlite3
import urllib.parse
import urllib.request
from pathlib import Path

from .emit import DEFAULT_EVENTS_DIR, REPO_ROOT, emit_batch
from .index import DEFAULT_DB_PATH, open_ro, sync_index
from .schema import build_envelope, deterministic_id, now_pt_iso, slate_date_from_ticker

KALSHI_PUBLIC_URL = "https://api.elections.kalshi.com/trade-api/v2/markets"


def _fetch_kalshi_markets(tickers: list[str], timeout: float = 10.0) -> dict[str, str]:
    """Public GET only. Returns {ticker: result} for settled markets."""
    out: dict[str, str] = {}
    uniq = sorted({t for t in tickers if t})
    for i in range(0, len(uniq), 50):
        batch = uniq[i : i + 50]
        qs = urllib.parse.urlencode({"tickers": ",".join(batch), "limit": 100})
        req = urllib.request.Request(
            f"{KALSHI_PUBLIC_URL}?{qs}",
            headers={"User-Agent": "master-betting-telemetry/1.0"},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
        except Exception:
            continue
        for m in data.get("markets") or []:
            tk = m.get("ticker")
            res = str(m.get("result") or "").lower()
            if tk and res in ("yes", "no", "void", "scalar"):
                out[tk] = res
    return out


def auto_grade_pending(
    *,
    events_dir: str | Path = DEFAULT_EVENTS_DIR,
    db_path: str | Path = DEFAULT_DB_PATH,
    fetch_kalshi: bool = False,
    max_tickers: int = 400,
) -> dict:
    """Find candidate_legs with result='pending', check local cache + optional public Kalshi GET, emit outcomes."""
    dpath = Path(db_path)
    edir = Path(events_dir)
    if not dpath.exists():
        return {"checked": 0, "newly_graded": 0}

    conn = open_ro(dpath)
    pending = conn.execute(
        "SELECT DISTINCT ticker, side, slate_date FROM v_leg_lifecycle WHERE result = 'pending' LIMIT ?",
        (max_tickers * 2,),
    ).fetchall()
    conn.close()

    if not pending:
        return {"checked": 0, "newly_graded": 0}

    pending_tickers = sorted({r["ticker"] for r in pending})[:max_tickers]

    # Check local results_cache.json first
    resolved: dict[str, str] = {}
    cache_p = REPO_ROOT / "research" / "accel" / "grader" / "results_cache.json"
    if cache_p.exists():
        try:
            cache = json.loads(cache_p.read_text(errors="replace"))
            for tk in pending_tickers:
                info = cache.get(tk)
                res = info.get("result") if isinstance(info, dict) else info
                res_s = str(res or "").lower()
                if res_s in ("yes", "no", "void", "scalar"):
                    resolved[tk] = res_s
        except Exception:
            pass

    missing = [tk for tk in pending_tickers if tk not in resolved]
    if fetch_kalshi and missing:
        fetched = _fetch_kalshi_markets(missing)
        resolved.update(fetched)

    if not resolved:
        return {"checked": len(pending_tickers), "newly_graded": 0}

    ts = now_pt_iso()
    envelopes = []
    for r in pending:
        tk = r["ticker"]
        side = r["side"]
        res_s = resolved.get(tk)
        if not res_s:
            continue
        grade = "void" if res_s == "void" else "scalar" if res_s == "scalar" else ("hit" if res_s == side else "miss")
        envelopes.append(
            build_envelope(
                "outcome",
                {
                    "entity_type": "leg",
                    "ticker": tk,
                    "side": side,
                    "result": grade,
                    "kalshi_result": res_s,
                    "graded_at": ts,
                    "grade_source": "telemetry_auto_grade",
                },
                ts_pt=ts,
                slate_date=r["slate_date"] or slate_date_from_ticker(tk),
                source="telemetry:auto_grade",
                event_id=deterministic_id("outcome", "auto_grade", tk, side, res_s),
            )
        )

    written = emit_batch(envelopes, events_dir=edir, raise_on_error=False)
    if written:
        sync_index(edir, dpath)
    return {"checked": len(pending_tickers), "newly_graded": written}


def _canonical(conn) -> bool:
    return bool(conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='canonical_legs'"
    ).fetchone())


def _life(conn) -> str:
    return "canonical_legs" if _canonical(conn) else "v_leg_lifecycle"


def query_skipped_winners(
    slate_date: str | None = None,
    *,
    db_path: str | Path = DEFAULT_DB_PATH,
    limit: int = 100,
) -> list[dict]:
    conn = open_ro(db_path)
    try:
        view = _life(conn)
        compliant = (
            "(SELECT c.side_first_compliant FROM candidate_legs c WHERE c.event_id = canonical_legs.snapshot_event_id)"
            if view == "canonical_legs" else "side_first_compliant"
        )
        boxcol = "box_score_json, agent" if view == "canonical_legs" else "box_score_json"
        sql = f"""
        SELECT ticker, side, slate_date, sport, market_group, model_p, p_cal, ask,
               decision, skip_gate, skip_reason, result, {compliant} AS side_first_compliant, {boxcol}
        FROM {view}
        WHERE decision != 'taken' AND result = 'hit'
        """
        if view == "canonical_legs":
            sql += " AND pregame_status = 'pregame' AND ask_band = '0.85-0.95'"
        params: list = []
        if slate_date:
            sql += " AND slate_date = ?"
            params.append(slate_date)
        sql += " ORDER BY COALESCE(p_cal, model_p, ask, 0) DESC LIMIT ?"
        params.append(limit)
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def query_taken_misses(
    slate_date: str | None = None,
    *,
    db_path: str | Path = DEFAULT_DB_PATH,
    limit: int = 100,
) -> list[dict]:
    conn = open_ro(db_path)
    try:
        view = _life(conn)
        extra = (
            "box_score_json, agent"
            if view == "canonical_legs" else "side_first_compliant, box_score_json"
        )
        sql = f"""
        SELECT ticker, side, slate_date, sport, market_group, model_p, p_cal, ask,
               ticket_id, result, {extra}
        FROM {view}
        WHERE decision = 'taken' AND result = 'miss'
        """
        if view == "canonical_legs":
            sql += " AND pregame_status = 'pregame' AND ask_band = '0.85-0.95'"
        params: list = []
        if slate_date:
            sql += " AND slate_date = ?"
            params.append(slate_date)
        sql += " ORDER BY COALESCE(p_cal, model_p, ask, 0) DESC LIMIT ?"
        params.append(limit)
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def query_funnel(
    slate_date: str | None = None,
    *,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> dict:
    conn = open_ro(db_path)
    try:
        where = "WHERE slate_date = ?" if slate_date else ""
        params = [slate_date] if slate_date else []
        if _canonical(conn):
            rows = conn.execute(
                f"SELECT decision, result, pregame_status, ask_band, COUNT(*) AS n "
                f"FROM canonical_legs {where} GROUP BY decision, result, pregame_status, ask_band",
                params,
            ).fetchall()
            fn = dict(candidates=0, passed_gate=0, placed_legs=0,
                      graded_taken_legs=0, hit_taken_legs=0, graded_skipped_legs=0, hit_skipped_legs=0,
                      all_prices_graded_taken_legs=0, all_prices_hit_taken_legs=0,
                      all_prices_graded_skipped_legs=0, all_prices_hit_skipped_legs=0,
                      pregame_legs=0, excluded_nonpregame_legs=0)
            for r in rows:
                n, dec, res = r["n"], r["decision"], r["result"]
                fn["candidates"] += n
                if dec in ("taken", "passed_gate"):
                    fn["passed_gate"] += n
                if dec == "taken":
                    fn["placed_legs"] += n
                pre = r["pregame_status"] == "pregame"
                fn["pregame_legs" if pre else "excluded_nonpregame_legs"] += n
                if pre and res in ("hit", "miss"):
                    side = "taken" if dec == "taken" else "skipped"
                    fn[f"all_prices_graded_{side}_legs"] += n
                    fn[f"all_prices_hit_{side}_legs"] += n if res == "hit" else 0
                    if r["ask_band"] == "0.85-0.95":
                        fn[f"graded_{side}_legs"] += n
                        fn[f"hit_{side}_legs"] += n if res == "hit" else 0
            tw = " AND slate_date = ?" if slate_date else ""
            t = conn.execute(
                "SELECT COUNT(*) AS n, SUM(CASE WHEN has_fill=1 OR order_id IS NOT NULL THEN 1 ELSE 0 END) AS fills, "
                "SUM(COALESCE(stake,0)) AS stake, SUM(CASE WHEN stake IS NULL THEN 1 ELSE 0 END) AS missing "
                "FROM canonical_tickets WHERE status='placed'" + tw,
                params,
            ).fetchone()
            total = conn.execute(
                "SELECT COUNT(*) FROM canonical_tickets" + (" WHERE slate_date=?" if slate_date else ""), params
            ).fetchone()[0]
            fn.update(
                comparison_ask_band="0.85-0.95",
                tickets=total, tickets_placed=t["n"] or 0, fills=t["fills"] or 0,
                total_stake_usd=round(float(t["stake"] or 0.0), 2),
                tickets_without_stake=t["missing"] or 0,
            )
            return fn

        rows = conn.execute(
            f"SELECT decision, result, COUNT(*) AS n FROM v_leg_lifecycle {where} GROUP BY decision, result",
            params,
        ).fetchall()
        candidates = 0
        passed_gate = 0
        placed = 0
        hit_taken = 0
        graded_taken = 0
        hit_skipped = 0
        graded_skipped = 0
        for r in rows:
            dec, res, n = r["decision"], r["result"], r["n"]
            candidates += n
            if dec in ("taken", "passed_gate"):
                passed_gate += n
            if dec == "taken":
                placed += n
                if res in ("hit", "miss"):
                    graded_taken += n
                    if res == "hit":
                        hit_taken += n
            else:
                if res in ("hit", "miss"):
                    graded_skipped += n
                    if res == "hit":
                        hit_skipped += n

        t_where = "WHERE slate_date = ?" if slate_date else ""
        t_row = conn.execute(
            f"SELECT COUNT(*) AS n_tickets, SUM(CASE WHEN placed=1 THEN 1 ELSE 0 END) AS n_placed FROM tickets {t_where}",
            params,
        ).fetchone()
        f_row = conn.execute(
            f"SELECT COUNT(*) AS n_fills, SUM(COALESCE(all_in, 0)) AS total_stake FROM fills {t_where}",
            params,
        ).fetchone()
        return {
            "candidates": candidates,
            "passed_gate": passed_gate,
            "placed_legs": placed,
            "graded_taken_legs": graded_taken,
            "hit_taken_legs": hit_taken,
            "graded_skipped_legs": graded_skipped,
            "hit_skipped_legs": hit_skipped,
            "tickets": t_row["n_tickets"] or 0,
            "tickets_placed": t_row["n_placed"] or 0,
            "fills": f_row["n_fills"] or 0,
            "total_stake_usd": round(float(f_row["total_stake"] or 0.0), 2),
        }
    finally:
        conn.close()


def _band_of(p: float | None) -> str:
    if p is None:
        return "unscored"
    if p < 0.80:
        return "<0.80"
    if p < 0.85:
        return "0.80-0.85"
    if p < 0.90:
        return "0.85-0.90"
    if p < 0.95:
        return "0.90-0.95"
    return "0.95+"


def _canonical_calibration(rows: list[dict]) -> dict:
    from collections import Counter
    from .canonical import BANDS, ask_band

    enriched = []
    for x in rows:
        d = dict(x)
        kind = d.get("probability_kind")
        # Market-derived values are never treated as our model's predictions.
        if kind in ("market", "none"):
            pu = None
        else:
            pu = d["p_cal"] if d["p_cal"] is not None else d["model_p"]
        d["p_use"] = pu
        d["band"] = _band_of(pu)
        d["bucket"] = "taken" if d["decision"] == "taken" else "skipped"
        d["ask_band"] = ask_band(d.get("ask"))
        enriched.append(d)

    def agg(items):
        graded = [x for x in items if x["result"] in ("hit", "miss")]
        hits = sum(1 for x in graded if x["result"] == "hit")
        ps = [x["p_use"] for x in graded if x["p_use"] is not None]
        asks = [x["ask"] for x in graded if x["ask"] is not None]
        bs = [((1.0 if x["result"] == "hit" else 0.0) - x["p_use"]) ** 2
              for x in graded if x["p_use"] is not None]
        games = Counter(x.get("game_key") for x in graded if x.get("game_key"))
        n = len(graded)
        priced = [x for x in graded if x.get("ask") is not None]
        gross = sum((1 if x["result"] == "hit" else 0) - x["ask"] for x in priced)
        return {
            "total": len(items), "graded": n, "hits": hits, "misses": n - hits,
            "pending": sum(1 for x in items if x["result"] == "pending"),
            "void_or_scalar": sum(1 for x in items if x["result"] in ("void", "scalar")),
            "hit_rate": round(hits / n, 4) if n else None,
            "mean_pred": round(sum(ps) / len(ps), 4) if ps else None,
            "model_graded": len(ps),
            "mean_ask": round(sum(asks) / len(asks), 4) if asks else None,
            "brier": round(sum(bs) / len(bs), 5) if bs else None,
            "games": len(games),
            "concentration_effective_games": round(
                sum(games.values()) ** 2 / sum(v * v for v in games.values()), 1
            ) if games else None,
            "flat_one_contract_return_before_fees_usd": round(gross, 2) if priced else None,
            "own_model": {
                "graded": sum(1 for x in graded if x.get("probability_kind") == "model"),
                "hits": sum(1 for x in graded if x.get("probability_kind") == "model" and x["result"] == "hit"),
            },
        }

    def pair(items):
        return {
            "taken": agg([x for x in items if x["bucket"] == "taken"]),
            "skipped": agg([x for x in items if x["bucket"] == "skipped"]),
        }

    pre = [x for x in enriched if x.get("pregame_status") == "pregame"]
    band = [x for x in pre if x["ask_band"] == "0.85-0.95"]

    def split(key, items=None):
        groups = {}
        for x in (band if items is None else items):
            groups.setdefault(str(x.get(key) or "other"), []).append(x)
        return {k: pair(v) for k, v in sorted(groups.items())}

    by_band = split("band")
    ece_num, ece_den = 0.0, 0
    for k in by_band:
        items = [x for x in band if x["band"] == k and x["result"] in ("hit", "miss") and x["p_use"] is not None]
        if items:
            actual = sum(1 for x in items if x["result"] == "hit") / len(items)
            pred = sum(x["p_use"] for x in items) / len(items)
            ece_num += len(items) * abs(actual - pred)
            ece_den += len(items)

    boxes = Counter()
    conditions = {}
    for x in band:
        try:
            b = json.loads(x["box_score_json"]) if x.get("box_score_json") else None
        except ValueError:
            b = None
        if not isinstance(b, dict):
            if x["result"] in ("hit", "miss"):
                boxes["graded_without_box_score"] += 1
            continue
        boxes["with_box_score"] += 1
        for label, val in (
            ("blowout" if b.get("blowout") else "not_blowout", b.get("blowout")),
            ("overtime" if b.get("ot") else "regulation", b.get("ot")),
        ):
            if val is not None:
                conditions.setdefault(label, []).append(x)
        if b.get("market_kind") == "prop":
            if b.get("dnp"):
                conditions.setdefault("player_dnp", []).append(x)
            fouls = b.get("fouls")
            if fouls is not None and fouls >= 5:
                conditions.setdefault("player_5plus_fouls", []).append(x)

    overall = pair(band)
    overall["ece"] = round(ece_num / ece_den, 5) if ece_den else None
    return {
        "comparison_basis": "verified_pregame_ask_0.85_to_0.95_inclusive",
        "overall": overall,
        "by_ask_band": {k: pair([x for x in pre if x["ask_band"] == k]) for k in BANDS},
        "all_pregame_prices": pair(pre),
        "excluded_timing": {
            k: pair([x for x in enriched if x.get("pregame_status") == k])
            for k in sorted({x.get("pregame_status") or "unknown" for x in enriched})
            if k != "pregame"
        },
        "by_probability_source": split("probability_kind"),
        "by_band": by_band,
        "by_sport": split("sport"),
        "by_market": split("market_group"),
        "box_coverage": dict(boxes),
        "by_postgame_condition": {k: pair(v) for k, v in sorted(conditions.items())},
    }


def query_calibration_and_breakdowns(
    slate_date: str | None = None,
    *,
    db_path: str | Path = DEFAULT_DB_PATH,
) -> dict:
    conn = open_ro(db_path)
    try:
        where = "WHERE slate_date = ?" if slate_date else ""
        params = [slate_date] if slate_date else []
        canonical = _canonical(conn)
        if canonical:
            rows = conn.execute(
                f"""SELECT sport, market_group, decision, result, model_p, p_cal, ask,
                           ask_band, pregame_status, probability_kind, game_key, box_score_json
                    FROM canonical_legs {where}""",
                params,
            ).fetchall()
        else:
            rows = conn.execute(
                f"""
                SELECT sport, market_group, decision, result, model_p, p_cal, ask
                FROM v_leg_lifecycle
                {where}
                """,
                params,
            ).fetchall()
    finally:
        conn.close()

    if canonical:
        return _canonical_calibration([dict(r) for r in rows])

    def _agg(items):
        graded = [x for x in items if x["result"] in ("hit", "miss")]
        hits = sum(1 for x in graded if x["result"] == "hit")
        n_g = len(graded)
        ps = [x["p_use"] for x in graded if x["p_use"] is not None]
        asks = [x["ask"] for x in graded if x["ask"] is not None]
        brier_terms = [
            ((1.0 if x["result"] == "hit" else 0.0) - x["p_use"]) ** 2
            for x in graded
            if x["p_use"] is not None
        ]
        return {
            "total": len(items),
            "graded": n_g,
            "hits": hits,
            "misses": n_g - hits,
            "hit_rate": round(hits / n_g, 4) if n_g else None,
            "mean_pred": round(sum(ps) / len(ps), 4) if ps else None,
            "mean_ask": round(sum(asks) / len(asks), 4) if asks else None,
            "brier": round(sum(brier_terms) / len(brier_terms), 5) if brier_terms else None,
        }

    enriched = []
    for r in rows:
        d = dict(r)
        p_use = d["p_cal"] if d["p_cal"] is not None else (d["model_p"] if d["model_p"] is not None else d["ask"])
        d["p_use"] = p_use
        d["band"] = _band_of(p_use)
        d["bucket"] = "taken" if d["decision"] == "taken" else "skipped"
        enriched.append(d)

    def _split_by(key: str):
        groups: dict[str, dict[str, list]] = {}
        for x in enriched:
            k = str(x[key] or "other")
            groups.setdefault(k, {"taken": [], "skipped": []})
            groups[k][x["bucket"]].append(x)
        return {
            k: {"taken": _agg(v["taken"]), "skipped": _agg(v["skipped"])}
            for k, v in sorted(groups.items())
        }

    # ECE over graded legs with p_use
    band_split = _split_by("band")
    ece_num = 0.0
    ece_den = 0
    for b, buckets in band_split.items():
        if b == "unscored":
            continue
        all_b = [x for x in enriched if x["band"] == b and x["result"] in ("hit", "miss") and x["p_use"] is not None]
        if all_b:
            acc = sum(1 for x in all_b if x["result"] == "hit") / len(all_b)
            conf = sum(x["p_use"] for x in all_b) / len(all_b)
            ece_num += len(all_b) * abs(acc - conf)
            ece_den += len(all_b)

    return {
        "overall": {
            "taken": _agg([x for x in enriched if x["bucket"] == "taken"]),
            "skipped": _agg([x for x in enriched if x["bucket"] == "skipped"]),
            "ece": round(ece_num / ece_den, 5) if ece_den else None,
        },
        "by_band": band_split,
        "by_sport": _split_by("sport"),
        "by_market": _split_by("market_group"),
    }
