"""CLA-107 probe 2: print one sample of each row type that carries quote timing (read-only)."""
import json, glob, sys

ROOT = "/workspace/master-betting/"


def short(o, n=1800):
    s = json.dumps(o)
    return s[:n]


def requote_samples():
    seen = {}
    for l in open(ROOT + "research/bankroll_scaling/safe_leg_requote_log.jsonl"):
        l = l.strip()
        if not l:
            continue
        try:
            d = json.loads(l)
        except Exception:
            continue
        ev = d.get("event")
        key = (ev, d.get("source"))
        if ev in ("rfq_variant", "quotes", "skip", "re_rfq", "accept_fill") and ev not in seen:
            seen[ev] = 1
            dd = dict(d)
            if isinstance(dd.get("legs"), list):
                dd["legs"] = dd["legs"][:2]
            if isinstance(dd.get("quotes"), list):
                dd["quotes"] = dd["quotes"][:3]
            print("==", ev, d.get("source"))
            print(short(dd, 2600))


def gb145():
    for f in ("rfq_round1_results.json", "rfq_round2_results.json"):
        d = json.load(open(ROOT + "research/discovery/gb145_rfq_experiments/" + f))
        print(f, type(d).__name__, len(d))
        x = d[0] if isinstance(d, list) else d[list(d.keys())[0]]
        print(short(x, 3500))


def receipt_sample():
    for f in sorted(glob.glob(ROOT + "data/real_bets/2026-12-26_D26EVE_PROT_500X.json")):
        d = json.load(open(f))
        dd = {k: v for k, v in d.items() if k != "legs"}
        print(short(dd, 5000))
    n = 0
    for f in sorted(glob.glob(ROOT + "data/real_bets/*.json")):
        d = json.load(open(f))
        if isinstance(d, dict) and d.get("rfq_attempts"):
            n += 1
            if n <= 2:
                print("== rfq_attempts", f)
                print(short(d["rfq_attempts"], 3000))
        if isinstance(d, dict) and d.get("quotes_seen") and n < 4:
            print("== quotes_seen", f, short(d["quotes_seen"], 600))


def cla057():
    p = ROOT + "research/claude_architect/reports/CLA-057_scripts/dataset_a_dedup.jsonl"
    for i, l in enumerate(open(p)):
        if i < 3:
            print(l.strip()[:600])
    print(sum(1 for _ in open(p)))


def pairs():
    d = json.load(open(ROOT + "research/market_scout/combo_multiplier_mechanics_2026-12-26.json"))
    print(short(d["q1_quotes_shopping"], 5000))
    print(short(d["pairs_detail"][60], 1200))
    print(short(d["fills_detail"][-1], 1500))


if __name__ == "__main__":
    {"requote": requote_samples, "gb145": gb145, "receipt": receipt_sample, "cla057": cla057, "pairs": pairs}[sys.argv[1]]()
