"""Static NHL team geography/alignment (home-arena approximate coordinates, standard-time UTC offsets).
Coordinates are approximate arena locations (public knowledge, ~1 km precision); Arizona = MT (no DST; offsets
use standard time so relative shifts ignore DST except Arizona's, an accepted <=1 h error for ARI only)."""
import math
TEAM = {
 'ANA': (33.81, -117.88, -8, 'P'), 'ARI': (33.43, -111.93, -7, 'C'), 'UTA': (40.77, -111.90, -7, 'C'),
 'BOS': (42.37, -71.06, -5, 'A'), 'BUF': (42.88, -78.88, -5, 'A'), 'CGY': (51.04, -114.05, -7, 'P'),
 'CAR': (35.80, -78.72, -5, 'M'), 'CHI': (41.88, -87.67, -6, 'C'), 'COL': (39.75, -105.01, -7, 'C'),
 'CBJ': (39.97, -83.01, -5, 'M'), 'DAL': (32.79, -96.81, -6, 'C'), 'DET': (42.34, -83.06, -5, 'A'),
 'EDM': (53.55, -113.50, -7, 'P'), 'FLA': (26.16, -80.33, -5, 'A'), 'LAK': (34.04, -118.27, -8, 'P'),
 'MIN': (44.94, -93.10, -6, 'C'), 'MTL': (45.50, -73.57, -5, 'A'), 'NSH': (36.16, -86.78, -6, 'C'),
 'NJD': (40.73, -74.17, -5, 'M'), 'NYI': (40.72, -73.59, -5, 'M'), 'NYR': (40.75, -73.99, -5, 'M'),
 'OTT': (45.30, -75.93, -5, 'A'), 'PHI': (39.90, -75.17, -5, 'M'), 'PIT': (40.44, -79.99, -5, 'M'),
 'SJS': (37.33, -121.90, -8, 'P'), 'SEA': (47.62, -122.35, -8, 'P'), 'STL': (38.63, -90.20, -6, 'C'),
 'TBL': (27.94, -82.45, -5, 'A'), 'TOR': (43.64, -79.38, -5, 'A'), 'VAN': (49.28, -123.11, -8, 'P'),
 'VGK': (36.10, -115.18, -8, 'P'), 'WSH': (38.90, -77.02, -5, 'M'), 'WPG': (49.89, -97.14, -6, 'C'),
}

def km(a, b):
    la1, lo1 = map(math.radians, TEAM[a][:2]); la2, lo2 = map(math.radians, TEAM[b][:2])
    h = math.sin((la2-la1)/2)**2 + math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return 2*6371*math.asin(math.sqrt(h))

def tz(t): return TEAM[t][2]
def division(t): return TEAM.get(t, (0, 0, 0, None))[3]
