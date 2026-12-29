"""Codex+ per-user startup. Never close or attach to an existing application."""
from pathlib import Path
import sys,os,hashlib,json,subprocess,site,tomllib,time,uuid

HERE=Path(__file__).resolve().parent
INFO=HERE/'owner.json'
HOME=Path.home()/'.codex'
LINK=Path(os.environ['APPDATA'])/'Microsoft/Windows/Start Menu/Programs/Startup/CodexPlus.lnk'
KEY='codex-plus@codexplus-local'
VERSION='0.18.6'
BUNDLE=HOME/'plugins/cache/codexplus-local/codex-plus'/VERSION
RUNTIME=BUNDLE/'runtime'

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def status(value):
    f=HERE/(uuid.uuid4().hex+'.tmp')
    f.write_text(json.dumps(dict(status=value,at=int(time.time()),version=VERSION)),'utf8')
    f.replace(HERE/'last.json')

def enabled():
    if not (HOME/'config.toml').is_file():return False
    data=tomllib.loads((HOME/'config.toml').read_text('utf-8-sig'))
    return data.get('plugins',{}).get(KEY,{}).get('enabled') is True and (BUNDLE/'plugin.json').is_file()

def existing():
    ps=Path(os.environ['SYSTEMROOT'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    cmd="""$ErrorActionPreference='Stop'
$s=(Get-Process -Id $PID).SessionId
@(Get-Process | Where-Object { $_.SessionId -eq $s -and $_.ProcessName -eq 'ChatGPT' }).Count
"""
    return int(subprocess.check_output([ps,'-NoProfile','-NonInteractive','-Command',cmd],
             timeout=15,creationflags=subprocess.CREATE_NO_WINDOW))!=0

def validate():
    if HERE!=Path(os.environ['LOCALAPPDATA'])/'CodexPlus-Login':raise ValueError('Wrong location')
    rec=json.loads(INFO.read_text('utf8'))
    if (rec['home']!=str(HOME) or rec['version']!=VERSION or rec['script']!=digest(Path(__file__))
        or not Path(rec['python']).samefile(sys.executable)):raise ValueError('Wrong owner')
    if not enabled():
        if LINK.is_file() and LINK.resolve()==LINK and digest(LINK)==rec['lnk']:LINK.unlink()
        status('disabled')
        return False
    index=BUNDLE/'inventory.json'
    if digest(index)!=rec['index']:raise ValueError('Bundle changed')
    for name,h in json.loads(index.read_text('utf8')).items():
        path=BUNDLE/name
        if not path.resolve().is_relative_to(BUNDLE) or digest(path)!=h:raise ValueError('Package mismatch')
    if os.environ.get('CODEX_HOME') and Path(os.environ['CODEX_HOME']).resolve()!=HOME:
        raise ValueError('Different Codex home')
    cfg=tomllib.loads((HOME/'config.toml').read_text('utf-8-sig'))
    if cfg.get('sqlite_home') and Path(cfg['sqlite_home']).resolve()!=HOME:raise ValueError('Unsupported sqlite home')
    if cfg.get('mcp_servers',{}).get('c1_sessions',{}).get('enabled') is False:raise ValueError('Server disabled')
    return True

def main():
    if not validate():return
    if len(sys.argv)==1 and existing():
        status('existing-desktop-skipped')
        return
    if not Path(sys.executable).with_name('python314._pth').exists():
        site.addsitedir(site.getusersitepackages())
    sys.path[:0]=[str(RUNTIME/x) for x in ('p22','p21','p9')]+[str(BUNDLE)]
    import runtime99,approval16,store98,host185
    try:app=runtime99.discover()
    except runtime99.compat186.Incompatible:
        status('incompatible-keep-stock')
        return
    if store98.HOME!=HOME:raise ValueError('Profile mismatch')
    if len(sys.argv)==3 and sys.argv[1]=='--window':
        host185.run(app,int(sys.argv[2]),enabled,status)
    elif len(sys.argv)==1:
        guard=runtime99.win32event.CreateMutex(None,False,r'Local\CodexPlus.P98.Workspace')
        if runtime99.win32api.GetLastError()==183 or existing():
            status('existing-host-skipped')
            return
        status('starting')
        store=store98.Store()
        child,reader=approval16.open_window(str(Path(__file__).resolve()))
        try:
            code=approval16.watch(child,reader,store)
            if code:status('host-failed')
            elif not enabled():validate()
            else:status('exited')
        finally:
            if child.poll() is None:child.wait()
    else:raise ValueError('Unknown mode')

if __name__=='__main__':
    try:main()
    except Exception as e:
        status('error-'+type(e).__name__)
        raise
