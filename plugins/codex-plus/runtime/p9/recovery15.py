"""One-shot recovery only for confirmed receipt-only endings of a busy user turn."""
import re, threading, time, uuid, hashlib

ACK = re.compile(r'(?:已(?:向[「【“][^」】”\n]{1,48}[」】”])?(?:回复|回信|发送了?(?:短评|回复|答复|消息))'
                 r'(?:给?[「【“][^」】”\n]{1,48}[」】”])?|已处理来信)(?:[，,；]消息已进入投递队列)?[。.!！]?')
RESUME = '【协作结束 · 自动接续】仅检查原用户任务是否仍有未完成步骤。若已完成、被取消、需要用户决定或仅要求通信，不再行动。否则继续下一步，不要重做已完成的操作，不要再次回复来信或复述收发过程。'


def fingerprint(text):
    normalized = re.sub(r'[\s*#\-•，。；：、,.!！:;]+','',text)
    return hashlib.sha256(normalized.encode()).digest() if normalized else None


def receipt_only(text, sent):
    if not text or len(text)>13000:return False
    first,_,rest=text.strip().partition('\n')
    if not ACK.fullmatch(first.strip()):return False
    if not rest.strip():return True
    # Only an exact echo (apart from list formatting) can count as a receipt.
    rest=re.sub(r'^(?:我的核心建议是|我的建议是|回复内容如下|内容如下)[：:]\s*','',rest.strip())
    return fingerprint(rest) in sent.values()


class Recovery:
    def __init__(self):
        self.lock = threading.RLock()
        self.live = {}
        self.pending = {}
        self.checking = {}

    def cancel(self, tid):
        with self.lock:
            self.checking.pop(tid, None)
            self.live.pop(tid, None)
            self.pending.pop(tid, None)

    def observe(self, method, p, tid):
        if not tid:return
        turn = (p.get('turn') or {}).get('id') or p.get('turnId')
        with self.lock:
            if method=='turn/started':
                self.cancel(tid)
                self.live[tid]=dict(turn=turn,users=[],ack=False,sent={})
                return
            state=self.live.get(tid)
            if not state or turn!=state['turn']:return
            if method=='item/completed':
                item=p.get('item',{})
                kind=item.get('type')
                if kind!='agentMessage':state['ack']=False
                if kind=='userMessage':
                    state['users'].append(item.get('id'))
                if (kind=='mcpToolCall' and item.get('server')=='c1_sessions'
                    and item.get('tool')=='reply_to_message' and item.get('status')=='completed'):
                    args=item.get('arguments') or {}
                    if isinstance(args,dict) and args.get('message_id') and isinstance(args.get('message'),str):
                        digest=fingerprint(args['message'])
                        if digest:state['sent'][args['message_id']]=digest
                if kind=='agentMessage':
                    text=item.get('text','').strip()
                    state['ack']=receipt_only(text,state["sent"]) and not any(
                        w in text for w in ('等待','审批','失败','取消','停止','暂停','阻塞','需要','请','错误'))
            if method=='turn/completed':
                self.live.pop(tid,None)
                if (p['turn'].get('status')=='completed' and state['ack']
                    and len(state['users'])>=2 and all(state['users'])):
                    self.pending[tid]=(time.monotonic(),state)

    def tick(self, c):
        with self.lock:
            due=[(tid,entry) for tid,entry in self.pending.items() if time.monotonic()-entry[0]>.6]
        for tid,entry in due:
            with self.lock:
                if self.pending.get(tid) is not entry:continue
                self.pending.pop(tid)
                self.checking[tid]=entry
            try:
                self.check(c,tid,entry)
            finally:
                with self.lock:
                    if self.checking.get(tid) is entry:self.checking.pop(tid)

    def check(self,c,tid,entry):
        t,state=entry
        if time.monotonic()-t>5 or tid in c.busy or not c.ready.is_set():return
        with c.store.db() as db:
            if db.execute('select 1 from mail where target=? and turn=?',(tid,state['turn'])).fetchone():return
            if db.execute('select 1 from resume15 where thread=? and turn=?',(tid,state['turn'])).fetchone():return
            messages=db.execute("""select m.id,m.item,r.reply from steer_receipts s join mail m on m.id=s.id
                left join reply15 r on r.original=m.id
                where m.target=? and s.turn=? and m.state='accepted'""",(tid,state['turn'])).fetchall()
        if len(state['users'])!=1+len(messages):return
        if not any(r['reply'] and r['id'] in state['sent'] for r in messages):return
        if set(state['users'][1:])!={r['item'] for r in messages}:return
        target=c.store.directory().get(tid,{})
        if not target.get('managed') or target.get('status')!='idle' or target.get('suspended') or target.get('archived'):return
        with c.turn_lock:
            if tid in c.busy or not c.ready.is_set():return
            snapshot=c.rpc('thread/read',threadId=tid,includeTurns=False)['thread']
            if snapshot['id']!=tid or snapshot['status']['type']!='idle':return
            client=str(uuid.uuid4())
            with c.store.db() as db:
                if c.store.held(db,tid) or db.execute('select 1 from approvals where thread=?',(tid,)).fetchone():return
                db.execute('insert into resume15(client,thread) values(?,?)',(client,tid))
            with self.lock:
                if self.checking.get(tid) is not entry or time.monotonic()-t>5:return
                if tid in c.busy or not c.ready.is_set():return
            c.turn(tid,RESUME,client_id=client)
