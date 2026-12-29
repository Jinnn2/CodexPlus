"""P11 Electron host. Keep native Windows paths; isolate Electron state."""
import contextlib,json,os,sqlite3
from pathlib import Path
from projects98 import KEYS
from store98 import BASE,HOME

ROOT=BASE/'desktop11'
DB='.codex-global-state.sqlite'
DISPLAY=('project-appearances','sidebar-project-thread-orders','electron-main-window-bounds',
         'electron-initial-follow-up-queue-mode')

def read_view(home):
    file=home/DB
    if not file.is_file():return {}
    with contextlib.closing(sqlite3.connect(file.as_uri()+'?mode=ro',uri=True)) as db:
        keys=KEYS+DISPLAY
        return dict(db.execute("select key,value from settings where scope='global' and key in ("+
                               ','.join('?' for _ in keys)+')',keys))

SCHEMA='CREATE TABLE settings(scope TEXT NOT NULL,key TEXT NOT NULL,value TEXT NOT NULL,PRIMARY KEY(scope,key)) WITHOUT ROWID'
LEGACY='.codex-global-state.json'

def legacy_values(home):
    file=home/LEGACY
    if not file.exists():return {}
    if file.resolve()!=file or file.stat().st_nlink!=1:raise ValueError('Unsafe Desktop state file')
    data=json.loads(file.read_text('utf8'))
    if not isinstance(data,dict):raise ValueError('Invalid Desktop preferences')
    return data

def migrate(db,view,legacy):
    # Match Desktop v1 scope layout. Keep any project added in the JSON
    # fallback while the malformed seed was being ignored.
    values={k:json.loads(v) for k,v in view.items()}
    for key,value in legacy.items():
        if key not in KEYS or key not in values:
            values[key]=value
        elif not value:
            continue
        elif key in ('project-order','projectless-thread-ids'):
            values[key]=list(dict.fromkeys(value+values[key]))
        elif key==KEYS[-1]:
            for host,ids in value.items():
                values[key].setdefault(host,{}).update(ids)
        else:
            values[key].update(value)
    for tid in legacy.get('projectless-thread-ids',[]):
        for k in KEYS[2:4]:values.get(k,{}).pop(tid,None)
    if legacy.get('thread-project-assignments') and 'projectless-thread-ids' in values:
        values['projectless-thread-ids']=[i for i in values['projectless-thread-ids']
            if i not in legacy['thread-project-assignments']]
    rows=[]
    for key,value in values.items():
        if key=='electron-persisted-atom-state' or key.startswith('electron-owner-atoms:'):
            scope='atom' if key=='electron-persisted-atom-state' else key
            if not isinstance(value,dict):raise ValueError('Unexpected Desktop atom format')
            rows.extend((scope,k,json.dumps(v,ensure_ascii=False)) for k,v in value.items())
            value={}
        rows.append(('global',key,json.dumps(value,ensure_ascii=False,separators=(',',':'))))
    db.executemany('insert or replace into settings(scope,key,value) values(?,?,?)',rows)
    db.execute('pragma user_version=1')
    return len(values.get('local-projects',{}))

def seed(root,original,previous):
    dest=root/'codex'/DB
    if dest.resolve()!=dest or (dest.exists() and dest.stat().st_nlink!=1) or any(
            dest.resolve()==(h/DB).resolve() or
            (dest.exists() and (h/DB).exists() and dest.samefile(h/DB)) for h in (original,previous)):
        raise ValueError('Profile overlaps source')
    if dest.exists():
        # Only upgrade our own failed bootstrap. Never rewrite a native database.
        with contextlib.closing(sqlite3.connect(dest)) as db,db:
            if db.execute('pragma user_version').fetchone()[0]!=0:return
            db.execute('BEGIN IMMEDIATE')
            if db.execute('pragma user_version').fetchone()[0]!=0:return
            schemas=db.execute("select sql from sqlite_master where name not like 'sqlite_%'").fetchall()
            if schemas!=[(SCHEMA,)]:return
            rows=db.execute('select scope,key,value from settings').fetchall()
            if not rows or any(scope!='global' or k not in KEYS+DISPLAY for scope,k,v in rows):return
            view={k:v for _,k,v in rows}
            count=migrate(db,view,legacy_values(dest.parent))
        print('已修复独立窗口项目视图，项目数',count,flush=True)
        return
    old=read_view(previous)
    stock=read_view(original)
    projects=old if json.loads(old.get('local-projects','{}')) else stock
    settings={k:projects[k] for k in KEYS if k in projects}
    settings.update({k:old.get(k,stock.get(k)) for k in DISPLAY if k in old or k in stock})
    if not settings:return
    legacy=legacy_values(dest.parent)
    dest.parent.mkdir(parents=True,exist_ok=True)
    with contextlib.closing(sqlite3.connect(dest)) as db,db:
        db.execute('BEGIN IMMEDIATE')
        db.execute(SCHEMA)
        migrate(db,settings,legacy)

def launch(pw,exe,root,url,*,test_env=None,home=None):
    profile=root/'profile'
    codex=home or root/'codex'
    for path in (profile,codex):path.mkdir(parents=True,exist_ok=True)
    env=dict(test_env) if test_env is not None else {k:v for k,v in os.environ.items()
        if not k.upper().startswith(('CODEX','OPENAI_','ELECTRON_','NODE_OPTIONS'))}
    env.update(CODEX_HOME=str(codex),CODEX_ELECTRON_USER_DATA_PATH=str(profile))
    if url:env['CODEX_APP_SERVER_WS_URL']=url
    return pw.chromium.launch_persistent_context(str(profile),executable_path=str(exe),
        # Playwright otherwise emulates light mode and unrestricted animation,
        # even when its Chromium command-line defaults have been removed.
        color_scheme='null',reduced_motion='null',forced_colors='null',contrast='null',
        headless=False,env=env,ignore_default_args=True,no_viewport=True,timeout=45000,
        args=['--user-data-dir='+str(profile),'--remote-debugging-pipe'])
