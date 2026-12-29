#!/usr/bin/env python3
"""Forward CBB-at-ask tracker.

Grades placed CBB legs by kind against the place-time ask of the bought side
(NO-leg price convention). Target: n >= 200 ask-matched graded legs before CBB
legs are trusted at the ask. As of 2026-12-03 there was no prior ask-matched
graded CBB sample (Blindspots target #6, n_ask=0;
research/blindspots/2026-12-03_cbb-pcal-all-cohort-overstates-spreads.md).

Usage (from repo root):
  python3 research/forward_checks/cbb_at_ask_tracker.py
  python3 research/forward_checks/cbb_at_ask_tracker.py --ingest research/live_snipe/dec04_hp/placed_*.json
  python3 research/forward_checks/cbb_at_ask_tracker.py --no-fetch

Idempotent: appends only new (order_id, ticker, side) rows; fills result only
when a pending market has settled yes/no. Re-running is safe.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import OrderedDict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fc_common as C

LEGS = HERE / "cbb_at_ask_legs.jsonl"
REPORT_JSON = HERE / "cbb_at_ask_report.json"
REPORT_MD = HERE / "cbb_at_ask_report.md"
TARGET_N = 200
DEFAULT_GLOBS = ["research/live_snipe/dec03_hp/placed_*.json"]
KIND_ORDER = ["TOTAL YES", "TOTAL NO", "SPREAD YES", "SPREAD NO", "ML YES", "ML NO"]


def leg_key(row: dict) -> tuple:
    return (row.get("order_id"), row.get("ticker"), str(row.get("side") or "").lower())


def iter_placed(globs: list[str]) -> list[Path]:
    files = []
    seen = set()
    for g in globs:
        for p in sorted(C.ROOT.glob(g) if not Path(g).is_absolute() else Path(g).parent.glob(Path(g).name)):
            rp = p.resolve()
            if rp in seen:
                continue
            seen.add(rp)
            files.append(rp)
    return files


def ingest_file(path: Path) -> list[dict]:
    rec = json.loads(path.read_text())
    order_id = rec.get("order_id") or (rec.get("order") or {}).get("order_id")
    rel = str(path.relative_to(C.ROOT)) if path.is_relative_to(C.ROOT) else str(path)
    out = []
    for L in rec.get("legs") or []:
        if not C.is_cbb(L):
            continue
        ask = C.ask_of(L)
        src = C.ask_source_of(L)
        kind = C.cbb_kind(L)
        out.append({
            "tracker": "cbb_at_ask",
            "target_n": TARGET_N,
            "order_id": order_id,
            "tag": rec.get("tag"),
            "slate_date": rec.get("slate_date"),
            "placed_time_pt": rec.get("ts_pt"),
            "ticker": L["ticker"],
            "leg": L.get("leg"),
            "side": str(L.get("side") or "").lower(),
            "kind": kind,
            "sport": L.get("sport") or "cbb",
            "market": L.get("market"),
            "game": L.get("game"),
            "tip": L.get("tip"),
            "ask": ask,
            "ask_source": src,
            "ask_resolution": C.ask_resolution_note(L, ask, src),
            "ask_at_place_raw": C.fnum(L.get("ask_at_place")),
            "yes_ask_at_place": C.fnum(L.get("yes_ask_at_place")),
            "yes_bid_at_place": C.fnum(L.get("yes_bid_at_place"), L.get("bid_at_place")),
            "implied_no_ask": (
                round(1.0 - C.fnum(L.get("yes_bid_at_place"), L.get("bid_at_place")), 4)
                if str(L.get("side") or "").lower() == "no"
                and C.fnum(L.get("yes_bid_at_place"), L.get("bid_at_place")) is not None
                else None
            ),
            "side_ask": C.fnum(L.get("side_ask")),
            "live_ask": C.fnum(L.get("live_ask"), L.get("ask")),
            "cal_p": C.fnum(L.get("cal_p"), L.get("p_adj")),
            "cal_use": C.fnum(L.get("cal_use")),
            "source_file": rel,
            "market_status": None,
            "result": None,
            "hit": None,
            "settled_time": None,
            "graded_at_pt": None,
        })
    return out


def kind_summaries(rows: list[dict]) -> list[dict]:
    by = {}
    for r in rows:
        by.setdefault(r.get("kind") or "OTHER", []).append(r)
    labels = [k for k in KIND_ORDER if k in by] + sorted(k for k in by if k not in KIND_ORDER)
    out = [C.summarize(by[k], k) for k in labels]
    out.append(C.summarize(rows, "ALL CBB"))
    return out


def write_report(rows: list[dict], n_new: int, n_settled: int) -> dict:
    sums = kind_summaries(rows)
    overall = sums[-1]
    n_tagged = len(rows)
    n_graded = sum(1 for r in rows if r.get("hit") in (0, 1))
    n_pending = sum(1 for r in rows if r.get("hit") not in (0, 1) and not r.get("void"))
    report = OrderedDict(
        tracker="cbb_at_ask",
        run_at_pt=C.now_pt_iso(),
        target_n=TARGET_N,
        n_tagged=n_tagged,
        n_graded=n_graded,
        n_pending=n_pending,
        n_void=sum(1 for r in rows if r.get("void")),
        n_newly_ingested=n_new,
        n_newly_settled=n_settled,
        progress=f"{n_graded}/{TARGET_N}",
        trusted_at_ask=n_graded >= TARGET_N,
        ask_convention=(
            "Place-time ask of the bought side: side_ask if present; else NO: "
            "1-bid_at_place (ask_at_place holds the YES quote on current receipts); "
            "else live_ask/ask. YES: ask_at_place, then live_ask/ask. Never raw "
            "ask_at_place on NO legs."
        ),
        source_note=(
            "Forward sample starts 2026-12-03 (n_ask was 0). Historical CBB "
            "reliability.csv is model-p buckets, not Kalshi-ask-matched, and is "
            "not mixed into this tracker."
        ),
        by_kind=sums,
        legs_file=str(LEGS.relative_to(C.ROOT)),
    )
    REPORT_JSON.write_text(json.dumps(report, indent=2) + "\n")
    lines = [
        "# CBB at-ask forward tracker",
        "",
        f"Run: {report['run_at_pt']} (America/Los_Angeles). "
        f"Target n>={TARGET_N} ask-matched graded legs before CBB is trusted at the ask.",
        "",
        f"Tagged {n_tagged}: **graded {n_graded}**, pending {n_pending}"
        + (f", void {report['n_void']}" if report["n_void"] else "")
        + f". Progress {n_graded}/{TARGET_N}.",
        "",
        "Ask convention: `side_ask` if present; else NO = `1 - bid_at_place` "
        "(because `ask_at_place` is the YES quote on these receipts); else "
        "`live_ask` / `ask`. Never grade a NO leg against raw `ask_at_place`.",
        "",
        "| kind | graded | pending | games | mean ask | hit rate | gap (hit-ask) | Wilson 95% hit | cons. gap (game Jeffreys) | flag |",
        "|---|---:|---:|---:|---:|---:|---:|---|---|---|",
    ]
    for s in sums:
        if s["n"] == 0:
            lines.append(
                f"| {s['kind']} | 0 | {s['n_pending']} | 0 | — | — | — | — | — | pending |"
            )
        else:
            wr = s["wilson_95"]
            flag = "SMALL" if s["small"] else ("trusted-n" if s["n"] >= TARGET_N and s["kind"] == "ALL CBB" else "")
            lines.append(
                f"| {s['kind']} | {s['n']} | {s['n_pending']} | {s['games']} | "
                f"{s['mean_ask']:.3f} | {s['hit_rate']:.3f} | {s['gap']:+.3f} | "
                f"[{wr[0]:.3f}, {wr[1]:.3f}] | "
                f"[{s['cons_gap_lo']:+.3f}, {s['cons_gap_hi']:+.3f}] | {flag} |"
            )
    lines += [
        "",
        "Confidence: hit rates and gaps are not to be treated as a result while "
        "SMALL (n<30 or games<10) or while total graded n is below 200. "
        "The conservative gap uses a game-clustered Jeffreys interval minus mean ask "
        "(same idea as research/forward_tracker). Totals, spreads, and ML are reported "
        "separately because the 'all' reliability cohort is suspected to overstate "
        "regular-season spreads and ML, not totals.",
        "",
    ]
    REPORT_MD.write_text("\n".join(lines))
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ingest", action="append", default=None,
                    help="glob under the repo root (repeatable). Default: dec03_hp placed_*.json")
    ap.add_argument("--no-fetch", action="store_true")
    args = ap.parse_args()
    globs = args.ingest or DEFAULT_GLOBS

    existing = C.load_jsonl(LEGS)
    have = {leg_key(r) for r in existing}
    new_rows = []
    for path in iter_placed(globs):
        for r in ingest_file(path):
            if leg_key(r) not in have:
                new_rows.append(r)
                have.add(leg_key(r))
    if new_rows:
        C.append_jsonl(LEGS, new_rows)
        print(f"ingested {len(new_rows)} new CBB legs from {len(iter_placed(globs))} files -> {LEGS}")
    else:
        print(f"no new legs to ingest ({len(existing)} already tagged)")

    rows = C.load_jsonl(LEGS)
    n_new_settled = 0
    if not args.no_fetch:
        now = C.now_pt_iso()
        updated = []
        for r in rows:
            if r.get("result") in C.SETTLED_RESULT:
                updated.append(r)
                continue
            try:
                m = C.public_market(r["ticker"])
            except Exception as e:
                print(f"[warn] {r['ticker']}: {e}")
                updated.append(r)
                continue
            u = C.grade_row(r, m, now)
            if u.get("result") in C.SETTLED_RESULT and r.get("result") not in C.SETTLED_RESULT:
                n_new_settled += 1
                print(f"settled {u['kind']} {u['ticker']} result={u['result']} hit={u['hit']} ask={u['ask']}")
            elif u.get("void") and not r.get("void"):
                print(f"void {u['ticker']} result={u.get('result')} status={u.get('market_status')}")
            updated.append(u)
        C.write_jsonl_atomic(LEGS, updated)
        rows = updated

    report = write_report(rows, len(new_rows), n_new_settled)
    for s in report["by_kind"]:
        print(C.fmt_summary(s))
    print(f"progress {report['n_graded']}/{TARGET_N} (trusted_at_ask={report['trusted_at_ask']})")
    print(f"wrote {REPORT_JSON} and {REPORT_MD}")


if __name__ == "__main__":
    main()
