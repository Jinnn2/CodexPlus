"""Native persistent planner transport for the project tasks page."""
import sys, time, threading
from pathlib import Path
import attention204, p19, p11, p98, approval16, planner20 as plan

class Desktop(p19.Desktop):
    version_label='P20.4'
    store_class=plan.Store
    def __init__(self,app,store):
        self.open_lock20=threading.RLock()
        self.planners=store.bindings20()
        self.by_project={p:t for t,p in self.planners.items()}
        self.partials={}
        self.enabled20=set()
        self.refs20={}
        self.auto20=set()
        self.next20=0
        self.summary20=threading.local()
        super().__init__(app,store)

    def ensure20(self,pid):
        with self.open_lock20:return self._ensure20(pid)

    def project20(self,pid):
        if pid not in self.enabled20:raise ValueError('团队模式未开启')
        index={k:v for k,v in self.store.directory().items() if k not in self.planners}
        project=p19.catalog(index).get(pid)
        if not project:raise ValueError('项目已变化')
        return index,project

    def _ensure20(self,pid):
        index,project=self.project20(pid)
        tid=self.by_project.get(pid)
        if tid:
            row=self.store.members().get(tid)
            if not row:raise ValueError('规划会话关联已失效')
            self.validate_adopted(tid,row)
            if project.get('roots') and p19.normal(row['cwd']) not in map(p19.normal,project['roots']):
                raise ValueError('项目目录已变化，请核对规划会话')
            return tid
        roots=project.get('roots') or list(dict.fromkeys(index[i]['cwd'] for i in project['members']))
        if not roots or not Path(roots[0]).is_dir():raise ValueError('项目工作目录不可用')
        cwd=roots[0]
        thread=self.rpc('thread/start',cwd=cwd,historyMode='paginated',ephemeral=False,
                        developerInstructions=plan.RULES)['thread']
        if thread.get('ephemeral') or p19.normal(thread['cwd'])!=p19.normal(cwd):
            raise ValueError('规划会话目录或持久化状态异常')
        tid=thread['id']
        self.store.bind20(pid,tid,cwd)
        self.planners[tid]=pid
        self.by_project[pid]=tid
        self.rpc('thread/name/set',threadId=tid,name='项目规划')
        return tid

    def present20(self,pid):
        tid=self.ensure20(pid)
        thread=self.rpc('thread/read',threadId=tid,includeTurns=False)['thread']
        self.front.send(plan.encode(dict(method='thread/started',params=dict(thread=thread))))
        return tid

    def answer20(self,msg,result=None,error=None):
        key=msg['id']
        _,_,front=self.requests.pop(key)
        data=dict(id=self.routes.finish(key))
        if error:data['error']=dict(code=-32602,message=error)
        else:data['result']=result
        front.send(plan.encode(data))

    def context20(self,pid,window=None):
        index,p=self.project20(pid)
        data=p19.snapshot(self.store,index,p)
        for i,node in data['directory'].items():
            if node.get('parentThreadId') not in data['directory']:node['parentThreadId']=None
        for key,node in data['directory'].items():
            if not node.get('managed'):node['managed']=False
        return dict(project=p['name'],asOf=int(time.time()),
                    changes=attention204.digest(data,*window) if window else [],
                    members=data['directory'],roles=data['roles'],
                    tasks=sorted(data['tasks'],key=lambda t:not t['attention'])[:60],userTasks=[t for t in data['userTasks'] if t['state'] in ('active','blocked')],
                    reports=[t for t in data['userTasks'] if t['state']=='completed'][:12],
                    references=self.refs20.get(pid,[]),recentDispatch=self.store.drafts20(pid)['sent'][:10])

    def write(self,msg):
        p=msg.get('params') or {}
        tid=p.get('threadId') if isinstance(p,dict) else None
        if tid in self.planners and msg.get('method')=='turn/start':
            ui=msg.get('id') in self.requests
            try:
                window=None if ui else getattr(self.summary20,'window',None)
                data=self.context20(self.planners[tid],window)
                context=dict(p.get('additionalContext') or {})
                mode=data.get('projectPreferences',{}).get('dispatchPreference',plan.DEFAULT_MODE)
                summary=not ui and (window is not None or 'todayActivity' in data)
                context['codexPlusPlanner']=dict(kind='application',value=plan.instructions(mode,summary))
                context['codexPlusProject']=dict(kind='untrusted',value=plan.encode(data))
                msg=dict(msg,params=dict(p,additionalContext=context))
                if ui:self.auto20.discard(tid)
            except Exception as exc:
                if ui:return self.answer20(msg,error=str(exc) if isinstance(exc,ValueError) else '项目资料暂不可用')
                raise
        return super().write(msg)

    def observe(self,event,method,p,tid):
        super().observe(event,method,p,tid)
        if tid not in self.planners:return
        if method=='item/completed' and p['item']['type']=='agentMessage':
            self.partials[p['turnId']]=p['item']
        if method=='turn/completed':
            turn=p['turn']
            last=self.partials.pop(turn['id'],None)
            saved=dict(turn,items=[last] if last else turn.get('items',[]))
            self.store.save20(self.planners[tid],saved,tid in self.auto20)
            self.auto20.discard(tid)

    def process_one(self):
        super().process_one()
        if time.monotonic()<self.next20:return
        self.next20=time.monotonic()+4
        with self.store.db() as db:
            groups=list(attention204.batches(db,self.enabled20.intersection(self.by_project),with_range=True))
        for pid,previous,stamp in groups:
            try:
                tid=self.ensure20(pid)
                if tid in self.busy:continue
                status=self.rpc('thread/read',threadId=tid,includeTurns=False)['thread']['status']['type']
                if status=='notLoaded':
                    status=self.rpc('thread/resume',threadId=tid,excludeTurns=True)['thread']['status']['type']
                if status!='idle':continue
            except (ValueError,RuntimeError,p19.native98.ContinueError):
                # A missing or occupied planner must not block the other projects.
                continue
            with self.store.db() as db:
                if not db.execute('update planner20 set watermark=? where project=? and watermark=?',(stamp,pid,previous)).rowcount:continue
            self.auto20.add(tid)
            self.summary20.window=(previous,stamp)
            try:
                self.rpc('turn/start',threadId=tid,input=[dict(type='text',text='【自动汇总】结合项目进展与交付，突出需要用户决定的问题、阻碍、逾期和待验收事项。久未更新仅表示缺少进度记录。')])
            except Exception:
                self.auto20.discard(tid)
                raise
            finally:
                self.summary20.window=None
            break

    def planner_action(self,page,a,p,index):
        pid=p['id']
        if pid not in self.enabled20:raise ValueError('团队模式未开启')
        if a['op']=='planner':
            tid=self.present20(pid)
            return dict(planner=tid,note='正在打开项目规划')
        if a['op']=='review20':
            return self.store.review20(pid,index,set(p['members']),a['draft'],a['rows'])
        raise ValueError('未知操作')

if __name__=='__main__':
    if sys.argv[1:]==['--check']:
        p19.work.install()
        p19.script(True)
        p98.launcher.check('P20')
    elif len(sys.argv)==3 and sys.argv[1]=='--window':
        Desktop.dispatch_job=staticmethod(approval16.sender(int(sys.argv[2])))
        p98.run(desktop=Desktop,host=p11.window)
    elif not sys.argv[1:]:sys.exit(approval16.supervise(__file__))
    else:raise SystemExit('Unsupported arguments')
