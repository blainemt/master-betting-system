"""Conservative extractor: only explicitly dated, complete Markdown rows are usable."""
import datetime as dt,re
from zoneinfo import ZoneInfo
HEAD={'player','team','date','practice'}
TEAMS=set('ARI ATL BAL BUF CAR CHI CIN CLE DAL DEN DET GB HOU IND JAX KC LAC LAR LV MIA MIN NE NO NYG NYJ PHI PIT SEA SF TB TEN WAS'.split())
STATUS={'DNP','LP','FP','DNP-NI'}
def parse(markdown,received,hidden=False):
    out={'rows':[],'reason':None,'conflicts':0}
    try:
        t=dt.datetime.fromisoformat(received.replace('Z','+00:00'))
        if t.tzinfo is None: raise ValueError
    except (ValueError,TypeError,AttributeError):out['reason']='invalid_receipt';return out
    if hidden:out['reason']='hidden_flag';return out
    lines=(markdown or '').splitlines(); found=False; candidates=[]
    for i,line in enumerate(lines[:-1]):
        if not line.strip().startswith('|'):continue
        names=[x.strip().lower() for x in line.strip().strip('|').split('|')]
        if len(set(names))!=len(names) or not HEAD.issubset(names):continue
        if not re.fullmatch(r'[\s|:\-]+',lines[i+1]):continue
        found=True
        for row in lines[i+2:]:
            if not row.strip().startswith('|'):break
            cols=[x.strip() for x in row.strip().strip('|').split('|')]
            if len(cols)!=len(names):continue
            d=dict(zip(names,cols)); team=d['team'].upper();status=d['practice'].upper();player=d['player'].strip()
            if not re.fullmatch(r'[A-Za-z][A-Za-z .\'-]{2,60}',player) or team not in TEAMS or status not in STATUS:continue
            try: date=dt.date.fromisoformat(d['date'])
            except ValueError:continue
            if date>t.astimezone(ZoneInfo("America/Los_Angeles")).date():continue
            candidates.append({'player':player,'team':team,'date':date.isoformat(),'practice':status})
    # Conflicting statuses or same player-day on multiple teams are not disambiguated.
    grouped={}
    for row in candidates:grouped.setdefault((row['player'].casefold(),row['date']),set()).add((row['team'],row['practice']))
    for key,values in grouped.items():
        if len(values)!=1:out['conflicts']+=1;continue
        team,status=next(iter(values)); orig=next(x for x in candidates if (x['player'].casefold(),x['date'])==key)
        out['rows'].append(dict(orig,team=team,practice=status))
    out['reason']=None if out['rows'] else ('no_complete_rows' if found else 'no_coherent_dated_table')
    return out
