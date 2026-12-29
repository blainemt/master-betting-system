"""Weekly literature refresh (run by research/firecrawl_sources/run_once.py job 'literature_refresh', Sundays 2-4 AM PT).
~20 Firecrawl searches restricted to the past week (~40 credits, guarded by DAILY_BUDGET + live 15k CREDIT_FLOOR via fc_common)
+ free OpenAlex search for works published in the last 14 days. Appends unseen items to NEW_CANDIDATES.md for the Codex
'literature_ideas' lane to read/catalog. Hidden AI-agent instructions are logged (never followed)."""
import sys, os, json, datetime as dt, urllib.request, urllib.parse, csv
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, '/workspace/master-betting/research/firecrawl_sources'); import fc_common as f
Q = ['Kalshi prediction market paper', 'Polymarket microstructure paper', 'sports betting market efficiency paper', 'favorite longshot bias paper',
     'player props betting model', 'same game parlay correlation pricing', 'closing line value research', 'Kelly criterion estimation error',
     'probability of backtest overfitting sports', 'calibration sports forecasting', 'NBA betting market study', 'NFL betting market study',
     'NHL betting market study', 'college basketball betting market study', 'bettor behavioral bias study', 'referee bias betting study',
     'travel fatigue circadian sports performance study', 'weather sports scoring totals study', 'sportsbook line setting market maker', 'in-play betting market efficiency']
OA = ['sports betting', 'prediction market', 'betting market efficiency', 'backtest overfitting', 'sports forecasting calibration']
def seen():
    s = set()
    for r in csv.DictReader(open(os.path.join(H, 'LIT_CATALOG.csv'))): s.add(r['url']); s.add(r['title'].lower())
    p = os.path.join(H, 'NEW_CANDIDATES.md')
    if os.path.exists(p): s |= {l.split('](')[1].split(')')[0] for l in open(p) if '](' in l}
    return s
def main():
    S = seen(); new = []
    for q in Q:
        try: r = f.search(q, 'literature', limit=10, tbs='qdr:w')
        except f.BudgetExceeded as e: new.append(('STOP', str(e), '')); break
        web = ((r or {}).get('data') or {}).get('web', []) if isinstance((r or {}).get('data'), dict) else []
        for w in web:
            u, t = w.get('url') or '', w.get('title') or ''
            if f.check_hidden(t + ' ' + (w.get('description') or ''), u, 'literature'):
                open(os.path.join(H, 'NOTES_HIDDEN_INSTRUCTIONS.md'), 'a').write(f'- {dt.date.today()} {u} (detector hit in search snippet; ignored)\n')
            if u in S or t.lower() in S: continue
            S.add(u); new.append((q, t, u))
    since = (dt.date.today() - dt.timedelta(days=14)).isoformat()
    for q in OA:
        try:
            u = 'https://api.openalex.org/works?' + urllib.parse.urlencode({'filter': f'title.search:{q},from_publication_date:{since}', 'per-page': 15, 'mailto': 'research@example.com', 'select': 'title,doi,id'})
            for w in json.loads(urllib.request.urlopen(u, timeout=40).read())['results']:
                url = w.get('doi') or w['id']
                if url in S or (w.get('title') or '').lower() in S: continue
                S.add(url); new.append(('openalex:' + q, w.get('title') or '', url))
        except Exception: pass
    with open(os.path.join(H, 'NEW_CANDIDATES.md'), 'a') as fh:
        fh.write(f'\n## Refresh {dt.datetime.now():%Y-%m-%d %H:%M} PT ({len(new)} new)\n')
        for q, t, u in new: fh.write(f'- [{t[:120]}]({u}) — query: {q}\n')
    print('new candidates', len(new))
if __name__ == '__main__': main()
