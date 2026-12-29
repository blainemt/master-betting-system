"""Attach strictly pre-game schedule/context features and the leg's 'subject' side to the Kalshi legs table (scratch_p4_kalshi_legs.pkl).
Subject: props / team totals -> the team in the selection ticker (player's team); spread / ML -> the team in the selection ticker;
totals -> over.
sgn: props +1 if the leg backs the over (YES on N+), -1 if under; side +1 if the leg backs the HOME team, -1 away; totals / team totals +1 over, -1 under.
NCAAB unmapped legs get a fallback: unique final-total match on the ET date (totals only)."""
import re, collections, datetime, numpy as np, pandas as pd
import p4_sched
D = '/workspace/master-betting/research/matchup_features'
d = pd.read_pickle(f'{D}/scratch_p4_kalshi_legs.pkl')
F = p4_sched.FEATS
SN, SH, SC = p4_sched.nba(), p4_sched.nhl(), p4_sched.ncaab()
SN['gid'] = SN.gid.astype(str); SH['gid'] = SH.gid.astype(str); SC['gid'] = SC.gid.astype(str)

# ---- NCAAB fallback by final total
g = pd.read_parquet('/workspace/master-betting/data/cbb/games.parquet'); g = g[g.final == True].copy()
g['ed'] = pd.to_datetime(g.start_utc, utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d'); g['gid'] = g.game_id.astype(str); g['tot'] = g.home_score + g.away_score
byd = collections.defaultdict(list)
for r in g.itertuples(): byd[r.ed].append(r)
raw = {}
import json
for line in open('/workspace/master-betting/data/real_kalshi_combos.jsonl'):
    try: j = json.loads(line)
    except Exception: continue
    for l in j.get('legs') or []:
        if isinstance(l, dict) and 'market_ticker' in l and l.get('expiration_value') is not None: raw.setdefault(l['market_ticker'], l['expiration_value'])
fb = 0
for i, r in d[(d.league == 'ncaab') & d.gid.isna() & (d.kind == 'total')].iterrows():
    try: ev = float(raw.get(r.ticker))
    except Exception: continue
    c = [x for x in byd[r.et_date] if x.tot == ev]
    if len(c) == 1: d.at[i, 'gid'] = c[0].gid; fb += 1
print('ncaab total fallback mapped:', fb)

ALIAS = {'nba': {'GSW': 'GS', 'NOP': 'NO', 'NYK': 'NY', 'SAS': 'SA', 'UTA': 'UTAH', 'WAS': 'WSH'}, 'nhl': {'NJ': 'NJD', 'TB': 'TBL', 'SJ': 'SJS', 'LA': 'LAK'}, 'ncaab': {}}
home_of, away_of = {}, {}
for S in (SN, SH):
    for r in S[S.home == 1].itertuples(): home_of[r.gid] = r.team; away_of[r.gid] = r.opp
for r in SC[SC.side == 'home'].itertuples(): home_of['c' + r.gid] = r.team
for r in SC[SC.side == 'away'].itertuples(): away_of['c' + r.gid] = r.team
abbr = {}
for r in g.itertuples(): abbr[r.gid] = (str(r.away_abbr), str(r.home_abbr))

def subject(r):
    """returns ('home'|'away'|None, ...) the team the selection is about; for totals None"""
    if r.kind == 'total' or not isinstance(r.gid, str): return None
    sel = r.sel
    m = re.match(r'([A-Z]+)', sel)
    if not m: return None
    tok = m.group(1)
    key = ('c' + r.gid) if r.league == 'ncaab' else r.gid
    h, a = home_of.get(key), away_of.get(key)
    if r.league == 'ncaab':
        ab = abbr.get(r.gid)
        if not ab: return None
        a_ab, h_ab = ab
        # ticker selection begins with the team abbreviation as used in the game code
        if tok.startswith(h_ab) and not tok.startswith(a_ab): return 'home'
        if tok.startswith(a_ab) and not tok.startswith(h_ab): return 'away'
        # ambiguous prefix: use position in code
        if r.code.endswith(h_ab) and tok.startswith(h_ab): return 'home'
        return None
    al = ALIAS[r.league]
    cands = sorted({h, a} | {k for k, v in al.items() if v in (h, a)}, key=len, reverse=True)
    for c in cands:
        if tok.startswith(c): return 'home' if al.get(c, c) == h else 'away'
    return None
d['subject'] = [subject(r) for r in d.itertuples()]

def sgn(r):
    yes = 1.0 if r.side == 'yes' else -1.0
    if r.kind in ('total', 'team_total', 'prop'): return yes  # YES = over / N+
    if r.subject is None: return np.nan
    return yes * (1.0 if r.subject == 'home' else -1.0)
d['sgn'] = [sgn(r) for r in d.itertuples()]

# ---- features
def attach(dd, S, lg):
    h = S[S.home == 1][['gid'] + F].rename(columns={c: 'h_' + c for c in F})
    a = S[S.side == 'away'][['gid'] + F].rename(columns={c: 'a_' + c for c in F}) if lg == 'ncaab' else S[S.home == 0][['gid'] + F].rename(columns={c: 'a_' + c for c in F})
    return dd.merge(h, on='gid', how='left').merge(a, on='gid', how='left')
parts = []
for lg, S in (('nba', SN), ('nhl', SH), ('ncaab', SC)):
    parts.append(attach(d[d.league == lg].copy(), S, lg))
d = pd.concat(parts, ignore_index=True)
# own/opp for props & team totals: own = subject team
for c in F:
    d['o_' + c] = np.where(d.subject == 'home', d['h_' + c], np.where(d.subject == 'away', d['a_' + c], np.nan))
    d['p_' + c] = np.where(d.subject == 'home', d['a_' + c], np.where(d.subject == 'away', d['h_' + c], np.nan))
# altitude host flag for ncaab totals uses h_alt_home (host is one of the list, non-neutral)
d['pt_date'] = d.et_date  # ticker date (ET); schedule features are per team-game, date only used for splits
d['event_id'] = d.league + ':' + d.gid.astype(str)
d['p0'] = d.side_ask.clip(0.01, 0.99); d['lp'] = np.log(d.p0 / (1 - d.p0))
d.to_pickle(f'{D}/scratch_p4_kalshi_feat.pkl')
d['has_feat'] = d.h_rest.notna() & d.a_rest.notna()
print(d.groupby(['league', 'kind']).agg(n=('y', 'size'), games=('event_id', 'nunique'), feat=('has_feat', 'sum'), subj=('subject', lambda s: s.notna().sum()), sgn=('sgn', lambda s: s.notna().sum()), med_ask=('side_ask', 'median'), hit=('y', 'mean')).round(3).to_string())
print(d.pt_date.min(), d.pt_date.max())
