import urllib.request,subprocess
u='https://ak-static.cms.nba.com/referee/injury/Injury-Report_2026-12-08_03_30PM.pdf'
b=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30).read()
open('scratch/ir.pdf','wb').write(b); print(len(b))
print(subprocess.run(['pdftotext','-layout','scratch/ir.pdf','-'],capture_output=True,text=True).stdout[:2500])
