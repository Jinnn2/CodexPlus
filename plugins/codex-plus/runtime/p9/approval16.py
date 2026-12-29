"""P16 background dispatch. Match native actions to actual MCP completions, never scan-and-run jobs."""
import json, os, threading, time, subprocess, sys, msvcrt, sqlite3, contextlib, re
from pathlib import Path
import monitor98, store98, policy168


def signature(args):
    return json.dumps(args,sort_keys=True,separators=(',',':'),allow_nan=False)


class NativeApproval:
    def __init__(self,send):
        self.send=send
        self.pending={}
        self.allowed=[]
        self.lock=threading.Lock()

    def request(self,key,p):
        meta=p.get('_meta') or {}
        if (p.get('serverName')!='c1_sessions' or meta.get('tool_name')!='background_start'
                or meta.get('codex_approval_kind')!='mcp_tool_call' or not p.get('turnId')):return
        with self.lock:
            self.pending[key]=(p.get('threadId'),p['turnId'],signature(meta.get('tool_params')))

    def answer(self,msg):
        if 'method' in msg or 'id' not in msg:return
        with self.lock:
            token=self.pending.pop(msg['id'],None)
            if token and (msg.get('result') or {}).get('action')=='accept' and not msg.get('error'):
                self.allowed.append(token)

    def event(self,method,p,tid):
        turn=p.get('turnId') or (p.get('turn') or {}).get('id')
        if not turn or not tid:return
        if method=='turn/completed':
            with self.lock:
                self.pending={k:v for k,v in self.pending.items() if v[:2]!=(tid,turn)}
                self.allowed=[v for v in self.allowed if v[:2]!=(tid,turn)]
            return
        item=p.get('item') or {}
        if (method!='item/completed' or item.get('type')!='mcpToolCall' or item.get('server')!='c1_sessions'
                or item.get('tool')!='background_start'):return
        args=item.get('arguments')
        token=(tid,turn,signature(args))
        with self.lock:
            explicit=token in self.allowed
            if explicit:self.allowed.remove(token)
        result=(item.get('result') or {}).get('structuredContent') or {}
        jid=result.get('job')
        if (item.get('status')!='completed' or item.get('error') or not isinstance(args,dict)
                or not isinstance(jid,str) or not re.fullmatch('[0-9a-f]{32}',jid)):return
        self.send(dict(owner=tid,turn=turn,job=jid,args=args,explicit=explicit))


def dispatch(store,record):
    with store.db() as db:
        row=db.execute("select * from jobs where job=? and state='approval'",(record['job'],)).fetchone()
    if not row:return
    args=record['args']
    if (row['owner']!=record['owner'] or row['host']!=args.get('host') or row['name']!=args.get('name')
            or signature(json.loads(row['request']))!=signature(args)):return
    argv=policy168.resolve(record)
    allowed=argv is not None
    monitor98.start_job(store,row,lambda *_:allowed,launch_argv=argv)
    if not allowed:
        with store.db() as db:
            if db.execute("select 1 from jobs where job=? and state='declined'",(row['job'],)).fetchone():
                notice='后台任务 '+row['job']+' 未启动。会话权限、执行路径或 SSH 别名未通过核验。'
                db.execute("insert or ignore into mail values(?,?,?,?,'queued',NULL,NULL,?)",
                           (row['job'],'00000000-0000-4000-8000-000000000000',row['owner'],notice,time.time()))


def supervise(entry):
    import runtime99 as launcher
    guard=launcher.win32event.CreateMutex(None,False,r'Local\CodexPlus.P98.Workspace')
    if launcher.win32api.GetLastError()==183:raise SystemExit('已有独立窗口正在运行，请先正常退出。')
    store=store98.Store()
    child,reader=open_window(entry)
    try:return watch(child,reader,store)
    finally:
        if child.poll() is None:child.terminate()
        child.wait(timeout=7)


def open_window(entry):
    reader,writer=os.pipe()
    handle=msvcrt.get_osfhandle(writer)
    info=subprocess.STARTUPINFO()
    info.lpAttributeList={'handle_list':[handle]}
    try:
        os.set_handle_inheritable(handle,True)
        child=subprocess.Popen([sys.executable,'-B','-X','utf8',entry,'--window',str(handle)],
                               startupinfo=info,close_fds=True)
    except BaseException:
        os.close(reader)
        raise
    finally:os.close(writer)
    return child,reader


def watch(child,reader,store):
    def consume():
        with os.fdopen(reader,'rb') as stream:
            for line in stream:
                try:dispatch(store,json.loads(line))
                except Exception as exc:print('后台调度未确认，勿重复提交',type(exc).__name__,flush=True)
    threading.Thread(target=consume,daemon=True).start()
    schedule={}
    while child.poll() is None:
        try:monitor98.check_jobs(store,schedule)
        except Exception as exc:print('任务查询失败',type(exc).__name__,flush=True)
        time.sleep(2)
    return child.returncode


def sender(handle):
    os.set_handle_inheritable(handle,False)
    pipe=os.fdopen(msvcrt.open_osfhandle(handle,os.O_WRONLY|os.O_BINARY),'wb')
    def send(record):
        pipe.write(json.dumps(record).encode()+b'\n')
        pipe.flush()
    return send
