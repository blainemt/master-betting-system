import re,urllib.request
r=urllib.request.Request('https://official.nba.com/nba-injury-report-2026-27-season/',headers={'User-Agent':'Mozilla/5.0'})
h=urllib.request.urlopen(r,timeout=30).read().decode()
l=re.findall(r'https?://[^"\\\s]*Injury-Report[^"\\\s]*\.pdf',h)
print(len(l),l[:3],l[-3:])
