"""개발 검사용. Playwright와 Chromium이 설치된 환경에서 별도 실행."""
import threading, time, shutil
import uvicorn
from playwright.sync_api import sync_playwright
from demo import create_demo, ROOT
import json

cards = json.loads((ROOT.parent/'edu-bridge-web/parent/feed/mock.json').read_text(encoding='utf-8'))['shortform']['cards']
guides = {c['image'] for c in cards if c['category']=='learning-guide'}
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=__import__('os').environ.get('BROWSER_PATH'))
    for ratio, expected in [(.25,12),(.30,10),(None,15)]:
        server = uvicorn.Server(uvicorn.Config(create_demo(ratio),host='127.0.0.1',port=8017,log_level='error'))
        t = threading.Thread(target=server.run,daemon=True)
        t.start()
        try:
            for _ in range(100):
                if server.started: break
                time.sleep(.05)
            assert server.started
            for mode in ['demo','offline','mock']:
                page=browser.new_page()
                page.on('pageerror',lambda e:print(str(e)))
                if mode=='offline': page.route('**/api/v1/feed/shortform',lambda r:r.abort())
                page.goto('http://127.0.0.1:8017/parent/feed/'+('' if mode=='mock' else '?step07=1'))
                page.wait_for_selector('.feed-reels__slide',state='attached',timeout=12000)
                images=page.locator('.feed-reels__img').evaluate_all('els => els.map(e=>e.dataset.src || e.getAttribute("src"))')
                print(mode, ratio,len(images),len(set(images)&guides))
                assert len(images)==len(set(images))==(expected if mode=='demo' else 15)
                assert len(set(images)&guides)==3
                page.close()
        finally:
            server.should_exit=True
            t.join(5)
    browser.close()
