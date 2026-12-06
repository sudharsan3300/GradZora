from .models import AuditLog


def log_audit(user, action, affected_record, model_name='', object_id='', details='', request=None):
    ip = None
    if request is not None:
        forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
        ip = forwarded.split(',')[0].strip() if forwarded else request.META.get('REMOTE_ADDR')
    actor = user if (user and getattr(user, 'is_authenticated', False)) else None
    return AuditLog.objects.create(
        user=actor,
        action=action[:80],
        affected_record=str(affected_record)[:200],
        model_name=model_name[:80],
        object_id=str(object_id)[:64] if object_id is not None else '',
        details=details,
        ip_address=ip,
    )
