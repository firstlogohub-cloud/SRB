from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST
from django_tenants.utils import schema_context

from subscriptions.notification_service import (
    mark_notifications_read,
    unread_notifications_queryset,
    visible_notifications_queryset,
)


def notification_payload(notification, user):
    read_at = None
    for read in notification.reads.all():
        if read.user_id == user.id:
            read_at = read.read_at
            break

    return {
        "id": notification.id,
        "title": notification.display_title(),
        "body": notification.display_body(),
        "type": notification.notification_type,
        "priority": notification.priority,
        "action_url": notification.action_url,
        "created_at": notification.created_at.strftime("%Y-%m-%d %H:%M") if notification.created_at else "",
        "is_read": bool(read_at),
    }


@login_required(login_url="/members/login_user")
def notifications_page(request):
    with schema_context("public"):
        notifications = list(
            visible_notifications_queryset(request)
            .select_related("salon")
            .prefetch_related("reads")
            .order_by("-created_at")[:100]
        )
    return render(request, "notifications/index.html", {"notifications": notifications})


@login_required(login_url="/members/login_user")
def notifications_feed(request):
    with schema_context("public"):
        notifications = list(
            visible_notifications_queryset(request)
            .select_related("salon")
            .prefetch_related("reads")
            .order_by("-created_at")[:10]
        )
        unread_count = unread_notifications_queryset(request).count()
        payload = [notification_payload(notification, request.user) for notification in notifications]
    return JsonResponse({"unread_count": unread_count, "notifications": payload})


@login_required(login_url="/members/login_user")
@require_POST
def notifications_mark_read(request):
    ids = request.POST.getlist("ids[]") or request.POST.getlist("ids")
    notification_ids = None
    if ids:
        notification_ids = []
        for value in ids:
            try:
                notification_ids.append(int(value))
            except (TypeError, ValueError):
                continue
    marked_count = mark_notifications_read(request, notification_ids=notification_ids)
    with schema_context("public"):
        unread_count = unread_notifications_queryset(request).count()
    return JsonResponse({"ok": True, "marked_count": marked_count, "unread_count": unread_count})


@login_required(login_url="/members/login_user")
def notifications_open(request, pk):
    mark_notifications_read(request, notification_ids=[pk])
    with schema_context("public"):
        notification = visible_notifications_queryset(request).filter(pk=pk).first()
    if notification and notification.action_url:
        return redirect(notification.action_url)
    return redirect("notifications_page")
