"""CLA-478 umpire post-mortem tagger and two-sided counterfactual (research only, weight 0).

Port of stage_pm_tagger.jq plus the leg-veto and ticket counterfactuals in README.md.
NOT EXECUTED: python3 was refused in the runner that wrote it. The jq programs in README.md
produced every number in the report. First step wherever Python runs:

    python3 research/claude_architect/reports/CLA-478_scripts/ump_postmortem.py --check

--check recomputes the tag summary and the leg-veto table from
CLA-289_scripts/shadow_bum_legs_replay2026.jsonl and compares them with the saved jq outputs
(out_leg_veto_cf.jsonl, shadow_ump_postmortem_2026.jsonl).

Never opens a database, never places or quotes anything, never changes a leg probability.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPORTS = HERE.parent
SRC = REPORTS / "CLA-289_scripts" / "shadow_bum_legs_replay2026.jsonl"

ADVERSE_CS = -1.5      # signed called strikes per game against this side
FAVOURABLE_CS = 1.5
NOISY_BUM_Z = -1.0     # BUM z at or below this is a "noisy" plate umpire
FAV_MID = 0.60         # one side per rung: the favoured side
FOLD_SPLIT = "2026-07-01"


def tag_leg(r: dict) -> str:
    a = r.get("signed_csae_pg")
    if r.get("hp") is None or r.get("bum_z") is None:
        return "UMP_UNKNOWN"
    if a is not None and a <= ADVERSE_CS:
        return "UMP_ADVERSE_EXANTE"
    if r["bum_z"] <= NOISY_BUM_Z:
        return "UMP_NOISY_EXANTE"
    if a is not None and a >= FAVOURABLE_CS:
        return "UMP_FAVOURABLE_EXANTE"
    return "UMP_NEUTRAL"


def shadow_row(r: dict) -> dict | None:
    if r.get("mid") is None or r.get("y") is None:
        return None
    a = r.get("signed_csae_pg")
    t = tag_leg(r)
    return {
        "schema": "cla478.ump_postmortem.v1",
        "leg_id": r.get("leg_id"), "d": r.get("d"), "pk": r.get("pk"), "ticker": r.get("ticker"),
        "market": r.get("market"), "side": r.get("side"), "line": r.get("line"),
        "mid": r["mid"], "ask": r.get("ask"), "y": r["y"], "miss": 1 - r["y"],
        "hp": r.get("hp"), "bum_z": r.get("bum_z"), "bum_third": r.get("bum_third"),
        "signed_csae_pg": a, "info_shift_pp": r.get("info_shift_pp"), "ump_tag": t,
        "cf_v1_low_bum": r.get("bum_third") == "low",
        "cf_v2_zone_hurts": (a or 0) <= ADVERSE_CS,
        "cf_v3_bumz_le_m1": (r.get("bum_z") or 0) <= NOISY_BUM_Z,
        "usable_prebet": bool(r.get("usable_prebet") or False),
        "attributable": False, "applied_shift_pp": 0, "never_gate": True,
    }


RULES = {
    "V1_low_bum": lambda r: r.get("bum_third") == "low",
    "V2_zone_hurts": lambda r: (r.get("signed_csae_pg") or 0) <= ADVERSE_CS,
    "V3_bumz_le_m1": lambda r: (r.get("bum_z") or 0) <= NOISY_BUM_Z,
    "V4_unqualified_or_missing": lambda r: r.get("bum_third") is None,
}


def summ(rows: list[dict]) -> dict:
    n = len(rows)
    if n == 0:
        return {"n": 0}
    by_game: dict = defaultdict(float)
    for r in rows:
        by_game[r["pk"]] += r["y"] - r["mid"]
    return {
        "n": n,
        "miss": sum(1 - r["y"] for r in rows),
        "exp_miss": round(sum(1 - r["mid"] for r in rows), 1),
        "hit": round(sum(r["y"] for r in rows) / n, 4),
        "mid": round(sum(r["mid"] for r in rows) / n, 4),
        "se_pp": round(math.sqrt(sum(v * v for v in by_game.values())) / n * 100, 1),
    }


def leg_veto_table(rows: list[dict]) -> list[dict]:
    fav = [r for r in rows if r.get("mid") is not None and r.get("y") is not None and r["mid"] >= FAV_MID]
    out = []
    for name, rule in RULES.items():
        for fold in ("test_JulSep", "train_MarJun"):
            f = [r for r in fav if (r["d"] < FOLD_SPLIT) == (fold == "train_MarJun")]
            v = [r for r in f if rule(r)]
            k = [r for r in f if not rule(r)]
            out.append({"rule": name, "fold": fold, "all": summ(f), "vetoed": summ(v), "kept": summ(k)})
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--src", default=str(SRC))
    args = ap.parse_args()
    rows = [json.loads(x) for x in Path(args.src).read_text().splitlines() if x.strip()]
    tags = [s for s in (shadow_row(r) for r in rows) if s]
    if not args.check:
        for s in tags:
            print(json.dumps(s))
        return
    saved = [json.loads(x) for x in (HERE / "shadow_ump_postmortem_2026.jsonl").read_text().splitlines() if x.strip()]
    assert len(saved) == len(tags), (len(saved), len(tags))
    for a, b in zip(saved, tags):
        assert a["ump_tag"] == b["ump_tag"], (a["leg_id"], a["ump_tag"], b["ump_tag"])
    want = [json.loads(x) for x in (HERE / "out_leg_veto_cf.jsonl").read_text().splitlines() if x.strip()]
    got = leg_veto_table(rows)
    key = lambda d: (d["rule"], d["fold"])
    for w, g in zip(sorted(want, key=key), sorted(got, key=key)):
        for part in ("all", "vetoed", "kept"):
            assert w[part]["n"] == g[part]["n"] and w[part]["miss"] == g[part]["miss"], (key(w), part)
    print("CHECK OK", len(tags), "tagged legs;", len(got), "veto cells match")


if __name__ == "__main__":
    main()
