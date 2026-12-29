"""Shared P98 directory and durable inbox. No CodexHost API or database writes."""
import contextlib,json,os,sqlite3,sys,time,uuid
from pathlib import Path
HERE=Path(__file__).resolve().parent
BASE=Path(os.environ['LOCALAPPDATA'])/'CodexPlus-P98'
HOME=Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')
import protocol99 as mcp
import protocol99 as sessions
import policy99 as policy
import runner99 as runner
def uid():
    return uuid.uuid4().hex


def path_key(s):
    return os.path.normcase(os.path.abspath(s.removeprefix('\\\\?\\')))


def catalog():
    with contextlib.closing(sqlite3.connect((HOME/'state_5.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
        db.execute('pragma query_only=on')
        rows=db.execute("""select t.id,t.cwd,t.name,t.archived,t.updated_at_ms,t.attached_thread_parent_id,e.parent_thread_id
          from threads t left join thread_spawn_edges e on t.id=e.child_thread_id
          where t.source in ('cli','vscode') order by t.updated_at_ms desc""")
        return {i:dict(id=i,cwd=c.removeprefix('\\\\?\\'),title=n or '会话 '+i[:13],archived=bool(a),
                       updatedAt=u,parentThreadId=p or q) for i,c,n,a,u,p,q in rows if c}


class Store:
    def __init__(self,root=BASE):
        self.root=root
        root.mkdir(parents=True,exist_ok=True)
        self.path=root/'collaboration.sqlite'
        with self.db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS managed(id TEXT PRIMARY KEY,parent TEXT,cwd TEXT NOT NULL,title TEXT,request TEXT UNIQUE, CHECK(id IS NOT parent));
            CREATE TABLE IF NOT EXISTS mail(id TEXT PRIMARY KEY,source TEXT,target TEXT,body TEXT,state TEXT,turn TEXT UNIQUE,item TEXT,created REAL);
            CREATE TABLE IF NOT EXISTS steer_receipts(id TEXT PRIMARY KEY,turn TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS active(id TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS approvals(request TEXT PRIMARY KEY,thread TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS links(child TEXT PRIMARY KEY,parent TEXT NOT NULL,origin TEXT NOT NULL,CHECK(child<>parent));
            CREATE TABLE IF NOT EXISTS jobs(job TEXT PRIMARY KEY,owner TEXT,name TEXT,host TEXT,request TEXT,state TEXT,log TEXT,code INTEGER,created REAL,finished REAL);
            """)
    @contextlib.contextmanager
    def db(self):
        with contextlib.closing(sqlite3.connect(self.path,timeout=6)) as db,db:
            db.row_factory=sqlite3.Row
            yield db
    def members(self):
        with self.db() as db:
            return {r['id']:dict(r) for r in db.execute('SELECT * FROM managed')}
    def register(self,i,parent,cwd,title,request):
        if str(uuid.UUID(i))!=i:raise ValueError('invalid ID')
        with self.db() as db:
            db.execute('INSERT INTO managed VALUES(?,?,?,?,?)',(i,parent,cwd,title,request))
    def states(self):
        with self.db() as db:
            busy={r[0] for r in db.execute('select id from active')}
            waiting={r[0] for r in db.execute('select thread from approvals')}
            waiting.update(r[0] for r in db.execute("select owner from jobs where state='approval'"))
            counts=dict(db.execute("select owner,count(*) from jobs where state in ('running','submitted','starting') group by owner"))
            stale={r[0] for r in db.execute("select owner from jobs where state in ('unknown','stale')")}
            queued={r[0] for r in db.execute("select target from mail where state in ('queued','sending')")}
            ids=[r[0] for r in db.execute('select id from managed')]
        return {i:dict(status=('approval' if i in waiting else 'busy' if i in busy else
                    'unconfirmed' if i in stale else 'background' if i in counts else
                    'queued' if i in queued else 'idle'),background=counts.get(i,0),queued=i in queued) for i in ids}
    def directory(self):
        index=catalog()
        states=self.states()
        with self.db() as db:
            links={r['child']:r for r in db.execute('select * from links')}
        for i,r in index.items():
            r.update(status='archived' if r['archived'] else 'unmanaged')
            if i in links and not r.get('parentThreadId') and links[i]['parent'] in index:
                r.update(parentThreadId=links[i]['parent'],origin=links[i]['origin'])
        for i,row in self.members().items():
            if i in index and path_key(index[i]['cwd'])==path_key(row['cwd']):
                r=index[i]
                title=row['title']
                if getattr(self,'native_titles',False) and r.get('title') not in (None,'会话 '+i[:13]):
                    title=r['title']
                r.update(managed=True,parentThreadId=row['parent'] or r.get('parentThreadId'),title=title)
                if not r['archived']:r.update(states.get(i,{}))
        return index
    def link(self,child,parent,origin='manual'):
        index=self.directory()
        if child not in index or parent not in index:raise ValueError('会话不存在')
        row=index[child]
        if path_key(row['cwd'])!=path_key(index[parent]['cwd']):raise ValueError('工作目录不同')
        if origin=='manual' and (row['archived'] or index[parent]['archived']):raise ValueError('已归档')
        if row['parentThreadId']:
            if row['parentThreadId']==parent:return False
            raise ValueError('已有父会话')
        seen={child}
        node=parent
        while node:
            if node in seen or node not in index:raise ValueError('会话关系存在循环或缺失')
            seen.add(node)
            node=index[node]['parentThreadId']
        with self.db() as db:
            db.execute('insert into links values(?,?,?)',(child,parent,origin))
        return True
    def detach(self,child,parent):
        with self.db() as db:
            if not db.execute("delete from links where child=? and parent=? and origin='manual'",(child,parent)).rowcount:
                raise ValueError('仅可解除手动挂接')
    def send(self,source,target,body,mid=None,queue_if_busy=True):
        if source==target or not body.strip() or len(body)>120000:raise ValueError('无效消息')
        mid=mid or uid()
        with self.db() as db:
            if db.execute('select count(*) from managed where id in (?,?)',(source,target)).fetchone()[0]!=2:
                raise ValueError('仅允许 P9.9 管理的会话收发')
            db.execute("insert into mail values(?,?,?,?,'queued',NULL,NULL,?)",(mid,source,target,body,time.time()))
        return dict(id=mid,queued=True,accepted=False,delivery='immediate')
    def list_jobs(self,owner):
        with self.db() as db:
            return [dict(r) for r in db.execute('select job,name,host,state,log,code,created,finished from jobs where owner=? order by created desc',(owner,))]
    def job(self,me,name,a):
        if name=='background_list':return dict(jobs=self.list_jobs(me))
        if name=='background_result':
            row=next((r for r in self.list_jobs(me) if r['job']==a['job']),None)
            if not row:raise ValueError('无此任务')
            if a.get('include_tail') and row['log']:
                row.update(tail=runner.exchange(dict(job=a['job'],host=row['host'],op='result')).get('tail',''))
            return row
        plan=policy.plan(a)
        if plan['decision']!='background':return dict(state='not_started',policy=plan)
        if (not runner.ALIAS.fullmatch(a['host']) or not a['name'].isprintable() or len(a['name'])>80 or
            not a['argv'] or not all(type(s)==str and '\x00' not in s for s in a['argv']) or
            not a['argv'][0].strip() or len(json.dumps(a['argv']))>16000):
            raise ValueError('任务参数无效')
        if a['host']=='local' and not Path(a['cwd']).is_dir():raise ValueError('工作目录不存在')
        jid=uid()
        with self.db() as db:
            db.execute("insert into jobs values(?,?,?,?,?,'approval',NULL,NULL,?,NULL)",
                       (jid,me,a['name'],a['host'],json.dumps(a),time.time()))
        return dict(job=jid,state='approval',notice='等待用户在 P9.9 窗口审阅命令，勿重复提交')
    def invoke(self,name,a,meta):
        mcp.validate(name,a)
        if name=='background_plan':return policy.plan(a)
        me=meta.get('threadId')
        index=self.directory()
        writable={i:r for i,r in index.items() if r.get('managed') and not r['archived']}
        if me not in writable:raise ValueError('仅对已接管会话开放')
        own=writable[me]
        if name=='status':return dict(caller=me,cwd=own['cwd'],version='P9.9',**self.states()[me])
        if name.startswith('background_'):return self.job(me,name,a)
        root=sessions.root(index,me)
        tree={i:r for i,r in writable.items() if root and sessions.root(index,i)==root}
        if name=='tree_list':
            members=[]
            for i in index:
                if not root or sessions.root(index,i)!=root:continue
                depth=0
                node=i
                while node!=root:
                    node=index[node]['parentThreadId']
                    depth+=1
                members.append(dict(sessions.describe(index,me,i),depth=depth))
            return dict(members=sorted(members,key=lambda r:r['depth']))
        if name=='session_search':
            scope=a.get('scope','current')
            if ('cwd' in a)!=(scope in ('under','directory')):raise ValueError('查询目录不匹配')
            directory=path_key(a.get('cwd',own['cwd']))
            selected={i:r for i,r in writable.items() if scope=='all' or path_key(r['cwd'])==directory or
                      scope=='under' and path_key(r['cwd']).startswith(directory.rstrip(os.sep)+os.sep)}
            return sessions.search(selected,me,a.get('query',''),a.get('limit',10))
        if name in ('resolve_name','send_by_name'):
            matches=[i for i,r in tree.items() if r['title']==a['name']]
            if len(matches)!=1:raise ValueError('名称不唯一或不存在')
            target=matches[0]
        else:target=sessions.target(writable,me,a['id'],a['cwd'])
        if name.startswith('resolve_'):return sessions.describe(index,me,target)
        if target==me:raise ValueError('不可发送给自己')
        if hasattr(self,'send_typed'):
            return self.send_typed(me,target,a['message'],a.get('intent','request'))
        return self.send(me,target,a['message'],queue_if_busy=a.get('queue_if_busy',False))


if __name__=='__main__':
    store=Store()
    mcp.invoke=store.invoke
    mcp.TOOLS['status']['description']='查询 P9.9 独立会话身份'
    mcp.TOOLS['background_start']['description']+=' 用户在 P9.9 窗口批准后才会执行。'
    for line in sys.stdin.buffer:
        try:reply=mcp.handle(json.loads(line))
        except Exception:reply=None
        if reply is not None:print(json.dumps(reply),flush=True)
