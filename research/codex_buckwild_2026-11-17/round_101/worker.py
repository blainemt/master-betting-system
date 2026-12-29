#!/usr/bin/env python3
"""Standalone best-effort P4 observer; no order API and no service changes."""
import datetime as dt
import json
import time
from pathlib import Path
import p4

BASE = Path(__file__).resolve().parent

def note(obj):
    with (BASE/'worker.log').open('a') as f:
        f.write(json.dumps(obj,sort_keys=True)+'\n'); f.flush()

def main():
    last_grade_day=None
    while True:
        now=dt.datetime.now(dt.timezone.utc)
        try: note({'type':'capture',**p4.capture(now=now)})
        except Exception as e: note({'type':'capture_error','at':now.isoformat(),'error':repr(e)})
        if now >= p4.GRADE_AFTER and now.date()!=last_grade_day:
            last_grade_day=now.date()
            try:
                result=p4.grade(now=now)
                name='grade-'+now.strftime('%Y%m%dT%H%M%SZ')+'.json'
                p4.exclusive_json(BASE/'grades'/name,result)
                note({'type':'grade','at':now.isoformat(),'status':result['status'],'file':name})
                if result['status']=='COMPLETE': return
            except Exception as e: note({'type':'grade_error','at':now.isoformat(),'error':repr(e)})
        time.sleep(1800)
if __name__=='__main__': main()
