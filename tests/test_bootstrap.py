import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from tracker.bootstrap import install_workbook
from tracker.wdi import digest
class BootstrapTests(unittest.TestCase):
    def test_install_reuse_and_reject_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);book=root/'original.xlsx';book.write_bytes(b'test workbook bytes')
            archive=root/'archive.zip'
            with ZipFile(archive,'w') as z:z.write(book,'nested/actual.xlsx')
            dest=root/'data'/'WDIEXCEL.xlsx';expected=digest(book)
            self.assertEqual(install_workbook(archive,dest,expected),dest)
            self.assertEqual(digest(dest),expected)
            self.assertEqual(install_workbook(archive,dest,expected),dest)
            dest.write_bytes(b'changed')
            with self.assertRaises(ValueError):install_workbook(archive,dest,expected)
            self.assertEqual(dest.read_bytes(),b'changed')
    def test_bad_archive_does_not_publish(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);archive=root/'archive.zip'
            with ZipFile(archive,'w') as z:z.writestr('book.xlsx',b'wrong')
            dest=root/'data'/'book.xlsx'
            with self.assertRaises(ValueError):install_workbook(archive,dest,'0'*64)
            self.assertFalse(dest.exists())
            self.assertFalse(list(dest.parent.glob('*.part')))
