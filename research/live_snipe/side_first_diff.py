#!/usr/bin/env python3
"""Read-only comparison of v2 with the side-first gate off and on. Never places bets."""
from __future__ import annotations
import argparse, copy, fcntl, json, sys, tempfile, threading
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote, urlsplit, parse_qs
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from research.live_snipe import fast_parlay_placer as fp
from research.live_snipe import side_first_gate as sfg

PT = ZoneInfo("America/Los_Angeles")

def token(date):
    return datetime.fromisoformat(date).strftime("%y%b%d").upper()

def brief(l):
    return {k: l.get(k) for k in ("ticker", "side", "title", "side_ask", "model_p") if k in l}

def key(l):
    return (l.get("ticker"), str(l.get("side") or "yes").lower())

def load_pool(paths, date):
    legs, ties, seen = [], [], set()
    tok = "-" + token(date)
    for p in paths:
        d = json.loads(Path(p).read_text())
        for l in fp.load_legs(p):
            l = dict(l)
            l.pop("side_first", None)
            if tok in l["ticker"] and key(l) not in seen:
                seen.add(key(l))
                legs.append(l)
        if isinstance(d, dict):
            for l in d.get("no_high_tiebreak_legs") or []:
                if isinstance(l, dict) and tok in str(l.get("ticker") or ""):
                    ties.append(dict(l))
    return {"legs": legs, "no_high_tiebreak_legs": ties}

def compare(pool, date, get, offline=False):
    cache, lock = {}, threading.Lock()
    calls = []
    def req(method, path, body=None):
        if method.upper() != "GET":
            raise RuntimeError("side-first diff refused non-GET request")
        with lock:
            calls.append(method.upper())
            hit = cache.get(path)
        if hit is not None:
            return copy.deepcopy(hit)
        status, data = get("GET", path, None)
        if status == 200:
            with lock:
                cache[path] = copy.deepcopy((status, data))
        return status, data

    class SnapshotContext(sfg.Context):
        def __init__(self, repo, slate, markets=None, fetch=None):
            super().__init__(repo, slate, markets=markets, fetch=None if offline else req)

    runs = {}
    original = sfg.Context
    sfg.Context = SnapshotContext
    try:
        with tempfile.TemporaryDirectory(prefix="side_first_diff_") as td:
            p = Path(td) / "pool.json"
            p.write_text(json.dumps(pool))
            for mode in ("off", "on"):
                args = fp.build_parser().parse_args([
                    "--pool", str(p), "--dry-run", "--leg-policy", "v2",
                    "--side-first-gate", mode, "--slate-date", date,
                    "--date-token", token(date), "--label", "SIDEDIFF",
                    "--receipt-dir", str(Path(td) / mode), "--no-requote"])
                args.live = False
                runs[mode] = fp.run(args, req=req)
                if runs[mode].get("mode") != "dry_run" or runs[mode].get("non_get_calls"):
                    raise RuntimeError("unexpected live or non-GET activity")
    finally:
        sfg.Context = original

    ctx = SnapshotContext(ROOT, date)
    kept, dropped = ctx.filter(copy.deepcopy(pool["legs"]))
    report = {
        "date": date, "scheduled_for": date + " 04:30 PT",
        "generated_at_pt": datetime.now(PT).isoformat(),
        "market_source": "cached" if offline else "live GET",
        "pool_legs": len(pool["legs"]),
        "pool_stats": ctx.stats,
        "pool_rejected": dropped,
        "placer_gate": runs["on"].get("wave_controls", {}).get("side_first_gate"),
        "non_get_calls": sum(c != "GET" for c in calls),
        "selector_shadow": True,
        "rungs": [],
    }
    by_on = {r["target_multiple"]: r for r in runs["on"]["rungs"]}
    for a in runs["off"]["rungs"]:
        b = by_on.get(a["target_multiple"], {"legs": []})
        ka, kb = {key(l) for l in a["legs"]}, {key(l) for l in b["legs"]}
        report["rungs"].append({
            "target": a["target_multiple"],
            "off": {"legs": len(a["legs"]), "posted_mult": a.get("posted_mult"), "decision": a.get("decision")},
            "on": {"legs": len(b["legs"]), "posted_mult": b.get("posted_mult"), "decision": b.get("decision")},
            "removed": [brief(l) for l in a["legs"] if key(l) not in kb],
            "added": [brief(l) for l in b["legs"] if key(l) not in ka],
        })
    return report

def markdown(r):
    s = r["pool_stats"]
    lines = [
        "# Side-first dry-run diff: %s" % r["date"], "",
        "Generated %s. Market data: %s. No orders or quotes were sent (non-GET calls: %d)." %
        (r["generated_at_pt"], r["market_source"], r["non_get_calls"]),
        "The full side-first selector remains in shadow.", "",
        "Pool: %d legs. Aligned: %d. Rejected: %d. Missing main line or projection: %d. Moneyline/other: %d." %
        (r["pool_legs"], s["aligned"], s["rejected"], s["missing"], s["moneyline_or_other"]), "",
        "| Target | Off legs | On legs | Off posted | On posted | Removed | Added |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for x in r["rungs"]:
        lines.append("| %gx | %d | %d | %s | %s | %d | %d |" % (
            x["target"], x["off"]["legs"], x["on"]["legs"], x["off"]["posted_mult"],
            x["on"]["posted_mult"], len(x["removed"]), len(x["added"])))
    def show(l):
        return "%s %s (%s)" % (str(l.get("side") or "").upper(), l.get("ticker"),
                               str(l.get("title") or "").replace("\n", " "))
    for x in r["rungs"]:
        if x["removed"] or x["added"]:
            lines += ["", "## %gx changes" % x["target"], ""]
            lines += ["- removed: " + show(l) for l in x["removed"]]
            lines += ["+ added: " + show(l) for l in x["added"]]
    if r["pool_rejected"]:
        lines += ["", "## Pool legs rejected by the gate", ""]
        lines += ["- %s: %s" % (show(l), "; ".join(l.get("reasons") or [])) for l in r["pool_rejected"]]
    return "\n".join(lines) + "\n"

def cached_get():
    markets = {}
    for p in sorted((ROOT/"research/creative/work/shadow_markets").glob("*.json")):
        try:
            for m in json.loads(p.read_text()):
                if isinstance(m, dict) and m.get("ticker"):
                    markets[m["ticker"]] = m
        except (OSError, ValueError):
            continue
    def get(method, path, body=None):
        u = urlsplit(path)
        if u.path.startswith("/trade-api/v2/markets/"):
            m = markets.get(unquote(u.path.rsplit("/", 1)[1]))
            return (200, {"market": m}) if m else (404, {})
        if u.path == "/trade-api/v2/markets":
            s = (parse_qs(u.query).get("series_ticker") or [""])[0]
            return 200, {"markets": [m for t, m in markets.items() if t.split("-")[0] == s]}
        return 404, {}
    return get

def public_get(method, path, body=None):
    """Unauthenticated read-only market data; works in cron without API credentials."""
    import urllib.request, urllib.error
    if method.upper() != "GET" or not path.startswith("/trade-api/v2/markets"):
        return 403, {}
    req = urllib.request.Request("https://api.elections.kalshi.com" + path, headers={"User-Agent": "master-betting-dry-run"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, {}
    except Exception:
        return 0, {}

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--date", default=datetime.now(PT).date().isoformat())
    ap.add_argument("--pool", nargs="+")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--out-dir", default=str(ROOT/"research/live_snipe/side_first_diffs"))
    a = ap.parse_args(argv)
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with open(out/".lock", "w") as lk:
        try:
            fcntl.flock(lk, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("another side-first diff is running")
            return 4
        paths = a.pool or [str(ROOT/"data/prewarm_pool"/n) for n in
                           ("placer_compat_pool.json", "ncaab_team_legs_separate.json")
                           if (ROOT/"data/prewarm_pool"/n).exists()]
        if not paths:
            raise SystemExit("no candidate pool found")
        pool = load_pool(paths, a.date)
        if not pool["legs"]:
            (out/(a.date+".md")).write_text("# Side-first dry-run diff: %s\n\nNo candidate legs for this date in %s.\n" % (a.date, ", ".join(paths)))
            print("no candidate legs for", a.date)
            return 2
        r = compare(pool, a.date, cached_get() if a.offline else public_get, offline=a.offline)
        r["pools"] = [str(p) for p in paths]
        for suffix, content in ((".json", json.dumps(r, indent=1, default=str)), (".md", markdown(r))):
            dest = out/(a.date+suffix)
            tmp = dest.with_suffix(dest.suffix+".tmp")
            tmp.write_text(content)
            tmp.replace(dest)
        print(markdown(r).split("\n## ")[0])
        print("wrote", out/(a.date+".md"))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
