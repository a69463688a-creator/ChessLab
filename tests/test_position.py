"""Local plans, side-to-move verification and cancellation. No database required."""
import unittest

import chess
import studio


SICILIAN = "r1bqkb1r/pp3ppp/2np1n2/1N2p3/4P3/2N5/PPP2PPP/R1BQKB1R w KQkq - 0 7"


class PositionTests(unittest.TestCase):
    def setUp(self):
        self.args = dict(root=SICILIAN, moves=[], request=self.id(), opts=dict(ms=500, hash=32, threads=2))

    def tearDown(self):
        studio.plans.cancel()
        studio.plans.close()

    def test_sicilian_strategy_and_probe(self):
        result = studio.api('position', self.args)
        self.assertEqual(result['fen'], SICILIAN)
        rec = result['record']
        self.assertEqual(rec['schemes'][0]['target'], 'd5')
        self.assertEqual(rec['schemes'][0]['steps'][0]['squares'], ['f6'])
        self.assertTrue(any((r['from'], r.get('via'), r['to']) == ('f1', ['c4'], 'd5')
                            for r in rec['routes'] if r['favors']=='white'))
        self.assertIn('c3d5', [s['uci'] for s in rec['suggestions']])
        probe = dict(self.args, candidates=['c1g5','f1c4','c1g5'])
        lines = studio.api('probe', probe)['lines']
        self.assertEqual({u:l['first'] for u,l in lines.items()}, {'c1g5':'Bg5','f1c4':'Bc4'})
        for u, line in lines.items():
            self.assertEqual(line['uci'][0], u)
        for changed in (dict(request='another'), dict(moves=['c1g5']), dict(chess960=True)):
            self.assertTrue(studio.api('probe', dict(probe, **changed))['cancelled'])
        with self.assertRaises(ValueError):
            studio.api('probe', dict(probe, candidates=['f1d5']))
        studio.api('cancelPosition', self.args)
        self.assertTrue(studio.api('probe', probe)['cancelled'])

    def test_black_mate_and_finished_position(self):
        args = dict(self.args, root=chess.STARTING_FEN, moves=['f2f3','e7e5','g2g4'])
        result = studio.api('position', args)
        self.assertEqual(result['mate'], -1)
        self.assertEqual(result['lines'][0]['uci'][0], 'd8h4')
        with self.assertRaises(ValueError):
            studio.api('position', dict(args, moves=args['moves']+['d8h4']))

    def test_chess960_engine_only(self):
        board = chess.Board.from_chess960_pos(0)
        answer = studio.api('position', dict(self.args, root=board.fen(), chess960=True))
        self.assertEqual(answer['record'], {})
        self.assertIn(board.parse_uci(answer['lines'][0]['uci'][0]), board.legal_moves)
