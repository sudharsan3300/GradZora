from django.db.models import Q
from django.shortcuts import render

from accounts.permissions import admin_required

from .models import AuditLog


@admin_required
def audit_log_list(request):
    query = request.GET.get('search', '').strip()
    action_filter = request.GET.get('action', '').strip()

    logs = AuditLog.objects.select_related('user').all()
    if query:
        logs = logs.filter(
            Q(user__username__icontains=query)
            | Q(affected_record__icontains=query)
            | Q(model_name__icontains=query)
            | Q(details__icontains=query)
        )
    if action_filter:
        logs = logs.filter(action=action_filter)

    distinct_actions = AuditLog.objects.values_list('action', flat=True).distinct().order_by('action')

    return render(
        request,
        'audit/log_list.html',
        {
            'logs': logs[:150],
            'query': query,
            'action_filter': action_filter,
            'distinct_actions': distinct_actions,
        },
    )
