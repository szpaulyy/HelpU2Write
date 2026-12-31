"""Verify exam table reading, changed option labels, and refusal on insufficient evidence."""
import copy
import json
from pathlib import Path
import unittest

import cv2
import numpy as np

import table_p


DATA = Path(__file__).resolve().parents[4] / 'outputs' / 'DragonO'


class SymbolTests(unittest.TestCase):
    def test_reject_ink_without_a_cross(self):
        ink = np.full((28,48),255,np.uint8)
        ink[4:19,24:26] = 0
        self.assertIsNone(table_p.signs(ink))
        ink[10:12,18:32] = 0
        self.assertEqual(table_p.signs(ink),'+')
        ink[:,24:26] = 255
        ink[10:12,24:26] = 0
        self.assertEqual(table_p.signs(ink),'-')


@unittest.skipUnless((DATA / 'first/B/plan.json').exists(), '尚未安装公开原卷输入')
class ExamTables(unittest.TestCase):
    def load(self,k,n):
        config = json.loads((DATA/f'scan/{k}/rows.json').read_text('utf8'))
        paths = {r['number']:DATA/f"scan/{k}/page-{r['number']}.png" for r in config}
        questions = json.loads((DATA/f'first/{k}/plan.json').read_text('utf8'))
        return questions[n-1], {r['number']:r for r in config}, paths

    def biology(self):
        q,pages,paths = self.load('B',7)
        part = q['parts'][0]
        raw = cv2.imdecode(np.fromfile(paths[part['page']],np.uint8),0)
        return q,raw[round(raw.shape[0]*part['top']):round(raw.shape[0]*part['bottom'])]

    def test_table_and_scaled_scan(self):
        q,gray = self.biology()
        plots = []
        for scale in [1.,.85,1.15]:
            sample = cv2.resize(gray,None,fx=scale,fy=scale)
            [rules] = list(table_p.layouts(sample))
            record = table_p.physiology(q,sample,*rules,2)
            self.assertEqual(record['value'],'A')
            plots.append(q['plot']['series'])
        self.assertEqual(plots[0],plots[1])
        self.assertEqual(plots[0],plots[2])
        self.assertEqual(plots[0]['D'],['是','+++','+++','+'])

    def test_swapping_signs_recalculates_choice(self):
        q,gray = self.biology()
        [rules] = list(table_p.layouts(gray))
        cols,rows = rules
        lo,hi = cols[3]+6,cols[4]-6
        xa,xb = rows[2]+4,rows[3]-4
        ya,yb = rows[3]+4,rows[4]-4
        k = min(xb-xa,yb-ya)
        altered = gray.copy()
        altered[xa:xa+k,lo:hi],altered[ya:ya+k,lo:hi] = gray[ya:ya+k,lo:hi],gray[xa:xa+k,lo:hi]
        self.assertEqual(table_p.physiology(q,altered,*rules,2)['value'],'B')

    def test_missing_cell_and_wrong_polarity_rejected(self):
        q,gray = self.biology()
        [rules] = list(table_p.layouts(gray))
        cols,rows = rules
        broken = gray.copy()
        broken[rows[2]+4:rows[3]-4,cols[3]+5:cols[4]-5] = 255
        self.assertIsNone(table_p.physiology(q,broken,*rules,2))
        self.assertIsNone(table_p.physiology(dict(q,text='不符合'+q['text']),gray,*rules,2))
        broken[:] = 255
        self.assertFalse(list(table_p.layouts(broken)))

    def test_merged_cell_and_cross_page(self):
        q,pages,paths = self.load('C',14)
        self.assertIsNone(table_p.scan(q,pages,paths))
        metadata = q['plot']
        self.assertEqual(metadata['page'],q['endPage'])
        self.assertNotEqual(metadata['page'],q['startPage'])
        self.assertEqual(metadata['series']['ii'],['石墨1','新石墨','b'])
        self.assertEqual(metadata['series']['电压关系'],['a>d>c>b>0'])
        stripped = copy.deepcopy(pages)
        stripped[metadata['page']]['glyphs'] = []
        q.pop('plot')
        self.assertIsNone(table_p.scan(q,stripped,paths))
        self.assertNotIn('plot',q)

