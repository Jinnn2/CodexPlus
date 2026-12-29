"""User-owned project work. A completed row is the single immutable report."""
import json, sys, time
from pathlib import Path
if __name__=='__main__':sys.path.insert(0,str(Path(__file__).resolve().parent))
import attention204, sessions16, store98, protocol99 as mcp

RULES = """
仅团队项目登记用户直接交办的重要任务。先查 task_list.user_tasks，新目标用 task_start，补充或阻碍用 task_update。原承接者负责验收，整体完成后用 task_complete 汇报结果、验证和遗留事项。仅用户明确取消时用 task_cancel。"""

def schema(store):
    with store.db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS user_work19(
          id TEXT PRIMARY KEY, project TEXT NOT NULL, owner TEXT NOT NULL, author TEXT NOT NULL,
          title TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('active','blocked','completed','cancelled')),
          note TEXT NOT NULL, report TEXT, created REAL NOT NULL, updated REAL NOT NULL,
          CHECK((state='completed')=(report IS NOT NULL)));
        CREATE INDEX IF NOT EXISTS work_project19 ON user_work19(project,state,updated);
        CREATE UNIQUE INDEX IF NOT EXISTS work_active19 ON user_work19(project,owner,title)
          WHERE state IN ('active','blocked');
        CREATE TABLE IF NOT EXISTS attention204(
          task TEXT PRIMARY KEY, due_at INTEGER NOT NULL, decision TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS work_scope19(owner TEXT PRIMARY KEY,project TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS work_input19(owner TEXT PRIMARY KEY,turn TEXT NOT NULL,origin TEXT NOT NULL);
        """)

def bind(store,projects,disabled):
    mapping={i:k for k,p in projects.items() if k not in disabled for i in p['members']}
    with store.db() as db:
        if dict(db.execute('select owner,project from work_scope19'))!=mapping:
            db.execute('begin immediate')
            db.execute('delete from work_scope19')
            db.executemany('insert into work_scope19 values(?,?)',mapping.items())
        return dict(db.execute("""select w.owner,count(*) from user_work19 w join work_scope19 s
            on w.owner=s.owner and w.project=s.project where state in ('active','blocked') group by w.owner"""))

def record(store,tid,turn,item):
    # Only store provenance, never the text of the user message.
    if not tid or not turn:return
    body=''.join(x.get('text','') for x in item.get('content',[]) if x.get('type')=='text').strip()
    with store.db() as db:
        mail=db.execute('select 1 from mail where target=? and (id=? or item=?)',
            (tid,(item.get('clientId') or '').replace('-',''),item.get('id'))).fetchone()
        human=bool(body and not mail and not body.startswith(('【会话消息】','【协作消息','【后台任务','【继续原任务')))
        db.execute('insert or replace into work_input19 values(?,?,?)',(tid,turn,'direct' if human else 'other'))

def read(db,project,owner=None,closed=True,task_id=None,offset=0):
    sql='''select w.*,coalesce(d.due_at,0) due_at,coalesce(d.decision,'') decision
            from user_work19 w left join attention204 d on d.task=w.id where project=?'''
    args=[project]
    if owner:sql+=' and owner=?';args.append(owner)
    if task_id:sql+=' and id=?';args.append(task_id)
    elif not closed:sql+=" and state in ('active','blocked')"
    sql+=' order by updated desc,id'
    if owner:sql+=' limit 20 offset ?';args.append(max(0,offset))
    return attention204.annotate([dict(r) for r in db.execute(sql,args)])

def change(store,project,me,author,name,a,*,manual=False,turn=None):
    now=time.time()
    with store.db() as db:
        db.execute('begin immediate')
        if not db.execute('select 1 from work_scope19 where owner=? and project=?',(me,project)).fetchone():
            raise ValueError('当前项目未开启团队模式或项目归属已改变')
        if not manual and name in ('task_start','task_cancel'):
            src=db.execute('select turn,origin from work_input19 where owner=?',(me,)).fetchone()
            if not src or src['origin']!='direct' or (turn and turn!=src['turn']):
                raise ValueError('仅直接用户请求可登记或取消。协作消息按原派工流程处理。')
        def field(k,limit):
            v=a.get(k)
            if not isinstance(v,str) or not v.strip() or len(v)>limit or '\0' in v:raise ValueError('请检查 '+k+' 内容与长度')
            return v.strip()
        def details(key):
            if not ('decision' in a or 'due_at' in a):return
            old=db.execute('select due_at,decision from attention204 where task=?',(key,)).fetchone()
            due=a.get('due_at',old[0] if old else 0)
            decision=a.get('decision',old[1] if old else '')
            if type(due) is not int or not 0<=due<=253402300799:raise ValueError('截止时间应为 Unix 秒')
            if not isinstance(decision,str) or len(decision)>500 or chr(0) in decision:raise ValueError('待决策问题最多 500 字')
            db.execute('insert or replace into attention204 values(?,?,?)',(key,due,decision.strip()))
        if name=='task_start':
            title=field('title',120)
            old=db.execute("""select * from user_work19 where owner=? and project=? and title=?
                and state in ('active','blocked')""",(me,project,title)).fetchone()
            if old:return dict(task_id=old['id'],state=old['state'],duplicate=True)
            key=store98.uid()
            db.execute("insert into user_work19 values(?,?,?,?,?,'active',?,NULL,?,?)",
                       (key,project,me,author,title,field('note',1500) if 'note' in a else '',now,now))
            details(key)
            return dict(task_id=key,state='active')
        key=field('task_id',64)
        r=db.execute('select * from user_work19 where owner=? and project=? and id=?',(me,project,key)).fetchone()
        if not r:raise ValueError('仅任务承接会话可操作自己的用户任务')
        if r['state'] in ('completed','cancelled'):
            if name=='task_complete' and r['report']==field('report',4000):
                return dict(task_id=key,state='completed',duplicate=True)
            raise ValueError('此任务已结束，不能覆盖交付记录')
        if name=='task_complete':
            state='completed'
            db.execute('update user_work19 set state=?,report=?,updated=?,author=? where id=?',
                       (state,field('report',4000),now,author,key))
        elif name in ('task_update','task_cancel'):
            state='cancelled' if name=='task_cancel' else a.get('state',r['state'])
            if name=='task_update' and state not in ('active','blocked'):raise ValueError('状态无效')
            title=field('title',120) if 'title' in a else r['title']
            note=field('note',1500) if 'note' in a else r['note']
            if name=='task_update':details(key)
            db.execute('update user_work19 set title=?,note=?,state=?,updated=? where id=?',(title,note,state,now,key))
        else:raise ValueError('未知操作')
        return dict(task_id=key,state=state)

def install():
    sessions16.install()
    mcp.VERSION='0.19.2'
    mcp.INSTRUCTIONS+=RULES
    string=lambda n:dict(type='string',minLength=1,maxLength=n)
    title=string(120)
    note=string(1500)
    key=string(64)
    mcp.TOOLS['task_list']['description']+=' user_tasks 为当前会话直接承接的用户任务，tasks 仍为会话派工。'
    for name,desc,fields,required in [
        ('task_start','登记用户直接交办的重要工作。不要登记内部派工、讨论或临时查询。',dict(title=title,note=note),['title']),
        ('task_update','更新本人的任务目标、进展或阻碍，不产生汇报。',dict(task_id=key,title=title,note=note,state=dict(type='string',enum=['active','blocked'])),['task_id']),
        ('task_complete','本人核验整体交付后提交一次项目汇报，结束该任务。',dict(task_id=key,report=string(4000)),['task_id','report']),
        ('task_cancel','仅按用户明确要求取消任务登记，不终止进程。',dict(task_id=key,note=note),['task_id'])]:
        if name in ('task_start','task_update'):
            fields.update(due_at=dict(type='integer',minimum=0,maximum=253402300799,description='已明确的截止时间，Unix 秒，0 清除。'),
                          decision=dict(type='string',maxLength=500,description='需用户决定的具体问题，解决后传空串清除。'))
        mcp.TOOLS[name]=mcp.tool(name,desc,fields,required,True)

class Store(sessions16.Store):
    def invoke(self,name,a,meta):
        if name not in ('task_start','task_update','task_complete','task_cancel','task_list'):
            return super().invoke(name,a,meta)
        mcp.validate(name,a)
        me=meta.get('threadId')
        row=self.eligible(me)[me]
        if not row.get('managed'):raise ValueError('会话尚未接入')
        with self.db() as db:
            match=db.execute('select project from work_scope19 where owner=?',(me,)).fetchone()
            if name=='task_list':
                result=self.tasks(me,a)
                result['team_enabled']=bool(match)
                result['user_tasks']=read(db,match[0],me,a.get('include_closed',False),a.get('task_id'),a.get('offset',0)) if match else []
                for t in result['user_tasks']:t['task_id']=t['id']
                return result
        if not match:raise ValueError('团队模式未启用，跳过登记')
        return change(self,match[0],me,row['title'],name,a,turn=meta.get('turnId'))

if __name__=='__main__':
    store98.HOME=Path(sys.argv[2])
    install()
    store=Store(Path(sys.argv[1]))
    schema(store)
    mcp.invoke=store.invoke
    for line in sys.stdin.buffer:
        try:reply=mcp.handle(json.loads(line))
        except Exception:reply=None
        if reply is not None:print(json.dumps(reply),flush=True)
