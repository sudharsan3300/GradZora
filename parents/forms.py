from django import forms
from django.contrib.auth.models import User

from students.models import Student

from .models import GuardianStudent, ParentProfile


class ParentLinkWardForm(forms.Form):
    register_number = forms.CharField(
        max_length=20,
        label='Student Register Number',
        widget=forms.TextInput(attrs={'placeholder': 'e.g. 22CS001'}),
    )
    relationship = forms.ChoiceField(choices=GuardianStudent.RELATIONSHIP_CHOICES)

    def clean_register_number(self):
        reg = self.cleaned_data['register_number'].strip()
        student = Student.objects.filter(register_number__iexact=reg).first()
        if not student:
            raise forms.ValidationError('No student found with that register number.')
        self.cleaned_data['student_obj'] = student
        return reg


class ParentProfileForm(forms.ModelForm):
    class Meta:
        model = ParentProfile
        fields = ['phone', 'occupation', 'contact_details']
        widgets = {
            'contact_details': forms.Textarea(attrs={'rows': 3}),
        }


class AdminCreateParentAndLinkForm(forms.Form):
    full_name = forms.CharField(max_length=120, label='Parent / Guardian Full Name')
    username = forms.CharField(max_length=150, label='Username')
    email = forms.EmailField(label='Email Address')
    phone = forms.CharField(max_length=20, required=False, label='Phone Number')
    occupation = forms.CharField(max_length=100, required=False, label='Occupation')
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'placeholder': 'Min 8 characters'}),
        min_length=8,
        label='Initial Password',
    )
    student = forms.ModelChoiceField(
        queryset=Student.objects.all().order_by('register_number'),
        label='Select Student Ward',
    )
    relationship = forms.ChoiceField(
        choices=GuardianStudent.RELATIONSHIP_CHOICES,
        initial='Father',
    )
    verify_immediately = forms.BooleanField(
        required=False,
        initial=True,
        label='Mark guardian link as Verified immediately',
    )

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


class AdminLinkExistingParentForm(forms.Form):
    parent = forms.ModelChoiceField(
        queryset=ParentProfile.objects.select_related('user').order_by('user__first_name', 'user__username'),
        label='Existing Parent / Guardian',
    )
    student = forms.ModelChoiceField(
        queryset=Student.objects.all().order_by('register_number'),
        label='Select Student Ward',
    )
    relationship = forms.ChoiceField(
        choices=GuardianStudent.RELATIONSHIP_CHOICES,
        initial='Father',
    )
    verify_immediately = forms.BooleanField(
        required=False,
        initial=True,
        label='Mark guardian link as Verified immediately',
    )
