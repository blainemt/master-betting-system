#!/usr/bin/env python3
"""Aggregate AFL-4 (spec AFL-3 priced tail + piecewise calibration) shard results."""
import json, math, sys
from pathlib import Path
import numpy as np

BASE = Path("/workspace/master-betting/research/agent37_fleet/outputs/afl3_priced_tail_and_piecewise_cal")
srcs = [Path(p) for p in sys.argv[1:]]

def load_results():
    res = {}
    for src in srcs:
        summ = src / "summary.json"
        names = {}
        if summ.exists():
            sj = json.loads(summ.read_text())
            for j in sj.get("jobs", sj.get("results", [])) or []:
                pass
        for d in sorted(src.iterdir()):
            if not d.is_dir():
                continue
            rj = list(d.rglob("result.json"))
            if not rj:
                continue
            r = json.loads(rj[0].read_text())
            s = int(r.get("shard", -1))
            # later sources (retries) override earlier
            if s in res and r.get("status") != "ok" and res[s].get("status") == "ok":
                continue
            res[s] = r
            res[s]["_dir"] = str(d)
            for extra in ("team_map.json", "join_coverage.json"):
                for f in d.rglob(extra):
                    res[s]["_" + extra] = json.loads(f.read_text())
    return res

def bh(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * n / rank)
        q[i] = prev
    return q

def main():
    res = load_results()
    ok = [s for s, r in res.items() if r.get("status") == "ok"]
    bad = [s for s in range(42) if s not in ok]
    cands = []
    for s in sorted(res):
        r = res[s]
        for c in r.get("candidates") or []:
            c = dict(c)
            c["shard"] = s
            cands.append(c)
    tested = [c for c in cands if c.get("p") is not None and np.isfinite(c.get("p"))]
    m = len(tested)
    if m:
        q = bh([c["p"] for c in tested])
        for c, qq in zip(tested, q):
            c["bh_q"] = float(qq)
            c["bonferroni_pass"] = bool(c["p"] * m <= 0.05)
            c["bonferroni_p"] = float(min(1.0, c["p"] * m))
    alpha_bonf = 0.05 / m if m else None
    for c in cands:
        reasons = []
        tg, td = c.get("t_game"), c.get("t_date")
        eff = c.get("effect")
        if c.get("shadow_only"):
            reasons.append("shadow_only")
        if c.get("not_promotable_reason"):
            reasons.append(c["not_promotable_reason"])
        if eff is None:
            reasons.append("no_forward_effect")
        elif eff <= 0:
            reasons.append("effect_not_positive")
        if tg is None or td is None:
            reasons.append("missing_clustered_t")
        else:
            if tg < 3.0:
                reasons.append("t_game<3")
            if td < 3.0:
                reasons.append("t_date<3")
        if (c.get("n_games") or 0) < 30:
            reasons.append("forward_games<30")
        if (c.get("n_dates") or 0) < 5:
            reasons.append("forward_dates<5")
        if c.get("bh_q") is None:
            reasons.append("no_forward_p")
        else:
            if c["bh_q"] > 0.05:
                reasons.append("BH_q>0.05")
            if not c.get("bonferroni_pass"):
                reasons.append("bonferroni_fail")
        if c.get("numerical_artifact"):
            reasons.append("numerical_artifact_<1e-6")
        if c.get("zero_variance"):
            reasons.append("zero_variance")
        if c.get("degenerate_100pct_hit"):
            reasons.append("degenerate_100pct_hit")
        if c.get("descriptive"):
            reasons.append("descriptive_only")
        c["mechanical_pass"] = not reasons
        c["fail_reasons"] = reasons
        c["promoted"] = False  # set after caveat audit
    # write per-shard dirs
    for s in sorted(res):
        d = BASE / f"{s:03d}"
        d.mkdir(parents=True, exist_ok=True)
        r = {k: v for k, v in res[s].items() if not k.startswith("_")}
        (d / "result.json").write_text(json.dumps(r, indent=1, default=str))
    # team map + join coverage
    tm = {}
    jc = {}
    for s, r in res.items():
        if "_team_map.json" in r:
            t = r["_team_map.json"]
            tm.update(t.get("team_map", {}))
            for k, v in (t.get("unmapped") or {}).items():
                if v:
                    tm.setdefault("unmapped", {})[k] = v
        if "join_coverage" in r:
            jc[f"shard_{s:03d}"] = r["join_coverage"]
    tm.setdefault("unmapped", {})
    (BASE / "team_map.json").write_text(json.dumps(tm, indent=1))
    (BASE / "join_coverage.json").write_text(json.dumps(jc, indent=1))
    (BASE / "candidates.json").write_text(json.dumps({"n_candidates": len(cands), "n_with_forward_p": m,
        "bonferroni_alpha": alpha_bonf, "candidates": cands}, indent=1, default=str))
    summary = {"shards_ok": sorted(ok), "shards_not_ok": bad, "n_ok": len(ok),
               "n_candidates": len(cands), "n_with_forward_p": m, "bonferroni_alpha": alpha_bonf,
               "mechanical_pass": [c["candidate"] for c in cands if c["mechanical_pass"]],
               "mechanical_pass_non_shadow": [c["candidate"] for c in cands if c["mechanical_pass"] and not c.get("shadow_only")],
               "gid_overlap": {f"{s:03d}": res[s].get("gid_overlap_train_forward") for s in sorted(res)},
               "shard_status": {f"{s:03d}": res[s].get("status") for s in sorted(res)},
               "shard_elapsed_sec": {f"{s:03d}": res[s].get("elapsed_sec") for s in sorted(res)}}
    (BASE / "summary.json").write_text(json.dumps(summary, indent=1, default=str))
    print(json.dumps({k: summary[k] for k in ("n_ok", "shards_not_ok", "n_candidates", "n_with_forward_p", "mechanical_pass", "mechanical_pass_non_shadow")}, indent=1))

if __name__ == "__main__":
    main()
