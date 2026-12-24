import json
import unittest
from unittest.mock import patch

import chess
import coach
import human
import studio


def fixture(name):
    return json.loads((coach.ROOT / 'book' / (name+'.json')).read_text(encoding='utf8'))


class QualityTests(unittest.TestCase):
    def test_ratings_and_time_control(self):
        self.assertEqual([human.bucket(i) for i in [380,1099,1100,1500,1999,2000,2600]],[0,0,1,5,9,10,10])
        g=coach.parse_games('[WhiteElo "975"]\n[BlackElo "1200"]\n[TimeControl "180+2"]\n\n1.e4 *')[0]
        self.assertEqual(human.context(g,1500),dict(mode='blitz',white=975,black=1200))
        self.assertEqual(human.context({'headers':{'TimeControl':'600+5'}},1500)['mode'],'rapid')
        self.assertEqual(human.context({'headers':{'TimeClass':'bullet'}},800)['mode'],'blitz')

    def test_real_models_and_mirroring(self):
        b=coach.game_board(fixture('tricky'))
        for mode,target in [('rapid',.099644),('blitz',.105557)]:
            ctx=human.context({'speed':mode},1500)
            policy=human.predict(b,ctx)
            self.assertEqual(set(policy),{u.uci() for u in b.legal_moves})
            self.assertAlmostEqual(sum(policy.values()),1,places=5)
            self.assertAlmostEqual(policy['h7h6'],target,places=4)
            self.assertAlmostEqual(policy['h7h6'],human.predict(b.mirror(),ctx)['h2h3'],places=5)
        ctx=human.context({},1500)
        for fen in ['7k/8/8/8/8/8/2p5/7K b - - 0 1','4k3/8/8/8/3pP3/8/8/4K3 b - e3 0 2']:
            board=chess.Board(fen)
            self.assertEqual(set(human.predict(board,ctx)),{u.uci() for u in board.legal_moves})
        self.assertEqual(human.predict(chess.Board.from_chess960_pos(12),ctx),{})

    def test_model_changes_classification_and_unseen_replies_do_not_count(self):
        g=fixture('tricky')
        b=coach.game_board(g)
        m=b.parse_uci(g['moves'][0])
        pre,post=g['report']['evals']
        ctx=human.context(g,1500)
        a,bad=[l['uci'][0] for l in post['lines'][:2]]
        for own,safe,weak,expected in [(.05,.16,.84,True),(.8,.16,.84,False),(.05,.92,.08,False),(.05,.1,.2,False)]:
            replies={l['uci'][0]:0. for l in post['lines']}
            replies.update({a:safe,bad:weak})
            with patch.object(human,'predict',side_effect=[{m.uci():own},replies]):
                mark,_,_=coach.confirm(None,b,m,pre,post,1500,None,ctx,searched=True)
            self.assertEqual(mark['kind']=='tricky',expected)
            self.assertAlmostEqual(mark['verification']['unknownP'],1-safe-weak)
        with patch.object(human,'predict',return_value={}):
            mark,_,_=coach.confirm(None,b,m,pre,post,1500,None,ctx,searched=True)
        self.assertNotEqual(mark['kind'],'tricky')
        self.assertIn('modelError',mark['verification'])

    def test_pending_and_cancellation(self):
        g=fixture('demo')
        b=coach.replay(dict(g,moves=g['moves'][:18]),False)
        m=b.parse_san('Nxb5')
        pre,post=g['report']['evals'][18:20]
        args=(None,b,m,pre,post,dict(ms=100,elo=1500),None,human.context(g,1500))
        mark,_,_=coach.grade(*args,preview=True)
        self.assertTrue(mark['pending'])
        self.assertNotIn('kind',mark)
        with self.assertRaises(InterruptedError):
            coach.grade(*args,cancelled=lambda:True)
        v=g['report']['marks'][19]['verification']
        self.assertEqual(v['accept'],'cxb5')
        self.assertLess(v['material'][0],0)
        self.assertTrue(v['compensated'])
        self.assertGreaterEqual(v['budget'],3000)

    def test_exchange_recovery_and_terminal_draw(self):
        # Independently check material accounting, including a capture off the original square.
        b=chess.Board('3rk3/8/8/3p4/4P3/8/8/3RK3 w - - 0 1')
        m=b.parse_san('Rxd5')
        after=b.copy()
        after.push(m)
        trace,when=coach._trace_offer(b,m,after,dict(uci=['d8d5','e4d5']))
        self.assertEqual((trace,when),([-4,1],2))
        b=chess.Board('8/8/8/8/8/1pk5/2B5/3K4 w - - 0 59')
        m=b.parse_san('Bxb3')
        after=b.copy()
        after.push(m)
        self.assertTrue(after.is_insufficient_material())
        pre=dict(cp=0,depth=15,lines=[dict(uci=[m.uci()],first='Bxb3',cp=0)])
        mark,_,_=coach.confirm(None,b,m,pre,coach.evaluate(None,after,50),1500,None,{},searched=True)
        self.assertNotEqual(mark['kind'],'brilliant')
        self.assertNotIn('accept',mark['verification'])

    def test_invalid_variant_for_model(self):
        with self.assertRaises(ValueError):
            studio.api('human',dict(root=chess.Board.from_chess960_pos(12).fen(),moves=[],chess960=True))
