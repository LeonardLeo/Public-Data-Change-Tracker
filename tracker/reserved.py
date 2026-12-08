"""Acquire and evaluate the reserved late-2026 vintages under a locked protocol."""
import argparse
import json
import tempfile
from contextlib import closing
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.parse import urlsplit
from zipfile import is_zipfile
from .core import connect
from .history import readonly
from .wdi import ingest_wdi,INDICATORS,digest
from .temporal import run,load_revisions,pairs_for
from .history import catalog
from .core import compare

LATE={
 '2026-07-15':'https://databank.worldbank.org/data/download/Archive/WDI_excel_2026_07_15.zip',
 '2026-10-08':'https://databankfiles.worldbank.org/public/ddpext_download/Archive/WDI_EXCEL_2026_10_08.zip',
 '2026-11-11':'https://databank.worldbank.org/data/download/Archive/WDI_EXCEL_2026_11_11.zip',
}
EXPECTED=['2024-12-16','2025-01-28','2025-06-05','2025-10-08','2025-12-19','2026-04-09',*LATE]
FROZEN='12288c97b66d9a3e2adad16248a082402539a1da'
LIMIT=150*1024*1024

# Fingerprints recorded in the original locked acquisition artifact, run 48034205794.
RECORDED={
 '2026-07-15':'a107313062fed45c0ad31f033fa33c2b55d53499d5e03fbcbf96ae065cbb9355',
 '2026-10-08':'d558a88e96e860b488972ad8b4c022076dcfe08ac537388071ac2dd3a9309b2e',
 '2026-11-11':'197c3b3010662602f8003528ba92bb6f3630b2f3628758de4d9f36ba25728f7e',
}
def eligibility(db):
    releases=[r for r in catalog(db,'2026-11-11') if r['id']<='2026-11-11']
    if [r['id'] for r in releases]!=EXPECTED:raise ValueError('Unexpected release scope')
    training,hold=pairs_for(releases)
    train,audit=load_revisions(db,training)
    test,test_audit=load_revisions(db,[hold])
    rows=[{'indicator':i,'training_revisions':len(train.get(i,[])),'test_revisions':len(test.get(i,[])),
           'eligible':len(train.get(i,[]))>=100 and len(test.get(i,[]))>=100} for i in sorted(INDICATORS)]
    return {'status':'eligible' if any(r['eligible'] for r in rows) else 'ineligible',
            'threshold':100,'training_pairs':audit,'test_pair':test_audit[0],
            'test_change_counts':compare(db,*hold)['counts'],'indicators':rows,
            'frozen_development_commit':FROZEN,'models_fitted':0,'model_metrics':None}

def acquire(day,root):
    # Always acquire a fresh copy in this explicit evaluation, never silently reuse a cache.
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    dest=root/('WDI_'+day+'.zip')
    with tempfile.NamedTemporaryFile(dir=root,suffix='.part',delete=False) as tmp:
        staging=Path(tmp.name)
    try:
        with urlopen(Request(LATE[day],headers={'User-Agent':'PublicDataChangeTracker/1.0'}),timeout=120) as res,staging.open('wb') as out:
            final=urlsplit(res.geturl())
            if final.scheme!='https' or not (final.hostname or '').endswith('.worldbank.org'):
                raise ValueError('Unexpected archive endpoint')
            size=0
            while chunk:=res.read(1024*1024):
                size+=len(chunk)
                if size>LIMIT:raise ValueError('Archive exceeds size limit')
                out.write(chunk)
        if not is_zipfile(staging):raise ValueError('Not a ZIP archive')
        if digest(staging)!=RECORDED[day]:raise ValueError('Archive differs from original locked acquisition')
        if dest.exists() and digest(dest)!=digest(staging):raise ValueError('Previously acquired archive differs')
        staging.replace(dest)
        return dest
    finally:staging.unlink(missing_ok=True)

def validate_result(result):
    if result['releases']!=EXPECTED:raise ValueError('Unexpected release scope')
    if result['test_pair']['before']!='2026-10-08' or result['test_pair']['after']!='2026-11-11':
        raise ValueError('Reserved pair differs')
    if len(result['training_pairs'])!=7 or any(p['after']>'2026-10-08' for p in result['training_pairs']):
        raise ValueError('Training dates differ from locked protocol')
    if len(result['snapshot_sha256'])!=9 or not result['per_indicator']:raise ValueError('Incomplete result')
    return {scenario:{method:{
        'min_indicator_ap':min(r['scenarios'][scenario][method]['average_precision'] for r in result['per_indicator']),
        'max_indicator_ap':max(r['scenarios'][scenario][method]['average_precision'] for r in result['per_indicator'])}
        for method in methods} for scenario,methods in result['macro_average'].items()}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',default='releases.sqlite')
    p.add_argument('--directory',default='raw/reserved');p.add_argument('--output',default='artifacts/reserved')
    p.add_argument('--eligibility-only',action='store_true');a=p.parse_args();out=Path(a.output);out.mkdir(parents=True,exist_ok=True);manifests=[]
    with closing(connect(a.db)) as db:
        current=[r[0] for r in db.execute('SELECT id FROM releases ORDER BY id')]
        if current!=EXPECTED[:6]:raise ValueError('Start with exactly six development snapshots in a fresh database')
        for day,url in LATE.items():
            path=acquire(day,a.directory)
            manifests.append(ingest_wdi(db,path,day,url,INDICATORS,1960,2025))
            (out/'acquisition.json').write_text(json.dumps(manifests,indent=2))
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Database integrity failure')
    with closing(readonly(a.db)) as db:
        report=eligibility(db)
        (out/'eligibility.json').write_text(json.dumps(report,indent=2))
        print(json.dumps(report,indent=2))
        if a.eligibility_only:return
        if report['status']=='ineligible':raise ValueError('No eligible indicators under frozen protocol')
        result=run(db,'2026-11-11',seed=42)
    heterogeneity=validate_result(result)
    result['frozen_development_commit']=FROZEN
    result['indicator_ap_ranges']=heterogeneity
    (out/'evaluation.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    print(json.dumps({'training_pairs':result['training_pairs'],'test_pair':result['test_pair'],
      'eligible_indicators':len(result['per_indicator']),'skipped':result['skipped'],
      'training_revisions':sum(r['train_rows'] for r in result['per_indicator']),
      'test_revisions':sum(r['test_rows'] for r in result['per_indicator']),
      'macro_average':result['macro_average'],'indicator_ap_ranges':heterogeneity},indent=2))
if __name__=='__main__':main()
