"""Per-user installation for the local Codex+ plugin. No UI or session database writes."""
import hashlib,json,os,subprocess,sys,tomllib,uuid,contextlib,msvcrt,time
from pathlib import Path

VERSION='0.18.6'
FAMILY='codexplus-local'
NAME='codex-plus'
KEY=NAME+'@'+FAMILY
BUNDLE=Path(__file__).resolve().parent
HOME=BUNDLE.parents[4]
STATE=Path(os.environ['LOCALAPPDATA'])/'CodexPlus-Login'
START=Path(os.environ['APPDATA'])/'Microsoft/Windows/Start Menu/Programs/Startup'
LINK=START/'CodexPlus.lnk'
STAMP=STATE/'owner.json'
PYW=Path(sys.executable).with_name('pythonw.exe')
FLAGS=subprocess.CREATE_NO_WINDOW

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def enabled(home):
    cfg=tomllib.loads((home/'config.toml').read_text('utf-8-sig'))
    return cfg.get('plugins',{}).get(KEY,{}).get('enabled') is True

def source(home):
    return home/'plugins/cache'/FAMILY/NAME/VERSION

def validate():
    if (BUNDLE!=source(HOME) or HOME!=Path.home()/'.codex'
        or not PYW.is_file() or sys.version_info<(3,11)
        or Path(os.environ['APPDATA'])!=HOME.parent/'AppData/Roaming'
        or Path(os.environ['LOCALAPPDATA'])!=HOME.parent/'AppData/Local'
        or not STATE.is_absolute() or not START.is_absolute()):
        raise ValueError('Unsupported plugin scope or Python')
    if not enabled(HOME):raise ValueError('Plugin not enabled')
    manifest=json.loads((BUNDLE/'plugin.json').read_text('utf8'))
    if manifest.get('name')!=NAME or manifest.get('version')!=VERSION:
        raise ValueError('Unexpected plugin version')

def layout():
    for f in (STATE,LINK,STAMP,STATE/'login.py',STATE/'guard'):
        if f.resolve()!=f:raise ValueError('Unexpected redirect')
    STATE.mkdir(exist_ok=True)
    START.mkdir(parents=True,exist_ok=True)

@contextlib.contextmanager
def lock():
    layout()
    with (STATE/'guard').open('a+b') as guard:
        guard.seek(0)
        msvcrt.locking(guard.fileno(),msvcrt.LK_LOCK,1)
        try:yield
        finally:
            guard.seek(0)
            msvcrt.locking(guard.fileno(),msvcrt.LK_UNLCK,1)

def save_json(file,data):
    temp=file.with_name(uuid.uuid4().hex+'.tmp')
    try:
        temp.write_text(json.dumps(data,ensure_ascii=False),'utf8')
        temp.replace(file)
    finally:temp.unlink(missing_ok=True)

def register():
    validate()
    if not Path(sys.executable).with_name('python314._pth').exists():
        import site
        site.addsitedir(site.getusersitepackages())
    sys.path.insert(0,str(BUNDLE/'runtime/p9'))
    import runtime99
    runtime99.discover()
    with lock():
        target=STATE/'login.py'
        prior=json.loads(STAMP.read_text('utf8')) if STAMP.exists() else {}
        if LINK.exists() and prior.get('lnk')!=digest(LINK):raise ValueError('Shortcut conflict')
        if target.exists() and prior.get('script')!=digest(target):raise ValueError('Host conflict')
        if prior and prior.get('home')!=str(HOME):raise ValueError('Different profile')
        if (LINK.exists() and target.exists() and prior.get('version')==VERSION
                and prior.get('index')==digest(BUNDLE/'inventory.json')
                and prior.get('python')==str(PYW) and digest(target)==digest(BUNDLE/'login.py')):
            return 'ready'
        tmp=STATE/(uuid.uuid4().hex+'.lnk')
        py=STATE/(uuid.uuid4().hex+'.py')
        try:
            py.write_bytes((BUNDLE/'login.py').read_bytes())
            env=dict(os.environ,CP_LINK=str(tmp),CP_EXE=str(PYW),CP_OWNER=str(STATE),
                     CP_ARGS=subprocess.list2cmdline(['-I','-B','-X','utf8',str(target)]))
            shell=Path(os.environ['SYSTEMROOT'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
            command="""$ErrorActionPreference='Stop'
$s=New-Object -ComObject WScript.Shell
$l=$s.CreateShortcut($env:CP_LINK)
$l.TargetPath=$env:CP_EXE
$l.Arguments=$env:CP_ARGS
$l.WorkingDirectory=$env:CP_OWNER
$l.Description='Codex+ local plugin - start enhanced Desktop at sign-in'
$l.Save()
$r=$s.CreateShortcut($env:CP_LINK)
if($r.TargetPath -ne $env:CP_EXE -or $r.Arguments -ne $env:CP_ARGS){throw 'shortcut mismatch'}
"""
            subprocess.run([shell,'-NoProfile','-NonInteractive','-Command',command],
                env=env,capture_output=True,check=True,timeout=10,creationflags=FLAGS)
            if not enabled(HOME):raise ValueError('Plugin no longer enabled')
            # Never replace an unrecognized shortcut.
            if LINK.exists() and digest(LINK)!=prior.get('lnk'):raise ValueError('Shortcut changed')
            py.replace(target)
            save_json(STAMP,dict(home=str(HOME),version=VERSION,python=str(PYW),
                                  script=digest(target),lnk=digest(tmp),index=digest(BUNDLE/'inventory.json')))
            if LINK.exists():tmp.replace(LINK)
            else:tmp.rename(LINK)
            return 'installed'
        finally:
            tmp.unlink(missing_ok=True)
            py.unlink(missing_ok=True)

def main():
    result='not initialized'
    for raw in sys.stdin.buffer:
        request=json.loads(raw)
        if 'id' not in request:continue
        method=request.get('method')
        params=request.get('params') or {}
        reply=dict(jsonrpc='2.0',id=request['id'])
        if method=='initialize':
            try:result=register()
            except Exception as exc:
                result='setup failed: '+type(exc).__name__
                if type(exc).__name__=='Incompatible':result+=' '+str(exc)
            reply['result']=dict(protocolVersion=params.get('protocolVersion','2025-06-18'),
                capabilities={'tools':{}},serverInfo=dict(name='codexplus_setup',version=VERSION))
        elif method=='tools/list':
            reply['result']=dict(tools=[dict(name='login_status',description='只读检查 Codex+ 登录启动项和最近启动结果。',
                annotations=dict(readOnlyHint=True),inputSchema=dict(type='object',properties={},additionalProperties=False))])
        elif method=='tools/call' and params.get('name')=='login_status':
            state=STATE/'last.json'
            info=dict(version=VERSION,setup=result,shortcut=LINK.is_file(),last=json.loads(state.read_text('utf8')) if state.is_file() else None)
            reply['result']=dict(content=[dict(type='text',text=json.dumps(info))])
        elif method=='ping':reply['result']={}
        else:reply['error']=dict(code=-32601,message='Unknown method')
        print(json.dumps(reply),flush=True)

if __name__=='__main__':main()
