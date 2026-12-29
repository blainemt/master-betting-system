import json,re,math,collections
R='/workspace/master-betting/'
rows=[json.loads(l) for l in open(R+'research/bankroll_scaling/safe_leg_requote_log.jsonl')]
def tick(x): return x if isinstance(x,str) else (x.get('ticker') or x.get('kalshi_ticker'))
def sport(t):
    m=re.match(r'KX(NBA|NFL|NHL|NCAAB|NCAAF|MLB|WNBA|NCAAMB|CFB|MLS|EPL)',t)
    return m.group(1) if m else re.match(r'(KX[A-Z]+)',t).group(1)
rounds={}
def upd(rfq,**kw):
    r=rounds.setdefault(rfq,{'rfq':rfq});
    for k,v in kw.items():
        if k=='q':
            r['q']=max(r.get('q',0),v);r['nq']=r.get('nq',0)+1
        elif v is not None and r.get(k) is None: r[k]=v
for d in rows:
    ev=d.get('event')
    if ev in ('quotes',):
        if d.get('rfq') and d.get('quoted_mult'): upd(d['rfq'],q=d['quoted_mult'],age=d.get('age_s'),ts2=d.get('ts_pt'),tag=d.get('tag'),src=d.get('source'))
        continue
    if ev in ('rfq_variant','accept_fill') or ev is None:
        if not d.get('rfq') or 'legs' not in d: continue
        legs=d['legs']; 
        asks=[x.get('live_ask') for x in legs if isinstance(x,dict) and x.get('live_ask')]
        upd(d['rfq'],tag=d.get('tag'),src=d['source'],ts=d.get('ts_pt') or d.get('ts_rfq'),n=d.get('n_legs') or len(legs),
            posted=d.get('posted_mult'),tickers=[tick(x) for x in legs],asks=asks if len(asks)==len(legs) else None,
            tc=d.get('tc') or d.get('stake_cc'),model_joint=d.get('model_joint') or d.get('cal_joint'),ask_joint=d.get('ask_joint'))
        if d.get('quoted_mult'): upd(d['rfq'],q=d['quoted_mult'])
        if d.get('quotes') and isinstance(d['quotes'],list):
            for q in d['quotes']:
                pass
out=[]
for r in rounds.values():
    if not(r.get('posted') and r.get('q') and r.get('tickers')): continue
    ts=r.get('ts') or r.get('ts2')
    games={(sport(t),t.split('-')[1]) for t in r['tickers']}
    n=r['n']; 
    r['games']=len(games); r['sg']=n/len(games); r['pct']=r['q']/r['posted']; r['gm']=r['posted']**(-1/n)
    r['ts']=ts; out.append(r)
    if r.get('asks'):
        p=math.prod(r['asks']); r['chk']=(1/p)/r['posted']
print(len(rounds),len(out))
json.dump(out,open('rounds.json','w'))
c=collections.Counter(r['src'] for r in out);print(c)
print(sorted(set(round(r.get('chk',1),3) for r in out if r.get('chk')))[:3],sorted(set(round(r.get('chk',1),3) for r in out if r.get('chk')))[-3:])
