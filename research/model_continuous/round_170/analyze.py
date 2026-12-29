import csv, gzip, hashlib, json, math, re
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import expit, logit

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/model_continuous/round_170'
RAW = ROOT / 'data/raw/college_pregame'
META = ROOT / 'research/college_pregame_2026-11-28/eligible_markets.parquet'

def sha_bytes(b): return hashlib.sha256(b).hexdigest()
meta = pd.read_parquet(META)
start = pd.to_datetime(meta.start_utc, utc=True, errors='coerce')
v = (meta.series.eq('KXNCAAMBTOTAL') & start.between(pd.Timestamp('2026-11-01', tz='UTC'), pd.Timestamp('2026-11-28 19:00', tz='UTC')) & meta.result.isin(['yes','no']) & meta.strike_type.eq('greater') & meta.game_id.notna() & meta.event_ticker.notna())
num = pd.to_numeric(meta.yes_sub_title.str.extract(r'^Over\s+([0-9]+(?:\.[0-9]+)?)\s+points$', flags=re.I, expand=False), errors='coerce')
v &= num.notna() & (num-meta.floor_strike).abs().lt(1e-9) & ((meta.floor_strike % 1)-.5).abs().lt(1e-9)
m = meta[v].copy(); m = m[~m.duplicated('ticker', keep=False)]; m = m.set_index('ticker')
allowed = set(m.index); times = pd.to_datetime(m.start_utc, utc=True).dt.as_unit('s').astype('int64')
quotes = defaultdict(lambda: defaultdict(set)); counts = Counter(); used = []

def price(c, side):
    ob = c.get(side) or {}; x = ob.get('close_dollars', ob.get('close'))
    try: return float(x)
    except (ValueError, TypeError): return math.nan

def absorb(ticker, candles):
    if ticker not in allowed: return
    st = int(times[ticker])
    for c in candles:
        try: t = int(c['end_period_ts'])
        except (ValueError, TypeError, KeyError): continue
        if not (st-7200 <= t < st): continue
        b,a = price(c,'yes_bid'),price(c,'yes_ask')
        if math.isfinite(b) and math.isfinite(a) and 0 < b <= a < 1:
            quotes[ticker][t].add((b,a))

for f in sorted((RAW/'urls').glob('*.json')):
    try: r=json.loads(f.read_text()); u=urlparse(r['url'])
    except (ValueError, KeyError, OSError): counts['bad_receipt']+=1; continue
    if 'candlestick' not in u.path: continue
    q=parse_qs(u.query); tickers=q.get('market_tickers',[''])[0].split(',')
    if u.path.endswith('/markets/candlesticks'):
        if not any(t in allowed for t in tickers): continue
        typ='batch'
    elif '/events/' in u.path:
        if 'KXNCAAMBTOTAL' not in u.path: continue
        typ='event'
    elif '/historical/markets/' in u.path:
        ticker=unquote(u.path.split('/markets/')[1].split('/')[0])
        if ticker not in allowed: continue
        typ='historical'
    else: continue
    if q.get('period_interval',[''])[0] != '60': continue
    try:
        raw=gzip.decompress((RAW/'objects'/f"{r['sha256']}.gz").read_bytes())
        if sha_bytes(raw)!=r['sha256']: raise ValueError('checksum mismatch')
        obj=json.loads(raw)
    except (OSError, ValueError, KeyError): counts['bad_body']+=1; continue
    counts['bodies_'+typ]+=1; used.append((f.name,r['sha256']))
    if typ=='batch':
        for item in obj.get('markets',[]): absorb(item.get('market_ticker'),item.get('candlesticks',[]))
    elif typ=='event':
        for tk, candles in zip(obj.get('market_tickers',[]),obj.get('market_candlesticks',[])): absorb(tk,candles)
    else: absorb(ticker,obj.get('candlesticks',[]))

records=[]
for ticker, by_time in quotes.items():
    st=int(times[ticker]); early=[t for t in by_time if st-7200<=t<=st-3600]; late=[t for t in by_time if st-3600<t<st]
    if not early or not late: continue
    te,tl=max(early),max(late)
    if len(by_time[te]) != 1 or len(by_time[tl]) != 1: counts['conflicting_tickers']+=1; continue
    be,ae=next(iter(by_time[te])); bl,al=next(iter(by_time[tl])); z=m.loc[ticker]
    records.append(dict(ticker=ticker,game_id=z.game_id,event_ticker=z.event_ticker,start=int(st),early_ts=te,late_ts=tl,early_bid=be,early_ask=ae,yes_bid=bl,yes_ask=al,strike=float(z.floor_strike),y=int(z.result=='yes')))
counts['eligible_metadata_tickers']=len(m); counts['tickers_with_quote']=len(quotes); counts['paired_tickers']=len(records)
d=pd.DataFrame(records)
if d.empty:
    (OUT/'results.json').write_text(json.dumps({'counts':dict(counts),'exposed_n':0,'heldout_oos_n':0,'live_ask_n':0,'promotions':0},indent=2)+'\n'); raise SystemExit('No paired tickers')
events=d.groupby('game_id').event_ticker.nunique(); bad=set(events[events>1].index); counts['multiple_event_games_excluded']=len(bad); d=d[~d.game_id.isin(bad)].copy()
d['early_mid']=(d.early_bid+d.early_ask)/2; d['mid']=(d.yes_bid+d.yes_ask)/2; d['distance']=(d.mid-.5).abs()
d=d.sort_values(['game_id','distance','strike','ticker']).drop_duplicates('game_id').copy()
d['date_pt']=pd.to_datetime(d.start,unit='s',utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d'); d['movement']=d.mid-d.early_mid; d['split']=np.where(d.date_pt<='2026-11-20','train','test')
train=d[d.split=='train']; test=d[d.split=='test']; counts['games']=len(d); counts['train_games']=len(train); counts['test_games']=len(test)
assert len(train)>0 and len(test)>0
x=train.movement.to_numpy(); z=logit(train.mid.to_numpy()); y=train.y.to_numpy()
def loss(beta):
    s=z+beta*x; return np.mean(np.logaddexp(0,s)-y*s)
fit=minimize_scalar(loss,bounds=(-20,20),method='bounded',options={'xatol':1e-12}); assert fit.success
beta=float(fit.x); d['p']=expit(logit(d.mid.to_numpy())+beta*d.movement.to_numpy()); test=d[d.split=='test']
d.sort_values('game_id').to_csv(OUT/'cohort.csv',index=False,float_format='%.17g')
def scores(q):
    p=test.p.to_numpy(); ref=test[q].to_numpy(); y=test.y.to_numpy()
    def ll(a):
        a=np.clip(a,.001,.999); return -y*np.log(a)-(1-y)*np.log1p(-a)
    bp=(p-y)**2; br=(ref-y)**2; lp=ll(p); lr=ll(ref); b=bp-br; l=lp-lr
    res={'n':len(test),'games':test.game_id.nunique(),'dates':test.date_pt.nunique(),'hits':int(y.sum()),'mean_p':float(p.mean()),'mean_ref':float(ref.mean()),'p_brier':float(bp.mean()),'ref_brier':float(br.mean()),'brier_diff':float(b.mean()),'p_ll':float(lp.mean()),'ref_ll':float(lr.mean()),'ll_diff':float(l.mean())}
    if res['dates']>=10:
        g=pd.DataFrame({'date':test.date_pt.to_numpy(),'b':b,'l':l}).groupby('date').agg(b=('b','sum'),l=('l','sum'),n=('b','size')); rng=np.random.default_rng(170); i=rng.integers(0,len(g),size=(10000,len(g))); ns=g.n.to_numpy()[i].sum(axis=1)
        res['brier_ci']=np.quantile(g.b.to_numpy()[i].sum(axis=1)/ns,[.025,.975]).tolist(); res['ll_ci']=np.quantile(g.l.to_numpy()[i].sum(axis=1)/ns,[.025,.975]).tolist()
    return res
manifest='\n'.join(f'{a} {b}' for a,b in used)+'\n'; (OUT/'response_manifest.txt').write_text(manifest)
result={'metadata_sha256':sha_bytes(META.read_bytes()),'response_manifest_sha256':sha_bytes(manifest.encode()),'counts':dict(counts),'fit':{'coefficient':beta,'at_bound':abs(beta)>19.999,'train_dates':int(train.date_pt.nunique()),'train_hits':int(train.y.sum())},'test_zero_movement':int((test.movement.abs()<1e-12).sum()),'test_vs_ask':scores('yes_ask'),'test_vs_mid':scores('mid'),'exposed_n':len(test),'heldout_oos_n':0,'live_ask_n':0,'promotions':0}
(OUT/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n'); print(json.dumps(result,indent=2))
