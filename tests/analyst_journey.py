"""Task-based automated acceptance check on the six-release research corpus."""
import json
from decimal import Decimal
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from playwright.sync_api import sync_playwright,expect
from tracker.workspace import Store,handler_for

def main():
    outcomes=[]
    with TemporaryDirectory() as tmp:
        store=Store('releases.sqlite','2025-01-28','2025-12-19','artifacts',Path(tmp)/'journal.sqlite')
        server=ThreadingHTTPServer(('127.0.0.1',0),handler_for(store));worker=Thread(target=server.serve_forever,daemon=True);worker.start()
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for width,height in ((1440,960),(390,844)):
                    page=browser.new_page(viewport={'width':width,'height':height});errors=[]
                    page.on('pageerror',lambda e:errors.append(str(e)))
                    page.goto(f'http://127.0.0.1:{server.server_port}')
                    expect(page.locator('#data-credit')).to_be_visible()
                    page.locator('[data-view=history]').click()
                    page.locator('#history-economy').select_option('NGA')
                    page.locator('#history-indicator').select_option('SP.DYN.LE00.IN')
                    page.locator('#history-start').fill('2020')
                    page.locator('#history-end').fill('2024')
                    expected={'2025-01-28':('52.887','52.676',False,None),
                              '2025-06-05':('53.072','53.455',True,None),
                              '2026-04-09':('53.072','53.455',True,'54.635')}
                    exported=[]
                    for cutoff,(v2020,v2021,present,value) in expected.items():
                        page.locator('#history-cutoff').fill(cutoff)
                        page.locator('#history-load').click()
                        expect(page.locator('#history-status')).to_contain_text(cutoff)
                        expect(page.locator('#history-body tr')).to_have_count(5)
                        with page.expect_download() as dl:page.locator('#history-export').click()
                        d=json.loads(Path(dl.value.path()).read_text())
                        assert d['selected']==cutoff and d['economy']=='NGA' and d['indicator']=='SP.DYN.LE00.IN'
                        values={r['year']:next(v for v in r['values'] if v['release']==cutoff) for r in d['rows']}
                        assert Decimal(values[2020]['value'])==Decimal(v2020)
                        assert Decimal(values[2021]['value'])==Decimal(v2021)
                        assert values[2024]['present']==present and values[2024]['value']==value
                        assert all(len(r['sha256'])==64 for r in d['releases'])
                        exported.append({'as_of':cutoff,'trend':str(Decimal(v2021)-Decimal(v2020)),
                                         '2024_present':present,'2024_value':value})
                    page.locator('[data-view=revisions]').click()
                    page.locator('#economy').select_option('NGA')
                    page.locator('#indicator').select_option('SP.DYN.LE00.IN')
                    page.locator('#status').select_option('revised')
                    page.locator('#q').fill('2021')
                    expect(page.locator('#tbody tr')).to_have_count(1)
                    expect(page.locator('#tbody')).to_contain_text('52.676')
                    expect(page.locator('#tbody')).to_contain_text('53.455')
                    page.locator('#tbody button').click()
                    expect(page.locator('#decision-save')).to_be_enabled()
                    page.locator('#decision-state').select_option('investigate')
                    page.locator('#decision-note').fill('Compare the vintage-specific source documentation.')
                    page.locator('#decision-save').click()
                    expect(page.locator('#decision-message')).to_have_text('Decision saved')
                    if width<=850:
                        page.keyboard.press('Escape')
                        expect(page.locator('#tbody button')).to_be_focused()
                    page.locator('#tbody button').click()
                    expect(page.locator('#decision-note')).to_have_value('Compare the vintage-specific source documentation.')
                    assert not errors,errors
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    outcomes.append({'viewport':[width,height],'historical_exports':exported,'source_investigation':'passed','journal_reopen':'passed'})
                    page.close()
                browser.close()
        finally:
            server.shutdown();server.server_close();worker.join();store.db.close()
    result={'protocol':'scripted analyst tasks using archived data','outcomes':outcomes,
            'limitations':'Automated functional acceptance, not human usability or independent interpretation.'}
    Path('artifacts/analyst-journey.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if __name__=='__main__':main()
