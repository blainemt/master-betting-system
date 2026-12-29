import sys, json, re; sys.path.insert(0,'.')
import harvest
r=harvest.run_scrape('https://www.youtube.com/watch?v=eQF1oLwdWcM')
md=r['markdown']; open('raw/video_eQF1oLwdWcM.md','w').write(md); print(len(md))
