from app.v09.server import create
import uvicorn,sys
if __name__=='__main__':
    remote='--supabase' in sys.argv
    from dotenv import load_dotenv
    from pathlib import Path
    load_dotenv(Path(__file__).with_name('.env'))
    print('http://127.0.0.1:8019/',flush=True)
    uvicorn.run(create(remote,final=True),host='127.0.0.1',port=8019,access_log=False)
