from django import forms

from .models import RoadmapGoal, StudentProgress


class RoadmapGoalForm(forms.ModelForm):
    class Meta:
        model = RoadmapGoal
        fields = ['goal', 'description', 'skill', 'target_date', 'status']
        widgets = {
            'target_date': forms.DateInput(attrs={'type': 'date'}),
            'description': forms.Textarea(attrs={'rows': 2}),
        }


class StudentProgressForm(forms.ModelForm):
    class Meta:
        model = StudentProgress
        fields = ['progress_percentage', 'notes']
        widgets = {
            'progress_percentage': forms.NumberInput(attrs={'min': 0, 'max': 100}),
            'notes': forms.TextInput(attrs={'placeholder': 'Progress notes...'}),
        }
