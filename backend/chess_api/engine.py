# """Stockfish integration (Python-only pipeline: python-chess rules + `stockfish` wrapper).
#
# Two long-lived engine processes are kept:
#   * a *play* engine whose Skill Level / Depth follow the chosen difficulty, and
#   * an *analysis* engine that always runs at full strength for move review and hints.
# All scores returned from this module are from WHITE's perspective.
# """
# import math
# import os
# import threading
# from dataclasses import dataclass, field
#
# import chess
# from django.conf import settings
# from stockfish import Stockfish, StockfishException
#
# MATE_CP = 10_000
#
# # Difficulty -> Stockfish "Skill Level" (0-20) and search depth.
# DIFFICULTIES = {
#     "easy": {"label": "Easy", "skill": 1, "depth": 2, "elo": "~800"},
#     "medium": {"label": "Medium", "skill": 7, "depth": 6, "elo": "~1300"},
#     "hard": {"label": "Hard", "skill": 14, "depth": 10, "elo": "~1900"},
#     "expert": {"label": "Expert", "skill": 20, "depth": 16, "elo": "2500+"},
# }
#
#
# class EngineUnavailable(Exception):
#     """Raised when the Stockfish binary is missing or cannot be started."""
#
#
# @dataclass
# class Analysis:
#     cp: int  # centipawns, White's perspective (mate scores mapped to +/-MATE_CP)
#     mate: int | None  # mate distance, White's perspective (positive: White mates)
#     best_uci: str | None
#     top: list = field(default_factory=list)  # [{"uci", "cp", "mate"}], best first
#
#     @property
#     def win_prob_white(self) -> float:
#         return win_probability(self.cp)
#
#
# def win_probability(cp: float) -> float:
#     """Lichess' centipawn -> win percentage (0-100) for the side the score favours."""
#     cp = max(-1000.0, min(1000.0, float(cp)))
#     return 50.0 + 50.0 * (2.0 / (1.0 + math.exp(-0.00368208 * cp)) - 1.0)
#
#
# def to_mover(value: float, color: bool) -> float:
#     """Convert a White-perspective value (cp) to the given colour's perspective."""
#     return value if color == chess.WHITE else -value
#
#
# def mover_win_prob(cp_white: float, color: bool) -> float:
#     wp_white = win_probability(cp_white)
#     return wp_white if color == chess.WHITE else 100.0 - wp_white
#
#
# def _score_to_cp(centipawn, mate) -> int:
#     if mate is not None:
#         m = int(mate)
#         if m == 0:
#             return 0
#         return int(math.copysign(MATE_CP - abs(m), m))
#     return int(centipawn or 0)
#
#
# class _EngineHandle:
#     """Thread-safe, self-healing wrapper around one Stockfish process."""
#
#     def __init__(self, name: str, depth: int, skill: int = 20):
#         self.name = name
#         self.depth = depth
#         self.skill = skill
#         self._lock = threading.RLock()
#         self._sf: Stockfish | None = None
#
#     def _ensure(self) -> Stockfish:
#         if self._sf is not None:
#             return self._sf
#         path = settings.STOCKFISH_PATH
#         if not os.path.isfile(path):
#             raise EngineUnavailable(
#                 f"Stockfish binary not found at '{path}'. "
#                 "Check STOCKFISH_PATH in config/settings.py (or the STOCKFISH_PATH env var)."
#             )
#         try:
#             self._sf = Stockfish(
#                 path=path,
#                 depth=self.depth,
#                 parameters={
#                     "Threads": settings.STOCKFISH_THREADS,
#                     "Hash": settings.STOCKFISH_HASH_MB,
#                     "Skill Level": self.skill,
#                 },
#                 turn_perspective=False,  # always report scores from White's perspective
#             )
#         except (OSError, StockfishException) as exc:
#             raise EngineUnavailable(f"Could not start Stockfish at '{path}': {exc}") from exc
#         return self._sf
#
#     def run(self, job):
#         with self._lock:
#             last_exc = None
#             for _ in range(2):  # one automatic restart if the process died
#                 try:
#                     return job(self._ensure())
#                 except EngineUnavailable:
#                     raise
#                 except (StockfishException, BrokenPipeError, OSError, ValueError) as exc:
#                     last_exc = exc
#                     self._sf = None
#             raise EngineUnavailable(f"Stockfish stopped responding: {last_exc}")
#
#
# _play = _EngineHandle("play", depth=10)
# _analysis = _EngineHandle("analysis", depth=14)
#
#
# def engine_status() -> dict:
#     path = settings.STOCKFISH_PATH
#     info = {"path": path, "binary_found": os.path.isfile(path), "ok": False, "error": ""}
#     if not info["binary_found"]:
#         info["error"] = "Stockfish binary not found at the configured path."
#         return info
#     try:
#         analyse(chess.Board(), depth=6, top_n=1)
#         info["ok"] = True
#     except EngineUnavailable as exc:
#         info["error"] = str(exc)
#     return info
#
#
# def terminal_cp(board: chess.Board) -> int | None:
#     """Exact score for finished positions (the engine has nothing to search there)."""
#     if board.is_checkmate():
#         return MATE_CP if board.turn == chess.BLACK else -MATE_CP
#     if board.is_stalemate() or board.is_insufficient_material():
#         return 0
#     return None
#
#
# def analyse(board: chess.Board, depth: int | None = None, top_n: int = 2) -> Analysis:
#     """Full-strength analysis of `board`; returns the top `top_n` lines, White's perspective."""
#     terminal = terminal_cp(board)
#     if terminal is not None:
#         return Analysis(cp=terminal, mate=0, best_uci=None, top=[])
#     depth = depth or settings.ANALYSIS_DEPTH
#     fen = board.fen()
#     n = max(1, min(top_n, board.legal_moves.count()))
#
#     def job(sf: Stockfish):
#         sf.set_skill_level(20)
#         sf.set_depth(depth)
#         sf.set_fen_position(fen)
#         return sf.get_top_moves(n)
#
#     raw = _analysis.run(job)
#     top = [
#         {
#             "uci": line["Move"],
#             "cp": _score_to_cp(line.get("Centipawn"), line.get("Mate")),
#             "mate": line.get("Mate"),
#         }
#         for line in raw
#     ]
#     if not top:
#         return Analysis(cp=0, mate=None, best_uci=None, top=[])
#     lead = top[0]
#     return Analysis(cp=lead["cp"], mate=lead["mate"], best_uci=lead["uci"], top=top)
#
#
# def choose_ai_move(board: chess.Board, difficulty: str) -> chess.Move:
#     """Pick the engine's reply for the chosen difficulty (Skill Level + Depth)."""
#     cfg = DIFFICULTIES.get(difficulty, DIFFICULTIES["medium"])
#     fen = board.fen()
#
#     def job(sf: Stockfish):
#         sf.set_skill_level(cfg["skill"])
#         sf.set_depth(cfg["depth"])
#         sf.set_fen_position(fen)
#         return sf.get_best_move()
#
#     uci = _play.run(job)
#     if uci:
#         try:
#             move = chess.Move.from_uci(uci)
#             if move in board.legal_moves:
#                 return move
#         except ValueError:
#             pass
#     return next(iter(board.legal_moves))  # defensive fallback; should never happen

"""Stockfish integration (Python-only pipeline: python-chess rules + `stockfish` wrapper).

A single long-lived Stockfish process serves both jobs, so memory stays low on small hosts:
  * playing the engine's reply, with Skill Level / Depth following the chosen difficulty, and
  * full-strength analysis for move review and hints.
Every call sets its own skill level, depth and position before searching, so sharing is safe.
All scores returned from this module are from WHITE's perspective.
"""
import math
import os
import threading
from dataclasses import dataclass, field

import chess
from django.conf import settings
from stockfish import Stockfish, StockfishException

MATE_CP = 10_000

# Difficulty -> Stockfish "Skill Level" (0-20) and search depth.
DIFFICULTIES = {
    "easy": {"label": "Easy", "skill": 1, "depth": 2, "elo": "~800"},
    "medium": {"label": "Medium", "skill": 7, "depth": 6, "elo": "~1300"},
    "hard": {"label": "Hard", "skill": 14, "depth": 10, "elo": "~1900"},
    "expert": {"label": "Expert", "skill": 20, "depth": 16, "elo": "2500+"},
}


class EngineUnavailable(Exception):
    """Raised when the Stockfish binary is missing or cannot be started."""


@dataclass
class Analysis:
    cp: int  # centipawns, White's perspective (mate scores mapped to +/-MATE_CP)
    mate: int | None  # mate distance, White's perspective (positive: White mates)
    best_uci: str | None
    top: list = field(default_factory=list)  # [{"uci", "cp", "mate"}], best first

    @property
    def win_prob_white(self) -> float:
        return win_probability(self.cp)


def win_probability(cp: float) -> float:
    """Lichess' centipawn -> win percentage (0-100) for the side the score favours."""
    cp = max(-1000.0, min(1000.0, float(cp)))
    return 50.0 + 50.0 * (2.0 / (1.0 + math.exp(-0.00368208 * cp)) - 1.0)


def to_mover(value: float, color: bool) -> float:
    """Convert a White-perspective value (cp) to the given colour's perspective."""
    return value if color == chess.WHITE else -value


def mover_win_prob(cp_white: float, color: bool) -> float:
    wp_white = win_probability(cp_white)
    return wp_white if color == chess.WHITE else 100.0 - wp_white


def _score_to_cp(centipawn, mate) -> int:
    if mate is not None:
        m = int(mate)
        if m == 0:
            return 0
        return int(math.copysign(MATE_CP - abs(m), m))
    return int(centipawn or 0)


class _EngineHandle:
    """Thread-safe, self-healing wrapper around one Stockfish process."""

    def __init__(self, name: str, depth: int, skill: int = 20):
        self.name = name
        self.depth = depth
        self.skill = skill
        self._lock = threading.RLock()
        self._sf: Stockfish | None = None

    def _ensure(self) -> Stockfish:
        if self._sf is not None:
            return self._sf
        path = settings.STOCKFISH_PATH
        if not os.path.isfile(path):
            raise EngineUnavailable(
                f"Stockfish binary not found at '{path}'. "
                "Check STOCKFISH_PATH in config/settings.py (or the STOCKFISH_PATH env var)."
            )
        try:
            self._sf = Stockfish(
                path=path,
                depth=self.depth,
                parameters={
                    "Threads": settings.STOCKFISH_THREADS,
                    "Hash": settings.STOCKFISH_HASH_MB,
                    "Skill Level": self.skill,
                },
                turn_perspective=False,  # always report scores from White's perspective
            )
        except (OSError, StockfishException) as exc:
            raise EngineUnavailable(f"Could not start Stockfish at '{path}': {exc}") from exc
        return self._sf

    def run(self, job):
        with self._lock:
            last_exc = None
            for _ in range(2):  # one automatic restart if the process died
                try:
                    return job(self._ensure())
                except EngineUnavailable:
                    raise
                except (StockfishException, BrokenPipeError, OSError, ValueError) as exc:
                    last_exc = exc
                    self._sf = None
            raise EngineUnavailable(f"Stockfish stopped responding: {last_exc}")


# One shared process: two Stockfish instances do not fit comfortably in 512 MB.
_play = _EngineHandle("engine", depth=10)
_analysis = _play


def engine_status() -> dict:
    path = settings.STOCKFISH_PATH
    info = {"path": path, "binary_found": os.path.isfile(path), "ok": False, "error": ""}
    if not info["binary_found"]:
        info["error"] = "Stockfish binary not found at the configured path."
        return info
    try:
        analyse(chess.Board(), depth=6, top_n=1)
        info["ok"] = True
    except EngineUnavailable as exc:
        info["error"] = str(exc)
    return info


def terminal_cp(board: chess.Board) -> int | None:
    """Exact score for finished positions (the engine has nothing to search there)."""
    if board.is_checkmate():
        return MATE_CP if board.turn == chess.BLACK else -MATE_CP
    if board.is_stalemate() or board.is_insufficient_material():
        return 0
    return None


def analyse(board: chess.Board, depth: int | None = None, top_n: int = 2) -> Analysis:
    """Full-strength analysis of `board`; returns the top `top_n` lines, White's perspective."""
    terminal = terminal_cp(board)
    if terminal is not None:
        return Analysis(cp=terminal, mate=0, best_uci=None, top=[])
    depth = depth or settings.ANALYSIS_DEPTH
    fen = board.fen()
    n = max(1, min(top_n, board.legal_moves.count()))

    def job(sf: Stockfish):
        sf.set_skill_level(20)
        sf.set_depth(depth)
        sf.set_fen_position(fen)
        return sf.get_top_moves(n)

    raw = _analysis.run(job)
    top = [
        {
            "uci": line["Move"],
            "cp": _score_to_cp(line.get("Centipawn"), line.get("Mate")),
            "mate": line.get("Mate"),
        }
        for line in raw
    ]
    if not top:
        return Analysis(cp=0, mate=None, best_uci=None, top=[])
    lead = top[0]
    return Analysis(cp=lead["cp"], mate=lead["mate"], best_uci=lead["uci"], top=top)


def choose_ai_move(board: chess.Board, difficulty: str) -> chess.Move:
    """Pick the engine's reply for the chosen difficulty (Skill Level + Depth)."""
    cfg = DIFFICULTIES.get(difficulty, DIFFICULTIES["medium"])
    fen = board.fen()

    def job(sf: Stockfish):
        sf.set_skill_level(cfg["skill"])
        sf.set_depth(cfg["depth"])
        sf.set_fen_position(fen)
        return sf.get_best_move()

    uci = _play.run(job)
    if uci:
        try:
            move = chess.Move.from_uci(uci)
            if move in board.legal_moves:
                return move
        except ValueError:
            pass
    return next(iter(board.legal_moves))  # defensive fallback; should never happen