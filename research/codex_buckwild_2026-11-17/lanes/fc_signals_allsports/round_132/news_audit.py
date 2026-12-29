#!/usr/bin/env python3
"""Bounded NFL pre-forward timestamp audit; aggregate only."""
from collections import Counter
from datetime import datetime,time,timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import json,sqlite3,statistics
H=Path(__file__).resolve().parent
c=sqlite3.connect('file:/workspace/master-betting/research/firecrawl_sources/fc_signals.db?mode=ro',uri=True,timeout=15)
c.execute('PRAGMA query_only=ON')
q='''SELECT s.game_date_pt,s.game_key,s.tip_time,m.doc_id,m.player,m.team,m.signal_type,m.published_before_tip,d.publish_time,d.publish_time_quality,d.scrape_time FROM schedule s CROSS JOIN mentions m ON m.game_key=s.game_key AND m.sport=s.sport LEFT JOIN docs d ON d.doc_id=m.doc_id WHERE s.sport='nfl' AND s.game_date_pt BETWEEN '2026-10-21' AND '2026-11-23' AND m.signal_type IN ('out','doubtful','questionable','rest','min_restriction','return','starting')'''
def dt(s):
 try:
  x=datetime.fromisoformat(s.replace('Z','+00:00'));return x if x.tzinfo is not None and x.utcoffset() is not None else None
 except (ValueError,TypeError,AttributeError):return None
def src(pub,quality,scrape):
 quality=quality or ''
 if quality.startswith('meta:') or quality in ('exact','upload'):return dt(pub),'metadata'
 if quality.startswith('date_only:'):
  for fmt in ('%Y-%m-%d','%b %d, %Y','%B %d, %Y','%m/%d/%Y'):
   try:return datetime.combine(datetime.strptime(quality.split(':',1)[1].strip(),fmt).date(),time(23,59,59),ZoneInfo('America/Los_Angeles')),'date_only_eod'
   except ValueError:pass
  return None,'invalid_date'
 return dt(scrape),'scrape_fallback'
res={}
for k in ('discovery','validation'):
 res[k]={'rows':0,'documents':set(),'games':set(),'flagged':0,'basis':Counter(),'missing_tip':0,'missing_source':0,'missing_scrape':0,'scrape_before_source':0,'flagged_scrape_after_tip':0,'flagged_scrape_before_tip':0,'receipt_lag_minutes':[],'lead':{str(t):Counter() for t in (90,30,5)}}
for day,gid,tip,did,player,team,typ,flag,pub,quality,scrape in c.execute(q):
 x=res['discovery' if day<='2026-11-15' else 'validation'];x['rows']+=1;x['documents'].add(did);x['games'].add(gid);x['flagged']+=flag==1
 st,b=src(pub,quality,scrape);rt=dt(scrape);tt=dt(tip);x['basis'][b]+=1;x['missing_tip']+=tt is None;x['missing_source']+=st is None;x['missing_scrape']+=rt is None
 if st is not None and rt is not None:x['scrape_before_source']+=rt<st
 if flag==1 and rt is not None and st is not None:x['receipt_lag_minutes'].append((rt-st).total_seconds()/60)
 if flag==1 and rt is not None and tt is not None:
  x['flagged_scrape_after_tip']+=rt>tt; x['flagged_scrape_before_tip']+=rt<=tt
 for lead in (90,30,5):
  a=x['lead'][str(lead)]
  if flag!=1:a['not_flagged']+=1;continue
  if st is None or rt is None or tt is None:a['missing_time']+=1;continue
  cut=tt-timedelta(minutes=lead);sp=st<=cut;rp=max(st,rt)<=cut
  a['source_yes_receipt_yes' if sp and rp else 'source_yes_receipt_no' if sp else 'source_no_receipt_yes' if rp else 'source_no_receipt_no']+=1
for x in res.values():
 for k in ('documents','games'):x[k]=len(x[k])
 lags=x.pop('receipt_lag_minutes');x['receipt_minus_source_minutes']={'n':len(lags),'min':min(lags),'median':statistics.median(lags),'max':max(lags)} if lags else {'n':0}
out={'scope':'NFL schedule-matched rows; 2026-10-21 to 2026-11-23 Pacific only; later of known source time and stored scrape is a conservative receipt bound, not proven first receipt','splits':res}
(H/'news_audit.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
