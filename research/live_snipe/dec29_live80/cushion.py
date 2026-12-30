from pathlib import Path
base=Path('/workspace/master-betting/research/live_snipe')
for name in ('dec29_live','dec29_live80'):
 p=base/name/'runlive.py'
 s=p.read_text()
 old=""" if edge<.02:out+=.035
 elif edge<.035:out+=.015
"""
 new=""" if edge<.02:out+=.065
 elif edge<.035:out+=.030
 live=l.get('live_p')
 if live is not None and float(live)<p+.015:out+=.035
"""
 assert old in s,name
 s=s.replace(old,new)
 s=s.replace("for attempt in range(8):","for attempt in range(12):")
 compile(s,str(p),'exec')
 p.write_text(s)
