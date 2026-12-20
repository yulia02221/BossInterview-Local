import os,sys,importlib.util,tempfile
from pathlib import Path
here=Path(__file__).resolve().parent
runtime=here/'runtime'
sys.path.insert(0,str(runtime))
sys.argv.append('--test-server')
with tempfile.TemporaryDirectory(dir=here/'checks',ignore_cleanup_errors=True) as tmp:
    os.environ['BI_LOCAL_ROOT']=tmp
    import main
    p=here.parent/'recovered/modules/bossinterview/desktop/browser_smoke.pyc'
    spec=importlib.util.spec_from_file_location('integration',p)
    smoke=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(smoke)
    try:smoke.run(Path(tmp))
    finally:os.chdir(here)
