"""Acquire explicitly catalogued WDI releases and import identical extraction scopes."""
import argparse
import tempfile
import json
from contextlib import closing
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
from zipfile import is_zipfile
from .core import connect
from .wdi import ingest_wdi, INDICATORS, digest

BASE='https://databank.worldbank.org/data/download/Archive/'
CATALOG={day:BASE+'WDI_excel_'+day.replace('-','_')+'.zip' for day in
         ('2024-12-16','2025-06-05','2025-10-08','2026-04-09')}
MAX_BYTES=150*1024*1024

EXPECTED_SHA256={
    '2024-12-16':'6c4bc69d159ca520e70e2c27118a5da3cf03d18c7e25be3148cf1a0e709625b1',
    '2025-06-05':'61d2b6fd3c7fc37ea207ed61ddcc3e94ef37a9e56ce1b16d519e631b5698146c',
    '2025-10-08':'9185df6f3029ca6c990d87674dcec60e4633cf0b344bc4ee6459392f1cfdc173',
    '2026-04-09':'40a5cdbc3e39ee0d56decfdb94c4a2d1bff8f0ad0b23e47297c18ef266c7a2e8',
}

def verify_archive(path,day):
    if path.stat().st_size>MAX_BYTES or not is_zipfile(path):
        raise ValueError(f'Invalid archive for {day}: {path}')
    if digest(path)!=EXPECTED_SHA256[day]:
        raise ValueError(f'Archive fingerprint differs from the validated snapshot for {day}: {path}')

def download(day,directory):
    url=CATALOG[day]
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    dest=directory/('WDI_'+day+'.zip')
    if dest.exists():
        verify_archive(dest,day)
        return dest
    with tempfile.NamedTemporaryFile(dir=directory,prefix='.'+day+'-',suffix='.part',delete=False) as staged:
        temp=Path(staged.name)
    try:
        with urlopen(Request(url,headers={'User-Agent':'PublicDataChangeTracker/1.0'}),timeout=120) as src,temp.open('wb') as out:
            final=urlsplit(src.geturl())
            if final.scheme!='https' or not (final.hostname=='worldbank.org' or (final.hostname or '').endswith('.worldbank.org')):
                raise ValueError('Unexpected archive download host')
            count=0
            while chunk:=src.read(1024*1024):
                count+=len(chunk)
                if count>MAX_BYTES:raise ValueError('Archive exceeds download limit')
                out.write(chunk)
        verify_archive(temp,day)
        temp.replace(dest)
        return dest
    finally:
        temp.unlink(missing_ok=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db',default='releases.sqlite');p.add_argument('--directory',default='raw')
    p.add_argument('--releases',nargs='+',choices=sorted(CATALOG),default=sorted(CATALOG))
    p.add_argument('--output',default='artifacts/historical-ingestion.json')
    a=p.parse_args();results=[]
    with closing(connect(a.db)) as db:
        for day in sorted(set(a.releases)):
            file=download(day,a.directory)
            manifest=ingest_wdi(db,file,day,CATALOG[day],INDICATORS,1960,2025)
            results.append(manifest)
            print(json.dumps({'release':day,'observations':manifest['observations'],'missing':manifest['missing'],'archive_sha256':manifest['archive_sha256']}),flush=True)
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(results,indent=2),encoding='utf-8')
if __name__=='__main__':main()
