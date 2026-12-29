"""UI owner for the independent disposable preview."""
import json, os, sys, threading, time
from pathlib import Path
from playwright.sync_api import Error
from desktop_lab import launch

HERE = Path(__file__).resolve().parent
ROW = '[data-app-action-sidebar-thread-row]'


def sidebar_source():
    parts = [(HERE.parent/'sidebar-tree.mjs').read_text('utf8'),
             (HERE/'adapter.mjs').read_text('utf8').split("from '../sidebar-tree.mjs';",1)[1],
             (HERE/'loader.js').read_text('utf8')]
    return '\n'.join(parts).replace('export function','function')


def bundle(edges,depths=None):
    ids = list(depths) if depths else None
    return '(()=>{\n'+sidebar_source()+'\ninstall('+json.dumps(edges)+','+json.dumps(ids)+');})();'


def onboard(page,minimum=4):
    def ready():
        return (page.locator('[data-app-action-sidebar-scroll]').count() if minimum==0
                else page.locator(ROW).count()>=minimum)
    for _ in range(40):
        if ready():
            return
        if page.get_by_text('工程',exact=True).is_visible() and '选择您的工作类型' in page.locator('body').inner_text():
            page.get_by_text('工程',exact=True).click(timeout=3000)
            page.wait_for_timeout(500)
            page.get_by_text('继续',exact=True).click(timeout=3500)
            break
        page.wait_for_timeout(450)
    for _ in range(32):
        if ready():
            return
        go = page.get_by_text('前往 ChatGPT',exact=True)
        if go.is_visible() and '跳过设置' in page.locator('body').inner_text():
            go.click(timeout=3500)
            page.wait_for_timeout(1200)
            continue
        skip = page.get_by_text('跳过',exact=True)
        if skip.count()==1 and skip.is_visible() and skip.is_enabled():
            text = page.locator('body').inner_text()
            if '便条' in text or '电子表格' in text or ('欢迎使用 ChatGPT' in text and '工程' in text):
                skip.press('Enter',timeout=2000)
        page.wait_for_timeout(1100)


def verify_history(page,edges,depths,smoke):
    rows=page.locator('[data-p9-row]')
    for i in range(18):
        if rows.count()==len(depths):
            break
        more=page.get_by_text('显示更多',exact=True)
        if more.count()==1 and more.is_visible():
            more.click(timeout=2000)
        page.wait_for_timeout(450)
    print('native rows',page.locator(ROW).count(),'mounted',rows.count(),flush=True)
    actual=rows.evaluate_all("""rs=>Object.fromEntries(rs.map(r=>[r.dataset.p9Row,
        Number(r.style.getPropertyValue('--p9-depth'))]))""")
    if actual!=depths:
        raise RuntimeError('history depths differ')
    if not smoke:
        return
    parents=dict(edges)
    def descendants(tid):
        return {k for k in depths if k!=tid and ancestor(k,tid)}
    def ancestor(k,tid):
        while k in parents:
            k=parents[k]
            if k==tid:return True
        return False
    for tid in sorted(set(parents.values()),key=depths.get,reverse=True):
        button=page.locator('[data-p9-row="'+tid+'"] > .p9-toggle')
        for hidden in [descendants(tid),set()]:
            button.click(timeout=3000)
            visible=rows.evaluate_all("rs=>rs.filter(r=>r.getClientRects().length).map(r=>r.dataset.p9Row)")
            if set(visible)!=set(depths)-hidden:
                raise RuntimeError('history visibility mismatch')
    print('PASS history IDs, depths and collapse/expand',len(set(parents.values())),'branches',flush=True)


def smoke_test(page, script, edges):
    def count(n):
        page.wait_for_function('n=>[...document.querySelectorAll("[data-p9-row]")].filter(x=>x.getClientRects().length).length===n',arg=n,timeout=8000)
    def toggle(tid):
        page.locator('[data-p9-row="'+tid+'"] > .p9-toggle').click(timeout=3500)
    root, child = edges[0][1], edges[0][0]
    page.evaluate(script)
    if page.locator('.p9-toggle').count()!=2:
        raise RuntimeError('duplicate controls')
    count(4)
    toggle(child)
    count(2)
    toggle(root)
    count(1)
    page.reload(wait_until='domcontentloaded',timeout=14000)
    count(1)
    toggle(root)
    count(2)
    toggle(child)
    count(4)
    page.evaluate("window[Symbol.for('codexplus.p93')].dispose()")
    if page.locator('[data-p9-row],.p9-toggle').count():
        raise RuntimeError('incomplete disposal')
    page.evaluate(script)
    count(4)
    print('PASS 4 -> 2 -> 1 -> reload -> 1 -> 2 -> 4, dispose and reinstall',flush=True)


def run():
    from launcher import own_job
    global ui_job
    ui_job = own_job()
    app,root,url,edges,smoke,depths = json.loads(sys.stdin.readline())
    root = Path(root)
    stop = threading.Event()
    def monitor():
        sys.stdin.read()
        stop.set()
    threading.Thread(target=monitor,daemon=True).start()
    script = bundle(edges,depths)
    context = launch(Path(app)/'ChatGPT.exe',root,url,ui=True)
    context.add_init_script(script=script)
    for _ in range(60):
        page = next((p for p in context.pages if p.url.startswith('app:')),None)
        if page:
            break
        time.sleep(.15)
    if not page:
        raise RuntimeError('no app page')
    page.evaluate(script)
    print('原版窗口已连接，等待临时项目加载。',flush=True)
    onboard(page)
    if depths:
        verify_history(page,edges,depths,smoke)
    else:
        page.locator('[data-p9-row]').nth(3).wait_for(state='attached',timeout=10000)
    print('会话树已挂载。仅用于预览，返回命令行按 Q 退出。',flush=True)
    (root/'ready').touch()
    if smoke and not depths:
        smoke_test(page,script,edges)
    elif not smoke:
        while not stop.is_set() and not page.is_closed():
            try:
                page.wait_for_timeout(300)
            except Error:
                if not page.is_closed():
                    raise
                break


if __name__=='__main__':
    try:
        run()
    except BaseException as exc:
        import traceback
        print('预览失败',type(exc).__name__,[(Path(f.filename).name,f.lineno) for f in traceback.extract_tb(exc.__traceback__) if Path(f.filename).parent==HERE],flush=True)
        os._exit(1)
    os._exit(0)
