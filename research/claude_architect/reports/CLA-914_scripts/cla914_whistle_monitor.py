"""CLA-914 referee crew whistle monitor (NBA-11). Shadow and research only.

NEVER EXECUTED. python3 was refused in the runner that wrote this file. Every number in the
CLA-914 report came from the inline jq programs in README.md; this module is a port of the
whistle part of program P3 plus the monitors and has not been run or tested. Run it against
gz914.jsonl and compare with the jq values before trusting it.

Standard library only. Importing has no side effects: no file, network, database or clock access.
It changes no probability and takes no action: p_shift is always 0.0 and action is always "NONE".
"""
import math
from collections import defaultdict

SCHEMA_GAME = "cla914.crew_whistle.monitor_game.v1"
SCHEMA_STAT = "cla914.crew_whistle.monitor_stat.v1"
HOLDOUT_LAST_OPEN_DATE = "2026-12-26"


def _moments(m):
    """Mean and population SD of the rated crew indices seen so far."""
    mu = m["w"] / m["n"]
    return {"n": m["n"], "mu": mu, "sd": math.sqrt(max(m["ww"] / m["n"] - mu * mu, 0.0))}


def rate_crews(games, K=100, Kt=8, m0=30, carry=0.6, floor=10):
    """As-of crew whistle index. games: dicts with gid, d (YYYY-MM-DD), s (season start year),
    h, a, refs (list of names), pf, mins. Returns (rows, snapshots).
    cw = sum over referees of residual_sum / (n + K). A game residual is fouls per 48 minus the
    as-of league mean minus both shrunk team terms. At a season change referee sums are scaled by
    carry and team terms reset. z is centred and scaled on rated games (min referee n >= floor)
    strictly before the date once 100 exist this season, else on the prior season's moments."""
    seen, clean = set(), []
    for g in games:
        gid = str(g["gid"])
        if gid in seen or len(g.get("refs") or []) < 2 or not g.get("mins") or g.get("pf") is None:
            continue
        seen.add(gid)
        clean.append(dict(g, gid=gid, w=g["pf"] * 48.0 / g["mins"]))
    clean.sort(key=lambda g: (g["d"], g["gid"]))
    by_date = defaultdict(list)
    for g in clean:
        by_date[g["d"]].append(g)
    L = {"n": 0, "w": 0.0}                      # league sums, this season
    T = {}                                       # team sums of league-adjusted fouls
    R = {}                                       # referee sums of game residuals
    P = None                                     # prior-season league mean
    M = {"n": 0, "w": 0.0, "ww": 0.0}            # moments of rated crew indices, this season
    MP = None                                    # prior-season moments
    cur = None
    smax = max((g["s"] for g in clean), default=None)
    rows, snaps = [], []

    def zsel():
        return _moments(M) if M["n"] >= 100 else MP

    for d in sorted(by_date):
        G = by_date[d]
        s = G[0]["s"]
        if cur is not None and cur != s:
            P = L["w"] / L["n"]
            L = {"n": 0, "w": 0.0}
            T = {}
            MP = _moments(M) if M["n"] >= 100 else MP
            M = {"n": 0, "w": 0.0, "ww": 0.0}
            R = {k: {"n": v["n"] * carry, "w": v["w"] * carry} for k, v in R.items()}
        cur = s
        ms = zsel()
        if P is None:
            lg = L["w"] / L["n"] if L["n"] > 0 else sum(g["w"] for g in G) / len(G)
        else:
            lg = (L["w"] + m0 * P) / (L["n"] + m0)
        pending = []
        for g in G:                              # every game of the date sees the pre-date state
            th = T.get(g["h"], {"n": 0, "w": 0.0})
            ta = T.get(g["a"], {"n": 0, "w": 0.0})
            rr = [R.get(r, {"n": 0, "w": 0.0}) for r in g["refs"]]
            cw = sum(x["w"] / (x["n"] + K) for x in rr)
            nmin = min(x["n"] for x in rr)
            dl = g["w"] - lg
            e = dl - th["w"] / (th["n"] + Kt) - ta["w"] / (ta["n"] + Kt)
            z = None if ms is None or ms["sd"] == 0 else (cw - ms["mu"]) / ms["sd"]
            row = {"gid": g["gid"], "d": d, "s": s, "h": g["h"], "a": g["a"], "refs": g["refs"],
                   "cw": cw, "zw": z, "nmin": nmin, "w": g["w"], "lgw": lg, "ew": e}
            pending.append((g, dl, e, row))
        for g, dl, e, row in pending:            # then the state moves forward
            L["n"] += 1
            L["w"] += g["w"]
            for tm in (g["h"], g["a"]):
                t = T.setdefault(tm, {"n": 0, "w": 0.0})
                t["n"] += 1
                t["w"] += dl
            for r in g["refs"]:
                x = R.setdefault(r, {"n": 0, "w": 0.0})
                x["n"] += 1
                x["w"] += e
            if row["nmin"] >= floor:
                M["n"] += 1
                M["w"] += row["cw"]
                M["ww"] += row["cw"] * row["cw"]
            rows.append(row)
        if s == smax:                            # snapshot asof d INCLUDES the games of d
            snaps.append({"asof": d, "season": s, "K": K, "floor": floor, "zs": zsel(),
                          "R": {k: dict(v) for k, v in R.items()}})
    return rows, snaps


def score_pregame(snapshot, refs, K=100):
    """Score a pregame crew on the latest snapshot dated strictly before the slate."""
    if snapshot is None or len(refs or []) < 2:
        return {"cw": None, "z": None, "n_min": None}
    rr = [snapshot["R"].get(r, {"n": 0, "w": 0.0}) for r in refs]
    cw = sum(x["w"] / (x["n"] + K) for x in rr)
    zs = snapshot.get("zs")
    z = None if not zs or zs["sd"] == 0 else (cw - zs["mu"]) / zs["sd"]
    return {"cw": cw, "z": z, "n_min": min(x["n"] for x in rr)}


def bucket(z, n_min, floor=10):
    if z is None or n_min is None or n_min < floor:
        return "UNRATED"
    if z >= 1.0:
        return "HIGH"
    if z <= -1.0:
        return "LOW"
    return "MID"


def ols_slope(xs, ys):
    """Classical OLS slope, standard error and t."""
    n = len(xs)
    if n < 3:
        return {"n": n, "slope": None, "se": None, "t": None}
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    syy = sum((y - my) ** 2 for y in ys)
    if sxx == 0:
        return {"n": n, "slope": None, "se": None, "t": None}
    b = sxy / sxx
    se = math.sqrt(max((syy - sxy * sxy / sxx) / (n - 2), 0.0) / sxx)
    return {"n": n, "slope": b, "se": se, "t": (b / se if se > 0 else None)}


def cyclic_placebo(xs, ys, step=1):
    """Count cyclic shifts of xs whose absolute slope is at least the observed one.
    Keep step = 1: a step that divides n returns to the identity early."""
    n = len(xs)
    obs = ols_slope(xs, ys)["slope"]
    if obs is None:
        return {"exceed": None, "shifts": 0}
    exceed, shifts, k = 0, 0, step % n
    while k != 0 and shifts < n - 1:
        b = ols_slope(xs[k:] + xs[:k], ys)["slope"]
        shifts += 1
        if b is not None and abs(b) >= abs(obs):
            exceed += 1
        k = (k + step) % n
    return {"exceed": exceed, "shifts": shifts}


def _stat(monitor, rows, fit, threshold, status, placebo=None):
    ds = sorted(r["d"] for r in rows)
    return shadow_stat_row(monitor, ds[0] if ds else None, ds[-1] if ds else None, len(rows),
                           fit.get("slope"), fit.get("se"), fit.get("t"), placebo, threshold, status)


def monitor_persist(rows, window=300):
    """M914-PERSIST: fouls residual on z over the trailing 300 rated games. ALERT if t < 2."""
    r = sorted((x for x in rows if x.get("zw") is not None and x.get("ew") is not None
                and x.get("nmin", 0) >= 10), key=lambda x: (x["d"], x["gid"]))[-window:]
    fit = ols_slope([x["zw"] for x in r], [x["ew"] for x in r])
    status = "INSUFFICIENT" if len(r) < window or fit["t"] is None else ("ALERT" if fit["t"] < 2.0 else "OK")
    return _stat("M914-PERSIST", r, fit, "t < 2.0 on trailing 300 rated games", status)


def monitor_absorb(rows, min_games=150):
    """M914-ABSORB: close minus open on z (reported) and final minus close on z (the alert).
    ALERT if the final-minus-close slope reaches t >= 3: the close would no longer absorb the crew."""
    r = [x for x in rows if None not in (x.get("zw"), x.get("ouo"), x.get("ouc"), x.get("total"))]
    xs = [x["zw"] for x in r]
    move = ols_slope(xs, [x["ouc"] - x["ouo"] for x in r])
    resid = ols_slope(xs, [x["total"] - x["ouc"] for x in r])
    status = "INSUFFICIENT" if len(r) < min_games or resid["t"] is None else ("ALERT" if resid["t"] >= 3.0 else "OK")
    out = _stat("M914-ABSORB", r, resid, "final-minus-close slope t >= 3.0", status)
    out["move_slope"], out["move_t"] = move["slope"], move["t"]
    return out


def monitor_assists(rows, min_games=150):
    """M914-AST: team-adjusted assists per 48 on z, games dated after 2026-12-26 only.
    rows need d, zw, home, away, ast_home48, ast_away48. Team means are taken over the window."""
    r = [x for x in rows if x["d"] > HOLDOUT_LAST_OPEN_DATE and x.get("zw") is not None]
    sums = defaultdict(lambda: [0.0, 0])
    for x in r:
        for tm, v in ((x["home"], x["ast_home48"]), (x["away"], x["ast_away48"])):
            sums[tm][0] += v
            sums[tm][1] += 1
    adj = [x["ast_home48"] + x["ast_away48"] - sums[x["home"]][0] / sums[x["home"]][1]
           - sums[x["away"]][0] / sums[x["away"]][1] for x in r]
    fit = ols_slope([x["zw"] for x in r], adj)
    status = "INSUFFICIENT" if len(r) < min_games or fit["t"] is None else ("ALERT" if fit["t"] >= 3.0 else "OK")
    return _stat("M914-AST", r, fit, "t >= 3.0 on >= 150 games after 2026-12-26", status)


def monitor_paceveto(rows, tail=15.0):
    """M914-PACEVETO: audit only. Vetoed games (production pace z >= 1) and their over-tail rate."""
    r = [x for x in rows if None not in (x.get("prod_pace_z"), x.get("total"), x.get("ouc"))]
    veto = [x for x in r if x["prod_pace_z"] >= 1.0]
    kept = [x for x in r if x["prod_pace_z"] < 1.0]
    rate = lambda a: (sum(1 for x in a if x["total"] - x["ouc"] > tail) / len(a)) if a else None
    out = _stat("M914-PACEVETO", r, {}, "audit only", "OK" if veto else "INSUFFICIENT")
    out.update({"n_veto": len(veto), "veto_over_tail": rate(veto), "n_kept": len(kept), "kept_over_tail": rate(kept)})
    return out


def promotion_check(stats):
    """PROMOTE only when every gate holds; otherwise REJECT with the failed gates.
    stats keys: forward_t, forward_games, wf_brier_diff, wf_t, points_signed_slope,
    placebo_exceed, placebo_shifts, mediation_slope, mediation_t, half1_slope, half2_slope."""
    g = stats.get
    sign = (g("points_signed_slope") or 0) > 0
    gates = {
        "forward_t_ge_3_on_150_new_games": (g("forward_t") or 0) >= 3.0 and (g("forward_games") or 0) >= 150,
        "walk_forward_brier_beats_mid_t_le_minus_3": (g("wf_brier_diff") or 0) < 0 and (g("wf_t") or 0) <= -3.0,
        "sign_matches_mechanism": sign,
        "placebo_exceedance_le_1pct": bool(g("placebo_shifts")) and g("placebo_exceed") is not None
                                      and g("placebo_exceed") / g("placebo_shifts") <= 0.01,
        "mediation_same_sign_t_ge_2": sign and (g("mediation_slope") or 0) > 0 and (g("mediation_t") or 0) >= 2.0,
        "present_in_both_halves": (g("half1_slope") or 0) > 0 and (g("half2_slope") or 0) > 0,
    }
    failed = [k for k, ok in gates.items() if not ok]
    return {"verdict": "REJECT" if failed else "PROMOTE", "failed_gates": failed, "gates": gates}


def shadow_game_row(generated_at_utc, slate, kalshi_event, espn_event_id, crew, crew_source, fetched_at,
                    tip_pt, crew_usable_prebet, snapshot_asof, score, prod_whistle_z=None, prod_pace_z=None,
                    dk_total_open=None, dk_total_close=None, flags=None):
    """One pre-bet row per game. score is the dict returned by score_pregame."""
    return {"schema": SCHEMA_GAME, "generated_at_utc": generated_at_utc, "sport": "nba", "slate": slate,
            "kalshi_event": kalshi_event, "espn_event_id": espn_event_id, "crew": list(crew or []),
            "crew_source": crew_source, "fetched_at": fetched_at, "tip_pt": tip_pt,
            "crew_usable_prebet": bool(crew_usable_prebet), "snapshot_asof": snapshot_asof,
            "crew_n_min": score.get("n_min"), "cw_idx": score.get("cw"), "cw_z": score.get("z"),
            "bucket": bucket(score.get("z"), score.get("n_min")), "prod_whistle_z": prod_whistle_z,
            "prod_pace_z": prod_pace_z, "bp88_pace_veto": (prod_pace_z is not None and prod_pace_z >= 1.0),
            "dk_total_open": dk_total_open, "dk_total_close": dk_total_close,
            "p_shift": 0.0, "action": "NONE", "flags": list(flags or [])}


def shadow_stat_row(monitor, window_start, window_end, n_games, slope, se, t, placebo_exceed, threshold, status):
    """One row per monitor run. status is OK, ALERT or INSUFFICIENT."""
    return {"schema": SCHEMA_STAT, "monitor": monitor, "window_start": window_start, "window_end": window_end,
            "n_games": n_games, "slope": slope, "se": se, "t": t, "placebo_exceed": placebo_exceed,
            "threshold": threshold, "status": status}
