#!/usr/bin/env python3
"""Inspect ticket metadata for ladder / requote structure (Dec 26 and overall)."""
import json, glob, collections, os, re

ROOT = '/workspace/master-betting'
def load_jsonl(p):
    rows=[]
    with open(p) as f:
        for line in f:
            line=line.strip()
            if line: rows.append(json.loads(line))
    return rows

rows = load_jsonl(ROOT + '/data/real_kalshi_combos.jsonl')
fills = [r for r in rows if r.get('event') in ('combo_fill','accept_fill','accept_fill_reconstructed','combo_placed') and isinstance(r.get('legs'),list) and r.get('legs')]
# dedupe fills by ticker choose most complete
bytk = {}
for r in fills:
    tk = r.get('ticker') or r.get('market_ticker')
    score = (1 if r.get('slate_date') else 0) + (1 if r.get('placed') is True else 0) + (1 if r.get('stake') is not None or r.get('all_in') is not None else 0) + (1 if r.get('order_id') else 0)
    prev = bytk.get(tk)
    if prev is None or score > prev[0]:
        bytk[tk] = (score, r)
fills = [v[1] for v in bytk.values()]
print('unique fill tickers:', len(fills))

# rb ticket dict files (with legs), keep those with event combo_fill/accept_fill or placed
fs = sorted(glob.glob(ROOT + '/data/real_bets/*.json'))
rb = []
for p in fs:
    d = json.load(open(p))
    if isinstance(d, dict) and isinstance(d.get('legs'), list) and d.get('legs'):
        rb.append((os.path.basename(p), d))
print('rb ticket files:', len(rb))
# unify metadata by ticker from fills and rb
meta = {}
for r in fills:
    tk = r.get('ticker') or r.get('market_ticker')
    meta[tk] = {'src':'fill','ticker':tk,'tag':r.get('tag') or r.get('ticket_id') or r.get('ticket'),
                'ticket':r.get('ticket') or r.get('ticket_id'),'wave_id':r.get('wave_id'),
                'blaine_request_id':r.get('blaine_request_id'),'row':r}
for p, d in rb:
    tk = d.get('ticker') or d.get('market_ticker')
    if not tk: continue
    cur = meta.get(tk)
    # prefer placed/filled with stake
    if cur is None or (d.get('placed') is True and d.get('stake') is not None):
        meta[tk] = {'src':'rb:'+p,'ticker':tk,'tag':d.get('tag') or d.get('ticket_id') or d.get('ticket'),
                    'ticket':d.get('ticket') or d.get('ticket_id'),'wave_id':d.get('wave_id'),
                    'blaine_request_id':d.get('blaine_request_id'),'row':d}
print('unique meta tickers:', len(meta))
# Dec 26 tickets metadata
d26 = []
for tk, m in meta.items():
    r = m['row']
    sd = r.get('slate_date')
    if sd == '2026-12-26':
        legs = r.get('legs', [])
        d26.append((r.get('ts_pt') or r.get('placed_at') or '', m['tag'], m['ticket'], m['wave_id'], m['blaine_request_id'],
                    r.get('requested_target') or r.get('target_multiple'), r.get('model_floor'), r.get('stake') or r.get('all_in'),
                    len(legs), tk, r.get('placed'), r.get('event')))
d26.sort()
print('\nDec26 tickets from fills/rb:', len(d26))
for x in d26:
    print(x)
# count tags duplicates on same date
bydate = collections.defaultdict(list)
for tk, m in meta.items():
    r = m['row']
    sd = r.get('slate_date')
    if not sd: continue
    bydate[sd].append((m['tag'], m['ticket'], m['wave_id'], m['blaine_request_id'], r.get('requested_target') or r.get('target_multiple'), tk))
print('\ndates with meta:', sorted((d, len(v)) for d,v in bydate.items()))
# check duplicated tag/ticket per date
dups=[]
for d, v in bydate.items():
    c=collections.Counter(x[0] for x in v)
    for tag,n in c.items():
        if n>1:
            dups.append((d,tag,n))
print('duplicate tags per date:', dups[:40], 'total', len(dups))
# check tags ending _B or same wave
print('\ntag suffix check:')
for d, v in bydate.items():
    for x in v:
        if x[0] and str(x[0]).endswith('_B'):
            print(d, x)
# check wave groups on Dec26 and other dates: show multiple tags per wave
for d in sorted(bydate):
    v=bydate[d]
    waves=collections.defaultdict(list)
    for x in v:
        waves[(x[2],x[3])].append(x)
    multi={k:ws for k,ws in waves.items() if len(ws)>1}
    print('DATE',d,'tickets',len(v),'waves',len(waves),'multi-ticket waves',len(multi))
    if d=='2026-12-26':
        for k,ws in multi.items():
            print('  wave',k,'n',len(ws))
            for w in ws: print('   ',w[0],w[1],w[4],w[5],w[6])
