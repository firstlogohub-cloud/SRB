from django.urls import path
from .views import ChatPageView,ChatSessionView, ChatMessageView

app_name = "tenant_ai"

urlpatterns = [
    path("chat/", ChatPageView.as_view(), name="chat-page"),
    path("sessions/", ChatSessionView.as_view(), name="chat-session-create"),
    path("sessions/<uuid:session_id>/messages/", ChatMessageView.as_view(), name="chat-message"),
]
