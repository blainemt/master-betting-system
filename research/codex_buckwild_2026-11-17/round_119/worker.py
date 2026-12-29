#!/usr/bin/env python3
"""Best-effort standalone R119 quote-only collector. No results or orders."""
import datetime as dt
import json
import time
from pathlib import Path
import collector

while True:
    now=dt.datetime.now(dt.timezone.utc)
    try: out=collector.capture(now=now)
    except Exception as e: out={'at':now.isoformat(),'status':'ERROR','error':repr(e)}
    with (Path(__file__).resolve().parent/'worker.log').open('a') as f:
        f.write(json.dumps(out,sort_keys=True)+'\n'); f.flush()
    if now >= collector.END: break
    time.sleep(1800)
