"""Check independent physics readout on the retained source images."""
import copy
import json
from pathlib import Path
import unittest

import cv2
import numpy as np

import field_p
import work_repair


ROOT=Path(__file__).resolve().parents[4]/'outputs'/'DragonO'


def load(path):
    return json.loads(path.read_text('utf8'))


@unittest.skipUnless((ROOT/'scan/P23/page-7.png').exists(),'原卷图像未随工程安装')
class PhysicsDiagrams(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages={r['number']:r for r in load(ROOT/'scan/P23/rows.json')}
        cls.questions=load(ROOT/'first/P/results.json')

    def inputs(self, i):
        question=copy.deepcopy(self.questions[i-1])
        question.pop('plot',None)
        part=question['parts'][0]
        n=part['page']
        source=ROOT/f'scan/P23/page-{n}.png'
        image=cv2.imdecode(np.fromfile(source,dtype='uint8'),1)
        return question,n,image,part

    def test_magnetic_graph_and_repair(self):
        q,n,im,part=self.inputs(14)
        field_p.magnetic(q,n,im,self.pages[n],part)
        series=q['plot']['series']
        self.assertEqual(series['初始磁感应强度 T'],[.2])
        self.assertEqual(series['第一段末磁感应强度 T'],[.1])
        self.assertEqual(series['第二段电流 A'],[-.2])
        q['answer']='(1) F=0.2N\n(2) 水平直线，B=0.1T\n(3) v1=0.09m/s'
        original=q['answer']
        work_repair.apply(q)
        self.assertEqual(q['repair']['parts'],[1,2,3])
        self.assertEqual(q['beforeRepair'],original)
        self.assertEqual([i['expected']for i in q['workCheck']['items']],['3/200','3/10','1/100'])
        self.assertEqual([i['status']for i in q['workCheck']['items']],['match']*3)

    def test_missing_black_traces_and_wrong_current_sign(self):
        q,n,im,part=self.inputs(14)
        field_p.magnetic(q,n,np.full_like(im,255),self.pages[n],part)
        self.assertNotIn('plot',q)
        page=copy.deepcopy(self.pages[n])
        for row in page['lines']:
            for item in row.get('items',[]):
                if item['text']=='-0.2':
                    item['text']='0.2'
        field_p.magnetic(q,n,im,page,part)
        self.assertNotIn('plot',q)

    def test_mechanics_option_mapping_follows_printed_order(self):
        q,n,im,part=self.inputs(7)
        self.assertEqual(field_p.track(q,n,im,self.pages[n],part)['value'],'C')
        q['text']=q['text'].replace('C.EEEkkkACB','C.EEEkkkCAB').replace('D.EEEkkkCAB','D.EEEkkkACB')
        self.assertEqual(field_p.track(q,n,im,self.pages[n],part)['value'],'D')
        q['text']=q['text'].replace('水平向右','水平向左')
        self.assertIsNone(field_p.track(q,n,im,self.pages[n],part))
        q,n,im,part=self.inputs(7)
        self.assertIsNone(field_p.track(q,n,np.full_like(im,255),self.pages[n],part))
        self.assertNotIn('plot',q)
