from django import forms

from .models import StudentInterest


class StudentInterestForm(forms.ModelForm):
    class Meta:
        model = StudentInterest
        fields = ['interest_category', 'preference', 'notes']
        widgets = {
            'preference': forms.NumberInput(attrs={'min': 1, 'max': 5}),
            'notes': forms.TextInput(attrs={'placeholder': 'Optional focus areas (e.g. REST APIs, ML)'}),
        }
