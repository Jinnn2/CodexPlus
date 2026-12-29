"""Windows-only lab for a second stock Desktop. No OS URL activation or shared profiles."""
from pathlib import Path
import json, os, subprocess, sys, threading


def launch(exe,root,url,extra=(),ui=False):
    assert (root/'p92-lab').is_file()
    appdata=root/'profile'
    user=root/'user'
    keys=['SYSTEMROOT','WINDIR','SYSTEMDRIVE','PATH','COMSPEC','PATHEXT','PROCESSOR_ARCHITECTURE','PROGRAMFILES',
          'PROGRAMFILES(X86)','PROGRAMDATA','COMMONPROGRAMFILES','NUMBER_OF_PROCESSORS','LANG','OS','USERNAME']
    env={k:os.environ[k] for k in keys if k in os.environ}
    env.update(USERPROFILE=str(user),HOME=str(user),LOCALAPPDATA=str(user/'AppData/Local'),APPDATA=str(user/'AppData/Roaming'),
               TMP=str(user/'AppData/Local/Temp'),TEMP=str(user/'AppData/Local/Temp'),CODEX_HOME=str(root/'codex'),
               CODEX_ELECTRON_USER_DATA_PATH=str(appdata),CODEX_APP_SERVER_WS_URL=url)
    for k in ['CODEX_HOME','CODEX_ELECTRON_USER_DATA_PATH','APPDATA','LOCALAPPDATA','TEMP']:
        Path(env[k]).mkdir(parents=True,exist_ok=True)
    for name in ('Documents','Desktop','Downloads'):
        (user/name).mkdir(exist_ok=True)
    info=subprocess.STARTUPINFO()
    info.dwFlags|=subprocess.STARTF_USESHOWWINDOW
    info.wShowWindow=0
    if ui:
        from playwright.sync_api import sync_playwright
        pw=sync_playwright().start()
        return pw.chromium.launch_persistent_context(str(appdata),headless=False,executable_path=str(exe),env=env,
            args=['--no-first-run','--disable-background-networking'],chromium_sandbox=True,
            ignore_default_args=['about:blank','--no-startup-window'],timeout=12000,no_viewport=True)
    return subprocess.Popen([str(exe),'--user-data-dir='+str(appdata),'--no-first-run','--disable-background-networking',*extra],
        cwd=root,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=(root/'lab-stderr.log').open('ab'),startupinfo=info)

def owner():
    sys.stdout.reconfigure(encoding='utf-8')
    import win32job as job,win32api
    # Assign only this disposable helper and its descendants, before starting the lab app.
    handle=job.CreateJobObject(None,'C1-P92-'+str(os.getpid()))
    info=job.QueryInformationJobObject(handle,job.JobObjectExtendedLimitInformation)
    info['BasicLimitInformation']['LimitFlags']|=job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    job.SetInformationJobObject(handle,job.JobObjectExtendedLimitInformation,info)
    job.AssignProcessToJobObject(handle,win32api.GetCurrentProcess())
    exe=Path(sys.argv[2]);root=Path(sys.argv[3]);url=sys.argv[4]
    assert exe.name=='ChatGPT.exe' and url.startswith('ws://127.0.0.1:')
    extra=[]
    if len(sys.argv)>5:
        import uuid
        tid=str(uuid.UUID(sys.argv[5]))
        assert (root/'thread-id').read_text()==tid
        extra=['codex://threads/'+('wake/' if '--wake' in sys.argv else '')+tid]
    if '--ui' in sys.argv:
        try:
            context=launch(exe,root,url,extra,True)
            print('lab UI ready',flush=True)
            for line in sys.stdin:
                if line.startswith('p92-finished-'):
                    page.get_by_text(line.strip(),exact=False).first.wait_for(timeout=5500)
                    page.get_by_text('reply-4',exact=True).first.wait_for(timeout=3500)
                    print('PASS live marker and reply visible',flush=True)
                    (root/'visible').touch()
                    break
                if line.strip()!='ui':break
                for page in context.pages:
                    if not page.url.startswith('app:'):continue
                    for _ in range(16):
                        if page.get_by_text('工程',exact=True).is_visible():break
                        page.wait_for_timeout(450)
                    if '选择您的工作类型' in page.locator('body').inner_text():
                        page.get_by_text('工程',exact=True).click(timeout=3000)
                        page.wait_for_timeout(450)
                        if page.get_by_text('继续',exact=True).is_enabled():
                            page.get_by_text('继续',exact=True).click(timeout=3000)
                        page.wait_for_timeout(4500)
                    for _ in range(13):
                        if page.locator("[data-app-action-sidebar-thread-row]").count()>=3:break
                        skip=page.get_by_text('跳过',exact=True)
                        if skip.count()!=1 or not skip.is_visible() or not skip.is_enabled():
                            page.wait_for_timeout(900)
                            continue
                        if '便条' not in page.locator('body').inner_text() and '电子表格' not in page.locator('body').inner_text():break
                        skip.press('Enter',timeout=2000)
                        page.wait_for_timeout(1500)
                    page.locator("[data-app-action-sidebar-thread-row]").nth(2).wait_for(timeout=5500)
                    print('lab UI',page.url.partition(':')[0],page.evaluate("""()=>({
                      state:document.readyState,buttons:Array.from(document.querySelectorAll('button')).slice(-7).map(x=>x.innerText.slice(0,14)),
                      sidebars:document.querySelectorAll('[data-app-action-sidebar-scroll]').length,
                      rows:document.querySelectorAll('[data-app-action-sidebar-thread-row]').length,
                      turns:document.querySelectorAll('[data-turn-key]').length,
                      testThread:document.body.innerText.includes('P92-'),
                      signedOut:!!document.body.innerText.match(/Sign in|登录|Log in/i)
                    })"""),flush=True)
                    ids=json.loads((root/'ids').read_text())
                    rows=page.locator('[data-app-action-sidebar-thread-row]')
                    here=Path(__file__).parent
                    logic=(here.parent/'sidebar-tree.mjs').read_text(encoding='utf8')
                    adapter=(here/'adapter.mjs').read_text(encoding='utf8').split("from '../sidebar-tree.mjs';",1)[1]
                    tree=page.evaluate_handle('ids=>{'+(logic+'\n'+adapter).replace('export function','function')+"""
                        const rs=[...document.querySelectorAll('[data-app-action-sidebar-thread-row]')];
                        const row=rs.find(r=>identify(r)===ids[0]);
                        if(!row)return 'no match';
                        const list=row.closest('[role=listitem]')?.parentElement;
                        if(!list)return 'no list';
                        const a=enhance(list,new Map([[ids[1],ids[0]],[ids[2],ids[1]]]));
                        const counts=()=>[...list.querySelectorAll('[data-p9-row]')].filter(r=>r.getClientRects().length).length;
                        const v=[counts()];
                        for(const i of [1,0,0,1]){
                            list.querySelector('[data-p9-row="'+ids[i]+'"] > .p9-toggle')?.click();
                            v.push(counts());
                        }
                        return {a,list,v};
                    }""",ids)
                    for state in ('expanded','collapsed'):
                        box=page.locator('[data-p9-row]').first.locator('..')
                        assert box.locator('[data-p9-row]').count()==3
                        assert all(s.startswith('P92-') for s in box.inner_text().strip().splitlines() if s and len(s)>10)
                        box.screenshot(path=str(here/('p92-'+state+'.png')),timeout=2600)
                        box.locator('[data-p9-row="'+tid+'"] > .p9-toggle').click(timeout=2200)
                    out=tree.evaluate("""({a,list,v})=>{a.dispose();v.push(list.querySelectorAll('[data-p9-row],.p9-toggle').length);return v}""")
                    print('tree',out,flush=True)
                    if out==[3,2,1,2,3,0]:(root/'tree-ok').touch()
                    rows.filter(has_text='P92-').first.wait_for(timeout=2500)
                    page.locator('[data-app-action-sidebar-thread-id$="'+tid+'"]').first.click(timeout=3500)
                    page.wait_for_timeout(1900)
                    (root/'ui-finished').touch()
        except Exception as ex:
            print('UI lab failed',type(ex).__name__,flush=True)
            if type(ex).__name__=='TimeoutError' and 'Locator.' in str(ex)[:20]:print(str(ex)[:350],flush=True)
            (root/'lab-exit').touch()
        os._exit(0)
    app=launch(exe,root,url,extra)
    def wait_exit():
        (root/'lab-exit').write_text(str(app.wait()))
    threading.Thread(target=wait_exit,daemon=True).start()
    print('isolated pid',app.pid,flush=True)
    for line in sys.stdin:
        if line.strip()=='status':
            print('exit',app.poll(),'processes',job.QueryInformationJobObject(handle,job.JobObjectBasicAccountingInformation)['ActiveProcesses'],flush=True)
        else:break
    # The job handle is held only in this process.
    os._exit(0)

if __name__=='__main__':
    if __debug__ and sys.argv[1:2]==['owner']:owner()
    else:raise SystemExit('Use desktop_connect.py')
