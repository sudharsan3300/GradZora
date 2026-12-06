from django.contrib import admin

from .models import Notification, NotificationPreference


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('recipient', 'notification_type', 'title', 'read_status', 'created_date')
    list_filter = ('notification_type', 'read_status')
    search_fields = ('recipient__username', 'title', 'message')


@admin.register(NotificationPreference)
class NotificationPreferenceAdmin(admin.ModelAdmin):
    list_display = ('user', 'notification_type', 'enabled')
    list_filter = ('notification_type', 'enabled')
