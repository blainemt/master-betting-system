"""Fixed two-day forecast eligibility; observed weather is never a fallback."""
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
import os,math
PT=ZoneInfo('America/Los_Angeles')
GROUPS={'WEATHER':['wind','temp','rain','wind_adot','wind_role','rain_role'],
        'WEATHER_ALTITUDE':['wind','temp','rain','wind_adot','wind_role','rain_role','grid_elevation']}
def enabled(group):
    if group not in GROUPS:raise ValueError(group)
    return os.getenv('MATCHUP_Q_'+group,'0').lower() in {'1','true','on','yes'}

def fixed_lead(valid_time,quote_at=None,indoor=False,kind='forecast_previous_day2'):
    if kind!='forecast_previous_day2' or indoor:return None
    valid=datetime.fromisoformat(valid_time.replace('Z','+00:00'))
    if valid.tzinfo is None:raise ValueError('timezone required')
    available=valid-timedelta(hours=48)
    if available.astimezone(PT).date()>=valid.astimezone(PT).date():raise AssertionError('not earlier PT date')
    if quote_at:
        quote=datetime.fromisoformat(quote_at.replace('Z','+00:00'))
        if quote.tzinfo is None:raise ValueError('quote timezone required')
        if quote<available:return None
    return available.isoformat()

def vector(wind,temp,rain,adot,role,elevation):
    if any(v is None or not math.isfinite(float(v)) for v in [wind,temp,rain,adot,role,elevation]):return None
    # API wind units are km/h; no arbitrary categorical weather haircut.
    return dict(wind=float(wind),temp=float(temp),rain=float(rain),wind_adot=float(wind)*float(adot),wind_role=float(wind)*float(role),rain_role=float(rain)*float(role),grid_elevation=float(elevation))
