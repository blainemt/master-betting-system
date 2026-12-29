import gzip, json, re
from collections import Counter, defaultdict

CORPUS = 'research/discovery/podcast_alpha/corpus/episodes.jsonl.gz'
OUT = 'research/freebuff_runs/_fbq699_work/quant_passages.jsonl'

THEMES = {
 'adverse_selection': r'adverse\s*select|toxic|informed\s+(?:flow|trader|order)|pick(?:ed)?\s*off|lemon|winner.s curse',
 'spread': r'\bspread\b|two.?sided|quote\s+(?:both|width)|half.?spread|effective spread|spread capture|wide spread|tight spread',
 'inventory': r'inventor|position limit|skew|hedg(?:e|ing)\s+(?:inventory|delta)|flat\b|illiquid|mean.?revert.*inventor|carry(?:ing)?\s+(?:risk|position)',
 'market_making': r'market mak(?:er|ing)|provide liquidity|limit order|queue|passive|resting order|cancel|maker fee|rebate',
 'kelly_sizing': r'\bkelly\b|fraction(?:al)?\s+kelly|half.kelly|bet siz(?:e|ing)|position siz(?:e|ing)|stake\s+siz|optimal\s+fraction|overbet|ruin|risk of ruin|log.?growth',
 'estimation_error': r'estimation error|parameter uncertainty|overfit|shrink(?:age)?|uncertain(?:ty)?\s+(?:in|about)\s+(?:edge|prob)|model risk|edge\s+estimate|confidence',
 'correlation': r'correlat(?:ed|ion)|covarian|same.game|parlay|combo|joint probability|diversif|concentration',
 'prediction_market': r'kalshi|polymarket|prediction market|contract.*(?:0|1|1\.00)|\bsportsbook\b|vig\b|juice|fee|commission',
 'execution': r'slippage|fill(?:ed|ing)?\s+prob|fill rate|partial fill|latency|stale|sweep|hit\s+(?:the\s+)?bid|taker',
 'risk_limits': r'drawdown|stop.?loss|max(?:imum)?\s+(?:risk|exposure|position)|risk per trade|cut\s+(?:risk|position)|variance',
 'options_mm': r'gamma|vega|theta|delta hedg|implied vol|volatility surface|straddle|market making|inventory risk',
}

rows=[]
meta=[]
with gzip.open(CORPUS,'rt') as f:
    for line in f:
        d=json.loads(line)
        if d.get('category')!='quant_trading': continue
        txt=d.get('transcript_text') or ''
        low=txt.lower(); w=txt.split()
        counts={}
        for theme,pat in THEMES.items():
            occ=[m.start() for m in re.finditer(pat, low, flags=re.I)]
            counts[theme]=len(occ)
            if occ:
                # sample up to 4 occurrences spread over transcript
                if len(occ)>4:
                    step=len(occ)/4.0
                    pick=[occ[int(i*step)] for i in range(4)]
                else: pick=occ
                seen=set()
                for c in pick:
                    # snap to sentence-ish window; word index
                    wi=len(txt[:c].split())
                    if wi in seen: continue
                    seen.add(wi)
                    a=max(0, wi-45); b=min(len(w), wi+95)
                    rows.append({
                        'episode_id': d['episode_id'], 'url': d['url'], 'show': d['show'],
                        'title': d['title'], 'published': d['published_at'], 'theme': theme,
                        'word_idx': wi, 'passage': ' '.join(w[a:b])[:1500]
                    })
        meta.append({
            'episode_id': d['episode_id'], 'url': d['url'], 'show': d['show'],
            'title': d['title'], 'published': d['published_at'], 'words': len(w),
            'theme_counts': counts, 'any_theme': sum(counts.values())
        })

with open(OUT,'w') as fo:
    for r in rows: fo.write(json.dumps(r, ensure_ascii=False)+'\n')
with open('research/freebuff_runs/_fbq699_work/quant_meta.json','w') as fo:
    json.dump(meta, fo, indent=2)
print('episodes',len(meta),'passages',len(rows))
tot=Counter()
for m in meta: tot.update(m['theme_counts'])
print('theme totals',dict(tot))
print('\nTop episodes by relevant theme counts:')
for m in sorted(meta,key=lambda x:-x['any_theme'])[:20]:
    print(m['episode_id'],'|',m['show'],'|',m['words'],'|',m['any_theme'],'|',m['title'][:80])
