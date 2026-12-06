from .models import Notification, NotificationPreference


def is_notification_enabled(user, notification_type):
    if not user or not user.is_authenticated:
        return False
    pref = NotificationPreference.objects.filter(
        user=user,
        notification_type=notification_type,
    ).first()
    return True if pref is None else pref.enabled


def notify_user(recipient, title, message, notification_type=Notification.TYPE_SYSTEM, link_url=''):
    if not recipient:
        return None
    pref = NotificationPreference.objects.filter(
        user=recipient,
        notification_type=notification_type,
    ).first()
    if pref is not None and not pref.enabled:
        return None
    return Notification.objects.create(
        recipient=recipient,
        title=title[:160],
        message=message,
        notification_type=notification_type,
        link_url=link_url[:255],
    )


def notify_student_and_guardians(student, title, message, notification_type=Notification.TYPE_ACADEMIC, link_url=''):
    sent = []
    if getattr(student, 'user_id', None):
        n = notify_user(student.user, title, message, notification_type, link_url)
        if n:
            sent.append(n)
    for link in student.guardian_links.filter(verified=True).select_related('parent__user'):
        n = notify_user(link.parent.user, f"[{student.name}] {title}", message, notification_type, link_url)
        if n:
            sent.append(n)
    return sent
