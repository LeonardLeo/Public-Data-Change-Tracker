"""Compare cold and warm derived-index startup and verify exact outputs."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from .workspace import Store
from .http_performance import rss

def measure(source,before,after,artifacts):
    with TemporaryDirectory() as tmp:
        root=Path(tmp);times=[];payload=None
        for expected in ('miss','hit','hit'):
            start=time.perf_counter()
            store=Store(source,before,after,artifacts,root/'journal.sqlite',root/'cache')
            elapsed=time.perf_counter()-start
            try:
                assert store.summary['cache_status']==expected
                data={v:store.query(v,{}) for v in store.summary['views']}
                summary={k:v for k,v in store.summary.items() if k not in ('decision_token','cache_status')}
                if payload is None:payload=(summary,data)
                assert payload==(summary,data)
                times.append({'cache_status':expected,'seconds':elapsed,'process_memory':rss()})
            finally:store.db.close()
        return {'runs':times,'cache_bytes':sum(p.stat().st_size for p in (root/'cache').glob('*.sqlite')),
                'limitations':'Same-process sequential reopen timings. OS filesystem cache may benefit later opens; RSS includes prior allocations and is not isolated per run. Content-addressed derived index is optional and requires closed source writers.'}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('before');p.add_argument('after')
    p.add_argument('--db',default='releases.sqlite');p.add_argument('--artifacts',default='artifacts')
    p.add_argument('--output',default='artifacts/cache-performance.json');a=p.parse_args()
    r=measure(a.db,a.before,a.after,a.artifacts);out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
if __name__=='__main__':main()
