import tempfile
import unittest
from pathlib import Path
from tracker.core import connect,ingest
from tracker.workspace import Store
class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); root=Path(self.temp.name)
        db=root/'test.sqlite'; con=connect(db)
        for day,value in [('2025-01-01',1),('2025-02-01',2)]:
            p=root/(day+'.csv');p.write_text(f'economy,indicator,year,value\nXAA,I,2020,{value}\nXBB,I,2020,{value}\n')
            ingest(con,p,day,'fixture','fixture')
        con.close();self.store=Store(db,'2025-01-01','2025-02-01',root)
    def tearDown(self):self.store.db.close();self.temp.cleanup()
    def test_page(self):
        r=self.store.query('revisions',{'limit':['1'],'offset':['1']});self.assertEqual(r['total'],2);self.assertEqual(len(r['rows']),1)
    def test_filter(self):
        self.assertEqual(self.store.query('revisions',{'economy':['XAA']})['total'],1)
    def test_empty(self):
        self.assertEqual(self.store.query('ranking',{})['total'],0)
    def test_limits(self):
        with self.assertRaises(ValueError):self.store.query('revisions',{'limit':['101']})
    def test_injection(self):
        self.assertEqual(self.store.query('revisions',{'q':["' OR 1=1"]})['total'],0)

    def test_decision_persists(self):
        key=self.store.query('revisions',{})['rows'][0]['decision_key']
        saved=self.store.save_decision(key,'investigate','Check source',0)
        self.assertEqual(saved['current']['state'],'investigate')
        self.assertEqual(self.store.decision(key),saved)
        reopened=Store(self.store.source,'2025-01-01','2025-02-01',self.temp.name)
        try:self.assertEqual(reopened.decision(key),saved)
        finally:reopened.db.close()
    def test_unknown_decision(self):
        with self.assertRaises(ValueError):self.store.save_decision('missing','no action','',0)
    def test_http_origin_and_token(self):
        from http.server import ThreadingHTTPServer
        from threading import Thread
        from urllib.request import Request,urlopen
        from urllib.error import HTTPError
        from tracker.workspace import handler_for
        import json
        server=ThreadingHTTPServer(('127.0.0.1',0),handler_for(self.store))
        t=Thread(target=server.serve_forever,daemon=True);t.start()
        origin=f'http://127.0.0.1:{server.server_port}'
        key=self.store.query('revisions',{})['rows'][0]['decision_key']
        data=json.dumps({'key':key,'state':'no action','note':'','expected':0}).encode()
        def post(headers):
            return urlopen(Request(origin+'/api/decision',data=data,headers=headers),timeout=5)
        try:
            for headers in ({'Content-Type':'application/json'},{'Content-Type':'application/json','Origin':'https://example.invalid','X-Review-Token':self.store.token}):
                with self.assertRaises(HTTPError) as caught:post(headers)
                self.assertEqual(caught.exception.code,403)
            headers={'Content-Type':'application/json','Origin':origin,'X-Review-Token':self.store.token}
            with post(headers) as response:self.assertEqual(response.status,200)
            with self.assertRaises(HTTPError) as caught:post(headers)
            self.assertEqual(caught.exception.code,409)
        finally:server.shutdown();server.server_close();t.join()
