"""CLA-107 probe 1: profile JSON receipts and the requote log (read-only; JSON/JSONL only)."""
import json, glob, collections, sys

ROOT = "/workspace/master-betting/"


def walk_keys(o, prefix, kc, depth=0):
    if depth > 3:
        return
    if isinstance(o, dict):
        for k, v in o.items():
            kc[prefix + k] += 1
            walk_keys(v, prefix + k + ".", kc, depth + 1)
    elif isinstance(o, list) and o:
        walk_keys(o[0], prefix + "[].", kc, depth + 1)


def receipts():
    files = sorted(glob.glob(ROOT + "data/real_bets/*.json"))
    kc = collections.Counter()
    n_att = 0
    for f in files:
        try:
            d = json.load(open(f))
        except Exception as e:
            print("bad", f, e)
            continue
        if isinstance(d, dict):
            for k in d.keys():
                kc[k] += 1
            for k in ("rfq_attempts", "quotes", "all_quotes", "chosen_quote", "quote_list", "rfq"):
                if k in d:
                    walk_keys(d[k], k + ".", kc)
            if d.get("rfq_attempts"):
                n_att += 1
    print("files", len(files), "with rfq_attempts", n_att)
    for k, v in sorted(kc.items(), key=lambda x: -x[1])[:140]:
        print(v, k)


def requote():
    kc = collections.Counter()
    src = collections.Counter()
    ev = collections.Counter()
    n = 0
    for l in open(ROOT + "research/bankroll_scaling/safe_leg_requote_log.jsonl"):
        l = l.strip()
        if not l:
            continue
        try:
            d = json.loads(l)
        except Exception:
            continue
        n += 1
        src[d.get("source")] += 1
        ev[d.get("event")] += 1
        walk_keys(d, "", kc)
    print("rows", n)
    print(ev.most_common(40))
    print(len(src), src.most_common(60))
    for k, v in sorted(kc.items(), key=lambda x: -x[1])[:200]:
        print(v, k)


if __name__ == "__main__":
    {"receipts": receipts, "requote": requote}[sys.argv[1]]()
