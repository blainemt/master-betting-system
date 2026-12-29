"""Pure parsers for captured public pages. No network or evidence inference."""
import csv
import io
import re
import unicodedata
from html.parser import HTMLParser

class Text(HTMLParser):
    def __init__(self):
        super().__init__(); self.parts=[]; self.hidden=0
    def handle_starttag(self, tag, attrs):
        if tag in ('script','style'): self.hidden+=1
    def handle_endtag(self, tag):
        if tag in ('script','style'): self.hidden=max(0,self.hidden-1)
    def handle_data(self, data):
        if not self.hidden and data.strip(): self.parts.append(data.strip())

def text(html):
    p=Text();p.feed(html);return re.sub(r'\s+',' ',' '.join(p.parts)).replace('−','-').replace('–','-')

def norm(s):
    s=''.join(c for c in unicodedata.normalize('NFKD',s) if not unicodedata.combining(c))
    s=s.lower().replace('&','and').replace('hawaiʻi','hawaii').replace('hawai\'i','hawaii')
    return re.sub('[^a-z0-9]','',s)

def ticket(s):
    m=re.match(r'(.+?)\s+([+-]\d+(?:\.\d+)?)',s.strip())
    return (m[1].strip(),float(m[2])) if m else (None,None)

def sam_record(html):
    pattern=r'(\d{4}-\d\d-\d\d) (.+?) at (.+?) Pick (.+?) ([+-]\d+(?:\.\d+)?) Edge ([\d.-]+) Projected ([\d.]+)-([\d.]+) Final (\d+)-(\d+) Result (WIN|LOSS|PUSH)'
    out=[]
    for m in re.finditer(pattern,text(html)):
        date,away,home,team,line,edge,pa,ph,fa,fh,result=m.groups()
        out.append(dict(date=date,away=away,home=home,team=team,line=float(line),edge=float(edge),projected_away=float(pa),projected_home=float(ph),publisher_away=int(fa),publisher_home=int(fh),publisher_grade=result.lower()))
    return out

def sheet(data):
    out=[]
    for r in csv.DictReader(io.StringIO(data)):
        if not r.get('homeTeam') or not r.get('awayTeam') or not r.get('sideLine'):continue
        try:out.append(dict(home=r['homeTeam'],away=r['awayTeam'],team=r['side'],line=float(r['sideLine']),model_home_line=float(r['predicted']),publisher_grade=r.get('atsWin','').lower()))
        except ValueError:continue
    return out

def board(html,capper):
    out=[]; day=None
    # Day headings occur outside cards. Preserve their position when assigning dates.
    for m in re.finditer(r'<article\b[^>]*>.*?</article>',html,re.S):
        prefix=text(html[:m.start()]);days=re.findall(r'(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday), (\w+ \d+)',prefix)
        if days:day=days[-1]
        card=m[0];s=text(card)
        if capper=='sam':
            names=re.findall(r'class="nm"[^>]*>(.*?)</span>',card,re.S)
            p=re.search(r'Model pick (.+?)(?: \(| GAME| PLAYER| FIRST|$)',s)
            ml=re.search(r'Model line (.+?) Model pick',s)
        else:
            names=re.findall(r'<h[34][^>]*>.*?</h[34]>',card,re.S)
            names=re.split(r' at | versus ',text(names[0])) if names else []
            p=re.search(r'Model (?:Pick|picks) (.+?)(?: Projected Winner| Matchup| Explore|$)',s)
            ml=re.search(r'Model Line (.+?) Market Total',s)
        if len(names)!=2 or not p:continue
        team,line=ticket(p[1])
        if team is None:continue
        model_team,model_line=ticket(ml[1]) if ml else (None,None)
        proj=re.search(r'Proj\. Line ([+-]?[\d.]+)',s)
        if capper=='sasser' and proj:model_team=text(names[1]);model_line=float(proj[1])
        ident=re.search(r'/(?:nfl|cfb)/matchups/(\d+)',card)
        stamp=re.search(r'(?:UPDATED|Updated) .+?(?: ET| CT)',text(html))
        edge=re.search(r'data-gap="([\d.]+)"',card)
        out.append(dict(away=text(names[0]),home=text(names[1]),team=team,line=line,model_team=model_team,model_line=model_line,edge=float(edge[1]) if edge else None,event_id=ident[1] if ident else None,day=day,source_stamp=text(stamp[0]) if stamp else None))
    return out

def juke(html):
    s=text(html);out=[]
    pattern=r'([^→]+?) (Won|Lost|Push) [+-]?[\d.]+¢ (.+?) vs\. (.+?) · (\w+ \d+) (?:picked (\w+ \d+) )?in at ([\d.]+)¢ · market ([\d.]+)¢ at kickoff · its reveal → (.+?) → (.+?) on Polymarket'
    for m in re.finditer(pattern,s):
        _,grade,a,b,date,picked,entry,close,reveal,priced=m.groups();team,line=ticket(reveal);priced_team,priced_line=ticket(priced)
        if team is None or priced_line is None:continue
        out.append(dict(team=team,line=line,priced_team=priced_team,priced_line=priced_line,opponents=[a,b],date_label=date,picked_label=picked,entry_prob=float(entry)/100,kickoff_prob=float(close)/100,publisher_grade={'Won':'win','Lost':'loss','Push':'push'}[grade],reveal=reveal,priced_ticket=priced))
    return out

def juke_pending(html):
    """Explicit dated locked calls; these are tracker-priced tickets, not reveals."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    out=[];s=text(html).split('Game Call Price',1)[-1]
    pattern=r'([A-Za-z0-9&.()\' -]+?) vs\. ([A-Za-z0-9&.()\' -]+?) starts (\w+ \d+), (\d+:\d+ [AP]M) CT (.+?) locked (\w+ \d+), (\d+:\d+ [AP]M) CT ([\d.]+)¢'
    for m in re.finditer(pattern,s):
        a,b,date,time,pick,cdate,ctime,price=m.groups()
        # The table header precedes the first team in flattened text.
        a=re.sub(r'^.*(?:Game Call Price|on Polymarket) ','',a).strip()
        team,line=ticket(pick)
        if not team:continue
        capture=datetime.strptime(cdate+' 2026 '+ctime,'%b %d %Y %I:%M %p').replace(tzinfo=ZoneInfo('America/Chicago')).astimezone(ZoneInfo('UTC')).isoformat()
        out.append(dict(team=team,line=line,priced_line=line,priced_ticket=pick,opponents=[a,b],date_label=date,picked_label=cdate,captured_utc=capture,entry_prob=float(price)/100,third_party=True,tracker_ticket_only=True))
    return out
