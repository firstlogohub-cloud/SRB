import json
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from django.shortcuts import get_object_or_404
from django.db import transaction
from django.core.exceptions import ValidationError

from .models import ChatSession, ChatMessage
from .serializers import ChatSessionSerializer, ChatMessageSerializer
from .services.context_builder import build_model_context
from .services.orm_executer import execute_query_plan
from .services import ai_client

from django.views.generic import TemplateView
from django.contrib.auth.mixins import LoginRequiredMixin

from django.views.decorators.csrf import ensure_csrf_cookie
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from datetime import date, datetime
from decimal import Decimal


@method_decorator(ensure_csrf_cookie, name="dispatch")
class ChatPageView(LoginRequiredMixin, TemplateView):
    template_name = "tenant_ai/chat.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        session_id = self.request.GET.get("session")
        if session_id:
            from tenant_ai.models import ChatSession
            session = ChatSession.objects.filter(id=session_id).first()
            if session:
                context["session"] = session
                context["messages"] = session.messages.order_by("created_at")

        return context


class ChatSessionView(APIView):
    # permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        """
        Create a new chat session.
        """
        serializer = ChatSessionSerializer(data=request.data)
        if serializer.is_valid():
            session = serializer.save(user=request.user)
            return Response(ChatSessionSerializer(session).data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

class ChatMessageView(APIView):
    # permission_classes = [permissions.IsAuthenticated]

    @transaction.atomic
    def post(self, request, session_id):
        """
        Send a new user message in a session and get AI reply.
        """
        session = get_object_or_404(ChatSession, id=session_id)

        user_message_text = request.data.get("message")
        if not user_message_text:
            return Response({"detail": "Missing 'message'."}, status=status.HTTP_400_BAD_REQUEST)

        # Save user message
        user_msg = ChatMessage.objects.create(
            session=session,
            role=ChatMessage.ROLE_USER,
            content=user_message_text,
        )

        # Build context and call AI for query plan
        print("BUILDING MODEL CONTEXT")
        model_context = build_model_context()

        print("CALLING AI FOR QUERY PLAN")
        try:
            query_plan = ai_client.call_ai_for_query_plan(
                user_question=user_message_text,
                model_context=model_context,
            )
            print("AI RETURNED QUERY PLAN:", query_plan)
        except Exception as e:
            print("ERROR INSIDE EXCEPT BLOCK:", e)
            return Response(
                {"detail": "Failed to get query plan from AI."},
                status=status.HTTP_502_BAD_GATEWAY,
            )


        # Execute ORM query plan
        try:
            branch_id = request.session.get("branch_id")
            results = execute_query_plan(query_plan, branch_id=branch_id)
            print("\n================ QUERY RESULTS BEFORE INTERPRETATION ================")
            # print(json.dumps(results, indent=2))
            print("=====================================================================\n")


        except ValidationError as e:
            # Save assistant message as error
            assistant_msg = ChatMessage.objects.create(
                session=session,
                role=ChatMessage.ROLE_ASSISTANT,
                content=f"Unable to execute query: {e}",
                raw_query_plan=query_plan,
            )
            return Response(
                {
                    "assistant_message": assistant_msg.content,
                    "error": str(e),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Call AI for final interpretation
        try:
            assistant_text = ai_client.call_ai_for_interpretation(
                user_question=user_message_text,
                model_context=model_context,
                query_plan=query_plan,
                results=results,
            )
        except Exception as e:
            print("INTERPRETATION ERROR:", repr(e))
            return Response(
                {"detail": "Failed to get interpretation from AI."},
                status=status.HTTP_502_BAD_GATEWAY,
            )



        def json_safe(value):
            if isinstance(value, (date, datetime)):
                return value.isoformat()

            if isinstance(value, Decimal):
                return float(value)

            if isinstance(value, dict):
                return {k: json_safe(v) for k, v in value.items()}

            if isinstance(value, list):
                return [json_safe(v) for v in value]

            return value

        # Save assistant message
        print("saaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaving")
        assistant_msg = ChatMessage.objects.create(
            session=session,
            role=ChatMessage.ROLE_ASSISTANT,
            content=assistant_text,
            raw_query_plan=json_safe(query_plan),
            raw_results=json_safe(results),
        )

        return Response(
            {
                "session": str(session.id),
                "user_message": ChatMessageSerializer(user_msg).data,
                "assistant_message": ChatMessageSerializer(assistant_msg).data,
            },
            status=status.HTTP_200_OK,
        )
