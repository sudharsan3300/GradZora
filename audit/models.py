from django.contrib.auth.models import User
from django.db import models


class AuditLog(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='audit_logs',
    )
    action = models.CharField(max_length=80)
    affected_record = models.CharField(max_length=200)
    model_name = models.CharField(max_length=80, blank=True, default='')
    object_id = models.CharField(max_length=64, blank=True, default='')
    details = models.TextField(blank=True, default='')
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['action', '-timestamp']),
            models.Index(fields=['model_name', '-timestamp']),
        ]

    def __str__(self):
        actor = self.user.username if self.user else 'System'
        return f"{self.timestamp:%Y-%m-%d %H:%M} | {actor} | {self.action} | {self.affected_record}"
