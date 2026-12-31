#!/usr/bin/env python3
"""CLA-943 stage 1: pricing-only ticket and leg panels from combo_fill rows.

Reads ONLY `event == "combo_fill"` rows of data/real_kalshi_combos.jsonl and ONLY
placement-time fields (asks, bids, fill price, stake, payout, tags, clocks).
Settlement / regrade / leg_grades rows are never parsed, so no result for a
Dec 27+ game is opened. Outputs: tk943.jsonl (one row per fill), lg943.jsonl
(one row per fill-leg slot).
"""
import json, math, re, sys, os, datetime

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research/claude_architect/reports/CLA-943_scripts")
CORE = {"NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB", "CBB", "CFB", "NCAAM"}
TK884 = os.path.join(ROOT, "research/claude_architect/reports/CLA-884_scripts/tk.jsonl")


def fnum(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except Exception:
        return None


def sport_of(leg):
    s = (leg.get("sport") or leg.get("league") or "").upper()
    ser = (leg.get("series") or (leg.get("ticker") or "").split("-")[0]).upper()
    if ser.startswith("KXNCAAMB") or ser.startswith("KXNCAAB") or s in ("CBB", "NCAAM", "NCAAB"):
        return "NCAAB"
    if ser.startswith("KXNCAAF") or s in ("CFB", "NCAAF"):
        return "NCAAF"
    for k in ("NBA", "NFL", "NHL", "MLB"):
        if ser.startswith("KX" + k) or s == k:
            return k
    return s or "OTHER"


def cls_of(leg):
    ser = (leg.get("series") or (leg.get("ticker") or "").split("-")[0]).upper()
    side = (leg.get("side") or "yes").lower()
    if ser.endswith("PROT"):
        return "prot_yes" if side == "yes" else "prot_no"
    if "TEAMTOTAL" in ser:
        return "team_total"
    if "TOTAL" in ser:
        return "game_total"
    if "SPREAD" in ser or "WINMARGIN" in ser:
        return "spread"
    if ser.endswith("GAME") or ser.endswith("1H") or ser.endswith("1Q") or "RACE" in ser:
        return "moneyline"
    return "prop_yes" if side == "yes" else "prop_no"


def game_of(leg):
    g = leg.get("game")
    if g:
        return g
    t = leg.get("event_ticker") or leg.get("ticker") or ""
    parts = t.split("-")
    return parts[1] if len(parts) > 1 else t


def tok_of(leg):
    m = re.search(r"-(\d{2}[A-Z]{3}\d{2})", leg.get("ticker") or leg.get("market_ticker") or "")
    return m.group(1) if m else None


def fill_price(r):
    num = den = 0.0
    for f in (r.get("fills") or []):
        if not isinstance(f, dict):
            continue
        c, p = fnum(f.get("count_fp")), fnum(f.get("yes_price_dollars"))
        if c and p:
            num += c * p
            den += c
    if den > 0:
        return num / den, "fills"
    o = r.get("order") or {}
    p = fnum(o.get("yes_price_dollars")) if isinstance(o, dict) else None
    if p:
        return p, "order"
    p = fnum(r.get("yes_price"))
    if p:
        return p, "yes_price"
    return None, None


live884 = {}
if os.path.exists(TK884):
    for line in open(TK884):
        t = json.loads(line)
        live884.setdefault(t.get("tag"), []).append(t)

tk_out = open(os.path.join(OUT, "tk943.jsonl"), "w")
lg_out = open(os.path.join(OUT, "lg943.jsonl"), "w")
n_rows = n_kept = 0
with open(os.path.join(ROOT, "data/real_kalshi_combos.jsonl")) as f:
    for line in f:
        if '"combo_fill"' not in line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("event") != "combo_fill":
            continue
        n_rows += 1
        legs = r.get("legs")
        if not isinstance(legs, list) or not legs or not isinstance(legs[0], dict):
            continue
        ts = str(r.get("ts_pt") or "")
        day = ts[:10] if ts[:4] == "2026" else str(r.get("slate_date") or "")[:10]
        try:
            tse = int(datetime.datetime.fromisoformat(ts).timestamp())
        except Exception:
            tse = None
        P, psrc = fill_price(r)
        asks, L = [], []
        for lg in legs:
            a = fnum(lg.get("side_ask")) if lg.get("side_ask") is not None else fnum(lg.get("ask"))
            b = fnum(lg.get("side_bid")) if lg.get("side_bid") is not None else fnum(lg.get("bid"))
            asks.append(a)
            L.append({"t": lg.get("ticker") or lg.get("market_ticker"), "s": (lg.get("side") or "yes").lower(),
                      "a": a, "b": b, "sp": sport_of(lg), "cls": cls_of(lg), "g": game_of(lg), "tok": tok_of(lg),
                      "ph": lg.get("phase"), "pl": lg.get("player")})
        n = len(L)
        priced = [a for a in asks if a is not None and 0.0 < a <= 1.0]
        A = math.exp(sum(math.log(a) for a in priced)) if len(priced) == n else None
        games = {}
        for l in L:
            games[l["g"]] = games.get(l["g"], 0) + 1
        ng = len(games)
        stake = fnum(r.get("all_in")) or fnum(r.get("allin")) or fnum(r.get("stake"))
        payout = fnum(r.get("payout")) or fnum(r.get("contracts"))
        tag = r.get("tag") or r.get("ticket") or ""
        m = re.search(r"(?<![0-9])(\d{2,5})X", str(tag).upper()) or re.search(r"(?<![0-9])(\d{2,5})X", str(r.get("ticket") or "").upper())
        rung = float(m.group(1)) if m else None
        # in-play count from CLA-884 ticket table (nearest clock within 120 s), else leg phase
        live = None
        cands = live884.get(r.get("tag")) or []
        if cands and tse is not None:
            c = min(cands, key=lambda t: abs((t.get("tse") or 0) - tse))
            if abs((c.get("tse") or 0) - tse) <= 120:
                live = c.get("live")
        if live is None:
            ph = [str(l["ph"]).lower() for l in L if l["ph"] is not None]
            if ph:
                live = sum(1 for p in ph if p in ("live", "in_game", "ingame", "in-play", "inplay"))
        row = {"day": day, "tse": tse, "tag": tag, "n": n, "ng": ng, "A": A, "P": P, "psrc": psrc,
               "stake": stake, "payout": payout, "fee": fnum(r.get("fee")), "rung": rung,
               "target_multiple": fnum(r.get("target_multiple")), "live": live,
               "core": all(l["sp"] in ("NBA", "NFL", "NHL", "NCAAB", "NCAAF", "MLB") for l in L),
               "sports": sorted({l["sp"] for l in L}), "maxk": max(games.values()),
               "n985": sum(1 for a in priced if a >= 0.985), "n97": sum(1 for a in priced if a >= 0.97),
               "pp": r.get("protected_picks"), "coll": r.get("collection"),
               "maker": ((r.get("chosen_quote") or {}).get("rfq_creator_id") if isinstance(r.get("chosen_quote"), dict) else None),
               "quotes_seen": r.get("quotes_seen") if not isinstance(r.get("quotes_seen"), (list, dict)) else len(r.get("quotes_seen")),
               "requote_improved": r.get("requote_improved"), "requote_rounds": r.get("requote_rounds")}
        tk_out.write(json.dumps(row) + "\n")
        n_kept += 1
        rank = {}
        for l in sorted(L, key=lambda x: (-(x["a"] or 0), str(x["t"]))):
            rank[l["g"]] = rank.get(l["g"], 0) + 1
            l2 = dict(l)
            l2.update({"day": day, "tse": tse, "tag": tag, "n": n, "kg": games[l["g"]], "rg": rank[l["g"]]})
            lg_out.write(json.dumps(l2) + "\n")
tk_out.close()
lg_out.close()
print("combo_fill rows", n_rows, "kept with legs", n_kept)
