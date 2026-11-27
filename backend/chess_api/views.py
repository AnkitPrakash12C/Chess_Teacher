"""REST API: state, move, ai-move, new-game (the Checkora layer) plus review and AI-teacher endpoints."""
import uuid

import chess
from django.db import IntegrityError, transaction
from rest_framework import status as http
from rest_framework.response import Response
from rest_framework.views import APIView

from . import teacher
from .analysis import build_review, classify_move, embed_move, store_vector
from .engine import DIFFICULTIES, EngineUnavailable, analyse, choose_ai_move, engine_status, win_probability
from .models import ChatMessage, GameState, MoveHistory


# ------------------------------------------------------------------ helpers
def err(message: str, code: int = http.HTTP_400_BAD_REQUEST, **extra) -> Response:
    return Response({"error": message, **extra}, status=code)


def session_key(request) -> str:
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key


def resolve_game(request, data=None) -> GameState | None:
    data = data or {}
    candidate = data.get("game_id") or request.query_params.get("game_id") or request.session.get("game_id")
    if not candidate:
        return None
    try:
        return GameState.objects.filter(pk=uuid.UUID(str(candidate))).first()
    except ValueError:
        return None


def load_board(game: GameState) -> chess.Board:
    """Rebuild the board from the move list so repetition and 50-move rules keep working."""
    board = chess.Board()
    for uci in game.moves.values_list("uci", flat=True):
        board.push_uci(uci)
    return board


def human_color(game: GameState) -> bool:
    return chess.WHITE if game.player_color == "w" else chess.BLACK


def apply_outcome(game: GameState, board: chess.Board) -> None:
    if board.is_checkmate():
        game.status, game.result, game.status_reason = "checkmate", ("1-0" if board.turn == chess.BLACK else "0-1"), "Checkmate"
    elif board.is_stalemate():
        game.status, game.result, game.status_reason = "stalemate", "1/2-1/2", "Stalemate"
    elif board.is_insufficient_material():
        game.status, game.result, game.status_reason = "draw", "1/2-1/2", "Insufficient material"
    elif board.is_repetition(3):
        game.status, game.result, game.status_reason = "draw", "1/2-1/2", "Threefold repetition"
    elif board.halfmove_clock >= 100:
        game.status, game.result, game.status_reason = "draw", "1/2-1/2", "Fifty-move rule"


def status_text(game: GameState, board: chess.Board) -> str:
    player_won = (game.result == "1-0" and game.player_color == "w") or (game.result == "0-1" and game.player_color == "b")
    if game.status == "active":
        base = "Your move" if board.turn == human_color(game) else "Stockfish is thinking"
        return base + (" (you are in check)" if board.is_check() and board.turn == human_color(game) else "")
    if game.status == "checkmate":
        return "Checkmate. You win!" if player_won else "Checkmate. Stockfish wins."
    if game.status == "resigned":
        return "You resigned."
    if game.status == "stalemate":
        return "Stalemate. The game is drawn."
    return f"Draw by {game.status_reason.lower()}." if game.status_reason else "The game is drawn."


def serialize_chat(msg: ChatMessage) -> dict:
    return {"id": msg.id, "role": msg.role, "kind": msg.kind, "content": msg.content,
            "created_at": msg.created_at.isoformat()}


def serialize_game(game: GameState) -> dict:
    board = load_board(game)
    rows = list(game.moves.order_by("ply"))
    last = rows[-1] if rows else None
    return {
        "game_id": str(game.id),
        "fen": game.fen,
        "turn": "w" if board.turn == chess.WHITE else "b",
        "player_color": game.player_color,
        "difficulty": game.difficulty,
        "difficulty_label": DIFFICULTIES.get(game.difficulty, DIFFICULTIES["medium"])["label"],
        "status": game.status,
        "result": game.result,
        "status_text": status_text(game, board),
        "in_check": board.is_check(),
        "last_move": {"from": last.uci[:2], "to": last.uci[2:4]} if last else None,
        "moves": [
            {
                "ply": m.ply, "mover": m.mover, "is_ai": m.is_ai, "san": m.san, "uci": m.uci,
                "classification": m.classification, "loss": round(m.loss, 1), "best_san": m.best_san,
                "eval_cp": m.eval_after_cp, "win_prob_white": round(win_probability(m.eval_after_cp), 2),
            }
            for m in rows
        ],
        "evaluation": {
            "cp": game.eval_cp,
            "mate": game.eval_mate,
            "win_prob_white": round(win_probability(game.eval_cp), 2),
        },
        "pgn": chess.Board().variation_san([chess.Move.from_uci(m.uci) for m in rows]) if rows else "",
    }


def parse_move(board: chess.Board, data) -> chess.Move:
    uci = (data.get("uci") or "").strip().lower()
    if not uci:
        origin, target = data.get("from"), data.get("to")
        if not origin or not target:
            raise ValueError("Provide either 'uci' or both 'from' and 'to'.")
        uci = f"{origin}{target}{(data.get('promotion') or '').lower()}"
    try:
        move = chess.Move.from_uci(uci)
    except ValueError as exc:
        raise ValueError(f"'{uci}' is not a valid move.") from exc
    if move in board.legal_moves:
        return move
    if len(uci) == 4:  # pawn reached the last rank without a promotion piece: auto-queen
        queen = chess.Move.from_uci(uci + "q")
        if queen in board.legal_moves:
            return queen
    raise ValueError(f"Illegal move: {uci}.")


class EngineAPIView(APIView):
    """Turns engine start-up problems into a clear 503 instead of a stack trace."""

    def handle_exception(self, exc):
        if isinstance(exc, EngineUnavailable):
            return Response({"error": str(exc), "code": "engine_unavailable"}, status=http.HTTP_503_SERVICE_UNAVAILABLE)
        return super().handle_exception(exc)


def create_game(request, difficulty: str, color: str) -> tuple[GameState, list[ChatMessage]]:
    import random

    difficulty = difficulty if difficulty in DIFFICULTIES else "medium"
    color = (color or "white").lower()
    if color in ("random", "r"):
        color = random.choice(["white", "black"])
    player_color = "b" if color in ("black", "b") else "w"
    game = GameState.objects.create(session_key=session_key(request), difficulty=difficulty, player_color=player_color)
    request.session["game_id"] = str(game.id)
    cfg = DIFFICULTIES[difficulty]
    welcome = ChatMessage.objects.create(
        game=game, role="assistant", kind="coach",
        content=(
            f"Welcome! You're {'White' if player_color == 'w' else 'Black'} against Stockfish on **{cfg['label']}**. "
            "I'll comment on standout moves and mistakes as we go. Ask me anything, or press **Need Assistance** for the best move."
        ),
    )
    return game, [welcome]


# ------------------------------------------------------------------ Checkora API layer
class StateView(EngineAPIView):
    """GET /api/state/ : current game for this session (creates one if none exists)."""

    def get(self, request):
        game = resolve_game(request)
        chat = []
        if game is None:
            game, chat = create_game(request, "medium", "white")
        else:
            request.session["game_id"] = str(game.id)
        return Response({"state": serialize_game(game), "chat": [serialize_chat(m) for m in chat]})


class NewGameView(EngineAPIView):
    """POST /api/new-game/ {difficulty, color} : start a fresh game."""

    def post(self, request):
        game, chat = create_game(request, request.data.get("difficulty", "medium"), request.data.get("color", "white"))
        return Response({"state": serialize_game(game), "chat": [serialize_chat(m) for m in chat]},
                        status=http.HTTP_201_CREATED)


class MoveView(EngineAPIView):
    """POST /api/move/ {from, to, promotion?} or {uci} : validate, play and classify the human move."""

    def post(self, request):
        game = resolve_game(request, request.data)
        if game is None:
            return err("No game found. Start one with POST /api/new-game/.", http.HTTP_404_NOT_FOUND)
        if game.status != "active":
            return err("This game is already over.", http.HTTP_409_CONFLICT)
        board = load_board(game)
        if board.turn != human_color(game):
            return err("It is not your turn.", http.HTTP_409_CONFLICT)
        try:
            move = parse_move(board, request.data)
        except ValueError as exc:
            return err(str(exc))

        board_before = board.copy(stack=False)
        san, fen_before, ply = board.san(move), board.fen(), len(board.move_stack) + 1
        before = analyse(board_before, top_n=2)  # engine view of the position you faced
        board.push(move)
        played_best = before.best_uci == move.uci()
        after = before if played_best else analyse(board, top_n=1)
        verdict = classify_move(board_before, move, before, after)
        eval_after = before.cp if played_best else after.cp

        try:
            with transaction.atomic():
                row = MoveHistory.objects.create(
                    game=game, ply=ply, mover=game.player_color, is_ai=False, san=san, uci=move.uci(),
                    fen_before=fen_before, fen_after=board.fen(),
                    eval_before_cp=before.cp, eval_after_cp=eval_after,
                    win_prob_before=verdict["win_prob_before"], win_prob_after=verdict["win_prob_after"],
                    loss=verdict["loss"], classification=verdict["key"],
                    best_uci=verdict["best_uci"], best_san=verdict["best_san"],
                )
                store_vector(
                    row,
                    embed_move(board_before, move, ply, verdict["win_prob_before"], verdict["win_prob_after"], verdict["loss"]),
                    game.session_key,
                )
                game.fen = board.fen()
                game.eval_cp, game.eval_mate = eval_after, (after.mate if not played_best else before.mate)
                apply_outcome(game, board)
                game.save()
                chat = []
                comment = teacher.coach_comment(verdict["key"], san, verdict["best_san"], verdict["loss"])
                if comment:
                    chat.append(ChatMessage.objects.create(game=game, role="assistant", kind="coach", content=comment))
        except IntegrityError:
            return err("That move was already recorded. Refresh the game state.", http.HTTP_409_CONFLICT)

        return Response({
            "state": serialize_game(game),
            "move": {
                "san": san, "uci": move.uci(),
                "from": chess.square_name(move.from_square), "to": chess.square_name(move.to_square),
                "classification": verdict["meta"], "loss": verdict["loss"],
                "best_san": verdict["best_san"], "best_uci": verdict["best_uci"],
                "win_prob_before": verdict["win_prob_before"], "win_prob_after": verdict["win_prob_after"],
            },
            "chat": [serialize_chat(m) for m in chat],
        })


class AIMoveView(EngineAPIView):
    """POST /api/ai-move/ : Stockfish replies using the game's difficulty (Skill Level + Depth)."""

    def post(self, request):
        game = resolve_game(request, request.data)
        if game is None:
            return err("No game found. Start one with POST /api/new-game/.", http.HTTP_404_NOT_FOUND)
        if game.status != "active":
            return err("This game is already over.", http.HTTP_409_CONFLICT)
        board = load_board(game)
        if board.turn == human_color(game):
            return err("It is your turn, not the engine's.", http.HTTP_409_CONFLICT)

        move = choose_ai_move(board, game.difficulty)
        san, fen_before, ply = board.san(move), board.fen(), len(board.move_stack) + 1
        eval_before = game.eval_cp
        board.push(move)
        after = analyse(board, top_n=1)

        try:
            with transaction.atomic():
                MoveHistory.objects.create(
                    game=game, ply=ply, mover="b" if game.player_color == "w" else "w", is_ai=True,
                    san=san, uci=move.uci(), fen_before=fen_before, fen_after=board.fen(),
                    eval_before_cp=eval_before, eval_after_cp=after.cp,
                )
                game.fen = board.fen()
                game.eval_cp, game.eval_mate = after.cp, after.mate
                apply_outcome(game, board)
                game.save()
        except IntegrityError:
            return err("The engine already moved. Refresh the game state.", http.HTTP_409_CONFLICT)

        return Response({
            "state": serialize_game(game),
            "ai_move": {"san": san, "uci": move.uci(),
                        "from": chess.square_name(move.from_square), "to": chess.square_name(move.to_square)},
        })


class ResignView(EngineAPIView):
    """POST /api/resign/ : concede the game."""

    def post(self, request):
        game = resolve_game(request, request.data)
        if game is None:
            return err("No game found.", http.HTTP_404_NOT_FOUND)
        if game.status == "active":
            game.status, game.status_reason = "resigned", "Resignation"
            game.result = "0-1" if game.player_color == "w" else "1-0"
            game.save()
        return Response({"state": serialize_game(game)})


# ------------------------------------------------------------------ review + AI teacher
class ReviewView(EngineAPIView):
    """GET /api/review/ : accuracy, move-quality counts, key moments and recurring-pattern matches."""

    def get(self, request):
        game = resolve_game(request)
        if game is None:
            return err("No game found.", http.HTTP_404_NOT_FOUND)
        return Response(build_review(game))


class HintView(EngineAPIView):
    """POST /api/assistant/hint/ : best move + plain-English reason + squares to highlight."""

    def _hint(self, request):
        game = resolve_game(request, request.data if request.method == "POST" else None)
        if game is None:
            return err("No game found.", http.HTTP_404_NOT_FOUND)
        if game.status != "active":
            return err("The game is over, so there is no move to suggest.", http.HTTP_409_CONFLICT)
        board = load_board(game)
        if board.turn != human_color(game):
            return err("Wait for the engine to move, then ask again.", http.HTTP_409_CONFLICT)
        hint = teacher.build_hint(board)
        asked = ChatMessage.objects.create(game=game, role="user", kind="hint", content="Need assistance: what should I play?")
        answer = ChatMessage.objects.create(game=game, role="assistant", kind="hint", content=hint["explanation"])
        return Response({**hint, "game_id": str(game.id), "chat": [serialize_chat(asked), serialize_chat(answer)]})

    def post(self, request):
        return self._hint(request)

    def get(self, request):
        return self._hint(request)


class ChatView(EngineAPIView):
    """GET/POST /api/assistant/chat/ : persistent teacher conversation tied to the game."""

    def get(self, request):
        game = resolve_game(request)
        if game is None:
            return err("No game found.", http.HTTP_404_NOT_FOUND)
        return Response({"messages": [serialize_chat(m) for m in game.chat.all()]})

    def post(self, request):
        game = resolve_game(request, request.data)
        if game is None:
            return err("No game found.", http.HTTP_404_NOT_FOUND)
        message = (request.data.get("message") or "").strip()
        if not message:
            return err("Please type a message.")
        if len(message) > 1000:
            return err("Messages are limited to 1000 characters.")
        reply, hint = teacher.chat_reply(game, message)
        user_msg = ChatMessage.objects.create(game=game, role="user", kind="chat", content=message)
        bot_msg = ChatMessage.objects.create(game=game, role="assistant", kind="hint" if hint else "chat", content=reply)
        return Response({"messages": [serialize_chat(user_msg), serialize_chat(bot_msg)], "hint": hint})


class HealthView(APIView):
    """GET /api/health/ : confirms Django can reach the Stockfish binary."""

    def get(self, request):
        info = engine_status()
        return Response(info, status=http.HTTP_200_OK if info["ok"] else http.HTTP_503_SERVICE_UNAVAILABLE)
