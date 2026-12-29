#!/usr/bin/env python3
"""Exp 35b = IDEA-54 read-only scan of OTHER on-disk quote logs (not safe_leg_requote_log) for base / base+one-leg pairs with
variant combo YES <= 0.0012 AND added-leg ask >= 0.90. No network, no RFQs. Generic walker: any JSON object with a list under a key
containing 'legs' (leg = ticker string or dict with ticker/market_ticker) and a quote (best_yes, or 1/quoted_mult, or yes price fields).
Pairs matched within one file. Files = every *.json/*.jsonl under data/ and research/ (cache dirs excluded) containing '"rfq' and a quote field.
"""
import os, json, subprocess, math, collections
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
files = subprocess.run("rg -l --no-ignore -g '*.json' -g '*.jsonl' -g '!*cache*' -e '\"rfq' research data | xargs -r rg -l -e 'quoted_mult|best_yes|yes_quotes|yes_bid'",
                       shell=True, cwd=R, capture_output=True, text=True).stdout.split()
files = sorted(f for f in files if 'safe_leg_requote_log' not in f and 'strategy_lab/' not in f)
def legs_of(o):
    for k, v in o.items():
        if 'legs' in k.lower() and isinstance(v, list) and v:
            out = {}
            for l in v:
                if isinstance(l, str) and l.startswith('KX'): out[(l, '')] = None
                elif isinstance(l, dict):
                    t = l.get('ticker') or l.get('market_ticker')
                    if not t: continue
                    a = next((float(l[x]) for x in ('live_ask', 'ask', 'entry_ask', 'pool_ask', 'yes_ask', 'price') if isinstance(l.get(x), (int, float))), None)
                    out[(t, str(l.get('side', '')).lower())] = a
                else: return None
            return out or None
    return None
def yes_of(o):
    if isinstance(o.get('best_yes'), (int, float)) and o['best_yes'] > 0: return round(float(o['best_yes']), 4)
    if isinstance(o.get('quoted_mult'), (int, float)) and o['quoted_mult'] > 0: return round(1 / float(o['quoted_mult']), 4)
    return None
def walk(o, acc):
    if isinstance(o, dict):
        lg = legs_of(o); y = yes_of(o)
        if lg and y: acc.append((frozenset(lg), lg, y, o.get('tag')))
        for v in o.values(): walk(v, acc)
    elif isinstance(o, list):
        for v in o: walk(v, acc)
O = dict(files_scanned=[], records_total=0, pairs_total=0, pairs_added_ask_ge_090=0, pairs_variant_yes_le_00012=0, hits=[])
for f in files:
    p = os.path.join(R, f); acc = []
    try:
        txt = open(p).read(); objs = [json.loads(l) for l in txt.splitlines() if l.strip()] if f.endswith('.jsonl') else [json.loads(txt)]
    except Exception as e:
        O['files_scanned'].append(dict(file=f, error=str(e)[:80])); continue
    for ob in objs: walk(ob, acc)
    # dedupe identical (legset, yes)
    acc = list({(a[0], a[2]): a for a in acc}.values())
    np_ = 0; nsafe = 0; nlow = 0
    for b in acc:
        for v in acc:
            if b[0] < v[0] and len(v[0] - b[0]) == 1:
                (k,), = [tuple(v[0] - b[0])]; a = v[1].get(k); np_ += 1
                nsafe += (a is not None and a >= .9); nlow += v[2] <= .0012
                if a is not None and a >= .9 and v[2] <= .0012:
                    O['hits'].append(dict(file=f, base=b[3], var=v[3], added=k[0], a=a, yes_b=b[2], yes_v=v[2], m=b[2] / v[2], U=math.log(b[2] / v[2]) + math.log(a)))
    O['files_scanned'].append(dict(file=f, records=len(acc), pairs=np_, pairs_added_ask_ge_090=nsafe, pairs_variant_yes_le_00012=nlow))
    O['records_total'] += len(acc); O['pairs_total'] += np_; O['pairs_added_ask_ge_090'] += nsafe; O['pairs_variant_yes_le_00012'] += nlow
json.dump(O, open(os.path.join(H, 'exp35b_other_logs_scan_results.json'), 'w'), indent=1, default=str)
print(json.dumps({k: v for k, v in O.items() if k != 'files_scanned'}, indent=1, default=str))
for x in O['files_scanned']:
    if x.get('pairs') or x.get('error'): print(x)
print(len(O['files_scanned']), 'files')
# Section 2: the 21 safe_leg_requote_log pairs (exp35) whose added-leg ask is missing in that log -> look up the same ticker's ask
# in the scanned rfqs/placed files (all distinct asks found, with file). Descriptive only.
tick_asks = collections.defaultdict(set)
for f in files:
    try:
        txt = open(os.path.join(R, f)).read(); objs = [json.loads(l) for l in txt.splitlines() if l.strip()] if f.endswith('.jsonl') else [json.loads(txt)]
    except Exception: continue
    acc = []
    for ob in objs: walk(ob, acc)
    for _, lg, _, _ in acc:
        for (t, sd), a in lg.items():
            if a is not None: tick_asks[t].add((a, f))
P = json.load(open(os.path.join(H, 'exp35_idea54_tick_results.json')))['pairs']
miss = []
for p in P:
    if p['a'] is None:
        found = sorted(tick_asks.get(p['added'], []))
        miss.append(dict(src=p['src'], base=p['base'], var=p['var'], added=p['added'], yes_b=p['yes_b'], yes_v=p['yes_v'], ticks=p['ticks'], m=round(p['m'], 4),
                         asks_found=sorted(set(a for a, _ in found)), files=sorted(set(f for _, f in found)),
                         U_if_single_ask=(round(math.log(p['m']) + math.log(found[0][0]), 4) if len(set(a for a, _ in found)) == 1 else None)))
O['missing_ask_pairs_enriched'] = miss
O['missing_ask_pairs_summary'] = dict(n=len(miss), with_any_ask=sum(bool(x['asks_found']) for x in miss),
                                      with_ask_ge_090=sum(any(a >= .9 for a in x['asks_found']) for x in miss),
                                      yes_v_le_00012_and_ask_ge_090=sum(any(a >= .9 for a in x['asks_found']) and x['yes_v'] <= .0012 for x in miss))
json.dump(O, open(os.path.join(H, 'exp35b_other_logs_scan_results.json'), 'w'), indent=1, default=str)
print(json.dumps(O['missing_ask_pairs_summary']))
for x in miss: print(x['src'][:30], x['base'], '->', x['var'], x['added'][-28:], x['asks_found'], x['yes_b'], x['yes_v'], x['ticks'], x['m'], x['U_if_single_ask'])
