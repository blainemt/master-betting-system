#!/usr/bin/env python3
"""CLA-267: GB-145 "Findings" rule engine (shadow only, standard library only).

Implements the rule set left by CLA-177 / CLA-206 for the six findings in
research/discovery/all_sport_booster_universe.md section 3:
  curve   walk-forward posted-multiple price curve (F1, F2)
  R1'     trim to rung, highest ask first, tick aware (F1, F5)
  R3      98.5c gate: block on surplus legs, warn on core legs (F3)
  R4'     same-second same-game surcharge detector (F2; design, no RFQ sent here)
  R5'     quote sanity and best-quote check (F4)
  rules   standing-rule flags (*PROT on YES props, six core sports, Dabble = 16 legs)

Reads JSONL extracts only. Never opens a database, never calls an API.
Usage:  python3 -I cla267_findings_shadow.py replay <obs.jsonl> <tl2.jsonl> <nested_pairs.jsonl> <out_dir>
"""
import json
import math
import re
import sys
from collections import defaultdict

SCHEMA = "cla267_findings_shadow.v3"
KNOTS = (math.log(20), math.log(300), math.log(3000))
B_FULL = (0.149, 0.284, 0.407)          # CLA-177 full-sample slopes; fallback only
CORE_SPORTS = ("nba", "nfl", "nhl", "cbb", "cfb", "mlb")
ASK_CAP = 0.985
PROT_BAND = 0.95
BLOCKED_SUFFIXES = (".db", ".sqlite", ".sqlite3", "-wal", "-shm")
PROP_RE = re.compile(r"^KX(NBA|NFL|NHL|MLB|NCAAMB|NCAAF)(PTS|REB|AST|3PT|PRA|STL|BLK|STOCK|2D|3D|"
                     r"PASSYDS|PASSTDS|PASSINT|REC|RECYDS|RSHYDS|RRYDS|TD|GOAL|SOG|KS|HITS|HR|TB)")
NO_PROT_SPORTS = ("nhl", "mlb", "cbb", "cfb")   # no *PROT series exists (GB-145 line 15)


def safe_path(path):
    low = str(path).lower()
    if low.endswith(BLOCKED_SUFFIXES) or "box-store-snap" in low:
        raise ValueError("refusing database-like path: %s" % path)
    return path


def read_jsonl(path):
    with open(safe_path(path), "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                yield json.loads(line)


# ---------------------------------------------------------------- price curve
def hinges(u):
    return [max(u - k, 0.0) for k in KNOTS]


def markup(u, b=B_FULL):
    return sum(bi * hi for bi, hi in zip(b, hinges(u)))


def grid(p):
    """Buyer price rounded up to the observed fill grid (F5)."""
    tick = 0.0001 if p < 0.00995 else 0.001
    return round(math.ceil(p / tick - 1e-6) * tick, 6)


def p_hat(u, resid=0.0, b=B_FULL):
    return grid(math.exp(-(u - markup(u, b) - resid)))


def _solve(mat, vec):
    n = len(vec)
    m = [row[:] + [vec[i]] for i, row in enumerate(mat)]
    for i in range(n):
        piv = m[i][i]
        m[i] = [v / piv for v in m[i]]
        for j in range(n):
            if j != i:
                f = m[j][i]
                m[j] = [vj - f * vi for vj, vi in zip(m[j], m[i])]
    return [m[i][n] for i in range(n)]


def fit_curve(rows):
    """OLS of y = ln(P/A) on the three hinges, no intercept, ridge 1e-6."""
    xs = [hinges(r["u"]) for r in rows]
    ys = [r["y"] for r in rows]
    k = 3
    mat = [[sum(x[i] * x[j] for x in xs) + (1e-6 if i == j else 0.0) for j in range(k)] for i in range(k)]
    vec = [sum(x[i] * y for x, y in zip(xs, ys)) for i in range(k)]
    return tuple(_solve(mat, vec))


def load_panel(obs_path):
    rows = []
    for r in read_jsonl(obs_path):
        if r.get("src") == "gb145" or not r.get("all_core") or r.get("n") is None:
            continue
        if r.get("n_priced") != r.get("n") or r.get("A") is None or r.get("day") is None:
            continue
        if not (r.get("P") or 0) > 0:
            continue
        parts = str(r.get("ticker", "")).split("-")
        r = dict(r, u=-math.log(r["A"]), y=math.log(r["P"] / r["A"]), tk=parts[1] if len(parts) > 1 else None)
        rows.append(r)
    return rows


def walk_forward_curves(panel, burn_in=5):
    """Slopes for each test day from strictly earlier days."""
    days = sorted({r["day"] for r in panel})
    out = {}
    for d in days[burn_in:]:
        out[d] = fit_curve([r for r in panel if r["day"] < d])
    return out


# ---------------------------------------------------------------- leg features
def sport_of(series):
    s = series or ""
    for pre, sp in (("KXNBA", "nba"), ("KXNFL", "nfl"), ("KXNHL", "nhl"), ("KXMLB", "mlb"),
                    ("KXNCAAMB", "cbb"), ("KXNCAAB", "cbb"), ("KXNCAAF", "cfb")):
        if s.startswith(pre):
            return sp
    return "other"


def leg_class(series, side):
    s = series or ""
    if "PROT" in s:
        return "prot_yes"
    if "TEAMTOTAL" in s:
        return "team_total"
    if "TOTAL" in s:
        return "game_total"
    if "SPREAD" in s:
        return "spread"
    if re.search(r"GAME|1H|RACE|WINMARGIN", s):
        return "moneyline"
    return "prop_yes" if side == "yes" else "prop_no"


def band(ask):
    for hi, name in ((0.85, "<85"), (0.90, "85-90"), (0.93, "90-93"), (0.95, "93-95"), (0.97, "95-97")):
        if ask < hi:
            return name
    return "97+"


def kappa_mid(ask, bid):
    if ask is None or bid is None or not (0 < bid <= ask < 1) or ask - bid >= 0.05:
        return None
    mid = (ask + bid) / 2.0
    return round(math.log(ask) / math.log(mid), 4)


def leg_rule_flags(leg):
    """Standing-rule flags for one leg (audit only; nothing is rewritten)."""
    ser, side, ask = leg.get("ser") or leg["ticker"].split("-")[0], leg["side"], leg["ask"]
    sp = leg.get("sport") or sport_of(ser)
    flags = []
    if sp not in CORE_SPORTS:
        flags.append("NON_CORE_SPORT")
    if sp == "cbb":
        flags.append("NCAAB_KALSHI_POOL_EXCLUDED")
    is_prop = bool(PROP_RE.match(ser))
    if side == "yes" and is_prop and "PROT" not in ser:
        flags.append("YES_PROP_NO_PROT_SERIES" if sp in NO_PROT_SPORTS else "PROT_MISSING")
    if "PROT" in ser and side == "yes" and ask < PROT_BAND:
        flags.append("PROT_YES_BELOW_95")
    if leg_class(ser, side) == "game_total" and sp == "cbb":
        flags.append("NCAAB_GAME_TOTAL")
    return flags


# ---------------------------------------------------------------- R1' trim to rung
def trim_to_rung(legs, price, rung, b=B_FULL, min_over=1.05, u0=None, margin=0.0):
    """legs: dicts with 'ask' and 'ticker'. price: best quote for the full ticket (dollars per $1).
    margin: safety margin on the rung for the predicted price of the shorter ticket (0.08 = 8%)."""
    rung_eff = rung * (1.0 + margin)
    u = u0 if u0 is not None else -sum(math.log(l["ask"]) for l in legs)
    if math.exp(u) < rung * 0.999999:
        return {"valid": False, "reason": "posted multiple below rung", "keep": list(legs), "surplus": []}
    resid = math.log(price) + u - markup(u, b)
    over = (1.0 / price) / rung
    keep, drop, uk, stopped = [], [], u, over < min_over
    for leg in sorted(legs, key=lambda l: (-l["ask"], l["ticker"])):
        u2 = uk + math.log(leg["ask"])
        if not stopped and 1.0 / p_hat(u2, resid, b) >= rung_eff * 0.999999:
            drop.append(leg)
            uk = u2
        else:
            stopped = True
            keep.append(leg)
    return {"valid": True, "over_ratio": round(over, 3), "resid": round(resid, 4), "keep": keep,
            "surplus": drop, "p_hat_after": p_hat(uk, resid, b) if drop else price,
            "win_chance_gain": round(math.exp(u - uk), 3)}


def r3_action(ask, role):
    if ask < ASK_CAP:
        return "OK"
    return "BLOCK" if role == "surplus" else "WARN"


# ---------------------------------------------------------------- R4' and R5'
def same_second_ratio(price, asks):
    return math.log(price) - sum(math.log(a) for a in asks)


def surcharge_flag(y_base, y_with, pregame_all, max_leg_width, posted):
    if not pregame_all or max_leg_width >= 0.05 or posted >= 20 or len(y_with) < 2 or len(y_base) < 2:
        return "INVALID"
    if any(abs(y) > 0.02 for y in y_base):
        return "VOID_BASE"
    return "SAME_GAME_SURCHARGE" if min(y_with) > 0.03 else "NONE"


def quote_stats(quotes, accepted=None):
    """F4: read every quote, take the best (lowest buyer price)."""
    qs = sorted(q for q in (quotes or []) if q and q > 0)
    if not qs:
        return {"n": 0, "best": None, "second_gap": None, "median_gap": None, "took_best": None}
    med = qs[len(qs) // 2] if len(qs) % 2 else (qs[len(qs) // 2 - 1] + qs[len(qs) // 2]) / 2.0
    return {"n": len(qs), "best": qs[0],
            "second_gap": round(math.log(qs[1] / qs[0]), 4) if len(qs) > 1 else None,
            "median_gap": round(math.log(med / qs[0]), 4) if len(qs) > 1 else None,
            "took_best": None if accepted is None else bool(accepted <= qs[0] * 1.000001)}


def quote_sanity(resid, n_quotes_received=None, second_gap=None, took_best=None):
    flags = []
    if resid is not None and resid > 0.30:
        flags.append("QUOTE_DEAR")
    if resid is not None and resid < -0.30:
        flags.append("QUOTE_CHEAP")
    if n_quotes_received is not None and n_quotes_received < 2:
        flags.append("QUOTE_THIN")
    if second_gap is not None and second_gap > 0.50:
        flags.append("QUOTE_WIDE")
    if took_best is False:
        flags.append("NOT_BEST_QUOTE")
    return flags


# ---------------------------------------------------------------- shadow rows
def shadow_ticket(ticket_id, as_of, legs, price, rung, b=B_FULL, quotes=None, n_quotes_received=None,
                  pregame_all=None, stake_usd=None, protected_picks=None, curve_src="full_sample"):
    """One shadow row per quoted ticket. legs need ticker, side, ask; optional bid, ser, sport, game, player."""
    asks = [l["ask"] for l in legs]
    u = -sum(math.log(a) for a in asks)
    tr = trim_to_rung(legs, price, rung, b) if rung else {"valid": False, "reason": "no rung", "keep": list(legs), "surplus": []}
    resid = math.log(price) + u - markup(u, b)
    surplus_ids = {(l["ticker"], l["side"]) for l in tr["surplus"]}
    per_game = defaultdict(int)
    for l in legs:
        per_game[l.get("game") or l["ticker"].split("-")[1] if "-" in l["ticker"] else l["ticker"]] += 1
    qs = quote_stats(quotes, price)
    out_legs, counts = [], defaultdict(int)
    for l in legs:
        ser = l.get("ser") or l["ticker"].split("-")[0]
        role = "surplus" if (l["ticker"], l["side"]) in surplus_ids else "core"
        flags = leg_rule_flags(dict(l, ser=ser))
        act = r3_action(l["ask"], role)
        if act == "BLOCK":
            flags.append("SURPLUS_ASK_985")
        elif act == "WARN":
            flags.append("CORE_ASK_985")
        for f in flags:
            counts[f] += 1
        bid = l.get("bid")
        mid = round((l["ask"] + bid) / 2.0, 4) if bid else None
        out_legs.append({"ticker": l["ticker"], "side": l["side"], "sport": l.get("sport") or sport_of(ser),
                         "cls": leg_class(ser, l["side"]), "is_prot": "PROT" in ser, "player": l.get("player"),
                         "game": l.get("game"), "ask": l["ask"], "bid": bid, "mid": mid, "band": band(l["ask"]),
                         "kappa_mid": kappa_mid(l["ask"], bid),
                         "p_hit_shadow": min(l["ask"], mid) if mid else None,
                         "role": role, "flags": flags, "kalshi_action": "BLOCK" if act == "BLOCK" else ("DROP_SURPLUS" if role == "surplus" else "KEEP"),
                         "dabble_action": "USE_P_HIT_ONLY", "outcome": l.get("outcome")})
    tflags = quote_sanity(resid, n_quotes_received, qs["second_gap"], qs["took_best"])
    if protected_picks is False:
        tflags.append("PROTECTED_PICKS_OFF")
    if tr["valid"] and tr["surplus"]:
        tflags.append("TRIM_AVAILABLE")
    if rung and not tr["valid"]:
        tflags.append("RUNG_UNREACHABLE")
    if tr["valid"] and tr["over_ratio"] < 0.95:
        tflags.append("SHORT_OF_RUNG")   # builder: add a leg from a different player or game, never a tighter rung
    return {"schema": SCHEMA, "feed": "GB145-FINDINGS", "shadow_only": True, "ticket_id": ticket_id, "as_of": as_of,
            "n_legs": len(legs), "n_games": len(per_game), "max_per_game": max(per_game.values()) if per_game else 0,
            "ask_product": round(math.exp(-u), 8), "posted_multiple": round(math.exp(u), 2), "price": price,
            "gross_multiple": round(1.0 / price, 2), "stake_usd": stake_usd,
            "payout_usd": round(stake_usd / price, 2) if stake_usd else None,
            "rung": rung, "rung_valid": bool(tr["valid"]), "over_ratio": tr.get("over_ratio"),
            "curve_b": [round(x, 4) for x in b], "curve_src": curve_src, "resid": round(resid, 4),
            "quotes": qs, "n_quotes_received": n_quotes_received, "pregame_all": pregame_all,
            "max_leg_width": max([round(l["ask"] - l["bid"], 4) for l in legs if l.get("bid")], default=None),
            "trim": {"n_surplus": len(tr["surplus"]), "surplus_tickers": [l["ticker"] + ":" + l["side"] for l in tr["surplus"]],
                     "p_hat_after": tr.get("p_hat_after"), "win_chance_gain": tr.get("win_chance_gain"),
                     "payout_after_usd": round(stake_usd / tr["p_hat_after"], 2) if stake_usd and tr.get("p_hat_after") else None,
                     "requote_price": None, "requote_reached_rung": None},
            "surcharge_test": {"leg": None, "y_base": [], "y_with": [], "result": None},
            "protected_picks": protected_picks, "leg_flag_counts": dict(counts), "ticket_flags": tflags,
            "legs": out_legs, "placed": False, "result": None, "revenue_usd": None, "graded_at_pt": None}


def dabble16_check(legs):
    """Dabble slips are exactly 16 legs, one leg per player, six core sports."""
    flags = []
    if len(legs) != 16:
        flags.append("NOT_16_LEGS")
    players = [l.get("player") for l in legs if l.get("player")]
    if len(players) != len(set(players)):
        flags.append("DUPLICATE_PLAYER")
    if any((l.get("sport") or "other") not in CORE_SPORTS for l in legs):
        flags.append("NON_CORE_SPORT")
    ps = [l["p_hit"] for l in legs if l.get("p_hit") is not None]
    p_all = math.exp(sum(math.log(p) for p in ps)) if len(ps) == len(legs) and ps else None
    return {"n_legs": len(legs), "flags": flags, "ok": not flags,
            "p_all_hit_indep": round(p_all, 5) if p_all else None,
            "weakest_p_hit": min(ps) if ps else None}


# ---------------------------------------------------------------- replay on real fills
def _cal(rows):
    n = len(rows)
    if not n:
        return {"n": 0}
    a = sum(r["a"] for r in rows) / n
    h = sum(r["y"] for r in rows) / n
    br = sum((r["a"] - r["y"]) ** 2 for r in rows) / n
    return {"n": n, "ask": round(a, 4), "hit": round(h, 4), "misses": n - sum(r["y"] for r in rows),
            "hit_minus_ask_pp": round((h - a) * 100, 2), "brier_ask": round(br, 5)}


def _cse(rows):
    """Hit minus ask with a date-clustered standard error (percentage points)."""
    by = defaultdict(lambda: [0.0, 0])
    for r in rows:
        by[r["d"]][0] += r["y"] - r["a"]
        by[r["d"]][1] += 1
    n = sum(v[1] for v in by.values())
    if not n or len(by) < 2:
        return None
    e = sum(v[0] for v in by.values()) / n
    dd = len(by)
    var = sum((v[0] - e * v[1]) ** 2 for v in by.values()) * dd / (dd - 1)
    return round(math.sqrt(var) / n * 100, 2)


def replay(obs_path, tl2_path, pairs_path, out_dir):
    panel = load_panel(obs_path)
    curves = walk_forward_curves(panel)
    days = sorted({r["day"] for r in panel})
    test = [r for r in panel if r["day"] in curves]
    for r in test:
        r["e"] = r["y"] - markup(r["u"], curves[r["day"]])
    res = {"schema": SCHEMA, "panel": {"rows": len(panel), "days": len(days), "test_rows": len(test), "test_days": len(curves),
                                         "wf_mae_curve": round(sum(abs(r["e"]) for r in test) / len(test), 4),
                                         "wf_mae_ask_product": round(sum(abs(r["y"]) for r in test) / len(test), 4),
                                         "full_sample_b": [round(x, 3) for x in fit_curve(panel)]}}
    tf = [r for r in test if r["src"] == "fill"]
    res["r5"] = {"test_fills": len(tf), "resid_gt_030": sum(r["e"] > 0.30 for r in tf), "resid_lt_m030": sum(r["e"] < -0.30 for r in tf)}
    legs_by_tk = defaultdict(list)
    allrows = []
    for r in read_jsonl(tl2_path):
        legs_by_tk[r["tk"]].append(r)
        allrows.append(r)
    # unique legs, earliest ticket, standard filter
    std = [r for r in allrows if r["sp"] != "cwbb" and r["a"] is not None and 0.03 < r["a"] < 0.995]
    uniq = {}
    for r in sorted(std, key=lambda r: r["ts"] or ""):
        uniq.setdefault((r["m"], r["s"]), r)
    u90 = [r for r in uniq.values() if r["a"] >= 0.90]
    seg = {"all_90": dict(_cal(u90), se_pp=_cse(u90))}
    for c in ("prot_yes", "prop_no", "prop_yes", "game_total", "team_total", "spread", "moneyline"):
        for grp, pick in (("ex_cbb", lambda r: r["sp"] != "cbb"), ("cbb", lambda r: r["sp"] == "cbb")):
            rows = [r for r in u90 if r["c7"] == c and pick(r)]
            if rows:
                seg[c + "/" + grp] = dict(_cal(rows), se_pp=_cse(rows))
    for nm, lo, hi in (("prot_yes_90_95", 0.90, 0.95), ("prot_yes_95plus", 0.95, 1.0)):
        rows = [r for r in u90 if r["c7"] == "prot_yes" and lo <= r["a"] < hi]
        seg[nm] = dict(_cal(rows), se_pp=_cse(rows))
    res["leg_segments_90plus"] = seg
    res["unique_legs"] = len(uniq)
    # targeted fills -> trim replay
    tgt, shadow = [], []
    for r in panel:
        if r["src"] != "fill" or r.get("target") is None or r["day"] not in curves:
            continue
        legs = legs_by_tk.get(r["tk"]) or []
        if not legs or len(legs) != r["n"] or any(l["a"] is None for l in legs):
            continue
        tgt.append((r, legs))
    att = {"short": 0, "near": 0, "over": 0}
    agg = defaultdict(float)
    surplus_rows, core_rows, r3 = [], [], {"surplus": [0, 0], "core": [0, 0]}
    reach = 0
    for r, legs in tgt:
        b = curves[r["day"]]
        L = [{"ticker": l["m"], "side": l["s"], "ask": l["a"], "ser": l["ser"], "sport": l["sp"], "game": l["g"], "outcome": l["y"]} for l in legs]
        row = shadow_ticket(r["tk"], r["ts"], L, r["P"], r["target"], b, quotes=r.get("quotes"), stake_usd=r.get("cost"), curve_src="walk_forward<" + r["day"])
        row.update({"placed": True, "result": "win" if r["outcome"].get("won") else "loss", "tag": r.get("tag"), "day": r["day"]})
        shadow.append(row)
        if not row["rung_valid"]:
            continue
        reach += 1
        g = row["over_ratio"]
        att["short" if g < 0.95 else ("over" if g >= 1.05 else "near")] += 1
        A = math.exp(sum(math.log(l["a"]) for l in legs))
        sur = {s for s in row["trim"]["surplus_tickers"]}
        kept = [l for l in legs if l["m"] + ":" + l["s"] not in sur]
        drop = [l for l in legs if l["m"] + ":" + l["s"] in sur]
        agg["exp_wins_before"] += A
        agg["exp_wins_after"] += math.exp(sum(math.log(l["a"]) for l in kept))
        agg["ret_before_usd"] += 5.0 * A / r["P"]
        agg["ret_after_usd"] += 5.0 * math.exp(sum(math.log(l["a"]) for l in kept)) / row["trim"]["p_hat_after"]
        if drop:
            agg["tickets_trimmed"] += 1
            agg["legs_dropped"] += len(drop)
            agg["dropped_misses"] += sum(1 - l["y"] for l in drop)
            agg["dropped_prot"] += sum(l["c7"] == "prot_yes" for l in drop)
            agg["tickets_saved"] += int(all(l["y"] == 1 for l in kept) and any(l["y"] == 0 for l in drop))
            agg["gain_sum"] += row["trim"]["win_chance_gain"]
            surplus_rows += drop
            core_rows += kept
        for l in legs:
            if l["a"] >= ASK_CAP:
                k = "surplus" if l["m"] + ":" + l["s"] in sur else "core"
                r3[k][0] += 1
                r3[k][1] += 1 - l["y"]
    res["targeted"] = {"fills": len(tgt), "reachable": reach, "attainment": att}
    res["trim"] = {k: round(v, 4) for k, v in agg.items()}
    res["trim"]["surplus_legs"] = dict(_cal(surplus_rows), se_pp=_cse(surplus_rows))
    res["trim"]["core_legs_same_tickets"] = dict(_cal(core_rows), se_pp=_cse(core_rows))
    res["r3_placed_985"] = {k: {"legs": v[0], "misses": v[1]} for k, v in r3.items()}
    allp = [r for r in std if r["a"] >= ASK_CAP]
    res["r3_placed_985"]["all_ticket_legs"] = _cal(allp)
    # nested pairs: does the superset's residual carry to the subset price?
    by_tk = {r["tk"]: r for r in panel}
    errs = defaultdict(list)
    for p in read_jsonl(pairs_path):
        if not (p.get("prS") and p.get("prL") and p.get("postedS") and p.get("postedL")):
            continue
        uS, uL = math.log(p["postedS"]), math.log(p["postedL"])
        b = curves.get(p["ld"])
        src = "wf" if b else "full"
        b = b or B_FULL
        rl = math.log(p["prL"]) + uL - markup(uL, b)
        act = math.log(p["prS"])
        errs["carry_resid/" + src].append(-(uS - markup(uS, b) - rl) - act)
        errs["curve_only/" + src].append(-(uS - markup(uS, b)) - act)
        errs["full_credit/" + src].append(math.log(p["prL"]) + (uL - uS) - act)
        if p.get("nadd", 99) <= 5:
            errs["carry_resid/nadd<=5"].append(-(uS - markup(uS, b) - rl) - act)
            errs["curve_only/nadd<=5"].append(-(uS - markup(uS, b)) - act)
            errs["full_credit/nadd<=5"].append(math.log(p["prL"]) + (uL - uS) - act)
    res["nested_pairs"] = {k: {"n": len(v), "mae": round(sum(abs(x) for x in v) / len(v), 4), "bias": round(sum(v) / len(v), 4)} for k, v in sorted(errs.items())}
    with open(out_dir + "/res_replay.json", "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)
    with open(out_dir + "/shadow_replay.jsonl", "w", encoding="utf-8") as fh:
        for row in shadow:
            fh.write(json.dumps(row, separators=(",", ":")) + "\n")
    return res


if __name__ == "__main__":
    if len(sys.argv) == 6 and sys.argv[1] == "replay":
        out = replay(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
        print(json.dumps({k: v for k, v in out.items() if k != "leg_segments_90plus"}, indent=1))
    else:
        print(__doc__)
