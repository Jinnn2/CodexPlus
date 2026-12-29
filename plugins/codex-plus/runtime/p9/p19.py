"""P19 project home, integrated with the P17 host."""
import sys, json, ntpath, functools, time
from pathlib import Path
import user_tasks19 as work, native98, p15, store98
import p17, p98, p11, host11, approval16, sessions16, moves169

UI=Path(__file__).resolve().parent.parent/'project-pages'

def normal(p):
    return ntpath.normcase(ntpath.normpath(p.removeprefix('\\\\?\\')))

def projects(settings,index):
    local=settings.get('local-projects',{})
    aliases={k:k for k in local}
    for host,m in settings.get('app-server-project-id-by-legacy-project-id-by-host',{}).items():
        if host.startswith('local:'):
            for k,v in m.items():
                if k in local and v not in local:
                    aliases[v]=k if aliases.get(v,k)==k else None
    roots={}
    result={}
    for k,p in local.items():
        result[k]=dict(id=k,name=p['name'],members=[],roots=p.get('rootPaths',[]),aliases=[a for a,b in aliases.items() if b==k])
        for path in p.get('rootPaths',[]):
            if path:roots.setdefault(normal(path),set()).add(k)
    excluded=set(settings.get('projectless-thread-ids',[]))
    for i,r in index.items():
        if r['archived'] or i in excluded:continue
        if settings.get('thread-project-membership-host-ids',{}).get(i,'local')!='local':continue
        a=settings.get('thread-project-assignments',{}).get(i)
        if a is not None:
            k=aliases.get(a.get('projectId')) if a.get('projectKind')=='local' else None
        else:
            path=normal(r['cwd'])
            while path not in roots and ntpath.dirname(path)!=path:path=ntpath.dirname(path)
            matches=roots.get(path,set())
            k=next(iter(matches)) if len(matches)==1 else None
        if k in result:result[k]['members'].append(i)
    for p in result.values():
        ids=set(p['members'])
        p['team']=any(index[i].get('parentThreadId') in ids for i in ids)
    return result

def catalog(index):
    raw=host11.read_view(host11.ROOT/'codex')
    return projects({k:json.loads(v) for k,v in raw.items()},index)

def snapshot(store,index,p):
    ids=set(p['members'])
    keys=('title','parentThreadId','status','background','queued','suspended','managed','updatedAt')
    directory={i:{k:index[i][k] for k in keys if k in index[i]} for i in ids}
    tasks=[]
    events=[]
    with store.db() as db:
        user_tasks=work.read(db,p['id'])
        for t in user_tasks:
            if t['owner'] in ids and t['state'] in ('active','blocked'):
                directory[t['owner']]['pendingExternal']=True
        for row in db.execute("select id,owner,worker,revision,state,updated,substr(brief,1,160) brief,substr(result,1,280) result from task16 order by updated desc"):
            if row['owner'] in ids and row['worker'] in ids:tasks.append(dict(row))
            elif row['state']!='accepted':
                for i in (row['owner'],row['worker']):
                    if i in ids:directory[i]['pendingExternal']=True
        for row in db.execute("""select m.id,m.source,m.target,m.created,x.kind,x.task,x.revision
              from mail m join message16 x on x.id=m.id where m.state='accepted'
              and x.kind in ('task','progress','blocker','result','accept','rework')
              order by m.created desc"""):
            if row['source'] in ids and row['target'] in ids:
                events.append(dict(row))
                if len(events)>=150:break
    roles=store.read_roles()
    return dict(projectId=p['id'],members=p['members'],directory=directory,tasks=work.attention204.annotate(tasks),
                roles={i:roles[i] for i in ids if i in roles},events=events,userTasks=user_tasks)

def action(c,page,a,index,p):
    store=c.store
    ids=set(p['members'])
    op,i=a['op'],a['id']
    if i not in ids:raise ValueError('会话归属已改变，请刷新')
    def check(t):
        if t not in ids or not index[t].get('managed'):raise ValueError('请先在本项目打开会话并启用协作')
    if op=='open':
        p98.select(page,i)
        return {}
    if op=='archive':
        s=snapshot(store,index,p)
        r=s['directory'][i]
        if (r.get('status')!='idle' or r.get('background') or r.get('queued') or r.get('pendingExternal')
            or any(t['state']!='accepted' and i in (t['owner'],t['worker']) for t in s['tasks'])
            or any(not n.get('archived') and n.get('parentThreadId')==i for n in index.values())):
            raise ValueError('有下属、任务或未确认空闲，请在原生菜单核对')
        c.rpc('thread/archive',threadId=i)
        return dict(note='已提交原生归档')
    check(i)
    if op=='work':
        name=a.get('method')
        if name not in ('task_start','task_cancel','task_update'):raise ValueError('只有负责会话能提交项目汇报')
        result=work.change(store,p['id'],i,index[i]['title'],name,a['args'],manual=True)
        return dict(note='任务已存在' if result.get('duplicate') else '已更新任务登记')
    if op=='send':
        check(a['sender'])
        if not a['body'].strip() or len(a['body'])>12000:raise ValueError('请检查消息长度')
        result=store.send(a['sender'],i,a['body'])
        return dict(note='已入队，恢复后投递' if result['suspended'] else '消息已入队')
    if op=='move':
        parent=a['parent']
        check(parent)
        if a.get('old') is not None:check(a['old'])
        return moves169.apply_batch(store,i,[i],parent,expected={i:a['old']})
    if op=='undo':
        with store.db() as db:
            row=db.execute("select plan from moves169 where actor=? and id=? and state='applied'",(i,a['batch'])).fetchone()
            if not row:raise ValueError('改挂记录不可用')
            plan=json.loads(row[0])
            if set(plan['before'])!={i}:raise ValueError('不是本节点的改挂记录')
            check(plan['target'])
            old=plan['before'][i]['effective']
            if old:check(old)
        return moves169.apply_batch(store,i,prior=a['batch'])
    raise ValueError('未知操作')

@functools.lru_cache(maxsize=1)
def script(planner=False,usage=False,board=False):
    parts=[(UI.parent/'sidebar-tree.mjs').read_text('utf8')]
    for f in ['model.mjs','layout.mjs','pages.js']:
        parts.append('\n'.join(l for l in (UI/f).read_text('utf8').splitlines() if not l.startswith('import ')))
    if planner:parts.append((UI/'planner.js').read_text('utf8'))
    if board:parts.append((UI/'board.js').read_text('utf8'))
    if usage:parts.append((UI/'usage.js').read_text('utf8'))
    return 'css=>{'+('\n'.join(parts)).replace('export function','function')+'\nmountProjects(css)}'

class Desktop(p17.Desktop):
    version_label='P19.2'

    def __init__(self,app,store):
        work.schema(store)
        with store.db() as db:
            db.execute('delete from work_input19')
            db.execute('delete from work_scope19')
        super().__init__(app,store)

    def server_options(self):
        return native98.options('user_tasks19.py',str(self.store.root),str(store98.HOME))+p15.reply_options(store98.HOME)

    def observe(self,event,method,p,tid):
        super().observe(event,method,p,tid)
        item=p.get('item') or {}
        if method=='item/completed' and item.get('type')=='userMessage':
            try:work.record(self.store,tid,p.get('turnId'),item)
            except Exception as exc:print('任务来源未确认',type(exc).__name__,flush=True)

    def project_tick(self,page,refresh,index):
        if not page.url.startswith('app://-/'):return
        planner=hasattr(type(self),'planner_action')
        usage=getattr(self,'usage21',None)
        board=getattr(self,'board',None)
        state=page.evaluate('()=>window.__projects19?.poll()')
        if state is None:
            css=(UI/'pages.css').read_text('utf8')
            if planner:css+='\n'+(UI/'planner.css').read_text('utf8')
            if usage:css+='\n'+(UI/'usage.css').read_text('utf8')
            if board:css+='\n'+(UI/'board.css').read_text('utf8')
            page.evaluate(script(planner,bool(usage),bool(board)),css)
            state={}
            refresh=True
        req=state.get('req')
        if not (refresh or req or state.get('dirty')):return
        if index is None or req:index=self.store.directory()
        hidden=self.store.bindings20() if planner else {}
        if hidden:index={k:v for k,v in index.items() if k not in hidden}
        registry=catalog(index)
        disabled=page.evaluate('ps=>window.__projects19.disabledProjects(ps)',list(registry.values()))
        counts=work.bind(self.store,registry,set(disabled))
        p=registry.get(state.get('id'))
        if planner:
            activeProjects=set(registry)-set(disabled)
            if not board:self.enabled20=activeProjects
            if p:self.refs20[p['id']]=state.get('refs',[])
        prefs={}
        if board:
            board.collect(registry,index,activeProjects)
            prefs={pid:board.settings(pid)['values'] for pid in registry}
            self.enabled20={k for k in activeProjects if prefs[k]['assistant']}
        reply=None
        if req:
            try:
                if not p:raise ValueError('项目已变化')
                if board and req.get('op') in ('prefs22','read22','brief22','rebuild22'):
                    reply=self.board_action(p['id'],req)
                elif planner and req.get('op') in ('planner','review20'):
                    reply=self.planner_action(page,req,p,index)
                else:reply=action(self,page,req,index,p)
            except ValueError as exc:reply=dict(error=str(exc))
            except Exception:reply=dict(error='操作结果未确认，请先核对原生会话，勿重复提交')
            if req['op'] in ('move','undo','archive'):
                index={k:v for k,v in self.store.directory().items() if k not in hidden}
                registry=catalog(index)
                p=registry.get(state.get('id'))
        content=snapshot(self.store,index,p) if p else None
        if usage and content and (state.get('tab') in ('概览','用量') or board and state.get('tab') in ('动态','设置')):
            content['usage21']=usage.request(p['id'],p['members'],self.by_project.get(p['id']))
        if planner and content:
            content['planner20']=self.store.drafts20(p['id'])
        if board and content:self.decorate22(content,state,p)
        ids=[i for i,k in self.store.bindings20().items() if not prefs.get(k,{}).get('plannerVisible')] if planner else []
        page.evaluate('d=>window.__projects19?.sync(d)',dict(hidden20=ids,prefs22=prefs,projects=list(registry.values()),data=content,reply=reply,counts=counts))

if __name__=='__main__':
    if sys.argv[1:]==['--check']:
        work.install()
        script()
        p98.launcher.check('P19')
    elif len(sys.argv)==3 and sys.argv[1]=='--window':
        Desktop.dispatch_job=staticmethod(approval16.sender(int(sys.argv[2])))
        p98.run(desktop=Desktop,host=p11.window)
    elif not sys.argv[1:]:sys.exit(approval16.supervise(__file__))
    else:raise SystemExit('Unsupported arguments')
