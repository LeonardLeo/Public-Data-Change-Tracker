"""Local HTTP load checks and process memory measurement."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.request import urlopen
from urllib.parse import urlencode
import json
import statistics
import time
from .workspace import Store,handler_for

def rss():
    path=Path('/proc/self/status')
    if not path.exists():return {}
    values={}
    for line in path.read_text().splitlines():
        if line.startswith(('VmRSS:','VmHWM:')):
            k,v=line.split(':',1);values[k+'_bytes']=int(v.strip().split()[0])*1024
    return values

def measure(source,before,after,artifacts):
    with TemporaryDirectory() as tmp:
        initial=rss();start=time.perf_counter()
        store=Store(source,before,after,artifacts,Path(tmp)/'journal.sqlite')
        startup=time.perf_counter()-start;after_start=rss()
        server=ThreadingHTTPServer(('127.0.0.1',0),handler_for(store))
        worker=Thread(target=server.serve_forever,daemon=True);worker.start()
        url=f'http://127.0.0.1:{server.server_port}'
        scenarios=[('revisions',{}),('revisions',{'offset':max(0,store.summary['views']['revisions']-25)}),
                   ('revisions',{'indicator':store.summary['indicators'][0]}),('revisions',{'q':'NO_SUCH_CODE_987654'}),
                   ('metadata',{}),('ranking',{}),('patterns',{})]
        expected=[]
        for view,params in scenarios:
            expected.append(store.query(view,{k:[str(v)] for k,v in params.items()}))
        def request(i):
            index=i%len(scenarios);view,params=scenarios[index];t=time.perf_counter()
            with urlopen(url+'/api/review/'+view+'?'+urlencode(params),timeout=15) as response:
                data=json.load(response)
            elapsed=(time.perf_counter()-t)*1000
            if data!=expected[index]:raise ValueError('Concurrent HTTP response differs from expected')
            return elapsed
        try:
            measurements=[]
            for clients in (1,4,8):
                start=time.perf_counter()
                with ThreadPoolExecutor(max_workers=clients) as pool:times=list(pool.map(request,range(56)))
                duration=time.perf_counter()-start;ordered=sorted(times)
                measurements.append({'clients':clients,'requests':len(times),'median_ms':statistics.median(times),
                                     'p95_ms':ordered[min(len(ordered)-1,int(.95*len(ordered)))],
                                     'requests_per_second':len(times)/duration,'errors':0})
            return {'startup_seconds_uninstrumented':startup,'rss_initial':initial,'rss_after_startup':after_start,
                    'rss_after_load':rss(),'measurements':measurements,
                    'limitations':'Loopback HTTP with a single local process and small bounded query mix, not remote or production load testing. Linux RSS includes native allocations and current process activity.'}
        finally:
            server.shutdown();server.server_close();worker.join();store.db.close()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('before');p.add_argument('after')
    p.add_argument('--db',default='releases.sqlite');p.add_argument('--artifacts',default='artifacts')
    p.add_argument('--output',default='artifacts/http-performance.json');a=p.parse_args()
    result=measure(a.db,a.before,a.after,a.artifacts);out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
if __name__=='__main__':main()
