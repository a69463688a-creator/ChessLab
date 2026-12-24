# Maia-2 models for ChessLab

These two FP32 ONNX exports use the Rapid and Blitz [Maia-2 weights from CSSLab](https://github.com/CSSLab/maia2). See the [Maia-2 paper](https://arxiv.org/abs/2409.20553), [CSSLab license](LICENSE-CSSLab.txt) and [ChessWaveIO license](LICENSE-ChessWaveIO.txt).

ChessLab uses the [ChessWaveIO ONNX exports](https://github.com/ChessWaveIO/maia2-uci/tree/main/models) and their 1,880-entry move list. The downloaded graphs match the Git LFS SHA-256 pointers for the following files.

| Model | Upstream file | SHA-256 |
|---|---|---|
| Rapid | maia2-rapid.onnx | 7b46936e13ae0adb8758805f983b2161e7de9ee48c4eb63c626e3cb682b0b655 |
| Blitz | maia2-blitz.onnx | 5f94bd32bf153aac498ceb3ea590372bc2bbd9ff8eb69b7ae667977ba4ba9cc2 |

The local wrapper in `human.py` uses the upstream position planes, rating buckets, mirroring for Black and a softmax over legal moves. ONNX Runtime runs on the CPU. Model predictions estimate likely choices among players in a rating band. Stockfish supplies the evaluation. ChessLab chooses its own cutoffs for unusual moves and difficult replies. No game is transmitted or used to train a model.

To run the numerical and move-mirroring checks, use `python -m unittest discover -s tests -p test_quality.py` from the application root with the dependencies listed in the user guide.
