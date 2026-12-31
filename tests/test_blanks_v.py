"""Photo answer rules need clear space and a neighbouring printed prompt."""
import unittest

import cv2
import numpy as np

from blanks_v import refine


class PhotoBlankTests(unittest.TestCase):
    def setUp(self):
        self.gray = np.full((320, 1000), 255, dtype=np.uint8)
        self.question = dict(type='work', text='则电源电动势为V内阻为',
                             slots=[], parts=[dict(page=1, top=.1, bottom=.99)])

    def rule(self, x, y):
        cv2.line(self.gray, (x, y), (x+70, y), 25, 1)

    def neighbouring_char(self, x, y):
        cv2.rectangle(self.gray, (x-10,y-16), (x-4,y-3), 0, 1)

    def test_printed_blanks_follow_reading_order(self):
        for x,y in ((175,235),(265,125),(105,126)):
            self.rule(x,y)
            self.neighbouring_char(x,y)
        refine([self.question],self.gray)
        self.assertEqual(self.question['type'],'fill')
        self.assertEqual(len(self.question['slots']),3)
        for slot, start in zip(self.question['slots'],[105,265,175]):
            self.assertLess(abs(slot['box'][0]*1000-start),5)

    def test_fraction_and_table_rules_stay_unwritten(self):
        self.rule(175,125)
        self.rule(265,220)
        for x,y in ((175,125),(265,220)):
            self.neighbouring_char(x,y)
        cv2.rectangle(self.gray,(197,108),(228,122),0,2)
        cv2.line(self.gray,(265,190),(265,220),0,1)
        refine([self.question],self.gray)
        self.assertEqual(self.question['slots'],[])

    def test_preserve_existing_when_rule_evidence_is_weaker(self):
        self.rule(175,125)
        self.neighbouring_char(175,125)
        self.question['slots'] = [dict(kind='line')]
        refine([self.question],self.gray)
        self.assertEqual(self.question['slots'],[dict(kind='line')])
