"""Durable delivery and experiment lifecycle. Never repeat an uncertain action."""
import json,time,subprocess,sys,os,threading,uuid
from store98 import runner

def recover(store):
    with store.db() as db:
        db.execute("UPDATE mail SET state='unknown' WHERE state='sending'")
        db.execute("UPDATE jobs SET state='unknown' WHERE state='starting'")


def deliver(c):
    store=c.store
    with store.db() as db:
        rows=db.execute("""select * from mail where state='queued' order by created,rowid""").fetchall()
    if not rows:return
    index=store.directory()
    seen=set()
    for r in rows:
        target=r['target']
        if target in seen or index.get(target,{}).get('suspended'):continue
        if not index.get(target,{}).get('managed') or index[target]['archived']:
            with store.db() as db:db.execute("update mail set state='blocked' where id=?",(r['id'],))
            continue
        is_job=r['source']=='00000000-0000-4000-8000-000000000000'
        if is_job and target in c.busy:continue
        with c.turn_lock:
            active=c.turn_ids.get(target)
            if not active:
                if target in c.busy:continue
                try:
                    status=c.rpc('thread/read',threadId=target,includeTurns=False)['thread']['status']['type']
                    if status=='notLoaded':status=c.resume(target)
                    if status!='idle' or target in c.busy:continue
                except Exception:continue
            elif is_job:continue
            seen.add(target)
            with store.db() as db:
                if hasattr(store,'held'):
                    db.execute('begin immediate')
                    if store.held(db,target):continue
                if not db.execute("update mail set state='sending' where id=? and state='queued'",(r['id'],)).rowcount:continue
            try:
                client_id=str(uuid.UUID(r['id']))
                body=store.envelope(r,active) if not is_job and hasattr(store,'envelope') else r['body']
                if active:
                    result=c.rpc('turn/steer',threadId=target,expectedTurnId=active,
                                 input=[dict(type='text',text=body)],clientUserMessageId=client_id)
                    if result['turnId']!=active:raise RuntimeError('unexpected turn')
                    # Multiple steer messages can share a turn. Never reuse its first user bubble.
                    with store.db() as db:
                        db.execute("insert into steer_receipts values(?,?)",(r['id'],active))
                        db.execute("update mail set state='accepted',body='' where id=?",(r['id'],))
                else:
                    turn=c.turn(target,body,client_id=client_id)
                    with store.db() as db:
                        db.execute("update mail set state='accepted',turn=?,body='' where id=?",(turn,r['id']))
            except Exception as exc:
                detail=getattr(exc,'detail','').lower()
                rejected=active and (detail.startswith('expected active turn id') or 'no active turn' in detail)
                with store.db() as db:
                    db.execute("update mail set state=? where id=?",('queued' if rejected else 'unknown',r['id']))


def receipts(store):
    names=store.members()
    with store.db() as db:
        rows=db.execute("""select mail.id,source,target,coalesce(mail.turn,s.turn) as turn,item from mail
          left join steer_receipts s on s.id=mail.id where state='accepted'
          and (s.id is null or item is not null) order by created desc limit 1500""").fetchall()
    labels=store.reply_labels(rows) if hasattr(store,"reply_labels") else {}
    extra=store.resume_notes() if hasattr(store,"resume_notes") else []
    return extra+[dict(**labels.get(r["id"],{}),source=r['source'],thread=r['target'],turn=r['turn'],item=r['item'],cross=True,
                 sourceTitle='项目规划' if r['source']=='00000000-0000-4000-8000-000000000020' else names.get(r['source'],{}).get('title','后台任务')) for r in rows]


def launch_request(req):
    if req['host']!='local':
        return runner.exchange(req)
    env={k:v for k,v in os.environ.items() if k.upper() in {
        'PATH','SYSTEMROOT','WINDIR','SYSTEMDRIVE','PATHEXT','COMSPEC','PROGRAMFILES','PROGRAMDATA',
        'USERPROFILE','HOME','HOMEDRIVE','HOMEPATH','LOCALAPPDATA','APPDATA','TMP','TEMP','USERNAME'}}
    code="import json,sys,os;sys.path.insert(0,os.getcwd());import runner99 as runner;print(json.dumps(runner.perform(json.load(sys.stdin))))"
    result=subprocess.run([sys.executable,'-B','-X','utf8','-c',code],cwd=os.path.dirname(runner.__file__),
                          input=json.dumps(req).encode(),capture_output=True,env=env,timeout=15,check=True)
    return json.loads(result.stdout)


def start_job(store,row,confirm,*,launch_argv=None):
    req=json.loads(row['request'])
    try:ok=confirm(row,req)
    except Exception:
        print('未能完成审批，已拒绝本次任务。',flush=True)
        ok=False
    with store.db() as db:
        if not db.execute("update jobs set state=?,request=NULL where job=? and state='approval' and request=?",
                          ('starting' if ok else 'declined',row['job'],row['request'])).rowcount:return
    if not ok:return
    try:
        res=launch_request(dict(job=row['job'],op='start',host=row['host'],argv=launch_argv if launch_argv is not None else req['argv'],cwd=req['cwd']))
        log=res['log']
        state='submitted'
    except Exception:
        state='unknown';log=None
    with store.db() as db:db.execute('update jobs set state=?,log=? where job=?',(state,log,row['job']))


def check_jobs(store,schedule=None):
    with store.db() as db:
        jobs=db.execute("select * from jobs where state in ('submitted','running','unknown','stale')").fetchall()
    for r in jobs:
        remote=r['host']!='local'
        jid=r['job']
        if schedule is not None and remote and schedule.get(jid,0)>time.monotonic():continue
        try:res=runner.exchange(dict(op='status',host=r['host'],job=jid))
        except Exception:
            if schedule is not None:schedule[jid]=time.monotonic()+30
            with store.db() as db:
                db.execute("update jobs set state='unknown' where job=? and state in ('submitted','running','stale')",(jid,))
            continue
        if schedule is not None and remote:schedule[jid]=time.monotonic()+15
        state=res['state']
        if state=='pending':
            if time.time()-r['created']<180:continue
            state='unknown'
        with store.db() as db:
            if not db.execute("""update jobs set state=?,code=?,log=?,finished=? where job=?
                      and state in ('submitted','running','unknown','stale')""",
                      (state,res.get('exitCode'),res['log'],res.get('updated') if state in ('finished','launch_failed') else None,jid)).rowcount:continue
            if state in ('finished','launch_failed'):
                msg=(f"后台任务 {jid} 状态 {state}，退出码 {res.get('exitCode')}。"
                     "请用 c1_sessions 的 background_result 查询该编号，按需要读取日志。")
                db.execute("insert or ignore into mail values(?,?,?,?,'queued',NULL,NULL,?)",
                           (jid,'00000000-0000-4000-8000-000000000000',r['owner'],msg,time.time()))


def confirm_job(row,req):
    import tkinter as tk
    root=tk.Tk()
    root.title('P9.9 · 审批后台任务')
    root.attributes('-topmost',True)
    result=[]
    tk.Label(root,text='此命令将在所示主机执行，独立于会话沙箱。请核对全部参数。',padx=18,pady=14).pack()
    details=tk.Text(root,width=88,height=17,wrap='word')
    details.insert('1.0',json.dumps(dict(owner=row['owner'],job=row['job'],host=row['host'],
                   cwd=req['cwd'],argv=req['argv']),ensure_ascii=False,indent=2))
    details.configure(state='disabled');details.pack(padx=16)
    tk.Button(root,text='拒绝',command=root.destroy,width=14).pack(side='right',padx=14,pady=12)
    tk.Button(root,text='允许本次',command=lambda:(result.append(True),root.destroy()),width=14).pack(side='right')
    root.mainloop()
    return bool(result)


def supervise(store,child):
    # Run approved workers outside the disposable Desktop job, so they survive a normal UI exit.
    def poll():
        schedule={}
        while child.poll() is None:
            try:check_jobs(store,schedule)
            except Exception as exc:print('任务查询失败，保留登记',type(exc).__name__,flush=True)
            time.sleep(2)
    threading.Thread(target=poll,daemon=True).start()
    while child.poll() is None:
        with store.db() as db:
            row=db.execute("select * from jobs where state='approval' order by created limit 1").fetchone()
        if row:start_job(store,row,confirm_job)
        time.sleep(.5)
