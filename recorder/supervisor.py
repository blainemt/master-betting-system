"""App-owned child supervisor. OS lock arbitrates with external launchers."""
import os
import subprocess
import sys
import threading
import time
from .storage import ROOT

def start():
    if os.environ.get('RECORDER','1')=='0' or 'unittest' in sys.modules or os.environ.get('PYTEST_CURRENT_TEST'):return
    def supervise():
        logs=ROOT/'data/logs';logs.mkdir(parents=True,exist_ok=True)
        while True:
            with (logs/'recorder.log').open('a') as log:
                child=subprocess.Popen([sys.executable,'-m','recorder.run','--loop'],cwd=ROOT,stdout=log,stderr=log)
                child.wait()
            time.sleep(60)
    threading.Thread(target=supervise,name='snapshot-supervisor',daemon=True).start()
