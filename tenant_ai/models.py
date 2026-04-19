import uuid
from django.db import models
from django.conf import settings

# from main.models import Branch
from django.apps import apps



class ChatSession(models.Model):
    """
    One logical conversation about analytics/questions.
    Lives in tenant schema.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Optional scoping
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="ai_chat_sessions",
    )
    branch = models.ForeignKey(
        "main.Branch",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="ai_chat_sessions",
    )

    title = models.CharField(max_length=255, blank=True, null=True)

    def __str__(self):
        return self.title or f"Chat {self.id}"


class ChatMessage(models.Model):
    ROLE_USER = "user"
    ROLE_ASSISTANT = "assistant"
    ROLE_SYSTEM = "system"

    ROLE_CHOICES = [
        (ROLE_USER, "User"),
        (ROLE_ASSISTANT, "Assistant"),
        (ROLE_SYSTEM, "System"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(
        ChatSession,
        on_delete=models.CASCADE,
        related_name="messages",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    content = models.TextField()

    # For debugging / replay
    raw_query_plan = models.JSONField(null=True, blank=True)
    raw_results = models.JSONField(null=True, blank=True)

    def __str__(self):
        return f"{self.role}: {self.content[:50]}"
