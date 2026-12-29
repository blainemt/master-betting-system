#!/usr/bin/env python3
"""CLA-333: score a slate's pregame crews with the CLA-238 (NBA) and CLA-246 (NHL) ports and
apply the CLA-333 rule layer. Pre-game inputs only; no result is read.

Run:  python3 -B today.py 2026-12-27
"""
import json
import sys
import datetime

sys.dont_write_bytecode = True
R = "/workspace/master-betting/research/claude_architect/reports"
ROOT = "/workspace/master-betting"
sys.path.insert(0, R + "/CLA-238_scripts")
sys.path.insert(0, R + "/CLA-246_scripts")
sys.path.insert(0, R + "/CLA-333_scripts")
import crew_whistle as cw            # noqa: E402
import nhl_ref_whistle as nw         # noqa: E402
import crew_rules as cr              # noqa: E402


def jl(p):
    out = []
    with open(p) as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def main(slate):
    ctx = json.load(open("%s/research/context/%s.json" % (ROOT, slate)))
    gen = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    snaps = [r for r in jl(R + "/CLA-238_scripts/crew_nba.jsonl") if r.get("kind") == "snap"]
    nba = [g for g in cw.stage_c(snaps, cw.context_rows(ctx), gen) if g["sport"] == "NBA"]
    nhl_rows = jl(R + "/CLA-246_scripts/ref_asof.jsonl") + nw.parse_context(ctx) + [{"kind": "clock", "generated_at_utc": gen}]
    nhl = nw.shadow_games(nhl_rows)
    out = []
    for g in nba:
        row = cr.game_rule_row("NBA", g["game_key"], g["slate_date"], g["status"], g["usable_prebet"], g.get("cw_z"),
                               g.get("flags") or [], crew=g.get("crew_names"), state_age_days=g.get("state_age_days"),
                               bp88_veto=g.get("bp88_nba_fast_pace_veto"), generated_at_utc=gen)
        out.append(row)
    for g in nhl:
        row = cr.game_rule_row("NHL", g["game_key"], g["slate_date"], g["status"], g["usable_prebet"], g.get("ref_z"),
                               g.get("flags") or [], crew=g.get("ref_names"), state_age_days=g.get("ref_state_age_days"),
                               bp88_veto=g.get("prod_veto_would_fire"), generated_at_utc=gen)
        out.append(row)
    with open("%s/CLA-333_scripts/shadow_crew_rules_games_%s.jsonl" % (R, slate), "w") as f:
        for r in out:
            f.write(json.dumps(r) + "\n")
    for r in out:
        print(json.dumps({k: r[k] for k in ("sport", "game_key", "crew", "crew_status", "usable_prebet", "whistle_z",
                                              "whistle_bucket", "state_age_days", "bp88_veto_fires", "rule_codes",
                                              "leg_action", "booster_action")}))
    print(json.dumps({"games": len(out), "nba": len(nba), "nhl": len(nhl),
                      "usable": sum(1 for r in out if r["usable_prebet"]),
                      "high": sum(1 for r in out if r["whistle_bucket"] == "HIGH"),
                      "low": sum(1 for r in out if r["whistle_bucket"] == "LOW")}))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "2026-12-27")
