"""Recalculate binary paper hit counts and fee-proxy ROI from saved receipts."""
import collections,datetime,json,sqlite3
from pathlib import Path
P=Path(__file__).resolve().parent
saved=json.loads((P/'settlement_receipts.json').read_text());cut=datetime.datetime.fromisoformat(saved['game_start_cutoff']);receipts=saved['settlements']
def time(s):return datetime.datetime.fromisoformat(s.replace('Z','+00:00'))
c=sqlite3.connect('file:/workspace/master-betting/research/offfeed_edges/data/offfeed.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
names=['W1a','W1a2','W1e','W1m','S1P','S1L'];groups=collections.defaultdict(list)
for r in c.execute("select p.*,g.sport,g.kickoff_utc from paper p join games g using(game_id) where p.created_utc>=? and p.created_utc<=?",('2026-11-25T08:00:00Z','2026-11-29T01:24:00Z')):
 if r['hyp'] not in names:continue
 try:
  p=r['price'];m=receipts[r['ticker']]
  if not (r['game_id'] and r['ticker'] and r['event_ticker'] and r['side'] in ('yes','no') and 0<p<1 and time(r['created_utc'])<time(r['kickoff_utc'])<=cut and m.get('ticker')==r['ticker'] and m.get('event_ticker')==r['event_ticker'] and m.get('status') in ('settled','finalized') and m.get('result') in ('yes','no') and (r['result'] not in ('yes','no') or r['result']==m['result'])):continue
  groups[(r['hyp'],r['sport'])].append((r['game_id'],p,int(r['side']==m['result'])))
 except (KeyError,TypeError,ValueError,AttributeError):continue
reference={(r['hyp'],r['sport']):r for r in json.loads((P/'reconciliation.json').read_text())['groups']}
out={}
for key,rr in groups.items():
 n=len(rr);wins=sum(y for _,_,y in rr);games=len({g for g,_,_ in rr});ref=reference[key]
 assert (n,wins,games)==(ref['matched'],ref['wins'],ref['games'])
 o={'n':n,'wins':wins,'games':games}
 if key[0]!='S1L':
  roi=sum(y-p-.07*p*(1-p) for _,p,y in rr)/sum(p for _,p,y in rr)
  assert abs(roi-ref['roi'])<1e-12;o['roi']=roi
 out['|'.join(key)]=o
(P/'forward_verification.json').write_text(json.dumps({'matched':True,'groups':out,'scope':'Recalculates eligibility, wins and ROI from the same saved receipts and database; does not authenticate source responses, identity, size, timing or confidence intervals.'},indent=2)+'\n');print(json.dumps(out,indent=2))
