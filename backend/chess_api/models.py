import uuid

import chess
from django.db import models


class GameState(models.Model):
    """One match between a human (tracked by Django session) and Stockfish."""

    STATUS_CHOICES = [
        ("active", "Active"),
        ("checkmate", "Checkmate"),
        ("stalemate", "Stalemate"),
        ("draw", "Draw"),
        ("resigned", "Resigned"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session_key = models.CharField(max_length=64, blank=True, db_index=True)
    fen = models.CharField(max_length=100, default=chess.STARTING_FEN)
    player_color = models.CharField(max_length=1, choices=[("w", "White"), ("b", "Black")], default="w")
    difficulty = models.CharField(max_length=10, default="medium")
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="active")
    result = models.CharField(max_length=7, blank=True)  # "1-0", "0-1", "1/2-1/2"
    status_reason = models.CharField(max_length=80, blank=True)
    eval_cp = models.IntegerField(default=0)  # centipawns, White's perspective
    eval_mate = models.IntegerField(null=True, blank=True)  # mate distance, White's perspective
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Game {str(self.id)[:8]} ({self.difficulty}, {self.status})"


class MoveHistory(models.Model):
    """Every half-move, with engine telemetry used by the review engine."""

    game = models.ForeignKey(GameState, on_delete=models.CASCADE, related_name="moves")
    ply = models.PositiveIntegerField()
    mover = models.CharField(max_length=1)  # "w" or "b"
    is_ai = models.BooleanField(default=False)
    san = models.CharField(max_length=16)
    uci = models.CharField(max_length=8)
    fen_before = models.CharField(max_length=100)
    fen_after = models.CharField(max_length=100)
    eval_before_cp = models.IntegerField(default=0)  # White's perspective
    eval_after_cp = models.IntegerField(default=0)  # White's perspective
    win_prob_before = models.FloatField(default=50.0)  # mover's perspective, 0-100
    win_prob_after = models.FloatField(default=50.0)  # mover's perspective, 0-100
    loss = models.FloatField(default=0.0)  # win-probability points lost by the mover
    classification = models.CharField(max_length=12, blank=True)  # blank for engine moves
    best_uci = models.CharField(max_length=8, blank=True)
    best_san = models.CharField(max_length=16, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["ply"]
        unique_together = [("game", "ply")]

    def __str__(self):
        return f"{self.game_id} #{self.ply} {self.san} [{self.classification or 'engine'}]"


class MoveVector(models.Model):
    """Lightweight vector store: one embedding per human move, searched with cosine
    similarity (see analysis.search_similar) to surface recurring mistake patterns."""

    move = models.OneToOneField(MoveHistory, on_delete=models.CASCADE, related_name="vector")
    game = models.ForeignKey(GameState, on_delete=models.CASCADE, related_name="vectors")
    session_key = models.CharField(max_length=64, blank=True, db_index=True)
    embedding = models.JSONField(default=list)  # list[float], L2-normalised
    classification = models.CharField(max_length=12, blank=True)
    is_error = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Vector for move {self.move_id}"


class ChatMessage(models.Model):
    """Persistent AI-teacher conversation; gives the chatbot the whole game's context."""

    ROLE_CHOICES = [("user", "User"), ("assistant", "Assistant")]

    game = models.ForeignKey(GameState, on_delete=models.CASCADE, related_name="chat")
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    kind = models.CharField(max_length=10, default="chat")  # chat | hint | coach
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.role}: {self.content[:40]}"
