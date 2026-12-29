"""CLA-426 stage 3: case files, Protected split, Dec 26 slice, mechanistic (no-fit) adjustment, 85/90c floors,
and the post-mortem shadow rows (schema cla426.nba10.pm.v1). Reads build.py / analyze.py outputs only."""
import json, math, collections, statistics, importlib.util

S = "/workspace/master-betting/research/claude_architect/reports/CLA-426_scripts"
spec = importlib.util.spec_from_file_location("a1", f"{S}/analyze.py")

# reuse helpers without re-running analyze.py's prints: copy minimal helpers
def load(fn):
    return [json.loads(l) for l in open(f"{S}/{fn}")]


def cs(rows, f, c="sd"):
    n = len(rows)
    if n == 0:
        return [None, None, 0]
    m = sum(f(r) for r in rows) / n
    grp = collections.defaultdict(float)
    for r in rows:
        grp[r[c]] += f(r) - m
    C = len(grp)
    if C < 2:
        return [round(m, 4), None, n]
    return [round(m, 4), round(math.sqrt(sum(v * v for v in grp.values()) * C / (C - 1)) / n, 4), n]


MIN_GAMES = 8


def ok(f):
    return bool(f) and (f.get("n") or 0) >= MIN_GAMES and (f.get("n_opp") or 0) >= MIN_GAMES


def band(x):
    if isinstance(x, dict) or x is None:
        if not ok(x):
            return "NA"
        x = x.get("iD")
    if x is None:
        return "NA"
    return "STINGY" if x < 0.95 else ("SOFT" if x > 1.05 else "MID")


def Phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def Phinv(p):
    lo, hi = -8.0, 8.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if Phi(mid) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def decompose(f, box, pra=False):
    """same identity as analyze.py: components sum to value - window mean."""
    mu_pts, mu_min, mu_ftm, mu_fta = f["mu_pts"], f["mu_min"], f["mu_ftm"], f["mu_fta"]
    mu_ra = (f["mu_reb"] + f["mu_ast"]) if pra else 0.0
    q = (mu_ftm / mu_fta) if mu_fta > 0 else 0.78
    mn, pts, ftm, fta = box["min"], box["pts"], box["ftm"], box["fta"]
    out = {"MIN": (mn - mu_min) * (mu_pts + mu_ra) / mu_min, "FTA": (fta - mn * mu_fta / mu_min) * q, "FTM": ftm - fta * q,
           "FG": (pts - ftm) - mn * (mu_pts - mu_ftm) / mu_min}
    if pra:
        out["RA"] = (box["reb"] + box["ast"]) - mn * mu_ra / mu_min
    return out


PTS_SER = {"KXNBAPTS", "KXNBAPTSPROT", "KXNBAPRA", "KXNBAPRAPROT"}
legs = load("legs426.jsonl")
trk = load("trk426.jsonl")
OUT = {}

# unique legs again
U = {}
for r in legs:
    if not r.get("nba") or r.get("kind") != "player":
        continue
    key = r["m"] + "|" + r["s"]
    u = U.setdefault(key, {"m": r["m"], "s": r["s"], "ser": r["ser"], "sd": r["sd"], "k": r["k"], "y": r["y"], "asks": [],
                           "n_tk": 0, "stake": 0.0, "nm": r.get("nm"), "f": r.get("f"), "box": r.get("box"), "prot": r["prot"],
                           "opp": r.get("opp"), "tm": r.get("tm")})
    if r["a"] is not None:
        u["asks"].append(r["a"])
    u["n_tk"] += 1
    u["stake"] += r["stake"]
for u in U.values():
    u["ask"] = statistics.median(u["asks"]) if u["asks"] else None
    u["band"] = band(u["f"])
    if not ok(u["f"]):
        u["f"] = None


def value(u):
    b = u["box"]
    return b["pts"] + b["reb"] + b["ast"] if u["ser"].startswith("KXNBAPRA") else b["pts"]


def cause(u):
    f, b = u.get("f"), u.get("box")
    if not f or f.get("mu_pts") is None or not b or f.get("mu_min", 0) <= 0:
        return "NO_BOX", None
    if b["min"] <= 0:
        return "DNP", None
    d = decompose(f, b, u["ser"].startswith("KXNBAPRA"))
    v = value(u)
    if u["s"] == "yes":
        w = min(d, key=lambda x: d[x])
        fta_dec = (v - d["FTA"]) >= u["k"]
        ft_dec = (v - d["FTA"] - d["FTM"]) >= u["k"]
    else:
        w = max(d, key=lambda x: d[x])
        fta_dec = (v - d["FTA"]) < u["k"]
        ft_dec = (v - d["FTA"] - d["FTM"]) < u["k"]
    lab = {"MIN": "MINUTES", "FTA": "FT_ATTEMPTS", "FTM": "FT_MAKES", "FG": "FIELD_GOALS", "RA": "REB_AST"}[w]
    return lab, {"value": v, "fta_decisive": fta_dec, "ft_decisive": ft_dec, **{k: round(x, 2) for k, x in d.items()}}


# ---------------------------------------------------------------- ticket case files
tickets = collections.defaultdict(list)
for r in legs:
    tickets[r["tk"]].append(r)
cases = []
for tk, L in tickets.items():
    miss = [r for r in L if r["y"] == 0]
    if not miss or not all(r.get("ser") in PTS_SER for r in miss):
        continue
    mm = []
    for r in miss:
        u = U[r["m"] + "|" + r["s"]]
        c, d = cause(u)
        f = u["f"] or {}
        mm.append({"m": r["m"], "s": r["s"], "ask": r["a"], "nm": u["nm"], "band": u["band"], "iD": round(f["iD"], 3) if f.get("iD") else None,
                   "ft_share": round(f["ft_share"], 3) if f.get("ft_share") is not None else None,
                   "usg": round(f["usg"], 3) if f.get("usg") else None, "cause": c,
                   "value": d["value"] if d else None, "k": u["k"], "FTA": d["FTA"] if d else None, "MIN": d["MIN"] if d else None,
                   "FG": d["FG"] if d else None, "fta_decisive": d["fta_decisive"] if d else None,
                   "box_fta": u["box"]["fta"] if u["box"] else None, "mu_fta": round(f["mu_fta"], 2) if f.get("mu_fta") is not None else None,
                   "min": u["box"]["min"] if u["box"] else None, "mu_min": round(f["mu_min"], 1) if f.get("mu_min") else None})
    p = 1.0
    for r in L:
        p *= r["a"] if r["a"] else 1.0
    cases.append({"tk": tk, "ld": L[0]["ld"], "stake": round(L[0]["stake"], 2), "n_legs": len(L), "n_miss": len(miss),
                  "approx_mult": round(1 / p, 1), "misses": mm})
cases.sort(key=lambda c: (c["n_miss"], c["ld"]))
OUT["case_files_all_misses_pts_pra"] = cases
OUT["case_files_summary"] = {
    "tickets": len(cases), "single_miss": sum(1 for c in cases if c["n_miss"] == 1),
    "stake_usd": round(sum(c["stake"] for c in cases), 2),
    "miss_causes": dict(collections.Counter(m["cause"] for c in cases for m in c["misses"])),
    "fta_decisive_misses": sum(1 for c in cases for m in c["misses"] if m["fta_decisive"]),
    "tickets_where_every_miss_fta_decisive": sum(1 for c in cases if all(m["fta_decisive"] for m in c["misses"])),
}

# ---------------------------------------------------------------- Protected points split
prot = [u for u in U.values() if u["ser"] in ("KXNBAPTSPROT", "KXNBAPRAPROT")]
plain_yes = [u for u in U.values() if u["ser"] in ("KXNBAPTS", "KXNBAPRA") and u["s"] == "yes"]
pc = collections.Counter()
pc_plain = collections.Counter()
for u in prot:
    if u["y"] == 0:
        pc[cause(u)[0]] += 1
for u in plain_yes:
    if u["y"] == 0:
        pc_plain[cause(u)[0]] += 1
# matched comparison: Protected vs plain YES by ask bucket
mt = {}
for lo, hi in [(0.70, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.0)]:
    a = [u for u in prot if u["ask"] is not None and lo <= u["ask"] < hi]
    b = [u for u in plain_yes if u["ask"] is not None and lo <= u["ask"] < hi]
    mt[f"{lo:.2f}-{hi:.2f}"] = {"prot": [len(a), round(sum(u["y"] for u in a) / len(a), 3) if a else None],
                                "plain": [len(b), round(sum(u["y"] for u in b) / len(b), 3) if b else None]}
# realised free-throw attempts vs window, Protected YES vs plain YES (did Protected floors lose FTs?)
def fta_ratio(rows):
    r = [u for u in rows if u["box"] and u["f"] and u["f"].get("mu_fta") and u["box"]["min"] > 0]
    return [round(sum(u["box"]["fta"] for u in r) / sum(u["f"]["mu_fta"] * u["box"]["min"] / u["f"]["mu_min"] for u in r), 3), len(r)]
OUT["protected"] = {"n_prot_unique": len(prot), "prot_miss_causes": dict(pc), "plain_yes_miss_causes": dict(pc_plain),
                    "ask_bucket_match": mt, "fta_realised_over_expected_prot": fta_ratio(prot),
                    "fta_realised_over_expected_plain_yes": fta_ratio(plain_yes),
                    "prot_by_band": {b: [len(L), round(sum(u["y"] for u in L) / len(L), 3), round(sum(u["ask"] for u in L if u["ask"]) / max(1, len([u for u in L if u["ask"]])), 3)]
                                     for b in ("STINGY", "MID", "SOFT", "NA") for L in [[u for u in prot if u["band"] == b]] if L}}

# ---------------------------------------------------------------- 85c+ / 90c+ YES floors (the brief's target region)
hi = {}
for floor in (0.85, 0.90):
    for prot_flag in (False, True):
        rows = [u for u in U.values() if u["ser"] in PTS_SER and u["s"] == "yes" and u["prot"] == prot_flag and u["ask"] is not None and u["ask"] >= floor]
        miss = [u for u in rows if u["y"] == 0]
        hi[f"yes>={floor}|prot={prot_flag}"] = {"n": len(rows), "hit": round(sum(u["y"] for u in rows) / len(rows), 3) if rows else None,
                                                "ask": round(sum(u["ask"] for u in rows) / len(rows), 3) if rows else None,
                                                "by_band": {b: [len(L), sum(u["y"] for u in L)] for b in ("STINGY", "MID", "SOFT", "NA") for L in [[u for u in rows if u["band"] == b]] if L},
                                                "miss_causes": dict(collections.Counter(cause(u)[0] for u in miss)),
                                                "fta_decisive_misses": sum(1 for u in miss if (cause(u)[1] or {}).get("fta_decisive"))}
    rows = [u for u in U.values() if u["ser"] in PTS_SER and u["s"] == "no" and u["ask"] is not None and u["ask"] >= floor]
    miss = [u for u in rows if u["y"] == 0]
    hi[f"no>={floor}"] = {"n": len(rows), "hit": round(sum(u["y"] for u in rows) / len(rows), 3) if rows else None,
                          "ask": round(sum(u["ask"] for u in rows) / len(rows), 3) if rows else None,
                          "by_band": {b: [len(L), sum(u["y"] for u in L)] for b in ("STINGY", "MID", "SOFT", "NA") for L in [[u for u in rows if u["band"] == b]] if L},
                          "miss_causes": dict(collections.Counter(cause(u)[0] for u in miss)),
                          "fta_decisive_misses": sum(1 for u in miss if (cause(u)[1] or {}).get("fta_decisive"))}
OUT["high_prob_region"] = hi

# ---------------------------------------------------------------- Dec 26 slice (box from grading files; never seen by CLA-147/237/332)
d26 = [u for u in U.values() if u["sd"] == "2026-12-26" and u["ser"] in PTS_SER and u["ask"] is not None]
OUT["dec26"] = {"n": len(d26), "with_box": sum(1 for u in d26 if u["box"]),
                "cells": {f"{s}|{b}": [len(L), sum(u["y"] for u in L), round(sum(u["ask"] for u in L) / len(L), 3)]
                          for s in ("yes", "no") for b in ("STINGY", "MID", "SOFT", "NA")
                          for L in [[u for u in d26 if u["s"] == s and u["band"] == b]] if L},
                "prot_cells": {b: [len(L), sum(u["y"] for u in L), round(sum(u["ask"] for u in L) / len(L), 3)]
                               for b in ("STINGY", "MID", "SOFT", "NA") for L in [[u for u in d26 if u["prot"] and u["band"] == b]] if L},
                "miss_causes": dict(collections.Counter(cause(u)[0] for u in d26 if u["y"] == 0))}

# ---------------------------------------------------------------- no-fit mechanistic adjustment M1
# p' = Phi(Phinv(ask) +/- xft_pts / sd_pts) with xft_pts = q * mu_fta * (iD - 1) * 0.29 (CLA-237 player pass-through)
def m1(ask, side, f):
    if not f or f.get("iD") is None or not f.get("sd_pts") or f["sd_pts"] <= 0:
        return None
    q = (f["mu_ftm"] / f["mu_fta"]) if f["mu_fta"] > 0 else 0.78
    shift = q * f["mu_fta"] * (f["iD"] - 1) * 0.29 / f["sd_pts"]
    a = min(0.995, max(0.005, ask))
    z = Phinv(a)
    return Phi(z + shift) if side == "yes" else Phi(z - shift)


def m1_eval(rows):
    rr = []
    for r in rows:
        p = m1(r["ask"], r["s"], r["f"])
        if p is not None:
            rr.append(dict(r, p1=p))
    if not rr:
        return None
    return {"n": len(rr), "dates": len({r["sd"] for r in rr}), "hit": round(sum(r["y"] for r in rr) / len(rr), 4),
            "mean_shift_pp": round(100 * sum(r["p1"] - r["ask"] for r in rr) / len(rr), 3),
            "mean_abs_shift_pp": round(100 * sum(abs(r["p1"] - r["ask"]) for r in rr) / len(rr), 3),
            "brier_ask": round(sum((r["ask"] - r["y"]) ** 2 for r in rr) / len(rr), 5),
            "brier_m1": round(sum((r["p1"] - r["y"]) ** 2 for r in rr) / len(rr), 5),
            "diff_m1_minus_ask": cs(rr, lambda r: (r["p1"] - r["y"]) ** 2 - (r["ask"] - r["y"]) ** 2)}


TP = []
for r in trk:
    if r["mk"] not in ("player_points", "pts") or r["ask"] is None or not ok(r["f"]):
        continue
    if r["src"] == "panel" and (r["bid"] is None or r["ask"] - r["bid"] >= 0.0501):
        continue
    TP.append({"sd": r["sd"], "s": r["side"], "prot": r["src"] == "prot", "ask": r["ask"], "y": r["hit"], "f": r["f"]})
PL = [{"sd": u["sd"], "s": u["s"], "ask": u["ask"], "y": u["y"], "f": u["f"], "prot": u["prot"]}
      for u in U.values() if u["ser"] in ("KXNBAPTS", "KXNBAPTSPROT") and u["ask"] is not None and u["f"]]
OUT["m1_mechanistic"] = {"tracked_yes_plain": m1_eval([r for r in TP if r["s"] == "yes" and not r["prot"]]),
                         "tracked_no": m1_eval([r for r in TP if r["s"] == "no"]),
                         "tracked_prot": m1_eval([r for r in TP if r["prot"]]),
                         "placed_yes": m1_eval([r for r in PL if r["s"] == "yes"]),
                         "placed_no": m1_eval([r for r in PL if r["s"] == "no"]),
                         "placed_yes_85plus": m1_eval([r for r in PL if r["s"] == "yes" and r["ask"] >= 0.85]),
                         "tracked_yes_85plus": m1_eval([r for r in TP if r["s"] == "yes" and r["ask"] >= 0.85])}

# ---------------------------------------------------------------- calibration of the ask on placed points legs (Brier, reliability)
def reliab(rows):
    out = {}
    for lo, hi_ in [(0.0, 0.8), (0.8, 0.85), (0.85, 0.9), (0.9, 0.95), (0.95, 1.01)]:
        L = [r for r in rows if lo <= r["ask"] < hi_]
        if L:
            out[f"{lo:.2f}-{hi_:.2f}"] = [len(L), round(sum(r["y"] for r in L) / len(L), 3), round(sum(r["ask"] for r in L) / len(L), 3)]
    return out
OUT["placed_reliability"] = {"yes_plain": reliab([r for r in PL if r["s"] == "yes" and not r["prot"]]),
                             "yes_prot": reliab([r for r in PL if r["prot"]]),
                             "no": reliab([r for r in PL if r["s"] == "no"]),
                             "brier_all_ask": round(sum((r["ask"] - r["y"]) ** 2 for r in PL) / len(PL), 5), "n": len(PL)}

# ---------------------------------------------------------------- post-mortem shadow rows
pm = []
for key, u in sorted(U.items()):
    if u["ser"] not in PTS_SER:
        continue
    f = u["f"] or {}
    c, d = cause(u) if u["y"] == 0 else (None, None)
    pm.append({"schema_version": "cla426.nba10.pm.v1", "slate_date": u["sd"], "ticker": u["m"], "series": u["ser"], "side": u["s"],
               "rung": u["k"], "is_prot": u["prot"], "player_name": u["nm"], "opponent": u["opp"], "ask": u["ask"], "result": u["y"],
               "n_tickets": u["n_tk"], "stake_usd": round(u["stake"], 4),
               "opp_ft_allow_idx": round(f["iD"], 4) if f.get("iD") else None, "opp_ft_allow_idx_l10": round(f["iD10"], 4) if f.get("iD10") else None,
               "opp_band": u["band"], "ft_share_l20": round(f["ft_share"], 4) if f.get("ft_share") is not None else None,
               "mu_fta_l20": round(f["mu_fta"], 3) if f.get("mu_fta") is not None else None,
               "usage_twin_l20": round(f["usg"], 4) if f.get("usg") else None, "pf36_l20": round(f["pf36"], 3) if f.get("pf36") else None,
               "zero_ft_share_l20": round(f["zero_ft_share"], 3) if f.get("zero_ft_share") is not None else None,
               "xft_pts": round(f["xft"], 3) if f.get("xft") is not None else None,
               "m1_p": round(m1(u["ask"], u["s"], f), 4) if (u["ask"] is not None and m1(u["ask"], u["s"], f) is not None) else None,
               "failure_cause": c, "fta_decisive": d["fta_decisive"] if d else None, "ft_decisive": d["ft_decisive"] if d else None,
               "components": {k: d[k] for k in ("MIN", "FTA", "FTM", "FG")} if d else None,
               "promoted": False, "action": "LOG_ONLY", "stake_change_usd": 0})
with open(f"{S}/pm426_placed_nba_points_legs_through_20261226.jsonl", "w") as fo:
    for r in pm:
        fo.write(json.dumps(r) + "\n")
OUT["pm_rows"] = len(pm)
json.dump(OUT, open(f"{S}/analysis2_out.json", "w"), indent=1)
print(json.dumps({k: v for k, v in OUT.items() if k != "case_files_all_misses_pts_pra"}, indent=1))
for c in OUT["case_files_all_misses_pts_pra"]:
    print(json.dumps(c))
