"""CLA-639 p5: did the GB-145 RFQ makers change their ratio to the same-second ask product once
base games went in play? Input CLA-265_scripts/stage_a_rfq_obs.jsonl (40 RFQs, Dec 26 17:06-17:19 PT).
Three of four base games (DET@CHI, PHX@DAL, WSH@MIN) started about 17:10-17:15 PT (CLA-076 note,
from research/live_game/capture/2026-12-26.jsonl). We split at 17:11:00 and also report each row so the
cut can be checked."""
import json, statistics

R = "/workspace/master-betting/research/claude_architect/reports/"
OUT = R + "CLA-639_scripts/"
obs = [json.loads(l) for l in open(R + "CLA-265_scripts/stage_a_rfq_obs.jsonl")]
CUT = 17 * 3600 + 11 * 60
rows = []
for o in obs:
    best = o.get("ln_rho_best")
    ref = [m for m in o.get("makers", []) if m["m"] == "3bfc7aa4"]
    rows.append({"hms": o["hms"], "name": o["name"], "base": o["is_base"], "sg": o["same_game"], "n_real": o["n_real_quotes"],
                 "ln_rho_best": None if best is None else round(best, 4), "best_maker": o.get("best_maker"),
                 "ref_ln_rho": round(ref[0]["ln_rho"], 4) if ref else None,
                 "post": o["t"] >= CUT, "max_add_ask": o.get("max_add_ask")})


def summ(sel):
    v = [r["ref_ln_rho"] for r in sel if r["ref_ln_rho"] is not None]
    b = [r["ln_rho_best"] for r in sel if r["ln_rho_best"] is not None]
    nq = [r["n_real"] for r in sel]
    return {"n": len(sel), "ref_quoted": len(v), "ref_median": round(statistics.median(v), 4) if v else None,
            "best_median": round(statistics.median(b), 4) if b else None,
            "mean_real_quotes": round(sum(nq) / len(nq), 2) if nq else None}

out = {"rows": rows}
for nm, f in (("base", lambda r: r["base"]), ("indep_add", lambda r: not r["base"] and not r["sg"]), ("same_game_add", lambda r: r["sg"])):
    out[nm] = {"pre": summ([r for r in rows if f(r) and not r["post"]]), "post": summ([r for r in rows if f(r) and r["post"]])}
json.dump(out, open(OUT + "p5_out.json", "w"), indent=1)
for r in rows:
    print(r)
print(json.dumps({k: v for k, v in out.items() if k != "rows"}, indent=1))
