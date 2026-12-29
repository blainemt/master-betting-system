#!/usr/bin/env python3
"""CLA-434 NHL penalty / power-play post-mortem annotator and ticket counterfactual (research only).

STATUS: UNEXECUTED. The parallel research runner refused every python3 form on
2026-12-27, so this port was written against the executed jq stage
`stage_pm434.jq` and has never been run. `--selftest` compares its output with
`tests/expected_pm.jsonl` (recorded from the jq stage on the three-ticket fixture).

Inputs (JSONL, read-only; no database is opened):
  slate_rank_xppg.jsonl   {gid, d, xppg, xpen, rk, terc}
  tk434.jsonl             one row per NHL-bearing ticket {ticket, tag, d, n, miss, nul, nhl, stake, ct, sports, won}
  legs434t.jsonl          one row per NHL ticket-leg (see README for fields)

Outputs: rows with schema cla434.nhl07.pm.v1 (per ticket-leg) followed by
cla434.nhl07.pm_ticket.v1 (per ticket). Every row is log_only.

Nothing here places orders, sends RFQs, or touches live model code.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable

HERE = Path(__file__).resolve().parent
PM_LEG = "cla434.nhl07.pm.v1"
PM_TICKET = "cla434.nhl07.pm_ticket.v1"
REUSE_SHARE_FLAG = 0.30
REUSE_MIN_COPIES = 3          # jq: copies > 2
DEFAULT_REPLACEMENT_P = 0.90  # used when a vetoed leg has no recorded ask


def jq_round(x: float, scale: int = 1000) -> float:
    """jq `round` rounds half away from zero; Python round() is banker's rounding."""
    v = x * scale
    r = math.floor(abs(v) + 0.5) * (1 if v >= 0 else -1)
    return r / scale


def read_mixed(paths: Iterable[Path]):
    ranks, tickets, legs = {}, {}, []
    for p in paths:
        with open(p) as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                r = json.loads(line)
                if "terc" in r:
                    ranks[str(r["gid"])] = r["terc"]
                elif "won" in r:
                    tickets[r["ticket"]] = r
                else:
                    legs.append(r)
    return ranks, tickets, legs


def mechanism(l: dict) -> str:
    y, sd, ser, kind = l.get("y"), l.get("sd"), l.get("ser"), l.get("kind")
    if y is None:
        return "ungraded"
    if y == 1:
        return "hit"
    if ser == "GAME":
        return "moneyline_miss"
    if sd == "no" and l.get("ppdrv") is True:
        return "pp_driven"
    if sd == "no" and l.get("ppdrv") is False:
        return "even_strength"
    if sd == "yes" and kind == "player" and l.get("tppg") == 0:
        return "pp_starved_floor"
    if sd == "yes":
        return "floor_miss_other"
    return "unknown"


def annotate(ranks: dict, tickets: dict, legs: list[dict]) -> list[dict]:
    slate_tickets = Counter(t["d"] for t in tickets.values())
    copies = Counter((l["td"], l["uq"]) for l in legs)
    out = []
    for l in legs:
        c = copies[(l["td"], l["uq"])]
        nd = slate_tickets[l["td"]]
        share = c / nd
        flags = []
        if l.get("a") is None:
            flags.append("NO_ASK")
        if l.get("pre") is False:
            flags.append("IN_GAME")
        if l.get("pre") is None:
            flags.append("TIMING_UNKNOWN")
        if l.get("matched") is False:
            flags.append("UNMATCHED")
        if share > REUSE_SHARE_FLAG and c >= REUSE_MIN_COPIES:
            flags.append("REUSE_GT30PCT")
        pp1 = l.get("pp1")
        out.append({
            "schema": PM_LEG, "ticket": l["ticket"], "tag": l.get("tag"), "slate_date": l["td"],
            "ticker": l["tk"], "side": l["sd"], "series": l["ser"], "kind": l["kind"],
            "ask": l.get("a"), "y": l.get("y"),
            "pp1": None if pp1 is None else jq_round(pp1),
            "pp_exposed": l.get("ppx"), "team_ppg": l.get("tppg"), "game_ppg": l.get("ppgg"),
            "xppg_slate_tercile": ranks.get(str(l.get("gid"))),
            "mech": mechanism(l), "copies_on_slate": c, "slate_tickets": nd,
            "reuse_share": jq_round(share), "audit_flags": flags, "log_only": True,
        })
    by_ticket = defaultdict(list)
    for r in out:
        by_ticket[r["ticket"]].append(r)
    for tid in sorted(by_ticket):          # jq group_by sorts by key
        rows, tk = by_ticket[tid], tickets[tid]
        ppd = sum(r["mech"] == "pp_driven" for r in rows)
        out.append({
            "schema": PM_TICKET, "ticket": tk["ticket"], "tag": tk.get("tag"), "slate_date": tk["d"],
            "won": tk["won"], "legs_total": tk["n"], "misses_total": tk["miss"],
            "nhl_legs": len(rows), "nhl_misses": sum(r["y"] == 0 for r in rows),
            "pp_driven_misses": ppd,
            "es_misses": sum(r["mech"] == "even_strength" for r in rows),
            "pp_starved_floor_misses": sum(r["mech"] == "pp_starved_floor" for r in rows),
            "only_pp_driven_misses": tk["miss"] > 0 and ppd == tk["miss"],
            "max_reuse_share": max(r["reuse_share"] for r in rows),
            "no_ask_legs": sum("NO_ASK" in r["audit_flags"] for r in rows),
            "log_only": True,
        })
    return out


def ticket_payout(tk: dict) -> float:
    if tk.get("ct") is not None:
        return tk["ct"]
    m = re.search(r"([0-9]+)X", tk.get("tag") or "")
    return (int(m.group(1)) * tk["stake"]) if m else 0.0


def counterfactual(tickets: dict, legs: list[dict], veto) -> dict:
    """Two-sided replacement-at-ask counterfactual (report section 5.3).

    A vetoed leg is replaced by a leg that hits with probability equal to the vetoed
    leg's ask (the mid/ask is the calibrated leg probability on this data). A ticket's
    counterfactual win probability is 0 if any non-vetoed leg missed, else the product
    of replacement probabilities. The ticket payout is held fixed.
    """
    by_ticket = defaultdict(list)
    for l in legs:
        by_ticket[l["ticket"]].append(l)
    vetoed = [l for l in legs if veto(l)]
    exp_w = exp_pay = 0.0
    rescued = touched = 0
    for tid, rows in by_ticket.items():
        tk = tickets[tid]
        tv = [l for l in rows if veto(l)]
        vm = sum(l.get("y") == 0 for l in tv)
        touched += bool(tv)
        if vm == tk["miss"]:
            p = 1.0
            for l in tv:
                p *= l["a"] if l.get("a") is not None else DEFAULT_REPLACEMENT_P
        else:
            p = 0.0
        rescued += (not tk["won"]) and vm == tk["miss"] and vm > 0
        exp_w += p
        exp_pay += p * ticket_payout(tk)
    exp_repl = sum(1 - (l["a"] if l.get("a") is not None else DEFAULT_REPLACEMENT_P) for l in vetoed)
    miss_removed = sum(l.get("y") == 0 for l in vetoed)
    return {
        "legs_vetoed": len(vetoed), "miss_removed": miss_removed,
        "win_removed": sum(l.get("y") == 1 for l in vetoed),
        "exp_repl_miss": round(exp_repl, 1), "net_miss": round(miss_removed - exp_repl, 1),
        "tickets_touched": touched, "lost_all_miss_vetoed": rescued,
        "exp_wins": round(exp_w, 2), "exp_payout": round(exp_pay, 2),
    }


def v1_pp_exposed(l: dict) -> bool:
    return l.get("kind") == "player" and l.get("sd") == "no" and l.get("ppx") is True


def selftest() -> int:
    ranks, tickets, legs = read_mixed([HERE / "slate_rank_xppg.jsonl", HERE / "tests" / "fixture_tickets_legs.jsonl"])
    got = annotate(ranks, tickets, legs)
    exp = [json.loads(x) for x in open(HERE / "tests" / "expected_pm.jsonl") if x.strip()]
    if len(got) != len(exp):
        print(f"row count {len(got)} != {len(exp)}")
        return 1
    bad = [i for i, (g, e) in enumerate(zip(got, exp)) if g != e]
    if bad:
        print(f"{len(bad)} rows differ; first index {bad[0]}")
        print(json.dumps(got[bad[0]], sort_keys=True))
        print(json.dumps(exp[bad[0]], sort_keys=True))
        return 1
    print(f"selftest ok: {len(got)} rows")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--inputs", nargs="*", type=Path, default=[
        HERE / "slate_rank_xppg.jsonl", HERE / "tk434.jsonl", HERE / "legs434t.jsonl"])
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--counterfactual-v1", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    ranks, tickets, legs = read_mixed(a.inputs)
    if a.counterfactual_v1:
        print(json.dumps(counterfactual(tickets, legs, v1_pp_exposed)))
        return 0
    rows = annotate(ranks, tickets, legs)
    fh = open(a.out, "w") if a.out else sys.stdout
    for r in rows:
        fh.write(json.dumps(r, separators=(",", ":")) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
