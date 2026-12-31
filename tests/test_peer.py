"""No model, network or private images required."""
import json
import unittest
import second_reader as sr

def question(i=1):
    return dict(q=i,type='choice',stem='请选择合适的一个数', options=list(zip('ABCD','1234')),
                revision='PRIVATE-REVISION',image='PRIVATE-IMAGE',answer='PRIVATE-ANSWER')

class Model:
    model='fixture'
    def __init__(self,reply): self.reply=reply
    def data(self,route,body,timeout):
        assert 'PRIVATE-' not in json.dumps(body)
        assert route=='/v1/chat/completions'
        return dict(choices=[dict(message=dict(content=json.dumps(self.reply)))])

class PeerTests(unittest.TestCase):
    def test_rotate_and_unchanged(self):
        inputs=[question(i) for i in (1,3,7)]
        rows,maps=sr.prepare(inputs)
        self.assertEqual(inputs[0]['options'][0],('A','1'))
        self.assertEqual([r['options']['1'] for r in rows],['2','3','4'])
        reply,_=sr.review(Model({'1':'1','3':'4','7':'0'}),rows,maps)
        self.assertEqual([reply[k]['choice'] for k in ('1','3','7')],['B','B',''])
    def test_exclusions(self):
        for change in [dict(type='fill'),dict(multiple=True),dict(stem='以上选项哪几个正确'),
                       dict(options=list(zip('ABCD','1112'))),dict(options=[])]:
            self.assertEqual(sr.prepare([dict(question(),**change)]),([],{}))
    def test_foreign_response(self):
        with self.assertRaises(ValueError):
            sr.review(Model({'11':'3'}),*sr.prepare([question()]))
    def test_no_model_when_ineligible(self):
        self.assertEqual(sr.run([dict(question(),multiple=True)],None),({},[]))

