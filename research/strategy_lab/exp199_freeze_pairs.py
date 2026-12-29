"""Exp 199 pair freezer. Reads data/real_kalshi_combos.jsonl accept_fill rows (slate_date 2026-12-04, tags ACa AEa AIa AJa AKa ALa) and writes exp199_frozen_pairs.json:
every same-game (TOTAL side yes, SPREAD side no) pair per ticket with each leg's cal (cal_use else cal_p), ask (side_ask first, then the exp157 ask_of fallbacks) and game. Uses NO outcome data. Run once, before any Dec 4 NCAAB game settles."""
import os, sys, json, collections, datetime
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import exp197_lib as L
TAGS = ('ACa', 'AEa', 'AIa', 'AJa', 'AKa', 'ALa')
rows = [json.loads(l) for l in open(os.path.join(L.ROOT, 'data', 'real_kalshi_combos.jsonl')) if l.strip()]
A = [r for r in rows if r.get('event') == 'accept_fill' and r.get('tag') in TAGS and r.get('slate_date') == '2026-12-04']
assert len(A) == 6, len(A)
pairs = []; tickets = []
for r in A:
    tickets.append(dict(tag=r['tag'], mve=r['ticker'], order_id=r.get('order_id'), n_legs=len(r['legs'])))
    by = collections.defaultdict(list)
    for l in r['legs']: by[l['ticker'].split('-')[1]].append(l)
    for ev, ls in sorted(by.items()):
        T = [l for l in ls if l['ticker'].startswith('KXNCAAMBTOTAL') and str(l.get('side')).lower() == 'yes']; S = [l for l in ls if l['ticker'].startswith('KXNCAAMBSPREAD') and str(l.get('side')).lower() == 'no']
        for t in T:
            for s in S:
                pairs.append(dict(tag=r['tag'], mve=r['ticker'], event=ev, game_id=str(t.get('game')), total=dict(ticker=t['ticker'], side='yes', cal=L.cal_of(t), ask=L.ask_of(t), line=t.get('line')), spread=dict(ticker=s['ticker'], side='no', cal=L.cal_of(s), ask=L.ask_of(s), line=s.get('line'))))
uniq = {}
for p in pairs: uniq.setdefault((p['total']['ticker'], p['spread']['ticker']), []).append(p)
out = dict(frozen_at=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S PT (box clock)'), source='data/real_kalshi_combos.jsonl accept_fill rows, slate_date 2026-12-04', tickets=tickets, n_ticket_pairs=len(pairs), n_unique_pairs=len(uniq),
           n_games=len({p['event'] for p in pairs}), pairs_per_ticket=dict(collections.Counter(p['tag'] for p in pairs)), pairs=pairs)
assert all(p['total']['cal'] is not None and p['total']['ask'] is not None and p['spread']['cal'] is not None and p['spread']['ask'] is not None for p in pairs)
json.dump(out, open(os.path.join(H, 'exp199_frozen_pairs.json'), 'w'), indent=1)
print(out['n_ticket_pairs'], out['n_unique_pairs'], out['n_games'], out['pairs_per_ticket'])
