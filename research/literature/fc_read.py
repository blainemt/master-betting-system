"""Read selected works with Firecrawl scrape (guarded: daily budget + live 15k floor). PDFs capped at 8 pages."""
import sys, json, os, hashlib
sys.path.insert(0, '/workspace/master-betting/research/firecrawl_sources'); import fc_common as f
urls = [l.split()[0] for l in open(sys.argv[1]) if l.strip() and not l.startswith('#')]
for u in urls:
    fn = 'raw/pages/' + hashlib.sha1(u.encode()).hexdigest()[:12] + '.md'
    if os.path.exists(fn): continue
    pdf = u.lower().endswith('.pdf') or '/pdf/' in u or 'download' in u or 'viewcontent' in u
    body = {'url': u, 'formats': ['markdown'], 'onlyMainContent': True}
    if pdf: body['parsers'] = [{'type': 'pdf', 'maxPages': 8}]
    try: r = f._post('/scrape', body, 'literature', 8 if pdf else 1, timeout=180)
    except f.BudgetExceeded as e: print('STOP', e); break
    md = ((r or {}).get('data') or {}).get('markdown') or ''
    hid = f.check_hidden(md, u, 'literature')
    open(fn, 'w').write(f'<!-- {u} hidden={hid} -->\n' + md)
    print(len(md), hid, u[:90], flush=True)
