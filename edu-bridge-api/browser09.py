"""선택 검사. 로컬 시연 서버만 시작하며 외부 링크는 열지 않는다."""
from playwright.sync_api import sync_playwright
from app.v09.server import create
import time,threading,os,uvicorn
app=create()
server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=18019,access_log=False,log_level='error'))
threading.Thread(target=server.run,daemon=True).start()
with sync_playwright() as p:
 b=p.chromium.launch(executable_path=os.getenv('BROWSER_PATH'))
 page=b.new_page(viewport={'width':390,'height':844})
 page.set_default_timeout(8000)
 errors=[]
 page.on('pageerror',lambda e:(errors.append(str(e)),print(str(e),flush=True)))
 page.on('response',lambda r:print(r.url.split('/')[-1],r.status,flush=True) if r.status>=400 or r.url.endswith('sessions') else None)
 page.goto('http://127.0.0.1:18019/')
 def click(x): page.locator('#'+x).click()
 def count(n): page.wait_for_function("n=>document.querySelectorAll('article').length===n",arg=n)
 click('a');click('agree');click('signup');count(12)
 page.evaluate("document.querySelector('#frame').src='/games09/1?auto=1&skill=1&hint=0';document.querySelector('#frame').hidden=false")
 page.frame_locator('#frame').locator('#autoout').wait_for(timeout=30000)
 page.wait_for_function("()=>document.querySelector('#summary').textContent.includes('수신 1판')",timeout=5000)
 page.wait_for_timeout(650)
 print('game',page.inner_text('#summary'),len(errors),flush=True)
 assert page.evaluate('localStorage.length')==0
 # 두 번째 판에서는 테스트 로봇의 입력만 지연시켜 유효한 완료 경로도 확인한다.
 def delay(route):
    response=route.fetch()
    route.fulfill(response=response,body=response.text().replace('i * 10));','260 + i * 10));'))
 page.route('**/dev-robot.js',delay)
 page.evaluate("document.querySelector('#frame').src='/games09/1?auto=1&skill=1&hint=0&normal=1'")
 page.wait_for_function("()=>document.querySelector('#summary').textContent.includes('수신 2판')",timeout=30000)
 print(page.inner_text('#summary'),flush=True)
 assert '유효한 완료 기록 1판' in page.inner_text('#summary')
 page.context.set_offline(True)
 page.evaluate("finishGame(document.querySelector('#frame').contentWindow.__LAST,user.queue)")
 page.wait_for_function('()=>localStorage.length===1')
 assert not page.evaluate("JSON.stringify(localStorage).includes('child_id')")
 app.state.store.sessions.clear()
 page.context.set_offline(False)
 page.wait_for_selector('#a')
 click('a')
 page.wait_for_function('()=>localStorage.length===0')
 count(12)
 assert '수신 2판' in page.inner_text('#summary')
 click('example');page.wait_for_function("()=>document.querySelector('#summary').textContent.includes('4판')")
 click('opt');count(10)
 assert page.locator('article img[src*="learning-guide"]').count()==3
 click('play');page.wait_for_selector('#feed-reels:not([hidden])'); click('feed-reels-close')
 page.locator('article button').first.click()
 page.wait_for_selector('text=저장됨')
 click('care');count(1)
 assert page.locator('article a').first.get_attribute('href')=='https://www.parents.go.kr/'
 page.reload();count(10)
 click('opt');count(12)
 click('logout');click('b');click('agree');click('signup');count(12);click('care')
 page.wait_for_selector('text=저장한 카드 0장')
 assert page.evaluate("document.cookie==='' && localStorage.length===0 && sessionStorage.length===0")
 assert not errors,errors
 print('Browser OK')
 b.close()
server.should_exit=True
