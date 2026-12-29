import json, requests, sys
S=requests.Session(); S.headers['User-Agent']='Mozilla/5.0 research'
B='https://data-api.polymarket.com/v2'
n=0
def get(path, **p):
    global n; n+=1
    try:
        r=S.get(B+path, params=p, timeout=20)
        try: j=r.json()
        except Exception: j=r.text[:200]
        return r.status_code, j
    except Exception as e:
        return 'ERR', str(e)[:200]
def rows(j):
    if isinstance(j, list): return j
    if isinstance(j, dict):
        for k in ('data','positions','activity','trades','results'):
            if isinstance(j.get(k), list): return j[k]
    return []
out={}
for name,w in [('trinity1248','0x120640a1deffe6b53e291eba74acf1dbe8274528'),('MumiaTriste','0x1109da04152c38666464f5adb5d7c55618810b2c')]:
    st,j=get('/user-stats', user=w)
    atp=(j.get('all_time_pnl') if isinstance(j, dict) else None) or {}
    if not atp and isinstance(j, dict) and isinstance(j.get('data'), dict): atp=j['data'].get('all_time_pnl') or {}
    print(name,'user-stats',st,'combo',atp.get('realized_combo_pnl'),'mkt',atp.get('realized_market_pnl'),'vol',atp.get('volume_usdc'), 'keys', list(j.keys())[:8] if isinstance(j, dict) else type(j))
    for path,p in [('/positions',dict(user=w,status='CLOSED',limit=50)),('/positions',dict(user=w,status='OPEN',limit=50)),('/activity',dict(user=w,type='TRADE',limit=100)),('/trades',dict(user=w,limit=100))]:
        st,j=get(path, **p)
        rr=rows(j)
        comb=[x for x in rr if isinstance(x, dict) and (' AND ' in (x.get('title') or '') or (x.get('condition_id') or x.get('conditionId') or '').endswith('000000'))]
        print('  ',path,p.get('status',''),st,'n=',len(rr),'combo=',len(comb), 'topkeys', list(j.keys())[:6] if isinstance(j, dict) else '')
        if rr and isinstance(rr[0], dict):
            print('     keys', sorted(rr[0].keys()))
            ex = comb[0] if comb else rr[0]
            print('     ex', json.dumps(ex)[:1500])
        elif not rr:
            print('     body', json.dumps(j)[:300])
print('requests', n)
