from django import forms

from .models import Skill, SkillAssessment, StudentSkill


class SkillDeclareForm(forms.ModelForm):
    class Meta:
        model = StudentSkill
        fields = ['skill', 'proficiency_level', 'evidence_note']
        widgets = {
            'evidence_note': forms.TextInput(attrs={'placeholder': 'Optional: project or coursework context'}),
        }


class SkillAssessmentForm(forms.ModelForm):
    class Meta:
        model = SkillAssessment
        fields = ['student', 'skill', 'score', 'remarks']
        widgets = {
            'score': forms.NumberInput(attrs={'min': 0, 'max': 100, 'step': '0.5'}),
            'remarks': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Practical evaluation remarks...'}),
        }


class SkillCatalogForm(forms.ModelForm):
    class Meta:
        model = Skill
        fields = ['name', 'category', 'description']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 2}),
        }
