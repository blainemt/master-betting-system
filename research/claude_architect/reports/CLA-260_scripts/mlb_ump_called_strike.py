#!/usr/bin/env python3
"""CLA-260 MLB umpire called-strike tendency: Python port of the jq stages A, B, C and D.

NEVER EXECUTED in the build session: Python is refused in that runner. Every number and every
output file in this folder came from the stage_*.jq programs pasted inline into jq. This file is
a port of those programs and is unverified until it is run.
First action wherever Python runs:  python3 -m unittest test_mlb_ump_called_strike -v

Shadow only. Every stage C and D row carries promoted False, p_shift 0, stake_delta_usd 0 and
action "NONE"; nothing here may change a probability, a stake or a leg.
Stage X1 (the FBQ-822 CSV adaptor) is not ported; see stage_x1_fbq822_adaptor.jq.

CLI (JSONL on stdin, JSONL on stdout):
  python3 mlb_ump_called_strike.py stage_a < pitches_and_umps.jsonl > games.jsonl
  python3 mlb_ump_called_strike.py stage_b < games.jsonl > asof.jsonl
  python3 mlb_ump_called_strike.py stage_c < state_seed_assign_clock.jsonl > shadow_games.jsonl
  python3 mlb_ump_called_strike.py stage_d < shadow_games_and_legs.jsonl > shadow_legs.jsonl
"""
import calendar
import json
import math
import re
import sys
import time

K = 30            # shrink, plate games
MINN = 20         # minimum earlier plate games for a rating
WARM = 150        # league games over which last season's cell rates fade out
REFMIN = 20       # minimum rated umpires in the reference set
REFDAYS = 365
DEFC = {"b3|in": 0.8947, "b3|out": 0.2308, "oth|in": 0.7372, "oth|out": 0.146, "s2|in": 0.587, "s2|out": 0.0526}
DEF = 0.408
SEEDCAP = 60
STALE = 3
ZFLAG = 1.2816
KPER = 0.21
BBPER = -0.20
SHARE = 0.30
RUNPER = -0.125
FLOOR = 0.90
TAIL = 0.35
GAME_SCHEMA = "cla260.mlb_ump_cs.game.v1"
LEG_SCHEMA = "cla260.mlb_ump_cs.leg.v1"
FEATURE_SET = "mlb_ump_called_strike_v1"
MECH = {"pitcher_k": 1, "batter_k": 1, "pitcher_outs": 1, "pitcher_bb": -1, "batter_bb": -1,
        "pitcher_er": -1, "game_total": -1, "team_total": -1}
EVID = {"pitcher_k": "unconfirmed_2026", "batter_k": "untested", "pitcher_outs": "untested",
        "pitcher_bb": "supported_2024_2026", "batter_bb": "untested", "pitcher_er": "untested",
        "game_total": "failed_mean_shift_check", "team_total": "failed_mean_shift_check"}
INERT_GAME = {"audit_status": "INFO", "promoted": False, "weight": 0, "p_shift": 0, "stake_delta_usd": 0,
              "action": "NONE", "gate_effect": "none", "bt_actual": None, "bc_actual": None,
              "csae_actual": None, "graded_utc": None}


def round_half_away(v):
    """C round(), as jq `round`: halves go away from zero, not to even."""
    a = abs(v)
    f = math.floor(a)
    r = f + 1 if a - f >= 0.5 else f
    return -r if v < 0 else r


def r6(x):
    q = round_half_away(x * 1000000) / 1000000
    return int(q) if q == int(q) else q


def r6n(x):
    return None if x is None else r6(x)


def sdv(xs):
    """Population SD (divide by n), as the jq `sdv`."""
    m = sum(xs) / len(xs)
    return math.sqrt(sum((x - m) * (x - m) for x in xs) / len(xs))


def alt(x, d=None):
    """jq `x // d`: only null and false count as missing, so 0 and "" are kept."""
    return d if x is None or x is False else x


def tostr(x):
    return str(int(x)) if isinstance(x, float) and x == int(x) else str(x)


def num(s):
    f = float(s)
    return int(f) if f == int(f) else f


def ascii_lower(s):
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s)


def nk(name):
    return re.sub("[^a-z]", "", ascii_lower(alt(name, "")))


def ts(d):
    return calendar.timegm(time.strptime(d + "T00:00:00Z", "%Y-%m-%dT%H:%M:%SZ"))


def third_of(rk):
    if rk is None:
        return None
    return "low" if rk < 1 / 3 else ("high" if rk >= 2 / 3 else "mid")


# ---------------------------------------------------------------- stage A
def band_of(dist):
    """dist in feet from the ball-touch zone edge, positive outside. Borderline is |dist| <= 0.25."""
    if abs(dist) <= 0.25:
        return "in" if dist <= 0 else "out"
    return "far"


def classify_take(p):
    """One Statcast pitch row -> take row, or None when it is not a located called pitch."""
    if "gp" not in p or p.get("d") not in ("called_strike", "ball", "blocked_ball"):
        return None
    if "" in (p.get("px"), p.get("pz"), p.get("szt"), p.get("szb")):
        return None
    x, z = float(p["px"]), float(p["pz"])
    dx = abs(x) - 0.83
    dz = max(float(p["szb"]) - 0.121 - z, z - float(p["szt"]) - 0.121)
    # two strikes is tested before three balls, so a 3-2 pitch is class s2
    cc = "s2" if float(p["s"]) == 2 else ("b3" if float(p["b"]) == 3 else "oth")
    return {"gp": p["gp"], "dt": p.get("dt"), "cs": 1 if p["d"] == "called_strike" else 0,
            "band": band_of(max(dx, dz)), "cc": cc}


def stage_a(pitch_rows, ump_rows):
    ump = {tostr(u["pk"]): u for u in ump_rows if "hp_id" in u}
    groups = {}
    for p in pitch_rows:
        t = classify_take(p)
        if t is not None:
            groups.setdefault(t["gp"], []).append(t)
    out = []
    for gp in sorted(groups):
        g = groups[gp]
        u = ump.get(gp, {})
        b = [t for t in g if t["band"] != "far"]
        cells = {}
        for t in b:
            c = cells.setdefault(t["cc"] + "|" + t["band"], [0, 0])
            c[0] += 1
            c[1] += t["cs"]
        out.append({"kind": "game", "pk": num(gp), "d": g[0]["dt"], "hp_id": alt(u.get("hp_id")),
                    "hp": alt(u.get("hp")), "first_pitch_utc": alt(u.get("utc")), "away": alt(u.get("away")),
                    "home": alt(u.get("home")), "takes": len(g), "called": sum(t["cs"] for t in g),
                    "bt": len(b), "bc": sum(t["cs"] for t in b) if b else None,
                    "cells": {k: cells[k] for k in sorted(cells)}})
    return out


# ---------------------------------------------------------------- stage B
def stage_b(game_rows):
    first = {}
    for g in game_rows:
        if g.get("kind") == "game" and g.get("hp_id") is not None and g.get("cells") is not None:
            first.setdefault(g["pk"], g)                      # unique_by(.pk): first row per pk
    rows = sorted(first.values(), key=lambda g: (g["d"], g["pk"]))
    L, G, U, out = {}, {}, {}, []
    i = 0
    while i < len(rows):
        d = rows[i]["d"]
        day = []
        while i < len(rows) and rows[i]["d"] == d:
            day.append(rows[i])
            i += 1
        S = d[0:4]
        SP = str(int(S) - 1)
        gs = G.get(S, 0)
        w = max(0, 1 - gs / WARM) if L.get(SP) is not None else 0
        t = ts(d)

        def rate(c):
            a = L.get(S, {}).get(c, [0, 0])
            b = L.get(SP, {}).get(c, [0, 0])
            ra = a[1] / a[0] if a[0] > 0 else None
            rb = b[1] / b[0] if b[0] > 0 else None
            if ra is not None and rb is not None:
                return w * rb + (1 - w) * ra
            if ra is not None:
                return ra
            if rb is not None:
                return rb
            return alt(DEFC.get(c), DEF)

        ref = [u["s"] / (u["n"] + K) for u in U.values() if u["n"] >= MINN and (t - u["lt"]) <= REFDAYS * 86400]
        rsd = sdv(ref) if len(ref) >= REFMIN else None
        rmu = sum(ref) / len(ref) if len(ref) >= REFMIN else None
        new = []
        for g in day:                                         # state is read BEFORE the day is added
            ce = [(v[0], rate(k)) for k, v in g["cells"].items()]
            exp = sum(n * r for n, r in ce)
            var = sum(n * r * (1 - r) for n, r in ce)
            u = U.get(tostr(g["hp_id"]), {"n": 0, "s": 0})
            idx = u["s"] / (u["n"] + K)
            ok = u["n"] >= MINN and rsd is not None and rsd > 0
            bt = g.get("bt")
            new.append({"kind": "g", "pk": g["pk"], "d": g["d"], "season": int(S), "hp_id": g["hp_id"],
                        "hp": alt(g.get("hp")), "n_pre": u["n"], "idx_pre": r6(idx),
                        "z_pre": r6(idx / rsd) if ok else None,
                        "rank_pct": r6(len([x for x in ref if x < idx]) / len(ref)) if ok else None,
                        "ref_n": len(ref), "ref_sd": r6n(rsd), "ref_mu": r6n(rmu), "lg_w_prev": r6(w),
                        "lg_border_rate": r6(exp / bt) if bt is not None and bt > 0 else None,
                        "bt": bt, "bc": g.get("bc"), "exp": r6(exp), "csae": r6(g["bc"] - exp), "var": r6(var)})
        out += new
        G[S] = gs + len(day)
        for g in day:
            for k, v in g["cells"].items():
                o = L.setdefault(S, {}).get(k, [0, 0])
                L[S][k] = [o[0] + v[0], o[1] + v[1]]
        for r in new:
            key = tostr(r["hp_id"])
            o = U.get(key, {"n": 0, "s": 0})
            U[key] = {"n": o["n"] + 1, "s": r6(o["s"] + r["csae"]), "lt": t, "last_d": r["d"],
                      "hp": r["hp"], "hp_id": r["hp_id"]}
    state = {"kind": "state", "state_asof": out[-1]["d"] if out else None, "K": K, "min_n": MINN, "games": G,
             "league": L, "umps": {k: dict(v, idx=r6(v["s"] / (v["n"] + K))) for k, v in U.items()}}
    return out + [state]


# ---------------------------------------------------------------- stage C
def stage_c(rows, now_utc=None):
    st = [r for r in rows if r.get("kind") == "state"][0]
    clock = [r for r in rows if r.get("kind") == "clock"]
    now = now_utc if now_utc is not None else (clock[0].get("generated_at_utc") if clock else None)
    seed = {}
    for s in rows:
        if s.get("kind") == "seed":
            seed[s["key"]] = s

    def comb(u, name):
        sd = seed.get(nk(name))
        sn = min(sd["g"], SEEDCAP) if sd is not None else 0
        n = u["n"]
        if n >= MINN:
            src = "state_plus_public_seed" if sn > 0 else "state"
        elif n + sn >= MINN:
            src = "state_plus_public_seed" if n > 0 else "public_seed"
        else:
            src = "none"
        return {"n": n, "sn": sn, "seed_through": sd.get("through") if sd is not None else None,
                "idx": (u["s"] + sn * (sd["ncs_pg"] if sd is not None else 0)) / (n + sn + K), "src": src}

    A = [dict(comb(v, v.get("hp")), k=nk(v.get("hp"))) for v in st["umps"].values()]
    ak = set(a["k"] for a in A)
    B = [comb({"n": 0, "s": 0}, s.get("name")) for k, s in seed.items() if k not in ak]
    ref = [x["idx"] for x in A + B if x["src"] != "none"]
    rsd = sdv(ref) if len(ref) >= REFMIN else None
    rmu = sum(ref) / len(ref) if len(ref) >= REFMIN else None
    last = st["league"][sorted(st["league"])[-1]]
    lgb = sum(v[1] for v in last.values()) / sum(v[0] for v in last.values())
    out = []
    for a in rows:
        if a.get("kind") != "assign":
            continue
        has = a.get("hp_id") is not None or alt(a.get("hp")) is not None
        c = comb(st["umps"].get(tostr(alt(a.get("hp_id"), 0)), {"n": 0, "s": 0}), a.get("hp")) if has else None
        age = math.floor((ts(a["slate_date"]) - ts(st["state_asof"])) / 86400)
        same = a["slate_date"][0:4] == st["state_asof"][0:4]
        fs, fp = alt(a.get("first_seen_utc")), alt(a.get("first_pitch_utc"))
        known = bool(has and fs is not None and fp is not None and fs < fp and (now is None or now < fp))
        src = alt(a.get("src"), "unknown")
        if not has or src == "unknown":
            status = "NO_ASSIGNMENT"
        elif src == "rotation":
            status = "ROTATION_GUESS"
        elif c["src"] == "none":
            status = "UNRATED_FEW_GAMES"
        elif rsd is None or rsd == 0:
            status = "UNRATED_REF"
        elif src == "final_backfill":
            status = "BACKFILL_ONLY"
        elif not known:
            status = "LATE_ASSIGNMENT"
        elif same and age > STALE:
            status = "STALE_STATE"
        else:
            status = "RATED"
        hasidx = status in ("RATED", "BACKFILL_ONLY", "LATE_ASSIGNMENT", "STALE_STATE")
        idx = c["idx"] if hasidx else None
        z = idx / rsd if hasidx else None
        rk = len([x for x in ref if x < idx]) / len(ref) if hasidx else None
        season = int(a["slate_date"][0:4])
        flags = []
        if z is not None and z >= ZFLAG:
            flags.append("UMP_WIDE")
        if z is not None and z <= -ZFLAG:
            flags.append("UMP_TIGHT")
        if c is not None and c["sn"] > 0 and c["seed_through"] is not None and c["seed_through"] >= a["slate_date"]:
            flags.append("SEED_POSTDATES_GAME")
        if has and not same:
            flags.append("OFFSEASON_CARRY")
        row = {"kind": "sgame", "schema_version": GAME_SCHEMA, "feature_set": FEATURE_SET, "mode": "shadow",
               "generated_at_utc": now, "sport": "MLB", "slate_date": a["slate_date"],
               "game_key": "MLB:" + tostr(a["pk"]), "game_pk": a["pk"], "home": alt(a.get("home")),
               "away": alt(a.get("away")), "first_pitch_utc": fp, "season": season,
               "regime": "abs_challenge" if season >= 2026 else "pre_abs", "hp_id": alt(a.get("hp_id")),
               "hp_name": alt(a.get("hp")), "hp_src": src, "hp_first_seen_utc": fs, "hp_known_pregame": known,
               "state_asof": st["state_asof"], "state_age_days": age, "idx_src": c["src"] if c is not None else "none",
               "shrink_k_games": K, "min_ump_games": MINN, "league_border_rate_asof": r6(lgb),
               "ump_n": c["n"] if c is not None else None, "ump_seed_n": c["sn"] if c is not None else None,
               "ump_idx_cs_pg": r6n(idx), "ext_k_logodds_shift": None, "ump_z": r6n(z), "ump_rank_pct": r6n(rk),
               "ump_third": third_of(rk), "z_ref_n": len(ref), "z_ref_mu": r6n(rmu), "z_ref_sd": r6n(rsd),
               "exp_k_shift_per_starter": r6(idx * KPER * SHARE) if idx is not None else None,
               "exp_bb_shift_per_starter": r6(idx * BBPER * SHARE) if idx is not None else None,
               "exp_runs_shift_game": r6(idx * RUNPER) if idx is not None else None,
               "status": status, "rated": status == "RATED", "usable_prebet": status == "RATED", "flags": flags}
        row.update(INERT_GAME)
        out.append(row)
    return out


# ---------------------------------------------------------------- stage D
def stage_d(rows, now_utc=None):
    now = now_utc if now_utc is not None else time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    G = {tostr(g["game_pk"]): g for g in rows if g.get("kind") == "sgame"}
    out = []
    for l in rows:
        if l.get("kind") != "leg":
            continue
        g = G.get(tostr(l["game_pk"]))
        side = ascii_lower(l["side"])
        dirn = 1 if side in ("yes", "over", "more") else -1
        market = l["market"]
        sign = alt(MECH.get(market), 0) * dirn
        pf = alt(l.get("platform"), "kalshi")
        pp = market.startswith("pitcher_") or market.startswith("batter_")
        ask = alt(l.get("ask"))
        bid = alt(l.get("bid"))
        p_base = alt(l.get("p_base"))
        if pf == "dabble":
            role = "dabble_more" if dirn > 0 else "dabble_less"
        elif not pp:
            role = ("total_over_floor" if alt(ask, 0) >= FLOOR else "tail_total_yes_over") if dirn > 0 else "tail_total_no_over"
        elif dirn > 0 and alt(ask, 0) >= FLOOR:
            role = "yes_floor"
        elif dirn < 0 and alt(ask, 0) >= FLOOR:
            role = "no_ceiling"
        elif dirn > 0 and alt(ask, 1) <= TAIL:
            role = "right_tail_yes"
        else:
            role = "mid_band"
        usable = g is not None and g.get("usable_prebet") is True and g.get("ump_z") is not None
        sz = sign * g["ump_z"] if usable and sign != 0 else None
        adv = "NONE"
        if sz is not None and sz >= ZFLAG:
            adv = "INFO_UMP_FAVOURS"
        elif sz is not None and sz <= -ZFLAG:
            adv = "INFO_UMP_AGAINST"
        cd = alt(l.get("cand_logodds_shift"))
        p_cand = None
        if cd is not None and p_base is not None and usable:
            p_cand = r6(1 / (1 + math.exp(-(math.log(p_base / (1 - p_base)) + cd))))
        out.append({
            "schema_version": LEG_SCHEMA, "feature_set": FEATURE_SET, "mode": g["mode"] if g is not None else "shadow",
            "generated_at_utc": now, "leg_key": l.get("leg_key"), "ticket_id": alt(l.get("ticket_id")),
            "platform": pf, "sport": "MLB", "slate_date": alt(l.get("slate_date")),
            "game_key": "MLB:" + tostr(l["game_pk"]), "game_pk": l["game_pk"], "market": market, "side": side,
            "player": alt(l.get("player")), "player_id": alt(l.get("player_id")), "rung": alt(l.get("rung")),
            "ticker": alt(l.get("ticker")), "prot_required": pf == "kalshi" and side == "yes" and pp,
            "ump_status": g["status"] if g is not None else "NO_GAME_ROW", "ump_usable_prebet": usable,
            "ump_z": g.get("ump_z") if g is not None else None, "ump_third": g.get("ump_third") if g is not None else None,
            "ump_n": g.get("ump_n") if g is not None else None, "game_flags": g.get("flags") if g is not None else [],
            "mech_sign": sign, "sign_evidence": alt(EVID.get(market), "no_mechanism"), "signed_z": r6n(sz),
            "role": role, "advisory": adv, "ump_aligned_against": adv == "INFO_UMP_AGAINST", "p_base": p_base,
            "ask": ask, "bid": bid, "width": r6(ask - bid) if ask is not None and bid is not None else None,
            "quote_ts": alt(l.get("quote_ts")), "coef": 0, "cand_logodds_shift": cd, "p_shadow": p_base,
            "p_cand": p_cand, "p_shift": 0, "stake_delta_usd": 0, "promoted": False, "action": "NONE",
            "gate_effect": "none", "audit_status": "INFO", "outcome": alt(l.get("outcome")), "actual": alt(l.get("actual"))})
    return out


def main(argv):
    if len(argv) != 2 or argv[1] not in ("stage_a", "stage_b", "stage_c", "stage_d"):
        sys.stderr.write(__doc__)
        return 2
    rows = [json.loads(x) for x in sys.stdin if x.strip()]
    if argv[1] == "stage_a":
        out = stage_a([r for r in rows if "gp" in r], [r for r in rows if "hp_id" in r])
    else:
        out = {"stage_b": stage_b, "stage_c": stage_c, "stage_d": stage_d}[argv[1]](rows)
    for r in out:
        sys.stdout.write(json.dumps(r, separators=(",", ":")) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
