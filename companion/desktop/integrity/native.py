"""Native smoke test. Run in a disposable test account with a graphical session."""
import platform, subprocess, sys, tempfile, zipfile, os, time
from pathlib import Path
here = Path(__file__).resolve().parent
out = Path(sys.argv[1]).resolve()
system = {'win32':'Windows','darwin':'macOS','linux':'Linux'}[sys.platform]
arch = {'aarch64':'arm64','arm64':'arm64','amd64':'x64','x86_64':'x64'}[platform.machine().lower()]
archive = out/f'Antigravity-Lang-0.2.7-{system}-{arch}.zip'
verify = ['node',out/'Verify.cjs',archive]
subprocess.run(verify,check=True)
with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp).resolve()
    tree = base/'extract'
    tree.mkdir()
    if system=='Windows':
        with zipfile.ZipFile(archive) as z:
            z.extractall(tree)
        runner = tree/'Antigravity Lang/Antigravity Lang.exe'
    elif system=='macOS':
        subprocess.run(['ditto','-x','-k',archive,tree],check=True)
        runner = tree/'Antigravity Lang.app/Contents/MacOS/Electron'
    else:
        subprocess.run(['unzip','-q',archive,'-d',tree],check=True)
        runner = tree/'Antigravity Lang/antigravity-lang'
    subprocess.run([*verify,tree],check=True)
    main = (runner.parent.parent/'Resources' if system=='macOS' else runner.parent/'resources')/'app/main.js'
    with main.open('ab') as f:
        f.write(b'\n;'+(here/'smoke.cjs').read_bytes())
    report = base/'result.json'
    proc = subprocess.run([runner,'--user-data-dir='+str(base/'profile')],timeout=50,
                   env=dict(os.environ,AGL_RESULT_PATH=str(report)))
    if system=='Windows':
        time.sleep(2)  # Allow Chromium helper processes to release their executable.
    if report.exists():
        print(report.read_text('utf8'))
    proc.check_returncode()
    if not report.exists():
        raise RuntimeError('no test report')
