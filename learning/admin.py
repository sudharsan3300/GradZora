from django.contrib import admin

from .models import LearningResource, LearningRoadmap, RoadmapGoal, StudentProgress


class RoadmapGoalInline(admin.TabularInline):
    model = RoadmapGoal
    extra = 1


@admin.register(LearningRoadmap)
class LearningRoadmapAdmin(admin.ModelAdmin):
    list_display = ('title', 'student', 'target_career', 'is_active', 'created_date')
    list_filter = ('is_active', 'target_career')
    inlines = [RoadmapGoalInline]


@admin.register(LearningResource)
class LearningResourceAdmin(admin.ModelAdmin):
    list_display = ('title', 'skill', 'resource_type', 'difficulty', 'estimated_hours')
    list_filter = ('resource_type', 'difficulty', 'skill')


@admin.register(StudentProgress)
class StudentProgressAdmin(admin.ModelAdmin):
    list_display = ('student', 'resource', 'progress_percentage', 'completion_date')
