import csv
import hashlib
import io
import json
import re
import sqlite3
from datetime import date
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path
from collections import Counter

SCHEMA = '''
PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS releases(id TEXT PRIMARY KEY, source TEXT NOT NULL,
 sha256 TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('fixture','official')));
CREATE TABLE IF NOT EXISTS observations(release_id TEXT REFERENCES releases(id),
 economy TEXT NOT NULL, indicator TEXT NOT NULL, year INTEGER NOT NULL, value TEXT,
 PRIMARY KEY(release_id,economy,indicator,year));
'''

def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db

def number(raw):
    raw = str(raw if raw is not None else '').strip()
    if raw in ('', '..', 'NA'): return None
    try: val = Decimal(raw)
    except InvalidOperation as exc: raise ValueError(f'Invalid value: {raw}') from exc
    if not val.is_finite() or len(val.as_tuple().digits)>100 or abs(val.adjusted())>100:
        raise ValueError('Invalid numeric magnitude')
    return format(val, 'f')

def parse(raw):
    with io.StringIO(raw.decode('utf-8-sig'), newline='') as f:
        reader = csv.DictReader(f)
        if not {'economy','indicator','year','value'} <= set(reader.fieldnames or []):
            raise ValueError('Expected economy, indicator, year, value columns')
        for r in reader:
            e, i = r['economy'].strip(), r['indicator'].strip()
            if not e or not i or not re.fullmatch(r'[A-Z0-9]{3}',e): raise ValueError('Invalid key')
            y = int(r['year'])
            if not 1800 <= y <= 2200: raise ValueError('Invalid observation year')
            yield e,i,y,number(r['value'])

def ingest(db, path, release, source, kind):
    if date.fromisoformat(release).isoformat()!=release: raise ValueError('Use ISO release date')
    if not source.strip(): raise ValueError('Source required')
    raw = Path(path).read_bytes(); digest = hashlib.sha256(raw).hexdigest()
    old = db.execute('SELECT * FROM releases WHERE id=?',(release,)).fetchone()
    if old:
        if (old['sha256'],old['source'],old['kind']) != (digest,source,kind): raise ValueError('Release is immutable')
        return False
    with db:
        db.execute('INSERT INTO releases VALUES (?,?,?,?)',(release,source,digest,kind))
        db.executemany('INSERT INTO observations VALUES (?,?,?,?,?)',((release,*r) for r in parse(raw)))
        if db.execute('SELECT count(*) FROM observations WHERE release_id=?',(release,)).fetchone()[0]==0: raise ValueError('Empty release')
    return True

def compare(db, before, after):
    if before>=after: raise ValueError('Select an earlier and a later release')
    releases=[db.execute('SELECT * FROM releases WHERE id=?',(x,)).fetchone() for x in (before,after)]
    if not all(releases): raise ValueError('Unknown release')
    if releases[0]['kind']!=releases[1]['kind']: raise ValueError('Cannot mix fixture and official data')
    # Refuse comparisons across different WDI extraction scopes or generic CSVs.
    lineage = {}
    manifest_data = []
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='wdi_manifest'").fetchone():
        manifests=[db.execute('SELECT manifest FROM wdi_manifest WHERE release_id=?',(x,)).fetchone() for x in (before,after)]
        if any(manifests):
            if not all(manifests): raise ValueError('Cannot compare WDI archive to generic snapshot')
            a,b=[json.loads(m[0]) for m in manifests]
            if a['scope']!=b['scope']: raise ValueError('Cannot compare different WDI extraction scopes')
            manifest_data=[a,b]
            for series in db.execute('SELECT * FROM wdi_series WHERE release_id IN (?,?)',(before,after)):
                lineage[(series['release_id'],series['economy'],series['indicator'])]=dict(series)
    query='''WITH a AS (SELECT * FROM observations WHERE release_id=?),
    b AS (SELECT * FROM observations WHERE release_id=?),
    keys AS (SELECT economy,indicator,year FROM a UNION SELECT economy,indicator,year FROM b)
    SELECT k.*,a.value AS old,b.value AS new,a.release_id AS pa,b.release_id AS pb
    FROM keys k LEFT JOIN a USING(economy,indicator,year) LEFT JOIN b USING(economy,indicator,year)
    ORDER BY economy,indicator,year'''
    rows=[]; counts=Counter()
    for r in db.execute(query,(before,after)):
        old,new=r['old'],r['new']; delta=None; relative=None
        if not r['pa']: status='added record'
        elif not r['pb']: status='removed record'
        elif old is None and new is not None: status='value filled'
        elif old is not None and new is None: status='value withdrawn'
        elif old is None or Decimal(old)==Decimal(new): status='unchanged'
        else:
            status='revised'
            with localcontext() as ctx:
                ctx.prec=320
                d=Decimal(new)-Decimal(old); delta=str(d)
                if Decimal(old)!=0:
                    ctx.prec=30
                    relative=str(d/abs(Decimal(old))*100)
        counts[status]+=1
        if status!='unchanged':
            item=dict(economy=r['economy'],indicator=r['indicator'],year=r['year'],old=old,new=new,status=status,delta=delta,relative=relative)
            if manifest_data:
                item['lineage']=[lineage.get((d,r['economy'],r['indicator'])) for d in (before,after)]
            rows.append(item)
    return {'releases':[dict(r) for r in releases],'counts':dict(counts),'changes':rows,'manifests':manifest_data}

def report(db,before,after,out):
    result=compare(db,before,after)
    # Prevent user-provided text from closing an inline script element.
    payload=json.dumps(result,ensure_ascii=True).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    template=(Path(__file__).resolve().parent.parent/'web'/'report.html').read_text()
    Path(out).write_text(template.replace('/*REPORT_DATA*/',payload),encoding='utf-8')
    return result
