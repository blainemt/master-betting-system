"""CLA-551 status-tier shadow tagger (UNEXECUTED prototype; python3 needed approval in the runner).

Port of jq stage P1 (rows551.jsonl) plus the shadow rules in report section 7.
Research/shadow only: never imported by production code, never places orders or RFQs.

Input: an iterable of graded placed legs (dicts with keys t, sp, cls, sd, a, y, d, gk) for
history, plus candidate legs for the slate being tagged. Only legs with d < slate date are
used as history, so the tag is strictly as-of.
"""
from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, asdict

SCHEMA = "cla551.status_tier.v1"
SPORT_PREFIX = re.compile(r"^KX(NCAAMB|NCAAF|NBA|NHL|NFL|MLB)")
CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
EST_N = 30          # established tier threshold (prior graded legs of the same key)
U0_CAP_PER_TICKET = 1
XS_EST_N = 30       # borrowed-status threshold (other sports, same generic key)


def band(a: float) -> str:
    if a < 0.80:
        return "lo"
    if a < 0.85:
        return "80"
    if a < 0.90:
        return "85"
    if a < 0.96:
        return "90"
    return "96"


def series(ticker: str) -> str:
    return ticker.split("-")[0]


def generic(ser: str) -> str:
    return SPORT_PREFIX.sub("G", ser)


def own_key(leg: dict) -> str:
    return f"{leg['sp']}|{series(leg['t'])}|{leg['sd']}|{band(leg['a'])}"


def gen_key(leg: dict) -> str:
    return f"{generic(series(leg['t']))}|{leg['sd']}|{band(leg['a'])}"


@dataclass
class StatusRow:
    schema: str
    slate_date: str
    ticker: str
    sport: str
    cls: str
    side: str
    ask: float
    band: str
    own_key: str
    n_own: int
    resid_own_pp: float | None
    n_xs: int
    resid_xs_pp: float | None
    tier: str            # U0 | T1_29 | E30
    borrowed: str        # xs_none | xs_thin | xs_est_pos | xs_est_neg
    shadow_flags: list
    verdict: str         # SHADOW_ONLY: never changes a live ticket


def build_history(history: list[dict], slate_date: str):
    own_n, own_r = defaultdict(int), defaultdict(float)
    xs = defaultdict(lambda: defaultdict(lambda: [0, 0.0]))  # gen_key -> sport -> [n, resid]
    for h in history:
        if h.get("a") is None or h.get("y") is None or h["d"] >= slate_date:
            continue
        k = own_key(h)
        own_n[k] += 1
        own_r[k] += h["y"] - h["a"]
        cell = xs[gen_key(h)][h["sp"]]
        cell[0] += 1
        cell[1] += h["y"] - h["a"]
    return own_n, own_r, xs


def tag(candidates: list[dict], history: list[dict], slate_date: str) -> list[StatusRow]:
    own_n, own_r, xs = build_history(history, slate_date)
    out = []
    for c in candidates:
        if c["sp"] not in CORE6 or c.get("a") is None:
            continue
        k = own_key(c)
        n = own_n.get(k, 0)
        tier = "U0" if n == 0 else ("T1_29" if n < EST_N else "E30")
        xn, xr = 0, 0.0
        for sp, (sn, sr) in xs.get(gen_key(c), {}).items():
            if sp != c["sp"]:
                xn += sn
                xr += sr
        if xn >= XS_EST_N:
            borrowed = "xs_est_pos" if xr / xn > 0 else "xs_est_neg"
        else:
            borrowed = "xs_thin" if xn > 0 else "xs_none"
        flags = []
        if tier == "U0":
            flags.append("S551-1_untested_class")
        if tier == "U0" and c.get("cls") == "prop_no_ceiling":
            flags.append("S551-2_untested_no_ceiling")
        if c["sp"] == "ncaab":
            flags.append("placebo_arm_ncaab")
        out.append(StatusRow(
            schema=SCHEMA, slate_date=slate_date, ticker=c["t"], sport=c["sp"],
            cls=c.get("cls", ""), side=c["sd"], ask=c["a"], band=band(c["a"]), own_key=k,
            n_own=n, resid_own_pp=(round(100 * own_r[k] / n, 2) if n else None),
            n_xs=xn, resid_xs_pp=(round(100 * xr / xn, 2) if xn else None),
            tier=tier, borrowed=borrowed, shadow_flags=flags, verdict="SHADOW_ONLY"))
    return out


def ticket_lint(ticket_legs: list[StatusRow]) -> dict:
    """Shadow lint: count untested-class legs per ticket (cap 1). Advisory only."""
    u0 = [r.ticker for r in ticket_legs if r.tier == "U0"]
    return {"schema": SCHEMA + ".ticket", "n_legs": len(ticket_legs), "n_u0": len(u0),
            "u0_legs": u0, "lint": "WARN_U0_OVER_CAP" if len(u0) > U0_CAP_PER_TICKET else "OK",
            "verdict": "SHADOW_ONLY"}


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        print("usage: status_tier_shadow.py HISTORY.jsonl CANDIDATES.jsonl YYYY-MM-DD", file=sys.stderr)
        return 2
    hist = [json.loads(x) for x in open(argv[1]) if x.strip()]
    cand = [json.loads(x) for x in open(argv[2]) if x.strip()]
    for row in tag(cand, hist, argv[3]):
        print(json.dumps(asdict(row)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
