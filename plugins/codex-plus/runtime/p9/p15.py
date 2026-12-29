import recovery15, tomllib, media157
import p12, native98, sessions15, store98, sys


def reply_options(home):
    """Process-local default for the bound reply tool only. Keep explicit choices."""
    try:
        cfg=tomllib.loads((home/'config.toml').read_text('utf-8-sig'))
        server=cfg.get('mcp_servers',{}).get('c1_sessions',{})
        tool=server.get('tools',{}).get(sessions15.REPLY,{})
        if (cfg.get('profile') or not isinstance(tool,dict) or 'approval_mode' in tool
                or any('approval' in key for key in server)
                or server.get('enabled') is False
                or sessions15.REPLY in server.get('disabled_tools',[])
                or ('enabled_tools' in server and sessions15.REPLY not in server['enabled_tools'])):
            return []
    except (OSError, ValueError, TypeError, AttributeError):
        return []
    return ['-c','mcp_servers.c1_sessions.tools.reply_to_message.approval_mode="approve"']


class Desktop(p12.Desktop):
    version_label='P15.8'
    store_class=sessions15.Store
    def __init__(self,app,store):
        self.preview_event=media157.Preview().render
        self.recovery=recovery15.Recovery()
        super().__init__(app,store)

    def observe(self,event,method,p,tid):
        super().observe(event,method,p,tid)
        self.recovery.observe(method,p,tid)
        if method=='item/completed' and p.get('item',{}).get('type')=='userMessage':
            self.store.index_resume(tid,p.get('turnId'),p['item'])

    def write(self,msg):
        if msg.get('method') in ('turn/interrupt','turn/start','thread/queue/add','thread/archive','thread/rollback'):
            self.recovery.cancel((msg.get('params') or {}).get('threadId'))
        super().write(msg)

    def process_one(self):
        super().process_one()
        self.recovery.tick(self)

    def server_options(self):
        return native98.options('sessions15.py',str(self.store.root),str(store98.HOME))+reply_options(store98.HOME)


if __name__=='__main__':
    if sys.argv[1:]==['--check']:
        sessions15.install()
        p12.p98.launcher.check('P15')
        print('P15 MCP',sessions15.mcp.VERSION)
    elif sys.argv[1:]==['--window']:
        p12.p98.run(desktop=Desktop,host=p12.p11.window)
    elif not sys.argv[1:]:
        p12.p98.supervise(__file__)
    else:raise SystemExit('Unsupported arguments')
