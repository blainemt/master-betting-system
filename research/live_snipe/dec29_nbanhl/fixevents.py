from pathlib import Path
p=Path('/workspace/master-betting/research/live_snipe/dec29_nbanhl/execpm.py')
s=p.read_text()
old=""" if any(x['event_ticker']==l['event_ticker'] for x in sel):
  return False"""
new=""" if margin(l) and any(x['event_ticker']==l['event_ticker'] for x in sel):
  return False"""
assert old in s
p.write_text(s.replace(old,new,1))
