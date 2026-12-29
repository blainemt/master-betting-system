import csv,json,collections,re
import pyarrow.parquet as pq
R='/workspace/master-betting/'
def f(x):
    try: return float(x)
    except: return None
TL=list(csv.DictReader(open('ticket_legs.csv'))); T={x['ticket_id']:x for x in csv.DictReader(open('tickets.csv'))}
by=collections.defaultdict(list)
for x in TL: by[x['leg']].append(x)
D={r['leg']:r for r in csv.DictReader(open('leg_diag.csv'))}
# FT: event->game_id, last ask
ev2gid={}; lastask={}
for l in open(R+'research/forward_tracker/log.jsonl'):
    d=json.loads(l)
    if d['logged_at']<d['tip']:
        ev2gid[d['ticker'].split('-')[1]]=d['game_id']; lastask[d['leg']]=d['ask']
G=pq.read_table(R+'data/cbb/games.parquet',columns=['game_id','home_abbr','home_score','away_abbr','away_score','home_display','away_display']).to_pylist()
G={str(g['game_id']):g for g in G}
rows=[]
for k,v in by.items():
    miss=[x for x in v if x['hit']=='0']
    if len(v)<2 or len(miss)<2: continue
    x=v[0]; d=D.get(k)
    price=next((f(y['price']) for y in v if f(y['price'])),None); price_src='ticket side_ask'
    if price is None and k in lastask: price=f(lastask[k]); price_src='tracker last pre-tip ask'
    if price is None: price_src='unknown'
    mp=f(x['model_p']); cp=f(x['cal_p'])
    line=''; reason=[]; flags=[]
    if x['kind']=='prop' and d:
        a=d['actual']; m=d['mins']
        line=f"{x['family']} actual {a} vs line {x['line']} ({x['side']})"
        if m!='':
            line+=f"; {'TOI' if x['sport']=='nhl' else 'min'} {float(m):.1f}"
        pm=f(d['proj_min']); am=f(d['avg_min_l5'])
        if d['actual']!='' and d['thr']!='':
            gap=float(d['actual'])-float(d['thr'])
            if abs(gap)<=1: reason.append(f"landed within 1 of the line (actual {a} vs {d['thr']}+)")
        if x['sport']=='nba' and m!='' and pm and float(m)<pm-6: reason.append(f"minutes shortfall ({float(m):.0f} vs projected {pm:.1f}); cause unknown (final margin {d['game_margin'] or '?'})")
        elif x['sport']=='nhl' and m!='' and am and float(m)<0.8*am: reason.append(f"low TOI ({float(m):.1f} vs 5-game avg {am:.1f}); cause unknown")
        elif m!='': reason.append('played normal minutes/TOI: outcome variance' if not reason else '')
        if d['n_prev']!='0': flags.append(f"last5 side-rate {d['recent_side_rate'][:4]}")
    elif x['sport']=='ncaab':
        gid=ev2gid.get(x['game']); g=G.get(str(gid)) if gid else None
        if g and g['home_score'] is not None:
            tot=g['home_score']+g['away_score']; line=f"{g['away_abbr']} {g['away_score']} @ {g['home_abbr']} {g['home_score']} (total {tot}); leg {x['family']} {x['side']} {x['line']}"
            if x['family']=='total': reason.append(f"total {tot} vs line {x['line']}: {'under' if x['side']=='yes' else 'over'} landed; pace/score drivers not examined")
            else: reason.append('game result vs line, drivers not examined')
        else: line='final score not found locally'; reason.append('unknown')
    reason=[r for r in reason if r] or ['unknown']
    rows.append(dict(leg=k,date=x['date'],tickets_carrying=len(v),tickets_sunk=len(miss),model_p=round(mp,3) if mp else '',cal_p=round(cp,3) if cp else '',price_implied=price if price is not None else '',price_source=price_src,
        edge_model_minus_price=round(mp-price,3) if mp and price else '',stat_line=line,reason='; '.join(reason),form=' '.join(flags),tags=','.join(sorted({y['ticket_id'].split('|')[0] for y in v}))[:60]))
rows.sort(key=lambda r:(-r['tickets_sunk'],r['leg']))
with open('missed_legs.csv','w',newline='') as fh:
    w=csv.DictWriter(fh,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(len(rows))
for r in rows: print(r['tickets_sunk'],r['tickets_carrying'],r['leg'].replace('KX',''),'|m',r['model_p'],'c',r['cal_p'],'px',r['price_implied'],r['price_source'][:6],'|',r['stat_line'][:90],'|',r['reason'][:100],'|',r['form'])
