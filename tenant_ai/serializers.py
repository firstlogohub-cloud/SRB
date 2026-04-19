from rest_framework import serializers
from .models import ChatSession, ChatMessage


class ChatSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatSession
        fields = ["id", "title", "created_at", "updated_at"]


class ChatMessageSerializer(serializers.ModelSerializer):
    raw_query_plan = serializers.JSONField(required=False, validators=[])
    raw_results = serializers.JSONField(required=False, validators=[])

    class Meta:
        model = ChatMessage
        fields = [
            "id",
            "session",
            "role",
            "content",
            "raw_query_plan",
            "raw_results",
            "created_at",
        ]
        read_only_fields = ["id", "role", "created_at"]
