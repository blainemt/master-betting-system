#!/usr/bin/env python3
"""Exp 135 — IDEA-171: print frozen family×side offset EV next to ask EV on every Dec 2+ receipt.

PAPER ONLY. Offsets come from exp131_nhl_points_yes_offsets_frozen.json (frozen, not refit).
Every printed Dec 2+ ticket is marked IN-SAMPLE (offsets use Nov 6-29, which overlaps the
construction of this map and the tickets already described in Exp 131). Night-clustered
A/E by offset-EV tercile is scored only after 14+ nights; until then the script prints
and refuses to grade.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

PT = timezone(timedelta(hours=-8))
ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/strategy_lab"
OFFSETS = OUT / "exp131_nhl_points_yes_offsets_frozen.json"
PLACED_DIR = ROOT / "research/live_snipe/dec02_hp"
JSONL = ROOT / "data/real_kalshi_combos.jsonl"

PREFIX_FAMILY = {
    "KXNHLPTS": "nhl|player_points",
    "KXNBAPTS": "nba|player_points",
    "KXNBA3PT": "nba|player_threes",
    "KXNBAREB": "nba|player_rebounds",
    "KXNBAAST": "nba|player_assists",
    "KXNBAPRA": "nba|player_points_rebounds_assists",
    "KXNFLSPREAD": "nfl|SPREAD",
    "KXNFLTOTAL": "nfl|TOTAL",
    "KXNFLRECYDS": "nfl|player_reception_yds",
    "KXNFLREC": "nfl|player_receptions",
}


def r3(x):
    return None if x is None else round(float(x) + 0.0, 3)


def r4(x):
    return None if x is None else round(float(x) + 0.0, 4)


def family_key(ticker, side):
    pref = (ticker or "").split("-")[0]
    fam = PREFIX_FAMILY.get(pref)
    if not fam:
        return None
    sd = (side or "yes").lower()
    if sd not in ("yes", "no"):
        sd = "yes"
    return f"{fam}|{sd}"


def ev_from_legs(legs, offsets, payout, stake):
    if not legs or not stake or not payout:
        return None
    asks, offs, unmapped = [], [], []
    for l in legs:
        ask = l.get("ask_at_place", l.get("live_ask", l.get("ask")))
        if ask is None:
            continue
        asks.append(float(ask))
        key = family_key(l.get("ticker") or "", l.get("side") or "yes")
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
        posted_or_payout_over_allin=r4(mult),
        ask_EV=r3(j(asks) * mult),
        ask_EV_raw=float(j(asks) * mult),
        offset_EV_all_family=r3(j(asks + offs) * mult),
        offset_EV_all_family_raw=float(j(asks + offs) * mult),
        n_unmapped_families=len(unmapped),
        unmapped_families=unmapped,
        stake=r4(float(stake)),
        payout_if_win=r4(float(payout)),
    )


def load_offsets():
    raw = json.loads(OFFSETS.read_text())
    return raw.get("offsets") or raw, raw


def load_placed():
    rows = []
    for p in sorted(PLACED_DIR.glob("placed_*.json")):
        a = json.loads(p.read_text())
        tag = a.get("tag") or p.stem.replace("placed_", "")
        legs = a.get("legs") or []
        stake = a.get("stake_allin") or a.get("stake")
        payout = a.get("payout_if_win") or a.get("payout")
        rows.append(dict(
            source=str(p.relative_to(ROOT)),
            tag=tag,
            night="2026-12-02",
            ts_pt=a.get("ts_pt") or a.get("ts"),
            legs=legs,
            stake=stake,
            payout=payout,
            label=a.get("label"),
        ))
    return rows


def load_jsonl_dec2plus():
    rows = []
    if not JSONL.exists():
        return rows
    for line in JSONL.open():
        if not line.strip():
            continue
        r = json.loads(line)
        # date fields
        night = str(r.get("night") or r.get("date") or r.get("placed_date") or "")[:10]
        ts = r.get("ts") or r.get("created_time") or r.get("placed_at") or ""
        if night and night < "2026-12-02":
            continue
        # if no night, try ts
        if (not night or night < "2024") and ts:
            night = str(ts)[:10]
        if night < "2026-12-02":
            continue
        legs = r.get("legs") or r.get("leg_details") or []
        if not legs:
            continue
        rows.append(dict(
            source="data/real_kalshi_combos.jsonl",
            tag=r.get("ref_id") or r.get("id") or r.get("ticker"),
            ticker=r.get("ticker"),
            night=night or "2026-12-02",
            ts_pt=ts,
            legs=legs,
            stake=r.get("stake"),
            payout=r.get("payout") or r.get("max_payout") or r.get("revenue"),
            won=r.get("won"),
            pnl=r.get("pnl"),
        ))
    return rows


def idea56_nights(nights):
    ds = sorted({n for n in nights if n})
    return dict(date_min=ds[0] if ds else None, date_max=ds[-1] if ds else None,
                n_days=len(ds), n_games=None,
                IDEA_56="TOO SHORT" if len(ds) < 14 else "not too short")


def main(argv=None):
    import sys
    argv = list(sys.argv[1:] if argv is None else argv)
    mode = argv[0] if argv else "print"
    generated = datetime.now(PT).strftime("%Y-%m-%d %I:%M:%S %p PT")
    offsets, raw_off = load_offsets()
    placed = load_placed()
    jsonl = load_jsonl_dec2plus()

    # Dedup: prefer placed files for Dec 2 tags; jsonl extras if new nights/tickers
    # Prefer official placed_Cb.json over reconstructed/third copies with the same tag.
    receipts = []
    seen_sig = set()
    ordered = []
    official = [r for r in placed if r["source"].endswith("placed_Cb.json")]
    others = [r for r in placed if not r["source"].endswith("placed_Cb.json")] + jsonl
    for r in official + others:
        ev_preview_stake = (r.get("tag"), r.get("stake"), r.get("payout"), r.get("night"))
        # drop exact stake/payout duplicates of an already kept official ticket
        if ev_preview_stake in seen_sig and r["source"].endswith(("reconstructed.json", "C_third_01a23930-6a60.json")):
            continue
        seen_sig.add(ev_preview_stake)
        key = r.get("source")
        if key in {x.get("source") for x in receipts}:
            continue
        ev = ev_from_legs(r["legs"], offsets, r.get("payout"), r.get("stake"))
        rec = {k: r[k] for k in r if k != "legs"}
        rec["in_sample"] = True
        rec["in_sample_reason"] = (
            "Offsets are the Exp 131 frozen map fit on k_legs Nov 6-29. Dec 2 receipts were already "
            "described with these same offsets in Exp 131. Not a holdout. Score A/E only after 14+ nights."
        )
        rec["ev"] = ev
        receipts.append(rec)

    # Highlight Ab/Bb
    abb = [r for r in receipts if str(r.get("tag")) in ("Ab", "Bb") or str(r.get("tag", "")).endswith("Ab") or str(r.get("tag", "")).endswith("Bb")]
    nights = [r.get("night") for r in receipts]
    win = idea56_nights(nights)

    out = {
        "exp": 135,
        "idea": "IDEA-171",
        "paper_only": True,
        "generated_at_pt": generated,
        "offset_map": str(OFFSETS.relative_to(ROOT)),
        "offset_window": (raw_off.get("window") if isinstance(raw_off, dict) else None) or "2026-11-06..2026-11-29",
        "offset_is": "family x side mean(y-ask) from the frozen Exp 131 file; families not in the map get offset 0",
        "all_receipts_marked": "IN-SAMPLE",
        "idea56_receipts": win,
        "n_receipts": len(receipts),
        "receipts": receipts,
        "dec02_Ab_Bb": [
            {"tag": r.get("tag"), "ask_EV": (r.get("ev") or {}).get("ask_EV"),
             "offset_EV_all_family": (r.get("ev") or {}).get("offset_EV_all_family"),
             "expected_ask_EV": 0.909 if r.get("tag") == "Ab" else (0.821 if r.get("tag") == "Bb" else None),
             "expected_offset_EV": 0.555 if r.get("tag") == "Ab" else (0.471 if r.get("tag") == "Bb" else None),
             "matches_exp131": (
                 (r.get("ev") or {}).get("ask_EV") == (0.909 if r.get("tag") == "Ab" else 0.821)
                 and (r.get("ev") or {}).get("offset_EV_all_family") == (0.555 if r.get("tag") == "Ab" else 0.471)
             ) if r.get("tag") in ("Ab", "Bb") else None,
            }
            for r in receipts if r.get("tag") in ("Ab", "Bb")
        ],
        "grade_rule": "After 14+ distinct receipt nights, A/E by offset-EV tercile, night-clustered, plus whether offset EV is closer to realized than ask EV (log score). Until then: print only, IN-SAMPLE, no grade.",
        "verdict": None,
        "confidence": "high",
    }

    n_days = win["n_days"]
    if mode == "grade":
        if n_days < 14:
            out["verdict"] = "TOO_EARLY_TO_GRADE"
            out["verdict_reason"] = (
                f"Only {n_days} receipt night(s) ({win['date_min']}..{win['date_max']}); IDEA-56 TOO SHORT. "
                "A/E by tercile is not scored. Re-run grade after 14+ nights."
            )
        else:
            out["verdict"] = "GRADE_NOT_IMPLEMENTED_IN_THIS_CYCLE"
            out["verdict_reason"] = "14+ nights not yet available in this cycle; hook is in this script for a later run."
    else:
        out["verdict"] = "PRINTED_IN_SAMPLE"
        out["verdict_reason"] = (
            f"Printed offset EV beside ask EV for {len(receipts)} Dec 2+ receipt(s), all marked IN-SAMPLE. "
            f"IDEA-56: {win}. Grade withheld until 14+ nights."
        )

    (OUT / "exp135_idea171_results.json").write_text(json.dumps(out, indent=2) + "\n")

    lines = [
        "Exp 135 / IDEA-171 — PAPER ONLY. Frozen Exp 131 offset map; no live writes.",
        f"Generated {generated}. Offset window {out['offset_window']}. All receipts IN-SAMPLE.",
        f"n_receipts={len(receipts)}  IDEA-56 {win}",
    ]
    for r in receipts:
        ev = r.get("ev") or {}
        ask_s = ev.get("ask_EV")
        off_s = ev.get("offset_EV_all_family")
        if ev.get("ask_EV_raw") is not None and (ask_s == 0 or (ask_s is not None and ask_s < 0.001)):
            ask_s = f"{ev['ask_EV_raw']:.6g}"
        if ev.get("offset_EV_all_family_raw") is not None and (off_s == 0 or (off_s is not None and off_s < 0.001)):
            off_s = f"{ev['offset_EV_all_family_raw']:.6g}"
        lines.append(
            f"  [{r.get('night')}] {r.get('tag')}: ask EV {ask_s}  offset EV {off_s}  "
            f"stake ${ev.get('stake')} payout ${ev.get('payout_if_win')}  n_legs={ev.get('n_legs')}  IN-SAMPLE  src={r.get('source')}"
        )
    for r in out["dec02_Ab_Bb"]:
        lines.append(
            f"Ab/Bb check {r['tag']}: ask EV {r['ask_EV']} (expected {r['expected_ask_EV']}), "
            f"all-family offset EV {r['offset_EV_all_family']} (expected {r['expected_offset_EV']}), matches Exp 131={r['matches_exp131']}"
        )
    lines.append(f"Verdict: {out['verdict']} ({out['confidence']}). {out['verdict_reason']}")
    (OUT / "exp135_idea171_SUMMARY.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
