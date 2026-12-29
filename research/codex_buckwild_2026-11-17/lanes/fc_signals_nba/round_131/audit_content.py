#!/usr/bin/env python3
"""Read bounded F6 document metadata; publish aggregate types only."""
import csv, json, re, sqlite3
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote
P=Path(__file__).resolve().parent
DB=P.parents[3]/'firecrawl_sources'/'fc_signals.db'
conn=sqlite3.connect('file:'+quote(str(DB))+'?mode=ro',uri=True,timeout=30)
conn.execute('PRAGMA query_only=ON')
conn.execute('BEGIN')
w="s.sport='nba' AND ((s.game_date_pt BETWEEN '2026-10-21' AND '2026-11-15') OR (s.game_date_pt BETWEEN '2026-11-16' AND '2026-11-23'))"
status=re.compile(r'\b(out|doubtful|questionable|probable|available|inactive|rest|resting|restriction|restricted|return|returning|starting|start|injury|injured)\b',re.I)
conditional=re.compile(r'\b(if|could|may|might|unless|expected|uncertain|possibly|potentially)\b',re.I)
def kind(v):
    if v is None:return 'null'
    if isinstance(v,bool):return 'other'
    if isinstance(v,list):return 'list'
    if isinstance(v,dict):return 'object'
    if isinstance(v,str):return 'string_nonblank' if v.strip() else 'string_blank'
    return 'other'
def leaves(v):
    if isinstance(v,str):return [v]
    if isinstance(v,list):return [s for x in v for s in leaves(x)]
    if isinstance(v,dict):return [s for x in v.values() for s in leaves(x)]
    return []
def field(meta):
    try: o=json.loads(meta)
    except (ValueError,TypeError):return 'invalid_meta',None
    if not isinstance(o,dict) or not isinstance(o.get('json'),dict):return 'missing_response',None
    if 'injury_or_rotation_notes' not in o['json']:return 'field_absent',None
    v=o['json']['injury_or_rotation_notes'];return kind(v),v
sp=lambda d:'discovery' if d<='2026-11-15' else 'validation'
scheduled=defaultdict(set)
for day,game in conn.execute('SELECT s.game_date_pt,s.game_key FROM schedule s WHERE '+w):scheduled[day].add(game)
q='''SELECT s.game_date_pt,s.game_key,p.doc_id,d.meta_json FROM schedule s JOIN picks p ON p.game_key=s.game_key AND p.sport=s.sport LEFT JOIN docs d ON d.doc_id=p.doc_id WHERE '''+w+''' GROUP BY s.game_date_pt,s.game_key,p.doc_id,d.meta_json'''
rows=list(conn.execute(q));conn.close()
docs={}; associations=defaultdict(set); daily=defaultdict(lambda:{'games':set(),'docs':set(),'pairs':set()})
for day,game,doc,meta in rows:
    split=sp(day);key=(split,doc)
    if key in docs and docs[key]!=meta: raise ValueError('document metadata inconsistent')
    docs[key]=meta;associations[key].add(game)
    daily[day]['games'].add(game);daily[day]['docs'].add(doc);daily[day]['pairs'].add((doc,game))
out={}
for split in ('discovery','validation'):
    c=Counter(); member=Counter()
    for (s,doc),meta in docs.items():
        if s!=split:continue
        c['documents']+=1
        games=associations[(s,doc)];c['document_game_associations']+=len(games)
        c['documents_linked_multiple_games']+=len(games)>1
        ty,v=field(meta);c['field_'+ty]+=1
        if isinstance(v,list):
            c['list_total_entries']+=len(v)
            if not v:c['empty_lists']+=1
            for entry in v:member[kind(entry)]+=1
        strings=leaves(v);c['documents_with_nonblank_string_leaf']+=any(x.strip() for x in strings)
        a=any(status.search(x) for x in strings);b=any(conditional.search(x) for x in strings)
        c['documents_status_keyword']+=a;c['documents_conditional_keyword']+=b;c['documents_both_keywords']+=a and b
    out[split]={'counts':dict(sorted(c.items())),'list_member_types':dict(sorted(member.items()))}
(P/'content_summary.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
with (P/'daily_coverage.csv').open('w',newline='') as f:
    writer=csv.writer(f);writer.writerow(['split','date_pt','scheduled_games','games_with_linked_docs','linked_docs','document_game_associations'])
    for start,end in ((date(2026,10,21),date(2026,11,15)),(date(2026,11,16),date(2026,11,23))):
        while start<=end:
            d=start.isoformat();x=daily[d];writer.writerow([sp(d),d,len(scheduled[d]),len(x['games']),len(x['docs']),len(x['pairs'])]);start+=timedelta(days=1)
print(json.dumps(out,indent=2,sort_keys=True))
