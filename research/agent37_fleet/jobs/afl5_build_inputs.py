#!/usr/bin/env python3
"""AFL-5 staging: safe exported research files only. Never opens protected DBs.
Strict cutoff: drop every row with game date >= 2026-12-27."""
import json, re, collections, hashlib, unicodedata, os
import numpy as np, pandas as pd

ROOT = '/workspace/master-betting'
OUT = ROOT + '/research/agent37_fleet/jobs/afl5_inputs'
CUT = '2026-12-27'
MAXOK = '2026-12-26'
MON = {m: i + 1 for i, m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'])}
meta = {'cutoff_exclusive': CUT, 'sources': {}, 'notes': []}

def tdate(mt):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)', mt or '')
    if not m or m.group(2) not in MON: return None
    return f'20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}'

def norm(s):
    if s is None or (isinstance(s, float) and np.isnan(s)): return ''
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[^a-z ]', '', s)
    s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', s)
    return re.sub(r'\s+', ' ', s).strip()

def sport_of(series):
    s = series or ''
    if s.startswith('KXNBA'): return 'NBA'
    if s.startswith('KXNHL'): return 'NHL'
    if s.startswith('KXNFL'): return 'NFL'
    if s.startswith('KXNCAAMB'): return 'NCAAB'
    if s.startswith('KXNCAAF'): return 'NCAAF'
    if s.startswith('KXMLB'): return 'MLB'
    return 'OTHER'

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for ch in iter(lambda: f.read(1 << 20), b''): h.update(ch)
    return h.hexdigest()

# ---------------- real Kalshi combos ----------------
SRC = ROOT + '/data/real_kalshi_combos.jsonl'
rows = [json.loads(l) for l in open(SRC)]
meta['sources']['real_kalshi_combos'] = {'path': SRC, 'sha256': sha(SRC), 'rows': len(rows)}

place_leg = collections.defaultdict(dict)   # (combo, market) -> merged placement leg
glob_leg = {}                               # market -> merged placement leg
ticket_info = collections.defaultdict(dict)
for r in rows:
    if r.get('row_type'): continue
    t = r.get('market_ticker') or r.get('ticker')
    ti = ticket_info[t]
    for k in ('slate_date', 'tag', 'ticket', 'stake', 'all_in', 'pnl', 'paper', 'in_game', 'live_in_game',
              'live_ingame', 'placed_at', 'ts_pt', 'protected_picks', 'filled_allin_mult', 'fill_multiple_net',
              'posted_mult', 'target_multiple', 'ticket_won', 'won', 'result'):
        if r.get(k) is not None and k not in ti: ti[k] = r.get(k)
    legs = r.get('legs')
    if isinstance(legs, list):
        for l in legs:
            if not isinstance(l, dict): continue
            mt = l.get('market_ticker') or l.get('ticker')
            if not mt: continue
            d = place_leg[(t, mt)]
            for k, v in l.items():
                if v is not None and k not in d: d[k] = v
            g = glob_leg.setdefault(mt, {})
            for k, v in l.items():
                if v is not None and k not in g: g[k] = v

lg = [r for r in rows if r.get('row_type') == 'leg_grades']
seen = {}
for r in lg:
    t = r['ticker']
    if t not in seen or (r.get('graded_at') or '') >= (seen[t].get('graded_at') or ''):
        seen[t] = r

# legs_all enrichment
LA = ROOT + '/research/loss_autopsy/legs_all.jsonl'
la = [json.loads(l) for l in open(LA)]
meta['sources']['legs_all'] = {'path': LA, 'sha256': sha(LA), 'rows': len(la)}
la_map = {}
la_combo_ingame = collections.defaultdict(list)
for r in la:
    if str(r.get('slate_date') or '') >= CUT: continue
    la_map[(r['combo'], r['ticker'], (r.get('side') or '').lower())] = r
    la_combo_ingame[r['combo']].append(r.get('placed_in_game'))

def num(x):
    try:
        if x is None or x == '': return np.nan
        return float(x)
    except Exception:
        return np.nan

recs = []
dropped_future = 0
for t, r in seen.items():
    ti = ticket_info.get(t, {})
    for i, l in enumerate(r.get('legs') or []):
        mt = l.get('market_ticker')
        d = tdate(mt)
        if d is None or d >= CUT:
            dropped_future += 1
            continue
        series = l.get('series') or mt.split('-')[0]
        sport = sport_of(series)
        side = (l.get('side') or '').lower()
        parts = mt.split('-')
        game = parts[1] if len(parts) > 1 else None
        p = place_leg.get((t, mt), {})
        g = glob_leg.get(mt, {})
        ask = num(l.get('side_ask')); ask_src = 'leg_grades'
        if np.isnan(ask):
            for src, dd in (('placement_same_ticket', p), ('placement_other_ticket', g)):
                for k in ('side_ask', 'ask', 'ask_at_place', 'yes_ask_at_place', 'ask_at_build'):
                    v = num(dd.get(k))
                    if not np.isnan(v):
                        if k in ('yes_ask_at_place',) and side == 'no': continue
                        ask = v; ask_src = src + ':' + k; break
                if not np.isnan(ask): break
        la_r = la_map.get((t, mt, side), {})
        if np.isnan(ask) and la_r.get('ask') is not None:
            ask = num(la_r.get('ask')); ask_src = 'legs_all'
        # player / team parsing
        player = p.get('player') or g.get('player') or la_r.get('player')
        team = None; pcode = None; line = np.nan
        base = series.replace('PROT', '')
        is_prop = len(parts) >= 4
        if is_prop:
            pcode = parts[2]
            line = num(parts[3])
            m = re.match(r'^([A-Z]+)', pcode or '')
        else:
            if len(parts) >= 3:
                line = num(re.sub(r'^[A-Z]+', '', parts[2]))
        # team of leg
        if is_prop and pcode:
            team = p.get('team') or la_r.get('player_team')
        elif len(parts) >= 3:
            m = re.match(r'^([A-Z]+)', parts[2]); team = m.group(1) if m else None
        # in-game flags
        ing = la_r.get('placed_in_game')
        if ing is None:
            for k in ('in_game', 'is_live', 'live'):
                if p.get(k) is True: ing = True; break
        if ing is None and (ti.get('in_game') is True or ti.get('live_in_game') is True or ti.get('live_ingame') is True):
            ing = True
        inj = la_r.get('injury_at_entry') or p.get('injury_at_entry') or p.get('injury') or g.get('injury_at_entry')
        recs.append({
            'combo': t, 'tag': r.get('tag') or ti.get('tag'), 'leg_idx': i, 'market_ticker': mt, 'series': series,
            'base_series': base, 'prot': series.endswith('PROT'), 'sport': sport, 'side': side,
            'game': game, 'game_date': d, 'pcode': pcode, 'is_prop': is_prop, 'team': team, 'line': line,
            'player': player, 'player_id': la_r.get('player_id'),
            'ask': ask, 'ask_src': ask_src if not np.isnan(ask) else None,
            'model_p': num(l.get('model_p')) if l.get('model_p') is not None else num(p.get('model_p')),
            'cal_use': num(l.get('cal_use')) if l.get('cal_use') is not None else num(p.get('cal_use')),
            'outcome': l.get('outcome'), 'expiration_value': l.get('expiration_value'),
            'ticket_result': r.get('ticket_result'), 'ticket_won': r.get('ticket_won'),
            'ticket_n_legs': r.get('n_legs'), 'placed_in_game': ing,
            'injury_at_entry': inj if isinstance(inj, str) else None,
            'la_minutes': num(la_r.get('minutes')), 'la_dnp': la_r.get('dnp'), 'la_actual': num(la_r.get('actual')),
            'la_game_margin_abs': num(la_r.get('game_margin_abs')), 'la_team_margin': num(la_r.get('team_margin')),
            'la_l5_min': num(la_r.get('l5_min')), 'la_season_min': num(la_r.get('season_min')),
            'la_l10_reach': num(la_r.get('l10_reach')), 'la_starter': la_r.get('starter'),
            'la_lead_h': num(la_r.get('lead_h')), 'la_event_id': la_r.get('event_id'),
            'stake': num(ti.get('stake')), 'ticket_pnl': num(ti.get('pnl')), 'paper': ti.get('paper'),
            'slate_date_ticket': ti.get('slate_date'),
        })
T = pd.DataFrame(recs)
assert T.game_date.max() <= MAXOK, T.game_date.max()
meta['dropped_rows_dated_ge_2026_12_27_or_undated'] = dropped_future

# ticket placed_in_game: if any leg flagged in legs_all
def combo_ing(c):
    v = [x for x in la_combo_ingame.get(c, []) if x is not None]
    if not v: return None
    return any(bool(x) for x in v)
T['ticket_in_game'] = T.combo.map(combo_ing)
for c in T.columns:
    if T[c].dtype == object:
        T[c] = T[c].map(lambda v: None if v is None or (isinstance(v, float) and np.isnan(v)) else (v if isinstance(v, (bool,)) else str(v)))
        if c in ('la_dnp', 'la_starter', 'paper', 'ticket_won'):
            pass
T.to_parquet(OUT + '/ticket_legs.parquet', index=False)

# tickets table
tk = T.groupby('combo').agg(tag=('tag', 'first'), n_legs=('market_ticker', 'size'),
    n_hit=('outcome', lambda s: (s == 'hit').sum()), n_miss=('outcome', lambda s: (s == 'miss').sum()),
    n_void=('outcome', lambda s: (s == 'void').sum()), ticket_result=('ticket_result', 'first'),
    ticket_won=('ticket_won', 'first'), stake=('stake', 'first'), pnl=('ticket_pnl', 'first'),
    date_min=('game_date', 'min'), date_max=('game_date', 'max'), n_dates=('game_date', 'nunique'),
    sports=('sport', lambda s: ','.join(sorted(set(s)))), ticket_in_game=('ticket_in_game', 'first')).reset_index()
tk.to_parquet(OUT + '/tickets.parquet', index=False)

meta['ticket_legs'] = {'rows': len(T), 'tickets': int(T.combo.nunique()), 'max_date': T.game_date.max(),
    'min_date': T.game_date.min(), 'by_sport': T.sport.value_counts().to_dict(),
    'outcomes': T.outcome.value_counts().to_dict(), 'ask_missing': int(T.ask.isna().sum()),
    'by_date_dec': T[T.game_date >= '2026-12-01'].game_date.value_counts().sort_index().to_dict()}

# ---------------- NBA pregame rolling features ----------------
B = ROOT + '/research/freebuff_runs/fbq828_work/box_pg.parquet'
b = pd.read_parquet(B)
meta['sources']['box_pg'] = {'path': B, 'rows': len(b)}
b = b[b.date_et < CUT].copy()
b['pid'] = b.pid.astype(str)
b = b.sort_values(['pid', 'date_et'])
played = b[(b.played == True) | (b['min'].fillna(0) > 0)].copy() if 'played' in b else b.copy()
feat_rows = []
for pid, gp in b.groupby('pid'):
    gp = gp.sort_values('date_et')
    dates = gp.date_et.tolist()
    pl = gp[(gp['min'].fillna(0) > 0)]
    pdates = pd.to_datetime(pl.date_et).values
    mins = pl['min'].values.astype(float)
    starter = pl.starter.fillna(False).astype(float).values if 'starter' in pl else np.zeros(len(pl))
    stats = {k: pl[k].values.astype(float) for k in ('pts', 'reb', 'ast', 'tpm') if k in pl}
    stats['pra'] = stats['pts'] + stats['reb'] + stats['ast']
    nm = gp.name.dropna().iloc[-1] if gp.name.notna().any() else None
    team_last = gp.team.iloc[-1]
    # candidate target dates: each game date in box + later dates handled by lookup at join time
    for j, d in enumerate(dates):
        dd = np.datetime64(pd.Timestamp(d))
        k = np.searchsorted(pdates, dd, side='left')  # games strictly before d
        if k < 3: continue
        m10 = mins[max(0, k - 10):k]; m5 = mins[max(0, k - 5):k]; m3 = mins[max(0, k - 3):k]
        prev15 = mins[max(0, k - 15):max(0, k - 5)]
        row = {'pid': pid, 'date': d, 'team': gp.team.iloc[j], 'gid': gp.gid.iloc[j], 'name': nm,
               'n_prior': int(k), 'min_mean10': float(np.mean(m10)), 'min_sd10': float(np.std(m10)),
               'min_mean5': float(np.mean(m5)), 'min_last': float(mins[k - 1]),
               'min_trend': float(np.mean(m3) - (np.mean(prev15) if len(prev15) else np.mean(m10))),
               'min_min5': float(np.min(m5)), 'pct_low_min10': float(np.mean(m10 < 20)),
               'starter_rate10': float(np.mean(starter[max(0, k - 10):k])),
               'rest_days': float((pd.Timestamp(d) - pd.Timestamp(pl.date_et.iloc[k - 1])).days),
               # diagnostic postgame (same game) -- anatomy only
               'pg_min': float(gp['min'].iloc[j]) if pd.notna(gp['min'].iloc[j]) else np.nan,
               'pg_dnp': bool(gp['dnp'].iloc[j]) if 'dnp' in gp and pd.notna(gp['dnp'].iloc[j]) else None}
        for s, arr in stats.items():
            a10 = arr[max(0, k - 10):k]
            row[f'{s}_mean10'] = float(np.mean(a10)); row[f'{s}_sd10'] = float(np.std(a10))
            row[f'pg_{s}'] = float(gp[s].iloc[j]) if s in gp and pd.notna(gp[s].iloc[j]) else (float(gp.pts.iloc[j] + gp.reb.iloc[j] + gp.ast.iloc[j]) if s == 'pra' and pd.notna(gp.pts.iloc[j]) else np.nan)
        feat_rows.append(row)
NF = pd.DataFrame(feat_rows)
# team rest
BT = ROOT + '/research/freebuff_runs/fbq828_work/box_team.parquet'
bt = pd.read_parquet(BT)
bt = bt[bt.date_et < CUT]
NF = NF.merge(bt[['gid', 'team', 'rest_days_team', 'b2b_team', 'three_in_four_team', 'team_pace_prior10']], on=['gid', 'team'], how='left')
NF.to_parquet(OUT + '/nba_pregame_by_game.parquet', index=False)
# player name map
nm = b[b.name.notna()][['pid', 'name', 'team']].drop_duplicates()
nm['nname'] = nm.name.map(norm)
nm.to_parquet(OUT + '/nba_pid_names.parquet', index=False)
# also last-known state per player for dates after last box game (Dec 24-26): store full played history compact
H = b[['pid', 'date_et', 'team', 'min', 'pts', 'reb', 'ast', 'tpm', 'starter', 'dnp']].copy()
H.to_parquet(OUT + '/nba_box_history.parquet', index=False)
meta['nba_pregame'] = {'rows': len(NF), 'max_date': NF.date.max()}

# ---------------- NHL pregame rolling features ----------------
N = ROOT + '/research/freebuff_runs/fs_nhl_dataset.parquet'
n = pd.read_parquet(N, columns=['gid', 'pid', 'name', 'team', 'date', 'cur_toi', 'toi_prior', 'toi_prior3', 'toi_trend',
    'pp_toi_prior', 'pp_share_prior', 'shifts_prior', 'n_prior', 'rest', 'b2b', 'three_in_four', 'travel_km',
    'close_p_ml', 'close_tot', 'opp_backup', 'backup', 'point_rate60_prior', 'sog_rate60_prior', 'goal_rate60_prior',
    'assist_rate60_prior', 'y_goals', 'y_assists', 'y_points', 'y_sog', 'player_rest', 'pos_D'])
meta['sources']['fs_nhl_dataset'] = {'path': N, 'rows': len(n)}
n['date'] = n.date.astype(str).str[:10]
n = n[n.date < CUT].copy()
n['pid'] = n.pid.astype(str)
n = n.sort_values(['pid', 'date'])
n['toi_sd10'] = n.groupby('pid').cur_toi.transform(lambda s: s.shift(1).rolling(10, min_periods=3).std())
n['toi_min5'] = n.groupby('pid').cur_toi.transform(lambda s: s.shift(1).rolling(5, min_periods=2).min())
n['toi_mean5'] = n.groupby('pid').cur_toi.transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean())
n.to_parquet(OUT + '/nhl_pregame_by_game.parquet', index=False)
n[['pid', 'date', 'team', 'cur_toi', 'name', 'y_goals', 'y_assists', 'y_points', 'y_sog']].to_parquet(OUT + '/nhl_box_history.parquet', index=False)
meta['nhl_pregame'] = {'rows': len(n), 'max_date': n.date.max()}

# ---------------- closing spreads/totals (sportsbook, pregame) ----------------
sp = []
for sport in ('nba', 'nhl', 'nfl', 'ncaab', 'ncaaf'):
    d = ROOT + f'/data/odds_api_historical/event_odds/sport={sport}/kind=close'
    if not os.path.isdir(d): continue
    for f in os.listdir(d):
        if not f.endswith('.parquet'): continue
        x = pd.read_parquet(os.path.join(d, f), columns=['event_id', 'commence_time', 'home_team', 'away_team', 'bookmaker', 'market', 'outcome', 'point'])
        x = x[x.market.isin(['spreads', 'totals'])]
        if not len(x): continue
        x['sport'] = sport.upper()
        sp.append(x)
if sp:
    S = pd.concat(sp, ignore_index=True)
    S['commence_time'] = pd.to_datetime(S.commence_time, utc=True)
    S['date_et'] = (S.commence_time.dt.tz_convert('America/New_York')).dt.strftime('%Y-%m-%d')
    S = S[S.date_et < CUT]
    hs = S[(S.market == 'spreads') & (S.outcome == S.home_team)].groupby(['sport', 'event_id', 'date_et', 'home_team', 'away_team']).point.median().rename('home_spread')
    tt = S[(S.market == 'totals')].groupby(['sport', 'event_id']).point.median().rename('total_line')
    G = hs.reset_index().merge(tt.reset_index(), on=['sport', 'event_id'], how='left')
    G.to_parquet(OUT + '/close_spreads.parquet', index=False)
    meta['close_spreads'] = {'rows': len(G), 'by_sport': G.sport.value_counts().to_dict(), 'max_date': G.date_et.max(),
                             'min_date': G.date_et.min()}

# ---------------- historical legs for bust-model training ----------------
HL = ROOT + '/research/freebuff_runs/fs_parlay_legs.parquet'
h = pd.read_parquet(HL)
meta['sources']['fs_parlay_legs'] = {'path': HL, 'rows': len(h)}
h['date'] = h.date.astype(str).str[:10]
h = h[(h.date < CUT) & (h.ask >= 0.75) & h.hit.notna()].copy()
keep = ['sport', 'season', 'date', 'gid', 'entity', 'player_key', 'market', 'side', 'line', 'alt_dist', 'ask', 'fair', 'hit', 'price_source'] + [c for c in h.columns if c.startswith('f_')]
h = h[keep]
h.to_parquet(OUT + '/hist_highprob_legs.parquet', index=False)
meta['hist_highprob_legs'] = {'rows': len(h), 'by': h.groupby(['sport', 'price_source']).size().astype(int).to_dict().__repr__(), 'max_date': h.date.max()}

FW = ROOT + '/research/freebuff_runs/fs_parlay_forward_legs.parquet'
fw = pd.read_parquet(FW)
fw['date'] = fw.date.astype(str).str[:10]
fw = fw[(fw.date < CUT)].copy()
fw.to_parquet(OUT + '/forward_kalshi_legs.parquet', index=False)
meta['forward_kalshi_legs'] = {'rows': len(fw), 'by_sport': fw.sport.value_counts().to_dict(), 'max_date': fw.date.max()}

MR = ROOT + '/research/agent37_fleet/jobs/afl1_inputs/kalshi_mult_rows.parquet'
m = pd.read_parquet(MR)
m['slate_date'] = m.slate_date.astype(str)
m = m[m.slate_date <= MAXOK]
m.to_parquet(OUT + '/rfq_mult_rows.parquet', index=False)

json.dump(meta, open(OUT + '/inputs_meta.json', 'w'), indent=1, default=str)
print(json.dumps(meta, indent=1, default=str))
