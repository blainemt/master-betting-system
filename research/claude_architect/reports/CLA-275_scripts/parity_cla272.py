#!/usr/bin/env python3
"""Row-by-row parity of the CLA-275 Python status against the executed jq sidecar of CLA-272
(shadow_hist_t60.jsonl, legs at tip - 60 min).
Usage: parity_cla272.py <S182 dir> <S272 dir> <runs.jsonl> <out.json>"""
import json
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import source_status as ss  # noqa: E402

S182, S272, RUNS, OUT = sys.argv[1:5]
Q, META = defaultdict(list), {}
with open(os.path.join(S182, "q.jsonl")) as fh:
    for ln in fh:
        r = json.loads(ln)
        Q[r["l"]].append(dict(t=r["t"], mg=r.get("mg"), a=r.get("a"), b=r.get("b"), cp=r.get("cp"),
                              mp=r.get("mp"), inj=r.get("inj"), tip=r.get("tip")))
        META[r["l"]] = (r["tk"], r["sd"], r["s"], r["tip"])
runs = ss.load_runs(RUNS)
labels = ss.player_labels(Q, lambda leg: META[leg][3] - 3600)
fields = ("phase", "quote_change_age_min", "look_age_min", "model_age_h", "trk_ask", "trk_bid", "p_ref",
          "last_change_kind", "inj_label", "cls", "prot_required", "player_key")
shared_flags = ("LOOK_STALE_90M", "NO_MODEL_P", "VOID_RISK_INJ", "NO_TRACKER_QUOTE", "QUOTE_SETTLING",
                "QUOTE_WIDE_5C", "MODEL_STALE_6H")
n = 0
mism, flag_mism, status_x, hint_x, ex = Counter(), Counter(), Counter(), Counter(), {}
with open(os.path.join(S272, "shadow_hist_t60.jsonl")) as fh:
    for ln in fh:
        v = json.loads(ln)
        leg = v["leg"]
        if leg not in META:
            mism["leg_missing_in_q"] += 1
            continue
        tk, sd, sp, tip = META[leg]
        m = ss.leg_status(tk, sd, tip - 3600, Q[leg], runs.get(sp, []), sport=sp,
                          player_label=labels.get(ss.player_key(tk)))
        n += 1
        for f in fields:
            a, b = v.get(f), m.get(f)
            tol = 0.1001 if f.endswith("_min") else (0.0101 if f == "model_age_h" else 1e-6)   # one rounding step
            ok = (a == b) or (isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) <= tol)
            if not ok:
                mism[f] += 1
                ex.setdefault(f, [leg, a, b])
        vf = set(v.get("flags") or []) | set(v.get("telemetry") or [])
        if "SPORT_NOT_TRACKED" in vf:
            vf.add("LOOK_STALE_90M")
        mf = set(m["flags"]) | set(m["telemetry"])
        for f in shared_flags:
            if (f in vf) != (f in mf):
                flag_mism[f] += 1
                ex.setdefault("flag_" + f, [leg, sorted(vf), sorted(mf)])
        status_x["%s|%s|%s" % (v["status"], m["status"], m["gate"])] += 1
        hint_x["%s|%s" % (v.get("builder_hint"), m["builder_hint"])] += 1
res = dict(rows_compared=n, field_mismatches=dict(mism), flag_mismatches=dict(flag_mism),
           status_cross_v3_mine_gate=dict(sorted(status_x.items())), hint_cross_v3_mine=dict(sorted(hint_x.items())),
           examples=ex)
with open(OUT, "w") as fh:
    json.dump(res, fh, indent=1)
print(json.dumps(res))
