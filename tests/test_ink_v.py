import unittest
import book_ink,photo_u

class VTests(unittest.TestCase):
    def test_partial_multiblank(self):
        slots=[dict(page=1,kind='line',box=[x,.3,x+.13,.34]) for x in [.08,.35,.6]]
        marks=book_ink.ink('4.5;;1.5',8,slots)
        self.assertEqual([m['value'] for m in marks],['4.5','1.5'])
        self.assertGreater(marks[1]['box'][0],.6)

    def test_formula_clauses_stay_whole(self):
        text=r'由 $x=\frac{-b+\sqrt{b^2-4ac}}{2a}$，得 $x+y=2$，故 $y=2-x$。'
        lines=list(book_ink.reflow(text,1,'personal',310))
        self.assertGreaterEqual(len(lines),2)
        self.assertTrue(all(m.getbbox() and m.height>=18 for m in lines))

    def test_top_question_is_not_dropped(self):
        rows=[dict(number=1,lines=[dict(text=t,y=y,x0=.09,x1=.9,h=.021) for y,t in
            [(.021,'1.下列说法正确的是()'),(.32,'A.甲 B.乙 C.丙 D.丁'),
             (.48,'2.下列说法错误的是()'),(.68,'A.甲 B.乙 C.丙 D.丁')]])]
        self.assertEqual([q['printed'] for q in photo_u.questions(rows)],[1,2])
