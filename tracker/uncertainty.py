"""Compare published uncertainty bounds in changed observation footnotes."""
import argparse
import json
import re
from collections import Counter,defaultdict
from decimal import Decimal
from contextlib import closing
from pathlib import Path
from .history import readonly

NUMBER=r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?'
BOUND=re.compile(r'Uncertainty bound is\s+('+NUMBER+r')\s*[-–—]\s*('+NUMBER+r')\s*\.?',re.I)

def interval(raw):
    """Do not guess a missing, malformed or multiply specified bound."""
    candidates=[]
    for note in json.loads(raw):
        description=note.get('description') or ''
        if not description.strip().casefold().startswith('uncertainty bound'):continue
        match=BOUND.fullmatch(description.strip())
        if not match:return None,'unsupported'
        low,high=map(Decimal,match.groups())
        if not low.is_finite() or not high.is_finite() or low>high:return None,'unsupported'
        candidates.append((low,high))
    if not candidates:return None,'absent'
    if len(set(candidates))!=1:return None,'ambiguous'
    return candidates[0],'parsed'

def relation(a,b):
    if a is None:return 'bound added' if b is not None else 'not comparable'
    if b is None:return 'bound removed'
    if a==b:return 'unchanged bounds'
    if a[1]<b[0] or b[1]<a[0]:return 'disjoint bounds'
    return 'overlapping bounds'

def contains(bounds,value):
    if bounds is None or value is None:return None
    return bounds[0]<=Decimal(value)<=bounds[1]

def analyze(db,metadata):
    ids=metadata['releases']
    if len(ids)!=2:raise ValueError('Expected two releases')
    snapshots=[];manifests=[]
    for day in ids:
        r=db.execute('SELECT sha256 FROM releases WHERE id=?',(day,)).fetchone()
        m=db.execute('SELECT manifest FROM wdi_manifest WHERE release_id=?',(day,)).fetchone()
        if not r or not m:raise ValueError('Missing source release')
        snapshots.append(r[0]);manifests.append(json.loads(m[0]))
    if metadata['workbook_sha256']!=[m['workbook_sha256'] for m in manifests]:raise ValueError('Metadata source fingerprints differ')
    footnotes=metadata['annotations']['footnote']
    if not footnotes['comparable']:raise ValueError('Footnotes not comparable')
    notes=footnotes['changes']
    wanted={(r['economy'],r['indicator'],r['year']) for r in notes}
    observations=[]
    for day in ids:
        observations.append({(r[0],r[1],r[2]):r[3] for r in db.execute('SELECT economy,indicator,year,value FROM observations WHERE release_id=?',(day,)) if (r[0],r[1],r[2]) in wanted})
    rows=[];parse_counts=Counter();counts=Counter();by_indicator=defaultdict(Counter)
    for note in notes:
        key=(note['economy'],note['indicator'],note['year'])
        a,sa=interval(note['old']);b,sb=interval(note['new'])
        if sa==sb=='absent':continue
        parse_counts.update([sa,sb])
        kind='not comparable' if sa in ('unsupported','ambiguous') or sb in ('unsupported','ambiguous') else relation(a,b)
        old,new=(obs.get(key) for obs in observations)
        left,right=contains(a,old),contains(b,new)
        outside=left is False or right is False
        row=dict(economy=key[0],indicator=key[1],year=key[2],old=old,new=new,
            old_present=key in observations[0],new_present=key in observations[1],
            old_bounds=[str(x) for x in a] if a else None,new_bounds=[str(x) for x in b] if b else None,
            old_parse=sa,new_parse=sb,old_point_within=left,new_point_within=right,
            status=kind,point_outside_bound=outside,old_rows=note['old_rows'],new_rows=note['new_rows'],
            old_sheet=note['old_sheet'],new_sheet=note['new_sheet'])
        counts[kind]+=1;by_indicator[key[1]][kind]+=1
        rows.append(row)
    rows.sort(key=lambda r:(not r['point_outside_bound'],r['status']!='disjoint bounds',r['indicator'],r['economy'],r['year']))
    return {'releases':ids,'snapshot_sha256':snapshots,'workbook_sha256':metadata['workbook_sha256'],
            'changed_footnote_keys':len(notes),'bound_related_keys':len(rows),'counts':dict(counts),
            'parse_counts':dict(parse_counts),'point_outside_keys':sum(r['point_outside_bound'] for r in rows),
            'by_indicator':{k:dict(v) for k,v in sorted(by_indicator.items())},'rows':rows,
            'limitations':'Only changed footnote keys are examined. Bounds are publisher-reported uncertainty intervals; their confidence level is not inferred. Overlap does not establish statistical significance, and a point outside a reported bound requires source and rounding review, not automatic error classification.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',default='releases.sqlite')
    p.add_argument('--metadata',default='artifacts/metadata.json');p.add_argument('--output',default='artifacts/uncertainty.json');a=p.parse_args()
    metadata=json.loads(Path(a.metadata).read_text())
    with closing(readonly(a.db)) as db:r=analyze(db,metadata)
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,indent=2,allow_nan=False))
    print(json.dumps({k:v for k,v in r.items() if k!='rows'},indent=2))
if __name__=='__main__':main()
