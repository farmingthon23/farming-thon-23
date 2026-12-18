import json, threading,time,os,secrets
from playwright.sync_api import sync_playwright
import uvicorn
from app.v09.server import create,ROOT
server=uvicorn.Server(uvicorn.Config(create(final=True),host='127.0.0.1',port=8027,log_level='error'))
t=threading.Thread(target=server.run,daemon=True);t.start()
try:
 for _ in range(100):
  if server.started: break
  time.sleep(.05)
 assert server.started
 with sync_playwright() as p:
  browser=p.chromium.launch(**({'executable_path':os.environ['BRIDGE_CHROMIUM']} if os.getenv('BRIDGE_CHROMIUM') else {}));ctx=browser.new_context();base='http://127.0.0.1:8027';h={'X-Bridge':'09'}
  b=dict(nickname='Test',region='서울',childId='browser-kid',childName='Kid',childGrade=3,supportTags=[],consentSigned=True,email='browser@example.invalid',password='test-password-123',childPin='123456')
  assert ctx.request.post(base+'/api/v1/auth/parent-signup',data=b,headers=h).ok
  assert ctx.request.post(base+'/api/v1/auth/child-login',data={'childId':'browser-kid','pin':'123456'},headers=h).ok
  page=ctx.new_page();page.goto(base+'/child/games/g01/index.html');page.wait_for_function('window.BridgeUser && window.EduEventBus')
  s=json.loads(next((ROOT.parent/'analysis_source/dev_records17').glob('*.session.json')).read_text());s.update(child_id='browser-kid',grade=3)
  ctx.set_offline(True);page.evaluate('(s)=>EduEventBus.emit("game_end",{session:s})',s);page.wait_for_function('document.querySelector("#bridge-outbox-status")?.textContent.includes("저장 완료")');page.close();ctx.set_offline(False)
  page=ctx.new_page();page.goto(base+'/child/games/g01/index.html');page.wait_for_function('async()=> (await BridgeApi("auth/session")).runs===1',timeout=25000)
  print('PASS: Chromium offline event -> IndexedDB -> tab close -> reopen -> automatic upload')
  browser.close()
finally:
 server.should_exit=True;t.join(5)
