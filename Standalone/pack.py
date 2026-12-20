from pathlib import Path
import os,subprocess,hashlib,zipfile
def run(out,here):
    package=here/'desktop.zip'
    skipped={'modules/bossinterview/ai/cloud.pyc','modules/bossinterview/policy.pyc','modules/bossinterview/main.pyc','python/pythonw.exe'}
    with zipfile.ZipFile(package,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=4) as z:
        for p in sorted(out.rglob('*')):
            if not p.is_file() or '__pycache__' in p.parts:continue
            rel=p.relative_to(out).as_posix()
            if rel in skipped or rel.startswith('modules/bossinterview/desktop/'):continue
            if p.name.lower().endswith('.exe'):assert rel in ['python/python.exe','modules/patchright/driver/node.exe']
            assert p.suffix not in ['.db','.log'] and p.name!='model.json'
            z.write(p,rel)
    compile_launcher(here)
def compile_launcher(here):
    package=here/'desktop.zip'
    digest=hashlib.sha256(package.read_bytes()).hexdigest()
    source=(here/'Launcher.cs').read_text('utf8').replace('__HASH__',digest)
    (here/'compiled.cs').write_text(source,'utf-8-sig')
    compiler=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    subprocess.run([str(compiler),'/nologo','/target:winexe','/platform:x64','/optimize+','/out:BossInterview-Local.exe','/r:System.IO.Compression.dll','/r:System.IO.Compression.FileSystem.dll','/r:System.Windows.Forms.dll','/win32icon:runtime/modules/resources/icon.ico','/resource:desktop.zip,desktop.zip','compiled.cs'],cwd=here,check=True)
    print('Built', (here/'BossInterview-Local.exe').stat().st_size)
