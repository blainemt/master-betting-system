#!/usr/bin/env python3
"""CLA-797 as-of live block, shadow schema cla797.asof_live.v2 / cla797.asof_ticket.v2.

Python 3 port of asof_live_v2.jq (the executed reference, same folder).
NOT EXECUTED: python3 needed approval in the CLA-797 runner, so this file was
written and desk-checked against the jq but never run. Parity is asserted by
test_cla797_asof_live_v2.py against fixtures797_out.jsonl (the jq output).

Research / shadow only. Every row carries action = "NONE". No orders, no RFQs,
no network, no database. Reads JSON/JSONL files given on the command line:

    python3 cla797_asof_live_v2.py sched689.jsonl ev689c.jsonl overrides797.jsonl \
        cf797_raw.jsonl /path/to/receipt.json > shadow.jsonl

Input rows are dispatched exactly like the jq reduce, in this order of tests:
  has "gtok"  -> start override   {gtok, start_utc}
  has "tms"   -> ESPN NBA schedule {g, tip, tms:[espn codes]}
  has "tseen" -> ESPN injury transition {id, nm, t, to, d, tseen, g, tip, fpm, pmn}
  has "legs"  -> ticket (receipt, combo_fill row, or pre-bet candidate with submit_utc)
Anything else is ignored.
"""
import calendar
import json
import math
import re
import sys
import time
from datetime import datetime, timezone

SCHEMA_LEG = "cla797.asof_live.v2"
SCHEMA_TICKET = "cla797.asof_ticket.v2"
TEAM_MAP = {"UTAH": "UTA", "GS": "GSW", "NY": "NYK", "SA": "SAS", "NO": "NOP", "WSH": "WAS"}
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
NON_PLAYER_SERIES = re.compile(r"GAME$|SPREAD$|TOTAL$|1H|2H|1Q|WINNER")
PLAYER_SEGMENT = re.compile(r"^[A-Z]{2,4}[A-Z]+[0-9]+$")
OFFSET_TAIL = re.compile(r"[-+][0-9][0-9]:[0-9][0-9]$")
FRACTION = re.compile(r"\.[0-9]+")
TRAILING_NUM = re.compile(r"[0-9]+$")


# ---------------------------------------------------------------- jq helpers
def alt(*vals):
    """jq `a // b // c`: first value that is neither null nor false, else the last."""
    for v in vals[:-1]:
        if v is not None and v is not False:
            return v
    return vals[-1]


def jround(x):
    """jq round = C round(): half away from zero. Returns int."""
    if x >= 0:
        return int(math.floor(x + 0.5))
    return -int(math.floor(-x + 0.5))


def r4n(x):
    return None if x is None else jround(x * 10000) / 10000


def jq_split(s, sep):
    """jq split on a non-empty separator: "" -> []."""
    return [] if s == "" else s.split(sep)


def idx(lst, i):
    """jq .[i] on an array: out of range -> null."""
    return lst[i] if 0 <= i < len(lst) else None


def tostring(v):
    return v if isinstance(v, str) else json.dumps(v, separators=(",", ":"), ensure_ascii=False)


def ascii_upcase(s):
    return "".join(chr(ord(ch) - 32) if "a" <= ch <= "z" else ch for ch in s)


def dget(obj, key):
    """jq `.key?` on any value: object -> value or null; null -> null; other -> null (error suppressed)."""
    return obj.get(key) if isinstance(obj, dict) else None


def fromdateiso8601(s):
    # jq parses exactly %Y-%m-%dT%H:%M:%SZ; a malformed string raises (jq aborts the run too).
    return calendar.timegm(time.strptime(s, "%Y-%m-%dT%H:%M:%SZ"))


def pt_token(epoch):
    """jq (epoch - 28800) | strftime("%y%b%d") | ascii_upcase, e.g. 26DEC19."""
    d = datetime.fromtimestamp(epoch - 28800, tz=timezone.utc)
    return "%02d%s%02d" % (d.year % 100, MONTHS[d.month - 1], d.day)


# ---------------------------------------------------------------- jq defs
def parse_ts(v):
    """def ts: ISO with Z or +/-HH:MM offset -> epoch seconds (fraction dropped); else null."""
    if v is None or not isinstance(v, str):
        return None
    if v.endswith("Z"):
        return fromdateiso8601(FRACTION.sub("", v, count=1)[0:19] + "Z")
    if OFFSET_TAIL.search(v):
        z = v[len(v) - 6:]
        off = int(z[1:3]) * 3600 + int(z[4:6]) * 60
        base = fromdateiso8601(FRACTION.sub("", v, count=1)[0:19] + "Z")
        return base + (off if z[0:1] == "-" else (0 - off))
    return None


def _hx(s):
    acc = 0
    for ch in s:
        c = ord(ch)
        d = c - 87 if c >= 97 else (c - 55 if c >= 65 else c - 48)
        acc = acc * 16 + d
    return acc


def uuid7_epoch(v):
    """def u7: UUIDv7 -> Unix seconds from the first 48 bits; null unless the version nibble is 7."""
    if v is None or not isinstance(v, str):
        return None
    h = v.replace("-", "")
    if len(h) >= 13 and h[12:13] == "7":
        return math.floor(_hx(h[0:12]) / 1000)
    return None


def team(code):
    return alt(TEAM_MAP.get(code) if isinstance(code, str) else None, code)


def name_code(nm):
    """def code: first initial + remaining words joined, letters A-Z only."""
    parts = [w for w in ascii_upcase(nm).split(" ") if len(w) > 0]
    if len(parts) >= 2:
        s = parts[0][0:1] + "".join(parts[1:])
    else:
        s = alt(idx(parts, 0), "")
    return re.sub(r"[^A-Z]", "", s)


def sport_of_series(s):
    if s.startswith("KXNBA"):
        return "nba"
    if s.startswith("KXNFL"):
        return "nfl"
    if s.startswith("KXNHL"):
        return "nhl"
    if s.startswith("KXMLB"):
        return "mlb"
    if re.search("NCAAF", s):
        return "ncaaf"
    if re.search("NCAAMB|NCAAB|NCAAWB", s):
        return "ncaab"
    return "other"


def inj_limit(lead):
    if lead <= 30:
        return 5
    if lead <= 150:
        return 10
    return 60


def ppf(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, list):
        return len(v) > 0
    if isinstance(v, (int, float)):
        return v > 0
    return None


# ---------------------------------------------------------------- state
def build_state(rows):
    st = {"S": {}, "E": [], "T": [], "O": {}}
    for r in rows:
        if "gtok" in r:
            st["O"][r["gtok"]] = parse_ts(r.get("start_utc"))
        elif "tms" in r:
            key = pt_token(r["tip"]) + "".join(sorted(team(t) for t in r["tms"]))
            st["S"][key] = r["tip"]
        elif "tseen" in r:
            m = max(alt(r.get("fpm"), 0), alt(r.get("pmn"), 0))
            if r.get("g") is not None and r.get("d") is not None and r.get("to") == "Out" and m >= 20:
                st["E"].append({
                    "t": team(r.get("t")),
                    "d": r["d"],
                    "ts": r["tseen"],
                    "pc": name_code(r["nm"]),
                    "gk": pt_token(alt(r.get("tip"), 0)),
                })
        elif "legs" in r:
            st["T"].append(r)
    return st


def _ticket_clock(t):
    order = t.get("order")
    fills = t.get("fills")
    f0 = idx(fills, 0) if isinstance(fills, list) else None
    cands = [
        (parse_ts(alt(dget(order, "created_time"), None)), "order.created_time"),
        (parse_ts(alt(dget(f0, "created_time"), None)), "fills0.created_time"),
        (uuid7_epoch(alt(t.get("order_id"), dget(order, "order_id"), None)), "order_id.uuid7"),
        (parse_ts(alt(t.get("submit_utc"), None)), "submit_utc"),
        (parse_ts(alt(t.get("ts_pt"), None)), "ts_pt"),
        (parse_ts(alt(t.get("logged_at_pt"), None)), "logged_at_pt"),
    ]
    for v, src in cands:
        if v is not None:
            return v, src
    return None, "none"


def _leg_ticker(leg):
    return tostring(alt(leg.get("ticker"), leg.get("market_ticker"), "X-X"))


def _leg_start(leg):
    return parse_ts(alt(leg.get("tip"), leg.get("start_time"), leg.get("start_utc"), None))


def evaluate_ticket(t, state):
    p0, psrc = _ticket_clock(t)
    mode = "live" if t.get("live") is True else "pregame"
    c = alt(t.get("ticker"), t.get("market_ticker"), None)
    tag = alt(t.get("tag"), None)
    ppv = ppf(t.get("protected_picks"))
    legs = t.get("legs") or []
    if not isinstance(legs, list):
        legs = []

    gf = {}
    for leg in legs:
        g = alt(idx(jq_split(_leg_ticker(leg), "-"), 1), "")
        s = _leg_start(leg)
        if s is not None:
            gf[g] = min(s, alt(gf.get(g), s))

    rows = []
    for leg in legs:
        tk = _leg_ticker(leg)
        p = jq_split(tk, "-")
        ser = idx(p, 0)
        sp = sport_of_series(ser)
        sd = alt(leg.get("side"), "yes")
        prot = ser.endswith("PROT")
        seg2 = alt(idx(p, 2), "")
        isp = (not NON_PLAYER_SERIES.search(ser)) and bool(PLAYER_SEGMENT.search(seg2))
        g = alt(idx(p, 1), "")
        ss = None
        if sp == "nba" and len(g) == 13:
            ss = alt(state["S"].get(g[0:7] + "".join(sorted([g[7:10], g[10:13]]))), None)
        ls = _leg_start(leg)
        ov = alt(state["O"].get(g), None)
        sc = [v for v in (ls, ov, ss, gf.get(g)) if v is not None]
        stt = min(sc) if sc else None
        if ls is not None:
            ssrc = "leg"
        elif ov is not None:
            ssrc = "override"
        elif ss is not None:
            ssrc = "espn_sched"
        elif gf.get(g) is not None:
            ssrc = "game_fill"
        else:
            ssrc = "none"
        lead = math.floor((stt - p0) / 60) if (stt is not None and p0 is not None) else None

        b = alt(leg.get("side_bid"), leg.get("bid"), leg.get("no_bid") if sd == "no" else leg.get("yes_bid"), None)
        a = alt(leg.get("side_ask"), leg.get("ask"), leg.get("no_ask") if sd == "no" else leg.get("yes_ask"), None)
        two = (b is not None) and (a is not None) and (b > 0) and ((a - b) <= 0.0801)
        mid = ((a + b) / 2) if two else None

        g0 = []
        if sp == "other":
            g0.append("SPORT_NOT_CORE6")
        if sp == "ncaab":
            g0.append("NCAAB_EXCLUDED")
        if prot and sd == "yes" and (a is None or a < 0.96):
            g0.append("PROT_YES_UNDER_96C")
        if isp and sd == "yes" and not prot:
            g0.append("YES_PROP_WITHOUT_PROT")

        if stt is None:
            g1 = "BLOCK_START_UNKNOWN"
        elif lead is None:
            g1 = "BLOCK_NO_CLOCK"
        elif lead < 0 and mode == "pregame":
            g1 = "BLOCK_IN_PLAY_ON_PREGAME"
        elif lead < 0 and (lead + 20) >= 0:
            g1 = "BLOCK_FIRST20_LIVE"
        else:
            g1 = "PASS"

        if two:
            g2 = "REQUOTE_OVER_MID" if (a - mid) >= 0.0299 else "PASS"
        else:
            g2 = "NO_TWO_SIDED"
        if prot and a is not None and a >= 0.96:
            pl = a
        elif two:
            pl = mid
        else:
            pl = None

        fu = parse_ts(alt(dget(leg.get("injury_check"), "fetched_utc"), None))
        if not isp:
            g3 = "NA"
        elif fu is not None and p0 is not None:
            g3 = "FRESH" if ((p0 - fu) / 60) <= inj_limit(alt(lead, 0)) else "REFETCH"
        elif alt(leg.get("injury_status"), None) is not None:
            g3 = "STATUS_NO_CLOCK"
        else:
            g3 = "NO_RECORD"

        ne = []
        if isp and sp == "nba" and p0 is not None:
            tmm = seg2[0:3]
            pc = TRAILING_NUM.sub("", seg2, count=1)[3:]
            ne = [e for e in state["E"]
                  if e["gk"] == g[0:7] and e["t"] == tmm and e["pc"] != pc
                  and e["d"] <= p0 and e["d"] > (p0 - 21600)]
        lag = math.floor((p0 - max(e["d"] for e in ne)) / 60) if ne else None
        if sd == "no" and lag is not None and lag < 20:
            g3b = "HOLD_NEWS_LAG"
        elif sd == "yes" and lag is not None:
            g3b = "INFO_YES"
        elif isp and sp == "nba":
            g3b = "PASS"
        else:
            g3b = "NA"
        s767 = sd == "no" and len([e for e in ne if e["d"] <= (p0 - 1200) and e["ts"] > p0]) > 0

        bk = alt(leg.get("book_check"), None)
        g4 = "NOT_EVALUATED"
        if bk is not None:
            dv = alt(bk.get("devig_p"), [])
            pe = alt(bk.get("poll_epoch"), [0, 0])
            if len(dv) >= 2 and (idx(pe, 1) - idx(pe, 0)) >= 300:  # a 1-element poll_epoch raises, as in jq
                mv = 100 * (dv[1] - dv[0])
                km = alt(bk.get("kalshi_mid_move_c"), 0)
                km = (0 - km) if km < 0 else km
                g4 = "REQUOTE_BOOK_MOVE" if (mv <= -2 and km < 1) else "PASS"

        if len(g0) > 0 or g1.startswith("BLOCK"):
            fin = "BLOCK"
        elif g3b == "HOLD_NEWS_LAG":
            fin = "HOLD"
        elif g2 != "PASS" or g4 == "REQUOTE_BOOK_MOVE":
            fin = "REQUOTE"
        elif g3 in ("NO_RECORD", "REFETCH"):
            fin = "REFETCH"
        else:
            fin = "PASS"

        if lead is None:
            phase = "UNKNOWN"
        elif lead >= 0:
            phase = "PREGAME"
        elif (lead + 20) >= 0:
            phase = "INPLAY_FIRST20"
        else:
            phase = "INPLAY"

        rows.append({
            "schema": SCHEMA_LEG,
            "leg_key": tk + "|" + sd,
            "c": c,
            "tag": tag,
            "sport": sp,
            "series": ser,
            "side": sd,
            "is_prot": prot,
            "is_player": isp,
            "player_key": (g + "-" + TRAILING_NUM.sub("", seg2, count=1)) if isp else None,
            "game": g,
            "placed_utc": p0,
            "placed_source": psrc,
            "start_utc": stt,
            "start_source": ssrc,
            "lead_min": lead,
            "ticket_mode": mode,
            "phase": phase,
            "g0": g0,
            "g1": g1,
            "bid": b,
            "ask": a,
            "mid": r4n(mid),
            "width_c": jround((a - b) * 100) if (b is not None and a is not None) else None,
            "over_mid_c": jround((a - mid) * 100) if mid is not None else None,
            "g2": g2,
            "p_leg": r4n(pl),
            "p_anchor": "ASK_PROT96" if (prot and a is not None and a >= 0.96) else ("MID" if two else "NONE"),
            "inj_status": alt(leg.get("injury_status"), None),
            "g3": g3,
            "tm_out_lag_min": lag,
            "g3b": g3b,
            "s767_1": s767,
            "g4": g4,
            "g_final": fin,
            "replace_rule": "SWITCH_PLAYER_NEVER_TIGHTER_RUNG" if (fin != "PASS" and isp) else None,
            "action": "NONE",
        })

    players = [r for r in rows if r["is_player"]]

    def n_final(v):
        return len([r for r in rows if r["g_final"] == v])

    if rows and all(r["p_leg"] is not None for r in rows):
        prod = 1
        for r in rows:
            prod = prod * r["p_leg"]
        p_ticket = jround(prod * 10000) / 10000
    else:
        p_ticket = None
    finals = [r["g_final"] for r in rows]
    if "BLOCK" in finals:
        verdict = "BLOCK"
    elif "HOLD" in finals:
        verdict = "HOLD"
    elif "REQUOTE" in finals:
        verdict = "REQUOTE"
    elif "REFETCH" in finals:
        verdict = "REFETCH"
    else:
        verdict = "PASS"

    ticket = {
        "schema": SCHEMA_TICKET,
        "c": c,
        "tag": tag,
        "placed_utc": p0,
        "placed_source": psrc,
        "ticket_mode": mode,
        "protected_picks": ppv,
        "pp_flag": "PROTECTED_PICKS_OFF" if ppv is False else None,
        "n_legs": len(rows),
        "n_block": n_final("BLOCK"),
        "n_hold": n_final("HOLD"),
        "n_requote": n_final("REQUOTE"),
        "n_refetch": n_final("REFETCH"),
        "n_pass": n_final("PASS"),
        "n_inplay": len([r for r in rows if r["phase"] in ("INPLAY", "INPLAY_FIRST20")]),
        "n_first20": len([r for r in rows if r["phase"] == "INPLAY_FIRST20"]),
        "n_start_unknown": len([r for r in rows if r["start_source"] == "none"]),
        "inj_no_record_share": (jround(len([r for r in players if r["g3"] == "NO_RECORD"]) / len(players) * 1000) / 1000) if players else None,
        "n_s767_1": len([r for r in rows if r["s767_1"]]),
        "p_ticket_pleg": p_ticket,
        "ticket_verdict": verdict,
        "action": "NONE",
    }
    return rows + [ticket]


def run(rows):
    state = build_state(rows)
    out = []
    for t in state["T"]:
        out.extend(evaluate_ticket(t, state))
    return out


# ---------------------------------------------------------------- I/O
def read_json_stream(text):
    """Accept JSONL, one JSON document, or concatenated pretty-printed documents (like `cat a.json b.json | jq`)."""
    dec = json.JSONDecoder()
    i, n, docs = 0, len(text), []
    while True:
        while i < n and text[i] in " \t\r\n":
            i += 1
        if i >= n:
            break
        obj, i = dec.raw_decode(text, i)
        docs.append(obj)
    return docs


def load_rows(paths):
    rows = []
    for path in paths:
        with open(path, "r", encoding="utf-8") as fh:
            rows.extend(read_json_stream(fh.read()))
    return rows


def dumps(row):
    return json.dumps(row, separators=(",", ":"), ensure_ascii=False)


def main(argv=None):
    paths = list(sys.argv[1:] if argv is None else argv)
    if not paths:
        sys.stderr.write("usage: cla797_asof_live_v2.py FILE [FILE ...]\n")
        return 2
    for row in run(load_rows(paths)):
        sys.stdout.write(dumps(row) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
