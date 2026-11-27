from django.contrib import admin

from .models import ChatMessage, GameState, MoveHistory, MoveVector

admin.site.register(GameState)
admin.site.register(MoveHistory)
admin.site.register(MoveVector)
admin.site.register(ChatMessage)
