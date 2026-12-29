"""Exp 184 Part C: IDEA-240 and provisional IDEA-239.
Addendum exp184_ADDENDUM1_idea239_240.md was hash-locked BEFORE this script ran.
Paper only. No new RFQs. Read-only vs engine/live/master.db (mode=ro).
"""
from __future__ import annotations
import os, json, math, re, collections, datetime, sqlite3, hashlib
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np

R = '/workspace/master-betting'
SD = f'{R}/research/strategy_lab'
PT = ZoneInfo('America/Los_Angeles')
B = 4000
SEED = 240
rng = np.random.default_rng(SEED)
SPEC_SHA = open(f'{SD}/exp184_SHA256_spec.txt').read().split()
ADD_SHA = [ln.split()[0] for ln in open(f'{SD}/exp184_SHA256_spec.txt') if 'ADDENDUM1' in ln][0]
PROP_PREF = ('KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT')
MKT = {
    'KXNBAPTS': 'PROP:player_points',
    'KXNBAREB': 'PROP:player_rebounds',
    'KXNBAAST': 'PROP:player_assists',
    'KXNBA3PT': 'PROP:player_threes',
}
# Exp 183 LIVE p>=.80 gaps (percentage points). Haircut is minus the overconfidence.
GAP_PTS_MAIN_LT10 = 0.0266
GAP_PTS_MAIN_LT10_SENS = 0.0250
GAP_BOTH = {
    ('pts', '10-15'): 0.0317,
    ('pts', '15-20'): 0.0611,
    # 20-25 too thin: leave unchanged
    ('reb', None): 0.0267,
    ('ast', None): 0.0394,
    ('tpm', None): 0.0316,
}

src = open(f'{SD}/exp182_partA_ceiling.py').read()
ns = {'__name__': 'e182A'}
exec(compile(src[:src.index('def lab(P)')], 'e182A_prefix', 'exec'), ns)
D, byid, Trec, pt, TM = ns['D'], ns['byid'], ns['Trec'], ns['pt'], ns['TM']


def famof(t):
    t = str(t or '')
    if t.startswith(PROP_PREF):
        return 'props'
    if t.startswith('KXNBA'):
        return 'nbaother'
    if t.startswith('KXNHL'):
        return 'nhl'
    if t.startswith('KXNFL'):
        return 'nfl'
    return 'cbb_other'


def series(t):
    t = str(t or '')
    for p in PROP_PREF:
        if t.startswith(p):
            return p
    return None


def stat_of(t):
    s = series(t)
    return {'KXNBAPTS': 'pts', 'KXNBAREB': 'reb', 'KXNBAAST': 'ast', 'KXNBA3PT': 'tpm'}.get(s)


def iso(s):
    if s is None:
        return None
    if isinstance(s, datetime.datetime):
        d = s
    else:
        s = str(s).strip()
        # '6:00 PM PT' is not a full datetime — handled elsewhere
        try:
            d = datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))
        except Exception:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=datetime.timezone.utc)
    return d


def night_of_ts(ts):
    d = iso(ts)
    if d is None:
        return None
    return d.astimezone(PT).date().isoformat()


def parse_tip(tip, night):
    d = iso(tip)
    if d is not None:
        return d
    s = str(tip or '').strip()
    m = re.match(r'^(\d{1,2}):(\d{2})\s*(AM|PM)\s*PT$', s, re.I)
    if m and night:
        hh, mm, ap = int(m.group(1)), int(m.group(2)), m.group(3).upper()
        if ap == 'PM' and hh != 12:
            hh += 12
        if ap == 'AM' and hh == 12:
            hh = 0
        y, mo, da = map(int, night.split('-'))
        return datetime.datetime(y, mo, da, hh, mm, tzinfo=PT)
    return None


def implied_amer(px):
    try:
        px = float(px)
    except Exception:
        return None
    if px == 0 or px == 100 or px == -100:
        return None
    # skip already-probability / decimal-looking values
    if -1 < px < 1:
        return None
    if px < 0:
        return (-px) / ((-px) + 100.0)
    return 100.0 / (px + 100.0)


def devig_p_over(over_px, under_px):
    io, iu = implied_amer(over_px), implied_amer(under_px)
    if io is None or iu is None or io + iu <= 0:
        return None
    return io / (io + iu)


def norm_name(s):
    s = (s or '').lower()
    s = s.replace('.', ' ').replace("'", '').replace('-', ' ')
    s = re.sub(r'[^a-z ]', ' ', s)
    s = ' '.join(s.split())
    for suf in (' jr', ' sr', ' iii', ' ii', ' iv'):
        if s.endswith(suf):
            s = s[: -len(suf)].strip()
    return s


def bucket_share(s):
    if s is None:
        return 'nolegs'
    if s < 0.10:
        return 'lt10'
    if s >= 0.30:
        return 'ge30'
    return 'mid'


def median(xs):
    xs = [float(x) for x in xs if x is not None and not (isinstance(x, float) and math.isnan(x))]
    if not xs:
        return None
    return float(np.median(xs))


def mean(xs):
    xs = [float(x) for x in xs]
    return float(np.mean(xs)) if xs else None


def ci95(xs):
    if not len(xs):
        return [None, None]
    lo, hi = np.percentile(xs, [2.5, 97.5])
    return [float(lo), float(hi)]


def legs_for_fill(d):
    if d['src'] == 'dec':
        rec = Trec.get(d['key'])
        return (rec or {}).get('legs')
    r = byid.get(d['key'])
    if not r:
        return None
    if r.get('legs'):
        return r['legs']
    lf = r.get('legs_file')
    if lf and os.path.exists(f'{R}/{lf}'):
        z = json.load(open(f'{R}/{lf}'))
        return z if isinstance(z, list) else (z.get('legs') if isinstance(z, dict) else None)
    return None


def share_of_legs(L):
    if not L:
        return None
    nprop = n = 0
    nnfl = 0
    for l in L:
        if isinstance(l, (list, tuple)):
            t = l[0]
        else:
            t = (l or {}).get('kalshi_ticker') or (l or {}).get('ticker') or (l or {}).get('market_ticker')
        if not t:
            continue
        n += 1
        if famof(t) == 'props':
            nprop += 1
        if famof(t) == 'nfl':
            nnfl += 1
    if not n:
        return None
    return dict(n=n, s_props=nprop / n, s_nfl=nnfl / n)


# ---------------------------------------------------------------------------
# IDEA-240
# ---------------------------------------------------------------------------
out = dict(
    spec_addendum_sha256=ADD_SHA,
    seed=SEED,
    B=B,
    date_run_pt=datetime.datetime.now(PT).isoformat(timespec='seconds'),
    note='Paper only. No new RFQs. IDEA-239 is provisional until MR forward check.',
)

# Historical >=1000x fills (Exp 183 Part B list, restated)
try:
    hb = json.load(open(f'{SD}/exp183_partB_recipe_results.json'))
    hi = hb.get('hi_fills_list') or []
except Exception:
    hi = []
maj = [h for h in hi if (h.get('s_props') or 0) >= 0.5]
x1869 = [h for h in hi if abs((h.get('mult') or 0) - 1869) < 1]
out['historical_1000x'] = dict(
    n=len(hi),
    n_majority_standard_props=len(maj),
    majority_keys=[h.get('key') for h in maj],
    majority_mult_sprops=[(h.get('mult'), round(h.get('s_props'), 4), h.get('night'), h.get('key')) for h in maj],
    both_1869x_are_majority=bool(x1869) and all((h.get('s_props') or 0) >= 0.5 for h in x1869),
    n_1869x=len(x1869),
    note='Standard props = KXNBAPTS/REB/AST/3PT only. The Nov 27 10-leg 1557x is 100% KXNBA2DPROT and is not counted as majority standard props.',
)

# Fills Dec 1-4 pregame (universe D)
fill_rows = []
for d in D:
    if d.get('ingame'):
        continue
    if not (d['night'] >= '2026-12-01' and d['night'] <= '2026-12-04'):
        continue
    if not d.get('fill') or not d.get('F'):
        continue
    L = legs_for_fill(d)
    sh = share_of_legs(L)
    mu = d['F'] / d['fill']
    fill_rows.append(dict(
        night=d['night'], src='fill', key=d['key'], F=d['F'], quoted=d['fill'],
        markup=mu, s_props=(sh or {}).get('s_props'), s_nfl=(sh or {}).get('s_nfl'),
        n=(sh or {}).get('n') or d.get('n'), bucket=bucket_share((sh or {}).get('s_props')),
    ))

# Quotes Dec 1-4 from quotes_norm
Q = json.load(open(f'{R}/research/ideas/run56_precheck/quotes_norm.json'))
quote_rows = []
quote_all = []
for q in Q:
    ts = q.get('ts')
    n = night_of_ts(ts)
    if not n or n < '2026-12-01' or n > '2026-12-04':
        continue
    sh = share_of_legs(q.get('legs'))
    row = dict(
        night=n, src='quote', key=q.get('rfq'), F=q.get('posted'), quoted=q.get('best_mult'),
        markup=(q['posted'] / q['best_mult'] if q.get('posted') and q.get('best_mult') else None),
        s_props=(sh or {}).get('s_props'), s_nfl=(sh or {}).get('s_nfl'),
        n=(sh or {}).get('n') or q.get('n_legs'),
        bucket=bucket_share((sh or {}).get('s_props')),
        posted=q.get('posted'), best_mult=q.get('best_mult'),
    )
    quote_all.append(row)
    if q.get('posted') and q['posted'] >= 1.5 and q.get('best_mult') and q['best_mult'] > 0:
        quote_rows.append(row)


def night_summary(rows, min_n=3):
    by = collections.defaultdict(list)
    for r in rows:
        by[r['night']].append(r)
    nights = []
    usable = []
    for n in sorted(by):
        grp = by[n]
        b = collections.Counter(r['bucket'] for r in grp)
        med = {k: median([r['markup'] for r in grp if r['bucket'] == k and r['markup'] is not None]) for k in ('lt10', 'ge30', 'mid')}
        n_ok = b.get('lt10', 0) >= min_n and b.get('ge30', 0) >= min_n
        rec = dict(night=n, n=len(grp), buckets=dict(b), median_markup=med,
                   d_ge30_minus_lt10=(None if med['ge30'] is None or med['lt10'] is None else med['ge30'] - med['lt10']),
                   usable_paired=n_ok)
        nights.append(rec)
        if n_ok:
            usable.append(n)
    return nights, usable, by


def paired_test(by, usable):
    if not usable:
        return dict(n_nights=0, note='no night has both groups with >=3 rows; official night-clustered test NOT TESTABLE')
    ds = []
    for n in usable:
        grp = by[n]
        m_hi = median([r['markup'] for r in grp if r['bucket'] == 'ge30'])
        m_lo = median([r['markup'] for r in grp if r['bucket'] == 'lt10'])
        ds.append(m_hi - m_lo)
    mean_d = float(np.mean(ds))
    # night bootstrap
    boots = []
    ks = list(usable)
    for _ in range(B):
        pick = rng.integers(len(ks), size=len(ks))
        boots.append(float(np.mean([ds[i] for i in pick])))
    lo, hi = ci95(boots)
    return dict(
        n_nights=len(usable), nights=usable, per_night_d=[round(x, 6) for x in ds],
        mean_d=mean_d, CI95_night_bootstrap=[lo, hi],
        CI_excludes_0=bool(lo > 0 or hi < 0),
        PASS=bool(mean_d > 0 and lo > 0),
        note='Night-bootstrap with 1 night is degenerate (CI collapses to the single d). TOO SHORT / TOO THIN if n_nights<14, and a 1-night CI is not a real night-clustered interval.',
        date_min=min(usable), date_max=max(usable), n_days=len(usable),
    )


def ticket_level_desc(by, usable):
    """Descriptive ticket-level median-diff bootstrap and OLS, labelled not official if 1 night."""
    rows = [r for n in usable for r in by[n] if r['bucket'] in ('lt10', 'ge30') and r['markup'] is not None]
    if len(rows) < 6:
        return dict(note='too few rows')
    # within-night median d already in paired_test; ticket bootstrap of median diff pooled (or just the one night)
    def med_d(sample):
        hi = [r['markup'] for r in sample if r['bucket'] == 'ge30']
        lo = [r['markup'] for r in sample if r['bucket'] == 'lt10']
        if len(hi) < 1 or len(lo) < 1:
            return None
        return median(hi) - median(lo)
    boots = []
    for _ in range(B):
        idx = rng.integers(len(rows), size=len(rows))
        v = med_d([rows[i] for i in idx])
        if v is not None:
            boots.append(v)
    # OLS ln(markup) ~ I(ge30)  (no night FE when 1 night)
    y = np.log([r['markup'] for r in rows])
    x = np.array([1.0 if r['bucket'] == 'ge30' else 0.0 for r in rows])
    X = np.column_stack([np.ones(len(rows)), x])
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    bboots = []
    for _ in range(B):
        idx = rng.integers(len(rows), size=len(rows))
        bb = np.linalg.lstsq(X[idx], y[idx], rcond=None)[0]
        bboots.append(bb[1])
    return dict(
        n=len(rows), n_lt10=sum(r['bucket'] == 'lt10' for r in rows),
        n_ge30=sum(r['bucket'] == 'ge30' for r in rows),
        median_markup_lt10=median([r['markup'] for r in rows if r['bucket'] == 'lt10']),
        median_markup_ge30=median([r['markup'] for r in rows if r['bucket'] == 'ge30']),
        ticket_bootstrap_median_d=dict(point=med_d(rows), CI95=ci95(boots), CI_excludes_0=bool(ci95(boots)[0] > 0 or ci95(boots)[1] < 0)),
        ols_ln_markup_Ige30=dict(coef=float(b[1]), CI95=ci95(bboots), CI_excludes_0=bool(ci95(bboots)[0] > 0 or ci95(bboots)[1] < 0)),
        label='ticket-level, not night-clustered; official pass rule is the night-clustered test',
    )


fn_nights, fn_usable, fn_by = night_summary(fill_rows)
qn_nights, qn_usable, qn_by = night_summary(quote_rows)
# also descriptive all-posted quotes with a best_mult (already quote_rows is posted>=1.5)
out['idea240'] = dict(
    fills=dict(
        n=len(fill_rows),
        nights=fn_nights,
        date_min=min((r['night'] for r in fill_rows), default=None),
        date_max=max((r['night'] for r in fill_rows), default=None),
        n_days=len({r['night'] for r in fill_rows}),
        n_games=None,  # filled later from tickets
        official_paired=paired_test(fn_by, fn_usable),
        ticket_level_on_usable_nights=ticket_level_desc(fn_by, fn_usable),
        note='No Dec 4 receipts on disk. Dec 1 and Dec 2 fills are 100% props-share >=30% so they drop out of the paired test. Only Dec 3 has both groups.',
    ),
    quotes=dict(
        n_usable=len(quote_rows),
        n_dec_in_log=len(quote_all),
        nights_all=[{'night': n, 'n': sum(1 for r in quote_all if r['night']==n),
                     'buckets_all': dict(collections.Counter(r['bucket'] for r in quote_all if r['night']==n)),
                     'n_with_best_mult_posted_ge1_5': sum(1 for r in quote_rows if r['night']==n),
                     'buckets_usable': dict(collections.Counter(r['bucket'] for r in quote_rows if r['night']==n))}
                    for n in sorted({r['night'] for r in quote_all})],
        official_paired=paired_test(qn_by, qn_usable),
        note='quotes_norm.json has PT Dec 1-2 only (no Dec 3-4). Dec 2 rows have posted but best_mult is all None, so they contribute 0 usable markups. Dec 1 usable quotes are 100% ge30 after the correct KXNBAREB prefix. Official quote test is NOT TESTABLE.',
    ),
    v240a=None,
    confound='Era and sport are confounded with props share: the historical >=1000x cluster is mostly NFL/game-line tickets with low standard-props share, but 2 of 11 were majority props (both of the 1,869x tickets). Dec 1-2 paper tickets in this window are almost all props-heavy, so the within-night contrast is only Dec 3 fills.',
)

# V-240a: NFL-heavy vs NBA-props-heavy quotes, same night, overlapping posted tertiles, >=8 each
v240a = dict(testable=False, reason=None)
# Use Dec 1-4 quotes with best_mult (usable) AND, labelled, all quotes with posted even if no mult — V-240a needs markup so needs best_mult
for night in sorted({r['night'] for r in quote_rows}):
    rows = [r for r in quote_rows if r['night'] == night]
    nfl = [r for r in rows if (r.get('s_nfl') or 0) >= 0.80]
    nba = [r for r in rows if (r.get('s_props') or 0) >= 0.80]
    v240a.setdefault('per_night', []).append(dict(night=night, n_nfl_ge80=len(nfl), n_nba_props_ge80=len(nba)))
n_nfl = sum(1 for r in quote_rows if (r.get('s_nfl') or 0) >= 0.80)
n_nba = sum(1 for r in quote_rows if (r.get('s_props') or 0) >= 0.80)
if n_nfl < 8 or n_nba < 8:
    v240a['testable'] = False
    v240a['reason'] = f'Logged Dec 1-4 usable quotes have n_nfl_share>=.80={n_nfl}, n_nba_props_share>=.80={n_nba}; need >=8 each. NOT TESTABLE.'
else:
    # if we get here, run the test
    v240a['testable'] = True
out['idea240']['v240a'] = v240a
out['idea240']['PASS_official'] = bool(
    (out['idea240']['fills']['official_paired'].get('PASS') if fn_usable else False)
    or (out['idea240']['quotes']['official_paired'].get('PASS') if qn_usable else False)
)

# ---------------------------------------------------------------------------
# IDEA-239 — load sportsbook mains from master.db (read-only)
# ---------------------------------------------------------------------------
print('loading master.db NBA prop quotes Dec window...', flush=True)
db = sqlite3.connect('file:' + R + '/data/master.db?mode=ro', uri=True)
db.execute('PRAGMA query_only=ON')
qrows = db.execute(
    """
    SELECT player, market, line, price, selection, book, fetched_at, event_id
    FROM quotes
    WHERE league='nba'
      AND fetched_at>='2026-11-30'
      AND fetched_at<'2026-12-05'
      AND market IN ('PROP:player_points','PROP:player_rebounds','PROP:player_assists','PROP:player_threes')
    """
).fetchall()
db.close()
print(f'  loaded {len(qrows)} quote rows', flush=True)

# index: (norm_player, market) -> list of (fetched_at_dt, book, selection, line, price)
qidx = collections.defaultdict(list)
players_by_mkt = collections.defaultdict(set)
for player, market, line, price, selection, book, fetched_at, event_id in qrows:
    pn = norm_name(player)
    ts = iso(fetched_at)
    if ts is None or not pn or line is None:
        continue
    sel = (selection or '').lower()
    qidx[(pn, market)].append((ts, book, sel, float(line), price))
    players_by_mkt[market].add(pn)
for k in qidx:
    qidx[k].sort(key=lambda x: x[0])


def resolve_player(name, market):
    pn = norm_name(name)
    if (pn, market) in qidx:
        return pn, 'exact'
    # last name + first initial, unique
    parts = pn.split()
    if not parts:
        return None, 'no_name'
    last = parts[-1]
    fi = parts[0][:1] if parts else ''
    cands = [p for p in players_by_mkt.get(market, ()) if p.endswith(' ' + last) or p == last]
    cands2 = [p for p in cands if p[:1] == fi] if fi else cands
    use = cands2 if len(cands2) == 1 else (cands if len(cands) == 1 else [])
    if len(use) == 1:
        return use[0], 'unique_last'
    if not cands:
        return None, 'unmatched'
    return None, 'ambiguous'


def main_at(player, market, cutoff):
    """Median across books of the even-money two-sided line at the latest snapshot <= cutoff."""
    if cutoff is None or (player, market) not in qidx:
        return None, 'no_quotes'
    rows = qidx[(player, market)]
    # latest ts <= cutoff
    ts_ok = [r[0] for r in rows if r[0] <= cutoff]
    if not ts_ok:
        return None, 'no_quotes_before_cutoff'
    tmax = max(ts_ok)
    window = [r for r in rows if abs((r[0] - tmax).total_seconds()) <= 120 and r[0] <= cutoff]
    # per book, two-sided lines at this snapshot (use last price per (book,sel,line) in window)
    bybook = collections.defaultdict(lambda: collections.defaultdict(dict))  # book -> line -> {sel: price}
    for ts, book, sel, line, price in window:
        if sel in ('over', 'under', 'o', 'u'):
            sel = 'over' if sel.startswith('o') else 'under'
            bybook[book][line][sel] = price
    book_lines = []
    for book, lines in bybook.items():
        best = None
        best_d = 99
        for line, sides in lines.items():
            if 'over' in sides and 'under' in sides:
                p = devig_p_over(sides['over'], sides['under'])
                if p is None:
                    continue
                d = abs(p - 0.5)
                if d < best_d:
                    best_d = d
                    best = line
        if best is not None:
            book_lines.append(best)
    if len(book_lines) < 2:
        return None, f'books={len(book_lines)}'  # addendum: require >=2 books
    return float(np.median(book_lines)), f'books={len(book_lines)}'


def pts_band(main):
    if main is None:
        return None
    if main < 10:
        return '<10'
    if main < 15:
        return '10-15'
    if main < 20:
        return '15-20'
    if main < 25:
        return '20-25'
    return '>=25'


def correct_p(p, stat, band, mode, haircut=GAP_PTS_MAIN_LT10):
    """mode: 'uncorrected' | 'primary' | 'both' . Returns (p2, applied_label)."""
    if p is None:
        return None, 'no_p'
    p0 = float(p)
    if mode == 'uncorrected':
        return p0, 'none'
    if stat == 'pts' and band == '<10':
        return max(1e-9, min(1 - 1e-9, p0 - haircut)), f'pts_main<10_haircut_{haircut}'
    if mode == 'primary':
        return p0, 'none'
    # both-ways: add back underconfidence on other cells
    if stat == 'pts' and band in ('10-15', '15-20'):
        g = GAP_BOTH[('pts', band)]
        return max(1e-9, min(1 - 1e-9, p0 + g)), f'pts_{band}_add_{g}'
    if stat in ('reb', 'ast', 'tpm'):
        g = GAP_BOTH[(stat, None)]
        return max(1e-9, min(1 - 1e-9, p0 + g)), f'{stat}_add_{g}'
    return p0, 'none'


# Build unique legs + per-ticket views for Dec 1-3 (no Dec 4)
dec_tickets = []
for d in D:
    if d.get('ingame') or d['src'] != 'dec':
        continue
    if not (d['night'] >= '2026-12-01' and d['night'] <= '2026-12-04'):
        continue
    rec = Trec[d['key']]
    dec_tickets.append((d, rec))

# unique (night, ticker, side) legs
seen = {}
leg_recs = []
for d, rec in dec_tickets:
    place = iso(rec.get('ts_pt') or rec.get('placed_at'))
    for L in rec.get('legs') or []:
        t = L.get('ticker')
        side = (L.get('side') or 'yes').lower()
        key = (d['night'], t, side)
        if key in seen:
            continue
        seen[key] = True
        st = stat_of(t)
        mkt = MKT.get(series(t))
        player = L.get('leg')
        tip = parse_tip(L.get('tip'), d['night'])
        cutoff = place
        if cutoff is None and tip is not None:
            cutoff = tip - datetime.timedelta(hours=2)
        main = how = None
        match = 'not_nba_prop'
        if st and mkt and player:
            pn, match = resolve_player(player, mkt)
            if pn:
                main, how = main_at(pn, mkt, cutoff)
                if main is None and tip is not None:
                    cutoff2 = tip - datetime.timedelta(hours=2)
                    if cutoff is None or cutoff2 != cutoff:
                        main, how = main_at(pn, mkt, cutoff2)
                        if main is not None:
                            how = how + '|tip-2h_fallback'
            else:
                how = match
        band = pts_band(main) if st == 'pts' else None
        cal = L.get('cal_use')
        ask = L.get('live_ask') if L.get('live_ask') is not None else L.get('ask')
        # some asks may live only on receipt_legs
        if ask is None:
            ask = L.get('market_ask')
        cal_cap = None if cal is None or ask is None else min(float(cal), float(ask))
        rec_leg = dict(
            night=d['night'], ticker=t, side=side, player=player, stat=st,
            game=L.get('game'), tip=tip.isoformat() if tip else None,
            cal=None if cal is None else float(cal),
            ask=None if ask is None else float(ask),
            cal_cap=cal_cap, main=main, main_how=how, match=match,
            band=band, classified=bool(st == 'pts' and main is not None) or bool(st and st != 'pts'),
        )
        leg_recs.append(rec_leg)

# coverage
cov = dict(
    n_unique_legs=len(leg_recs),
    n_nba_prop=sum(1 for L in leg_recs if L['stat']),
    n_pts=sum(1 for L in leg_recs if L['stat'] == 'pts'),
    n_pts_with_main=sum(1 for L in leg_recs if L['stat'] == 'pts' and L['main'] is not None),
    n_pts_unclassified=sum(1 for L in leg_recs if L['stat'] == 'pts' and L['main'] is None),
    match_counts=dict(collections.Counter(L['match'] for L in leg_recs if L['stat'])),
    main_how=dict(collections.Counter(L['main_how'] for L in leg_recs if L['stat'] == 'pts')),
    pts_bands=dict(collections.Counter(L['band'] for L in leg_recs if L['stat'] == 'pts')),
    nights=dict(collections.Counter(L['night'] for L in leg_recs)),
)
print('main-line coverage', cov, flush=True)


def apply_modes(L, haircut=GAP_PTS_MAIN_LT10):
    outp = {}
    for mode in ('uncorrected', 'primary', 'both'):
        cal2, lab = correct_p(L['cal'], L['stat'], L['band'], mode, haircut)
        # unclassified pts: no correction (already handled: band is None)
        ask = L['ask']
        cc = None if cal2 is None or ask is None else min(cal2, float(ask))
        outp[mode] = dict(cal=cal2, cal_cap=cc, ask=ask, label=lab)
    return outp


# eligibility at p>=.80: use calibrated p = cal_use (Addendum). Also report cal_cap.
def elig_table(haircut):
    nights = sorted({L['night'] for L in leg_recs})
    rows = []
    for n in nights + ['POOLED']:
        legs = [L for L in leg_recs if n == 'POOLED' or L['night'] == n]
        modes = {L['ticker'] + '|' + L['side'] + '|' + L['night']: apply_modes(L, haircut) for L in legs}
        def n_elig(mode, field):
            return sum(1 for L in legs if (modes[L['ticker'] + '|' + L['side'] + '|' + L['night']][mode][field] or 0) >= 0.80)
        u_cal = n_elig('uncorrected', 'cal')
        p_cal = n_elig('primary', 'cal')
        b_cal = n_elig('both', 'cal')
        dropped = []
        added = []
        for L in legs:
            m = modes[L['ticker'] + '|' + L['side'] + '|' + L['night']]
            u = (m['uncorrected']['cal'] or 0) >= 0.80
            pr = (m['primary']['cal'] or 0) >= 0.80
            bo = (m['both']['cal'] or 0) >= 0.80
            if u and not pr:
                dropped.append(dict(ticker=L['ticker'], night=L['night'], cal=L['cal'], band=L['band'], stat=L['stat'], main=L['main']))
            if (not u) and bo:
                added.append(dict(ticker=L['ticker'], night=L['night'], cal=L['cal'], band=L['band'], stat=L['stat'], main=L['main'],
                                  cal_both=m['both']['cal']))
        rows.append(dict(
            night=n, n_legs=len(legs),
            n_eligible_uncorrected_cal=u_cal,
            n_eligible_primary_cal=p_cal,
            n_eligible_both_cal=b_cal,
            n_dropped_by_haircut=len(dropped),
            n_added_by_bothways=len(added),
            n_eligible_uncorrected_cal_cap=n_elig('uncorrected', 'cal_cap'),
            n_eligible_primary_cal_cap=n_elig('primary', 'cal_cap'),
            n_eligible_both_cal_cap=n_elig('both', 'cal_cap'),
            dropped_tickers=[x['ticker'] for x in dropped],
            added_tickers=[x['ticker'] for x in added],
            dropped=dropped, added=added,
        ))
    return rows

elig_266 = elig_table(GAP_PTS_MAIN_LT10)
elig_250 = elig_table(GAP_PTS_MAIN_LT10_SENS)


def ticket_misses(haircut):
    """E[misses] and EV/$1 at the same fill, same legs, three p's."""
    recs = []
    for d, rec in dec_tickets:
        legs = rec.get('legs') or []
        # map each placed leg to unique record
        items = []
        for L in legs:
            key = (d['night'], L.get('ticker'), (L.get('side') or 'yes').lower())
            # find in leg_recs
            found = None
            for U in leg_recs:
                if (U['night'], U['ticker'], U['side']) == key:
                    found = U
                    break
            if found is None:
                # synthesize
                st = stat_of(L.get('ticker'))
                found = dict(night=d['night'], ticker=L.get('ticker'), side=(L.get('side') or 'yes').lower(),
                             stat=st, cal=L.get('cal_use'), ask=L.get('live_ask'), band=None, main=None)
            items.append(found)
        def sums(mode):
            em_cc = em_ask = em_cal = 0.0
            prod_cc = prod_ask = 1.0
            n = 0
            for U in items:
                m = apply_modes(U, haircut)[mode]
                n += 1
                if m['cal_cap'] is not None:
                    em_cc += 1 - m['cal_cap']
                    prod_cc *= m['cal_cap']
                if m['ask'] is not None:
                    em_ask += 1 - m['ask']
                    prod_ask *= m['ask']
                if m['cal'] is not None:
                    em_cal += 1 - m['cal']
            fill = d['fill']
            ev_cc = (prod_cc * fill) if fill else None  # EV per $1 at independent cal_cap vs actual fill (pay=fill)
            ev_ask = (prod_ask * fill) if fill else None
            return dict(n=n, E_miss_cal_cap=em_cc, E_miss_ask=em_ask, E_miss_cal=em_cal,
                        P_ind_cal_cap=prod_cc, P_ind_ask=prod_ask,
                        EV_per1_ind_cal_cap_at_fill=ev_cc, EV_per1_ind_ask_at_fill=ev_ask)
        recs.append(dict(
            night=d['night'], key=d['key'], fill=d['fill'], F=d['F'], n=len(items),
            uncorrected=sums('uncorrected'), primary=sums('primary'), both=sums('both'),
        ))
    # aggregates per night + pooled
    def agg(subset, mode):
        em_cc = [r[mode]['E_miss_cal_cap'] for r in subset]
        ev = [r[mode]['EV_per1_ind_cal_cap_at_fill'] for r in subset]
        return dict(n_tickets=len(subset), mean_E_miss_cal_cap=mean(em_cc),
                    sum_E_miss_cal_cap=float(np.sum(em_cc)),
                    mean_EV_per1_ind_cal_cap=mean(ev))
    nights = sorted({r['night'] for r in recs})
    agg_rows = []
    for n in nights + ['POOLED']:
        sub = [r for r in recs if n == 'POOLED' or r['night'] == n]
        a_u, a_p, a_b = agg(sub, 'uncorrected'), agg(sub, 'primary'), agg(sub, 'both')
        agg_rows.append(dict(
            night=n, n_tickets=len(sub),
            uncorrected=a_u, primary=a_p, both=a_b,
            d_E_miss_primary_minus_unc=a_p['sum_E_miss_cal_cap'] - a_u['sum_E_miss_cal_cap'],
            d_E_miss_both_minus_unc=a_b['sum_E_miss_cal_cap'] - a_u['sum_E_miss_cal_cap'],
            d_mean_E_miss_primary=a_p['mean_E_miss_cal_cap'] - a_u['mean_E_miss_cal_cap'],
            d_mean_E_miss_both=a_b['mean_E_miss_cal_cap'] - a_u['mean_E_miss_cal_cap'],
        ))
    return recs, agg_rows

tix_266, agg_266 = ticket_misses(GAP_PTS_MAIN_LT10)
tix_250, agg_250 = ticket_misses(GAP_PTS_MAIN_LT10_SENS)


# V-239b shared-leg fraction on actual ladders
def shared_core(haircut):
    nights = {}
    for d, rec in dec_tickets:
        nights.setdefault(d['night'], []).append((d, rec))
    outc = []
    for n, tix in nights.items():
        def frac_and_set(tickets_legs):
            # tickets_legs: list of list of ticker keys
            nt = len(tickets_legs)
            if nt == 0:
                return dict(n_tickets=0, max_frac=None, at_ge50=[], n_empty=0)
            cnt = collections.Counter()
            for legs in tickets_legs:
                for t in set(legs):
                    cnt[t] += 1
            fr = {t: c / nt for t, c in cnt.items()}
            mx = max(fr.values()) if fr else 0.0
            ge = sorted([(t, fr[t]) for t in fr if fr[t] >= 0.5], key=lambda x: -x[1])
            return dict(n_tickets=nt, max_frac=mx, n_legs_used=len(fr),
                        at_ge50=[{'ticker': t, 'frac': f} for t, f in ge],
                        n_at_ge50=len(ge))
        before = []
        after = []
        n_empty = 0
        n_dropped_legs = 0
        for d, rec in tix:
            keys = []
            keep = []
            for L in rec.get('legs') or []:
                t = L.get('ticker')
                side = (L.get('side') or 'yes').lower()
                found = None
                for U in leg_recs:
                    if U['night'] == d['night'] and U['ticker'] == t and U['side'] == side:
                        found = U
                        break
                keys.append(t)
                if found is None:
                    keep.append(t)
                    continue
                m = apply_modes(found, haircut)
                # only drop legs the haircut pushed from eligible to ineligible
                u_ok = (m['uncorrected']['cal'] or 0) >= 0.80
                p_ok = (m['primary']['cal'] or 0) >= 0.80
                if u_ok and not p_ok:
                    n_dropped_legs += 1
                else:
                    keep.append(t)
            before.append(keys)
            if keep:
                after.append(keep)
            else:
                n_empty += 1
        b = frac_and_set(before)
        a = frac_and_set(after)
        set_b = {x['ticker'] for x in b['at_ge50']}
        set_a = {x['ticker'] for x in a['at_ge50']}
        dmax = None if b['max_frac'] is None or a['max_frac'] is None else abs(a['max_frac'] - b['max_frac'])
        changed = (set_b != set_a) or (dmax is not None and dmax >= 0.05)
        outc.append(dict(
            night=n, n_tickets=len(tix), n_empty_after_drop=n_empty,
            n_leg_slots_dropped=n_dropped_legs,
            before=b, after_primary_drop=a,
            ge50_set_changed=set_b != set_a,
            max_frac_abs_change=dmax,
            core_changes=changed,
        ))
    return outc

v239b = shared_core(GAP_PTS_MAIN_LT10)

# games
games = set()
for d, rec in dec_tickets:
    for L in rec.get('legs') or []:
        if L.get('game'):
            games.add((d['night'], L['game']))
        else:
            t = L.get('ticker') or ''
            p = str(t).split('-')
            if len(p) > 1:
                games.add((d['night'], p[1]))

nights_present = sorted({d['night'] for d, _ in dec_tickets})
out['idea239'] = dict(
    provisional=True,
    until="Model Researcher's IDEA-239 forward check (do raw .75-.80 legs in underconfident buckets hit >=.80?)",
    date_min=min(nights_present) if nights_present else None,
    date_max=max(nights_present) if nights_present else None,
    n_days=len(nights_present),
    n_games=len(games),
    n_tickets=len(dec_tickets),
    n_unique_legs=len(leg_recs),
    TOO_SHORT=len(nights_present) < 14,
    no_dec4=True,
    coverage=cov,
    haircut_primary_pp=0.0266,
    sensitivity_haircut_pp=0.0250,
    both_ways_gaps_pp=dict(pts_10_15=3.17, pts_15_20=6.11, reb=2.67, ast=3.94, threes=3.16, pts_20_25='unchanged_too_thin'),
    eligibility_cal_floor_080_haircut_266=elig_266,
    eligibility_cal_floor_080_haircut_250=[{k: v for k, v in r.items() if k not in ('dropped', 'added')} for r in elig_250],
    E_misses_same_tickets_haircut_266=agg_266,
    E_misses_same_tickets_haircut_250=agg_250,
    v239b_shared_core_50pct_cap=v239b,
    note='PRIMARY is the main<10 haircut only; BOTH-WAYS also adds back underconfidence and is labelled optimistic/provisional. E[misses] is sum(1-p) on the actual placed tickets at the same fill (same payout). Independent product EV/$1 at the actual fill is reported; this is not a typed-rho or SA rebuild. Unclassified points legs get no correction. All of this is provisional until MR\'s forward check.',
)
# fill n_games on 240 fills
out['idea240']['fills']['n_games'] = len({g for g in games})
out['idea240']['fills']['IDEA56'] = dict(
    date_min=out['idea240']['fills']['date_min'],
    date_max=out['idea240']['fills']['date_max'],
    n_days=out['idea240']['fills']['n_days'],
    n_games=out['idea240']['fills']['n_games'],
    TOO_SHORT=True,
)

outp = f'{SD}/exp184_partC_idea239_240_results.json'
with open(outp, 'w') as f:
    json.dump(out, f, indent=2, default=str)
print('wrote', outp, flush=True)
# compact print
print('IDEA-240 fills official', json.dumps(out['idea240']['fills']['official_paired'], default=str), flush=True)
print('IDEA-240 fills ticket-level', json.dumps(out['idea240']['fills']['ticket_level_on_usable_nights'], default=str), flush=True)
print('V-240a', json.dumps(out['idea240']['v240a'], default=str), flush=True)
print('historical', json.dumps(out['historical_1000x'], default=str), flush=True)
print('239 elig 2.66', json.dumps([{k: r[k] for k in r if k not in ('dropped','added','dropped_tickers','added_tickers')} for r in elig_266], default=str), flush=True)
print('239 Emiss', json.dumps(agg_266, default=str), flush=True)
print('V-239b', json.dumps(v239b, default=str), flush=True)
