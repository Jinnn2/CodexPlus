import sys,uuid,approval16,rename1610
import p15, sessions16, completion16, native98, store98


class Desktop(p15.Desktop):
    version_label='P16.10'
    dispatch_job=None

    def write(self,msg):
        self.job_approval.answer(msg)
        super().write(msg)

    def observe(self,event,method,p,tid):
        super().observe(event,method,p,tid)
        self.job_approval.event(method,p,tid)

    store_class=sessions16.Store

    def __init__(self,app,store):
        self.job_approval=approval16.NativeApproval(type(self).dispatch_job or (lambda _:None))
        super().__init__(app,store)
        self.recovery=completion16.Completion()

    def process_one(self):
        super().process_one()
        rename1610.process(self)

    def server_options(self):
        return native98.options('sessions16.py',str(self.store.root),str(store98.HOME))+p15.reply_options(store98.HOME)

    def first_task(self,parent,child,body,origin):
        store=self.store
        with store.db() as db:
            db.execute('begin immediate')
            mid=store._queue(db,parent,child,body,'task',origin)['id']
            db.execute("update mail set state='sending' where id=?",(mid,))
            row=db.execute('select * from mail where id=?',(mid,)).fetchone()
        try:
            turn=self.turn(child,store.envelope(row,None),client_id=str(uuid.UUID(mid)))
        except Exception:
            with store.db() as db:db.execute("update mail set state='unknown' where id=?",(mid,))
            raise
        with store.db() as db:db.execute("update mail set state='accepted',body='',turn=? where id=?",(turn,mid))
        return turn


if __name__=='__main__':
    if sys.argv[1:]==['--check']:
        sessions16.install()
        p15.p12.p98.launcher.check('P16.10')
        print('P16 MCP',sessions16.mcp.VERSION)
    elif len(sys.argv)==3 and sys.argv[1]=='--window':
        Desktop.dispatch_job=staticmethod(approval16.sender(int(sys.argv[2])))
        p15.p12.p98.run(desktop=Desktop,host=p15.p12.p11.window)
    elif not sys.argv[1:]:
        sys.exit(approval16.supervise(__file__))
    else:raise SystemExit('Unsupported arguments')

