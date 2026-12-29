"""P22 window loop. Preserve existing UI state and use the native Windows singleton path."""
import os,sys,time
from pathlib import Path
from unittest.mock import patch
import desktop22,approval16,p11,p98,host11
from playwright.sync_api import sync_playwright,Error
from playwright._impl import _transport

def run(app,handle,enabled,status):
    desktop22.Desktop.dispatch_job=staticmethod(approval16.sender(handle))
    def window(c,url,check):
        if not enabled():return
        host11.seed(host11.ROOT,host11.HOME,host11.BASE/'desktop/codex')
        ui=host11.ROOT/'codex'
        profile=Path(os.environ['APPDATA'])/'Codex/web/Codex'
        ui.mkdir(parents=True,exist_ok=True)
        profile.mkdir(parents=True,exist_ok=True)
        exe,cli=_transport.compute_driver_executable()
        if not Path(cli).samefile(Path(exe).parent/'package/cli.js'):raise ValueError('Unsupported driver')
        shim=Path(__file__).with_name('display.cjs')
        with patch.object(_transport,'compute_driver_executable',return_value=(exe,str(shim))):
            pw=sync_playwright().start()
        env={k:v for k,v in os.environ.items() if not k.upper().startswith(('CODEX','OPENAI_','ELECTRON_','NODE_OPTIONS'))}
        env.update(CODEX_HOME=str(ui),CODEX_APP_SERVER_WS_URL=url,CODEX_ELECTRON_USER_DATA_PATH=str(profile))
        ctx=pw.chromium.launch_persistent_context(str(profile),executable_path=str(app/'ChatGPT.exe'),
            env=env,headless=False,ignore_default_args=True,no_viewport=True,timeout=45000,
            color_scheme='null',reduced_motion='null',forced_colors='null',contrast='null',
            args=['--user-data-dir='+str(profile),'--remote-debugging-pipe'])
        if not c.ready.wait(18):
            status('relay-unavailable')
            raise RuntimeError('Desktop handshake failed')
        windows=p11.Windows(c)
        if not ctx.pages:ctx.wait_for_event('page',timeout=30000)
        announced=False
        next_check=0
        while ctx.pages and c.proc.poll() is None:
            try:
                if time.monotonic()>=next_check:
                    next_check=time.monotonic()+3
                    if not enabled():
                        status('disabled-waiting-for-normal-exit')
                        # No external shutdown. The user owns the open window.
                        break
                pages=windows.tick(ctx)
                if not announced and windows.versions and c.ready.is_set():
                    # Project controls are attached on a refresh after the sidebar exists.
                    if any(p in windows.versions and p.locator('#home19').count()==1 for p in pages):
                        announced=True
                        status('ready')
                    else:
                        windows.refresh=0
                (pages or ctx.pages)[0].wait_for_timeout(300)
            except (Error,IndexError):
                if not ctx.pages:break
        while ctx.pages and c.proc.poll() is None:
            try:ctx.pages[0].wait_for_timeout(500)
            except (IndexError,Error):
                if not ctx.pages:break
    p98.run(desktop=desktop22.Desktop,host=window)
