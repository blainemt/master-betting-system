#!/usr/bin/env python3
"""Metadata only, no receipt/capture bodies, selections, prices or outcomes."""
import datetime as dt, importlib.util, json, re
from pathlib import Path
from zoneinfo import ZoneInfo
D=Path(__file__).resolve().parent; L=D.parent
spec=importlib.util.spec_from_file_location('audit',L/'round_5/audit.py');a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
old=json.loads((L/'round_5/audit_20261125T052900462768Z.json').read_text())
now=dt.datetime.now(dt.timezone.utc); rows=[]
for item in old['games']:
 if 'start_utc' not in item: raise ValueError('invalid archived schedule')
 start=a.parse(item['start_utc']); date=start.astimezone(ZoneInfo('America/Los_Angeles')).date()
 if date not in (dt.date(2026,11,26),dt.date(2026,11,29)) or now<start-dt.timedelta(hours=6): continue
 gid=str(item['id']); streams={}
 for name,dirpath,suffix in [('P4',a.BASE/'round_101/pregame','.json'),('P5',a.BASE/'round_119/receipts','.json.gz')]:
  stamps=[]; invalid=0; after=0
  for p in dirpath.glob(gid+'-*'+suffix):
   match=re.fullmatch(re.escape(gid)+r'-(\d{8}T\d{12}Z)'+re.escape(suffix),p.name)
   try:
    if not match: raise ValueError('bad filename')
    stamp=dt.datetime.strptime(match.group(1),'%Y%m%dT%H%M%S%fZ').replace(tzinfo=dt.timezone.utc);mtime=dt.datetime.fromtimestamp(p.stat().st_mtime,dt.timezone.utc)
    if not(start-dt.timedelta(hours=6)<=stamp<start and stamp<=now and mtime<=now): raise ValueError('outside window')
    stamps.append(stamp);after+=int(mtime>=start)
   except (ValueError,OSError,OverflowError):invalid+=1
  bins=a.elapsed_bins(start,now,stamps)
  streams[name]={'pregame_names':len(stamps),'latest_utc':max(stamps).isoformat() if stamps else None,'empty_elapsed_bins':sum(not b['filename_count'] for b in bins),'elapsed_bins':len(bins),'files_mtime_at_or_after_start':after,'invalid':invalid}
 rows.append({'id':gid,'start_utc':start.isoformat(),'streams':streams,'p4_postkickoff_status':a.p4_status(a.BASE/'round_101/captures'/f'{gid}.json',now,start)})
out={'at_utc':now.isoformat(),'schedule_asof_utc':old['at_utc'],'games':rows,'limitations':'Archived schedule may be revised or incomplete; empty bins are phase-sensitive. Filenames and mtime are not valid quote, size, execution or continuous coverage. P4 postkickoff file is separate from pregame observation.'}
(D/'coverage_all.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
for row in rows:
 print(row['start_utc'],row['id'], ' '.join(f"{k}:{v['pregame_names']} files,{v['empty_elapsed_bins']}/{v['elapsed_bins']} empty,{v['files_mtime_at_or_after_start']} late-mtime" for k,v in row['streams'].items()),'post',row['p4_postkickoff_status'])
