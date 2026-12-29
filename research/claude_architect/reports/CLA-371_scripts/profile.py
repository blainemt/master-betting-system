"""CLA-371 profile of on-disk extracts (read-only). No database access."""
import json, collections, sys
from pathlib import Path

R = Path("/workspace/master-betting/research/claude_architect/reports")

def rows(p):
    with open(p) as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)

def prof_stage1():
    c = collections.Counter(); src = collections.Counter(); sl = collections.Counter(); st = collections.Counter()
    n = 0
    for r in rows(R / "CLA-268_scripts/stage1_legs_panel.jsonl"):
        n += 1
        c[(r.get("sport"), r.get("cls"))] += 1
        src[r.get("source")] += 1
        sl[r.get("slate")] += 1
        st[r.get("status")] += 1
    print("stage1 rows", n); print("source", src); print("status", st)
    print("slates", sorted(sl.items())[:3], "...", sorted(sl.items())[-3:], len(sl))
    for k, v in sorted(c.items(), key=lambda x: -x[1])[:30]:
        print(" ", k, v)

def prof_tickets():
    cls = collections.Counter(); pd = collections.Counter(); n = 0
    for t in rows(R / "CLA-361_scripts/tickets.jsonl"):
        n += 1; pd[t["pd"]] += 1
        for l in t["legs"]:
            cls[(l["sp"], l["cls"])] += 1
    print("tickets", n, sorted(pd.items()))
    for k, v in sorted(cls.items(), key=lambda x: -x[1])[:30]:
        print(" ", k, v)

def prof_dabble():
    keys = collections.Counter(); sizes = collections.Counter(); dates = collections.Counter(); psrc = collections.Counter(); lg = collections.Counter(); coh = collections.Counter()
    n = 0
    for r in rows(R / "CLA-088_scripts/legs_all.jsonl"):
        n += 1
        for k in r: keys[k] += 1
        sizes[r.get("size")] += 1; dates[r.get("date")] += 1; psrc[r.get("psrc")] += 1; lg[r.get("lg")] += 1; coh[r.get("cohort")] += 1
    print("dabble rows", n); print("keys", keys); print("sizes", sizes); print("psrc", psrc); print("lg", lg); print("cohort", coh)
    print("dates", sorted(dates.items()))

def prof_shadow():
    c = collections.Counter(); n = 0
    for r in rows(R / "CLA-360_scripts/shadow_legs_2026-12-27_1157.jsonl"):
        n += 1; c[(r["sport"], r["leg_type"], r["tier"])] += 1
    print("shadow", n)
    for k, v in sorted(c.items(), key=lambda x: -x[1]):
        print(" ", k, v)

if __name__ == "__main__":
    {"s": prof_stage1, "t": prof_tickets, "d": prof_dabble, "h": prof_shadow}[sys.argv[1]]()
