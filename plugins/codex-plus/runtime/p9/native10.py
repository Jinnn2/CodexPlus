"""P10. Desktop owns the protocol. Only extension RPCs terminate here."""
import contextlib,json,threading,secrets
from websockets.sync.server import serve
from websockets.exceptions import ConnectionClosed
from native98 import Native,ContinueError,path_key

class Desktop(Native):
    route_ids=False
    def initialize(self):
        self.init=None
        self.ready=threading.Event()
        self.connection_lock=threading.Lock()
        self.requests={}
        self.notices={}

    @contextlib.contextmanager
    def relay(self):
        self.route='/'+secrets.token_urlsafe(32)
        with serve(self.handle,'127.0.0.1',0,origins=[None],compression=None,
                   close_timeout=1,max_size=128<<20) as ws:
            threading.Thread(target=ws.serve_forever,daemon=True).start()
            try:yield 'ws://127.0.0.1:'+str(ws.socket.getsockname()[1])+self.route
            finally:ws.shutdown()

    def handle(self,front):
        if front.request.path!=self.route or not self.connection_lock.acquire(timeout=3):
            front.close()
            return
        self.front=front
        try:
            for line in front:
                msg=json.loads(line)
                key=msg.get('id')
                method=msg.get('method')
                if method=='initialize' and self.init is not None:
                    # A reconnect shares the already initialized stdio server.
                    front.send(json.dumps(dict(id=key,result=self.init)))
                    self.ready.set()
                    continue
                if self.route_ids and method:
                    key=self.routes.encode(msg,front)
                if method and key is not None:
                    params=msg.get('params')
                    tid=params.get('threadId') if isinstance(params,dict) else None
                    self.requests[key]=(method,tid,front)
                elif not method:
                    if key not in self.questions:continue
                    self.questions.discard(key)
                    self.write(msg)
                    self.index_approval(key)
                    continue
                self.write(msg)
        except ConnectionClosed:pass
        finally:
            self.front=None
            self.ready.clear()
            if self.route_ids:self.routes.disconnect(front,self.requests)
            try:
                for key in list(self.questions):
                    self.questions.discard(key)
                    self.write(dict(id=key,error=dict(code=-32000,message='Approver disconnected')))
                    self.index_approval(key)
            finally:self.connection_lock.release()

    def index_approval(self,key,tid=None):
        try:self.approval(key,tid)
        except Exception:print('审批索引未更新',flush=True)

    def read(self):
        for raw in self.proc.stdout:
            if not raw.startswith(b'{'):continue
            event=json.loads(raw)
            key=event.get('id')
            method=event.get('method')
            front=self.front
            if not method:
                q=self.pending.get(key)
                if q is not None:
                    q.put(event)
                    continue
                request=self.requests.pop(key,None)
                if not request:continue
                name,tid,owner=request
                if name=='initialize' and 'result' in event:self.init=event['result']
                if self.route_ids:
                    event['id']=self.routes.finish(key)
                if owner is not front:continue
                # Desktop can issue requests immediately without an initialized notification.
                if name=='initialize' and self.init is not None:self.ready.set()
                if name=='thread/resume' and 'result' in event:self.ui_ready.add(tid)
                if name=='thread/compact/start' and 'error' in event:
                    self.notices[tid]='压缩请求失败（'+str(event['error'].get('code'))+'），请检查当前会话状态。'
            else:
                params=event.get('params')
                p=params if isinstance(params,dict) else {}
                tid=p.get('threadId')
                if self.route_ids and not self.routes.notification(method,p,front):continue
                if key is not None:
                    if not front:
                        self.write(dict(id=key,error=dict(code=-32000,message='Desktop disconnected')))
                        continue
                    self.questions.add(key)
                    if method=="mcpServer/elicitation/request" and hasattr(self,"job_approval"):
                        self.job_approval.request(key,p)
            if front:
                outgoing=event
                if hasattr(self,'preview_event'):
                    try:outgoing=self.preview_event(event,method or name,tid)
                    except Exception:pass
                try:front.send(json.dumps(outgoing,ensure_ascii=False) if self.route_ids else raw.decode('utf8').rstrip())
                except ConnectionClosed:pass
            if method:
                if key is not None and tid and key in self.questions:self.index_approval(key,tid)
                try:self.observe(event,method,p,tid)
                except Exception:print('协作状态未更新',flush=True)

    def adopt(self,tid,still_selected):
        # A sidebar click registers collaboration only. Never issue a second resume.
        if tid in self.store.members():return
        row=self.store.directory().get(tid)
        if not row or row['archived'] or not still_selected():
            raise ContinueError('会话已切换或不可用。')
        actual=self.rpc('thread/read',threadId=tid,includeTurns=False)['thread']
        if actual['id']!=tid or path_key(actual['cwd'])!=path_key(row['cwd']) or not still_selected():
            raise ContinueError('会话或目录已改变。')
        self.validate_adopted(tid,row)
        self.store.register(tid,None if row.get('origin') else row.get('parentThreadId'),
                            row['cwd'],actual.get('name') or row['title'],'resume:'+tid)
