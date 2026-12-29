"""FBQ-374 read-only Dec-2026 real Kalshi >6h/>12h pre-tip audit."""
import json, glob, datetime, re, collections
import numpy as np
import pandas as pd

BASE = '/workspace/master-betting'
pt = lambda s: datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))

# game tip + abbrs from ESPN full summaries
tip_by_pair = {}
gid_by_pair = {}
for f in glob.glob(BASE + '/data/raw/nba_v2/summary/*.json'):
    try:
        d = json.load(open(f))
        c = d['header']['competitions'][0]
        home = next(x['team']['abbreviation'] for x in c['competitors'] if x.get('homeAway') == 'home')
        away = next(x['team']['abbreviation'] for x in c['competitors'] if x.get('homeAway') == 'away')
        tip_by_pair[(away, home, str(c.get('date'))[:10])] = pt(c['date'])
        gid_by_pair[(away, home, str(c.get('date'))[:10])] = str(c['id'])
    except Exception:
        pass
# fallback: box tip times by date for games with known date (only when pair date matches)
box_tip = {}
for f in glob.glob(BASE + '/data/raw/nba_box/*.json'):
    try:
        d = json.load(open(f))
        box_tip[str(d['id'])] = pt(d['date'])
    except Exception:
        pass

series_stat = {
    'KXNBAREB': 'reb', 'KXNBAREBPROT': 'reb', 'KXNBAPTS': 'pts', 'KXNBAPTSPROT': 'pts',
    'KXNBA3PT': 'tpm', 'KXNBA3PTPROT': 'tpm', 'KXNBAAST': 'ast', 'KXNBAASTPROT': 'ast',
}
recs = []
for line in open(BASE + '/data/real_kalshi_combos.jsonl'):
    d = json.loads(line)
    pa = str(d.get('placed_at') or d.get('ts_pt') or '')
    if not pa.startswith('2026-12'):
        continue
    try:
        t = pt(pa)
    except Exception:
        continue
    slate = str(d.get('slate_date', ''))[:10]
    for lg in d.get('legs') or []:
        if not isinstance(lg, dict):
            continue
        if str(lg.get('sport', '')).lower() != 'nba':
            continue
        st = series_stat.get(str(lg.get('series', '')))
        if st is None:
            continue
        m = re.search(r'26([A-Z]{3})(\d{2})([A-Z]{3})([A-Z]{3})', str(lg.get('event_ticker', '')))
        if not m:
            continue
        mo, dd, away, home = m.groups()
        gdate = datetime.datetime.strptime('2026-' + mo + dd, '%Y-%b%d').strftime('%Y-%m-%d')
        key = (away, home, gdate)
        key2 = (away, home, (datetime.datetime.strptime(gdate, '%Y-%m-%d') + datetime.timedelta(days=1)).strftime('%Y-%m-%d'))
        key = key if key in tip_by_pair else key2
        if key not in tip_by_pair:
            continue
        lead = (tip_by_pair[key] - t).total_seconds() / 3600.0
        line = lg.get('line')
        if line is None:
            mm = re.search(r':\s*(\d+(?:\.\d+)?)\+', str(lg.get('title', '')))
            line = float(mm.group(1)) if mm else None
        if line is None:
            continue
        ask = lg.get('ask')
        bid = lg.get('bid')
        spread = (float(ask) - float(bid)) if ask is not None and bid is not None else np.nan
        recs.append(dict(slate=slate, gid=gid_by_pair[key], placed_at=pa, tip_utc=str(tip_by_pair[key]),
                         lead_h=lead, player=lg.get('player'), stat=st, line=float(line),
                         side=str(lg.get('side', '')).lower(), ask=ask, bid=bid, spread=spread,
                         live=bool(lg.get('live')), series=lg.get('series')))
df = pd.DataFrame(recs)
print('all KXNBA single-stat Dec2026 legs with tip', len(df))
for lo in (6.0, 12.0):
    s = df[(df.lead_h >= lo) & (~df.live) & (df.spread.notna()) & (df.spread <= 0.05 + 1e-9)].copy()
    print(f'>={lo}h non-live spread<=0.05:', len(s), 'gids', s.gid.nunique(), 'slates', sorted(s.slate.unique()),
          'stats', s.stat.value_counts().to_dict())
    print('  lead_h quantiles', np.round(s.lead_h.quantile([0, .5, 1]).values, 2))
