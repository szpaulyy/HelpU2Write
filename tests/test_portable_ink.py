"""Public tests use synthetic ZIP members, never actual handwriting."""
import gzip
import json
import struct
import numpy as np
from pathlib import Path
import tempfile
import unittest
import zipfile

from pen_paths import PATHS
from writer_index_y import build, read_index
from online_ink import records, raster


class PortableWriterTest(unittest.TestCase):
    def test_pot_preserves_pen_lifts_dots_and_gbk(self):
        points = [(8,9), (8,29), (65535,0), (27,18), (65535,0), (65535,65535)]
        raw = np.array(points, dtype='<u2').tobytes()
        code = int.from_bytes('羟'.encode('gbk'), 'big')
        one = struct.pack('<HIH', 8+len(raw), code, 2)+raw
        (char, path), = records(one)
        self.assertEqual(char, '羟')
        mask = raster(path)
        self.assertTrue(mask[:, :6].any() and mask[:, -6:].any())
        self.assertFalse(mask[:, 16:-16].any())
        for invalid in (one[:-2], b'bad', bytes(16), one[:-4]+bytes(4)):
            with self.assertRaises(ValueError):
                list(records(invalid))

    def test_invalid_point_arrays_do_not_produce_ink(self):
        for pts in ([], [[65535,0]], [[10,12]]):
            self.assertIsNone(raster(np.array(pts,dtype=np.uint16)))

    def test_build_is_reproducible_and_ignores_non_writer_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            catalog = base / 'groups.js'
            dest = base / 'index.json.gz'
            ids = ['N0002', 'C1001', 'custom']
            catalog.write_text('const writerCatalog=' + json.dumps(
                {key: {'group': '均衡'} for key in ids}) + ';', encoding='utf8')
            for key in ids:
                with zipfile.ZipFile(base / (key + '.npz'), 'w') as z:
                    z.writestr('2.npy', b'')
                    z.writestr('README', b'')
                    if key.startswith('C'):
                        z.writestr('解.npy', b'')
            build(base, catalog, dest)
            first = dest.read_bytes()
            build(base, catalog, dest)
            self.assertEqual(first, dest.read_bytes())
            ids, groups, chars, positions = read_index(dest)
            self.assertEqual(ids, ['C1001', 'N0002'])
            self.assertEqual(groups, ['均衡', '均衡'])
            self.assertEqual(chars, {'2': [0, 1], '解': [0]})
            self.assertEqual(positions['N0002'], 1)
            catalog.write_text('const writerCatalog={}', encoding='utf8')
            with self.assertRaises(ValueError):
                build(base, catalog, dest)
            self.assertEqual(first, dest.read_bytes())

    def test_missing_truncated_and_invalid_indices_fall_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'index.gz'
            empty = (), (), {}, {}
            self.assertEqual(read_index(path), empty)
            for payload in [b'bad', gzip.compress(b'{}')[:-5], gzip.compress(b'[]'),
                            gzip.compress(json.dumps(dict(ids=['N0001'], groups=['x'],
                                                       characters={'q': [-1]})).encode())]:
                path.write_bytes(payload)
                self.assertEqual(read_index(path), empty)

    def test_science_symbols_have_complete_pen_paths(self):
        symbols = '∟⊿▱⌒∶∷○◯∆♀♂℉Å⇋⇄↦∤∦⊊⊋⊄⊅⊈⊉≢≉∮∬∭⊖⊘⊚'
        for symbol in symbols:
            with self.subTest(symbol=symbol):
                self.assertTrue(PATHS[symbol])
                for stroke in PATHS[symbol]:
                    self.assertGreaterEqual(len(stroke), 2)
                    for x, y in stroke:
                        self.assertTrue(-3 <= x <= 28 and -2 <= y <= 30)


if __name__ == '__main__':
    unittest.main()
