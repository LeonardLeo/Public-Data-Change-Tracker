"""Populate factual source evidence for the blinded review sample."""
import argparse
from collections import defaultdict,Counter
from contextlib import closing
from decimal import Decimal
import json
import re
from pathlib import Path
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter
from .history import readonly
from .wdi import digest
from .annotations import read_notes

def key(item):
    return item['economy'],item['indicator'],item['year']

def scan(path,manifest,samples):
    if digest(path)!=manifest['workbook_sha256']:raise ValueError('Workbook fingerprint mismatch')
    wanted=defaultdict(set)
    for item in samples:wanted[key(item)[:2]].add(item['year'])
    wb=load_workbook(path,read_only=True,data_only=True)
    try:
        sheet=wb[manifest['worksheet']];found={};columns=None;keys=None;seen=set()
        for n,row in enumerate(sheet.iter_rows(values_only=True),1):
            if n==manifest['header_row']:
                normalized=[str(v or '').strip().casefold() for v in row]
                keys=(normalized.index('country code'),normalized.index('indicator code'))
                columns={}
                for i,v in enumerate(row):
                    m=re.fullmatch(r'(\d{4})(?:\s*\[YR\1\])?',str(v).strip(),re.I)
                    if m:columns[int(m[1])]=i
                continue
            if keys is None:continue
            pair=tuple(str(row[i]).strip() if i<len(row) else '' for i in keys)
            if pair not in wanted:continue
            if pair in seen:raise ValueError('Duplicate source series')
            seen.add(pair)
            for year in wanted[pair]:
                col=columns.get(year)
                if col is None:found[(*pair,year)]={'present':False,'reason':'year column absent','source_row':n}
                else:
                    raw=row[col] if col<len(row) else None
                    val=None if raw is None or str(raw).strip() in ('','..','NA') else str(Decimal(str(raw)))
                    found[(*pair,year)]={'present':True,'value':val,'source_row':n,'cell':get_column_letter(col+1)+str(n)}
        if columns is None:raise ValueError('Source header not found')
        economies={e for e,i in wanted};indicators={i for e,i in wanted}
        notes={}
        for table in ('footnote','country-series','series-time'):
            note=read_notes(wb,table,economies,indicators,manifest['scope']['start'],manifest['scope']['end'])
            notes[table]=note
        output={}
        for item in samples:
            e,i,y=key(item)
            obs=found.get((e,i,y),{'present':False,'reason':'series absent after full worksheet scan'})
            evidence={}
            for table,note_key in [('footnote',(e,i,y)),('country-series',(e,i)),('series-time',(i,y))]:
                note=notes[table]
                evidence[table]={'available':note['available'],'sheet':note.get('sheet'),'rows':note['records'].get(note_key,[])}
            output[(e,i,y)]={'observation':obs,'annotations':evidence,'workbook_sha256':manifest['workbook_sha256'],'worksheet':sheet.title}
        return output
    finally:wb.close()

def same(actual,expected,present):
    if actual['present']!=present:return False
    if not present:return True
    value=actual.get('value')
    return (value is None and expected is None) or (value is not None and expected is not None and Decimal(value)==Decimal(expected))

def populate(db,packet,paths):
    ids=[r['id'] for r in packet['releases']]
    if len(ids)!=2:raise ValueError('Expected two source releases')
    manifests=[]
    for release in packet['releases']:
        row=db.execute('SELECT sha256 FROM releases WHERE id=?',(release['id'],)).fetchone()
        if not row or row[0]!=release['sha256']:raise ValueError('Sample identity mismatch')
        manifest=db.execute('SELECT manifest FROM wdi_manifest WHERE release_id=?',(release['id'],)).fetchone()
        if not manifest:raise ValueError('WDI manifest required')
        manifests.append(json.loads(manifest[0]))
    samples=packet['samples']
    sources=[scan(path,m,samples) for path,m in zip(paths,manifests)]
    counts=Counter();annotation_records=0
    for item in samples:
        checks=[]
        for side,field in enumerate(('earlier_value','later_value')):
            actual=sources[side][key(item)]
            expected_present=not (side==0 and item['change_type']=='added record' or side==1 and item['change_type']=='removed record')
            match=same(actual['observation'],item[field],expected_present)
            if match and expected_present and item.get('source_rows'):
                lineage=item['source_rows'][side]
                match=bool(lineage and lineage['source_row']==actual['observation']['source_row'])
            checks.append(dict(actual,source_match=match,release=ids[side]))
            counts['matched_sides' if match else 'discrepant_sides']+=1
            annotation_records+=sum(len(x['rows']) for x in actual['annotations'].values())
        item['automated_source_evidence']={'checks':checks,'method':'full worksheet key scan and direct source-cell comparison','all_sides_match':all(x['source_match'] for x in checks)}
        counts['matched_samples' if all(x['source_match'] for x in checks) else 'discrepant_samples']+=1
    packet['automated_summary']={**dict(counts),'samples':len(samples),'annotation_rows_attached':annotation_records,'human_reviewed_samples':0}
    return packet

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('earlier_workbook');p.add_argument('later_workbook')
    p.add_argument('--db',default='releases.sqlite');p.add_argument('--sample',default='artifacts/review-sample.json')
    p.add_argument('--output',default='artifacts/review-evidence.json');a=p.parse_args()
    packet=json.loads(Path(a.sample).read_text())
    with closing(readonly(a.db)) as db:result=populate(db,packet,[a.earlier_workbook,a.later_workbook])
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2,ensure_ascii=False))
    print(json.dumps(result['automated_summary']))
    if result['automated_summary'].get('discrepant_samples',0):raise SystemExit('Source discrepancies require investigation')
if __name__=='__main__':main()
