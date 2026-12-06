from django import forms

from skills.models import Skill

from .models import Achievement, Certificate, Project


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ['title', 'description', 'technologies', 'skills', 'repository_url', 'live_url']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'skills': forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['skills'].queryset = Skill.objects.all().order_by('category', 'name')


class CertificateForm(forms.ModelForm):
    class Meta:
        model = Certificate
        fields = ['certificate_name', 'issuer', 'issue_date', 'credential_id', 'file', 'skills']
        widgets = {
            'issue_date': forms.DateInput(attrs={'type': 'date'}),
            'skills': forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['skills'].queryset = Skill.objects.all().order_by('category', 'name')


class AchievementForm(forms.ModelForm):
    class Meta:
        model = Achievement
        fields = ['title', 'achievement_type', 'date', 'description']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 2}),
        }
