#!/usr/bin/env python3
import csv, json, re, sqlite3, unicodedata
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote
P=Path(__file__).resolve().parent
DB=P.parents[3]/'firecrawl_sources'/'fc_signals.db'
c=sqlite3.connect('file:'+quote(str(DB))+'?mode=ro',uri=True,timeout=30)
c.execute('PRAGMA query_only=ON'); c.execute('BEGIN')
w="s.sport='nba' AND ((s.game_date_pt BETWEEN '2026-10-21' AND '2026-11-15') OR (s.game_date_pt BETWEEN '2026-11-16' AND '2026-11-23'))"
sp=lambda d:'discovery' if d<='2026-11-15' else 'validation'
schedule=defaultdict(set)
for day,game in c.execute('SELECT s.game_date_pt,s.game_key FROM schedule s WHERE '+w): schedule[day].add(game)
q='''SELECT s.game_date_pt,p.doc_id,d.meta_json FROM schedule s JOIN picks p ON p.game_key=s.game_key AND p.sport=s.sport LEFT JOIN docs d ON d.doc_id=p.doc_id WHERE '''+w+''' GROUP BY s.game_date_pt,p.doc_id,d.meta_json'''
docs={}; daydocs=defaultdict(set)
for day,doc,meta in c.execute(q):
    key=(sp(day),doc)
    if key in docs and docs[key]!=meta: raise ValueError('inconsistent document')
    docs[key]=meta; daydocs[day].add(doc)
c.close()
patterns={k:re.compile(r'\b(?:'+v+r')\b',re.I) for k,v in {'adverse':'out|doubtful|inactive|sidelined|ruled out','available':'available|active|starting|cleared|probable','conditional':'if|unless|may|might|could|questionable','negation':'not|no|never|without'}.items()}
counts={'discovery':Counter(),'validation':Counter()}; perdoc={}
for (split,doc),meta in docs.items():
    out=counts[split];out['documents']+=1
    try: obj=json.loads(meta); notes=obj['json']['injury_or_rotation_notes']
    except (TypeError,ValueError,KeyError): out['missing_or_invalid_container']+=1;perdoc[(split,doc)]=Counter();continue
    if not isinstance(notes,list):out['non_list_container']+=1;perdoc[(split,doc)]=Counter();continue
    d=Counter();groups=defaultdict(list)
    for e in notes:
        out['entries']+=1;d['entries']+=1
        if not isinstance(e,dict):out['non_object_entries']+=1;continue
        player=e.get('player'); note=e.get('note')
        if not isinstance(note,str) or not note.strip():out['missing_note']+=1;continue
        if not isinstance(player,str) or not player.strip():out['missing_player']+=1
        d['valid_note_entries']+=1;out['valid_note_entries']+=1
        flags={k:bool(p.search(note)) for k,p in patterns.items()}
        for k,v in flags.items():
            if v:out[k]+=1;d[k]+=1
        for a,b in (('adverse','available'),('adverse','conditional'),('adverse','negation')):
            if flags[a] and flags[b]:out[a+'_'+b]+=1;d[a+'_'+b]+=1
        if isinstance(player,str) and player.strip():
            name=' '.join(unicodedata.normalize('NFKC',player).casefold().split())
            groups[name].append(flags)
    if d['valid_note_entries']:out['documents_with_valid_note']+=1
    for entries in groups.values():
        out['player_string_groups']+=1
        if len(entries)>=2:out['player_string_groups_repeated']+=1
        if any(e['adverse'] for e in entries) and any(e['available'] for e in entries):out['groups_adverse_and_available']+=1
        if any(i!=j and a['adverse'] and b['available'] for i,a in enumerate(entries) for j,b in enumerate(entries)):out['groups_separate_entries_adverse_available']+=1
    perdoc[(split,doc)]=d
(P/'summary.json').write_text(json.dumps({s:dict(sorted(v.items())) for s,v in counts.items()},indent=2,sort_keys=True)+'\n')
fields=['split','date_pt','scheduled_games','linked_documents','entries','valid_note_entries','adverse','available','conditional','negation','adverse_available','adverse_conditional','adverse_negation']
with (P/'daily.csv').open('w',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
    for start,end in ((date(2026,10,21),date(2026,11,15)),(date(2026,11,16),date(2026,11,23))):
        while start<=end:
            day=start.isoformat();split=sp(day);row=Counter()
            for doc in daydocs[day]:row.update(perdoc[(split,doc)])
            row['split']=split;row['date_pt']=day;row['scheduled_games']=len(schedule[day]);row['linked_documents']=len(daydocs[day]);writer.writerow({k:row[k] for k in fields});start+=timedelta(days=1)
print(json.dumps({s:dict(v) for s,v in counts.items()},indent=2))
