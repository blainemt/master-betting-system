"""CLA-399 leg-selection rules v2 (follow-through on CLA-360). SHADOW ONLY.

Reference port of the inline jq programs in README.md (Q8, Q9, Q4).
NOT EXECUTED: python3 was refused in the session that wrote it. Run the checks
in `_self_check` against the README check values before importing anything.

Never places orders, never sends RFQs, never opens a database.
"""
import math
from datetime import datetime, timezone

CORE_LIVE = {"NBA", "NFL", "NHL", "NCAAF", "MLB"}          # NCAAB excluded on live tickets
CAPS = {
    "C6": dict(player=4, game=2, total=6, nhl=2, max_share=0.25),
    "C3": dict(player=3, game=2, total=3, nhl=2, max_share=1.0),
    "C360": dict(player=4, game=2, total=99, nhl=99, max_share=1.0),
}
RULE_SETS = {"S90": (0.90, False), "S85": (0.85, False), "R85": (0.85, True)}
STEP_EFF_MAX = 3.0
DOMINATED_RATIO = 1.10


def qp(u):
    """CLA-360 credit schedule: log predicted fill from log posted multiple."""
    if u <= 3.0:
        return u
    if u <= 5.70:
        return 3.0 + 0.90 * (u - 3.0)
    if u <= 6.91:
        return 5.43 + 0.73 * (u - 5.70)
    if u <= 8.01:
        return 6.3133 + 0.53 * (u - 6.91)
    return 6.8963 + 0.42 * (u - 8.01)


def _ts(s):
    """'2026-12-27T18:02:35+00:00' or '...-08:00' -> epoch seconds (UTC)."""
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc).timestamp()


def is_player(leg):
    return bool(leg.get("player"))


def prot_yes(leg):
    return bool(leg.get("protected")) and leg.get("side") == "yes"


def p_hit(leg):
    ask, bid = leg["side_ask"], leg.get("side_bid")
    mid = (ask + bid) / 2 if (bid is not None and bid > 0) else ask - 0.01
    if prot_yes(leg) and ask < 0.96:
        return min(mid, ask - 0.04)
    return mid


def p_cal(leg):
    """v2: *PROT YES at 96c+ is scored at its ask (91 of 91 placed legs hit)."""
    return leg["side_ask"] if (prot_yes(leg) and leg["side_ask"] >= 0.96) else p_hit(leg)


def unit(leg):
    if is_player(leg):
        return f'{leg["game_key"]}:{leg["player"]}'
    return f'{leg["game_key"]}:{leg.get("leg_type") or ""}:{leg.get("team") or leg["side"]}'


def admissible(leg, t0, no_lint_pass=False):
    """R1, R2, R5, R5b, *PROT requirement. Returns (ok, flags)."""
    f = []
    ask, bid = leg.get("side_ask"), leg.get("side_bid")
    if ask is None or not (0 < ask < 1):
        return False, ["NO_ASK"]
    sp = (leg.get("sport") or "").upper()
    if sp == "NCAAB":
        f.append("NCAAB_KALSHI_EXCLUDED")
    elif sp not in CORE_LIVE:
        f.append("OUT_OF_SCOPE_SPORT")
    if leg.get("phase") != "pregame" or not leg.get("start_utc") or _ts(leg["start_utc"]) - t0 < 1800:
        f.append("IN_PLAY_OR_LT30")
    if bid is None or bid < 0.30:
        f.append("EMPTY_BOOK")
    elif ask - bid > 0.05:
        f.append("WIDE_QUOTE")
    if ask >= 0.99:
        f.append("NEAR_CERTAIN_ASK")
    if is_player(leg) and leg["side"] == "no" and not no_lint_pass:
        f.append("PLAYER_NO_NEEDS_LINT")
    if is_player(leg) and leg["side"] == "yes" and not leg.get("protected"):
        f.append("YES_PROP_NEEDS_PROT")
    return (not f), f


def shadow_rows(pool, F, relax_prot, t0):
    rows = []
    for leg in pool:
        ok, _ = admissible(leg, t0)
        if not ok:
            continue
        p = p_hit(leg)
        sub96 = prot_yes(leg) and leg["side_ask"] < 0.96
        if p < F or (sub96 and not relax_prot):
            continue
        pc = p_cal(leg)
        kappa = 1.0 if pc >= leg["side_ask"] else math.log(leg["side_ask"]) / math.log(pc)
        kappa_mid = math.log(leg["side_ask"]) / math.log(p)
        rows.append(dict(leg, p=p, p_cal=pc, kappa=kappa, kappa_mid=kappa_mid, unit=unit(leg),
                         anchor=prot_yes(leg) and leg["side_ask"] >= 0.96, sub96=sub96))
    # v2 ordering: kappa on p_cal (anchors get 1.0), then kappa on the mid, then p_hit.
    # The jq runs used (anchor first, -kappa_mid, -p). This key gives the same order
    # because every non-anchor kappa is < 1 (p < ask), and anchors tie at 1.0 and
    # are then ordered by kappa_mid exactly as in the jq.
    rows.sort(key=lambda r: (-r["kappa"], -r["kappa_mid"], -r["p"]))
    return rows


def build(rows, target_x, caps="C6"):
    c = CAPS[caps]
    units, gp, gg, pick = set(), {}, {}, []
    u = s = s_cal = xm = 0.0
    for r in rows:
        g, isp = r["game_key"], is_player(r)
        if r["unit"] in units:
            continue
        if isp and gp.get(g, 0) >= c["player"]:
            continue
        if not isp and gg.get(g, 0) >= c["game"]:
            continue
        lim = c["nhl"] if (r.get("sport") or "").upper() == "NHL" else c["total"]
        if gp.get(g, 0) + gg.get(g, 0) >= lim:
            continue
        pick.append(r)
        units.add(r["unit"])
        (gp if isp else gg)[g] = (gp if isp else gg).get(g, 0) + 1
        u += -math.log(r["side_ask"])
        s += -math.log(r["p"])
        s_cal += -math.log(r["p_cal"])
        xm += 1 - r["p"]
        if qp(u) >= math.log(target_x):
            break
    n = len(pick)
    per_game = {}
    for r in pick:
        per_game[r["game_key"]] = per_game.get(r["game_key"], 0) + 1
    share = max(per_game.values()) / n if n else 0.0
    ok = n > 0 and qp(u) >= math.log(target_x) and share <= c["max_share"] + 1e-9
    return {
        "verdict": "OK" if ok else "UNREACHABLE",
        "n_legs": n,
        "n_games": len(per_game),
        "max_legs_per_game": max(per_game.values()) if per_game else 0,
        "max_game_share": round(share, 3),
        "posted_x": math.exp(u),
        "pred_fill_x": math.exp(qp(u)),
        "p_survive_hit": math.exp(-s),
        "p_survive_cal": math.exp(-s_cal),
        "exp_misses": xm,
        "legs": [{k: r[k] for k in ("ticker", "side", "side_ask", "side_bid", "p", "p_cal", "kappa", "unit")}
                 for r in pick],
    }


def accept_quote(quote_x, prev_fill_x=None, ds_added=None, posted_x=None):
    """R9 v2. Returns (verdict, warns)."""
    warns = []
    if posted_x is not None and posted_x > 3 * quote_x:
        warns.append("CAP_BOUND")
    if prev_fill_x:
        if quote_x < DOMINATED_RATIO * prev_fill_x:
            return "DOMINATED_RUNG", warns
        dq = math.log(quote_x / prev_fill_x)
        if ds_added is not None and dq > 0 and ds_added / dq > STEP_EFF_MAX:
            return "STEP_INEFFICIENT", warns
    return "OK", warns


def contracts_for(stake_usd, fill_x):
    """CLA-080 sizing: all-in cost P*(1+0.07*(1-P)) rounded up to $0.0001."""
    P = 1.0 / fill_x
    cost = math.ceil(P * (1 + 0.07 * (1 - P)) * 10000) / 10000
    n = math.floor(stake_usd / cost)
    return n, cost


def reach_table(pool, t0):
    out = {}
    for rs, (F, rx) in RULE_SETS.items():
        rows = shadow_rows(pool, F, rx, t0)
        for cp in ("C6", "C3"):
            out[f"{rs}_{cp}"] = round(build(rows, 1e15, cp)["pred_fill_x"])
    return out


def rung_audit_row(pool, pool_file, t0_iso, target_x, rule_set="S85", caps="C6", stake_usd=2.50):
    t0 = _ts(t0_iso)
    F, rx = RULE_SETS[rule_set]
    b = build(shadow_rows(pool, F, rx, t0), target_x, caps)
    n_c, _ = contracts_for(stake_usd, b["pred_fill_x"]) if b["verdict"] == "OK" else (0, None)
    return {
        "schema": "cla399.rung_audit.v1", "shadow_only": True, "as_of": t0_iso, "pool_file": pool_file,
        "rule_set": rule_set, "cap_profile": caps, "floor_F": F, "target_x": target_x,
        "verdict": b["verdict"], "reach_max_x": reach_table(pool, t0),
        "n_legs": b["n_legs"], "n_games": b["n_games"], "max_legs_per_game": b["max_legs_per_game"],
        "max_game_share": b["max_game_share"], "posted_x": b["posted_x"], "pred_fill_x": b["pred_fill_x"],
        "pred_fill_basis": "schedule", "p_survive_hit": b["p_survive_hit"], "p_survive_cal": b["p_survive_cal"],
        "exp_misses": b["exp_misses"], "stake_usd": stake_usd, "contracts": n_c, "pay_if_cash_usd": n_c,
        "ev_usd_range": [n_c * b["p_survive_hit"], n_c * b["p_survive_cal"]], "legs": b["legs"],
    }


def _self_check():
    """Targets from the jq runs (README). Not run in the writing session."""
    assert accept_quote(500, 286, 4.13)[0] == "STEP_INEFFICIENT"
    assert accept_quote(526, 500, 1.4)[0] == "DOMINATED_RUNG"
    assert accept_quote(313, 128, 1.007)[0] == "OK"
    assert contracts_for(2.50, 102) == (238, 0.0105)
    assert contracts_for(2.50, 27)[0] == 63
    # With data/prewarm_pool/pool_20261227T0922.json loaded as `pool`:
    #   r = rung_audit_row(pool["legs"], "pool_20261227T0922.json", pool["generated_pt"], 100, "S85", "C6")
    #   expect n_legs 81, n_games 30, round(posted_x) 122, round(pred_fill_x) 102,
    #   p_survive_hit about 0.00278, p_survive_cal about 0.00602.
    #   reach_max_x["S85_C6"] 208, ["S90_C6"] 60.
    # Ordering note: if any non-anchor leg had kappa >= 1 the order would differ from the jq.


if __name__ == "__main__":
    _self_check()
    print("cla399 self-check passed")
