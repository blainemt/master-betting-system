"""Append idempotent outcome events enriched with post-game box scores."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from .canonical import Sources, js, resolve_outcomes
from .emit import DEFAULT_EVENTS_DIR, REPO_ROOT, emit_batch
from .games import GameIndex
from .index import DEFAULT_DB_PATH, open_ro, sync_index
from .schema import build_envelope, deterministic_id, now_pt_iso, slate_date_from_ticker


def enrich_outcomes(root=REPO_ROOT, events_dir=DEFAULT_EVENTS_DIR, db_path=DEFAULT_DB_PATH, *, all_outcomes=True,
                    gi=None, sources=None):
    root, edir, db = Path(root), Path(events_dir), Path(db_path)
    gi = gi or GameIndex(root)
    # Load compact source metadata for player names when it was not supplied.
    src = sources if sources is not None else Sources(root, gi)
    conn = open_ro(db)
    try:
        outcomes = resolve_outcomes(conn)
        have = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='canonical_legs'").fetchone()
        agents = {}
        if have:
            agents = {(r["ticker"], r["side"]): (r["agent"], r["agent_attribution"], r["decision"])
                      for r in conn.execute("SELECT ticker,side,agent,agent_attribution,decision FROM canonical_legs")}
        previous = {}
        for r in conn.execute(
            "SELECT event_id,payload_json FROM events WHERE event_type='outcome' AND source='telemetry:box_enrichment' ORDER BY rowid"
        ):
            p = js(r["payload_json"], {})
            previous[(p.get("ticker"), p.get("side"))] = p
    finally:
        conn.close()
    del src

    ids = set()
    for tk, side in outcomes:
        g = gi.match(tk)
        if g and g["sport"] == "NCAAB":
            ids.add(g["game_id"])
    gi.preload_cbb(ids)

    ts = now_pt_iso()
    stats = Counter()
    batch = []
    written = 0

    def flush():
        nonlocal written
        if batch:
            written += emit_batch(batch, events_dir=edir, raise_on_error=True)
            batch.clear()

    for key, o in sorted(outcomes.items()):
        tk, side = key
        if not all_outcomes and key not in agents:
            continue
        stats["leg_outcomes"] += 1
        box = gi.enrich(tk, side)
        if not box:
            stats["unmatched"] += 1
            continue
        stats["matched"] += 1
        if o["result"] in ("hit", "miss") and box.get("box_result"):
            box["agrees_with_settlement"] = box["box_result"] == o["result"]
            if not box["agrees_with_settlement"]:
                stats["disagreements"] += 1
        agent, basis, decision = agents.get(key, ("unattributed", "unattributed", None))
        content = {
            "entity_type": "leg", "ticker": tk, "side": side, "result": o["result"],
            "kalshi_result": o["kalshi_result"], "box_score": box,
            "grade_source": "telemetry:box_enrichment", "enrichment_only": True,
            "agent": agent or "unattributed", "agent_attribution": basis or "unattributed",
            "decision": decision,
        }
        digest = hashlib.sha1(json.dumps(content, sort_keys=True, default=str).encode()).hexdigest()[:20]
        prev = previous.get(key)
        if prev and prev.get("enrichment_hash") == digest:
            stats["unchanged"] += 1
            continue
        # Include previous revision so A -> B -> A still appends a new event.
        eid = deterministic_id("outcome", "box_enrichment", tk, side, digest,
                               prev.get("enrichment_hash") if prev else "")
        payload = dict(content, enrichment_hash=digest, graded_at=ts)
        batch.append(build_envelope("outcome", payload, ts_pt=ts, slate_date=slate_date_from_ticker(tk),
                                    source="telemetry:box_enrichment", event_id=eid))
        stats["new"] += 1
        if len(batch) >= 1000:
            flush()
    flush()
    if written:
        sync_index(edir, db)
    stats["written"] = written
    return dict(stats)


def main():
    import argparse
    from .canonical import rebuild
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-rebuild", action="store_true")
    a = ap.parse_args()
    sync_index()
    gi = GameIndex(REPO_ROOT)
    src = Sources(REPO_ROOT, gi)
    if not a.no_rebuild:
        rebuild(gi=gi, sources=src)
    del src, gi
    e = enrich_outcomes()
    print(json.dumps({"enrichment": e, "audit": None if a.no_rebuild else rebuild()}, indent=2))


if __name__ == "__main__":
    main()
