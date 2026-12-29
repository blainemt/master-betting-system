"""Parse the public Dabble anytime-TD market omitted by the legacy parser."""
import re
from models.harness import norm_name


def parse_anytime(data):
    rows=[]
    for event in data.get('data',[]):
        if str(event.get('status','open')).lower() not in ['open','scheduled','not_started','prematch'] and event.get('actualStart'):continue
        prices={p['selectionId']:p for p in event.get('prices',[])}
        for market in event.get('markets',[]):
            if market.get('resultingType')!='anytime-touchdown' or market.get('status')!='open' or not market.get('isDisplayed',True) or market.get('isDfsAllowed') is False:continue
            row=None
            for selection in event.get('selections',[]):
                price=prices.get(selection['id'])
                if not price or price.get('marketId')!=market['id'] or selection.get('isScratched') or not selection.get('isDisplayed',True):continue
                m=re.fullmatch(r'(.+)\s+anytime-touchdown\s+([\d.]+)\s+(over|under)',selection.get('name',''),re.I)
                if not m or float(m[2])!=.5:continue
                if row is None:
                    row=dict(league='nfl',fixture_id=event['id'],game=event.get('name',''),start_utc=event.get('advertisedStart'),
                             player=m[1].strip(),key=norm_name(m[1]),stat='anytime_td',raw_type='anytime-touchdown',line=.5,
                             over=False,under=False,over_price=None,under_price=None,market_id=market['id'])
                side=m[3].lower();row[side]=True;row[side+'_price']=price.get('price')
            if row is not None:rows.append(row)
    return rows
