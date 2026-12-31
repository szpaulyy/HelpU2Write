import unittest

import book_ink
import writer_u


class WriterCandidates(unittest.TestCase):
    @unittest.skipUnless(writer_u.installed('C20501'), 'optional OLHWDB supplement')
    def test_supplement_only_overrides_its_own_characters(self):
        self.assertIsNotNone(writer_u.prototype('C20501','羰'))
        self.assertIsNone(writer_u.prototype('C20501','解'))
        previews=book_ink.preview_faces(dict(field='rare',keys=['C20501','C20502']),{},'personal')
        self.assertEqual(len({p['image'] for p in previews}),2)

    def test_real_same_group_candidates(self):
        ids,groups,_,positions=writer_u._coverage()
        self.assertGreaterEqual(len(ids),1352)
        pool=writer_u.candidates('C1001','化')
        self.assertGreater(len(pool),8)
        self.assertTrue(all(groups[positions[key]]==groups[positions['C1001']] for key in pool))
        self.assertTrue(all(key.startswith('C') for key in pool))

    def test_variation_is_stable_and_changes_a_real_prototype(self):
        pool=writer_u.candidates('N0001','1')
        self.assertGreater(len(pool),8)
        def bitmap(seed,amount):
            return writer_u.glyph('N0001','1',65,seed,100,variants=amount).ink.tobytes()
        before=[bitmap(i,0) for i in range(16)]
        varied=[bitmap(i,100) for i in range(16)]
        self.assertEqual(1,len(set(before)))
        self.assertGreater(len(set(varied)),4)
        self.assertEqual(varied,[bitmap(i,100) for i in range(16)])

    def test_local_missing_character_can_use_another_writer(self):
        self.assertIsNone(writer_u.glyph('N0001','B',65,1,80))
        self.assertIsNotNone(writer_u.glyph('N0001','B',65,1,80,fallback=True))

    def test_preview_faces_bounds_and_real_ink(self):
        keys=['N0001','N0002','N0003','N0006']
        previews=book_ink.preview_faces(dict(field='digits',keys=keys),{},'personal')
        self.assertEqual([x['key'] for x in previews],keys)
        self.assertEqual(len({x['image'] for x in previews}),len(keys))
        self.assertEqual(book_ink.preview_faces(dict(field='han',keys=keys),{},'personal'),[])
        self.assertEqual(book_ink.preview_faces(dict(field='digits',keys=keys+keys),{},'personal'),[])
        self.assertEqual(book_ink.preview_faces(dict(field='digits',keys=['../N0001']),{},'personal'),[])
