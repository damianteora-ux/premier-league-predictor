import datetime as dt,family as f
# checks the sums against the official figures for a few teams; prints only whether they match
g=18;live={e['id']:e['stats']['total_points'] for e in f.get(f'event/{g}/live/')['elements']};ok=n=0;same=0
for i in(1,2,3,5,8,13,21,34):
    try:
        p=f.get(f'entry/{i}/event/{g}/picks/');h=f.get(f'entry/{i}/history/')
        if not p or not h:continue
        w=next(x for x in h['current'] if x['event']==g);n+=1;ok+=sum(k['multiplier']*live[k['element']] for k in p['picks'])==w['points']
        same+=sum(x['points']-x['event_transfers_cost'] for x in h['current'])==h['current'][-1]['total_points']
    except Exception as e:print(type(e).__name__)
print('teams checked',n,'| gameweek score matches',ok,'| season total matches',same)
r=f.build('A=1, B=https://fantasy.premierleague.com/entry/2/history, C=3',dt.datetime.now(dt.timezone.utc));print('built',len(r['people']),'missing',len(r['missing']),[len(x['squad']) for x in r['people']],'ft ok',all(1<=x['ft']<=5 for x in r['people']))
