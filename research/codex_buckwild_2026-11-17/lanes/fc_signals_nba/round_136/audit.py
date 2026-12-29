#!/usr/bin/env python3
"""Read-only F6 document-game custody audit; excludes sealed dates in SQL."""
import collections, csv, datetime as dt, importlib.util, json, sqlite3
from pathlib import Path

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('coverage72', HERE.parent/'round_72'/'coverage_audit.py')
old=importlib.util.module_from_spec(spec); spec.loader.exec_module(old)
WINDOWS=(('discovery','2026-10-21','2026-11-15'),('validation','2026-11-16','2026-11-23'))
LEADS=(90,30,5)
REASONS=('ambiguous_tip_or_flag','flag','known_invalid','known_late','scrape_invalid','scrape_late','proxy_pass')
SHAPES=('missing_doc','missing_metadata','malformed_metadata','missing_extraction','malformed_extraction','absent_or_null','empty','nonempty','unsupported_scalar')

def shape(raw, has_doc=True):
    if not has_doc: return 'missing_doc'
    if raw is None or raw=='': return 'missing_metadata'
    try: meta=json.loads(raw)
    except (ValueError,TypeError): return 'malformed_metadata'
    if not isinstance(meta,dict) or 'json' not in meta: return 'missing_extraction'
    x=meta['json']
    if isinstance(x,str):
        try:x=json.loads(x)
        except ValueError:return 'malformed_extraction'
    if not isinstance(x,dict): return 'missing_extraction'
    v=x.get('injury_or_rotation_notes')
    if v is None:return 'absent_or_null'
    if not isinstance(v,(str,list,dict)):return 'unsupported_scalar'
    if isinstance(v,str): return 'nonempty' if v.strip() else 'empty'
    return 'nonempty' if v else 'empty'

def reason(pair, lead):
    tips={old.parse(r['tip']) for r in pair['rows']}
    flags={r['flag'] for r in pair['rows']}
    if None in tips or len(tips)!=1 or len(flags)!=1 or None in flags:
        return 'ambiguous_tip_or_flag'
    if next(iter(flags))!=1:return 'flag'
    r=pair['rows'][0]; cutoff=next(iter(tips))-dt.timedelta(minutes=lead)
    known=old.known(r,'picks')
    if known is None:return 'known_invalid'
    if known>cutoff:return 'known_late'
    receipt=old.parse(r['receipt'])
    if receipt is None:return 'scrape_invalid'
    if receipt>cutoff:return 'scrape_late'
    return 'proxy_pass'

def main():
    con=sqlite3.connect('file:research/firecrawl_sources/fc_signals.db?mode=ro',uri=True,timeout=15)
    con.row_factory=sqlite3.Row; con.execute('BEGIN')
    output={'scope':'NBA permitted dates only; document-game pairs, no source text, no outcomes','windows':{}}
    daily=[]
    for window,start,end in WINDOWS:
        games=collections.Counter(r['game_date_pt'] for r in con.execute("SELECT game_date_pt FROM schedule WHERE sport='nba' AND game_date_pt BETWEEN ? AND ?",(start,end)))
        sql="""SELECT s.game_date_pt,p.game_key,p.doc_id,p.tip_time AS tip,p.published_before_tip AS flag,
          d.doc_id AS found_doc,d.meta_json,d.source_type AS source,d.scrape_time AS receipt,
          d.publish_time AS publish,d.publish_time_quality AS quality
          FROM picks p JOIN schedule s ON s.game_key=p.game_key AND s.sport='nba'
          LEFT JOIN docs d ON d.doc_id=p.doc_id
          WHERE p.sport='nba' AND s.game_date_pt BETWEEN ? AND ?"""
        pairs={}
        for row in con.execute(sql,(start,end)):
            r=dict(row); key=(r['game_date_pt'],r['doc_id'],r['game_key'])
            if key not in pairs: pairs[key]={'rows':[],'date':r['game_date_pt'],'doc':r['doc_id'],'game':r['game_key'],'shape':shape(r['meta_json'],r['found_doc'] is not None)}
            pairs[key]['rows'].append(r)
        vals=list(pairs.values()); nonempty=[p for p in vals if p['shape']=='nonempty']
        summary={'scheduled_games':sum(games.values()),'pairs':len(vals),'documents':len({p['doc'] for p in vals if p['doc'] is not None}),'games':len({p['game'] for p in vals}),
                 'shapes':{s:sum(p['shape']==s for p in vals) for s in SHAPES}, 'nonempty_documents':len({p['doc'] for p in nonempty if p['doc'] is not None}), 'nonempty_games':len({p['game'] for p in nonempty}), 'leads':{}}
        assert sum(summary['shapes'].values())==len(vals)
        for lead in LEADS:
            c=collections.Counter(reason(p,lead) for p in nonempty)
            summary['leads'][str(lead)]={k:c[k] for k in REASONS}
            assert sum(c.values())==len(nonempty)
        output['windows'][window]=summary
        d=dt.date.fromisoformat(start)
        while d<=dt.date.fromisoformat(end):
            day=d.isoformat(); ps=[p for p in vals if p['date']==day]; ns=[p for p in ps if p['shape']=='nonempty']
            entry={'window':window,'date_pt':day,'scheduled_games':games[day],'pairs':len(ps),'documents':len({p['doc'] for p in ps if p['doc'] is not None}),'games':len({p['game'] for p in ps}), 'nonempty_pairs':len(ns),'nonempty_documents':len({p['doc'] for p in ns if p['doc'] is not None}),'nonempty_games':len({p['game'] for p in ns})}
            for lead in LEADS:
                c=collections.Counter(reason(p,lead) for p in ns)
                for k in REASONS:entry[f'{lead}_{k}']=c[k]
            daily.append(entry);d+=dt.timedelta(days=1)
        days=[r for r in daily if r['window']==window]
        assert sum(r['pairs'] for r in days)==len(vals)
        assert sum(r['nonempty_pairs'] for r in days)==len(nonempty)
        for lead in LEADS:
            for k in REASONS:assert sum(r[f'{lead}_{k}'] for r in days)==summary['leads'][str(lead)][k]
    con.close()
    (HERE/'coverage.json').write_text(json.dumps(output,indent=2,sort_keys=True)+'\n')
    with (HERE/'coverage_daily.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(daily[0]));writer.writeheader();writer.writerows(daily)
    print(json.dumps(output,indent=2,sort_keys=True))
if __name__=='__main__':main()
