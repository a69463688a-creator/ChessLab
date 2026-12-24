"""Offline Maia-2 inference. Input layout adapted from CSSLab/maia2 (MIT)."""
import ctypes
import logging
import os
import sys
import threading
from functools import lru_cache
from pathlib import Path

import chess

BASE = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent / "engine/maia2"
_lock = threading.Lock()
_sessions = {}
_failures = set()
_dlls = []


def bucket(rating):
    return max(0, min(10, int(rating) // 100 - 10))


def context(game, fallback):
    def rating(k):
        r = str(game.get(k, ''))
        return int(r) if r.isdigit() and 1 <= int(r) <= 4000 else fallback
    h = game.get('headers', {})
    speed = str(h.get('TimeClass') or game.get('speed') or h.get('Event') or game.get('event') or '').lower()
    mode = 'rapid'
    if any(word in speed for word in ('blitz', 'bullet', '闪电', '超快')):
        mode = 'blitz'
    elif not any(word in speed for word in ('rapid','classical','daily')):
        tc = str(h.get('TimeControl','')).split('+')
        if len(tc) <= 2 and all(s.isdigit() for s in tc) and 0 < int(tc[0]) + 40*int(tc[1] if len(tc)>1 else 0) < 600:
            mode = 'blitz'
    return {'white':rating('wr'), 'black':rating('br'), 'mode':mode}


@lru_cache(maxsize=1)
def vocabulary():
    moves = (BASE / 'all_moves.txt').read_text(encoding='ascii').splitlines()
    if len(set(moves)) != 1880 or len(moves) != 1880:
        raise ValueError("Maia-2 move list is incomplete.")
    return {m:i for i,m in enumerate(moves)}


def session(mode):
    if mode not in ('rapid','blitz'):
        raise ValueError("Unsupported Maia-2 model")
    with _lock:
        if mode in _sessions:
            return _sessions[mode]
        if mode in _failures:
            return None
        try:
            # Conda installations can prepend an outdated MSVC runtime to DLL lookup.
            if os.name == "nt" and not _dlls:
                for lib in ('msvcp140','vcruntime140','vcruntime140_1','msvcp140_atomic_wait'):
                    try:
                        _dlls.append(ctypes.WinDLL(str(Path(os.environ['SystemRoot'])/'System32'/(lib+'.dll'))))
                    except OSError:
                        pass
            import onnxruntime as ort
            cfg = ort.SessionOptions()
            cfg.intra_op_num_threads = 1
            cfg.inter_op_num_threads = 1
            cfg.add_session_config_entry("session.intra_op.allow_spinning", "0")
            vocabulary()
            _sessions[mode] = ort.InferenceSession(str(BASE/(mode+'.onnx')),cfg,providers=['CPUExecutionProvider'])
            return _sessions[mode]
        except Exception:
            _failures.add(mode)
            logging.exception('Cannot initialize Maia-2 %s',mode)
            return None


def encode(board, np):
    planes = np.zeros((1,18,8,8), dtype=np.float32)
    for sq,p in board.piece_map().items():
        planes[0,p.piece_type-1+(0 if p.color else 6),sq//8,sq%8]=1
    planes[0,12,:,:] = float(board.turn)
    for n,c in enumerate((chess.WHITE,chess.BLACK)):
        planes[0,13+2*n,:,:] = float(board.has_kingside_castling_rights(c))
        planes[0,14+2*n,:,:] = float(board.has_queenside_castling_rights(c))
    if board.ep_square is not None:
        planes[0,17,board.ep_square//8,board.ep_square%8]=1
    return planes


def predict(board, ctx):
    """Return a normalized policy indexed by original legal UCI moves."""
    if board.chess960 or board.is_game_over():
        return {}
    model = session(ctx['mode'])
    if model is None:
        return {}
    import numpy as np
    white = board.turn
    # Match the official preprocessing of python-chess FEN (legal en passant).
    b = chess.Board(board.fen())
    if not white:
        b = b.mirror()
    active, other = (ctx['white'],ctx['black']) if white else (ctx['black'],ctx['white'])
    try:
        legal = [m.uci() for m in b.legal_moves]
        indices = [vocabulary()[m] for m in legal]
        logits = model.run(['logits_maia'],{'boards':encode(b,np),
            'elo_self':np.array([bucket(active)],dtype=np.int64),
            'elo_oppo':np.array([bucket(other)],dtype=np.int64)})[0][0,indices].astype(np.float64)
        probs = np.exp(logits - logits.max())
        probs /= probs.sum()
        if not np.isfinite(probs).all():
            raise ValueError("Invalid Maia-2 output.")
        flip = str.maketrans('12345678','87654321')
        return {u if white else u.translate(flip):float(p) for u,p in zip(legal,probs)}
    except Exception:
        logging.exception("Maia-2 prediction failed")
        return {}
