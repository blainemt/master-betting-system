"""Read-only-safe SQLite index owned by research/telemetry/ (NOT master.db).

Incrementally indexes research/telemetry/events/*.jsonl into research/telemetry/telemetry.db
and exposes SQL views including v_leg_lifecycle for taken/skipped x hit/miss queries.
"""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

from .emit import DEFAULT_EVENTS_DIR, REPO_ROOT
from .schema import market_group_from_ticker, slate_date_from_ticker, sport_from_ticker

DEFAULT_DB_PATH = REPO_ROOT / "research" / "telemetry" / "telemetry.db"

DDL = """
CREATE TABLE IF NOT EXISTS ingest_state (
    file_name TEXT PRIMARY KEY,
    byte_offset INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS events (
    event_id TEXT PRIMARY KEY,
    schema_version TEXT NOT NULL,
    event_type TEXT NOT NULL,
    ts_pt TEXT NOT NULL,
    day TEXT NOT NULL,
    slate_date TEXT,
    source TEXT,
    payload_json TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_type_day ON events(event_type, day);
CREATE INDEX IF NOT EXISTS idx_events_slate ON events(slate_date);

CREATE TABLE IF NOT EXISTS candidate_legs (
    event_id TEXT PRIMARY KEY,
    ts_pt TEXT NOT NULL,
    day TEXT NOT NULL,
    slate_date TEXT,
    ticker TEXT NOT NULL,
    side TEXT NOT NULL,
    sport TEXT,
    market_group TEXT,
    line REAL,
    main_line REAL,
    model_p REAL,
    p_cal REAL,
    ask REAL,
    bid REAL,
    spread REAL,
    volume REAL,
    open_interest REAL,
    minutes_to_start REAL,
    model_source TEXT,
    model_version TEXT,
    side_first_lean TEXT,
    side_first_status TEXT,
    side_first_compliant INTEGER,
    protected INTEGER,
    features_json TEXT,
    source TEXT
);
CREATE INDEX IF NOT EXISTS idx_cand_key ON candidate_legs(ticker, side, slate_date);
CREATE INDEX IF NOT EXISTS idx_cand_slate ON candidate_legs(slate_date, sport, market_group);

CREATE TABLE IF NOT EXISTS leg_decisions (
    event_id TEXT PRIMARY KEY,
    ts_pt TEXT NOT NULL,
    day TEXT NOT NULL,
    slate_date TEXT,
    ticker TEXT NOT NULL,
    side TEXT NOT NULL,
    decision TEXT NOT NULL,
    gate TEXT,
    reason TEXT,
    stage TEXT,
    ticket_id TEXT,
    source TEXT
);
CREATE INDEX IF NOT EXISTS idx_dec_key ON leg_decisions(ticker, side, slate_date);
CREATE INDEX IF NOT EXISTS idx_dec_decision ON leg_decisions(decision, slate_date);

CREATE TABLE IF NOT EXISTS tickets (
    event_id TEXT PRIMARY KEY,
    ts_pt TEXT NOT NULL,
    day TEXT NOT NULL,
    slate_date TEXT,
    ticket_id TEXT,
    tier TEXT,
    target_multiple REAL,
    n_legs INTEGER,
    quoted_multiple REAL,
    filled_multiple REAL,
    posted_multiple REAL,
    stake REAL,
    fee REAL,
    contracts REAL,
    decision TEXT,
    placed INTEGER,
    placer TEXT,
    legs_json TEXT,
    source TEXT
);
CREATE INDEX IF NOT EXISTS idx_tickets_slate ON tickets(slate_date);
CREATE INDEX IF NOT EXISTS idx_tickets_id ON tickets(ticket_id);

CREATE TABLE IF NOT EXISTS fills (
    event_id TEXT PRIMARY KEY,
    ts_pt TEXT NOT NULL,
    day TEXT NOT NULL,
    slate_date TEXT,
    ticket_id TEXT,
    rfq_id TEXT,
    quote_id TEXT,
    order_id TEXT,
    market_ticker TEXT,
    contracts REAL,
    cost REAL,
    fee REAL,
    all_in REAL,
    quoted_multiple REAL,
    filled_multiple REAL,
    fill_ratio REAL,
    requote_attempts INTEGER,
    requote_stop_reason TEXT,
    source TEXT
);
CREATE INDEX IF NOT EXISTS idx_fills_ticket ON fills(ticket_id);

CREATE TABLE IF NOT EXISTS cashout_shadow (
    event_id TEXT PRIMARY KEY,
    ts_pt TEXT NOT NULL,
    day TEXT NOT NULL,
    slate_date TEXT,
    ticket_id TEXT,
    recommendation TEXT,
    rule_version TEXT,
    reason TEXT,
    current_quote REAL,
    max_payout REAL,
    stake REAL,
    dead_leg TEXT,
    ev_hold REAL,
    ev_sell REAL,
    source TEXT
);
CREATE INDEX IF NOT EXISTS idx_cashout_ticket ON cashout_shadow(ticket_id, slate_date);

CREATE TABLE IF NOT EXISTS outcomes (
    event_id TEXT PRIMARY KEY,
    ts_pt TEXT NOT NULL,
    day TEXT NOT NULL,
    slate_date TEXT,
    entity_type TEXT NOT NULL,
    ticker TEXT,
    side TEXT,
    ticket_id TEXT,
    result TEXT NOT NULL,
    kalshi_result TEXT,
    box_score_json TEXT,
    payout REAL,
    pnl REAL,
    graded_at TEXT,
    grade_source TEXT
);
CREATE INDEX IF NOT EXISTS idx_outcomes_leg ON outcomes(entity_type, ticker, side, slate_date);
CREATE INDEX IF NOT EXISTS idx_outcomes_ticket ON outcomes(entity_type, ticket_id);

CREATE TABLE IF NOT EXISTS model_runs (
    event_id TEXT PRIMARY KEY,
    ts_pt TEXT NOT NULL,
    day TEXT NOT NULL,
    model_name TEXT,
    version TEXT,
    sport TEXT,
    data_freshness_s REAL,
    n_predictions INTEGER,
    status TEXT,
    artifacts_json TEXT,
    source TEXT
);

CREATE TABLE IF NOT EXISTS agent_actions (
    event_id TEXT PRIMARY KEY,
    ts_pt TEXT NOT NULL,
    day TEXT NOT NULL,
    agent TEXT,
    action_type TEXT,
    ref_id TEXT,
    summary TEXT,
    status TEXT,
    files_changed INTEGER,
    source TEXT
);
CREATE INDEX IF NOT EXISTS idx_agent_day ON agent_actions(day, agent);

CREATE TABLE IF NOT EXISTS compute_usage (
    event_id TEXT PRIMARY KEY,
    ts_pt TEXT NOT NULL,
    day TEXT NOT NULL,
    lane TEXT,
    job_id TEXT,
    status TEXT,
    duration_s REAL,
    cost_usd REAL,
    idle_since TEXT,
    queue_depth INTEGER,
    model TEXT,
    source TEXT
);
CREATE INDEX IF NOT EXISTS idx_compute_lane ON compute_usage(lane, day);

CREATE TABLE IF NOT EXISTS research_tests (
    event_id TEXT PRIMARY KEY,
    ts_pt TEXT NOT NULL,
    day TEXT NOT NULL,
    study_id TEXT,
    variant_id TEXT,
    family TEXT,
    status TEXT,
    n INTEGER,
    brier REAL,
    roi_post_fee REAL,
    p_value REAL,
    bh_pass INTEGER,
    ledger_path TEXT,
    source TEXT
);
CREATE INDEX IF NOT EXISTS idx_rtest_study ON research_tests(study_id, status);

CREATE TABLE IF NOT EXISTS review_verdicts (
    event_id TEXT PRIMARY KEY,
    ts_pt TEXT NOT NULL,
    day TEXT NOT NULL,
    reviewer_level TEXT,
    target TEXT,
    verdict TEXT,
    issues_found INTEGER,
    summary TEXT,
    source TEXT
);
CREATE INDEX IF NOT EXISTS idx_review_level ON review_verdicts(reviewer_level, day);

-- Latest candidate snapshot per (ticker, side, slate_date)
DROP VIEW IF EXISTS v_candidates_latest;
CREATE VIEW v_candidates_latest AS
SELECT c.*
FROM candidate_legs c
JOIN (
    SELECT ticker, side, COALESCE(slate_date, '') AS sd, MAX(ts_pt || '|' || event_id) AS mx
    FROM candidate_legs
    GROUP BY ticker, side, COALESCE(slate_date, '')
) m
  ON c.ticker = m.ticker
 AND c.side = m.side
 AND COALESCE(c.slate_date, '') = m.sd
 AND (c.ts_pt || '|' || c.event_id) = m.mx;

-- Resolved decision per (ticker, side, slate_date): taken wins over passed_gate wins over skipped
DROP VIEW IF EXISTS v_decisions_resolved;
CREATE VIEW v_decisions_resolved AS
SELECT
    ticker,
    side,
    COALESCE(slate_date, '') AS slate_date,
    CASE
        WHEN MAX(CASE WHEN decision = 'taken' THEN 3 WHEN decision = 'passed_gate' THEN 2 ELSE 1 END) = 3 THEN 'taken'
        WHEN MAX(CASE WHEN decision = 'taken' THEN 3 WHEN decision = 'passed_gate' THEN 2 ELSE 1 END) = 2 THEN 'passed_gate'
        ELSE 'skipped'
    END AS decision,
    MAX(CASE WHEN decision = 'taken' THEN ticket_id END) AS ticket_id,
    MAX(CASE WHEN decision = 'skipped' THEN gate END) AS skip_gate,
    MAX(CASE WHEN decision = 'skipped' THEN reason END) AS skip_reason,
    MAX(ts_pt) AS last_ts_pt
FROM leg_decisions
GROUP BY ticker, side, COALESCE(slate_date, '');

-- Resolved leg outcome per (ticker, side): hit/miss/void wins over pending
DROP VIEW IF EXISTS v_leg_outcomes_resolved;
CREATE VIEW v_leg_outcomes_resolved AS
SELECT
    ticker,
    side,
    CASE
        WHEN MAX(CASE WHEN result IN ('hit', 'miss', 'void', 'scalar') THEN 2 ELSE 1 END) = 2 THEN
            MAX(CASE WHEN result IN ('hit', 'miss', 'void', 'scalar') THEN result END)
        ELSE 'pending'
    END AS result,
    MAX(kalshi_result) AS kalshi_result,
    MAX(box_score_json) AS box_score_json,
    MAX(graded_at) AS graded_at,
    MAX(grade_source) AS grade_source
FROM outcomes
WHERE entity_type = 'leg' AND ticker IS NOT NULL AND side IS NOT NULL
GROUP BY ticker, side;

-- Unified leg lifecycle view: makes "skipped winners" and "taken misses" 1-line SQL
DROP VIEW IF EXISTS v_leg_lifecycle;
CREATE VIEW v_leg_lifecycle AS
SELECT
    c.ticker,
    c.side,
    COALESCE(c.slate_date, d.slate_date) AS slate_date,
    c.sport,
    c.market_group,
    c.line,
    c.main_line,
    c.model_p,
    c.p_cal,
    c.ask,
    c.bid,
    c.spread,
    c.minutes_to_start,
    c.model_source,
    c.side_first_lean,
    c.side_first_status,
    c.side_first_compliant,
    c.protected,
    COALESCE(d.decision, 'skipped') AS decision,
    d.ticket_id,
    d.skip_gate,
    d.skip_reason,
    COALESCE(o.result, 'pending') AS result,
    o.kalshi_result,
    o.box_score_json,
    o.graded_at
FROM v_candidates_latest c
LEFT JOIN v_decisions_resolved d
  ON c.ticker = d.ticker
 AND c.side = d.side
 AND COALESCE(c.slate_date, '') = d.slate_date
LEFT JOIN v_leg_outcomes_resolved o
  ON c.ticker = o.ticker
 AND c.side = o.side;
"""


def _f(v):
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _i(v):
    if v is None or v == "":
        return None
    if isinstance(v, bool):
        return int(v)
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def open_rw(db_path: str | Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    p = Path(db_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(p), timeout=30.0)
    conn.execute("PRAGMA journal_mode=DELETE;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=10000;")
    conn.executescript(DDL)
    return conn


def open_ro(db_path: str | Path = DEFAULT_DB_PATH) -> sqlite3.Connection:
    p = Path(db_path).resolve()
    conn = sqlite3.connect(f"file:{p}?mode=ro", uri=True, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only=ON;")
    return conn


def _coerce_row(vals):
    return tuple(
        json.dumps(v, separators=(",", ":"), default=str) if isinstance(v, (dict, list)) else v
        for v in vals
    )


def _insert_typed(cur: sqlite3.Cursor, env: dict) -> None:
    def _exec(sql, vals):
        cur.execute(sql, _coerce_row(vals))
    et = env["event_type"]
    eid = env["event_id"]
    ts = env["ts_pt"]
    day = env["day"]
    sdate = env.get("slate_date")
    src = env.get("source")
    p = env.get("payload") or {}

    if et == "candidate_leg":
        tk = str(p.get("ticker") or p.get("market_ticker") or "")
        side = str(p.get("side") or "").lower()
        if not tk or not side:
            return
        sdate = sdate or slate_date_from_ticker(tk)
        sport = sport_from_ticker(tk, p.get("sport"))
        mgrp = p.get("market_group") or market_group_from_ticker(tk, p.get("kind"))
        depth = p.get("depth") if isinstance(p.get("depth"), dict) else {}
        _exec(
            """INSERT OR IGNORE INTO candidate_legs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                eid, ts, day, sdate, tk, side, sport, mgrp,
                _f(p.get("line")), _f(p.get("main_line")),
                _f(p.get("model_p")), _f(p.get("p_cal")),
                _f(p.get("ask") if p.get("ask") is not None else p.get("side_ask")),
                _f(p.get("bid") if p.get("bid") is not None else p.get("side_bid")),
                _f(p.get("spread") if p.get("spread") is not None else depth.get("spread")),
                _f(p.get("volume") if p.get("volume") is not None else depth.get("volume")),
                _f(p.get("open_interest") if p.get("open_interest") is not None else depth.get("open_interest")),
                _f(p.get("minutes_to_start")),
                p.get("model_source"), p.get("model_version"),
                p.get("side_first_lean"), p.get("side_first_status"),
                _i(p.get("side_first_compliant")), _i(p.get("protected")),
                json.dumps(p.get("features"), default=str) if p.get("features") is not None else None,
                src,
            ),
        )
    elif et == "leg_decision":
        tk = str(p.get("ticker") or p.get("market_ticker") or "")
        side = str(p.get("side") or "").lower()
        if not tk or not side:
            return
        sdate = sdate or slate_date_from_ticker(tk)
        _exec(
            """INSERT OR IGNORE INTO leg_decisions VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                eid, ts, day, sdate, tk, side,
                str(p.get("decision") or "skipped"),
                p.get("gate"), p.get("reason"), p.get("stage"), p.get("ticket_id"), src,
            ),
        )
    elif et == "ticket":
        legs = p.get("legs")
        _exec(
            """INSERT OR IGNORE INTO tickets VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                eid, ts, day, sdate, p.get("ticket_id"),
                str(p.get("tier")) if p.get("tier") is not None else None,
                _f(p.get("target_multiple")),
                _i(p.get("n_legs") if p.get("n_legs") is not None else (len(legs) if isinstance(legs, list) else None)),
                _f(p.get("quoted_multiple")), _f(p.get("filled_multiple")), _f(p.get("posted_multiple")),
                _f(p.get("stake")), _f(p.get("fee")), _f(p.get("contracts")),
                p.get("decision"), _i(p.get("placed")), p.get("placer"),
                json.dumps(legs, default=str) if legs is not None else None,
                src,
            ),
        )
    elif et == "fill":
        _exec(
            """INSERT OR IGNORE INTO fills VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                eid, ts, day, sdate, p.get("ticket_id"), p.get("rfq_id"), p.get("quote_id"),
                p.get("order_id"), p.get("market_ticker"),
                _f(p.get("contracts")), _f(p.get("cost")), _f(p.get("fee")), _f(p.get("all_in")),
                _f(p.get("quoted_multiple")), _f(p.get("filled_multiple")), _f(p.get("fill_ratio")),
                _i(p.get("requote_attempts")), p.get("requote_stop_reason"), src,
            ),
        )
    elif et == "cashout_shadow":
        _exec(
            """INSERT OR IGNORE INTO cashout_shadow VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                eid, ts, day, sdate, p.get("ticket_id"),
                p.get("recommendation") or p.get("action"), p.get("rule_version"), p.get("reason"),
                _f(p.get("current_quote")), _f(p.get("max_payout")), _f(p.get("stake")),
                p.get("dead_leg"), _f(p.get("ev_hold")), _f(p.get("ev_sell")), src,
            ),
        )
    elif et == "outcome":
        tk = p.get("ticker") or p.get("market_ticker")
        side = str(p.get("side")).lower() if p.get("side") else None
        sdate = sdate or slate_date_from_ticker(tk)
        _exec(
            """INSERT OR IGNORE INTO outcomes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                eid, ts, day, sdate,
                str(p.get("entity_type") or ("leg" if tk else "ticket")),
                tk, side, p.get("ticket_id"),
                str(p.get("result") or "pending").lower(),
                p.get("kalshi_result"),
                json.dumps(p.get("box_score"), default=str) if p.get("box_score") is not None else None,
                _f(p.get("payout")), _f(p.get("pnl")),
                p.get("graded_at") or ts, p.get("grade_source") or src,
            ),
        )
    elif et == "model_run":
        _exec(
            """INSERT OR IGNORE INTO model_runs VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
            (
                eid, ts, day, p.get("model_name"), p.get("version"), p.get("sport"),
                _f(p.get("data_freshness_s")), _i(p.get("n_predictions")), p.get("status"),
                json.dumps(p.get("artifacts"), default=str) if p.get("artifacts") is not None else None,
                src,
            ),
        )
    elif et == "agent_action":
        _exec(
            """INSERT OR IGNORE INTO agent_actions VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (
                eid, ts, day, p.get("agent"), p.get("action_type"), p.get("ref_id"),
                p.get("summary"), p.get("status"), _i(p.get("files_changed")), src,
            ),
        )
    elif et == "compute_usage":
        _exec(
            """INSERT OR IGNORE INTO compute_usage VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                eid, ts, day, p.get("lane"), p.get("job_id"), p.get("status"),
                _f(p.get("duration_s")), _f(p.get("cost_usd")),
                p.get("idle_since"), _i(p.get("queue_depth")), p.get("model"), src,
            ),
        )
    elif et == "research_test":
        _exec(
            """INSERT OR IGNORE INTO research_tests VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                eid, ts, day, p.get("study_id"), p.get("variant_id"), p.get("family"),
                p.get("status"), _i(p.get("n")), _f(p.get("brier")), _f(p.get("roi_post_fee")),
                _f(p.get("p_value")), _i(p.get("bh_pass")), p.get("ledger_path"), src,
            ),
        )
    elif et == "review_verdict":
        _exec(
            """INSERT OR IGNORE INTO review_verdicts VALUES (?,?,?,?,?,?,?,?,?)""",
            (
                eid, ts, day, p.get("reviewer_level"), p.get("target"),
                p.get("verdict"), _i(p.get("issues_found")), p.get("summary"), src,
            ),
        )


def _archive_serialized(fn):
    import functools

    @functools.wraps(fn)
    def wrapped(events_dir=DEFAULT_EVENTS_DIR, db_path=DEFAULT_DB_PATH, *, rebuild=False):
        from .archive import index_lock
        with index_lock(events_dir):
            return fn(events_dir, db_path, rebuild=rebuild)
    return wrapped


@_archive_serialized
def sync_index(
    events_dir: str | Path = DEFAULT_EVENTS_DIR,
    db_path: str | Path = DEFAULT_DB_PATH,
    *,
    rebuild: bool = False,
) -> dict:
    """Incrementally ingest all new bytes from events/*.jsonl into telemetry.db."""
    edir = Path(events_dir)
    dpath = Path(db_path)
    if rebuild and dpath.exists():
        dpath.unlink()
    conn = open_rw(dpath)
    cur = conn.cursor()
    ingested = 0
    files_read = 0
    errors = 0

    if edir.exists():
        import gzip
        from .archive import logical_size, event_files
        for jf in event_files(edir):
            fname = jf.name
            row = cur.execute("SELECT byte_offset FROM ingest_state WHERE file_name = ?", (fname,)).fetchone()
            offset = row[0] if row else 0
            fsize = logical_size(jf)
            if fsize < offset:
                offset = 0
            if fsize == offset:
                continue
            files_read += 1
            with (gzip.open(jf, "rb") if jf.name.endswith(".gz") else open(jf, "rb")) as fh:
                fh.seek(offset)
                new_offset = offset
                while True:
                    line = fh.readline()
                    if not line:
                        break
                    if not line.endswith(b"\n"):
                        # Partial write in progress; stop before it
                        break
                    new_offset += len(line)
                    text = line.decode("utf-8", errors="replace").strip()
                    if not text:
                        continue
                    try:
                        env = json.loads(text)
                    except ValueError:
                        errors += 1
                        continue
                    cur.execute(
                        "INSERT OR IGNORE INTO events VALUES (?,?,?,?,?,?,?,?)",
                        (
                            env["event_id"], env.get("schema_version", "1.0"),
                            env["event_type"], env["ts_pt"], env["day"],
                            env.get("slate_date"), env.get("source"),
                            json.dumps(env.get("payload") or {}, separators=(",", ":"), default=str),
                        ),
                    )
                    _insert_typed(cur, env)
                    ingested += 1
            cur.execute(
                "INSERT INTO ingest_state(file_name, byte_offset, updated_at) VALUES (?,?,CURRENT_TIMESTAMP) "
                "ON CONFLICT(file_name) DO UPDATE SET byte_offset=excluded.byte_offset, updated_at=CURRENT_TIMESTAMP",
                (fname, new_offset),
            )
            conn.commit()
    conn.close()
    return {"files_read": files_read, "ingested": ingested, "errors": errors, "db_path": str(dpath)}
