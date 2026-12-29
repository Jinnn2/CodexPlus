"""Expose only local project metadata to the dedicated P98 Electron profile."""
import contextlib,json,sqlite3
from store98 import HOME,BASE

KEYS=('local-projects','project-order','thread-project-assignments','thread-project-membership-host-ids',
      'projectless-thread-ids','app-server-project-id-by-legacy-project-id-by-host')


def project_view(settings,projects):
    host='local:'+str(HOME)
    legacy=settings.get('local-projects',{})
    oldmap=settings.get(KEYS[-1],{}).get(host,{})
    names={v:k for k,v in oldmap.items()}
    rows={}
    mapping={}
    for p in projects:
        roots=[r['path'] for r in p['roots']]
        if not roots:continue
        key=names.get(p['id'],p['id'])
        row=legacy.get(key,{})
        rows[key]=dict(id=key,name=p['name'],rootPaths=roots,
                       createdAt=row.get('createdAt',p['createdAt']*1000),
                       updatedAt=row.get('updatedAt',p['updatedAt']*1000))
        mapping[key]=p['id']
    if not rows and legacy:raise ValueError('项目列表为空，保留已有的项目视图')
    order=[i for i in settings.get('project-order',[]) if i in rows]
    order.extend(i for i in rows if i not in order)
    links={i:v for i,v in settings.get(KEYS[2],{}).items()
           if v.get('projectKind')=='local' and v.get('projectId') in rows and
           settings.get(KEYS[3],{}).get(i,'local')=='local'}
    return dict(zip(KEYS,[rows,order,links,{i:'local' for i in links},
                          settings.get(KEYS[4],[]),{host:mapping}]))


def sync_projects(c,root):
    dest=root/'codex/.codex-global-state.sqlite'
    source=HOME/'.codex-global-state.sqlite'
    if dest.resolve()!=dest or root!=BASE/'desktop' or dest==source or (dest.exists() and dest.samefile(source)):
        raise ValueError('unsafe destination')
    with contextlib.closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as db:
        settings={key:json.loads(v) for key,v in db.execute(
            "select key,value from settings where scope='global' and key in (?,?,?,?,?,?)",KEYS)}
    projects=[]
    cursor=None
    while True:
        page=c.rpc('project/list',cursor=cursor,limit=100)
        projects.extend(page['data'])
        cursor=page.get('nextCursor')
        if not cursor:break
    view=project_view(settings,projects)
    dest.parent.mkdir(exist_ok=True)
    with contextlib.closing(sqlite3.connect(dest)) as db,db:
        db.execute("""CREATE TABLE IF NOT EXISTS settings (
            scope TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL,
            PRIMARY KEY (scope,key)) WITHOUT ROWID""")
        for k,v in view.items():
            db.execute("""insert into settings(scope,key,value) values ('global',?,?)
                          on conflict(scope,key) do update set value=excluded.value where value!=excluded.value""",
                       (k,json.dumps(v,ensure_ascii=False,separators=(',',':'))))
    return len(view['local-projects'])
