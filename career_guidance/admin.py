from django.contrib import admin

from .models import (
    Career,
    CareerSkill,
    Course,
    CourseSkill,
    Recommendation,
    RecommendationItem,
    StudentInterest,
)


class CareerSkillInline(admin.TabularInline):
    model = CareerSkill
    extra = 1


@admin.register(Career)
class CareerAdmin(admin.ModelAdmin):
    list_display = ('name', 'domain', 'demand_outlook', 'is_active')
    list_filter = ('domain', 'is_active')
    search_fields = ('name', 'description')
    inlines = [CareerSkillInline]


class CourseSkillInline(admin.TabularInline):
    model = CourseSkill
    extra = 1


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ('name', 'provider', 'duration', 'difficulty_level')
    list_filter = ('provider', 'difficulty_level')
    search_fields = ('name', 'provider', 'description')
    inlines = [CourseSkillInline]


@admin.register(StudentInterest)
class StudentInterestAdmin(admin.ModelAdmin):
    list_display = ('student', 'interest_category', 'preference')
    list_filter = ('interest_category', 'preference')


class RecommendationItemInline(admin.TabularInline):
    model = RecommendationItem
    extra = 0


@admin.register(Recommendation)
class RecommendationAdmin(admin.ModelAdmin):
    list_display = ('student', 'algorithm_version', 'recommendation_date')
    inlines = [RecommendationItemInline]
