"""CLA-606 prototype (SHADOW ONLY): NBA-05 opponent corner / above-the-break 3PA allowance x sharp books x injury x live state.

Never places, re-prices or removes a live leg. It writes one shadow row per evaluated NBA threes leg
(schema cla606.nba05_live.v1). Actions: PASS / TAG / REQUOTE / HOLD. No rule raises a probability;
the leg probability stays the fresh Kalshi mid (repo finding, CLA-184/274/586).

Usage:  python3 nba05_live_gate.py --selftest
        python3 nba05_live_gate.py --legs legs.jsonl --ctx ctx.json --out shadow.jsonl
"""
import argparse, json, math, sys
from datetime import datetime, timezone

SCHEMA = "cla606.nba05_live.v1"
# R0 staleness (seconds / minutes). One shared constant set, matching research/preflight/prebet_audit.py:67,70.
KALSHI_QUOTE_MAX_S = 60
SHARP_MAX_MIN = 30          # SHARP_STALE_MIN
INJURY_MAX_MIN = 90         # INJURY_STALE_MIN
NBA_REPORT_WINDOW_MIN = 90  # last official NBA injury report edition must be inside T-90 ... (BP-85 style)
ZONE_STATE_MAX_DAYS = 6     # opponent's last game included in the as-of zone state
# R2/R3 steam thresholds (book no-vig P at the leg's rung, open->now, signed toward the leg)
STEAM_REQUOTE_PP = 0.05
TEAM_TOTAL_REQUOTE_PTS = 1.5
# zone classes (CLA-142/232): lz = log(cs*idx_corner + (1-cs)*idx_atb)
LZ_HI, LZ_LO = 0.03, -0.03
# live (in-game) cells measured in CLA-606 sec. 4.4: hit rates on real Kalshi threes legs, mid >= 0.80
LIVE_TABLE = {"yes_reached": 1.000, "yes_zero_at_half": 0.646, "no_cold": 0.955, "no_hot": 0.689}


def zone_class(lz):
    if lz is None:
        return None
    return "HI" if lz >= LZ_HI else ("LO" if lz <= LZ_LO else "MID")


def _age_min(now, ts):
    if ts is None:
        return None
    t = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    return (now - t).total_seconds() / 60.0


def evaluate_leg(leg, ctx, now):
    """leg: ticker, side, rung k, player_id, team, opp, ask, bid, quote_ts, lz, zone_state_last_game_days,
    in_game, m1 (first-half makes), a1.  ctx: per-game sharp and injury context (see SELFTEST)."""
    reasons, tags = [], []
    action = "PASS"
    g = ctx.get(leg["game"], {})
    mid = None if leg.get("ask") is None or leg.get("bid") is None else 0.5 * (leg["ask"] + leg["bid"])
    q_age_s = None if leg.get("quote_ts") is None else _age_min(now, leg["quote_ts"]) * 60
    sharp_age = _age_min(now, g.get("book_mlu"))
    inj_age = _age_min(now, g.get("injury_snapshot_ts"))
    # R0 staleness: HOLD
    if mid is None or q_age_s is None or q_age_s > KALSHI_QUOTE_MAX_S:
        reasons.append("R0_KALSHI_QUOTE_STALE_OR_MISSING")
    if sharp_age is None or sharp_age > SHARP_MAX_MIN:
        reasons.append("R0_SHARP_STALE")
    if not leg.get("in_game") and (inj_age is None or inj_age > INJURY_MAX_MIN):
        reasons.append("R0_INJURY_STALE")
    if reasons:
        action = "HOLD"
    # R1 unresolved availability on either roster (Questionable / GTD with >= 20 projected minutes)
    if not leg.get("in_game") and (g.get("q_minutes_team", {}).get(leg["team"], 0) >= 20 or g.get("q_minutes_team", {}).get(leg["opp"], 0) >= 20):
        if not g.get("final_report_in_window"):
            reasons.append("R1_UNRESOLVED_QUESTIONABLE")
            action = "HOLD"
    # R2 fresh absence: re-quote (the as-of zone state of the opponent no longer describes tonight's defence)
    if g.get("fresh_out_minutes", {}).get(leg["opp"], 0) >= 20 or g.get("fresh_out_minutes", {}).get(leg["team"], 0) >= 20:
        reasons.append("R2_FRESH_ABSENCE_REQUOTE")
        tags.append("ZONE_STATE_SUPERSEDED")
        if action == "PASS":
            action = "REQUOTE"
    # R3 steam since pool build: re-quote, never shift
    pk_open, pk_now = leg.get("book_p_open"), leg.get("book_p_now")
    if pk_open is not None and pk_now is not None:
        mv = pk_now - pk_open
        mv_leg = mv if leg["side"] == "yes" else -mv
        if abs(mv_leg) >= STEAM_REQUOTE_PP:
            reasons.append("R3_PROP_STEAM_REQUOTE")
            if action == "PASS":
                action = "REQUOTE"
            if mv_leg <= -STEAM_REQUOTE_PP and leg["side"] == "no":
                tags.append("F606A_CEILING_AGAINST_STEAM")  # shadow lead only (sec. 4.2)
    if abs(g.get("itt_move_pool", {}).get(leg["team"], 0.0)) >= TEAM_TOTAL_REQUOTE_PTS:
        reasons.append("R3_TEAM_TOTAL_STEAM_REQUOTE")
        if action == "PASS":
            action = "REQUOTE"
    # R4 zone-state staleness: tag (does not move the leg; sec. 4.5)
    if leg.get("zone_state_last_game_days") is None or leg["zone_state_last_game_days"] > ZONE_STATE_MAX_DAYS:
        tags.append("ZONE_STATE_STALE")
    zc = zone_class(leg.get("lz"))
    if zc:
        tags.append(f"NBA05_ZONE_{zc}")  # descriptive; never a veto (LO-zone YES floors beat their mid, sec. 4.3)
    # R5 live state (in-game legs only; auto cash-out stays OFF)
    p_live = None
    if leg.get("in_game") and leg.get("m1") is not None:
        k = leg["k"]
        if leg["side"] == "yes":
            p_live = LIVE_TABLE["yes_reached"] if leg["m1"] >= k else (LIVE_TABLE["yes_zero_at_half"] if leg["m1"] == 0 else None)
        else:
            frac = leg["m1"] / k
            p_live = LIVE_TABLE["no_hot"] if (frac >= 0.5 and leg["m1"] < k) else (LIVE_TABLE["no_cold"] if frac < 0.5 else 0.0)
        if p_live is not None and p_live < 0.85:
            reasons.append("R5_LIVE_STATE_BELOW_FLOOR")
            if action in ("PASS", "TAG"):
                action = "HOLD"
    if action == "PASS" and tags:
        action = "TAG"
    return {"schema": SCHEMA, "ts_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "ticker": leg["ticker"], "side": leg["side"], "k": leg["k"],
            "player_id": leg.get("player_id"), "team": leg["team"], "opp": leg["opp"], "game": leg["game"],
            "mid": None if mid is None else round(mid, 4), "ask": leg.get("ask"), "quote_age_s": None if q_age_s is None else round(q_age_s, 1),
            "sharp_age_min": None if sharp_age is None else round(sharp_age, 1), "injury_age_min": None if inj_age is None else round(inj_age, 1),
            "lz": leg.get("lz"), "zone_class": zc, "zone_state_last_game_days": leg.get("zone_state_last_game_days"),
            "book_p_open": pk_open, "book_p_now": pk_now, "in_game": bool(leg.get("in_game")), "m1": leg.get("m1"), "p_live_table": p_live,
            "action": action, "reasons": reasons, "tags": tags,
            "promoted": False, "p_shift": 0.0, "stake_delta_usd": 0.0}


def _selftest():
    now = datetime(2026, 12, 28, 23, 0, tzinfo=timezone.utc)
    ctx = {"G1": {"book_mlu": "2026-12-28T22:50:00Z", "injury_snapshot_ts": "2026-12-28T22:30:00Z", "final_report_in_window": True,
                  "q_minutes_team": {}, "fresh_out_minutes": {}, "itt_move_pool": {"BOS": 0.5}},
           "G2": {"book_mlu": "2026-12-28T21:00:00Z", "injury_snapshot_ts": "2026-12-28T22:30:00Z", "final_report_in_window": False,
                  "q_minutes_team": {"NY": 31}, "fresh_out_minutes": {"NY": 34}, "itt_move_pool": {"BKN": -2.0}}}
    base = {"ticker": "KXNBA3PTPROT-X-1", "side": "yes", "k": 1, "player_id": "1", "team": "BOS", "opp": "DET", "game": "G1",
            "ask": 0.97, "bid": 0.96, "quote_ts": "2026-12-28T22:59:30Z", "lz": 0.05, "zone_state_last_game_days": 2, "in_game": False}
    cases = []
    r = evaluate_leg(base, ctx, now); cases.append((r["action"], "TAG", r["tags"] == ["NBA05_ZONE_HI"]))
    r = evaluate_leg({**base, "quote_ts": "2026-12-28T22:55:00Z"}, ctx, now); cases.append((r["action"], "HOLD", "R0_KALSHI_QUOTE_STALE_OR_MISSING" in r["reasons"]))
    r = evaluate_leg({**base, "game": "G2", "team": "BKN", "opp": "NY"}, ctx, now)
    cases.append((r["action"], "HOLD", {"R0_SHARP_STALE", "R1_UNRESOLVED_QUESTIONABLE", "R2_FRESH_ABSENCE_REQUOTE", "R3_TEAM_TOTAL_STEAM_REQUOTE"} <= set(r["reasons"])))
    r = evaluate_leg({**base, "side": "no", "k": 4, "ticker": "KXNBA3PTPROT-X-4", "book_p_open": 0.10, "book_p_now": 0.17}, ctx, now)
    cases.append((r["action"], "REQUOTE", "F606A_CEILING_AGAINST_STEAM" in r["tags"]))
    r = evaluate_leg({**base, "in_game": True, "m1": 0}, ctx, now); cases.append((r["action"], "HOLD", r["p_live_table"] == 0.646))
    r = evaluate_leg({**base, "side": "no", "k": 4, "in_game": True, "m1": 1, "lz": None, "zone_state_last_game_days": 9}, ctx, now)
    cases.append((r["action"], "TAG", r["p_live_table"] == 0.955 and "ZONE_STATE_STALE" in r["tags"]))
    r = evaluate_leg({**base, "side": "no", "k": 4, "in_game": True, "m1": 2}, ctx, now); cases.append((r["action"], "HOLD", r["p_live_table"] == 0.689))
    ok = all(a == e and extra for a, e, extra in cases)
    for i, (a, e, extra) in enumerate(cases):
        print(f"case {i}: action={a} expected={e} extra_ok={extra}")
    for c in cases:
        pass
    r = evaluate_leg(base, ctx, now)
    assert r["promoted"] is False and r["p_shift"] == 0.0 and r["stake_delta_usd"] == 0.0
    print("SELFTEST", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--legs"); ap.add_argument("--ctx"); ap.add_argument("--out")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(_selftest())
    now = datetime.now(timezone.utc)
    ctx = json.load(open(a.ctx))
    with open(a.legs) as f, open(a.out, "a") as o:
        for line in f:
            if line.strip():
                o.write(json.dumps(evaluate_leg(json.loads(line), ctx, now)) + "\n")


if __name__ == "__main__":
    main()
