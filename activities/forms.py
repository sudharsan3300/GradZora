from django import forms

from skills.models import Skill

from .models import ActivityCategory, ActivityVerification, StudentActivity


class StudentActivityForm(forms.ModelForm):
    evidence_file = forms.FileField(
        required=False,
        help_text='Upload certificate or proof (PDF, PNG, JPG).',
    )
    evidence_caption = forms.CharField(
        max_length=160,
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'e.g. Participation / Winner Certificate'}),
    )

    class Meta:
        model = StudentActivity
        fields = ['title', 'category', 'date', 'organizer', 'level', 'description', 'skills_gained']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 3}),
            'skills_gained': forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['category'].queryset = ActivityCategory.objects.filter(is_active=True).order_by('name')
        self.fields['skills_gained'].queryset = Skill.objects.all().order_by('category', 'name')


class ActivityVerificationForm(forms.ModelForm):
    class Meta:
        model = ActivityVerification
        fields = ['decision', 'feedback']
        widgets = {
            'feedback': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Provide verification notes or reason for rejection...'}),
        }
