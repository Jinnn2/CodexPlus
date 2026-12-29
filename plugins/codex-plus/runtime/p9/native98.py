"""One official app-server per P98 window. The browser never receives the server transport."""
import contextlib,json,queue,secrets,subprocess,sys,threading
from pathlib import Path
from websockets.sync.server import serve
from websockets.exceptions import ConnectionClosed
from store98 import BASE,HERE,Store,path_key,uid
import runtime99 as launcher
from runtime99 import READ_ONLY,clean_env

class ContinueError(Exception):
    """Safe, user-facing refusal. Never expose raw server diagnostics in the UI."""

def options(script='store98.py',*args):
    # In-memory overrides, never edit the user's MCP registration.
    opts={'mcp_servers.c1_sessions.command':sys.executable,
          'mcp_servers.c1_sessions.args':['-B','-X','utf8',str(HERE/script),*args],
          'mcp_servers.c1_sessions.enabled':True}
    return [v for k,a in opts.items() for v in ['-c',k+'='+json.dumps(a,ensure_ascii=False)]]


class Native:
    def __init__(self,app,store):
        self.store=store
        with store.db() as db:
            db.execute('delete from active')
            db.execute('delete from approvals')
        self.front=None
        self.pending={}
        self.questions=set()
        self.lock=threading.RLock()
        self.turn_lock=threading.RLock()
        # Wait for confirmed sidebar navigation, never start a writer on prefetch.
        # No native thread is opened by a request waiting here.
        self.waiting={}
        self.ui_ready=set()
        self.resume_errors={}
        self.busy=set()
        self.turn_ids={}
        self.events=queue.Queue(maxsize=300)
        self.cwd=store.root/'project'
        self.cwd.mkdir(exist_ok=True)
        args=[str(app/'resources/codex.exe'),'--no-daemon','app-server','--stdio',*getattr(self,'server_options',options)()]
        self.proc=subprocess.Popen(args,env=clean_env(),cwd=self.cwd,stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
        threading.Thread(target=self.read,daemon=True).start()
        self.initialize()
    def initialize(self):
        self.init=self.rpc('initialize',clientInfo=dict(name='codexplus98',version='0.9.9'),
                           capabilities=dict(experimentalApi=True))
        self.write(dict(method='initialized',params={}))
    def close(self):
        if self.proc.poll() is None:
            self.proc.stdin.close()
            try:self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:self.proc.terminate();self.proc.wait(timeout=5)
    def write(self,msg):
        with self.lock:
            self.proc.stdin.write(json.dumps(msg).encode()+b'\n')
            self.proc.stdin.flush()
    def rpc(self,method,**params):
        key=uid()
        q=queue.Queue()
        self.pending[key]=q
        try:
            self.write(dict(id=key,method=method,params=params))
            r=q.get(timeout=30)
            if 'error' in r:
                err=RuntimeError(method,r['error']['code'])
                err.detail=r['error'].get('message','')
                raise err
            return r['result']
        finally:self.pending.pop(key,None)
    def approval(self,key,tid=None):
        with self.store.db() as db:
            if tid:
                db.execute('insert or replace into approvals values(?,?)',(str(key),tid))
            else:db.execute('delete from approvals where request=?',(str(key),))
    def read(self):
        for raw in self.proc.stdout:
            if not raw.startswith(b'{'):continue
            event=json.loads(raw)
            key=event.get('id')
            method=event.get('method')
            if not method:
                q=self.pending.get(key)
                if q is not None:q.put(event)
                continue
            p=event.get('params') or {}
            tid=p.get('threadId')
            self.observe(event,method,p,tid)
            front=self.front
            if key is not None:
                if not front or tid not in self.store.members():
                    self.write(dict(id=key,error=dict(code=-32000,message='No interactive approver')))
                    continue
                self.questions.add(key)
                self.approval(key,tid)
            if front:
                try:front.send(json.dumps(event))
                except ConnectionClosed:pass
    def observe(self,event,method,p,tid):
        if method in ('item/started','item/completed') and p.get('item',{}).get('type')=='userMessage':
            turn=p.get('turnId')
            item=p['item'].get('id')
            if turn and item:
                try:
                    with self.store.db() as db:
                        client_id=p['item'].get('clientId')
                        if client_id:
                            db.execute("update mail set item=? where target=? and id=? and state in ('sending','accepted') and item is null",
                                       (item,tid,client_id.replace('-','')))
                        else:
                            db.execute('update mail set item=? where target=? and turn=? and item is null',(item,tid,turn))
                except Exception:print('消息显示索引未更新',flush=True)
        if method=='serverRequest/resolved':
            self.questions.discard(p.get('requestId'))
            self.approval(p.get('requestId'))
        if method in ('turn/started','turn/completed') and tid:
            active=method=='turn/started'
            turn_id=(p.get('turn') or {}).get('id')
            if active and turn_id:self.turn_ids[tid]=turn_id
            elif not active and (tid not in self.turn_ids or self.turn_ids[tid]==turn_id):
                self.turn_ids.pop(tid,None)
            (self.busy.add if active or tid in self.turn_ids else self.busy.discard)(tid)
            try:
                with self.store.db() as db:
                    db.execute('insert or ignore into active values(?)' if tid in self.busy else 'delete from active where id=?',(tid,))
            except Exception:print('会话状态索引未更新',flush=True)
        if method in ('turn/started','turn/completed','item/completed','item/commandExecution/requestApproval','item/fileChange/requestApproval'):
            if self.events.full():
                with contextlib.suppress(queue.Empty):self.events.get_nowait()
            self.events.put(event)
    def handle(self,front):
        if front.request.path!=self.route or self.front is not None:
            front.close();return
        self.front=front
        try:
            for line in front:
                msg=json.loads(line)
                k=msg.get('id')
                m=msg.get('method')
                if not m:
                    if k in self.questions:
                        self.questions.remove(k)
                        self.write(msg)
                        self.approval(k)
                    continue
                if k is None:continue
                if m=='initialize':
                    front.send(json.dumps(dict(id=k,result=self.init)))
                    continue
                if m=='thread/resume':
                    tid=(msg.get('params') or {}).get('threadId')
                    if self.defer_resume(front,k,tid):continue
                try:params=self.allow(m,msg.get('params') or {})
                except ContinueError as exc:
                    front.send(json.dumps(dict(id=k,error=dict(code=-32000,message=str(exc)))))
                    continue
                if params is None:
                    front.send(json.dumps(dict(id=k,error=dict(code=-32601,message='P9.9: protected or unsupported operation'))))
                else:
                    def respond(i=k,method=m,p=params):
                        try:
                            if method in ('turn/start','thread/settings/update','turn/settings/update'):
                                with self.turn_lock:
                                    if method=='turn/start' and p['threadId'] in self.busy:raise ValueError('busy')
                                    result=dict(id=i,result=self.rpc(method,**p))
                            else:result=dict(id=i,result=self.rpc(method,**p))
                        except Exception as exc:
                            if 'active writer' in getattr(exc,'detail',''):
                                reason='其他客户端正在写入此会话，请先在原客户端结束操作。'
                            else:reason='P9.9 请求未完成，请先检查会话，勿重复提交。'
                            if method=='thread/resume':
                                self.resume_errors[p['threadId']]=reason
                            result=dict(id=i,error=dict(code=-32000,message=reason))
                        try:
                            front.send(json.dumps(result))
                            if method=='thread/resume' and 'result' in result and front is self.front:
                                self.ui_ready.add(p['threadId'])
                                self.resume_errors.pop(p['threadId'],None)
                        except ConnectionClosed:pass
                    threading.Thread(target=respond,daemon=True).start()
        except ConnectionClosed:pass
        finally:
            self.front=None
            with self.turn_lock:
                self.waiting.clear()
                self.ui_ready.clear()
                self.resume_errors.clear()
            for i in list(self.questions):
                self.questions.discard(i)
                self.approval(i)
                self.write(dict(id=i,error=dict(code=-32000,message='Approver disconnected')))
    def defer_resume(self,front,key,tid):
        if not tid:return False
        with self.turn_lock:
            self.ui_ready.discard(tid)
            if tid in self.store.members():return False
            row=self.store.directory().get(tid)
            if not row or row['archived']:return False
            if len(self.waiting)>=32 and tid not in self.waiting:
                oldest=next(iter(self.waiting))
                for connection,request in self.waiting.pop(oldest):
                    connection.send(json.dumps(dict(id=request,error=dict(code=-32000,message='Read only'))))
            requests=self.waiting.setdefault(tid,[])
            if len(requests)>=8:
                connection,request=requests.pop(0)
                connection.send(json.dumps(dict(id=request,error=dict(code=-32000,message='Read only'))))
            requests.append((front,key))
            return True

    def complete_resume(self,tid,result):
        for front,key in self.waiting.pop(tid,[]):
            if front is self.front:
                front.send(json.dumps(dict(id=key,result=result)))
                self.ui_ready.add(tid)

    def allow(self,m,p):
        tid=p.get('threadId')
        member=self.store.members().get(tid) if tid else None
        owned=member is not None
        if m in ('turn/steer','thread/queue/add'):
            # A native answer continues an existing turn. Only the server can
            # atomically verify expectedTurnId; never substitute a newer ID.
            if not owned:return None
            self.validate_adopted(tid,member)
            inputs=p.get('input')
            if not isinstance(inputs,list) or not inputs:return None
            keep=['threadId','input','clientUserMessageId','responsesapiClientMetadata']
            required='clientUserMessageId'
            if m=='turn/steer':
                required='expectedTurnId'
                keep.extend(['expectedTurnId','additionalContext','responsesapiClientMetadataPatch'])
            if not isinstance(p.get(required),str) or not p[required].strip():return None
            return {k:p[k] for k in keep if k in p}
        if m=='thread/list':return p
        if not owned and m in ('thread/read','thread/turns/list','thread/items/list','thread/attachment/list'):
            if not tid or not tid in self.store.directory():return None
            if m=='thread/read':return dict(threadId=tid,includeTurns=False)
            return {k:p[k] for k in ('threadId','turnId','limit','cursor','sortDirection','itemsView',
                                     'deferImages','deferOutput','attachmentType') if k in p}
        if m.startswith('thread/') and not owned:return None
        if owned and m in ('thread/settings/update','turn/settings/update'):
            self.validate_adopted(tid,member)
            fields=('model','serviceTier','effort','summary','approvalsReviewer')
            if m=='thread/settings/update':
                fields+=('approvalPolicy','sandboxPolicy','permissions')
            else:
                if not p.get('turnId'):return None
                fields+=('turnId',)
            args={k:p[k] for k in fields if k in p}
            if not args:return None
            return dict(threadId=tid,**args)
        if m=='thread/resume':
            self.validate_adopted(tid,member)
            return dict(threadId=tid,excludeTurns=bool(p.get('excludeTurns')))
        if m=='turn/start' and owned:
            if tid in self.busy:return None
            self.validate_adopted(tid,member)
            optional={k:p[k] for k in ('clientUserMessageId','model','effort','approvalPolicy',
                                       'approvalsReviewer','sandboxPolicy','permissions') if p.get(k) is not None}
            return dict(threadId=tid,input=p['input'],**optional)
        if m=='turn/interrupt' and owned:return dict(threadId=tid,turnId=p['turnId'])
        if m in READ_ONLY or m in ('thread/items/list','thread/attachment/list','thread/readState/update',
                'mcpServerStatus/list','skills/list','plugin/read','account/rateLimits/read'):
            return p
        return None
    def validate_adopted(self,tid,member):
        row=self.store.directory().get(tid)
        if not row or row['archived'] or path_key(row['cwd'])!=path_key(member['cwd']):
            raise ContinueError('会话已归档或工作目录已改变，请重新核对。')

    def adopt(self,tid,still_selected):
        """Only an explicit local action can register an existing thread."""
        with self.turn_lock:
            if not still_selected():raise ContinueError('当前会话已切换，请重新选择。')
            if tid in self.store.members():return
            row=self.store.directory().get(tid)
            if not row or row['archived'] or not Path(row['cwd']).is_dir():
                raise ContinueError('会话已归档、不可用或工作目录不存在。')
            def same(r):
                return (r.get('id')==tid and r.get('cwd') and
                        path_key(r['cwd'])==path_key(row['cwd']))
            before=self.rpc('thread/read',threadId=tid,includeTurns=False)['thread']
            if not same(before):raise ContinueError('原会话或工作目录不匹配。')
            if tid in self.busy or before['status']['type'] not in ('idle','notLoaded'):
                raise ContinueError('当前会话正在处理任务，请等它结束。')
            if self.rpc('thread/queue/list',threadId=tid,limit=1)['data']:
                raise ContinueError('原会话有待处理消息，请先处理队列。')
            if not still_selected():raise ContinueError('当前会话已切换，请重新选择。')
            try:
                result=self.rpc('thread/resume',threadId=tid,excludeTurns=True)
                restored=result['thread']
            except RuntimeError as exc:
                if 'active writer' in getattr(exc,'detail',''):
                    raise ContinueError('其他客户端仍占用此会话。请等任务结束并退出占用它的客户端，再点击继续。') from exc
                raise
            if not same(restored) or restored['status']['type']!='idle':
                raise ContinueError('恢复结果未确认，未登记。请检查原会话。')
            try:
                if not still_selected():raise ContinueError('当前会话已切换，未登记。')
                self.validate_adopted(tid,row)
                parent=(None if row.get('origin') else row.get('parentThreadId')) or restored.get('attachedToThreadId') or restored.get('parentThreadId') or restored.get('forkedFromId')
                self.store.register(tid,parent,row['cwd'],restored.get('name') or row['title'],'resume:'+tid)
            except Exception:
                if before['status']['type']=='notLoaded' and tid not in self.busy:
                    with contextlib.suppress(Exception):self.rpc('thread/unsubscribe',threadId=tid)
                raise
            self.complete_resume(tid,result)
    @contextlib.contextmanager
    def relay(self):
        self.route='/'+secrets.token_urlsafe(32)
        with serve(self.handle,'127.0.0.1',0,compression=None,close_timeout=1,max_size=32<<20) as ws:
            threading.Thread(target=ws.serve_forever,daemon=True).start()
            try:yield 'ws://127.0.0.1:'+str(ws.socket.getsockname()[1])+self.route
            finally:ws.shutdown()
    def parent(self,tid):
        row=self.store.directory().get(tid)
        if not row or row['archived']:raise ValueError('父会话已归档或不可用')
        real=self.rpc('thread/read',threadId=tid,includeTurns=False)['thread']
        if real['id']!=tid or path_key(real['cwd'])!=path_key(row['cwd']) or not Path(row['cwd']).is_dir():
            raise ValueError('父会话目录校验失败')
        return row['cwd']
    def create(self,parent,title,body,request):
        if not title.strip() or not body.strip() or len(title)>70 or len(body)>24000:raise ValueError('invalid input')
        with self.store.db() as db:
            if db.execute('select 1 from managed where request=?',(request,)).fetchone():
                raise ValueError('已登记，勿重复提交')
        cwd=self.parent(parent) if parent else str(self.cwd)
        r=self.rpc('thread/start',cwd=cwd,historyMode='paginated')
        tid=r['thread']['id']
        self.store.register(tid,parent,cwd,title,request)
        turn=self.first_task(parent,tid,body,"manual") if parent and hasattr(type(self),"first_task") else self.turn(tid,body)
        self.rpc('thread/name/set',threadId=tid,name=title)
        return tid,turn
    def turn(self,tid,body,client_id=None):
        if tid not in self.store.members() or tid in self.busy:raise ValueError('not available')
        result=self.rpc('turn/start',threadId=tid,input=[dict(type='text',text=body)],
                        **({'clientUserMessageId':client_id} if client_id else {}))
        return result['turn']['id']
    def resume(self,tid):
        if tid not in self.store.members():raise ValueError('protected')
        result=self.rpc('thread/resume',**self.allow('thread/resume',dict(threadId=tid,excludeTurns=True)))
        return result['thread']['status']['type']
