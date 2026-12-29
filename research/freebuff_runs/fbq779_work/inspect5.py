#!/usr/bin/env python3
"""Inspect retries, old legs files, and master ticket coverage/date distribution."""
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
print('rows now:', len(rows))
# raw rows with legs/events
fills = [r for r in rows if r.get('event') in ('combo_fill','accept_fill','accept_fill_reconstructed','combo_placed') and isinstance(r.get('legs'),list) and r.get('legs')]
print('raw fill-ish rows:', len(fills))
# multiplicity of order_id / tag / ticket across fill rows
for key in ['order_id','tag','ticket','ticket_id','rfq_id','ticker']:
    c=collections.Counter(r.get(key) for r in fills if r.get(key))
    mult={k:v for k,v in c.items() if v>1}
    print('fill key',key,'unique',len(c),'multi',len(mult),'top',sorted(mult.items(), key=lambda x:-x[1])[:5])

# same tag across different tickers in fills
bytag=collections.defaultdict(set)
for r in fills:
    tag=r.get('tag') or r.get('ticket_id') or r.get('ticket')
    tk=r.get('ticker') or r.get('market_ticker')
    if tag and tk: bytag[tag].add(tk)
print('fill tags with >1 ticker:', [(t,len(ts)) for t,ts in bytag.items() if len(ts)>1][:20])
# same order_id across different tickers
byoid=collections.defaultdict(set)
for r in fills:
    if r.get('order_id'):
        byoid[r['order_id']].add(r.get('ticker') or r.get('market_ticker'))
print('fill order_ids with >1 ticker:', [(t,len(ts)) for t,ts in byoid.items() if len(ts)>1][:20])
# rfq_attempts / placed / decision values
print('rfq_attempts values:', collections.Counter(str(r.get('rfq_attempts')) for r in fills).most_common(10))
print('decision values:', collections.Counter(str(r.get('decision')) for r in fills).most_common(10))
print('accept_fill_reconstructed sample:', json.dumps({k:v for k,v in fills[0].items() if k!='legs'})[:600])

# check all rows with same tag different ticker (including accept fills)
alltag=collections.defaultdict(set)
for r in rows:
    tag=r.get('tag') or r.get('ticket_id') or r.get('ticket')
    tk=r.get('ticker') or r.get('market_ticker')
    if tag and tk and (isinstance(r.get('legs'),list) and r.get('legs')):
        alltag[tag].add(tk)
multi_tags=[(t,len(ts)) for t,ts in alltag.items() if len(ts)>1]
print('\nall-legs rows tags with >1 ticker:', len(multi_tags), multi_tags[:30])

# old legs file sample
for p in ['data/real_bets/kalshi_combo_2026-10-21_legs.json','data/real_bets/kalshi_combo2_2026-10-21_legs.json']:
    fp=os.path.join(ROOT,p)
    if os.path.exists(fp):
        d=json.load(open(fp))
        print('\nlegs file',p,type(d),len(d))
        print(json.dumps(d[0])[:500] if isinstance(d,list) and d else d)
# old mode=combo rows in jsonl
old=[r for r in rows if r.get('mode')=='combo']
print('\nmode=combo rows:', len(old), 'sample:', json.dumps(old[0])[:400])
print('old tickers in leg_grades?', len(set((r.get('market_ticker') or r.get('ticker')) for r in old)))

# Master tickets from leg_grades + settlement
lg=[r for r in rows if r.get('row_type')=='leg_grades']
sett=[r for r in rows if r.get('event')=='settlement']
MON={m:i+1 for i,m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'])}
def iso(tk):
    m=re.search(r'-(\d{2})([A-Z]{3})(\d{2})',str(tk))
    if not m or m.group(2) not in MON: return None
    return f"20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}"
# dedupe lg by ticker choose most complete then latest
lgmap={}
for r in sorted(lg, key=lambda r: (r.get('graded_complete') is True, str(r.get('graded_at')))):
    lgmap[r.get('ticker')]=r
print('\nunique lg tickers:', len(lgmap))
# settlements dedupe by ticker choose stake/pnl nonnull, latest graded
settmap={}
for r in sorted(sett, key=lambda r: (r.get('stake') is not None, str(r.get('graded_at')))):
    settmap[r.get('ticker')]=r
# dates from legs
date_count=collections.Counter()
for tk,r in lgmap.items():
    ds=set()
    for l in r.get('legs') or []:
        d=iso(l.get('market_ticker') or l.get('ticker'))
        if d: ds.add(d)
    if not ds:
        date_count['NONE']+=1
    else:
        # use modal date; if tie use max
        date_count[max(ds)]+=1
# compare derived max-date to settlement slate_date where available
agree=0; tot=0
for tk,sr in settmap.items():
    sd=sr.get('slate_date')
    if sd and tk in lgmap:
        ds=set(iso(l.get('market_ticker') or l.get('ticker')) for l in (lgmap[tk].get('legs') or []))
        ds.discard(None)
        if ds:
            tot+=1
            if max(ds)==sd: agree+=1
print('derived max-leg-date agreement with settlement slate_date:', agree, '/', tot)
print('ticket counts by derived date:', sorted(date_count.items()))
# tickets with settlement pnl
n_pnl=sum(1 for tk in lgmap if tk in settmap and settmap[tk].get('pnl') is not None)
n_stake=sum(1 for tk in lgmap if tk in settmap and settmap[tk].get('stake') is not None)
print('lg tickers with settlement pnl:', n_pnl, 'stake:', n_stake)
# count dates with >=2 tickets with pnl
byd=collections.defaultdict(list)
for tk,r in lgmap.items():
    ds=[iso(l.get('market_ticker') or l.get('ticker')) for l in (r.get('legs') or [])]
    ds=[d for d in ds if d]
    if not ds: continue
    d=max(ds)
    sr=settmap.get(tk)
    byd[d].append((tk, sr.get('pnl') if sr else None, sr.get('stake') if sr else None, sr.get('result') if sr else r.get('ticket_result')))
print('\ndates >=2 tickets:', sum(1 for d,v in byd.items() if len(v)>=2), 'of', len(byd))
for d in sorted(byd):
    v=byd[d]
    print(d, 'n',len(v), 'with_pnl',sum(1 for x in v if x[1] is not None), 'resolved',sum(1 for x in v if x[3] in ('yes','no')))
