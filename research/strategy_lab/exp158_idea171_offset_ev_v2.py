#!/usr/bin/env python3
"""Exp 158 / IDEA-215: IDEA-171 offset-EV print, side-correct ask (v2).

PAPER ONLY. Offsets come from exp131_nhl_points_yes_offsets_frozen.json (frozen, not refit).
The Exp 135 script and its results are NOT edited. This file is the scorer of record for
IDEA-171: the 14-night grade (A/E by offset-EV tercile, night-clustered, plus log-score of
offset EV vs ask EV) must be run against this file only, never against
exp135_idea171_offset_ev_receipts.py, whose ask_of read ask_at_place first (YES price on NO legs).

Ask of the bought side = exp157_floor_tier_score_v2.ask_of:
  side_ask if present; else NO = 1 - bid_at_place or ask; YES = ask_at_place / live_ask / ask.

Every printed Dec 2 receipt is IN-SAMPLE (offsets fit Nov 6-29). Grade only after 14+ nights.

Usage:
  python3 exp158_idea171_offset_ev_v2.py          # print (default)
  python3 exp158_idea171_offset_ev_v2.py grade    # refuses until 14+ nights
"""
from __future__ import annotations

import importlib.util
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

PT = timezone(timedelta(hours=-8))
ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/strategy_lab"
OFFSETS = OUT / "exp131_nhl_points_yes_offsets_frozen.json"
PLACED_DIR = ROOT / "research/live_snipe/dec02_hp"
SNIPE = ROOT / "research/live_snipe"
JSONL = ROOT / "data/real_kalshi_combos.jsonl"
PRINT = OUT / "exp158_idea171_offset_ev_v2_PRINT.txt"
RESULTS = OUT / "exp158_idea171_offset_ev_v2_results.json"

spec = importlib.util.spec_from_file_location("e157", OUT / "exp157_floor_tier_score_v2.py")
e157 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e157)

# reuse Exp 135 helpers without executing its main (no writes to exp135 files)
spec135 = importlib.util.spec_from_file_location("e135", OUT / "exp135_idea171_offset_ev_receipts.py")
e135 = importlib.util.module_from_spec(spec135)
spec135.loader.exec_module(e135)


def old_ask_of(leg):
    v = leg.get("ask_at_place", leg.get("live_ask", leg.get("ask")))
    return None if v is None or v == "" else float(v)


def ev_from_legs(legs, offsets, payout, stake, ask_fn):
    if not legs or not stake or not payout:
        return None
    asks, offs, unmapped, missing = [], [], [], 0
    for l in legs:
        if not isinstance(l, dict):
            missing += 1
            continue
        ask = ask_fn(l)
        if ask is None:
            missing += 1
            continue
        asks.append(float(ask))
        key = e135.family_key(l.get("ticker") or "", l.get("side") or "yes")
        if key and key in offsets:
            offs.append(float(offsets[key]["mean_y_minus_ask"]))
        else:
            offs.append(0.0)
            if l.get("ticker"):
                unmapped.append(l.get("ticker"))
    if not asks:
        return None
    asks = np.array(asks, float)
    offs = np.array(offs, float)
    mult = float(payout) / float(stake)
    j = lambda p: float(np.prod(np.clip(p, 0.01, 0.99)))
    return dict(
        n_legs=int(len(asks)),
        n_legs_missing_ask=int(missing),
        posted_or_payout_over_allin=e135.r4(mult),
        ask_EV=e135.r3(j(asks) * mult),
        ask_EV_raw=float(j(asks) * mult),
        offset_EV_all_family=e135.r3(j(asks + offs) * mult),
        offset_EV_all_family_raw=float(j(asks + offs) * mult),
        n_unmapped_families=len(unmapped),
        unmapped_families=unmapped,
        stake=e135.r4(float(stake)),
        payout_if_win=e135.r4(float(payout)),
    )


def night_of(rec, default=None):
    for k in ("slate_date", "ts_pt", "ts", "ts_rfq", "placed_at"):
        v = rec.get(k)
        if v:
            s = str(v)
            if len(s) >= 10 and s[0:4].isdigit():
                return s[:10]
    return default


def load_placed():
    rows = []
    # Same population as Exp 135: dec02_hp placed_*.json, plus any later-night
    # (Dec 3+) placed_*.json under live_snipe. Do not pull Nov 29-Dec 1 folders
    # into the IDEA-171 print (Exp 135 was Dec 2+ only).
    paths = sorted(PLACED_DIR.glob("placed_*.json"))
    if SNIPE.exists():
        for p in SNIPE.rglob("placed_*.json"):
            if p.resolve() in {x.resolve() for x in paths}:
                continue
            try:
                a = json.loads(p.read_text())
            except Exception:
                continue
            if not isinstance(a, dict):
                continue
            n = night_of(a)
            if n and n >= "2026-12-03":
                paths.append(p)
    seen = set()
    for p in paths:
        if p.resolve() in seen:
            continue
        seen.add(p.resolve())
        a = json.loads(p.read_text())
        if not isinstance(a, dict) or not isinstance(a.get("legs"), list):
            continue
        tag = a.get("tag") or p.stem.replace("placed_", "")
        stake = a.get("stake_allin") or a.get("stake")
        payout = a.get("payout_if_win") or a.get("payout")
        rows.append(dict(
            source=str(p.relative_to(ROOT)),
            tag=tag,
            night=night_of(a, "2026-12-02"),
            ts_pt=a.get("ts_pt") or a.get("ts"),
            legs=a["legs"],
            stake=stake,
            payout=payout,
            label=a.get("label"),
            paper=a.get("paper"),
        ))
    return rows


def fmt_ev(ev, key, raw_key):
    if not ev:
        return None
    s = ev.get(key)
    raw = ev.get(raw_key)
    if raw is not None and (s == 0 or (s is not None and s < 0.001)):
        return f"{raw:.6g}"
    return s


def main(argv=None):
    import sys
    argv = list(sys.argv[1:] if argv is None else argv)
    mode = argv[0] if argv else "print"
    generated = datetime.now(PT).strftime("%Y-%m-%d %I:%M:%S %p PT")
    offsets, raw_off = e135.load_offsets()
    placed = load_placed()
    jsonl = e135.load_jsonl_dec2plus()

    receipts = []
    seen_sig = set()
    official = [r for r in placed if r["source"].endswith("placed_Cb.json")]
    others = [r for r in placed if not r["source"].endswith("placed_Cb.json")] + jsonl
    for r in official + others:
        ev_preview_stake = (r.get("tag"), r.get("stake"), r.get("payout"), r.get("night"))
        if ev_preview_stake in seen_sig and str(r.get("source", "")).endswith(
                ("reconstructed.json", "C_third_01a23930-6a60.json")):
            continue
        seen_sig.add(ev_preview_stake)
        if r.get("source") in {x.get("source") for x in receipts}:
            continue
        ev_new = ev_from_legs(r["legs"], offsets, r.get("payout"), r.get("stake"), e157.ask_of)
        ev_old = ev_from_legs(r["legs"], offsets, r.get("payout"), r.get("stake"), old_ask_of)
        rec = {k: r[k] for k in r if k != "legs"}
        rec["in_sample"] = True
        rec["in_sample_reason"] = (
            "Offsets are the Exp 131 frozen map fit on k_legs Nov 6-29. Dec 2 receipts were already "
            "described with these same offsets in Exp 131. Not a holdout. Score A/E only after 14+ nights."
        )
        rec["ev"] = ev_new
        rec["ev_old_ask_at_place"] = ev_old
        rec["changed"] = bool(
            ev_new and ev_old and abs(ev_new["ask_EV_raw"] - ev_old["ask_EV_raw"]) > 1e-12
        )
        rec["n_no_legs"] = sum(1 for z in r["legs"] if isinstance(z, dict) and str(z.get("side", "")).lower() == "no")
        receipts.append(rec)

    nights = [r.get("night") for r in receipts]
    win = e135.idea56_nights(nights)
    changed = [r for r in receipts if r.get("changed")]
    unchanged = [r for r in receipts if r.get("ev") and not r.get("changed")]

    out = {
        "exp": 158,
        "idea": "IDEA-215 / IDEA-171 v2",
        "paper_only": True,
        "generated_at_pt": generated,
        "scorer_of_record_for_idea171_grade": "exp158_idea171_offset_ev_v2.py",
        "grade_against_this_file_only": True,
        "do_not_grade": "exp135_idea171_offset_ev_receipts.py (broken NO-leg ask)",
        "ask_rule": "exp157_floor_tier_score_v2.ask_of: side_ask, else NO 1-bid_at_place or ask, YES ask_at_place/live_ask/ask",
        "offset_map": str(OFFSETS.relative_to(ROOT)),
        "offset_window": (raw_off.get("window") if isinstance(raw_off, dict) else None) or "2026-11-06..2026-11-29",
        "offset_is": "family x side mean(y-ask) from the frozen Exp 131 file; families not in the map get offset 0",
        "all_receipts_marked": "IN-SAMPLE",
        "idea56_receipts": win,
        "n_receipts": len(receipts),
        "n_changed": len(changed),
        "n_unchanged": len(unchanged),
        "receipts": receipts,
        "old_vs_new": [
            dict(
                tag=r.get("tag"),
                source=r.get("source"),
                night=r.get("night"),
                n_legs=(r.get("ev") or {}).get("n_legs"),
                n_no_legs=r.get("n_no_legs"),
                old_ask_EV=(r.get("ev_old_ask_at_place") or {}).get("ask_EV_raw"),
                new_ask_EV=(r.get("ev") or {}).get("ask_EV_raw"),
                old_offset_EV=(r.get("ev_old_ask_at_place") or {}).get("offset_EV_all_family_raw"),
                new_offset_EV=(r.get("ev") or {}).get("offset_EV_all_family_raw"),
                changed=r.get("changed"),
            )
            for r in receipts
        ],
        "dec02_Ab_Bb": [
            {"tag": r.get("tag"), "ask_EV": (r.get("ev") or {}).get("ask_EV"),
             "offset_EV_all_family": (r.get("ev") or {}).get("offset_EV_all_family"),
             "expected_ask_EV": 0.909 if r.get("tag") == "Ab" else (0.821 if r.get("tag") == "Bb" else None),
             "expected_offset_EV": 0.555 if r.get("tag") == "Ab" else (0.471 if r.get("tag") == "Bb" else None),
             "unchanged_from_exp135": not r.get("changed"),
             }
            for r in receipts if r.get("tag") in ("Ab", "Bb")
        ],
        "grade_rule": (
            "After 14+ distinct receipt nights, A/E by offset-EV tercile, night-clustered, "
            "plus whether offset EV is closer to realized than ask EV (log score). "
            "Grade ONLY with this file (exp158_idea171_offset_ev_v2.py). Until then: print only, IN-SAMPLE, no grade."
        ),
        "verdict": None,
        "confidence": "high",
    }

    n_days = win["n_days"]
    if mode == "grade":
        if n_days < 14:
            out["verdict"] = "TOO_EARLY_TO_GRADE"
            out["verdict_reason"] = (
                f"Only {n_days} receipt night(s) ({win['date_min']}..{win['date_max']}); IDEA-56 TOO SHORT. "
                "A/E by tercile is not scored. Re-run grade after 14+ nights, on THIS file only."
            )
        else:
            out["verdict"] = "GRADE_NOT_IMPLEMENTED_IN_THIS_CYCLE"
            out["verdict_reason"] = "14+ nights not yet available in this cycle; hook is in this script for a later run."
    else:
        out["verdict"] = "PRINTED_IN_SAMPLE"
        out["verdict_reason"] = (
            f"Printed side-correct offset EV beside ask EV for {len(receipts)} Dec 2+ receipt(s), "
            f"all marked IN-SAMPLE. {len(changed)} changed vs the Exp 135 ask_at_place print. "
            f"IDEA-56: {win}. Grade withheld until 14+ nights, and must use this file only."
        )

    RESULTS.write_text(json.dumps(out, indent=2, default=str) + "\n")

    lines = [
        "Exp 158 / IDEA-215 — IDEA-171 offset-EV reprint with v2 side-correct ask. PAPER ONLY.",
        "FROZEN PRINT. IDEA-171's 14-night grade must be graded against exp158_idea171_offset_ev_v2.py only,",
        "never against exp135_idea171_offset_ev_receipts.py.",
        f"Generated {generated}. Offset window {out['offset_window']}. All receipts IN-SAMPLE.",
        f"Ask rule: {out['ask_rule']}",
        f"n_receipts={len(receipts)}  n_changed={len(changed)}  n_unchanged={len(unchanged)}  IDEA-56 {win}",
        "",
        "OLD (ask_at_place first, Exp 135)  vs  NEW (v2.ask_of):",
    ]
    for r in out["old_vs_new"]:
        def g(x):
            return None if x is None else (f"{x:.6g}" if x < 0.001 else f"{x:.4g}")
        flag = "CHANGED" if r["changed"] else "unchanged"
        lines.append(
            f"  [{r['night']}] {r['tag']}  n={r['n_legs']} NO={r['n_no_legs']}  "
            f"ask EV {g(r['old_ask_EV'])} -> {g(r['new_ask_EV'])}  "
            f"offset EV {g(r['old_offset_EV'])} -> {g(r['new_offset_EV'])}  {flag}  src={r['source']}"
        )
    for r in out["dec02_Ab_Bb"]:
        lines.append(
            f"Ab/Bb check {r['tag']}: new ask EV {r['ask_EV']} (Exp 131 expected {r['expected_ask_EV']}), "
            f"new offset EV {r['offset_EV_all_family']} (expected {r['expected_offset_EV']}), "
            f"unchanged_from_exp135={r['unchanged_from_exp135']}"
        )
    lines.append(f"Verdict: {out['verdict']} ({out['confidence']}). {out['verdict_reason']}")
    text = "\n".join(lines) + "\n"
    PRINT.write_text(text)
    (OUT / "exp158_idea171_offset_ev_v2_SUMMARY.txt").write_text(text)
    print(text, end="")


if __name__ == "__main__":
    main()
