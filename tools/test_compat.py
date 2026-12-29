"""Run with python -B tools/test_compat.py. No installed client needed."""
import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'plugins/codex-plus/runtime/p9'))
import compat186 as compat

class Contract(unittest.TestCase):
    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.app=self.root/'app'
        self.resources=self.app/'resources'
        self.resources.mkdir(parents=True)
        (self.app/'ChatGPT.exe').touch()
        for name,markers in compat.MARKERS.items():
            (self.resources/name).write_text(' '.join(markers),'ascii')
        self.version='26.1218.98765.1'
        self.manifest('x64')

    def manifest(self,arch):
        text=f'<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"><Identity Name="OpenAI.Codex" Version="{self.version}" ProcessorArchitecture="{arch}"/><Applications><Application Id="App" Executable="app/ChatGPT.exe"/></Applications></Package>'
        (self.root/'AppxManifest.xml').write_text(text,'utf8')

    def schema(self,argv,**opts):
        folder=Path(opts['cwd'])
        (folder/'v2').mkdir()
        methods=[{'properties':{'method':{'enum':[k]}}} for k in compat.RPC if k!=getattr(self,'omit','')]
        (folder/'ClientRequest.json').write_text(json.dumps(dict(oneOf=methods)))
        for name,fields in compat.FIELDS.items():
            properties={k:{} for k in fields if k!=getattr(self,'omit','')}
            (folder/'v2'/(name+'.json')).write_text(json.dumps(dict(properties=properties)))

    def check(self):
        with patch.object(compat.subprocess,'run',side_effect=self.schema),patch.object(compat.subprocess,'CREATE_NO_WINDOW',0,create=True):
            return compat.check(self.app,self.version)

    def test_verified(self):
        for v in ('26.1218.6710.0','26.1218.14179.0'):
            self.assertEqual(compat.family(v),'tested')

    def test_unknown_patch(self):
        self.assertEqual(self.check(),'capability-checked')

    def test_different_family(self):
        for v in ('26.1219.1.0','26.12180.1.2','26.1218.1','26.1218.bad.0'):
            with self.assertRaises(compat.Incompatible):compat.family(v)

    def test_wrong_arch(self):
        self.manifest('arm64')
        with self.assertRaisesRegex(compat.Incompatible,'architecture'):self.check()

    def test_missing_ui(self):
        (self.resources/'webview.asar').write_bytes(b'unrelated')
        with self.assertRaisesRegex(compat.Incompatible,'webview.asar lacks'):self.check()

    def test_missing_transport(self):
        (self.resources/'app.asar').write_bytes(b'unrelated')
        with self.assertRaisesRegex(compat.Incompatible,'app.asar lacks'):self.check()

    def test_missing_method(self):
        self.omit='thread/resume'
        with self.assertRaisesRegex(compat.Incompatible,'thread/resume'):self.check()

    def test_missing_planner_context(self):
        self.omit='additionalContext'
        with self.assertRaisesRegex(compat.Incompatible,'additionalContext'):self.check()

if __name__=='__main__':unittest.main()
