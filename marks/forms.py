
from django import forms

from .models import (
    Marks,
    Assessment,
    AssessmentPattern,
    AssessmentComponent,
    StudentComponentMark,
    COURSE_MARK_LIMITS,
)


# =====================================
# COMMON STUDENT-SUBJECT VALIDATION
# =====================================

def validate_student_subject_match(
    form, student, subject, error_field
):
    if not student or not subject:
        return

    errors = []

    if student.department != subject.department:
        errors.append('Department does not match.')

    if student.year != subject.year:
        errors.append('Year does not match.')

    if student.semester != subject.semester:
        errors.append('Semester does not match.')

    if errors:
        form.add_error(
            error_field,
            'Selected student and subject must belong to the '
            'same department, year and semester. '
            + ' '.join(errors)
        )


# =====================================
# 1. MARKS FORM
# =====================================

class MarksForm(forms.ModelForm):

    class Meta:
        model = Marks
        fields = [
            'student',
            'subject',
            'internal_marks',
            'semester_marks',
        ]

    def clean(self):
        cleaned_data = super().clean()

        student = cleaned_data.get('student')
        subject = cleaned_data.get('subject')
        internal = cleaned_data.get('internal_marks')
        semester = cleaned_data.get('semester_marks')

        validate_student_subject_match(
            self, student, subject, 'subject'
        )

        if not subject:
            return cleaned_data

        limits = COURSE_MARK_LIMITS.get(
            subject.course_type
        )

        if not limits:
            raise forms.ValidationError(
                'Invalid course type selected.'
            )

        if internal is not None:
            if internal < 0:
                self.add_error(
                    'internal_marks',
                    'Internal marks cannot be negative.'
                )
            elif internal > limits['internal']:
                self.add_error(
                    'internal_marks',
                    f"Maximum internal marks for "
                    f"{subject.get_course_type_display()} "
                    f"is {limits['internal']}."
                )

        if semester is not None:
            if semester < 0:
                self.add_error(
                    'semester_marks',
                    'Semester marks cannot be negative.'
                )
            elif semester > limits['semester']:
                self.add_error(
                    'semester_marks',
                    f"Maximum semester marks for "
                    f"{subject.get_course_type_display()} "
                    f"is {limits['semester']}."
                )

        return cleaned_data


# =====================================
# 2. ASSESSMENT FORM
# =====================================

class AssessmentForm(forms.ModelForm):

    class Meta:
        model = Assessment

        fields = [
            'student',
            'subject',
            'assessment_type',
            'assessment_name',
            'marks_obtained',
            'maximum_marks',
            'assessment_date',
        ]

        widgets = {
            'assessment_date': forms.DateInput(
                attrs={'type': 'date'}
            )
        }

    def clean(self):
        cleaned_data = super().clean()

        student = cleaned_data.get('student')
        subject = cleaned_data.get('subject')
        obtained = cleaned_data.get('marks_obtained')
        maximum = cleaned_data.get('maximum_marks')

        validate_student_subject_match(
            self, student, subject, 'subject'
        )

        if maximum is not None and maximum <= 0:
            self.add_error(
                'maximum_marks',
                'Maximum marks must be greater than zero.'
            )

        if obtained is not None and obtained < 0:
            self.add_error(
                'marks_obtained',
                'Obtained marks cannot be negative.'
            )

        if (
            obtained is not None
            and maximum is not None
            and maximum > 0
            and obtained > maximum
        ):
            self.add_error(
                'marks_obtained',
                'Obtained marks cannot exceed maximum marks.'
            )

        return cleaned_data


# =====================================
# 3. ASSESSMENT PATTERN FORM
# =====================================

class AssessmentPatternForm(forms.ModelForm):

    class Meta:
        model = AssessmentPattern

        fields = [
            'subject',
            'pattern_type',
            'internal_max_marks',
            'semester_max_marks',
            'calculation_method',
            'assessment_notes',
        ]

        widgets = {
            'assessment_notes': forms.Textarea(
                attrs={'rows': 4}
            )
        }


# =====================================
# 4. ASSESSMENT COMPONENT FORM
# =====================================

class AssessmentComponentForm(forms.ModelForm):

    class Meta:
        model = AssessmentComponent

        fields = [
            'pattern',
            'component_type',
            'component_name',
            'maximum_marks',
        ]


# =====================================
# 5. STUDENT COMPONENT MARK FORM
# =====================================

class StudentComponentMarkForm(forms.ModelForm):

    class Meta:
        model = StudentComponentMark

        fields = [
            'student',
            'component',
            'marks_obtained',
        ]

    def clean(self):
        cleaned_data = super().clean()

        student = cleaned_data.get('student')
        component = cleaned_data.get('component')

        if student and component:
            subject = component.pattern.subject

            validate_student_subject_match(
                self, student, subject, 'component'
            )

        return cleaned_data
