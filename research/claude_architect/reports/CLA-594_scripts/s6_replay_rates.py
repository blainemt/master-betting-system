"""CLA-594 stage 6: how often would G1/G2 fire on history (build horizon = last snapshot >= 2 h before kick)."""
import json

D = "/workspace/master-betting/research/claude_architect/reports/CLA-594_scripts/"


def main():
    TG = [json.loads(l) for l in open(D + "team_game_moves.jsonl")]
    n = len(TG)
    itt_b = sum(abs(r["itt_c"] - r["itt_b"]) >= 1.0 for r in TG)
    itt_e = sum(abs(r["itt_c"] - r["itt_e"]) >= 1.0 for r in TG)
    q = sum(r["qchg"] for r in TG)
    jump = sum(r["jump"] >= 2.5 for r in TG)
    by_s = {}
    for s in (2024, 2025, 2026):
        x = [r for r in TG if r["s"] == s]
        by_s[str(s)] = dict(team_games=len(x), g2_itt_build=sum(abs(r["itt_c"] - r["itt_b"]) >= 1.0 for r in x),
                            g1_qchg=sum(r["qchg"] for r in x))
    res = dict(team_games=n, g2_itt_ge1_build_to_close=itt_b, g2_itt_ge1_early_to_close=itt_e, g1_listed_starter_changed=q,
               season_path_jump_ge2_5=jump, by_season=by_s)
    json.dump(res, open(D + "results_s6.json", "w"), indent=1)
    print(res)


if __name__ == "__main__":
    main()
