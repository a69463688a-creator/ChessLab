"""Position-specific alerts. Never read from or write to the player's game database."""
import json
import unittest
from unittest.mock import patch

import chess
import coach
import studio
import tactics


DEMO = json.loads((coach.ROOT/'book'/'demo.json').read_text(encoding='utf8'))


def args_at(n):
    args=dict(root=DEMO["root"],moves=DEMO["moves"][:n],opts=dict(ms=300,threads=2,hash=32),request=str(n))
    board=coach.replay(args,frames=False)
    return dict(args,evaluation=dict(DEMO["report"]["evals"][n],fen=board.fen()))


class TacticalTests(unittest.TestCase):
    def tearDown(self):
        studio.radar.cancel()
        studio.radar.close()

    def test_saved_and_unplayed_sacrifice(self):
        args=args_at(18)
        confirmed=dict(uci=DEMO['moves'][18],mark=DEMO['report']['marks'][19],
                       replies=DEMO['report']['evals'][19]['lines'][0]['uci'])
        with patch.object(coach,'engine',side_effect=AssertionError("Should reuse saved proof")):
            known=studio.api('tactics',dict(args,confirmed=confirmed))['hit']
        self.assertEqual(known['kind'],'brilliant')
        self.assertEqual(known['lines'][1]['moves'][1]['san'],'cxb5')
        # The input stops at ...b5. No stored grade, reply or game ID is supplied.
        hit=studio.api('tactics',args)['hit']
        self.assertEqual(hit['kind'],'brilliant')
        self.assertEqual(hit['lines'][0]['moves'][0]['san'],'Nxb5')
        self.assertEqual(hit['lines'][-1]['moves'][1]['san'],'cxb5')
        for line in hit['lines']:
            b=coach.replay(args,False)
            for row in line['moves']:
                self.assertEqual(b.san(b.parse_uci(row['uci'])),row['san'])
                b.push_uci(row['uci'])

    def test_mate_for_correct_side_only(self):
        with patch.object(coach,'engine',side_effect=AssertionError("Unexpected engine start")):
            hit=studio.api('tactics',args_at(30))['hit']
            self.assertEqual([m['san'] for m in hit['lines'][0]['moves']],['Qb8+','Nxb8','Rd8#'])
            self.assertIsNone(studio.api('tactics',args_at(31))['hit'])
            self.assertIsNone(studio.api('tactics',args_at(33))['hit'])
            self.assertIsNone(studio.api('tactics',args_at(0))['hit'])
            self.assertIsNone(studio.api('tactics',args_at(1))['hit'])
            b=chess.Board()
            for u in ('f2f3','e7e5','g2g4'):
                b.push_uci(u)
            result=tactics.mate(b,dict(depth=20,lines=[dict(uci=['d8h4'],mate=-1,cp=-9999)]))
            self.assertEqual(result['lines'][0]['moves'][0],dict(number='2...',san='Qh4#',note='将死',uci='d8h4'))

    def test_real_fork_and_cancellation(self):
        args=dict(root='4k3/q6p/8/3N4/8/8/7P/4K3 b - - 0 1',moves=['a7a8'],
                  opts=dict(ms=300,threads=2,hash=32),request='fork')
        b=coach.replay(args,False)
        ev=dict(fen=b.fen(),depth=18,cp=570,lines=[dict(uci=['d5c7','e8d7','c7a8','d7c6'],cp=570),
                                               dict(uci=['d5b6'],cp=-380)])
        args['evaluation']=ev
        hit=studio.api('tactics',args)['hit']
        self.assertEqual(hit['title'],'将军抽子')
        self.assertEqual(hit['lines'][0]['moves'][-1]['san'],'Nxa8')
        with self.assertRaises(InterruptedError):
            tactics.scan(b,args,args['opts']|{'elo':1500},None,lambda:True)
        with self.assertRaises(ValueError):
            studio.api('tactics',dict(args,evaluation=dict(ev,fen=chess.STARTING_FEN)))

    def test_normal_exchange_and_ordinary_checks(self):
        b=chess.Board('3rk3/8/8/3p4/4P3/8/8/3RK3 w - - 0 1')
        self.assertIsNone(tactics._payoff(b,['d1d5','d8d5','e4d5','e8d7']))
        b=chess.Board()
        for san in ('e4','e5','Nf3','d6'):
            b.push_san(san)
        ev=dict(cp=60,depth=16,lines=[dict(uci=['f1b5','c7c6','b5a4','b7b5'],cp=60),
                                           dict(uci=['d2d4'],cp=50)])
        self.assertIsNone(tactics.combination(b,ev))

    def test_skewer(self):
        b=chess.Board('4q3/8/4k3/8/8/8/7P/R5K1 w - - 0 1')
        self.assertTrue(b.is_valid())
        m=b.parse_san('Re1+')
        after=b.copy()
        after.push(m)
        title,text=tactics._pressures(b,m,after)
        self.assertEqual(title,'串击')
        self.assertIn('e8 的后',text)

    def test_policy_includes_alternative_candidates(self):
        args=args_at(18)
        b=coach.replay(args,False)
        lines=args['evaluation']['lines']
        ev=dict(lines=[dict(lines[1],cp=130),dict(lines[0],cp=127),lines[2]])
        self.assertIn(b.parse_san('Nxb5'),list(tactics.candidates(b,ev,1500)))
        ev['lines'][1]['cp']=-420
        self.assertNotIn(b.parse_san('Nxb5'),list(tactics.candidates(b,ev,1500)))
