import runpy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from asar_util import build_asar_from_dict
from patcher import patch_asar, restore_asar


class DesktopTests(unittest.TestCase):
    def test_context_actions(self):
        from types import SimpleNamespace
        from unittest.mock import MagicMock
        import languages
        window = runpy.run_path(str(Path(__file__).with_name('desktop.pyw')))['Window']
        app = window.__new__(window)
        app.client_version = ''
        app.guide = None
        app.s, app.controls, app.c = 1, {}, MagicMock()
        app.font = lambda *args: SimpleNamespace(measure=len)
        app.bg = app.rtl_bg = object()
        app.focus = app.hot = app.path = None
        app.issue = app.note = ''
        for code in languages.NAMES:
            app.language, app.pack = code, languages.read_pack(code)
            for running, patched, valid, extra in [
                (False,None,None,['folder']), (False,False,False,['patch']),
                (True,False,False,[]), (True,True,True,['menu','switch']),
                (False,True,True,['patch','restore']), (False,True,False,[])]:
                app.running, app.patched, app.valid = running, patched, valid
                app.busy = False
                app.redraw()
                self.assertEqual(set(app.controls), {'guide','refresh','pick','language','info','support',*extra})
                for name,(x,y,w,h,_) in app.controls.items():
                    self.assertEqual(app.hit(SimpleNamespace(x=x+w/2,y=y+h/2)), name)
                if 'menu' in extra:
                    self.assertEqual(app.controls['menu'][0]>app.controls['switch'][0],code=='ar')
                app.controls['guide'][-1]()
                self.assertEqual(app.guide, int(bool(patched)))
                for i in range(3):
                    app.controls['topic'+str(i)][-1]()
                    self.assertEqual(app.guide, i)
                    self.assertEqual(set(app.controls), {'home','topic0','topic1','topic2'})
                app.controls['home'][-1]()
                self.assertIsNone(app.guide)
                app.c.reset_mock()
                app.busy = True
                app.redraw()
                self.assertFalse(app.controls)

    def test_support_link(self):
        gui=runpy.run_path(str(Path(__file__).with_name('desktop.pyw')))
        with patch('os.startfile',create=True) as launch:
            gui['Window'].support(None)
            launch.assert_called_once_with('https://ko-fi.com/I4B52D1290')

    def test_about_pages(self):
        root = Path(__file__).resolve().parent
        gui = runpy.run_path(str(root/'desktop.pyw'))
        self.assertEqual(gui['TITLE'], 'Antigravity Lang')
        pages = gui['about_pages']()
        license_text = (root/'LICENSE').read_text(encoding='utf-8').strip()
        notices = (root/'THIRD_PARTY_NOTICES.txt').read_text(encoding='utf-8').strip()
        summary = pages['关于'][0][1]
        self.assertIn('原作者：AXZEN',summary)
        self.assertIn('原项目：https://github.com/happy-games/antigravity-lang',summary)
        self.assertIn(summary,license_text)
        for line in summary.splitlines():
            self.assertIn(line,(root/'README.md').read_text(encoding='utf-8'))
        self.assertEqual(license_text,'\n\n'.join(
            '\n'.join(filter(None,part)) for part in pages['许可全文 · 中文']))
        self.assertEqual(notices,pages['第三方声明'][-1][1])

    def test_localized_terms(self):
        import languages
        gui=runpy.run_path(str(Path(__file__).with_name('desktop.pyw')))
        self.assertEqual(set(gui['LEGAL']),set(languages.NAMES))
        for code in languages.NAMES:
            with self.subTest(code=code):
                data=gui['LEGAL'][code]
                self.assertEqual(data.keys(),gui['LEGAL']['en'].keys())
                self.assertTrue(all(v.strip() for v in data.values()))
                self.assertIn('Google',data['official'])
                self.assertTrue(data['risk'] and data['ack'])
                self.assertIn('app.asar',data['warning'])
                self.assertIn('app.asar.bak',data['backup'])
                about,terms,original,notices=gui['about_pages'](code).values()
                self.assertIn(data['risk'],str(terms))
                for page in [about,terms]:
                    self.assertIn(gui['DOWNLOAD_URL'],str(page))
                    self.assertIn(gui['TERMS_URL'],str(page))
                    self.assertIn(gui['PROJECT_URL'],str(page))
                self.assertEqual(original,list(gui['about_pages']().values())[2])
                self.assertIn('PyInstaller',notices[-1][1])

    def test_cli_requires_authorization(self):
        import io
        import patcher
        with patch('patcher.find_antigravity_asars',return_value=[Path('app.asar')]), \
             patch('patcher.patch_asar') as install, patch('sys.stderr',new_callable=io.StringIO) as err:
            self.assertNotEqual(patcher.main(['patch']),0)
            install.assert_not_called()
            self.assertIn('https://antigravity.google/terms/',err.getvalue())

    def test_status_round_trip(self):
        inspect = runpy.run_path(str(Path(__file__).with_name('desktop.pyw')))['inspect']
        with tempfile.TemporaryDirectory() as folder, patch('patcher.is_antigravity_running',return_value=False):
            file = Path(folder)/'app.asar'
            self.assertIsNone(inspect(None)[1])
            build_asar_from_dict(file,{'index.html':b'<head></head>'})
            original = file.read_bytes()
            self.assertEqual(inspect(file)[:3],(False,False,False))
            patch_asar(file)
            self.assertEqual(inspect(file)[:3],(False,True,True))
            restore_asar(file)
            self.assertEqual(inspect(file)[:3],(False,False,True))
            self.assertEqual(file.read_bytes(),original)
            patch_asar(file)
            file.with_suffix('.asar.bak').write_bytes(b'bad')
            self.assertEqual(inspect(file)[:3],(False,True,False))
