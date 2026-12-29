#!/usr/bin/env python3
"""Exp 157 v2.3 regression test (Bet Placer 26eb79af6 cal fields). PAPER / OFFLINE. Scratch dir only (default /tmp/exp157_v23_test).
Hand-builds pp4-style receipts from fw_pool.json legs using the REAL leg_fields() from research/live_snipe/dec08_hp/leg_log_fields.py
(imported read-only, bytecode off); no placing code, no network, no live files written. Scores each with frozen v2.2 and v2.3 by diffing tier counts vs a baseline run.
Cases cover every cal_source value Bet Placer writes: cal_use, p_cal, anchored, cbb_reliability_regular, raw, none.
"""
import os, sys, json, importlib.util, collections, pathlib
sys.dont_write_bytecode = True
os.environ.pop("MODEL_FLOOR", None)
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".")); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
HP = os.path.join(ROOT, "research", "live_snipe", "dec08_hp")
SCR = sys.argv[1] if len(sys.argv) > 1 else "/tmp/exp157_v23_test"; os.makedirs(SCR, exist_ok=True)
def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
lf = load("leg_log_fields", os.path.join(HP, "leg_log_fields.py"))
pool = json.load(open(os.path.join(HP, "fw_pool.json")))["legs"]
def pick(pred, n, skip=0):
    out, seen = [], set()
    for l in pool:
        if pred(l) and l["t"] not in seen:
            seen.add(l["t"]); out.append(dict(l))
    return out[skip:skip + n]
NBA_RERUN = pick(lambda l: l["lg"] == "nba" and l["src"].startswith("model_rerun") and l["side"] == "no", 5)   # NO side: pool cal_use is raw -> cal_source raw (YES-side rerun legs get a real pool cal_use)
CBB_MODEL = pick(lambda l: l["lg"] == "cbb" and l["src"] == "model", 6)
FB = pick(lambda l: l["src"] == "market_fallback" and l["side"] == "no", 8)   # NO side, no p_cal/anchor -> cal_source none
def with_(legs, **kw):
    out = []
    for l in legs:
        d = dict(l); d.update(kw); out.append(d)
    return out
NBA_YES_CALUSE = [dict(l, side="yes", cal_use=0.86) for l in pick(lambda l: l["lg"] == "nba" and l["src"].startswith("model_rerun"), 4)]
CBB_PCAL = [dict(l, p_cal=0.91) for l in pick(lambda l: l["lg"] == "cbb" and l["src"] == "market_fallback", 4)]   # market_fallback leg but a p_cal exists -> source 'p_cal'
ANCH = [dict(l, p_mkt_anchor=0.88) for l in pick(lambda l: l["lg"] == "nba" and l["src"] == "market_fallback", 4)]  # anchored source
def receipt(tag, sel, env_floor):
    if env_floor is None: os.environ.pop("MODEL_FLOOR", None)
    else: os.environ["MODEL_FLOOR"] = str(env_floor)
    legs = [dict(sport=c["lg"], ticker=c["t"], ev=c["ev"], game=c["game"], side=c["side"], ask=c["ask"], p=c["pre"], p_source=c["src"], leg=c["sub"], market=c["ser"], **lf.leg_fields(c)) for c in sel]
    rec = dict(tag=tag, ts_pt="2026-12-09T02:10:00-08:00", order_id="TEST-" + tag, ticker="KXMVETEST-" + tag, mve="KXMVETEST-" + tag, slate_date="2026-12-09", paper=True,
               target_multiple=50, contracts=1.0, stake_allin=1.0, filled_allin_mult=50.0, posted_mult=50.0, legs=legs, model_floor=lf.ticket_model_floor(), pool_file=os.path.join(HP, "fw_pool.json"))
    os.environ.pop("MODEL_FLOOR", None)
    p = os.path.join(SCR, f"dry_receipt_{tag}.json"); json.dump(rec, open(p, "w"), indent=1); return p
# tag, legs, MODEL_FLOOR env, expected v2.3: (scoreable, tier or MISSING, n_uncal_legs, implied_is_none, expected cal_source set)
cases = [
 ("K1_raw_nba_rerun_env075", NBA_RERUN[:5], 0.75, dict(scoreable=True, tier="0.75", n_uncal=5, implied_none=True, srcs={"raw"})),
 ("K2_none_fallback_unset",  FB[:5] + NBA_RERUN[:3], None, dict(scoreable=True, tier="MISSING", n_uncal=8, implied_none=True, srcs={"none", "raw"})),
 ("K3_none_env075_mostlyFB", FB[:5] + NBA_RERUN[:3], 0.75, dict(scoreable=True, tier="MISSING", n_uncal=8, implied_none=True, srcs={"none", "raw"})),
 ("K4_real_cbb_reliability", CBB_MODEL[:6], 0.80, dict(scoreable=True, tier="0.80", n_uncal=0, implied_none=False, srcs={"cbb_reliability_regular"})),
 ("K5_real_cal_use",         NBA_YES_CALUSE, 0.75, dict(scoreable=True, tier="0.75", n_uncal=0, implied_none=False, srcs={"cal_use"})),
 ("K6_real_p_cal",           CBB_PCAL, None, dict(scoreable=True, tier="MISSING", n_uncal=4, implied_none=True, srcs={"none"})),   # BUG-014 (5e15b610b): market_fallback legs never look calibrated even with injected p_cal -> cal_source none, scoreable as uncalibrated
 ("K7_real_anchored",        ANCH, None, dict(scoreable=True, tier="MISSING", n_uncal=4, implied_none=True, srcs={"none"})),   # BUG-014 (5e15b610b): same for injected anchor
 ("K8_mixed_4cal_1raw",      NBA_YES_CALUSE[:4] + NBA_RERUN[:1], 0.75, dict(scoreable=True, tier="0.75", n_uncal=1, implied_none=True, srcs={"cal_use", "raw"})),
]
paths = {c[0]: receipt(c[0], c[1], c[2]) for c in cases}
def run_scorer(modname, path, extras):
    m = load(modname, path); m.EXTRA_RECEIPTS[:] = [pathlib.Path(p) for p in extras]
    out, cov, win = m.run()
    tiers = {k: v.get("n_tickets") for k, v in out["ticket_tables"].items() if k.startswith(("construction_floor_", "implied_floor_"))}
    legt = {k: v.get("n_legs") for k, v in out["leg_tables"].items()}
    return out, cov, tiers, legt, m
def ticket(m, tag):
    rows = m.load_jsonl(); recs, _ = m.load_receipts()
    for r in m.join_rows(rows, recs):
        if str(r.get("order_id")) == "TEST-" + tag:
            t = m.ticket_status(r); return dict(model_floor=t["model_floor"], unscoreable=t["unscoreable"], reasons=t["reasons"], implied=t["implied"], n_uncal_legs=t.get("n_uncal_legs"), cal_sources=t.get("cal_sources"))
v22 = os.path.join(HERE, "exp157_floor_tier_score_v2_2.py"); v23 = os.path.join(HERE, "exp157_floor_tier_score_v2_3.py")
_, c22, b22, l22, _ = run_scorer("v22b", v22, []); _, c23, b23, l23, _ = run_scorer("v23b", v23, [])
res = dict(note="scratch receipts in " + SCR, baseline=dict(v2_2=dict(coverage=c22, tiers=b22), v2_3=dict(coverage=c23, tiers=b23)), cases={})
for tag, sel, env, exp in cases:
    p = paths[tag]
    _, cc22, t22, lg22, m22 = run_scorer("v22_" + tag, v22, [p]); _, cc23, t23, lg23, m23 = run_scorer("v23_" + tag, v23, [p])
    d22 = {k: t22[k] - b22.get(k, 0) for k in t22 if t22[k] != b22.get(k, 0)}; d23 = {k: t23[k] - b23.get(k, 0) for k in t23 if t23[k] != b23.get(k, 0)}
    k22 = {k: lg22[k] - l22[k] for k in lg22 if lg22[k] != l22[k]}; k23 = {k: lg23[k] - l23[k] for k in lg23 if lg23[k] != l23[k]}
    tk22, tk23 = ticket(m22, tag), ticket(m23, tag)
    got = dict(scoreable=(tk23 is not None and not tk23["unscoreable"]), tier=("MISSING" if tk23 and tk23["model_floor"] is None else (f'{tk23["model_floor"]:.2f}' if tk23 else None)),
               n_uncal=(tk23 or {}).get("n_uncal_legs"), implied_none=(tk23 or {}).get("implied") is None, srcs=set((tk23 or {}).get("cal_sources") or {}))
    tier_delta_ok = (exp["tier"] == "MISSING" and d23.get("construction_floor_MISSING") == 1) or (exp["tier"] != "MISSING" and d23.get("construction_floor_" + exp["tier"]) == 1)
    uncal_tbl_ok = (d23.get("implied_floor_uncalibrated", 0) == (1 if exp["n_uncal"] > 0 else 0))
    ok = got == exp and tier_delta_ok and uncal_tbl_ok
    res["cases"][tag] = dict(expected=dict(exp, srcs=sorted(exp["srcs"])), got=dict(got, srcs=sorted(got["srcs"])), v2_2_tier_deltas=d22, v2_3_tier_deltas=d23, v2_2_leg_table_deltas={k: v for k, v in k22.items() if "ge_0.75" in k or "ge_0.70" in k},
                             v2_3_leg_table_deltas={k: v for k, v in k23.items() if "ge_0.75" in k or "ge_0.70" in k}, v2_2_ticket=tk22, v2_3_ticket=tk23, PASS=bool(ok))
res["all_pass"] = all(c["PASS"] for c in res["cases"].values())
res["existing_counts_unchanged"] = dict(n_settled_v2_2=c22["n_settled"], n_settled_v2_3=c23["n_settled"], n_in_window_v2_2=c22["n_in_window_dec3plus"], n_in_window_v2_3=c23["n_in_window_dec3plus"],
    n_with_construction_floor=(c22["n_with_construction_floor"], c23["n_with_construction_floor"]), n_unscoreable=(c22["n_unscoreable"], c23["n_unscoreable"]),
    construction_tiers_equal={k: (b22[k], b23[k]) for k in b22 if k.startswith("construction_floor_")}, implied_tiers_equal=all(b22[k] == b23[k] for k in b22 if k.startswith("implied_floor_")),
    uncalibrated_legs_in_existing=c23["n_uncalibrated_legs_v2_3"], cal_sources_existing=c23["cal_source_counts_legs_v2_3"])
json.dump(res, open(os.path.join(SCR, "exp157_v2_3_regression_result.json"), "w"), indent=1, default=str)
print(json.dumps({k: (v if k != "cases" else {t: dict(PASS=c["PASS"], got=c["got"], v22=c["v2_2_tier_deltas"], v23=c["v2_3_tier_deltas"]) for t, c in v.items()}) for k, v in res.items()}, indent=1, default=str))
