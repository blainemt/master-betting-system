"""CLA-435 prototype: referee-whistle post-mortem tagger (SHADOW ONLY - never gates a live ticket).

Input : leg rows shaped like CLA-435_scripts/legs435.jsonl (one row per ticket-leg, with crew z joined
        by s01_join.py from pregame crews in research/context via the CLA-238 / CLA-246 shadow files).
Output: schema cla435.whistle_postmortem.leg.v1 and .ticket.v1 rows (JSONL).

Definitions
  crew_z        season-centred, strictly as-of crew whistle z (NBA whistles/game, NHL PP chances/60,
                NCAAB whistles/game).  Score a pregame crew with the latest rating snapshot dated
                before the slate (CLA-238 trap).
  crew_bucket   LOW z < -0.4307 | MID | HIGH z > +0.4307 | MISSING
  whistle_dir   +1 more whistle helps the leg (YES floors, total YES), -1 hurts (NO ceilings, total NO),
                0 spreads / moneylines
  aligned_z     whistle_dir * crew_z (negative = whistle-adverse)
  adverse       aligned_z < -0.4307
  whistle_only_loss (ticket)  every graded miss on the ticket is adverse
Usage: python3 whistle_postmortem_tagger.py IN.jsonl OUT.jsonl
"""
import sys, json, collections, datetime

T3 = 0.4307
DIR = {"PROT_FLOOR_YES": 1, "STD_PROP_YES": 1, "TOTAL_FLOOR_YES": 1,
       "PROP_CEILING_NO": -1, "TAIL_TOTAL_NO": -1}


def bucket(z):
    if z is None:
        return "MISSING"
    return "LOW" if z < -T3 else ("HIGH" if z > T3 else "MID")


def tag_leg(r, now):
    z = r.get("z")
    s = DIR.get(r.get("cls"), 0)
    az = None if z is None else round(s * z, 4)
    return {
        "schema_version": "cla435.whistle_postmortem.leg.v1", "mode": "shadow", "generated_at_utc": now,
        "ticket": r["ticket"], "slate_date": r["d"], "sport": r["sport"], "ticker": r["tk"], "side": r["sd"],
        "leg_class": r["cls"], "ask": r.get("a"), "graded": r.get("y") in (0, 1), "hit": r.get("y"),
        "crew_z": None if z is None else round(z, 4), "crew_source": r.get("zsrc"),
        "crew_known_pregame": bool(r.get("pregame")), "crew_bucket": bucket(z), "whistle_dir": s,
        "aligned_z": az, "adverse": az is not None and az < -T3,
        "realised_whistle_resid": r.get("wr"), "bp88_veto": r.get("veto"),
        "action": "NONE", "weight": 0, "p_shift": 0.0, "stake_delta_usd": 0.0,
    }


def tag_ticket(legs, now):
    g = [l for l in legs if l["graded"]]
    miss = [l for l in g if l["hit"] == 0]
    adv = [l for l in miss if l["adverse"]]
    return {
        "schema_version": "cla435.whistle_postmortem.ticket.v1", "mode": "shadow", "generated_at_utc": now,
        "ticket": legs[0]["ticket"], "slate_date": legs[0]["slate_date"], "n_legs": len(legs),
        "n_graded": len(g), "n_miss": len(miss), "n_adverse_legs": sum(l["adverse"] for l in legs),
        "n_adverse_miss": len(adv), "n_crew_missing": sum(l["crew_bucket"] == "MISSING" for l in legs),
        "whistle_only_loss": bool(miss) and len(adv) == len(miss),
        "adverse_miss_tickers": [l["ticker"] for l in adv],
        "excess_adverse": round(sum((l["ask"] or 0) - l["hit"] for l in g if l["adverse"] and l["ask"] is not None), 3),
        "action": "NONE", "audit_status": "INFO",
    }


def main(inp, outp):
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    T = collections.defaultdict(list)
    with open(inp) as f, open(outp, "w") as o:
        for line in f:
            if not line.strip():
                continue
            row = tag_leg(json.loads(line), now)
            T[row["ticket"]].append(row)
            o.write(json.dumps(row) + "\n")
        for legs in T.values():
            o.write(json.dumps(tag_ticket(legs, now)) + "\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
