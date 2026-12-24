"""Verify the standalone distribution without interacting with a live client."""
import json
import os
import plistlib
from pathlib import Path
import subprocess
import tempfile
import unittest
from zipfile import ZipFile
import build

class CompanionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build.build()

    def test_package(self):
        with ZipFile(build.ROOT/'dist/Antigravity-Lang-Companion-0.1.0-Source.zip') as z:
            self.assertIsNone(z.testzip())
            self.assertIn('.github/workflows/macos.yml', z.namelist())
            self.assertIn('companion/main.swift', z.namelist())
            self.assertEqual(plistlib.loads(z.read('companion/Info.plist'))['CFBundleExecutable'],'Companion')
            self.assertFalse(any(k.endswith(('.asar','.bak','.exe')) for k in z.namelist()))

    def test_dictionary(self):
        data=build.payload()
        self.assertEqual(len(data['packs']),20)
        self.assertEqual(len(data['keys']),927)
        for pack in data['packs'].values():
            self.assertEqual(pack['count'],927)
            self.assertEqual(len(pack['tip']),4)
            self.assertTrue(all(pack['entries']))
        keys=json.loads((build.ROOT/'dist/controls.json').read_text())
        self.assertEqual(keys,data['keys'])

    @unittest.skipUnless(os.getenv('ANTIGRAVITY_TEST_BROWSER'),'Set browser path')
    def test_browser(self):
        html=(build.ROOT/'dist/Antigravity-Lang-Offline.html').read_text('utf8')
        test="""
        function check(condition){if(!condition)throw new Error('check failed')}
        check(el('hover').hidden && detect('zh-Hant')==='zh-TW' && detect('pt-PT')==='pt-BR');
        for(const code of languages){
          el('lang').value=code; el('lang').dispatchEvent(new Event('change'));
          check(selected===code && el('list').children.length===927);
          check((document.documentElement.dir==='rtl')===(code==='ar'));
          check(document.body.scrollWidth<=window.innerWidth);
          showHit(data.keys.indexOf('Settings'),'');
          check(el('match').textContent.includes('Settings'));
          el('about').click();check(el('info').open);el('close').click();
        }
        selected='zh-CN';render();
        el('query').value='设置';search();check(el('list').children.length>0);
        el('query').value='Settings';search();check(el('list').firstChild.lastChild.textContent==='设置');
        el('query').value='<img src=x>';search();check(!el('list').children.length);
        document.body.dataset.result='passed';
        """
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'check.html'
            path.write_text(html.replace('</script>',test+'</script>'),'utf8')
            result=subprocess.run([os.environ['ANTIGRAVITY_TEST_BROWSER'],'--headless','--no-first-run',
                '--disable-background-networking','--disable-extensions','--window-size=420,760',
                '--user-data-dir='+str(Path(tmp)/'profile'),'--dump-dom',path.as_uri()],
                capture_output=True,timeout=60,check=True)
            self.assertIn(b'data-result="passed"',result.stdout[:8000],result.stderr[-300:])

if __name__=='__main__':
    unittest.main()
