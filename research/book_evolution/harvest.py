"""Firecrawl harvest of sportsbook pricing evolution, blind spots and Pinnacle (Nov 25 2026). Uses research/firecrawl_sources/fc_common (daily budget +
15k CREDIT_FLOOR live-balance guard, credit_log under collector 'book_evolution'). Hidden AI instructions are logged, never followed."""
import json, os, sys, hashlib
sys.path.insert(0, '/workspace/master-betting/research/firecrawl_sources')
import fc_common as f
HERE = os.path.dirname(os.path.abspath(__file__)); RAW = os.path.join(HERE, 'raw', 'firecrawl')
def run_search(q, limit=8, scrape=False):
    fn = os.path.join(RAW, 's_' + hashlib.sha1((q + str(scrape)).encode()).hexdigest()[:12] + '.json')
    if os.path.exists(fn): return json.load(open(fn))
    out = f.search(q, 'book_evolution', limit=limit, scrape=scrape)
    json.dump({'query': q, 'out': out}, open(fn, 'w'))
    for r in ((out or {}).get('data') or {}).get('web', []) or []:
        f.check_hidden((r.get('description') or '') + ' ' + (r.get('markdown') or ''), r.get('url'), 'book_evolution')
    return {'query': q, 'out': out}
def run_scrape(url):
    fn = os.path.join(RAW, 'p_' + hashlib.sha1(url.encode()).hexdigest()[:12] + '.json')
    if os.path.exists(fn): return json.load(open(fn))
    out = f.scrape(url, 'book_evolution', max_age=7 * 86400 * 1000)
    md = ((out or {}).get('data') or {}).get('markdown', '')
    f.check_hidden(md, url, 'book_evolution')
    json.dump({'url': url, 'markdown': md, 'meta': ((out or {}).get('data') or {}).get('metadata', {})}, open(fn, 'w'))
    return {'url': url, 'markdown': md}
if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'search':
        for q in open(sys.argv[2]).read().strip().split('\n'):
            r = run_search(q)
            print('\n### ' + q)
            for x in ((r['out'] or {}).get('data') or {}).get('web', []) or []:
                print('-', x.get('url'), '|', (x.get('title') or '')[:90], '|', (x.get('description') or '')[:260].replace('\n', ' '))
    else:
        for u in open(sys.argv[2]).read().split():
            r = run_scrape(u); print(u, len(r.get('markdown') or ''))
