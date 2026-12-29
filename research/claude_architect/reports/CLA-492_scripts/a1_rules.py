"""CLA-492 rule helpers (importable, no side effects). Same definitions as a1_core.py.
live_rules_ok() approximates research/live_snipe/fast_parlay_placer.py standing_rule_problems (L342-382)
on a graded leg; market status and rules_secondary text cannot be checked from the extract."""
ML = {"KXNBAGAME", "KXNFLGAME", "KXNHLGAME", "KXNCAAFGAME", "KXMLBGAME"}
GT = {"KXNBATOTAL", "KXNFLTOTAL", "KXNHLTOTAL", "KXNCAAFTOTAL", "KXMLBTOTAL"}
TT = {"KXNBATEAMTOTAL", "KXNFLTEAMTOTAL", "KXNHLTEAMTOTAL", "KXNCAAFTEAMTOTAL", "KXMLBTEAMTOTAL"}
SP = {"KXNBASPREAD", "KXNFLSPREAD", "KXNHLSPREAD", "KXNCAAFSPREAD", "KXMLBSPREAD"}
BOOST = GT | TT | SP
TAIL = {"KXNHLTOTAL": 9.5, "KXNBATOTAL": 255.5, "KXNFLTOTAL": 58.5}


def prot(l):
    return l["se"].endswith("PROT")


def ncaab(l):
    s = l["se"]
    return any(t in s for t in ("NCAAMB", "NCAAB", "NCAAWB", "CBB")) or l.get("sport") in ("ncaab", "cbb")


def total_line(tk):
    try:
        return float(tk.split("-")[-1])
    except ValueError:
        return None


def live_rules_ok(l):
    if ncaab(l):
        return False
    s, sd, a, b = l["se"], l["sd"], l.get("a"), l.get("b")
    if a is None:
        return False
    if sd == "yes":
        if s in ML or s in TT:
            pass
        elif s in BOOST:
            return False
        elif not s.endswith("PROT"):
            return False
    else:
        if s not in BOOST:
            return False
        if s in GT:
            fl = TAIL.get(s)
            ln = total_line(l["tk"])
            if fl is None or ln is None or ln < fl:
                return False
    if not (0.80 <= a <= 0.99):
        return False
    if a - (b if b is not None else 0.0) > 0.08 + 1e-9:
        return False
    return True


def g96(l):
    return not (prot(l) and l["sd"] == "yes" and l["a"] is not None and l["a"] < 0.96)
