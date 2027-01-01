import unittest
from review import D,edge,stop_event

class ReviewTests(unittest.TestCase):
    c=dict(start=900,entered=1750,closed=1810,entry='.80',initial_cost='8.12',confidence=81,
           qty=10,rate='.0695',side='UP',net='1.88')
    def test_fee(self):
        self.assertEqual(edge(self.c),D('-.002'))
    def test_next_book(self):
        ticks=[(1751,1752,D('.70'),10,D('.71'),10),(1754,1755,D('.6'),10,D('.61'),10)]
        self.assertEqual(stop_event(self.c,ticks,10),(1755,D('-2.29')))
        self.assertIsNone(stop_event(self.c,ticks[:1],10))
        self.assertIsNone(stop_event(self.c,ticks[:1]+[(1754,1755,D('.6'),1,D('.61'),10)],10))
    def test_down(self):
        ticks=[(1751,1752,D('.29'),10,D('.30'),10),(1754,1755,D('.39'),10,D('.40'),10)]
        self.assertEqual(stop_event(dict(self.c,side='DOWN'),ticks,10),(1755,D('-2.29')))
    def test_gap(self):
        self.assertIsNone(stop_event(self.c,[],10))
        ticks=[(t,t+1,D('.8'),10,D('.81'),10) for t in range(1751,1799,3)]
        self.assertEqual(stop_event(self.c,ticks,10),(1810,D('1.88')))
        self.assertIsNone(stop_event(self.c,ticks[6:],10))

    def test_guard_replay(self):
        from review import replay_limits
        c=dict(self.c,lock=849,market='example',exit='1',confidence=81)
        self.assertEqual(replay_limits([c],'100'),[])
        self.assertEqual(replay_limits([dict(c,confidence=90)],'100'),[D('.37')])
