"""Measure local startup and bounded-query performance without timing claims in advance."""
import argparse
import json
import statistics
import time
import tracemalloc
from pathlib import Path
from tempfile import TemporaryDirectory
from .workspace import Store

def measure(source,before,after,artifacts,repeats=30):
    if not 5<=repeats<=200:raise ValueError('Invalid repeat count')
    with TemporaryDirectory() as tmp:
        tracemalloc.start();start=time.perf_counter()
        store=Store(source,before,after,artifacts,Path(tmp)/'decisions.sqlite')
        startup=time.perf_counter()-start
        _,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
        try:
            requests={'first_page':('revisions',{}),'last_page':('revisions',{'offset':[str(max(0,store.summary['views']['revisions']-25))]}),
                      'indicator_filter':('revisions',{'indicator':[store.summary['indicators'][0]]}),
                      'economy_filter':('revisions',{'economy':[store.summary['economies'][0]]}),
                      'no_match':('revisions',{'q':['NO_SUCH_CODE_987654']}),
                      'metadata_page':('metadata',{}),'ranking_page':('ranking',{})}
            metrics={}
            for name,(view,params) in requests.items():
                times=[];sizes=[]
                for _ in range(repeats):
                    t=time.perf_counter();r=store.query(view,params);encoded=json.dumps(r).encode()
                    times.append((time.perf_counter()-t)*1000);sizes.append(len(encoded))
                    assert len(r['rows'])<=25
                ordered=sorted(times)
                metrics[name]={'median_ms':statistics.median(times),'p95_ms':ordered[min(len(ordered)-1,int(.95*len(ordered)))],
                               'max_response_bytes':max(sizes),'returned_rows':len(r['rows'])}
            return {'releases':[r['id'] for r in store.summary['releases']],'views':store.summary['views'],
                    'startup_seconds_with_tracemalloc':startup,'peak_python_allocated_bytes':peak,
                    'repeat_count':repeats,'queries':metrics,'limitations':'Local in-process measurement includes JSON serialization but not HTTP/network/rendering. tracemalloc excludes native SQLite allocations and adds startup overhead. Not a concurrent load test.'}
        finally:store.db.close()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('before');p.add_argument('after')
    p.add_argument('--db',default='releases.sqlite');p.add_argument('--artifacts',default='artifacts');p.add_argument('--output',default='artifacts/performance.json')
    a=p.parse_args();r=measure(a.db,a.before,a.after,a.artifacts);out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
if __name__=='__main__':main()
