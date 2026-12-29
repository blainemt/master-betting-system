#!/usr/bin/env python3
"""Inspect receipts: settlements vs leg_grades, Dec26 overlaps, rb ticket details."""
import json, glob, collections, re, os

ROOT = '/workspace/master-betting'
def load_jsonl(p):
    rows=[]
    with open(p) as f:
        for line in f:
            line=line.strip()
            if line: rows.append(json.loads(line))
    return rows

rows = load_jsonl(ROOT + '/data/real_kalshi_combos.jsonl')
sett = [r for r in rows if r.get('event')=='settlement']
lg = [r for r in rows if r.get('row_type')=='leg_grades']
fills = [r for r in rows if r.get('event') in ('combo_fill','accept_fill','accept_fill_reconstructed','combo_placed') and isinstance(r.get('legs'),list) and r.get('legs')]

print('settlement n', len(sett), 'unique ticker', len(set(r.get('ticker') for r in sett)))
print('settlement with slate_date', sum(1 for r in sett if r.get('slate_date')))
print('settlement with stake', sum(1 for r in sett if r.get('stake') is not None), 'pnl', sum(1 for r in sett if r.get('pnl') is not None), 'ticker', sum(1 for r in sett if r.get('ticker')))
sd = collections.Counter(r.get('slate_date') for r in sett if r.get('slate_date'))
print('settlement dates:', sorted(sd.items()))
print('settlement result:', collections.Counter(r.get('result') for r in sett))
print('settlement won:', collections.Counter(r.get('won') for r in sett))
tk_sett = collections.defaultdict(list)
for r in sett:
    tk_sett[r.get('ticker')].append(r)
print('settle ticker multiplicity:', collections.Counter(len(v) for v in tk_sett.values()).most_common())
lg_tk = set(r.get('ticker') for r in lg)
print('settle tickers in lg:', len(set(tk_sett) & lg_tk), 'settle unique', len(tk_sett))
# pnl sum by date
print('\n-- settlement per date summary --')
for d in sorted(sd):
    sub=[r for r in sett if r.get('slate_date')==d]
    st=sum((r.get('stake') or 0) for r in sub)
    pn=sum((r.get('pnl') or 0) for r in sub)
    w=sum(1 for r in sub if r.get('won') is True)
    print(d, 'n',len(sub),'wins',w,'stake',round(st,2),'pnl',round(pn,2),'avg_stake',round(st/max(1,len(sub)),2))

# Dec26 files + fill rows: match D26W4_100X etc
print('\n-- Dec26 fill rows / rb ticket files with overlap examples --')
dec26_r = []
for p in sorted(glob.glob(ROOT+'/data/real_bets/2026-12-26_*.json')):
    d=json.load(open(p))
    if isinstance(d,dict) and isinstance(d.get('legs'),list) and d.get('legs'):
        dec26_r.append((os.path.basename(p), d))
print('dec26 rb files with legs:', len(dec26_r))
# also fill rows with slate_date dec26
dec26_f = [r for r in fills if r.get('slate_date')=='2026-12-26']
print('dec26 fill rows:', len(dec26_f))
for name,d in dec26_r:
    if any(x in name for x in ['D26W4_100X','D26W4_MAX99X','D26_80_50X','D26_85_50X','D26W3_85_MAX']):
        legs=d.get('legs',[])
        print(name, 'nlegs',len(legs), 'ticker', d.get('ticker'), 'stake', d.get('stake'), 'all_in', d.get('all_in'), 'placed', d.get('placed'), 'event', d.get('event'))
        print('  leg0:', json.dumps({k:legs[0].get(k) for k in ['ticker','market_ticker','side','slate_date','result','outcome','ask','side_ask','hit']}))
# overlap between D26W4_100X and D26W4_MAX99X using "leg key = ticker+side"
def legset(d):
    out=set()
    for l in d.get('legs',[]):
        tk=l.get('ticker') or l.get('market_ticker')
        sd=l.get('side')
        out.add((tk,sd))
    return out
by={os.path.basename(p):d for p,d in dec26_r}
for a,b in [('2026-12-26_D26W4_100X.json','2026-12-26_D26W4_MAX99X.json'),('2026-12-26_D26_80_50X.json','2026-12-26_D26_85_50X.json'),('2026-12-26_D26W3_85_MAX.json','2026-12-26_D26W4_100X.json')]:
    if a in by and b in by:
        sa,sb=legset(by[a]),legset(by[b])
        print('OVERLAP',a,b,'sizes',len(sa),len(sb),'inter',len(sa&sb),'union',len(sa|sb),'jacc',round(len(sa&sb)/max(1,len(sa|sb)),3))

# rb ticket files summary by slate_date
print('\n-- rb tickets by date (event breakdown, stake availability) --')
fs=sorted(glob.glob(ROOT+'/data/real_bets/*.json'))
rb=[]
for p in fs:
    d=json.load(open(p))
    if isinstance(d,dict) and isinstance(d.get('legs'),list) and d.get('legs'):
        rb.append((p,d))
byd=collections.defaultdict(lambda: [0,0,0,collections.Counter()])
for p,d in rb:
    key=d.get('slate_date') or 'NONE'
    byd[key][0]+=1
    if d.get('stake') is not None or d.get('all_in') is not None or d.get('allin') is not None: byd[key][1]+=1
    if d.get('order_id'): byd[key][2]+=1
    byd[key][3][str(d.get('event'))]+=1
for k in sorted(byd):
    v=byd[k]
    print(k,'n',v[0],'stake_n',v[1],'order_n',v[2],'events',dict(v[3]))
