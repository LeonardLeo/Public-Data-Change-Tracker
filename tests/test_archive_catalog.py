import hashlib
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from unittest.mock import patch
from tracker.archive_catalog import download, verify_archive, EXPECTED_SHA256

class ArchiveTests(unittest.TestCase):
    def test_cached_archive_fingerprint(self):
        with tempfile.TemporaryDirectory() as tmp:
            day='2024-12-16';path=Path(tmp)/('WDI_'+day+'.zip')
            with ZipFile(path,'w') as z:z.writestr('test.xlsx','fixture')
            digest=hashlib.sha256(path.read_bytes()).hexdigest()
            with patch.dict(EXPECTED_SHA256,{day:digest}):
                self.assertEqual(download(day,tmp),path)
                with ZipFile(path,'a') as z:z.writestr('extra','changed')
                with self.assertRaisesRegex(ValueError,'fingerprint'):download(day,tmp)
    def test_non_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'broken.zip';path.write_text('not a zip')
            with self.assertRaisesRegex(ValueError,'Invalid archive'):verify_archive(path,'2024-12-16')
