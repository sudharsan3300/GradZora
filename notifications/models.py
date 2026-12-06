from django.contrib.auth.models import User
from django.db import models


class Notification(models.Model):
    TYPE_ACADEMIC = 'Academic'
    TYPE_ATTENDANCE = 'Attendance'
    TYPE_ACTIVITY = 'Activity'
    TYPE_CAREER = 'Career'
    TYPE_PLACEMENT = 'Placement'
    TYPE_GUARDIAN = 'Guardian'
    TYPE_SYSTEM = 'System'

    NOTIFICATION_TYPES = [
        (TYPE_ACADEMIC, 'Academic & Risk'),
        (TYPE_ATTENDANCE, 'Attendance Alert'),
        (TYPE_ACTIVITY, 'Activity Verification'),
        (TYPE_CAREER, 'Career & Learning'),
        (TYPE_PLACEMENT, 'Placements & Internships'),
        (TYPE_GUARDIAN, 'Guardian Link'),
        (TYPE_SYSTEM, 'System'),
    ]

    recipient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='notifications',
    )
    title = models.CharField(max_length=160)
    message = models.TextField()
    notification_type = models.CharField(
        max_length=30,
        choices=NOTIFICATION_TYPES,
        default=TYPE_SYSTEM,
    )
    link_url = models.CharField(max_length=255, blank=True, default='')
    created_date = models.DateTimeField(auto_now_add=True)
    read_status = models.BooleanField(default=False)

    class Meta:
        ordering = ['read_status', '-created_date']
        indexes = [
            models.Index(fields=['recipient', 'read_status']),
            models.Index(fields=['notification_type', '-created_date']),
        ]

    def __str__(self):
        return f"[{self.notification_type}] {self.recipient.username}: {self.title}"


class NotificationPreference(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='notification_preferences',
    )
    notification_type = models.CharField(
        max_length=30,
        choices=Notification.NOTIFICATION_TYPES,
    )
    enabled = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'notification_type'],
                name='unique_user_notification_pref',
            )
        ]

    def __str__(self):
        state = 'On' if self.enabled else 'Off'
        return f"{self.user.username} - {self.notification_type}: {state}"
