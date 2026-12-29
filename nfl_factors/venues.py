"""Stadium city prefixes (nflverse stadium_id[:3]) -> (lat, lon, IANA tz). Approximate stadium coordinates."""
from datetime import datetime
from zoneinfo import ZoneInfo
import math
V = {
 'ATL': (33.755, -84.401, 'America/New_York'), 'BAL': (39.278, -76.623, 'America/New_York'),
 'BUF': (42.774, -78.787, 'America/New_York'), 'CAR': (35.226, -80.853, 'America/New_York'),
 'CHI': (41.862, -87.617, 'America/Chicago'), 'CIN': (39.095, -84.516, 'America/New_York'),
 'CLE': (41.506, -81.700, 'America/New_York'), 'DAL': (32.748, -97.093, 'America/Chicago'),
 'DEN': (39.744, -105.020, 'America/Denver'), 'DET': (42.340, -83.046, 'America/Detroit'),
 'GNB': (44.501, -88.062, 'America/Chicago'), 'HOU': (29.685, -95.411, 'America/Chicago'),
 'IND': (39.760, -86.164, 'America/Indiana/Indianapolis'), 'JAX': (30.324, -81.637, 'America/New_York'),
 'KAN': (39.049, -94.484, 'America/Chicago'), 'LAX': (33.953, -118.339, 'America/Los_Angeles'),
 'VEG': (36.091, -115.184, 'America/Los_Angeles'), 'MIA': (25.958, -80.239, 'America/New_York'),
 'MIN': (44.974, -93.258, 'America/Chicago'), 'BOS': (42.091, -71.264, 'America/New_York'),
 'NOR': (29.951, -90.081, 'America/Chicago'), 'NYC': (40.814, -74.074, 'America/New_York'),
 'OAK': (37.752, -122.201, 'America/Los_Angeles'), 'PHI': (39.901, -75.168, 'America/New_York'),
 'PIT': (40.447, -80.016, 'America/New_York'), 'SDG': (32.783, -117.120, 'America/Los_Angeles'),
 'SEA': (47.595, -122.332, 'America/Los_Angeles'), 'SFO': (37.403, -121.970, 'America/Los_Angeles'),
 'STL': (38.633, -90.188, 'America/Chicago'), 'TAM': (27.976, -82.503, 'America/New_York'),
 'NAS': (36.166, -86.771, 'America/Chicago'), 'WAS': (38.908, -76.864, 'America/New_York'),
 'PHO': (33.528, -112.263, 'America/Phoenix'), 'LON': (51.556, -0.280, 'Europe/London'),
 'FRA': (50.069, 8.645, 'Europe/Berlin'), 'GER': (48.219, 11.625, 'Europe/Berlin'),
 'MUN': (48.219, 11.625, 'Europe/Berlin'), 'MEX': (19.303, -99.150, 'America/Mexico_City'),
 'MAD': (40.453, -3.688, 'Europe/Madrid'), 'MEL': (-37.820, 144.983, 'Australia/Melbourne'),
 'PAR': (48.924, 2.360, 'Europe/Paris'), 'RIO': (-22.912, -43.230, 'America/Sao_Paulo'),
 'SAO': (-23.545, -46.474, 'America/Sao_Paulo'),
}
def venue(stadium_id):
    sid = str(stadium_id or '')
    if sid == 'BUF01':
        return (43.641, -79.389, 'America/Toronto')
    return V.get(sid[:3])
def miles(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2-la1)/2)**2 + math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return 3958.8*2*math.asin(math.sqrt(h))
ET = ZoneInfo('America/New_York')
def kickoff_utc(gameday, gametime):
    t = gametime if isinstance(gametime, str) and ':' in gametime else '13:00'
    return datetime.fromisoformat(f'{gameday}T{t}').replace(tzinfo=ET)
def offset_hours(tz, when):
    return when.astimezone(ZoneInfo(tz)).utcoffset().total_seconds()/3600
def local_hour(tz, when):
    w = when.astimezone(ZoneInfo(tz)); return w.hour + w.minute/60
