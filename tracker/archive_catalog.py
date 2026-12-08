"""Acquire explicitly catalogued WDI releases and import identical extraction scopes."""
import argparse
import hashlib
import json
from contextlib import closing
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlsplit
from zipfile import is_zipfile
from .core import connect
from .wdi import ingest_wdi, INDICATORS

BASE='https://databank.worldbank.org/data/download/Archive/'
CATALOG={day:BASE+'WDI_excel_'+day.replace('-','_')+'.zip' for day in
         ('2024-12-16','2025-06-05','2025-10-08','2026-04-09')}
MAX_BYTES=150*1024*1024

def download(day,directory):
    url=CATALOG[day]
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    dest=directory/('WDI_'+day+'.zip')
    if dest.exists():
        if dest.stat().st_size>MAX_BYTES or not is_zipfile(dest):
            raise ValueError(f'Invalid cached archive for {day}')
        return dest
    temp=dest.with_suffix('.part')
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
        if not is_zipfile(temp):raise ValueError('Downloaded file is not a ZIP archive')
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
