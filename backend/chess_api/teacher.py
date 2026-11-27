# """AI chess teacher: engine-grounded hints, coach comments and the chat assistant."""
# import re
#
# import chess
# from django.conf import settings
#
# from .analysis import CLASSES, PIECE_VALUES, accuracy_from_loss, build_review
# from .engine import DIFFICULTIES, analyse, to_mover, win_probability
# from .models import GameState
#
# PIECE_NAMES = {
#     chess.PAWN: "pawn", chess.KNIGHT: "knight", chess.BISHOP: "bishop",
#     chess.ROOK: "rook", chess.QUEEN: "queen", chess.KING: "king",
# }
# CENTER_SQUARES = {chess.D4, chess.E4, chess.D5, chess.E5}
# OPENINGS = [
#     ("e4 e5 Nf3 Nc6 Bb5", "the Ruy Lopez"),
#     ("e4 e5 Nf3 Nc6 Bc4", "the Italian Game"),
#     ("e4 e5 Nf3 Nc6 d4", "the Scotch Game"),
#     ("e4 e5 Nf3 Nf6", "Petrov's Defense"),
#     ("e4 e5 f4", "the King's Gambit"),
#     ("e4 e5", "an Open Game (1.e4 e5)"),
#     ("e4 c5", "the Sicilian Defense"),
#     ("e4 e6", "the French Defense"),
#     ("e4 c6", "the Caro-Kann Defense"),
#     ("e4 d5", "the Scandinavian Defense"),
#     ("d4 d5 c4", "the Queen's Gambit"),
#     ("d4 Nf6 c4 g6", "a King's Indian setup"),
#     ("d4 Nf6 c4 e6", "a Nimzo/Queen's Indian setup"),
#     ("d4 Nf6", "an Indian Defense"),
#     ("d4 d5", "the Closed Game (Queen's Pawn)"),
#     ("c4", "the English Opening"),
#     ("Nf3", "the Réti Opening"),
#     ("e4", "the King's Pawn Game"),
#     ("d4", "the Queen's Pawn Game"),
# ]
# RULES = {
#     "castl": "Castling moves your king two squares toward a rook and puts that rook next to it. You can't castle if the king or that rook has moved, if squares between them are occupied, or if the king is in check or would cross or land on an attacked square.",
#     "en passant": "En passant: if an enemy pawn advances two squares and lands beside your pawn, you may capture it as if it had moved one square. You must do it on the very next move or lose the chance.",
#     "promot": "A pawn reaching the far rank must promote, almost always to a queen. Drag the pawn to the last rank and pick the new piece.",
#     "stalemate": "Stalemate is a draw: the side to move has no legal move but is not in check.",
#     "repetition": "Threefold repetition and the 50-move rule (no capture or pawn move) both end the game in a draw.",
#     "draw": "Draws happen by stalemate, threefold repetition, the 50-move rule, or insufficient material to checkmate.",
#     "check": "A king in check must escape: move the king, block the attack, or capture the attacker.",
# }
#
#
# # ------------------------------------------------------------------ small helpers
# def eval_phrase(cp_mover: float) -> str:
#     if cp_mover >= 600:
#         return "you are winning"
#     if cp_mover >= 250:
#         return "you are clearly better"
#     if cp_mover >= 80:
#         return "you are slightly better"
#     if cp_mover > -80:
#         return "the position is roughly equal"
#     if cp_mover > -250:
#         return "you are slightly worse"
#     if cp_mover > -600:
#         return "you are clearly worse"
#     return "you are losing"
#
#
# def fmt_score(cp: float, mate: int | None = None) -> str:
#     if mate:
#         return f"mate in {abs(mate)}"
#     return f"{cp / 100:+.1f}"
#
#
# def _join(parts: list[str]) -> str:
#     if len(parts) == 1:
#         return parts[0]
#     return ", ".join(parts[:-1]) + " and " + parts[-1]
#
#
# def _hanging(board: chess.Board, color: bool) -> set[int]:
#     """Own pieces that are attacked and either undefended or attacked by a cheaper piece."""
#     result = set()
#     for sq, piece in board.piece_map().items():
#         if piece.color != color or piece.piece_type == chess.KING:
#             continue
#         attackers = board.attackers(not color, sq)
#         if not attackers:
#             continue
#         cheapest = min(PIECE_VALUES[board.piece_at(a).piece_type] for a in attackers)
#         if not board.attackers(color, sq) or cheapest < PIECE_VALUES[piece.piece_type]:
#             result.add(sq)
#     return result
#
#
# def _is_passed(board: chess.Board, sq: int, color: bool) -> bool:
#     file, rank = chess.square_file(sq), chess.square_rank(sq)
#     step = 1 if color == chess.WHITE else -1
#     for f in (file - 1, file, file + 1):
#         if not 0 <= f <= 7:
#             continue
#         r = rank + step
#         while 0 <= r <= 7:
#             p = board.piece_at(chess.square(f, r))
#             if p and p.piece_type == chess.PAWN and p.color != color:
#                 return False
#             r += step
#     return True
#
#
# def describe_move(board: chess.Board, move: chess.Move) -> list[str]:
#     """Plain-English reasons why `move` is good, derived from the position itself."""
#     color, opp = board.turn, not board.turn
#     piece = board.piece_at(move.from_square)
#     name = PIECE_NAMES[piece.piece_type]
#     to_name = chess.square_name(move.to_square)
#     captured = board.piece_at(move.to_square)
#     is_ep = board.is_en_passant(move)
#     hanging_before = _hanging(board, color)
#     reasons: list[str] = []
#     fullmove = board.fullmove_number
#     back_rank = 0 if color == chess.WHITE else 7
#     from_rank = chess.square_rank(move.from_square)
#     file_has_pawn = any(
#         board.piece_at(chess.square(chess.square_file(move.to_square), r)) is not None
#         and board.piece_at(chess.square(chess.square_file(move.to_square), r)).piece_type == chess.PAWN
#         for r in range(8)
#     )
#
#     board.push(move)
#     try:
#         mate, check = board.is_checkmate(), board.is_check()
#         hanging_after = _hanging(board, color)
#         safe_after = not board.attackers(opp, move.to_square)
#         targets = []
#         for sq in board.attacks(move.to_square):
#             target = board.piece_at(sq)
#             if target and target.color == opp and target.piece_type != chess.KING:
#                 undefended = not board.attackers(opp, sq)
#                 if undefended or PIECE_VALUES[target.piece_type] > PIECE_VALUES[piece.piece_type]:
#                     targets.append((PIECE_VALUES[target.piece_type], PIECE_NAMES[target.piece_type], chess.square_name(sq)))
#         passed = piece.piece_type == chess.PAWN and _is_passed(board, move.to_square, color)
#         rescued = [
#             f"{PIECE_NAMES[board.piece_at(sq).piece_type]} on {chess.square_name(sq)}"
#             for sq in (hanging_before - {move.from_square}) - hanging_after
#             if board.piece_at(sq) is not None
#         ]
#     finally:
#         board.pop()
#
#     if mate:
#         reasons.append("delivers checkmate")
#     if board.is_castling(move):
#         reasons.append("castles, tucking your king away and bringing a rook into play")
#     if move.promotion:
#         reasons.append(f"promotes the pawn to a {PIECE_NAMES[move.promotion]}")
#     if captured or is_ep:
#         victim = "pawn" if is_ep else PIECE_NAMES[captured.piece_type]
#         tail = f"and your {name} can't be recaptured" if safe_after else "and starts an exchange that favours you"
#         reasons.append(f"captures the {victim} on {to_name}, {tail}")
#     if check and not mate:
#         reasons.append("gives check, forcing your opponent's reply")
#     if move.from_square in hanging_before and move.to_square not in hanging_after and not captured:
#         reasons.append(f"rescues your {name}, which was under threat")
#     if rescued and not mate:
#         reasons.append(f"protects your {rescued[0]}, which was in danger")
#     if len(targets) >= 2 and not mate:
#         targets.sort(reverse=True)
#         reasons.append(
#             f"attacks the {targets[0][1]} on {targets[0][2]} and the {targets[1][1]} on {targets[1][2]} at once"
#         )
#     elif len(targets) == 1 and not mate and not captured:
#         reasons.append(f"attacks the {targets[0][1]} on {targets[0][2]}")
#     if piece.piece_type in (chess.KNIGHT, chess.BISHOP) and from_rank == back_rank and fullmove <= 15:
#         reasons.append(f"develops your {name} to an active square")
#     elif piece.piece_type == chess.PAWN and move.to_square in CENTER_SQUARES:
#         reasons.append("claims space in the center")
#     elif piece.piece_type in (chess.KNIGHT, chess.BISHOP, chess.QUEEN) and move.to_square in CENTER_SQUARES:
#         reasons.append(f"centralizes your {name}, where it controls more squares")
#     to_rank = chess.square_rank(move.to_square)
#     if passed and ((color == chess.WHITE and to_rank >= 4) or (color == chess.BLACK and to_rank <= 3)):
#         reasons.append("pushes a passed pawn closer to promotion")
#     if piece.piece_type == chess.ROOK and not file_has_pawn and not captured:
#         reasons.append("places the rook on an open file")
#     return reasons[:3]
#
#
# # ------------------------------------------------------------------ hints
# def build_hint(board: chess.Board) -> dict:
#     analysis = analyse(board, depth=settings.HINT_DEPTH, top_n=3)
#     if not analysis.best_uci:
#         raise ValueError("There are no legal moves in this position.")
#     color = board.turn
#     move = chess.Move.from_uci(analysis.best_uci)
#     san = board.san(move)
#     piece = board.piece_at(move.from_square)
#     piece_name = PIECE_NAMES[piece.piece_type]
#     from_sq, to_sq = chess.square_name(move.from_square), chess.square_name(move.to_square)
#
#     reasons = describe_move(board, move)
#     reason_text = _join(reasons) if reasons else f"improves the placement of your {piece_name}"
#     mover_cp = to_mover(analysis.cp, color)
#     mate_for_mover = None
#     if analysis.mate:
#         mate_for_mover = analysis.mate if color == chess.WHITE else -analysis.mate
#
#     text = f"Try **{san}**: move the {piece_name} from {from_sq} to {to_sq}. It {reason_text}."
#     if mate_for_mover and mate_for_mover > 0:
#         text += f" The engine sees a forced checkmate in {mate_for_mover}."
#     elif mate_for_mover and mate_for_mover < 0:
#         text += f" You are facing mate in {abs(mate_for_mover)}, and this is the toughest defence."
#     else:
#         text += f" After it, {eval_phrase(mover_cp)} ({fmt_score(mover_cp)})."
#
#     alternatives = []
#     for line in analysis.top[1:]:
#         alt_move = chess.Move.from_uci(line["uci"])
#         alternatives.append({
#             "san": board.san(alt_move),
#             "uci": line["uci"],
#             "cp": int(to_mover(line["cp"], color)),
#         })
#     if alternatives:
#         text += " Other decent options: " + ", ".join(
#             f"**{a['san']}** ({fmt_score(a['cp'])})" for a in alternatives
#         ) + "."
#
#     return {
#         "from": from_sq,
#         "to": to_sq,
#         "uci": analysis.best_uci,
#         "san": san,
#         "piece": piece_name,
#         "explanation": text,
#         "evaluation": {
#             "cp": analysis.cp,
#             "mover_cp": int(mover_cp),
#             "mate": analysis.mate,
#             "win_prob_white": round(win_probability(analysis.cp), 2),
#         },
#         "alternatives": alternatives,
#     }
#
#
# # ------------------------------------------------------------------ coach comments
# def coach_comment(key: str, san: str, best_san: str, loss: float, mate_note: str = "") -> str | None:
#     label = CLASSES[key]["label"]
#     if key == "brilliant":
#         return f"**{label} move, {san}!** You gave up material, and the engine confirms the idea works."
#     if key == "great":
#         return f"**{label} move, {san}.** It was the only move that kept your advantage; most alternatives were far worse."
#     if key in ("mistake", "blunder", "inaccuracy"):
#         gave = f"about {loss:.0f}% of your winning chances"
#         tail = f" The engine preferred **{best_san}**." if best_san else ""
#         return f"**{label}: {san}** cost {gave}.{tail}{mate_note}"
#     return None
#
#
# # ------------------------------------------------------------------ chat
# def game_context(game: GameState) -> str:
#     moves = list(game.moves.order_by("ply"))
#     parts = []
#     for m in moves:
#         prefix = f"{(m.ply + 1) // 2}. " if m.mover == "w" else ""
#         tag = ""
#         if not m.is_ai and m.classification:
#             tag = f" [{m.classification}" + (f"; best was {m.best_san}" if m.best_san and m.best_san != m.san else "") + "]"
#         parts.append(f"{prefix}{m.san}{tag}")
#     cfg = DIFFICULTIES.get(game.difficulty, DIFFICULTIES["medium"])
#     side = "White" if game.player_color == "w" else "Black"
#     score = fmt_score(game.eval_cp, game.eval_mate)
#     return (
#         f"The student plays {side} against Stockfish ({cfg['label']}, skill {cfg['skill']}, depth {cfg['depth']}).\n"
#         f"Game status: {game.status}{' (' + game.result + ')' if game.result else ''}.\n"
#         f"Current FEN: {game.fen}\n"
#         f"Engine evaluation (White's perspective): {score}.\n"
#         f"Moves so far: {' '.join(parts) if parts else '(none yet)'}"
#     )
#
#
# def _opening_name(game: GameState) -> str | None:
#     sans = [m.san.rstrip("+#") for m in game.moves.order_by("ply")[:10]]
#     for sequence, name in sorted(OPENINGS, key=lambda item: -len(item[0].split())):
#         wanted = sequence.split()
#         if sans[: len(wanted)] == wanted:
#             return name
#     return None
#
#
# def _phase(board: chess.Board) -> str:
#     material = sum(
#         PIECE_VALUES[p.piece_type] for p in board.piece_map().values() if p.piece_type not in (chess.PAWN, chess.KING)
#     )
#     if board.fullmove_number <= 10 and material >= 40:
#         return "opening"
#     return "endgame" if material <= 16 else "middlegame"
#
#
# PLANS = {
#     "opening": "Opening plan: fight for the center with pawns, develop knights and bishops before moving a piece twice, castle early, and connect your rooks. Avoid early queen adventures.",
#     "middlegame": "Middlegame plan: improve your worst-placed piece, put rooks on open files, look for targets such as weak or undefended pieces, and check every opponent threat before each move.",
#     "endgame": "Endgame plan: activate your king, create a passed pawn, keep rooks active (behind passed pawns), and calculate pawn races concretely.",
# }
#
#
# def _explain_last(game: GameState) -> str:
#     human = [m for m in game.moves.order_by("-ply") if not m.is_ai and m.classification]
#     if not human:
#         return "You haven't made a move yet. Play one and I'll tell you how it rated."
#     m = human[0]
#     meta = CLASSES[m.classification]
#     text = f"Your last move **{m.san}** was rated **{meta['label']}**. {meta['description']}"
#     if m.classification in ("inaccuracy", "mistake", "blunder"):
#         text += f" It lowered your winning chances by about {m.loss:.0f}%."
#         if m.best_san:
#             text += f" The engine's choice was **{m.best_san}**."
#     return text
#
#
# def _summary(game: GameState) -> str:
#     review = build_review(game)
#     if not review["moves_analysed"]:
#         return "No moves to review yet."
#     c = review["counts"]
#     text = f"{review['summary']} (Brilliant {c['brilliant']}, Great {c['great']}, Best {c['best']}, Good {c['good']}, Inaccuracies {c['inaccuracy']}, Mistakes {c['mistake']}, Blunders {c['blunder']}.)"
#     if review["key_moments"]:
#         worst = review["key_moments"][0]
#         text += f"\nBiggest swing: move {worst['move_number']}, **{worst['san']}** ({worst['classification']})."
#         if worst["best_san"]:
#             text += f" Better was **{worst['best_san']}**."
#     return text
#
#
# def _rule_based_reply(game: GameState, message: str) -> tuple[str, dict | None]:
#     text = message.lower()
#     board = chess.Board(game.fen)
#     human_color = chess.WHITE if game.player_color == "w" else chess.BLACK
#
#     if re.search(r"last move|previous move|that move|why (was|is|did)|blunder|mistake|what went wrong|inaccura", text):
#         return _explain_last(game), None
#     if re.search(r"\bhint\b|best move|what (should|do|can) i (play|do|move)|suggest|next move|help me (move|find)|assist", text):
#         if game.status != "active":
#             return "The game is over, so there's no move to suggest. Start a new game when you're ready.", None
#         if board.turn != human_color:
#             return "It's the engine's turn. Ask me again once it has moved.", None
#         hint = build_hint(board)
#         return hint["explanation"], hint
#     if re.search(r"eval|who.?s winning|winning|advantage|score|ahead|behind|am i (ok|better|worse)", text):
#         mover_cp = to_mover(game.eval_cp, human_color)
#         return f"The engine evaluation is **{fmt_score(game.eval_cp, game.eval_mate)}** (White's perspective); from your side, {eval_phrase(mover_cp)}.", None
#     if re.search(r"accuracy|how am i doing|review|summary|performance|stats|how did i", text):
#         return _summary(game), None
#     if re.search(r"opening|what.?s this line|name this", text):
#         name = _opening_name(game)
#         return (f"This looks like **{name}**." if name else "I can't match a named opening yet. Play a few more moves and ask again."), None
#     if re.search(r"engine|computer|opponent|stockfish|bot|ai played", text):
#         last = [m for m in game.moves.order_by("-ply") if m.is_ai]
#         cfg = DIFFICULTIES.get(game.difficulty, DIFFICULTIES["medium"])
#         base = f"You're playing Stockfish on **{cfg['label']}** (skill {cfg['skill']}, depth {cfg['depth']}, roughly {cfg['elo']} Elo)."
#         return (base + (f" Its last move was **{last[0].san}**." if last else "")), None
#     for key, answer in RULES.items():
#         if key in text:
#             return answer, None
#     if re.search(r"plan|strategy|tip|advice|what now|idea", text):
#         phase = _phase(board)
#         return PLANS[phase], None
#     return (
#         "I can explain your last move, suggest the best move (or press **Need Assistance**), "
#         "tell you who is winning, name the opening, summarize your accuracy, or explain chess rules. What would you like?"
#     ), None
#
#
# def _llm_reply(game: GameState, message: str) -> str | None:
#     """Optional: let Claude answer, grounded in the full engine-verified game record."""
#     if not settings.ANTHROPIC_API_KEY:
#         return None
#     try:
#         import anthropic
#
#         client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
#         history = list(game.chat.order_by("-id")[:12])[::-1]
#         messages: list[dict] = []
#         for item in history + [None]:
#             role, content = ("user", message) if item is None else (item.role, item.content)
#             if messages and messages[-1]["role"] == role:
#                 messages[-1]["content"] += "\n" + content
#             else:
#                 messages.append({"role": role, "content": content})
#         while messages and messages[0]["role"] != "user":
#             messages.pop(0)
#         system = (
#             "You are a warm, concise chess teacher inside a chess app. Answer in at most 120 words, in plain "
#             "language, using **bold** for moves. Use ONLY the engine-verified facts in the game record below for "
#             "evaluations and move quality; if you are unsure about a tactic, say so instead of inventing lines.\n\n"
#             + game_context(game)
#         )
#         response = client.messages.create(
#             model=settings.ANTHROPIC_MODEL, max_tokens=500, system=system, messages=messages
#         )
#         text = "".join(block.text for block in response.content if getattr(block, "type", "") == "text").strip()
#         return text or None
#     except Exception:  # network/credential problems fall back to the built-in teacher
#         return None
#
#
# def chat_reply(game: GameState, message: str) -> tuple[str, dict | None]:
#     """Return (reply text, optional hint payload). Hints always come from Stockfish."""
#     text, hint = _rule_based_reply(game, message)
#     if hint is not None:
#         return text, hint
#     if not re.search(r"\bhint\b|best move", message.lower()):
#         llm = _llm_reply(game, message)
#         if llm:
#             return llm, None
#     return text, hint


"""AI chess teacher: engine-grounded hints, coach comments and the chat assistant.

Free-form chat answers are written by Google Gemini (set GEMINI_API_KEY). Hints, move ratings and
evaluations always come from Stockfish. Without a key, built-in rule-based replies are used instead.
"""
import re

import chess
from django.conf import settings

from .analysis import CLASSES, PIECE_VALUES, accuracy_from_loss, build_review
from .engine import DIFFICULTIES, analyse, to_mover, win_probability
from .models import GameState

PIECE_NAMES = {
    chess.PAWN: "pawn", chess.KNIGHT: "knight", chess.BISHOP: "bishop",
    chess.ROOK: "rook", chess.QUEEN: "queen", chess.KING: "king",
}
CENTER_SQUARES = {chess.D4, chess.E4, chess.D5, chess.E5}
OPENINGS = [
    ("e4 e5 Nf3 Nc6 Bb5", "the Ruy Lopez"),
    ("e4 e5 Nf3 Nc6 Bc4", "the Italian Game"),
    ("e4 e5 Nf3 Nc6 d4", "the Scotch Game"),
    ("e4 e5 Nf3 Nf6", "Petrov's Defense"),
    ("e4 e5 f4", "the King's Gambit"),
    ("e4 e5", "an Open Game (1.e4 e5)"),
    ("e4 c5", "the Sicilian Defense"),
    ("e4 e6", "the French Defense"),
    ("e4 c6", "the Caro-Kann Defense"),
    ("e4 d5", "the Scandinavian Defense"),
    ("d4 d5 c4", "the Queen's Gambit"),
    ("d4 Nf6 c4 g6", "a King's Indian setup"),
    ("d4 Nf6 c4 e6", "a Nimzo/Queen's Indian setup"),
    ("d4 Nf6", "an Indian Defense"),
    ("d4 d5", "the Closed Game (Queen's Pawn)"),
    ("c4", "the English Opening"),
    ("Nf3", "the Réti Opening"),
    ("e4", "the King's Pawn Game"),
    ("d4", "the Queen's Pawn Game"),
]
RULES = {
    "castl": "Castling moves your king two squares toward a rook and puts that rook next to it. You can't castle if the king or that rook has moved, if squares between them are occupied, or if the king is in check or would cross or land on an attacked square.",
    "en passant": "En passant: if an enemy pawn advances two squares and lands beside your pawn, you may capture it as if it had moved one square. You must do it on the very next move or lose the chance.",
    "promot": "A pawn reaching the far rank must promote, almost always to a queen. Drag the pawn to the last rank and pick the new piece.",
    "stalemate": "Stalemate is a draw: the side to move has no legal move but is not in check.",
    "repetition": "Threefold repetition and the 50-move rule (no capture or pawn move) both end the game in a draw.",
    "draw": "Draws happen by stalemate, threefold repetition, the 50-move rule, or insufficient material to checkmate.",
    "check": "A king in check must escape: move the king, block the attack, or capture the attacker.",
}


# ------------------------------------------------------------------ small helpers
def eval_phrase(cp_mover: float) -> str:
    if cp_mover >= 600:
        return "you are winning"
    if cp_mover >= 250:
        return "you are clearly better"
    if cp_mover >= 80:
        return "you are slightly better"
    if cp_mover > -80:
        return "the position is roughly equal"
    if cp_mover > -250:
        return "you are slightly worse"
    if cp_mover > -600:
        return "you are clearly worse"
    return "you are losing"


def fmt_score(cp: float, mate: int | None = None) -> str:
    if mate:
        return f"mate in {abs(mate)}"
    return f"{cp / 100:+.1f}"


def _join(parts: list[str]) -> str:
    if len(parts) == 1:
        return parts[0]
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def _hanging(board: chess.Board, color: bool) -> set[int]:
    """Own pieces that are attacked and either undefended or attacked by a cheaper piece."""
    result = set()
    for sq, piece in board.piece_map().items():
        if piece.color != color or piece.piece_type == chess.KING:
            continue
        attackers = board.attackers(not color, sq)
        if not attackers:
            continue
        cheapest = min(PIECE_VALUES[board.piece_at(a).piece_type] for a in attackers)
        if not board.attackers(color, sq) or cheapest < PIECE_VALUES[piece.piece_type]:
            result.add(sq)
    return result


def _is_passed(board: chess.Board, sq: int, color: bool) -> bool:
    file, rank = chess.square_file(sq), chess.square_rank(sq)
    step = 1 if color == chess.WHITE else -1
    for f in (file - 1, file, file + 1):
        if not 0 <= f <= 7:
            continue
        r = rank + step
        while 0 <= r <= 7:
            p = board.piece_at(chess.square(f, r))
            if p and p.piece_type == chess.PAWN and p.color != color:
                return False
            r += step
    return True


def describe_move(board: chess.Board, move: chess.Move) -> list[str]:
    """Plain-English reasons why `move` is good, derived from the position itself."""
    color, opp = board.turn, not board.turn
    piece = board.piece_at(move.from_square)
    name = PIECE_NAMES[piece.piece_type]
    to_name = chess.square_name(move.to_square)
    captured = board.piece_at(move.to_square)
    is_ep = board.is_en_passant(move)
    hanging_before = _hanging(board, color)
    reasons: list[str] = []
    fullmove = board.fullmove_number
    back_rank = 0 if color == chess.WHITE else 7
    from_rank = chess.square_rank(move.from_square)
    file_has_pawn = any(
        board.piece_at(chess.square(chess.square_file(move.to_square), r)) is not None
        and board.piece_at(chess.square(chess.square_file(move.to_square), r)).piece_type == chess.PAWN
        for r in range(8)
    )

    board.push(move)
    try:
        mate, check = board.is_checkmate(), board.is_check()
        hanging_after = _hanging(board, color)
        safe_after = not board.attackers(opp, move.to_square)
        targets = []
        for sq in board.attacks(move.to_square):
            target = board.piece_at(sq)
            if target and target.color == opp and target.piece_type != chess.KING:
                undefended = not board.attackers(opp, sq)
                if undefended or PIECE_VALUES[target.piece_type] > PIECE_VALUES[piece.piece_type]:
                    targets.append((PIECE_VALUES[target.piece_type], PIECE_NAMES[target.piece_type], chess.square_name(sq)))
        passed = piece.piece_type == chess.PAWN and _is_passed(board, move.to_square, color)
        rescued = [
            f"{PIECE_NAMES[board.piece_at(sq).piece_type]} on {chess.square_name(sq)}"
            for sq in (hanging_before - {move.from_square}) - hanging_after
            if board.piece_at(sq) is not None
        ]
    finally:
        board.pop()

    if mate:
        reasons.append("delivers checkmate")
    if board.is_castling(move):
        reasons.append("castles, tucking your king away and bringing a rook into play")
    if move.promotion:
        reasons.append(f"promotes the pawn to a {PIECE_NAMES[move.promotion]}")
    if captured or is_ep:
        victim = "pawn" if is_ep else PIECE_NAMES[captured.piece_type]
        tail = f"and your {name} can't be recaptured" if safe_after else "and starts an exchange that favours you"
        reasons.append(f"captures the {victim} on {to_name}, {tail}")
    if check and not mate:
        reasons.append("gives check, forcing your opponent's reply")
    if move.from_square in hanging_before and move.to_square not in hanging_after and not captured:
        reasons.append(f"rescues your {name}, which was under threat")
    if rescued and not mate:
        reasons.append(f"protects your {rescued[0]}, which was in danger")
    if len(targets) >= 2 and not mate:
        targets.sort(reverse=True)
        reasons.append(
            f"attacks the {targets[0][1]} on {targets[0][2]} and the {targets[1][1]} on {targets[1][2]} at once"
        )
    elif len(targets) == 1 and not mate and not captured:
        reasons.append(f"attacks the {targets[0][1]} on {targets[0][2]}")
    if piece.piece_type in (chess.KNIGHT, chess.BISHOP) and from_rank == back_rank and fullmove <= 15:
        reasons.append(f"develops your {name} to an active square")
    elif piece.piece_type == chess.PAWN and move.to_square in CENTER_SQUARES:
        reasons.append("claims space in the center")
    elif piece.piece_type in (chess.KNIGHT, chess.BISHOP, chess.QUEEN) and move.to_square in CENTER_SQUARES:
        reasons.append(f"centralizes your {name}, where it controls more squares")
    to_rank = chess.square_rank(move.to_square)
    if passed and ((color == chess.WHITE and to_rank >= 4) or (color == chess.BLACK and to_rank <= 3)):
        reasons.append("pushes a passed pawn closer to promotion")
    if piece.piece_type == chess.ROOK and not file_has_pawn and not captured:
        reasons.append("places the rook on an open file")
    return reasons[:3]


# ------------------------------------------------------------------ hints
def build_hint(board: chess.Board) -> dict:
    analysis = analyse(board, depth=settings.HINT_DEPTH, top_n=3)
    if not analysis.best_uci:
        raise ValueError("There are no legal moves in this position.")
    color = board.turn
    move = chess.Move.from_uci(analysis.best_uci)
    san = board.san(move)
    piece = board.piece_at(move.from_square)
    piece_name = PIECE_NAMES[piece.piece_type]
    from_sq, to_sq = chess.square_name(move.from_square), chess.square_name(move.to_square)

    reasons = describe_move(board, move)
    reason_text = _join(reasons) if reasons else f"improves the placement of your {piece_name}"
    mover_cp = to_mover(analysis.cp, color)
    mate_for_mover = None
    if analysis.mate:
        mate_for_mover = analysis.mate if color == chess.WHITE else -analysis.mate

    text = f"Try **{san}**: move the {piece_name} from {from_sq} to {to_sq}. It {reason_text}."
    if mate_for_mover and mate_for_mover > 0:
        text += f" The engine sees a forced checkmate in {mate_for_mover}."
    elif mate_for_mover and mate_for_mover < 0:
        text += f" You are facing mate in {abs(mate_for_mover)}, and this is the toughest defence."
    else:
        text += f" After it, {eval_phrase(mover_cp)} ({fmt_score(mover_cp)})."

    alternatives = []
    for line in analysis.top[1:]:
        alt_move = chess.Move.from_uci(line["uci"])
        alternatives.append({
            "san": board.san(alt_move),
            "uci": line["uci"],
            "cp": int(to_mover(line["cp"], color)),
        })
    if alternatives:
        text += " Other decent options: " + ", ".join(
            f"**{a['san']}** ({fmt_score(a['cp'])})" for a in alternatives
        ) + "."

    return {
        "from": from_sq,
        "to": to_sq,
        "uci": analysis.best_uci,
        "san": san,
        "piece": piece_name,
        "explanation": text,
        "evaluation": {
            "cp": analysis.cp,
            "mover_cp": int(mover_cp),
            "mate": analysis.mate,
            "win_prob_white": round(win_probability(analysis.cp), 2),
        },
        "alternatives": alternatives,
    }


# ------------------------------------------------------------------ coach comments
def coach_comment(key: str, san: str, best_san: str, loss: float, mate_note: str = "") -> str | None:
    label = CLASSES[key]["label"]
    if key == "brilliant":
        return f"**{label} move, {san}!** You gave up material, and the engine confirms the idea works."
    if key == "great":
        return f"**{label} move, {san}.** It was the only move that kept your advantage; most alternatives were far worse."
    if key in ("mistake", "blunder", "inaccuracy"):
        gave = f"about {loss:.0f}% of your winning chances"
        tail = f" The engine preferred **{best_san}**." if best_san else ""
        return f"**{label}: {san}** cost {gave}.{tail}{mate_note}"
    return None


# ------------------------------------------------------------------ chat
def game_context(game: GameState) -> str:
    moves = list(game.moves.order_by("ply"))
    parts = []
    for m in moves:
        prefix = f"{(m.ply + 1) // 2}. " if m.mover == "w" else ""
        tag = ""
        if not m.is_ai and m.classification:
            tag = f" [{m.classification}" + (f"; best was {m.best_san}" if m.best_san and m.best_san != m.san else "") + "]"
        parts.append(f"{prefix}{m.san}{tag}")
    cfg = DIFFICULTIES.get(game.difficulty, DIFFICULTIES["medium"])
    side = "White" if game.player_color == "w" else "Black"
    score = fmt_score(game.eval_cp, game.eval_mate)
    return (
        f"The student plays {side} against Stockfish ({cfg['label']}, skill {cfg['skill']}, depth {cfg['depth']}).\n"
        f"Game status: {game.status}{' (' + game.result + ')' if game.result else ''}.\n"
        f"Current FEN: {game.fen}\n"
        f"Engine evaluation (White's perspective): {score}.\n"
        f"Moves so far: {' '.join(parts) if parts else '(none yet)'}"
    )


def _opening_name(game: GameState) -> str | None:
    sans = [m.san.rstrip("+#") for m in game.moves.order_by("ply")[:10]]
    for sequence, name in sorted(OPENINGS, key=lambda item: -len(item[0].split())):
        wanted = sequence.split()
        if sans[: len(wanted)] == wanted:
            return name
    return None


def _phase(board: chess.Board) -> str:
    material = sum(
        PIECE_VALUES[p.piece_type] for p in board.piece_map().values() if p.piece_type not in (chess.PAWN, chess.KING)
    )
    if board.fullmove_number <= 10 and material >= 40:
        return "opening"
    return "endgame" if material <= 16 else "middlegame"


PLANS = {
    "opening": "Opening plan: fight for the center with pawns, develop knights and bishops before moving a piece twice, castle early, and connect your rooks. Avoid early queen adventures.",
    "middlegame": "Middlegame plan: improve your worst-placed piece, put rooks on open files, look for targets such as weak or undefended pieces, and check every opponent threat before each move.",
    "endgame": "Endgame plan: activate your king, create a passed pawn, keep rooks active (behind passed pawns), and calculate pawn races concretely.",
}


def _explain_last(game: GameState) -> str:
    human = [m for m in game.moves.order_by("-ply") if not m.is_ai and m.classification]
    if not human:
        return "You haven't made a move yet. Play one and I'll tell you how it rated."
    m = human[0]
    meta = CLASSES[m.classification]
    text = f"Your last move **{m.san}** was rated **{meta['label']}**. {meta['description']}"
    if m.classification in ("inaccuracy", "mistake", "blunder"):
        text += f" It lowered your winning chances by about {m.loss:.0f}%."
        if m.best_san:
            text += f" The engine's choice was **{m.best_san}**."
    return text


def _summary(game: GameState) -> str:
    review = build_review(game)
    if not review["moves_analysed"]:
        return "No moves to review yet."
    c = review["counts"]
    text = f"{review['summary']} (Brilliant {c['brilliant']}, Great {c['great']}, Best {c['best']}, Good {c['good']}, Inaccuracies {c['inaccuracy']}, Mistakes {c['mistake']}, Blunders {c['blunder']}.)"
    if review["key_moments"]:
        worst = review["key_moments"][0]
        text += f"\nBiggest swing: move {worst['move_number']}, **{worst['san']}** ({worst['classification']})."
        if worst["best_san"]:
            text += f" Better was **{worst['best_san']}**."
    return text


def _rule_based_reply(game: GameState, message: str) -> tuple[str, dict | None]:
    text = message.lower()
    board = chess.Board(game.fen)
    human_color = chess.WHITE if game.player_color == "w" else chess.BLACK

    if re.search(r"last move|previous move|that move|why (was|is|did)|blunder|mistake|what went wrong|inaccura", text):
        return _explain_last(game), None
    if re.search(r"\bhint\b|best move|what (should|do|can) i (play|do|move)|suggest|next move|help me (move|find)|assist", text):
        if game.status != "active":
            return "The game is over, so there's no move to suggest. Start a new game when you're ready.", None
        if board.turn != human_color:
            return "It's the engine's turn. Ask me again once it has moved.", None
        hint = build_hint(board)
        return hint["explanation"], hint
    if re.search(r"eval|who.?s winning|winning|advantage|score|ahead|behind|am i (ok|better|worse)", text):
        mover_cp = to_mover(game.eval_cp, human_color)
        return f"The engine evaluation is **{fmt_score(game.eval_cp, game.eval_mate)}** (White's perspective); from your side, {eval_phrase(mover_cp)}.", None
    if re.search(r"accuracy|how am i doing|review|summary|performance|stats|how did i", text):
        return _summary(game), None
    if re.search(r"opening|what.?s this line|name this", text):
        name = _opening_name(game)
        return (f"This looks like **{name}**." if name else "I can't match a named opening yet. Play a few more moves and ask again."), None
    if re.search(r"engine|computer|opponent|stockfish|bot|ai played", text):
        last = [m for m in game.moves.order_by("-ply") if m.is_ai]
        cfg = DIFFICULTIES.get(game.difficulty, DIFFICULTIES["medium"])
        base = f"You're playing Stockfish on **{cfg['label']}** (skill {cfg['skill']}, depth {cfg['depth']}, roughly {cfg['elo']} Elo)."
        return (base + (f" Its last move was **{last[0].san}**." if last else "")), None
    for key, answer in RULES.items():
        if key in text:
            return answer, None
    if re.search(r"plan|strategy|tip|advice|what now|idea", text):
        phase = _phase(board)
        return PLANS[phase], None
    return (
        "I can explain your last move, suggest the best move (or press **Need Assistance**), "
        "tell you who is winning, name the opening, summarize your accuracy, or explain chess rules. What would you like?"
    ), None


def _llm_reply(game: GameState, message: str) -> str | None:
    """Gemini answers free-form questions, grounded in the engine-verified game record."""
    if not settings.GEMINI_API_KEY:
        return None
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.GEMINI_API_KEY)

        # Gemini roles are "user" and "model"; turns must alternate and start with the user.
        history = list(game.chat.order_by("-id")[:12])[::-1]
        turns: list[tuple[str, str]] = []
        for item in history:
            turns.append(("user" if item.role == "user" else "model", item.content))
        turns.append(("user", message))
        merged: list[tuple[str, str]] = []
        for role, content in turns:
            if merged and merged[-1][0] == role:
                merged[-1] = (role, merged[-1][1] + "\n" + content)
            else:
                merged.append((role, content))
        while merged and merged[0][0] != "user":
            merged.pop(0)
        contents = [types.Content(role=role, parts=[types.Part(text=content)]) for role, content in merged]

        system = (
            "You are a warm, concise chess teacher inside a chess app. Answer in at most 120 words, in plain "
            "language, using **bold** for moves. Use ONLY the engine-verified facts in the game record below for "
            "evaluations and move quality; if you are unsure about a tactic, say so instead of inventing lines.\n\n"
            + game_context(game)
        )
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system,
                max_output_tokens=600,
                temperature=0.6,
            ),
        )
        text = (response.text or "").strip()
        return text or None
    except Exception:  # missing key, quota, network or model-name problems fall back to the built-in teacher
        return None


def chat_reply(game: GameState, message: str) -> tuple[str, dict | None]:
    """Return (reply text, optional hint payload). Hints always come from Stockfish."""
    text, hint = _rule_based_reply(game, message)
    if hint is not None:
        return text, hint
    if not re.search(r"\bhint\b|best move", message.lower()):
        llm = _llm_reply(game, message)
        if llm:
            return llm, None
    return text, hint
