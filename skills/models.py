from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from faculty.models import FacultyMember
from students.models import Student


class Skill(models.Model):
    CATEGORY_CHOICES = [
        ('Programming', 'Programming Languages'),
        ('Backend', 'Backend & APIs'),
        ('Frontend', 'Frontend & UI/UX'),
        ('Data_AI', 'Data Science & AI/ML'),
        ('Database', 'Databases & Storage'),
        ('Cloud_DevOps', 'Cloud, DevOps & Git'),
        ('Security', 'Cybersecurity & Networking'),
        ('Embedded', 'Embedded & IoT'),
        ('Soft_Skills', 'Communication & Leadership'),
        ('Core_Engineering', 'Core Engineering & Analytical'),
    ]

    name = models.CharField(max_length=100, unique=True)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default='Programming')
    description = models.TextField(blank=True, default='')

    class Meta:
        ordering = ['category', 'name']

    def __str__(self):
        return f"{self.name} ({self.get_category_display()})"


class StudentSkill(models.Model):
    PROFICIENCY_BEGINNER = 'Beginner'
    PROFICIENCY_INTERMEDIATE = 'Intermediate'
    PROFICIENCY_ADVANCED = 'Advanced'
    PROFICIENCY_EXPERT = 'Expert'
    PROFICIENCY_CHOICES = [
        (PROFICIENCY_BEGINNER, 'Beginner'),
        (PROFICIENCY_INTERMEDIATE, 'Intermediate'),
        (PROFICIENCY_ADVANCED, 'Advanced'),
        (PROFICIENCY_EXPERT, 'Expert'),
    ]

    SOURCE_SELF = 'Self-Declared'
    SOURCE_FACULTY = 'Faculty-Assessed'
    SOURCE_EVIDENCE = 'Evidence-Verified'
    SOURCE_CHOICES = [
        (SOURCE_SELF, 'Self-Declared (Unverified)'),
        (SOURCE_FACULTY, 'Faculty-Assessed'),
        (SOURCE_EVIDENCE, 'Evidence-Verified (Project/Cert/Activity)'),
    ]

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='student_skills',
    )
    skill = models.ForeignKey(
        Skill,
        on_delete=models.CASCADE,
        related_name='student_entries',
    )
    proficiency_level = models.CharField(
        max_length=20,
        choices=PROFICIENCY_CHOICES,
        default=PROFICIENCY_BEGINNER,
    )
    source_type = models.CharField(
        max_length=25,
        choices=SOURCE_CHOICES,
        default=SOURCE_SELF,
    )
    evidence_note = models.CharField(max_length=250, blank=True, default='')
    verified = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-verified', 'skill__name']
        constraints = [
            models.UniqueConstraint(
                fields=['student', 'skill'],
                name='unique_student_skill',
            )
        ]

    @property
    def trust_weight(self):
        if self.source_type == self.SOURCE_FACULTY:
            return 1.0
        if self.source_type == self.SOURCE_EVIDENCE or self.verified:
            return 0.95
        return 0.50

    @property
    def proficiency_numeric(self):
        return {
            self.PROFICIENCY_BEGINNER: 0.40,
            self.PROFICIENCY_INTERMEDIATE: 0.65,
            self.PROFICIENCY_ADVANCED: 0.85,
            self.PROFICIENCY_EXPERT: 1.00,
        }.get(self.proficiency_level, 0.40)

    def __str__(self):
        return f"{self.student.register_number} - {self.skill.name} ({self.proficiency_level} / {self.source_type})"


class SkillAssessment(models.Model):
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='skill_assessments',
    )
    skill = models.ForeignKey(
        Skill,
        on_delete=models.CASCADE,
        related_name='assessments',
    )
    score = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    proficiency_level = models.CharField(
        max_length=20,
        choices=StudentSkill.PROFICIENCY_CHOICES,
        blank=True,
    )
    evaluator = models.ForeignKey(
        FacultyMember,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='skill_evaluations',
    )
    evaluated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='skill_evaluations_user',
    )
    remarks = models.TextField(blank=True, default='')
    date = models.DateField(default=timezone.localdate)

    class Meta:
        ordering = ['-date', '-id']

    def save(self, *args, **kwargs):
        val = float(self.score)
        if not self.proficiency_level:
            if val >= 85:
                self.proficiency_level = StudentSkill.PROFICIENCY_EXPERT
            elif val >= 70:
                self.proficiency_level = StudentSkill.PROFICIENCY_ADVANCED
            elif val >= 50:
                self.proficiency_level = StudentSkill.PROFICIENCY_INTERMEDIATE
            else:
                self.proficiency_level = StudentSkill.PROFICIENCY_BEGINNER
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.student.register_number} - {self.skill.name}: {self.score}/100"
