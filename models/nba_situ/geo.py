"""Static venue geography. City-level coordinates (public knowledge), standard UTC offset, elevation (ft)."""
import math
CITY = {
 'Atlanta':(33.757,-84.396,-5,1050),'Boston':(42.366,-71.062,-5,20),'Brooklyn':(40.683,-73.975,-5,30),
 'Charlotte':(35.225,-80.839,-5,750),'Chicago':(41.881,-87.674,-6,600),'Cleveland':(41.496,-81.688,-5,650),
 'Dallas':(32.790,-96.810,-6,430),'Denver':(39.749,-105.008,-7,5280),'Detroit':(42.341,-83.055,-5,600),
 'Houston':(29.751,-95.362,-6,50),'Indianapolis':(39.764,-86.156,-5,715),'Inglewood':(33.945,-118.343,-8,100),
 'Los Angeles':(34.043,-118.267,-8,300),'Memphis':(35.138,-90.051,-6,300),'Miami':(25.781,-80.188,-5,10),
 'Milwaukee':(43.045,-87.917,-6,600),'Minneapolis':(44.979,-93.276,-6,830),'New Orleans':(29.949,-90.082,-6,5),
 'New York':(40.751,-73.993,-5,30),'Oklahoma City':(35.463,-97.515,-6,1200),'Orlando':(28.539,-81.384,-5,100),
 'Philadelphia':(39.901,-75.172,-5,40),'Phoenix':(33.446,-112.071,-7,1100),'Portland':(45.532,-122.667,-8,50),
 'Sacramento':(38.580,-121.500,-8,30),'Salt Lake City':(40.768,-111.901,-7,4226),'San Antonio':(29.427,-98.438,-6,650),
 'San Francisco':(37.768,-122.388,-8,10),'Toronto':(43.643,-79.379,-5,250),'Washington':(38.898,-77.021,-5,50),
 'Austin':(30.268,-97.743,-6,500),'Las Vegas':(36.103,-115.178,-8,2030),'Mexico City':(19.404,-99.097,-6,7350),
 'Paris':(48.839,2.379,1,120),'Berlin':(52.507,13.443,1,110),'London':(51.503,0.003,0,30),'Abu Dhabi':(24.47,54.6,4,10),
}
HOME = {'ATL':'Atlanta','BOS':'Boston','BKN':'Brooklyn','CHA':'Charlotte','CHI':'Chicago','CLE':'Cleveland','DAL':'Dallas',
 'DEN':'Denver','DET':'Detroit','GS':'San Francisco','HOU':'Houston','IND':'Indianapolis','LAC':'Inglewood','LAL':'Los Angeles',
 'MEM':'Memphis','MIA':'Miami','MIL':'Milwaukee','MIN':'Minneapolis','NO':'New Orleans','NY':'New York','OKC':'Oklahoma City',
 'ORL':'Orlando','PHI':'Philadelphia','PHX':'Phoenix','POR':'Portland','SAC':'Sacramento','SA':'San Antonio','TOR':'Toronto',
 'UTAH':'Salt Lake City','WSH':'Washington'}
TEAMS = set(HOME)


def miles(a, b):
    if a is None or b is None or a not in CITY or b not in CITY: return None
    la1, lo1 = map(math.radians, CITY[a][:2]); la2, lo2 = map(math.radians, CITY[b][:2])
    h = math.sin((la2-la1)/2)**2 + math.cos(la1)*math.cos(la2)*math.sin((lo2-lo1)/2)**2
    return 3958.8*2*math.asin(math.sqrt(h))
