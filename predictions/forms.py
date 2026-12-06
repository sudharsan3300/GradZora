from django import forms

from academics.models import Subject
from students.models import Student


class PredictionForm(forms.Form):
    student = forms.ModelChoiceField(
        queryset=Student.objects.none(),
        label='Select Student',
        empty_label='Choose Student',
    )
    subject = forms.ModelChoiceField(
        queryset=Subject.objects.none(),
        label='Select Subject',
        empty_label='Choose Subject',
    )
    internal_override = forms.DecimalField(
        required=False,
        min_value=0,
        max_value=60,
        decimal_places=2,
        label='Estimated Internal Marks (Optional)',
        help_text='Leave blank to automatically use recorded Marks or Assessment scores.',
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['student'].queryset = Student.objects.all().order_by('register_number', 'name')
        self.fields['subject'].queryset = Subject.objects.all().order_by('department', 'subject_code')

    def clean(self):
        cleaned_data = super().clean()
        student = cleaned_data.get('student')
        subject = cleaned_data.get('subject')
        if student and subject:
            if (
                student.department != subject.department
                or student.year != subject.year
                or student.semester != subject.semester
            ):
                raise forms.ValidationError(
                    'Student and subject must belong to the same department, year and semester.'
                )
        return cleaned_data
