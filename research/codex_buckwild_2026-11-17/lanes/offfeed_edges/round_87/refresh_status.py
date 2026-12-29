"""Run the status report in a local sandbox with a read-only live DB handle."""
import sys, types, sqlite3, pathlib, datetime, runpy, os
root=pathlib.Path('/workspace/master-betting')
here=pathlib.Path(__file__).resolve().parent
m=types.ModuleType('common_oe')
m.os=os; m.dt=datetime; m.HERE=str(here)
m.db=lambda: sqlite3.connect('file:'+str(root/'research/offfeed_edges/data/offfeed.db')+'?mode=ro',uri=True)
sys.modules['common_oe']=m
runpy.run_path(str(root/'research/offfeed_edges/report_status.py'),run_name='__main__')
