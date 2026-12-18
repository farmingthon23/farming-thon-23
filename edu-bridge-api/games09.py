"""개발 로봇으로 실제 팀 게임 열 종의 1단계 전송 형식을 검사한다."""
from playwright.async_api import async_playwright
from app.v09.server import create
import asyncio,threading,os,uvicorn
server=uvicorn.Server(uvicorn.Config(create(),host='127.0.0.1',port=18039,access_log=False,log_level='error'))
threading.Thread(target=server.run,daemon=True).start()

async def main():
 async with async_playwright() as p:
    b=await p.chromium.launch(executable_path=os.getenv('BROWSER_PATH'))
    gate=asyncio.Semaphore(4)
    async def game(i):
        async with gate:
            page=await b.new_page();page.on('pageerror',lambda e:print(i,str(e)[:130],flush=True))
            try:
                await page.goto('http://127.0.0.1:18039/')
                await page.click('#a')
                await page.wait_for_selector('#agree:visible,article')
                if await page.is_visible('#agree'):
                    await page.check('#agree');await page.click('#signup')
                await page.wait_for_selector('article'); await page.wait_for_timeout(400)
                async with page.expect_response('**/api/v1/sessions',timeout=22000) as tx:
                    await page.evaluate(f"document.querySelector('#frame').src='/games09/{i}?auto=1&skill=1&hint=0';document.querySelector('#frame').hidden=false")
                status=(await tx.value).status
                print(i,status,flush=True)
                return status==200
            except Exception as e:
                print(i,str(e)[:140],(await page.locator('#notice').inner_text()),flush=True)
                return False
            finally: await page.close()
    results=await asyncio.gather(*(game(i) for i in range(1,11)))
    await b.close()
    assert all(results)
asyncio.run(main())
server.should_exit=True
