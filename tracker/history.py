"""Bounded observation-year history across compatible immutable releases."""
import json
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

def readonly(path):
    db=sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)
    db.row_factory=sqlite3.Row
    return db

def catalog(db, reference):
    """Only expose releases with the reference kind and extraction scope."""
    ref=db.execute('SELECT * FROM releases WHERE id=?',(reference,)).fetchone()
    if ref is None: raise ValueError('Unknown reference release')
    has_manifest=bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='wdi_manifest'").fetchone())
    manifests={}
    if has_manifest:
        manifests={r['release_id']:json.loads(r['manifest']) for r in db.execute('SELECT * FROM wdi_manifest')}
    scope=manifests.get(reference,{}).get('scope')
    out=[]
    for r in db.execute('SELECT * FROM releases WHERE kind=? ORDER BY id',(ref['kind'],)):
        if manifests.get(r['id'],{}).get('scope')==scope:
            out.append(dict(r))
    return out

def options(db,releases):
    ids=[r['id'] for r in releases]
    if not ids:return {'economies':[],'indicators':[]}
    marks=','.join('?' for _ in ids)
    rows=db.execute(f'SELECT DISTINCT economy,indicator FROM observations WHERE release_id IN ({marks})',ids)
    economies=set();indicators=set()
    for r in rows:economies.add(r['economy']);indicators.add(r['indicator'])
    return {'economies':sorted(economies),'indicators':sorted(indicators)}

def history(db,releases,economy,indicator,cutoff,start=1960,end=2025):
    if not economy or not indicator or len(economy)>32 or len(indicator)>128:
        raise ValueError('Select an economy and indicator')
    if not 1800<=start<=end<=2200 or end-start>150: raise ValueError('Invalid year window')
    if date.fromisoformat(cutoff).isoformat()!=cutoff:raise ValueError('Invalid cutoff date')
    available=[r for r in releases if r['id']<=cutoff]
    if not available:return {'as_of':cutoff,'selected':None,'releases':[],'rows':[],'economy':economy,'indicator':indicator}
    # Restrict response size while retaining the newest compatible releases.
    available=available[-12:]
    rows={y:{} for y in range(start,end+1)}
    for r in available:
        for obs in db.execute('SELECT year,value FROM observations WHERE release_id=? AND economy=? AND indicator=? AND year BETWEEN ? AND ?',
                              (r['id'],economy,indicator,start,end)):
            rows[obs['year']][r['id']]=obs['value']
    output=[]
    for y,values in rows.items():
        output.append({'year':y,'values':[{'release':r['id'],'present':r['id'] in values,'value':values.get(r['id'])} for r in available]})
    return {'as_of':cutoff,'selected':available[-1]['id'],'releases':available,'rows':output,'economy':economy,'indicator':indicator,
            'note':'As-of dates use the latest compatible imported release at or before the cutoff; they do not imply publication coverage between imported releases. Up to 12 most recent releases are shown.'}
