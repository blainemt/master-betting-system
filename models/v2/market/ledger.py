"""Immutable, canonical point-in-time research ledger. Unknown provenance stays unknown."""
import hashlib,json,sqlite3
from datetime import datetime
KINDS={'observation','forecast','quote','decision','fill','settlement'}
IDENTITY=('sport','event_id','athlete_id','team_id','market','period','side','operator','line','ot_rules','void_rules')
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False)
def timestamp(x):
 d=datetime.fromisoformat(x.replace('Z','+00:00'))
 if d.tzinfo is None:raise ValueError('Timezone required')
 return d
class Ledger:
 def __init__(self,path):
  self.external=isinstance(path,sqlite3.Connection)
  self.db=path if self.external else sqlite3.connect(path)
  self.db.execute('CREATE TABLE IF NOT EXISTS p0_ledger(id TEXT PRIMARY KEY,kind TEXT NOT NULL,payload TEXT NOT NULL)')
  self.db.execute("CREATE TRIGGER IF NOT EXISTS p0_no_update BEFORE UPDATE ON p0_ledger BEGIN SELECT RAISE(ABORT,'immutable'); END")
  self.db.execute("CREATE TRIGGER IF NOT EXISTS p0_no_delete BEFORE DELETE ON p0_ledger BEGIN SELECT RAISE(ABORT,'immutable'); END")

 @staticmethod
 def prepare(kind,record):
  if kind not in KINDS:raise ValueError('Unknown record type')
  record=dict(record)
  for field in IDENTITY+('push_rules','source_url','source_published_at','first_seen_at','captured_at','effective_at','raw_hash','parser_version','model_version'):record.setdefault(field,None)
  if kind=='quote':
   for field in ('book','opposite_side','opposite_line','price','size','depth','accepted_price','book_last_update','payout_version','state','available'):record.setdefault(field,None)
  if kind=='forecast':
   for field in ('feature_cutoff','training_cutoff'):record.setdefault(field,None)
  if not record['event_id'] or not record['sport'] or not record['period']:raise ValueError('Event/sport/period required')
  record.setdefault('provenance','known' if all(record.get(k) for k in ('source_published_at','first_seen_at','source_url','raw_hash','parser_version')) else 'unknown')
  body=canonical(record);key=hashlib.sha256((kind+body).encode()).hexdigest()
  return key,kind,body

 def append(self,kind,record):
  key,kind,body=self.prepare(kind,record)
  self.db.execute('INSERT OR IGNORE INTO p0_ledger VALUES(?,?,?)',(key,kind,body))
  if not self.external:self.db.commit()
  return key
 def replay(self,ids,decision):
  records=[];at=timestamp(decision['captured_at'])
  for key in ids:
   row=self.db.execute('SELECT payload FROM p0_ledger WHERE id=?',(key,)).fetchone()
   if not row:raise ValueError('Missing frozen record')
   r=json.loads(row[0])
   for k in ('sport','event_id','period'):
    if r[k]!=decision[k]:raise ValueError('Cross-contract '+k)
   for k in ('source_published_at','first_seen_at','captured_at','effective_at','feature_cutoff','training_cutoff'):
    if r.get(k) and timestamp(r[k])>at:raise ValueError('Future '+k)
   records.append(r)
  return canonical(records).encode()
 def eligible_news(self,record,at):
  return record.get('provenance')=='known' and all(record.get(k) and timestamp(record[k])<=timestamp(at) for k in ('source_published_at','first_seen_at'))
