"""Independently reconcile sampled stored observations with workbook cells."""
import argparse
from collections import defaultdict
from decimal import Decimal
import json
from pathlib import Path
from random import Random
from openpyxl import load_workbook
from .core import connect, compare
from .wdi import digest

def source_cells(path,manifest,wanted):
    if digest(path)!=manifest['workbook_sha256']: raise ValueError('Workbook fingerprint mismatch')
    wb=load_workbook(path,read_only=True,data_only=True)
    try:
        ws=wb[manifest['worksheet']]
        rows=ws.iter_rows(values_only=True)
        header=None; found={}
        for n,row in enumerate(rows,1):
            if n==manifest['header_row']:
                header={int(str(v).strip()[:4]):i for i,v in enumerate(row)
                        if str(v).strip()[:4].isdigit() and len(str(v).strip())>=4}
                continue
            if n not in wanted: continue
            if header is None: raise ValueError('Header not found')
            for r in wanted[n]:
                if r['economy'] not in row[:4] or r['indicator'] not in row[:4]:
                    raise ValueError(f'Source key mismatch at row {n}')
                if r['year'] not in header:
                    found[(r['economy'],r['indicator'],r['year'])]=('absent',None)
                    continue
                value=row[header[r['year']]] if header[r['year']]<len(row) else None
                parsed=None if value is None or str(value).strip() in ('','..','NA') else Decimal(str(value))
                found[(r['economy'],r['indicator'],r['year'])]=('present',parsed)
        return found
    finally: wb.close()

def verify(db,before,after,paths,per_status=20,seed=42):
    result=compare(db,before,after)
    if not result['manifests']: raise ValueError('Requires WDI manifests')
    rng=Random(seed); categories=defaultdict(list)
    for item in result['changes']: categories[item['status']].append(item)
    samples=[r for status,items in sorted(categories.items()) for r in rng.sample(items,min(per_status,len(items)))]
    counts=defaultdict(int)
    for side,path in enumerate(paths):
        wanted=defaultdict(list)
        for r in samples:
            line=r['lineage'][side]
            if line: wanted[line['source_row']].append(r)
        values=source_cells(path,result['manifests'][side],wanted)
        for r in samples:
            key=(r['economy'],r['indicator'],r['year'])
            expected_absent=(side==0 and r['status']=='added record') or (side==1 and r['status']=='removed record')
            if not r['lineage'][side]:
                if not expected_absent: raise ValueError(f'Missing lineage: {key}')
                # No row exists in the imported series register. Cannot independently
                # prove source absence without scanning the full key index.
                continue
            if key not in values: raise ValueError(f'Source row not found: {key}')
            presence,value=values[key]
            if expected_absent:
                if presence!='absent': raise ValueError(f'Expected absent year: {key}')
            else:
                raw=r['old' if side==0 else 'new']
                expected=None if raw is None else Decimal(raw)
                if presence!='present' or expected!=value: raise ValueError(f'Value mismatch: {key}')
            counts[r['status']]+=1
    return {'sampled_records':len(samples),'checked_source_cells_or_absent_years':sum(counts.values()),
            'checks_by_status':dict(counts),'seed':seed,'per_status':per_status,
            'limitations':'Missing series require separate full source-key scanning; checked numeric cells use workbook reader precision.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('before');p.add_argument('after')
    p.add_argument('earlier_workbook');p.add_argument('later_workbook');p.add_argument('--db',default='releases.sqlite')
    p.add_argument('--output',default='artifacts/source-check.json');a=p.parse_args()
    with connect(a.db) as db: result=verify(db,a.before,a.after,[a.earlier_workbook,a.later_workbook])
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))
if __name__=='__main__': main()
