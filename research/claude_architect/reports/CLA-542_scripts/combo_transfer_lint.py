#!/usr/bin/env python3
"""CLA-542 prototype: cross-sport "what can go into a Kalshi combo right now".

Research only. Reads JSON/JSONL files only (no SQLite, no network, no orders).

Subcommands
  registry  : build the core-6 sport eligibility registry from the GB-145 series table
  lint      : lint a prewarm pool (list of legs or {"legs": [...]}) into shadow rows
  backtest  : reproduce the placed-leg tables (allowed/blocked/secure, walk-forward offset)

Examples
  python3 -I combo_transfer_lint.py registry --series research/discovery/gb145_rfq_experiments/series_table.json
  python3 -I combo_transfer_lint.py lint --pool data/prewarm_pool/latest_pool.json --out shadow.jsonl
  python3 -I combo_transfer_lint.py backtest --placed research/claude_architect/reports/CLA-171_scripts/plc_cls.jsonl
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import defaultdict

CORE6 = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
SCHEMA_REG = "cla542.sport_registry.v1"
SCHEMA_LEG = "cla542.sport_leg.v1"
SCHEMA_SUPPLY = "cla542.sport_supply.v1"

# Thresholds (frozen for the shadow test; see report section 6)
SECURE_MID = 0.90          # mid (or anchor) floor for a secure leg
SECURE_PROT_ASK = 0.96     # protected YES floors also need ask >= 96c
TIGHT_WIDTH = 0.05         # book width <= 5c
EMPTY_BID = 0.30           # bid under 30c on a 85c+ ask = empty book, veto
P_MAX = 0.985              # 99c+ legs: check the best maker still quotes (GB-145 finding 3)
BOOSTER_LO, BOOSTER_HI = 0.85, 0.99

PROP_RE = re.compile(r"PTS|REB|AST|3PT|PRA|STL|BLK|STOCK|2D|3D|PASS|REC|RSH|RRYDS|TD|GOAL|FIRSTGOAL|SOG|SAVES|KS|HITS|HR|TB")
TEAM_TD_RE = re.compile(r"FIRSTTDTEAM|TEAMFIRSTTD")


def sport_of(series: str, label: str = "") -> str:
    s = series.upper()
    if s.startswith("KXNCAAMB") or s.startswith("KXNCAAWB"):
        return "ncaab"
    if s.startswith("KXNCAAF"):
        return "ncaaf"
    for sp in ("NBA", "NFL", "NHL", "MLB"):
        if s.startswith("KX" + sp):
            return sp.lower()
    lab = (label or "").lower()
    return lab if lab in CORE6 else "other"


def kind_of(series: str) -> str:
    s = series.upper()
    if "PROT" in s:
        return "prot_prop"
    if TEAM_TD_RE.search(s):
        return "team_prop"
    if PROP_RE.search(s[2:]) and not re.search(r"TOTAL|SPREAD|GAME|WINMARGIN", s):
        return "prop"
    if "TEAMTOTAL" in s:
        return "team_total"
    if "TOTAL" in s:
        return "total"
    if "SPREAD" in s or "WINMARGIN" in s:
        return "spread"
    return "game"


def rule_flags(sport: str, kind: str, yes_only: bool) -> dict:
    """Blaine's standing rules mapped to series-level YES/NO permission."""
    if sport not in CORE6:
        return {"yes_ok": False, "no_ok": False, "why": "not_core6"}
    if sport == "ncaab":
        return {"yes_ok": False, "no_ok": False, "why": "ncaab_excluded_live"}
    yes_ok = kind != "prop"                 # YES player props only via *PROT
    no_ok = (not yes_only) and kind != "prot_prop"   # NO on *PROT series: owner decision pending
    why = []
    if kind == "prop":
        why.append("yes_prop_needs_prot_twin")
    if yes_only:
        why.append("yes_only_event")
    if kind == "prot_prop":
        why.append("no_on_prot_owner_pending")
    return {"yes_ok": yes_ok, "no_ok": no_ok, "why": ",".join(why) or "ok"}


def build_registry(series_rows: list[dict], snapshot: str) -> list[dict]:
    out = []
    for r in series_rows:
        sp = sport_of(r["series"], r.get("sport", ""))
        if sp not in CORE6:
            continue
        k = kind_of(r["series"])
        yo = bool(r.get("yes_only"))
        out.append({"schema": SCHEMA_REG, "snapshot": snapshot, "series": r["series"], "sport": sp,
                    "kind": k, "yes_only": yo, "protected": k == "prot_prop",
                    "d90": r.get("d90"), "a90": r.get("a90"), **rule_flags(sp, k, yo)})
    return out


def lint_leg(leg: dict) -> dict:
    series = leg.get("series") or leg["ticker"].split("-")[0]
    sp = sport_of(series, leg.get("sport", ""))
    side = (leg.get("side") or "yes").lower()
    k = kind_of(series)
    ask, bid = leg.get("side_ask"), leg.get("side_bid")
    reasons = []
    fl = rule_flags(sp, k, False)
    if side == "yes" and not fl["yes_ok"]:
        reasons.append("rule_yes_" + fl["why"])
    if side == "no" and not fl["no_ok"] and sp == "ncaab":
        reasons.append("rule_ncaab")
    warn = []
    if side == "no" and k == "prot_prop":
        warn.append("no_on_prot_owner_pending")
    mid = width = None
    if ask is not None and bid is not None:
        mid, width = (ask + bid) / 2.0, ask - bid
    if ask is None:
        reasons.append("no_quote")
    elif bid is not None and bid < EMPTY_BID and ask >= 0.85:
        reasons.append("empty_book")
    tight = width is not None and width <= TIGHT_WIDTH + 1e-9
    p_anchor = mid if tight else (ask - 0.03 if ask is not None else None)
    is_prot = k == "prot_prop" or bool(leg.get("protected"))
    # Wide books anchored at ask-3c are NOT secure (CLA-306: wide 90c+ books hit 85.4% vs 95.3c ask).
    secure = (not reasons and tight and p_anchor is not None and p_anchor >= SECURE_MID
              and (not (is_prot and side == "yes") or ask >= SECURE_PROT_ASK))
    keep = None
    if ask and mid and 0 < mid < 1 and 0 < ask < 1:
        keep = math.log(ask) / math.log(mid)
    if ask is not None and ask >= P_MAX:
        warn.append("p_max_check_best_maker")
    return {"schema": SCHEMA_LEG, "ticker": leg.get("ticker"), "side": side, "sport": sp,
            "series": series, "kind": k, "game": leg.get("game_key"), "leg_type": leg.get("leg_type"),
            "ask": ask, "bid": bid, "mid": mid, "width": width, "tight": tight,
            "p_anchor": p_anchor, "p_anchor_source": "own_mid" if tight else "ask_minus_3c",
            "struct_status": "BLOCK" if reasons else "PASS", "block_reasons": reasons,
            "warn_reasons": warn, "secure": bool(secure),
            "booster_band": ask is not None and BOOSTER_LO <= ask <= BOOSTER_HI,
            "fair_log_keep": None if keep is None else round(keep, 4),
            "start_utc": leg.get("start_utc"), "model_p": leg.get("model_p")}


def supply(rows: list[dict]) -> list[dict]:
    by = defaultdict(list)
    for r in rows:
        by[r["sport"]].append(r)
    out = []
    for sp in CORE6:
        rs = by.get(sp, [])
        sec = [r for r in rs if r["secure"]]
        best = {}
        for r in sec:
            g = r["game"]
            if g not in best or (r["p_anchor"] or 0) > (best[g]["p_anchor"] or 0):
                best[g] = r
        out.append({"schema": SCHEMA_SUPPLY, "sport": sp, "legs": len(rs), "pass": sum(r["struct_status"] == "PASS" for r in rs),
                    "secure_legs": len(sec), "secure_games": len(best),
                    "best_per_game_prod_anchor": round(math.prod(r["p_anchor"] for r in best.values()), 4) if best else None,
                    "best_per_game_prod_ask": round(math.prod(r["ask"] for r in best.values()), 4) if best else None})
    return out


# ---------------- backtest on the placed-contract panel ----------------
def _allowed(r):
    return r["sp"] not in ("ncaab", "cwbb") and r["cl"] != "B_STD_YES"


def _secure(r):
    return _allowed(r) and ((r["cl"] == "A_PROT_YES" and r["a"] >= 0.96) or (r["cl"] != "A_PROT_YES" and r["a"] >= 0.90))


def _stats(rows):
    if not rows:
        return None
    n = len(rows)
    hit = sum(r["y"] for r in rows) / n
    ask = sum(r["a"] for r in rows) / n
    g = defaultdict(float)
    for r in rows:
        g[r["g"]] += r["y"] - r["a"]
    se = math.sqrt(sum(v * v for v in g.values())) / n
    brier = sum((r["y"] - r["a"]) ** 2 for r in rows) / n
    return {"n": n, "G": len(g), "D": len({r["d"] for r in rows}), "hit": round(hit, 3), "ask": round(ask, 3),
            "gap": round(hit - ask, 3), "se": round(se, 3), "z": round((hit - ask) / se, 2) if se else None,
            "brier": round(brier, 5)}


def backtest(placed_path: str, shrink: float = 100.0) -> dict:
    rows = [json.loads(l) for l in open(placed_path)]
    rows = [r for r in rows if r.get("a") is not None and r["a"] < 1 and r.get("y") is not None and r["sp"] in CORE6]
    res = {"allowed_blocked": {}, "wf_offset": {}}
    for sp in ("nba", "nfl", "nhl", "ncaab", "ncaaf"):
        s = [r for r in rows if r["sp"] == sp]
        res["allowed_blocked"][sp] = {
            "allowed85": _stats([r for r in s if r["a"] >= 0.85 and _allowed(r)]),
            "blocked85": _stats([r for r in s if r["a"] >= 0.85 and not _allowed(r)]),
            "allowed90": _stats([r for r in s if r["a"] >= 0.90 and _allowed(r)]),
            "blocked90": _stats([r for r in s if r["a"] >= 0.90 and not _allowed(r)]),
            "secure": _stats([r for r in s if _secure(r)]),
        }
    # Walk-forward: additive sport x class offset learned only from strictly earlier dates.
    band = sorted([r for r in rows if r["a"] >= 0.85], key=lambda r: r["d"])
    cum = defaultdict(lambda: [0.0, 0])
    by_date = defaultdict(list)
    for r in band:
        by_date[r["d"]].append(r)
    test = []
    for d in sorted(by_date):
        for r in by_date[d]:
            s, n = cum[(r["sp"], r["cl"])]
            if n > 0:
                p1 = min(0.995, max(0.01, r["a"] + s / (n + shrink)))
                test.append((r, p1))
        for r in by_date[d]:
            c = cum[(r["sp"], r["cl"])]
            c[0] += r["y"] - r["a"]
            c[1] += 1
    for sp in ("nba", "nfl", "nhl", "ncaab", "ncaaf"):
        t = [(r, p) for r, p in test if r["sp"] == sp]
        if not t:
            continue
        n = len(t)
        ba = sum((r["y"] - r["a"]) ** 2 for r, _ in t) / n
        bo = sum((r["y"] - p) ** 2 for r, p in t) / n
        g = defaultdict(float)
        for r, p in t:
            g[r["g"]] += (r["y"] - p) ** 2 - (r["y"] - r["a"]) ** 2
        se = math.sqrt(sum(v * v for v in g.values())) / n
        res["wf_offset"][sp] = {"n": n, "D": len({r["d"] for r, _ in t}), "brier_ask": round(ba, 5),
                                "brier_offset": round(bo, 5), "diff": round(bo - ba, 5), "diff_se": round(se, 5)}
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("registry"); a.add_argument("--series", required=True); a.add_argument("--snapshot", default="2026-12-26T17:00:00-08:00"); a.add_argument("--out")
    b = sub.add_parser("lint"); b.add_argument("--pool", required=True); b.add_argument("--out"); b.add_argument("--supply-out")
    c = sub.add_parser("backtest"); c.add_argument("--placed", required=True); c.add_argument("--out")
    args = ap.parse_args(argv)
    if args.cmd == "registry":
        rows = build_registry(json.load(open(args.series)), args.snapshot)
        txt = "\n".join(json.dumps(r) for r in rows) + "\n"
        (open(args.out, "w").write(txt) if args.out else sys.stdout.write(txt))
    elif args.cmd == "lint":
        pool = json.load(open(args.pool))
        legs = pool["legs"] if isinstance(pool, dict) else pool
        legs = [{"ticker": l} if isinstance(l, str) else l for l in legs]
        rows = [lint_leg(l) for l in legs]
        txt = "\n".join(json.dumps(r) for r in rows) + "\n"
        (open(args.out, "w").write(txt) if args.out else sys.stdout.write(txt))
        sup = supply(rows)
        stxt = "\n".join(json.dumps(r) for r in sup) + "\n"
        (open(args.supply_out, "w").write(stxt) if args.supply_out else sys.stderr.write(stxt))
    else:
        res = backtest(args.placed)
        txt = json.dumps(res, indent=1) + "\n"
        (open(args.out, "w").write(txt) if args.out else sys.stdout.write(txt))


if __name__ == "__main__":
    main()
