"""CLA-594 stage 3: when does the final-week implied-team-total movement happen,
QB-change team-games vs others; snapshot cadence by season (staleness floor of our own archive)."""
import json, statistics as st, collections

D = "/workspace/master-betting/research/claude_architect/reports/CLA-594_scripts/"


def itt(home, sp, tl):
    return tl / 2 - sp / 2 if home else tl / 2 + sp / 2


def main():
    L = {}
    for l in open(D + "nfl_lines_v2.jsonl"):
        r = json.loads(l)
        if "g" in r and r.get("hs") is not None:
            L[r["g"]] = r
    TG = [json.loads(l) for l in open(D + "team_game_moves.jsonl")]
    out = collections.defaultdict(lambda: collections.defaultdict(list))
    for t in TG:
        r = L[t["g"]]
        home = t["tm"] == r["home"]
        p = [(h, itt(home, sp, tl)) for h, sp, tl in r["path"] if h < 168 and sp is not None and tl is not None]
        if len(p) < 3:
            continue
        tot = sum(abs(b[1] - a[1]) for a, b in zip(p, p[1:]))
        net = p[-1][1] - p[0][1]
        grp = "qchg" if t["qchg"] else "other"
        out[grp]["tot"].append(tot)
        out[grp]["net"].append(abs(net))
        if tot == 0:
            continue
        for H in (40, 12, 2):
            late = sum(abs(b[1] - a[1]) for a, b in zip(p, p[1:]) if b[0] < H)
            out[grp][H].append(late / tot)
    res = {}
    for k, v in out.items():
        res[k] = dict(n=len(v["tot"]), median_path_move=round(st.median(v["tot"]), 2), mean_abs_net_week_move=round(st.mean(v["net"]), 3),
                      share_after=dict((str(H), round(st.mean(v[H]), 3)) for H in (40, 12, 2)))
    cad = {}
    for s in (2024, 2025, 2026):
        c = [sum(1 for h, _, _ in r["path"] if h < 24) for r in L.values() if r["s"] == s]
        c2 = [sum(1 for h, _, _ in r["path"] if 0.5 < h < 6) for r in L.values() if r["s"] == s]
        last = [r["path"][-2][0] if len(r["path"]) > 1 else None for r in L.values() if r["s"] == s]
        cad[str(s)] = dict(games=len(c), median_snaps_lt24h=st.median(c), median_snaps_0_5_to_6h=st.median(c2),
                           median_h_of_second_last_snap=round(st.median([x for x in last if x is not None]), 2))
    res["cadence"] = cad
    json.dump(res, open(D + "results_s3.json", "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
