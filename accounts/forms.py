from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User

from academics.models import Subject
from parents.models import GuardianStudent
from students.models import Student

from .models import FacultyProfile
from .permissions import ALL_ROLE_GROUPS, GROUP_FACULTY


class StyledAuthenticationForm(AuthenticationForm):
    username = forms.CharField(
        widget=forms.TextInput(attrs={
            'placeholder': 'Username or register ID',
            'autocomplete': 'username',
            'autocorrect': 'off',
            'autocapitalize': 'none',
            'spellcheck': 'false',
        })
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'placeholder': 'Enter password',
            'autocomplete': 'current-password',
        })
    )


class InitialAdminSetupForm(forms.Form):
    username = forms.CharField(max_length=150)
    full_name = forms.CharField(max_length=150)
    email = forms.EmailField()
    department = forms.CharField(max_length=50, required=False, initial='Administration')
    password = forms.CharField(widget=forms.PasswordInput(), min_length=8)
    confirm_password = forms.CharField(widget=forms.PasswordInput(), min_length=8)

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('password') != cleaned.get('confirm_password'):
            self.add_error('confirm_password', 'Passwords do not match.')
        return cleaned


class StudentSelfRegisterForm(forms.Form):
    register_number = forms.CharField(
        max_length=20,
        label='Register Number',
        widget=forms.TextInput(attrs={'placeholder': 'e.g. 22CS101'}),
    )
    full_name = forms.CharField(max_length=100, label='Full Name')
    email = forms.EmailField(label='Email Address')
    department = forms.CharField(max_length=50, widget=forms.TextInput(attrs={'placeholder': 'e.g. CSE'}))
    year = forms.IntegerField(min_value=1, max_value=5, initial=3)
    semester = forms.IntegerField(min_value=1, max_value=10, initial=5)
    section = forms.CharField(max_length=10, initial='A')
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'autocomplete': 'username', 'autocapitalize': 'none'}),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
        min_length=8,
    )
    confirm_password = forms.CharField(
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
        min_length=8,
    )

    def clean_username(self):
        u = self.cleaned_data['username'].strip()
        if User.objects.filter(username__iexact=u).exists():
            raise forms.ValidationError('This username is already taken.')
        return u

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('password') != cleaned.get('confirm_password'):
            self.add_error('confirm_password', 'Passwords do not match.')
        reg = (cleaned.get('register_number') or '').strip()
        email = (cleaned.get('email') or '').strip()
        if reg:
            existing_reg = Student.objects.filter(register_number__iexact=reg).first()
            if existing_reg and existing_reg.user_id is not None:
                self.add_error('register_number', 'An account is already registered for this register number.')
        if email:
            existing_email = Student.objects.filter(email__iexact=email).first()
            if existing_email and existing_email.user_id is not None:
                self.add_error('email', 'An account is already linked to this email.')
            if User.objects.filter(email__iexact=email).exists():
                self.add_error('email', 'This email address is already registered.')
        return cleaned


class ParentSelfRegisterForm(forms.Form):
    full_name = forms.CharField(max_length=120, label='Parent / Guardian Full Name')
    email = forms.EmailField(label='Email Address')
    phone = forms.CharField(max_length=20, label='Phone Number')
    occupation = forms.CharField(max_length=100, required=False)
    student_register_number = forms.CharField(
        max_length=20,
        required=False,
        label='Ward Register Number (Optional)',
        widget=forms.TextInput(attrs={'placeholder': 'e.g. 22CS101'}),
        help_text='You can also link children later inside the Parent Portal.',
    )
    relationship = forms.ChoiceField(choices=GuardianStudent.RELATIONSHIP_CHOICES, initial='Father')
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'autocomplete': 'username', 'autocapitalize': 'none'}),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
        min_length=8,
    )
    confirm_password = forms.CharField(
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
        min_length=8,
    )

    def clean_username(self):
        u = self.cleaned_data['username'].strip()
        if User.objects.filter(username__iexact=u).exists():
            raise forms.ValidationError('This username is already taken.')
        return u

    def clean_email(self):
        em = self.cleaned_data['email'].strip()
        if User.objects.filter(email__iexact=em).exists():
            raise forms.ValidationError('This email address is already registered.')
        return em

    def clean_student_register_number(self):
        reg = (self.cleaned_data.get('student_register_number') or '').strip()
        if reg and not Student.objects.filter(register_number__iexact=reg).exists():
            raise forms.ValidationError('No student record matched that register number.')
        return reg

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('password') != cleaned.get('confirm_password'):
            self.add_error('confirm_password', 'Passwords do not match.')
        return cleaned


class FacultyCreateForm(forms.Form):
    ROLE_CHOICES = [(g, g) for g in ALL_ROLE_GROUPS]

    username = forms.CharField(max_length=150)
    first_name = forms.CharField(max_length=100, label='First Name')
    last_name = forms.CharField(max_length=100, required=False, label='Last Name')
    email = forms.EmailField()
    password = forms.CharField(widget=forms.PasswordInput(), min_length=8)
    role_group = forms.ChoiceField(choices=ROLE_CHOICES, required=False, initial=GROUP_FACULTY, label='Primary Role Group')
    employee_id = forms.CharField(max_length=30, required=False)
    department = forms.CharField(max_length=50, required=False, help_text='Optional department scope')
    designation = forms.CharField(max_length=80, required=False, initial='Assistant Professor')
    phone = forms.CharField(max_length=20, required=False)
    is_placement_coordinator = forms.BooleanField(required=False, label='Also grant Placement Officer portal access')
    linked_student = forms.ModelChoiceField(
        queryset=Student.objects.filter(user__isnull=True).order_by('register_number'),
        required=False,
        label='Link Student Record (for Student role)',
    )
    assigned_subjects = forms.ModelMultipleChoiceField(
        queryset=Subject.objects.all().order_by('department', 'subject_code'),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text='Optional: restrict faculty workflow to specific subjects.',
    )

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError('This username is already taken.')
        return username

    def clean_employee_id(self):
        emp_id = (self.cleaned_data.get('employee_id') or '').strip()
        if emp_id and FacultyProfile.objects.filter(employee_id=emp_id).exists():
            raise forms.ValidationError('This employee ID is already assigned.')
        return emp_id or None

    def clean(self):
        cleaned = super().clean()
        if not cleaned.get('role_group'):
            legacy_role = (self.data.get('role') or '').strip().upper()
            if legacy_role == FacultyProfile.ROLE_ADMIN:
                cleaned['role_group'] = ALL_ROLE_GROUPS[0]
            else:
                cleaned['role_group'] = GROUP_FACULTY
        return cleaned


class FacultyEditForm(forms.ModelForm):
    first_name = forms.CharField(max_length=100)
    last_name = forms.CharField(max_length=100, required=False)
    email = forms.EmailField()
    is_active = forms.BooleanField(required=False, label='Account Active')
    is_placement_coordinator = forms.BooleanField(required=False, label='Placement Officer Portal Access')
    new_password = forms.CharField(
        widget=forms.PasswordInput(),
        required=False,
        min_length=8,
        help_text='Leave blank to keep existing password.',
    )

    class Meta:
        model = FacultyProfile
        fields = ['role', 'employee_id', 'department', 'designation', 'phone', 'assigned_subjects']
        widgets = {
            'assigned_subjects': forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.user_id:
            self.fields['first_name'].initial = self.instance.user.first_name
            self.fields['last_name'].initial = self.instance.user.last_name
            self.fields['email'].initial = self.instance.user.email
            self.fields['is_active'].initial = self.instance.user.is_active
            fm = getattr(self.instance.user, 'faculty_member', None)
            if fm:
                self.fields['is_placement_coordinator'].initial = fm.is_placement_coordinator

    def clean_employee_id(self):
        emp_id = (self.cleaned_data.get('employee_id') or '').strip()
        if emp_id and FacultyProfile.objects.filter(employee_id=emp_id).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError('This employee ID is already assigned.')
        return emp_id or None


class MyProfileForm(forms.Form):
    first_name = forms.CharField(max_length=100)
    last_name = forms.CharField(max_length=100, required=False)
    email = forms.EmailField()
    phone = forms.CharField(max_length=20, required=False)
    department = forms.CharField(max_length=50, required=False)
    designation = forms.CharField(max_length=80, required=False)


class StaffSelfRegisterForm(forms.Form):
    ROLE_FACULTY = 'Faculty'
    ROLE_PLACEMENT = 'Placement Officer'
    ROLE_CHOICES = [
        (ROLE_FACULTY, 'Faculty / Mentor'),
        (ROLE_PLACEMENT, 'Placement Officer'),
    ]

    role_type = forms.ChoiceField(choices=ROLE_CHOICES, initial=ROLE_FACULTY, label='Account Role')
    full_name = forms.CharField(max_length=120, label='Full Name')
    email = forms.EmailField(label='Email Address')
    department = forms.CharField(
        max_length=50,
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'e.g. CSE (optional)'}),
    )
    designation = forms.CharField(
        max_length=80,
        required=False,
        initial='Assistant Professor',
    )
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'autocomplete': 'username', 'autocapitalize': 'none'}),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
        min_length=8,
    )
    confirm_password = forms.CharField(
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
        min_length=8,
    )

    def clean_username(self):
        u = self.cleaned_data['username'].strip()
        if User.objects.filter(username__iexact=u).exists():
            raise forms.ValidationError('This username is already taken.')
        return u

    def clean_email(self):
        em = self.cleaned_data['email'].strip()
        if User.objects.filter(email__iexact=em).exists():
            raise forms.ValidationError('This email address is already registered.')
        return em

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('password') != cleaned.get('confirm_password'):
            self.add_error('confirm_password', 'Passwords do not match.')
        return cleaned
