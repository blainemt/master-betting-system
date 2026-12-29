#!/usr/bin/env python3
"""Exp 138 illustration (IDEA-174): quote-only Ab/Bb EV if tagged NHL 1+ .50-.65
YES legs are swapped to NO at 1-bid. IN-SAMPLE, not the Dec 10 forward look.
PAPER / READ-ONLY. Does not edit frozen Exp 131 files. Does not place or tag live.
"""
from __future__ import annotations
import json, math, hashlib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
HERE = Path(__file__).resolve().parent
HP = HERE.parents[1] / "research" / "live_snipe" / "dec02_hp"
OUT = HERE / "exp138_idea174_results.json"
SUM = HERE / "exp138_idea174_SUMMARY.txt"
SPEC = HERE / "exp138_idea174_nhl_sideswap_forward_spec.md"
SHA = HERE / "exp138_idea174_SHA256.txt"
FROZEN = {
    "exp131_nhl_points_yes_forward.py":
        "82648eddba4f870c3fea4af6843e434b53ef8df9b9dc88a730d820b102a1ccb3",
    "exp131_nhl_points_yes_forward_spec.md":
        "30a6d28cc40e12ba9f9332a6fc2db80a42d6cc1ab630c8838299934fae7dd5ca",
    "exp131_nhl_points_yes_offsets_frozen.json":
        "1b381b3c7a030de815a314ddff720f8c4455a221d5c0ff0cb6e734f1a62f1cc0",
}


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def ask_bid(leg):
    # Prefer live_ask/live_bid: that is what built the receipt's ask_joint / posted_mult.
    ask = leg.get("live_ask", leg.get("ask_at_place", leg.get("ask")))
    bid = leg.get("live_bid", leg.get("bid_at_place", leg.get("bid")))
    return (None if ask is None else float(ask),
            None if bid is None else float(bid))


def is_nhl_pts_1plus(leg) -> bool:
    tk = leg.get("ticker") or ""
    if "NHLPTS" not in tk:
        return False
    line = str(leg.get("line") or "")
    return line.startswith("1") or tk.endswith("-1") or tk.endswith("-1".upper())


def in_band(ask) -> bool:
    return ask is not None and 0.50 <= ask <= 0.65


def ev_posted_allin(joint):
    fee = 0.07 * joint * (1.0 - joint)
    return joint * (1.0 / joint) / (1.0 + fee)  # = 1/(1+fee)


def ev_fill(joint, payout, stake):
    return joint * payout / stake


def process(tag: str) -> dict:
    t = json.loads((HP / f"placed_{tag}.json").read_text())
    legs = t["legs"]
    payout, stake = t["payout_if_win"], t["est_allin"]
    posted = t["posted_mult"]
    orig, swapped, dropped = [], [], []
    tags = []
    for leg in legs:
        a, b = ask_bid(leg)
        orig.append(a)
        swap = (is_nhl_pts_1plus(leg) and (leg.get("side") or "yes") == "yes" and in_band(a))
        if swap:
            if b is None:
                tags.append(dict(ticker=leg["ticker"], tagged=False, reason="missing_bid"))
                swapped.append(a)
                dropped.append(None)  # keep? drop needs skip
                continue
            no_ask = 1.0 - b
            swapped.append(no_ask)
            dropped.append(None)  # marker: exclude from dropped product
            tags.append(dict(
                ticker=leg["ticker"], game=leg.get("game"), line=leg.get("line"),
                side="yes", yes_ask=a, yes_bid=b, no_ask=no_ask,
                yes_mult=1.0 / a, no_mult=1.0 / no_ask,
                tag="IDEA-174_NO_ALTERNATIVE",
            ))
        else:
            swapped.append(a)
            dropped.append(a)
    def prod(xs):
        p = 1.0
        n = 0
        for x in xs:
            if x is None:
                continue
            p *= x
            n += 1
        return p, n
    jo, _ = prod(orig)
    js, _ = prod(swapped)
    jd, n_drop = prod(dropped)
    n_tagged = sum(1 for x in tags if x.get("tag") == "IDEA-174_NO_ALTERNATIVE")
    return {
        "tag": tag,
        "path": str(HP / f"placed_{tag}.json"),
        "n_legs": len(legs),
        "n_tagged_swaps": n_tagged,
        "tags": tags,
        "original": {
            "ask_joint": jo,
            "posted_mult": posted,
            "payout_if_win": payout,
            "est_allin": stake,
            "ask_EV_at_fill": ev_fill(jo, payout, stake),
            "ask_EV_if_paid_posted_allin": ev_posted_allin(jo),
            "filled_pct_of_posted": t.get("filled_pct_of_posted"),
        },
        "swapped_quote_only": {
            "ask_joint": js,
            "posted_mult": 1.0 / js,
            "ask_EV_if_paid_new_posted_allin": ev_posted_allin(js),
            "note": "Quote-only. No RFQ. Assumes the swapped ticket could be paid its new posted multiplier, all-in. Fill quality unknown.",
        },
        "dropped_tagged_legs_quote_only": {
            "n_legs": n_drop,
            "ask_joint": jd,
            "posted_mult": 1.0 / jd,
            "ask_EV_if_paid_new_posted_allin": ev_posted_allin(jd),
            "note": "Descriptive drop-vs-swap. Not a success metric.",
        },
        "label": "IN-SAMPLE quote-only arithmetic on Dec 2 Ab/Bb, which sit inside the Exp 131 Dec 2-9 window. Do not use to retune the frozen Exp 138 spec.",
    }


def main():
    for fn, expect in FROZEN.items():
        got = sha256(HERE / fn)
        if got != expect:
            raise SystemExit(f"FROZEN HASH MISMATCH {fn}: {got} != {expect} — abort, do not edit frozen files.")
    recs = {tag: process(tag) for tag in ("Ab", "Bb")}
    # also count LLa (should be zero tags)
    lla = process("LLa")
    out = {
        "exp": 138,
        "idea": "IDEA-2026-12-02-174",
        "paper_only": True,
        "not_a_formal_prereg": True,
        "live_builder_unchanged": True,
        "frozen_exp131_files_not_edited": True,
        "frozen_sha256_verified": FROZEN,
        "spec": str(SPEC.name),
        "generated_at_pt": datetime.now(PT).isoformat(timespec="seconds"),
        "forward_look": "one look on/after 2026-12-10 06:00 PT; not run now (Dec 2, window open, no peeking).",
        "illustration": recs,
        "LLa_check_no_primary_tags": {
            "n_tagged_swaps": lla["n_tagged_swaps"],
            "note": "LLa's 15 NHL pts legs are NO on 2+/3+, not YES 1+ at .50-.65. Zero primary tags, as expected.",
        },
        "motivation_exp134_quoted_not_retuned": {
            "YES_r_0.50_0.65": -0.0731, "YES_n": 769, "YES_ci95": [-0.1127, -0.0317],
            "NO_1bid_r": 0.0135, "NO_n": 767, "NO_ci95": [-0.0269, 0.053],
        },
    }
    OUT.write_text(json.dumps(out, indent=2) + "\n")
    # write SHA sidecar after hashing spec + this script (spec hash cannot live in the spec)
    script = Path(__file__).resolve()
    sha_spec = sha256(SPEC)
    sha_script = sha256(script)
    SHA.write_text(
        f"{FROZEN['exp131_nhl_points_yes_forward.py']}  exp131_nhl_points_yes_forward.py\n"
        f"{FROZEN['exp131_nhl_points_yes_forward_spec.md']}  exp131_nhl_points_yes_forward_spec.md\n"
        f"{FROZEN['exp131_nhl_points_yes_offsets_frozen.json']}  exp131_nhl_points_yes_offsets_frozen.json\n"
        f"{sha_spec}  exp138_idea174_nhl_sideswap_forward_spec.md\n"
        f"{sha_script}  exp138_idea174_ab_bb_swap_illustration.py\n"
        "seed=20261202 B=10000 frozen=2026-12-02 PT\n"
        "This sidecar holds the spec hash because a file cannot contain its own SHA-256.\n"
    )

    def fmt(x):
        return f"{x:.4f}" if isinstance(x, float) else str(x)

    lines = []
    w = lines.append
    w("Exp 138 — IDEA-174 NHL points side-swap: frozen exploratory forward spec")
    w("PAPER / forced-attempt tagging only. NOT a formal prereg. Frozen Exp 131 files not edited.")
    w("Generated " + out["generated_at_pt"] + " PT.")
    w("")
    w("SPEC: exp138_idea174_nhl_sideswap_forward_spec.md")
    w("  Score NO minus YES on Exp 131's Dec 2-9 snapshots, primary = NHL PTS 1+ with YES ask in [0.50, 0.65].")
    w("  One look on/after Dec 10 2026 06:00 PT. SWAP SUPPORTS iff mean(delta)>0, CI excludes 0, and mean(r_NO) is not below -0.02.")
    w("  IDEA-56: n_days < 14 = TOO SHORT always.")
    w("  Tag IDEA-174_NO_ALTERNATIVE on paper/forced tickets that want such a YES leg; do not place the swap live.")
    w("  Frozen Exp 131 SHA-256s verified. This spec SHA-256 is in exp138_idea174_SHA256.txt.")
    w("")
    w("IN-SAMPLE illustration (Dec 2 Ab/Bb; inside the forward window; DO NOT retune the spec):")
    for tag, r in recs.items():
        o, s, d = r["original"], r["swapped_quote_only"], r["dropped_tagged_legs_quote_only"]
        w(f"  {tag}: {r['n_legs']} legs, {r['n_tagged_swaps']} tagged swaps.")
        for x in r["tags"]:
            if x.get("tag"):
                w(f"    {x['ticker']}  YES ask {x['yes_ask']:.2f} bid {x['yes_bid']:.2f} -> NO ask {x['no_ask']:.2f}  "
                  f"(mult {x['yes_mult']:.2f}x -> {x['no_mult']:.2f}x)")
        w(f"    original  ask_joint {o['ask_joint']:.6g}  posted {o['posted_mult']:.2f}  "
          f"ask EV at fill {fmt(o['ask_EV_at_fill'])}  posted-allin {fmt(o['ask_EV_if_paid_posted_allin'])}")
        w(f"    swapped   ask_joint {s['ask_joint']:.6g}  posted {s['posted_mult']:.2f}  "
          f"posted-allin ask EV {fmt(s['ask_EV_if_paid_new_posted_allin'])}  (quote-only, no RFQ)")
        w(f"    dropped   {d['n_legs']} legs, posted {d['posted_mult']:.2f}  "
          f"posted-allin ask EV {fmt(d['ask_EV_if_paid_new_posted_allin'])}  (descriptive only)")
    w(f"  LLa tagged swaps: {lla['n_tagged_swaps']} (expected 0; those NHL legs are NO 2+/3+).")
    w("")
    w("Motivation (Exp 134, not retuned): YES 0.50-0.65 r -0.0731 (n=769, CI [-0.1127,-0.0317]); "
      "NO at 1-bid r +0.0135 (n=767, CI [-0.0269,+0.053]).")
    w("Forward look is NOT run today (window still open).")
    SUM.write_text("\n".join(lines) + "\n")
    print(SUM.read_text())
    print("WROTE", OUT, SUM, SHA)


if __name__ == "__main__":
    main()
