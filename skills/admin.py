from django.contrib import admin

from .models import Skill, SkillAssessment, StudentSkill


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ('name', 'category')
    list_filter = ('category',)
    search_fields = ('name', 'description')


@admin.register(StudentSkill)
class StudentSkillAdmin(admin.ModelAdmin):
    list_display = ('student', 'skill', 'proficiency_level', 'source_type', 'verified', 'updated_at')
    list_filter = ('source_type', 'verified', 'proficiency_level')
    search_fields = ('student__name', 'student__register_number', 'skill__name')


@admin.register(SkillAssessment)
class SkillAssessmentAdmin(admin.ModelAdmin):
    list_display = ('student', 'skill', 'score', 'proficiency_level', 'evaluator', 'date')
    list_filter = ('proficiency_level', 'date')
    search_fields = ('student__name', 'student__register_number', 'skill__name')
