"""P12 keeps native Desktop and adds only session lifecycle tools."""
import os,sys
import native98,native11,p11,p98,sessions12,store98

class Desktop(native11.Desktop):
    store_class=sessions12.Store
    process_one=sessions12.process_one
    def server_options(self):
        return native98.options('sessions12.py',str(self.store.root),str(store98.HOME))

if __name__=='__main__':
    if sys.argv[1:]==['--check']:
        sessions12.install()
        p98.launcher.check('P12')
        print('P12 长期子会话工具已就绪')
    elif sys.argv[1:]==['--window']:
        try:p98.run(desktop=Desktop,host=p11.window)
        except Exception as exc:
            import traceback
            print('P12 启动或运行失败',type(exc).__name__,[(os.path.basename(f.filename),f.lineno) for f in traceback.extract_tb(exc.__traceback__)][-6:],flush=True)
            os._exit(1)
        os._exit(0)
    else:sys.exit(p98.supervise(__file__))
