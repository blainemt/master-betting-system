"""The fixed registry's triggers. Missing verified predictors never become zero."""
import re


def trigger(t,e,q):
    f=e.get('features',{}); rule=t['rule']; family=t['family']; side=t['pick']; line=q['line']; sport=t['sport']
    if family == 'rest/travel':
        h,a=f.get('home_rest'),f.get('away_rest')
        if 'crosses' in rule:
            travel=f.get('away_timezone_east')
            if travel is None or a is None:return None,'verified previous-venue DST-aware travel unavailable'
            return ('home' if t['market']=='spread' else side) if travel>=2 and a<=2 else None,None
        if h is None or a is None:return None,'complete pregame schedule/rest unavailable'
        if '>=12' in rule: ok=(h>=12 and a<=8) or (a>=12 and h<=8)
        elif rule.startswith('home'):ok=(h<=5 and a>=6) if sport=='NFL' else h==1 and a>=2
        else:ok=(a<=5 and h>=6) if sport=='NFL' else a==1 and h>=2
        return ((('home' if h>=a else 'away') if t['market']=='spread' else side) if ok else None),None
    if family == 'early staleness':
        if 'pred_margin' not in f:return None,'prior-season team ratings unavailable'
        n=int(re.search(r'first (\d+)',rule)[1]); ok=max(f['home_count'],f['away_count'])<=n
        gap=f['pred_margin']+line if t['market']=='spread' else f['pred_total']-line
        cut=({'NBA':3,'NFL':2,'NHL':.5} if t['market']=='spread' else {'NBA':5,'NFL':4,'NHL':.5})[sport]
        return (('home' if gap>0 else 'away') if t['market']=='spread' else ('over' if gap>0 else 'under')) if ok and abs(gap)>=cut else None,None
    if family == 'NFL spread key':
        cut=float(re.search(r'= ([\d.]+)',rule)[1]); favorite='home' if line<0 else 'away'
        return (favorite if side=='favorite' else ('away' if favorite=='home' else 'home')) if abs(line)==cut else None,None
    if family in ('NFL total key','empty net threshold'):
        return (side if line==float(rule.split()[-1]) else None),None
    if family == 'favorite-longshot':
        from edge_lab.games import decimal
        price=q[side+'_price']
        if price is None:return None,'selected side actual price missing'
        lo,hi=map(float,re.search(r'\[([\d.]+),([\d.]+)',rule).groups()); d=decimal(price)
        return (side if lo<=d and (d<=hi if hi==10 else d<hi) else None),None
    if family == 'home dog/road favorite':return (side if line>0 else None),None
    if family == 'division rematch':return (side if f.get('division_second') else None),None
    if family == 'backup goalies':
        h,a=f.get('home_confirmed_backup'),f.get('away_confirmed_backup')
        if h is None or a is None:return None,'timestamped goalie confirmation, roster and prior primary unavailable'
        ok=(h and a) if rule=='both backups' else (h and not a) if rule.startswith('home') else (a and not h)
        return (('away' if h else 'home') if t['market']=='spread' else side) if ok else None,None
    if family == 'referee':
        rank=f.get('prior_referee_quartile')
        if rank is None:return None,'historical pregame crew assignment and prior residual rank unavailable'
        return (side if rank==(4 if 'top' in rule else 1) else None),None
    if family == 'pace mismatch':
        gap=f.get('prior_pace_z_difference')
        if gap is None:return None,'aligned prior-season regulation pace unavailable'
        return (side if abs(gap)>=float(rule.split()[-1]) else None),None
    if family == 'weather':
        if not f.get('pregame_weather_verified'):return None,'historical pregame weather timestamps unavailable'
        if not f.get('outdoors'):return None,None
        name='wind' if 'wind' in rule else 'temperature';value=f.get('pregame_'+name)
        if value is None:return None,'required pregame weather measurement unavailable'
        cut=float(re.search(r'(?:>=|<=)([\d.]+)',rule)[1]);ok=value>=cut if name=='wind' else value<=cut
        if 'dome-home' in rule:
            if 'away_dome_home' not in f:return None,'historical visiting home-stadium roof unavailable'
            ok=ok and f['away_dome_home']
        return (side if ok else None),None
    if family == 'line moves':
        opening=q.get('verified_open_line')
        if opening is None:return None,'same-source open/close chronology not independently verified'
        move=line-opening;lo,hi=((.5,1) if sport=='NHL' else (1,2)) if t['market']=='spread' else ((.5,1) if sport=='NHL' else (2,4))
        ok=abs(move)>=hi if rule.startswith('large') else lo<=abs(move)<hi
        if not ok:return None,None
        follow=('home' if move<0 else 'away') if t['market']=='spread' else ('over' if move>0 else 'under')
        return (follow if side.startswith('follow') else {'home':'away','away':'home','over':'under','under':'over'}[follow]),None
    if family == 'altitude second night':
        rest=f.get('away_rest')
        if rest is None:return None,'complete pregame schedule/rest unavailable'
        at_altitude=e['home'] in ('DEN','UTA','Denver Nuggets','Utah Jazz')
        return (side if rest==1 and at_altitude else None),None
    if family == 'east early tip':
        travel,hour=f.get('away_timezone_east'),f.get('venue_local_start_hour')
        if travel is None or hour is None:return None,'verified previous venue, timezone and local scheduled tip unavailable'
        return (side if travel>=2 and hour<15 else None),None
    if family in ('bench side','bench proxy'):
        half='h1' if t['market']=='h1_total' else 'h2';expected=f.get(half+'_bench_profile_expected')
        if expected is None:return None,'no overlap of bench orientation panel and accepted full-game lines'
        if family=='bench side' and not f.get(half+'_bench_orientation_verified'):return None,'verified decision-time bench mapping unavailable'
        return (side if (expected<=line-2 if side=='under' else expected>=line+2) else None),None
    if family == 'market anchored model':
        p=q.get('model_probability');market=q.get('market_probability')
        if p is None or market is None:return None,'model OOS predictions unavailable'
        cut=float(rule.split()[-1]);edge=p-market
        return ('home' if edge>=0 else 'away') if abs(edge)>=cut else None,None
    missing={'backup goalies':'timestamped goalie confirmation, roster and prior primary unavailable', 'referee':'historical pregame crew assignment unavailable', 'pace mismatch':'aligned prior-season regulation pace unavailable', 'weather':'historical pregame weather timestamps unavailable', 'line moves':'same-source open/close chronology not independently verified', 'altitude second night':'complete pregame schedule/rest unavailable', 'east early tip':'verified previous venue, timezone and local scheduled tip unavailable', 'bench side':'verified bench mapping, decision-time orientation and genuine half lines unavailable', 'bench proxy':'no overlap of bench orientation panel and accepted full-game lines'}
    return None,missing.get(family,'model OOS predictions unavailable')
