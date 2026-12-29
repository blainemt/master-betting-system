#!/usr/bin/env python3
"""Exp 227: plain public GET of the official NBA injury-report PDFs (15-min grid, ET stamps) for Dec 2-8, cached under exp227_data/nba_pdf/. 403 = not posted. No Firecrawl needed."""
import os, sys, urllib.request, urllib.error, time, subprocess
H = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(H, 'exp227_data', 'nba_pdf'); os.makedirs(D, exist_ok=True)
def stamps():
    for h in range(24):
        for m in (0, 15, 30, 45):
            ap = 'AM' if h < 12 else 'PM'; hh = h % 12 or 12; yield f'{hh:02d}_{m:02d}{ap}', h, m
def fetch(date):
    n_ok = n_na = 0
    for st, h, m in stamps():
        f = os.path.join(D, f'{date}_{st}.pdf')
        if os.path.exists(f + '.txt') or os.path.exists(f + '.na'): continue
        try:
            b = urllib.request.urlopen(urllib.request.Request(f'https://ak-static.cms.nba.com/referee/injury/Injury-Report_{date}_{st}.pdf', headers={'User-Agent': 'Mozilla/5.0'}), timeout=20).read()
            open(f, 'wb').write(b); subprocess.run(['pdftotext', '-layout', f, f + '.txt'], check=True); n_ok += 1
        except urllib.error.HTTPError as e:
            open(f + '.na', 'w').write(str(e.code)); n_na += 1
        except Exception as e: print('err', date, st, e)
        time.sleep(0.05)
    print(date, 'fetched', n_ok, 'not posted', n_na)
if __name__ == '__main__':
    for d in sys.argv[1:]: fetch(d)
