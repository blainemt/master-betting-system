"""CLA-671 s3: build the unified placed-leg timing panel, Dec 1-26 (Dec 27+ sealed, never read).

Inputs (all sibling extracts, read-only):
  CLA-641_scripts/tl_lead.jsonl   Dec 1-25 ticket-legs with lead (CLA-641)
  CLA-650_scripts/j650.jsonl      Dec 26 ticket-legs (fill ask/bid, outcome y, ticket ts) - lead recomputed here
  CLA-641_scripts/tips.jsonl      game key -> start (tracker tip, PT string)
  CLA-407_scripts/kickoffs.jsonl  NFL kickoffs (true UTC epoch)
  CLA-638_scripts/path.jsonl      last pre-tip tracker quote per leg (aL/bL), non-PROT series only
  CLA-641_scripts/pl_join.jsonl   Dec 1-25 last pregame tracker mid at placement (mnow) and last pre-tip mid (mlast)

Output: CLA-671_scripts/panel671.jsonl, one row per ticket-leg:
  src, d, tk (ticket), m, s, sp, ser, g, a, hit, lead, prot, kg, pm_pre (pregame tracker mid, PROT mapped to twin), pm_src
"""
import json, datetime as dt, collections

R = "/workspace/master-betting/research/claude_architect/reports/"
OUT = R + "CLA-671_scripts/panel671.jsonl"
SEALED = ("26DEC27", "26DEC28", "26DEC29", "26DEC3")


def ep(s):
    if not s:
        return None
    s = s.replace("Z", "+00:00")
    try:
        x = dt.datetime.fromisoformat(s)
    except ValueError:
        return None
    if x.tzinfo is None:  # tracker tips without offset are PT
        x = x.replace(tzinfo=dt.timezone(dt.timedelta(hours=-8)))
    return x.timestamp()


def sealed(tkr):
    return any(t in tkr for t in SEALED)


tips = {}
for line in open(R + "CLA-641_scripts/tips.jsonl"):
    r = json.loads(line)
    tips[r["g"]] = ep(r["tip"])
kick = collections.defaultdict(list)
for line in open(R + "CLA-407_scripts/kickoffs.jsonl"):
    r = json.loads(line)
    kick[r["code"]].append(r["ko_utc"])

# pregame tracker mids: path.jsonl (last pre-tip quote) keyed ticker:side
pre_mid = {}
pre_age = {}
for line in open(R + "CLA-638_scripts/path.jsonl"):
    r = json.loads(line)
    if r.get("aL") is not None and r.get("bL") is not None:
        pre_mid[r["l"]] = (r["aL"] + r["bL"]) / 2.0
        pre_age[r["l"]] = r.get("ldL")   # minutes before start of that last pre-start quote


def twin(m):
    # *PROT series -> standard twin (CLA-303: PROT mid = standard mid)
    ser, rest = m.split("-", 1)
    if ser.endswith("PROT"):
        return ser[:-4] + "-" + rest
    return m


def game_key(m):
    p = m.split("-")
    return p[1] if len(p) > 1 else None


def start_of(g, t):
    if g in tips:
        return tips[g]
    code = g[7:] if g else ""
    cands = [k for k in kick.get(code, []) if t is not None and abs(k - t) < 172800]
    return cands[0] if cands else None


rows = []
n_seal = 0
for line in open(R + "CLA-641_scripts/tl_lead.jsonl"):
    r = json.loads(line)
    if r["d"] >= "2026-12-27" or sealed(r["m"]):
        n_seal += 1
        continue
    rows.append(dict(src="tl641", d=r["d"], tk=r["tk"], m=r["m"], s=r["s"], sp=r["sp"], ser=r["ser"], g=r["g"],
                     a=r["a"], hit=r["hit"], lead=r["lead"], prot=r["prot"], kg=r.get("kg"), ts=None))

for line in open(R + "CLA-650_scripts/j650.jsonl"):
    r = json.loads(line)
    if r.get("d") != "2026-12-26":
        continue
    if sealed(r["tk"]):
        n_seal += 1
        continue
    t = ep(r.get("ts"))
    g = r.get("game") or game_key(r["tk"])
    st = start_of(g, t)
    lead = None if (t is None or st is None) else round((st - t) / 60.0)
    sp = r.get("sport")
    rows.append(dict(src="j650_d26", d=r["d"], tk=r["ticket"], m=r["tk"], s=r["sd"], sp=("cbb" if sp == "ncaab" else sp),
                     ser=r["tk"].split("-")[0], g=g, a=r.get("a"), hit=r.get("y"), lead=lead,
                     prot=bool(r.get("prot")) or r["tk"].split("-")[0].endswith("PROT"), kg=None, ts=r.get("ts")))

# same-game count per ticket for Dec 26
kg = collections.Counter((x["tk"], x["g"]) for x in rows if x["src"] == "j650_d26")
for x in rows:
    if x["src"] == "j650_d26":
        x["kg"] = kg[(x["tk"], x["g"])]

# pregame mid: pl_join mnow (pregame tracker quote at/before placement) for Dec 1-25; path.jsonl last pre-tip mid otherwise
plj = {}
for line in open(R + "CLA-641_scripts/pl_join.jsonl"):
    r = json.loads(line)
    plj[(r["tk"], r["m"], r["s"])] = r
for x in rows:
    pm, srcm, pa = None, None, None
    j = plj.get((x["tk"], x["m"], x["s"]))
    if j is not None and j.get("mlast") is not None:
        pm, srcm, pa = j["mlast"], "pl_join_mlast", j.get("tlast")
    else:
        k = twin(x["m"]) + ":" + x["s"]
        if k in pre_mid:
            pm, srcm, pa = pre_mid[k], ("path_twin" if twin(x["m"]) != x["m"] else "path"), pre_age.get(k)
    x["pm_age_min"] = pa
    x["pm_pre"] = pm          # last PRE-TIP mid: valid as-of input only for in-play legs (lead < 0)
    x["pm_src"] = srcm
    x["mnow"] = j.get("mnow") if j is not None else None   # tracker mid at/before placement (pregame-safe)

# posted multiple per ticket (only when every leg has an ask)
byt = collections.defaultdict(list)
for x in rows:
    byt[x["tk"]].append(x)
for tk, L in byt.items():
    if all(l["a"] is not None for l in L):
        prod = 1.0
        for l in L:
            prod *= l["a"]
        post = 1.0 / prod if prod > 0 else None
    else:
        post = None
    for l in L:
        l["posted"] = post
        l["nl"] = len(L)

with open(OUT, "w") as f:
    for x in rows:
        f.write(json.dumps(x) + "\n")
c = collections.Counter((x["src"], x["lead"] is not None, x["lead"] is not None and x["lead"] < 0) for x in rows)
print("rows", len(rows), "sealed skipped", n_seal)
print(c)
print("pm coverage", collections.Counter((x["src"], x["pm_src"]) for x in rows))
print("d26 sports with lead", collections.Counter((x["sp"], x["lead"] is not None) for x in rows if x["src"] == "j650_d26"))
