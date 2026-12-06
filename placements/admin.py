from django.contrib import admin

from .models import (
    Application,
    Company,
    Internship,
    Interview,
    JobOpportunity,
    Offer,
    OpportunitySkill,
)


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ('name', 'industry', 'location', 'website')
    search_fields = ('name', 'industry', 'location')


@admin.register(Internship)
class InternshipAdmin(admin.ModelAdmin):
    list_display = ('role', 'company', 'duration', 'stipend', 'deadline', 'is_active')
    list_filter = ('is_active', 'company')


@admin.register(JobOpportunity)
class JobOpportunityAdmin(admin.ModelAdmin):
    list_display = ('job_role', 'company', 'package', 'deadline', 'is_active')
    list_filter = ('is_active', 'company')


@admin.register(OpportunitySkill)
class OpportunitySkillAdmin(admin.ModelAdmin):
    list_display = ('skill', 'importance', 'internship', 'job_opportunity')


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ('student', 'opportunity_title', 'status', 'updated_at')
    list_filter = ('status',)


@admin.register(Interview)
class InterviewAdmin(admin.ModelAdmin):
    list_display = ('application', 'round', 'date', 'result')
    list_filter = ('result',)


@admin.register(Offer)
class OfferAdmin(admin.ModelAdmin):
    list_display = ('student', 'company', 'offer_type', 'role_title', 'status', 'offer_date')
    list_filter = ('offer_type', 'status')
