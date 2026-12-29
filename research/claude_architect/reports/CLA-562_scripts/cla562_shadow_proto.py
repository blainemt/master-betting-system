"""CLA-562 shadow prototype: cross-sport pricing/devig/execution audit fields (research only).

Never imported by live code. Produces one shadow row per candidate leg (schema in the report, section 8).
Inputs are plain dicts so it can be pointed at a prewarm pool copy or a tracker extract.

Rules encoded (each backed by section 3-7 of the CLA-562 report):
  R1 tail totals/spreads: per sport-market arm. Totals in MLB, NFL, NHL -> line-relative empirical table
     (fit on earlier seasons); NFL spreads -> line-centred normal; NBA/NCAAB/NCAAF totals -> normal is fine
     but log the table too. Never use the symmetric live normal alone for MLB/NFL/NHL total ceilings.
  R2 NHL total scale: live TOTAL_SD 2.2 (prewarm_pool.py:863) is below the observed residual SD (~2.56);
     flag NHL NO-Over ceilings priced with it.
  R3 player-prop ladders: the rung's own tight mid is the probability; an inversion from the near-50% rung
     is logged only (inv_gap) and never replaces the mid.
  R4 maker framing: a resting bid is not a free half-spread; expected edge on a fill is the last-mid gap
     (adverse selection), so maker_edge_c is reported as 0 unless a sport-side cell clears the gate.
  R5 moves: move_pts = (last mid - selection mid) x 100; |move| >= 3 -> requote tag; never fade.
  R6 multiplier efficiency: ticket_ask_over_mid = prod(mid/ask) over legs.
"""
import bisect
import json
import math

TAB_SPORTS_TOTAL = {"mlb", "nfl", "nhl"}
LIVE_TOTAL_SD = {"nba": 18.0, "ncaab": 16.0, "nfl": 13.5, "ncaaf": 16.0, "nhl": 2.2, "mlb": 4.3}
OBS_RESID_SD = {"nhl": 2.56, "mlb": 4.41, "nfl": 13.19, "ncaab": 16.75, "nba": 17.44, "ncaaf": 14.65}


def phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


class ResidualTable:
    """Line-relative empirical residual table (final - closing line), fit on games before the test date."""

    def __init__(self, residuals):
        self.r = sorted(residuals)

    def p_below(self, u):
        k = bisect.bisect_left(self.r, u)
        return (k + 0.5) / (len(self.r) + 1)


def tail_arm(sport, market, line, theta, side, table=None, sd=None):
    """Return dict of probabilities for a tail leg. side: 'ceilNO' (final < theta) or 'floorYES' (final > theta)."""
    sd = sd or LIVE_TOTAL_SD.get(sport, 14.0)
    u = theta - line
    p_norm_below = phi(u / sd)
    out = {"p_live_normal": p_norm_below if side == "ceilNO" else 1 - p_norm_below}
    if table is not None:
        pb = table.p_below(u)
        out["p_table"] = pb if side == "ceilNO" else 1 - pb
    if market == "total" and sport in TAB_SPORTS_TOTAL and "p_table" in out:
        out["p_shadow"] = out["p_table"]
        out["arm"] = "table"
    else:
        out["p_shadow"] = out["p_live_normal"]
        out["arm"] = "normal"
    out["nhl_scale_flag"] = bool(sport == "nhl" and market == "total" and side == "ceilNO" and sd < OBS_RESID_SD["nhl"] - 0.2)
    out["tail_gap_pp"] = round((out["p_shadow"] - out["p_live_normal"]) * 100, 2)
    return out


def leg_row(leg, sel_mid=None, inv_p=None):
    """leg: {ticker, side, sport, bid, ask, mid?}; sel_mid: mid when the leg was selected; inv_p: ladder inversion."""
    bid, ask = leg["bid"], leg["ask"]
    mid = leg.get("mid", (bid + ask) / 2)
    width_c = round((ask - bid) * 100, 1)
    row = {"ticker": leg["ticker"], "side": leg.get("side", "yes"), "sport": leg["sport"],
           "bid": bid, "ask": ask, "mid": round(mid, 4), "width_c": width_c, "tight": width_c <= 5,
           "p_leg": round(mid, 4) if width_c <= 5 else None,  # R3/R4: tight mid is the leg probability
           "ask_over_mid": round(ask / mid, 5) if mid > 0 else None,
           "maker_edge_c": 0.0,  # R4: no gated cell
           "taker_fee_c": round(0.07 * ask * (1 - ask) * 100, 3)}
    if inv_p is not None:
        row["inv_gap_pp"] = round((inv_p - mid) * 100, 2)
    if sel_mid is not None:
        mv = round((mid - sel_mid) * 100, 2)
        row["move_pts"] = mv
        row["requote_tag"] = "FELL_3P" if mv <= -3 else ("ROSE_3P" if mv >= 3 else None)
    return row


def ticket_summary(rows, stake_usd):
    prod_mid = 1.0
    prod_ask = 1.0
    for r in rows:
        prod_mid *= r["mid"]
        prod_ask *= r["ask"]
    return {"legs": len(rows), "stake_usd": stake_usd,
            "payout_at_mid_usd": round(stake_usd / prod_mid, 2), "payout_at_ask_usd": round(stake_usd / prod_ask, 2),
            "ticket_ask_over_mid": round(prod_mid / prod_ask, 4),
            "p_all_hit_mid": round(prod_mid, 4),
            "n_requote_tags": sum(1 for r in rows if r.get("requote_tag")),
            "n_wide": sum(1 for r in rows if not r["tight"])}


def _self_test():
    """Replay R1 on pre-holdout MLB games (earlier seasons fit, later season tested) and print calibration."""
    p = "/workspace/master-betting/research/claude_architect/reports/CLA-550_scripts/a3_games_unified.jsonl"
    G = [json.loads(x) for x in open(p) if x.strip()]
    mlb = [g for g in G if g["sp"] == "mlb" and g.get("L") is not None and g["d"] < "2026-12-27"]
    tr = [g["T"] - g["L"] for g in mlb if g["d"][:4] in ("2023", "2024")]
    te = [g for g in mlb if g["d"][:4] == "2025"]
    tab = ResidualTable(tr)
    agg = {"table": [0, 0.0, 0], "normal": [0, 0.0, 0]}
    for g in te:
        for k in (1.5, 2.0, 2.5):
            th = math.floor(g["L"] + k * 4.41) + 0.5
            a = tail_arm("mlb", "total", g["L"], th, "ceilNO", tab)
            y = 1 if g["T"] < th else 0
            for arm, key in (("table", "p_table"), ("normal", "p_live_normal")):
                if a[key] >= 0.90:
                    agg[arm][0] += 1
                    agg[arm][1] += a[key]
                    agg[arm][2] += y
    for arm, (n, ps, ys) in agg.items():
        print("MLB 2025 ceilNO 90%+", arm, "n", n, "claimed %.4f" % (ps / n), "hit %.4f" % (ys / n))
    legs = [leg_row({"ticker": "T%d" % i, "sport": "nba", "bid": 0.92, "ask": 0.93}, sel_mid=0.94) for i in range(16)]
    print(json.dumps(ticket_summary(legs, 10.0)))


if __name__ == "__main__":
    _self_test()
