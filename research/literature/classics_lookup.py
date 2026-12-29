import json, time, urllib.request, urllib.parse, os
def ab(inv):
    if not inv: return ''
    pos = sorted((p, w) for w, ps in inv.items() for p in ps); return ' '.join(w for _, w in pos)
out = json.load(open('raw/classics.json')) if os.path.exists('raw/classics.json') else {}
for q in [l.strip() for l in open('classics.txt') if l.strip()]:
    if q in out: continue
    u = 'https://api.openalex.org/works?' + urllib.parse.urlencode({'search': q, 'per-page': 3, 'mailto': 'research@example.com',
         'select': 'id,doi,title,publication_year,authorships,primary_location,abstract_inverted_index,cited_by_count'})
    try:
        with urllib.request.urlopen(u, timeout=40) as r: res = json.loads(r.read())['results']
    except Exception as e: print('ERR', q, e); continue
    out[q] = [dict(title=w['title'], year=w['publication_year'], doi=w.get('doi'), cites=w.get('cited_by_count'),
        authors=', '.join(a['author']['display_name'] for a in (w.get('authorships') or [])[:4]),
        venue=((w.get('primary_location') or {}).get('source') or {}).get('display_name'),
        url=w.get('doi') or (w.get('primary_location') or {}).get('landing_page_url') or w['id'], abstract=ab(w.get('abstract_inverted_index'))[:1500]) for w in res]
    json.dump(out, open('raw/classics.json', 'w')); time.sleep(0.25)
for i,(q,v) in enumerate(out.items()):
    w = v[0] if v else {}
    print(f"{i}|{w.get('year')}|c{w.get('cites')}|{(w.get('title') or '')[:70]}|{(w.get('authors') or '')[:28]}|ab{len(w.get('abstract') or '')}")
