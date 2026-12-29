"""P22 project history and preferences. Separate local store, no conversation body imports."""
import contextlib,datetime as dt,json,sqlite3,time
from collections import Counter

DEFAULT={'home':'概览','density':'紧凑','highlight':True,'foldMail':True,'assistant':True,'alias':'','icon':'','accent':'默认','description':'','icons':True,'colors':True,'lines':True,'status':True,
         'brief':'重要变化','delay':30,'progress':10,'stale':24,'role':'','mode':'审核优先',
         'merge':True,'badge':True,'chat':False,'notifications':False,'alertDone':True,'alertFail':True,'alertDecision':True,'quiet':'',
         'cost':True,'includePlanner':True,'budget':0,'monthly':0,'currency':'USD','exchange':7.0,
         'pricing':'自动','rates':'','plannerVisible':False}
OPTIONS={'accent':['默认','蓝色','紫色','橙色','绿色'],'density':['紧凑','标准','宽松'],'home':['概览','团队','任务','动态','用量','设置'],'brief':['重要变化','全部进展','仅手动'],
         'mode':['审核优先','自主协调','仅提供建议'],'currency':['USD','CNY'],'pricing':['自动','仅自定义']}
RANGES={'delay':(5,3600),'progress':(1,1440),'stale':(1,720),'budget':(0,100000000),
        'monthly':(0,100000000),'exchange':(.001,10000)}
LABEL={'completed':'正式交付','blocked':'任务受阻','active':'任务进展','decision':'待决策','cancelled':'取消登记',
       'task':'派发任务','progress':'更新进度','result':'提交验收','accept':'验收通过','rework':'返工',
       'blocker':'协作受阻','chat':'会话通信','join':'加入团队','move':'变更汇报关系','rename':'会话改名',
       'ok':'后台完成','fail':'后台异常','deadline':'已逾期','stale':'久未更新','leave':'离开团队',
       'dispatch':'规划派发','suspend':'挂起会话','resume':'恢复会话'}
LOW={'progress','chat','ok','active'}
def day(ts):return dt.datetime.fromtimestamp(ts).date().isoformat()

def rates(text):
    result={}
    for line in text.splitlines():
        if not line.strip():continue
        parts=line.split()
        if len(parts)!=4:raise ValueError('每行填写模型、输入、缓存、输出三项单价')
        nums=list(map(float,parts[1:]))
        if not all(0<=n<=1e7 for n in nums):raise ValueError('单价无效')
        result[parts[0].lower()]=nums
    return result

def validate(obj):
    import re
    if not isinstance(obj,dict) or not obj.keys()<=DEFAULT.keys():raise ValueError('设置项无效')
    for k,v in obj.items():
        if k in RANGES:
            lo,hi=RANGES[k]
            if type(v) not in (float,int) or not lo<=v<=hi:raise ValueError(f'数值范围 {lo} 至 {hi}')
        elif type(v)!=type(DEFAULT[k]) or (isinstance(v,str) and len(v)>3000):raise ValueError('设置值无效')
        if k in OPTIONS and v not in OPTIONS[k]:raise ValueError('选项无效')
        if k=='quiet' and v and not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d-(?:[01]\d|2[0-3]):[0-5]\d',v):
            raise ValueError('免打扰格式为 22:00-08:00')
        if k=='rates':rates(v)

class Board:
    def __init__(self,store):
        self.store=store
        self.path=store.root/'project22.sqlite'
        self.signature=None
        self.visits={}
        with self.db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS prefs(scope TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY,project TEXT,key TEXT,day TEXT,ts REAL,
              kind TEXT,src TEXT,dst TEXT,title TEXT,task TEXT,important INTEGER, UNIQUE(project,key));
            CREATE INDEX IF NOT EXISTS events22 ON events(project,day,seq);
            CREATE TABLE IF NOT EXISTS roster(project TEXT PRIMARY KEY,value TEXT);
            CREATE TABLE IF NOT EXISTS visits(project TEXT PRIMARY KEY,seq INTEGER);
            CREATE TABLE IF NOT EXISTS seen(project TEXT PRIMARY KEY,seq INTEGER);
            CREATE TABLE IF NOT EXISTS daily(project TEXT,day TEXT,seq INTEGER,updated REAL,body TEXT,
              PRIMARY KEY(project,day));
            CREATE TABLE IF NOT EXISTS attempts(project TEXT,day TEXT,seq INTEGER,state TEXT,
              PRIMARY KEY(project,day));
            UPDATE attempts SET state='未确认，请手动刷新' WHERE state='生成中';
            """)

    @contextlib.contextmanager
    def db(self):
        with contextlib.closing(sqlite3.connect(self.path)) as db,db:
            db.row_factory=sqlite3.Row
            yield db

    def settings(self,pid):
        with self.db() as db:
            items={k:json.loads(v) for k,v in db.execute("select scope,value from prefs where scope in ('*',?)",(pid,))}
        g=items.get('*',{})
        local=items.get(pid,{})
        return dict(defaults=DEFAULT,globalValues=g,local=local,values=DEFAULT|g|local,options=OPTIONS,ranges=RANGES)

    def save(self,pid,scope,patch):
        if scope not in ('global','local') or not isinstance(patch,dict):raise ValueError('范围无效')
        key='*' if scope=='global' else pid
        if scope=='global' and {'alias','icon','description'}&patch.keys():raise ValueError('项目说明仅供当前项目')
        with self.db() as db:
            db.execute('begin immediate')
            row=db.execute('select value from prefs where scope=?',(key,)).fetchone()
            values=json.loads(row[0]) if row else {}
            for k,v in patch.items():
                if v is None:values.pop(k,None)
                else:values[k]=v
            validate(values)
            self.signature=None
            db.execute('insert or replace into prefs values(?,?)',(key,json.dumps(values)))

    def collect(self,registry,index,enabled,now=None):
        now=time.time() if now is None else now
        owners={i:k for k,p in registry.items() if k in enabled for i in p['members']}
        sig=(tuple(sorted(enabled)),tuple((i,k,index[i]['title'],index[i].get('parentThreadId'),index[i].get('suspended')) for i,k in owners.items()),
             self.store.path.stat().st_mtime_ns,int(now//30),day(now))
        if self.signature==sig:return
        prefs={pid:self.settings(pid)['values'] for pid in enabled}
        def aging(pid,row,who,title):
            due=row.get('due_at')
            stamp=due or row['updated']+prefs[pid]['stale']*3600
            if stamp<=now and (due or (not row.get('decision') and row['state'] not in ('blocked','review'))):
                emit(pid,'age:'+row['id']+':'+str(stamp),max(stamp,row['updated']),'deadline' if due else 'stale',who,title=title,task=row['id'])
        with self.store.db() as src,self.db() as db:
            def emit(pid,key,ts,kind,a,b='',title='',task=''):
                db.execute('insert or ignore into events(project,key,day,ts,kind,src,dst,title,task,important) values(?,?,?,?,?,?,?,?,?,?)',
                           (pid,key,day(ts),ts,kind,a,b,(title or '')[:300],task,kind not in LOW))
            for pid,p in registry.items():
                if pid not in enabled:continue
                state={i:[index[i]['title'],index[i].get('parentThreadId'),bool(index[i].get('suspended'))] for i in p['members']}
                old=db.execute('select value from roster where project=?',(pid,)).fetchone()
                prev=json.loads(old[0]) if old else {}
                if old and prev!=state:
                    for i,(title,parent,held) in state.items():
                        def change(kind,t):emit(pid,f'{kind}:{i}:{now}',now,kind,i,title=t)
                        if i not in prev:change('join',title);continue
                        name,prior,paused=prev[i]
                        if name!=title:change('rename',name+' → '+title)
                        if prior!=parent:change('move',prev.get(prior,['根级'])[0]+' → '+state.get(parent,['根级'])[0])
                        if held!=paused:change('suspend' if held else 'resume',title)
                    for i in prev.keys()-state.keys():emit(pid,f'leave:{i}:{now}',now,'leave',i,title=prev[i][0])
                if not old or prev!=state:db.execute('insert or replace into roster values(?,?)',(pid,json.dumps(state)))
            for r in src.execute("""select w.*,a.decision,a.due_at from user_work19 w left join attention204 a on a.task=w.id"""):
                pid=r['project']
                if owners.get(r['owner'])!=pid:continue
                kind=r['state']
                desc=r['title']
                if kind in ('active','blocked'):
                    aging(pid,dict(r),r['owner'],desc)
                    if r['decision']:kind='decision';desc+=' · '+r['decision']
                    elif r['note']:desc+=' · '+r['note'][:150]
                emit(pid,'work:'+r['id']+':'+str(r['updated']),r['updated'],kind,r['owner'],title=desc,task=r['id'])
            for r in src.execute("select * from task16 where state!='accepted'"):
                pid=owners.get(r['owner'])
                if pid and owners.get(r['worker'])==pid:aging(pid,dict(r),r['worker'],r['brief'])
            for r in src.execute("""select m.id,m.source,m.target,m.created,x.kind,x.task,t.brief from mail m
                     join message16 x on x.id=m.id left join task16 t on t.id=x.task where m.state='accepted'"""):
                pid=owners.get(r['source'])
                if not pid or owners.get(r['target'])!=pid:continue
                kind=r['kind'] if r['kind'] in LABEL else 'chat'
                emit(pid,'msg:'+r['id'],r['created'],kind,r['source'],r['target'],r['brief'] if kind!='chat' else '',r['task'])
            for r in src.execute('select s.*,m.target,m.created from sent20 s join mail m on s.id=m.id'):
                if owners.get(r['target'])==r['project']:emit(r['project'],'dispatch:'+r['id'],r['created'],'dispatch','',r['target'],r['title'],r['id'])
            for r in src.execute("select * from jobs where state in ('finished','launch_failed','declined')"):
                pid=owners.get(r['owner'])
                if pid:emit(pid,'job:'+r['job'],r['finished'] or r['created'],'ok' if r['code']==0 and r['state']=='finished' else 'fail',r['owner'],title=r['name'])
            # A first visit imports the timeline, without a backlog of unread alerts.
            for pid in enabled:
                db.execute("insert or ignore into attempts select ?,?,coalesce(max(seq),0),'' from events where project=? and day=? and not exists(select 1 from seen where project=?) having count(*)>0",(pid,day(now),pid,day(now),pid))
                db.execute('insert or ignore into seen select ?,coalesce(max(seq),0) from events where project=?',(pid,pid))

        self.signature=sig

    def visit(self,pid,visit,latest):
        with self.db() as db:
            if pid not in self.visits or self.visits[pid][0]!=visit:
                old=db.execute('select seq from visits where project=?',(pid,)).fetchone()
                self.visits[pid]=(visit,old[0] if old else latest)
            db.execute('insert into visits values(?,?) on conflict(project) do update set seq=excluded.seq where excluded.seq>visits.seq',(pid,latest))
            return self.visits[pid][1]

    def mark(self,pid,seq):
        with self.db() as db:
            db.execute('update seen set seq=max(seq,?) where project=? and exists(select 1 from events where project=? and seq=?)',(seq,pid,pid,seq))

    def view(self,pid,date=None,full=True):
        today=day(time.time())
        date=date or today
        with self.db() as db:
            seen=db.execute('select seq from seen where project=?',(pid,)).fetchone()
            before=seen[0] if seen else 0
            unread=db.execute('select count(*) from events where project=? and important and seq>?',(pid,before)).fetchone()[0]
            kinds=dict(db.execute('select kind,count(*) from events where project=? and important and seq>? group by kind',(pid,before)))
            latest=db.execute('select coalesce(max(seq),0) from events where project=?',(pid,)).fetchone()[0]
            days=[r[0] for r in db.execute('select day from events where project=? union select day from daily where project=? order by day desc',(pid,pid))]
            daily=db.execute('select * from daily where project=? and day=?',(pid,date)).fetchone()
            attempt=db.execute('select state from attempts where project=? and day=?',(pid,date)).fetchone()
            rows=[dict(r,label=LABEL[r['kind']]) for r in db.execute('select * from events where project=? and day=? order by ts desc,seq desc',(pid,date))] if full else []
        return dict(today=today,date=date,latest=latest,kinds=kinds,days=days,unread=unread,seen=before,events=rows,
                    brief=dict(daily) if daily else None,state=attempt[0] if attempt else '')

    def batch(self,pid,manual=False,now=None):
        now=time.time() if now is None else now
        date=day(now)
        pref=self.settings(pid)['values']
        with self.db() as db:
            last=db.execute('select seq from attempts where project=? and day=?',(pid,date)).fetchone()
            rows=[dict(r) for r in db.execute("select * from events where project=? and day=? and kind!='chat' order by seq desc",(pid,date))]
            if not rows:return None
            if not pref['assistant']:return None
            if not manual:
                if pref['brief']=='仅手动':return None
                fresh=[r for r in rows if r['seq']>(last[0] if last else 0)]
                if not any((r['important'] and now-r['ts']>=pref['delay']) or
                    (pref['brief']=='全部进展' and now-r['ts']>=pref['progress']*60) for r in fresh):return None
            # Preserve both high-priority events and a sample of recent progress.
            sample=sorted(rows,key=lambda r:not r['important'])[:80]
            return dict(pid=pid,date=date,seq=rows[0]['seq'],counts=dict(Counter(r['kind'] for r in rows)),
                        events=[{k:r[k] for k in ('kind','title','src','dst','ts','task')} for r in sample])

    def attempt(self,batch,state):
        with self.db() as db:
            db.execute('insert or replace into attempts values(?,?,?,?)',(batch['pid'],batch['date'],batch['seq'],state))

    def finish(self,batch,text):
        with self.db() as db:
            if text.strip():
                db.execute('insert or replace into daily values(?,?,?,?,?)',(batch['pid'],batch['date'],batch['seq'],time.time(),text.strip()))
            db.execute('update attempts set state=? where project=? and day=? and seq=?',
                ('' if text.strip() else '生成失败，可手动重试',batch['pid'],batch['date'],batch['seq']))

