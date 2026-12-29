#!/usr/bin/env python3
"""Probe master tickets: date rule, 2027-01-01 tickets, overlaps, retries, outcomes."""
import json, glob, collections, os, re
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = '/workspace/master-betting'
ET = ZoneInfo('America/New_York')
MON = {m:i+1 for i,m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'])}

def load_jsonl(p):
    rows=[]
    with open(p) as f:
        for line in f:
            line=line.strip()
            if line: rows.append(json.loads(line))
    return rows

def iso_tk(tk):
    m=re.search(r'-(\d{2})([A-Z]{3})(\d{2})',str(tk))
    if not m or m.group(2) not in MON: return None
    return f"20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}"

def ts_date(s):
    if not s: return None
    s=str(s)
    try:
        if s.endswith('Z'): s=s[:-1]+'+00:00'
        dt=datetime.fromisoformat(s)
        if dt.tzinfo is None: return s[:10]
        return dt.astimezone(ET).date().isoformat()
    except Exception:
        return None

rows=load_jsonl(ROOT+'/data/real_kalshi_combos.jsonl')
lg=[r for r in rows if r.get('row_type')=='leg_grades']
sett=[r for r in rows if r.get('event')=='settlement']
fills=[r for r in rows if r.get('event') in ('combo_fill','accept_fill','accept_fill_reconstructed','combo_placed') and isinstance(r.get('legs'),list) and r.get('legs')]
old=[r for r in rows if r.get('mode')=='combo']
lgmap={}
for r in sorted(lg, key=lambda r: (r.get('graded_complete') is True, str(r.get('graded_at')))):
    lgmap[r.get('ticker')]=r
settmap={}
for r in sorted(sett, key=lambda r: (r.get('stake') is not None, str(r.get('graded_at')))):
    settmap[r.get('ticker')]=r
# meta maps
meta={}
for r in fills:
    tk=r.get('ticker') or r.get('market_ticker'); meta[tk]=r
for p in sorted(glob.glob(ROOT+'/data/real_bets/*.json')):
    d=json.load(open(p))
    if isinstance(d,dict) and isinstance(d.get('legs'),list) and d.get('legs'):
        tk=d.get('ticker') or d.get('market_ticker')
        if tk and (tk not in meta or (d.get('placed') is True and d.get('stake') is not None)):
            meta[tk]=d
for r in old:
    tk=r.get('market_ticker') or r.get('ticker')
    if tk and tk not in meta: meta[tk]=r

# date for each master ticket
date_info={}
for tk,r in lgmap.items():
    sr=settmap.get(tk) or {}
    m=meta.get(tk) or {}
    legdates=sorted({iso_tk(l.get('market_ticker') or l.get('ticker')) for l in (r.get('legs') or [])} - {None})
    cand={'sett':sr.get('slate_date'),'meta':m.get('slate_date'),
          'ts':ts_date(m.get('ts_pt') or m.get('placed_at') or m.get('placed_at_pt') or old and None),
          'legmax':max(legdates) if legdates else None,'legmin':min(legdates) if legdates else None}
    # choose
    d=cand['sett'] or cand['meta'] or cand['ts'] or cand['legmax']
    date_info[tk]=(d, cand, legdates)

# inspect 2027-01-01
print('--- 2027-01-01 tickets ---')
for tk,(d,c,ld) in date_info.items():
    if d=='2027-01-01' or (ld and max(ld)=='2027-01-01'):
        r=lgmap[tk]; sr=settmap.get(tk,{})
        print(tk, 'date',d, 'legdates',ld, 'tag',r.get('tag'), 'result',sr.get('result'), 'stake',sr.get('stake'),'pnl',sr.get('pnl'))
        print('  legs0-2:', [l.get('market_ticker') for l in (r.get('legs') or [])[:3]])
        print('  cand:', c)

print('\n--- date disagreements settlement vs derived legmax/ts ---')
n=0
for tk,(d,c,ld) in date_info.items():
    if c['sett'] and c['legmax'] and c['sett']!=c['legmax']:
        n+=1
        if n<=20:
            print(tk,'sett',c['sett'],'meta',c['meta'],'ts',c['ts'],'legmin',c['legmin'],'legmax',c['legmax'],'nlegdates',len(ld), 'span', ld[:4])
print('total disagreements sett vs legmax:', n)

print('\n--- multi-tag tickets in raw fills/rb/all-legs ---')
alltag=collections.defaultdict(set)
for r in rows:
    tag=r.get('tag') or r.get('ticket_id') or r.get('ticket')
    tk=r.get('ticker') or r.get('market_ticker')
    if tag and tk and isinstance(r.get('legs'),list) and r.get('legs'):
        alltag[tag].add(tk)
for tag,ts in alltag.items():
    if len(ts)>1:
        print(tag, len(ts))
        for tk in list(ts)[:4]:
            d,c,ld=date_info.get(tk,(None,{},[]))
            print('  ',tk,'date',d,'sett_slate',c.get('sett'),'meta_slate',c.get('meta'),'ts',c.get('ts'),'legmax',c.get('legmax'), 'meta_tag', (meta.get(tk) or {}).get('tag'), 'nlegs', len(lgmap.get(tk,{}).get('legs',[])) if tk in lgmap else None)
print('\nD21_NFLNBA70_100 tickets raw rows:')
for r in rows:
    if (r.get('tag') or r.get('ticket_id') or r.get('ticket'))=='D21_NFLNBA70_100' and isinstance(r.get('legs'),list) and r.get('legs'):
        tk=r.get('ticker') or r.get('market_ticker')
        print(' ', r.get('event'), tk, 'slate',r.get('slate_date'),'ts',r.get('ts_pt') or r.get('placed_at'),'order',r.get('order_id'),'nlegs',len(r.get('legs',[])),'stake',r.get('stake') or r.get('all_in'))

# master ticket counts/outcomes by datetime
master={}
for tk,r in lgmap.items():
    d,c,ld=date_info[tk]
    sr=settmap.get(tk,{})
    master[tk]={'date':d,'legs':[(l.get('market_ticker') or l.get('ticker'), str(l.get('side')).lower()) for l in (r.get('legs') or [])],
                'leg_res':[(l.get('result'), l.get('outcome'), l.get('side_ask')) for l in (r.get('legs') or [])],
                'won': (sr.get('result')=='yes'), 'result': sr.get('result'), 'stake': sr.get('stake'),'pnl': sr.get('pnl'),
                'tag': (meta.get(tk) or {}).get('tag') or r.get('tag'), 'cand':c, 'n_legs':len(r.get('legs') or [])}
bydate=collections.defaultdict(list)
for tk,m in master.items():
    if m['date']: bydate[m['date']].append(tk)
print('\n--- dates summary (>=2 tickets) ---')
tot_wins=0
for d in sorted(bydate):
    v=bydate[d]
    wins=sum(1 for tk in v if master[tk]['won'])
    tot_wins+=wins
    if len(v)>=2:
        # mean pairwise jaccard
        js=[]
        for i in range(len(v)):
            for j in range(i+1,len(v)):
                a=set(master[v[i]]['legs']); b=set(master[v[j]]['legs'])
                js.append(len(a&b)/max(1,len(a|b)))
        meanj=sum(js)/len(js) if js else 0
        maxj=max(js) if js else 0
        # max leg share
        cnt=collections.Counter()
        for tk in v:
            for leg in set(master[tk]['legs']): cnt[leg]+=1
        maxshare=max(cnt.values())/len(v) if cnt else 0
        print(d, 'n',len(v),'wins',wins,'meanJ',round(meanj,3),'maxJ',round(maxj,3),'maxshare',round(maxshare,3))
    else:
        print(d,'n',len(v),'wins',wins,'(single)')
print('total wins:', tot_wins, 'total tickets:', len(master))
