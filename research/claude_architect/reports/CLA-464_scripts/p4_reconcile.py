"""CLA-464 P4: reconcile with CLA-461 (net of sub-96c PROT floors AND NCAAB, its 'B452' basis).
Change <= 35 min split by direction. Read-only."""
import importlib.util, math
R = "/workspace/master-betting/research/claude_architect/reports/"
spec = importlib.util.spec_from_file_location("p1h", R + "CLA-464_scripts/p1_helpers.py")
H = importlib.util.module_from_spec(spec)
spec.loader.exec_module(H)
ask, clustered, uniq, FOLD, FAM = H.ask, H.clustered, H.uniq, H.FOLD, H.FAM
p96 = FAM["CTX_PROT_FLOOR_LT96"]
pp = lambda m, s: ("na" if m is None else "%+.1f" % (100 * m)) + "(" + ("na" if s is None else "%.1f" % (100 * s)) + ")"
def base(r):
    return ask(r) is not None and not p96(r) and r["sport"] != "ncaab"
def chg(kinds):
    return lambda r: r.get("quote_change_age_min") is not None and r["quote_change_age_min"] <= 35 and r.get("last_change_kind") in kinds
for name, pred in (("drop_or_first", chg(("px_dn", "first"))), ("rise", chg(("px_up",))), ("flat_or_model", chg(("px_flat", "model_only"))),
                   ("any_change_le35", chg(("px_dn", "first", "px_up", "px_flat", "model_only")))):
    U = [r for r in uniq(pred) if base(r)]
    m, s, n, g = clustered(U, lambda r: r["result"] - ask(r))
    line = "%-16s n=%d G=%d %s z=%s |" % (name, n, g, pp(m, s), "na" if not s else "%.2f" % (m / s))
    for fo in ("F1_dec01_12", "F2_dec13_20", "F3_dec21_26"):
        m2, s2, n2, g2 = clustered([r for r in U if FOLD(r["slate"]) == fo], lambda r: r["result"] - ask(r))
        line += " %s n=%d %s" % (fo[:2], n2, pp(m2, s2))
    U85 = [r for r in U if ask(r) >= 0.85]
    m3, s3, n3, g3 = clustered(U85, lambda r: r["result"] - ask(r))
    line += " | 85c+ n=%d %s" % (n3, pp(m3, s3))
    print(line)
