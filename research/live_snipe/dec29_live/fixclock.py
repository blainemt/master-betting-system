from pathlib import Path
p=Path('/workspace/master-betting/research/live_snipe/dec29_live/data.py')
s=p.read_text()
old="   ss=summary['header']['competitions'][0]['status']"
assert old in s
a=s.index(old)
b=s.index("  except Exception:pass",a)
new='''   ss=summary['header']['competitions'][0]['status']
   if isinstance(ss,dict) and ss.get('type'):
    parsed=None
    if ss.get('clock') is not None:
     parsed=float(ss['clock'])
    elif ss.get('displayClock') is not None:
     dc=str(ss['displayClock']).strip()
     if ':' in dc:
      mm,sec=dc.split(':');parsed=int(mm)*60+float(sec)
     else:parsed=float(dc)
    if parsed is None:
     if int(ss.get('period') or 0)==int(e['status'].get('period') or 0) and e['status'].get('clock') is not None:
      parsed=float(e['status']['clock'])
     else:raise ValueError('clock unavailable')
    st=ss;state=st['type']['state'];p=int(st.get('period') or 0);clock=parsed
'''
s=s[:a]+new+'''  except Exception:
   return dict(sport=sp,state='unknown',period=0,clock=0,remaining=0,detail='clock unavailable',teams={},name=e['name'],start=e['date'])
'''+s[b+len("  except Exception:pass")+1:]
p.write_text(s)

p=Path('/workspace/master-betting/research/live_snipe/dec29_live/fullmodel.py')
s=p.read_text()
s=s.replace("   if rem<=8","   if rem<=8")
# Keep fallback restricted to clearly late leads or already secured totals.
s=s.replace(" if rem<=M.TOTAL[sp]*.5 and cushion>=huge and p>=.99:return True,p,d"," if rem<=M.TOTAL[sp]*.35 and cushion>=huge and p>=.99:return True,p,d")
p.write_text(s)
