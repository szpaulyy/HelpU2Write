"""Regression cases for tight phone frames, non-verbal questions and pen layout."""
import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image
import blanks_v,book_ink,ink_s,marks_s,photo_u


class PhotoW(unittest.TestCase):
    def test_slot_separator(self):
        self.assertEqual(book_ink.slot_parts(r'$\{x;y\}$;a\;b;;\frac{p;q}{s}'),
                         [r'$\{x;y\}$',r'a\;b','',r'\frac{p;q}{s}'])
        self.assertEqual(book_ink.slot_parts('3\r\n4'),['3','4'])

    def test_crop_around_fraction(self):
        gray=np.full((210,620),255,np.uint8)
        gray[24:50,120:430]=0
        gray[60:120,240:255]=0
        gray[142:178,60:420]=0
        questions=[dict(y=y,parts=[dict(top=y-.012,bottom=.96)]) for y in [.43,.76]]
        rows=[dict(y=q['y'],h=.16) for q in questions]
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'in.png'
            Image.fromarray(gray).save(path)
            photo_u.frame(questions,dict(lines=rows),path)
        a,b=[q['parts'][0] for q in questions]
        self.assertLess(a['top']*210,60)
        self.assertEqual(a['bottom'],b['top'])
        self.assertTrue(120<=210*b['top']<142)
        self.assertEqual(b['bottom'],1.)

    def test_no_write_over_table(self):
        gray=np.full((400,720),255,np.uint8)
        q=dict(parts=[dict(page=1,top=.1,bottom=.9)])
        lines=[dict(y=.2,x1=.68,h=.06,text='下列说法正确的是')]
        self.assertIsNotNone(photo_u.beside_prompt(q,lines,gray))
        gray[88,:]=0
        self.assertIsNone(photo_u.beside_prompt(q,lines,gray))

    def test_sloped_answer_line(self):
        gray=np.full((180,1200),255,np.uint8)
        gray[60:80,149:163]=0
        gray[82:85,170:236]=0
        gray[83:86,236:310]=0
        q=dict(type='fill',parts=[dict(page=1,top=.1,bottom=.88)],slots=[])
        blanks_v.refine([q],gray)
        self.assertEqual(len(q['slots']),1)
        self.assertGreater((q['slots'][0]['box'][3]-q['slots'][0]['box'][1])*180,30)

    def test_quantity_before_graph_labels(self):
        trace=dict(polarity='unknown',options={k:dict(page=1,box=[.2,.8,.3,.85]) for k in 'ABCD'})
        q=dict(stem='半衰期为\nN\n16 1/天',parts=[dict(page=1,top=0,bottom=1)])
        pages={1:dict(lines=[dict(text='半衰期为',x0=.3,x1=.5,y=.2,h=.04)])}
        marks_s.direct_prompt(q,trace,pages)
        self.assertEqual(trace['polarity'],'positive')
        self.assertIsNotNone(trace['prompt'])
        trace.update(polarity='unknown',prompt=None)
        q['stem']='以下不正确的是()'
        marks_s.direct_prompt(q,trace,pages)
        self.assertEqual(trace['polarity'],'unknown')

    def test_ordered_slots(self):
        slot=dict(page=1,kind='line',box=[.2,.4,.5,.47],aspect=.5)
        token=ink_s.settings.set(dict(order=100))
        try:
            m,=book_ink.ink('B',5,[slot])
            x,y,r,b=m['box']
            self.assertAlmostEqual((x+r)/2,.35)
            self.assertAlmostEqual((y+b)/2,.435)
        finally:ink_s.settings.reset(token)
        self.assertEqual(book_ink.ink('A',5,[slot]),book_ink.ink('A',5,[slot]))

