"""CLA-296 evidence-status prototype, v2 (follow-through on CLA-270).

NEVER EXECUTED. Every python3 form was refused in the runner that wrote this
file. It is a line-for-line port of the jq programs saved beside it
(stage_a_events_v2.jq, stage_b_status_asof_v2.jq, stage_c_rule_status_v2.jq,
stage_d_leg_status_v2.jq, ticket_leg_gate_v2.jq, ticket_status_v2.jq,
g06_walkforward.jq). The jq outputs are the reference; the first run of
test_evidence_status_v2.py is the parity check.

Shadow and research only: stdlib, file reads only, no database, no network,
no order placement. Ledger legs are read for pre-bet fields only.
"""
import calendar
import json
import math
import re
import time

PT_OFFSET = 28800  # logs carry a fixed -08:00 offset
CHECKPOINTS = ["2026-12-26T17:23:30-08:00", "2026-12-26T18:14:00-08:00",
               "2026-12-27T01:37:00-08:00", "2026-12-27T09:09:00-08:00",
               "2026-12-27T14:05:00-08:00"]
RANK = {"REJECTED": 4, "NULL": 3, "CONDITIONAL": 2, "SUPPORTED": 1}
PROP_CLASSES = ("PROT_FLOOR_YES", "STD_PROP_YES", "PROP_CEILING_NO")
PROT_HAIRCUT = 0.061  # walk-forward haircut as of the Dec 26 row


def ep(ts):
    """Epoch seconds of a PT timestamp string (first 19 characters)."""
    return calendar.timegm(time.strptime(ts[0:19], "%Y-%m-%dT%H:%M:%S")) + PT_OFFSET


def utc_ep(ts):
    """Epoch of a UTC start time; only the first 16 characters are trusted."""
    return calendar.timegm(time.strptime(ts[0:16] + ":00", "%Y-%m-%dT%H:%M:%S"))


def jround(x, scale):
    """jq-style round(x*scale)/scale: half away from zero."""
    v = x * scale
    r = math.floor(v + 0.5) if v >= 0 else -math.floor(-v + 0.5)
    return r / scale


def read_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


# ---------------------------------------------------------------- Stage A
_PAR = re.compile(r"^\[([^\]]+)\] w([0-9]+) (START|DONE|FAIL|RATE_LIMIT) (CLA-[0-9]+)(.*)")
_BYTES = re.compile(r", ([0-9]+)B\)")
_OUT = {"DONE": "completed", "FAIL": "failed", "RATE_LIMIT": "lockout"}


def parse_event(line):
    """One log line to an event dict, or None. Carries report_written as rw."""
    line = line.rstrip("\n")
    if line.startswith("{"):
        d = json.loads(line)
        if d.get("event") not in ("start", "end"):
            return None
        is_end = d["event"] == "end"
        outcome = None
        if is_end:
            outcome = "lockout" if d.get("outcome") == "rate_limited" else d.get("outcome")
        # jq: (.report_written // null) turns false into null
        rw = (d.get("report_written") or None) if is_end else None
        return {"id": d.get("id"), "runner": "serial", "worker": 0, "ev": d["event"],
                "outcome": outcome, "rw": rw, "t": math.floor(d["epoch"]), "ts": d.get("ts_pt")}
    m = _PAR.match(line)
    if not m:
        return None
    ts, w, e, jid, rest = m.groups()
    b = _BYTES.search(rest)
    return {"id": jid, "runner": "parallel", "worker": int(w),
            "ev": "start" if e == "START" else "end", "outcome": _OUT.get(e),
            "rw": True if e == "DONE" else None,
            "bytes": int(b.group(1)) if b else None, "t": ep(ts), "ts": ts}


def pair_attempts(events):
    """Events of one job, any order, to its attempt list (Stage A jobs, line 1)."""
    att = []
    for e in sorted(events, key=lambda x: x["t"]):
        if e["ev"] == "start":
            att.append({"start": e["t"], "end": None, "outcome": None, "rw": None,
                        "runner": e["runner"], "worker": e["worker"]})
            continue
        open_idx = [i for i, a in enumerate(att) if a["end"] is None
                    and a["runner"] == e["runner"] and a["worker"] == e["worker"]]
        if not open_idx:
            att.append({"start": None, "end": e["t"], "outcome": e["outcome"],
                        "rw": e.get("rw") or None, "runner": e["runner"], "worker": e["worker"]})
        else:
            a = att[open_idx[-1]]
            a["end"], a["outcome"], a["rw"] = e["t"], e["outcome"], e.get("rw") or None
    return att


# ---------------------------------------------------------------- Stage B
def okout(a):
    return a.get("outcome") in ("completed", "error_with_report") or a.get("rw") is True


def status_asof(job, T):
    """Job status at epoch T. A timeout that wrote its report counts as reported."""
    if job.get("added_t") is not None and job["added_t"] > T:
        return {"st": "not_queued", "runner": None, "worker": None, "since": None,
                "has_report": False, "report_t": None, "report_src": None}
    atts = job.get("attempts") or []
    started = [a for a in atts if a.get("start") is not None and a["start"] <= T]
    ends = [a["end"] for a in atts if a.get("end") is not None and a["end"] <= T and okout(a)]
    if ends:
        rt, src = max(ends), "log"
    elif not atts and job.get("q_completed_t") is not None and job["q_completed_t"] <= T:
        rt, src = job["q_completed_t"], "queue_file"
    elif job.get("report_mt") is not None and job["report_mt"] <= T:
        rt, src = job["report_mt"], "file_mtime"
    else:
        rt, src = None, None
    out = {"runner": None, "worker": None, "since": None}
    if not started:
        out["st"] = "reported" if rt is not None else "queued"
    else:
        last = started[-1]
        if last.get("end") is None or last["end"] > T:
            out = {"st": "running", "runner": last["runner"], "worker": last["worker"],
                   "since": last["start"]}
        elif okout(last) or rt is not None:
            out["st"] = "reported"
        else:
            out["st"] = "requeued"
    out.update({"has_report": rt is not None, "report_t": rt, "report_src": src})
    return out


# ---------------------------------------------------------------- Stage C
def first_report(job, T):
    atts = job.get("attempts") or []
    ends = [a["end"] for a in atts if a.get("end") is not None and a["end"] <= T and okout(a)]
    if ends:
        return min(ends)
    if not atts and job.get("q_completed_t") is not None and job["q_completed_t"] <= T:
        return job["q_completed_t"]
    if job.get("report_mt") is not None and job["report_mt"] <= T:
        return job["report_mt"]
    return None


def action(standing, st):
    if standing:
        return "enforce"
    return {"SUPPORTED": "enforce", "CONDITIONAL": "enforce_with_condition",
            "NULL": "no_credit", "REJECTED": "do_not_use"}.get(st, "shadow_only")


def rule_status(rule, jobs, T, asof=None):
    """Rule row at epoch T. jobs maps job id to a job dict.

    Evidence status is the more cautious of the last two verdicts by first
    report time. The condition is live once any SUPPORTED, CONDITIONAL or
    REJECTED verdict is reported.
    """
    ev = []
    for e in rule.get("evidence", []):
        j = jobs.get(e["job"])
        rt = first_report(j, T) if j is not None else None
        is_open = False if j is None else not (j.get("added_t") is not None and j["added_t"] > T)
        ev.append(dict(e, rt=rt, open=is_open))
    rep = sorted([e for e in ev if e["rt"] is not None], key=lambda e: e["rt"])  # stable
    ver = [e for e in rep if e["verdict"] != "design"]
    last2 = ver[::-1][0:2]
    if ver:
        evst = max(last2, key=lambda e: RANK.get(e["verdict"], 0))["verdict"]
    elif rep:
        evst = "DESIGN_ONLY"
    elif any(e["open"] and e["rt"] is None for e in ev):
        evst = "PENDING"
    else:
        evst = "UNTESTED"
    live = any(e["verdict"] in ("SUPPORTED", "CONDITIONAL", "REJECTED") for e in ver)
    counts = {}
    for e in ver:
        counts[e["verdict"]] = counts.get(e["verdict"], 0) + 1
    standing = bool(rule.get("standing"))
    return {"v": 2, "schema": "cla296.evidence_status.rule.v2", "asof": asof,
            "rule_id": rule["id"], "name": rule.get("name"), "source": rule.get("source"),
            "standing": standing, "evidence_status": evst,
            "latest_verdict": ver[-1]["verdict"] if ver else None,
            "status": "STANDING" if standing else evst, "action": action(standing, evst),
            "condition": rule.get("condition") if live else None,
            "n_jobs": len(ev), "n_reported": len(rep), "n_verdicts": len(ver),
            "verdict_counts": counts,
            "first_verdict_job": ver[0]["job"] if ver else None,
            "first_verdict_t": ver[0]["rt"] if ver else None,
            "last_verdict_job": ver[-1]["job"] if ver else None,
            "last_report_t": rep[-1]["rt"] if rep else None,
            "contested": len({e["verdict"] for e in ver}) > 1,
            "contested_last2": len({e["verdict"] for e in last2}) > 1,
            "jobs_open": [e["job"] for e in ev if e["rt"] is None]}


# ---------------------------------------------------------------- Stage D
def leg_gate_v2(leg, R, asof):
    """Gate for a candidate leg in the CLA-262 shape. Returns (gate, reason).

    R maps rule id to its rule row at asof. First match wins.
    """
    a, b = leg.get("a"), leg.get("b")
    is_yes_prop = bool(leg.get("is_prop")) and leg.get("sd") == "yes"
    reasons = leg.get("reasons") or []
    defr = [r for r in reasons if r != "yes_prop_without_prot"]
    tip, qt = leg.get("tip"), leg.get("t")
    pre = tip is not None and ep(tip) > ep(asof) and (qt is None or ep(qt) < ep(tip))
    c06 = (R.get("G06") or {}).get("condition")
    c03 = (R.get("G03") or {}).get("condition")
    r13 = R.get("G13") or {}
    c13 = r13.get("condition")
    if a is None or b is None:
        return "block", "G13_no_quote"
    if is_yes_prop and not leg.get("prot"):
        return "block", "G06_yes_prop_without_prot"
    if defr or (not leg.get("ok") and not reasons):
        return "block", "G13_definition:" + "+".join(defr)
    if not pre:
        return "block", "G13_not_pregame"
    if leg.get("sport") == "ncaab":
        return "block", "G12_ncaab_excluded_on_kalshi"
    if is_yes_prop and leg.get("prot") and c06 is not None and a < c06["secure_min_ask"]:
        return "shadow", "G06_prot_yes_below_secure_ask"
    if leg.get("cls") == "PROP_CEILING_NO" and c03 is not None and a >= c03["no_ceiling_max_ask"]:
        return "shadow", "G03_no_ceiling_at_or_above_max_ask"
    if c13 is not None and b < c13["min_bid"]:
        return "block", "G13_empty_book"
    if r13.get("action") == "shadow_only":
        return "shadow", "G13_definition_unvalidated"
    return "allow", None


# ------------------------------------------------------- ticket-leg gate
def normalise_ledger_leg(raw):
    """Ledger leg to the gate's shape. Reads pre-bet fields only."""
    lt = raw.get("leg_type") or raw.get("kind")
    sd = raw.get("side")
    prot = raw.get("protected") is True
    a, b = raw.get("side_ask"), raw.get("side_bid")
    is_prop = bool(re.search("prot_yes_floor|high_ceiling_no", lt or ""))
    if is_prop and sd == "yes":
        cls = "PROT_FLOOR_YES" if prot else "STD_PROP_YES"
    elif is_prop:
        cls = "PROP_CEILING_NO"
    elif "moneyline" in lt:
        cls = "MONEYLINE"
    elif "spread" in lt:
        cls = "SPREAD"
    elif "total" in lt:
        cls = "TOTAL"
    elif lt == "owner_requested_team_yes":
        cls = "TEAM_YES_OWNER"
    else:
        cls = "TEAM_NO_OWNER"
    has_q = a is not None and b is not None
    return {"ticker": raw.get("ticker"), "side": sd, "sport": (raw.get("sport") or "").lower(),
            "series": raw.get("series"), "cls": cls, "leg_type": lt, "prot": prot,
            "unit": raw.get("player_key") if is_prop else None, "game": raw.get("game_key"),
            "ask": a, "bid": b, "mid": (a + b) / 2 if has_q else None,
            "width": jround(a - b, 100) if has_q else None,
            "tip_t": utc_ep(raw["start_utc"]) if raw.get("start_utc") else None}


def ticket_leg_gate(leg, T):
    """Gate for a normalised ticket leg at placement epoch T. Returns (gate, reason)."""
    a, b, cls = leg.get("ask"), leg.get("bid"), leg.get("cls")
    if a is None or b is None:
        return "block", "G13_no_quote"
    w = leg.get("width")
    if w is None:
        w = jround(a - b, 100)
    if cls == "STD_PROP_YES" or (cls in PROP_CLASSES and leg.get("side") == "yes" and not leg.get("prot")):
        return "block", "G06_yes_prop_without_prot"
    if a < 0.795:
        return "block", "G13_definition:ask_under_80c"
    if a > 0.985:
        return "block", "G13_definition:ask_over_98c"
    if w > 0.045:
        return "block", "G13_definition:width_over_4c"
    if leg.get("tip_t") is None or leg["tip_t"] <= T:
        return "block", "G13_not_pregame"
    if leg.get("sport") == "ncaab":
        return "block", "G12_ncaab_excluded_on_kalshi"
    if cls == "PROT_FLOOR_YES" and a < 0.955:
        return "shadow", "G06_prot_yes_below_secure_ask"
    if cls == "PROP_CEILING_NO" and a >= 0.975:
        return "shadow", "G03_no_ceiling_at_or_above_max_ask"
    if b < 0.30:
        return "block", "G13_empty_book"
    return "allow", None


def leg_probabilities(leg):
    """(p_leg, p_leg_prot_adj): the mid, and the mid capped at ask minus the haircut
    for a protected YES floor under the secure ask."""
    mid = leg["mid"] if leg.get("mid") is not None else (leg["ask"] + leg["bid"]) / 2
    if leg.get("cls") == "PROT_FLOOR_YES" and leg["ask"] < 0.955:
        return mid, min(mid, leg["ask"] - PROT_HAIRCUT)
    return mid, mid


def miss_dist(ps):
    """(P(no miss), P(exactly one miss)) for independent legs, in input order."""
    p0, p1 = 1.0, 0.0
    for p in ps:
        p0, p1 = p0 * p, p1 * p + p0 * (1 - p)
    return p0, p1


def ticket_status(legs, meta=None):
    """Ticket row from its gated leg rows (fields status_gate, gate_reason, cls,
    ask, unit, game, p_leg, p_leg_prot_adj). Stakes are dollars."""
    meta = meta or {}
    n = len(legs)
    pm0, pm1 = miss_dist([l["p_leg"] for l in legs])
    pa0, pa1 = miss_dist([l["p_leg_prot_adj"] for l in legs])
    em = ea = sm = 0.0
    for l in legs:  # plain left-to-right sums, as jq add
        em += 1 - l["p_leg"]
        ea += 1 - l["p_leg_prot_adj"]
        sm += l["p_leg"]
    units, games = {}, {}
    for l in legs:
        if l.get("unit") is not None:
            units[l["unit"]] = units.get(l["unit"], 0) + 1
        games[l.get("game")] = games.get(l.get("game"), 0) + 1
    gates = [l["status_gate"] for l in legs]
    cnt = lambda f: sum(1 for l in legs if f(l))
    return {"v": 2, "schema": "cla296.evidence_status.ticket.v2",
            "tag": legs[0].get("tag"), "asof": legs[0].get("asof"), "n_legs": n,
            "stake_usd": meta.get("stake"), "posted_multiple": meta.get("pm"),
            "target_multiple": meta.get("tm"),
            "n_allow": cnt(lambda l: l["status_gate"] == "allow"),
            "n_shadow_g06": cnt(lambda l: l.get("gate_reason") == "G06_prot_yes_below_secure_ask"),
            "n_block_width": cnt(lambda l: l.get("gate_reason") == "G13_definition:width_over_4c"),
            "n_block_ask98": cnt(lambda l: l.get("gate_reason") == "G13_definition:ask_over_98c"),
            "n_prot_yes": cnt(lambda l: l["cls"] == "PROT_FLOOR_YES"),
            "n_prot_yes_secure": cnt(lambda l: l["cls"] == "PROT_FLOOR_YES" and l["ask"] >= 0.955),
            "n_no_ceiling": cnt(lambda l: l["cls"] == "PROP_CEILING_NO"),
            "n_team": cnt(lambda l: l.get("unit") is None),
            "n_games": len(games),
            "units_multi": sum(1 for v in units.values() if v > 1),
            "max_per_game": max(games.values()),
            "mean_mid": jround(sm / n, 10000),
            "exp_miss_mid": jround(em, 100), "exp_miss_adj": jround(ea, 100),
            "p_clean_mid": jround(pm0, 100000), "p_le1_mid": jround(pm0 + pm1, 100000),
            "p_clean_adj": jround(pa0, 100000), "p_le1_adj": jround(pa0 + pa1, 100000),
            "ticket_gate": "BLOCK" if "block" in gates else ("SHADOW" if "shadow" in gates else "ALLOW"),
            "protected_picks_required": True}


# ------------------------------------------- protected-floor walk-forward
CUTS = [0.90, 0.91, 0.92, 0.93, 0.94, 0.95, 0.96, 0.97, 0.98]
WF_DATES = ["2026-12-22", "2026-12-23", "2026-12-24", "2026-12-25", "2026-12-26"]


def _score(g, adj):
    if not g:
        return None
    out = {"n": len(g), "hit": 0, "ask": 0.0, "res": 0.0, "b_ask": 0.0, "b_adj": 0.0, "b_adj3": 0.0}
    for r in g:
        y, p = r["y"], r["p"]
        out["hit"] += y
        out["ask"] += p
        out["res"] += y - p
        out["b_ask"] += (y - p) * (y - p)
        out["b_adj"] += (y - (p - adj)) * (y - (p - adj))
        out["b_adj3"] += (y - (p - 0.03)) * (y - (p - 0.03))
    out["ask"] /= len(g)
    return out


def g06_walkforward(rows, dates=WF_DATES, cuts=CUTS):
    """Walk-forward of the secure-ask cut for placed protected YES legs.

    For test date d, from dates strictly before d: the cut is the lowest ask
    cut with 30 or more earlier legs at or above it whose hit rate is at least
    their mean ask; the haircut is mean ask minus hit rate on earlier legs from
    0.80 up to the cut, floored at zero. res and the Brier fields are sums.
    """
    L = [r for r in rows if r.get("src") == "plc" and r.get("prot") is True
         and r.get("sd") == "yes" and r["d"] <= "2026-12-26"]
    out = []
    for d in dates:
        tr = [r for r in L if r["d"] < d]
        te = [r for r in L if r["d"] == d]
        cut = None
        for c in cuts:
            g = [r for r in tr if r["p"] >= c]
            if len(g) >= 30 and sum(r["y"] for r in g) / len(g) >= sum(r["p"] for r in g) / len(g):
                cut = c
                break
        below = lambda r: r["p"] >= 0.80 and (cut is None or r["p"] < cut)
        lo = [r for r in tr if below(r)]
        h = max(0.0, (sum(r["p"] for r in lo) - sum(r["y"] for r in lo)) / len(lo)) if lo else 0.0
        out.append({"d": d, "n_train": len(tr), "cut": cut, "h": jround(h, 10000),
                    "allow": _score([r for r in te if cut is not None and r["p"] >= cut], 0),
                    "shadow": _score([r for r in te if below(r)], h),
                    "below80": _score([r for r in te if r["p"] < 0.80], h)})
    return out
