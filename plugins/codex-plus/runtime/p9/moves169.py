"""P16.9. Move local managed roots atomically. No writes to the native thread database."""
import json,time,uuid
import store98,protocol99 as mcp

MOVE='move_sessions'
UNDO='undo_session_move'
STATUS='session_move_status'
TTL=600


def install():
    mcp.TOOLS[MOVE]=mcp.tool(MOVE,'仅按用户明确要求直接批量移动已有托管会话，成功即生效，不需侧栏审批。仅同目录，填写完整 ID，选子树根即可。',
        {'children':dict(type='array',items=mcp.STRING,minItems=1,maxItems=100),
         'parent_id':dict(mcp.STRING,description='新父会话完整 ID')},['children','parent_id'],True)
    mcp.TOOLS[UNDO]=mcp.tool(UNDO,'仅按用户明确要求直接撤销本人移动批次。',{'batch_id':mcp.STRING},['batch_id'],True)
    mcp.TOOLS[STATUS]=mcp.tool(STATUS,'查询自己提交的移动批次状态。',{'batch_id':mcp.STRING},['batch_id'])


def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS moves169(
        id TEXT PRIMARY KEY,actor TEXT,kind TEXT,prior TEXT,plan TEXT,state TEXT,created REAL)""")


def dump(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=False)


def snapshot(db,index,i,base):
    r=index.get(i)
    if not r or not r.get('managed') or r['archived']:raise ValueError('仅允许未归档的已有托管会话')
    if store98.path_key(r['cwd'])!=base:raise ValueError('不允许跨目录移动')
    managed=db.execute('select parent from managed where id=?',(i,)).fetchone()
    link=db.execute('select parent,origin from links where child=?',(i,)).fetchone()
    if not managed:raise ValueError('托管关系不存在')
    return dict(parent=managed[0],link=list(link) if link else None,effective=r.get('parentThreadId'))


def plan(store,db,actor,children,parent,prior=None):
    index=store.directory()
    if not isinstance(actor,str) or actor not in index:raise ValueError('未知调用者')
    base=store98.path_key(index[actor]['cwd'])
    snapshot(db,index,actor,base)
    original=None
    if prior:
        original=db.execute("select * from moves169 where id=? and state='applied' and kind='move'",(prior,)).fetchone()
        if not original:raise ValueError('原批次不可撤销')
        old=json.loads(original['plan'])
        children=list(old['after'])
        parent=old['target']
        if old['directory']!=base:raise ValueError('原目录已改变')
    if (not isinstance(children,list) or not 1<=len(children)<=100 or
        not all(isinstance(i,str) and mcp.UUID.fullmatch(i) for i in children) or
        len(set(children))!=len(children) or not isinstance(parent,str) or not mcp.UUID.fullmatch(parent)):
        raise ValueError('必须提供 1–100 个不重复的完整会话 ID 和一个父级 ID')
    if parent in children:raise ValueError('不能将会话移动到自己下面')
    snapshot(db,index,parent,base)
    before={i:snapshot(db,index,i,base) for i in children}
    if prior:
        if before!=old['after']:raise ValueError('父级已变更，无法撤销旧批次')
        after=old['before']
        for row in db.execute("select plan from moves169 where rowid>(select rowid from moves169 where id=?) and state in ('applied','undone')",(prior,)):
            if set(json.loads(row[0])['before']).intersection(children):raise ValueError('存在后续移动，不能覆盖')
    else:
        after={i:dict(parent=parent,link=None,effective=parent) for i in children}
        if any(v['effective']==parent for v in before.values()):raise ValueError('所选会话已在目标父级下')
    for i in children:
        for edges in (before,after):
            cur=edges[i]['effective']
            seen={i}
            while cur:
                if cur in seen:raise ValueError('不能移动到子树内部或构成循环')
                if cur in before:raise ValueError('请只勾选子树根，后代随根移动')
                if cur not in index:raise ValueError('父级缺失')
                if len(seen)==1:snapshot(db,index,cur,base)
                seen.add(cur)
                cur=index[cur].get('parentThreadId')
    return dict(directory=base,target=parent,before=before,after=after)


def apply_batch(store,actor,children=None,parent=None,prior=None,expected=None,legacy=None):
    with store.db() as db:
        db.execute('begin immediate')
        if legacy:
            row=db.execute("select * from moves169 where id=? and state='pending' and created>?",
                           (legacy,time.time()-86400)).fetchone()
            if not row:raise ValueError('旧清单已失效或已处理')
            previous=json.loads(row['plan'])
            actor,prior=row['actor'],row['prior']
            children,parent=list(previous['before']),previous['target']
        changes=plan(store,db,actor,children,parent,prior)
        if legacy and previous!=changes:raise ValueError('原清单关系已改变，请重新选择')
        if expected is not None and expected!={i:r['effective'] for i,r in changes['before'].items()}:
            raise ValueError('侧栏关系已变化，请重新选择')
        if db.execute("select 1 from sqlite_master where type='table' and name='rename1610'").fetchone():
            for running in db.execute("select changes from rename1610 where state='running'"):
                if any(item['id'] in changes['before'] for item in json.loads(running[0])):
                    raise ValueError('所选会话正在改名，请稍后再移动')
        encoded=dump(changes)
        bid=legacy or uuid.uuid4().hex
        kind='undo' if prior else 'move'
        for child,item in changes['after'].items():
            db.execute('delete from links where child=?',(child,))
            if item['link']:db.execute('insert into links(child,parent,origin) values(?,?,?)',(child,*item['link']))
            db.execute('update managed set parent=? where id=?',(item['parent'],child))
        if prior:db.execute("update moves169 set state='undone' where id=?",(prior,))
        if legacy:
            db.execute("update moves169 set state='applied' where id=?",(bid,))
        else:
            db.execute("insert into moves169 values(?,?,?,?,?,'applied',?)",(bid,actor,kind,prior,encoded,time.time()))
        db.execute("update moves169 set state='superseded' where state='pending' and plan=? and prior is ?",(encoded,prior))
        return dict(batch_id=bid,state='applied',kind=kind,count=len(changes['after']))


def invoke(store,name,a,meta):
    mcp.validate(name,a)
    me=meta.get('threadId')
    if not isinstance(me,str) or not mcp.UUID.fullmatch(me):raise ValueError('缺少会话身份')
    if name==MOVE:return apply_batch(store,me,a['children'],a['parent_id'])
    with store.db() as db:
        r=db.execute('select * from moves169 where actor=? and id=?',(me,a['batch_id'])).fetchone()
        if not r:raise ValueError('未找到本会话的批次')
        if name==STATUS:
            state='expired' if r['state']=='pending' and r['created']<=time.time()-TTL else r['state']
            return dict(batch_id=r['id'],state=state,kind=r['kind'],count=len(json.loads(r['plan'])['after']))
    return apply_batch(store,me,prior=a['batch_id'])


def requests(store):
    now=time.time()
    with store.db() as db:
        rows=db.execute("""select * from moves169 where (state='pending' and created>?)
            or (state='applied' and kind='move') order by state desc,rowid desc limit 100""",(now-86400,))
        return [dict(id=r['id'],actor=r['actor'],kind=r['kind'],expires=(r['created']+TTL)*1000,
                     state='expired' if r['state']=='pending' and r['created']+TTL<=now else r['state'],
                     plan=json.loads(r['plan'])) for r in rows]
