"""CLA-419 stage 2: attach strictly-prior assist features to every placed assists leg.

Inputs: stage-1 ast_legs.jsonl; CLA-140 pg140.jsonl (box + on-floor teammate shots per player-game) and
feat140.jsonl (potential-assist twins); CLA-230 tgt230.jsonl (lost-target share prev.tos).
Output: ast_legs_feat.jsonl.

As-of rule: every feature uses only player-games with Pacific date < the leg's game date. The realised
fields (ast, min, team on-floor makes tonight) are kept separately with an r_ prefix for the post-mortem only.
"""
import json, re, os, unicodedata, collections, math

ROOT = "/workspace/master-betting/"
R = ROOT + "research/claude_architect/reports/"
OUT = os.path.dirname(os.path.abspath(__file__)) + "/"
MO = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z]", "", s).upper()


def key_from_name(n, team):
    parts = (n or "").replace(".", " ").split()
    suf = {"JR", "SR", "II", "III", "IV"}
    parts = [p for p in parts if norm(p) not in suf]
    if len(parts) < 2:
        return None
    return team + norm(parts[0])[0] + norm("".join(parts[1:]))


def key_from_tok(tok, game):
    # tok like CHIJGIDDEY3 or LACMSTRUSSF ; team code is a prefix matching one of the two game teams
    teams_blob = game[7:] if game else ""
    t = re.sub(r"\d+$", "", tok)
    t = re.sub(r"(PG|SG|SF|PF|C|G|F)$", "", t) if not tok[-1].isdigit() else t
    return t


pg = []
with open(R + "CLA-140_scripts/pg140.jsonl") as fh:
    for line in fh:
        pg.append(json.loads(line))
byid = collections.defaultdict(list)
for r in pg:
    byid[r["id"]].append(r)
for v in byid.values():
    v.sort(key=lambda r: r["dt"])
names = {}
for r in pg:
    k = key_from_name(r["n"], r["t"])
    if k:
        names.setdefault(k, set()).add(r["id"])
games_on_disk = collections.defaultdict(set)  # team -> set of dates on disk
for r in pg:
    games_on_disk[r["t"]].add(r["d"])

f140 = {}
with open(R + "CLA-140_scripts/feat140.jsonl") as fh:
    for line in fh:
        d = json.loads(line)
        f140[(d["id"], d["d"])] = d
t230 = {}
with open(R + "CLA-230_scripts/tgt230.jsonl") as fh:
    for line in fh:
        d = json.loads(line)
        t230[(d["id"], d["d"])] = d


def gdate(dn):
    return "2026-%02d-%02d" % ((dn // 100) % 100, dn % 100)


def asof(pid, date):
    h = [r for r in byid.get(pid, []) if r["d"] < date]
    cur = [r for r in byid.get(pid, []) if r["d"] == date]
    w = h[-20:]
    out = {"np": len(h), "n20": len(w)}
    if w:
        out["m20"] = sum(r["ast"] for r in w) / len(w)
        out["min20"] = sum(r["min"] for r in w) / len(w)
        out["m10"] = sum(r["ast"] for r in h[-10:]) / len(h[-10:])
        out["min5"] = sum(r["min"] for r in h[-5:]) / len(h[-5:])
        out["last"] = h[-1]["d"]
        # empirical hit rate of rung over the window
        out["w_ast"] = [r["ast"] for r in w]
        tm = sum(sum(r["c"].get(t + "m", 0) for t in "3RMP") for r in w)
        out["ash20"] = (sum(r["ast"] for r in w) / tm) if tm else None  # share of on-floor teammate makes
        fga = sum(r["fga"] + 0.44 * r["fta"] + r["tov"] for r in w)
        out["a2p_box"] = sum(r["ast"] for r in w) / max(1, sum(r["ast"] for r in w) + fga)
        # own potential-assist twin over the window (CLA-140 definition, types 3/R/M):
        # pa = sum_t A_t * ta_t / tm_t, i.e. assists scaled up to the teammate attempts they would
        # have been on if the teammate shot had been missed at the same rate.
        pa = 0.0
        for t in ("3", "R", "M"):
            A = sum(r["c"].get("A" + t, 0) for r in w)
            ta = sum(r["c"].get(t + "a", 0) for r in w)
            tmk = sum(r["c"].get(t + "m", 0) for r in w)
            if tmk > 0:
                pa += A * ta / tmk
        out["pa20"] = pa / len(w)
        out["pa36"] = 36 * pa / max(1, sum(r["min"] for r in w))
        out["conv20"] = (sum(r["ast"] for r in w) / pa) if pa > 0 else None
        out["ta_pm"] = sum(sum(r["c"].get(t + "a", 0) for t in "3RMP") for r in w) / max(1, sum(r["min"] for r in w))
        if len(w) >= 2:
            m = out["m20"]
            out["sd20"] = math.sqrt(sum((r["ast"] - m) ** 2 for r in w) / (len(w) - 1))
    if cur:
        c = cur[0]
        tm = sum(c["c"].get(t + "m", 0) for t in "3RMP")
        ta = sum(c["c"].get(t + "a", 0) for t in "3RMP")
        out.update({"r_ast": c["ast"], "r_min": c["min"], "r_tm": tm, "r_ta": ta, "r_start": c["st"]})
    return out


legs = [json.loads(l) for l in open(OUT + "ast_legs.jsonl")]
miss_id = 0
with open(OUT + "ast_legs_feat.jsonl", "w") as fo:
    for L in legs:
        date = gdate(L["d"])
        pid = L.get("pid")
        how = "pid" if pid else None
        if not pid and L.get("ptok"):
            k = key_from_tok(L["ptok"], L["game"])
            ids = names.get(k)
            if ids and len(ids) == 1:
                pid = list(ids)[0]; how = "tok"
        if not pid:
            miss_id += 1
        L["pid2"] = pid; L["join"] = how; L["gdate"] = date
        if pid:
            a = asof(pid, date)
            L.update({"f_" + k: v for k, v in a.items() if not k.startswith("r_")})
            L.update({k: v for k, v in a.items() if k.startswith("r_")})
            ff = f140.get((pid, date))
            if ff:
                for k in ("pa36", "conv20", "xconv", "luck20", "luck10", "luck5", "a2p", "ash", "mix3", "r36", "sdA", "l3", "str"):
                    L["t_" + k] = ff.get(k)
                L["r_epm"] = ff.get("epm"); L["r_epa"] = ff.get("epa")
            tt = t230.get((pid, date))
            if tt:
                L["t_tos"] = tt["prev"]["tos"]; L["t_top1"] = tt.get("top1"); L["t_hhi"] = tt.get("hhi")
            # staleness: team games on disk between player's last game and this date
            team = L.get("pteam")
            if not team and L.get("f_last"):
                team = next((r["t"] for r in byid[pid] if r["d"] == L["f_last"]), None)
            L["team"] = team
            if team:
                L["has_box_today"] = date in games_on_disk[team]
        fo.write(json.dumps(L) + "\n")
print("legs", len(legs), "no player id", miss_id)
