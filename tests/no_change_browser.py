"""Browser negative control: a release comparison with no numeric changes."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import closing
from threading import Thread
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright,expect
from tracker.core import connect,ingest
from tracker.workspace import Store,handler_for

def exercise(source,before,after,artifacts,output,expected_keys=None):
    with TemporaryDirectory() as tmp:
        store=Store(source,before,after,artifacts,Path(tmp)/'journal.sqlite')
        assert store.summary['unchanged_pair']
        assert set(store.summary['counts'])=={'unchanged'}
        assert store.summary['indicators'] and store.summary['economies']
        assert store.summary['views']['revisions']==0
        assert not store.summary['ranking_available']
        if expected_keys is not None:assert store.summary['counts']['unchanged']==expected_keys
        server=ThreadingHTTPServer(('127.0.0.1',0),handler_for(store))
        worker=Thread(target=server.serve_forever,daemon=True);worker.start()
        out=Path(output);out.mkdir(parents=True,exist_ok=True);results=[]
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for width,height,label in ((1440,960,'desktop'),(390,844,'mobile'),(320,720,'narrow')):
                    page=browser.new_page(viewport={'width':width,'height':height});errors=[]
                    page.on('pageerror',lambda e:errors.append(str(e)))
                    page.goto(f'http://127.0.0.1:{server.server_port}')
                    expect(page.locator('#no-changes')).to_be_visible()
                    if width<=600:
                        expect(page.locator('#totals')).to_be_hidden()
                        page.locator('#totals-toggle').click()
                        expect(page.locator('#totals')).to_contain_text(format(store.summary['counts']['unchanged'],','))
                        page.locator('#totals-toggle').click()
                        expect(page.locator('#totals')).to_be_hidden()
                    expect(page.locator('[data-view=ranking]')).to_be_hidden()
                    expect(page.locator('#heatmap tbody tr')).to_have_count(len(store.summary['overview']['indicators']))
                    assert page.locator('#heatmap button:not([disabled])').count()==0
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    page.screenshot(path=out/f'{label}-unchanged.png',full_page=True)
                    page.locator('[data-view=revisions]').click()
                    expect(page.locator('#page')).to_have_text('0 records')
                    expect(page.locator('#page-export')).to_be_disabled()
                    expect(page.locator('#next')).to_be_disabled()
                    expect(page.locator('#indicator option')).to_have_count(len(store.summary['indicators'])+1)
                    page.locator('[data-view=history]').click()
                    expect(page.locator('#history-status')).to_contain_text(after)
                    expect(page.locator('#history-export')).to_be_enabled()
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    assert not errors,errors
                    results.append({'viewport':[width,height],'status':'passed','unchanged_keys':store.summary['counts']['unchanged']})
                    page.close()
                browser.close()
        finally:
            server.shutdown();server.server_close();worker.join();store.db.close()
        (out/'negative-control.json').write_text(json.dumps({'releases':[before,after],'results':results},indent=2))
        print(json.dumps(results))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--real',action='store_true');a=p.parse_args()
    if a.real:
        exercise('releases.sqlite','2026-10-08','2026-11-11','artifacts','artifacts/reserved/negative-control',175560)
    else:
        with TemporaryDirectory() as tmp:
            root=Path(tmp);db=root/'fixture.sqlite';before='2025-01-01';after='2025-02-01'
            with closing(connect(db)) as con:
                for day in (before,after):
                    f=root/(day+'.csv');f.write_text('economy,indicator,year,value\nNGA,I,2020,2\nGBR,I,2021,\n')
                    ingest(con,f,day,'fixture','fixture')
            exercise(db,before,after,root,'artifacts/negative-control',2)
if __name__=='__main__':main()
