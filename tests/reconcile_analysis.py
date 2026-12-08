"""Independent artifact and numeric-denominator reconciliation on real snapshots."""
from collections import Counter
from contextlib import closing
from decimal import Decimal
from pathlib import Path
import json
from tracker.history import readonly
from tracker.workspace import Store

def identity(row):
    return row['economy'],row['indicator'],row['year']

def reference_bound(raw):
    # Independent split-based check for the observed reference note format.
    found=[]
    for note in json.loads(raw):
        value=note.get('description') or ''
        if value.casefold().startswith('uncertainty bound is '):
            pieces=value[len('Uncertainty bound is '):].split(' - ')
            if len(pieces)!=2:raise ValueError('Unexpected reference bound format')
            found.append(tuple(map(Decimal,pieces)))
    if not found:return None
    if len(set(found))!=1:raise ValueError('Ambiguous reference bounds')
    return found[0]

def main():
    metadata=json.loads(Path('artifacts/metadata.json').read_text())
    intervals=json.loads(Path('artifacts/uncertainty.json').read_text())
    before,after=metadata['releases']
    with closing(readonly('releases.sqlite')) as db:
        observations=[]
        for release in (before,after):
            observations.append({(r[0],r[1],r[2]):r[3] for r in db.execute(
                'SELECT economy,indicator,year,value FROM observations WHERE release_id=?',(release,))})
    a,b=observations
    comparable=Counter();revised=Counter()
    for key in a.keys()&b.keys():
        x,y=a[key],b[key]
        if x is None or y is None:continue
        cell=(key[1],key[2]//10*10)
        comparable[cell]+=1
        if Decimal(x)!=Decimal(y):revised[cell]+=1
    store=Store('releases.sqlite',before,after,'artifacts')
    try:
        cells=store.summary['overview']['cells']
        assert len({(r['indicator'],r['decade']) for r in cells})==len(cells)
        assert set(comparable)<={(r['indicator'],r['decade']) for r in cells}
        for cell in cells:
            k=(cell['indicator'],cell['decade'])
            assert cell['comparable']==comparable[k] and cell['revised']==revised[k]
            assert cell['rate']==(revised[k]/comparable[k] if comparable[k] else None)
        assert sum(revised.values())==59664
        notes={identity(r):r for r in metadata['annotations']['footnote']['changes']}
        expected={k for k,r in notes.items() if reference_bound(r['old']) is not None or reference_bound(r['new']) is not None}
        rows=intervals['rows']
        assert expected=={identity(r) for r in rows} and len(expected)==len(rows)
        counts=Counter();checks=0
        for r in rows:
            key=identity(r);note=notes[key]
            left,right=(reference_bound(note[s]) for s in ('old','new'))
            if left is None:status='bound added'
            elif right is None:status='bound removed'
            elif left==right:status='unchanged bounds'
            elif max(left[0],right[0])<=min(left[1],right[1]):status='overlapping bounds'
            else:status='disjoint bounds'
            assert r['status']==status
            counts[status]+=1
            for side,source,bounds in [('old',a,left),('new',b,right)]:
                value=source.get(key)
                assert r[side+'_present']==(key in source) and r[side]==value
                assert (tuple(map(Decimal,r[side+'_bounds'])) if r[side+'_bounds'] else None)==bounds
                assert r[side+'_rows']==note[side+'_rows']
                flag=None if bounds is None or value is None else bounds[0]<=Decimal(value)<=bounds[1]
                assert r[side+'_point_within']==flag
                checks+=flag is not None
        assert dict(counts)==intervals['counts']
        assert store.summary['views']['uncertainty']==len(rows)
        result={'overview_cells':len(cells),'comparable_numeric_keys':sum(comparable.values()),
                'numeric_revisions':sum(revised.values()),'interval_keys':len(rows),
                'point_containment_checks':checks,'interval_counts':dict(counts),
                'scope':'Independent database and metadata artifact reconciliation; source workbook verification is covered separately.',
                'status':'passed'}
        Path('artifacts/analysis-reconciliation.json').write_text(json.dumps(result,indent=2))
        print(json.dumps(result,indent=2))
    finally:store.db.close()
if __name__=='__main__':main()
