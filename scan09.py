"""값과 경로를 출력하지 않는 제한적 패턴 검사."""
from pathlib import Path
import re,sys
root=Path(__file__).resolve().parent
pat=re.compile(rb'(?:-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|sb_secret_[a-zA-Z0-9_-]{20,}|eyJ[a-zA-Z0-9_-]{20,}\.[a-zA-Z0-9_-]{20,}\.[a-zA-Z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|sk-proj-[A-Za-z0-9_-]{32,}|postgres(?:ql)?://[^\s:/]+:[^\s@]{10,}@)')
n=hits=0
for f in root.rglob('*'):
    if not f.is_file() or any(k in f.parts for k in ['.git','__pycache__','.pytest_cache','.venv']):continue
    if f.name=='.env' or f.suffix in ('.pem','.key','.db','.sqlite'): hits+=1
    if f.suffix.lower() in {'.py','.js','.ts','.html','.css','.mjs','.json','.log','.sql','.toml','.txt','.md','.cmd','.example','.yaml','.yml'}:
        n+=1
        if pat.search(f.read_bytes()):hits+=1
print('files',n,'flags',hits)
sys.exit(int(hits>0))
