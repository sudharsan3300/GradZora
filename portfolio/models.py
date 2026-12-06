from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils import timezone

from activities.models import StudentActivity
from skills.models import Skill
from students.models import Student


class Project(models.Model):
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='projects',
    )
    title = models.CharField(max_length=160)
    description = models.TextField()
    technologies = models.CharField(max_length=250, help_text='Comma-separated technologies, e.g. Python, Django, MySQL')
    skills = models.ManyToManyField(Skill, blank=True, related_name='projects')
    repository_url = models.URLField(blank=True, default='')
    live_url = models.URLField(blank=True, default='')
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.student.register_number} - {self.title}"


class Certificate(models.Model):
    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='certificates',
    )
    certificate_name = models.CharField(max_length=180)
    issuer = models.CharField(max_length=140)
    issue_date = models.DateField(default=timezone.localdate)
    credential_id = models.CharField(max_length=120, blank=True, default='')
    file = models.FileField(
        upload_to='certificates/%Y/%m/',
        blank=True,
        null=True,
        validators=[FileExtensionValidator(['pdf', 'png', 'jpg', 'jpeg', 'webp'])],
    )
    skills = models.ManyToManyField(Skill, blank=True, related_name='certificates')
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-issue_date', '-created_at']

    def __str__(self):
        return f"{self.student.register_number} - {self.certificate_name}"


class Achievement(models.Model):
    TYPE_CHOICES = [
        ('Academic', 'Academic Excellence'),
        ('Hackathon', 'Hackathon Winner / Finalist'),
        ('Competition', 'Technical / Coding Competition'),
        ('Research', 'Paper Presentation / Publication'),
        ('Internship', 'Internship Completion'),
        ('Sports', 'Sports & Athletics'),
        ('Cultural', 'Cultural & Extracurricular'),
        ('Volunteering', 'Community & Volunteering'),
        ('Other', 'Other'),
    ]

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name='achievements',
    )
    title = models.CharField(max_length=180)
    achievement_type = models.CharField(max_length=30, choices=TYPE_CHOICES, default='Academic')
    description = models.TextField(blank=True, default='')
    date = models.DateField(default=timezone.localdate)
    linked_activity = models.OneToOneField(
        StudentActivity,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='portfolio_achievement',
    )
    is_verified = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date', '-created_at']

    def __str__(self):
        return f"{self.student.register_number} - {self.title}"
