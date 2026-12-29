import json,copy
S='/workspace/master-betting/research/dabble_tracking/slips/'
A=json.load(open(S+'2026-12-07_dabbleA_1547.json')); B=json.load(open(S+'2026-12-07_dabbleB_1547.json'))
def leg(tmpl,player,team,league,stat,market,side,line,event,start,game):
    l=copy.deepcopy(tmpl); 
    l.update(player=player,team=team,league=league,stat=stat,stat_label=stat,dabble_raw_type=stat,market=market,side=side,selection='over' if side=='more' else 'under',line=line,event_id=event,start_utc=start,game=game)
    for k in ('model_p','p_est','dabble_novig_p','gap_model_minus_dabble','participation','dabble_board','dabble_decimal_at_delivery','dabble_opp_decimal_at_delivery','position','start_pt'): l.pop(k,None)
    l['model_label']='added by Blaine in-app Dec 7 (relayed); model % not recorded in slip'; l['app_offer_verified']=False; l['app_availability']='added after delivery per Blaine (relayed by Grok Bot)'
    return l
nba=[l for l in A['legs'] if l['league']=='nba'][0]
IND='Miami Heat @ Indiana Pacers'
mc=leg(nba,'T.J. McConnell','IND','nba','assists','PROP:player_assists','less',5.5,'401937103','2026-12-08T00:15:00.000Z',IND)
po=leg(nba,'Bobby Portis','MIA','nba','points','PROP:player_points','less',10.5,'401937103','2026-12-08T00:15:00.000Z',IND)
wi=leg(nba,'Tom Willander','VAN','nhl','points','PROP:player_points','less',0.5,'401892880','2026-12-08T02:00:00.000Z','Washington Capitals @ Vancouver Canucks')
nhl=[l for l in A['legs'] if l['league']=='nhl'][0]
wi['market']='PROP:player_points'; wi['dabble_raw_type']='points'
sh=leg(nba,'Jamal Shead','TOR','nba','threes','PROP:player_threes','more',0.5,'401937104','2026-12-08T00:45:00.000Z','Charlotte Hornets @ Toronto Raptors')
sa=leg(nba,'Gui Santos','GS','nba','points','PROP:player_points','less',9.5,'401937106','2026-12-08T01:00:00.000Z','Golden State Warriors @ New Orleans Pelicans')
def variant(base,sid,title,drop,add):
    s=copy.deepcopy(base); s['slip_id']=sid; s['title']=title; s['cohort']='offered_variant'
    s['legs']=[l for l in s['legs'] if l['player'] not in drop]+add
    s['placed_status']='played by Blaine (as relayed); exact legs uncertain'; s['size']=len(s['legs'])
    for k in ('alternates',): s.pop(k,None)
    return s
out={
 'A_portis':variant(A,'2026-12-07_dabbleA_asplayed_portis','Dec 7 Slip A as played (Tre Jones, Claxton out; +McConnell ast L5.5; +Portis pts L10.5)',['Tre Jones','Nic Claxton'],[mc,po]),
 'A_willander':variant(A,'2026-12-07_dabbleA_asplayed_willander','Dec 7 Slip A as played (Tre Jones, Claxton out; +McConnell ast L5.5; +Willander pts L0.5)',['Tre Jones','Nic Claxton'],[mc,wi]),
 'B_shead':variant(B,'2026-12-07_dabbleB_asplayed_shead','Dec 7 Slip B as played (Graves out; +Shead 3s M0.5)',['Allen Graves'],[sh]),
 'B_santos':variant(B,'2026-12-07_dabbleB_asplayed_santos','Dec 7 Slip B as played (Graves out; +Santos pts L9.5)',['Allen Graves'],[sa]),
}
for k,v in out.items(): json.dump(v,open(f'manifests/{k}.json','w'),indent=1); print(k,v['size'])
