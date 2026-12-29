#!/usr/bin/env python3
"""Grade every leg of a slate's Kalshi tickets from the public Kalshi markets API (read-only).
Usage: python3 grade_legs.py 2026-12-23"""
import json, os, sys, time, urllib.request, urllib.error, collections, statistics as st
SD = sys.argv[1] if len(sys.argv) > 1 else '2026-12-16'
BASE = 'https://api.elections.kalshi.com/trade-api/v2/markets?tickers='
rows = [json.loads(l) for l in open('data/real_kalshi_combos.jsonl') if l.strip()]

receipts_by_oid = {}
if os.path.isdir('data/real_bets'):
    for fn in sorted(os.listdir('data/real_bets')):
        if not fn.endswith('.json'): continue
        try:
            rec = json.load(open(f'data/real_bets/{fn}'))
        except Exception:
            continue
        if isinstance(rec, dict):
            roid = rec.get('order_id') or ((rec.get('order_ids') or [None])[0])
            if roid:
                receipts_by_oid[roid] = rec

tix = []
seen_oid = set()
for r in rows:
    if r.get('slate_date') != SD: continue
    if r.get('row_type') or r.get('event') not in (None, 'accept_fill', 'combo_fill', 'combo_placed'): continue
    oid = (
        r.get('order_id')
        or ((r.get('order_ids') or [None])[0])
        or (r.get('order') or {}).get('order_id')
        or ((r.get('fills') or [{}])[0].get('order_id') if r.get('fills') else None)
    )
    if oid:
        if oid in seen_oid: continue
        seen_oid.add(oid)
        if oid in receipts_by_oid:
            r = {**receipts_by_oid[oid], **{k: v for k, v in r.items() if v is not None}}
    if not r.get('legs'): continue
    tix.append(r)

sett = {}
for r in rows:
    if r.get('event') == 'settlement' and r.get('slate_date') == SD:
        sett[r.get('ticket_id') or r.get('tag') or r.get('ticker')] = r

uniq = sorted({l['ticker'] for t in tix for l in t['legs'] if isinstance(l, dict) and l.get('ticker')})
res = {}
for i in range(0, len(uniq), 50):
    chunk = uniq[i:i+50]
    req = urllib.request.Request(BASE + ','.join(chunk) + '&limit=100', headers={'User-Agent': 'mb-audit'})
    for attempt in range(6):
        try:
            if i > 0 or attempt > 0:
                time.sleep(0.35 * (2 ** attempt) if attempt > 0 else 0.35)
            data = json.load(urllib.request.urlopen(req, timeout=30))
            break
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 5:
                time.sleep(1.5 * (2 ** attempt))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, OSError):
            if attempt < 5:
                time.sleep(1.5 * (2 ** attempt))
                continue
            raise
    for m in data.get('markets', []):
        res[m['ticker']] = (m.get('result') or '', m.get('status'))

legs_out = []
for t in tix:
    tag = t.get('tag') or t.get('ticket_id') or t.get('id') or 'unknown'
    for l in t['legs']:
        if not isinstance(l, dict) or not l.get('ticker'): continue
        r_, stt = res.get(l['ticker'], ('', 'missing'))
        side = (l.get('side') or 'yes').lower()
        hit = None if r_ not in ('yes', 'no') else (r_ == side)
        is_live = bool(l.get('is_live')) or bool(l.get('live')) or ('LIVE' in str(tag))
        is_prot = 'PROT' in l['ticker']
        ask_val = l.get('side_ask') if l.get('side_ask') is not None else (l.get('ask') if l.get('ask') is not None else l.get('live_ask'))
        legs_out.append(dict(
            tag=tag, live=is_live, prot=is_prot, ticker=l['ticker'],
            leg=l.get('leg') or l.get('title') or l.get('ticker'), side=side,
            stat=l.get('stat_type') or l.get('stat'), sport=l.get('sport'),
            game=l.get('game') or l.get('game_key'), ask=ask_val,
            model_p=l.get('model_p'), result=r_, status=stt, hit=hit,
            n_legs=t.get('n_legs') or len(t['legs'])
        ))

g = [x for x in legs_out if x['hit'] is not None]
voids = [x for x in legs_out if x['result'] == 'scalar']
def summ(xs):
    xs = [x for x in xs if x['hit'] is not None and x['ask'] is not None]
    if not xs: return None
    return dict(n=len(xs), hit=round(sum(x['hit'] for x in xs)/len(xs), 4), ask=round(sum(x['ask'] for x in xs)/len(xs), 4))

out = dict(slate=SD, tickets=len(tix), legs=len(legs_out), unique_markets=len(uniq),
           graded=len(g), scalar_voids=len(voids), ungraded=len(legs_out)-len(g)-len(voids),
           overall=summ(legs_out))
bs = collections.defaultdict(list); bside = collections.defaultdict(list); bsp = collections.defaultdict(list); bm = collections.defaultdict(list); bprot = collections.defaultdict(list)
for x in legs_out:
    bs[x['stat']].append(x); bside[x['side']].append(x); bsp[x['sport']].append(x)
    bprot[('YES_PROT' if x['prot'] and x['side']=='yes' else ('NO_PROT' if x['prot'] else ('YES_REG' if x['side']=='yes' else 'NO_REG')))].append(x)
    mp = x['model_p']
    bm['no_model' if mp is None else ('model>=ask' if x['ask'] is not None and mp >= x['ask'] else 'model<ask')].append(x)
out['by_stat'] = {str(k): summ(v) for k, v in bs.items()}
out['by_side'] = {k: summ(v) for k, v in bside.items()}
out['by_prot_side'] = {k: summ(v) for k, v in bprot.items()}
out['by_sport'] = {str(k): summ(v) for k, v in bsp.items()}
out['by_model_gate'] = {k: summ(v) for k, v in bm.items()}

per = []
for t in tix:
    tag = t.get('tag') or t.get('ticket_id') or t.get('id') or 'unknown'
    L = [x for x in legs_out if x['tag'] == tag]
    miss = [x for x in L if x['hit'] is False]
    vd = [x for x in L if x['result'] == 'scalar']
    ungr = [x for x in L if x['hit'] is None and x['result'] != 'scalar']
    per.append(dict(tag=tag, n_legs=t.get('n_legs') or len(L), misses=len(miss), voids=len(vd), ungraded=len(ungr),
                    missed=[f"{x['leg']} [{x['side']}] ask {x['ask']} model {x['model_p']}" for x in miss]))
out['per_ticket'] = per

seen = {}
for x in legs_out:
    if not x['live']: seen.setdefault((x['ticker'], x['side']), x)
U = list(seen.values())
def gate(x):
    mp = x['model_p']
    return 'no_model' if mp is None else ('model>=ask' if x['ask'] is not None and mp >= x['ask'] else 'model<ask')
gu = collections.defaultdict(list); gp = collections.defaultdict(list)
for x in U:
    gu[gate(x)].append(x)
    gp[('YES_PROT' if x['prot'] and x['side']=='yes' else ('NO_PROT' if x['prot'] else ('YES_REG' if x['side']=='yes' else 'NO_REG')))].append(x)
out['pregame_unique_by_model_gate'] = {k: summ(v) for k, v in gu.items()}
out['pregame_unique_by_prot_side'] = {k: summ(v) for k, v in gp.items()}
out['pregame_unique_overall'] = summ(U)
out['live_overall'] = summ([x for x in legs_out if x['live']])
out['pregame_overall'] = summ([x for x in legs_out if not x['live']])
out['legs_detail'] = legs_out
mc = collections.Counter((x['ticker'], x['leg'], x['side'], x['ask'], x['model_p'], x['prot'], x['live']) for x in legs_out if x['hit'] is False)
out['missed_legs_by_ticket_count'] = [dict(ticker=k[0], leg=k[1], side=k[2], ask=k[3], model_p=k[4], prot=k[5], live=k[6], tickets=v) for k, v in mc.most_common()]
gc = collections.Counter(x['game'] for x in legs_out if x['hit'] is False)
out['misses_by_game'] = dict(gc.most_common())
json.dump(out, open(f'research/execution_audit/{SD}_leg_grades.json', 'w'), indent=1)
print(json.dumps({k: out[k] for k in ('tickets','legs','unique_markets','graded','scalar_voids','ungraded','overall','by_side','by_prot_side','by_model_gate','misses_by_game','pregame_unique_by_model_gate','pregame_unique_by_prot_side','pregame_unique_overall','live_overall','pregame_overall')}, indent=2))
print("--- PER TICKET ---")
for p in per: print(p['tag'], p['n_legs'], 'miss', p['misses'], 'void', p['voids'], 'ungr', p['ungraded'])
print("--- TOP MISSED LEGS ---")
for m in out['missed_legs_by_ticket_count'][:25]: print(m)
