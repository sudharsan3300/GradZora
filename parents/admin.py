from django.contrib import admin

from .models import GuardianStudent, ParentProfile


@admin.register(ParentProfile)
class ParentProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone', 'occupation', 'created_at')
    search_fields = ('user__username', 'user__first_name', 'user__email', 'phone')


@admin.register(GuardianStudent)
class GuardianStudentAdmin(admin.ModelAdmin):
    list_display = ('parent', 'student', 'relationship', 'verified', 'verified_at')
    list_filter = ('verified', 'relationship')
    search_fields = ('parent__user__username', 'student__name', 'student__register_number')
