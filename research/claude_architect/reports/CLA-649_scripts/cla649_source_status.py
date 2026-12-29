"""CLA-649 shadow prototype: per-leg source-status record and gate actions at decision time.

RESEARCH ONLY. Reads a prewarm pool JSON (data/prewarm_pool/pool_*.json) and, optionally,
ESPN scoreboard files (data/raw/nba_v2/scoreboard/<date>.json) for scheduled start times.
Writes shadow rows (schema cla649.source_status.v1). Never places orders, never calls Kalshi
or The Odds API, never reads a database.

Gate order (first BLOCK wins; FLAG/TELEMETRY accumulate):
  G1 phase      start known and now >= start - PHASE_GUARD_MIN  -> BLOCK (pregame ticket)
                start only from Kalshi occurrence                 -> use occurrence - 180 min, FLAG
  G2 avail      Out/Doubtful/IR/Suspended                         -> BLOCK_SWAP (switch player)
                Questionable/Day-To-Day                           -> CONFIRM (ESPN re-check)
                label source older than AVAIL_MAX_AGE_MIN         -> UNVERIFIED_AVAIL
  G3 quote      width > WIDTH_MAX                                 -> BLOCK
                bid < ONE_SIDED_BID                               -> BLOCK (one-sided book = news veto)
  G4 sharp      DIRECT sharp, age <= SHARP_MAX_AGE_MIN,
                sharp_p < ask - SHARP_VETO_GAP                    -> FLAG_REQUOTE
                DERIVED / stale / missing                         -> TELEMETRY only (never a boost)
  G5 drift      refreshed ask moved against the leg by >= DRIFT_BLOCK since pool build -> BLOCK
                (needs --refreshed file; otherwise UNVERIFIED)
  G6 prot       YES player prop without PROT                      -> BLOCK (standing order)
                *PROT YES with ask < PROT_MIN_ASK                 -> FLAG (CLA-276/296/635: -6 to -8 pp)
"""
import argparse, glob, json, os, re
from datetime import datetime, timedelta, timezone

SCHEMA = "cla649.source_status.v1"
PHASE_GUARD_MIN = 2.0
KALSHI_OCC_SHIFT_MIN = 180.0      # measured 168-180 min late vs Odds API/ESPN (P1, 169 of 169 rows)
ESPN_TO_TIP_MIN = 10.0            # Odds API NBA commence minus ESPN scheduled: 10.0-10.5 min, 19 games
AVAIL_MAX_AGE_MIN = 180.0         # CLA-300: tier only informative with a snapshot under ~180 min
WIDTH_MAX = 0.05                  # CLA-461/637: width 5c+ the only status flag with a WF Brier gain
ONE_SIDED_BID = 0.30              # CLA-637
SHARP_MAX_AGE_MIN = 20.0          # prewarm --odds-max-age-min default
SHARP_VETO_GAP = 0.07             # prebet_audit pillar 2 hard gap
DRIFT_BLOCK = 0.04                # CLA-640: unabsorbed steam >= 4c against
PROT_MIN_ASK = 0.96
BLOCK_ACTIONS = {"BLOCK", "BLOCK_SWAP"}


def iso(s):
    if not s:
        return None
    s = str(s).replace("Z", "+00:00")
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


ESPN_TO_KALSHI = {"NO": "NOP", "NY": "NYK", "SA": "SAS", "GS": "GSW", "UTAH": "UTA", "WSH": "WAS"}
MON = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]


def kalshi_code(start_utc, away, home):
    """Kalshi event code = Pacific date token + away + home (CLA-636 trap note)."""
    pt = start_utc - timedelta(hours=8)  # PST in December
    return "%02d%s%02d%s%s" % (pt.year % 100, MON[pt.month - 1], pt.day,
                               ESPN_TO_KALSHI.get(away, away), ESPN_TO_KALSHI.get(home, home))


def espn_starts(scoreboard_glob):
    """NBA only: Kalshi game code -> ESPN scheduled start (UTC)."""
    out = {}
    for path in sorted(glob.glob(scoreboard_glob)) if scoreboard_glob else []:
        try:
            d = json.load(open(path))
        except Exception:
            continue
        for ev in d.get("events") or []:
            sn = (ev.get("shortName") or "").replace(" ", "")
            st = iso(ev.get("date"))
            if "@" not in sn or st is None:
                continue
            a, h = sn.split("@", 1)
            out[kalshi_code(st, a, h)] = st
    return out


def espn_lookup(espn, game_key, sport):
    if sport != "nba":
        return None
    return espn.get(game_key or "")


def best_start(leg, espn):
    src = leg.get("start_source") or ""
    st = iso(leg.get("start_utc"))
    if st and src == "odds_api_commence":
        return st, "odds_api_commence"
    st_espn = espn_lookup(espn, leg.get("game_key"), (leg.get("sport") or "").lower()) if espn else None
    if st_espn:  # ESPN scheduled time; Odds API NBA commence = scheduled + 10 min on 19 of 19 games
        return st_espn + timedelta(minutes=ESPN_TO_TIP_MIN), "espn_scheduled_plus_10"
    if st:  # Kalshi occurrence fallback: measured ~3 h late
        return st - timedelta(minutes=KALSHI_OCC_SHIFT_MIN), "kalshi_occurrence_minus_180"
    return None, "none"


def sharp_provenance(leg):
    s = leg.get("sharp_source") or ""
    if not s or leg.get("sharp_p") is None:
        return "NONE"
    if s in ("odds_api_h2h", "odds_api_spreads:exact", "odds_api_totals:exact_line",
             "odds_api_props:devig_two_way"):
        return "DIRECT"
    return "DERIVED"  # ml_margin_model, normal_shift_from_main, derived_team_total, one_sided_over_hold_adj


def status_row(leg, *, now, pool_generated, model_files, espn, refreshed=None):
    checks, action = [], "PASS"

    def add(gate, act, why):
        nonlocal action
        checks.append({"gate": gate, "action": act, "why": why})
        rank = {"PASS": 0, "TELEMETRY": 1, "UNVERIFIED": 2, "UNVERIFIED_AVAIL": 2, "CONFIRM": 3,
                "FLAG": 4, "FLAG_REQUOTE": 4, "BLOCK_SWAP": 5, "BLOCK": 6}
        if rank[act] > rank[action]:
            action = act

    sport = (leg.get("sport") or "").lower()
    side = (leg.get("side") or "yes").lower()
    ask, bid = leg.get("side_ask"), leg.get("side_bid")
    width = leg.get("spread")
    series = leg.get("series") or ""
    is_prop = leg.get("kind") == "prot_prop" or bool(leg.get("player"))

    # G1 phase
    st, st_src = best_start(leg, espn)
    mts = round((st - now).total_seconds() / 60.0, 1) if st else None
    if st is None:
        add("G1_phase", "UNVERIFIED", "no start time")
    elif mts <= PHASE_GUARD_MIN:
        add("G1_phase", "BLOCK", "game started or within %.0f min (%s, %.1f min)" % (PHASE_GUARD_MIN, st_src, mts))
    elif st_src == "kalshi_occurrence_minus_180":
        add("G1_phase", "FLAG", "start from Kalshi occurrence only (shifted -180 min)")
    pool_phase_disagrees = (leg.get("phase") == "pregame") and mts is not None and mts <= 0

    # G2 availability
    inj = str(leg.get("injury_status") or "")
    mf = ((model_files or {}).get(sport) or {})
    mgen = None
    for rec in mf.values() if isinstance(mf, dict) else []:
        if isinstance(rec, dict) and rec.get("path") and leg.get("model_source") and rec["path"] in leg["model_source"]:
            mgen = iso(rec.get("generated"))
    if mgen is None and leg.get("model_generated"):
        mgen = iso(leg.get("model_generated"))
    avail_age = round((now - mgen).total_seconds() / 60.0, 1) if mgen else None
    low = inj.lower()
    if is_prop:
        if low in ("out", "doubtful", "injured reserve", "suspended"):
            add("G2_avail", "BLOCK_SWAP", "listed %s" % inj)
        elif low in ("questionable", "day-to-day"):
            add("G2_avail", "CONFIRM", "listed %s: re-check ESPN snapshot <= 180 min" % inj)
        if avail_age is None or avail_age > AVAIL_MAX_AGE_MIN:
            add("G2_avail", "UNVERIFIED_AVAIL",
                "label source is the model file, age %s min" % (avail_age if avail_age is not None else "unknown"))

    # G3 quote
    if width is not None and width > WIDTH_MAX + 1e-9:
        add("G3_quote", "BLOCK", "width %.2f > %.2f" % (width, WIDTH_MAX))
    if bid is not None and bid < ONE_SIDED_BID:
        add("G3_quote", "BLOCK", "one-sided book (bid %.2f)" % bid)

    # G4 sharp
    prov = sharp_provenance(leg)
    sp, sa = leg.get("sharp_p"), leg.get("sharp_age_min")
    if prov == "DIRECT" and sa is not None and sa <= SHARP_MAX_AGE_MIN and ask is not None:
        if sp < ask - SHARP_VETO_GAP:
            add("G4_sharp", "FLAG_REQUOTE", "direct sharp %.3f < ask %.2f - %.2f" % (sp, ask, SHARP_VETO_GAP))
    elif prov != "NONE":
        add("G4_sharp", "TELEMETRY", "%s sharp, age %s min: no veto, no boost" % (prov, sa))

    # G5 drift since pool build
    drift = None
    if refreshed is not None and ask is not None and refreshed.get("side_ask") is not None:
        drift = round(refreshed["side_ask"] - ask, 4)
        if drift <= -DRIFT_BLOCK:
            add("G5_drift", "BLOCK", "ask fell %.2f since pool build" % (-drift))
    else:
        add("G5_drift", "UNVERIFIED", "no refreshed quote")

    # G6 protected picks
    if side == "yes" and is_prop:
        if "PROT" not in series:
            add("G6_prot", "BLOCK", "YES player prop not *PROT")
        elif ask is not None and ask < PROT_MIN_ASK:
            add("G6_prot", "FLAG", "*PROT YES ask %.2f < %.2f" % (ask, PROT_MIN_ASK))

    return {
        "schema": SCHEMA, "ticker": leg.get("ticker"), "side": side, "sport": sport.upper(),
        "kind": leg.get("kind"), "player": leg.get("player"), "game_key": leg.get("game_key"),
        "decision_utc": now.isoformat(), "pool_generated": pool_generated,
        "pool_age_min": round((now - iso(pool_generated)).total_seconds() / 60.0, 1) if iso(pool_generated) else None,
        "kalshi": {"ask": ask, "bid": bid, "width": width, "drift_since_pool": drift},
        "clock": {"start_utc": st.isoformat() if st else None, "start_source": st_src,
                  "min_to_start": mts, "pool_phase": leg.get("phase"),
                  "pool_phase_disagrees": pool_phase_disagrees},
        "odds_api": {"sharp_p": sp, "provenance": prov, "source": leg.get("sharp_source"),
                     "cache_age_min": sa, "books": leg.get("sharp_books"), "tier": leg.get("sharp_tier"),
                     "book_last_update_age_min": None},  # not stored by prewarm_pool today (spec item)
        "availability": {"label": inj or None, "label_source": "model_file" if inj else None,
                         "label_age_min": avail_age},
        "model": {"model_p": leg.get("model_p"), "best_p": leg.get("best_p"), "prob_source": leg.get("prob_source")},
        "checks": checks, "action": action, "blocks": action in BLOCK_ACTIONS,
        "leg_p_for_ranking": ask if action not in BLOCK_ACTIONS else None,  # the mid/ask is the leg probability
    }


def run(pool_path, *, now=None, lag_min=0.0, espn_glob=None, refreshed_path=None):
    d = json.load(open(pool_path))
    gen = d.get("generated_pt")
    t = iso(now) if now else (iso(gen) + timedelta(minutes=lag_min))
    espn = espn_starts(espn_glob)
    refreshed = {}
    if refreshed_path:
        for l in json.load(open(refreshed_path)).get("legs", []):
            refreshed["%s:%s" % (l.get("ticker"), l.get("side", "yes"))] = l
    rows = []
    for leg in d.get("legs") or []:
        k = "%s:%s" % (leg.get("ticker"), leg.get("side", "yes"))
        rows.append(status_row(leg, now=t, pool_generated=gen, model_files=d.get("model_files"),
                               espn=espn, refreshed=refreshed.get(k) if refreshed_path else None))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool", required=True, nargs="+")
    ap.add_argument("--lag-min", type=float, default=0.0, help="decision time = pool generated + lag")
    ap.add_argument("--espn-glob", default=None)
    ap.add_argument("--refreshed", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    n = 0
    with open(a.out, "w") as f:
        for p in a.pool:
            for r in run(p, lag_min=a.lag_min, espn_glob=a.espn_glob, refreshed_path=a.refreshed):
                r["pool_file"] = os.path.basename(p)
                f.write(json.dumps(r) + "\n")
                n += 1
    print(n, "rows ->", a.out)


if __name__ == "__main__":
    main()
