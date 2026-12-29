#!/usr/bin/env python3
"""Exp 267/268: free plain GET of sportsbookreview.com NCAAB odds pages (totals, pointspread) for Dec 1-9 2026; extract per-book lines -> exp267_data/sbr_{mkt}_{date}.json. No raw pages kept."""
import os, re, json, time, subprocess
H = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(H, 'exp267_data')
URL = {'totals': 'https://www.sportsbookreview.com/betting-odds/ncaa-basketball/totals/full-game/?date={d}', 'spread': 'https://www.sportsbookreview.com/betting-odds/ncaa-basketball/?date={d}'}
for mk, u in URL.items():
    for day in range(1, 10):
        d = f'2026-12-{day:02d}'; fp = os.path.join(D, f'sbr_{mk}_{d}.json')
        if os.path.exists(fp): continue
        h = subprocess.run(['curl', '-s', '-A', 'Mozilla/5.0', u.format(d=d)], capture_output=True, text=True).stdout
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S)
        if not m: print('no data', mk, d); continue
        pp = json.loads(m.group(1))['props']['pageProps']; rows = []
        for t in pp.get('oddsTables') or []:
            for g in t['oddsTableModel']['gameRows']:
                gv = g['gameView']; books = {}
                for o in g.get('oddsViews') or []:
                    if not o: continue
                    cl = o.get('currentLine') or {}; ol = o.get('openingLine') or {}
                    books[o['sportsbook']] = dict(cur_total=cl.get('total'), cur_home_spread=cl.get('homeSpread'), open_total=ol.get('total'), open_home_spread=ol.get('homeSpread'))
                rows.append(dict(sbr_id=gv.get('gameId'), start=gv.get('startDate'), home=gv['homeTeam'].get('fullName'), away=gv['awayTeam'].get('fullName'), home_score=gv.get('homeTeamScore'), away_score=gv.get('awayTeamScore'), status=gv.get('gameStatusText'), books=books))
        json.dump(dict(url=u.format(d=d), fetched=time.strftime('%Y-%m-%dT%H:%M:%S%z'), games=rows), open(fp, 'w')); print(mk, d, len(rows)); time.sleep(2)
