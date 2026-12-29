"""CLA-144: list the points NO legs at rung 35+ and verify grading against the box score."""
import json
import re
import numpy as np
import pandas as pd

OUT = "/workspace/master-betting/research/claude_architect/reports/CLA-144_scripts/"
pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 200)


def nk(s):
    return re.sub(r"[^a-z]", "", (s or "").lower())


L = pd.read_csv(OUT + "legs144.csv", dtype={"gid": str})
pts = {}
with open(OUT + "feat144.jsonl") as f:
    for line in f:
        r = json.loads(line)
        if r["se"] == "2627":
            pts[(r["g"], nk(r.get("nm")))] = r["pts"]
L["pts"] = [pts.get((g, n)) for g, n in zip(L.gid, L.nk)]
P = L[L.market == "player_points"].copy()
P["chk"] = np.where(P.side == "no", (P.pts < P.thr).astype(int), (P.pts >= P.thr).astype(int))
print("points legs", len(P), "grade agrees with box", int((P.chk == P.hit).sum()))
N = P[(P.side == "no") & (P.thr >= 35)].sort_values(["sd", "player"])
print(N[["sd", "player", "thr", "ask", "bid", "cp", "mp", "mu", "sca_sh", "pts", "hit"]].round(3).to_string(index=False))
print("all thr>=35 NO legs", len(N), "hit", N.hit.mean().round(4), "ask", N.ask.mean().round(4))
A = N[N.ask >= 0.90]
print("ask>=0.90:", len(A), "hits", int(A.hit.sum()), "dates", A.sd.nunique(), "players", A.player.nunique())
# all asks by thr for NO side, any creation band
for thr in (20, 25, 30, 35, 40):
    S = P[(P.side == "no") & (P.thr == thr)]
    if len(S):
        print("NO thr", thr, "n", len(S), "ask", S.ask.mean().round(4), "hit", S.hit.mean().round(4), "dates", S.sd.nunique())
# YES side at 35+/30+ for the same players (mirror)
Y = P[(P.side == "yes") & (P.thr >= 30)]
print("YES thr>=30 legs", len(Y), "ask", Y.ask.mean().round(4) if len(Y) else None, "hit", Y.hit.mean().round(4) if len(Y) else None)
