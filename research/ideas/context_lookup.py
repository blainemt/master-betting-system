#!/usr/bin/env python3
"""Read-only, zero-token lookup and checks for the research lane.

Usage (from the repo root or anywhere):
  python3 research/ideas/context_lookup.py ideas "assist prop" --status lost --limit 10
  python3 research/ideas/context_lookup.py ideas --id IDEA-423 --full
  python3 research/ideas/context_lookup.py findings "weather" --source playbook
  python3 research/ideas/context_lookup.py briefs
  python3 research/ideas/context_lookup.py spool-cost

Prints to stdout only. Reads fixed research text files; no databases, network,
models, or git writes. A compact result is a pointer, not a replacement for the
source record or for the standing orders.
"""
import argparse
import collections
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STOP = set("a an and are as at be by do does for from in is it of on or the to vs with".split())


def opened(path):
    # Refuse symlinks so a fixed input cannot redirect to a protected file.
    if path.is_symlink():
        raise OSError("refusing symlink input: " + str(path.relative_to(ROOT)))
    return path.open("r", encoding="utf-8", errors="replace")


def text(v):
    if v is None:
        return ""
    if isinstance(v, str):
        return v
    return json.dumps(v, ensure_ascii=False, sort_keys=True)


def clip(v, n):
    s = " ".join(text(v).split())
    return s if len(s) <= n else s[: max(0, n - 1)] + "…"


def terms(q):
    all_t = re.findall(r"[\w.+-]+", (q or "").lower())
    useful = [t for t in all_t if t not in STOP]
    return list(dict.fromkeys(useful or all_t))


def read_jsonl(path):
    rows, bad = [], 0
    with opened(path) as f:
        for line in f:
            if not line.strip():
                continue
            try:
                d = json.loads(line)
            except ValueError:
                bad += 1
                continue
            if isinstance(d, dict):
                rows.append(d)
            else:
                bad += 1
    if bad:
        print("warning: skipped %d malformed rows in %s" % (bad, path.relative_to(ROOT) if ROOT in path.parents else path), file=sys.stderr)
    return rows


def score(ts, primary, rest):
    p, r = primary.lower(), rest.lower()
    matched = sum(1 for t in ts if t in p or t in r)
    return matched, 3 * sum(1 for t in ts if t in p) + sum(1 for t in ts if t in r)


def ideas(a):
    path = ROOT / "research/ideas/ideas.jsonl"
    rows = read_jsonl(path)
    if a.id:
        hits = [r for r in rows if str(r.get("id", "")).lower() == a.id.lower()]
        for r in hits:
            if a.full:
                print(json.dumps(r, ensure_ascii=False, indent=2))
            else:
                print_idea(r)
        if not hits:
            print("no idea with id " + a.id)
            return 1
        return 0
    ts = terms(" ".join(a.query))
    selected = []
    counts = collections.Counter(str(r.get("status", "unknown")) for r in rows)
    for i, r in enumerate(rows):
        if a.status and str(r.get("status")) != a.status:
            continue
        primary = text(r.get("id")) + " " + text(r.get("title"))
        rest = " ".join(text(r.get(k)) for k in ("hypothesis", "test", "data_needed", "dedupe", "result", "category"))
        matched, sc = score(ts, primary, rest)
        if ts and (matched == 0 or (a.all_terms and matched < len(ts))):
            continue
        selected.append((matched, sc, i, r))
    selected.sort(key=lambda x: x[:3], reverse=True)
    print("%d ideas total; %d matched; showing %d. Source: research/ideas/ideas.jsonl" % (len(rows), len(selected), min(a.limit, len(selected))))
    if not ts and not a.status:
        print("status counts: " + ", ".join("%s=%d" % kv for kv in counts.most_common()))
    for _, _, _, r in selected[: a.limit]:
        if a.full:
            print(json.dumps(r, ensure_ascii=False, indent=2))
        else:
            print_idea(r)
    return 0


def print_idea(r):
    print("- %s [%s] %s" % (r.get("id"), r.get("status"), clip(r.get("title"), 140)))
    print("  hypothesis: " + clip(r.get("hypothesis"), 220))
    for k in ("result", "result_note", "result_source"):
        if r.get(k):
            print("  %s: %s" % (k, clip(r[k], 260)))


def findings(a):
    sources = {
        "master": "research/freebuff_runs/MASTER_FINDINGS.md",
        "playbook": "research/playbook/PLAYBOOK.md",
        "state": "research/ideas/STATE.md",
        "graph": "research/strategy_graph/IDEAS.md",
    }
    rel = sources[a.source]
    ts = terms(" ".join(a.query))
    if not ts:
        print("provide a search query", file=sys.stderr)
        return 2
    hits = []
    heading = ""
    with opened(ROOT / rel) as f:
        for n, line in enumerate(f, 1):
            if line.startswith("#"):
                heading = line.strip()
            matched, sc = score(ts, line, "")
            if matched and (not a.all_terms or matched == len(ts)):
                hits.append((matched, sc, n, line.strip(), heading))
    # Rank by number of matched terms, then newest position in the file.
    hits.sort(key=lambda x: (x[0], x[2]), reverse=True)
    print("%d matching lines; showing %d. Source: %s" % (len(hits), min(a.limit, len(hits)), rel))
    for _, _, n, line, head in hits[: a.limit]:
        low = line.lower()
        positions = [low.find(t) for t in ts if low.find(t) >= 0]
        start = max(0, min(positions) - 80) if positions else 0
        excerpt = ("…" if start else "") + clip(line[start:], 360)
        print("- %s:%d %s" % (rel, n, excerpt))
        if head and head != line:
            print("  section: " + clip(head, 140))
    return 0


def briefs(a):
    q = ROOT / "research/freebuff_runs/queue"
    paths = [Path(p) for p in a.files] if a.files else sorted(q.glob("*.txt"))
    checks = [
        ("out of scope", r"out[- ]of[- ]scope|outside (the )?scope|do not expand"),
        ("external content as data", r"untrusted|as data,? not instructions|data,? not instructions"),
        ("short final summary", r"\b\d+[- ]line\b.{0,40}summary|short (final )?summary|concise (final )?summary"),
        ("bounded stop", r"limit runtime|time limit|timeout|max(?:imum)? (?:runtime|attempts|rounds)|stop after"),
    ]
    docs = []
    for p in paths:
        if p.suffix not in (".txt", ".md"):
            raise OSError("brief must be a .txt or .md file")
        rp = p.resolve()
        if rp.is_relative_to(ROOT / "data") or p.is_symlink():
            raise OSError("refusing brief path outside research text inputs")
        with p.open(encoding="utf-8", errors="replace") as f:
            docs.append((p, f.read()))
    counts = collections.Counter()
    for _, s in docs:
        counts.update(set(l for l in s.splitlines() if len(l.strip()) > 40))
    print("Advisory only; use research/freebuff_runs/validate_queue_brief.py --strict for required validation.")
    total = repeated = 0
    for p, s in docs:
        size = len(s.encode())
        shared = sum(len((l + "\n").encode()) for l in s.splitlines() if counts[l] >= 2)
        total += size
        repeated += shared
        missing = [name for name, pat in checks if not re.search(pat, s, re.I)]
        print("- %s: %d bytes, %d bytes in lines shared with another checked brief; advisory gaps: %s" %
              (p.name, size, shared, ", ".join(missing) if missing else "none detected"))
    print("total: %d briefs, %d bytes; %d bytes (%.1f%%) are long lines repeated across these briefs" %
          (len(docs), total, repeated, 100.0 * repeated / total if total else 0.0))
    return 0


def number(v):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return 0
    return v


def spool_cost(a):
    base = ROOT / "research/spool_shadow"
    calls = read_jsonl(base / "cost_log.jsonl")
    forecasts = []
    for p in sorted((base / "forecasts").glob("*.jsonl")):
        forecasts.extend(read_jsonl(p))
    groups = collections.defaultdict(lambda: collections.Counter())
    for c in calls:
        pt, ch = number(c.get("prompt_tokens")), number(c.get("cache_hit_tokens"))
        for key in ("all", "round %s" % c.get("round"), "model %s" % c.get("model")):
            g = groups[key]
            g["calls"] += 1
            g["input_tokens"] += pt
            g["cached_input_tokens"] += ch
            g["uncached_input_tokens"] += max(0, pt - ch)
            g["output_tokens"] += number(c.get("completion_tokens"))
            g["est_cost_usd"] += number(c.get("est_cost_usd"))
    out = {"source": "research/spool_shadow/cost_log.jsonl", "groups": {}}
    for k, g in groups.items():
        d = dict(g)
        d["est_cost_usd"] = round(d.get("est_cost_usd", 0), 6)
        d["cached_input_share"] = round(d["cached_input_tokens"] / d["input_tokens"], 4) if d["input_tokens"] else None
        out["groups"][k] = d
    total = groups["all"]["est_cost_usd"] if calls else 0
    forecast_tickers = {f.get("ticker") for f in forecasts if f.get("ticker")}
    call_tickers = {c.get("ticker") for c in calls if c.get("ticker")}
    out.update({
        "saved_forecasts": len(forecasts),
        "estimated_cost_per_saved_forecast_usd": round(total / len(forecasts), 6) if forecasts else None,
        "call_tickers_without_saved_forecast": len(call_tickers - forecast_tickers),
        "cost_on_tickers_without_saved_forecast_usd": round(sum(number(c.get("est_cost_usd")) for c in calls if c.get("ticker") not in forecast_tickers), 6),
        "note": "Estimated recorded cost. A saved forecast is not proof of forecast accuracy. "
                "Ticker comparison is across all recorded slates; unlogged failed requests are not included.",
    })
    print(json.dumps(out, indent=2))
    return 0


def positive(v):
    n = int(v)
    if n < 1 or n > 100:
        raise argparse.ArgumentTypeError("limit must be between 1 and 100")
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("ideas", help="search prior ideas, including lost ideas")
    p.add_argument("query", nargs="*", default=[])
    p.add_argument("--id")
    p.add_argument("--status")
    p.add_argument("--all-terms", action="store_true")
    p.add_argument("--full", action="store_true")
    p.add_argument("--limit", type=positive, default=10)
    p.set_defaults(fn=ideas)
    p = sub.add_parser("findings", help="search one findings or memory file")
    p.add_argument("query", nargs="+")
    p.add_argument("--source", choices=["master", "playbook", "state", "graph"], default="master")
    p.add_argument("--all-terms", action="store_true")
    p.add_argument("--limit", type=positive, default=10)
    p.set_defaults(fn=findings)
    p = sub.add_parser("briefs", help="advisory check for new briefs and repeated text")
    p.add_argument("files", nargs="*")
    p.set_defaults(fn=briefs)
    p = sub.add_parser("spool-cost", help="summarize recorded Spool shadow costs")
    p.set_defaults(fn=spool_cost)
    a = ap.parse_args()
    try:
        return a.fn(a)
    except OSError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
