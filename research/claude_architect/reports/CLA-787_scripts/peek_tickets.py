"""CLA-787 W6 prep: shape of graded ticket rows in data/real_kalshi_combos.jsonl (counts only; no outcomes printed)."""
import json, collections
c = collections.Counter(); ex = None; ser = collections.Counter(); sd = collections.Counter()
with open("/workspace/master-betting/data/real_kalshi_combos.jsonl") as f:
    for l in f:
        try: r = json.loads(l)
        except Exception: continue
        if "row_type" not in r: continue
        c[(r.get("row_type"), r.get("is_correction"), r.get("ticket_type"))] += 1
        sd[str(r.get("slate_date"))[:10]] += 1
        for g in r.get("legs") or []:
            ser[(g.get("series") or "?")[:22]] += 1
        if ex is None:
            ex = {k: (v if k != "legs" else None) for k, v in r.items() if k not in ("legs",)}
            leg0 = {k: v for k, v in (r.get("legs") or [{}])[0].items() if k not in ("result", "outcome", "expiration_value")}
print(c); print(sorted(sd.items())[-12:]); print(ser.most_common(60))
print({k: ex[k] for k in list(ex)[:40]}); print(leg0)
