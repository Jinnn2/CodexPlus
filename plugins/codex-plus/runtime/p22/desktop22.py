"""P22: one planner per project, one brief per local day."""
import sys,time,threading
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'p21'))
import start,p19,p20,p98,p11,approval16
from board import Board,day,rates

BRIEF='【今日简报】结合 todayActivity 汇总当天实际推进、仍在进行的工作、风险和待用户决定的问题。围绕今天的变化按主题合并，区分已交付和待验收。简洁中文纯文本，不逐条复述项目汇报。只总结，不派发、不生成草稿。'

class Desktop(start.Desktop):
    version_label='P22.6'
    def __init__(self,app,store):
        self.board=Board(store)
        self.manual=set()
        self.generating={}
        self.early={}
        self.finish_lock=threading.Lock()
        super().__init__(app,store)

    def board_action(self,pid,a):
        if a['op']=='prefs22':
            self.board.save(pid,a['scope'],a['patch'])
            return dict(note='项目偏好已更新')
        if a['op']=='rebuild22':
            self.usage21.rebuild(pid)
            return dict(note='开始重新统计当前项目用量')
        if a['op']=='read22':
            self.board.mark(pid,a['seq'])
            return dict(note='已标记为已读')
        if a['op']=='brief22':
            if pid not in self.enabled20:raise ValueError('团队模式未开启')
            if not self.board.batch(pid,True):raise ValueError('今天还没有可汇总的进展')
            if pid in self.manual or self.by_project.get(pid) in self.generating:raise ValueError('简报正在生成或等待空闲')
            self.ensure20(pid)
            self.manual.add(pid)
            return dict(note='将在规划助手空闲时生成')
        raise ValueError('无法识别操作')

    def context20(self,pid,window=None):
        data=super().context20(pid,window)
        pref=self.board.settings(pid)['values']
        data['projectPreferences']=dict(description=pref['description'],role=pref['role'],dispatchPreference=pref['mode'])
        b=getattr(self.summary20,'batch',None)
        if b and b['pid']==pid:
            data['todayActivity']=b
            data['reports']=[r for r in data['reports'] if day(r['updated'])==b['date']]
            data['references']=[]
        return data

    def observe(self,event,method,p,tid):
        if method!='turn/completed' or tid not in self.generating:
            return super().observe(event,method,p,tid)
        turn=p['turn']
        item=self.partials.get(turn['id'])
        if not item:item=next((i for i in reversed(turn.get('items') or []) if i['type']=='agentMessage'),{})
        text=item.get('text','') if turn['status']=='completed' else ''
        with self.finish_lock:
            batch,expected=self.generating.get(tid,(None,None))
            if batch and expected is None:self.early[turn['id']]=text
            if batch and expected==turn['id']:
                self.board.finish(batch,text)
                self.generating.pop(tid,None)
        super().observe(event,method,p,tid)

    def process_one(self):
        # Replace the P20 digest timer; never run a second summary for the same update.
        p19.Desktop.process_one(self)
        if time.monotonic()<self.next20:return
        self.next20=time.monotonic()+4
        self.manual.intersection_update(self.enabled20)
        for pid in sorted(self.enabled20.intersection(self.by_project),key=lambda k:k not in self.manual):
            tid=self.by_project[pid]
            if tid in self.generating or tid in self.busy:continue
            batch=self.board.batch(pid,pid in self.manual)
            if not batch:
                self.manual.discard(pid)
                continue
            try:
                self.ensure20(pid)
                status=self.rpc('thread/read',threadId=tid,includeTurns=False)['thread']['status']['type']
                if status=='notLoaded':status=self.rpc('thread/resume',threadId=tid,excludeTurns=True)['thread']['status']['type']
                if status!='idle' or tid in self.busy:continue
            except (ValueError,RuntimeError,p19.native98.ContinueError):continue
            self.manual.discard(pid)
            self.board.attempt(batch,'生成中')
            self.generating[tid]=(batch,None)
            self.auto20.add(tid)
            self.summary20.batch=batch
            try:
                turn=self.rpc('turn/start',threadId=tid,input=[dict(type='text',text=BRIEF)])['turn']['id']
                with self.finish_lock:
                    if turn in self.early:
                        self.board.finish(batch,self.early.pop(turn))
                        self.generating.pop(tid,None)
                    else:self.generating[tid]=(batch,turn)
            except Exception:
                self.generating.pop(tid,None)
                self.auto20.discard(tid)
                self.board.attempt(batch,'启动未确认，请检查规划对话')
            finally:self.summary20.batch=None
            break

    def decorate22(self,content,state,p):
        pid=p['id']
        settings=self.board.settings(pid)
        pref=settings['values']
        full=state.get('tab') in ('动态','设置')
        feed=self.board.view(pid,state.get('day22'),full)
        if state.get('visit22') and state.get('tab')=='动态':
            feed['since']=self.board.visit(pid,state['visit22'],feed['latest'])
        content['roots22']=p.get('roots',[])
        if pid in self.manual:feed['state']='等待规划助手空闲'
        content.update(feed22=feed,prefs22=settings)
        usage=content.get('usage21')
        if usage and 'rows' in usage:
            custom=rates(pref['rates'])
            rows=[]
            for r in usage['rows']:
                if not pref['includePlanner'] and r['id']==usage['planner']:continue
                row=r.copy()
                if r['model'] in custom:
                    i,c,o=custom[r['model']]
                    row.update(source='自定义',cost=((r['input']-r['cached'])*i+r['cached']*c+r['output']*o)/1000000)
                elif pref['pricing']=='仅自定义':row.update(cost=None,source=None)
                if row['cost'] is not None and pref['currency']=='CNY':row['cost']*=pref['exchange']
                rows.append(row)
            content['usage21']=dict(usage,rows=rows,currency=pref['currency'],planner=usage['planner'] if pref['includePlanner'] else None)
        for t in content['userTasks']+content['tasks']:
            t['attention']=[x for x in t['attention'] if x!='久未更新']
            if not t['attention'] and not t.get('due_at') and t['state'] not in ('completed','cancelled','accepted') and time.time()-t['updated']>=pref['stale']*3600:
                t['attention'].append('久未更新')

if __name__=='__main__':
    if sys.argv[1:]==['--check']:
        p19.work.install()
        p19.script(True,True,True)
        p98.launcher.check('P22.6')
    elif len(sys.argv)==3 and sys.argv[1]=='--window':
        Desktop.dispatch_job=staticmethod(approval16.sender(int(sys.argv[2])))
        p98.run(desktop=Desktop,host=p11.window)
    elif not sys.argv[1:]:sys.exit(approval16.supervise(__file__))
    else:raise SystemExit('Unsupported arguments')
