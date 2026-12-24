# ChessLab position analysis

The Windows release runs offline. The desktop host sends one FEN to `engine/chesslab-plans.exe`, searches the current game with the bundled Stockfish 19, and returns the results to the local board. The browser runs the included JavaScript bundle. No cloud service, API key or language model is involved.

## Components

- [Kibitz core at 46009f1](https://github.com/avienu/kibitz/tree/46009f11bcc3045c1369b489e44d62922b0aab1d/crates/kibitz-core) supplies static features, composite plans, maneuvers, ordered schemes and candidate moves. The included core sources and manifest are in `kibitz/crates/kibitz-core`. The workspace and `src/main.rs` are the ChessLab wrapper. The core is BSD-3-Clause, copyright 2026 Shawn O’Connor. See [LICENSE-BSD](kibitz/LICENSE-BSD).
- [whatsthisposition at 9d2f1fb](https://github.com/acunli/whatsthisposition/tree/9d2f1fbfc0db01d36f30c26192a7e7451d0a02b4/src/lib) supplies the board interpretation, structure identification, plans and first-move timing check. The imported TypeScript source modules are in `whatsthisposition/src/lib`. See [the GNU GPL](whatsthisposition/LICENSE). The ChessLab browser integration in `bridge.ts`, `bundle.cjs` and `../web/position.js` is provided under GPL-3.0-or-later. The bridge adapts the local engine's scores and variations to the upstream interfaces. The full generated bundle is `../web/position-core.js`.
- [chess.js 1.4.0](https://github.com/jhlywa/chess.js/tree/v1.4.0) is included in the JavaScript bundle under the [BSD-2-Clause license](LICENSE-chess.js.txt).
- Rust dependency versions are recorded in `Cargo.lock`. See [the bundled notices](licenses-rust), including the [cozy-chess and cozy-chess-types MIT license](https://github.com/analog-hors/cozy-chess/blob/1d8a04d1510071931132ce11e988ced0d41807c8/LICENSE).
- The Stockfish source, license and executable are in `../engine/stockfish`. The host and engine adapter are in `../studio.py` and `../coach.py`.

## Simplified Chinese

ChessLab ships the Chinese analysis templates in `zh/` under GPL-3.0-or-later. The esbuild plugin checks the pinned source hashes and applies the templates in memory. Each ordinary row replaces the quoted label or template on the indicated line. A row starting with `@` replaces a name and meaning together. A row starting with `=` supplies the full line for conditional text. Review these entries before updating the hashes for a new upstream version. The original sources stay unchanged. Kibitz hint identifiers are translated in `../web/position.js`. Square coordinates, SAN and English opening names are preserved.

## Rebuild on Windows

Run from the ChessLab root in PowerShell with Rust and its Windows linker, Node.js and npm. The release was built with Rust 1.90.0 and esbuild 0.25.12. Dependency downloads are only needed for building.

```powershell
cargo build --manifest-path position/Cargo.toml --locked --release --target-dir build/position-target
Copy-Item build/position-target/release/chesslab-plans.exe engine/chesslab-plans.exe
New-Item -ItemType Directory -Force build/position-js
Copy-Item position/package*.json build/position-js/
npm.cmd ci --prefix build/position-js --ignore-scripts
node position/bundle.cjs
```

Run `python -m unittest discover -s tests` with the ChessLab Python dependencies. The optional `python tests/position_ui.py` suite uses Playwright and Microsoft Edge, and launches a private test database in `build`. Run `python tests/windows_smoke.py` after packaging the Windows host.

## Scope

The plan diagrams illustrate objectives for one color and omit intervening replies. Only the engine variations alternate sides. First moves that coincide with the current MultiPV search use those scores. Up to ten other legal first moves are searched individually at half the initial time budget. Scores may change with search depth. Check evasions, forced mates and single legal moves take precedence over strategic plans. Chess960 shows engine lines only.
