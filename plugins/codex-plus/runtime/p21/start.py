import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'p9'))
import p20,p19,p11,p98,approval16,store98
from engine import Usage

class Desktop(p20.Desktop):
    version_label='P21.3'

    def __init__(self,app,store):
        self.usage21=Usage(store98.HOME,store.root)
        super().__init__(app,store)

    def close(self):
        self.usage21.stop.set()
        super().close()

if __name__=='__main__':
    if sys.argv[1:]==['--check']:
        p19.work.install()
        p19.script(True,True)
        p98.launcher.check('P21.3')
    elif len(sys.argv)==3 and sys.argv[1]=='--window':
        Desktop.dispatch_job=staticmethod(approval16.sender(int(sys.argv[2])))
        p98.run(desktop=Desktop,host=p11.window)
    elif not sys.argv[1:]:sys.exit(approval16.supervise(__file__))
    else:raise SystemExit('Unsupported arguments')
