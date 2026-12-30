#!/usr/bin/env python3
"""CLA-837 shadow stage: score-state fair value and model-gap flag for in-play NBA game lines.

UNEXECUTED PORT. python3 needed approval in the CLA-837 runner, so this file was written
from the inline jq programs in README.md (S3, S4, S5) and has not been run. Check it against
mpred.json and p7_veto_wf.json before any use.

Research and shadow only. It places nothing and reads no database.
"""
import json
import math

REG_SEC = 2880                       # NBA regulation seconds
SIGMA_GRID = list(range(9, 20))      # spread path SD candidates (points per full game)
TAU_GRID = list(range(12, 27, 2))    # total path SD candidates
VETO_GRID = [0.04, 0.06, 0.08, 0.10, 0.15]
KALSHI_TO_ESPN = {"GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH"}


def phi_cdf(x):
    """Abramowitz-Stegun 26.2.17, matching the jq Phi."""
    if x < 0:
        return 1.0 - phi_cdf(-x)
    t = 1.0 / (1.0 + 0.2316419 * x)
    poly = t * (0.319381530 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))))
    return 1.0 - 0.3989422804 * math.exp(-x * x / 2.0) * poly


def numerator(row, game):
    """Path numerator. row: grid row with mkt, side, tk, line, lead or pts, elapsed seconds 'el'.
    game: {'h': home ESPN code, 'sp': home spread (neg = home fav), 'ou': pregame total}."""
    r = (REG_SEC - row["el"]) / REG_SEC
    if r < 0.02:
        return None, r
    if row["mkt"] == "SPREAD":
        suf = row["tk"].split("-")[2]
        team = "".join(c for c in suf if c.isalpha())
        k = float("".join(c for c in suf if c.isdigit())) - 0.5
        home = KALSHI_TO_ESPN.get(team, team) == game["h"]
        mu = -game["sp"] * (1 if home else -1)
        return row["lead"] + mu * r - k, r
    return row["pts"] + game["ou"] * r - row["line"], r


def p_model(num, r, side, s):
    p = phi_cdf(num / (s * math.sqrt(r)))
    if side == "NO":
        p = 1.0 - p
    return min(max(p, 0.005), 0.995)


def fit_sd(train_rows, mkt):
    grid = SIGMA_GRID if mkt == "SPREAD" else TAU_GRID
    rows = [x for x in train_rows if x["mkt"] == mkt]
    best = None
    for s in grid:
        b = sum((p_model(x["num"], x["r"], x["side"], s) - x["y"]) ** 2 for x in rows) / len(rows)
        if best is None or b < best[1]:
            best = (s, b)
    return best[0]


def learn_veto(train_rows):
    """Training rows carry pmod. Pick X minimising mean(y - ask) over pmod - mid < -X (n >= 20)."""
    cands = []
    for x in VETO_GRID:
        blk = [t for t in train_rows if t["pmod"] - t["mid"] < -x]
        if len(blk) >= 20:
            cands.append((sum(t["y"] - t["ask"] for t in blk) / len(blk), x))
    return min(cands)[1] if cands else 1.0


def shadow_row(row, game, sigma, tau, veto_x):
    """Shadow record cla837.score_state_gap.v1 (see report section 6.3)."""
    num, r = numerator(row, game)
    if num is None:
        return {"status": "SKIP_OT_OR_FINAL"}
    s = sigma if row["mkt"] == "SPREAD" else tau
    pm = p_model(num, r, row["side"], s)
    gap = pm - row["mid"]
    return {
        "schema": "cla837.score_state_gap.v1",
        "ticker": row["tk"], "side": row["side"], "ts": row["ts"],
        "minutes_in_play": row["m"], "window": "ip_0_20" if row["m"] < 20 else ("ip_20_60" if row["m"] < 60 else "ip_60p"),
        "abs_margin": row.get("am"), "r_left": round(r, 4), "sd_used": s,
        "p_model": round(pm, 4), "mid": row["mid"], "ask": row["ask"], "gap": round(gap, 4),
        "veto_x": veto_x, "flag_veto": gap < -veto_x, "flag_boost": gap > 0.04,
        "w_quote": row.get("wq"),
        # V837-W: gap-conditioned width block (post hoc, shadow only)
        "flag_wide_gap": (row.get("wq") is not None and row["wq"] > 0.02 and gap < -0.10),
        "status": "SHADOW",
    }


if __name__ == "__main__":
    import sys
    rows = [json.loads(l) for l in open(sys.argv[1])]          # mf.jsonl
    dates = sorted({x["d"] for x in rows})
    out = []
    for d in dates[2:]:
        tr = [x for x in rows if x["d"] < d]
        s, t = fit_sd(tr, "SPREAD"), fit_sd(tr, "TOTAL")
        for x in rows:
            if x["d"] == d:
                x2 = dict(x, sig=s if x["mkt"] == "SPREAD" else t)
                x2["pmod"] = p_model(x["num"], x["r"], x["side"], x2["sig"])
                out.append(x2)
    json.dump(out, sys.stdout)
