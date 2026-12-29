"""Independent P9.9 Desktop. Run from Start-P99.cmd."""
import sqlite3,contextlib,json,msvcrt,os,subprocess,sys,threading,time
import desktop_lab,preview_ui,monitor98
import runtime99 as launcher
from projects98 import sync_projects
from native98 import Native,Store,BASE,HERE,uid,ContinueError
from playwright.sync_api import Error as BrowserError


def ui_data(store):
    index=store.directory()
    nodes=[[i,('● ' if r.get('managed') else '')+r['title'][:75]+' · '+r['cwd']+' · '+i[-8:]]
           for i,r in index.items() if not r['archived']]
    edges=[]
    visible={i for i,_ in nodes}
    include=set(visible)
    for i in visible:
        parent=index[i]['parentThreadId']
        seen={i}
        while parent in index and parent not in seen:
            seen.add(parent)
            include.add(parent)
            if parent in visible:
                edges.append([i,parent])
                break
            parent=index[parent]['parentThreadId']
    tree=[{k:r[k] for k in ('id','title','parentThreadId','archived')} for i,r in index.items() if i in include]
    manual={i:r['parentThreadId'] for i,r in index.items() if r.get('origin')=='manual'}
    extra={}
    if getattr(type(store),'moves169',False):
        import moves169
        extra=dict(moves=moves169.requests(store),moveNodes=[dict(id=i,title=r['title'],cwd=r['cwd'],
            key=os.path.normcase(os.path.normpath(r['cwd'])),parent=r.get('parentThreadId'))
            for i,r in index.items() if r.get('managed') and not r['archived']])
    if getattr(type(store),'roles17',False):
        extra['roles17']=store.read_roles()
    return dict(**extra,nodes=nodes,edges=edges,tree=tree,manual=manual,states=store.states(),
                nativeUI=getattr(store,'native_ui',False),managed=list(store.members()),mail=monitor98.receipts(store))


def setup(page,store):
    script=preview_ui.sidebar_source()+'\n'+(HERE/'controls95.js').read_text('utf8')+'\n'+(HERE/'enhance99.js').read_text('utf8')
    if getattr(type(store),'moves169',False):
        script+='\n'+(HERE/'moves169.js').read_text('utf8')
    if getattr(type(store),'roles17',False):
        script+='\n'+(HERE/'roles17.js').read_text('utf8')
    if getattr(store,'media157',False):
        script+='\n'+(HERE/'media157.js').read_text('utf8')
    if getattr(store,'p11',False):
        script+='\n'+(HERE/'menu11.js').read_text('utf8')
    page.evaluate('data=>{'+script+"""
        if(window.top!==window||location.protocol!=='app:')return;
        mount95(data.nodes,'',data.managed,data.nativeUI,data.p11,data.p12);
        install(data.edges,null,data.nodes.map(r=>r[0]));
        window.__mail98=data.mail;
        mount99(data);
        if(data.moveNodes)installMoves169(data);
    }""",dict(ui_data(store),p11=getattr(store,"p11",False),p12=hasattr(store,"recover12")))


def pending(page,c):
    if not page.url.startswith('app:'):return
    req=page.evaluate("""()=>{const s=window.__p95;if(!s)return null;
      const request=s.request;s.request=null;return request}""")
    if not req:return
    roles=getattr(type(c.store),'roles17',False)
    if roles and isinstance(req,dict) and 'role17' in req:
        try:
            c.store.set_roles(req.get('ids'),req['role17'])
            page.evaluate('r=>window.__p95.roles17.saved(r)',c.store.read_roles())
        except (ValueError, OSError, sqlite3.Error):
            page.evaluate("window.__p95.notice('角色未确认保存，请重新核对会话。')")
        return
    if isinstance(req,dict) and 'move169' in req and getattr(type(c.store),'moves169',False):
        import moves169
        a=req['move169']
        try:
            if a['op']=='legacy':
                result=moves169.apply_batch(c.store,None,legacy=a['id'])
            elif a['op']=='move':
                result=moves169.apply_batch(c.store,a['actor'],a['children'],a['parent'],expected=a['expected'])
            elif a['op']=='undo':
                result=moves169.apply_batch(c.store,a['actor'],prior=a['id'])
            else:return
            setup(page,c.store)
            action='已撤销移动' if result['kind']=='undo' else '已移动'
            page.evaluate("s=>window.__p95.notice(s)",f"{action} {result['count']} 个会话")
        except ValueError as exc:page.evaluate('s=>window.__p95.notice(s)',str(exc))
        return
    if isinstance(req,dict) and 'link' in req:
        if page.evaluate('window.__p95?.current()')!=req['child']:return
        try:
            if req['link']=='attach':c.store.link(req['child'],req['parent'])
            elif req['link']=='detach':c.store.detach(req['child'],req['parent'])
            else:return
        except ValueError as exc:
            page.evaluate('s=>window.__p95.notice(s)',str(exc))
            return
        setup(page,c.store)
        page.evaluate("window.__p95.notice('会话关系已更新。')")
        return
    if isinstance(req,dict) and 'resume' in req:
        tid=req['resume']
        try:
            c.adopt(tid,lambda:page.url.startswith('app:') and page.evaluate('window.__p95?.current()')==tid)
        except Exception as exc:
            reason=str(exc) if isinstance(exc,ContinueError) else '没有确认恢复成功。未发送消息，请检查会话状态。'
            page.evaluate('s=>window.__p95?.resumeError(s)',reason)
            return
        setup(page,c.store)
        if getattr(c.store,'native_ui',False):
            page.evaluate("window.__p95.notice('已启用会话协作。')")
            return tid
        for _ in range(30):
            page.wait_for_timeout(200)
            if page.evaluate('window.__p95?.current()')!=tid:return
            if tid in c.ui_ready and page.evaluate("""()=>{
              const picker=[...document.querySelectorAll('[data-composer-navigation-target=reasoning]')]
                .find(e=>e.getClientRects().length);
              return !!picker && !picker.disabled && picker.getAttribute('aria-busy')!=='true'
                && !/模型不可用|Model unavailable/i.test(picker.innerText);
            }"""):
                page.evaluate("window.__p95.notice('已接入原会话，可以直接发送消息。')")
                return tid
        page.evaluate("window.__p95.notice('已登记，尚未确认模型就绪。请保留草稿，重新打开 P9.9，先核对记录再发送。')")
        return tid
    try:
        if isinstance(req,dict):
            if page.evaluate('window.__p95.current()')!=req['sender']:raise ValueError('sender changed')
            receipt=c.store.send(req['sender'],req['target'],req['text'])
            page.evaluate('s=>window.__p95.sent(s)',bool(receipt.get('suspended')))
            return
        role='auto'
        if roles and isinstance(req,list) and len(req)==4:
            role=req.pop()
        tid,turn=c.create(*req,uid())
        role_failed=False
        if role!='auto':
            try:c.store.set_roles([tid],role)
            except (ValueError,OSError,sqlite3.Error):role_failed=True
        page.evaluate("document.querySelector('#p95-tools').shadowRoot.querySelector('dialog').close()")
        setup(page,c.store)
        if role_failed:page.evaluate("window.__p95.notice('已创建会话，角色未保存。请右键设置角色。')")
        select(page,tid)
        return tid
    except Exception as e:
        print('未确认创建或定位，先核对列表，勿重复发送。',type(e).__name__,flush=True)
        page.evaluate("window.__p95?.failure()")
        raise


def select(page,tid):
    row=page.locator('[data-app-action-sidebar-thread-id$="'+tid+'"]').first
    row.wait_for(state='attached',timeout=5500)
    page.evaluate("""tid=>{
      const item=id=>document.querySelector('[data-p9-row="'+id+'"]');
      if(item(tid)?.hasAttribute('data-p9-hidden')){
        const edges=JSON.parse(sessionStorage.getItem('p95.collapse')||'[]');
        for(const id of edges)item(id)?.querySelector(':scope>.p9-toggle[aria-expanded=false]')?.click();
      }
    }""",tid)
    row.click(timeout=3500)


def window(c,url,check=None):
    root=BASE/'desktop'
    root.mkdir(exist_ok=True)
    if not getattr(c.store,'native_ui',False):
        count=sync_projects(c,root)
        print('已同步本地项目目录',count,flush=True)
    (root/'p92-lab').touch()
    ctx=desktop_lab.launch(launcher.discover()/'ChatGPT.exe',root,url,ui=True)
    for _ in range(80):
        page=next((p for p in ctx.pages if p.url.startswith('app:') and not p.is_closed()),None)
        if page:break
        if ctx.pages:
            try:ctx.pages[0].wait_for_timeout(200)
            except BrowserError:pass
        else:time.sleep(.2)
    if not page:raise RuntimeError('Desktop 窗口未就绪')
    preview_ui.onboard(page,minimum=0)
    page.locator('[data-app-action-sidebar-scroll]').first.wait_for(timeout=20000)
    setup(page,c.store)
    print('P10 已就绪。按 Q 退出。' if getattr(c.store,'native_ui',False) else 'P9.9 已就绪。点击侧栏中的会话自动接入。按 Q 退出。',flush=True)
    if check:
        check(page,c)
        return
    refresh=0
    quitting=False
    while not page.is_closed():
        if msvcrt.kbhit() and msvcrt.getwch().lower()=='q':
            quitting=True
            if c.busy or c.questions:print('等待轮次和审批完成后退出。',flush=True)
        if quitting and not c.busy and not c.questions:break
        if c.proc.poll() is not None:raise RuntimeError('server stopped')
        try:
            page.wait_for_timeout(350)
            if not page.url.startswith('app:'):continue
            if not page.evaluate('!!window.__p95'):
                if page.locator('[data-app-action-sidebar-scroll]').count():setup(page,c.store)
                continue
            if time.monotonic()>=refresh:
                page.evaluate('a=>window.__update99?.(...a)',[c.store.states(),monitor98.receipts(c.store)])
                if getattr(c,'notices',None):
                    tid=page.evaluate('window.__p95?.current()')
                    reason=c.notices.pop(tid,None)
                    if reason:page.evaluate('s=>window.__p95.notice(s)',reason)
                if c.resume_errors:
                    tid=page.evaluate('window.__p95?.current()')
                    reason=c.resume_errors.pop(tid,None)
                    if reason:page.evaluate('s=>window.__p95.notice(s)',reason)
                refresh=time.monotonic()+.5
            pending(page,c)
        except BrowserError:
            if page.is_closed():break
        except Exception as exc:print('P9.9 操作异常',type(exc).__name__,flush=True)


def run(check=None,desktop=Native,host=None):
    global job
    job=launcher.own_job()
    app=launcher.discover()
    store=getattr(desktop,'store_class',Store)()
    monitor98.recover(store)
    if hasattr(store,'recover12'):store.recover12()
    stop=threading.Event()
    if host:
        store.native_ui=store.p11=True
    elif desktop is not Native:
        store.native_ui=True
        root=BASE/'desktop'
        if not (root/'codex/.codex-global-state.sqlite').exists():
            root.mkdir(exist_ok=True)
            with contextlib.closing(Native(app,store)) as bootstrap:sync_projects(bootstrap,root)
    with contextlib.closing(desktop(app,store)) as c,c.relay() as url:
        def pump():
            while not stop.wait(.15):
                if hasattr(c,'ready') and not c.ready.is_set():continue
                try:
                    if hasattr(c,'process_one'):c.process_one()
                    monitor98.deliver(c)
                except Exception as exc:print('收件队列检查失败',type(exc).__name__,flush=True)
        worker=threading.Thread(target=pump,daemon=True)
        worker.start()
        try:(host or window)(c,url,check)
        finally:stop.set();worker.join(timeout=3)


def supervise(entry=__file__):
    global guard
    guard=launcher.win32event.CreateMutex(None,False,r'Local\CodexPlus.P98.Workspace')
    if launcher.win32api.GetLastError()==183:raise SystemExit('已有独立窗口正在运行，请先正常退出。')
    store=Store()
    child=subprocess.Popen([sys.executable,'-B','-X','utf8',entry,'--window'])
    try:monitor98.supervise(store,child)
    finally:
        if child.poll() is None:child.terminate()
        child.wait(timeout=7)
    return child.returncode


if __name__=='__main__':
    if sys.argv[1:]==['--check']:
        launcher.check()
        sys.exit(0)
    if sys.argv[1:]==['--window']:
        try:run()
        except Exception as exc:
            import traceback
            print('P9.9 运行失败',type(exc).__name__,[(os.path.basename(f.filename),f.lineno) for f in traceback.extract_tb(exc.__traceback__)][-6:],flush=True)
            os._exit(1)
        os._exit(0)
    sys.exit(supervise())
