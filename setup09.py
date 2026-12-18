"""프로젝트를 옮겨도 동일 사용자 환경을 재사용한다."""
import hashlib,subprocess,sys,os,venv
from pathlib import Path
root=Path(__file__).resolve().parent
os.chdir(root)
if sys.version_info[:2]!=(3,12): sys.exit('Python 3.12 required')
folder=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'Hangeoreum'/ 'venv312'
python=folder/'Scripts/python.exe'
if not python.exists(): venv.create(folder,with_pip=True)
def run(*args,cwd=root):
    subprocess.run([str(python),'-X','utf8',*args],check=True,cwd=cwd)
stamp=folder/'step09.sha256'
req=root/'requirements09.txt'
digest=hashlib.sha256(req.read_bytes()).hexdigest()
if not stamp.exists() or stamp.read_text(encoding='ascii')!=digest:
    run('-m','pip','install','-r',str(req))
    stamp.write_text(digest,encoding='ascii')
run('-c','import sklearn, numpy, joblib, fastapi, uvicorn, cryptography, httpx; assert sklearn.__version__=="1.8.0" and numpy.__version__=="2.3.5"')
command=sys.argv[1]
api=root/'edu-bridge-api'
if command in ('test','start'):
    run('-m','unittest','discover','-s','tests','-v',cwd=api)
if command=='test':
    os.environ.pop('TEST_DATABASE_URL',None)
    old=root/'analysis_source'
    run('-m','pytest','-o','addopts=','step06','step07','step08','tests','--ignore=tests/supabase16/test_rls_db.py','-q',cwd=old)
    run('-m','unittest','discover','-s','step05/tests','-q',cwd=old)
    import shutil
    if shutil.which('node'):
        subprocess.run(['node','--test','web03/test.mjs','step08/feed_contract.test.mjs'],cwd=old,check=True)
    else: print('Node.js unavailable. JS tests skipped.')
elif command=='start':run('run09.py',cwd=api)
elif command=='dev':run('run09.py','--supabase',cwd=api)

elif command=='remote-check':run('check_remote_v8.py',cwd=api)
elif command=='browser-check':
    run('-m','pip','install','playwright>=1.49,<2')
    run('-m','playwright','install','chromium')
    run('check_outbox_v8.py',cwd=api)
