"""Import local WDI archive workbooks with scoped, immutable provenance."""
import argparse
import hashlib
import json
import re
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path
from zipfile import ZipFile
from datetime import date

from .core import connect, number

INDICATORS = frozenset('SP.DYN.LE00.IN SP.DYN.IMRT.IN SH.DYN.MORT SH.STA.MMRT SH.XPD.CHEX.GD.ZS SH.H2O.BASW.ZS SH.STA.BASS.ZS SP.POP.TOTL NY.GDP.PCAP.CD EG.ELC.ACCS.ZS'.split())
KEYS = ('country name', 'country code', 'indicator name', 'indicator code')
SCHEMA = '''CREATE TABLE IF NOT EXISTS wdi_manifest(
 release_id TEXT PRIMARY KEY REFERENCES releases(id), manifest TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS wdi_series(
 release_id TEXT REFERENCES releases(id), economy TEXT, indicator TEXT,
 economy_name TEXT NOT NULL, indicator_name TEXT NOT NULL, source_row INTEGER NOT NULL,
 PRIMARY KEY(release_id,economy,indicator));'''


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


@contextmanager
def workbook_path(path):
    path = Path(path)
    if path.suffix.lower() == '.xlsx':
        yield path, path.name
        return
    if path.suffix.lower() != '.zip':
        raise ValueError('Expected an XLSX workbook or ZIP archive')
    with ZipFile(path) as z, tempfile.TemporaryDirectory() as tmp:
        members = [m for m in z.infolist() if not m.is_dir() and m.filename.lower().endswith('.xlsx') and not Path(m.filename).name.startswith('~$')]
        if len(members) != 1:
            raise ValueError('ZIP must contain exactly one XLSX workbook; extract the data workbook manually otherwise')
        m = members[0]
        if m.file_size > 1024**3:
            raise ValueError('Workbook exceeds 1 GiB limit')
        dest = Path(tmp) / 'data.xlsx'
        with z.open(m) as src, dest.open('wb') as out:
            shutil.copyfileobj(src, out)
        yield dest, m.filename


def header(rows):
    for idx, row in enumerate(rows, 1):
        if idx > 20:
            break
        labels = [str(v or '').strip().lower() for v in row]
        if all(k in labels for k in KEYS):
            if any(labels.count(k) != 1 for k in KEYS):
                raise ValueError('Duplicate key header')
            years = {}
            for col, label in enumerate(labels):
                m = re.fullmatch(r'(\d{4})(?:\s*\[yr\1\])?', label)
                if m:
                    y = int(m.group(1))
                    if 1800 <= y <= 2200:
                        if y in years:
                            raise ValueError('Duplicate year header')
                        years[y] = col
            if not years:
                raise ValueError('No year columns')
            return idx, [labels.index(k) for k in KEYS], years
    raise ValueError('WDI header not found in first 20 rows')


def ingest_wdi(db, path, release, source, indicators=INDICATORS, start=1960, end=2025):
    from openpyxl import load_workbook
    if date.fromisoformat(release).isoformat() != release or not source.strip():
        raise ValueError('ISO release date and source URL required')
    indicators = sorted(set(indicators))
    if not indicators or not 1800 <= start <= end <= 2200:
        raise ValueError('Invalid scope')
    db.executescript(SCHEMA)
    with tempfile.TemporaryDirectory() as tmp:
        # Stage a byte-for-byte copy so the parsed source and its hash agree.
        staged = Path(tmp) / ('source' + Path(path).suffix.lower())
        shutil.copyfile(path, staged)
        archive_hash = digest(staged)
        scope = dict(indicators=indicators, start=start, end=end)
        prior = db.execute('SELECT manifest FROM wdi_manifest WHERE release_id=?', (release,)).fetchone()
        if prior:
            old = json.loads(prior[0])
            if (old['archive_sha256'], old['source'], old['scope']) != (archive_hash, source, scope):
                raise ValueError('Release is immutable: source bytes or scope differ')
            return old
        with workbook_path(staged) as (book, member):
            if staged.suffix == '.xlsx': member = Path(path).name
            book_hash = digest(book)
            wb = load_workbook(book, read_only=True, data_only=True)
            try:
                candidates = [s for s in wb.sheetnames if s.strip().lower() == 'data']
                if len(candidates) != 1:
                    raise ValueError('Expected exactly one Data worksheet')
                sheet = wb[candidates[0]]
                rows = sheet.iter_rows(values_only=True)
                header_row, cols, all_years = header(rows)
                years = {y:c for y,c in all_years.items() if start <= y <= end}
                if not years:
                    raise ValueError('No years within scope')
                seen = set(); found = set(); count = missing = 0
                manifest = dict(release=release, source=source, archive_sha256=archive_hash,
                                workbook_sha256=book_hash, member=member, worksheet=sheet.title,
                                header_row=header_row, scope=scope, years=sorted(years),
                                metadata_sheets=[s for s in wb.sheetnames if s != sheet.title])
                with db:
                    db.execute('INSERT INTO releases VALUES (?,?,?,?)', (release, source, archive_hash, 'official'))
                    for rownum, row in enumerate(rows, header_row+1):
                        def cell(i): return row[i] if i < len(row) else None
                        name, economy, label, code = [str(cell(c) or '').strip() for c in cols]
                        if code not in indicators: continue
                        if not re.fullmatch(r'[A-Z0-9]{3}', economy) or not name or not label:
                            raise ValueError(f'Invalid series at row {rownum}')
                        key = (economy, code)
                        if key in seen: raise ValueError(f'Duplicate series: {key}')
                        seen.add(key); found.add(code)
                        db.execute('INSERT INTO wdi_series VALUES (?,?,?,?,?,?)', (release, economy, code, name, label, rownum))
                        values = [(release, economy, code, y, number(cell(c))) for y,c in sorted(years.items())]
                        db.executemany('INSERT INTO observations VALUES (?,?,?,?,?)', values)
                        count += len(values); missing += sum(v[-1] is None for v in values)
                    if found != set(indicators):
                        raise ValueError(f'Missing requested indicators: {sorted(set(indicators)-found)}')
                    manifest.update(observations=count, missing=missing, series=len(seen))
                    db.execute('INSERT INTO wdi_manifest VALUES (?,?)', (release,json.dumps(manifest,sort_keys=True)))
                return manifest
            finally:
                wb.close()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive'); p.add_argument('release'); p.add_argument('source')
    p.add_argument('--db',default='releases.sqlite'); p.add_argument('--start',type=int,default=1960); p.add_argument('--end',type=int,default=2025)
    p.add_argument('--indicators',nargs='+',default=sorted(INDICATORS))
    a=p.parse_args(); db=connect(a.db)
    try: print(json.dumps(ingest_wdi(db,a.archive,a.release,a.source,a.indicators,a.start,a.end),indent=2))
    finally: db.close()

if __name__=='__main__': main()
