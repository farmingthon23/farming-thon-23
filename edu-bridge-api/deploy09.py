"""Single-origin HTTPS deployment behind a trusted reverse proxy. One worker for in-memory sessions."""
import os
from pathlib import Path
from dotenv import load_dotenv
import uvicorn
from app.v09.server import create
if __name__ == '__main__':
    load_dotenv(Path(__file__).with_name('.env'))
    uvicorn.run(create(remote=True,final=True),host='127.0.0.1',port=8019,workers=1,access_log=False,proxy_headers=True,forwarded_allow_ips='127.0.0.1')
