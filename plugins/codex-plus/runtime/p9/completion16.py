"""One bounded completion check, never a polling loop for outstanding work."""
import threading,time,uuid
from recovery15 import receipt_only

CHECK='【结束前检查】请核对原任务和 task_list 中的待验收成果，按需继续。停下前向用户总结实际工作、判断或阻碍。纯通知无事可做可静默。'


class Completion:
    def __init__(self):
        self.lock=threading.RLock()
        self.live={}
        self.pending={}
        self.checking={}

    def cancel(self,tid):
        with self.lock:
            for d in (self.live,self.pending,self.checking):d.pop(tid,None)

    def observe(self,method,p,tid):
        if not tid:return
        turn=(p.get('turn') or {}).get('id') or p.get('turnId')
        with self.lock:
            if method=='turn/started':
                self.cancel(tid)
                self.live[tid]=dict(turn=turn,work=False,summary=False,skip=False,inputs=0)
                return
            s=self.live.get(tid)
            if not s or turn!=s['turn']:return
            if method=='item/completed':
                item=p.get('item') or {}
                k=item.get('type')
                if k=='userMessage':s['inputs']+=1
                if k in ('contextCompaction','enteredReviewMode','exitedReviewMode'):s['skip']=True
                if k in ('commandExecution','fileChange','webSearch','imageView','collabAgentToolCall','mcpToolCall'):
                    s['work']=True
                    s['summary']=False
                if k=='agentMessage' and item.get('phase')!='commentary':
                    text=(item.get('text') or '').strip()
                    s['summary']=bool(text) and not receipt_only(text,{})
            if method=='turn/completed':
                del self.live[tid]
                if turn and not s['skip'] and p['turn'].get('status')=='completed':
                    self.pending[tid]=(time.monotonic(),s)

    def tick(self,c):
        with self.lock:
            due=[(i,v) for i,v in self.pending.items() if time.monotonic()-v[0]>.8]
        for tid,entry in due:
            with self.lock:
                if self.pending.get(tid) is not entry:continue
                self.checking[tid]=self.pending.pop(tid)
            try:self.check(c,tid,entry)
            finally:
                with self.lock:
                    if self.checking.get(tid) is entry:self.checking.pop(tid)

    def check(self,c,tid,entry):
        t,s=entry
        if time.monotonic()-t>10 or tid in c.busy or not c.ready.is_set():return
        with c.store.db() as db:
            if db.execute('select 1 from resume15 where thread=? and turn=?',(tid,s['turn'])).fetchone():return
            rows=db.execute("""select x.kind,x.origin,t.state,t.revision=x.revision,m.source,m.id from mail m
                 left join steer_receipts r on m.id=r.id left join message16 x on x.id=m.id
                 left join task16 t on t.id=x.task where m.target=? and coalesce(m.turn,r.turn)=?""",
                 (tid,s['turn'])).fetchall()
            review=any(r[0]=='result' and r[2]=='review' and r[3] for r in rows)
            actionable=any(r[0] not in ('info','notice','accept') for r in rows)
            if s['summary'] and not review:return
            if not (s['work'] or actionable or s['inputs']>len(rows)):return
            if db.execute('select 1 from approvals where thread=?',(tid,)).fetchone():return
        target=c.store.directory().get(tid,{})
        if target.get('status')!='idle' or target.get('suspended') or target.get('archived'):return
        with c.turn_lock:
            if tid in c.busy or not c.ready.is_set():return
            snap=c.rpc('thread/read',threadId=tid,includeTurns=False)['thread']
            if snap['id']!=tid or snap['status']['type']!='idle':return
            client=str(uuid.uuid4())
            with c.store.db() as db:
                if c.store.held(db,tid) or db.execute('select 1 from approvals where thread=?',(tid,)).fetchone():return
                db.execute('insert into resume15(client,thread) values(?,?)',(client,tid))
            with self.lock:
                if self.checking.get(tid) is not entry or time.monotonic()-t>10:return
                if tid in c.busy or not c.ready.is_set():return
            c.turn(tid,CHECK,client_id=client)
