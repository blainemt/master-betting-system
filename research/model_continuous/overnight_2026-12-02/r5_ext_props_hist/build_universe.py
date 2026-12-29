"""R5: map prop events to ESPN starts; seeded shuffle; per-league budget; frozen median-date split. No outcomes used except result passthrough."""
import json, os, glob, datetime as dt, random, collections
H = os.path.dirname(os.path.abspath(__file__)); C = os.path.join(H, 'cache')
MON = dict(JAN=1, FEB=2, MAR=3, APR=4, MAY=5, JUN=6, JUL=7, AUG=8, SEP=9, OCT=10, NOV=11, DEC=12)
AL = {'GS': ['GSW', 'GSV'], 'NY': ['NYK', 'NYL'], 'SA': ['SAS'], 'NO': ['NOP', 'NOR'], 'UTAH': ['UTA'], 'WSH': ['WAS', 'WSN', 'WSH'], 'LA': ['LAK', 'LAS', 'LAR', 'LA'],
      'NJ': ['NJD'], 'SJ': ['SJS'], 'TB': ['TBL', 'TB', 'TBR'], 'LV': ['LVA', 'LV'], 'CON': ['CONN'], 'POR': ['PDX', 'POR'], 'CHW': ['CWS', 'CHW'], 'ARI': ['AZ', 'ARI'], 'AZ': ['ARI', 'AZ'],
      'KC': ['KC', 'KCR'], 'SD': ['SD', 'SDP'], 'SF': ['SF', 'SFG'], 'ATH': ['ATH', 'OAK', 'A'], 'JAX': ['JAC', 'JAX'], 'LAR': ['LA', 'LAR'], 'PHX': ['PHO', 'PHX']}
LEAGUE = {'KXNBASTL': ('nba', 'NBA_STLBLK'), 'KXNBABLK': ('nba', 'NBA_STLBLK'), 'KXNHLGOAL': ('nhl', 'NHL_GOALAST'), 'KXNHLAST': ('nhl', 'NHL_GOALAST'),
          'KXWNBAPTS': ('wnb', 'WNBA'), 'KXWNBAREB': ('wnb', 'WNBA'), 'KXWNBAAST': ('wnb', 'WNBA'), 'KXWNBA3PT': ('wnb', 'WNBA'),
          'KXMLBKS': ('mlb', 'MLB'), 'KXMLBTB': ('mlb', 'MLB'), 'KXMLBHR': ('mlb', 'MLB'), 'KXNFLPASSYDS': ('nfl', 'NFL'), 'KXNFLRECYDS': ('nfl', 'NFL')}
BUDGET = {'NBA_STLBLK': 12000, 'NHL_GOALAST': 12000, 'WNBA': 12000, 'MLB': 15000, 'NFL': 12000}
idx = {}
for f in glob.glob(os.path.join(C, 'espn', '*.json')):
    lg = os.path.basename(f)[:3]
    for e in json.load(open(f)):
        t = dt.datetime.fromisoformat(e['date'].replace('Z', '+00:00'))
        for d in {(t - dt.timedelta(hours=5)).date(), (t - dt.timedelta(hours=8)).date()}:
            for a in [e['away']] + AL.get(e['away'], []):
                for h in [e['home']] + AL.get(e['home'], []): idx.setdefault((lg, d, a + h), int(t.timestamp()))
U = collections.defaultdict(list); un = collections.Counter(); unex = collections.defaultdict(set); dup = 0
for s, (lg, L) in LEAGUE.items():
    seen = set()
    for m in json.load(open(os.path.join(C, f'hist_mk_{s}.json'))):
        if m['ticker'] in seen: dup += 1; continue
        seen.add(m['ticker']); p = m['event_ticker'].split('-')[1]
        try: d = dt.date(2000 + int(p[:2]), MON[p[2:5]], int(p[5:7]))
        except Exception: un[L] += 1; continue
        code = p[7:]; code = code[4:] if lg == 'mlb' and code[:4].isdigit() else code
        if lg == 'mlb' and code[-2:] in ('G1', 'G2'): un[L + '_doubleheader'] += 1; continue
        st = idx.get((lg, d, code))
        if st is None: un[L] += 1; unex[L].add(code); continue
        U[L].append(dict(ticker=m['ticker'], series=s, league=L, event=m['event_ticker'], start_ts=st, date=str(d), result=m.get('result')))
out = []; meta = {}
for L, v in U.items():
    ds = sorted(u['date'] for u in v); med = ds[len(ds) // 2]
    for u in v: u['test'] = u['date'] >= med
    random.Random(20261203).shuffle(v); take = v[:BUDGET[L]]; out += take
    meta[L] = dict(universe=len(v), unmatched=un[L], doubleheader_excluded=un[L + '_doubleheader'], take=len(take), split_date=med, first=ds[0], last=ds[-1], unmatched_examples=sorted(unex[L])[:12])
random.Random(20261203).shuffle(out)
json.dump(out, open(os.path.join(C, 'universe.json'), 'w')); json.dump(meta, open(os.path.join(H, 'universe_meta.json'), 'w'), indent=1)
print(json.dumps(meta, indent=1), 'dup', dup, 'total', len(out))
