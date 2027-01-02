"""Family scoreboard: reads each person's official Fantasy Premier League team.
Team numbers come from the private FANTASY_FAMILY setting, e.g. "Dad=123456, Ben=234567". They are never printed or written to the page's data."""
import json,os,re,time,urllib.request,urllib.error
BASE=os.environ.get('FPL_BASE','https://fantasy.premierleague.com/api/')
def get(p):
    for w in(0,3,8):
        time.sleep(w)
        try:return json.loads(urllib.request.urlopen(urllib.request.Request(BASE+p,headers={'User-Agent':'Mozilla/5.0'}),timeout=30).read())
        except urllib.error.HTTPError as e:
            if e.code==404:return None
            err=f'HTTP {e.code}'
        except Exception as e:err=type(e).__name__
    raise RuntimeError(err)
def people(text):
    """name and team number pairs; a pasted link to the team works too"""
    out=[]
    for x in re.split(r'[,;\n]+',text or ''):
        z=re.match(r'\s*([^=:]+?)\s*[=:]\s*(.+)',x)
        if not z:continue
        n=re.search(r'entry/(\d+)',z[2]) or re.search(r'(\d+)',z[2])
        if n and z[1].lower() not in [a.lower() for a,_ in out]:out.append((z[1][:20],int(n[1])))
    return out[:20]
def free(weeks,chips):
    """free transfers available for the next gameweek: one more each week up to five; kept as they are in a wildcard or free hit week"""
    f=None
    for w in weeks:
        if f is None:f=1;continue # no limit before the first deadline
        if chips.get(w['event']) in('wildcard','freehit'):continue
        f=min(5,max(0,f-w['event_transfers'])+1)
    return f or 1
def build(text,now):
    who=people(text)
    if not who:return None
    ev=get('bootstrap-static/')['events'];cur=next((e for e in ev if e['is_current']),None)
    if not cur:return None
    g=cur['id'];live={e['id']:e['stats'] for e in get(f'event/{g}/live/')['elements']};done=bool(cur['finished'] and cur['data_checked']);rows=[];missing=[];waiting=[]
    for name,i in who:
        h=get(f'entry/{i}/history/')
        if h is None:missing.append(name);continue
        if not h['current']:waiting.append(name);continue # a new team: nothing to show until its first deadline
        wk=h['current'];chips={c['event']:c['name'] for c in h['chips']};p=get(f'entry/{i}/event/{g}/picks/')
        net={w['event']:w['points']-w['event_transfers_cost'] for w in wk};now_=next((w for w in wk if w['event']==g),None);prev=sum(v for k,v in net.items() if k<g);row=dict(name=name,since=wk[0]['event'])
        if p:
            k=sorted(p['picks'],key=lambda z:z['position']);row['picks']=[[z['element'],z['multiplier'],live.get(z['element'],{}).get('total_points',0),live.get(z['element'],{}).get('minutes',0),1 if z['is_captain'] else 2 if z['is_vice_captain'] else 0] for z in k]
            hit=p['entry_history']['event_transfers_cost'];week=sum(a[1]*a[2] for a in row['picks'])-hit
            if done and now_:week=net[g]
            row.update(week=week,hit=hit,chip=chips.get(g),bank=p['entry_history']['bank']/10)
            q=p
            if chips.get(g)=='freehit': # the team goes back to how it was before the free hit
                q=get(f'entry/{i}/event/{g-1}/picks/') or p;row['bank']=q['entry_history']['bank']/10
            row['squad']=[z['element'] for z in q['picks']]
        else:row.update(week=0,hit=0,chip=None,bank=0,picks=[],squad=[])
        net[g]=row['week'];row['weeks']=[[a,b] for a,b in sorted(net.items())];row['total']=prev+row['week'];row['ft']=free(wk,chips);rows.append(row)
    won={r['name']:0 for r in rows}
    for w in range(1,g+(1 if done else 0)):
        s={r['name']:dict(r['weeks'])[w] for r in rows if w in dict(r['weeks'])}
        if len(s)>1:
            for n,v in s.items():won[n]+=v==max(s.values())
    for r in rows:r['won']=won[r['name']]
    rows.sort(key=lambda r:(-r['total'],r['name']))
    return dict(gw=g,done=done,average=cur['average_entry_score'],at=now.strftime('%Y-%m-%dT%H:%M:%SZ'),people=rows,missing=missing,waiting=waiting,next=g+1)
