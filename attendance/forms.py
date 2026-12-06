from django import forms
from .models import AttendanceRecord


class AttendanceRecordForm(forms.ModelForm):
    class Meta:
        model = AttendanceRecord
        fields = ['student', 'subject', 'date', 'status', 'remarks']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
            'remarks': forms.TextInput(attrs={'placeholder': 'Optional note'}),
        }

    def clean(self):
        data = super().clean()
        student, subject = data.get('student'), data.get('subject')
        if student and subject and (student.department, student.year, student.semester) != (
            subject.department,
            subject.year,
            subject.semester,
        ):
            self.add_error(
                'subject',
                'Choose a subject matching the student department, year and semester.',
            )
        return data
