from django.urls import path

from . import views

urlpatterns = [
    path("state/", views.StateView.as_view(), name="state"),
    path("move/", views.MoveView.as_view(), name="move"),
    path("ai-move/", views.AIMoveView.as_view(), name="ai-move"),
    path("new-game/", views.NewGameView.as_view(), name="new-game"),
    path("resign/", views.ResignView.as_view(), name="resign"),
    path("review/", views.ReviewView.as_view(), name="review"),
    path("assistant/hint/", views.HintView.as_view(), name="assistant-hint"),
    path("assistant/chat/", views.ChatView.as_view(), name="assistant-chat"),
    path("health/", views.HealthView.as_view(), name="health"),
]
