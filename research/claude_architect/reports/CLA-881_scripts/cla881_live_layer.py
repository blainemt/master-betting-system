#!/usr/bin/env python3
"""CLA-881 live layer v3 (schema cla881.live_layer.v3). Research prototype, NOT EXECUTED.

Line-for-line port of live_layer_v3.jq (which did run: 30/30 fixtures). Pure function, no
network, no database, no order. Reads JSONL rows on stdin, writes shadow rows on stdout.

  python3 cla881_live_layer.py [--cfg V|P|R] < rows.jsonl > shadow.jsonl
  python3 cla881_live_layer.py --selftest fixtures881.jsonl
"""
import json
import re
import sys

CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}

CFG_R = dict(prot=dict(lo=96, hi=99, minbid=30, maxw=100, midlo=None),
             oth=dict(lo=0, hi=99, minbid=1, maxw=8, midlo=90),
             ncaab=False, occ="shift", min_lead=0, evid=False, veto=r"^(out|doubtful)",
             injsports=["nba", "nfl", "nhl", "mlb"], injmax=900, hold_max=300)
CFG_P = dict(prot=dict(lo=87, hi=95, minbid=1, maxw=4, midlo=None),
             oth=dict(lo=87, hi=95, minbid=1, maxw=4, midlo=None),
             ncaab=True, occ="block", min_lead=480, evid=True,
             veto=r"out|doubtful|questionable|day-to-day|gtd|injured reserve|suspended",
             injsports=["nba"], injmax=21600, hold_max=300)
CFG_V = dict(CFG_P, injmax=900)
CFGS = {"R": CFG_R, "P": CFG_P, "V": CFG_V}


def _hold(r, c, reason):
    hs = r.get("hold_started")
    if hs is not None and (r["now"] - hs) > c["hold_max"]:
        return "DROP_STALE", reason
    return "HOLD_REFRESH", reason


def lay(r, c):
    trusted = [r.get(k) for k in ("tip_espn", "tip_oddsapi", "tip_sched")]
    trusted = [t for t in trusted if t is not None and t > 0]
    occ = r.get("tip_occ")
    if trusted:
        tip, src = min(trusted), "trusted_min"
    elif occ is not None and occ > 0:
        tip, src = occ - 10800, "occ_minus_3h"
    else:
        tip, src = None, None
    isp = r.get("fam") == "PROT"
    b = c["prot"] if isp else c["oth"]
    now, ac, bc = r["now"], r.get("ac"), r.get("bc")
    sport = r.get("sport")
    pm, p60 = r.get("pool_mid_now"), r.get("pool_mid_60")
    sm = None if pm is None or p60 is None else round((pm - p60) * 200) / 2
    snap = r.get("inj_snap_ts")
    ia = None if snap is None else now - snap
    status = r.get("own_status") or ""
    ab, bb, asub = r.get("ask_build"), r.get("bid_build"), r.get("ask_submit")
    news = r.get("inj_news_ts")

    if sport not in CORE6:
        d = ("BLOCK_RULE_SPORT", None)
    elif sport == "ncaab" and not c["ncaab"]:
        d = ("BLOCK_RULE_NCAAB", None)
    elif r.get("ph") == "live":
        d = ("BLOCK_INPLAY", "PHASE_LIVE")
    elif tip is None:
        d = ("BLOCK_INPLAY", "TIP_SOURCE_MISSING")
    elif now >= tip:
        d = ("BLOCK_INPLAY", "STARTED")
    elif src == "occ_minus_3h" and c["occ"] == "block":
        d = ("BLOCK_START_UNVERIFIED", None)
    elif c["min_lead"] > (tip - now):
        d = ("BLOCK_INPLAY", "IMMINENT")
    elif r.get("quote_ts") is None or (now - r["quote_ts"]) > 60:
        d = _hold(r, c, "QUOTE_STALE")
    elif ac is None or bc is None:
        d = ("DROP_BAND", "NO_QUOTE")
    elif isp and r.get("pr") is not True:
        d = ("DROP_BAND", "UNPROTECTED")
    elif b["lo"] > ac:
        d = ("DROP_BAND", "BELOW")
    elif ac > b["hi"]:
        d = ("DROP_BAND", "ABOVE")
    elif b["minbid"] > bc:
        d = ("DROP_BAND", "BID")
    elif (ac - bc) > b["maxw"]:
        inside_at_build = (bb is not None and ab is not None
                           and b["maxw"] >= round((ab - bb) * 100))
        if inside_at_build and (r.get("requote_n") or 0) < 1:
            d = ("HOLD_REQUOTE", "WIDTH_FLICKER")
        else:
            d = ("DROP_BAND", "WIDTH")
    elif b.get("midlo") is not None and b["midlo"] > (ac + bc) / 2:
        d = ("DROP_BAND", "MID_FLOOR")
    elif c["evid"] and isp and sport == "nfl":
        d = ("DROP_EVIDENCE", "NFL_PROP_BLOCKED")
    elif c["evid"] and isp and r.get("has_model") is not True:
        d = ("DROP_EVIDENCE", "NO_MODEL")
    elif c["evid"] and not isp and r.get("has_sharp") is not True:
        d = ("DROP_EVIDENCE", "NO_SHARP")
    elif ab is not None and abs(asub - ab) > 0.0101:
        d = ("DROP_REPRICE_LOOP", None) if (r.get("reprice_n") or 0) >= 2 else ("REPRICE", "ASK_MOVED")
    elif re.search(c["veto"], status, re.I):
        d = ("BLOCK_OWN_STATUS", None)
    elif news is not None and (snap is None or news > snap):
        d = ("BLOCK_NEWS_AFTER_FETCH", None)
    elif isp and sport in c["injsports"] and (ia is None or ia > c["injmax"]):
        d = _hold(r, c, "INJURY_STAMP_MISSING" if ia is None else "INJURY_STAMP_OLD")
    else:
        d = ("KEEP", None)

    flags = []
    if src == "occ_minus_3h":
        flags.append("START_UNVERIFIED")
    if sm is None:
        flags.append("STEAM_BLIND")
    elif sm <= -3:
        flags.append("STEAM_AGAINST")
    elif sm <= -2:
        flags.append("STEAM_SOFT")
    if isp and sport in c["injsports"] and (ia is None or ia > 900):
        flags.append("INJ_STAMP_15M_PLUS")
    if not isp and r.get("has_sharp") is not True:
        flags.append("SHARP_MISSING")
    if re.search(r"questionable|day-to-day|gtd", status, re.I):
        flags.append("OWN_STATUS_SOFT")
    te, to = r.get("tip_espn"), r.get("tip_oddsapi")
    if te is not None and to is not None and abs(te - to) > 900:
        flags.append("CLOCK_DISAGREE")

    if ac is None or bc is None:
        p_leg = None
    elif isp and ac >= 96:
        p_leg = ac / 100
    elif isp:
        p_leg = ((ac + bc) / 2 - 1.5) / 100
    else:
        p_leg = (ac + bc) / 200

    out = dict(r)
    out.update(schema="cla881.live_layer.v3", tip_eff=tip, tip_src=src,
               lead_min=None if tip is None else int((tip - now) // 60),
               action=d[0], reason=d[1], steam_c=sm, flags=flags, p_leg=p_leg)
    return out


def selftest(path):
    n = ok = 0
    for line in open(path):
        if not line.strip():
            continue
        r = json.loads(line)
        o = lay(r, CFGS.get(r.get("cfg") or "V"))
        good = (o["action"] == r["expect"]
                and (r.get("expect_reason") is None or o["reason"] == r["expect_reason"])
                and (r.get("expect_flag") is None or r["expect_flag"] in o["flags"])
                and (r.get("expect_p") is None or abs(o["p_leg"] - r["expect_p"]) < 1e-5))
        n += 1
        ok += good
        if not good:
            print("FAIL fx", r.get("fx"), o["action"], o["reason"], o["flags"], o["p_leg"])
    print("%d/%d fixtures ok" % (ok, n))
    return 0 if ok == n else 1


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--selftest":
        sys.exit(selftest(sys.argv[2]))
    cfg = CFGS[sys.argv[2]] if len(sys.argv) >= 3 and sys.argv[1] == "--cfg" else CFG_V
    for line in sys.stdin:
        if line.strip():
            print(json.dumps(lay(json.loads(line), cfg), separators=(",", ":")))
