from django import forms
from django.contrib.auth.models import User

from academics.models import Subject
from accounts.models import FacultyProfile
from students.models import Student

from .models import FacultyMember, StudentAssignment


class StudentAssignmentForm(forms.ModelForm):
    class Meta:
        model = StudentAssignment
        fields = ['faculty', 'student', 'academic_year', 'notes', 'is_active']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['faculty'].queryset = FacultyMember.objects.select_related('user').order_by('department', 'user__username')
        self.fields['student'].queryset = Student.objects.all().order_by('register_number')


class BulkMenteeAssignmentForm(forms.Form):
    faculty = forms.ModelChoiceField(
        queryset=FacultyMember.objects.select_related('user').order_by('department', 'user__username'),
        label='Select Faculty Mentor',
    )
    students = forms.ModelMultipleChoiceField(
        queryset=Student.objects.all().order_by('register_number'),
        widget=forms.CheckboxSelectMultiple,
        label='Select Student(s) as Mentees',
    )
    academic_year = forms.CharField(max_length=20, initial='2026-2027')
    notes = forms.CharField(max_length=200, required=False)


class CreateFacultyWithMenteesForm(forms.Form):
    full_name = forms.CharField(max_length=120, label='Faculty Full Name')
    username = forms.CharField(max_length=150, label='Username')
    email = forms.EmailField(label='Email Address')
    employee_id = forms.CharField(max_length=30, required=False, label='Employee ID (Optional)')
    department = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'e.g. CSE'}),
    )
    designation = forms.CharField(max_length=80, required=False, initial='Assistant Professor')
    phone = forms.CharField(max_length=20, required=False)
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'placeholder': 'Min 8 characters'}),
        min_length=8,
        label='Initial Password',
    )
    assigned_subjects = forms.ModelMultipleChoiceField(
        queryset=Subject.objects.all().order_by('department', 'subject_code'),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label='Assigned Subjects (Optional)',
    )
    mentees = forms.ModelMultipleChoiceField(
        queryset=Student.objects.all().order_by('register_number'),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label='Assign Students as Mentees',
    )
    academic_year = forms.CharField(max_length=20, initial='2026-2027')
    notes = forms.CharField(max_length=200, required=False, label='Mentoring Notes')

    def clean_username(self):
        u = self.cleaned_data['username'].strip()
        if User.objects.filter(username__iexact=u).exists():
            raise forms.ValidationError('This username is already taken.')
        return u

    def clean_email(self):
        em = self.cleaned_data['email'].strip()
        if User.objects.filter(email__iexact=em).exists():
            raise forms.ValidationError('This email is already registered.')
        return em

    def clean_employee_id(self):
        emp = (self.cleaned_data.get('employee_id') or '').strip()
        if emp and (
            FacultyProfile.objects.filter(employee_id=emp).exists()
            or FacultyMember.objects.filter(employee_id=emp).exists()
        ):
            raise forms.ValidationError('This employee ID is already assigned.')
        return emp or None
