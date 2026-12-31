"""Regression checks for archive boundaries using synthetic files."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import package_source as package


class PackageSourceTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name).resolve()
        self.source = self.base / 'source'
        (self.source / 'tools').mkdir(parents=True)
        view = patch.object(package, 'ROOT', self.source)
        view.start()
        self.addCleanup(view.stop)
        self.names = [package.FILE_LIST, 'tools/package_source.py', 'README.md', 'LICENSE']
        for name in self.names:
            (self.source / name).write_text('template\n', encoding='utf-8')
        (self.source / package.FILE_LIST).write_text('\n'.join(self.names), encoding='utf-8')

    def test_archive_is_repeatable_and_uses_inventory(self):
        (self.source / 'exam.dragon').write_text('sample draft', encoding='utf-8')
        (self.source / 'unlisted.txt').write_text('sample note', encoding='utf-8')
        first = self.base / 'first.zip'
        second = self.base / 'second.zip'
        names = package.inventory()
        package.make_archive(first, names)
        package.make_archive(second, names)
        self.assertEqual(first.read_bytes(), second.read_bytes())
        with ZipFile(first) as archive:
            self.assertEqual(set(archive.namelist()), {*names, package.CHECKSUMS})
        with self.assertRaises(ValueError):
            package.make_archive(first, names)

    def test_verify_detects_tampering_and_extra_paths(self):
        clean = self.base / 'clean.zip'
        edited = self.base / 'edited.zip'
        names = package.inventory()
        package.make_archive(clean, names)
        with ZipFile(clean) as source, ZipFile(edited, 'w') as target:
            for name in source.namelist():
                data = b'edited after release' if name == 'README.md' else source.read(name)
                target.writestr(name, data)
        with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
            package.verify_archive(edited, names)
        with ZipFile(edited, 'a') as target:
            target.writestr('../unlisted.txt', b'test')
        with self.assertRaisesRegex(ValueError, 'contents differ'):
            package.verify_archive(edited, names)

    def test_sensitive_names_and_credentials_are_rejected(self):
        for name in ('../outside.md', 'a//b.md', '/outside.md', 'model.gguf',
                     'private/worksheet.md', '.env', 'profile.npz'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                package.validate_path(name)
        (self.source / 'README.md').write_text('sk-' + 'a' * 48, encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'credential-like'):
            package.make_archive(self.base / 'blocked.zip', package.inventory())


if __name__ == '__main__':
    unittest.main()
