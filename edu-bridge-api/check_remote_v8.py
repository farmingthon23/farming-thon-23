"""승인된 개발 Supabase 전용. 가상 계정 두 개를 만들고 실제 RLS를 검사한다."""
import os, secrets
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from app.v09.server import create

def main():
    load_dotenv()
    if os.getenv('STEP09_ALLOW_DEV_TEST') != 'yes':
        raise SystemExit('승인된 개발 프로젝트에서만 STEP09_ALLOW_DEV_TEST=yes 설정')
    suffix=secrets.token_hex(5)
    password=secrets.token_urlsafe(24)
    users=[]
    try:
        app=create(remote=True,final=True); db=app.state.store
        for label in ('a','b'):
            email=f'bridge-{label}-{suffix}@example.invalid'
            # 이메일 발송 없이 관리자 승인된 합성 테스트 계정만 생성.
            user=db.call('POST','/auth/v1/admin/users',service=True,json={'email':email,'password':password,'email_confirm':True})
            users.append((user['id'],email,label+'-'+suffix))
        with TestClient(app,base_url='https://testserver',headers={'X-Bridge':'09'}) as a, TestClient(app,base_url='https://testserver',headers={'X-Bridge':'09'}) as b:
            for client,(owner,email,child) in zip((a,b),users):
                r=client.post('/api/v1/auth/parent-signup',json=dict(nickname='Synthetic',region='서울',childId=child,childName='Synthetic',childGrade=3,supportTags=[],consentSigned=True,email=email,password=password,childPin='123456'))
                assert r.status_code==200, ('signup',r.status_code)
                token=db.verify(client.cookies['bridge09'])[1]
                rows=db.call('GET','/rest/v1/bridge09',token,params={'select':'owner'})
                assert [x['owner'] for x in rows]==[owner], 'RLS isolation'
                other=next(u[0] for u in users if u[0]!=owner)
                assert db.call('GET','/rest/v1/bridge09',token,params={'owner':'eq.'+other,'select':'owner'})==[], 'RLS cross account'
                print('PASS signup and RLS',flush=True)
        with TestClient(create(remote=True,final=True),base_url='https://testserver',headers={'X-Bridge':'09'}) as c:
            _,email,child=users[0]
            assert c.post('/api/v1/auth/parent-login',json={'email':email,'password':password}).status_code==200
            assert c.get('/api/v1/auth/session').json()['child']==child
            assert c.post('/api/v1/auth/child-login',json={'childId':child,'pin':'000000'}).status_code==401
            assert c.post('/api/v1/auth/child-login',json={'childId':child,'pin':'123456'}).status_code==200
            assert c.get('/api/v1/report').status_code==403
            print('PASS restart persistence, child PIN, role isolation',flush=True)
    finally:
        for owner,_,_ in users:
            try: db.call('DELETE','/auth/v1/admin/users/'+owner,service=True)
            except Exception: print('Cleanup failed; remove synthetic account in development console',flush=True)
if __name__=='__main__': main()
