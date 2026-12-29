#!/usr/bin/env python3
"""CLA-329 NBA-07 leg rules: Python port of the jq stages.

    s0_state.jq        -> state_from_player_games
    s1_leg_rules.jq    -> classify_legs / classify_leg   (fixed=False)
    s1_leg_rules_fixed -> classify_legs / classify_leg   (fixed=True)
    s2_ticket_lint.jq  -> lint_tickets                   (fixed=False / True)

STATUS: written on 2026-12-27 and NEVER EXECUTED (the runner refused python3).
The jq programs are the prototype of record. Run test_leg_rules_nba07.py before
relying on this file.

Research / shadow only. Every row carries promoted False, action "NONE",
leg_adjust_pp 0, max_stake_change_usd 0. Standard library only.
"""
import json
import math
import re

SCHEMA_LEG = "cla329.nba07.legrules.v1"
SCHEMA_TICKET = "cla329.nba07.ticketlint.v1"

SD_FLOOR_FRAC = 0.30          # SD used in the cushion is max(ps20, 0.30 * pm20)
CUT_ANCHOR = 2.5
CUT_STRONG = 2.0
CUT_SOLID = 1.5               # needs the role lock, otherwise THIN
CUT_THIN = 1.0
CLASS_RATE = {"ANCHOR": 0.991, "STRONG": 0.973, "SOLID": 0.96, "THIN": 0.872,
              "NOT_FLOOR": 0.776, "NO_HISTORY": None, "NO_SIDE": None}
ROLE_MIN_MINUTES = 24
ROLE_MIN_STARTER_SHARE = 0.8
ROLE_PROJ_FRAC = 0.85
MIN_GAMES = 8
WINDOW = 20
PRICE_BELOW_MARGIN = 0.04
ASK_ABOVE_MARGIN = 0.03
WIDE_QUOTE = 0.05
EMPTY_BOOK_BID = 0.3
POINT_SERIES = ("KXNBAPTSPROT", "KXNBAPTS")
STAR_FLAG = "SC_STAR_CREATOR_NO_CEILING"
MONTHS = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
          "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}
VETO_NOTES = ("NO_SIDE_PLAYER_PROP", "YES_PROP_WITHOUT_PROT", "PLAYER_OUT", "EMPTY_BOOK")
REVIEW_NOTES = ("NOT_MATCHED", "INJURY_TAG", "STALE_HISTORY", "WIDE_QUOTE",
                "PRICE_BELOW_CLASS", "MINUTES_PROJECTION_LOW")


# ---------------------------------------------------------------- jq helpers
def jq_round(x):
    """jq round(): half away from zero (Python round() is half-to-even)."""
    if x >= 0:
        return math.floor(x + 0.5)
    return -math.floor(-x + 0.5)


def alt(x, default=None):
    """jq `x // default`: null and false both fall through."""
    return default if (x is None or x is False) else x


def ascii_downcase(s):
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in s)


def norm_name(s):
    return re.sub("[^a-z]", "", ascii_downcase(s or ""))


def strip_nums(tok):
    return re.sub("[0-9]", "", tok)


def num_str(k):
    """jq 1.7 tostring keeps the input literal (15.0 stays 15.0, 5 stays 5)."""
    return json.dumps(k)


def ge(a, b):
    """jq a >= b where null sorts below every number."""
    if a is None:
        return b is None
    if b is None:
        return True
    return a >= b


# ---------------------------------------------------------------- stage S0
def state_from_player_games(rows, window=WINDOW):
    """One row per player from player-game rows (id, sd, nm, ta, st, min, pts)."""
    by_id = {}
    for r in rows:
        by_id.setdefault(r["id"], []).append(r)
    out = []
    for pid in sorted(by_id):
        gs = sorted(by_id[pid], key=lambda r: r["sd"])      # stable, like jq sort_by
        n = len(gs)
        w = gs[max(0, n - window):n]
        p = [g["pts"] for g in w]
        m = sum(p) / len(p)
        if len(p) > 1:
            var = sum((x - m) * (x - m) for x in p) / (len(p) - 1)
            ps = jq_round(math.sqrt(var) * 100) / 100
        else:
            ps = None
        last = gs[n - 1]
        out.append({
            "id": last["id"], "nm": last.get("nm"), "ta": last.get("ta"), "n": n,
            "last": last["sd"], "nw": len(p),
            "pm": jq_round(m * 100) / 100, "ps": ps, "pmin": min(p),
            "mm": jq_round((sum(g["min"] for g in w) / len(w)) * 10) / 10,
            "stsh": jq_round((sum(1 if g.get("st") else 0 for g in w) / len(w)) * 100) / 100,
        })
    return out


# ---------------------------------------------------------------- stage S1
def build_shadow_index(shadow_rows, fixed=False):
    """key = game code + "|" + token without numerals.

    fixed=False: one row per key, the LAST feed row wins (original behaviour).
    fixed=True : a list of candidates per key; classify_leg resolves by name.
    """
    idx = {}
    for r in shadow_rows:
        for t in (r.get("kalshi_player_tokens") or []):
            key = r["kalshi_game_code"] + "|" + strip_nums(t)
            aid = r.get("athlete_id")
            ent = {
                "id": aid if isinstance(aid, str) else json.dumps(aid),
                "nm": norm_name(r.get("player_name")),
                "band": (r.get("bands") or {}).get("sca_band"),
                "star": STAR_FLAG in (r.get("flags") or []),
                "inj": r.get("injury_status"),
                "fstatus": r.get("status"),
                "proj_min": r.get("prod_projected_minutes"),
            }
            if fixed:
                idx.setdefault(key, []).append(ent)
            else:
                idx[key] = ent
    return idx


def select_legs(pool):
    legs = pool["legs"] if isinstance(pool, dict) else pool
    return [l for l in legs
            if l.get("series") in POINT_SERIES and l.get("phase") == "pregame"]


def _cls(z, role):
    if z >= CUT_ANCHOR:
        return "ANCHOR"
    if z >= CUT_STRONG:
        return "STRONG"
    if z >= CUT_SOLID and role:
        return "SOLID"
    if z >= CUT_THIN:
        return "THIN"
    return "NOT_FLOOR"


def _verdict(cl, notes, fixed):
    if any(v in notes for v in VETO_NOTES):
        return "VETO"
    review = REVIEW_NOTES + (("NO_RUNG",) if fixed else ())
    if cl == "NO_HISTORY" or any(v in notes for v in review):
        return "REVIEW"
    if cl == "ANCHOR":
        return "FLOOR_ANCHOR"
    if cl in ("STRONG", "SOLID"):
        return "FLOOR"
    return "PRICED_LEG"


def classify_leg(leg, shadow_idx, state_idx, fixed=False, slate_date="2026-12-27"):
    tk = leg["ticker"].split("-")
    key = tk[1] + "|" + strip_nums(tk[2])
    cands = []
    if fixed:
        seen = {}
        for c in shadow_idx.get(key) or []:
            seen.setdefault(c["id"], c)                      # unique_by(.id), first kept
        cands = [seen[i] for i in sorted(seen)]
        if len(cands) == 1:
            h = cands[0]
        elif len(cands) > 1:
            m = [c for c in cands if c["nm"] == norm_name(alt(leg.get("player"), ""))]
            h = m[0] if len(m) == 1 else None
        else:
            h = None
    else:
        h = shadow_idx.get(key)
    s = state_idx.get(h["id"]) if h else None

    k = alt(leg.get("rung"))
    if k is None:
        if fixed:
            try:
                k = json.loads(tk[3]) if len(tk) > 3 else None
                if not isinstance(k, (int, float)) or isinstance(k, bool):
                    k = None
            except ValueError:
                k = None
        else:
            k = json.loads(tk[3])                              # raises like jq tonumber
    ask = leg.get("side_ask")
    bid = leg.get("side_bid")

    z = None
    if s is not None and ge(s.get("n"), MIN_GAMES) and s.get("ps") is not None \
            and not (fixed and k is None):
        sdf = max(s["ps"], SD_FLOOR_FRAC * s["pm"])
        if fixed:
            z = (s["pm"] - k + 0.5) / sdf if sdf > 0 else None
        else:
            z = (s["pm"] - k + 0.5) / sdf                      # ZeroDivisionError like jq
    proj = h.get("proj_min") if h else None
    role = False
    if s is not None:
        role = (ge(s.get("mm"), ROLE_MIN_MINUTES) and ge(s.get("stsh"), ROLE_MIN_STARTER_SHARE)
                and (proj is None or proj >= ROLE_PROJ_FRAC * s["mm"]))
    if fixed and leg.get("side") != "yes":
        cl = "NO_SIDE"
    elif z is None:
        cl = "NO_HISTORY"
    else:
        cl = _cls(z, role)
    cr = CLASS_RATE[cl]
    inj = ascii_downcase(alt(h.get("inj") if h else None, ""))
    mid = jq_round((ask + bid) / 2 * 1000) / 1000 if bid is not None else None

    notes = []
    if leg.get("side") != "yes":
        notes.append("NO_SIDE_PLAYER_PROP")
    if (not leg["series"].endswith("PROT")) and leg.get("side") == "yes":
        notes.append("YES_PROP_WITHOUT_PROT")
    if h is None:
        notes.append("NOT_MATCHED")
    if fixed and len(cands) > 1 and h is None:
        notes.append("AMBIGUOUS_TOKEN")
    if fixed and k is None:
        notes.append("NO_RUNG")
    if inj.startswith("out") or "doubtful" in inj:
        notes.append("PLAYER_OUT")
    elif inj not in ("", "not listed", "active", "available"):
        notes.append("INJURY_TAG")
    if h and h.get("fstatus") == "STALE_HISTORY":
        notes.append("STALE_HISTORY")
    if bid is not None and (ask - bid) > WIDE_QUOTE:
        notes.append("WIDE_QUOTE")
    if bid is None or bid < EMPTY_BOOK_BID:
        notes.append("EMPTY_BOOK")
    if cl in ("ANCHOR", "STRONG", "SOLID") and ask < cr - PRICE_BELOW_MARGIN:
        notes.append("PRICE_BELOW_CLASS")
    if cl in ("THIN", "NOT_FLOOR") and ask > cr + ASK_ABOVE_MARGIN:
        notes.append("ASK_ABOVE_CLASS_RATE")
    if s is not None and h and proj is not None and proj < ROLE_PROJ_FRAC * s["mm"]:
        notes.append("MINUTES_PROJECTION_LOW")
    if alt(h.get("star") if h else None, False) and leg.get("side") == "no" \
            and k is not None and k >= 35:
        notes.append("STAR_CREATOR_35PLUS_NO")

    if fixed:
        mo = MONTHS.get((tk[1] if len(tk) > 1 else "")[2:5])
        slate = ("20" + tk[1][0:2] + "-" + mo + "-" + tk[1][5:7]) if mo else None
    else:
        slate = slate_date

    def sget(f):
        return alt(s.get(f)) if s is not None else None

    if s is not None and s.get("pm") is not None and not (fixed and (k is None or k <= 0)):
        ratio = jq_round(s["pm"] / k * 100) / 100
    else:
        ratio = None
    fresh = [n for n in notes if n != "STALE_HISTORY"]
    return {
        "schema_version": SCHEMA_LEG, "slate_date": slate,
        "ticket_tag": alt(leg.get("ticket_tag")), "ticket_stake": alt(leg.get("ticket_stake")),
        "ticker": leg["ticker"], "series": leg.get("series"), "side": leg.get("side"),
        "player": leg.get("player"), "game_key": leg.get("game_key"),
        "k": k, "ask": ask, "bid": bid, "mid": mid, "model_p": leg.get("model_p"),
        "athlete_id": alt(h["id"]) if h else None,
        "n_games": sget("n"), "last_game": sget("last"), "pm20": sget("pm"), "ps20": sget("ps"),
        "pmin20": sget("pmin"), "mm20": sget("mm"), "stsh20": sget("stsh"),
        "proj_min": (jq_round(proj * 10) / 10) if (h and proj is not None and proj is not False) else None,
        "z_cushion": (jq_round(z * 100) / 100) if z is not None else None,
        "ratio_cushion": ratio,
        "role_locked": role,
        "sca_band": alt(h.get("band")) if h else None,
        "star_creator": alt(h.get("star"), False) if h else False,
        "injury_status": alt(h.get("inj")) if h else None,
        "class": cl, "class_rate": cr, "notes": notes,
        "verdict": _verdict(cl, notes, fixed),
        "verdict_if_fresh": _verdict(cl, fresh, fixed),
        "p_book": mid,
        "promoted": False, "action": "NONE", "leg_adjust_pp": 0, "max_stake_change_usd": 0,
    }


def classify_legs(pool, shadow_rows, state_rows, fixed=False, slate_date="2026-12-27"):
    sh = build_shadow_index(shadow_rows, fixed=fixed)
    st = {r["id"]: r for r in state_rows}
    return [classify_leg(l, sh, st, fixed=fixed, slate_date=slate_date)
            for l in select_legs(pool)]


# ---------------------------------------------------------------- stage S2
def _groups(rows, keyf):
    """jq group_by: groups sorted by key, rows keep input order inside a group."""
    d = {}
    for r in rows:
        d.setdefault(keyf(r), []).append(r)
    return [d[k] for k in sorted(d)]


def _prod(vals):
    p = 1
    for v in vals:
        p = p * v
    return p


def lint_tickets(rows, fixed=False):
    untagged = 0
    if fixed:
        tagged = [r for r in rows if r.get("ticket_tag") is not None]
        untagged = len(rows) - len(tagged)
        rows = tagged
    elif any(r.get("ticket_tag") is None for r in rows) or not rows:
        raise ValueError("original S2 stops on untagged rows or empty input; use fixed=True")
    tick = _groups(rows, lambda r: r["ticket_tag"])
    if fixed:
        wave = sum(alt(g[0].get("ticket_stake"), 0) for g in tick) if tick else 0
    else:
        wave = sum(g[0]["ticket_stake"] for g in tick)

    def stake_sum(g):
        return sum((alt(r.get("ticket_stake"), 0) if fixed else r["ticket_stake"]) for r in g)

    def pm(r):
        return alt(r.get("mid"), r.get("ask"))

    def who(r):
        return alt(r.get("athlete_id"), r.get("player"))

    tickets = []
    for g in tick:
        yes = [r for r in g if r.get("side") == "yes"]
        tickets.append({
            "tag": g[0]["ticket_tag"], "stake": g[0].get("ticket_stake"),
            "pts_legs": len(g), "yes": len(yes),
            "no": len([r for r in g if r.get("side") == "no"]),
            "floor_anchor": len([r for r in yes if r["class"] == "ANCHOR"]),
            "floor": len([r for r in yes if r["class"] in ("STRONG", "SOLID")]),
            "thin": len([r for r in yes if r["class"] == "THIN"]),
            "not_floor": len([r for r in yes if r["class"] == "NOT_FLOOR"]),
            "no_hist": len([r for r in g if r["class"] == "NO_HISTORY"]),
            "exp_miss_mid": jq_round(sum(1 - pm(r) for r in g) * 100) / 100,
            "p_all_mid": jq_round(_prod(pm(r) for r in g) * 1000) / 1000,
            "p_all_ask": jq_round(_prod(r["ask"] for r in g) * 1000) / 1000,
            "dup_player": len(g) - len(set(who(r) for r in g)),
        })
    exposure = []
    for g in _groups(rows, lambda r: r["ticker"] + ":" + r["side"]):
        a = g[0]
        usd = stake_sum(g)
        if fixed:
            share = (jq_round(usd / wave * 1000) / 10) if wave > 0 else None
        else:
            share = jq_round(usd / wave * 1000) / 10
        exposure.append({
            "leg": (a.get("player") or "") + " " + num_str(a["k"]) + "+ " + a["side"],
            "ask": a.get("ask"), "bid": a.get("bid"), "class": a["class"], "z": a.get("z_cushion"),
            "star": a.get("star_creator"), "band": a.get("sca_band"), "tickets": len(g),
            "usd": jq_round(usd * 100) / 100, "share": share,
        })
    exposure.sort(key=lambda e: 0 - e["usd"])                 # stable, like jq sort_by
    no_side = []
    for g in _groups([r for r in rows if r.get("side") == "no"], lambda r: r["ticker"]):
        a = g[0]
        p = a.get("pm20")
        no_side.append({
            "leg": (a.get("player") or "") + " NO " + num_str(a["k"]) + "+",
            "ask": a.get("ask"), "pm20": p, "ps20": a.get("ps20"), "star": a.get("star_creator"),
            "tickets": len(g),
            "gap": (jq_round((a["k"] - p) * 10) / 10) if (p is not None and p is not False) else None,
        })
    first = {}
    for r in rows:
        if r.get("side") == "yes":
            first.setdefault(r["ticker"], r)                  # unique_by(.ticker)
    uniq = [first[t] for t in sorted(first)]
    class_counts = [{"c": g[0]["class"], "n": len(g)} for g in _groups(uniq, lambda r: r["class"])]
    out = {"schema_version": SCHEMA_TICKET, "wave_stake_usd": jq_round(wave * 100) / 100}
    if fixed:
        out["untagged_rows"] = untagged
    out.update({"tickets": tickets, "exposure": exposure, "no_side": no_side,
                "class_counts": class_counts})
    return out


# ---------------------------------------------------------------- io helpers
def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


if __name__ == "__main__":
    import sys
    if len(sys.argv) != 4:
        sys.exit("usage: leg_rules_nba07.py POOL.json SHADOW.jsonl STATE.jsonl  (prints fixed-mode leg rows)")
    for row in classify_legs(read_json(sys.argv[1]), read_jsonl(sys.argv[2]),
                             read_jsonl(sys.argv[3]), fixed=True):
        print(json.dumps(row, separators=(",", ":")))
