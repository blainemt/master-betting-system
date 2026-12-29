"""Collect every PREGAME selected leg in data/real_bets (read-only), with model prob and price."""
import json,glob,re,os
REAL='/workspace/master-betting/data/real_bets'
MON={'OCT':10,'NOV':11,'DEC':12}
def num(x):
    try: return float(x)
    except: return None
rows=[]
def walk(o,f):
    if isinstance(o,dict):
        t=o.get('ticker')
        if isinstance(t,str) and t.startswith('KX') and 'KXMVE' not in t:
            rows.append((f,o)); return
        for v in o.values(): walk(v,f)
    elif isinstance(o,list):
        for v in o: walk(v,f)
for f in sorted(glob.glob(REAL+'/*.json')):
    walk(json.load(open(f)),os.path.basename(f))
out={}
excl={'live':0,'noprob':0,'noprice':0,'issue':0}
for f,o in rows:
    if o.get('issue') or o.get('actual_team'): excl['issue']+=1; continue
    live = o.get('live') is True or o.get('in_game') or 'model_live' in o or 'cur' in o or 'need' in o \
        or str(o.get('start_utc','')).startswith('2099') or 'live' in f.lower() or 'bet4' in f or 'bet5' in f or 'bet6' in f or 'bet7' in f or 'bet8' in f
    if live: excl['live']+=1; continue
    p=None; src=None
    for k in ['model_p','model','hit_prob','est']:
        if num(o.get(k)) is not None: p=num(o[k]); src=k; break
    price=None
    for k in ['ask_at_placement','ask','yes_ask','ask_now','price','ask_live']:
        if num(o.get(k)) is not None: price=num(o[k]); break
    mid=num(o.get('mid')) or num(o.get('mid_live'))
    if price is None: excl['noprice']+=1; continue
    # market-fallback "model" (model_p None & probability_source says market) -> no model prob
    ps=str(o.get('probability_source',''))+str(o.get('pkind',''))
    if p is None or 'market-implied' in ps or 'Kalshi mid' in ps or 'novig' in ps:
        p=None
    side=(o.get('side') or o.get('selection') or 'yes').lower()
    if side not in ('yes','no'): side='yes'
    m=re.search(r'-(\d\d)([A-Z]{3})(\d\d)',o['ticker'])
    date=f"2026-{MON[m.group(2)]:02d}-{m.group(3)}" if m else None
    key=(o['ticker'],side)
    if key in out: 
        out[key]['n_files']+=1; continue
    out[key]=dict(ticker=o['ticker'],side=side,date=date,file=f,p=p,psrc=src,price=price,mid=mid,
                  series=o['ticker'].split('-')[0],event=o['ticker'].rsplit('-',1)[0] if o['ticker'].count('-')>=2 else o['ticker'],
                  leg=o.get('leg') or o.get('desc') or o.get('who'),n_files=1)
print(excl,len(out),'unique pregame legs;',sum(v['p'] is not None for v in out.values()),'with model p')
json.dump(list(out.values()),open('selected_legs.json','w'),indent=1)
