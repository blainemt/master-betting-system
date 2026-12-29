from pathlib import Path
import json,subprocess,os,sys,shutil,math
D=Path(__file__).resolve().parent; S=D/'sandbox'
shutil.copy(D/'nba_nhl_ask_cal.py',S);shutil.copy(D/'calibration_table.json',S/'nba_nhl_ask_cal_table.json')
for mode,file in [('head','build5_head.py'),('a','build5_option_a.py'),('b','build5_option_b.py')]:
 s=(D/file).read_text().replace('NOW=datetime.now(timezone.utc);','NOW=datetime.fromisoformat("2026-12-03T23:00:00+00:00");').replace('TIPFLOOR=datetime.now(PT).replace','TIPFLOOR=NOW.astimezone(PT).replace')
 s=s.replace('# ladder: one rung',"json.dump(cand,open('candidates.json','w'),default=str)\n# ladder: one rung")
 s=s.replace("pa=math.prod(l['ask']", "json.dump(sel,open('selected.json','w'),default=str)\npa=math.prod(l['ask']")
 (S/(mode+'.py')).write_text(s)
results={}
for floor in [.70,.75,.80,.85]:
 for target in [50,100]:
  key=f'{floor:.2f}-{target}';results[key]={}
  for mode in ['head','a','b']:
   for f in ['candidates.json','selected.json']:
    (S/f).unlink(missing_ok=True)
   env=dict(os.environ,FLOOR=str(floor),TARGET=str(target),MINLEAD='0',MINTIP_PT='00:00',ONLY='nba,nhl,cbb',REUSE='0',AVOID_PENDING='1',CUTS='1');env.pop('FORCE_HIGH_YES',None)
   p=subprocess.run([sys.executable,mode+'.py','CM20a','--dry'],cwd=S,env=env,text=True,capture_output=True)
   (D/f'dry_{mode}_{key}.log').write_text(p.stdout+p.stderr)
   def read(f): return json.loads((S/f).read_text()) if (S/f).exists() else []
   cand,sel=read('candidates.json'),read('selected.json')
   results[key][mode]={'exit':p.returncode,'candidates':cand,'selected':sel}
  for mode in ['a','b']:
   h=results[key]['head'];x=results[key][mode]
   def ids(z): return {i['ticker']+':'+i['side']:i for i in z}
   hc,xc=ids(h['candidates']),ids(x['candidates']);hs,xs=ids(h['selected']),ids(x['selected'])
   def metrics(v): return {'n':len(v),'posted':1/math.prod(z['ask'] for z in v) if v else None,'cal_joint':math.prod(z['cal_use'] for z in v) if v else None}
   results[key][mode+'_diff']={'candidates_head':len(hc),'candidates_new':len(xc),'candidates_removed':len(hc.keys()-xc.keys()),'candidates_added':len(xc.keys()-hc.keys()),'candidate_cal_changed':sum(abs(hc[k]['cal_use']-xc[k]['cal_use'])>1e-10 for k in hc.keys()&xc.keys()),'selected_removed':sorted(hs.keys()-xs.keys()),'selected_added':sorted(xs.keys()-hs.keys()),'selected_cal_changed':sum(abs(hs[k]['cal_use']-xs[k]['cal_use'])>1e-10 for k in hs.keys()&xs.keys()),'head':metrics(h['selected']),'new':metrics(x['selected']),'exit_head':h['exit'],'exit_new':x['exit']}
  for mode in ['head','a','b']: del results[key][mode]
(D/'dry_comparison.json').write_text(json.dumps(results,indent=2))
