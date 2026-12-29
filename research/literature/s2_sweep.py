"""Free metadata/abstract sweep (Semantic Scholar + arXiv APIs; zero Firecrawl credits)."""
import json, time, urllib.request, urllib.parse, sys, os, re
Q = [l.strip() for l in open('queries.txt') if l.strip() and not l.startswith('#')]
out = {}
if os.path.exists('raw/s2.json'): out = json.load(open('raw/s2.json'))
F = 'title,authors,year,abstract,url,venue,externalIds,citationCount,openAccessPdf'
for q in Q:
    if q in out: continue
    u = 'https://api.semanticscholar.org/graph/v1/paper/search?' + urllib.parse.urlencode({'query': q, 'limit': 8, 'fields': F})
    for a in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'lit-review/1.0'}), timeout=40) as r:
                out[q] = json.loads(r.read()).get('data', []); break
        except Exception as e:
            time.sleep(4 * (a + 1))
    json.dump(out, open('raw/s2.json', 'w'))
    time.sleep(1.2)
print(len(out), sum(len(v) for v in out.values()))
