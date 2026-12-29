"""P11 Desktop lifecycle. One official Electron connection, many native windows."""
import os,sys,time,msvcrt
from playwright.sync_api import sync_playwright,Error
import p98,host11,monitor98
from native11 import Desktop
from welcome11 import PROBE

class Windows:
    def __init__(self,c):
        self.c=c
        self.versions={}
        self.revision=None
        self.refresh=0

    def tick(self,ctx):
        c=self.c
        pages=[p for p in ctx.pages if not p.is_closed() and p.url.startswith('app://-/')]
        for p in list(self.versions):
            if p not in pages:self.versions.pop(p)
        refresh=time.monotonic()>=self.refresh
        if refresh:
            self.refresh=time.monotonic()+1
            index=c.store.directory()
            self.revision=tuple(sorted((i,r.get('parentThreadId'),r.get('title'),r.get('archived'),
                                        r.get('managed')) for i,r in index.items()))
            if getattr(type(c.store),'moves169',False):
                import moves169
                self.revision+=(tuple((r['id'],r['state']) for r in moves169.requests(c.store)),)
            if getattr(type(c.store),'roles17',False):
                self.revision+=(tuple(sorted(c.store.read_roles().items())),)
            states=c.store.states()
            mail=monitor98.receipts(c.store)
        for page in pages:
            try:
                state=page.evaluate("""()=> {
                    if(!document.querySelector('[data-app-action-sidebar-scroll]'))return null;
                    const root=document.querySelector('#p95-tools')?.shadowRoot;
                    return {mounted:!!(root&&window.__p95&&window.__update99),
                        editing:!!root?.querySelector('dialog[open]'),pending:!!window.__p95?.request,
                        current:window.__p95?.current()};
                }""")
                if not state:continue
                if hasattr(type(c),'project_tick'):
                    try:c.project_tick(page,refresh,index if refresh else None)
                    except Exception as exc:
                        if not getattr(self,'project_warning',False):
                            print('项目页暂不可用',type(exc).__name__,str(exc)[:120],flush=True)
                            self.project_warning=True
                if state['pending']:
                    p98.pending(page,c)
                    self.refresh=0
                    continue
                if not state['mounted'] or (not state['editing'] and self.versions.get(page)!=self.revision):
                    p98.setup(page,c.store)
                    self.versions[page]=self.revision
                if refresh:
                    page.evaluate('a=>window.__update99?.(...a)',[states,mail])
                    reason=c.notices.pop(state['current'],None)
                    if reason:page.evaluate('s=>window.__p95.notice(s)',reason)
            except Error:
                self.versions.pop(page,None)
            except Exception as exc:
                print('P11 窗口增强暂不可用',type(exc).__name__,flush=True)
        return pages

def window(c,url,check=None):
    host11.seed(host11.ROOT,host11.HOME,host11.BASE/'desktop/codex')
    pw=sync_playwright().start()
    ctx=host11.launch(pw,p98.launcher.discover()/'ChatGPT.exe',host11.ROOT,url)
    windows=Windows(c)
    if not ctx.pages:ctx.wait_for_event('page',timeout=30000)
    label=getattr(c,'version_label','P12' if hasattr(c,'process_one') else 'P11.6')
    print(label,'等待原生窗口，首次启动可能需要完成引导。按 Q 退出。',flush=True)
    started=time.monotonic()
    announced=warned=False
    quitting=False
    while True:
        if msvcrt.kbhit() and msvcrt.getwch().lower()=='q':
            quitting=True
            if c.busy or c.questions:print('正在等待任务与审批完成。',flush=True)
        if quitting and not c.busy and not c.questions:break
        if c.proc.poll() is not None:raise RuntimeError('server stopped')
        if not ctx.pages:break
        try:
            pages=windows.tick(ctx)
            if windows.versions and not announced:
                print(label,'侧栏已加载。右键菜单可创建子会话，Alt + 右键直接创建。',flush=True)
                announced=True
            if not announced and not warned and time.monotonic()-started>45:
                state=pages[0].evaluate(PROBE) if pages else {}
                stage=('尚未完成原生服务握手。' if not c.ready.is_set() else
                       '欢迎页正在等待焦点，请点击窗口。' if state.get('splash') and not state.get('focus') else
                       '欢迎动画仍在加载。' if state.get('splash') else
                       '服务已连接，等待原生侧栏或首次引导。')
                print(label,stage,flush=True)
                warned=True
            (pages or ctx.pages)[0].wait_for_timeout(300)
        except (Error,IndexError):
            if not ctx.pages:break
    if ctx.pages:
        print('正在退出',label,'。请等待启动终端关闭后再打开其他版本。',flush=True)
        ctx.close()

if __name__=='__main__':
    if sys.argv[1:]==['--check']:
        p98.launcher.check('P11.6')
        print('P11.6 ready',len(host11.read_view(host11.HOME)),'project/display keys available')
    elif sys.argv[1:]==['--window']:
        try:p98.run(desktop=Desktop,host=window)
        except Exception as exc:
            import traceback
            print('P11 启动或运行失败',type(exc).__name__,[(os.path.basename(f.filename),f.lineno) for f in traceback.extract_tb(exc.__traceback__)][-6:],flush=True)
            os._exit(1)
        os._exit(0)
    else:sys.exit(p98.supervise(__file__))
