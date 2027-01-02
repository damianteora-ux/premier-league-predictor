import family as f
for i in(1,2,3,5,8,13,21,34):
    h=f.get(f'entry/{i}/history/');c=h['current'];t=0;bad=[]
    for x in c:
        s=x['total_points']-t;t=x['total_points']
        if s!=x['points']-x['event_transfers_cost']:bad.append((x['event'],'step minus points',s-x['points'],'cost',x['event_transfers_cost'],[z['name'] for z in h['chips'] if z['event']==x['event']]))
    print('weeks',len(c),'first',c[0]['event'],'total hits',sum(x['event_transfers_cost'] for x in c),'mismatches',bad)
