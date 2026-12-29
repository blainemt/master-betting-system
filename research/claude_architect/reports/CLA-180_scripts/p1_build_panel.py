"""CLA-180 P1: build one placed ticket-leg panel with placement time and lead to game start.

Sources (read-only, no database):
  research/loss_autopsy/legs_all.jsonl          Dec 1-25 ticket-legs (ask, result, lead_h, placed)
  data/real_kalshi_combos.jsonl                 Dec 25/26 fills (ts_pt, legs with tip) + latest leg grades
Output: research/claude_architect/reports/CLA-180_scripts/panel.jsonl
"""
import json
import collections
from datetime import datetime, timezone, timedelta

OUT = 'research/claude_architect/reports/CLA-180_scripts/panel.jsonl'
PT = timezone(timedelta(hours=-8))


def parse_ts(s):
    if not s:
        return None
    s = str(s).strip()
    try:
        if s.endswith(' PT'):
            return datetime.strptime(s[:-3], '%Y-%m-%d %H:%M:%S').replace(tzinfo=PT)
        if s.endswith('Z'):
            s = s[:-1] + '+00:00'
        d = datetime.fromisoformat(s)
        if d.tzinfo is None:
            d = d.replace(tzinfo=PT)
        return d
    except Exception:
        return None


def classify(series, side):
    s = series[2:] if series.startswith('KX') else series
    prot = 'PROT' in s
    fam = s.replace('PROT', '')
    sport = None
    for pre, sp in (('NCAAMB', 'ncaab'), ('NCAAWB', 'ncaawb'), ('NCAAF', 'ncaaf'), ('NBA', 'nba'), ('NFL', 'nfl'), ('NHL', 'nhl'), ('MLB', 'mlb')):
        if fam.startswith(pre):
            fam = fam[len(pre):]
            sport = sp
            break
    if 'TOTAL' in fam:
        kind = 'total'
    elif 'SPREAD' in fam or 'WINMARGIN' in fam:
        kind = 'spread'
    elif fam in ('GAME', 'ML', '1H', '1Q', '1P'):
        kind = 'ml'
    else:
        kind = 'prop'
    if kind == 'prop':
        cl = ('A_PROT_YES' if prot else 'B_STD_YES') if side == 'yes' else 'C_NO_CEIL'
    elif kind in ('total', 'spread'):
        cl = 'D_LINE_YES' if side == 'yes' else 'E_LINE_NO'
    else:
        cl = 'H_ML'
    return sport, fam, kind, prot, cl


rows = []
# ---- A. loss-autopsy ledger, Dec 1-25
for l in open('research/loss_autopsy/legs_all.jsonl'):
    r = json.loads(l)
    if r.get('result') not in ('hit', 'miss'):
        continue
    side = r['side']
    sport, fam, kind, prot, cl = classify(r['market'], side)
    pts = parse_ts(r.get('placed'))
    rows.append({
        'src': 'la', 'd': r['slate_date'], 'tk': r['combo'], 'm': r['ticker'], 's': side, 'ser': r['market'],
        'sp': sport, 'kind': kind, 'prot': prot, 'cl': cl, 'a': r.get('ask'), 'y': 1 if r['result'] == 'hit' else 0,
        'lead': r.get('lead_h'), 'pl': pts.astimezone(PT).isoformat() if pts else None,
        'live': bool(r.get('live_state_reason')), 'w': r.get('spread'), 'c': r.get('cal_p'),
    })
print('A rows', len(rows))

# ---- B. combo ledger: Dec 25 and Dec 26 fills and latest leg grades
fills = {}
grades = {}
legkeys = collections.Counter()
gradekeys = collections.Counter()
for l in open('data/real_kalshi_combos.jsonl'):
    if '2026-12-2' not in l and '26DEC2' not in l:
        continue
    try:
        r = json.loads(l)
    except Exception:
        continue
    tk = r.get('ticker') or r.get('market_ticker')
    if isinstance(tk, dict):
        tk = tk.get('market_ticker')
    if r.get('event') in ('combo_fill', 'combo_placed') and isinstance(r.get('legs'), list) and r.get('slate_date') in ('2026-12-25', '2026-12-26', '2026-12-27'):
        ts = parse_ts(r.get('ts_pt'))
        if tk and ts and (tk not in fills or ts < fills[tk]['ts']):
            fills[tk] = {'ts': ts, 'legs': r['legs'], 'd': r['slate_date'], 'tag': r.get('tag'), 'posted': r.get('posted_mult'),
                         'fillm': r.get('fill_multiple') or r.get('filled_mult'), 'n': r.get('n_legs'), 'live': r.get('live'), 'ftf': r.get('fill_to_fair')}
            for lg in r['legs']:
                if isinstance(lg, dict):
                    legkeys.update(lg.keys())
    if r.get('row_type') == 'leg_grades' and isinstance(r.get('legs'), list):
        ga = parse_ts(r.get('graded_at'))
        if tk and ga and (tk not in grades or ga > grades[tk]['ga']):
            grades[tk] = {'ga': ga, 'legs': r['legs'], 'complete': r.get('graded_complete')}
            for lg in r['legs']:
                if isinstance(lg, dict):
                    gradekeys.update(lg.keys())
print('fills', len(fills), 'by date', collections.Counter(v['d'] for v in fills.values()))
print('graded tickets', len(grades))
print('fill leg keys', legkeys.most_common(45))
print('grade leg keys', gradekeys.most_common(30))

nb = 0
miss_grade = 0
for tk, f in fills.items():
    g = grades.get(tk)
    if not g:
        miss_grade += 1
        continue
    gm = {}
    for lg in g['legs']:
        gm[(lg.get('market_ticker') or lg.get('ticker'), lg.get('side'))] = lg
    for lg in f['legs']:
        if not isinstance(lg, dict):
            continue
        m = lg.get('ticker') or lg.get('market_ticker')
        side = lg.get('side')
        gl = gm.get((m, side))
        if not gl or gl.get('outcome') not in ('hit', 'miss'):
            continue
        ser = lg.get('series') or m.split('-')[0]
        sport, fam, kind, prot, cl = classify(ser, side)
        tip = parse_ts(lg.get('tip') or lg.get('start_time'))
        a = lg.get('side_ask')
        if a is None:
            a = lg.get('ask')
        if a is None:
            a = gl.get('side_ask')
        try:
            a = float(a) if a is not None else None
        except Exception:
            a = None
        lead = (tip - f['ts']).total_seconds() / 3600.0 if tip else None
        rows.append({
            'src': 'rk', 'd': f['d'], 'tk': tk, 'm': m, 's': side, 'ser': ser, 'sp': sport, 'kind': kind, 'prot': prot, 'cl': cl,
            'a': a, 'y': 1 if gl['outcome'] == 'hit' else 0, 'lead': round(lead, 3) if lead is not None else None,
            'pl': f['ts'].astimezone(PT).isoformat(), 'live': str(f.get('live')) == 'True', 'w': None,
            'c': gl.get('p_cal'), 'tag': f.get('tag'),
        })
        nb += 1
print('B rows', nb, 'fills without grades', miss_grade)

# de-duplicate: ledger A already holds Dec 25 rows without lead; prefer B rows for the same ticket-leg
seen = set((r['tk'], r['m'], r['s']) for r in rows if r['src'] == 'rk')
final = [r for r in rows if r['src'] == 'rk' or (r['tk'], r['m'], r['s']) not in seen]
print('final rows', len(final))
c = collections.Counter((r['d'], r['src']) for r in final)
for k in sorted(c):
    print('  ', k, c[k], 'lead known', sum(1 for r in final if (r['d'], r['src']) == k and r['lead'] is not None), 'ask known', sum(1 for r in final if (r['d'], r['src']) == k and r['a'] is not None))
with open(OUT, 'w') as fh:
    for r in final:
        fh.write(json.dumps(r) + '\n')

# ticket timeline for Dec 26
tl = []
for tk, f in fills.items():
    if f['d'] == '2026-12-26':
        tl.append((f['ts'].astimezone(PT).strftime('%H:%M:%S'), f.get('tag'), f.get('n'), f.get('posted'), f.get('fillm'), f.get('ftf'), f.get('live'), tk in grades))
print('Dec 26 tickets', len(tl))
for t in sorted(tl):
    print('  ', t)
