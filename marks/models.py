from decimal import Decimal

from django.db import models
from django.core.exceptions import ValidationError

from students.models import Student
from academics.models import Subject


# =====================================
# COURSE MARK LIMITS
# =====================================

COURSE_MARK_LIMITS = {
    'Theory': {
        'internal': Decimal('40'),
        'semester': Decimal('60'),
    },
    'Theory_Lab': {
        'internal': Decimal('50'),
        'semester': Decimal('50'),
    },
    'Laboratory': {
        'internal': Decimal('60'),
        'semester': Decimal('40'),
    },
    'Project': {
        'internal': Decimal('60'),
        'semester': Decimal('40'),
    },
}


def validate_student_subject_match(student, subject, field_name, errors):
    """Ensure marks are recorded only for the student's own class cohort."""
    if not student or not subject:
        return

    mismatches = []
    if student.department != subject.department:
        mismatches.append('department')
    if student.year != subject.year:
        mismatches.append('year')
    if student.semester != subject.semester:
        mismatches.append('semester')

    if mismatches:
        errors[field_name] = (
            'Selected student and subject must belong to the same '
            'department, year and semester. Mismatch: '
            + ', '.join(mismatches) + '.'
        )


# =====================================
# 1. MARKS MANAGEMENT
# =====================================

class Marks(models.Model):

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE
    )

    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE
    )

    internal_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0
    )

    semester_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0
    )

    total_marks = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=0
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def clean(self):
        errors = {}

        if self.student_id and self.subject_id:
            validate_student_subject_match(
                self.student, self.subject, 'subject', errors
            )

        if self.subject_id:
            limits = COURSE_MARK_LIMITS.get(
                self.subject.course_type
            )
        else:
            limits = None

        if self.subject_id and not limits:
            errors['subject'] = 'Invalid subject course type.'

        if limits and self.internal_marks is not None:
            if self.internal_marks < 0:
                errors['internal_marks'] = (
                    'Internal marks cannot be negative.'
                )
            elif self.internal_marks > limits['internal']:
                errors['internal_marks'] = (
                    f"Internal marks cannot exceed "
                    f"{limits['internal']} for this course."
                )

        if limits and self.semester_marks is not None:
            if self.semester_marks < 0:
                errors['semester_marks'] = (
                    'Semester marks cannot be negative.'
                )
            elif self.semester_marks > limits['semester']:
                errors['semester_marks'] = (
                    f"Semester marks cannot exceed "
                    f"{limits['semester']} for this course."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.total_marks = (
            self.internal_marks + self.semester_marks
        )

        self.full_clean()

        update_fields = kwargs.get('update_fields')

        if update_fields is not None:
            kwargs['update_fields'] = (
                set(update_fields) | {'total_marks'}
            )

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.student} - {self.subject}"

    class Meta:
        verbose_name = 'Mark'
        verbose_name_plural = 'Marks'


# =====================================
# 2. ASSESSMENT MANAGEMENT
# =====================================

class Assessment(models.Model):

    ASSESSMENT_TYPES = [
        ('IAT1', 'Internal Assessment Test 1'),
        ('IAT2', 'Internal Assessment Test 2'),
        ('NonTest', 'Non-Test Assessment'),
    ]

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE
    )

    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE
    )

    assessment_type = models.CharField(
        max_length=20,
        choices=ASSESSMENT_TYPES
    )

    assessment_name = models.CharField(
        max_length=100
    )

    marks_obtained = models.DecimalField(
        max_digits=5,
        decimal_places=2
    )

    maximum_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2
    )

    assessment_date = models.DateField()

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def clean(self):
        errors = {}

        if self.student_id and self.subject_id:
            validate_student_subject_match(
                self.student, self.subject, 'subject', errors
            )

        if self.maximum_marks is not None:
            if self.maximum_marks <= 0:
                errors['maximum_marks'] = (
                    'Maximum marks must be greater than zero.'
                )

        if self.marks_obtained is not None:
            if self.marks_obtained < 0:
                errors['marks_obtained'] = (
                    'Obtained marks cannot be negative.'
                )

        if (
            self.marks_obtained is not None
            and self.maximum_marks is not None
            and self.maximum_marks > 0
            and self.marks_obtained > self.maximum_marks
        ):
            errors['marks_obtained'] = (
                'Obtained marks cannot exceed maximum marks.'
            )

        if self.subject_id and self.maximum_marks is not None:
            limits = COURSE_MARK_LIMITS.get(
                self.subject.course_type
            )

            if limits and self.maximum_marks > limits['internal']:
                errors['maximum_marks'] = (
                    'An individual internal assessment cannot exceed '
                    f"{limits['internal']} marks for this course."
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.student} - {self.assessment_name}"


# =====================================
# 3. ASSESSMENT PATTERN MANAGEMENT
# =====================================

class AssessmentPattern(models.Model):

    PATTERN_CHOICES = [
        ('Pattern1', 'KIOT Pattern 1 (15 + 15 + 10)'),
        ('Pattern2', 'KIOT Pattern 2 (10 + 10 + 20)'),
    ]

    subject = models.OneToOneField(
        Subject,
        on_delete=models.CASCADE
    )

    pattern_type = models.CharField(
        max_length=20,
        choices=PATTERN_CHOICES,
        default='Pattern1'
    )

    internal_max_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=40
    )

    semester_max_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=60
    )

    calculation_method = models.CharField(
        max_length=20,
        choices=[
            ('manual', 'Faculty / COE Approved Calculation')
        ],
        default='manual'
    )

    assessment_notes = models.TextField(
        blank=True
    )

    def clean(self):
        if not self.subject_id:
            return

        limits = COURSE_MARK_LIMITS.get(
            self.subject.course_type
        )

        if not limits:
            raise ValidationError('Invalid subject course type.')

        errors = {}

        if self.internal_max_marks != limits['internal']:
            errors['internal_max_marks'] = (
                f"Internal maximum must be "
                f"{limits['internal']} for this course."
            )

        if self.semester_max_marks != limits['semester']:
            errors['semester_max_marks'] = (
                f"Semester maximum must be "
                f"{limits['semester']} for this course."
            )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f"{self.subject} - "
            f"{self.get_pattern_type_display()}"
        )


# =====================================
# 4. ASSESSMENT COMPONENT MANAGEMENT
# =====================================

class AssessmentComponent(models.Model):

    COMPONENT_TYPES = [
        ('IAT', 'Internal Assessment Test'),
        ('NonTest', 'Non-Test Assessment'),
        ('Practical', 'Practical'),
        ('Record', 'Record'),
        ('Viva', 'Viva'),
        ('Review', 'Project Review'),
        ('Implementation', 'Implementation'),
        ('Presentation', 'Presentation'),
        ('Other', 'Other'),
    ]

    pattern = models.ForeignKey(
        AssessmentPattern,
        on_delete=models.CASCADE,
        related_name='components'
    )

    component_type = models.CharField(
        max_length=30,
        choices=COMPONENT_TYPES
    )

    component_name = models.CharField(
        max_length=100
    )

    maximum_marks = models.DecimalField(
        max_digits=5,
        decimal_places=2
    )

    def clean(self):
        errors = {}

        if self.maximum_marks is None:
            return

        if self.maximum_marks <= 0:
            errors['maximum_marks'] = (
                'Component maximum marks must be greater than zero.'
            )

        if self.pattern_id and self.maximum_marks > 0:
            other_components = AssessmentComponent.objects.filter(
                pattern_id=self.pattern_id
            ).exclude(pk=self.pk)

            existing_total = sum(
                (
                    item.maximum_marks
                    for item in other_components
                ),
                Decimal('0')
            )

            total = existing_total + self.maximum_marks

            if total > self.pattern.internal_max_marks:
                errors['maximum_marks'] = (
                    'Total component marks cannot exceed '
                    f'{self.pattern.internal_max_marks}.'
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f'{self.component_name} - '
            f'{self.maximum_marks} Marks'
        )

    class Meta:
        verbose_name = 'Assessment Component'
        verbose_name_plural = 'Assessment Components'


# =====================================
# 5. STUDENT COMPONENT MARKS
# =====================================

class StudentComponentMark(models.Model):

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE
    )

    component = models.ForeignKey(
        AssessmentComponent,
        on_delete=models.CASCADE,
        related_name='student_marks'
    )

    marks_obtained = models.DecimalField(
        max_digits=5,
        decimal_places=2
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    def clean(self):
        errors = {}

        if self.student_id and self.component_id:
            subject = self.component.pattern.subject
            validate_student_subject_match(
                self.student, subject, 'component', errors
            )

        if self.marks_obtained is not None:
            if self.marks_obtained < 0:
                errors['marks_obtained'] = (
                    'Obtained marks cannot be negative.'
                )

            elif (
                self.component_id
                and self.marks_obtained
                > self.component.maximum_marks
            ):
                errors['marks_obtained'] = (
                    'Marks cannot exceed '
                    f'{self.component.maximum_marks}.'
                )

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f'{self.student} - '
            f'{self.component.component_name}'
        )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['student', 'component'],
                name='unique_student_component_mark'
            )
        ]

        verbose_name = 'Student Component Mark'
        verbose_name_plural = 'Student Component Marks'