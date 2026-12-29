import ast,json,math,subprocess
from pathlib import Path
import pytest
D=Path(__file__).resolve().parent
ROOT=D.parents[2]

def test_receipts_finding():
 rows=json.loads((D/'ticket_fixture.json').read_text());legs=[(l,r['floor']) for r in rows for l in r['legs']]
 assert len(rows)==15 and len(legs)==420
 assert sum(l['cal_use']<f for l,f in legs)==82
 assert sum(l['p_adj']<f for l,f in legs)==0

def extracted(mode):
 tree=ast.parse((D/f'build5_option_{mode}.py').read_text())
 cbb=next(n for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='cal_use' for t in n.targets) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id=='min')
 gate=next(n for n in tree.body if isinstance(n,ast.For) and isinstance(n.target,ast.Name) and n.target.id=='l' and any(isinstance(x,ast.Assert) for x in ast.walk(n)))
 return compile(ast.fix_missing_locations(ast.Module(body=[cbb],type_ignores=[])),'<cbb>','exec'),compile(ast.fix_missing_locations(ast.Module(body=[gate],type_ignores=[])),'<gate>','exec')

def test_haircut_and_default():
 src=(D/'build5_option_b.py').read_text();assert "get('CBB_SPREAD_TOTAL_HAIRCUT','0.02')" in src
 expr,_=extracted('b')
 def calc(mkt,ask,p,h):
  env={'c':{'mkt':mkt,'p_cal':p},'a':ask,'CBB_SPREAD_TOTAL_HAIRCUT':h};exec(expr,env);return env['cal_use']
 for mkt in ('SPREAD','TOTAL'):
  assert calc(mkt,.9,.95,.02)==pytest.approx(.88)
  assert calc(mkt,.9,.80,.02)==pytest.approx(.80)
  assert calc(mkt,.9,.95,0)==pytest.approx(.9)
 assert calc('ML',.9,.95,.02)==pytest.approx(.9)
 assert calc('ML',.9,.8,.02)==pytest.approx(.8)

def test_gate_rejects_after_guard():
 for mode in ('a','b'):
  _,gate=extracted(mode)
  leg={'sport':'nba','ticker':'x','floor_rule':'cal_use_ge_floor' if mode=='a' else 'p_adj_ge_floor','p_adj':.69,'cal_use':.69}
  with pytest.raises(AssertionError): exec(gate,{'sel':[leg],'F':.7})
  leg.update(p_adj=.8,cal_use=.8);exec(gate,{'sel':[leg],'F':.7})

def test_lookup():
 import importlib.util
 spec=importlib.util.spec_from_file_location('cal',D/'nba_nhl_ask_cal.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
 from fit_calibration import lookup
 table=json.loads((D/'calibration_table.json').read_text())
 assert mod.lookup('nba','KXNBA3PT','no',.83)==pytest.approx(lookup(table,'nba','player_threes','no',.83))

def test_patch_dry_run():
 for mode in ('a','b'):
  with (D/f'build5_option_{mode}.patch').open('rb') as f:
   p=subprocess.run(['patch','-p1','--dry-run','--batch'],cwd=ROOT,stdin=f,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
  assert p.returncode==0,p.stdout.decode()

def test_sideaware_classification_and_haircuts():
 from cbb_haircut import favourites, classification, haircut
 def rung(t,b,a,mkt='SPREAD'):
  return {'game':'g','t':t,'mkt':mkt,'yes_bid':b,'yes_ask':a}
 pool=[rung('SPREAD-25DEC03AAABB-AAA2',.58,.62),rung('SPREAD-25DEC03AAABB-AAA8',.38,.42),rung('SPREAD-25DEC03AAABB-BBB2',.28,.32)]
 fav=favourites(pool); assert fav['g']=='AAA'
 dog=pool[2]; favourite=pool[0]
 assert classification(dog,fav)=='dog' and classification(favourite,fav)=='fav'
 def calc(m,s,cl,a=.90,p=.95): return min(a-haircut(m,s,cl),p)
 assert calc('SPREAD','no','dog')==pytest.approx(.865)
 assert calc('SPREAD','no','dog',p=.80)==pytest.approx(.80)
 assert calc('SPREAD','no','fav')==pytest.approx(.90)
 assert calc('SPREAD','yes','fav')==pytest.approx(.88)
 assert calc('SPREAD','no','unclassified')==pytest.approx(.88)
 assert calc('TOTAL','no','unclassified')==pytest.approx(.88)
 assert calc('ML','yes','unclassified')==pytest.approx(.90)
 assert haircut('SPREAD','no','dog',mode='flat')==pytest.approx(.02)
 assert favourites([rung('GAME-X-AAA',.7,.72,'ML'),rung('GAME-X-BBB',.28,.3,'ML')])['g']=='AAA'
 assert favourites([rung('GAME-X-AAA',.7,.72,'ML')])=={}

def test_c_patch_dry_run():
 with (D/'build5_option_c_sideaware.patch').open('rb') as f:
  p=subprocess.run(['patch','-p1','--dry-run','--batch'],cwd=ROOT,stdin=f,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 assert p.returncode==0,p.stdout.decode()
