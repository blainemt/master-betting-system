#!/usr/bin/env python3
"""Exp 157 v2.2 regression test (Blindspots pass 90, item 3). PAPER / OFFLINE. Writes ONLY to a scratch dir (default /tmp/exp157_v22_test).
Builds pp4-style receipts BY HAND from fw_pool.json (pp4.py's DRY mode prints legs then exits before any receipt and needs the
live pregame/state path; no receipt path exists without the placing code), using the REAL leg_fields()/ticket_model_floor() from
research/live_snipe/dec08_hp/leg_log_fields.py (imported read-only, bytecode off). No placing code, no network, no live files written.
Scores them with frozen v2.1 and v2.2 by diffing tier counts vs a baseline run with no extra receipts.
"""
import os, sys, json, importlib.util, copy, collections
sys.dont_write_bytecode = True
os.environ.pop("MODEL_FLOOR", None)
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
HP = os.path.join(ROOT, "research", "live_snipe", "dec08_hp")
SCR = sys.argv[1] if len(sys.argv) > 1 else "/tmp/exp157_v22_test"
os.makedirs(SCR, exist_ok=True)

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m); return m

lf = load("leg_log_fields", os.path.join(HP, "leg_log_fields.py"))
pool = json.load(open(os.path.join(HP, "fw_pool.json")))["legs"]
mk = [l for l in pool if str(l["src"]).startswith("model")]
fb = [l for l in pool if l["src"] == "market_fallback"]
print("pool legs", len(pool), "model", len(mk), "fallback", len(fb), file=sys.stderr)

def distinct(legs, n, skip=0):
    out, seen = [], set()
    for l in legs[skip:]:
        if l["t"] in seen: continue
        seen.add(l["t"]); out.append(l)
        if len(out) == n: break
    return out

def receipt(tag, sel, env_floor, cal=False, buggy_default=None):
    if env_floor is None: os.environ.pop("MODEL_FLOOR", None)
    else: os.environ["MODEL_FLOOR"] = str(env_floor)
    legs = []
    for c in sel:
        d = dict(sport=c["lg"], ticker=c["t"], ev=c["ev"], game=c["game"], side=c["side"], ask=c["ask"], p=c["pre"],
                 p_source=c["src"], leg=c["sub"], market=c["ser"], **lf.leg_fields(c))
        if buggy_default is not None:  # emulate commit 612a54d46: model_floor 0.85 on every leg, no source fields
            d["model_floor"] = buggy_default; d.pop("model_floor_source", None)
        if cal: d["cal_use"] = max(0.5, c["ask"] - 0.01)  # TEST-ONLY so the ticket is scoreable; pp3/pp4 do not log cal_use/cal_p
        legs.append(d)
    rec = dict(tag=tag, ts_pt="2026-12-09T01:10:00-08:00", order_id="TEST-" + tag, ticker="KXMVETEST-" + tag, mve="KXMVETEST-" + tag,
               slate_date="2026-12-09", paper=True, target_multiple=50, contracts=1.0, stake_allin=1.0, filled_allin_mult=50.0, posted_mult=50.0,
               legs=legs, model_floor=lf.ticket_model_floor(), pool_file=os.path.join(HP, "fw_pool.json"))
    if buggy_default is not None: rec["model_floor"] = buggy_default
    p = os.path.join(SCR, f"dry_receipt_{tag}.json"); json.dump(rec, open(p, "w"), indent=1)
    os.environ.pop("MODEL_FLOOR", None)
    return p

M = distinct(mk, 12); F = distinct(fb, 12)
cases = [  # tag, selection, MODEL_FLOOR env, cal, buggy, expected v2.2 tier
    ("T1_unset_asbuilt",   F[:5] + M[:3], None, False, None, "none (unscoreable: no cal_use/cal_p on pp4 legs)"),
    ("T1b_unset_cal",      F[:5] + M[:3], None, True,  None, "MISSING"),
    ("T2_env085_mostlyFB", F[:5] + M[:3], 0.85, True,  None, "MISSING"),
    ("T3_env075_allmodel", M[:6],         0.75, True,  None, "0.75"),
    ("T4_bugdefault085",   F[:5] + M[:3], None, True,  0.85, "MISSING"),
    ("T5_env075_80pct",    M[:4] + F[:1], 0.75, True,  None, "0.75"),
    ("T6_env075_60pct",    M[:3] + F[:2], 0.75, True,  None, "MISSING"),
]
paths = {c[0]: receipt(c[0], c[1], c[2], c[3], c[4]) for c in cases}

def run_scorer(modname, path, extras):
    m = load(modname, path)
    m.EXTRA_RECEIPTS[:] = [__import__("pathlib").Path(p) for p in extras]
    out, cov, win = m.run()
    tiers = {k: v.get("n_tickets") for k, v in out["ticket_tables"].items() if k.startswith("construction_floor_")}
    return out, cov, tiers, m

def tier_of(m, path, tag):
    # find the test ticket in a fresh join and report its model_floor after ticket_status
    rows = m.load_jsonl(); recs, _ = m.load_receipts()
    raw = m.join_rows(rows, recs)
    for r in raw:
        if str(r.get("order_id")) == "TEST-" + tag:
            t = m.ticket_status(r)
            return dict(model_floor=t["model_floor"], unscoreable=t["unscoreable"], reasons=t["reasons"],
                        prov=t.get("floor_prov"))
    return None

res = dict(note="scratch receipts in " + SCR, cases={})
v21p = os.path.join(HERE, "exp157_floor_tier_score_v2_1.py"); v22p = os.path.join(HERE, "exp157_floor_tier_score_v2_2.py")
_, cov0_21, base21, _ = run_scorer("v21b", v21p, [])
_, cov0_22, base22, _ = run_scorer("v22b", v22p, [])
res["baseline_v2_1"] = dict(coverage=cov0_21, tiers=base21)
res["baseline_v2_2"] = dict(coverage={k: v for k, v in cov0_22.items()}, tiers=base22)
for tag, sel, env, cal, bug, exp in cases:
    p = paths[tag]
    _, c21, t21, m21 = run_scorer("v21_" + tag, v21p, [p])
    _, c22, t22, m22 = run_scorer("v22_" + tag, v22p, [p])
    d21 = {k: t21[k] - base21[k] for k in t21 if t21[k] != base21[k]}
    d22 = {k: t22[k] - base22[k] for k in t22 if t22[k] != base22[k]}
    # tier_of needs EXTRA_RECEIPTS still set in the module
    res["cases"][tag] = dict(expected_v2_2=exp, v2_1_delta_tiers=d21, v2_2_delta_tiers=d22,
                             v2_1_ticket=tier_of(m21, p, tag), v2_2_ticket=tier_of(m22, p, tag),
                             receipt_model_floor=json.load(open(p))["model_floor"],
                             leg_sources=dict(collections.Counter(l["p_source"] for l in json.load(open(p))["legs"])),
                             leg_model_floor_source=dict(collections.Counter(str(l.get("model_floor_source")) for l in json.load(open(p))["legs"])))
def passed(tag):
    c = res["cases"][tag]; d = c["v2_2_delta_tiers"]
    e = c["expected_v2_2"]
    if e == "MISSING": return d == {"construction_floor_MISSING": 1}
    if e.startswith("none"): return d == {} and c["v2_2_ticket"]["unscoreable"] and c["v2_2_ticket"]["model_floor"] is None
    return d == {"construction_floor_" + e: 1}
for tag in res["cases"]: res["cases"][tag]["PASS"] = passed(tag)
res["all_pass"] = all(res["cases"][t]["PASS"] for t in res["cases"])
res["existing_counts_unchanged"] = dict(
    n_settled_v2_1=cov0_21["n_settled"], n_settled_v2_2=cov0_22["n_settled"], n_in_window_v2_1=cov0_21["n_in_window_dec3plus"], n_in_window_v2_2=cov0_22["n_in_window_dec3plus"],
    tiers_equal=base21 == base22, n_demoted_v2_2=cov0_22["n_floor_demoted_to_missing_v2_2"], provenance=cov0_22["floor_provenance_status"])
json.dump(res, open(os.path.join(SCR, "exp157_v2_2_regression_result.json"), "w"), indent=1, default=str)
print(json.dumps(res, indent=1, default=str))
