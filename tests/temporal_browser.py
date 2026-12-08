"""Validate temporal result presentation against all six source snapshots."""
from http.server import ThreadingHTTPServer
from threading import Thread
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright,expect
from tracker.workspace import Store,handler_for

def main():
    with TemporaryDirectory() as tmp:
        store=Store('releases.sqlite','2025-01-28','2025-12-19','artifacts',Path(tmp)/'journal.sqlite')
        assert len(store.catalog)==6 and 'temporal' in store.summary
        server=ThreadingHTTPServer(('127.0.0.1',0),handler_for(store))
        worker=Thread(target=server.serve_forever,daemon=True);worker.start()
        out=Path('artifacts/screenshots');out.mkdir(parents=True,exist_ok=True)
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for width,height,label in [(1440,960,'desktop'),(768,1024,'tablet'),(390,844,'mobile')]:
                    page=browser.new_page(viewport={'width':width,'height':height});errors=[]
                    page.on('pageerror',lambda e:errors.append(str(e)))
                    page.goto(f'http://127.0.0.1:{server.server_port}')
                    expect(page.locator('#heatmap tbody tr')).to_have_count(10)
                    page.locator('[data-view=revisions]').click()
                    expect(page.locator('#page')).to_contain_text('69,577')
                    page.locator('[data-view=benchmark]').click()
                    expect(page.locator('#temporal')).to_be_visible()
                    expect(page.locator('#controlled-benchmark')).to_be_hidden()
                    expect(page.locator('#temporal-period')).to_contain_text('2026-04-09')
                    for scenario in ('spike','decimal_shift','sign_reversal'):
                        page.locator('#fault-scenario').select_option(scenario)
                        expect(page.locator('#temporal-scores tr')).to_have_count(4)
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    page.screenshot(path=out/f'{label}-temporal.png',full_page=True)
                    page.locator('[data-view=history]').click()
                    expect(page.locator('#history-status')).to_contain_text('6 release(s)')
                    expect(page.locator('#history-head th')).to_have_count(7)
                    page.screenshot(path=out/f'{label}-six-release-history.png',full_page=True)
                    assert not errors,errors
                    page.close()
                    print(label,'temporal and six-release history passed')
                browser.close()
        finally:
            server.shutdown();server.server_close();worker.join();store.db.close()

if __name__=='__main__':main()
