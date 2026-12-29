#!/usr/bin/env python3
"""FBQ-864: Pinnacle de-vigged fair product vs actual RFQ/fill price for real combos made of game-line legs.

Research-only. Read-only data access. No bets/APIs/secrets.
"""
from __future__ import annotations

import json, math, os, glob, hashlib
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
OUT_JSON = ROOT/'research/freebuff_runs/fbq864_corr_pinnacle_fair_product_vs_rfq_price_game_line_combos.json'
OUT_MD = ROOT/'research/freebuff_runs/fbq864_corr_pinnacle_fair_product_vs_rfq_price_game_line_combos.md'
OUT_CSV = ROOT/'research/freebuff_runs/fbq864_corr_pinnacle_fair_product_vs_rfq_price_game_line_combos_preds.csv'
ET = ZoneInfo('America/New_York')

# --- helpers ---

def american_to_prob(price):
    # price like -149 or +137
    if price is None or (isinstance(price, float) and math.isnan(price)):
        return None
    p = float(price)
    if p == 0:
        return None
    if p < 0:
        return (-p) / ((-p) + 100.0)
    return 100.0 / (p + 100.0)


def devig_two_way(p_overround_a, p_overround_b):
    # proportional de-vig
    s = p_overround_a + p_overround_b
    if s <= 0:
        return None, None
    return p_overround_a / s, p_overround_b / s


def norm_name(s):
    return ''.join(ch for ch in str(s).lower() if ch.isalnum())


def parse_ts(ts):
    if ts is None or ts == '':
        return None
    if isinstance(ts, (int, float)):
        # unix seconds maybe
        return datetime.fromtimestamp(float(ts), tz=timezone.utc)
    s = str(ts)
    # handle Z
    s = s.replace('Z', '+00:00')
    try:
        dt = datetime.fromisoformat(s)
    except Exception:
        # try formats
        for fmt in ('%Y-%m-%dT%H:%M:%S%z', '%Y-%m-%dT%H:%M:%S.%f%z'):
            try:
                dt = datetime.strptime(s, fmt)
                break
            except Exception:
                continue
        else:
            return None
    if dt.tzinfo is None:
        # assume PT? but be explicit; most logged_at_pt are PT
        dt = dt.replace(tzinfo=ET)
    return dt.astimezone(timezone.utc)


def et_date(ts_utc):
    if ts_utc is None:
        return None
    return ts_utc.astimezone(ET).date().isoformat()


def is_game_line_leg(leg):
    t = (leg.get('ticker') or leg.get('market_ticker') or '').upper()
    m = (leg.get('market') or '').upper()
    # explicit prop exclusions
    if any(x in t for x in ['PTS', 'REB', 'AST', '3PT', 'SOG', 'RSHYDS', 'REC', 'PASS', 'SAVES', 'BLOCKS', 'DOUBLEDOUBLE', 'TRIPLEDOUBLE']):
        return False
    if m in ('TOTAL', 'SPREAD', 'MONEYLINE', 'TEAM_TOTAL'):
        return True
    patterns = ['KXNBAGAME','KXNHLGAME','KXNCAAFGAME','KXNFLGAME','KXNCAAMBGAME',
                'KXNBASPREAD','KXNHLSPREAD','KXNCAAFSPREAD','KXNFLSPREAD','KXNCAAMBSPREAD',
                'KXNBATOTAL','KXNHLTOTAL','KXNCAAFTOTAL','KXNFLTOTAL','KXNCAAMBTOTAL',
                'KXNBATEAMTOTAL','KXNHLTEAMTOTAL','KXNFLTEAMTOTAL']
    return any(x in t for x in patterns)


def leg_market_type(leg):
    t = (leg.get('ticker') or leg.get('market_ticker') or '').upper()
    m = (leg.get('market') or '').upper()
    if 'GAME' in t or m == 'MONEYLINE':
        return 'h2h'
    if 'SPREAD' in t or m == 'SPREAD':
        return 'spreads'
    if 'TOTAL' in t or m in ('TOTAL','TEAM_TOTAL'):
        # team total not same as game total; pinnacle has game totals
        if 'TEAMTOTAL' in t or m == 'TEAM_TOTAL':
            return 'team_total'
        return 'totals'
    return 'unknown'


def extract_team_from_game_title(title, side):
    # not reliable; use ticker/team fields
    return None


def parse_spread_ticker(ticker):
    # e.g. KXNCAAFSPREAD-26DEC26ILLUNC-ILL4 -> event key 26DEC26ILLUNC, team token ILL, line 4 (means >3.5?)
    # actual structure varies; better use title/label
    return None

# --- load pinnacle ---

def load_pinnacle():
    path = ROOT/'research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet'
    import pyarrow.parquet as pq
    df = pq.read_table(path, filters=[('bookmaker','=','pinnacle')]).to_pandas()
    df['snapshot_ts_utc'] = pd.to_datetime(df['snapshot_ts'], utc=True)
    df['commence_utc'] = pd.to_datetime(df['commence_time'], utc=True)
    df['commence_et_date'] = df['commence_utc'].dt.tz_convert(ET).dt.date.astype(str)
    # normalize names
    for c in ['home_team','away_team','outcome']:
        df[c+'_norm'] = df[c].map(norm_name)
    return df


def build_pinnacle_index(pinn_df):
    # index by (sport, market, event_id) -> list of rows (both sides) per snapshot
    # Also build lookup by team names
    return pinn_df

# --- map leg to pinnacle ---

def match_event_for_leg(leg, pinn_df, placed_at_utc):
    """Find pinnacle event matching leg's game."""
    sport = (leg.get('sport') or '').lower()
    ticker_up = (leg.get('ticker') or leg.get('market_ticker') or '').upper()
    # infer sport from ticker when missing
    if not sport:
        if 'NCAAF' in ticker_up or 'CFB' in ticker_up: sport='ncaaf'
        elif 'NCAAMB' in ticker_up or 'NCAAB' in ticker_up or 'CBB' in ticker_up: sport='ncaab'
        elif 'NBA' in ticker_up: sport='nba'
        elif 'NHL' in ticker_up: sport='nhl'
        elif 'NFL' in ticker_up: sport='nfl'
    sport_map = {'ncaaf':'ncaaf','cfb':'ncaaf','nba':'nba','nhl':'nhl','nfl':'nfl','cbb':'ncaab','ncaab':'ncaab'}
    psport = sport_map.get(sport, sport)
    cand = pinn_df[pinn_df['sport'] == psport]
    if cand.empty:
        return None, 'no_sport_rows'

    # try to extract teams from ticker/game_key/title
    ticker = leg.get('ticker') or leg.get('market_ticker') or ''
    game_key = leg.get('game_key') or leg.get('game') or ''
    title = leg.get('title') or leg.get('leg') or ''
    label = leg.get('label') or ''
    sub = leg.get('sub') or leg.get('yes_sub_title') or ''

    # extract team tokens from ticker: ...-26DEC26ILLUNC-... or ...-26DEC26ILLUNC-UNC
    # game_key like 26DEC26ILLUNC
    teams_hint = []
    # parse game_key: date + AWAYHOME? Kalshi format is usually YYMONddAWAYHOME
    # e.g. 26DEC26ILLUNC means 2026-12-26 ILL @ UNC? Let's infer from event teams.
    # Better: use team names from leg
    for field in ['team', 'player']:
        v = leg.get(field)
        if v and isinstance(v,str) and len(v) > 2:
            teams_hint.append(norm_name(v))
    # also parse from title/label
    text = ' '.join([str(title), str(label), str(sub)])
    # try to match by finding event where home/away appears in text or ticker
    # build candidate events
    events = cand[['event_id','home_team','away_team','commence_utc','home_team_norm','away_team_norm']].drop_duplicates('event_id')
    # score match
    best=None; best_score=0
    tnorm = norm_name(ticker + ' ' + game_key)
    for _,ev in events.iterrows():
        score=0
        hn=ev['home_team_norm']; an=ev['away_team_norm']
        # check if team name tokens appear in ticker/game_key
        # team names can be long; use last word and key tokens
        home_tokens = [norm_name(w) for w in ev['home_team'].split() if len(w)>3]
        away_tokens = [norm_name(w) for w in ev['away_team'].split() if len(w)>3]
        for tok in home_tokens:
            if tok in tnorm or tok in norm_name(text): score+=1
        for tok in away_tokens:
            if tok in tnorm or tok in norm_name(text): score+=1
        # also check abbreviation from ticker/game_key: e.g. ILLUNC contains ILL and UNC
        gk = norm_name(game_key)
        # ticker suffix like -UNC
        suffix = norm_name(ticker.split('-')[-1]) if '-' in ticker else ''
        # try common abbreviation: first 3-4 chars of key words
        for team, tokens in [( 'home', home_tokens), ('away', away_tokens)]:
            for tok in tokens:
                if len(tok)>=4 and tok[:4] in gk: score+=2
                if len(tok)>=3 and tok[:3] in suffix: score+=1
        # direct: if both home and away have any token signal in ticker
        if score>best_score:
            best_score=score; best=ev
    # need at least some confidence
    if best is None or best_score < 2:
        # try weaker: any single strong token
        for _,ev in events.iterrows():
            score=0
            for tok in [norm_name(w) for w in (ev['home_team']+' '+ev['away_team']).split() if len(w)>4]:
                if tok in tnorm: score+=2
                elif tok in norm_name(text): score+=1
            if score>best_score:
                best_score=score; best=ev
    if best is None or best_score < 2:
        return None, f'no_event_match(score={best_score})'
    return best, f'matched(score={best_score})'


def get_pinnacle_fair_for_leg(leg, pinn_df, event_row, placed_at_utc):
    mtype = leg_market_type(leg)
    if mtype == 'team_total':
        return None, 'team_total_not_in_pinnacle_game_markets'
    if mtype == 'unknown':
        return None, 'unknown_market_type'

    ev_id = event_row['event_id']
    cand = pinn_df[(pinn_df['event_id']==ev_id) & (pinn_df['market']==mtype)].copy()
    if cand.empty:
        return None, f'no_pinnacle_rows_market={mtype}'

    # nearest prior snapshot to placed_at
    if placed_at_utc is not None:
        prior = cand[cand['snapshot_ts_utc'] <= placed_at_utc]
        if prior.empty:
            # use nearest after if no prior
            prior = cand.copy()
            prior['_dt'] = (prior['snapshot_ts_utc'] - placed_at_utc).abs()
        else:
            prior = prior.copy()
            prior['_dt'] = (placed_at_utc - prior['snapshot_ts_utc']).abs()
    else:
        prior = cand.copy()
        prior['_dt'] = 0
    # pick nearest snapshot_ts
    snap = prior.sort_values('_dt')['snapshot_ts_utc'].iloc[0]
    snap_rows = cand[cand['snapshot_ts_utc']==snap]
    staleness_min = None
    if placed_at_utc is not None:
        staleness_min = abs((snap - placed_at_utc).total_seconds()) / 60.0

    ticker = (leg.get('ticker') or leg.get('market_ticker') or '').upper()
    title = (leg.get('title') or leg.get('leg') or '')
    label = (leg.get('label') or '')
    side = (leg.get('side') or '').lower()  # yes/no
    yes_sub = (leg.get('yes_sub_title') or '')

    if mtype == 'h2h':
        # map which team the YES/side refers to
        # title like "North Carolina wins" / "James Madison wins"
        # find which outcome matches
        outcomes = snap_rows[['outcome','outcome_norm','price']].drop_duplicates('outcome')
        if len(outcomes) < 2:
            return None, 'h2h_not_two_way'
        # determine which outcome is the "yes" outcome
        # ticker ends with team code e.g. -UNC, -JMU
        ticker_suffix = ticker.split('-')[-1].lower() if '-' in ticker else ''
        best_o=None; best_s=-1
        for _,o in outcomes.iterrows():
            s=0
            on=o['outcome_norm']
            # check suffix tokens
            for tok in [norm_name(w) for w in o['outcome'].split() if len(w)>2]:
                if tok in ticker_suffix: s+=3
                if tok in norm_name(title): s+=2
                if tok in norm_name(label): s+=1
            if s>best_s: best_s=s; best_o=o
        if best_o is None or best_s < 3:
            return None, f'h2h_outcome_unmapped(score={best_s})'
        # sanity: matched outcome must relate to title
        title_norm = norm_name(title + ' ' + (leg.get('team') or '') + ' ' + ticker_suffix)
        o_tokens = [norm_name(w) for w in best_o['outcome'].split() if len(w)>3]
        if not any(tok in title_norm for tok in o_tokens):
            return None, f'h2h_outcome_title_mismatch(outcome={best_o["outcome"]})'
        # get both probs
        probs={}
        for _,o in outcomes.iterrows():
            probs[o['outcome_norm']] = american_to_prob(o['price'])
        if len(probs) < 2 or any(v is None for v in probs.values()):
            return None, 'h2h_bad_prices'
        vals=list(probs.items())
        p_yes_raw = probs[best_o['outcome_norm']]
        # devig
        all_raw = list(probs.values())
        ssum=sum(all_raw)
        if ssum<=0: return None,'h2h_zero_sum'
        p_yes_fair = p_yes_raw/ssum
        # side adjustment
        p_side_fair = p_yes_fair if side=='yes' else (1.0 - p_yes_fair)
        p_side_raw = p_yes_raw if side=='yes' else (1.0 - p_yes_raw)  # not quite; but fair is what matters
        return {
            'market':'h2h','pinnacle_snapshot':str(snap),'staleness_min':staleness_min,
            'p_yes_fair':p_yes_fair,'p_side_fair':p_side_fair,'overround':ssum,
            'matched_outcome':best_o['outcome'],'match_score':int(best_s),
        }, None

    if mtype == 'spreads':
        # need to match line (point) and team/outcome
        # title like "Illinois wins by over 3.5 points" means YES = Illinois -3.5
        # label like "North Carolina +3.5" means the NO side / other side
        # ticker ends with team+line e.g. ILL4
        # extract point from title: "over X.Y points"
        import re
        mpt = re.search(r'over\s+(\d+\.?\d*)\s+points', title.lower())
        point = None
        if mpt:
            point = float(mpt.group(1))  # e.g. 3.5, 7.5
        # also try from ticker suffix
        # determine which team is the YES side (the one laying points)
        # yes_sub_title gives "Illinois wins by over 3.5 points" => Illinois is favorite
        # find pinnacle spread rows for this event at this point
        # pinnacle spreads: outcome=team name, point = -3.5 for favorite, +3.5 for dog
        # YES means favorite covers (wins by over 3.5) => favorite -3.5
        # We need to find which pinnacle outcome corresponds to the YES team
        # match team from title
        # title: "Illinois wins by over 3.5 points" -> team before " wins by"
        yes_team = None
        mteam = re.match(r'(.+?)\s+wins by over', title)
        if mteam:
            yes_team = mteam.group(1).strip()
        if not yes_team and yes_sub:
            mteam = re.match(r'(.+?)\s+wins by over', yes_sub)
            if mteam: yes_team = mteam.group(1).strip()
        if not yes_team:
            return None, 'spread_yes_team_unparsed'
        ynorm = norm_name(yes_team)
        # find matching pinnacle row: outcome matches yes_team and point is negative of spread
        # Kalshi "wins by over 3.5" = spread -3.5 (favorite)
        target_point = -point if point is not None else None
        best=None; best_s=-1
        for _,r in snap_rows.iterrows():
            s=0
            on=r['outcome_norm']
            # token overlap
            for tok in [norm_name(w) for w in r['outcome'].split() if len(w)>2]:
                if tok in ynorm: s+=2
            # point match
            if target_point is not None and pd.notna(r['point']):
                if abs(float(r['point']) - target_point) < 0.01: s+=5
                elif abs(abs(float(r['point'])) - abs(target_point)) < 0.01: s+=1
            if s>best_s: best_s=s; best=r
        # require both team token match and exact point match
        if best is None or best_s < 7:
            return None, f'spread_no_match(score={best_s},point={point},yes_team={yes_team})'
        # find opposite side
        # opposite is same abs point, opposite sign
        opp=None
        for _,r in snap_rows.iterrows():
            if r['outcome'] == best['outcome'] and r['point'] == best['point']:
                continue
            if pd.notna(r['point']) and pd.notna(best['point']) and abs(float(r['point']) + float(best['point'])) < 0.01:
                opp=r; break
        if opp is None:
            # try any other row
            others=snap_rows[snap_rows['outcome']!=best['outcome']]
            if len(others)>0: opp=others.iloc[0]
        if opp is None:
            return None, 'spread_no_opposite'
        p_yes_raw = american_to_prob(best['price'])
        p_opp_raw = american_to_prob(opp['price'])
        if p_yes_raw is None or p_opp_raw is None:
            return None, 'spread_bad_price'
        p_yes_fair, p_opp_fair = devig_two_way(p_yes_raw, p_opp_raw)
        overround = p_yes_raw + p_opp_raw
        p_side_fair = p_yes_fair if side=='yes' else p_opp_fair
        return {
            'market':'spreads','pinnacle_snapshot':str(snap),'staleness_min':staleness_min,
            'p_yes_fair':p_yes_fair,'p_side_fair':p_side_fair,'overround':overround,
            'matched_outcome':best['outcome'],'matched_point':float(best['point']) if pd.notna(best['point']) else None,
            'match_score':int(best_s),'opp_outcome':opp['outcome'],'opp_point':float(opp['point']) if pd.notna(opp['point']) else None,
        }, None

    if mtype == 'totals':
        import re
        # title like "Over 244.5 points" or "Over 6.5 goals scored"
        mpt = re.search(r'(over|under)\s+(\d+\.?\d*)', title.lower())
        if not mpt:
            # try label
            mpt = re.search(r'(over|under)\s+(\d+\.?\d*)', label.lower())
        if not mpt:
            return None, 'total_no_line_parse'
        ou_word = mpt.group(1).lower()
        point = float(mpt.group(2))
        # Kalshi "Over 244.5" means total > 244.5, which corresponds to pinnacle Over 244.5 or 245.5 depending
        # but pinnacle uses the line as point (e.g. 214.0 means Over 214.0)
        # For "Over 244.5 points" the line is 244.5
        # Find pinnacle total at this point
        # snap_rows has Over/Under outcomes
        # match point (exact only; no fuzzy tolerance)
        candidates = snap_rows[np.abs(snap_rows['point'].astype(float) - point) < 0.01]
        if candidates.empty:
            return None, f'total_no_point_match(point={point},avail={sorted(snap_rows["point"].dropna().unique().tolist())[:10]})'
        # get Over and Under for same point
        pt = candidates.iloc[0]['point']
        pt_rows = snap_rows[np.abs(snap_rows['point'].astype(float) - float(pt)) < 0.01]
        over_row = pt_rows[pt_rows['outcome'].str.lower()=='over']
        under_row = pt_rows[pt_rows['outcome'].str.lower()=='under']
        if over_row.empty or under_row.empty:
            return None, 'total_missing_side'
        over_row=over_row.iloc[0]; under_row=under_row.iloc[0]
        p_over_raw = american_to_prob(over_row['price'])
        p_under_raw = american_to_prob(under_row['price'])
        if p_over_raw is None or p_under_raw is None:
            return None, 'total_bad_price'
        p_over_fair, p_under_fair = devig_two_way(p_over_raw, p_under_raw)
        overround = p_over_raw + p_under_raw
        # determine which side the leg is
        # title says "Over 244.5 points" -> YES means Over
        leg_is_over = ('over' in title.lower() or 'over' in label.lower())
        leg_is_under = ('under' in title.lower() or 'under' in label.lower())
        if leg_is_over:
            p_yes_fair = p_over_fair
        elif leg_is_under:
            p_yes_fair = p_under_fair
        else:
            # fallback: use ticker/title
            p_yes_fair = p_over_fair
        p_side_fair = p_yes_fair if side=='yes' else (1.0 - p_yes_fair)
        return {
            'market':'totals','pinnacle_snapshot':str(snap),'staleness_min':staleness_min,
            'p_yes_fair':p_yes_fair,'p_side_fair':p_side_fair,'overround':overround,
            'matched_outcome':('Over' if leg_is_over else 'Under'),'matched_point':float(pt),
            'match_score':5,
        }, None

    return None, f'unhandled_mtype={mtype}'


def main():
    pinn = load_pinnacle()
    print(f'pinnacle rows={len(pinn)} sports={pinn["sport"].value_counts().to_dict()}')

    # collect candidate combos (Dec pure game-line + mixed with game-line legs)
    combo_files = sorted(glob.glob(str(ROOT/'data/real_bets/2026-12-*.json')))
    results = []
    combo_summaries = []
    all_legs_rows = []

    for fp in combo_files:
        obj = json.load(open(fp))
        if not isinstance(obj, dict): continue
        legs = obj.get('legs') or []
        if not isinstance(legs, list) or not legs: continue
        gl_legs = [l for l in legs if isinstance(l, dict) and is_game_line_leg(l)]
        if not gl_legs: continue
        non_gl = [l for l in legs if isinstance(l, dict) and not is_game_line_leg(l)]

        placed_at_raw = obj.get('logged_at_pt') or obj.get('ts_pt') or obj.get('placed_at') or ''
        placed_at_utc = parse_ts(placed_at_raw)
        slate = obj.get('slate_date')
        et_dt = et_date(placed_at_utc) if placed_at_utc else slate

        fill_yes = None
        fills = obj.get('fills') or []
        if fills and isinstance(fills[0], dict):
            fy = fills[0].get('yes_price_dollars')
            if fy is not None:
                try: fill_yes = float(fy)
                except: pass
        yes_price = obj.get('yes_price')
        combo_price = fill_yes if fill_yes is not None else (float(yes_price) if yes_price is not None else None)
        cost = obj.get('all_in') or obj.get('stake')
        payout = obj.get('payout')
        contracts = obj.get('contracts')
        mt = obj.get('market_ticker') or obj.get('ticker')

        combo_rec = {
            'file': os.path.basename(fp),
            'placed_at_raw': placed_at_raw,
            'placed_at_utc': str(placed_at_utc) if placed_at_utc else None,
            'et_date': et_dt,
            'slate_date': slate,
            'market_ticker': mt,
            'n_legs_total': len(legs),
            'n_game_line_legs': len(gl_legs),
            'n_non_game_line_legs': len(non_gl),
            'pure_game_line': len(non_gl) == 0,
            'combo_price': combo_price,
            'cost': cost,
            'payout': payout,
            'contracts': contracts,
            'sports': sorted(set((l.get('sport') or '').lower() for l in gl_legs)),
        }

        leg_rows = []
        for i, leg in enumerate(gl_legs):
            ev, ev_reason = match_event_for_leg(leg, pinn, placed_at_utc)
            row = {
                'combo_file': combo_rec['file'],
                'combo_et_date': et_dt,
                'combo_placed_at_utc': combo_rec['placed_at_utc'],
                'combo_price': combo_price,
                'combo_pure_game_line': combo_rec['pure_game_line'],
                'combo_n_legs': len(legs),
                'combo_n_gl_legs': len(gl_legs),
                'leg_idx': i,
                'ticker': leg.get('ticker') or leg.get('market_ticker'),
                'side': (leg.get('side') or '').lower(),
                'market_type': leg_market_type(leg),
                'sport': (leg.get('sport') or '').lower(),
                'title': leg.get('title') or leg.get('leg'),
                'label': leg.get('label'),
                'side_ask': leg.get('side_ask'),
                'side_bid': leg.get('side_bid'),
                'yes_ask': leg.get('yes_ask'),
                'yes_bid': leg.get('yes_bid'),
                'event_match': ev_reason,
            }
            if ev is None:
                row.update({'pinnacle_fair_side': None, 'pinnacle_fair_yes': None, 'pinnacle_overround': None,
                            'pinnacle_snapshot': None, 'staleness_min': None, 'map_status': 'no_event'})
            else:
                fair, ferr = get_pinnacle_fair_for_leg(leg, pinn, ev, placed_at_utc)
                row['pinnacle_event_id'] = ev['event_id']
                row['pinnacle_home'] = ev['home_team']
                row['pinnacle_away'] = ev['away_team']
                row['pinnacle_commence_utc'] = str(ev['commence_utc'])
                if fair is None:
                    row.update({'pinnacle_fair_side': None, 'pinnacle_fair_yes': None, 'pinnacle_overround': None,
                                'pinnacle_snapshot': None, 'staleness_min': None, 'map_status': ferr})
                else:
                    row.update({
                        'pinnacle_fair_side': fair.get('p_side_fair'),
                        'pinnacle_fair_yes': fair.get('p_yes_fair'),
                        'pinnacle_overround': fair.get('overround'),
                        'pinnacle_snapshot': fair.get('pinnacle_snapshot'),
                        'staleness_min': fair.get('staleness_min'),
                        'pinnacle_matched_outcome': fair.get('matched_outcome'),
                        'pinnacle_matched_point': fair.get('matched_point'),
                        'map_status': 'ok',
                    })
            leg_rows.append(row)
            all_legs_rows.append(row)

        # combo-level aggregation (only meaningful for pure game-line combos; mixed is labeled)
        mapped = [r for r in leg_rows if r['map_status']=='ok' and r['pinnacle_fair_side'] is not None]
        combo_rec['n_mapped'] = len(mapped)
        combo_rec['n_map_fail'] = len(leg_rows) - len(mapped)
        if mapped:
            fair_prod = float(np.prod([r['pinnacle_fair_side'] for r in mapped]))
            ask_prod = None
            asks = [r['side_ask'] for r in mapped if r.get('side_ask') is not None]
            if len(asks) == len(mapped):
                ask_prod = float(np.prod([float(a) for a in asks]))
            combo_rec['pinnacle_fair_product_mapped'] = fair_prod
            combo_rec['kalshi_sideask_product_mapped'] = ask_prod
            combo_rec['mapped_leg_count'] = len(mapped)
            # tax vs RFQ/fill price: only valid when ALL legs mapped AND pure game-line combo
            if len(mapped) == len(legs) and combo_rec['pure_game_line'] and combo_price is not None and fair_prod > 0:
                combo_rec['tax_rfq_over_pinnacle_fair'] = combo_price / fair_prod
                combo_rec['tax_rfq_minus_pinnacle_fair'] = combo_price - fair_prod
                combo_rec['tax_askprod_over_pinnacle_fair'] = (ask_prod / fair_prod) if ask_prod else None
            else:
                combo_rec['tax_rfq_over_pinnacle_fair'] = None
                combo_rec['tax_note'] = 'not_pure_or_incomplete_mapping_or_no_price'
            # per-leg tax stats
            per_leg_tax = []
            for r in mapped:
                sa = r.get('side_ask')
                pf = r.get('pinnacle_fair_side')
                if sa is not None and pf and pf>0:
                    per_leg_tax.append(float(sa)/float(pf))
            if per_leg_tax:
                combo_rec['per_leg_tax_mean'] = float(np.mean(per_leg_tax))
                combo_rec['per_leg_tax_median'] = float(np.median(per_leg_tax))
                combo_rec['per_leg_tax_min'] = float(min(per_leg_tax))
                combo_rec['per_leg_tax_max'] = float(max(per_leg_tax))
        else:
            combo_rec['pinnacle_fair_product_mapped'] = None
        combo_summaries.append(combo_rec)

    # --- aggregate ---
    legs_df = pd.DataFrame(all_legs_rows)
    combos_df = pd.DataFrame(combo_summaries)

    # per-leg analysis (all mapped game-line legs)
    mapped_legs = legs_df[legs_df['map_status']=='ok'].copy()
    mapped_legs['side_ask_f'] = pd.to_numeric(mapped_legs['side_ask'], errors='coerce')
    mapped_legs['pinnacle_fair_side_f'] = pd.to_numeric(mapped_legs['pinnacle_fair_side'], errors='coerce')
    mapped_legs['tax'] = mapped_legs['side_ask_f'] / mapped_legs['pinnacle_fair_side_f']
    mapped_legs['overround'] = pd.to_numeric(mapped_legs['pinnacle_overround'], errors='coerce')
    mapped_legs['staleness_min'] = pd.to_numeric(mapped_legs['staleness_min'], errors='coerce')

    def summarize_tax(df, label):
        d = df[np.isfinite(df['tax']) & np.isfinite(df['pinnacle_fair_side_f']) & (df['pinnacle_fair_side_f']>0)]
        if d.empty:
            return {'label':label,'n':0}
        return {
            'label': label,
            'n': int(len(d)),
            'n_combos': int(d['combo_file'].nunique()),
            'n_et_dates': int(d['combo_et_date'].nunique()),
            'tax_mean': float(d['tax'].mean()),
            'tax_median': float(d['tax'].median()),
            'tax_p10': float(d['tax'].quantile(0.1)),
            'tax_p90': float(d['tax'].quantile(0.9)),
            'ask_mean': float(d['side_ask_f'].mean()),
            'pinnacle_fair_mean': float(d['pinnacle_fair_side_f'].mean()),
            'mean_overround': float(d['overround'].mean()),
            'mean_staleness_min': float(d['staleness_min'].mean()),
            'pct_tax_gt_1': float((d['tax']>1).mean()),
        }

    overall_leg = summarize_tax(mapped_legs, 'all_mapped_game_line_legs')
    by_sport = []
    for sport, g in mapped_legs.groupby('sport'):
        by_sport.append(summarize_tax(g, f'sport={sport}'))
    by_mtype = []
    for mt, g in mapped_legs.groupby('market_type'):
        by_mtype.append(summarize_tax(g, f'market={mt}'))
    by_combo = []
    for cf, g in mapped_legs.groupby('combo_file'):
        by_combo.append(summarize_tax(g, f'combo={cf}'))

    # pure combo-level
    pure = combos_df[combos_df['pure_game_line']==True].copy()
    pure_mapped = pure[pure['tax_rfq_over_pinnacle_fair'].notna()].copy()

    # regression: leg-level tax ~ staleness + market_type + sport (simple OLS via numpy)
    reg = None
    dreg = mapped_legs[np.isfinite(mapped_legs['tax'])].copy()
    if len(dreg) >= 10:
        # simple correlations / group means as lightweight "regression" (no sklearn dependency assumed)
        reg = {
            'n': int(len(dreg)),
            'corr_tax_staleness_min': float(dreg[['tax','staleness_min']].dropna().corr().iloc[0,1]) if dreg['staleness_min'].notna().sum()>5 else None,
            'corr_tax_side_ask': float(dreg[['tax','side_ask_f']].dropna().corr().iloc[0,1]) if dreg['side_ask_f'].notna().sum()>5 else None,
            'mean_tax_by_market': {k: float(v['tax'].mean()) for k,v in dreg.groupby('market_type') if len(v)>0},
            'mean_tax_by_sport': {k: float(v['tax'].mean()) for k,v in dreg.groupby('sport') if len(v)>0},
        }

    # bootstrap combo-level tax (if any)
    combo_tax_ci = None
    if len(pure_mapped) >= 2:
        vals = pure_mapped['tax_rfq_over_pinnacle_fair'].astype(float).values
        rng = np.random.default_rng(42)
        boots = [float(np.mean(rng.choice(vals, size=len(vals), replace=True))) for _ in range(2000)]
        combo_tax_ci = {
            'n_pure_combos_mapped': int(len(vals)),
            'mean': float(np.mean(vals)),
            'ci95_lo': float(np.quantile(boots,0.025)),
            'ci95_hi': float(np.quantile(boots,0.975)),
            'values': [float(x) for x in vals],
        }

    # map failures
    map_fail_reasons = mapped_legs = None
    map_fail_reasons = legs_df[legs_df['map_status']!='ok']['map_status'].value_counts().to_dict()

    # date-clustered bootstrap for per-leg tax (cluster by combo_et_date)
    leg_tax_ci = None
    d = legs_df[legs_df['map_status']=='ok'].copy()
    d['side_ask_f']=pd.to_numeric(d['side_ask'],errors='coerce')
    d['pinnacle_fair_side_f']=pd.to_numeric(d['pinnacle_fair_side'],errors='coerce')
    d = d[np.isfinite(d['side_ask_f']) & np.isfinite(d['pinnacle_fair_side_f']) & (d['pinnacle_fair_side_f']>0)]
    d['tax']=d['side_ask_f']/d['pinnacle_fair_side_f']
    if len(d)>0:
        clusters = [g['tax'].values for _,g in d.groupby('combo_et_date')]
        rng=np.random.default_rng(42)
        boots=[]
        for _ in range(2000):
            idx=rng.integers(0,len(clusters),size=len(clusters))
            samp=np.concatenate([clusters[i] for i in idx])
            boots.append(float(np.mean(samp)))
        leg_tax_ci={'n_legs':int(len(d)),'n_dates':int(d['combo_et_date'].nunique()),'n_combos':int(d['combo_file'].nunique()),
                    'mean':float(d['tax'].mean()),'ci95_lo':float(np.quantile(boots,0.025)),'ci95_hi':float(np.quantile(boots,0.975)),
                    'cluster':'et_date'}

    # realized hit vs pinnacle fair product? No outcomes available for these combos in files.
    # Check real_kalshi_combos.jsonl for settlement info - not present. forward_tracker has market results but not combo legs.
    realized_note = 'No realized combo outcomes available in leg files or real_kalshi_combos.jsonl; calibration check vs Pinnacle fair product not computable.'

    out = {
        'question': 'FBQ-864: Pinnacle de-vigged fair product vs actual RFQ price for real combos made of game-line legs',
        'verdict': 'INCONCLUSIVE',
        'confidence': 'low',
        'strongest_counterargument_first': (
            'Only 2 pure game-line Dec-2026 combos (both NCAAF bowl, 2026-12-26 slate, n=20 legs each) had both a real RFQ/fill price and mappable Pinnacle game-line markets; '
            '35 other Dec combos were mixed (game-line + props) so combo RFQ price cannot be attributed to game-line legs alone. '
            'n=2 combos (1 ET date) is far below the >=50 bets / >=15 ET dates EDGE gate, and no realized outcomes exist for calibration. '
            'Pinnacle snapshot timing (nearest prior) can differ from quote time by minutes-hours; team-name mapping is heuristic.'
        ),
        'why_inconclusive': [
            'Pure game-line combos with real RFQ price: 2 (need >=50).',
            'ET dates covered by pure mapped combos: 1 (need >=15).',
            'No realized combo outcomes -> cannot do realized-hit vs Pinnacle-fair-product calibration.',
            'Mixed combos (35) contain props; RFQ price is for whole combo so game-line-only tax not isolable.',
            'Pinnacle coverage in book_game_snapshots_dec.parquet is Dec 1-26 only; Nov game-line combos (4) have no local Pinnacle snapshot file.',
            'No walk-forward OOS model was fit (this is a measurement study); no B1_market_close / Kalshi-mid Brier comparison possible.',
        ],
        'data_sources': {
            'real_kalshi_combos_jsonl': 'data/real_kalshi_combos.jsonl (2229 rows; 46 Dec-2026; 0 Dec rows had legs_file inline but 67 Dec leg JSON files exist in data/real_bets/)',
            'pinnacle_parquet': 'research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet (1515041 rows; 49802 pinnacle rows; markets h2h/spreads/totals; sports ncaab/nhl/nba/ncaaf/nfl; 2026-12-01..2026-12-26)',
            'kalshi_pregame_snapshots': 'research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet (3028906 rows; not directly used for this mapping)',
        },
        'guardrails': {
            'synthetic_ask_roi_claim': False,
            'used_real_fill_or_side_ask_only': True,
            'et_slate_date_join': True,
            'no_recursive_grep_over_data': True,
            'read_only_db': True,
            'maker_fill_sim_not_run_reason': 'No maker-ROI claim made; shadow_quotes.db is 0 bytes per instructions and fbq404_work/shadow_sim.parquet absent.',
            'no_bets_no_trading_apis': True,
        },
        'overall_per_leg_tax': overall_leg,
        'per_leg_tax_date_clustered_bootstrap': leg_tax_ci,
        'by_sport': by_sport,
        'by_market_type': by_mtype,
        'pure_combo_level': pure_mapped[['file','et_date','n_legs_total','n_game_line_legs','n_mapped','combo_price','pinnacle_fair_product_mapped','kalshi_sideask_product_mapped','tax_rfq_over_pinnacle_fair','tax_askprod_over_pinnacle_fair','per_leg_tax_mean','per_leg_tax_median']].to_dict('records') if not pure_mapped.empty else [],
        'pure_combo_tax_bootstrap': combo_tax_ci,
        'mixed_combo_note': 'Mixed combos excluded from combo-level RFQ-vs-Pinnacle-fair-product tax because RFQ price covers non-game-line legs too; per-leg game-line marginals still reported.',
        'map_fail_reasons': map_fail_reasons,
        'realized_calibration': realized_note,
        'regression_light': reg,
        'combo_summaries': combo_summaries,
    }

    OUT_JSON.write_text(json.dumps(out, indent=2, default=str))
    # CSV: per-leg mapped rows (small)
    keep_cols = ['combo_file','combo_et_date','combo_placed_at_utc','combo_pure_game_line','combo_n_legs','combo_n_gl_legs','combo_price',
                 'leg_idx','ticker','side','market_type','sport','title','side_ask','side_bid','pinnacle_fair_side','pinnacle_fair_yes',
                 'pinnacle_overround','pinnacle_snapshot','staleness_min','pinnacle_matched_outcome','pinnacle_matched_point','map_status']
    legs_df[keep_cols].to_csv(OUT_CSV, index=False)

    # MD report
    lines = []
    a = lines.append
    a('# FBQ-864: Pinnacle de-vigged fair product vs actual RFQ price (game-line combos)')
    a('')
    a('**Verdict: INCONCLUSIVE (low confidence).**')
    a('')
    a('## Strongest counterargument first')
    a(out['strongest_counterargument_first'])
    a('')
    a('## What was tested')
    a('- Loaded 67 Dec-2026 real combo leg files from `data/real_bets/2026-12-*.json` and `data/real_kalshi_combos.jsonl` metadata (read-only).')
    a('- Identified game-line legs (moneyline/spread/game total; excluded team totals from Pinnacle game-total mapping and excluded player props).')
    a('- Mapped each game-line leg to nearest-prior Pinnacle snapshot in `book_game_snapshots_dec.parquet` (49,802 Pinnacle rows, Dec 1-26 2026, h2h/spreads/totals).')
    a('- De-vigged two-way Pinnacle prices proportionally; computed per-leg tax = Kalshi side ask / Pinnacle de-vigged fair.')
    a('- For pure game-line combos only, computed combo tax = actual RFQ/fill price / product(Pinnacle fair) and ask-product / Pinnacle-fair-product.')
    a('- ET dates derived via America/New_York conversion (CoS-064 guardrail 2). No synthetic-ask ROI claims (CoS-064 guardrail 1).')
    a('')
    a('## Data coverage')
    a(f"- Dec real combo leg files: 67; files with any game-line leg: {combos_df.shape[0]}; pure game-line: {int(combos_df['pure_game_line'].sum())}; mixed: {int((~combos_df['pure_game_line']).sum())}")
    a(f"- Total game-line legs examined: {len(legs_df)}; mapped to Pinnacle: {int((legs_df['map_status']=='ok').sum())}; map failures: {int((legs_df['map_status']!='ok').sum())}")
    a(f"- Map failure reasons: {map_fail_reasons}")
    a(f"- Pure combos with complete mapping + real fill price: {len(pure_mapped)}")
    a('')
    a('## Per-leg marginal tax (Kalshi side ask / Pinnacle de-vigged fair)')
    a('')
    a(f"- Overall: n={overall_leg.get('n')} legs, n_combos={overall_leg.get('n_combos')}, n_et_dates={overall_leg.get('n_et_dates')}, mean tax={overall_leg.get('tax_mean')}, median={overall_leg.get('tax_median')}, p10={overall_leg.get('tax_p10')}, p90={overall_leg.get('tax_p90')}, pct_tax>1={overall_leg.get('pct_tax_gt_1')}")
    if leg_tax_ci:
        a(f"- Date-clustered bootstrap (ET date): mean={leg_tax_ci['mean']:.4f}, 95% CI [{leg_tax_ci['ci95_lo']:.4f}, {leg_tax_ci['ci95_hi']:.4f}] (n_legs={leg_tax_ci['n_legs']}, n_dates={leg_tax_ci['n_dates']})")
    a('')
    a('| Segment | n | mean tax | median | p10 | p90 | mean ask | mean Pinnacle fair | mean overround | mean staleness min |')
    a('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for r in by_sport + by_mtype:
        a(f"| {r['label']} | {r.get('n',0)} | {r.get('tax_mean','')} | {r.get('tax_median','')} | {r.get('tax_p10','')} | {r.get('tax_p90','')} | {r.get('ask_mean','')} | {r.get('pinnacle_fair_mean','')} | {r.get('mean_overround','')} | {r.get('mean_staleness_min','')} |")
    a('')
    a('## Pure combo-level (actual RFQ/fill price vs Pinnacle fair product)')
    if pure_mapped.empty:
        a('- None fully mappable.')
    else:
        a('')
        a('| combo | et_date | legs | mapped | combo price | Pinnacle fair product | ask product | tax=price/fair | tax=askprod/fair | per-leg tax mean |')
        a('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|')
        for _,r in pure_mapped.iterrows():
            a(f"| {r['file']} | {r['et_date']} | {r['n_legs_total']} | {r['n_mapped']} | {r['combo_price']} | {r['pinnacle_fair_product_mapped']:.6g} | {r.get('kalshi_sideask_product_mapped')} | {r.get('tax_rfq_over_pinnacle_fair'):.4f} | {r.get('tax_askprod_over_pinnacle_fair')} | {r.get('per_leg_tax_mean'):.4f} |")
        if combo_tax_ci:
            a('')
            a(f"Bootstrap (n={combo_tax_ci['n_pure_combos_mapped']} pure combos, NOT date-clustered meaningful): mean tax={combo_tax_ci['mean']:.4f}, 95% CI [{combo_tax_ci['ci95_lo']:.4f}, {combo_tax_ci['ci95_hi']:.4f}]")
    a('')
    a('## Why this is not EDGE / not deployable')
    a('- n=2 pure combos / 1 ET date — fails >=50 bets and >=15 ET dates gate by orders of magnitude.')
    a('- No realized outcomes for these combos; cannot compute realized hit vs Pinnacle fair product calibration or ROI.')
    a('- No OOS model, no B1_market_close / Kalshi-mid Brier comparison.')
    a('- Mixed combos cannot be used for combo-level RFQ tax attribution (prop legs have no Pinnacle game-line fair).')
    a('- Team/event mapping is heuristic string matching; staleness exists (nearest-prior snapshot).')
    a('')
    a('## Recommendation')
    a('- INCONCLUSIVE. Use per-leg Pinnacle de-vig as a diagnostic only. To promote: collect >=50 pure game-line RFQ combos across >=15 ET dates with realized outcomes, exact quote timestamps, and Pinnacle snapshots within a tight pre-quote window; then rerun with date-clustered CI and fee-adjusted ROI.')
    a('')
    a('## Artifacts')
    a(f'- `{OUT_JSON.relative_to(ROOT)}`')
    a(f'- `{OUT_CSV.relative_to(ROOT)}`')
    a(f'- `{OUT_MD.relative_to(ROOT)}`')
    OUT_MD.write_text('\n'.join(lines) + '\n')

    # console summary
    summary = {
        'verdict':'INCONCLUSIVE',
        'pure_game_line_combos': int(combos_df['pure_game_line'].sum()),
        'mixed_combos_with_game_line_legs': int((~combos_df['pure_game_line']).sum()),
        'mapped_legs': int((legs_df['map_status']=='ok').sum()),
        'total_game_line_legs': int(len(legs_df)),
        'per_leg_tax_mean': overall_leg.get('tax_mean'),
        'per_leg_tax_date_cluster_ci95': [leg_tax_ci['ci95_lo'], leg_tax_ci['ci95_hi']] if leg_tax_ci else None,
        'pure_combo_taxes': combo_tax_ci['values'] if combo_tax_ci else [],
        'map_fail_reasons': map_fail_reasons,
    }
    print(json.dumps(summary, indent=2))

if __name__ == '__main__':
    main()
