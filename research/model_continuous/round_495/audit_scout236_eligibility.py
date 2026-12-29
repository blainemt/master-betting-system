#!/usr/bin/env python3
"""Count only eligible quote pairs for the round 495 Scout #236 stop gate."""
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
TRACKER = ROOT / "research/forward_tracker"
ROUND = Path(__file__).resolve().parent
PT = ZoneInfo("America/Los_Angeles")


def parse_ts(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def main():
    settled_tickers = set()
    for line in (TRACKER / "results.jsonl").open():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if row.get("status") not in {"finalized", "settled", "determined"}:
            continue
        if row.get("result") not in {"yes", "no"}:
            continue
        settled = parse_ts(row.get("settled"))
        if settled is None or settled.astimezone(PT).date().isoformat() <= "2026-12-09":
            continue
        settled_tickers.add(row.get("ticker"))

    prior = json.loads((ROUND.parent / "round_494/scout233_result.json").read_text())
    excluded = {(row.get("ticker"), row.get("side")) for row in prior.get("rows", [])}
    early, late = {}, {}
    for line in (TRACKER / "log.jsonl").open():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        key = (row.get("ticker"), row.get("side"))
        if key[0] not in settled_tickers or key in excluded or key[1] not in {"yes", "no"}:
            continue
        tip, logged = parse_ts(row.get("tip")), parse_ts(row.get("logged_at"))
        if tip is None or logged is None:
            continue
        lead = (tip - logged).total_seconds() / 3600
        if lead <= 0:
            continue
        try:
            ask, bid = float(row["ask"]), float(row["bid"])
        except (KeyError, TypeError, ValueError):
            continue
        if not (0 < ask < 1 and 0 < bid < 1):
            continue
        quote = {"lead": lead, "ask": ask, "bid": bid,
                 "game": row.get("game_id") or row.get("event")}
        if lead >= 8 and (key not in early or lead > early[key]["lead"]):
            early[key] = quote
        if lead <= 3 and (key not in late or lead < late[key]["lead"]):
            late[key] = quote

    pairs = []
    for key in set(early) & set(late):
        e, l = early[key], late[key]
        if e["ask"] - e["bid"] > 0.06 or l["ask"] - l["bid"] > 0.06:
            continue
        if not (0 < l["ask"] < 0.99) or not l["game"]:
            continue
        pairs.append((key, str(l["game"])))

    sources = [TRACKER / "log.jsonl", TRACKER / "results.jsonl",
               ROUND.parent / "round_494/scout233_result.json"]
    hashes = {}
    for path in sources:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        hashes[str(path.relative_to(ROOT))] = digest.hexdigest()
    result = {
        "sample_id": "kalshi_price_drift_post_2026-12-09_excluding_round494",
        "post_cutoff_binary_settled_tickers": len(settled_tickers),
        "excluded_round494_sides": len(excluded),
        "eligible_unique_sides": len(pairs),
        "eligible_games": len({game for _, game in pairs}),
        "source_sha256": hashes,
        "outcome_values_scored_or_reported": False,
    }
    output = ROUND / "scout236_eligibility.json"
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
