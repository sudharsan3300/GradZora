from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.permissions import get_accessible_alerts

from .models import Notification, NotificationPreference


@login_required
def notification_center(request):
    filter_status = request.GET.get('status', 'all').strip()
    filter_type = request.GET.get('type', '').strip()

    qs = Notification.objects.filter(recipient=request.user)
    if filter_status == 'unread':
        qs = qs.filter(read_status=False)
    elif filter_status == 'read':
        qs = qs.filter(read_status=True)
    if filter_type:
        qs = qs.filter(notification_type=filter_type)

    pref_map = {
        p.notification_type: p.enabled
        for p in NotificationPreference.objects.filter(user=request.user)
    }
    preferences = [
        {
            'type': key,
            'label': label,
            'enabled': pref_map.get(key, True),
        }
        for key, label in Notification.NOTIFICATION_TYPES
    ]

    active_alerts = list(get_accessible_alerts(request.user).filter(is_resolved=False)[:25])

    return render(
        request,
        'notifications/center.html',
        {
            'notifications_list': qs[:60],
            'unread_count': Notification.objects.filter(recipient=request.user, read_status=False).count(),
            'filter_status': filter_status,
            'filter_type': filter_type,
            'notification_types': Notification.NOTIFICATION_TYPES,
            'preferences': preferences,
            'active_alerts': active_alerts,
        },
    )


@login_required
@require_POST
def mark_read(request, notification_id):
    notif = get_object_or_404(Notification, id=notification_id, recipient=request.user)
    notif.read_status = True
    notif.save(update_fields=['read_status'])
    if notif.link_url and request.POST.get('follow') == '1':
        return redirect(notif.link_url)
    return redirect(request.POST.get('next') or 'notifications:center')


@login_required
@require_POST
def mark_all_read(request):
    Notification.objects.filter(recipient=request.user, read_status=False).update(read_status=True)
    messages.success(request, 'All notifications marked as read.')
    return redirect('notifications:center')


@login_required
@require_POST
def update_preferences(request):
    for key, _ in Notification.NOTIFICATION_TYPES:
        enabled = request.POST.get(f'pref_{key}') == 'on'
        NotificationPreference.objects.update_or_create(
            user=request.user,
            notification_type=key,
            defaults={'enabled': enabled},
        )
    messages.success(request, 'Notification preferences updated.')
    return redirect('notifications:center')
