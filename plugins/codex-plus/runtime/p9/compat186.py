"""Read-only package contract check, usable before enabling any login task."""
import json,mmap,os,re,subprocess,tempfile
from pathlib import Path
from xml.etree import ElementTree

FAMILIES={'26.1218'}
TESTED={'26.1218.6710.0','26.1218.14179.0'}
MARKERS={
    'app.asar':('CODEX_APP_SERVER_WS_URL','CODEX_ELECTRON_USER_DATA_PATH','requestSingleInstanceLock'),
    'webview.asar':('data-app-action-sidebar-scroll','data-app-action-sidebar-project-id',
        'data-thread-title-trigger','data-sidebar-archive-thread-id',
        *('data-app-action-sidebar-thread-'+k for k in ('row','host-id','id','kind','pinned','active')))}
RPC={'initialize','thread/start','thread/resume','thread/read','thread/name/set','thread/archive',
     'thread/queue/add','thread/queue/list','turn/start','turn/steer','turn/interrupt',
     'project/list','plugin/list','plugin/install','plugin/uninstall','marketplace/add','mcpServerStatus/list'}
FIELDS={'TurnStartParams':{'threadId','additionalContext','input','clientUserMessageId'},
        'ThreadResumeParams':{'threadId','excludeTurns'},'ThreadStartParams':{'cwd','historyMode','developerInstructions'}}

class Incompatible(ValueError):pass

def family(version):
    if not re.fullmatch(r'[0-9]+(?:\.[0-9]+){3}',version) or '.'.join(version.split('.')[:2]) not in FAMILIES:
        raise Incompatible('Outside supported family: '+version)
    return 'tested' if version in TESTED else 'capability-checked'

def markers(resources):
    for name,keys in MARKERS.items():
        with (resources/name).open('rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as data:
            missing=[k for k in keys if data.find(k.encode())<0]
        if missing:raise Incompatible(name+' lacks '+', '.join(missing))

def schema(folder):
    def read(key):return json.loads((folder/(key+'.json')).read_text('utf8'))
    verbs={k for row in read('ClientRequest')['oneOf'] for k in row['properties']['method']['enum']}
    if RPC-verbs:raise Incompatible('Missing methods: '+', '.join(sorted(RPC-verbs)))
    for name,fields in FIELDS.items():
        missing=fields-set(read('v2/'+name)['properties'])
        if missing:raise Incompatible(name+' lacks '+', '.join(sorted(missing)))

def check(app,version):
    level=family(version)
    manifest=ElementTree.parse(app.parent/'AppxManifest.xml')
    ident=manifest.find('{*}Identity')
    if (ident is None or ident.get('Version')!=version or ident.get('Name')!='OpenAI.Codex'
            or ident.get('ProcessorArchitecture')!='x64'):
        raise Incompatible('Unexpected AppX identity or architecture')
    target=next((n for n in manifest.iter() if n.tag.endswith('}Application') and n.get('Id')=='App'),None)
    if target is None or not (app.parent/target.get('Executable')).samefile(app/'ChatGPT.exe'):
        raise Incompatible('Unexpected Desktop entry')
    resources=app/'resources'
    markers(resources)
    with tempfile.TemporaryDirectory(prefix='cp-schema-') as tmp:
        env={k:v for k,v in os.environ.items() if k.upper() in
             'SYSTEMROOT WINDIR PATH COMSPEC PATHEXT PROGRAMFILES PROGRAMDATA USERNAME SYSTEMDRIVE OS'.split()}
        env.update({k:tmp for k in ('HOME','USERPROFILE','CODEX_HOME','APPDATA','LOCALAPPDATA','TMP','TEMP')})
        subprocess.run([resources/'codex.exe','app-server','generate-json-schema','--experimental','--out',tmp],
            cwd=tmp,env=env,capture_output=True,check=True,timeout=18,creationflags=subprocess.CREATE_NO_WINDOW)
        schema(Path(tmp))
    return level
