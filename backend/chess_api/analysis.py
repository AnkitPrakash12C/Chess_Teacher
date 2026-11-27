"""Move classification, the lightweight vector store, and end-of-game review."""
import math
from collections import Counter

import chess

from .engine import Analysis, mover_win_prob, to_mover, win_probability
from .models import GameState, MoveHistory, MoveVector

PIECE_VALUES = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}

CLASSES = {
    "brilliant": {"label": "Brilliant", "symbol": "!!", "color": "#2dd4bf",
                  "description": "A strong sacrifice that the engine confirms is sound."},
    "great": {"label": "Great", "symbol": "!", "color": "#60a5fa",
              "description": "The critical move: nearly everything else was much worse."},
    "best": {"label": "Best", "symbol": "★", "color": "#34d399",
             "description": "Matches the engine's first choice."},
    "good": {"label": "Good", "symbol": "✓", "color": "#a3e635",
             "description": "Solid. It gives up almost nothing."},
    "inaccuracy": {"label": "Inaccuracy", "symbol": "?!", "color": "#facc15",
                   "description": "A small slip; a better option was available."},
    "mistake": {"label": "Mistake", "symbol": "?", "color": "#fb923c",
                "description": "This hands your opponent a real advantage."},
    "blunder": {"label": "Blunder", "symbol": "??", "color": "#f43f5e",
                "description": "A serious error that swings the game."},
}
ERROR_CLASSES = {"inaccuracy", "mistake", "blunder"}


# ------------------------------------------------------------------ classification
def _piece_value(piece: chess.Piece | None) -> int:
    return PIECE_VALUES[piece.piece_type] if piece else 0


def is_sacrifice(board: chess.Board, move: chess.Move) -> bool:
    """True if the move puts a piece where it can be taken for less than its worth."""
    piece = board.piece_at(move.from_square)
    if piece is None or piece.piece_type in (chess.KING, chess.PAWN):
        return False
    captured = board.piece_at(move.to_square)
    captured_value = 1 if board.is_en_passant(move) else _piece_value(captured)
    net_loss = PIECE_VALUES[piece.piece_type] - captured_value
    if net_loss < 2:
        return False
    mover, opponent = board.turn, not board.turn
    board.push(move)
    try:
        attackers = board.attackers(opponent, move.to_square)
        if not attackers:
            return False
        defenders = board.attackers(mover, move.to_square)
        cheapest = min(_piece_value(board.piece_at(sq)) for sq in attackers)
        return (not defenders) or cheapest < PIECE_VALUES[piece.piece_type]
    finally:
        board.pop()


def classify_move(board_before: chess.Board, move: chess.Move, before: Analysis, after: Analysis) -> dict:
    """Compare the position before/after the move in win-probability terms."""
    color = board_before.turn
    played_best = before.best_uci == move.uci()
    wp_before = mover_win_prob(before.cp, color)
    wp_after = mover_win_prob(before.cp if played_best else after.cp, color)
    loss = 0.0 if played_best else max(0.0, wp_before - wp_after)

    # How much better was the best move than the runner-up? (same perspective, so abs is safe)
    gap = 0.0
    if len(before.top) >= 2:
        gap = abs(win_probability(before.top[0]["cp"]) - win_probability(before.top[1]["cp"]))

    if loss <= 2.0 and wp_after >= 50.0 and wp_before <= 85.0 and is_sacrifice(board_before, move):
        key = "brilliant"
    elif loss <= 2.0 and played_best and gap >= 15.0 and wp_before <= 90.0:
        key = "great"
    elif played_best or loss <= 0.5:
        key = "best"
    elif loss <= 5.0:
        key = "good"
    elif loss <= 10.0:
        key = "inaccuracy"
    elif loss <= 20.0:
        key = "mistake"
    else:
        key = "blunder"

    best_san = ""
    if before.best_uci:
        best_san = board_before.san(chess.Move.from_uci(before.best_uci))
    return {
        "key": key,
        "meta": {"key": key, **CLASSES[key]},
        "loss": round(loss, 2),
        "win_prob_before": round(wp_before, 2),
        "win_prob_after": round(wp_after, 2),
        "best_uci": before.best_uci or "",
        "best_san": best_san,
        "gap": round(gap, 2),
    }


def accuracy_from_loss(loss: float) -> float:
    """Lichess accuracy formula applied per move."""
    return max(0.0, min(100.0, 103.1668 * math.exp(-0.04354 * loss) - 3.1669))


# ------------------------------------------------------------------ vector store
def material_balance(board: chess.Board, color: bool) -> int:
    total = 0
    for piece in board.piece_map().values():
        total += PIECE_VALUES[piece.piece_type] * (1 if piece.color == color else -1)
    return total


def embed_move(board_before: chess.Board, move: chess.Move, ply: int, wp_before: float,
               wp_after: float, loss: float) -> list[float]:
    """16-dimensional feature embedding describing *what kind of move* this was."""
    color = board_before.turn
    piece = board_before.piece_at(move.from_square)
    one_hot = [1.0 if piece and piece.piece_type == t else 0.0 for t in range(1, 7)]
    vec = [
        min(ply / 120.0, 1.0),
        1.0 if color == chess.WHITE else 0.0,
        wp_before / 100.0,
        wp_after / 100.0,
        min(loss / 50.0, 1.0),
        *one_hot,
        1.0 if board_before.is_capture(move) else 0.0,
        1.0 if board_before.gives_check(move) else 0.0,
        1.0 if board_before.is_castling(move) else 0.0,
        1.0 if move.promotion else 0.0,
        max(-1.0, min(1.0, material_balance(board_before, color) / 20.0)),
    ]
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


def store_vector(move_row: MoveHistory, embedding: list[float], session_key: str) -> MoveVector:
    return MoveVector.objects.create(
        move=move_row,
        game=move_row.game,
        session_key=session_key,
        embedding=embedding,
        classification=move_row.classification,
        is_error=move_row.classification in ERROR_CLASSES,
    )


def search_similar(embedding: list[float], session_key: str, exclude_game_id=None, k: int = 3) -> list[dict]:
    """Cosine-similarity search over this player's past mistakes (mock vector DB)."""
    if not session_key or not embedding:
        return []
    rows = MoveVector.objects.filter(session_key=session_key, is_error=True).select_related("move")
    if exclude_game_id:
        rows = rows.exclude(game_id=exclude_game_id)
    scored = []
    for row in rows.order_by("-created_at")[:2000]:
        other = row.embedding
        if len(other) != len(embedding):
            continue
        sim = sum(a * b for a, b in zip(embedding, other))  # both vectors are unit length
        scored.append((sim, row))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [
        {
            "similarity": round(sim, 3),
            "game_id": str(row.game_id),
            "ply": row.move.ply,
            "san": row.move.san,
            "classification": row.classification,
            "best_san": row.move.best_san,
        }
        for sim, row in scored[:k]
        if sim >= 0.9
    ]


# ------------------------------------------------------------------ review
def build_review(game: GameState) -> dict:
    moves = list(game.moves.select_related("vector").order_by("ply"))
    human = [m for m in moves if not m.is_ai]
    counts = Counter(m.classification for m in human)
    accuracy = (sum(accuracy_from_loss(m.loss) for m in human) / len(human)) if human else 0.0

    series = [{"ply": 0, "win_prob_white": 50.0}]
    for m in moves:
        series.append({"ply": m.ply, "win_prob_white": round(win_probability(m.eval_after_cp), 2)})

    worst = sorted((m for m in human if m.classification in ERROR_CLASSES), key=lambda m: m.loss, reverse=True)[:5]
    key_moments, recurring = [], []
    for m in worst:
        key_moments.append({
            "ply": m.ply,
            "move_number": (m.ply + 1) // 2,
            "san": m.san,
            "classification": m.classification,
            "loss": round(m.loss, 1),
            "best_san": m.best_san,
        })
        vector = getattr(m, "vector", None)
        if vector:
            similar = search_similar(vector.embedding, game.session_key, exclude_game_id=game.id, k=1)
            if similar:
                recurring.append({"this_move": m.san, "ply": m.ply, **similar[0]})

    brilliant, great = counts.get("brilliant", 0), counts.get("great", 0)
    blunders, mistakes = counts.get("blunder", 0), counts.get("mistake", 0)
    if not human:
        summary = "No moves have been played yet."
    else:
        summary = (
            f"You played {len(human)} moves with {accuracy:.0f}% accuracy: "
            f"{brilliant} brilliant, {great} great, {mistakes} mistake(s) and {blunders} blunder(s)."
        )
        if blunders:
            summary += " Cutting the blunders is the fastest way to improve; check the key moments below."
        elif mistakes:
            summary += " A couple of mistakes cost you ground; the key moments below show where."
        else:
            summary += " Clean play: no serious errors in this game."
        if recurring:
            summary += " Some of your errors resemble mistakes from earlier games, so there may be a pattern to work on."

    return {
        "game_id": str(game.id),
        "accuracy": round(accuracy, 1),
        "counts": {key: counts.get(key, 0) for key in CLASSES},
        "series": series,
        "key_moments": key_moments,
        "recurring": recurring,
        "summary": summary,
        "moves_analysed": len(human),
    }
