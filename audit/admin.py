from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'user', 'action', 'model_name', 'affected_record', 'ip_address')
    list_filter = ('action', 'model_name')
    search_fields = ('user__username', 'action', 'affected_record', 'details')
    readonly_fields = ('timestamp',)
