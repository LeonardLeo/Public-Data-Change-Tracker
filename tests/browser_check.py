"""Optional browser smoke tests: python tests/browser_check.py (Playwright)."""
from pathlib import Path
import os
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    options={'headless':True}
    if os.environ.get('CHROMIUM_PATH'): options['executable_path']=os.environ['CHROMIUM_PATH']
    b=p.chromium.launch(**options)
    for w,h,label in [(1440,960,'desktop'),(768,1024,'tablet'),(390,844,'mobile')]:
        page=b.new_page(viewport={'width':w,'height':h}); errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.set_content((Path(__file__).resolve().parents[1]/'demo/index.html').read_text())
        assert page.locator('#rows tr').count()==12
        assert page.locator('#mode').inner_text().startswith('EXAMPLE')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.locator('#next').click();assert page.locator('#page').inner_text().startswith('13')
        page.locator('#status').select_option('value filled');assert page.locator('#rows tr').count()==1
        page.locator('#rows button').first.click();assert 'value filled' in page.locator('#detail').inner_text()
        page.locator('#status').select_option('');page.locator('#search').fill('ZZZ');assert page.locator('#rows tr').count()==0
        page.locator('#search').fill('');page.locator('#rows button').first.click();assert not errors
        out=Path('artifacts/example-screenshots');out.mkdir(parents=True,exist_ok=True)
        page.screenshot(path=out/f'{label}.png',full_page=True);print(label,'passed')
        page.close()
    b.close()
