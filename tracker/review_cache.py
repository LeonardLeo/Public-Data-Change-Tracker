"""Optional content-addressed derived review index; never caches decisions."""
import hashlib
import json
import sqlite3
import tempfile
from pathlib import Path
from contextlib import closing
from .wdi import digest

ARTIFACTS=('metadata.json','ranking.json','benchmark.json','patterns.json','temporal.json','uncertainty.json')
VERSION='review-index-v1'

def identity(source,before,after,artifacts):
    source=Path(source).resolve()
    # The byte hash represents a stable, closed SQLite source, not a live WAL.
    for suffix in ('-wal','-journal'):
        if Path(str(source)+suffix).exists():raise ValueError('Close source writers before using the review cache')
    root=Path(__file__).resolve().parent
    inputs={'version':VERSION,'source':digest(source),'releases':[before,after],
            'artifacts':{name:digest(Path(artifacts)/name) if (Path(artifacts)/name).is_file() else None for name in ARTIFACTS},
            'implementation':{name:digest(root/name) for name in ('review_cache.py','workspace.py','core.py','overview.py','history.py','journal.py')}}
    return hashlib.sha256(json.dumps(inputs,sort_keys=True).encode()).hexdigest()

def open_index(path):
    return sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True,check_same_thread=False)

def restore(path,key):
    if not path.is_file():return None
    db=None
    try:
        db=open_index(path)
        row=db.execute('SELECT fingerprint,summary FROM cache_manifest').fetchone()
        if not row or row[0]!=key:raise ValueError('Cache identity mismatch')
        if db.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError('Cache integrity check failed')
        summary=json.loads(row[1])
        if not isinstance(summary,dict) or 'decision_token' in summary:raise ValueError('Invalid cached summary')
        # Verify expected record counts; no journal or token is persisted.
        actual=dict(db.execute('SELECT view,count(*) FROM review GROUP BY view'))
        if any(actual.get(v,0)!=n for v,n in summary['views'].items()) or set(actual)-set(summary['views']):
            raise ValueError('Cache view counts differ')
        return db,summary
    except (sqlite3.Error,ValueError,TypeError,KeyError):
        if db:db.close()
        return None

def publish(db,path,key,summary):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(prefix='.review-',suffix='.sqlite',dir=path.parent,delete=False) as staged:
        temp=Path(staged.name)
    try:
        with closing(sqlite3.connect(temp)) as target:
            db.backup(target)
            with target:
                target.execute('CREATE TABLE cache_manifest(fingerprint TEXT PRIMARY KEY,summary TEXT NOT NULL)')
                target.execute('INSERT INTO cache_manifest VALUES (?,?)',(key,json.dumps({k:v for k,v in summary.items() if k not in ('decision_token','cache_status')},allow_nan=False)))
        temp.replace(path)
    finally:temp.unlink(missing_ok=True)
