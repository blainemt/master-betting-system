"""CLA-368: assemble the report from report_body.md and the tables computed from ./out/.

Writes research/claude_architect/reports/cla-368_small_tickets_3_5_8.md and nothing else.
"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
REPORT = os.path.join(os.path.dirname(HERE), "cla-368_small_tickets_3_5_8.md")
SPLITS = ("train", "test", "holdout")

lt = json.load(open(os.path.join(OUT, "leg_calibration.json")))
led = json.load(open(os.path.join(OUT, "ledger_long.json")))
ex = json.load(open(os.path.join(OUT, "extras.json")))
idx = {(r["variant"], r["fee"], r["haircut"], r["split"]): r for r in led}
variants = []
for r in led:
    k = (r["variant"], r["pool"], r["size"], r["selection"])
    if k not in variants:
        variants.append(k)


def nan(x):
    return x is None or (isinstance(x, float) and math.isnan(x))


def pct(x, p=1):
    return "n/a" if nan(x) else ("%+." + str(p) + "f%%") % (100 * x)


def pts(x, p=2):
    return "n/a" if nan(x) else ("%+." + str(p) + "f") % (100 * x)


def tt(x):
    return "n/a" if nan(x) else "%+.2f" % x


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join(["---"] * len(head)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


T = {}
WLAB = {"a<=2c": "0-2c", "b<=5c": "3-5c", "c<=10c": "6-10c", "d<=30c": "11-30c", "e>30c": "over 30c"}

# ---- leg tables
head = ["Pool", "Split", "Legs", "Games", "Dates", "Hit", "Ask", "Hit - ask (pts)", "t", "Hit - mid (pts)", "t",
        "Profit after fee (c)", "t"]
rows = []
for d in lt:
    if d["group"] == "pool":
        rows.append([d["key"], d["split"], d["n"], d["games"], d["dates"], "%.3f" % d["hit"], "%.3f" % d["ask"],
                     pts(d["gap"]), tt(d["gap_t"]), pts(d["mid_gap"]), tt(d["mid_gap_t"]), pts(d["profit"]),
                     tt(d["profit_t"])])
T["LEG_POOL"] = table(head, rows)
head[0] = "Ask minus bid"
rows = []
for d in lt:
    if d["group"] == "width":
        rows.append([WLAB[d["key"]], d["split"], d["n"], d["games"], d["dates"], "%.3f" % d["hit"], "%.3f" % d["ask"],
                     pts(d["gap"]), tt(d["gap_t"]), pts(d["mid_gap"]), tt(d["mid_gap_t"]), pts(d["profit"]),
                     tt(d["profit_t"])])
T["LEG_WIDTH"] = table(head, rows)
cell = {(d["group"], d["key"], d["split"]): d for d in lt}


def gcell(g, k, s):
    d = cell.get((g, k, s))
    return "none" if d is None else "%s (%s) [%d]" % (pts(d["gap"]), tt(d["gap_t"]), d["n"])


rows = []
for a in ["%.2f" % (0.85 + 0.01 * i) for i in range(11)]:
    d = cell[("ask", a, "all")]
    rows.append([a, gcell("ask", a, "train"), gcell("ask", a, "test"), gcell("ask", a, "holdout"),
                 gcell("ask", a, "all"), "%s (%s)" % (pts(d["profit"]), tt(d["profit_t"])),
                 gcell("ask_tight5", a, "all")])
T["LEG_ASK"] = table(["Ask", "Train", "Test", "Holdout", "All splits", "Profit after fee, all (c) (t)",
                      "Quotes 5c or tighter, all"], rows)
keys = sorted({d["key"] for d in lt if d["group"] == "sport_type"})
rows = []
for k in keys:
    d = cell[("sport_type", k, "all")]
    rows.append([k, gcell("sport_type", k, "train"), gcell("sport_type", k, "test"),
                 gcell("sport_type", k, "holdout"), gcell("sport_type", k, "all"),
                 "%s (%s)" % (pts(d["profit"]), tt(d["profit_t"]))])
T["LEG_SPORT"] = table(["Sport / leg type", "Train", "Test", "Holdout", "All splits",
                        "Profit after fee, all (c) (t)"], rows)


# ---- ticket tables
def mcell(v, fee, h, s):
    r = idx.get((v, fee, h, s))
    return "none" if r is None else "%s (%s)" % (pct(r["mean"]), tt(r["t"]))


vid = {(p, k, s): v for v, p, k, s in variants}
rows = []
for pool in ("ALL", "TIGHT5"):
    for k in (3, 5, 8):
        for sel in ("RANDOM", "SAFEST"):
            v = vid[(pool, k, sel)]
            for s in SPLITS:
                r = idx.get((v, "legfee", 1.0, s))
                if r is None:
                    continue
                rows.append([v, pool, k, sel, s, r["dates"], "%.3f" % r["win_rate"], "%.3f" % r["mean_fair_prob"],
                             "%.2f" % r["mean_payout_multiple"],
                             mcell(v, "legfee", 1.0, s), mcell(v, "legfee", 0.9, s), mcell(v, "legfee", 0.8, s),
                             mcell(v, "nofee", 1.0, s), mcell(v, "nofee", 0.9, s), mcell(v, "nofee", 0.8, s)])
T["TICKET_MAIN"] = table(["Variant", "Pool", "Legs", "Selection", "Split", "Dates", "Win rate", "Fair prob",
                          "Mean payout multiple", "Fee, 1.00", "Fee, 0.90", "Fee, 0.80", "No fee, 1.00",
                          "No fee, 0.90", "No fee, 0.80"], rows)

cand = [idx[(v, "legfee", 1.0, "train")] for v, _, _, _ in variants if (v, "legfee", 1.0, "train") in idx]
cand = [r for r in cand if r["dates"] >= 30 and not nan(r["t"])]
cand.sort(key=lambda r: -r["t"])
rows = []
for i, r in enumerate(cand[:12] + cand[-3:]):
    rank = i + 1 if i < 12 else len(cand) - (14 - i)
    rows.append([rank, r["variant"], r["pool"], r["size"], r["selection"], r["dates"],
                 mcell(r["variant"], "legfee", 1.0, "train"), mcell(r["variant"], "legfee", 1.0, "test"),
                 mcell(r["variant"], "legfee", 1.0, "holdout")])
T["TRAIN_RANK"] = table(["Train rank", "Variant", "Pool", "Legs", "Selection", "Train dates", "Train", "Test",
                         "Holdout"], rows)
T["N_TRAIN_ELIGIBLE"] = str(len(cand))
T["TRAIN_CHOSEN"] = cand[0]["variant"]

rows = []
for fee, lab in (("legfee", "per-leg fee"), ("nofee", "no fee"), ("combofee", "one combo fee")):
    for h in (1.0, 0.9, 0.8):
        for s in SPLITS:
            q = [r for r in led if r["fee"] == fee and r["haircut"] == h and r["split"] == s and not nan(r["t"])]
            if not q:
                continue
            ts = [r["t"] for r in q]
            rows.append([lab, "%.2f" % h, s, len(q), sum(r["mean"] > 0 for r in q), sum(t >= 2 for t in ts),
                         sum(t >= 3 for t in ts), sum(t <= -2 for t in ts), tt(max(ts)), tt(min(ts))])
T["TDIST"] = table(["Fee mode", "Payout multiple", "Split", "Rule cells with a t-stat", "Mean > 0", "t >= 2", "t >= 3",
                    "t <= -2", "Largest t", "Smallest t"], rows)

rows = []
for c in ex["safest_minus_random"]:
    if c["cell"] == "x_leg" and c["pool"] in ("ALL", "TIGHT5", "TIGHT2", "GAME_T5", "ML_T5", "PLAYER", "NO_NCAAB_T5"):
        rows.append([c["pool"], c["size"], c["split"], c["dates"], pct(c["safest_minus_random"]), tt(c["t"])])
T["CONTRAST"] = table(["Pool", "Legs", "Split", "Paired dates", "SAFEST minus RANDOM (return per $1)", "t"], rows)
cs = [c for c in ex["safest_minus_random"] if c["cell"] == "x_leg" and not nan(c["t"])]
T["CONTRAST_N"] = str(len(cs))
T["CONTRAST_POS2"] = str(sum(c["t"] >= 2 for c in cs))
T["CONTRAST_NEG2"] = str(sum(c["t"] <= -2 for c in cs))

rows = []
for b in ex["rule_summary"]:
    if b["selection"] == "RANDOM" and b["pool"] in ("ALL", "TIGHT5") and b["split"] != "all":
        rows.append([b["pool"], b["size"], b["split"], b["dates"], pct(b["gross_nofee"] - 1, 2),
                     pct(b["exact_nofee"] - 1, 2), pct(b["gross_legfee"] - 1, 2), pct(b["exact_legfee"] - 1, 2)])
T["EXACT"] = table(["Pool", "Legs", "Split", "Dates", "Sampled, no fee", "Closed form, no fee", "Sampled, per-leg fee",
                    "Closed form, per-leg fee"], rows)

rs = {(b["pool"], b["size"], b["selection"], b["split"]): b for b in ex["rule_summary"]}
rows = []
for r in ex["leg_ratio"]:
    if r["pool"] in ("ALL", "TIGHT5", "TIGHT2", "GAME_T5", "ML_T5", "PLAYER", "NO_NCAAB_T5"):
        def real(k):
            b = rs.get((r["pool"], k, "RANDOM_LEGW", r["split"]))
            return "none" if b is None else pct(b["gross_nofee"] - 1)
        rows.append([r["pool"], r["split"], "%.4f" % r["leg_ratio"], tt(r["leg_ratio_t"]), pct(r["r3"]), real(3),
                     pct(r["r5"]), real(5), pct(r["r8"]), real(8)])
T["RATIO"] = table(["Pool", "Split", "Mean hit / ask per leg", "t (vs 1)", "Ratio^3 - 1", "Realised 3-leg",
                    "Ratio^5 - 1", "Realised 5-leg", "Ratio^8 - 1", "Realised 8-leg"], rows)

rows = []
for b in ex["rule_summary"]:
    if b["pool"] in ("ALL", "TIGHT5") and b["selection"] in ("RANDOM", "SAFEST") and b["split"] != "all":
        rows.append([b["pool"], b["size"], b["selection"], b["split"], b["dates"],
                     "%.3f" % b["breakeven_haircut_nofee"], "%.3f" % b["breakeven_haircut_legfee"],
                     "%.0f%%" % (100 * b["share_dates_losing_legfee"]), pct(b["worst_date_legfee"], 0),
                     pct(b["best_date_legfee"], 0)])
T["BREAKEVEN"] = table(["Pool", "Legs", "Selection", "Split", "Dates", "Break-even multiple of fair, no fee",
                        "Break-even multiple of fair, per-leg fee", "Dates with a losing ticket book",
                        "Worst date", "Best date"], rows)

rows = []
for s in ex["dedup_weight"]:
    if s["pool"] in ("ALL", "TIGHT5") and s["selection"] in ("RANDOM", "SAFEST") and s["split"] != "all":
        rows.append([s["pool"], s["size"], s["selection"], s["split"], s["dates"], s["distinct_tickets"],
                     "%.0f" % s["median_distinct"], pct(s["mean"]), tt(s["t"])])
T["DEDUP"] = table(["Pool", "Legs", "Selection", "Split", "Dates", "Distinct tickets (weights)",
                    "Median distinct per date", "Return, per-leg fee, 1.00", "t"], rows)
dd = [s for s in ex["dedup_weight"] if s["split"] != "all" and not nan(s["t"])]
T["DEDUP_N"] = str(len(dd))
T["DEDUP_POS"] = str(sum(s["mean"] > 0 for s in dd))
T["DEDUP_T2"] = str(sum(s["t"] >= 2 for s in dd))
T["DEDUP_MAXT"] = tt(max(s["t"] for s in dd))

rows = []
for pool in ("ML", "ML_T5", "PL_YES"):
    for k in (3, 5, 8):
        for sel in ("RANDOM", "SAFEST"):
            v = vid[(pool, k, sel)]
            rows.append([v, pool, k, sel] + [
                ("none" if (v, "legfee", 1.0, s) not in idx else "%s (%s) [%d]" % (
                    pct(idx[(v, "legfee", 1.0, s)]["mean"]), tt(idx[(v, "legfee", 1.0, s)]["t"]),
                    idx[(v, "legfee", 1.0, s)]["dates"])) for s in SPLITS + ("all",)])
T["SMALL_POOLS"] = table(["Variant", "Pool", "Legs", "Selection", "Train", "Test", "Holdout", "All splits"], rows)

# ---- full ledger (every rule, every split, every priced cell)
head = ["Variant", "Pool", "Legs", "Selection", "Split", "Dates (n clusters)", "Tickets (n)", "Win rate", "Fair prob",
        "No fee 1.00", "t", "No fee 0.90", "t", "No fee 0.80", "t", "Fee 1.00", "t", "Fee 0.90", "t", "Fee 0.80", "t",
        "Combo fee 1.00", "t"]
rows = []
n_rows = 0
for v, pool, k, sel in variants:
    for s in SPLITS:
        r = idx.get((v, "legfee", 1.0, s))
        if r is None:
            rows.append([v, pool, k, sel, s, 0, 0] + ["no date with enough games"] + [""] * 15)
            continue
        row = [v, pool, k, sel, s, r["dates"], r["tickets"], "%.3f" % r["win_rate"], "%.3f" % r["mean_fair_prob"]]
        for fee in ("nofee", "legfee"):
            for h in (1.0, 0.9, 0.8):
                q = idx[(v, fee, h, s)]
                row += [pct(q["mean"]), tt(q["t"])]
                n_rows += 1
        q = idx[(v, "combofee", 1.0, s)]
        row += [pct(q["mean"]), tt(q["t"])]
        n_rows += 1
        rows.append(row)
T["LEDGER"] = table(head, rows)
T["LEDGER_CELLS"] = str(n_rows)
T["LEDGER_RULES"] = str(len(variants))
T["LEDGER_PRICED"] = str(len({r["priced_variant"] for r in led}))
T["LEDGER_LONG_ROWS"] = str(len(led))
dl = [json.loads(l) for l in open(os.path.join(OUT, "date_level.jsonl"))]
T["TOTAL_TICKETS"] = "{:,}".format(sum(d["n"] for d in dl))
T["DATE_CELLS"] = "{:,}".format(len(dl))

body = open(os.path.join(HERE, "report_body.md")).read()
for k, v in T.items():
    body = body.replace("@@" + k + "@@", v)
left = [w for w in body.split() if w.startswith("@@")]
if left:
    raise SystemExit("unfilled placeholders: %s" % left[:5])
with open(REPORT, "w") as f:
    f.write(body)
print("wrote", REPORT, len(body), "bytes;", "train-chosen", T["TRAIN_CHOSEN"], "eligible", T["N_TRAIN_ELIGIBLE"],
      "ledger cells", T["LEDGER_CELLS"], "tickets", T["TOTAL_TICKETS"], "date cells", T["DATE_CELLS"])
