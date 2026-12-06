from notifications.models import Notification

from .permissions import (
    get_accessible_alerts,
    get_or_create_profile,
    get_student_for_user,
    get_user_roles,
    is_admin_user,
    is_faculty_user,
    is_parent_user,
    is_placement_officer,
    is_student_user,
)


def global_ui_context(request):
    if not hasattr(request, 'user') or not request.user.is_authenticated:
        return {
            'user_profile': None,
            'user_roles': [],
            'primary_role_label': 'Guest',
            'is_admin_role': False,
            'is_faculty_role': False,
            'is_student_role': False,
            'is_parent_role': False,
            'is_placement_role': False,
            'current_student': None,
            'unread_alerts_count': 0,
            'total_active_alerts_count': 0,
            'recent_alerts': [],
            'unread_notifications_count': 0,
            'total_unread_badge': 0,
            'recent_notifications': [],
            'pending_activities_count': 0,
        }

    user = request.user
    is_admin = is_admin_user(user)
    is_faculty = is_faculty_user(user)
    is_student = is_student_user(user)
    is_parent = is_parent_user(user)
    is_placement = is_placement_officer(user)
    roles = get_user_roles(user)

    if is_admin:
        role_label = 'Administrator'
    elif is_faculty and is_placement:
        role_label = 'Faculty & Placement'
    elif is_faculty:
        role_label = 'Faculty'
    elif is_placement:
        role_label = 'Placement Officer'
    elif is_student:
        role_label = 'Student'
    elif is_parent:
        role_label = 'Parent / Guardian'
    else:
        role_label = 'Member'

    profile = get_or_create_profile(user) if (is_admin or is_faculty) else None
    alerts_qs = get_accessible_alerts(user).filter(is_resolved=False)
    unread_alerts = alerts_qs.filter(is_read=False).count()
    recent_alerts = list(alerts_qs[:5])

    notif_qs = Notification.objects.filter(recipient=user)
    unread_notifs = notif_qs.filter(read_status=False).count()
    recent_notifs = list(notif_qs[:6])

    pending_act_count = 0
    if is_admin or is_faculty:
        from activities.models import StudentActivity
        from accounts.permissions import get_accessible_students
        pending_act_count = StudentActivity.objects.filter(
            status=StudentActivity.STATUS_PENDING,
            student__in=get_accessible_students(user),
        ).count()

    return {
        'user_profile': profile,
        'user_roles': roles,
        'primary_role_label': role_label,
        'is_admin_role': is_admin,
        'is_faculty_role': is_faculty,
        'is_student_role': is_student,
        'is_parent_role': is_parent,
        'is_placement_role': is_placement,
        'current_student': get_student_for_user(user) if is_student else None,
        'unread_alerts_count': unread_alerts,
        'total_active_alerts_count': alerts_qs.count(),
        'recent_alerts': recent_alerts,
        'unread_notifications_count': unread_notifs,
        'total_unread_badge': unread_notifs + unread_alerts,
        'recent_notifications': recent_notifs,
        'pending_activities_count': pending_act_count,
    }
