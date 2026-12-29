"""CLA-762 pass 2b analysis (read-only; derived JSONL inputs only; no database).

A. NCAAF bowl ladders: semantics check, settle test, family calibration, kappa, walk-forward Brier.
B. NFL *PROT YES: per-game attribution and leave-one-game-out.
C. Team-label fix for same-game pair coupling (placed legs, tracker NHL legs).
D. Port executed on placed legs: flag counts and gaps by sport.
E. Walk-forward (h1 fit -> h2 test) Brier: raw mid vs per sport x family offset, placed legs.
Outputs: p2b_results.json, p2b_ledger.jsonl, shadow_cla762_p2b_legs.jsonl
"""
import json, math, os, re, sys, collections
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
REP = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import cla762_xsport_gate as G  # noqa: E402

R = {}
LEDGER = []


def cz(rows, pk="p", yk="y", gk="g"):
    """unique-row hit, mean p, gap (pp), game-clustered z, Brier."""
    if not rows:
        return {"n": 0}
    res = collections.defaultdict(float)
    for r in rows:
        res[r[gk]] += r[yk] - r[pk]
    den = math.sqrt(sum(v * v for v in res.values()))
    n = len(rows)
    hit = sum(r[yk] for r in rows) / n
    mp = sum(r[pk] for r in rows) / n
    br = sum((r[yk] - r[pk]) ** 2 for r in rows) / n
    return {"n": n, "games": len(res), "hit": round(hit, 4), "mid": round(mp, 4),
            "gap_pp": round(100 * (hit - mp), 2),
            "z": round(sum(res.values()) / den, 2) if den > 0 else None, "brier": round(br, 5)}


def led(name, c):
    if c.get("z") is not None:
        LEDGER.append({"cell": name, "n": c["n"], "games": c.get("games"), "gap_pp": c.get("gap_pp"), "z": c["z"]})
    return c


def kappa(rows, pk="p", yk="y"):
    n = len(rows)
    if n == 0:
        return None
    h = sum(r[yk] for r in rows) / n
    m = sum(r[pk] for r in rows) / n
    if h <= 0 or h >= 1:
        return None
    return round(math.log(h) / math.log(m), 3)


# ======================================================================= A. NCAAF
paths = [json.loads(l) for l in open(HERE + "/ncaaf762_paths.jsonl")]
FAM = {"KXNCAAFGAME": "ML", "KXNCAAFSPREAD": "SPREAD", "KXNCAAFTOTAL": "TOTAL", "KXNCAAFTEAMTOTAL": "TEAMTOTAL"}
H_SPLIT = datetime(2026, 12, 20, 8, 0, tzinfo=timezone.utc).timestamp()  # h1: games before Dec 20 PT


def tight(q, wmax):
    return [(t, m, w) for t, m, w, b in q if w <= wmax + 1e-9 and b >= 0.0 - 1e-9 and 0 < m < 1]


A = {}
for wmax in (0.05, 0.08):
    # A1. semantics check: last pregame tight YES mid, by decile
    dec = collections.defaultdict(list)
    for p in paths:
        q = tight(p["pre"], wmax)
        if not q:
            continue
        m = q[-1][1]
        dec[min(9, int(m * 10))].append({"p": m, "y": p["y"], "g": p["ev"]})
    A[f"w{int(wmax*100)}_semantics_last_yes_mid_by_decile"] = {str(k): cz(v) for k, v in sorted(dec.items())}

    # A2. settle test on leg side (YES if mid>=.5 at the quote, else NO); first move >=2c into [0.80,0.98]
    moves, flats = [], []
    for p in paths:
        q = tight(p["pre"], wmax)
        if len(q) <= 2:
            continue
        fam = FAM[p["ser"]]
        ev = None
        for side in ("yes", "no"):
            s = [(t, (m if side == "yes" else 1 - m)) for t, m, w in q]
            i = next((k for k in range(1, len(s)) if abs(s[k][1] - s[k - 1][1]) >= 0.0199 and 0.7999 < s[k][1] < 0.9801), None)
            if i is not None and (ev is None or s[i][0] < ev[0]):
                ev = (s[i][0], side, s, i)
        if ev is None:
            mid = q[len(q) // 2][1]
            side = "yes" if mid >= 0.5 else "no"
            pl = mid if side == "yes" else 1 - mid
            if 0.7999 < pl < 0.9801:
                y = p["y"] if side == "yes" else 1 - p["y"]
                flats.append({"p": pl, "y": y, "g": p["ev"], "fam": fam, "side": side, "ko": p["ko"]})
            continue
        t0, side, s, i = ev
        j = next((k for k in range(i + 1, len(s)) if abs(s[k][1] - s[k - 1][1]) < 0.0101), None)
        y = p["y"] if side == "yes" else 1 - p["y"]
        moves.append({"p": s[i][1], "p0": s[i - 1][1], "m_set": s[j][1] if j is not None else None,
                      "delay": (s[j][0] - s[i][0]) / 60 if j is not None else None, "m_last": s[-1][1],
                      "lead_h": (p["ko"] - t0) / 3600, "y": y, "g": p["ev"], "fam": fam, "side": side,
                      "ko": p["ko"], "dir": "UP" if s[i][1] > s[i - 1][1] else "DN",
                      "size": abs(s[i][1] - s[i - 1][1])})
    tag = f"w{int(wmax*100)}"
    out = {"FLAT": led(f"ncaaf_{tag}_flat", cz(flats)), "MOVE": led(f"ncaaf_{tag}_move", cz(moves))}
    st = [dict(r, p=r["m_set"]) for r in moves if r["m_set"] is not None]
    out["MOVE_at_settled_mid"] = led(f"ncaaf_{tag}_move_settled", cz(st))
    out["MOVE_same_legs_at_move_mid"] = cz([r for r in moves if r["m_set"] is not None])
    out["MOVE_at_last_mid"] = cz([dict(r, p=r["m_last"]) for r in moves])
    out["MOVE_at_pre_move_mid"] = cz([dict(r, p=r["p0"]) for r in moves])
    out["never_settled_share"] = round(1 - len(st) / max(1, len(moves)), 3)
    ds = sorted(r["delay"] for r in st)
    out["median_delay_min"] = ds[len(ds) // 2] if ds else None
    cont = [(r["m_last"] - r["p"]) * (1 if r["dir"] == "UP" else -1) for r in moves]
    out["continuation_c"] = round(100 * sum(cont) / max(1, len(cont)), 2)
    for k, f in (("UP", lambda r: r["dir"] == "UP"), ("DN", lambda r: r["dir"] == "DN"),
                 ("size_ge5c", lambda r: r["size"] >= 0.0499), ("lead_gt24h", lambda r: r["lead_h"] > 24),
                 ("lead_3_24h", lambda r: 3 < r["lead_h"] <= 24), ("lead_le3h", lambda r: r["lead_h"] <= 3),
                 ("h1", lambda r: r["ko"] < H_SPLIT), ("h2", lambda r: r["ko"] >= H_SPLIT)):
        out["MOVE_" + k] = led(f"ncaaf_{tag}_move_{k}", cz([r for r in moves if f(r)]))
    for fam in ("ML", "SPREAD", "TOTAL", "TEAMTOTAL"):
        out["MOVE_fam_" + fam] = led(f"ncaaf_{tag}_move_{fam}", cz([r for r in moves if r["fam"] == fam]))
        out["FLAT_fam_" + fam] = led(f"ncaaf_{tag}_flat_{fam}", cz([r for r in flats if r["fam"] == fam]))
    A[tag + "_settle"] = out

    # A3. booster families at last pregame tight quote, leg p in [0.85, 0.98]
    fams = collections.defaultdict(list)
    lastrows = []
    for p in paths:
        q = tight(p["pre"], wmax)
        if not q:
            continue
        m = q[-1][1]
        side = "yes" if m >= 0.5 else "no"
        pl = m if side == "yes" else 1 - m
        y = p["y"] if side == "yes" else 1 - p["y"]
        r = {"p": pl, "y": y, "g": p["ev"], "fam": FAM[p["ser"]] + "_" + side.upper(), "ko": p["ko"]}
        lastrows.append(r)
        if 0.8499 < pl < 0.9801:
            fams[r["fam"]].append(r)
    fo = {}
    for k, v in sorted(fams.items()):
        c = led(f"ncaaf_{tag}_last85_{k}", cz(v))
        c["kappa"] = kappa(v)
        fo[k] = c
    A[tag + "_last_quote_p85_98_by_family"] = fo

    # A4. walk-forward: per family offset fitted on h1 (shrunk, k=20 games-equiv rows), applied to h2
    band = [r for r in lastrows if 0.7999 < r["p"] < 0.9801]
    h1 = [r for r in band if r["ko"] < H_SPLIT]
    h2 = [r for r in band if r["ko"] >= H_SPLIT]
    off = {}
    for fam in set(r["fam"] for r in band):
        v = [r for r in h1 if r["fam"] == fam]
        if v:
            off[fam] = sum(r["y"] - r["p"] for r in v) / (len(v) + 20)
    adj = [dict(r, p=min(0.995, max(0.5, r["p"] + off.get(r["fam"], 0)))) for r in h2]
    A[tag + "_walkforward"] = {"h1": cz(h1), "h2_raw": cz(h2), "h2_offset": cz(adj),
                               "offsets_pp": {k: round(100 * v, 2) for k, v in off.items()}}
R["A_ncaaf"] = A

# ======================================================================= placed legs
pl = [json.loads(l) for l in open(HERE + "/pl762.jsonl")]
by_leg = collections.defaultdict(list)
for r in pl:
    by_leg[r["leg"]].append(r)
uniq_first = [sorted(v, key=lambda r: r["tsu"])[0] for v in by_leg.values()]
uniq_last = [sorted(v, key=lambda r: r["tsu"])[-1] for v in by_leg.values()]

# B. NFL *PROT per game
nprot = [r for r in uniq_first if r["sp"] == "nfl" and r["fam"] == "PROT_FLOOR_YES"]
bg = collections.defaultdict(list)
for r in nprot:
    bg[r["g"]].append(r)
B = {"all": cz(nprot), "by_game": {}, "loo": {}}
for g, v in sorted(bg.items()):
    c = cz(v)
    c["misses"] = sum(1 - r["y"] for r in v)
    c["below_955"] = sum(1 for r in v if r["p"] < 0.955)
    c["players"] = len(set(r["e"] for r in v))
    B["by_game"][g] = c
    B["loo"][g] = cz([r for r in nprot if r["g"] != g])["gap_pp"]
# player-level: how many distinct players carried the misses
miss_players = collections.Counter(r["e"] for r in nprot if r["y"] == 0)
B["miss_players"] = dict(miss_players.most_common())
B["n_players"] = len(set(r["e"] for r in nprot))
# NBA comparison by game concentration (share of misses in worst 3 games)
for sp in ("nfl", "nba"):
    v = [r for r in uniq_first if r["sp"] == sp and r["fam"] == "PROT_FLOOR_YES" and r["p"] < 0.955]
    mg = collections.Counter(r["g"] for r in v if r["y"] == 0)
    tot = sum(mg.values())
    B[f"{sp}_below955_miss_share_top3_games"] = round(sum(c for _, c in mg.most_common(3)) / tot, 3) if tot else None
    B[f"{sp}_below955_misses"] = tot
    B[f"{sp}_below955_games_with_miss"] = len(mg)
R["B_nfl_prot_attribution"] = B

# C. team-label fix
NHL = {"ANA", "BOS", "BUF", "CAR", "CBJ", "CGY", "CHI", "COL", "DAL", "DET", "EDM", "FLA", "LA", "LAK", "MIN", "MTL",
       "NJ", "NJD", "NSH", "NYI", "NYR", "OTT", "PHI", "PIT", "SEA", "SJ", "SJS", "STL", "TB", "TBL", "TOR", "UTA",
       "VAN", "VGK", "WPG", "WSH"}


def split_game(tok, ents):
    teams = tok[7:]
    best = None
    for i in range(2, len(teams) - 1):
        a, h = teams[:i], teams[i:]
        cov = sum(1 for e in ents if e.startswith(a) or e.startswith(h))
        score = (cov, (a in NHL) + (h in NHL))
        if best is None or score > best[0]:
            best = (score, a, h)
    return (best[1], best[2]) if best else (None, None)


def team_of(e, a, h):
    ma, mh = e.startswith(a), e.startswith(h)
    if ma and mh:
        return a if len(a) >= len(h) else h
    return a if ma else (h if mh else None)


C = {}
PROPS = {"PROT_FLOOR_YES", "PROP_FLOOR_YES", "PROP_CEILING_NO", "PROP_YES"}
for sp in ("nba", "nfl", "nhl"):
    v = [r for r in uniq_first if r["sp"] == sp and (r["fam"] in PROPS or "PROP" in r["fam"])]
    one = {}
    for r in sorted(v, key=lambda r: r["tsu"]):
        one.setdefault((r["g"], r["e"]), r)
    rows = list(one.values())
    byg = collections.defaultdict(list)
    for r in rows:
        byg[r["g"]].append(r)
    old = {"same": [], "opp": []}
    new = {"same": [], "opp": [], "unk": []}
    flips = 0
    for g, rr in byg.items():
        a, h = split_game(g, [r["e"] for r in rr])
        for i in range(len(rr)):
            for j in range(i + 1, len(rr)):
                x, z = rr[i], rr[j]
                both = int(x["y"] == 0 and z["y"] == 0)
                e = (1 - x["p"]) * (1 - z["p"])
                o = "same" if x["e"][:3] == z["e"][:3] else "opp"
                ta, tb = team_of(x["e"], a, h), team_of(z["e"], a, h)
                n_ = "unk" if (ta is None or tb is None) else ("same" if ta == tb else "opp")
                old[o].append((g, both, e))
                new[n_].append((g, both, e))
                if n_ != "unk" and n_ != o:
                    flips += 1

    def cell(pairs):
        if not pairs:
            return {"n": 0}
        res = collections.defaultdict(float)
        for g, b, e in pairs:
            res[g] += b - e
        den = math.sqrt(sum(x * x for x in res.values()))
        return {"n": len(pairs), "games": len(res), "obs": sum(b for _, b, _ in pairs),
                "exp": round(sum(e for _, _, e in pairs), 2), "z": round(sum(res.values()) / den, 2) if den else None}
    C[sp] = {"old_same": cell(old["same"]), "old_opp": cell(old["opp"]), "fixed_same": led(f"pairs_{sp}_fixed_same", cell(new["same"])),
             "fixed_opp": led(f"pairs_{sp}_fixed_opp", cell(new["opp"])), "unknown": cell(new["unk"]), "pairs_relabelled": flips}

# tracker NHL points-NO pairs with fixed labels (legs667: leg-side mid mD)
trk = [json.loads(l) for l in open(REP + "/CLA-667_scripts/legs667.jsonl")]
tn = []
for r in trk:
    if r.get("sp") != "nhl" or r.get("d", "9") > "2026-12-26":
        continue
    if r.get("mD") is None or not (0.7999 < r["mD"] < 0.9801):
        continue
    parts = r["l"].split(":")[0].split("-")
    if len(parts) < 3 or "PTS" not in parts[0] and "POINT" not in parts[0]:
        continue
    ent = re.sub(r"\d+$", "", parts[2])
    tn.append({"g": parts[1], "e": parts[2], "ent": ent, "p": r["mD"], "y": r["y"], "d": r["d"], "se": parts[0]})
one = {}
for r in tn:
    one.setdefault((r["g"], r["e"]), r)
rows = list(one.values())
byg = collections.defaultdict(list)
for r in rows:
    byg[r["g"]].append(r)
cells = {k: [] for k in ("old_same", "old_opp", "new_same", "new_opp", "new_unk")}
halves = {k: [] for k in ("h1_same", "h1_opp", "h2_same", "h2_opp")}
for g, rr in byg.items():
    a, h = split_game(g, [r["e"] for r in rr])
    for i in range(len(rr)):
        for j in range(i + 1, len(rr)):
            x, z = rr[i], rr[j]
            both = int(x["y"] == 0 and z["y"] == 0)
            e = (1 - x["p"]) * (1 - z["p"])
            cells["old_same" if x["e"][:3] == z["e"][:3] else "old_opp"].append((g, both, e))
            ta, tb = team_of(x["e"], a, h), team_of(z["e"], a, h)
            k = "new_unk" if (ta is None or tb is None) else ("new_same" if ta == tb else "new_opp")
            cells[k].append((g, both, e))
            if k != "new_unk":
                hh = "h1" if x["d"] <= "2026-12-15" else "h2"
                halves[hh + "_" + k[4:]].append((g, both, e))


def cellp(pairs):
    if not pairs:
        return {"n": 0}
    res = collections.defaultdict(float)
    for g, b, e in pairs:
        res[g] += b - e
    den = math.sqrt(sum(x * x for x in res.values()))
    return {"n": len(pairs), "games": len(res), "obs": sum(b for _, b, _ in pairs),
            "exp": round(sum(e for _, _, e in pairs), 2), "z": round(sum(res.values()) / den, 2) if den else None}


C["nhl_tracker_points"] = {"series": dict(collections.Counter(r["se"] for r in rows)), "legs": len(rows),
                           **{k: cellp(v) for k, v in cells.items()}, **{k: cellp(v) for k, v in halves.items()}}
for k in ("new_same", "new_opp"):
    led("trk_nhl_fixed_" + k, C["nhl_tracker_points"][k])
for k, v in halves.items():
    led("trk_nhl_fixed_" + k, C["nhl_tracker_points"][k])
R["C_team_label_fix"] = C

# D. port executed on unique placed legs (first placement), flags by sport
D = collections.defaultdict(lambda: collections.Counter())
Dg = collections.defaultdict(list)
with open(HERE + "/shadow_cla762_p2b_legs.jsonl", "w") as fh:
    for r in uniq_last:
        x = G.XSportLeg(leg=r["leg"], sport=r["sp"], family=r["fam"], game=r["g"], entity=r["e"], p_use=r["p"],
                        lead_min=r.get("lead"), steam_trk_c=(round(100 * r["sc"]) if isinstance(r.get("sc"), float) and abs(r["sc"]) < 1 else r.get("sc")),
                        f2f_c=r.get("f2f"), prior_copies=r.get("prior", 0))
        row = G.xsport_leg_shadow(x)
        row["y"] = r["y"]
        fh.write(json.dumps(row) + "\n")
        for f in row["flags"]:
            D[r["sp"]][f.split(":")[0]] += 1
            Dg[(r["sp"], f.split(":")[0])].append({"p": r["p"], "y": r["y"], "g": r["g"]})
        D[r["sp"]]["_legs"] += 1
R["D_port_flags"] = {sp: dict(c) for sp, c in D.items()}
R["D_port_flag_gaps"] = {f"{sp}|{f}": cz(v) for (sp, f), v in sorted(Dg.items()) if len(v) >= 20}
# sc units check
scs = [r["sc"] for r in uniq_first if r.get("sc") is not None]
R["D_sc_range"] = [min(scs), max(scs)] if scs else None

# E. walk-forward Brier on placed legs: sport x family additive offset fitted on h1, tested on h2
h1 = [r for r in uniq_first if r["d"] <= "2026-12-15"]
h2 = [r for r in uniq_first if r["d"] > "2026-12-15"]
E = {}
for k_shr in (0, 20, 100):
    off = {}
    for key in set((r["sp"], r["fam"]) for r in h1):
        v = [r for r in h1 if (r["sp"], r["fam"]) == key]
        off[key] = sum(r["y"] - r["p"] for r in v) / (len(v) + k_shr)
    adj = [dict(r, p=min(0.995, max(0.3, r["p"] + off.get((r["sp"], r["fam"]), 0)))) for r in h2]
    E[f"shrink{k_shr}"] = {"h2_raw": cz(h2), "h2_offset": cz(adj)}
    for sp in ("nba", "nhl", "ncaab", "nfl"):
        E[f"shrink{k_shr}"][sp] = {"raw": cz([r for r in h2 if r["sp"] == sp]),
                                   "offset": cz([r for r in adj if r["sp"] == sp])}
R["E_walkforward_placed"] = E
R["E_halves"] = {"h1_n": len(h1), "h2_n": len(h2)}

json.dump(R, open(HERE + "/p2b_results.json", "w"), indent=1)
with open(HERE + "/p2b_ledger.jsonl", "w") as fh:
    for c in LEDGER:
        fh.write(json.dumps(c) + "\n")
print("ok; ledger cells", len(LEDGER), "max|z|", max(abs(c["z"]) for c in LEDGER))
