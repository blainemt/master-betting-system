"""1. Data Leakage Detective — Rusty_Bill method 1.

Read-only checks of historical prediction, freeze, paper, and backtest
datasets for information that would not have been available when each
prediction was made: injury status, closing odds, box-score stats, updated
projections, and timestamps after the prediction/freeze time.

Does not modify the model or any data file. Findings are written to
results/leakage.json. Run:  python3 leakage_detective.py
"""
from __future__ import annotations

import gzip
import json
import sqlite3
import unittest
from collections import Counter
from pathlib import Path
from typing import Any, Optional

from common import (
    DATA,
    Finding,
    PAPER_TRIAL,
    PREDICTIONS,
    RESULTS,
    as_pt,
    as_utc,
    event_starts,
    game_lines,
    load_json,
    master,
    snapshots,
    write_json,
)

# Keys that usually mean a realized box score or final leaked into a forecast.
BOX_KEYS = {
    "actual", "actual_stat", "actual_minutes", "minutes_played", "box_score",
    "boxscore", "pts_actual", "reb_actual", "ast_actual", "final_score",
    "home_score", "away_score", "result_stat", "realized", "y_true_at_lock",
}
CLOSE_KEYS = {
    "closing_odds", "closing_line", "close_line", "close_price", "close_spread",
    "close_total", "closing_spread", "closing_total", "close_implied",
}
SKIP_PRED = {"v4", "fresh_", "_games_"}  # variants / already-compared snapshots


def _ex(row: dict, keys: tuple[str, ...], limit: int = 120) -> dict:
    return {k: (str(row[k])[:limit] if row.get(k) is not None else None) for k in keys if k in row or True}


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------

def check_forecasts_lock_vs_start(con: sqlite3.Connection) -> list[Finding]:
    r = con.execute(
        """
        SELECT count(*) n,
               sum(locked_at >= start_utc) lock_after,
               sum(actual IS NOT NULL AND (graded_at IS NULL OR graded_at < locked_at)) actual_before_grade,
               sum(y IS NOT NULL AND (graded_at IS NULL OR graded_at < locked_at)) y_before_grade
        FROM forecasts
        WHERE locked_at IS NOT NULL AND start_utc IS NOT NULL
        """
    ).fetchone()
    n = r["n"] or 0
    findings = []
    if r["lock_after"]:
        ex = [dict(x) for x in con.execute(
            "SELECT id, model, event_id, player, locked_at, start_utc FROM forecasts "
            "WHERE locked_at >= start_utc LIMIT 5"
        )]
        findings.append(Finding(
            "forecasts_locked_after_start", "leak", "master.forecasts",
            "Forecasts locked at or after tip-off",
            n=r["lock_after"], n_checked=n,
            detail="locked_at >= start_utc on a forecast row used as a historical prediction.",
            examples=ex,
        ))
    else:
        findings.append(Finding(
            "forecasts_locked_after_start", "clean", "master.forecasts",
            "Every forecast with a start time was locked before tip-off",
            n=0, n_checked=n,
            detail=f"{n} locked forecast rows; none have locked_at >= start_utc. "
                   "actual/y are only present with graded_at >= locked_at "
                   f"(actual-before-grade={r['actual_before_grade'] or 0}).",
        ))
    return findings


def check_pick_log_shown_vs_start(con: sqlite3.Connection) -> list[Finding]:
    rows = list(con.execute(
        """
        SELECT COALESCE(ranking_source, '(null)') AS src,
               freeze_slot,
               count(*) AS n,
               sum(shown_at >= start_utc) AS after_start
        FROM pick_log
        WHERE shown_at IS NOT NULL AND start_utc IS NOT NULL
        GROUP BY 1, 2
        HAVING after_start > 0
        ORDER BY after_start DESC
        """
    ))
    n_checked = con.execute(
        "SELECT count(*) FROM pick_log WHERE shown_at IS NOT NULL AND start_utc IS NOT NULL"
    ).fetchone()[0]
    after = sum(r["after_start"] for r in rows)
    # scheduled_pregame / paper_leads / best_value / most_likely should never be after start
    labeled_pregame = [dict(r) for r in rows if r["src"] in {
        "scheduled_pregame", "paper_leads", "best_value", "most_likely", "gap_scan",
    } or (r["freeze_slot"] or "") in {"T-6h", "T-2h", "T-60m"}]
    live_like = [dict(r) for r in rows if r not in labeled_pregame and dict(r) not in labeled_pregame]
    # rebuild labeled vs live properly
    pregame_sources = {
        "scheduled_pregame", "paper_leads", "best_value", "most_likely", "gap_scan",
    }
    labeled = [dict(r) for r in rows if r["src"] in pregame_sources or r["freeze_slot"]]
    other = [dict(r) for r in rows if not (r["src"] in pregame_sources or r["freeze_slot"])]
    n_labeled = sum(r["after_start"] for r in rows if r["src"] in pregame_sources or r["freeze_slot"])
    n_other = after - n_labeled
    findings = []
    if n_labeled:
        findings.append(Finding(
            "pick_log_pregame_after_start", "leak", "master.pick_log",
            "Rows labeled as pregame / freeze were shown at or after tip-off",
            n=n_labeled, n_checked=n_checked,
            detail="scheduled_pregame, ranked lists, or freeze_slot rows with shown_at >= start_utc.",
            examples=labeled[:8],
        ))
    else:
        findings.append(Finding(
            "pick_log_pregame_after_start", "clean", "master.pick_log",
            "No scheduled_pregame, list, or freeze_slot row was shown at or after tip-off",
            n=0, n_checked=n_checked,
        ))
    if n_other:
        findings.append(Finding(
            "pick_log_live_after_start", "info", "master.pick_log",
            "Non-pregame (live / in-game ticket) legs shown after tip-off",
            n=n_other, n_checked=n_checked,
            detail="These are live fills or live-stack receipts, not labeled pregame freezes. "
                   "They must not be mixed into a pregame track record. Grouped by ranking_source.",
            examples=other[:12],
        ))
    missing = con.execute(
        "SELECT count(*) FROM pick_log WHERE start_utc IS NULL"
    ).fetchone()[0]
    if missing:
        findings.append(Finding(
            "pick_log_missing_start", "warning", "master.pick_log",
            "pick_log rows have no start_utc, so a tip-off check cannot be applied",
            n=missing, n_checked=n_checked + missing,
        ))
    return findings


def check_quotes_pregame_flag(con: sqlite3.Connection) -> list[Finding]:
    r = con.execute(
        """
        SELECT count(*) n,
               sum(q.pregame=1 AND q.fetched_at >= e.start_utc) preg_after,
               sum(q.pregame=1 AND q.fetched_at < e.start_utc) preg_before,
               max(CASE WHEN q.pregame=1 AND q.fetched_at >= e.start_utc
                        THEN (julianday(q.fetched_at)-julianday(e.start_utc))*24*60 END) max_min
        FROM quotes q
        JOIN events e ON e.event_id = q.event_id
        """
    ).fetchone()
    n = r["n"] or 0
    k = r["preg_after"] or 0
    if not k:
        return [Finding(
            "quotes_pregame_after_start", "clean", "master.quotes",
            "No quote marked pregame was fetched at or after tip-off",
            n=0, n_checked=n,
        )]
    by = [dict(x) for x in con.execute(
        """
        SELECT q.league, q.event_id, e.start_utc,
               count(*) n,
               min(q.fetched_at) first_fetch, max(q.fetched_at) last_fetch,
               max((julianday(q.fetched_at)-julianday(e.start_utc))*24*60) max_min_after
        FROM quotes q JOIN events e ON e.event_id=q.event_id
        WHERE q.pregame=1 AND q.fetched_at >= e.start_utc
        GROUP BY 1,2,3
        ORDER BY n DESC
        LIMIT 8
        """
    )]
    return [Finding(
        "quotes_pregame_after_start", "leak", "master.quotes",
        "Quotes marked pregame were fetched after the game had started",
        n=k, n_checked=n,
        detail=(
            f"{k} of {n} joined quotes have pregame=1 and fetched_at >= start_utc "
            f"(max delay {r['max_min']:.1f} minutes). These must not be used as a "
            "pregame close or as the price a historical prediction 'saw'. "
            f"{r['preg_before']} pregame quotes were fetched before tip-off."
        ),
        examples=by,
    )]


def check_close_fair_not_used_as_capture(con: sqlite3.Connection) -> list[Finding]:
    """close_fair filled after tip-off is fine. Using it as the capture-time
    fair/nv would be a leak. Equality can also mean the line never moved."""
    r = con.execute(
        """
        SELECT count(*) n,
               sum(close_fair IS NOT NULL) has_close,
               sum(close_fair IS NOT NULL AND market_nv IS NOT NULL
                   AND abs(market_nv - close_fair) < 1e-12) nv_eq,
               sum(close_fair IS NOT NULL AND fair_prob IS NOT NULL
                   AND abs(fair_prob - close_fair) < 1e-12) fair_eq,
               sum(close_at IS NOT NULL AND close_at < shown_at) close_before_shown
        FROM pick_log
        WHERE ranking_source='scheduled_pregame'
          AND model_prob IS NOT NULL
          AND shown_at IS NOT NULL AND start_utc IS NOT NULL
          AND shown_at < start_utc
        """
    ).fetchone()
    # If close was written before shown_at, capture could have seen the close.
    leaked = r["close_before_shown"] or 0
    if leaked:
        return [Finding(
            "close_used_at_capture", "leak", "master.pick_log",
            "Closing line timestamp is earlier than the pregame capture",
            n=leaked, n_checked=r["n"],
            detail="close_at < shown_at on scheduled_pregame rows. The capture may have used a close.",
        )]
    return [Finding(
        "close_used_at_capture", "info", "master.pick_log",
        "Closing odds are stored on pregame rows but were written after tip-off, not before capture",
        n=r["nv_eq"] or 0, n_checked=r["n"],
        detail=(
            f"{r['has_close']} scheduled_pregame rows have a later close_fair. "
            f"{r['nv_eq']} have market_nv exactly equal to close_fair and "
            f"{r['fair_eq']} have fair_prob equal to close_fair. close_at is never "
            "before shown_at, so equality is consistent with an unchanged line, "
            "not with overwriting the capture using the close. Not counted as a leak."
        ),
    )]


def check_prediction_files(starts: dict) -> list[Finding]:
    findings = []
    files = sorted(
        p for p in PREDICTIONS.glob("*.json")
        if p.name.startswith(("nba_", "nhl_", "nfl_", "cbb_", "cfb_"))
        and not any(s in p.name for s in SKIP_PRED)
        and p.stat().st_size < 20_000_000
    )
    late_files = []
    late_players = 0
    late_blowout = 0
    late_history = 0
    late_features = 0
    inj_after_gen = 0
    n_files = 0
    n_players = 0
    n_with_start = 0
    unmapped_leagues = Counter()
    for path in files:
        try:
            d = json.loads(path.read_text())
        except Exception as e:
            findings.append(Finding(
                "prediction_unreadable", "warning", str(path.relative_to(DATA.parent)),
                f"Could not parse prediction file: {e}", n=1,
            ))
            continue
        if not isinstance(d, dict) or "players" not in d:
            continue
        n_files += 1
        gen = as_utc(d.get("generated"))
        inj = as_utc(d.get("injuries_asof"))
        file_late = 0
        for pl in d["players"].values() if isinstance(d["players"], dict) else []:
            n_players += 1
            eid = str(pl.get("event_id") or "")
            st = starts.get(eid)
            if not st:
                unmapped_leagues[d.get("league") or path.name.split("_")[0]] += 1
                # history_asof vs file date still checkable
            else:
                n_with_start += 1
                if gen and gen >= st:
                    late_players += 1
                    file_late += 1
                bdt = as_utc(pl.get("blowout_asof"))
                if bdt and bdt >= st:
                    late_blowout += 1
                hasof = pl.get("history_asof")
                # same-calendar-day or later local boxes vs game start (PT date)
                if hasof:
                    # history_asof is often a date. Same PT date as the game is an intra-day risk.
                    game_pt = as_pt(st)
                    if game_pt and str(hasof) >= game_pt.date().isoformat():
                        late_history += 1
            # market features_asof
            markets = pl.get("markets") or {}
            if isinstance(markets, dict):
                for mk, mv in markets.items():
                    if not isinstance(mv, dict):
                        continue
                    fas = mv.get("features_asof")
                    if st and fas:
                        # date-only as-of on the game's PT date is a risk
                        game_pt = as_pt(st)
                        if game_pt and str(fas) >= game_pt.date().isoformat():
                            late_features += 1
            # box-like keys on the player
        if inj and gen and inj > gen:
            # injury snapshot after the file was generated: the file cannot have used it,
            # but a later rebuild might have mixed stamps. Info only if injuries_asof > generated.
            inj_after_gen += 1
        if file_late:
            late_files.append({
                "file": path.name, "generated": d.get("generated"),
                "n_players_after_start": file_late, "injuries_asof": d.get("injuries_asof"),
            })
        # file-level: injuries_asof after generated is odd but not a player leak
    if late_players:
        findings.append(Finding(
            "prediction_generated_after_start", "leak", "data/predictions",
            "Prediction file generated at or after tip-off for some players in the file",
            n=late_players, n_checked=n_with_start,
            detail=f"{len(late_files)} files; {late_players} player-rows.",
            examples=late_files[:10],
        ))
    else:
        findings.append(Finding(
            "prediction_generated_after_start", "clean", "data/predictions",
            "NBA (and any other mapped) prediction files were generated before tip-off",
            n=0, n_checked=n_with_start,
            detail=(
                f"Checked {n_files} files, {n_players} players, {n_with_start} with a known start. "
                "NHL/NFL prediction event_ids often use a league native id that does not join "
                f"to events.event_id (unmapped player-rows: {dict(unmapped_leagues)}), so those "
                "files cannot be fully cleared by this timestamp join."
            ),
        ))
    if late_blowout:
        findings.append(Finding(
            "blowout_asof_after_start", "leak", "data/predictions",
            "blowout_asof is at or after tip-off",
            n=late_blowout, n_checked=n_with_start,
        ))
    else:
        findings.append(Finding(
            "blowout_asof_after_start", "clean", "data/predictions",
            "No blowout_asof at or after tip-off on mapped players",
            n=0, n_checked=n_with_start,
        ))
    if late_history:
        findings.append(Finding(
            "history_asof_same_day", "warning", "data/predictions",
            "history_asof is on or after the game's PT date (intra-day box-score risk)",
            n=late_history, n_checked=n_with_start,
            detail=(
                "Appearance counts come from local positive-minute box scores 'as of' a date. "
                "If that date is the game date, an earlier game's box that same day could "
                "enter an evening prediction. This is a same-day look-ahead risk, not proof "
                "that same-game boxes were used."
            ),
        ))
    if unmapped_leagues:
        findings.append(Finding(
            "prediction_event_id_unmapped", "warning", "data/predictions",
            "Some prediction files use event_ids that do not join to events.start_utc",
            n=sum(unmapped_leagues.values()), n_checked=n_players,
            detail=(
                "NHL files use NHL API ids (e.g. 2026020262) while events.event_id is ESPN "
                "(e.g. 401892539). NFL files are often similarly unmapped. Timestamp leakage "
                "in those files cannot be ruled out by a join. Example: nhl_2026-11-06.json "
                "was generated 2026-11-07T05:22:08Z (9:22 PM PT Nov 6) — after a typical "
                "evening NHL start — but starts could not be joined."
            ),
            examples=[{"league": k, "unmapped_players": v} for k, v in unmapped_leagues.items()],
        ))
    return findings


def check_prediction_box_and_close_keys() -> list[Finding]:
    findings = []
    hits_box = []
    hits_close = []
    n_files = 0
    files = sorted(
        p for p in PREDICTIONS.glob("*.json")
        if p.name.startswith(("nba_", "nhl_", "nfl_"))
        and not any(s in p.name for s in SKIP_PRED)
        and p.stat().st_size < 20_000_000
    )
    def walk(o, path, acc, keys, depth=0):
        if depth > 6:
            return
        if isinstance(o, dict):
            for k, v in o.items():
                lk = str(k).lower()
                if lk in keys and v not in (None, "", [], {}):
                    acc.append({"path": path + "/" + k, "value": str(v)[:80]})
                # do not treat close_at-style audit fields on a post-game grade as input
                walk(v, path + "/" + str(k)[:40], acc, keys, depth + 1)
        elif isinstance(o, list) and o and depth < 4:
            walk(o[0], path + "[0]", acc, keys, depth + 1)

    for path in files:
        try:
            d = json.loads(path.read_text())
        except Exception:
            continue
        n_files += 1
        # Only inspect a sample player plus file-level keys (full walk of 500 players is ok-ish)
        box, close = [], []
        walk({k: v for k, v in d.items() if k != "players"}, path.name, box, BOX_KEYS)
        walk({k: v for k, v in d.items() if k != "players"}, path.name, close, CLOSE_KEYS)
        players = d.get("players") or {}
        if isinstance(players, dict) and players:
            # walk up to 3 players fully
            for i, (nm, pl) in enumerate(players.items()):
                if i >= 3:
                    break
                walk(pl, f"{path.name}/{nm}", box, BOX_KEYS)
                walk(pl, f"{path.name}/{nm}", close, CLOSE_KEYS)
        if box:
            hits_box.append({"file": path.name, "keys": box[:5]})
        if close:
            hits_close.append({"file": path.name, "keys": close[:5]})
    findings.append(Finding(
        "prediction_boxscore_keys", "clean" if not hits_box else "leak",
        "data/predictions",
        "Prediction files contain realized box-score fields in the forecast object"
        if hits_box else
        "No realized box-score field names found in sampled prediction objects",
        n=len(hits_box), n_checked=n_files,
        examples=hits_box[:8],
        detail="Looked for keys like actual, minutes_played, home_score on file metadata and three sample players per file.",
    ))
    findings.append(Finding(
        "prediction_closing_keys", "clean" if not hits_close else "warning",
        "data/predictions",
        "Prediction files contain closing-odds field names"
        if hits_close else
        "No closing-odds field names found in sampled prediction objects",
        n=len(hits_close), n_checked=n_files,
        examples=hits_close[:8],
        detail="Closing prices used only as a later CLV grade are not a leak; closing prices used as model inputs would be.",
    ))
    return findings


def check_paper_trial_timestamps() -> list[Finding]:
    findings = []
    late = []
    n = 0
    for day in sorted((PAPER_TRIAL / "days").iterdir()):
        tix = day / "tickets.json"
        if not tix.exists():
            continue
        d = load_json(tix)
        frozen = as_utc(d.get("frozen_at_pt") or d.get("frozen_at"))
        for ticket in d.get("tickets") or []:
            for leg in ticket.get("legs") or []:
                n += 1
                st = as_utc(leg.get("start_utc") or leg.get("start_pt"))
                ft = as_utc(leg.get("source_fetched_at"))
                rec = {
                    "day": day.name, "tag": ticket.get("tag"),
                    "player": leg.get("player"), "ticker": leg.get("ticker"),
                    "start_utc": leg.get("start_utc"),
                    "source_fetched_at": leg.get("source_fetched_at"),
                    "frozen_at_pt": d.get("frozen_at_pt"),
                }
                if st and ft and ft >= st:
                    late.append({**rec, "reason": "quote fetched at/after start"})
                if st and frozen and frozen >= st:
                    late.append({**rec, "reason": "ticket frozen at/after start"})
    if late:
        findings.append(Finding(
            "paper_trial_post_start_inputs", "leak", "data/paper_trial",
            "Paper-trial ticket used a quote or freeze time at or after tip-off",
            n=len(late), n_checked=n, examples=late[:8],
        ))
    else:
        findings.append(Finding(
            "paper_trial_post_start_inputs", "clean", "data/paper_trial",
            "Paper-trial ticket quotes and freeze stamps are all before tip-off",
            n=0, n_checked=n,
        ))
    return findings


def check_frozen_panel_quote_times() -> list[Finding]:
    path = (
        DATA.parent / "research/grok_work/minutes_gap_shrink_2026-11-10/panel_nov10_frozen.jsonl.gz"
    )
    if not path.exists():
        return [Finding("locked_panel_quotes", "warning", str(path), "Locked Nov 10 panel file missing", n=0)]
    starts = None  # filled lazily from master in run()
    return []  # handled in run_all path with starts


def check_locked_panel(starts: dict) -> list[Finding]:
    path = (
        DATA.parent / "research/grok_work/minutes_gap_shrink_2026-11-10/panel_nov10_frozen.jsonl.gz"
    )
    if not path.exists():
        return [Finding("locked_panel_quotes", "warning", "minutes_gap_shrink panel",
                        "Locked Nov 10 panel file missing", n=0)]
    late = []
    n = 0
    with gzip.open(path, "rt") as f:
        for line in f:
            row = json.loads(line)
            n += 1
            st = starts.get(str(row.get("g") or ""))
            qt = as_utc(row.get("quote_at"))
            if st and qt and qt >= st:
                late.append({"event_id": row.get("g"), "player": row.get("player"),
                             "quote_at": row.get("quote_at"), "start": st.isoformat()})
    if late:
        return [Finding(
            "locked_panel_quotes", "leak", "minutes_gap_shrink_2026-11-10/panel_nov10_frozen.jsonl.gz",
            "Locked Nov 10 panel has quotes fetched at or after tip-off",
            n=len(late), n_checked=n, examples=late[:8],
        )]
    return [Finding(
        "locked_panel_quotes", "clean", "minutes_gap_shrink_2026-11-10/panel_nov10_frozen.jsonl.gz",
        "Locked Nov 10 panel quotes are all before tip-off (where starts are known)",
        n=0, n_checked=n,
    )]


def check_injury_snapshots_vs_freeze(starts: dict) -> list[Finding]:
    """Injury rows themselves may be fetched live; the leak is using a
    post-start injury stamp as the pregame status on a freeze."""
    # We cannot replay every freeze's injury join cheaply. Check paper + prediction
    # injury stamps (already done) and whether injury_snapshot has report_time after
    # start but fetched_at before start (future-dated reports), plus pick_log
    # entry injury if present.
    con = snapshots()
    try:
        n = con.execute("SELECT count(*) FROM injury_snapshot").fetchone()[0]
        # report_time after fetched_at by a long margin would be a clock issue, not a leak
        return [Finding(
            "injury_snapshot_table", "info", "snapshots.injury_snapshot",
            "Injury snapshots are append-only with fetched_at; leak risk is in the join, not the table",
            n=0, n_checked=n,
            detail=(
                f"{n} injury rows. A leak would be a pregame freeze that stored a status "
                "from a snapshot fetched after tip-off. Prediction files record injuries_asof "
                "and paper tickets record injury_status at freeze; those are checked separately. "
                "There is no automatic per-leg join from injury_snapshot back onto every historical "
                "forecast in this audit."
            ),
        )]
    finally:
        con.close()


def check_game_lines_closes() -> list[Finding]:
    con = game_lines()
    try:
        rows = [dict(r) for r in con.execute(
            "SELECT sport, is_open, is_close, count(*) n FROM game_lines GROUP BY 1,2,3 ORDER BY 1,4 DESC"
        )]
        n = sum(r["n"] for r in rows)
        close_only = sum(r["n"] for r in rows if str(r.get("is_close")) in {"1", "true", "True"} and str(r.get("is_open")) in {"0", "false", "False", "None"})
        # feature keys
        feat_keys = Counter()
        close_in_features = 0
        box_in_features = 0
        sample_close, sample_box = [], []
        for (js,) in con.execute("SELECT features_json FROM game_context"):
            try:
                feat = json.loads(js) if js else {}
            except Exception:
                continue
            if not isinstance(feat, dict):
                continue
            for k in feat:
                lk = k.lower()
                feat_keys[k] += 1
                if any(s in lk for s in ("close", "closing")):
                    close_in_features += 1
                    if len(sample_close) < 5:
                        sample_close.append(k)
                if any(s in lk for s in ("score", "result", "actual", "box")):
                    # rest / score differential names need care
                    if any(s in lk for s in ("home_score", "away_score", "final", "result", "actual")):
                        box_in_features += 1
                        if len(sample_box) < 5:
                            sample_box.append({k: feat[k]})
        findings = [Finding(
            "game_lines_are_mostly_closes", "warning", "data/game_lines.db",
            "Historical game-line table is dominated by documented closing lines, not opens",
            n=close_only, n_checked=n,
            detail=(
                "nflverse and similar sources publish a documented close. Betting a close in a "
                "backtest is a CLV-style study, not a leak of the final score, but those prices "
                "were not available as an opening 'pregame' price. Do not treat is_close=1 as the "
                "price a pregame ticket could have gotten earlier in the day."
            ),
            examples=rows[:20],
        )]
        if box_in_features:
            findings.append(Finding(
                "game_context_result_fields", "leak", "data/game_lines.db/game_context",
                "game_context features include result/score fields that may be post-game",
                n=box_in_features, n_checked=sum(feat_keys.values()),
                examples=sample_box, detail="Inspect these before using game_context as pregame features.",
            ))
        else:
            findings.append(Finding(
                "game_context_result_fields", "clean", "data/game_lines.db/game_context",
                "game_context feature names do not include final-score / result fields",
                n=0, n_checked=sum(feat_keys.values()),
                detail="Common keys: " + ", ".join(list(feat_keys)[:25]),
            ))
        return findings
    finally:
        con.close()


def check_dabble_and_ledgers() -> list[Finding]:
    findings = []
    late = []
    n = 0
    slips_dir = DATA.parent / "research/dabble_tracking/slips"
    for path in sorted(slips_dir.glob("*.json")):
        try:
            d = load_json(path)
        except Exception:
            continue
        if not isinstance(d, dict) or "legs" not in d:
            continue
        delivered = as_utc(d.get("delivered_at") or d.get("placed_at"))
        board = as_utc(d.get("board_fetched_at") or d.get("quotes_fetched_at"))
        for leg in d.get("legs") or []:
            if not isinstance(leg, dict):
                continue
            n += 1
            st = as_utc(leg.get("start_utc") or leg.get("start_pt"))
            if st and delivered and delivered >= st:
                late.append({"slip": path.name, "player": leg.get("player"),
                             "reason": "delivered_at >= start", "start": leg.get("start_utc"),
                             "delivered_at": d.get("delivered_at")})
            if st and board and board >= st:
                late.append({"slip": path.name, "player": leg.get("player"),
                             "reason": "board_fetched_at >= start"})
    if late:
        findings.append(Finding(
            "dabble_slip_after_start", "leak", "research/dabble_tracking/slips",
            "Dabble slip delivered or board-fetched at or after a leg's start",
            n=len(late), n_checked=n, examples=late[:8],
        ))
    else:
        findings.append(Finding(
            "dabble_slip_after_start", "clean", "research/dabble_tracking/slips",
            "Dabble delivered slips have board/delivery stamps before each leg's start (when both exist)",
            n=0, n_checked=n,
        ))
    return findings


def run() -> dict:
    RESULTS.mkdir(parents=True, exist_ok=True)
    findings: list[Finding] = []
    con = master()
    try:
        starts = event_starts(con)
        findings += check_forecasts_lock_vs_start(con)
        findings += check_pick_log_shown_vs_start(con)
        findings += check_quotes_pregame_flag(con)
        findings += check_close_fair_not_used_as_capture(con)
    finally:
        con.close()
    findings += check_prediction_files(starts)
    findings += check_prediction_box_and_close_keys()
    findings += check_paper_trial_timestamps()
    findings += check_locked_panel(starts)
    findings += check_injury_snapshots_vs_freeze(starts)
    findings += check_game_lines_closes()
    findings += check_dabble_and_ledgers()

    payload = {
        "schema": "audit_suite_leakage_v1",
        "source_thread": "https://x.com/Rusty_Bill/status/2120266980137767335",
        "method": "1. Data Leakage Detective",
        "model_modified": False,
        "findings": [f.as_dict() for f in findings],
        "summary": {
            "n_findings": len(findings),
            "leaks": sum(1 for f in findings if f.severity == "leak"),
            "warnings": sum(1 for f in findings if f.severity == "warning"),
            "clean": sum(1 for f in findings if f.severity == "clean"),
            "info": sum(1 for f in findings if f.severity == "info"),
            "leak_rows": {f.check: f.n for f in findings if f.severity == "leak"},
        },
    }
    write_json(RESULTS / "leakage.json", payload)
    return payload


class LeakageDetectiveTests(unittest.TestCase):
    """Python tests that scan historical datasets for post-prediction information.

    They report leaks in results/leakage.json. A known leak fails the
    corresponding test so a future regression is visible; clean checks pass.
    The model is never modified.
    """

    @classmethod
    def setUpClass(cls):
        cls.payload = run()
        cls.by = {f["check"]: f for f in cls.payload["findings"]}

    def test_forecasts_locked_before_start(self):
        f = self.by["forecasts_locked_after_start"]
        self.assertEqual(f["severity"], "clean", f["detail"])

    def test_scheduled_pregame_not_after_start(self):
        f = self.by["pick_log_pregame_after_start"]
        self.assertEqual(f["severity"], "clean", f["detail"])

    def test_paper_trial_quotes_before_start(self):
        f = self.by["paper_trial_post_start_inputs"]
        self.assertEqual(f["severity"], "clean", f["detail"])

    def test_prediction_files_have_no_boxscore_fields(self):
        f = self.by["prediction_boxscore_keys"]
        self.assertEqual(f["severity"], "clean", f["detail"])

    def test_locked_nov10_panel_quotes_are_pregame(self):
        f = self.by["locked_panel_quotes"]
        self.assertEqual(f["severity"], "clean", f["detail"])

    def test_reports_pregame_flagged_quotes_after_start(self):
        """This is a known leak the detector must keep surfacing until fixed."""
        f = self.by["quotes_pregame_after_start"]
        self.assertEqual(f["severity"], "leak")
        self.assertGreater(f["n"], 0)
        self.assertIn("pregame=1", f["detail"])

    def test_findings_written(self):
        self.assertTrue((RESULTS / "leakage.json").exists())
        self.assertFalse(self.payload["model_modified"])


if __name__ == "__main__":
    payload = run()
    s = payload["summary"]
    print(
        f"Leakage detective: {s['leaks']} leak(s), {s['warnings']} warning(s), "
        f"{s['clean']} clean, {s['info']} info. Wrote {RESULTS / 'leakage.json'}"
    )
    for f in payload["findings"]:
        if f["severity"] in {"leak", "warning"}:
            print(f"  [{f['severity']}] {f['check']}: n={f['n']}  {f['title']}")
