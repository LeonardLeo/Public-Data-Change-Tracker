"""Local research workspace: immutable source queries and separate decision journal."""
import argparse
import json
import sqlite3
import secrets
import re
from .journal import Journal, Conflict, record_key
from contextlib import closing
from .history import readonly, catalog, options, history
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from .core import compare
from .overview import build_overview,magnitude
from .review_cache import identity,restore,publish

class Store:
    def __init__(self, source, before, after, artifacts, journal_path=None, cache_directory=None):
        self.source=Path(source).resolve()
        decision_path=Path(journal_path).resolve() if journal_path else self.source.with_name(self.source.stem+'-decisions.sqlite')
        if decision_path==self.source or (decision_path.exists() and decision_path.samefile(self.source)):raise ValueError('Journal must not be the source database')
        self.journal=Journal(decision_path)
        self.token=secrets.token_urlsafe(32)
        cache_key=None;cache_path=None
        if cache_directory is not None:
            cache_key=identity(self.source,before,after,artifacts)
            cache_path=Path(cache_directory).resolve()/('review-'+cache_key+'.sqlite')
            if cache_path in (self.source,decision_path) or (cache_path.exists() and (cache_path.samefile(self.source) or cache_path.samefile(decision_path))):
                raise ValueError('Cache must be separate from source and journal')
            cached=restore(cache_path,cache_key)
            if cached:
                self.db,self.summary=cached
                self.summary['decision_token']=self.token
                self.summary['cache_status']='hit'
                self.catalog=self.summary['history_releases']
                return
        self.db=sqlite3.connect(':memory:',check_same_thread=False)
        self.db.execute('CREATE TABLE review (id INTEGER PRIMARY KEY, view TEXT, economy TEXT, indicator TEXT, status TEXT, search TEXT, payload TEXT)')
        self.db.execute('CREATE INDEX review_order ON review(view,id)')
        self.db.execute('CREATE INDEX review_filter ON review(view,indicator,status,economy,id)')
        self.db.execute('CREATE INDEX review_economy ON review(view,economy,id)')
        self.db.execute("CREATE INDEX review_magnitude ON review(view,CAST(json_extract(payload,'$.relative_magnitude') AS REAL) DESC,id)")
        self.db.execute("CREATE INDEX review_decision ON review(json_extract(payload,'$.decision_key'))")
        with closing(readonly(self.source)) as source_db:
            data=compare(source_db,before,after)
            self.catalog=catalog(source_db,after)
            history_options=options(source_db,self.catalog)
            overview=build_overview(source_db,before,after,data['changes'])
        self.summary={k:data[k] for k in ('releases','counts','manifests')}
        self.summary['views']={}
        self.summary['decision_token']=self.token
        self.summary['cache_status']='miss' if cache_path else 'disabled'
        self.summary['history_releases']=self.catalog
        self.summary['history_options']=history_options
        # Limit the overview response to the top ten economies per indicator.
        top={}
        for item in overview['economies']:
            group=top.setdefault(item['indicator'],[])
            if len(group)<10:group.append(item)
        overview['economies']=top
        self.summary['overview']=overview
        self.add('revisions',data['changes'])
        self.summary['indicators']=history_options['indicators']
        self.summary['economies']=history_options['economies']
        self.summary['unchanged_pair']=not data['changes']
        self.summary['statuses']=sorted(data['counts'].keys()-{'unchanged'})
        self.summary['economy_classification']={}
        self.summary['metadata_available']=False
        self.summary['ranking_available']=False
        for name in ('metadata','ranking','benchmark','patterns','uncertainty','source-check'):
            path=Path(artifacts)/(name+'.json')
            if not path.is_file(): continue
            doc=json.loads(path.read_text())
            if name=='source-check':
                # Legacy source-check artifact lacks release identifiers.
                continue
            if doc.get('releases')!=[before,after]: continue
            if name=='metadata':
                expected=[m['workbook_sha256'] for m in data['manifests']]
                if doc.get('workbook_sha256')!=expected: continue
                records=[dict(r,table=table,status=r['kind'],
                              indicator=r['code'] if table=='series' else '',
                              economy=r['code'] if table=='country' else '')
                         for table in ('series','country') for r in doc[table]['changes']]
                self.add('metadata',records)
                annotations=doc.get('annotations',{})
                self.summary['annotation_coverage']={name:{k:v for k,v in item.items() if k!='changes'}|{'change_count':len(item['changes'])} for name,item in annotations.items()}
                notes=[dict(row,table=name,status=row['kind']) for name,item in annotations.items() for row in item['changes']]
                self.add('annotations',notes)
                self.summary['metadata_available']=True
                self.summary['economy_classification']=doc.get('country_classification',{}).get('later',{})
            elif name=='ranking':
                if doc.get('snapshot_sha256')!=[r['sha256'] for r in data['releases']]: continue
                # Validate every ranked value against the exact current snapshot.
                revisions={(r['economy'],r['indicator'],r['year']):r
                           for r in data['changes'] if r['status']=='revised'}
                rows=doc['review_queue']
                if not all((r['economy'],r['indicator'],r['year']) in revisions and
                           all(revisions[(r['economy'],r['indicator'],r['year'])][k]==r[k] for k in ('old','new')) for r in rows):
                    continue
                self.add('ranking',[dict(r,status='flagged' if r['flag'] else 'review',
                    lineage=revisions[(r['economy'],r['indicator'],r['year'])].get('lineage',[])) for r in rows])
                self.summary['ranking_available']=True
                self.summary['models']=doc['per_indicator']
            elif name=='uncertainty':
                if doc.get('snapshot_sha256')==[r['sha256'] for r in data['releases']] and doc.get('workbook_sha256')==[m['workbook_sha256'] for m in data['manifests']]:
                    self.summary['uncertainty']={k:v for k,v in doc.items() if k!='rows'}
                    self.add('uncertainty',doc['rows'])
            elif name=='patterns':
                if doc.get('snapshot_sha256')==[r['sha256'] for r in data['releases']]:
                    self.summary['patterns']={k:doc[k] for k in ('clusters','eda','holdout_metrics','holdout_seed_stability_ari','train_profiles','test_profiles','limitations')}
                    self.add('patterns',[dict(row,status=str(row['cluster'])) for row in doc['members']])
            else:
                if doc.get('snapshot_sha256')==[r['sha256'] for r in data['releases']]:
                    self.summary['benchmark']=doc.get('macro_average',{})
        self.db.commit()
        temporal_path=Path(artifacts)/'temporal.json'
        if temporal_path.is_file():
            doc=json.loads(temporal_path.read_text())
            observed={r['id']:r['sha256'] for r in self.catalog}
            ids=doc.get('releases',[]); hashes=doc.get('snapshot_sha256',[])
            if len(ids)>=4 and len(ids)==len(hashes) and all(observed.get(k)==v for k,v in zip(ids,hashes)):
                self.summary['temporal']={k:doc[k] for k in ('training_pairs','test_pair','macro_average','limitations')}
        if cache_path is not None:
            if identity(self.source,before,after,artifacts)!=cache_key:
                self.db.close();raise ValueError('Source or artifacts changed during cache construction')
            publish(self.db,cache_path,cache_key,self.summary)


    def history(self,params):
        get=lambda key,default='':params.get(key,[default])[0]
        with closing(readonly(self.source)) as db:
            return history(db,self.catalog,get('economy'),get('indicator'),get('cutoff',self.catalog[-1]['id']),int(get('start','1960')),int(get('end','2025')))

    def has_decision_key(self,key):
        return isinstance(key,str) and bool(self.db.execute("SELECT 1 FROM review WHERE json_extract(payload,'$.decision_key')=? LIMIT 1",(key,)).fetchone())

    def decision(self,key):
        if not self.has_decision_key(key):raise ValueError('Unknown observation')
        return self.journal.get(key)

    def save_decision(self,key,state,note,expected):
        if not self.has_decision_key(key):raise ValueError('Unknown observation')
        return self.journal.append(key,state,note,expected)

    def add(self,view,records):
        if view in ('revisions','ranking'):
            for r in records:
                r['decision_key']=record_key(self.summary['releases'],r)
                if view=='revisions' and r['status']=='revised':r['relative_magnitude']=magnitude(r['old'],r['new'])
        self.db.executemany('INSERT INTO review(view,economy,indicator,status,search,payload) VALUES (?,?,?,?,?,?)',
            ((view,r.get('economy',''),r.get('indicator',''),r.get('status',''),
              ' '.join(str(r.get(k,'')) for k in ('economy','indicator','code','field','year','status')).lower(),
              json.dumps(r,ensure_ascii=False)) for r in records))
        self.summary['views'][view]=len(records)

    def query(self,view,params):
        if view not in ('revisions','metadata','ranking','patterns','annotations','uncertainty'): raise ValueError('Unknown view')
        get=lambda k,default='':params.get(k,[default])[0]
        offset=int(get('offset','0')); limit=int(get('limit','25'))
        if not 0<=offset<=1_000_000_000 or not 1<=limit<=100: raise ValueError('Invalid page')
        where=['view=?']; args=[view]
        for key in ('economy','indicator','status'):
            value=get(key)
            if value: where.append(key+'=?');args.append(value)
        scope=get('scope')
        if scope:
            if scope not in ('aggregate','region assigned','unclassified') or view in ('metadata','annotations'):raise ValueError('Invalid economy scope')
            classified=self.summary['economy_classification']
            codes=[code for code in self.summary['economies'] if classified.get(code,{}).get('scope','unclassified')==scope]
            if not codes:return {'total':0,'offset':offset,'limit':limit,'rows':[]}
            where.append('economy IN ('+','.join('?' for _ in codes)+')');args.extend(codes)
        decade=get('decade')
        if decade:
            if view!='revisions' or not decade.isdigit() or not 1800<=int(decade)<=2200 or int(decade)%10:raise ValueError('Invalid decade')
            where.append("CAST(json_extract(payload,'$.year') AS INTEGER) BETWEEN ? AND ?")
            args.extend([int(decade),int(decade)+9])
        q=get('q').lower().strip()
        if len(q)>100: raise ValueError('Search too long')
        if q: where.append('instr(search,?)>0');args.append(q)
        sort=get('sort','source')
        if sort not in ('source','magnitude') or (sort=='magnitude' and view!='revisions'):raise ValueError('Invalid sort')
        if sort=='magnitude':where.append("status='revised'")
        order="CAST(json_extract(payload,'$.relative_magnitude') AS REAL) DESC,id" if sort=='magnitude' else 'id'
        clause=' AND '.join(where)
        count=self.db.execute('SELECT count(*) FROM review WHERE '+clause,args).fetchone()[0]
        rows=self.db.execute('SELECT payload FROM review WHERE '+clause+' ORDER BY '+order+' LIMIT ? OFFSET ?',args+[limit,offset])
        payload=[json.loads(r[0]) for r in rows]
        if view not in ('metadata','annotations'):
            for row in payload:
                classification=self.summary['economy_classification'].get(row.get('economy'),{})
                row['economy_scope']=classification.get('scope','unclassified')
                row['region']=classification.get('region')
        return {'total':count,'offset':offset,'limit':limit,'rows':payload}

def handler_for(store):
    html=(Path(__file__).resolve().parent.parent/'web'/'workspace.html').read_bytes()
    class Handler(BaseHTTPRequestHandler):
        timeout=15
        def send(self,status,kind,payload):
            self.send_response(status);self.send_header('Content-Type',kind)
            self.send_header('Content-Length',str(len(payload)));self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; object-src 'none'; frame-ancestors 'none'")
            self.end_headers();self.wfile.write(payload)
        def local_host(self):
            hosts=self.headers.get_all('Host',[])
            return len(hosts)==1 and hosts[0] in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')
        def do_POST(self):
            if not self.local_host() or self.headers.get('Origin')!='http://'+self.headers.get('Host','') or not secrets.compare_digest(self.headers.get('X-Review-Token',''),store.token):
                self.send(403,'application/json',b'{"error":"Forbidden"}');return
            if self.path!='/api/decision':self.send(404,'text/plain',b'Not found');return
            try:
                if self.headers.get('Transfer-Encoding') or len(self.headers.get_all('Content-Length',[]))!=1:raise ValueError('Invalid body framing')
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=8192 or self.headers.get_content_type()!='application/json':raise ValueError('Invalid body')
                raw=self.rfile.read(n)
                if len(raw)!=n:raise ValueError('Incomplete body')
                doc=json.loads(raw)
                if not isinstance(doc,dict):raise ValueError('Invalid body')
                result=store.save_decision(doc.get('key'),doc.get('state'),doc.get('note'),doc.get('expected'))
                self.send(200,'application/json',json.dumps(result).encode())
            except Conflict as exc:self.send(409,'application/json',json.dumps({'error':str(exc)}).encode())
            except (ValueError,TypeError,UnicodeError):self.send(400,'application/json',b'{"error":"Invalid decision; check state and note"}')
        def do_GET(self):
            if not self.local_host():self.send(403,'text/plain',b'Forbidden');return
            try:
                if len(self.path)>4096:raise ValueError('Request target too long')
                url=urlsplit(self.path)
                params=parse_qs(url.query,max_num_fields=16)
                if any(len(values)!=1 for values in params.values()):raise ValueError('Repeated parameters')
                if url.path=='/': self.send(200,'text/html; charset=utf-8',html);return
                if url.path=='/api/summary': data=store.summary
                elif url.path=='/api/decision':data=store.decision(params.get('key',[''])[0])
                elif url.path=='/api/history': data=store.history(params)
                elif url.path.startswith('/api/review/'): data=store.query(url.path.split('/')[-1],params)
                else: self.send(404,'text/plain',b'Not found');return
                self.send(200,'application/json',json.dumps(data,allow_nan=False).encode())
            except (ValueError,IndexError):
                self.send(400,'application/json',b'{"error":"Invalid request"}')
    return Handler

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('before');p.add_argument('after')
    p.add_argument('--db',default='releases.sqlite');p.add_argument('--artifacts',default='artifacts')
    p.add_argument('--port',type=int,default=8000);p.add_argument('--journal',default=None);p.add_argument('--cache-directory',default=None);a=p.parse_args()
    store=Store(a.db,a.before,a.after,a.artifacts,a.journal,a.cache_directory)
    server=ThreadingHTTPServer(('127.0.0.1',a.port),handler_for(store))
    print(f'Workspace: http://127.0.0.1:{a.port}',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close();store.db.close()
if __name__=='__main__':main()
