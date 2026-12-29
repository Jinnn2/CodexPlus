"""Native title changes via the owning Desktop, with item-level receipts."""
import json,time
import protocol99 as mcp
import store98

SELF='rename_session'
BATCH='rename_child_sessions'
STATUS='rename_status'


def install():
    title=dict(mcp.STRING,maxLength=70,description='新标题，1–70 个可显示字符')
    mcp.TOOLS[SELF]=mcp.tool(SELF,'按用户要求修改本会话原生标题。不能指定其他会话。',dict(name=title),['name'],True)
    item=dict(type='object',additionalProperties=False,required=['id','name'],
              properties=dict(id=dict(mcp.STRING,description='直属子会话完整 ID'),name=title))
    mcp.TOOLS[BATCH]=mcp.tool(BATCH,'按用户要求批量修改直属子会话标题。先 tree_list 核对 ID。状态未知时查询，勿重复提交。',
        dict(changes=dict(type='array',items=item,minItems=1,maxItems=100)),['changes'],True)
    mcp.TOOLS[STATUS]=mcp.tool(STATUS,'查询自己提交的改名批次及逐项结果。',dict(request_id=mcp.STRING),['request_id'])


def schema(db):
    db.execute("""create table if not exists rename1610(
        id text primary key, actor text, mode text, changes text, created real, state text, results text)""")
    db.execute('create index if not exists rename_queue on rename1610(state,created)')


def validate(store,actor,mode,changes):
    if not isinstance(actor,str) or not mcp.UUID.fullmatch(actor):raise ValueError('未确认调用方')
    index=store.eligible(actor)
    if not index[actor].get('managed'):raise ValueError('仅限已托管会话')
    if not isinstance(changes,list) or not 1<=len(changes)<=100:raise ValueError('每批 1–100 项')
    ids=set()
    names=set()
    clean=[]
    for item in changes:
        if not isinstance(item,dict) or set(item)!={'id','name'}:raise ValueError('每项仅含 id 和 name')
        tid,title=item['id'],item['name']
        if not isinstance(tid,str) or not mcp.UUID.fullmatch(tid) or tid in ids:raise ValueError('无效或重复 ID')
        r=index.get(tid)
        if not r or r['archived'] or not r.get('managed'):raise ValueError('目标不存在、未托管或已归档')
        if mode==SELF:
            if tid!=actor or len(changes)!=1:raise ValueError('只能修改本会话')
        elif mode!=BATCH or tid==actor or r.get('parentThreadId')!=actor:
            raise ValueError('只能修改直属子会话')
        if not isinstance(title,str) or not title.isprintable() or not 1<=len(title.strip())<=70:
            raise ValueError('标题限 1–70 个可显示字符')
        title=title.strip()
        if title in names:raise ValueError('批次中新名称重复')
        names.add(title)
        ids.add(tid)
        clean.append(dict(id=tid,name=title))
    root=mcp.root(index,actor)
    if not root:raise ValueError('会话关系异常')
    for tid,r in index.items():
        if tid not in ids and r.get('managed') and not r['archived'] and r['title'] in names and mcp.root(index,tid)==root:
            raise ValueError('同树已有同名会话，请更换名称')
    return clean


def status(store,actor,rid):
    with store.db() as db:
        r=db.execute('select state,results from rename1610 where actor=? and id=?',(actor,rid)).fetchone()
    if not r:raise ValueError('未找到本会话的改名请求')
    return dict(request_id=rid,state=r[0],results=json.loads(r[1]))


def invoke(store,name,args,meta):
    mcp.validate(name,args)
    actor=meta.get('threadId')
    if name==STATUS:return status(store,actor,args['request_id'])
    changes=[dict(id=actor,name=args['name'])] if name==SELF else args['changes']
    with store.db() as db:
        db.execute('begin immediate')
        clean=validate(store,actor,name,changes)
        rid=store98.uid()
        db.execute("insert into rename1610 values(?,?,?,?,?,'queued','[]')",(rid,actor,name,json.dumps(clean),time.time()))
    deadline=time.monotonic()+15
    while True:
        result=status(store,actor,rid)
        if result['state'] not in ('queued','running') or time.monotonic()>=deadline:return result
        time.sleep(.1)


def sync(store,tid,title):
    with store.db() as db:
        db.execute('update managed set title=? where id=?',(title,tid))
        db.execute("update create12 set title=? where child=? and state='started'",(title,tid))


def apply_one(store,rpc,tid,title):
    current=rpc('thread/read',threadId=tid,includeTurns=False)['thread']
    if current['id']!=tid or current.get('archived'):raise ValueError('目标不可用')
    if current.get('name')!=title:
        rpc('thread/name/set',threadId=tid,name=title)
    for _ in range(15):
        if store98.catalog().get(tid,{}).get('title')==title:
            sync(store,tid,title)
            return
        time.sleep(.1)
    raise RuntimeError('原生标题未确认')


def process(c):
    store=c.store
    with store.db() as db:
        r=db.execute("select * from rename1610 where state='queued' order by created limit 1").fetchone()
        if not r:return
        if not db.execute("update rename1610 set state='running' where id=? and state='queued'",(r['id'],)).rowcount:return
    results=[]
    state='unknown'
    try:
        if time.time()-r['created']>45:
            state='expired'
            return
        changes=json.loads(r['changes'])
        try:validate(store,r['actor'],r['mode'],changes)
        except ValueError:
            state='rejected'
            return
        for item in changes:
            try:
                validate(store,r['actor'],r['mode'],changes)
                apply_one(store,c.rpc,item['id'],item['name'])
            except Exception as exc:
                results.append(dict(item,state='unknown',error=type(exc).__name__))
                state='partial' if len(results)>1 else 'unknown'
                break
            results.append(dict(item,state='applied'))
            with store.db() as db:
                db.execute('update rename1610 set results=? where id=?',(json.dumps(results),r['id']))
        else:state='applied'
        results.extend(dict(item,state='not_started') for item in changes[len(results):])
    finally:
        with store.db() as db:
            db.execute('update rename1610 set state=?,results=? where id=?',(state,json.dumps(results),r['id']))
