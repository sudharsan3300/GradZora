from django.contrib import admin

from .models import AIConversation, AIMessage, KnowledgeDocument, MockInterviewSession


@admin.register(KnowledgeDocument)
class KnowledgeDocumentAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'department', 'is_active', 'updated_at')
    list_filter = ('category', 'is_active', 'department')
    search_fields = ('title', 'content', 'tags')


@admin.register(AIConversation)
class AIConversationAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'target_student', 'mode', 'title', 'updated_at')
    list_filter = ('mode',)
    search_fields = ('user__username', 'title')


@admin.register(AIMessage)
class AIMessageAdmin(admin.ModelAdmin):
    list_display = ('id', 'conversation', 'role', 'mode', 'engine_label', 'created_at')
    list_filter = ('role', 'mode')


@admin.register(MockInterviewSession)
class MockInterviewSessionAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'student', 'interview_type', 'target_role', 'score', 'created_at')
    list_filter = ('interview_type',)
