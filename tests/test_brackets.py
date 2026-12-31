"""Check the actual ink rectangles, including multi-select overhang."""
import unittest
import book_ink
import ink_s


class BracketTest(unittest.TestCase):
    def test_overhang_keeps_first_stroke_near_opening(self):
        for style in ('personal', 'compact', 'peak','loose'):
            for ratio in (1.413, .61):
                for scale in (80, 100, 130):
                    slot=dict(page=1,kind='bracket',aspect=ratio,box=[.3,.25,.332,.283])
                    token=ink_s.settings.set(dict(fontSize=scale,order=0,sizeJitter=10))
                    try:
                        for text in ('A','B','D','AC','BCD','ABCD'):
                            mark,=book_ink.ink(text,17,[slot],style)
                            x,y,r,b=mark['box']
                            self.assertAlmostEqual((y+b)/2,.2665)
                            if len(text)==1:
                                self.assertAlmostEqual((x+r)/2,.316)
                                self.assertTrue(.3<=x<r<=.332)
                            else:
                                self.assertTrue(.3<=x<.303)
                                self.assertGreater(b-y,.025)
                                if len(text)==4 and ratio>1:
                                    self.assertGreater(r,.332)
                    finally:
                        ink_s.settings.reset(token)

    def test_end_of_page_clamp(self):
        slot=dict(page=1,kind='bracket',aspect=1.42,box=[.948,.25,.99,.28])
        mark,=book_ink.ink('ABCD',6,[slot],'personal')
        x,_,r,_=mark['box']
        self.assertTrue(.948<=x<.952 and r<=1)
