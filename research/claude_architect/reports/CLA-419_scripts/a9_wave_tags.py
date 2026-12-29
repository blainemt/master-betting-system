"""CLA-419 analysis 9: which ticket tags (waves) carried the two most-reused Dec 26 and Dec 21 assists legs."""
import json, os, collections
OUT = os.path.dirname(os.path.abspath(__file__)) + "/"
L = [json.loads(l) for l in open(OUT + "ast_legs_flagged.jsonl")]
for tk in ("KXNBAASTPROT-26DEC26MEMLAC-LACBINGRAM7-2", "KXNBAASTPROT-26DEC26MEMLAC-MEMCBOOZER27-2",
           "KXNBAASTPROT-26DEC21DENLAC-LACBINGRAM7-2", "KXNBAASTPROT-26DEC21PHXMIN-MINADOSUNMU13-2"):
    rs = [r for r in L if r["t"] == tk]
    tags = collections.Counter((r.get("tag") or "none") for r in rs)
    pref = collections.Counter(((r.get("tag") or "none").rstrip("0123456789_abcdefghijklmnopqrstuvwxyz") or (r.get("tag") or "none")) for r in rs)
    print(tk, "slots", len(rs), "tickets' leg counts", sorted(r["tn"] for r in rs), "tags", dict(tags))
