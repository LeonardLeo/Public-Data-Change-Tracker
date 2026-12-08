"""Acquire the original comparison workbooks without bundling external data."""
import argparse
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.parse import urlsplit
from tempfile import TemporaryDirectory,NamedTemporaryFile
import shutil
from .wdi import digest,workbook_path

BASE='https://databank.worldbank.org/data/download/Archive/'
WORKBOOKS={
    '2025-01-28':'7159d97845ba53a37216f94f9e599676a318e0c283ab653329ecc1bbff88966b',
    '2025-12-19':'c072a18e45cae2bcb019849742b3c0d1e0c97fdc8e7e92c2ce23eebadf4867e2',
}
MAX_BYTES=150*1024*1024

def install_workbook(archive,dest,expected):
    """Extract only the expected workbook, atomically, and check its fingerprint."""
    dest=Path(dest);dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():
        if digest(dest)!=expected:raise ValueError('Existing workbook fingerprint mismatch')
        return dest
    with workbook_path(archive) as (book,_):
        if digest(book)!=expected:raise ValueError('Downloaded workbook fingerprint mismatch')
        with NamedTemporaryFile(dir=dest.parent,suffix='.part',delete=False) as tmp:
            staged=Path(tmp.name)
        try:
            shutil.copyfile(book,staged)
            if digest(staged)!=expected:raise ValueError('Staged workbook fingerprint mismatch')
            staged.replace(dest)
        finally:staged.unlink(missing_ok=True)
    return dest

def acquire(day,root):
    expected=WORKBOOKS[day];stem='WDI_excel_'+day.replace('-','_')
    dest=Path(root)/stem/'WDIEXCEL.xlsx'
    if dest.exists():
        if digest(dest)!=expected:raise ValueError('Existing workbook fingerprint mismatch: '+str(dest))
        return dest
    with TemporaryDirectory() as tmp:
        archive=Path(tmp)/'release.zip'
        with urlopen(Request(BASE+stem+'.zip',headers={'User-Agent':'PublicDataChangeTracker/1.0'}),timeout=120) as source,archive.open('wb') as out:
            endpoint=urlsplit(source.geturl())
            if endpoint.scheme!='https' or not (endpoint.hostname or '').endswith('.worldbank.org'):
                raise ValueError('Unexpected download endpoint')
            total=0
            while chunk:=source.read(1024*1024):
                total+=len(chunk)
                if total>MAX_BYTES:raise ValueError('Archive exceeds size limit')
                out.write(chunk)
        return install_workbook(archive,dest,expected)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--directory',default='data')
    a=p.parse_args()
    for day in WORKBOOKS:
        dest=acquire(day,a.directory);print(day,digest(dest),dest,flush=True)
if __name__=='__main__':main()
