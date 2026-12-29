"""CLA-322 receiver leg-selection rules (NFL-11: drops, contested targets, route role).

SHADOW / RESEARCH ONLY. Pure functions; no network, no database, no trading calls.
Rule set id: cla322.nfl11.legrules.v1

Inputs
  feed rows : CLA-227 shadow feed (schema cla227.nfl11.v1, row_type == "player")
  legs      : prewarm-pool legs or receipt legs (ticker, side, series, player, game_key, side_bid, side_ask, model_p)
  role table: as-of base rates by role tier x market x rung (build_role_table)
"""
import json
import re
from collections import defaultdict

RULESET = "cla322.nfl11.legrules.v1"
REC_SERIES = ("KXNFLREC", "KXNFLRECYDS", "KXNFLRECPROT", "KXNFLRECYDSPROT")
QB_PREFIX = "KXNFLPASS"
LOWREL_CUT = {"WR": -0.070, "TE": -0.048}   # prior-season 10th percentile of relative catch rate (CLA-227 thresholds_wf, season 2026 row)
MIN_WINDOW_GAMES = 4
MIN_WINDOW_TARGETS = 15
WIDE_QUOTE = 0.05
MAX_RECEIVERS_PER_OFFENCE = 2
MAX_TICKETS_PER_RECEIVER = 2          # proposal, variance policy
MAX_OFFENCE_SHARE_OF_WAVE = 0.50      # proposal, variance policy
SUFFIX = re.compile(r"\s+(jr\.?|sr\.?|ii|iii|iv|v)$", re.I)


def name_key(name):
    """lowercase letters only, generational suffix dropped: 'Marvin Harrison Jr.' -> 'marvinharrison'."""
    if not name:
        return ""
    return re.sub(r"[^a-z]", "", SUFFIX.sub("", name.strip()).lower())


def tier_of(snsh, tpg):
    """Role tier from as-of snap share (last 8 games) and targets per game (last 8 targeted games)."""
    if snsh is None or tpg is None:
        return "NO_ROLE_DATA"
    if snsh >= 0.80 and tpg >= 8:
        return "ELITE"
    if snsh >= 0.65 and tpg >= 6:
        return "CORE"
    if snsh >= 0.50 and tpg >= 4:
        return "FRINGE"
    return "PART"


def build_role_table(hist_rows):
    """hist_rows: CLA-227 stage_b_asof 'hist' rows (as-of twins in tw, same-game line in act).
    Returns {tier: {"n": int, "rec": sorted list, "recy": sorted list}} so any rung can be looked up.
    NOTE: the source table holds only player-games with at least one target, so rates are upper bounds."""
    out = defaultdict(lambda: {"n": 0, "rec": [], "recy": []})
    for r in hist_rows:
        tw, act = r.get("tw") or {}, r.get("act") or {}
        if r.get("pos") not in ("WR", "TE") or not tw.get("ok") or tw.get("snsh") is None or not tw.get("n"):
            continue
        if tw["n"] < MIN_WINDOW_GAMES or tw["T"] < MIN_WINDOW_TARGETS:
            continue
        t = tier_of(tw["snsh"], tw["T"] / tw["n"])
        out[t]["n"] += 1
        out[t]["rec"].append(act.get("rec", 0))
        out[t]["recy"].append(act.get("recy", 0))
    return {k: v for k, v in out.items()}


def p_role(table, tier, market, rung):
    """Share of the tier's player-games with stat >= rung. Returns (p, n) or (None, 0)."""
    cell = table.get(tier)
    if not cell or not cell["n"]:
        return None, 0
    vals = cell[market]
    return sum(1 for v in vals if v >= rung) / len(vals), len(vals)


def parse_leg(leg):
    """Normalise a pool/receipt leg. Returns dict or None when the leg is not an NFL receiving or passing prop."""
    tk = leg.get("ticker") or leg.get("market_ticker") or ""
    seg = tk.split("-")
    series = leg.get("series") or seg[0]
    if not series.startswith("KXNFL") or len(seg) < 4:
        return None
    fam = "rc" if series in REC_SERIES else ("qb" if series.startswith(QB_PREFIX) else None)
    if fam is None:
        return None
    market = "recy" if "RECYDS" in series else ("rec" if fam == "rc" else "pass")
    try:
        rung = float(seg[-1])
    except ValueError:
        rung = None
    bid, ask = leg.get("side_bid"), leg.get("side_ask")
    mid = (bid + ask) / 2 if (bid is not None and ask is not None) else None
    return {"ticker": tk, "series": series, "fam": fam, "market": market, "rung": rung, "side": (leg.get("side") or "yes").lower(),
            "prot": series.endswith("PROT"), "game_key": leg.get("game_key") or seg[1], "teams": (leg.get("game_key") or seg[1])[7:],
            "code": re.sub(r"\d+$", "", seg[2]), "player": leg.get("player") or (leg.get("yes_sub_title") or "").split(":")[0],
            "bid": bid, "ask": ask, "mid": mid, "width": (ask - bid) if mid is not None else None, "model_p": leg.get("model_p")}


def index_feed(feed_rows):
    """Index player rows by (kalshi_teams, name_key); also per-game kalshi team codes for resolving ticker player codes."""
    by, games = {}, {}
    k = {"JAX": "JAC", "LA": "LAR"}
    for r in feed_rows:
        if r.get("row_type") != "player":
            continue
        by[(r["kalshi_teams"], name_key(r["player_name"]))] = r
        tm, op = r["team"], r["opponent"]
        games.setdefault(r["kalshi_teams"], {})[k.get(tm, tm)] = tm
        games[r["kalshi_teams"]][k.get(op, op)] = op
    return by, games


def team_from_code(code, game_codes):
    """Resolve a ticker player code against the two known team codes of its game (longest match wins)."""
    hits = [c for c in game_codes if code.startswith(c)]
    return game_codes[max(hits, key=len)] if hits else None


def decide_leg(pl, feed_row, table, floor=0.90):
    """Apply K1-K7 to one parsed leg. Returns the shadow row (dict)."""
    out = {"ruleset": RULESET, "ticker": pl["ticker"], "series": pl["series"], "side": pl["side"], "market": pl["market"], "rung": pl["rung"],
           "player": pl["player"], "game_key": pl["game_key"], "prot": pl["prot"], "bid": pl["bid"], "ask": pl["ask"], "mid": pl["mid"],
           "model_p": pl["model_p"], "floor": floor, "tags": [], "reasons": []}
    if pl["fam"] != "rc":
        out.update({"decision": "OUT_OF_SCOPE", "tier": None, "p_role": None, "p_used": None})
        return out
    if pl["side"] == "no":
        out.update({"decision": "BLOCK", "tier": None, "p_role": None, "p_used": None})
        out["reasons"].append("K7_PLAYER_NO_CEILING_EXCLUDED_BY_STANDING_ORDER")
        return out
    if not pl["prot"]:
        out.update({"decision": "BLOCK", "tier": None, "p_role": None, "p_used": None})
        out["reasons"].append("K1_YES_PLAYER_PROP_NOT_PROT")
        return out
    if feed_row is None:
        out.update({"decision": "REVIEW", "tier": "NO_ROLE_DATA", "p_role": None, "p_used": None, "team": None})
        out["reasons"].append("NO_FEED_ROW_RB_OR_UNMATCHED")
        return out
    f = feed_row.get("features") or {}
    wg, wt = feed_row.get("window_games") or 0, feed_row.get("window_targets") or 0
    tpg = (wt / wg) if wg else None
    pos = feed_row.get("position")
    ok_window = bool(feed_row.get("asof_ok")) and wg >= MIN_WINDOW_GAMES and wt >= MIN_WINDOW_TARGETS
    tier = tier_of(f.get("snsh8"), tpg) if ok_window else "NO_ROLE_DATA"
    role = feed_row.get("role") or {}
    ch = feed_row.get("charted") or {}
    out.update({"team": feed_row.get("team"), "player_id": feed_row.get("player_id"), "position": pos, "tier": tier,
                "snsh8": f.get("snsh8"), "snmin4": f.get("snmin4"), "tpg8": None if tpg is None else round(tpg, 2), "adot8": f.get("adot8"),
                "crel8": f.get("crel8"), "croe8": f.get("croe8"), "depth_role": role.get("depth_role"), "snap_role": role.get("snap_role"),
                "charted_drop_rate_display_only": ch.get("drop_rate"), "charted_contested_targets_display_only": ch.get("contested_targets")})
    if feed_row.get("status") != "OK" or feed_row.get("roster_status") not in (None, "ACT"):
        out.update({"decision": "VETO", "p_role": None, "p_used": None})
        out["reasons"].append("STATUS_NOT_OK")
        return out
    if tier == "NO_ROLE_DATA":
        out.update({"decision": "REVIEW", "p_role": None, "p_used": None})
        out["reasons"].append("WINDOW_TOO_SHORT")
        return out
    pr, n = p_role(table, tier, pl["market"], pl["rung"])
    out["p_role"] = None if pr is None else round(pr, 4)
    out["p_role_n"] = n
    cands = [x for x in (pr, pl["mid"], pl["model_p"]) if x is not None]
    p_used = min(cands) if cands else None
    out["p_used"] = None if p_used is None else round(p_used, 4)
    if pl["model_p"] is None:
        out["tags"].append("NO_MODEL_P")
    if pl["width"] is not None and pl["width"] > WIDE_QUOTE + 1e-9:
        out["tags"].append("WIDE_QUOTE")
    if pl["ask"] is not None and 0.85 <= pl["ask"] < 0.955:
        out["tags"].append("PROT_BAND_85_95")
    if role.get("depth_role") == "deep":
        out["tags"].append("DEEP_ROLE")
    cut = LOWREL_CUT.get(pos)
    if cut is not None and f.get("crel8") is not None and f["crel8"] < cut:
        out["tags"].append("LOW_REL_CATCH")
    if f.get("snmin4") is not None and f["snmin4"] < 0.40:
        out["tags"].append("ROLE_UNSTABLE")
    if tier == "PART":
        out["decision"] = "VETO"
        out["reasons"].append("K2_PART_TIME_ROLE")
    elif p_used is None or p_used < floor:
        out["decision"] = "VETO"
        out["reasons"].append("K3_BELOW_FLOOR_p_used=%s" % out["p_used"])
    else:
        out["decision"] = "INCLUDE"
    # ordering key: higher is better. Role never promotes; it only breaks ties (1c handicap each on receptions floors).
    hc = 0.0
    if pl["market"] == "rec":
        hc += 0.01 if "DEEP_ROLE" in out["tags"] else 0.0
        hc += 0.01 if "LOW_REL_CATCH" in out["tags"] else 0.0
    out["order_p"] = None if p_used is None else round(p_used - hc, 4)
    return out


def tag_legs(legs, feed_rows, table, floor=0.90):
    by, games = index_feed(feed_rows)
    rows = []
    for leg in legs:
        pl = parse_leg(leg)
        if pl is None:
            continue
        fr = by.get((pl["teams"], name_key(pl["player"]))) if pl["fam"] == "rc" else None
        row = decide_leg(pl, fr, table, floor)
        if row.get("team") is None:
            row["team"] = team_from_code(pl["code"], games.get(pl["teams"], {}))
        row["fam"] = pl["fam"]
        rows.append(row)
    return rows


def validate_ticket(rows):
    """K8 structure checks on one ticket's tagged rows. Returns list of violation strings."""
    v = []
    per_player, per_off, qb_off = defaultdict(list), defaultdict(set), set()
    for r in rows:
        if r["fam"] == "rc" and r["side"] == "yes":
            per_player[(r["game_key"], name_key(r["player"]))].append(r["ticker"])
            if r.get("team"):
                per_off[(r["game_key"], r["team"])].add(name_key(r["player"]))
        elif r["fam"] == "qb" and r["side"] == "yes" and r.get("team"):
            qb_off.add((r["game_key"], r["team"]))
        if r["decision"] in ("VETO", "BLOCK"):
            v.append("LEG_%s:%s:%s" % (r["decision"], r["ticker"], ",".join(r["reasons"])))
    for k, t in per_player.items():
        if len(t) > 1:
            v.append("K8A_SAME_RECEIVER_%d_LEGS:%s" % (len(t), k[1]))
    for k, s in per_off.items():
        if len(s) > MAX_RECEIVERS_PER_OFFENCE:
            v.append("K8B_%d_RECEIVERS_ONE_OFFENCE:%s" % (len(s), k[1]))
        if k in qb_off:
            v.append("K8C_QB_FLOOR_WITH_OWN_RECEIVER:%s" % k[1])
    return v


def wave_exposure(tickets):
    """tickets: list of {"id", "stake", "rows"}. Dollars per receiver and per offence, with cap flags (proposal K9)."""
    total = sum(t["stake"] for t in tickets)
    rec, off = defaultdict(lambda: [0, 0.0]), defaultdict(lambda: [0, 0.0])
    for t in tickets:
        seen_p, seen_o = set(), set()
        for r in t["rows"]:
            if r["fam"] != "rc":
                continue
            seen_p.add((r["game_key"], r["player"]))
            if r.get("team"):
                seen_o.add((r["game_key"], r["team"]))
        for k in seen_p:
            rec[k][0] += 1
            rec[k][1] += t["stake"]
        for k in seen_o:
            off[k][0] += 1
            off[k][1] += t["stake"]
    return {"wave_dollars": round(total, 2), "tickets": len(tickets),
            "receivers": sorted(({"player": k[1], "game_key": k[0], "tickets": v[0], "dollars": round(v[1], 2),
                                  "over_cap": v[0] > MAX_TICKETS_PER_RECEIVER} for k, v in rec.items()), key=lambda x: -x["dollars"]),
            "offences": sorted(({"team": k[1], "game_key": k[0], "tickets": v[0], "dollars": round(v[1], 2),
                                 "share": round(v[1] / total, 3) if total else None,
                                 "over_cap": bool(total) and v[1] / total > MAX_OFFENCE_SHARE_OF_WAVE} for k, v in off.items()), key=lambda x: -x["dollars"])}


def pick_receivers(rows, used_counts=None, max_legs=4):
    """Greedy ticket picker for receiver floors: best order_p first, one leg per receiver, K8B cap, K9 ticket cap.
    A capped receiver is skipped (switch player); a tighter rung is never substituted."""
    used_counts = used_counts or {}
    chosen, players, per_off = [], set(), defaultdict(int)
    for r in sorted((x for x in rows if x["decision"] == "INCLUDE"), key=lambda x: (-x["order_p"], x["ticker"])):
        pk = (r["game_key"], name_key(r["player"]))
        ok = (r["game_key"], r.get("team"))
        if pk in players or per_off[ok] >= MAX_RECEIVERS_PER_OFFENCE or used_counts.get(pk, 0) >= MAX_TICKETS_PER_RECEIVER:
            continue
        chosen.append(r)
        players.add(pk)
        per_off[ok] += 1
        if len(chosen) >= max_legs:
            break
    return chosen


def load_jsonl(path):
    return [json.loads(l) for l in open(path) if l.strip()]
