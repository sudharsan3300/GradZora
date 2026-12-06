from django import forms

from skills.models import Skill

from .models import Company, Internship, Interview, JobOpportunity, Offer


class CompanyForm(forms.ModelForm):
    class Meta:
        model = Company
        fields = ['name', 'industry', 'location', 'website', 'contact_email', 'description']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 2}),
        }


class InternshipForm(forms.ModelForm):
    skills = forms.ModelMultipleChoiceField(
        queryset=Skill.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label='Required Skills',
    )

    class Meta:
        model = Internship
        fields = ['company', 'role', 'duration', 'stipend', 'min_marks_pct', 'eligibility', 'department_filter', 'deadline', 'description', 'is_active']
        widgets = {
            'deadline': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 3}),
        }


class JobOpportunityForm(forms.ModelForm):
    skills = forms.ModelMultipleChoiceField(
        queryset=Skill.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label='Required Skills',
    )

    class Meta:
        model = JobOpportunity
        fields = ['company', 'job_role', 'package', 'min_marks_pct', 'eligibility', 'department_filter', 'deadline', 'description', 'is_active']
        widgets = {
            'deadline': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 3}),
        }


class InterviewForm(forms.ModelForm):
    class Meta:
        model = Interview
        fields = ['round', 'date', 'mode', 'meeting_link', 'result', 'feedback']
        widgets = {
            'date': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
            'feedback': forms.Textarea(attrs={'rows': 2}),
        }


class OfferForm(forms.ModelForm):
    class Meta:
        model = Offer
        fields = ['offer_type', 'role_title', 'package_details', 'offer_date', 'status']
        widgets = {
            'offer_date': forms.DateInput(attrs={'type': 'date'}),
        }
