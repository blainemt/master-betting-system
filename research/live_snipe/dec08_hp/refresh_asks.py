"""Refetch live Kalshi asks/bids/sizes for the NHL legs in pool.json and all legs in cbbpool.json (p_cal/model_p untouched)."""
import json,sys,time
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0,'/tmp'); sys.path.insert(0,'/workspace/master-betting')
import kq
from research.live_snipe.preplacement_check import kalshi_taker_fee
PT=ZoneInfo('America/Los_Angeles')
def fetch_map(tk):
    M={}; tk=sorted(set(tk))
    for i in range(0,len(tk),80):
        s,j=kq.req('GET','/trade-api/v2/markets?limit=200&tickers='+','.join(tk[i:i+80]))
        if s!=200: print('markets fail',s); continue
        for m in j.get('markets') or []: M[m['ticker']]=m
    return M
def upd(l,m,side,key_status='status'):
    ya=float(m.get('yes_ask_dollars') or 0); yb=float(m.get('yes_bid_dollars') or 0); na=float(m.get('no_ask_dollars') or 0); nb=float(m.get('no_bid_dollars') or 0)
    if side=='no': l['ask']=na; l['bid']=nb; l['ask_size']=float(m.get('yes_bid_size_fp') or 0); l['fee']=kalshi_taker_fee(na,1) if na else l.get('fee')
    else: l['ask']=ya; l['bid']=yb; l['ask_size']=float(m.get('yes_ask_size_fp') or 0); l['fee']=kalshi_taker_fee(ya,1) if ya else l.get('fee')
    l['yes_ask']=ya; l['yes_bid']=yb; l['no_ask']=na; l['no_bid']=nb; l['no_ask_size']=float(m.get('yes_bid_size_fp') or 0)
    l['status']=m.get('status') or l.get('status'); l['ask_refetched_pt']=datetime.now(PT).isoformat(timespec='seconds'); l['ts_quote']=l['ask_refetched_pt']
    try:
        import leg_diag_log; l['lead_h']=leg_diag_log.lead_hours(l['ts_quote'], l.get('tip'))
    except Exception:
        pass
C=json.load(open('cbbpool.json')); M=fetch_map(c['t'] for c in C); n=0
for c in C:
    m=M.get(c['t'])
    if m: upd(c,m,c['bet_side']); n+=1
json.dump(C,open('cbbpool.json','w')); print('cbb',n,'of',len(C))
NB=json.load(open('pool.json')); nh=[l for l in NB['legs'] if l['lg']=='nhl']; M=fetch_map(l['t'] for l in nh); n=0
for l in nh:
    m=M.get(l['t'])
    if m: upd(l,m,l['side']); n+=1
NB['asks_refetched_pt']=datetime.now(PT).isoformat(timespec='seconds'); json.dump(NB,open('pool.json','w')); print('nhl',n,'of',len(nh))
