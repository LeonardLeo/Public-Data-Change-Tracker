"""Browser checks on the real-data workspace (requires Playwright)."""
from pathlib import Path
from threading import Thread
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright, expect
from tracker.workspace import Store, handler_for

def main():
    store=Store('releases.sqlite','2025-01-28','2025-12-19','artifacts')
    assert store.summary['metadata_available'] and store.summary['ranking_available']
    assert store.summary['benchmark']
    server=ThreadingHTTPServer(('127.0.0.1',0),handler_for(store))
    t=Thread(target=server.serve_forever,daemon=True);t.start()
    url=f'http://127.0.0.1:{server.server_port}'
    out=Path('artifacts/screenshots');out.mkdir(parents=True,exist_ok=True)
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch()
            for width,height,label in [(1440,960,'desktop'),(768,1024,'tablet'),(390,844,'mobile')]:
                page=browser.new_page(viewport={'width':width,'height':height});errors=[]
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.goto(url)
                expect(page.locator('#heatmap tbody tr')).to_have_count(10)
                page.locator('.skip-link').focus()
                expect(page.locator('.skip-link')).to_be_focused()
                page.keyboard.press('Enter')
                expect(page.locator('#workspace-content')).to_be_focused()
                ratios=page.locator('#heatmap button:not([disabled])').evaluate_all('''buttons=>{function lum(rgb){const a=rgb.match(/[0-9.]+/g).slice(0,3).map(x=>{const v=Number(x)/255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4});return .2126*a[0]+.7152*a[1]+.0722*a[2]}return buttons.map(b=>{const c=getComputedStyle(b),a=lum(c.color),d=lum(c.backgroundColor);return (Math.max(a,d)+.05)/(Math.min(a,d)+.05)})}''')
                assert ratios and min(ratios)>=4.5, ('heatmap contrast',min(ratios) if ratios else None)
                print(label,'minimum active heatmap contrast',round(min(ratios),2))
                expect(page.locator('#data-credit')).to_contain_text('The World Bank')
                expect(page.locator('body')).not_to_contain_text('not a World Bank service')
                expect(page.locator('body')).not_to_contain_text('not an official World Bank service')
                if width<=950:
                    page.locator('.overview-tabs [data-focus=magnitude]').click()
                    expect(page.locator('#magnitude-bars')).to_be_visible()
                    expect(page.locator('#heatmap')).to_be_hidden()
                    page.locator('.overview-tabs [data-focus=economies]').click()
                    expect(page.locator('#economy-bars')).to_be_visible()
                    expect(page.locator('#magnitude-bars')).to_be_hidden()
                    page.locator('.overview-tabs [data-focus=prevalence]').click()
                    expect(page.locator('#heatmap')).to_be_visible()
                page.screenshot(path=out/f'{label}-overview.png',full_page=True)
                cell=page.locator('#heatmap button:not([disabled])').first
                n=int(cell.get_attribute('title').split(' / ')[0].replace(',',''))
                cell.focus()
                cell.press('Enter')
                expect(page.locator('#status')).to_have_value('revised')
                expect(page.locator('#page')).to_contain_text('of '+format(n,','))
                page.locator('[data-view=patterns]').click()
                expect(page.locator('#heading')).to_have_text('Revision behaviour profiles')
                expect(page.locator('#tbody tr')).to_have_count(25)
                page.screenshot(path=out/f'{label}-patterns.png',full_page=True)
                page.locator('[data-view=revisions]').click()
                expect(page.locator('#page')).to_contain_text('of 69,577')
                expect(page.locator('#tbody tr')).to_have_count(25)
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), page.evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth})')
                page.screenshot(path=out/f'{label}-revisions.png',full_page=True)
                with page.expect_download() as dl: page.locator('#page-export').click()
                assert dl.value.suggested_filename=='revisions-page.json'
                page.locator('#sort').select_option('magnitude')
                expect(page.locator('#page')).to_contain_text('of 59,664')
                expect(page.locator('#status')).to_have_value('revised')
                with page.expect_download() as sorted_dl:page.locator('#page-export').click()
                import json
                ranked=json.loads(Path(sorted_dl.value.path()).read_text())['rows']
                assert all(r['status']=='revised' for r in ranked)
                assert [r['relative_magnitude'] for r in ranked]==sorted((r['relative_magnitude'] for r in ranked),reverse=True)
                page.locator('[data-view=revisions]').click()
                expect(page.locator('#page')).to_contain_text('of 69,577')
                page.locator('#next').click();expect(page.locator('#page')).to_contain_text('26')
                page.locator('#q').fill('NO_SUCH_CODE');expect(page.locator('#page')).to_have_text('0 records')
                page.locator('[data-view=metadata]').click()
                expect(page.locator('#page')).to_contain_text('of 547')
                page.locator('#tbody button').first.click()
                expect(page.locator('#record')).to_contain_text('kind')
                page.screenshot(path=out/f'{label}-metadata.png',full_page=True)
                if width<=850:
                    expect(page.locator('#detail')).to_have_attribute('aria-modal','true')
                    expect(page.locator('#close')).to_be_focused()
                    page.keyboard.press('Escape')
                    expect(page.locator('#tbody button').first).to_be_focused()
                    expect(page.locator('#detail')).to_be_hidden()
                if any(x['comparable'] for x in store.summary.get('annotation_coverage',{}).values()):
                    page.locator('[data-view=annotations]').click()
                    expect(page.locator('#heading')).to_have_text('Archived source notes')
                    total=store.summary['views']['annotations']
                    expect(page.locator('#page')).to_contain_text('of '+format(total,',') if total else '0 records')
                    page.screenshot(path=out/f'{label}-annotations.png',full_page=True)
                page.locator('[data-view=uncertainty]').click()
                expect(page.locator('#heading')).to_have_text('Published uncertainty bounds')
                expect(page.locator('#page')).to_contain_text('of '+format(store.summary['views']['uncertainty'],','))
                page.locator('#tbody button').first.click()
                expect(page.locator('#record svg')).to_have_count(1)
                expect(page.locator('#record svg')).to_have_attribute('aria-label','Published uncertainty bounds and point estimates for each release')
                page.screenshot(path=out/f'{label}-uncertainty.png',full_page=True)
                if width<=850:page.locator('#close').click()
                page.locator('[data-view=ranking]').click()
                expect(page.locator('#page')).to_contain_text('of 500')
                page.locator('#tbody button').first.click();expect(page.locator('#record')).to_contain_text('score')
                expect(page.locator('#decision-save')).to_be_enabled()
                page.locator('#decision-state').select_option('investigate')
                page.locator('#decision-note').fill('Browser test: verify source revision')
                page.locator('#decision-save').click()
                expect(page.locator('#decision-message')).to_have_text('Decision saved')
                if width<=850:page.locator('#close').click()
                page.locator('#tbody button').first.click()
                expect(page.locator('#decision-note')).to_have_value('Browser test: verify source revision')
                expect(page.locator('#decision-state')).to_have_value('investigate')
                page.screenshot(path=out/f'{label}-ranking.png',full_page=True)
                if width<=850:page.locator('#close').click()
                page.locator('[data-view=history]').click()
                expect(page.locator('#history-status')).to_contain_text('2025-12-19')
                expect(page.locator('#history-body tr')).to_have_count(66)
                expect(page.locator('#history-table-wrap')).to_be_hidden()
                page.locator('#history-table-toggle').click()
                expect(page.locator('#history-table-wrap')).to_be_visible()
                page.locator('#history-table-toggle').click()
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.screenshot(path=out/f'{label}-history.png',full_page=True)
                page.locator('#history-cutoff').fill('2025-07-01')
                page.locator('#history-load').click()
                expect(page.locator('#history-status')).to_contain_text('2025-01-28')
                with page.expect_download() as dl: page.locator('#history-export').click()
                assert dl.value.suggested_filename=='release-history.json'
                page.locator('[data-view=benchmark]').click();expect(page.locator('#scores tr')).to_have_count(3)
                page.screenshot(path=out/f'{label}-benchmark.png',full_page=True)
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                assert not errors,errors
                page.close();print(label,'workspace browser checks passed')
            browser.close()
    finally:
        server.shutdown();server.server_close();t.join();store.db.close()
if __name__=='__main__':main()
