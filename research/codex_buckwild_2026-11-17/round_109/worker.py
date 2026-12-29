#!/usr/bin/env python3
"""Best-effort hourly quote chronology observer, independent of existing workers."""
import datetime as dt, json, time
from pathlib import Path
import chronology

LOG=Path(__file__).resolve().parent/'worker.log'
def main():
    while True:
        now=dt.datetime.now(dt.timezone.utc)
        try:
            result=chronology.run(now=now)
            done=now > chronology.p4.parse(result['last_start_utc'])+dt.timedelta(hours=72)
        except Exception as e:
            result={'checked_at':now.isoformat(),'error':repr(e)}; done=False
        with LOG.open('a') as f: f.write(json.dumps(result,sort_keys=True)+'\n'); f.flush()
        if done: return
        time.sleep(3600)
if __name__=='__main__': main()
