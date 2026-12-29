"""CLA-616 p6: replay the prototype gate over the graded panel (parity with p3), and Dabble class check.
Writes shadow_replay616.jsonl and res616_replay.json."""
import json, math, collections, sys
D = "/workspace/master-betting/research/claude_architect/reports/CLA-616_scripts/"
sys.path.insert(0, D)
import cla616_pp1_live_gate as gate

J = [json.loads(l) for l in open(D + "j616.jsonl")]
L = {}
for l in open(D + "live616.jsonl"):
    x = json.loads(l)
    L[(x["gid"], x["pid"], x["k"], x["chk"])] = x
TR = [r for r in J if r["src"] in ("trk_dec03_21", "ft_dec26") and r.get("path")]
out = open(D + "shadow_replay616.jsonl", "w")
cnt = collections.Counter(); notes = collections.Counter(); live_diff = []
for r in TR:
    p = r["path"]
    bk = None
    if r.get("dk") and r.get("st"):
        dk = r["dk"]
        # DraftKings "close" is a near-tip snapshot (CLA-113): stamp it 5 min before tip
        bk = {"snap_utc": p["tip"] - 300, "book_last_update_utc": p["tip"] - 300, "total_open_eff": dk["to"], "total_now_eff": dk["tc"],
              "home_p_open": dk["po"], "home_p_now": dk["pc"], "is_home": r["st"]["side"] == "home"}
    leg = {"sport": "nhl", "series": r["leg"].split("-")[0], "ticker": r["leg"].split(":")[0], "side": r["sd"], "stat": r["stat"],
           "k": r["k"], "team": r["team"], "game_id": r["gid"], "player_id": (r.get("st") or {}).get("pid"), "slate_date": r["d"],
           "pp": {"cls": r["cls"], "sh10": r["sh10"], "unit_key": r["unit"], "role_change": r["rc"]},
           "quote": {"bid": p["bid_last"], "ask": p["ask_last"], "t_last": p["t_last"], "mid_t6": p["mid_t6"], "mid_first": p["mid_first"]},
           "books": bk, "news": {"goalies_confirmed": True, "mates_out": (r.get("st") or {}).get("mates_out")}}
    row = gate.evaluate(leg, now_utc=p["tip"] - 60)
    # live parity at P2
    st = r.get("st")
    if st and r["sd"] == "no" and r["stat"] == "points":
        key = (r["gid"], st["pid"], r["k"], 2)
        if key in L:
            pl = gate.live_reprice_no(row["p_book"], r["k"], sum(st["pts"][:2]), 2)
            live_diff.append(abs(pl - L[key]["p"]))
    row["y"] = r["y"]
    out.write(json.dumps(row) + "\n")
    cnt[row["verdict"]] += 1
    for n in row["notes"]:
        notes[n] += 1
out.close()
res = {"verdicts": dict(cnt), "notes": dict(notes), "live_parity_n": len(live_diff), "live_parity_maxabs": max(live_diff) if live_diff else None}
# Dabble NHL legs (CLA-152 dabble.jsonl): hit vs model by class, side, half
Dd = [json.loads(l) for l in open("/workspace/master-betting/research/claude_architect/reports/CLA-152_scripts/dabble.jsonl")]
cells = collections.defaultdict(list)
for x in Dd:
    f = x.get("f") or {}
    c = gate.pp_class(f.get("sh10"), f.get("rk5"), f.get("na"))
    if x.get("pm") is None or x.get("hit") is None:
        continue
    half = "early" if x["date"] < "2026-11-25" else "late"
    for key in ((x["stat"], x["side"], c), (x["stat"], x["side"], c, half)):
        cells["|".join(key)].append(x)
dab = {}
for k, v in sorted(cells.items()):
    n = len(v)
    dab[k] = {"n": n, "hit": round(100 * sum(x["hit"] for x in v) / n, 1), "pm": round(100 * sum(x["pm"] for x in v) / n, 1),
              "res": round(100 * sum(x["hit"] - x["pm"] for x in v) / n, 1),
              "se": round(100 * math.sqrt(sum((x["hit"] - x["pm"]) ** 2 for x in v)) / n, 1)}
res["dabble"] = dab
res["dabble_dates"] = [min(x["date"] for x in Dd), max(x["date"] for x in Dd)]
json.dump(res, open(D + "res616_replay.json", "w"), indent=1)
print(json.dumps({k: res[k] for k in ("verdicts", "notes", "live_parity_n", "live_parity_maxabs", "dabble_dates")}))
for k, v in dab.items():
    if v["n"] >= 15:
        print(k, v)
