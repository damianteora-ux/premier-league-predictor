import urllib.request,urllib.error,json
B='https://fantasy.premierleague.com/api/'
def get(p):
    try:
        r=urllib.request.urlopen(urllib.request.Request(B+p,headers={'User-Agent':'Mozilla/5.0'}),timeout=30);return r.status,json.loads(r.read())
    except urllib.error.HTTPError as e:return e.code,e.read()[:80]
    except Exception as e:return repr(e),None
def shape(v,d=0):
    if isinstance(v,dict):return {k:shape(x,d+1) for k,x in list(v.items())[:40]} if d<2 else '{..}'
    if isinstance(v,list):return [len(v),shape(v[0],d+1) if v and d<3 else '']
    return type(v).__name__
# structure only: no names or scores are printed
s,b=get('bootstrap-static/');print('bootstrap',s);cur=next((e['id'] for e in b['events'] if e['is_current']),None) if s==200 else 19;print('current',cur)
if s==200:print([{k:e[k] for k in('id','is_current','is_next','finished','data_checked','average_entry_score')} for e in b['events'][17:20]])
for p in('entry/1/','entry/1/history/',f'entry/1/event/{cur}/picks/',f'event/{cur}/live/','entry/1/transfers/','leagues-classic/314/standings/','leagues-classic/1000/standings/','leagues-classic/54321/standings/','event-status/'):
    s,v=get(p);print('\n',p,s,json.dumps(shape(v))[:1800] if s==200 else v)
