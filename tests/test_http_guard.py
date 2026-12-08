"""Exercise malformed request handling without altering source data."""
import json
import tempfile
import unittest
from contextlib import closing
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from tracker.core import connect,ingest
from tracker.workspace import Store,handler_for

class RequestGuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();root=Path(self.tmp.name)
        self.source=root/'data.sqlite'
        with closing(connect(self.source)) as db:
            for day,value in [('2025-01-01','1'),('2025-02-01','2')]:
                p=root/(day+'.csv');p.write_text('economy,indicator,year,value\nNGA,I,2020,'+value+'\n')
                ingest(db,p,day,'fixture','fixture')
        self.store=Store(self.source,'2025-01-01','2025-02-01',root)
        self.server=ThreadingHTTPServer(('127.0.0.1',0),handler_for(self.store))
        self.thread=Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join()
        self.store.db.close();self.tmp.cleanup()
    def request(self,method,path,headers=None,body=None):
        with closing(HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)) as conn:
            conn.request(method,path,body=body,headers=headers or {})
            res=conn.getresponse();return res.status,res.read()
    def test_overflow_and_parameter_flood(self):
        for path in ('/api/review/revisions?offset=999999999999999999999',
                     '/api/review/revisions?limit=1&limit=2',
                     '/api/review/revisions?'+ '&'.join('x'+str(i)+'=1' for i in range(17))):
            self.assertEqual(self.request('GET',path)[0],400)
        self.assertEqual(self.request('GET','/api/review/revisions')[0],200)
    def test_host_header(self):
        self.assertEqual(self.request('GET','/api/summary',{'Host':'untrusted.invalid'})[0],403)
    def test_invalid_json_and_oversized_body(self):
        headers={'Origin':'http://127.0.0.1:'+str(self.server.server_port),
                 'X-Review-Token':self.store.token,'Content-Type':'application/json'}
        for body in (b'{bad json',b'x'*8193):
            self.assertEqual(self.request('POST','/api/decision',headers,body)[0],400)
        key=self.store.query('revisions',{})['rows'][0]['decision_key']
        self.assertEqual(self.store.decision(key)['current']['state'],'unreviewed')
    def test_read_only_source(self):
        with closing(connect(self.source)) as db:
            before=list(map(tuple,db.execute('SELECT * FROM observations ORDER BY release_id')))
        key=self.store.query('revisions',{})['rows'][0]['decision_key']
        self.store.save_decision(key,'investigate','Source review',0)
        with closing(connect(self.source)) as db:
            self.assertEqual(before,list(map(tuple,db.execute('SELECT * FROM observations ORDER BY release_id'))))
