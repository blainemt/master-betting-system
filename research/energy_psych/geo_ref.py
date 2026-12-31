"""Geographic, timezone, altitude, and rivalry reference tables for all 6 sports."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, Optional, Set, Tuple

ROOT = Path(__file__).resolve().parents[2]
REF_DIR = ROOT / "data" / "ref"

# (lat, lon, utc_offset_std, altitude_ft)
# Standard winter UTC offsets: ET=-5, CT=-6, MT=-7, PT=-8
NBA_VENUES: Dict[str, Tuple[float, float, int, int]] = {
    "ATL": (33.7573, -84.3963, -5, 1050),
    "BOS": (42.3662, -71.0621, -5, 20),
    "BKN": (40.6826, -73.9754, -5, 55),
    "BRK": (40.6826, -73.9754, -5, 55),
    "CHA": (35.2251, -80.8392, -5, 751),
    "CHO": (35.2251, -80.8392, -5, 751),
    "CHI": (41.8807, -87.6742, -6, 597),
    "CLE": (41.4965, -81.6882, -5, 653),
    "DAL": (32.7905, -96.8103, -6, 430),
    "DEN": (39.7487, -105.0077, -7, 5280),
    "DET": (42.3410, -83.0550, -5, 600),
    "GS":  (37.7680, -122.3877, -8, 13),
    "GSW": (37.7680, -122.3877, -8, 13),
    "HOU": (29.7508, -95.3621, -6, 43),
    "IND": (39.7639, -86.1555, -5, 715),
    "LAC": (33.9445, -118.3426, -8, 131),
    "LAL": (34.0430, -118.2673, -8, 285),
    "MEM": (35.1382, -90.0505, -6, 260),
    "MIA": (25.7814, -80.1870, -5, 10),
    "MIL": (43.0451, -87.9174, -6, 617),
    "MIN": (44.9795, -93.2761, -6, 830),
    "NO":  (29.9490, -90.0821, -6, 3),
    "NOP": (29.9490, -90.0821, -6, 3),
    "NY":  (40.7505, -73.9934, -5, 33),
    "NYK": (40.7505, -73.9934, -5, 33),
    "OKC": (35.4634, -97.5151, -6, 1201),
    "ORL": (28.5392, -81.3839, -5, 82),
    "PHI": (39.9012, -75.1720, -5, 39),
    "PHX": (33.4457, -112.0712, -7, 1086),
    "PHO": (33.4457, -112.0712, -7, 1086),
    "POR": (45.5316, -122.6668, -8, 50),
    "SAC": (38.5802, -121.4997, -8, 30),
    "SA":  (29.4270, -98.4375, -6, 650),
    "SAS": (29.4270, -98.4375, -6, 650),
    "TOR": (43.6435, -79.3791, -5, 249),
    "UTA": (40.7683, -111.9011, -7, 4226),
    "UTAH": (40.7683, -111.9011, -7, 4226),
    "WAS": (38.8981, -77.0209, -5, 40),
    "WSH": (38.8981, -77.0209, -5, 40),
}

NHL_VENUES: Dict[str, Tuple[float, float, int, int]] = {
    "ANA": (33.8078, -117.8765, -8, 160),
    "ARI": (33.4255, -111.9325, -7, 1150),
    "BOS": (42.3662, -71.0621, -5, 20),
    "BUF": (42.8750, -78.8764, -5, 580),
    "CAR": (35.8033, -78.7220, -5, 400),
    "CBJ": (39.9693, -83.0061, -5, 760),
    "CGY": (51.0374, -114.0519, -7, 3438),
    "CHI": (41.8807, -87.6742, -6, 597),
    "COL": (39.7487, -105.0077, -7, 5280),
    "DAL": (32.7905, -96.8103, -6, 430),
    "DET": (42.3410, -83.0550, -5, 600),
    "EDM": (53.5469, -113.4979, -7, 2180),
    "FLA": (26.1584, -80.3256, -5, 10),
    "LA":  (34.0430, -118.2673, -8, 285),
    "LAK": (34.0430, -118.2673, -8, 285),
    "MIN": (44.9448, -93.1011, -6, 780),
    "MTL": (45.4961, -73.5693, -5, 118),
    "NJ":  (40.7336, -74.1711, -5, 40),
    "NJD": (40.7336, -74.1711, -5, 40),
    "NSH": (36.1591, -86.7785, -6, 450),
    "NYI": (40.7118, -73.7260, -5, 70),
    "NYR": (40.7505, -73.9934, -5, 33),
    "OTT": (45.2969, -75.9272, -5, 300),
    "PHI": (39.9012, -75.1720, -5, 39),
    "PIT": (40.4396, -79.9893, -5, 760),
    "SEA": (47.6221, -122.3540, -8, 120),
    "SJ":  (37.3328, -121.9012, -8, 85),
    "SJS": (37.3328, -121.9012, -8, 85),
    "STL": (38.6268, -90.2026, -6, 465),
    "TB":  (27.9427, -82.4518, -5, 15),
    "TBL": (27.9427, -82.4518, -5, 15),
    "TOR": (43.6435, -79.3791, -5, 249),
    "UTA": (40.7683, -111.9011, -7, 4226),
    "VAN": (49.2778, -123.1089, -8, 20),
    "VGK": (36.1029, -115.1784, -8, 2100),
    "WPG": (49.8928, -97.1436, -6, 760),
    "WSH": (38.8981, -77.0209, -5, 40),
    "WAS": (38.8981, -77.0209, -5, 40),
}

NFL_VENUES: Dict[str, Tuple[float, float, int, int]] = {
    "ARI": (33.5276, -112.2626, -7, 1086),
    "ATL": (33.7554, -84.4010, -5, 1050),
    "BAL": (39.2780, -76.6227, -5, 30),
    "BUF": (42.7738, -78.7870, -5, 620),
    "CAR": (35.2258, -80.8528, -5, 751),
    "CHI": (41.8623, -87.6167, -6, 597),
    "CIN": (39.0955, -84.5161, -5, 480),
    "CLE": (41.5061, -81.6995, -5, 580),
    "DAL": (32.7473, -97.0945, -6, 610),
    "DEN": (39.7439, -105.0201, -7, 5280),
    "DET": (42.3400, -83.0456, -5, 600),
    "GB":  (44.5013, -88.0622, -6, 640),
    "HOU": (29.6847, -95.4107, -6, 45),
    "IND": (39.7601, -86.1639, -5, 715),
    "JAX": (30.3239, -81.6373, -5, 20),
    "KC":  (39.0489, -94.4839, -6, 880),
    "LA":  (33.9535, -118.3390, -8, 130),
    "LAR": (33.9535, -118.3390, -8, 130),
    "LAC": (33.9535, -118.3390, -8, 130),
    "LV":  (36.0909, -115.1833, -8, 2100),
    "MIA": (25.9580, -80.2389, -5, 10),
    "MIN": (44.9736, -93.2575, -6, 830),
    "NE":  (42.0909, -71.2643, -5, 260),
    "NO":  (29.9511, -90.0812, -6, 3),
    "NYG": (40.8135, -74.0745, -5, 10),
    "NYJ": (40.8135, -74.0745, -5, 10),
    "PHI": (39.9008, -75.1675, -5, 35),
    "PIT": (40.4468, -80.0158, -5, 730),
    "SEA": (47.5952, -122.3316, -8, 20),
    "SF":  (37.4033, -121.9694, -8, 25),
    "TB":  (27.9759, -82.5033, -5, 35),
    "TEN": (36.1665, -86.7713, -6, 440),
    "WAS": (38.9076, -76.8645, -5, 170),
    "WSH": (38.9076, -76.8645, -5, 170),
}

MLB_VENUES: Dict[str, Tuple[float, float, int, int]] = {
    "ANA": (33.8003, -117.8827, -8, 160), "LAA": (33.8003, -117.8827, -8, 160),
    "ARI": (33.4455, -112.0667, -7, 1086), "AZ": (33.4455, -112.0667, -7, 1086),
    "ATL": (33.8907, -84.4677, -5, 1050),
    "BAL": (39.2840, -76.6217, -5, 30),
    "BOS": (42.3467, -71.0972, -5, 20),
    "CHA": (41.8299, -87.6338, -6, 595), "CHW": (41.8299, -87.6338, -6, 595), "CWS": (41.8299, -87.6338, -6, 595),
    "CHN": (41.9484, -87.6553, -6, 600), "CHC": (41.9484, -87.6553, -6, 600),
    "CIN": (39.0974, -84.5071, -5, 490),
    "CLE": (41.4962, -81.6852, -5, 650),
    "COL": (39.7559, -104.9942, -7, 5200),
    "DET": (42.3390, -83.0485, -5, 600),
    "HOU": (29.7573, -95.3555, -6, 45),
    "KCA": (39.0517, -94.4803, -6, 880), "KC": (39.0517, -94.4803, -6, 880),
    "LAN": (34.0739, -118.2400, -8, 515), "LAD": (34.0739, -118.2400, -8, 515),
    "MIA": (25.7781, -80.2197, -5, 10), "FLO": (25.7781, -80.2197, -5, 10),
    "MIL": (43.0280, -87.9712, -6, 635),
    "MIN": (44.9817, -93.2776, -6, 830),
    "NYA": (40.8296, -73.9262, -5, 55), "NYY": (40.8296, -73.9262, -5, 55),
    "NYN": (40.7571, -73.8458, -5, 15), "NYM": (40.7571, -73.8458, -5, 15),
    "OAK": (37.7516, -122.2005, -8, 10), "ATH": (38.5802, -121.5136, -8, 30),
    "PHI": (39.9061, -75.1665, -5, 25),
    "PIT": (40.4469, -80.0057, -5, 730),
    "SDN": (32.7076, -117.1570, -8, 15), "SD": (32.7076, -117.1570, -8, 15),
    "SEA": (47.5914, -122.3325, -8, 15),
    "SFN": (37.7786, -122.3893, -8, 10), "SF": (37.7786, -122.3893, -8, 10),
    "SLN": (38.6226, -90.1928, -6, 465), "STL": (38.6226, -90.1928, -6, 465),
    "TBA": (27.7682, -82.6534, -5, 40), "TB": (27.7682, -82.6534, -5, 40),
    "TEX": (32.7473, -97.0842, -6, 550),
    "TOR": (43.6414, -79.3894, -5, 250),
    "WAS": (38.8730, -77.0074, -5, 25), "WSH": (38.8730, -77.0074, -5, 25),
}

# High-altitude college venues (> 3500 ft)
COLLEGE_ALTITUDE_TEAMS: Set[str] = {
    "AFA", "AIR FORCE", "BYU", "COLO", "COLORADO", "CSU", "COLORADO STATE",
    "DEN", "DENVER", "UNM", "NEW MEXICO", "NMSU", "UTAH", "USU", "UTAH STATE",
    "UVU", "WEBER", "WYO", "WYOMING", "UTEP", "NAU", "MONT", "MTST", "ISU",
    "UNC", "SUU", "BOISE", "BSU", "NEV", "UNR",
}

SPORT_VENUES = {
    "NBA": NBA_VENUES,
    "NHL": NHL_VENUES,
    "NFL": NFL_VENUES,
    "MLB": MLB_VENUES,
}


def haversine_miles(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 3958.7613
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def travel_metrics(
    sport: str, prev_venue_team: Optional[str], curr_venue_team: Optional[str]
) -> Tuple[float, int, int, int]:
    """Return (travel_miles, tz_delta_signed, eastward_flag, curr_altitude_ft).
    tz_delta_signed > 0 means traveling EAST (harder circadian shift).
    """
    sp = (sport or "").upper()
    vmap = SPORT_VENUES.get(sp, {})
    ct = "" if curr_venue_team is None or (isinstance(curr_venue_team, float) and math.isnan(curr_venue_team)) else str(curr_venue_team).upper()
    pt = "" if prev_venue_team is None or (isinstance(prev_venue_team, float) and math.isnan(prev_venue_team)) else str(prev_venue_team).upper()
    curr = vmap.get(ct)
    alt = curr[3] if curr else (5000 if ct in COLLEGE_ALTITUDE_TEAMS else 500)
    prev = vmap.get(pt)
    if not curr or not prev:
        return (0.0, 0, 0, alt)
    if pt == ct:
        return (0.0, 0, 0, alt)
    miles = haversine_miles(prev[0], prev[1], curr[0], curr[1])
    tz_delta = curr[2] - prev[2]  # e.g., PT(-8) -> ET(-5) = +3 (eastward)
    eastward = 1 if tz_delta > 0 else 0
    return (round(miles, 1), tz_delta, eastward, alt)


def load_rivalries(sport: str) -> Set[Tuple[str, str]]:
    """Load rivalry pairs as sorted uppercase 2-tuples from data/ref/rivalries_*.json."""
    sp = (sport or "").lower()
    if sp == "ncaaf":
        sp = "cfb"
    path = REF_DIR / f"rivalries_{sp}.json"
    pairs: Set[Tuple[str, str]] = set()
    if not path.exists():
        return pairs
    try:
        data = json.loads(path.read_text())
        raw = data.get("pairs") or data.get("rivalries") or []
        for item in raw:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                a, b = str(item[0]).upper(), str(item[1]).upper()
                pairs.add((min(a, b), max(a, b)))
            elif isinstance(item, dict):
                a = str(item.get("team_a") or item.get("a") or item.get("home") or "").upper()
                b = str(item.get("team_b") or item.get("b") or item.get("away") or "").upper()
                if a and b:
                    pairs.add((min(a, b), max(a, b)))
    except Exception:
        pass
    return pairs
