//! Read one position. Never opens a database, a network connection or a UCI process.
use kibitz_core::{analyze, cozy_chess::Board, suggest};
use serde_json::json;

fn main() {
    let fen = std::env::args().nth(1).expect("FEN required");
    let board: Board = fen.parse().expect("Invalid FEN");
    let record = analyze(&board);
    let candidates: Vec<_> = suggest::suggest(&record, &board)
        .iter().take(8)
        .map(|s| json!({"san":s.san,"helps":s.serving,"prevents":s.prophylactic}))
        .collect();
    println!("{}", json!({
        "plans": record.composite_plans,
        "routes": record.maneuvers,
        "schemes": record.schemes,
        "suggestions": candidates
    }));
}
